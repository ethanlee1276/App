"""College basketball's Sim Game (engine/simcourt by college's rules, engine/simcourtboard ``league="cbb"``,
simgame_build --league cbb, engine/simrecord, web/js/simcourt.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that and added everything
we've talked about, then I want you to move on to every other sport ... we want this feature added for every single
sport."

What is held here:
  * college's game: two halves of twenty minutes, five-minute overtimes only after a tie, five on the floor all game,
    the points its players' and its makes'; a man's fifth foul sits him for good;
  * the free throws college gives: nothing for a defensive foul away from the shot until a half's seventh team foul,
    the one-and-one from the seventh (a second shot only if the first goes in), two shots from the tenth, and a
    half's fouls running on into overtime;
  * the same seed plays the same game, and a page's replay is the game the 10,000 counted;
  * a college game plays to its market, each man his minutes, and the file says its league and its rules;
  * the board reader: the game minute a college shot came in (two halves), a man's floor over forty minutes, the
    tape's pace (said per 48 in every league) as a forty-minute game's possessions, college's logs and shot table;
  * the build plays a college board into the members' folder (its own files, index, record and counts);
  * the record grades a college game off its day;
  * the page reads college's clock, fouls and bonus, counts the box as the engine does, and the tab and the game
    page's button are open for college basketball.

Run directly: `python3 tests/test_sim_college_basketball.py`
"""
import gzip
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simcourt as C  # noqa: E402
from engine import simcourtboard as CB  # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as REC  # noqa: E402

RU = C.NCAA
# a school's thirteen by role: (slot, position, starter, minutes tonight, usage scale); nine deep
ROSTER = (("PG", "G", True, 33.0, 1.2), ("SG", "G", True, 32.0, 1.05), ("SF", "F", True, 30.0, 0.95),
          ("PF", "F", True, 28.0, 0.9), ("C", "C", True, 26.0, 0.9), ("G6", "G", False, 20.0, 1.0),
          ("F7", "F", False, 16.0, 0.9), ("C8", "C", False, 11.0, 0.85), ("G9", "G", False, 4.0, 0.85),
          ("F10", "F", False, 0.0, 0.8), ("G11", "G", False, 0.0, 0.8), ("F12", "F", False, 0.0, 0.8),
          ("C13", "C", False, 0.0, 0.8))


def _team(code):
    """A school as engine/simcourtboard hands it over (league "cbb"): each man's minutes tonight, his rates a minute
    and his zones, at college's own rates; the pace a forty-minute game's."""
    players = {}
    for k, (slot, pos, starter, mins, use) in enumerate(ROSTER):
        lg = RU.pos_rate[pos]
        zt = [round(200 * use * m) for m in RU.pos_zone[pos]]
        zm = [round(t * RU.zfg[z] * RU.pos_zfg[pos][z]) for z, t in enumerate(zt)]
        players[f"{code} {slot}"] = {"pos": pos, "num": k, "min": mins, "starter": starter, "minutes": 400.0,
                                     "fga": lg["fga"] * use, "fta": lg["fta"] * use, "tov": lg["tov"] * use,
                                     "ast": lg["ast"], "oreb": lg["oreb"], "dreb": lg["dreb"], "stl": lg["stl"],
                                     "blk": lg["blk"], "ftm": 29.0, "ftas": 40.0, "zones": zt, "zmade": zm}
    return {"players": players, "pace": 68.5, "proj": {}}


def _inputs(p_home=0.7, p_over=0.5, total=145.5, spread=-6.5):
    return {"league": "cbb", "home": "HOM", "away": "AWY", "date": "2026-12-06", "spread": spread, "total": total,
            "market": {"p_home": p_home, "p_over": p_over, "p_cover": None},
            "teams": {"HOM": _team("HOM"), "AWY": _team("AWY")}}


def _games(n=1500):
    """``n`` college games, each with its box and its record."""
    m = C.Match(_inputs())
    M = m.pack()
    out = []
    for i in range(n):
        st = [0] * (len(m.players) * C.NS)
        rec = []
        res = C.play(random.Random(i).random, M, st, rec)
        out.append((res, st, rec))
    return m, out


