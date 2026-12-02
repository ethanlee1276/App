"""The WNBA's Sim Game (engine/simcourt by the WNBA's rules, engine/simcourtboard ``league="wnba"``,
simgame_build --league wnba, engine/simrecord, web/js/simcourt.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that ... move on to every other
sport ... Obviously leave sports that have not started yet or not currently going till last, so you can finish those
last and work on current sports right now. But we want this feature added for every single sport."

What is held here:
  * the WNBA's game: four ten-minute quarters, five-minute overtimes only after a tie, five on the floor all game,
    the points its players' and its makes', the first quarter and the half read off their own ends; a player's sixth
    foul sits her for good; a starter rests through the quarters (a stint tires at seven minutes);
  * the free throws the WNBA gives: a defensive foul away from the shot gives two shots from a quarter's fifth team
    foul (an overtime's fourth) and from a side's second in a period's last two minutes, and only there;
  * the same seed plays the same game, and a page's replay is the game the 10,000 counted;
  * a WNBA game plays to its market, each player her minutes, every try from the WNBA's floor, and the file says its
    league and its rules;
  * the WNBA's numbers (its tries, its makes, its starters' minutes) and the NBA's and college's games untouched;
  * the board reader: the game minute a WNBA play came in (four ten-minute quarters), the tape's pace (said per 48 in
    every league) as a forty-minute game's possessions, the WNBA's own injury report, and no shot table read;
  * a player's rates are her own logs' (sport 'wnba'), and with no shot file her threes are her box score's share;
  * the build plays a WNBA board into the members' folder (its own files, index, record and counts);
  * the record grades a WNBA game off its day;
  * the page reads the WNBA's clock, fouls and bonus, counts the box as the engine does, and the tab and the game
    page's button are open for the WNBA.

Run directly: `python3 tests/test_sim_wnba.py`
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

RU = C.WNBA
QUARTER = 600.0
# a club's twelve by role: (slot, position, starter, minutes tonight, usage scale); nine deep
ROSTER = (("PG", "G", True, 32.0, 1.2), ("SG", "G", True, 31.0, 1.05), ("SF", "F", True, 30.0, 0.95),
          ("PF", "F", True, 28.0, 0.9), ("C", "C", True, 27.0, 0.95), ("G6", "G", False, 18.0, 1.0),
          ("F7", "F", False, 15.0, 0.9), ("C8", "C", False, 11.0, 0.85), ("G9", "G", False, 8.0, 0.85),
          ("F10", "F", False, 0.0, 0.8), ("G11", "G", False, 0.0, 0.8), ("C12", "C", False, 0.0, 0.8))


def _team(code):
    """A club as engine/simcourtboard hands it over (league "wnba"): each player's minutes tonight, her rates a
    minute and her zones, at the WNBA's own rates; the pace a forty-minute game's."""
    players = {}
    for k, (slot, pos, starter, mins, use) in enumerate(ROSTER):
        lg = RU.pos_rate[pos]
        zt = [round(200 * use * m) for m in RU.pos_zone[pos]]
        zm = [round(t * RU.zfg[z] * RU.pos_zfg[pos][z]) for z, t in enumerate(zt)]
        players[f"{code} {slot}"] = {"pos": pos, "num": k, "min": mins, "starter": starter, "minutes": 400.0,
                                     "fga": lg["fga"] * use, "fta": lg["fta"] * use, "tov": lg["tov"] * use,
                                     "ast": lg["ast"], "oreb": lg["oreb"], "dreb": lg["dreb"], "stl": lg["stl"],
                                     "blk": lg["blk"], "ftm": 32.0, "ftas": 40.0, "zones": zt, "zmade": zm}
    return {"players": players, "pace": 80.0, "proj": {}}


def _inputs(p_home=0.68, p_over=0.5, total=163.5, spread=-5.5):
    return {"league": "wnba", "home": "HOM", "away": "AWY", "date": "2026-07-06", "spread": spread, "total": total,
            "market": {"p_home": p_home, "p_over": p_over, "p_cover": None},
            "teams": {"HOM": _team("HOM"), "AWY": _team("AWY")}}


_GAMES = {}


def _games(n=1500):
    """``n`` WNBA games, each with its box and its record (played once for the tests that read them)."""
    if n not in _GAMES:
        m = C.Match(_inputs())
        M = m.pack()
        out = []
        for i in range(n):
            st = [0] * (len(m.players) * C.NS)
            rec = []
            res = C.play(random.Random(i).random, M, st, rec)
            out.append((res, st, rec))
        _GAMES[n] = (m, out)
    return _GAMES[n]


def _line(m, st, o, s):
    return sum(st[p * C.NS + s] for p in m.side_players[o])


def _left(r):
    """The seconds left in the row's period (four ten-minute quarters, five-minute overtimes)."""
    per, t = r[1], r[0]
    start = (per - 1) * QUARTER if per <= 4 else 4 * QUARTER + (per - 5) * C.OT_LEN
    return (QUARTER if per <= 4 else C.OT_LEN) - (t - start)


