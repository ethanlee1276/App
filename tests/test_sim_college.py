"""College football's Sim Game (engine/simgame rules("cfb"), engine/simgameboard, simgame_build --league cfb,
engine/simrecord, web/js/simgame.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that and added everything
we've talked about, then I want you to move on to every other sport, starting with college football".

What is held here:
  * college's rules: overtime from the other side's 25 in turn with no kicks, no punts and no ties, a try for two
    from the second period and single tries for two from the third; touchbacks at the 25; the college kick curve;
    a sack is the passer's carry in the box score (as the college box and the books count it); the NFL plays exactly
    as before;
  * the board reads college's logs by the day, the route chart's targets (or catches over the league's catch rate),
    the kicker shrunk to the college rate, no defenders, each side's pace, the players the board pulled and the
    passer it expects;
  * the files, the index, the record and the heartbeat's counts are college's own;
  * the build plays a college board into the members' folder, and the page names the file, counts the box and
    labels the overtimes as the engine does.

Run directly: `python3 tests/test_sim_college.py`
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
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as R  # noqa: E402


def _sim_tests():
    """The Sim Game's own test helpers (tests/test_sim_game.py), read when a test asks: a test file imports no
    module beside the app's own at the top (tests/test_doctor)."""
    import importlib
    return importlib.import_module("test_sim_game")


def _inputs(spread=-3.0, total=55.5):
    inp = _sim_tests()._inputs(spread=spread, total=total)
    inp["league"] = "cfb"
    return json.loads(json.dumps(inp))


def _games(inp, n, seed=0):
    m = S.Match(inp)
    M = m.pack()
    out = []
    for i in range(n):
        st = [0] * (len(m.players) * S.NS)
        rec = []
        a, h, ot, first = S.play(random.Random(seed + i).random, M, st, rec)
        out.append((a, h, ot, rec, st))
    return m, out


SNAP = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED, S.FIELD_GOAL, S.PENALTY, S.KNEEL, S.SPIKE)


def test_college_overtime_takes_turns_from_the_25_and_never_ties():
    m, games = _games(_inputs(), 5000)
    ots = [g for g in games if g[2]]
    assert len(ots) > 120, len(ots)
    assert all(a != h for a, h, *_ in games), "a college game is never a tie"
    two_ot = three_ot = 0
    for a, h, ot, rec, _st in ots:
        j = next(k for k, r in enumerate(rec) if r[7] == S.MARK and r[8] == S.M_OVERTIME)
        tail = rec[j + 1:]
        # no kicks and no punts once overtime starts; every possession begins first and ten at the other's 25
        assert not any(r[7] in (S.KICKOFF, S.PUNT) for r in tail)
        prev = None
        for r in tail:
            if r[7] in SNAP and (prev is None or prev[3] != r[3] or prev[7] == S.MARK):
                assert (r[6], r[4], r[5]) == (75, 1, 10), r
            if r[7] in SNAP or r[7] == S.MARK:
                prev = r
        q = max(r[0] for r in tail)
        two_ot += q >= 6
        three_ot += q >= 7
        # from the second period a touchdown's try is for two; from the third, single tries for two and no snaps
        for r in tail:
            if r[0] >= 6 and r[7] == S.EXTRA_POINT:
                raise AssertionError(f"an extra point kicked in the second overtime or later: {r}")
            if r[0] >= 7:
                assert r[7] in (S.TWO_POINT, S.MARK), r
    assert two_ot and three_ot, (two_ot, three_ot)
    # the side with the ball first in a period alternates
    for a, h, ot, rec, _st in ots:
        firsts = {}
        for r in rec:
            if r[0] >= 5 and r[7] in SNAP + (S.TWO_POINT,):
                firsts.setdefault(r[0], r[3])
        qs = sorted(firsts)
        assert all(firsts[x] != firsts[y] for x, y in zip(qs, qs[1:])), firsts


