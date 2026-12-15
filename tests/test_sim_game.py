"""The Sim Game (engine/simgame, engine/simgameboard, simgame_build.py, web/js/simgame.js).

Ethan, 2026-12-01: "users can visually see a fully simulated game like this video. We will take the
median of the 10000 games we simulate and display it visually like this with touchdowns and all that
shit ... close too the top" of the game report. What is held here:

  * each team's points average what the line implies, and the board's projections are what the
    players do across the games played;
  * the typical game is won by the median's winner, near the median score, and scores the way the
    median game does (touchdowns, not eight field goals);
  * a game is the same game from the same inputs, and every recorded play adds up — to the score,
    to the box score the engine kept, and to the box score the page builds from the plays;
  * who is out does not play; the file is members-only and named so it can be nothing else;
  * the launcher plays it every sweep, and the NFL game page opens on it.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simgame as S  # noqa: E402
from engine import simgameboard as SB  # noqa: E402


def _team(code: str) -> dict:
    qb, rb1, rb2 = f"{code} Quarterback", f"{code} Back", f"{code} Second Back"
    wr = [f"{code} Receiver {i}" for i in (1, 2, 3)]
    te = f"{code} Tight End"
    return {
        "qb": qb, "pass_att": 34.0, "rush_att": 26.0,
        "receivers": {wr[0]: {"share": 0.26, "catch": 0.66, "ypc": 13.0}, wr[1]: {"share": 0.2, "catch": 0.63, "ypc": 12.0},
                      wr[2]: {"share": 0.13, "catch": 0.64, "ypc": 10.5}, te: {"share": 0.18, "catch": 0.72, "ypc": 10.0},
                      rb1: {"share": 0.12, "catch": 0.78, "ypc": 7.5}},
        "rushers": {rb1: {"share": 0.62, "ypr": 4.4}, rb2: {"share": 0.25, "ypr": 4.1}, qb: {"share": 0.13, "ypr": 5.2}},
        "positions": {qb: "QB", rb1: "RB", rb2: "RB", wr[0]: "WR", wr[1]: "WR", wr[2]: "WR", te: "TE"},
        "kicker": f"{code} Kicker", "kick_rate": 0.86,
        # a defence's own rates a game (engine/simgameboard.defenders): its linebackers tackle most, its line sacks,
        # its backs pick and break up throws
        "defenders": {f"{code} Linebacker": {"tk": 8.0, "sk": 0.3, "int": 0.1, "pd": 0.3, "qbh": 0.4},
                      f"{code} Safety": {"tk": 6.0, "sk": 0.0, "int": 0.3, "pd": 0.8, "qbh": 0.0},
                      f"{code} Corner": {"tk": 4.5, "sk": 0.0, "int": 0.4, "pd": 1.2, "qbh": 0.0},
                      f"{code} Edge": {"tk": 3.0, "sk": 1.2, "int": 0.0, "pd": 0.1, "qbh": 1.5},
                      f"{code} Tackle": {"tk": 2.5, "sk": 0.6, "int": 0.0, "pd": 0.0, "qbh": 0.8}},
    }


def _inputs(spread=-6.5, total=46.5, proj=None, td=None) -> dict:
    return {"home": "HOM", "away": "AWY", "spread": spread, "total": total,
            "teams": {"HOM": _team("HOM"), "AWY": _team("AWY")}, "proj": proj or {}, "td": td or {}}


_RUN: dict = {}


def _run(**kw):
    key = json.dumps(kw, sort_keys=True)
    if key not in _RUN:
        inputs = _inputs(**{k: v for k, v in kw.items() if k in ("spread", "total", "proj", "td")})
        _RUN[key] = S.run(inputs, trials=kw.get("trials", 1500), date="2026-12-07", cal_rounds=3, cal_trials=500,
                          props=kw.get("props"), parlays=kw.get("parlays"))
    return _RUN[key]


def _box_from_plays(plays) -> dict:
    """The box score counted from the recorded plays, the way web/js/simgame.js boxThrough counts it."""
    box: dict = {}

    def row(i):
        return box.setdefault(i, [0] * S.NS)
    for r in plays:
        k, fl, y = r[7], r[11], r[8]
        # the offense's touchdown, never one the defense ran back after a fumble
        own = 1 if fl & S.F_TD and not fl & S.F_DEF else 0
        if k == S.RUN:
            s = row(r[9]); s[S.RA] += 1; s[S.RY] += y; s[S.RTD] += own
        elif k == S.PASS:
            q = row(r[9]); q[S.PA] += 1; q[S.PC] += 1; q[S.PY] += y; q[S.PTD] += own
            t = row(r[10]); t[S.TG] += 1; t[S.REC] += 1; t[S.RECY] += y; t[S.RECTD] += own
        elif k == S.INC:
            row(r[9])[S.PA] += 1
            if r[10] >= 0:
                row(r[10])[S.TG] += 1
        elif k == S.INTERCEPTED:
            q = row(r[9]); q[S.PA] += 1; q[S.PINT] += 1
            if r[10] >= 0:
                row(r[10])[S.TG] += 1
        elif k == S.SACKED:
            row(r[9])[S.SK] += 1
        elif k == S.KNEEL:
            s = row(r[9]); s[S.RA] += 1; s[S.RY] -= 1
        elif k == S.SPIKE:
            row(r[9])[S.PA] += 1
        elif k == S.FIELD_GOAL:
            s = row(r[9]); s[S.FGA] += 1; s[S.FGM] += 1 if fl & S.F_GOOD else 0
        elif k == S.EXTRA_POINT and fl & S.F_GOOD:
            row(r[9])[S.XPM] += 1
    return {p: v for p, v in box.items() if any(v)}


# ---- the engine ------------------------------------------------------------------------------

def test_each_teams_points_average_what_the_line_implies():
    out = _run()
    for side in ("home", "away"):
        assert abs(out["points"][side] - out["implied"][side]) < 1.3, (out["points"], out["implied"])
    assert out["implied"] == {"home": 26.5, "away": 20.0}
    # the favourite wins about as often as a 6.5-point favourite does
    assert 0.64 < out["p_home_win"] < 0.80, out["p_home_win"]


def test_the_builder_s_game_lines_count_the_games_the_page_counts():
    """2026-12-02: the builder's moneyline, spread and total (engine/simgame.game_leg_bits) are counted off the very
    games the page's own chances are: the home side's win (a tie half), its cover and the over."""
    import base64
    out = _run()
    n = out["trials"]

    def share(b64):
        if b64 is None:
            return 0.0
        v = int.from_bytes(base64.b64decode(b64), "little")
        return bin(v).count("1") / n
    rows = {r[2]: r for r in out["game_legs"]}
    assert list(rows) == ["moneyline", "spread", "total"], list(rows)
    assert rows["moneyline"][:4] == ["", out["home"], "moneyline", 0]
    assert rows["spread"][:4] == ["", out["home"], "spread", out["spread"]]
    assert rows["total"][:4] == ["", "", "total", out["total"]]
    ml = rows["moneyline"]
    assert abs(share(ml[4]) + share(ml[5]) / 2 - out["p_home_win"]) < 1e-3 and abs(share(ml[5]) - out["p_tie"]) < 1e-3
    assert abs(share(rows["spread"][4]) - out["p_home_cover"]) < 1e-3
    assert abs(share(rows["spread"][5]) - out["p_push"]) < 1e-3
    assert abs(share(rows["total"][4]) - out["p_over"]) < 1e-3


def test_the_typical_game_is_the_median_game():
    out = _run()
    g = out["replays"]["typical"]
    med = out["median"]
    margin, total = g["home"] - g["away"], g["home"] + g["away"]
    assert (margin > 0) == (med["margin"] > 0) or med["margin"] == 0, (g["home"], g["away"], med)
    assert abs(margin - med["margin"]) <= 7 and abs(total - med["total"]) <= 10, (g["home"], g["away"], med)
    # and it scores the way the typical game does: touchdowns, not a string of field goals
    fgs = sum(1 for r in g["plays"] if r[7] == S.FIELD_GOAL and r[11] & S.F_GOOD)
    tds = sum(1 for r in g["plays"] if r[11] & S.F_TD)
    assert tds >= 3 and fgs <= 4, (tds, fgs)


def test_the_other_games_are_what_they_say():
    out = _run()
    rp = out["replays"]
    fav_home = out["median"]["margin"] > 0
    if "upset" in rp:
        assert (rp["upset"]["home"] > rp["upset"]["away"]) != fav_home
    if "shootout" in rp and "defense" in rp:
        assert rp["shootout"]["home"] + rp["shootout"]["away"] > rp["defense"]["home"] + rp["defense"]["away"]
    if "blowout" in rp:
        assert abs(rp["blowout"]["home"] - rp["blowout"]["away"]) >= 17
    for k, g in rp.items():
        assert 0 < g.get("share", 1) <= 1, k


def test_a_game_is_the_same_game_from_the_same_inputs():
    a = S.run(_inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300)
    b = S.run(_inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300)
    assert a["replays"]["typical"]["plays"] == b["replays"]["typical"]["plays"]
    assert a["p_home_win"] == b["p_home_win"]


def test_every_play_adds_up_to_the_score_and_the_box():
    out = _run()
    for kind, g in out["replays"].items():
        plays = g["plays"]
        assert plays[-1][7] == S.MARK and plays[-1][8] == S.M_FINAL, kind
        assert (plays[-1][12], plays[-1][13]) == (g["home"], g["away"]), kind
        prev = (0, 0)
        for r in plays:
            d = (r[12] - prev[0]) + (r[13] - prev[1])
            assert d in (0, 1, 2, 3, 6), (kind, r)
            prev = (r[12], r[13])
        # the quarters go forward and the clock runs down within each
        for a, b in zip(plays, plays[1:]):
            assert b[0] >= a[0], (kind, a, b)
            if b[0] == a[0] and b[7] != S.MARK and a[7] != S.MARK:
                assert b[1] <= a[1] + 1, (kind, a, b)
        # the engine's own box score is the plays, counted
        derived = _box_from_plays(plays)
        kept = {int(p): v for p, v in g["box"].items()}
        assert derived == kept, (kind, {p: (derived.get(p), kept.get(p)) for p in set(derived) | set(kept)
                                         if derived.get(p) != kept.get(p)})
        # and every chance is a chance
        assert all(0 <= r[14] <= 1000 for r in plays), kind


def test_the_board_s_projections_are_what_the_players_do():
    proj = {"HOM": {"HOM Receiver 1": {"receptions": 7.5, "rec_yds": 92.0}, "HOM Back": {"rush_att": 19.0, "rush_yds": 84.0}}}
    out = _run(proj=proj, trials=2000)
    pl = {p["name"]: p for p in out["players"]}
    rec = pl["HOM Receiver 1"]["lines"]
    back = pl["HOM Back"]["lines"]
    assert abs(rec["receptions"]["mean"] - 7.5) / 7.5 < 0.1, rec["receptions"]
    assert abs(rec["rec_yds"]["mean"] - 92) / 92 < 0.12, rec["rec_yds"]
    assert abs(back["rush_att"]["mean"] - 19) / 19 < 0.1, back["rush_att"]
    assert abs(back["rush_yds"]["mean"] - 84) / 84 < 0.12, back["rush_yds"]


def test_the_board_s_touchdown_chance_is_who_scores():
    td = {"HOM": {"HOM Tight End": 0.45}}
    out = _run(td=td, trials=2000)
    got = next(p for p in out["players"] if p["name"] == "HOM Tight End")["td"]
    assert abs(got - 0.45) < 0.08, got


def test_each_pick_is_counted_across_the_games_played():
    props = [{"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "side": "over", "line": 60.5, "hit_prob": 0.55},
             {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "side": "under", "line": 60.5},
             {"player": "HOM Back", "team": "HOM", "market": "anytime_td", "side": "over", "line": 0.5},
             {"player": "Nobody", "team": "HOM", "market": "rec_yds", "side": "over", "line": 10.5},
             {"player": "HOM Back", "team": "HOM", "market": "tackles_ast", "side": "over", "line": 1.5}]
    out = _run(props=props)
    got = out["props"]
    assert len(got) == 3, got                              # nobody, and a market the game does not play, left out
    over, under, td = got
    assert abs(over["hit"] + under["hit"] + over["push"] - 1.0) < 1e-9
    assert over["hit_prob"] == 0.55
    assert 0.2 < td["hit"] < 0.8, td


#: A game's posted tickets as simgameboard.game_parlays hands them to the engine.
_TICKETS = [
    {"kind": "threes", "n": 1, "joint": 0.31, "legs": [
        {"player": "HOM Quarterback", "team": "HOM", "market": "pass_yds", "side": "over", "line": 215.5, "p": 0.6},
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "side": "over", "line": 50.5, "p": 0.6},
        {"player": "AWY Back", "team": "AWY", "market": "rush_yds", "side": "under", "line": 70.5, "p": 0.6}]},
    {"kind": "twos", "n": 1, "joint": 0.5, "legs": [
        {"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "side": "over", "line": 5.5, "p": 0.5},
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "side": "over", "line": 70.5, "p": 0.5}]},
    {"kind": "scorers", "n": 1, "joint": 0.2, "legs": [
        {"player": "HOM Back", "team": "HOM", "market": "anytime_td", "side": "over", "line": 0.5, "p": 0.45},
        {"player": "Nobody", "team": "HOM", "market": "anytime_td", "side": "over", "line": 0.5, "p": 0.4}]},
    {"kind": "twos", "n": 2, "joint": 0.6, "legs": [
        {"player": "HOM Back", "team": "HOM", "market": "rush_yds", "side": "over", "line": 40.5}]},
]


def test_each_posted_parlay_is_counted_across_the_games_played():
    """A ticket came in where every leg did in the same game: counted from each leg's own verdicts, never
    more often than its least likely leg, and two legs that are nearly one event (a receiver's catches and
    his yards) come in together more often than their shares multiplied."""
    out = _run(parlays=_TICKETS)
    got = out["parlays"]
    assert [(t["kind"], t["n"]) for t in got] == [("threes", 1), ("twos", 1)], got   # Nobody, and one leg, left out
    runs_n = out["trials"]
    for t in got:
        assert 0 < t["hit"] <= 1 and t["void"] == 0
        assert t["joint"] in (0.31, 0.5)
        assert [l["player"] for l in t["legs"]] and all("line" in l for l in t["legs"])
    three, two = got
    # each leg's own share, counted as a single pick by the same game, bounds the ticket from above
    singles = _run(parlays=_TICKETS, props=[dict(l) for l in _TICKETS[0]["legs"] + _TICKETS[1]["legs"]])["props"]
    share = {(r["player"], r["market"], r["line"]): r["hit"] for r in singles}
    for t in (three, two):
        least = min(share[(l["player"], l["market"], l["line"])] for l in t["legs"])
        assert t["hit"] <= least + 1e-9, (t, least)
    apart = share[("HOM Receiver 1", "receptions", 5.5)] * share[("HOM Receiver 1", "rec_yds", 70.5)]
    assert abs(two["apart"] - apart) < 1e-3, (two, apart)
    assert two["hit"] > two["apart"] + 0.05, two
    assert runs_n == 1500


def test_a_pick_finds_its_player_however_the_board_writes_his_name():
    """The board and the logs disagree on a suffix or the dots in a name: the pick is counted all the same,
    as the same man (simgame.name_key, simgameboard._norm's rule)."""
    plain = {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "side": "over", "line": 60.5}
    out = _run(props=[plain, dict(plain, player="H.O.M. Receiver 1 Jr."), dict(plain, player="hom receiver 1 III")])
    got = out["props"]
    assert len(got) == 3 and len({r["hit"] for r in got}) == 1, got
    for name in ("Kenneth Walker III", "A.J. Brown", "Marvin Harrison Jr.", "Amon-Ra St. Brown", "D.J. Moore", "V"):
        assert S.name_key(name) == SB._norm(name), name


def test_the_two_sides_never_take_the_field_alike():
    """Every pairing of NFL clubs plays in jerseys far apart on the field (two navy clubs, the Cowboys at the
    Seahawks, used to come out grey beside grey), the away side in white only where its own colours will not
    do, and the end zones and badges keep each club's own colours."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    teams = (ROOT / "web" / "js" / "teams.js").read_text().replace("const TEAMS", "global.TEAMS", 1)
    prog = ("global.window = {}; global.document = {};\n" + teams + "\n" + js + "\n"
            "const t = window.QBSim._test;\n"
            "const rgb = (c) => { let m = /^rgb\\((\\d+),\\s*(\\d+),\\s*(\\d+)\\)$/.exec(c);\n"
            "  if (m) return [+m[1], +m[2], +m[3]]; const v = parseInt(String(c).slice(1), 16);\n"
            "  return [(v >> 16) & 255, (v >> 8) & 255, v & 255]; };\n"
            "const codes = ['ARI','ATL','BAL','BUF','CAR','CHI','CIN','CLE','DAL','DEN','DET','GB','HOU','IND','JAX',\n"
            "  'KC','LA','LAC','LV','MIA','MIN','NE','NO','NYG','NYJ','PHI','PIT','SEA','SF','TB','TEN','WAS'];\n"
            "let worst = 1e9, white = 0, n = 0;\n"
            "for (const a of codes) for (const h of codes) { if (a === h) continue; n++;\n"
            "  const [x, y] = t.sideColours(TEAMS[a], TEAMS[h]);\n"
            "  worst = Math.min(worst, Math.hypot(...rgb(x).map((v, i) => v - rgb(y)[i])));\n"
            "  if (x === '#f2f4f3') white++; }\n"
            "process.stdout.write(JSON.stringify({n, worst, white, dalsea: t.sideColours(TEAMS.DAL, TEAMS.SEA),\n"
            "  kcla: t.sideColours(TEAMS.KC, TEAMS.LA)}));")
    r = _js(node, prog, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["n"] == 992 and got["worst"] >= 130, got
    assert got["white"] < got["n"] * 0.2, got                 # the road white is the exception
    assert got["kcla"] == ["#e31837", "#003594"], got          # the clubs' own first colours where they differ
    assert "brandColours(away, home)" in js and "col = st.brand;" in js


def test_the_posted_parlays_are_read_off_the_board_once_they_post():
    def leg(who, m, line):
        return {"player": who, "team": "DET", "market": m, "side": "over", "line": line, "p": 0.6,
                "odds": -150, "book": "fanduel"}
    game = {"home": "DET", "away": "GB", "date": "2026-12-07"}
    posted = {"home": "DET", "away": "GB", "date": "2026-12-07",
              "threes": [{"legs": [leg("A", "rec_yds", 50.5), leg("B", "rush_yds", 60.5), leg("C", "pass_yds", 230.5)],
                          "joint": 0.3}],
              "twos": [{"legs": [leg("A", "receptions", 4.5), leg("B", "rush_att", 14.5)], "joint": 0.45}],
              "scorers": [{"legs": [leg("A", "anytime_td", 0.5), leg("B", "anytime_td", 0.5)], "joint": 0.18}]}
    board = {"game_parlays": {"games": [{"home": "MIN", "away": "CHI", "threes": posted["threes"]}, posted]}}
    got = SB.game_parlays(board, game)
    assert [(t["kind"], t["n"], len(t["legs"])) for t in got] == [("threes", 1, 3), ("twos", 1, 2), ("scorers", 1, 2)]
    assert got[0]["joint"] == 0.3 and set(got[0]["legs"][0]) == {"player", "team", "market", "side", "line", "p"}
    # held off the board until they post: nothing to count, and the game's key is the one it had
    held = {"home": "DET", "away": "GB", "date": "2026-12-07", "threes": [], "twos": [], "scorers": [],
            "post_at": "2026-12-07T16:45:00Z"}
    assert SB.game_parlays({"game_parlays": {"games": [held]}}, game) == []
    assert SB.game_parlays({}, game) == [] and SB.parlays_key([]) == ""
    k = SB.parlays_key(got)
    assert len(k) == 12 and k == SB.parlays_key(SB.game_parlays(board, game))
    posted["twos"][0]["legs"][0]["line"] = 5.5
    assert SB.parlays_key(SB.game_parlays(board, game)) != k
    # another day's game between the same clubs is not this one
    assert SB.game_parlays(board, dict(game, date="2026-12-14")) == []


def test_the_win_chance_starts_at_the_simulation_s_own_and_ends_at_the_final():
    out = _run()
    g = out["replays"]["typical"]
    first = g["plays"][0][14] / 1000
    assert abs(first - out["p_home_win"]) < 0.12, (first, out["p_home_win"])
    last = g["plays"][-1][14]
    assert last == (1000 if g["home"] > g["away"] else 0 if g["home"] < g["away"] else 500)
    # a timeout or a mark keeps the chance it was handed, never a reading of its own row
    for a, b in zip(g["plays"], g["plays"][1:]):
        if b[7] == S.TIMEOUT:
            assert b[14] == a[14], (a, b)


def test_overtime_ends_a_tied_game_and_both_teams_get_the_ball():
    # an even game, many runs: the overtimes it plays end under the 2025 rule
    m = S.Match(_inputs(spread=0.0, total=44.0))
    M = m.pack()
    seen = 0
    for i in range(600):
        st = [0] * (len(m.players) * S.NS)
        rec: list = []
        a, h, ot, _first = S.play(S._rng_for(77, i).random, M, st, rec)
        if not ot:
            continue
        seen += 1
        ot_plays = [r for r in rec if r[0] == 5 and r[7] in (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED, S.PUNT,
                                                               S.FIELD_GOAL, S.KNEEL)]
        # the 2025 regular-season rule: nobody wins on the first possession (but by a safety or a defensive score)
        if a != h and ot_plays and not any(r[11] & (S.F_DEF | S.F_SAFETY) for r in rec if r[0] == 5):
            assert len({r[3] for r in ot_plays}) == 2, rec[-8:]
    assert seen >= 10, seen


# ---- the board's inputs ------------------------------------------------------------------------

def test_who_is_out_does_not_play_and_the_board_s_passer_starts():
    games = [(2026, w, {"HOM Quarterback": {"pass_att": 33.0, "rush_att": 3.0, "rush_yds": 12.0},
                        "HOM Backup": {"pass_att": 0.0},
                        "HOM Receiver 1": {"targets": 9.0, "receptions": 6.0, "rec_yds": 80.0},
                        "HOM Receiver 2": {"targets": 6.0, "receptions": 4.0, "rec_yds": 50.0},
                        "HOM Gone": {"targets": 5.0, "receptions": 3.0, "rec_yds": 30.0} if w < 5 else {},
                        "HOM Back": {"rush_att": 18.0, "rush_yds": 80.0, "targets": 2.0, "receptions": 2.0, "rec_yds": 10.0}})
             for w in range(1, 9)]
    for _s, _w, g in games:
        for k in [p for p, v in g.items() if not v]:
            del g[k]
    logs = {"games": games, "positions": {}, "kicker": "HOM Kicker", "kick_rate": 0.9}
    out = SB.out_players({"sports": {"nfl": [{"player": "HOM Receiver 2", "status": "Out"},
                                             {"player": "HOM Back", "status": "Questionable"}]}})
    t = SB.team_inputs("HOM", logs, {"HOM Backup": {"pass_yds": 210.0}}, out)
    assert t["qb"] == "HOM Backup"                          # the board prices his passing
    assert "HOM Receiver 2" not in t["receivers"]           # out on the report
    assert "HOM Gone" not in t["receivers"]                 # not in the last three games, not on the board
    assert "HOM Receiver 1" in t["receivers"] and "HOM Back" in t["rushers"]   # questionable still plays


def test_the_board_gives_the_projections_the_chances_and_the_picks():
    board = {"games": [{"home": "HOM", "away": "AWY", "spread": -3.5, "total": 44.5, "date": "2026-12-07", "kickoff": "13:00"},
                       {"home": "X", "away": "Y", "spread": None, "total": 40}],
             "recommendations": [
                 {"player": "P1", "team": "HOM", "market": "rec_yds", "projection": 71.2, "side": "over", "line": 64.5,
                  "recommended": True, "hit_prob": 0.6},
                 {"player": "P1", "team": "HOM", "market": "rec_yds", "projection": 71.2, "side": "over", "line": 59.5},
                 {"player": "P2", "team": "AWY", "market": "receptions", "projection": 5.1, "injury_status": "OUT"},
                 {"player": "P3", "team": "ZZZ", "market": "rush_yds", "projection": 40, "recommended": True}],
             "td_field": [{"player": "P1", "team": "HOM", "model_prob": 0.41}],
             "most_likely": [{"player": "P1", "team": "HOM", "market": "receptions", "side": "over", "line": 4.5}]}
    games = SB.board_games(board)
    assert [(g["away"], g["home"]) for g in games] == [("AWY", "HOM")]
    assert SB.projections(board) == {"HOM": {"P1": {"rec_yds": 71.2}}, "ZZZ": {"P3": {"rush_yds": 40.0}}}
    assert SB._norm("Kenneth Walker III") == SB._norm("Kenneth Walker") != SB._norm("Kenneth Walker 2")
    assert SB.td_chances(board) == {"HOM": {"P1": 0.41}}
    picks = SB.game_props(board, games[0])
    assert [(p["market"], p["kind"]) for p in picks] == [("receptions", "likely"), ("rec_yds", "edge")]


def test_a_game_s_file_is_named_so_it_can_be_nothing_else():
    assert SB.file_name({"date": "2026-12-07", "away": "GB", "home": "DET"}) == "nfl_sim_2026-12-07_GB_DET.json"
    odd = SB.file_name({"date": "../../etc", "away": "../x", "home": "A/B"})
    assert "/" not in odd and ".." not in odd and odd.startswith("nfl_sim_")


def test_the_key_moves_with_the_line_and_not_with_noise():
    a = SB.inputs_key(_inputs(spread=-6.5), 1, 10000)
    assert a == SB.inputs_key(_inputs(spread=-6.5), 1, 10000)
    assert a != SB.inputs_key(_inputs(spread=-7.0), 1, 10000)
    assert a == SB.inputs_key(_inputs(spread=-6.6), 1, 10000)     # to the half point
    assert a != SB.inputs_key(_inputs(spread=-6.5), 2, 10000)     # a new version plays again


def test_the_file_is_members_only():
    from engine import gate
    name = "nfl_sim_2026-12-07_GB_DET.json"
    assert not gate.is_free(name)
    assert gate.full_board_file(name) == gate.FULL_DIR / name
    assert gate.full_board_file("../" + name) is None


# ---- the sweep and the page -------------------------------------------------------------------

def test_the_sim_lane_plays_it_off_the_sweep():
    """2026-12-02: the passes left the sweep (on the box a hockey or basketball game is minutes of its one CPU, and the
    sweep took twice as long with them) for a lane of their own, a child process like the chores', each pass niced
    below every board build."""
    import launch
    import simgame_build as B
    src = (ROOT / "launch.py").read_text()
    sweep = src[src.index("def refresh_all("):]
    sweep = sweep[:sweep.index("\n\ndef ")]
    assert "refresh_simgame" not in sweep and "simgame" not in sweep
    loop = src[src.index("def _background_refresher("):]
    loop = loop[:loop.index("\n\n\n")]
    assert loop.index("_kick_chores()") < loop.index("_kick_sim()")
    assert launch.SIM_LEAGUES == ("nfl", "cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba")
    assert [name for name, _fn in launch._lane_steps("sim")] == ["simgame"]
    assert "sim" in launch._LANES and launch.CHORE_LANES == ("daily", "settle")
    assert launch.CHORE_TIMEOUT_S["sim"] > launch.SIM_LANE_S + launch.SIM_PASS_TIMEOUT_S
    # a pass on the lane drops itself below the builds (a build at 10 outweighs it 110 to 23) and first for the OOM killer
    assert (B.SIM_NICE, B.SIM_OOM_ADJ) == (17, 1000)
    build = (ROOT / "simgame_build.py").read_text()
    assert "if args.lane:" in build and "lower_self(nice=SIM_NICE, oom_adj=SIM_OOM_ADJ)" in build
    # one lane at a time, across a restart into new code
    child = src[src.index("def chore_child("):]
    assert 'fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)' in child[:child.index("\n\n\ndef ")]
    saved = launch._kick_lane, launch._chores_in_process, os.environ.get("SIM_GAME")
    asked = []
    launch._kick_lane = lambda lane, *a, **k: asked.append(lane) or "started"
    try:
        launch._chores_in_process = lambda: False
        os.environ["SIM_GAME"] = "off"
        assert launch._kick_sim() == "off" and asked == []
        os.environ["SIM_GAME"] = "on"
        assert launch._kick_sim() == "started" and asked == ["sim"]
        launch._chores_in_process = lambda: True             # the suite's sandbox never starts one
        assert launch._kick_sim() == "off" and asked == ["sim"]
    finally:
        launch._kick_lane, launch._chores_in_process = saved[:2]
        if saved[2] is None:
            os.environ.pop("SIM_GAME", None)
        else:
            os.environ["SIM_GAME"] = saved[2]


def test_the_lane_reads_every_league_then_plays_what_is_left_soonest_first():
    import launch

    def iso(t):
        return dt.datetime.fromtimestamp(t).isoformat(timespec="seconds")
    now = time.time()
    states = {"nfl": {"at": iso(now - 600), "left": 0},
              "nhl": {"at": iso(now - 600), "left": 2, "next": "2026-12-02T00:00Z"},
              "nba": {"at": iso(now - 600), "left": 1, "next": "2026-12-01T23:30Z"},
              "cbb": {"at": iso(now - 7200), "left": 0}}       # read two hours ago: first, whatever waits
    runs, asked = [], []

    def run_build(args, timeout=180):
        league = args[args.index("--league") + 1]
        asked.append((args, timeout))
        runs.append(league)
        st = states.setdefault(league, {})
        st.update(at=iso(time.time()), left=max(0, int(st.get("left") or 0) - 1))
        return (league != "boom"), "ok"
    saved = launch._run_build, launch._simgame_public, launch._resting_board
    launch._run_build = run_build
    launch._simgame_public = lambda league="nfl": dict(states.get(league, {}))
    # college football's, baseball's and the WNBA's boards resting (out of season): never read
    launch._resting_board = lambda name, now=None: name in ("cfb", "mlb", "wnba")
    try:
        assert launch.refresh_simgame(quiet=True) is True
        # the UFC's never ran (first), college basketball's is stale, then tonight's soonest game's league, then the
        # rest; the second round plays only what the first left (the NHL's other game)
        assert runs == ["ufc", "cbb", "nba", "nhl", "nfl", "nhl"], runs
        args, timeout = asked[0]
        assert args == ["simgame_build.py", "--league", "ufc", "--budget", str(launch.SIM_PASS_BUDGET_S), "--lane"]
        assert timeout == launch.SIM_PASS_TIMEOUT_S
        # a pass that fails or is stopped ends the run; the next run starts over
        runs.clear()
        states["nhl"]["left"] = 3
        launch._run_build = lambda args, timeout=180: (runs.append(args[2]) or False, "killed")
        assert launch.refresh_simgame(quiet=True) is False and len(runs) == 1
    finally:
        launch._run_build, launch._simgame_public, launch._resting_board = saved


def test_tonight_s_games_first():
    """2026-12-02 (launch._sim_can_wait): the lane has what the builds leave of the box's one core, and each round gave
    the NFL's twelve games two to five days off a pass beside 53 college games tipping that evening. A league whose
    soonest game left is more than SIM_FAR_S off sits a round out while another has one within SIM_NEAR_S; it is read
    all the same once its last pass is SIM_WAIT_STALE_S old, and a league with nothing left or never read never
    waits."""
    import launch

    def iso(t):
        return dt.datetime.fromtimestamp(t).isoformat(timespec="seconds")

    def utc(t):
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    now = time.time()
    far = {"at": iso(now - 600), "left": 12, "next": utc(now + 40 * 3600)}
    near = {"at": iso(now - 600), "left": 53, "next": utc(now + 5 * 3600)}
    states = {"nfl": far, "cbb": near}
    saved = launch._simgame_public, launch._run_build, launch._resting_board
    launch._simgame_public = lambda league="nfl": dict(states.get(league, {}))
    try:
        assert launch._sim_can_wait("nfl", ["nfl", "cbb"], now)
        assert not launch._sim_can_wait("cbb", ["nfl", "cbb"], now)          # tonight's never waits
        assert not launch._sim_can_wait("nfl", ["nfl"], now)                 # nobody's tonight: it plays
        for change in ({"at": iso(now - launch.SIM_WAIT_STALE_S - 60)},      # read three hours ago: read again
                       {"next": utc(now + 20 * 3600)},                        # inside a day: its turn
                       {"left": 0}, {"next": None}, {"next": "TBD"}, {"at": "never"}):
            states["nfl"] = {**far, **change}
            assert not launch._sim_can_wait("nfl", ["nfl", "cbb"], now), change
        states["nfl"] = {}                                                   # never read: never waits
        assert not launch._sim_can_wait("nfl", ["nfl", "cbb"], now)
        states["nfl"] = far
        for change in ({"next": utc(now + 14 * 3600)}, {"left": 0}):         # the other's are not tonight's
            states["cbb"] = {**near, **change}
            assert not launch._sim_can_wait("nfl", ["nfl", "cbb"], now), change
        states["cbb"] = {**near, "next": utc(now - 300)}                     # a game left whose start has passed
        assert launch._sim_can_wait("nfl", ["nfl", "cbb"], now)

        # a lane run: college basketball's two games tonight first, then the NFL's three, two days off
        states.update(nfl={**far, "left": 3}, cbb={**near, "left": 2})
        runs = []

        def run_build(args, timeout=180):
            league = args[args.index("--league") + 1]
            runs.append(league)
            states[league] = {**states[league], "at": iso(time.time()),
                              "left": max(0, int(states[league]["left"]) - 1)}
            return True, "ok"
        launch._run_build = run_build
        launch._resting_board = lambda name, now=None: name not in ("nfl", "cbb")
        assert launch.refresh_simgame(quiet=True) is True
        assert runs == ["cbb", "cbb", "nfl", "nfl", "nfl"], runs
    finally:
        launch._simgame_public, launch._run_build, launch._resting_board = saved
    assert launch.SIM_NEAR_S < launch.SIM_FAR_S and launch.SIM_STALE_S < launch.SIM_WAIT_STALE_S


def test_a_big_slate_left_gets_a_longer_pass():
    """2026-12-02 (launch._sim_budget): college basketball's read is five minutes of the clock under a build and a
    game about seven, so a pass at the lane's budget read the whole slate to start one game; a league whose last pass
    left more than SIM_MANY_LEFT games takes the longer budget, so one read starts two or three."""
    import launch
    saved = launch._simgame_public
    try:
        many, one = launch.SIM_PASS_BUDGET_MANY_S, launch.SIM_PASS_BUDGET_S
        for left, want in ((54, many), (launch.SIM_MANY_LEFT + 1, many), (launch.SIM_MANY_LEFT, one), (0, one)):
            launch._simgame_public = lambda league="nfl", n=left: {"left": n}
            assert launch._sim_budget("cbb") == want, (left, launch._sim_budget("cbb"))
        for doc in ({}, {"left": "x"}, None):
            launch._simgame_public = lambda league="nfl", d=doc: d
            assert launch._sim_budget("cbb") == launch.SIM_PASS_BUDGET_S, doc
    finally:
        launch._simgame_public = saved
    assert launch.SIM_PASS_BUDGET_S < launch.SIM_PASS_BUDGET_MANY_S
    # the ceiling still holds a long pass: a five-minute read, its budget and a last game as long again
    assert launch.SIM_PASS_TIMEOUT_S >= 300 + 2 * launch.SIM_PASS_BUDGET_MANY_S


def test_a_pass_says_when_the_soonest_game_it_left_starts():
    # the board's own way of writing it: a clock time on the date in Eastern time, or an ISO time
    assert SB.start_utc({"kickoff": "20:15", "date": "2026-12-03"}) == "2026-12-04T01:15Z"
    assert SB.start_utc({"kickoff": "13:00", "date": "2026-09-13"}) == "2026-09-13T17:00Z"
    assert SB.start_utc({"kickoff": "2026-12-02T00:30Z", "date": "2026-12-01"}) == "2026-12-02T00:30Z"
    assert SB.start_utc({"kickoff": "2026-12-02T03:00:00Z"}) == "2026-12-02T03:00Z"
    assert SB.start_utc({"kickoff": "TBD", "date": "2026-12-01"}) == "" and SB.start_utc({}) == ""


def test_a_pass_s_budget_starts_when_its_slate_is_read():
    """2026-12-02: college basketball's read (fifty-odd games' inputs, niced below a build) took 311 s on the box
    against the lane's 300 s budget, and its passes played nothing. The budget now counts from the end of the read,
    and a pass's first game is played whatever the clock says."""
    import simgame_build as B
    assert B.spent(100.0, 300.0, 0, now=10_000.0) is False, "the first game is always played"
    assert B.spent(100.0, 300.0, 1, now=399.0) is False and B.spent(100.0, 300.0, 1, now=401.0) is True
    assert B.spent(100.0, 0.0, 0, now=100.5) is False and B.spent(100.0, 0.0, 1, now=100.5) is True
    assert B.spent(100.0, -1.0, 0, now=100.0) is True, "a budget below zero asks for no game"
    src = (ROOT / "simgame_build.py").read_text()
    assert "time.monotonic() - t0 > budget" not in src, "no pass counts its read against its budget"
    assert src.count("t_play = time.monotonic()") == 2, "the game pass and the UFC card's"
    assert src.count("if spent(t_play, budget, len(played)):") == 2
    assert "if spent(t_play, budget, len(played) + sits_played):" in src, "the if-he-sits versions ride the same rule"