def _line(m, st, o, s):
    return sum(st[p * C.NS + s] for p in m.side_players[o])


def test_college_plays_two_halves_and_overtime_only_after_a_tie():
    m, games = _games()
    assert m.rules is RU and m.league == "cbb" and RU.reg == 2400.0
    ot = 0
    for res, st, rec in games:
        a, h, ots, ra, rh = res[0], res[1], res[2], res[4], res[5]
        assert a != h, "no game ends level"
        starts = {r[1]: r[0] for r in rec if r[2] == C.START}
        ends = {r[1]: r[0] for r in rec if r[2] == C.END}
        assert abs(ends[1] - 1200.0) < 1e-6 and abs(ends[2] - 2400.0) < 1e-6, "two halves of twenty minutes"
        assert 3 not in starts or ots, "a third period only as overtime"
        length = 2400.0 + C.OT_LEN * ots
        for o in (0, 1):
            assert abs(_line(m, st, o, C.MIN) - 5 * length) < 1e-6, "five on the floor, every second"
            assert _line(m, st, o, C.PTS) == (a, h)[o]
            fgm, tpm, ftm = (_line(m, st, o, s) for s in (C.FGM, C.TPM, C.FTM))
            assert 2 * (fgm - tpm) + 3 * tpm + ftm == (a, h)[o], "the makes are the points"
            for p in m.side_players[o]:
                assert st[p * C.NS + C.PF] <= RU.foul_out, "five fouls and out"
        if ots:
            ot += 1
            assert ra == rh, "overtime only after a tie at the end of regulation"
            for per in range(3, 3 + ots):
                assert abs(ends[per] - starts[per] - C.OT_LEN) < 1e-6, "an overtime is five minutes"
        else:
            assert (ra, rh) == (a, h)
        assert (res[6], res[7]) == (res[8], res[9]), "college's first half is its first period"
    assert 0.015 < ot / len(games) < 0.10, ot / len(games)


def test_a_man_s_fifth_foul_sits_him_for_good():
    m, games = _games()
    seen = 0
    for res, st, rec in games:
        pf, out = {}, set()
        for r in rec:
            if r[2] == C.FOUL and r[4] >= 0:
                pf[r[4]] = pf.get(r[4], 0) + 1
                if pf[r[4]] == 5:
                    out.add(r[4])
                    seen += 1
            elif r[2] == C.CHANGE:
                assert not out & set(r[14]), "a man with five fouls is never back on the floor"
    assert seen > 0, "some men foul out"


def test_the_one_and_one_and_the_double_bonus():
    m, games = _games()
    trips = {"side_out": 0, "one_and_one_made": 0, "one_and_one_missed": 0, "double": 0, "into_ot": 0}
    for res, st, rec in games:
        for j, r in enumerate(rec):
            if r[2] != C.FOUL or r[6] not in (C.PERSONAL_F, C.LOOSE_F, C.TAKE_F):
                continue
            q, per = r[3], r[1]
            # a half's team fouls (the offensive one is no team foul); overtime's run on from the second half's
            half = (lambda x: x[1] == per) if per <= 2 else (lambda x: x[1] >= 2)
            before = sum(1 for x in rec[:j] if x[2] == C.FOUL and x[3] == q and half(x) and x[6] != C.OFFENSIVE_F)
            nx = rec[j + 1] if j + 1 < len(rec) else None
            shoots = nx is not None and nx[2] == C.FT and nx[6] == 1
            if before < 6:
                assert not shoots, ("no shots before a half's seventh team foul", per, before)
                trips["side_out"] += 1
                continue
            assert shoots and nx[4] == r[5], ("the man fouled shoots from the seventh", per, before)
            if per > 2:
                trips["into_ot"] += 1
            if before >= 9:
                assert nx[14] == 2 and rec[j + 2][2] == C.FT and rec[j + 2][6] == 2, "two shots from the tenth"
                trips["double"] += 1
            elif nx[7]:
                assert nx[14] == 2 and rec[j + 2][2] == C.FT and rec[j + 2][6] == 2, "the front end made: a second"
                trips["one_and_one_made"] += 1
            else:
                assert nx[14] == 1, "the front end missed: no second shot"
                assert not (rec[j + 2][2] == C.FT and rec[j + 2][4] == nx[4]), "and none follows"
                trips["one_and_one_missed"] += 1
    assert all(trips.values()), trips