def test_the_wnba_plays_four_ten_minute_quarters_and_overtime_only_after_a_tie():
    m, games = _games()
    assert m.rules is RU and m.league == "wnba" and RU.reg == 2400.0 and RU.periods == 4
    ot = 0
    for res, st, rec in games:
        a, h, ots, ra, rh = res[0], res[1], res[2], res[4], res[5]
        assert a != h, "no game ends level"
        starts = {r[1]: r[0] for r in rec if r[2] == C.START}
        ends = {r[1]: r for r in rec if r[2] == C.END}
        for q in (1, 2, 3, 4):
            assert abs(ends[q][0] - QUARTER * q) < 1e-6, "four quarters of ten minutes"
        assert 5 not in starts or ots, "a fifth period only as overtime"
        # the first quarter's and the half's scores are the scores at their own ends
        assert (ends[1][11], ends[1][12]) == (res[8], res[9]) and (ends[2][11], ends[2][12]) == (res[6], res[7])
        length = 2400.0 + C.OT_LEN * ots
        for o in (0, 1):
            assert abs(_line(m, st, o, C.MIN) - 5 * length) < 1e-6, "five on the floor, every second"
            assert _line(m, st, o, C.PTS) == (a, h)[o]
            fgm, tpm, ftm = (_line(m, st, o, s) for s in (C.FGM, C.TPM, C.FTM))
            assert 2 * (fgm - tpm) + 3 * tpm + ftm == (a, h)[o], "the makes are the points"
            for p in m.side_players[o]:
                assert st[p * C.NS + C.PF] <= RU.foul_out, "six fouls and out"
        if ots:
            ot += 1
            assert ra == rh, "overtime only after a tie at the end of regulation"
            for per in range(5, 5 + ots):
                assert abs(ends[per][0] - starts[per] - C.OT_LEN) < 1e-6, "an overtime is five minutes"
        else:
            assert (ra, rh) == (a, h)
    assert 0.015 < ot / len(games) < 0.12, ot / len(games)


def test_a_player_s_sixth_foul_sits_her_for_good():
    m, games = _games()
    seen = 0
    for res, st, rec in games:
        pf, out = {}, set()
        for r in rec:
            if r[2] == C.FOUL and r[4] >= 0:
                pf[r[4]] = pf.get(r[4], 0) + 1
                if pf[r[4]] == 6:
                    out.add(r[4])
                    seen += 1
            elif r[2] == C.CHANGE:
                assert not out & set(r[14]), "a player with six fouls is never back on the floor"
    assert seen > 0, "some players foul out"


def test_a_starter_rests_through_the_quarters():
    """2026-12-02: a WNBA stint tires at seven minutes and sits at nine (Rules.tired): a quarter is ten minutes and each
    period starts a stint, so the NBA's ten and fourteen never came and one starter played all forty with the
    reserves around her (one starter-game in ten on the stand-in slate)."""
    assert RU.tired == C.WNBA_TIRED == ((420.0, 0.6), (540.0, 0.3))
    assert C.NBA.tired is C.TIRED and C.NCAA.tired is C.TIRED, "the NBA's and college's unchanged"
    m, games = _games()
    starters = [p for p in range(len(m.players)) if m.starter[p]]
    full = n = 0
    for res, st, rec in games:
        if res[2]:
            continue
        for p in starters:
            n += 1
            full += st[p * C.NS + C.MIN] >= 39 * 60
    assert n > 1000 and full / n < 0.02, ("a starter plays all forty only now and then", full, n)