def test_a_college_sack_is_the_passer_s_carry():
    m, games = _games(_inputs(), 300, seed=17)
    qb = set(m.qb)
    seen = 0
    for a, h, ot, rec, st in games:
        for p in qb:
            runs = sum(1 for r in rec if r[7] == S.RUN and r[9] == p)
            kneels = sum(1 for r in rec if r[7] == S.KNEEL and r[9] == p)
            sacks = sum(1 for r in rec if r[7] == S.SACKED and r[9] == p)
            seen += sacks
            assert st[p * S.NS + S.RA] == runs + kneels + sacks
            assert st[p * S.NS + S.SK] == sacks
            yds = sum(r[8] for r in rec if r[7] in (S.RUN, S.SACKED) and r[9] == p) - kneels
            assert st[p * S.NS + S.RY] == yds
    assert seen > 50, seen
    # the NFL's box keeps a sack out of his carries
    nfl = json.loads(json.dumps(_sim_tests()._inputs(spread=-3.0, total=45.5)))
    m2 = S.Match(nfl)
    M2 = m2.pack()
    for i in range(100):
        st = [0] * (len(m2.players) * S.NS)
        rec = []
        S.play(random.Random(i).random, M2, st, rec)
        for p in set(m2.qb):
            runs = sum(1 for r in rec if r[7] in (S.RUN, S.KNEEL) and r[9] == p)
            assert st[p * S.NS + S.RA] == runs


def test_college_kickoffs_touch_back_to_the_25_and_the_nfl_s_to_the_35():
    for league, spot in (("cfb", 25), ("nfl", 35)):
        inp = _inputs() if league == "cfb" else json.loads(json.dumps(_sim_tests()._inputs()))
        m, games = _games(inp, 120, seed=3)
        tb = n = 0
        for a, h, ot, rec, _st in games:
            for r, nxt in zip(rec, rec[1:]):
                if r[7] == S.KICKOFF and not r[11] & S.F_ONSIDE:
                    n += 1
                    if r[11] & S.F_TB:
                        tb += 1
                        assert nxt[6] == spot, (league, nxt)
        share = tb / n
        want = S.CFB_KO_TOUCHBACK if league == "cfb" else S.KO_TOUCHBACK
        assert abs(share - want) < 0.06, (league, share)


def test_college_kicks_from_its_own_curve_and_rules():
    nfl, cfb = S.rules("nfl"), S.rules("cfb")
    p = lambda lg, d: 1 / (1 + 2.718281828 ** (-(lg["fg"][0] - lg["fg"][1] * d + lg["fg"][2] * d * d)))  # noqa: E731
    assert cfb["fg"][2] == 0.0, "college keeps its straight curve"
    # the 2025 play file: 17-29 yards 0.92, 30-39 0.83, 40-49 0.66, 50-59 0.49
    assert 0.80 < p(cfb, 35) < 0.86 and 0.62 < p(cfb, 45) < 0.70 and 0.45 < p(cfb, 53) < 0.53
    assert all(p(cfb, d) < p(nfl, d) for d in range(20, 60, 5))
    assert cfb["sacks_rush"] and cfb["ot"] == "cfb" and cfb["ko_tb_spot"] == 25 and cfb["xp"] > nfl["xp"]
    assert not nfl["sacks_rush"] and nfl["ot"] == "nfl" and nfl["ko_tb_spot"] == S.KO_SPOT and nfl["go"] == 1.0
    # the NFL's rules are the module's own numbers, read when asked (a backtest's --set moves them)
    old = S.RUNOFF
    try:
        S.RUNOFF = 31
        assert S.rules("nfl")["runoff"][0] == 31
    finally:
        S.RUNOFF = old
    m = S.Match(json.loads(json.dumps(_sim_tests()._inputs())))
    assert m.league == "nfl" and m.pack()[-1][0] is False and m.tempo == [1.0, 1.0]


def test_a_college_game_plays_to_its_line():
    out = S.run(_inputs(spread=-10.5, total=58.5), trials=1500, date="2026-12-06", cal_trials=400)
    home, away = S.implied_points(-10.5, 58.5)
    assert abs(out["points"]["home"] - home) < 1.6 and abs(out["points"]["away"] - away) < 1.6, out["points"]
    assert out["median"]["home"] > out["median"]["away"]
    assert out["replays"]["typical"]["plays"]
    assert out.get("p_ot") is not None and out["p_ot"] < 0.12