def test_the_same_seed_plays_the_same_game_and_a_replay_is_its_game():
    m = C.Match(_inputs())
    M = m.pack()
    a = [0] * (len(m.players) * C.NS)
    b = [0] * (len(m.players) * C.NS)
    assert C.play(C._rng_for(7, 3).random, M, a) == C.play(C._rng_for(7, 3).random, M, b) and a == b
    base = C.base_seed(m.home, m.away, "2026-12-06")
    runs = C.simulate(m, 150, base)
    for i in range(150):
        g = C.replay(m, base, i)
        assert (g["away"], g["home"]) == (runs.away[i], runs.home[i]), ("a replay is the game it replays", i)
        for (p, s), arr in runs.lines.items():
            if s != C.MIN:
                assert (g["box"].get(str(p)) or [0] * C.NS)[s] == arr[i], (i, p, s)


def test_a_college_game_plays_to_its_market_and_each_man_his_minutes():
    out = C.run(_inputs(), trials=2000, date="2026-12-06", cal_trials=500)
    assert out["league"] == "cbb" and out["rules"] == {"periods": 2, "period": 1200.0, "ot": C.OT_LEN,
                                                       "foul_out": 5, "bonus": 6, "double": 9}
    assert "first_quarter" not in out, "college plays halves"
    assert abs(out["p_home_win"] - 0.7) < 0.05, out["p_home_win"]
    assert abs(out["p_over"] - 0.5) < 0.06, out["p_over"]
    assert 125 < out["points"]["away"] + out["points"]["home"] < 170
    for p in out["players"]:
        if p["target_min"] >= 4:
            got = p["lines"]["min"]["mean"]
            assert abs(got - p["target_min"]) < 3.2, (p["name"], got, p["target_min"])
        assert p["lines"]["min"]["p90"] <= 45.0, "nobody plays past forty and an overtime"
    for kind, g in out["replays"].items():
        assert max(r[1] for r in g["plays"]) <= 2 + g["ot"], kind
        # every try on college's floor: a three from 21 feet 7 and out, a two inside the arc
        for r in g["plays"]:
            if len(r) >= 15 and r[2] == C.SHOT and not r[13] & C.F_HEAVE:
                d = (r[9] ** 2 + r[10] ** 2) ** 0.5 / 10.0
                assert d >= 21.0 if r[6] >= C.C3 else d <= 24.0, (kind, r)


def test_the_nba_game_is_untouched_by_college_s_rules():
    m = C.Match(dict(_inputs(), league="nba", total=228.5))
    assert m.rules is C.NBA and m.league == "nba" and C.NBA.reg == 2880.0 and C.NBA.foul_out == 6
    assert C.Match(dict(_inputs(), league=None)).rules is C.NBA, "no league said: the NBA's"
    assert C.NBA.seg_share == C.SEG_SHARE and C.NBA.double is None and C.NBA.periods == 4