def test_free_throws_come_only_where_the_wnba_gives_them():
    m, games = _games()
    trips = {"side_out": 0, "bonus": 0, "late_bonus": 0, "ot_bonus": 0}
    for res, st, rec in games:
        for j, r in enumerate(rec):
            if r[2] != C.FOUL or r[6] not in (C.PERSONAL_F, C.LOOSE_F, C.TAKE_F):
                continue
            q, per = r[3], r[1]
            # a period's team fouls (the offensive one is no team foul); an overtime's start again
            before = [x for x in rec[:j] if x[2] == C.FOUL and x[3] == q and x[1] == per and x[6] != C.OFFENSIVE_F]
            lim = 4 if per <= 4 else 3
            late = [x for x in before if _left(x) <= 120.0 + 1e-6]
            by_count = len(before) >= lim
            by_late = _left(r) <= 120.0 + 1e-6 and len(late) >= 1
            nx = rec[j + 1] if j + 1 < len(rec) else None
            shoots = nx is not None and nx[2] == C.FT and nx[6] == 1
            assert shoots == (by_count or by_late), ("two shots in the bonus, and only there", per, len(before),
                                                     _left(r))
            if not shoots:
                trips["side_out"] += 1
                continue
            assert nx[14] == 2 and nx[4] == r[5], "two shots for the player fouled"
            trips["ot_bonus" if per > 4 else "late_bonus" if by_late and not by_count else "bonus"] += 1
    assert trips["side_out"] and trips["bonus"] and trips["late_bonus"], trips


def test_the_same_seed_plays_the_same_game_and_a_replay_is_its_game():
    m = C.Match(_inputs())
    M = m.pack()
    a = [0] * (len(m.players) * C.NS)
    b = [0] * (len(m.players) * C.NS)
    assert C.play(C._rng_for(7, 3).random, M, a) == C.play(C._rng_for(7, 3).random, M, b) and a == b
    base = C.base_seed(m.home, m.away, "2026-07-06")
    runs = C.simulate(m, 150, base)
    for i in range(150):
        g = C.replay(m, base, i)
        assert (g["away"], g["home"]) == (runs.away[i], runs.home[i]), ("a replay is the game it replays", i)
        for (p, s), arr in runs.lines.items():
            if s != C.MIN:
                assert (g["box"].get(str(p)) or [0] * C.NS)[s] == arr[i], (i, p, s)


def test_a_wnba_game_plays_to_its_market_and_each_player_her_minutes():
    out = C.run(_inputs(), trials=2000, date="2026-07-06", cal_trials=500)
    assert out["league"] == "wnba" and out["rules"] == {"periods": 4, "period": 600.0, "ot": C.OT_LEN,
                                                        "foul_out": 6, "bonus": 4, "double": None}
    assert "first_quarter" in out, "the WNBA plays quarters"
    assert abs(out["p_home_win"] - 0.68) < 0.05, out["p_home_win"]
    assert abs(out["p_over"] - 0.5) < 0.06, out["p_over"]
    assert 148 < out["points"]["away"] + out["points"]["home"] < 180
    for p in out["players"]:
        if p["target_min"] >= 4:
            got = p["lines"]["min"]["mean"]
            assert abs(got - p["target_min"]) < 3.2, (p["name"], got, p["target_min"])
        assert p["lines"]["min"]["p90"] <= 45.0, "nobody plays past forty and an overtime"
    for kind, g in out["replays"].items():
        assert max(r[1] for r in g["plays"]) <= 4 + g["ot"], kind
        # every try on the WNBA's floor: a three from the line's 21 feet 8 in the corner and out, a two inside it
        for r in g["plays"]:
            if len(r) >= 15 and r[2] == C.SHOT and not r[13] & C.F_HEAVE:
                d = (r[9] ** 2 + r[10] ** 2) ** 0.5 / 10.0
                assert d >= 21.6 if r[6] >= C.C3 else d <= 22.2, (kind, r)