def _cfb_db(path, with_targets=True):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
                 " team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    conn.execute("CREATE TABLE targets (sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT,"
                 " player TEXT, team TEXT)")
    rows, tg = [], []
    days = ["2026-09-%02d" % d for d in (6, 13, 20, 27)] + ["2026-10-%02d" % d for d in (4, 11, 18, 25)]
    T = _sim_tests()
    for code in ("HOM", "AWY"):
        t = T._team(code)
        for i, day in enumerate(days):
            gid = f"g{i}{code}"
            rows += [("cfb", 2026, day, gid, t["qb"], code, "OPP", "QB", 1, "pass_att", 30.0),
                     ("cfb", 2026, day, gid, t["qb"], code, "OPP", "QB", 1, "rush_att", 9.0),
                     ("cfb", 2026, day, gid, t["qb"], code, "OPP", "QB", 1, "rush_yds", 30.0),
                     ("cfb", 2026, day, gid, t["kicker"], code, "OPP", "PK", 1, "fg_att", 2.0),
                     ("cfb", 2026, day, gid, t["kicker"], code, "OPP", "PK", 1, "fg_made", 1.0)]
            for name, v in t["receivers"].items():
                n_tg = round(30 * v["share"])
                rows += [("cfb", 2026, day, gid, name, code, "OPP", t["positions"].get(name, "WR"), 1, m, x)
                         for m, x in (("receptions", n_tg * v["catch"]), ("rec_yds", n_tg * v["catch"] * v["ypc"]))]
                # the route chart names his targets in the second half of the season only
                if with_targets and i >= 4:
                    tg += [("cfb", 2026, day, gid, f"{gid}-{name}-{k}", name, code) for k in range(n_tg)]
            for name, v in t["rushers"].items():
                if name == t["qb"]:
                    continue
                rows += [("cfb", 2026, day, gid, name, code, "OPP", "RB", 1, "rush_att", 30 * v["share"]),
                         ("cfb", 2026, day, gid, name, code, "OPP", "RB", 1, "rush_yds", 30 * v["share"] * v["ypr"])]
    conn.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.executemany("INSERT INTO targets VALUES (?,?,?,?,?,?,?)", tg)
    conn.commit()
    return conn


def test_the_board_reads_college_logs_by_the_day_with_the_route_chart_s_targets():
    conn = _cfb_db(":memory:")
    logs = SB.team_logs(conn, ["HOM", "AWY"], (2025, 2026), "cfb")
    games = logs["HOM"]["games"]
    assert [w for _s, w, _g in games] == sorted(w for _s, w, _g in games) and games[0][1] == 20260906
    assert len(games) == 8 and not logs["HOM"]["defenders"]
    T = _sim_tests()
    t = T._team("HOM")
    wr = next(n for n in t["receivers"] if t["positions"].get(n, "WR") == "WR")
    early, late = games[0][2][wr], games[-1][2][wr]
    # charted: the chart's own count; not charted: his catches over the league's catch rate
    assert late["targets"] == round(30 * t["receivers"][wr]["share"])
    assert abs(early["targets"] - round(early["receptions"] / SB.CFB_CATCH, 2)) < 1e-9
    # the kicker's 8 for 16, shrunk toward college's 0.767 over twenty kicks
    assert abs(logs["HOM"]["kick_rate"] - (8 + 0.767 * 20) / (16 + 20)) < 1e-9
    # the team's pace: the league's snaps over its own (a college box's carries hold its sacks)
    ti = SB.team_inputs("HOM", logs["HOM"], {}, set(), None, "cfb")
    assert abs(ti["tempo"] - S.SNAPS["cfb"] / (ti["pass_att"] + ti["rush_att"])) < 0.01
    assert "tempo" not in SB.team_inputs("HOM", logs["HOM"], {}, set(), None, "nfl")


def test_the_college_board_s_pulled_players_and_expected_passer():
    T = _sim_tests()
    home = T._team("HOM")
    wr = next(iter(home["receivers"]))
    backup = "HOM Backup Quarterback"
    board = {"games": [{"home": "HOM", "away": "AWY", "spread": -7.0, "total": 52.5, "date": "2026-12-06",
                        "kickoff": "2026-12-06T20:00Z", "live": {"state": "scheduled"}, "pulled_players": [wr],
                        "qb_read": {"home": {"starter": backup, "firm": True}, "away": {"starter": "", "firm": False}},
                        "qb_cards": [{"team": "HOM", "starter": home["qb"], "status": "OUT",
                                      "replacement": backup}]}]}
    g = SB.board_games(board)[0]
    assert g["state"] == "pre", "college's board calls a game to come 'scheduled'"
    assert g["pulled"] == [wr] and g["starters"] == {"HOM": backup} and g["qb_changes"][0]["replacement"] == backup
    conn = _cfb_db(":memory:")
    logs = SB.team_logs(conn, ["HOM", "AWY"], (2025, 2026), "cfb")
    inp = SB.game_inputs(g, logs, {}, {}, set(), board, None, "cfb")
    assert inp["league"] == "cfb"
    assert wr not in inp["teams"]["HOM"]["receivers"], "a player the board pulled does not play"
    assert inp["teams"]["HOM"]["qb"] == backup, "the board's expected passer starts"
    assert inp["teams"]["AWY"]["qb"] == T._team("AWY")["qb"]
    # an NFL game's inputs carry no league (its key, and so its file, unmoved)
    nfl = SB.game_inputs(dict(g, pulled=[], starters={}), logs, {}, {}, set(), board, None, "nfl")
    assert "league" not in nfl