def test_the_board_reads_college_s_clock_floor_and_pace():
    assert CB.minute_of(1, "20:00", "cbb") == 0 and CB.minute_of(1, "0:30", "cbb") == 19
    assert CB.minute_of(2, "19:30", "cbb") == 20 and CB.minute_of(2, "0:01", "cbb") == 39
    assert CB.minute_of(3, "3:00", "cbb") == 40, "any overtime is the fortieth"
    assert CB.minute_of(2, "11:30") == 12, "the NBA's quarters unchanged"
    at = [0] * 41
    for k in range(0, 8):
        at[k] = 10
    cv = CB.curve_of(at, 10, 30.0, 40)
    assert len(cv) == 40 and cv[20] == 0.0 and cv[3] > 0.9
    # the tape's pace is said per 48 in every league (engine/nba/teams): a forty-minute game's is 40/48 of it
    game = {"home": "HOM", "away": "AWY", "tape": {"HOM": {"pace": 82.2}}}
    t = CB.team_inputs("HOM", game, {"HOM": {}}, {}, set(), "cbb")
    assert abs(t["pace"] - 68.5) < 1e-9
    assert CB.team_inputs("HOM", game, {"HOM": {}}, {}, set())["pace"] == 82.2, "the NBA's as it is"
    board = {"games": [{"nba_tape": {"sides": {c: {"pace": 81.6} for c in "ABCD"}}}]}
    assert CB.league_pace(board, "cbb") == 68.0 and CB.league_pace(board) == 81.6
    out = CB.out_players({"tape": {}}, {"sports": {"cbb": [{"player": "HOM PG", "status": "Out"}],
                                                   "nba": [{"player": "HOM SG", "status": "Out"}]}}, "cbb")
    assert SB._norm("HOM PG") in out and SB._norm("HOM SG") not in out, "college's own injury report"


def _logs_and_shots(teams=("HOM", "AWY"), games=10, season=2098):
    """Both schools' players over ``games`` games: their logs (sport 'cbb') and their tries (cbb_shots), halves."""
    rng = random.Random(5)
    logs, shots = [], []
    zone_xy = {"ra": (0.0, 10.0), "paint": (30.0, 80.0), "mid": (120.0, 120.0), "corner3": (220.0, 20.0),
               "above3": (0.0, 240.0)}
    for code in teams:
        for k in range(games):
            day = f"{season}-12-{20 - k:02d}"
            for slot, pos, starter, mins, use in ROSTER:
                name = f"{code} {slot}"
                if mins <= 0:
                    continue
                gid = f"{code}{k}"
                played = mins + rng.uniform(-2, 2)
                fga = max(1, int(0.33 * use * played * rng.uniform(0.8, 1.2)))
                vals = {"min": round(played, 1), "pts": 0.0, "fga": float(fga), "fgm": 0.0, "fg3a": 0.0, "fta": 2.0,
                        "ftm": 1.0, "reb": 8.0 if pos == "C" else 3.0, "oreb": 1.0,
                        "ast": 4.0 if pos == "G" else 1.0, "stl": 1.0, "blk": 1.5 if pos == "C" else 0.0, "tov": 1.0,
                        "fg3m": 0.0}
                for a in range(fga):
                    zone = ("ra", "paint", "mid", "corner3", "above3")[(a + k) % 5]
                    made = int(rng.random() < 0.44)
                    three = zone in ("corner3", "above3")
                    vals["fgm"] += made
                    vals["pts"] += made * (3 if three else 2)
                    vals["fg3a"] += three
                    vals["fg3m"] += made * three
                    x, y = zone_xy[zone]
                    per = 1 + a % 2
                    shots.append((gid, len(shots), season, day, 0, name, code, "OPP", 1, per, f"{19 - a % 18}:00",
                                  "3pt" if three else "2pt", made, "", "", 0.0, x, y, zone, "", "", 0, ""))
                vals["pts"] += vals["ftm"]
                logs += [("cbb", season, day, gid, name, code, "OPP", "S" if starter else "B", 1, mk, float(v))
                         for mk, v in vals.items()]
    return logs, shots


def _fill(conn, logs, shots):
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES (?,?,?,?,?,?,?,?,?,?,?)", logs)
    conn.executemany("INSERT INTO cbb_shots (game_id, action, season, date, person_id, player, team, opponent, home, "
                     "period, clock, kind, made, shot, descriptor, distance, x, y, zone, area, assist, blocked, quals)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", shots)
    conn.commit()