def test_the_wnba_s_numbers_and_the_other_leagues_games_untouched():
    assert C.RULES == {"nba": C.NBA, "cbb": C.NCAA, "wnba": C.WNBA}
    assert (RU.period, RU.periods, RU.minutes, RU.half, RU.shot_clock, RU.foul_out, RU.bonus, RU.bonus_ot) == \
        (600.0, 4, 40, 2, 24.0, 6, 4, 3)
    assert RU.double is None and RU.last_two and not RU.fouls_into_ot and RU.three == (21.65, 22.15)
    assert RU.foul_limit == C.FOUL_LIMIT and RU.tv_marks == (300.0,), "one media timeout a quarter"
    assert len(RU.starter) == len(RU.bench) == 41
    assert 29.0 < sum(RU.starter[:40]) < 32.0, "a starter's thirty minutes or so"
    for pos, mix in RU.pos_zone.items():
        assert abs(sum(mix) - 1.0) < 1e-3, pos
        assert mix[C.MID] > C.POS_ZONE[pos][C.MID], "more of her tries from mid-range than the NBA's"
    assert 0.33 < C.WNBA_ZONE[C.C3] + C.WNBA_ZONE[C.A3] < 0.38, "a little over a third of the tries from three"
    efg = sum(s * f * (1.5 if z >= C.C3 else 1.0) for z, (s, f) in enumerate(zip(C.WNBA_ZONE, RU.zfg)))
    assert abs(efg - RU.efg) < 0.01, efg
    m, games = _games()
    made = sum(_line(m, st, o, C.FGM) for _res, st, _rec in games for o in (0, 1))
    assisted = sum(_line(m, st, o, C.AST) for _res, st, _rec in games for o in (0, 1)) / made
    assert 0.65 < assisted < 0.75, ("about seven makes in ten assisted", assisted)
    assert C.Match(dict(_inputs(), league="nba", total=228.5)).rules is C.NBA and C.NBA.reg == 2880.0
    assert C.Match(dict(_inputs(), league="cbb", total=145.5)).rules is C.NCAA and C.NCAA.periods == 2
    assert C.Match(dict(_inputs(), league="zzz")).rules is C.NBA, "a league it does not know: the NBA's"
    assert C.NBA.seg_share == C.SEG_SHARE and C.NBA.tv_marks == C.TV_MARKS and C.NBA.minutes == 48


def test_the_board_reads_the_wnba_s_clock_pace_and_injury_report():
    assert CB.GAME["wnba"] == (40, 4) and "wnba" not in CB.SHOT_TABLE and len(CB.POS_READ["wnba"]) == 5
    assert CB.minute_of(1, "10:00", "wnba") == 0 and CB.minute_of(1, "0:30", "wnba") == 9
    assert CB.minute_of(2, "9:30", "wnba") == 10 and CB.minute_of(4, "0:01", "wnba") == 39
    assert CB.minute_of(5, "3:00", "wnba") == 40, "any overtime is the fortieth"
    # the tape's pace is said per 48 in every league (engine/nba/teams): a forty-minute game's is 40/48 of it
    game = {"home": "HOM", "away": "AWY", "tape": {"HOM": {"pace": 96.0}}}
    assert abs(CB.team_inputs("HOM", game, {"HOM": {}}, {}, set(), "wnba")["pace"] - 80.0) < 1e-9
    board = {"games": [{"nba_tape": {"sides": {c: {"pace": 96.0} for c in "ABCD"}}}]}
    assert CB.league_pace(board, "wnba") == 80.0 and CB.league_pace(board) == 96.0
    out = CB.out_players({"tape": {}}, {"sports": {"wnba": [{"player": "HOM PG", "status": "Out"}],
                                                   "nba": [{"player": "HOM SG", "status": "Out"}]}}, "wnba")
    assert SB._norm("HOM PG") in out and SB._norm("HOM SG") not in out, "the WNBA's own injury report"

    class NoTable:
        def execute(self, *a, **k):
            raise AssertionError("the WNBA keeps no shot table: nothing is read (never the NBA's under its codes)")
    assert CB.shot_rows(NoTable(), ["LV", "NY"], (2025, 2026), "wnba") == []