def test_a_passer_no_book_prices_does_not_take_the_starter_s_seat():
    """22 December 2026: the board rows every passer with four games on file at a proxy line, and the sims started
    the one with the most throws a game. On since that day with the owner's OK (SB.CFB_BOOKED_ONLY)."""
    T = _sim_tests()
    starter, benched = T._team("HOM")["qb"], "HOM Benched Passer"

    def row(player, market, projection, priced):
        return {"player": player, "team": "HOM", "market": market, "projection": projection, "has_market": priced}

    def seat(recs, starters=None, on=True, gone=()):
        g = {"home": "HOM", "away": "AWY", "spread": -7.0, "total": 52.5, "date": "2026-12-06",
             "starters": starters or {}}
        board = {"games": [g], "recommendations": recs}
        logs = SB.team_logs(_cfb_db(":memory:"), ["HOM", "AWY"], (2025, 2026), "cfb")
        was, SB.CFB_BOOKED_ONLY = SB.CFB_BOOKED_ONLY, on
        try:
            inp = SB.game_inputs(g, logs, SB.projections(board), {}, {SB._norm(n) for n in gone}, board, None, "cfb")
            return dict(inp["teams"]["HOM"], proj=inp["proj"]["HOM"])
        finally:
            SB.CFB_BOOKED_ONLY = was

    assert SB.CFB_BOOKED_ONLY is True, "on with the owner's OK, 22 December 2026"
    assert S.league_version("cfb") == 23, "the switch and college's engine version 23 came together"
    ours = [row(benched, "pass_att", 34.0, False), row(starter, "pass_att", 27.0, False)]
    assert seat(ours, on=False)["qb"] == benched, "switched off, the sims read the board as they did"
    # nobody priced: the starter the board names, and without one the man who has been throwing
    assert seat(ours, {"HOM": starter})["qb"] == starter
    assert seat(ours)["qb"] == starter
    # a book's passer starts over both our own rows and the starter named earlier in the week
    assert seat(ours + [row("HOM Booked Passer", "pass_yds", 210.0, True)], {"HOM": starter})["qb"] \
        == "HOM Booked Passer"
    # a price on his legs says nothing of who throws
    assert seat(ours + [row(benched, "rush_yds", 20.0, True)], {"HOM": starter})["qb"] == starter
    # priced on yards alone, a backup's 60 yards are not more than a starter's 30 throws; one ruled out gives way
    two = [row(starter, "pass_att", 30.0, True), row("HOM Booked Passer", "pass_yds", 60.0, True)]
    assert seat(two)["qb"] == starter
    assert seat(two, {"HOM": benched}, gone=[starter])["qb"] == "HOM Booked Passer"
    # who is in the game at all: not a man on our own row alone who stopped playing, nor a benched passer as a runner
    wr = next(iter(T._team("HOM")["receivers"]))
    more = ours + [row(benched, "rush_att", 9.0, False), row("HOM Gone Receiver", "receptions", 5.0, False),
                   row("HOM Back From Injury", "receptions", 4.0, True), row(wr, "receptions", 6.0, False)]
    assert set(seat(more)["proj"]) == {starter, "HOM Back From Injury", wr}
    assert {benched, "HOM Gone Receiver"} <= set(seat(more, on=False)["proj"]), "switched off, as it was"
    # a row with no word on its price (an older board's) is taken as priced
    assert SB.booked({"recommendations": [{"player": "A", "team": "T", "market": "pass_yds"}]}) \
        == {"T": {"A": {"pass_yds"}}}