def test_each_college_player_s_rates_zones_and_floor_are_his_own():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        conn = D.connect(str(Path(d) / "b.db"))
        _fill(conn, *_logs_and_shots())
        rates = CB.player_rates(conn, ["HOM", "AWY"], (2097, 2098), league="cbb")
        nba = CB.player_rates(conn, ["HOM", "AWY"], (2097, 2098))
        conn.close()
    assert not nba["HOM"], "college's logs are not the NBA's"
    hom = rates["HOM"]
    pg = hom["HOM PG"]
    assert pg["games"] == 10 and pg["starter"] and not hom["HOM G6"]["starter"]
    assert abs(pg["min"] - 33.0) < 2.5 and pg["pos"] == "G" and hom["HOM C"]["pos"] == "C"
    assert sum(pg["zones"]) > 60 and len(pg["curve"]) == 40 and pg["curve_n"] > 60
    # his first try of a game came at 19:00 of the first half (the minute 1), his second at 18:00 of the second
    # (the game's minute 22): the second half's read into the second twenty minutes
    assert pg["curve"][1] > 0.0 and pg["curve"][22] > 0.0
    inp = CB.game_inputs({"home": "HOM", "away": "AWY", "date": "2098-12-21", "spread": -3.5, "total": 141.5,
                          "market": {"p_home": 0.6}, "tape": {"HOM": {"pace": 84.0}}}, {"games": []}, rates,
                         {"HOM": {"HOM PG": {"min": 35.0, "pts": 17.5}}}, {SB._norm("HOM C8")}, "cbb")
    assert inp["league"] == "cbb" and "HOM C8" not in inp["teams"]["HOM"]["players"]
    assert inp["teams"]["HOM"]["pace"] == 70.0 and inp["teams"]["HOM"]["players"]["HOM PG"]["min"] == 35.0


def test_the_build_plays_a_college_board_into_the_members_folder():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "b.db"
        conn = D.connect(str(dbp))
        _fill(conn, *_logs_and_shots())
        conn.close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -5.5, "total": 143.5, "home_ml": -240,
                            "away_ml": 195, "date": "2099-01-01", "kickoff": "2099-01-02T00:00Z",
                            "live": {"state": "scheduled"}, "crowd": {"books": 0.69},
                            "nba_tape": {"sides": {"HOM": {"pace": 82.0}, "AWY": {"pace": 80.0}}}},
                           # a school whose box scores we do not hold: the game cannot be played, and the index says
                           # so (the page says why instead of promising it soon)
                           {"home": "HOM", "away": "ZZZ", "spread": -25.5, "total": 140.5, "date": "2099-01-03",
                            "kickoff": "2099-01-04T00:00Z", "live": {"state": "scheduled"}}],
                 "recommendations": [{"team": "HOM", "player": "HOM PG", "market": "pts", "projection": 16.5,
                                      "proj_minutes": 34.0, "side": "over", "line": 14.5, "hit_prob": 0.6,
                                      "recommended": True}]}
        bp = Path(d) / "cbb.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simcourt as C\n"
                "run = C.run\n"
                "C.run = lambda *a, **k: run(*a, **dict(k, cal_trials=200))\n"
                "import simgame_build\n"
                # a budget used up before the slate is read (the box's: a 311 s read, a 300 s budget) still plays
                # the pass's first game (simgame_build.spent)
                "sys.exit(simgame_build.main(['--league', 'cbb', '--board', %r, '--out', %r, '--trials', '300',"
                " '--state', %r, '--budget', '0']))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Sim Game (college basketball): 1 game(s) played" in r.stdout, r.stdout
        f = out / "cbb_sim_2099-01-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["league"] == "cbb" and doc["trials"] == 300 and doc["replays"]["typical"]["plays"]
        assert doc["rules"]["periods"] == 2 and doc["market"]["p_home"] == 0.69
        pg = next(p for p in doc["players"] if p["name"] == "HOM PG")
        assert pg["target_min"] == 34.0, "the board's minutes for the men it prices"
        assert [p["market"] for p in doc["props"]] == ["pts"] and 0 < doc["props"][0]["hit"] < 1
        idx = json.loads((out / "cbb_simindex.json").read_text())
        assert idx["league"] == "cbb" and [g["file"] for g in idx["games"]] == [f.name]
        assert idx["skipped"] == [{"file": "cbb_sim_2099-01-03_ZZZ_HOM.json", "away": "ZZZ", "home": "HOM",
                                   "date": "2099-01-03", "short": ["ZZZ"]}], idx["skipped"]
        assert not (out / "nba_simindex.json").exists() and not list(out.glob("nba_sim_*")), "no NBA file"
        kept = json.loads(gzip.open(out / "sim_record" / "cbb" / "2099-01-01_AWY_HOM.json.gz", "rt").read())
        assert kept["inputs"]["league"] == "cbb" and kept["graded"] is None
        assert json.loads((out / "cbb_simrecord.json").read_text())["league"] == "cbb"
        noted = json.loads(state.read_text())
        assert noted["played"] == 1 and noted["files"] == 1 and set(noted) <= set(SB.STATE_KEYS)
        assert noted["missing"] == 1
        # where the read went (the board's file, the history, every game's inputs, the teams read) and the budget
        assert set(noted["read_parts"]) == {"board", "data", "slate", "teams_read"} and noted["budget"] == 0, noted
        assert all(v >= 0 for v in noted["read_parts"].values()) and noted["read_parts"]["teams_read"] == 3
        # A SECOND PASS ON THE SAME HISTORY (simgame_build.kept_rates): every team's rates kept from the first, none
        # read again, and the game kept as it was played (its key unchanged by the rates' round trip through the file)
        r2 = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r2.returncode == 0, r2.stdout + r2.stderr
        again = json.loads(state.read_text())
        assert again["read_parts"]["teams_read"] == 0 and again["played"] == 0 and again["kept"] == 1, again
        assert state.with_name("simrates_cbb.json").exists()