def _logs(teams=("HOM", "AWY"), games=10, season=2098):
    """Both clubs' players over ``games`` games: their box scores (sport 'wnba'), threes and all."""
    rng = random.Random(5)
    logs = []
    for code in teams:
        for k in range(games):
            day = f"{season}-07-{20 - k:02d}"
            for slot, pos, starter, mins, use in ROSTER:
                if mins <= 0:
                    continue
                played = mins + rng.uniform(-2, 2)
                fga = max(1, int(0.33 * use * played * rng.uniform(0.8, 1.2)))
                fg3a = round(fga * {"G": 0.45, "F": 0.3, "C": 0.05}[pos])
                vals = {"min": round(played, 1), "fga": float(fga), "fgm": float(round(fga * 0.44)),
                        "fg3a": float(fg3a), "fg3m": float(round(fg3a * 0.34)), "fta": 2.0, "ftm": 2.0,
                        "reb": 8.0 if pos == "C" else 3.0, "oreb": 1.0, "ast": 5.0 if pos == "G" else 1.5,
                        "stl": 1.0, "blk": 1.2 if pos == "C" else 0.2, "tov": 1.5}
                vals["pts"] = 2 * (vals["fgm"] - vals["fg3m"]) + 3 * vals["fg3m"] + vals["ftm"]
                logs += [("wnba", season, day, f"{code}{k}", f"{code} {slot}", code, "OPP", "S" if starter else "B",
                          1, mk, float(v)) for mk, v in vals.items()]
    return logs


def _fill(conn, logs):
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES (?,?,?,?,?,?,?,?,?,?,?)", logs)
    conn.commit()


def test_each_wnba_player_s_rates_are_her_own_and_her_threes_her_box_score_s():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        conn = D.connect(str(Path(d) / "b.db"))
        _fill(conn, _logs())
        rates = CB.player_rates(conn, ["HOM", "AWY"], (2097, 2098), league="wnba")
        nba = CB.player_rates(conn, ["HOM", "AWY"], (2097, 2098))
        conn.close()
    assert not nba["HOM"], "the WNBA's logs are not the NBA's"
    hom = rates["HOM"]
    pg = hom["HOM PG"]
    assert pg["games"] == 10 and pg["starter"] and not hom["HOM G6"]["starter"]
    assert abs(pg["min"] - 32.0) < 2.5
    assert (pg["pos"], hom["HOM SF"]["pos"], hom["HOM C"]["pos"]) == ("G", "F", "C")
    assert "zones" not in pg and "curve" not in pg, "no shot file: her position's mix and the WNBA's pattern"
    inp = CB.game_inputs({"home": "HOM", "away": "AWY", "date": "2098-07-21", "spread": -3.5, "total": 161.5,
                          "market": {"p_home": 0.6}, "tape": {"HOM": {"pace": 98.4}}}, {"games": []}, rates,
                         {"HOM": {"HOM PG": {"min": 34.0, "pts": 17.5}}}, {SB._norm("HOM C8")}, "wnba")
    assert inp["league"] == "wnba" and "HOM C8" not in inp["teams"]["HOM"]["players"]
    assert inp["teams"]["HOM"]["pace"] == 82.0 and inp["teams"]["HOM"]["players"]["HOM PG"]["min"] == 34.0
    m = C.Match(inp)
    assert m.rules is RU
    i = m.index[(1, "HOM PG")]
    mix = m.zmix[i]
    own = pg["fg3a"] / pg["fga"]
    assert abs(mix[C.C3] + mix[C.A3] - own) < 0.08, ("her threes are her box score's share", mix, own)
    j = m.index[(1, "HOM C")]
    assert m.zmix[j][C.C3] + m.zmix[j][C.A3] < 0.12, "a center who seldom shoots threes"
    assert m.curve[i] == list(RU.starter), "a starter's floor: the WNBA's pattern"