def test_college_s_files_index_record_and_counts_are_its_own():
    g = {"date": "2026-12-06", "away": "AWY", "home": "HOM"}
    assert SB.file_name(g, "cfb") == "cfb_sim_2026-12-06_AWY_HOM.json"
    assert SB.file_name(g) == "nfl_sim_2026-12-06_AWY_HOM.json"
    import simgame_build as B
    assert B.index_name("cfb") == "cfb_simindex.json" and B.index_name("nfl") == B.INDEX_NAME
    assert B.BOARDS["cfb"] == "web/data/cfb.json"
    assert R.record_name("cfb") == "cfb_simrecord.json" and R.record_name("nfl") == R.RECORD_NAME
    assert SB.state_path("cfb").name == "simgame_cfb.json" and SB.state_path("nfl") == SB.STATE
    with tempfile.TemporaryDirectory() as d:
        for name in ("cfb_sim_2026-12-06_AWY_HOM.json", "nfl_sim_2026-12-07_GB_DET.json", "cfb_simindex.json",
                     "nfl_simindex.json"):
            (Path(d) / name).write_text("{}")
        assert [p.name for p in SB.kept_files(d, "cfb")] == ["cfb_sim_2026-12-06_AWY_HOM.json"]
        assert [p.name for p in SB.kept_files(d)] == ["nfl_sim_2026-12-07_GB_DET.json"]
        assert R.path_for(d, "2026-12-06", "AWY", "HOM", "cfb").parent.name == "cfb"
        assert R.path_for(d, "2026-12-06", "espn:12", "HOM", "cfb") is None


def test_the_record_grades_a_college_game_off_its_day():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    c.execute("INSERT INTO games VALUES ('cfb', 2026, '2026-12-06', 'AWY@HOM', 'HOM', 'AWY', 31, 24, '2026-12-06')")
    # a night game's logs filed under the next day (the play file's UTC day) are still the game's
    c.execute("INSERT INTO player_game_logs VALUES ('cfb', 2026, '2026-12-07', '401', 'HOM Receiver 1', 'HOM', 'AWY',"
              " 'receptions', 6)")
    final = R.final_for(c, {"home": "HOM", "away": "AWY", "date": "2026-12-06"}, "cfb")
    assert final["home"] == 31 and final["period"] == "2026-12-06"
    assert R.final_for(c, {"home": "HOM", "away": "AWY", "date": "2026-12-06"}) is None, "the NFL's own games only"
    lines = R.lines_for(c, final, "HOM", "AWY", "cfb")
    assert lines and list(lines.values())[0]["receptions"] == 6.0


def test_the_build_plays_a_college_board_into_the_members_folder():
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        _cfb_db(str(dbp)).close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -6.5, "total": 55.5, "date": "2099-01-01",
                            "kickoff": "2099-01-01T20:00Z", "live": {"state": "scheduled"}}],
                 "teams": {"HOM": {"name": "Home State", "primary": "#aa0000"}}}
        bp = Path(d) / "cfb.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import simgame_build\n"
                "sys.exit(simgame_build.main(['--league', 'cfb', '--board', %r, '--out', %r, '--trials', '400',"
                " '--state', %r]))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "(college football): 1 game(s) played" in r.stdout, r.stdout
        f = out / "cfb_sim_2099-01-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["replays"]["typical"]["plays"] and doc["trials"] == 400
        idx = json.loads((out / "cfb_simindex.json").read_text())
        assert idx["league"] == "cfb" and [g["file"] for g in idx["games"]] == [f.name]
        assert not (out / "nfl_simindex.json").exists(), "a college pass writes no NFL file"
        kept = json.loads(gzip.open(out / "sim_record" / "cfb" / "2099-01-01_AWY_HOM.json.gz", "rt").read())
        assert kept["inputs"]["league"] == "cfb" and kept["graded"] is None
        assert json.loads((out / "cfb_simrecord.json").read_text())["league"] == "cfb"
        noted = json.loads(state.read_text())
        assert noted["played"] == 1 and noted["files"] == 1 and set(noted) <= set(SB.STATE_KEYS)