def test_a_slate_s_rates_are_kept_between_passes():
    """2026-12-02 (simgame_build.kept_rates; the heartbeat's read_parts: college basketball's history read was 200 s of
    a 207 s read, every pass): each team's rates kept with what they were read from; a pass whose teams are all kept
    reads none, one with a new team reads only it, and a newer row, a stale file, no file or a broken one reads them."""
    import sqlite3
    import simgame_build as B
    calls = []

    def fake(conn, teams, seasons, league="nba", **kw):
        calls.append(sorted(teams))
        return {t: {f"{t} man": {"min": 30.0, "fga": 0.4, "zones": [1, 2, 3, 4, 5]}} for t in teams}
    real = CB.player_rates
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, player TEXT)")
    conn.execute("CREATE TABLE cbb_shots (player TEXT)")
    conn.execute("INSERT INTO player_game_logs VALUES ('cbb', 'a')")
    seasons = (2025, 2026)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "simrates_cbb.json"
        CB.player_rates = fake
        try:
            r1, n1 = B.kept_rates(conn, "cbb", ["AAA", "BBB"], seasons, path, now=1000.0)
            assert n1 == 2 and calls == [["AAA", "BBB"]] and path.exists()
            r2, n2 = B.kept_rates(conn, "cbb", ["BBB"], seasons, path, now=1100.0)
            assert n2 == 0 and r2 == {"BBB": r1["BBB"]} and len(calls) == 1, "a slate's teams all kept: none read"
            r3, n3 = B.kept_rates(conn, "cbb", ["BBB", "CCC"], seasons, path, now=1200.0)
            assert n3 == 1 and calls[-1] == ["CCC"] and r3["BBB"] == r1["BBB"], "a new team reads only itself"
            conn.execute("INSERT INTO player_game_logs VALUES ('cbb', 'b')")     # a box score lands
            assert B.kept_rates(conn, "cbb", ["AAA", "BBB"], seasons, path, now=1300.0)[1] == 2, "a newer row: all"
            stale = 1300.0 + B.RATES_KEEP_S + 1
            assert B.kept_rates(conn, "cbb", ["AAA"], seasons, path, now=stale)[1] == 1, "too old: read again"
            assert B.kept_rates(conn, "cbb", ["AAA"], seasons, None, now=0.0)[1] == 1, "no file: every team read"
            path.write_text("{not json")
            assert B.kept_rates(conn, "cbb", ["AAA"], seasons, path, now=5.0)[1] == 1, "a broken file is read past"
            # what a kept file says it was read from: the league, the seasons, both tables' newest rows, the day
            stamp = B.rates_stamp(conn, "cbb", seasons)
            assert stamp[:4] == ["cbb", [2025, 2026], 2, None] and len(stamp[4]) == 10, stamp
            assert B.rates_stamp(conn, "wnba", seasons)[3] is None, "a league with no shot table"
        finally:
            CB.player_rates = real