def test_the_build_plays_a_wnba_board_into_the_members_folder():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "b.db"
        conn = D.connect(str(dbp))
        _fill(conn, _logs())
        conn.close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -5.5, "total": 162.5, "home_ml": -230,
                            "away_ml": 190, "date": "2099-06-01", "kickoff": "2099-06-01T23:30Z",
                            "live": {"state": "scheduled"}, "crowd": {"books": 0.68},
                            "nba_tape": {"sides": {"HOM": {"pace": 97.0}, "AWY": {"pace": 95.0}}}},
                           # a club whose box scores we do not hold (an expansion club's first night): the game cannot
                           # be played, and the index says so
                           {"home": "HOM", "away": "ZZZ", "spread": -9.5, "total": 160.5, "date": "2099-06-03",
                            "kickoff": "2099-06-03T23:30Z", "live": {"state": "scheduled"}}],
                 "recommendations": [{"team": "HOM", "player": "HOM PG", "market": "pts", "projection": 16.5,
                                      "proj_minutes": 33.0, "side": "over", "line": 14.5, "hit_prob": 0.6,
                                      "recommended": True}]}
        bp = Path(d) / "wnba.json"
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
                "sys.exit(simgame_build.main(['--league', 'wnba', '--board', %r, '--out', %r, '--trials', '300',"
                " '--state', %r]))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Sim Game (WNBA): 1 game(s) played" in r.stdout, r.stdout
        f = out / "wnba_sim_2099-06-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["league"] == "wnba" and doc["trials"] == 300 and doc["replays"]["typical"]["plays"]
        assert doc["rules"]["periods"] == 4 and doc["rules"]["period"] == 600.0 and doc["market"]["p_home"] == 0.68
        assert "first_quarter" in doc
        pg = next(p for p in doc["players"] if p["name"] == "HOM PG")
        assert pg["target_min"] == 33.0, "the board's minutes for the players it prices"
        assert [p["market"] for p in doc["props"]] == ["pts"] and 0 < doc["props"][0]["hit"] < 1
        idx = json.loads((out / "wnba_simindex.json").read_text())
        assert idx["league"] == "wnba" and [g["file"] for g in idx["games"]] == [f.name]
        assert idx["skipped"] == [{"file": "wnba_sim_2099-06-03_ZZZ_HOM.json", "away": "ZZZ", "home": "HOM",
                                   "date": "2099-06-03", "short": ["ZZZ"]}], idx["skipped"]
        assert not list(out.glob("nba_sim*")) and not list(out.glob("cbb_sim*")), "no other league's file"
        kept = json.loads(gzip.open(out / "sim_record" / "wnba" / "2099-06-01_AWY_HOM.json.gz", "rt").read())
        assert kept["inputs"]["league"] == "wnba" and kept["graded"] is None
        assert json.loads((out / "wnba_simrecord.json").read_text())["league"] == "wnba"
        noted = json.loads(state.read_text())
        assert noted["played"] == 1 and noted["files"] == 1 and set(noted) <= set(SB.STATE_KEYS)
        assert noted["missing"] == 1


def test_the_wnba_is_a_league_the_build_and_the_files_know():
    import simgame_build as B
    assert B.BOARDS["wnba"] == "web/data/wnba.json" and B.index_name("wnba") == "wnba_simindex.json"
    assert "wnba" in B.LEAGUES and "wnba" in SB.LEAGUES and B.NAMES["wnba"] == "WNBA"
    assert SB.prefix("wnba") == "wnba_sim_" and SB.state_path("wnba").name == "simgame_wnba.json"
    assert SB.file_name({"date": "2026-07-06", "away": "LV", "home": "NY"}, "wnba") == "wnba_sim_2026-07-06_LV_NY.json"
    assert REC.record_name("wnba") == "wnba_simrecord.json" and REC._sport("wnba") == "wnba"