def test_a_pass_after_an_engine_change_plays_the_slate_at_the_first_fill_budget():
    # a file played from other inputs (a new engine VERSION, a moved line) is a game to play, as a missing one is:
    # with the plain budget at nothing, a slate of stale files still plays at the first fill's
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        _cfb_db(str(dbp)).close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -6.5, "total": 55.5, "date": day,
                            "kickoff": "", "live": {"state": "scheduled"}} for day in ("2099-01-01", "2099-01-08")]}
        bp = Path(d) / "cfb.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import simgame_build\n"
                "simgame_build.BUDGET = %s\n"
                "sys.exit(simgame_build.main(['--league', 'cfb', '--board', %r, '--out', %r, '--trials', '200',"
                " '--state', %r]))\n")
        args = (str(ROOT), str(dbp))
        tail = (str(bp), str(out), str(Path(d) / "state.json"))
        r = subprocess.run([sys.executable, "-c", code % (args + ("600.0",) + tail)], capture_output=True, text=True,
                           timeout=300)
        assert "2 game(s) played" in r.stdout, r.stdout + r.stderr
        for f in out.glob("cfb_sim_*.json"):
            doc = json.loads(f.read_text())
            doc["key"] = "an older engine's"
            f.write_text(json.dumps(doc))
        r = subprocess.run([sys.executable, "-c", code % (args + ("0.0",) + tail)], capture_output=True, text=True,
                           timeout=300)
        assert "2 game(s) played" in r.stdout and "0 left" in r.stdout, r.stdout + r.stderr
        # with the files current, nothing is played and nothing is left
        r = subprocess.run([sys.executable, "-c", code % (args + ("0.0",) + tail)], capture_output=True, text=True,
                           timeout=300)
        assert "0 game(s) played" in r.stdout and "2 kept" in r.stdout, r.stdout + r.stderr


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


def test_the_page_plays_college_as_the_engine_does():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = S.run(_inputs(), trials=600, date="2026-12-06", cal_trials=300)
    g = out["replays"]["typical"]
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    prog = ("global.window = {}; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const g = sim.replays.typical;\n"
            "const T = window.QBSim._test;\n"
            "T.setLeague('cfb');\n"
            "const box = window.QBSim.boxThrough(g.plays, g.plays.length - 1);\n"
            "const game = {date: '2026-12-06', away: 'AWY', home: 'HOM'};\n"
            "const out = {box: [...box.entries()], file: window.QBSim.fileFor(game),"
            " q: [T.qText(4), T.qText(5), T.qText(6), T.qText(8)],"
            " sec: [T.gameSec([5, 900, 880]), T.gameSec([6, 900, 870])]};\n"
            "T.setLeague('nfl');\n"
            "out.nfl = [window.QBSim.fileFor({date: '2026-12-06', away: 'AWY', home: 'HOM'}), T.qText(5)];\n"
            "process.stdout.write(JSON.stringify(out));")
    r = _js(node, prog, input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["file"] == SB.file_name({"date": "2026-12-06", "away": "AWY", "home": "HOM"}, "cfb")
    assert got["nfl"] == [SB.file_name({"date": "2026-12-06", "away": "AWY", "home": "HOM"}), "OT"]
    assert got["q"] == ["Q4", "OT", "2OT", "4OT"]
    assert 3600 <= got["sec"][0] < got["sec"][1], "an overtime period's plays come after regulation's, in order"
    # the page's box, counted off the plays, is the engine's: a sack among the passer's carries
    keys = {"pa": S.PA, "pc": S.PC, "py": S.PY, "ptd": S.PTD, "pint": S.PINT, "ra": S.RA, "ry": S.RY, "rtd": S.RTD,
            "tg": S.TG, "rec": S.REC, "recy": S.RECY, "rectd": S.RECTD, "fgm": S.FGM, "fga": S.FGA, "xpm": S.XPM,
            "sk": S.SK}
    page = {}
    for p, s in got["box"]:
        line = [0] * S.NS
        for k, v in s.items():
            if k in keys:
                line[keys[k]] = v
        if any(line):
            page[int(p)] = line
    assert page == {int(p): v for p, v in g["box"].items()}


def test_the_sim_tab_and_the_game_page_button_are_open_for_college():
    app = (ROOT / "web" / "js" / "app.js").read_text()
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert "  cfb: []," in hv
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert ('const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport) && g.home && g.away'
            ' && g.date;') in det
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'cfb: "cfb_simindex.json"' in js and 'cfb: "cfb_simrecord.json"' in js
    assert "teamsForSport(LG)" in js and "teamMarkIn(LG," in js and 'gpBoxCardHTML(LG,' in js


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