def test_college_passes_get_the_longer_budget():
    import simgame_build as B
    assert B.BOARDS["cbb"] == "web/data/cbb.json" and B.index_name("cbb") == "cbb_simindex.json"
    assert "cbb" in B.LEAGUES and "cbb" in SB.LEAGUES and B.NAMES["cbb"] == "college basketball"
    each, first = B.LEAGUE_BUDGET["cbb"]
    assert each > B.BUDGET and first > B.FIRST_BUDGET, "a hundred games a night: longer passes"
    assert SB.prefix("cbb") == "cbb_sim_" and SB.state_path("cbb").name == "simgame_cbb.json"


def test_the_record_grades_a_college_game_off_its_day():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    c.execute("INSERT INTO games VALUES ('cbb', 2026, '2026-12-06', 'AWY@HOM', 'HOM', 'AWY', 81, 70, NULL)")
    c.execute("INSERT INTO games VALUES ('nba', 2026, '2026-12-06', 'AWY@HOM', 'HOM', 'AWY', 118, 104, NULL)")
    for mk, v in (("pts", 19), ("reb", 4), ("ast", 6), ("min", 33), ("fg3m", 3)):
        c.execute("INSERT INTO player_game_logs VALUES ('cbb', 2026, '2026-12-06', 'g', 'HOM PG', 'HOM', 'AWY', ?, ?)",
                  (mk, v))
    sim = {"date": "2026-12-06", "home": "HOM", "away": "AWY"}
    final = REC.final_for(c, sim, "cbb")
    assert final == {"away": 70, "home": 81, "season": 2026, "period": "2026-12-06"}, final
    lines = REC.lines_for(c, final, "HOM", "AWY", "cbb")
    assert lines == {REC.name_key("HOM PG"): {"pts": 19.0, "reb": 4.0, "ast": 6.0, "min": 33.0, "fg3m": 3.0}}, lines
    out = C.run(_inputs(), trials=600, date="2026-12-06", cal_trials=200,
                props=[{"player": "HOM PG", "market": "pts", "side": "over", "line": 14.5}])
    row = REC.grade_game(out, final, lines, key="k")
    assert row["final"] == {"away": 70, "home": 81} and row["winner"] is True
    assert [p["result"] for p in row["props"]] == [1.0], "19 points over 14.5"
    assert REC.record_name("cbb") == "cbb_simrecord.json"
    assert SB.file_name({"date": "2026-12-06", "away": "AWY", "home": "HOM"}, "cbb") == \
        "cbb_sim_2026-12-06_AWY_HOM.json"


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_the_page_reads_college_s_clock_fouls_and_bonus():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = C.run(_inputs(), trials=1200, date="2026-12-06", cal_trials=300)
    js = (ROOT / "web" / "js" / "simcourt.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimCourt._test;\n"
            "const out = {};\n"
            "for (const [kind, g] of Object.entries(sim.replays)) {\n"
            "  const rows = g.plays;\n"
            "  const t = T.tally(sim, g, rows.length - 1, null);\n"
            "  // the bonus after every foul, as the page reads it then\n"
            "  const bon = [];\n"
            "  for (let j = 0; j < rows.length; j++) if (rows[j][2] === 4) {\n"
            "    const x = T.tally(sim, g, j, rows[j][0]);\n"
            "    bon.push([j, x.tf, x.bonus, x.per]);\n"
            "  }\n"
            "  out[kind] = {P: [...t.P.entries()], ev: T.decode(sim, g), bon, shorts: [1, 2, 3, 4].map(T.perShort),\n"
            "    left: [T.leftIn(1, 0), T.leftIn(2, 1300), T.leftIn(3, 2500)]};\n"
            "}\n"
            "process.stdout.write(JSON.stringify(out));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    keys = {"pts": C.PTS, "fgm": C.FGM, "fga": C.FGA, "tpm": C.TPM, "tpa": C.TPA, "ftm": C.FTM, "fta": C.FTA,
            "oreb": C.OREB, "dreb": C.DREB, "ast": C.AST, "stl": C.STL, "blk": C.BLK, "tov": C.TOV, "pf": C.PF}
    seen = set()
    for kind, g in out["replays"].items():
        x = got[kind]
        assert x["shorts"] == ["H1", "H2", "OT", "2OT"] and x["left"] == [1200, 1100, 200]
        page = {int(i): v for i, v in x["P"]}
        for i, line in g["box"].items():
            want = {k: line[s] for k, s in keys.items()}
            assert {k: page.get(int(i), {}).get(k, 0) for k in want} == want, (kind, i)
            assert abs(page.get(int(i), {}).get("min", 0) - line[C.MIN]) <= 2
        for j, tf, bonus, per in x["bon"]:
            for q in (0, 1):
                want = 2 if tf[q] >= 9 else 1 if tf[q] >= 6 else 0
                assert bonus[q] == want, (kind, j, tf, bonus)
                seen.add(want)
        last = [0, 0]
        for p in x["ev"]:
            if p.get("home_score") is not None:
                assert p["away_score"] >= last[0] and p["home_score"] >= last[1], (kind, p)
                last = [p["away_score"], p["home_score"]]
        assert last == [g["away"], g["home"]]
    assert seen == {0, 1, 2}, "no bonus, the one-and-one and the double bonus all read"