def test_the_record_grades_a_wnba_game_off_its_day():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    c.execute("INSERT INTO games VALUES ('wnba', 2026, '2026-07-06', 'AWY@HOM', 'HOM', 'AWY', 88, 79, NULL)")
    c.execute("INSERT INTO games VALUES ('nba', 2025, '2026-07-06', 'AWY@HOM', 'HOM', 'AWY', 118, 104, NULL)")
    for mk, v in (("pts", 21), ("reb", 4), ("ast", 7), ("min", 33), ("fg3m", 3)):
        c.execute("INSERT INTO player_game_logs VALUES ('wnba', 2026, '2026-07-06', 'g', 'HOM PG', 'HOM', 'AWY', ?, ?)",
                  (mk, v))
    c.execute("INSERT INTO player_game_logs VALUES ('nba', 2025, '2026-07-06', 'g', 'HOM PG', 'HOM', 'AWY', 'pts', 40)")
    sim = {"date": "2026-07-06", "home": "HOM", "away": "AWY"}
    final = REC.final_for(c, sim, "wnba")
    assert final == {"away": 79, "home": 88, "season": 2026, "period": "2026-07-06"}, final
    lines = REC.lines_for(c, final, "HOM", "AWY", "wnba")
    assert lines == {REC.name_key("HOM PG"): {"pts": 21.0, "reb": 4.0, "ast": 7.0, "min": 33.0, "fg3m": 3.0}}, lines
    out = C.run(_inputs(), trials=600, date="2026-07-06", cal_trials=200,
                props=[{"player": "HOM PG", "market": "pts", "side": "over", "line": 15.5}])
    row = REC.grade_game(out, final, lines, key="k")
    assert row["final"] == {"away": 79, "home": 88} and row["winner"] is True
    assert [p["result"] for p in row["props"]] == [1.0], "21 points over 15.5"


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_the_page_reads_the_wnba_s_clock_fouls_and_bonus():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = C.run(_inputs(), trials=1200, date="2026-07-06", cal_trials=300)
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
            "  out[kind] = {P: [...t.P.entries()], ev: T.decode(sim, g), bon,\n"
            "    shorts: [1, 2, 3, 4, 5, 6].map(T.perShort),\n"
            "    left: [T.leftIn(1, 0), T.leftIn(2, 700), T.leftIn(4, 2350), T.leftIn(5, 2500)]};\n"
            "}\n"
            "process.stdout.write(JSON.stringify(out));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog)
        r = subprocess.run([node, str(pf)], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    keys = {"pts": C.PTS, "fgm": C.FGM, "fga": C.FGA, "tpm": C.TPM, "tpa": C.TPA, "ftm": C.FTM, "fta": C.FTA,
            "oreb": C.OREB, "dreb": C.DREB, "ast": C.AST, "stl": C.STL, "blk": C.BLK, "tov": C.TOV, "pf": C.PF}
    seen = set()
    for kind, g in out["replays"].items():
        x = got[kind]
        assert x["shorts"] == ["Q1", "Q2", "Q3", "Q4", "OT", "2OT"] and x["left"] == [600, 500, 50, 200]
        page = {int(i): v for i, v in x["P"]}
        for i, line in g["box"].items():
            want = {k: line[s] for k, s in keys.items()}
            assert {k: page.get(int(i), {}).get(k, 0) for k in want} == want, (kind, i)
            assert abs(page.get(int(i), {}).get("min", 0) - line[C.MIN]) <= 2
        rows = g["plays"]
        for j, tf, bonus, per in x["bon"]:
            r = rows[j]
            for q in (0, 1):
                mine = [y for y in rows[:j + 1] if y[2] == C.FOUL and y[3] == q and y[1] == per
                        and y[6] != C.OFFENSIVE_F]
                late = [y for y in mine if _left(y) <= 120.0 + 1e-6]
                want = len(mine) >= (4 if per <= 4 else 3) or (_left(r) <= 120.0 + 1e-6 and len(late) >= 1)
                assert tf[q] == len(mine) and bonus[q] == want, (kind, j, q, tf, bonus, per)
                seen.add(want)
        last = [0, 0]
        for p in x["ev"]:
            if p.get("home_score") is not None:
                assert p["away_score"] >= last[0] and p["home_score"] >= last[1], (kind, p)
                last = [p["away_score"], p["home_score"]]
        assert last == [g["away"], g["home"]]
    assert seen == {False, True}, "a side out of the bonus and in it both read"


def test_the_sim_tab_and_the_game_page_button_are_open_for_the_wnba():
    app = (ROOT / "web" / "js" / "app.js").read_text()
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  wnba: ["longshots", "futures", "weather", "race"],' in hv
    why = app[app.index("const HIDDEN_WHY = {"):app.index("\n};", app.index("const HIDDEN_WHY = {"))]
    wnba = why[why.index("  wnba: {"):why.index("},", why.index("  wnba: {"))]
    assert "sim:" not in wnba and "race: RACE_WHY" in wnba
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert 'const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport)' in det
    assert 'state.sport === "nba" || state.sport === "cbb" || state.sport === "wnba"' in det
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'wnba: "wnba_simindex.json"' in js and 'wnba: "wnba_simrecord.json"' in js
    assert 'hoops = LG === "nba" || LG === "cbb" || LG === "wnba"' in js
    assert '["cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba"].includes(l)' in js
    assert 'league === "wnba" ? `<p class="sgl-lede">' in js and "four 10-minute quarters" in js
    court = (ROOT / "web" / "js" / "simcourt.js").read_text()
    assert 'wnba: { league: "wnba", periods: 4, len: 600, ot: 300, foulOut: 6, bonus: 4, bonusOt: 3' in court
    assert "R = RULES[sim && RULES[sim.league] ? sim.league : \"nba\"]" in court
    launch = (ROOT / "launch.py").read_text()
    assert '"simgame_wnba": _simgame_public("wnba"),' in launch
    import launch as L
    assert "wnba" in L.SIM_LEAGUES, "on the sim lane; skipped while its board rests (out of season)"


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