def test_the_build_plays_a_board_into_the_members_folder(tmp=None):
    import tempfile
    import sqlite3
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        conn = sqlite3.connect(dbp)
        conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
                     " team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
        rows = []
        for code in ("HOM", "AWY"):
            t = _team(code)
            for w in range(1, 9):
                gid = f"g{w}{code}"
                rows += [("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "pass_att", 34.0),
                         ("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "rush_att", 3.0),
                         ("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "rush_yds", 15.0),
                         ("nfl", 2026, str(w), gid, t["kicker"], code, "OPP", "K", 1, "fg_att", 2.0),
                         ("nfl", 2026, str(w), gid, t["kicker"], code, "OPP", "K", 1, "fg_made", 2.0)]
                for name, v in t["receivers"].items():
                    rows += [("nfl", 2026, str(w), gid, name, code, "OPP", t["positions"].get(name, "WR"), 1, m, x)
                             for m, x in (("targets", 34 * v["share"]), ("receptions", 34 * v["share"] * v["catch"]),
                                          ("rec_yds", 34 * v["share"] * v["catch"] * v["ypc"]))]
                for name, v in t["rushers"].items():
                    if name == t["qb"]:
                        continue
                    rows += [("nfl", 2026, str(w), gid, name, code, "OPP", "RB", 1, "rush_att", 26 * v["share"]),
                             ("nfl", 2026, str(w), gid, name, code, "OPP", "RB", 1, "rush_yds", 26 * v["share"] * v["ypr"])]
        conn.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
        conn.commit()
        conn.close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -3.0, "total": 45.0, "date": "2099-01-01", "kickoff": "13:00"}]}
        bp = Path(d) / "board.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import simgame_build\n"
                "sys.exit(simgame_build.main(['--board', %r, '--out', %r, '--trials', '400', '--state', %r]))\n") % (
            str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "1 game(s) played" in r.stdout, r.stdout
        f = out / "nfl_sim_2099-01-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["replays"]["typical"]["plays"] and doc["key"] and doc["trials"] == 400
        assert (out / (f.name + ".served")).read_text() == f.read_text()
        # the Sim Games page's list: one line a game, never counted as a game's file
        idx = json.loads((out / "nfl_simindex.json").read_text())
        assert [(g["file"], g["away"], g["home"]) for g in idx["games"]] == [(f.name, "AWY", "HOM")]
        assert idx["games"][0]["median"] == doc["median"] and idx["games"][0]["p_home_win"] == doc["p_home_win"]
        # the pass is noted for the heartbeat, counts only
        noted = json.loads(state.read_text())
        assert noted["result"] == "played" and noted["played"] == 1 and noted["files"] == 1 and noted["parlays"] == 0
        assert set(noted) <= set(SB.STATE_KEYS), noted
        assert (noted["new"], noted["moved"], noted["next"]) == (1, 0, None) and noted["cpu_s"] > 0, noted
        # the record keeps the pregame game (its numbers and the inputs it was played from) until its final grades it
        import gzip
        kept = json.loads(gzip.open(out / "sim_record" / "nfl" / "2099-01-01_AWY_HOM.json.gz", "rt").read())
        assert kept["sim"]["players"] and "replays" not in kept["sim"] and kept["inputs"]["home"] == "HOM"
        assert kept["graded"] is None and noted["graded"] == 0 and noted["record"] == 0
        assert json.loads((out / "nfl_simrecord.json").read_text())["summary"]["games"] == 0
        # played again only when something moves
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert "0 game(s) played" in r.stdout and "1 kept" in r.stdout, r.stdout
        assert json.loads(state.read_text())["kept"] == 1
        # the game's parlays post: played once more, to count them, and then kept
        legs = [{"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "side": "over", "line": 4.5},
                {"player": "HOM Quarterback", "team": "HOM", "market": "pass_yds", "side": "over", "line": 200.5}]
        board["game_parlays"] = {"games": [{"home": "HOM", "away": "AWY", "date": "2099-01-01",
                                            "twos": [{"joint": 0.4, "legs": legs}]}]}
        bp.write_text(json.dumps(board))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert "1 game(s) played" in r.stdout, r.stdout
        doc = json.loads(f.read_text())
        assert [(t["kind"], t["n"]) for t in doc["parlays"]] == [("twos", 1)] and 0 < doc["parlays"][0]["hit"] < 1
        noted = json.loads(state.read_text())
        assert noted["parlays"] == 1 and (noted["new"], noted["moved"]) == (0, 1), noted
        # a pass out of time leaves the game, and says when the soonest it left starts (1 pm Eastern, in UTC)
        late = code.replace("'--trials', '400'", "'--trials', '400', '--force', '--budget', '-1'")
        r = subprocess.run([sys.executable, "-c", late], capture_output=True, text=True, timeout=300)
        assert "0 game(s) played" in r.stdout and "1 left for the next pass" in r.stdout, r.stdout
        noted = json.loads(state.read_text())
        assert (noted["left"], noted["next"], noted["played"]) == (1, "2099-01-01T18:00Z", 0), noted
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert "0 game(s) played" in r.stdout and "1 kept" in r.stdout, r.stdout


def test_a_pass_plays_again_only_for_a_change_the_page_would_show():
    """2026-12-02 (simgame_build.changed, need, order): a game's key reads its inputs to two places and the board
    moves them on every rebuild, so at 12:20Z every NBA game's key had changed, and a college basketball pass played
    two games again while 52 had never been played. A game is played again at once only for a change its page would
    show; drift waits for DRIFT_S, oldest file first, behind every unplayed and changed game."""
    import simgame_build as B
    old = {"spread": -3.0, "total": 45.0, "market": {"home": 0.55}, "league_pace": 99.8, "home_ml": -150,
           "teams": {"BOS": {"qb": "A Passer", "b2b": False,
                             "players": {"A": {"min": 34.0, "pts": 20.0, "stl": 0.9}, "B": {"min": 20.0}},
                             "lines": [["F1", "F2", "F3"], ["F4", "F5", "F6"]]}},
           "proj": {"BOS": {"A": {"pts": 20.0}}}, "td": {"BOS": {"A": 0.30}}}
    gone = object()

    def edit(path, value):
        new = json.loads(json.dumps(old))
        *head, last = path.split("/")
        d = new
        for k in head:
            d = d[int(k)] if isinstance(d, list) else d[k]
        if value is gone:
            del d[last]
        elif isinstance(d, list):
            d[int(last)] = value
        else:
            d[last] = value
        return B.changed(old, new)
    # drift: nothing the page would show
    assert edit("spread", -3.25) == "" and edit("total", 45.4) == "" and edit("market/home", 0.57) == ""
    assert edit("league_pace", 101.5) == "" and edit("teams/BOS/players/A/pts", 21.9) == ""
    assert edit("teams/BOS/players/A/stl", 0.94) == "" and edit("td/BOS/A", 0.34) == ""
    assert edit("home_ml", -170) == "" and edit("proj/BOS/A/reb", 5.0) == ""      # a market priced since
    # a change: played again at once
    assert edit("spread", -3.5) == "spread" and edit("total", 44.5) == "total"
    assert edit("market/home", 0.58) == "market/home"
    assert edit("teams/BOS/players/A/pts", 22.5) == "teams/BOS/players/A/pts"
    assert edit("teams/BOS/players/B", gone) == "teams/BOS/players/B"               # a player out
    assert edit("teams/BOS/qb", "B Passer") == "teams/BOS/qb" and edit("teams/BOS/b2b", True) == "teams/BOS/b2b"
    assert edit("teams/BOS/lines/1/0", "F7") == "teams/BOS/lines/1/0" and edit("td/BOS/A", 0.36) == "td/BOS/A"
    assert B.changed({"x": float("nan")}, {"x": float("nan")}) == ""
    assert B.changed({"lineup": [{"spray": [1, 2]}]}, {"lineup": [{"spray": [3]}]}) == ""
    # why a game is played before the drift is
    base, key, b2 = "a" * 40, "a" * 40 + "-legs1", "b" * 40
    have = {"key": key, "version": 4, "trials": 400, "picks_seen": [["A", "pts", "over"]]}
    pick = {"player": "A", "market": "pts", "side": "Over", "line": 20.5}
    drifted, moved = json.loads(json.dumps(old)), json.loads(json.dumps(old))
    drifted["league_pace"], moved["spread"] = 100.4, -4.0
    assert B.need(None, key, base, old, [], 4, 400, None) == "new"
    assert B.need(have, key, base, old, [pick], 4, 400, None) == ""
    assert B.need(have, key, base, old, [pick, {"player": "B", "market": "reb", "side": "under"}], 4, 400,
                  None) == "picks"
    assert B.need(have, b2 + "-abc123-legs1", b2, drifted, [pick], 4, 400, old) == "posted"
    assert B.need(have, b2 + "-legs1", b2, drifted, [pick], 5, 400, old) == "engine"
    assert B.need(have, b2 + "-legs1", b2, drifted, [pick], 4, 400, None) == "unread"
    assert B.need(have, b2 + "-legs1", b2, moved, [pick], 4, 400, old) == "spread"
    assert B.need(have, b2 + "-legs1", b2, drifted, [pick], 4, 400, old) == ""
    # a file from before picks_seen: the picks it counted stand for them
    older = {"key": key, "version": 4, "trials": 400, "props": [{"player": "A", "market": "pts", "side": "over"}]}
    assert B.need(older, key, base, old, [pick], 4, 400, None) == ""
    # the order: the unplayed soonest first, then the changed soonest first, then drift oldest file first, then a
    # game under way
    rows = [(2, "2099-01-01T23:00Z", "2099-01-01T05:00:00", 0, "drift"), (0, "2099-01-02T01:00Z", "", 1, "new"),
            (1, "2099-01-01T23:30Z", "", 2, "spread"), (3, "2099-01-01T20:00Z", "", 3, "under way"),
            (2, "2099-01-01T22:00Z", "2099-01-01T06:00:00", 4, "drift"), (0, "", "", 5, "new")]
    assert [r[3] for r in B.order(rows)] == [1, 5, 2, 0, 4, 3]
    # the tiers (2026-12-02: a pass played two college games again for their markets while 53 had no file): a game
    # with no file, its parlays just posted or a forced pass first; any other change after them, but with them in its
    # last call (the last sim before the start is the one graded)
    far, near = 6 * 3600, B.LAST_CALL_S - 60
    assert [B.tier_of(w, far) for w in ("new", "posted", "forced", "spread", "market", "picks", "engine")] == \
        [0, 0, 0, 1, 1, 1, 1]
    assert [B.tier_of(w, near) for w in ("spread", "market", "picks")] == [0, 0, 0]
    assert B.tier_of("market", None) == 1 and B.tier_of("new", None) == 0
    now = dt.datetime(2099, 1, 1, 18, 0, tzinfo=dt.timezone.utc)
    assert B._to_start_s("2099-01-01T19:30Z", now) == 5400 and B._to_start_s("", now) is None
    assert B._age_s("2099-01-01T12:00:00", dt.datetime(2099, 1, 1, 13, 30)) == 5400
    assert B._age_s(None) == float("inf")
    assert (B.DRIFT_S, B.DRIFT_FAR_S, B.DAY_S, B.LAST_CALL_S, B.CHANGE_REL) == (5400, 21600, 86400, 7200, 0.10)
    assert "held" in SB.STATE_KEYS and "why" in SB.STATE_KEYS


def _nfl_log_rows(code: str) -> list:
    t = _team(code)
    rows = []
    for w in range(1, 9):
        gid = f"g{w}{code}"
        rows += [("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "pass_att", 34.0),
                 ("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "rush_att", 3.0),
                 ("nfl", 2026, str(w), gid, t["qb"], code, "OPP", "QB", 1, "rush_yds", 15.0),
                 ("nfl", 2026, str(w), gid, t["kicker"], code, "OPP", "K", 1, "fg_att", 2.0),
                 ("nfl", 2026, str(w), gid, t["kicker"], code, "OPP", "K", 1, "fg_made", 2.0)]
        for name, v in t["receivers"].items():
            rows += [("nfl", 2026, str(w), gid, name, code, "OPP", t["positions"].get(name, "WR"), 1, m, x)
                     for m, x in (("targets", 34 * v["share"]), ("receptions", 34 * v["share"] * v["catch"]),
                                  ("rec_yds", 34 * v["share"] * v["catch"] * v["ypc"]))]
        for name, v in t["rushers"].items():
            if name == t["qb"]:
                continue
            rows += [("nfl", 2026, str(w), gid, name, code, "OPP", "RB", 1, "rush_att", 26 * v["share"]),
                     ("nfl", 2026, str(w), gid, name, code, "OPP", "RB", 1, "rush_yds", 26 * v["share"] * v["ypr"])]
    return rows


def test_a_pass_plays_the_unplayed_and_the_changed_first_and_holds_what_only_drifted():
    """2026-12-02 (simgame_build.order), end to end: a drifted game is held while its file is young; the new games
    are played first, soonest first, then a moved line; the drifted game is played once its file has stood DRIFT_S;
    and one of our picks posting plays a game again whatever its inputs did (picks are no part of its key)."""
    import tempfile
    import sqlite3
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        conn = sqlite3.connect(dbp)
        conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT,"
                     " player TEXT, team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
        for code in ("HOM", "AWY", "HO2", "AW2", "HO3", "AW3", "HO4", "AW4"):
            conn.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", _nfl_log_rows(code))
        conn.commit()
        conn.close()

        def game(away, home, kick, spread=-3.0):
            return {"home": home, "away": away, "spread": spread, "total": 45.0, "date": "2099-01-01",
                    "kickoff": kick}
        board = {"games": [game("AWY", "HOM", "13:00"), game("AW2", "HO2", "16:25")]}
        bp, out, state = Path(d) / "board.json", Path(d) / "built", Path(d) / "state.json"
        bp.write_text(json.dumps(board))
        # each game played with one short round of calibration: the order is what is held here, not the game
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simgame as S\n"
                "real = S.run\n"
                "S.run = lambda inputs, **kw: real(inputs, **dict(kw, cal_rounds=1, cal_trials=100))\n"
                "import simgame_build as B\n"
                "B.DRIFT_S = B.DRIFT_FAR_S = %s\n"
                "sys.exit(B.main(['--board', %r, '--out', %r, '--trials', '300', '--state', %r]))\n")

        def run(drift_s=5400):
            src = code % (str(ROOT), str(dbp), drift_s, str(bp), str(out), str(state))
            r = subprocess.run([sys.executable, "-c", src], capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
            return r.stdout, json.loads(state.read_text())

        def order_of(said):
            return [x.split(" ")[0] for x in said.split("played (")[1].split(")")[0].split(", ")]
        said, noted = run()
        assert "2 game(s) played" in said and noted["why"] == {"new": 2}, said
        # the home side's receivers gain a yard in a hundred (drift); the second game's line moves a point and a half;
        # two new games, one before every other
        c = sqlite3.connect(dbp)
        c.execute("UPDATE player_game_logs SET value = value * 1.01 WHERE team = 'HOM' AND market = 'rec_yds'")
        c.commit()
        c.close()
        board["games"][1]["spread"] = -4.5
        board["games"] += [game("AW3", "HO3", "20:00"), game("AW4", "HO4", "10:00")]
        bp.write_text(json.dumps(board))
        said, noted = run()
        # the two new games first (soonest first), then the moved line: these games are years from their last call
        assert order_of(said) == ["AW4@HO4", "AW3@HO3", "AW2@HO2"] and "1 held" in said, said
        assert noted["held"] == 1 and noted["why"] == {"new": 2, "spread": 1} and noted["new"] == 2, noted
        # its file has stood DRIFT_S (DRIFT_FAR_S: these games are years out): played, after the rest
        said, noted = run(drift_s=0)
        assert order_of(said) == ["AWY@HOM"] and noted["why"] == {"drift": 1} and noted["held"] == 0, said
        # one of our picks posts on it: played again to count it
        board["most_likely"] = [{"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "side": "over",
                                 "line": 4.5}]
        bp.write_text(json.dumps(board))
        said, noted = run()
        assert order_of(said) == ["AWY@HOM"] and noted["why"] == {"picks": 1}, said
        doc = json.loads((out / "nfl_sim_2099-01-01_AWY_HOM.json").read_text())
        assert doc["picks_seen"] == [["HOM Receiver 1", "receptions", "over"]]
        assert [p["player"] for p in doc["props"]] == ["HOM Receiver 1"]
        said, noted = run()
        assert "0 game(s) played" in said and noted["kept"] == 4 and noted["held"] == 0, said


def test_the_heartbeat_says_what_the_last_pass_did():
    launch = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert '"simgame": _simgame_public(),' in launch and '"simgame_cfb": _simgame_public("cfb"),' in launch
    assert '"simgame_nhl": _simgame_public("nhl"),' in launch and '"simgame_nba": _simgame_public("nba"),' in launch
    body = launch[launch.index("def _simgame_public("):launch.index("def _cfb_copies_public(")]
    assert "STATE_KEYS" in body and "except Exception" in body
    build = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert "state = args.state or (None if args.out else SB.state_path(league))" in build


def test_the_sim_games_page_is_its_own_tab_and_the_game_page_opens_it():
    # Ethan, 2026-12-01: "the simulation page will be its own separate page, the tab menu that you can select, and
    # there'll be a list of every game that you can simulate ... a button to take you to the sim page"
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert "${simOn ? simButtonHTML(g) : \"\"}" in det and "mountSimGame" not in det
    assert 'href="#sim/${escapeAttr(state.sport)}/${escapeAttr(slug)}"' in det
    assert 'simOn ? ["gp-sec-sim", "Sim game"] : null' in det
    # the button sits first among the sections, ahead of the lines and the report
    i = det.index("${simOn ? simButtonHTML(g) : \"\"}")
    assert i < det.index('<div class="gp-row" id="gp-sec-lines">') < det.index("    ${reportHTML}")
    app = (ROOT / "web" / "js" / "app.js").read_text()
    assert 'function renderSim(...a) { return roomCall(renderSim, "renderSim", "js/simgame.js", "css/simgame.css", a); }' in app
    assert '"bestparlays", "sim", "futures"' in app, "Sim Games is a view of its own"
    assert app.count('if (h.startsWith("sim/")) { openSim(decodeURIComponent(h.slice(4))); return; }') == 2
    assert 'writeDetail(`#sim/${state.simGame.split("/").map(encodeURIComponent).join("/")}`);' in app
    assert 'function openSim(id) { state.simGame = String(id || ""); switchView("sim"); }' in app
    # 14 December 2026: the parlays left the More sheet for the tab bar, so Over / Under follows Report Picks.
    assert '"view:reportpicks", "view:props", "view:sim"' in app, "the phone's More sheet carries it"
    # every league without a simulator yet keeps the row, quiet, and says why on it
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    for lg in ("polymarket", "fantasy"):
        line = next(x for x in hv.splitlines() if x.strip().startswith(f"{lg}:") or f" {lg}: [" in x)
        assert '"sim"' in line, (lg, line)
    assert "  nfl: [], mlb: [" in hv, "the NFL hides nothing: its Sim Games page is open"
    assert "  cfb: []," in hv, "college football's Sim Games page is open too (2026-12-02)"
    assert '  nhl: ["weather"],' in hv, "and the NHL's (2026-12-02; its Long Shots opened 2026-12-07)"
    assert '  nba: ["weather"],' in hv, "and the NBA's (2026-12-02)"
    assert '  cbb: ["longshots", "weather"],' in hv, "and college basketball's (2026-12-02)"
    assert '  ufc: ["reportpicks", "bestparlays", "props", "futures", "injuries", "weather", "race"],' in hv, \
        "and the UFC's (2026-12-02)"
    assert '  nfl: [], mlb: ["race"],' in hv, "and MLB's (2026-12-02)"
    assert '  wnba: ["longshots", "futures", "weather", "race"],' in hv, "and the WNBA's (2026-12-02)"
    why = app[app.index("const HIDDEN_WHY = {"):app.index("\n};", app.index("const HIDDEN_WHY = {"))]
    assert why.count("sim: SIM_WHY") == 2 and "  cfb: {}," in why
    html = (ROOT / "web" / "index.html").read_text()
    assert 'data-view="sim" id="sim-tab"' in html and 'id="view-sim"' in html and 'id="sim-body"' in html
    from engine import routes
    assert routes.resolve("/sim")["hash"] == "sim"
    r = routes.resolve("/sim/zzz-yyy-0101")
    assert r["kind"] == "sim" and r["canonical"].endswith("/sim/zzz-yyy-0101")
    sw = (ROOT / "web" / "sw.js").read_text()
    assert '"/js/simgame.js", "/css/simgame.css"' in sw


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def _js(node, prog, **kw):
    """Run a node program from a file: the page's script with it is past what one command-line argument may carry
    (128 KB on Linux, 2026-12-02), so `node -e` stopped starting."""
    import os
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(prog)
    try:
        return subprocess.run([node, fh.name], **kw)
    finally:
        os.unlink(fh.name)


def test_the_game_in_brief_tells_the_final_the_go_ahead_score_and_the_leaders():
    """2026-12-02 (js/simgame.js recapOf): the game shown told in a few sentences, closed until opened (it tells the
    ending): the final, the score that put the winner ahead for good with the hole it came back from, and the game's
    leaders off its own box score."""
    import tempfile
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = _run()
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    # q, clock, clock after, side, down, distance, yard line, kind, yards, a, b, flags, home, away, chance
    TD, GOOD = 1, 128
    come = [[1, 600, 580, 0, 1, 10, 70, 1, 30, 0, 1, TD, 0, 6, 500],
            [1, 580, 580, 0, 0, 0, 0, 8, 0, 2, -1, GOOD, 0, 7, 500],
            [2, 300, 280, 0, 4, 5, 28, 6, 45, 2, -1, GOOD, 0, 10, 500],
            [3, 400, 380, 1, 1, 10, 12, 0, 12, 3, -1, TD, 6, 10, 500],
            [3, 380, 380, 1, 0, 0, 0, 8, 0, 4, -1, GOOD, 7, 10, 500],
            [4, 200, 185, 1, 2, 7, 22, 1, 22, 5, 6, TD, 13, 10, 500],
            [4, 185, 185, 1, 0, 0, 0, 8, 0, 4, -1, GOOD, 14, 10, 500]]
    wire = [[1, 520, 480, 1, 4, 3, 22, 6, 40, 4, -1, GOOD, 3, 0, 500],
            [2, 100, 60, 1, 1, 10, 5, 0, 5, 3, -1, TD, 9, 0, 500],
            [2, 60, 60, 1, 0, 0, 0, 8, 0, 4, -1, GOOD, 10, 0, 500],
            [4, 30, 0, 0, 4, 9, 30, 6, 48, 2, -1, GOOD, 10, 3, 500]]
    roster = [["Away Passer", 0, "QB"], ["Away Receiver", 0, "WR"], ["Away Kicker", 0, "K"], ["Home Back", 1, "RB"],
              ["Home Kicker", 1, "K"], ["Home Passer", 1, "QB"], ["Home Receiver", 1, "WR"]]
    fake = {"away": "AWY", "home": "HOM", "roster": roster}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test; T.setLeague('nfl');\n"
            "const f = I.fake, sim = I.sim, g = sim.replays.typical;\n"
            "const box = window.QBSim.boxThrough(g.plays, g.plays.length - 1);\n"
            "let qb = null; box.forEach((s, i) => { if (s.pa >= 10 && (!qb || s.py > qb[1].py)) qb = [i, s]; });\n"
            "process.stdout.write(JSON.stringify({\n"
            "  come: T.recapOf(f, {away: 10, home: 14, ot: false, plays: I.come}),\n"
            "  wire: T.recapOf(f, {away: 3, home: 10, ot: false, plays: I.wire}),\n"
            "  tie: T.recapOf(f, {away: 17, home: 17, ot: true, plays: I.come}),\n"
            "  none: T.recapOf(f, {away: 3, home: 10, plays: []}),\n"
            "  real: T.recapOf(sim, g), finals: [g.away, g.home], qb: qb && [sim.roster[qb[0]][0], qb[1].py]}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        r = subprocess.run([node, str(pf)], input=json.dumps({"fake": fake, "come": come, "wire": wire, "sim": out}),
                           capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["come"].startswith(
        "<p>HOM beat AWY 14–10. HOM came back from 10 points down and went ahead for good on Home Passer’s 22-yard "
        "touchdown pass to Home Receiver with 3:05 left in the fourth quarter."), got["come"]
    assert got["wire"].startswith(
        "<p>HOM beat AWY 10–3. HOM scored first, on Home Kicker’s 40-yard field goal with 8:00 left in the first "
        "quarter, and never gave up the lead."), got["wire"]
    assert got["tie"].startswith("<p>AWY and HOM played to a 17–17 tie through overtime."), got["tie"]
    assert got["none"] == ""
    # the engine's own typical game: its final, and its passer's yards as its box score counts them
    away, home = got["finals"]
    hi, lo = max(away, home), min(away, home)
    real = got["real"]
    assert f"{hi}–{lo}" in real and ("beat" in real or "tie" in real), real
    if got["qb"]:
        assert f"{got['qb'][0]} (" in real and f"threw for {got['qb'][1]} yards" in real, real
    # one is "a" or "an", every line says its yards
    assert " one touchdown" not in real and " one interception" not in real and "ran for " in real, real
    assert all(part.split(" for ", 1)[1].split(" ")[1].startswith("yards") for part in real.split("; ")
               if " ran for " in part or " caught " in part), real
    assert ('<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>${recap}'
            '</details>') in js


def test_a_pick_page_shows_the_sims_count_and_the_game_that_fits_it():
    """2026-12-02 (js/simgame.js pickSims; Ethan, beside DET ML −245: "when u click on a money line ... it shows why the
    outcome of the sim that makes the most sense and matches the money line"). On a game pick's page the file says how
    often the pick came in (its own win, cover and over counts) and which game shown fits it: the typical game for the
    favourite's moneyline, the upset for the underdog's, the first shown game a spread or a total comes in in; the link
    opens that game on its kind, and the section says the count follows the market's number."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    sim = _run()
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    fav = sim["home"] if sim["p_home_win"] >= 0.5 else sim["away"]
    dog = sim["away"] if fav == sim["home"] else sim["home"]
    rows = {"fav_ml": {"bet_type": "moneyline", "team": fav, "away": sim["away"], "home": sim["home"], "odds": -245,
                       "kind": "game", "model_prob": 0.68},
            "dog_ml": {"bet_type": "moneyline", "team": dog, "away": sim["away"], "home": sim["home"], "odds": 200},
            "spread": {"bet_type": "spread", "team": sim["home"], "line": sim["spread"], "away": sim["away"],
                       "home": sim["home"]},
            "over": {"bet_type": "total", "side": "Over", "line": sim["total"], "away": sim["away"],
                     "home": sim["home"]},
            "alt_under": {"bet_type": "total", "side": "Under", "line": float(sim["total"]) + 7.0, "away": sim["away"],
                          "home": sim["home"]},
            "team_total": {"bet_type": "team_total", "team": sim["home"], "side": "Over", "line": 20.5,
                           "away": sim["away"], "home": sim["home"]},
            "prop": {"market": "pass_yds", "player": "Home Passer", "away": sim["away"], "home": sim["home"]}}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test; T.setLeague('nfl');\n"
            "const out = {};\n"
            "for (const [k, b] of Object.entries(I.rows)) {\n"
            "  const t = T.pickTermsOf(b, I.sim);\n"
            "  const kind = T.fitKind(t, I.sim);\n"
            "  out[k] = { t, share: T.pickShare(t, I.sim), kind,\n"
            "    html: t ? T.pickSimsHTML(b, I.sim, t, kind, 'RECAP', 'nfl', 'awy-hom-1207') : '' };\n"
            "}\n"
            "out.hist = T.pickShare({ kind: 'total', over: true, line: 3.5 },\n"
            "  { total_hist: [3, 10, 20, 30, 25, 12] });\n"
            "out.buckets = T.pickShare({ kind: 'total', over: true, line: 43.5 },\n"
            "  { total_hist: [[42, 30], [45, 30]] });\n"
            "out.split = T.winSplit({ kind: 'win', isHome: true }, { margin_hist: [1, 1, 2, 3, 2] }, 'nhl');\n"
            "process.stdout.write(JSON.stringify(out));")
    r = _js(node, prog, input=json.dumps({"sim": sim, "rows": rows}), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    got = json.loads(r.stdout)
    n = sim["trials"]
    # a moneyline's count is the file's own: a side's own wins off its margins (football's p_home_win counts a tie
    # as half a home win), the same count the favourite's typical game and the underdog's upset are one of
    mh, mid = sim["margin_hist"], (len(sim["margin_hist"]) - 1) // 2
    home_w, ties = sum(mh[mid + 1:]), mh[mid]
    fav_w = home_w if fav == sim["home"] else n - home_w - ties
    assert abs(fav_w / n - ((sim["p_home_win"] if fav == sim["home"] else 1 - sim["p_home_win"])
                            - sim["p_tie"] / 2)) < 6e-5, (fav_w, sim["p_home_win"], sim["p_tie"])
    assert abs(got["fav_ml"]["share"]["p"] - fav_w / n) < 1e-9 and got["fav_ml"]["kind"] == "typical"
    assert abs(got["dog_ml"]["share"]["p"] - (n - fav_w - ties) / n) < 1e-9
    assert abs(got["fav_ml"]["share"]["push"] - ties / n) < 1e-9
    assert got["dog_ml"]["kind"] == ("upset" if "upset" in sim["replays"] else ""), got["dog_ml"]["kind"]
    html = got["fav_ml"]["html"]
    flat = " ".join(html.split())
    assert f"{fav} won {fav_w:,} of the {n:,} simulated games." in html, flat[:400]
    assert f"one of {fav}’s {int(sim['replays']['typical']['share'] * n + 0.5):,} wins" in html
    assert int(sim["replays"]["typical"]["share"] * n + 0.5) == fav_w, "the count and the typical game's agree"
    assert "our chance 68%" in html and "needs 71% to break even" in html
    assert "the typical game" in html and "#sim/nfl/awy-hom-1207/typical" in html and "RECAP" in html
    assert "follows the market’s number rather than checking it" in flat
    typ = sim["replays"]["typical"]
    assert f"<b>{sim['away']}</b> {typ['away']}" in html and f"{typ['home']} <b>{sim['home']}</b>" in html
    # a spread off the file's margins: at the game's own line, the file's own cover count
    sp = got["spread"]
    assert abs(sp["share"]["p"] - sim["p_home_cover"]) < 6e-5 and abs(sp["share"]["push"] - sim["p_push"]) < 6e-5
    if sp["kind"]:
        g = sim["replays"][sp["kind"]]
        assert g["home"] - g["away"] + sim["spread"] > 0, sp
    # the game's total at its own line is the file's own over count; another line is read off the totals, about
    assert abs(got["over"]["share"]["p"] - sim["p_over"]) < 1e-9 and got["over"]["share"]["about"] is False
    alt = got["alt_under"]["share"]
    assert alt["about"] is True and alt["p"] > got["over"]["share"]["p"] - 0.5
    if got["over"]["kind"]:
        g = sim["replays"][got["over"]["kind"]]
        assert g["home"] + g["away"] > sim["total"]
    # one side's own total has no count in the file: the section says what the sims averaged instead
    assert got["team_total"]["share"] is None and "scoring" in got["team_total"]["html"]
    # a player's prop is not a game pick
    assert got["prop"]["t"] is None and got["prop"]["html"] == ""
    # a total's own count (the NHL's, MLB's: each total kept) and football's three-point buckets, read evenly
    assert abs(got["hist"]["p"] - (25 + 12) / 100) < 1e-9 and got["hist"]["about"] is False
    assert abs(got["buckets"]["p"] - 40 / 60) < 1e-9 and got["buckets"]["about"] is True
    # the moneyline's split, the NHL's "by 2 or more": margins -2..2 kept 1, 1, 2, 3, 2 → home by 2 or more: 2,
    # by 1: 3, lost: 1 + 1, tied: 2
    s = got["split"]
    assert (s["big"], s["close"], s["lose"], s["tie"], s["by"]) == (2, 3, 2, 2, 2), s


def test_a_link_to_a_kind_of_game_opens_on_it():
    """2026-12-02: "#sim/<league>/<game>/<kind>" (a pick page's link to the game that fits its pick) starts every
    league's viewer on that kind; a kind the file has not got, or none, opens the typical game, as before."""
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert "START_KIND = parts.length >= 3 && /^[a-z]+$/.test(parts[parts.length - 1]) ? parts.pop() : \"\";" in js
    assert "(have.dataset.kind || \"\") === START_KIND" in js
    assert "startKind, urlKind: () => START_KIND" in js
    for name in ("simcourt", "simrink", "simdiamond", "simfight"):
        src = (ROOT / "web" / "js" / f"{name}.js").read_text()
        assert 'const want = KIT && KIT.startKind ? KIT.startKind(sim) : "typical";' in src, name
        assert "stateFor(sim, \"typical\"" not in src, name
    assert "pickSims(simsEl, b, state.sport)" in (ROOT / "web" / "js" / "detail.js").read_text()


def test_a_reader_follows_a_player_through_the_game():
    """2026-12-02: a row of the live box panel follows its man (js/simgame.js renderBox, wire), and "Next touch" jumps
    to his next play: his carry, his throw or the sack he took, a ball thrown to him, his kick (touchOf). Played on
    the engine's own typical game: every one of the followed passer's touches is a play the box counts for him."""
    import tempfile
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = _run()
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test; T.setLeague('nfl');\n"
            "const g = sim.replays.typical, plays = g.plays;\n"
            "const qb = sim.players.filter((p) => p.side === 1 && p.pos === 'QB')[0].i;\n"
            "const box = {innerHTML: ''};\n"
            "const st = {el: {querySelector: (q) => (q === '#sg-box' ? box : null)}, sim, game: g, brand: ['#111', '#222'],\n"
            "  follow: qb, i: plays.length - 1};\n"
            "T.renderBox(st, plays.length - 1);\n"
            "const touches = plays.filter((r) => T.touchOf(r, qb));\n"
            "const final = window.QBSim.boxThrough(plays, plays.length - 1).get(qb) || {};\n"
            "process.stdout.write(JSON.stringify({html: box.innerHTML, qb, n: touches.length,\n"
            "  none: plays.filter((r) => T.touchOf(r, null)).length, final}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        r = subprocess.run([node, str(pf)], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    html, qb = got["html"], got["qb"]
    # each row follows its man; the followed one is marked and pressed
    assert f'data-sg-follow="{qb}"' in html and 'role="button" tabindex="0"' in html
    assert ('sg-bx-row on" data-sg-follow="%d"' % qb in html) or ('sg-bx-row td on" data-sg-follow="%d"' % qb in html)
    assert 'aria-pressed="true"' in html and html.count('aria-pressed="true"') <= 2, "only the followed man's rows"
    # his touches: every throw and every carry the box counts for him, and more (the sacks he took); none unfollowed
    f = got["final"]
    assert got["n"] >= (f.get("pa") or 0) + (f.get("ra") or 0) > 0, (got["n"], f)
    assert got["none"] == 0
    src = js[js.index("function wire("):js.index("function zoomLabel(")]
    assert 'else if (a === "touch") jumpTo(st, (r) => touchOf(r, st.follow));' in src
    assert 'data-sg="touch" title="Jump to his next touch" hidden>Next touch</button>' in js


def test_the_page_counts_the_box_and_names_the_file_as_the_engine_does():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = _run()
    g = out["replays"]["typical"]
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    prog = ("global.window = {}; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const g = sim.replays.typical;\n"
            "const box = window.QBSim.boxThrough(g.plays, g.plays.length - 1);\n"
            "const words = g.plays.map((r, i) => window.QBSim.words(sim, r, g.plays[i + 1]).text);\n"
            "process.stdout.write(JSON.stringify({box: [...box.entries()], file: window.QBSim.fileFor({date: '2026-12-07', away: 'GB', home: 'DET'}), words}));")
    r = _js(node, prog, input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["file"] == SB.file_name({"date": "2026-12-07", "away": "GB", "home": "DET"})
    keys = {"pa": S.PA, "pc": S.PC, "py": S.PY, "ptd": S.PTD, "pint": S.PINT, "ra": S.RA, "ry": S.RY, "rtd": S.RTD,
            "tg": S.TG, "rec": S.REC, "recy": S.RECY, "rectd": S.RECTD, "fgm": S.FGM, "fga": S.FGA, "xpm": S.XPM, "sk": S.SK}
    dkeys = {"solo": "solo", "ast": "ast", "dsk": "sacks", "tfl": "tfl", "pd": "pd", "qbh": "qb_hits", "dint": "int",
             "ff": "ff", "dtd": "td"}
    page, dpage = {}, {}
    for p, s in got["box"]:
        line, dline = [0] * S.NS, [0] * len(S.DEF_STATS)
        for k, v in s.items():
            if k in keys:
                line[keys[k]] = v
            elif k in dkeys:
                dline[S.DEF_STATS.index(dkeys[k])] = v
        if any(line):
            page[int(p)] = line
        if any(dline):
            dpage[int(p)] = dline
    assert page == {int(p): v for p, v in g["box"].items()}
    # the defenders' credits, counted off the plays, are the engine's own (credit_defense)
    assert dpage and dpage == {int(p): v for p, v in g["dbox"].items()}
    longs = [(s.get("rl"), s.get("recl")) for _p, s in got["box"]]
    assert any(r is not None for r, _ in longs) and any(c is not None for _, c in longs)
    # every play has words, and the touchdowns say so
    assert all(w for w, r in zip(got["words"], g["plays"]) if r[7] != S.MARK or r[8] in (S.M_FINAL, S.M_HALF))
    assert any("TOUCHDOWN" in w or "TD" in w for w in got["words"])


def test_the_defence_is_credited_by_its_own_shares():
    out = _run()
    ro = out["roster"]
    defs = {i: r for i, r in enumerate(ro) if r[2] == "DEF"}
    assert len(defs) == 10 and out["defense"][0] and out["defense"][1]
    tackles, picks, sacks, covers = {}, 0, 0, 0
    for g in out["replays"].values():
        for r in g["plays"]:
            k, fl, t1, t2 = r[7], r[11], r[S.T1], r[S.T2]
            d = 1 - r[3]
            if k in (S.RUN, S.PASS) and not fl & S.F_TD and r[9] >= 0:
                assert t1 in defs and ro[t1][1] == d, r
                assert t2 == -1 or (t2 in defs and t2 != t1 and ro[t2][1] == d), r
            elif k == S.SACKED:
                assert t1 in defs and ro[t1][1] == d
                sacks += 1
            elif k == S.INTERCEPTED:
                assert t1 in defs and ro[t1][1] == d
                picks += 1
            elif k in (S.KICKOFF, S.PUNT):
                # a return is stopped by the kicking side's cover (r[3] kicked), never a kick that was not run back
                if t1 != -1:
                    assert fl & S.F_RET and not fl & S.F_TD and t1 in defs and ro[t1][1] == r[3], r
                    covers += 1
                assert t2 == -1 or (t1 != -1 and t2 in defs and t2 != t1 and ro[t2][1] == r[3]), r
            else:
                assert t1 == -1 or k == S.INC, r
        for p, line in g["dbox"].items():
            tackles[ro[int(p)][0]] = tackles.get(ro[int(p)][0], 0) + line[0] + line[1]
    assert sacks and picks is not None and covers
    # the busiest tackler by his rate is the busiest in the games, the one with the fewest the least
    for code in ("AWY", "HOM"):
        assert tackles[f"{code} Linebacker"] > tackles[f"{code} Tackle"], tackles
    # each sack and pick in the box is a play's, and no defender who is out is on the field
    for g in out["replays"].values():
        n_sk = sum(1 for r in g["plays"] if r[7] == S.SACKED)
        n_int = sum(1 for r in g["plays"] if r[7] == S.INTERCEPTED)
        assert sum(v[S.DEF_STATS.index("sacks")] for v in g["dbox"].values()) == n_sk
        assert sum(v[S.DEF_STATS.index("int")] for v in g["dbox"].values()) == n_int


def test_a_defender_who_is_out_or_has_not_played_lately_is_left_off():
    logs = {"games": [], "defenders": {"Kept Man": {"tk": 5.0, "solo": 3.0, "sk": 0.5, "int": 0.0, "pd": 0.2, "tfl": 0.4,
                                                    "qbh": 0.6, "ff": 0.0, "recent": True},
                                       "Hurt Man": {"tk": 7.0, "solo": 4.0, "sk": 0.0, "int": 0.2, "pd": 0.6, "tfl": 0.1,
                                                    "qbh": 0.0, "ff": 0.0, "recent": True},
                                       "Gone Man": {"tk": 9.0, "solo": 6.0, "sk": 0.0, "int": 0.0, "pd": 0.0, "tfl": 0.0,
                                                    "qbh": 0.0, "ff": 0.0, "recent": False}}}
    games = [(2026, w, {"HOM Quarterback": {"pass_att": 33.0, "pass_yds": 240.0, "rush_att": 3.0, "rush_yds": 12.0},
                        "HOM Back": {"rush_att": 18.0, "rush_yds": 80.0, "targets": 3.0, "receptions": 2.0, "rec_yds": 14.0},
                        "HOM Receiver 1": {"targets": 9.0, "receptions": 6.0, "rec_yds": 80.0}}) for w in range(1, 7)]
    logs["games"] = games
    t = SB.team_inputs("HOM", logs, {}, {SB._norm("Hurt Man")})
    if t is None:
        print("      (skipped: no profile from this fixture)")
        return
    assert set(t["defenders"]) == {"Kept Man"}, t["defenders"]


def test_the_drive_ribbon_starts_at_the_drive_s_first_snap():
    """The field's ribbon runs from where the drive began: its first snap is the same side's, every row
    between is that side's snap, a timeout or the turn of a quarter, and the row before it is not."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = _run()
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    prog = ("global.window = {}; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const res = {};\n"
            "for (const [k, g] of Object.entries(sim.replays))\n"
            "  res[k] = g.plays.map((r, i) => window.QBSim._test.driveStart(g.plays, i));\n"
            "process.stdout.write(JSON.stringify(res));")
    r = _js(node, prog, input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    snaps = (S.RUN, S.PASS, S.INC, S.SACKED, S.KNEEL, S.SPIKE, S.PENALTY)
    passing = lambda row: row[7] == S.TIMEOUT or (row[7] == S.MARK and row[8] in (S.M_TWO_MIN, S.M_QUARTER))
    same_drive = lambda row, pos: row[7] in snaps and row[3] == pos and not row[11] & S.F_TURN
    checked = 0
    for kind, g in out["replays"].items():
        plays = g["plays"]
        for i, row in enumerate(plays):
            if row[7] not in snaps + (S.INTERCEPTED,):
                continue
            j, pos = got[kind][i], row[3]
            assert 0 <= j <= i and plays[j][3] == pos, (kind, i, j)
            assert j == i or plays[j][7] in snaps, (kind, i, j)
            assert all(passing(plays[m]) or same_drive(plays[m], pos) for m in range(j + 1, i)), (kind, i, j)
            b = j - 1
            while b >= 0 and passing(plays[b]):
                b -= 1
            assert b < 0 or not same_drive(plays[b], pos), (kind, i, j, b)
            checked += 1
    assert checked > 300


def test_in_a_browser_the_viewer_plays_the_game():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    out = _run(parlays=_TICKETS)
    body = json.dumps(out)
    index_body = json.dumps({"league": "nfl", "games": [{"file": "nfl_sim_2026-12-07_AWY_HOM.json", "away": "AWY",
                                                         "home": "HOM", "median": out["median"],
                                                         "p_home_win": out["p_home_win"]}]})
    srv, port = rendercheck._serve()
    errs = []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for width in (1280, 390):
                    ctx = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block")
                    page = ctx.new_page()
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/board/nfl_sim_*.json",
                               lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                    page.route("**/api/board/nfl_simindex.json",
                               lambda r: r.fulfill(status=200, content_type="application/json", body=index_body))
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');}catch(e){}")
                    page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load")
                    page.wait_for_function("typeof loadRoom === 'function'", timeout=15000)
                    page.evaluate("""() => { const d = document.createElement('div'); d.id = 'sim-under-test';
                        document.body.prepend(d);
                        return loadRoom('js/simgame.js', 'css/simgame.css').then(() =>
                          window.QBSim.mount(d, {game: {home: 'HOM', away: 'AWY', date: '2026-12-07'}, slug: 't'})); }""")
                    page.wait_for_selector("#sim-under-test .sg canvas", timeout=15000)
                    # clicked in the page: the app's own shell sits over a div added at the top of the body
                    page.evaluate("document.querySelector('#sim-under-test #sg-start').click()")
                    page.wait_for_timeout(1200)
                    tick = page.inner_text("#sim-under-test #sg-ticker")
                    assert tick.strip(), "the ticker says the play"
                    page.evaluate("document.querySelector('#sim-under-test [data-sg=\"final\"]').click()")
                    page.wait_for_timeout(300)
                    board = page.inner_text("#sim-under-test #sg-board")
                    assert "FINAL" in board, board
                    g = out["replays"]["typical"]
                    assert str(g["home"]) in board and str(g["away"]) in board, board
                    assert "PASS" in page.inner_text("#sim-under-test #sg-box")
                    said = page.inner_text("#sim-under-test .sg-said")
                    assert "Three-leg parlay 1" in said and "Two-leg parlay 1" in said, said
                    # a phone starts on the ball, a wide screen on the whole field, and the button switches them
                    zoom = "document.querySelector('#sim-under-test [data-sg=\"zoom\"]')"
                    label = page.evaluate(f"{zoom}.textContent")
                    assert label == ("Whole field" if width < 600 else "Follow the ball"), (width, label)
                    shot = "document.querySelector('#sim-under-test #sg-canvas').toDataURL()"
                    before = page.evaluate(shot)
                    page.evaluate(f"{zoom}.click()")
                    pressed = page.evaluate(f"{zoom}.getAttribute('aria-pressed')")
                    assert pressed == ("false" if width < 600 else "true"), (width, pressed)
                    assert page.evaluate(shot) != before, "the camera changes the picture"
                    # THE SIM GAMES PAGE: the board's game is listed, with what the games said, and opens its own page
                    listed = page.evaluate("""async () => {
                        state.sport = 'nfl';
                        state.data = Object.assign({}, state.data || {}, {games: [{home: 'HOM', away: 'AWY',
                          date: '2026-12-07', kickoff: '13:00', favorite: 'HOM', spread: 3, total: 45.5}]});
                        state.simGame = '';
                        await renderSim();
                        await new Promise((r) => setTimeout(r, 500));
                        const b = document.getElementById('sim-body'), a = b.querySelector('.sgl-card');
                        return {href: a && a.getAttribute('href'), said: (b.querySelector('.sgl-sim') || {}).textContent || ''};
                    }""")
                    assert listed["href"] == "#sim/nfl/awy-hom-1207", listed
                    assert "Our final" in listed["said"] and f"HOM {out['median']['home']}" in listed["said"], listed
                    opened = page.evaluate("""async () => {
                        state.simGame = 'awy-hom-1207';
                        await renderSim();
                        await new Promise((r) => setTimeout(r, 800));
                        const b = document.getElementById('sim-body');
                        return {head: (b.querySelector('.sgp-head') || {}).textContent || '',
                                viewer: !!b.querySelector('#sgp-viewer .sg canvas'),
                                titled: !!b.querySelector('#sgp-viewer .section-title')};
                    }""")
                    assert opened["viewer"] and "at" in opened["head"] and not opened["titled"], opened
                    # 2026-12-02 (Ethan's screenshot): the page's viewer is built bare, with no heading, and each kind's
                    # tab rebuilt it under the heading it read back off the page: every tab threw and drew nothing
                    switched = page.evaluate("""async () => {
                        const b = document.getElementById('sim-body');
                        const tabs = [...b.querySelectorAll('#sgp-viewer [data-sg-kind]')];
                        const tab = tabs.find((t) => t.getAttribute('data-sg-kind') !== 'typical');
                        if (!tab) return {kind: null, tabs: tabs.length};
                        const kind = tab.getAttribute('data-sg-kind');
                        tab.click();
                        await new Promise((r) => setTimeout(r, 300));
                        const on = b.querySelector('#sgp-viewer .sg-kind.on');
                        return {kind, on: on && on.getAttribute('data-sg-kind'),
                                titled: !!b.querySelector('#sgp-viewer .section-title')};
                    }""")
                    assert switched["kind"] and switched["on"] == switched["kind"] and not switched["titled"], switched
                    # no sideways scroll on a phone
                    wide = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                    assert wide <= 1, (width, wide)
                    # and a reader without a subscription is told what it holds
                    page.evaluate("""() => { const d = document.createElement('div'); d.id = 'sim-locked';
                        document.body.prepend(d); window.QBSim.mount(d, {game: {home: 'HOM', away: 'AWY', date: '2026-12-07'}, locked: true}); }""")
                    assert "subscription" in page.inner_text("#sim-locked")
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert not errs, errs



def test_the_kicks_play_in_the_game_s_wind():
    """2026-12-02 (engine/simgame.kick_weather, weather_of): measured on ten NFL seasons of kicks, held out by season, a
    field goal's chance falls with the wind and its length and an extra point's with the wind; the range shrinks with
    the chance; under a roof or with no forecast the kicks are the league's. Cold, rain and snow are not used."""
    lg = S.rules("nfl")
    assert S.kick_weather(lg, None) == (lg["xp"], lg["fg_max"], lg["fg_late"], 0.0)
    calm, windy = S.kick_weather(lg, 2), S.kick_weather(lg, 25)
    assert calm[0] > lg["xp"] > windy[0] and calm[3] > 0 > windy[3]
    assert calm[1:3] == (lg["fg_max"], lg["fg_late"]), "calm air never stretches the range past the league's"
    assert windy[1] < lg["fg_max"] and windy[2] < lg["fg_late"] and windy[1] >= 45, windy
    # a 50-yard try in 25 mph against usual air: the measured slope, its length in tens of yards over ten
    a, b, c = lg["fg"]
    p = lambda z: 1 / (1 + 2.718281828 ** -z)  # noqa: E731
    z50 = a - b * 50 + c * 2500
    usual, there = p(z50), p(z50 + windy[3] * 50)
    assert abs((there - usual) - (p(z50 + S.KICK_WIND * (25 - S.KICK_WIND_MEAN) * 5 / 10) - usual)) < 1e-9
    assert 0.08 < usual - there < 0.2, (usual, there)
    assert (S.KICK_WIND, S.KICK_WIND_MEAN, S.XP_WIND, S.XP_WIND_MEAN) == (-0.0546, 5.63, -0.2837, 5.53)
    # what the file and the page read: a roof, a forecast, nothing
    assert S.weather_of({"dome": True, "wind_mph": 30}) == {"dome": True}
    assert S.weather_of({"temp_f": 30, "wind_mph": 22, "precip_chance": 0.8, "snow": True, "rain": True}) == \
        {"temp_f": 30.0, "wind_mph": 22.0, "precip_chance": 0.8, "snow": True, "rain": False}
    assert S.weather_of(None) is None and S.weather_of({"temp_f": "x", "wind_mph": 3}) is None
    # a game played in a gale: the file says so, and it plays (the kicks' tuple unpacks)
    w = {"temp_f": 28, "wind_mph": 25, "precip_chance": 0.8, "rain": False, "snow": True}
    out = S.run(dict(_inputs(), weather=w), trials=200, date="2026-12-07", cal_rounds=1, cal_trials=200)
    assert out["weather"] == S.weather_of(w) and out["replays"]["typical"]["plays"]
    assert S.run(_inputs(), trials=200, date="2026-12-07", cal_rounds=1, cal_trials=200)["weather"] is None


def test_the_sims_take_the_board_s_weather_step():
    """2026-12-02 (engine/simgame.board_weather; Ethan: "heavy rain, it could be a low scoring, higher run type of
    game"): every throw is caught at the board's completions factor and the designed runs move by its backs' carries
    factor, each at the forecast's chance (engine/weather: rain x0.917 and x1.069, a forecast's wind its range's cut);
    the extra runs come in for dropbacks, the snaps the same, and the passer's attempts are pulled to that much less."""
    from engine import weather as W
    rain = {"temp_f": 44, "wind_mph": 6, "precip_chance": 0.8, "rain": True, "snow": False}
    c, r = S.board_weather(S.weather_of(rain))
    cut = W.WIND_FORECAST[("pass_cmp", "QB")]["4-7"]
    assert abs(c - cut * W.at_chance(W.RAIN[("pass_cmp", "QB")], 0.8)) < 1e-9, c
    assert abs(r - W.at_chance(W.RAIN[("rush_att", "RB")], 0.8)) < 1e-9 and r > 1.05, r
    # a roof, no forecast, a dry gale (catches only), snow (its wind only: the board measures nothing else on these),
    # a chance under the board's floor (dry)
    assert S.board_weather({"dome": True}) == (1.0, 1.0) and S.board_weather(None) == (1.0, 1.0)
    gale = S.board_weather(S.weather_of({"temp_f": 39, "wind_mph": 26, "precip_chance": 0.1}))
    assert gale == (W.WIND_FORECAST[("pass_cmp", "QB")]["13+"], 1.0), gale
    snow = S.board_weather(S.weather_of({"temp_f": 27, "wind_mph": 14, "precip_chance": 0.85, "snow": True}))
    # snow's catches since 15 December 2026: a passer's snow is his receivers' (engine/weather.SNOW_PASSER), on top
    # of its wind; the backs' carries still move nothing in snow
    assert abs(snow[0] - gale[0] * W.at_chance(W.SNOW_PASSER[("pass_cmp", "QB")], 0.85)) < 1e-9 and snow[1] == 1.0, snow
    assert S.board_weather(S.weather_of({"temp_f": 60, "wind_mph": 2, "precip_chance": 0.2}))[1] == 1.0
    # the match: designed runs in for dropbacks, the snaps the same; the passer's attempts pulled to that much less
    dry, wet = S.Match(_inputs()), S.Match(dict(_inputs(), weather=rain))
    assert (dry.catch_wx, dry.run_wx, dry.pass_wx) == (1.0, 1.0, [1.0, 1.0])
    for o in (0, 1):
        assert wet.drop_target[o] < dry.drop_target[o] and wet.box_target[o] < dry.box_target[o]
        assert 0.94 < wet.pass_wx[o] < 1.0, wet.pass_wx
        assert wet.lean[o] < dry.lean[o]
    # each throw's catch: its odds against at the factor (the pack the game loop reads; no routes here)
    rodd_dry, rodd_wet = dry.pack()[7][0][0], wet.pack()[7][0][0]
    assert rodd_wet > rodd_dry, (rodd_dry, rodd_wet)
    out = S.run(dict(_inputs(), weather=rain), trials=200, date="2026-12-07", cal_rounds=1, cal_trials=200)
    assert out["weather_play"] == [round(c, 3), round(r, 3)]
    assert S.run(dict(_inputs(), weather={"dome": True}), trials=200, date="2026-12-07", cal_rounds=1,
                 cal_trials=200)["weather_play"] is None


def test_the_board_s_forecast_becomes_the_sim_s_weather():
    """2026-12-02 (engine/simgameboard.weather_input): the NFL board's kickoff forecast and the college board's (which
    carries no rain or snow flag) as the sim plays them: rain or snow at the boards' own 60% (snow at or below
    freezing), a roof as a roof, and the NFL's mild-day prior (not measured) as no forecast at all."""
    nfl = {"dome": False, "temp_f": 41.2, "wind_mph": 17.6, "wind_dir": "NW", "rain": True, "snow": False,
           "measured": True, "precip_chance": 0.81, "forecast": True}
    assert SB.weather_input(nfl) == {"temp_f": 41, "wind_mph": 18, "precip_chance": 0.81, "rain": True, "snow": False}
    assert SB.weather_input(dict(nfl, measured=False)) is None, "the prior is no forecast"
    assert SB.weather_input({"dome": True}) == {"dome": True}
    college = {"temp_f": 30, "wind_mph": 9, "wind_dir": "N", "precip_chance": 0.7}
    assert SB.weather_input(college) == {"temp_f": 30, "wind_mph": 9, "precip_chance": 0.7, "rain": False, "snow": True}
    assert SB.weather_input(dict(college, temp_f=45))["rain"] is True
    assert SB.weather_input(dict(college, precip_chance=0.4)) == {"temp_f": 30, "wind_mph": 9, "precip_chance": 0.4,
                                                                    "rain": False, "snow": False}
    assert SB.weather_input(None) is None and SB.weather_input({"temp_f": 50}) is None
    # the board's game row carries it into the slate, the slate into the inputs
    board = {"games": [{"home": "HOM", "away": "AWY", "spread": -3, "total": 44, "date": "2099-01-01",
                        "kickoff": "13:00", "weather": nfl}]}
    g = SB.board_games(board)[0]
    assert g["weather"] == SB.weather_input(nfl)
    src = (ROOT / "engine" / "simgameboard.py").read_text(encoding="utf-8")
    assert 'doc["weather"] = dict(game["weather"])' in src


def test_the_page_names_who_the_sims_play_without_and_through_a_tag():
    """2026-12-02 (engine/simgameboard.injury_note, simgame_build): off the board's own injury rows for the game (an
    NFL or college game's scan, a basketball or hockey game's tape), the men the sims leave out (out, doubtful, injured
    reserve) and the listed men they play (questionable, day-to-day, active after the inactives)."""
    raw = {"scan": {"injuries": [
        {"team": "HOM", "player": "Home Star", "status": "OUT"},
        {"team": "HOM", "player": "Home Hurt", "status": "IR"},
        {"team": "AWY", "player": "Away Maybe", "status": "QUESTIONABLE"},
        {"team": "AWY", "player": "Away Cleared", "status": "QUESTIONABLE", "cleared": "2099-01-01T11:30"},
        {"team": "AWY", "player": "Away Benched", "status": "QUESTIONABLE"},
        {"team": "HOM", "player": "Home Star", "status": "OUT"}]}}
    roster = [["Away Maybe", 0, "WR"], ["Away Cleared", 0, "RB"], ["Home QB", 1, "QB"]]
    note = SB.injury_note(raw, roster, ("AWY", "HOM"))
    assert note["out"] == [["Home Star", "HOM", "out"], ["Home Hurt", "HOM", "ir"]], note
    # a listed man the game does not play (not in its roster) is not said to be in it
    assert note["in"] == [["Away Maybe", "AWY", "questionable"], ["Away Cleared", "AWY", "active"]], note
    tape = {"tape": {"HOM": {"injuries": [{"player": "Big Man", "status": "Out"},
                                          {"player": "Guard Two", "status": "Day-To-Day"}]},
                     "AWY": {"injuries": [{"player": "Wing Three", "status": "Probable"}]}}}
    roster = [["Guard Two", 1, "G", "2"], ["Wing Three", 0, "F", "3"]]
    note = SB.injury_note(tape, roster, ("AWY", "HOM"))
    assert note == {"out": [["Big Man", "HOM", "out"]],
                    "in": [["Guard Two", "HOM", "day-to-day"], ["Wing Three", "AWY", "probable"]]}, note
    assert SB.injury_note(None, roster, ("AWY", "HOM")) == {"out": [], "in": []}
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'doc["injuries"] = SB.injury_note(raw_game(board, g), doc.get("roster"), (g["away"], g["home"]),' in src
    import simgame_build as B
    board = {"games": [{"home": "HOM", "away": "AWY", "date": "2099-01-01", "scan": raw["scan"]},
                       {"home": "HOM", "away": "AWY", "date": "2099-01-08"}]}
    assert B.raw_game(board, {"home": "HOM", "away": "AWY", "date": "2099-01-01"}) is board["games"][0]
    assert B.raw_game(board, {"home": "X", "away": "Y"}) == {"home": "X", "away": "Y"}


def test_a_forecast_moving_by_the_hour_does_not_play_the_game_again():
    """2026-12-02 (simgame_build.changed, WEATHER_MOVE): the game is played again for its weather when the wind moves
    5 mph, the temperature 10°F or the chance of rain a quarter, or rain or snow comes or goes."""
    import simgame_build as B
    base = {"spread": -3, "weather": {"temp_f": 40, "wind_mph": 12, "precip_chance": 0.3, "rain": False,
                                      "snow": False}}

    def w(**k):
        d = dict(base["weather"])
        d.update(k)
        return dict(base, weather=d)
    assert [B.changed(base, w(wind_mph=15)), B.changed(base, w(temp_f=48)), B.changed(base, w(precip_chance=0.5))] \
        == ["", "", ""]
    assert [B.changed(base, w(wind_mph=17)), B.changed(base, w(temp_f=30)), B.changed(base, w(precip_chance=0.6)),
            B.changed(base, w(rain=True))] == ["weather/wind_mph", "weather/temp_f", "weather/precip_chance",
                                               "weather/rain"]
    assert B.changed({"spread": -3}, base) == "weather", "a forecast new since the file plays it again"


def test_the_page_draws_the_weather_and_names_the_injuries():
    """2026-12-02 (js/simgame.js wxWords, turfOf, startWeather, conditionsNote): the field's tag and turf by the
    forecast (snow whitens it, rain darkens it, a roof or no forecast leaves it), and above the game, before it starts,
    who is out and who plays through a tag, the warning that injuries change, and the weather the kicks play in."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const T = window.QBSim._test;\n"
            "const g = { home: 'HOM', away: 'AWY', state: 'pre', date: '2099-01-01' };\n"
            "const W = { temp_f: 28, wind_mph: 21, precip_chance: 0.8, snow: true, rain: false };\n"
            "const doc = { injuries: { out: [['Home Hurt', 'HOM', 'ir']],\n"
            "  in: [['Away Maybe', 'AWY', 'questionable']] }, weather: W, weather_play: [0.954, 1] };\n"
            "T.setLeague('nfl');\n"
            "const nfl = T.conditionsNote(doc, g);\n"
            "const played = T.conditionsNote(doc, Object.assign({}, g, { state: 'in', date: '2020-01-01' }));\n"
            "T.setLeague('nba');\n"
            "const nba = T.conditionsNote({ injuries: { out: [], in: [] }, weather: W }, g);\n"
            "process.stdout.write(JSON.stringify({ nfl, played, nba, old: T.conditionsNote({}, g),\n"
            "  words: [T.wxWords(W), T.wxWords({ temp_f: 41, wind_mph: 18, precip_chance: 0.7, rain: true }),\n"
            "    T.wxWords({ temp_f: 55, wind_mph: 6, precip_chance: 0.3 }), T.wxWords({ dome: true })],\n"
            "  turf: [T.turfOf({ snow: true }).key, T.turfOf({ rain: true }).key,\n"
            "    T.turfOf({ dome: true, snow: true }).key, T.turfOf(null).key, T.turfOf(null).light],\n"
            "  play: [T.wxPlayWords([0.891, 1.055]), T.wxPlayWords([0.997, 1]), T.wxPlayWords(null)],\n"
            "  tags: [T.wxTagOf({ temp_f: 44, wind_mph: 16, precip_chance: 0.8 }), T.wxTagOf({ temp_f: 28, wind_mph: 5,\n"
            "    precip_chance: 0.7 }), T.wxTagOf({ temp_f: 50, wind_mph: 22, precip_chance: 0.1 }),\n"
            "    T.wxTagOf({ dome: true }), T.wxTagOf({ measured: false, temp_f: 40, wind_mph: 30, rain: true }),\n"
            "    T.wxTagOf({ temp_f: 60, wind_mph: 6, precip_chance: 0.3 }), T.wxTagOf(null)] }));")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        r = subprocess.run([node, str(pf)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    nfl = " ".join(got["nfl"].split())
    assert "<b>Not in these sims:</b> Home Hurt (HOM, injured reserve)." in nfl, nfl
    assert "<b>In them though listed:</b> Away Maybe (AWY, questionable)." in nfl
    assert "Injuries can change until the clubs confirm who plays (NFL inactives come out 90 minutes before" \
        " kickoff)" in nfl
    assert "the game is played again when one goes in or out" in nfl
    assert "<b>Weather:</b> Snow likely (80%) · 28°F · wind 21 mph. Every kick plays in that wind" in nfl
    assert "teams try fewer long ones); every throw is caught 5% less often than on a dry, calm day (the board’s own" \
        " weather step: ten NFL seasons, at the forecast’s chance); the line sets the score" in nfl, nfl
    # what the board's weather step did, said in percents; nothing under one percent
    assert got["play"] == ["; every throw is caught 11% less often than on a dry, calm day and the teams run 6% more,"
                           " in place of throws, for as many snaps (the board’s own weather step: ten NFL seasons, at"
                           " the forecast’s chance)", "", ""], got["play"]
    assert got["played"] == "", "a game under way has no warning"
    nba = " ".join(got["nba"].split())
    assert "Injuries can change until the clubs confirm who plays;" in nba and "Weather" not in nba, nba
    assert "Injuries can change" in got["old"], "a file played before the lists still carries the warning"
    assert got["words"] == ["Snow likely (80%) · 28°F · wind 21 mph", "Rain likely (70%) · 41°F · wind 18 mph",
                            "55°F · wind 6 mph · 30% chance of rain", "Indoors"]
    assert got["turf"] == ["snow", "rain", "dry", "dry", "#34873d"]
    # a football game's forecast on its list card, read as the sims read it (60% chance, 32°F, a wind from 12 mph)
    assert got["tags"] == ["Rain likely · wind 16 mph", "Snow likely", "Wind 22 mph", "", "", "", ""], got["tags"]
    assert '<span class="sgl-wx">${esc(wx)}</span>' in js
    # the overlay on the field, its tag, the animation started with every build, the note's slot on the page
    assert '<canvas class="sg-wx" aria-hidden="true"></canvas>' in js and 'class="sg-wx-tag"' in js
    assert "startWeather(st);\n    if (st.playing) loop(st);" in js
    assert '<div id="sgp-conditions"></div>' in js and 'cond.innerHTML = conditionsNote(doc, g);' in js
    assert "if (!still && cv.isConnected) st.wxRaf = requestAnimationFrame(frame);" in js, "still for reduced motion"

if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    if fails:
        print(f"{fails} test(s) failed.")
        sys.exit(1)
    print(f"{len(tests)} tests passed.")