def test_the_sim_tab_and_the_game_page_button_are_open_for_college_basketball():
    app = (ROOT / "web" / "js" / "app.js").read_text()
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  cbb: ["longshots", "weather"],' in hv
    why = app[app.index("const HIDDEN_WHY = {"):app.index("\n};", app.index("const HIDDEN_WHY = {"))]
    cbb = why[why.index("  cbb: {"):why.index("},", why.index("  cbb: {"))]
    assert "sim:" not in cbb
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert 'const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport)' in det
    assert 'state.sport === "nba" || state.sport === "cbb"' in det
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'cbb: "cbb_simindex.json"' in js and 'cbb: "cbb_simrecord.json"' in js
    assert 'hoops = LG === "nba" || LG === "cbb"' in js
    # a game that cannot be played says why, on the list and on its page, in every league's viewer
    assert "This game will not be simulated: ${why}." in js and "Not simulated: ${esc(skipWhy(skip))}" in js
    for room in ("simcourt.js", "simrink.js"):
        assert "kit.notYet(why, usual)" in (ROOT / "web" / "js" / room).read_text(), room
    court = (ROOT / "web" / "js" / "simcourt.js").read_text()
    assert 'cbb: { league: "cbb", periods: 2, len: 1200, ot: 300, foulOut: 5, bonus: 6' in court
    launch = (ROOT / "launch.py").read_text()
    assert '"simgame_cbb": _simgame_public("cbb"),' in launch
    # on the sim lane since 2026-12-02: every league's pass under one ceiling, its budget the lane's (a longer one
    # with a big slate left: launch._sim_budget, test_sim_game)
    assert '"--budget", str(_sim_budget(league)),' in launch and "timeout=SIM_PASS_TIMEOUT_S)" in launch


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            import traceback
            failed += 1
            print(f"FAIL  {fn.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{len(fns) - failed} tests passed." if not failed else f"{failed} test(s) failed.")
    sys.exit(1 if failed else 0)
