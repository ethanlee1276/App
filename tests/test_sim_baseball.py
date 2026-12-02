"""The MLB Sim Game (engine/simdiamond, engine/simdiamondboard): a baseball game played plate appearance by plate
appearance, anchored to the market and the board, read off the play-by-play.

Run directly: `python3 tests/test_sim_baseball.py`
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simdiamond as D  # noqa: E402
from engine import simdiamondboard as DB  # noqa: E402

LG = list(D.LEAGUE_PA)


def _rates(rng, sd=0.1, shift=None):
    out = []
    for c, x in enumerate(LG):
        f = max(0.3, rng.gauss(1.0, sd)) * ((shift or {}).get(c, 1.0))
        out.append(x * f)
    t = sum(out)
    return [x / t for x in out]


def _team(rng, code):
    hands = ["L", "R", "S", "R", "L", "R", "R", "L", "R"]
    lineup = []
    for i in range(9):
        r = _rates(rng)
        lineup.append({"name": f"{code} Hitter {i + 1}", "bats": hands[i], "spot": i + 1, "pos": "OF", "vsL": r,
                       "vsR": r, "sb_try": 0.08, "sb_safe": 0.8, "speed": 0.5})
    st = {"name": f"{code} Starter", "throws": "R", "vsL": _rates(rng, 0.06), "vsR": _rates(rng, 0.06), "ppa": 3.9,
          "limit": 92.0, "role": "SP"}
    pen = [{"name": f"{code} Arm {i}", "throws": "L" if i % 2 else "R", "vsL": _rates(rng, 0.06),
            "vsR": _rates(rng, 0.06), "ppa": 3.9, "role": "RP"} for i in range(6)]
    return {"lineup": lineup, "starter": st, "pen": pen, "pen_mult": 1.0}


def _inputs(seed=5, **kw):
    rng = random.Random(seed)
    inp = {"league": "mlb", "home": "HOM", "away": "AWY", "date": "2026-07-04", "total": 8.5, "home_ml": -150,
           "away_ml": 130, "run_line": -1.5, "park": {"hr": 1.0, "run": 1.0, "k": 1.0, "lf_ft": 330, "cf_ft": 400,
                                                      "rf_ft": 330},
           "weather": {"temp_f": 72, "wind_mph": 0, "dome": False}, "ump_k": 1.0,
           "teams": {"AWY": _team(rng, "AWY"), "HOM": _team(rng, "HOM")}}
    inp.update(kw)
    return inp


def _play(n=1500, inputs=None):
    m = D.Match(inputs or _inputs())
    base = D.base_seed(m.home, m.away, "2026-07-04")
    M = m.pack()
    out, sums = [], [0] * D.NS
    for i in range(n):
        st = [0] * (len(m.players) * D.NS)
        res = D.play(D._rng_for(base, i).random, M, st)
        out.append(res)
        for p in range(len(m.players)):
            for k in range(D.NS):
                sums[k] += st[p * D.NS + k]
    return m, out, sums


# ---- the game -----------------------------------------------------------------------------------------------------
def test_a_game_plays_like_the_league():
    """League-average sides play the league's game: about four and a half runs a side, 38 plate appearances, a
    strikeout in about 22 and a walk in 12, a .240 hitter, about 147 pitches a side, nine innings most nights."""
    m, res, sums = _play(2500)
    games = 2 * len(res)
    pa = sums[D.PA]
    runs = sum(r[0] + r[1] for r in res) / games
    assert 3.7 < runs < 5.2, runs
    assert 36.0 < pa / games < 40.0, pa / games
    assert 0.19 < sums[D.SO] / pa < 0.26 and 0.06 < sums[D.BBS] / pa < 0.10
    assert 0.22 < sums[D.H] / sums[D.AB] < 0.27
    assert 135 < sums[D.NP] / games < 160
    assert 0.04 < sum(1 for r in res if r[2] > 9) / len(res) < 0.15
    # one win and one loss a game, a save in about half
    assert sums[D.W] == len(res) and sums[D.L] == len(res) and 0.3 < sums[D.SV] / len(res) < 0.7
    # every out a pitcher recorded is an out the game made: 27 a side at least (less the walk-off's half)
    outs = sum(st_ for st_ in (sums[D.OUTS],))
    assert outs >= 2 * 26 * len(res)


def test_the_home_half_is_not_played_ahead_and_a_walk_off_ends_it():
    m = D.Match(_inputs())
    base = D.base_seed(m.home, m.away, "x")
    M = m.pack()
    seen_skip = seen_walkoff = False
    for i in range(400):
        st = [0] * (len(m.players) * D.NS)
        rec: list = []
        a, h, inn = D.play(D._rng_for(base, i).random, M, st, rec)[:3]
        halves = {(r[1], r[2]) for r in rec if r[3] == D.START_EV}
        if h > a and (inn, 1) not in halves:
            seen_skip = True                             # the home side led after the top of the last inning
        last_pa = [r for r in rec if r[3] == D.PA_EV][-1]
        if last_pa[14] & D.F_WALKOFF:
            seen_walkoff = True
            assert h - a <= 4 and (h - a == 1 or last_pa[7] == D.HR), (a, h, last_pa)
            assert last_pa[1] >= 9 and last_pa[2] == 1
        assert a != h
    assert seen_skip and seen_walkoff


def test_extra_innings_start_with_a_runner_on_second():
    m = D.Match(_inputs())
    base = D.base_seed(m.home, m.away, "x")
    M = m.pack()
    for i in range(800):
        rec: list = []
        res = D.play(D._rng_for(base, i).random, M, [0] * (len(m.players) * D.NS), rec)
        if res[2] > 9:
            starts = [r for r in rec if r[3] == D.START_EV and r[1] >= 10]
            assert starts and all(r[10] == 2 for r in starts)
            return
    raise AssertionError("no extra-inning game in 800")


def test_the_same_seed_plays_the_same_game_and_a_replay_is_its_game():
    """A replay draws what the game it replays drew: the score, every line, and the record's own events (the page's
    pitches and batted balls come off their own generator)."""
    m = D.Match(_inputs())
    base = D.base_seed(m.home, m.away, "2026-07-04")
    runs = D.simulate(m, 60, base)
    for i in (3, 41):
        g = D.replay(m, base, i)
        assert (g["away"], g["home"]) == (runs.away[i], runs.home[i])
        for (p, s_), arr in runs.lines.items():
            assert g["box"].get(str(p), [0] * D.NS)[s_] == arr[i], (p, s_)
        again = D.replay(m, base, i)
        assert json.dumps(again, sort_keys=True) == json.dumps(g, sort_keys=True)
        # the line score adds to the final
        assert sum(g["line"][0]) == g["away"] and sum(g["line"][1]) == g["home"]


def test_each_pitch_count_ends_the_way_its_plate_appearance_did():
    m = D.Match(_inputs())
    g = D.replay(m, D.base_seed(m.home, m.away, "x"), 7)
    for r in g["plays"]:
        if r[3] != D.PA_EV:
            continue
        pitches, cat = r[16], r[7]
        assert len(pitches) == r[13], r
        balls = strikes = 0
        for _t, mph, _x, _z, call in pitches[:-1]:
            assert 60 < mph < 105
            if call == "B":
                balls += 1
            elif call in ("C", "S") or (call == "F" and strikes < 2):
                strikes += 1
        last = pitches[-1][4]
        assert balls <= 3 and strikes <= 2, r
        if cat == D.K:
            assert last in ("C", "S") and strikes == 2
        elif cat == D.BB:
            assert last == "B" and balls == 3
        elif cat == D.HBP:
            assert last == "H"
        else:
            assert last == "X" and r[17] is not None and len(r[17]) == 6


def test_the_market_and_the_board_anchor_the_game():
    """Calibrated, the games win as often as the moneyline says and score the total; a hitter's hits and home runs
    and a starter's strikeouts land on the board's projections."""
    inp = _inputs()
    inp["teams"]["HOM"]["lineup"][3]["proj"] = {"hits": 1.3, "home_runs": 0.3}
    inp["teams"]["AWY"]["starter"]["proj"] = {"strikeouts": 7.5, "outs": 18.0}
    doc = D.run(inp, trials=4000, date="2026-07-04", cal_trials=1200,
                props=[{"player": "HOM Hitter 4", "team": "HOM", "market": "home_runs", "side": "over",
                        "line": 0.5}])
    want = D._vig_free(-150, 130)
    assert abs(doc["p_home_win"] - want) < 0.035, (doc["p_home_win"], want)
    assert 0.4 < doc["p_over"] + doc["p_push"] / 2 < 0.6, doc["p_over"]
    rows = {r["name"]: r for r in doc["players"]}
    assert abs(rows["HOM Hitter 4"]["lines"]["hits"]["mean"] - 1.3) < 0.15
    assert abs(rows["HOM Hitter 4"]["lines"]["home_runs"]["mean"] - 0.3) < 0.07
    assert abs(rows["AWY Starter"]["lines"]["strikeouts_pitched"]["mean"] - 7.5) < 0.8
    assert abs(rows["AWY Starter"]["lines"]["outs"]["mean"] - 18.0) < 2.0
    prop = doc["props"][0]
    assert prop["market"] == "home_runs" and abs(prop["hit"] - rows["HOM Hitter 4"]["homer"]) < 1e-9
    assert set(doc["replays"]) >= {"typical", "upset"} and doc["replays"]["typical"]["plays"]
    assert 0.3 < doc["p_nrfi"] < 0.75 and set(doc["first_five"]) == {"home", "away", "tie", "runs"}


def test_the_park_the_weather_and_the_umpire_move_the_game():
    hot = D.env_factors({"hr": 1.25, "run": 1.1, "k": 1.0}, {"temp_f": 95, "wind_mph": 12, "wind_dir": "out"}, 1.0)
    cold = D.env_factors({"hr": 0.85, "run": 0.95, "k": 1.0}, {"temp_f": 45, "wind_mph": 12, "wind_dir": "in"}, 1.0)
    dome = D.env_factors({"hr": 1.0}, {"temp_f": 95, "wind_mph": 20, "wind_dir": "out", "dome": True}, 1.0)
    assert hot[D.HR] > 1.6 and cold[D.HR] < 0.7 and dome[D.HR] == 1.0
    tight = D.env_factors({}, {}, 1.06)
    assert tight[D.K] > 1.05 and tight[D.BB] < 0.95
    _m, res_hot, _s = _play(800, _inputs(park={"hr": 1.3, "run": 1.15}, weather={"temp_f": 92, "wind_mph": 10,
                                                                                    "wind_dir": "out"}))
    _m, res_cold, _s = _play(800, _inputs(park={"hr": 0.8, "run": 0.92}, weather={"temp_f": 48, "wind_mph": 10,
                                                                                    "wind_dir": "in"}))
    assert sum(r[0] + r[1] for r in res_hot) > 1.15 * sum(r[0] + r[1] for r in res_cold)


def test_a_starter_leaves_and_the_closer_takes_the_ninth():
    m = D.Match(_inputs())
    base = D.base_seed(m.home, m.away, "x")
    M = m.pack()
    closer_saves = 0
    for i in range(300):
        st = [0] * (len(m.players) * D.NS)
        D.play(D._rng_for(base, i).random, M, st)
        for o in (0, 1):
            s_ = m.starters[o]
            assert st[s_ * D.NS + D.NP] <= D.LIMIT_RANGE[1] + 60
            closer = m.pens[o][0]
            closer_saves += st[closer * D.NS + D.SV]
    assert closer_saves > 40


# ---- the board ----------------------------------------------------------------------------------------------------
def _db_with_league(path, seed=3):
    """A made-up season in the site's own schema: two clubs' plate appearances and pitches, and the rest of the
    league's, enough that the league's own plate appearance is read off the table."""
    from engine import db
    rng = random.Random(seed)
    conn = db.connect(path)
    pa_rows, pitch_rows, bat_rows = [], [], []
    cats = list(range(D.NC))
    ev = {D.K: ("strikeout", ""), D.BB: ("walk", ""), D.HBP: ("hit_by_pitch", ""), D.S1: ("single", "line_drive"),
          D.S2: ("double", "line_drive"), D.S3: ("triple", "line_drive"), D.HR: ("home_run", "fly_ball"),
          D.GO: ("field_out", "ground_ball"), D.FO: ("field_out", "fly_ball"), D.LO: ("field_out", "line_drive"),
          D.PO: ("field_out", "popup")}
    gpk = 100
    teams = ["AWY", "HOM"] + [f"T{i:02d}" for i in range(8)]
    for day in range(1, 29):
        for gi in range(5):
            gpk += 1
            away, home = rng.sample(teams, 2)
            date = f"2026-06-{day:02d}"
            ab = 0
            for half, (bat, fld) in enumerate(((away, home), (home, away))):
                for k in range(38):
                    ab += 1
                    # the ninth man sits a game in four (his bench mate, the tenth, takes his turns)
                    hitter = f"{bat} Hitter {k % 9 + 1}" if k % 9 != 8 or day % 4 else f"{bat} Hitter 10"
                    pitcher = f"{fld} Starter" if k < 24 else f"{fld} Arm {(k // 4) % 5}"
                    inning = 1 + k // 4
                    c = rng.choices(cats, weights=LG)[0]
                    et, traj = ev[c]
                    pa_rows.append((gpk, ab * 2 + half, 2026, date, 1000 + hash(hitter) % 100000, hitter,
                                    "L" if k % 3 == 0 else "R", 5000 + hash(pitcher) % 100000, pitcher, "R",
                                    bat, fld, half, inning, "T" if half == 0 else "B", et, et, 0, 4, 95.0, 20.0,
                                    300.0, traj, "", "", 125.0 + rng.uniform(-60, 60), 120.0 + rng.uniform(-40, 40),
                                    ""))
                    for n in range(1, 5):
                        pitch_rows.append((gpk, ab * 2 + half, n, 2026, date, 5000 + hash(pitcher) % 100000,
                                           1000 + hash(hitter) % 100000, "R", inning, rng.choice(["FF", "SL", "CH"]),
                                           rng.uniform(84, 97), 2300.0, 0.1, 2.5, 3.5, 1.5, 5, "B", 0, 0))
                for k in range(9):
                    hitter = f"{bat} Hitter {k + 1}"
                    bat_rows.append((gpk, 1000 + hash(hitter) % 100000, 2026, date, rng.randint(0, 1),
                                     1 if rng.random() < 0.12 else 0, 1 if rng.random() < 0.03 else 0))
    conn.executemany("INSERT OR IGNORE INTO mlb_pa VALUES (" + ",".join("?" * 28) + ")", pa_rows)
    conn.executemany("INSERT OR IGNORE INTO mlb_pitches VALUES (" + ",".join("?" * 20) + ")", pitch_rows)
    conn.executemany("INSERT OR IGNORE INTO mlb_bat_games VALUES (?,?,?,?,?,?,?)", bat_rows)
    conn.commit()
    return conn


def _board():
    recs = []
    for code in ("AWY", "HOM"):
        for i in range(9):
            for market, proj in (("hits", 1.0 - 0.03 * i), ("total_bases", 1.6 - 0.06 * i)):
                recs.append({"player": f"{code} Hitter {i + 1}", "team": code, "market": market, "projection": proj,
                             "lineup_slot": i + 1, "position": "SS", "side": "over", "line": 0.5,
                             "recommended": i == 0, "headshot": f"https://img/{code}{i}.png"})
        recs.append({"player": f"{code} Starter", "team": code, "market": "strikeouts", "projection": 6.0,
                     "side": "over", "line": 5.5})
    game = {"home": "HOM", "away": "AWY", "date": "2026-07-04", "kickoff": "2026-07-04T23:05:00Z", "total": 8.5,
            "spread": -1.5, "home_ml": -135, "away_ml": 115, "total_posted": True, "spread_posted": True,
            "factors": {"hr": 1.08, "run": 1.03, "k": 0.98}, "park": {"name": "Home Park", "lf_ft": 331,
                                                                      "cf_ft": 404, "rf_ft": 327},
            "weather": {"temp_f": 84, "wind_mph": 9, "wind_dir": "out", "dome": False}, "ump_k_factor": 1.03,
            "pitchers": {"home": {"name": "HOM Starter", "throws": "R"}, "away": {"name": "AWY Starter",
                                                                                    "throws": "L"}},
            "bullpen_rank": {"HOM": 4, "AWY": 26}, "bullpen_fatigue": {"AWY": 3.0}, "live": {"state": "pre"}}
    return {"games": [game, dict(game, total=None, home="X1", away="X2")], "recommendations": recs,
            "injured_list": ["AWY Hitter 9"]}


def test_the_board_reader_builds_a_game_off_the_board_and_the_play_by_play():
    d = tempfile.mkdtemp()
    conn = _db_with_league(os.path.join(d, "h.db"))
    board = _board()
    games = DB.board_games(board)
    assert [(g["away"], g["home"]) for g in games] == [("AWY", "HOM")], "a game with no total is not one"
    g = games[0]
    assert g["park"]["hr"] == 1.08 and g["ump_k"] == 1.03 and abs(g["market"]["p_home"] - 0.5602) < 0.01
    data = DB.read(conn, games, board, injuries=None)
    # the league's plate appearance off the table, each hitter's and pitcher's own off it, the injured man left out
    # of the order (his slot filled from the club's regulars)
    assert abs(sum(data["league"]) - 1.0) < 1e-9
    order = data["lineups"]["AWY"]
    assert len(order) == 9 and "AWY Hitter 9" not in [x[0] for x in order]
    inp = DB.game_inputs(g, data)
    assert inp is not None
    hom = inp["teams"]["HOM"]
    assert [h["spot"] for h in hom["lineup"]] == list(range(1, 10))
    assert hom["lineup"][0]["proj"]["hits"] == 1.0 and hom["lineup"][0]["vsR"] and hom["lineup"][0]["spray"]
    assert hom["starter"]["proj"] == {"strikeouts": 6.0} and hom["starter"]["mix"]
    assert hom["pen"] and all(p["role"] == "RP" for p in hom["pen"])
    assert inp["teams"]["AWY"]["pen_mult"] > inp["teams"]["HOM"]["pen_mult"], "a worse, tired pen gives up more"
    # the key: a moved line is a new game, the drawing's spray is not part of it
    k1 = DB.inputs_key(inp, D.VERSION, 10000)
    inp2 = json.loads(json.dumps(inp))
    inp2["teams"]["HOM"]["lineup"][0]["spray"] = {}
    assert DB.inputs_key(inp2, D.VERSION, 10000) == k1
    inp2["total"] = 9.5
    assert DB.inputs_key(inp2, D.VERSION, 10000) != k1
    doc = D.run(inp, trials=600, date=g["date"], cal_rounds=2, cal_trials=300,
                props=DB.game_props(board, g))
    assert doc["league"] == "mlb" and doc["trials"] == 600 and doc["props"]
    assert doc["park"]["lf_ft"] == 331 and doc["replays"]["typical"]["plays"]


def test_a_play_by_play_row_is_read_as_its_result():
    assert DB.category("strikeout", "") == D.K and DB.category("intent_walk", "") == D.BB
    assert DB.category("home_run", "fly_ball") == D.HR and DB.category("double", "line_drive") == D.S2
    assert DB.category("grounded_into_double_play", "ground_ball") == D.GO
    assert DB.category("sac_fly", "fly_ball") == D.FO and DB.category("field_error", "popup") == D.PO
    assert DB.category("catcher_interf", "") is None
    assert DB.category("force_out", "") == D.GO and DB.category("sac_fly", "") == D.FO


# ---- the build and the record -------------------------------------------------------------------------------------
def test_the_build_plays_a_baseball_board_into_the_members_folder():
    import gzip
    import subprocess
    from engine import simgameboard as SB
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        _db_with_league(str(dbp)).close()
        board = _board()
        first = board["games"][0]
        # a doubleheader's second game, its own starters: its own file and its own grade
        board["games"].append(dict(first, game_number=2, kickoff="2026-07-05T03:05:00Z",
                                   pitchers={"home": {"name": "HOM Arm 1", "throws": "L"},
                                             "away": {"name": "AWY Arm 2", "throws": "R"}}))
        # no probable starter for the road side: not played, and the list says why
        board["games"].append(dict(first, home="T01", away="T02", pitchers={"home": {"name": "T01 Starter"}}))
        bp = Path(d) / "mlb_recommendations.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simdiamond as Dm\n"
                "run = Dm.run\n"
                "Dm.run = lambda *a, **k: run(*a, **dict(k, cal_rounds=2, cal_trials=200))\n"
                "import simgame_build\n"
                "sys.exit(simgame_build.main(['--league', 'mlb', '--board', %r, '--out', %r, '--trials', '300',"
                " '--state', %r]))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Sim Game (MLB): 2 game(s) played" in r.stdout, r.stdout
        one, two = out / "mlb_sim_2026-07-04_AWY_HOM.json", out / "mlb_sim_2026-07-04_AWY_HOM_G2.json"
        a, b = json.loads(one.read_text()), json.loads(two.read_text())
        assert a["league"] == "mlb" and a["trials"] == 300 and a["replays"]["typical"]["plays"]
        assert "game_number" not in a and b["game_number"] == 2
        assert a["roster"][a["starters"][1]][0] == "HOM Starter" and b["roster"][b["starters"][1]][0] == "HOM Arm 1"
        assert all("pa" in p["lines"] for p in a["players"] if p["role"] == "B"), "each hitter's trips to the plate"
        idx = json.loads((out / "mlb_simindex.json").read_text())
        assert idx["league"] == "mlb" and sorted(g["file"] for g in idx["games"]) == [one.name, two.name]
        assert idx["skipped"] == [{"file": "mlb_sim_2026-07-04_T02_T01.json", "away": "T02", "home": "T01",
                                   "date": "2026-07-04", "short": ["T02"]}], idx["skipped"]
        rec = out / "sim_record" / "mlb"
        assert sorted(p.name for p in rec.glob("*.json.gz")) == ["2026-07-04_AWY_HOM.json.gz",
                                                                 "2026-07-04_AWY_HOM_G2.json.gz"]
        kept = json.loads(gzip.open(rec / "2026-07-04_AWY_HOM_G2.json.gz", "rt").read())
        assert kept["sim"]["game_number"] == 2 and kept["inputs"]["league"] == "mlb" and kept["graded"] is None
        assert json.loads((out / "mlb_simrecord.json").read_text())["league"] == "mlb"
        noted = json.loads(state.read_text())
        assert noted["played"] == 2 and noted["missing"] == 1 and set(noted) <= set(SB.STATE_KEYS), noted


def test_the_record_grades_what_the_box_score_keeps_and_each_game_of_a_doubleheader():
    import sqlite3
    from engine import simgameboard as SB, simrecord as REC
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    c.execute("INSERT INTO games VALUES ('mlb', 2026, '2026-07-04', 'AWY@HOM', 'HOM', 'AWY', 5, 3, NULL)")
    c.execute("INSERT INTO games VALUES ('mlb', 2026, '2026-07-04', 'AWY@HOM-G2', 'HOM', 'AWY', 1, 7, NULL)")
    rows = [("HOM Hitter 1", "", "hits", 2), ("HOM Hitter 1", "", "total_bases", 5),
            ("HOM Hitter 1", "", "home_runs", 1),
            ("HOM Hitter 1", "", "pa", 5), ("HOM Starter", "", "strikeouts", 7), ("HOM Starter", "", "outs", 18),
            # the second game of the day: the logs' ids end -G2 (engine/ingest)
            ("HOM Hitter 1", "-G2", "hits", 0), ("HOM Hitter 1", "-G2", "total_bases", 0),
            ("HOM Hitter 1", "-G2", "home_runs", 0), ("HOM Hitter 1", "-G2", "pa", 4)]
    for player, leg, market, v in rows:
        c.execute("INSERT INTO player_game_logs VALUES ('mlb', 2026, '2026-07-04', ?, ?, 'HOM', 'AWY', ?, ?)",
                  (f"{player}-2026-07-04{leg}", player, market, v))
    sim = D.run(_inputs(), trials=600, date="2026-07-04", cal_rounds=2, cal_trials=200,
                props=[{"player": "HOM Hitter 1", "market": "total_bases", "side": "over", "line": 1.5},
                       {"player": "HOM Starter", "market": "strikeouts", "side": "over", "line": 5.5},
                       # a market the logs do not keep is never graded (a missing number is not a zero)
                       {"player": "HOM Hitter 1", "market": "walks", "side": "over", "line": 0.5}])
    sim["date"] = "2026-07-04"                                # the build stamps the game's day on its file
    final = REC.final_for(c, sim, "mlb")
    assert final == {"away": 3, "home": 5, "season": 2026, "period": "2026-07-04", "leg": 1}, final
    lines = REC.lines_for(c, final, "HOM", "AWY", "mlb")
    assert lines == {REC.name_key("HOM Hitter 1"): {"hits": 2.0, "total_bases": 5.0, "home_runs": 1.0, "pa": 5.0},
                     REC.name_key("HOM Starter"): {"strikeouts": 7.0, "outs": 18.0}}, lines
    row = REC.grade_game(sim, final, lines, key="k")
    assert row["final"] == {"away": 3, "home": 5} and row["pit"]["margin"] is not None
    assert row["pit"]["total"] is not None
    got = {(p["name"], p["stat"]): p["actual"] for p in row["players"]}
    assert got == {("HOM Hitter 1", "hits"): 2.0, ("HOM Hitter 1", "total_bases"): 5.0,
                   ("HOM Hitter 1", "home_runs"): 1.0, ("HOM Hitter 1", "pa"): 5.0,
                   ("HOM Starter", "outs"): 18.0, ("HOM Starter", "strikeouts_pitched"): 7.0}, got
    assert [(t["name"], t["hit"]) for t in row["tds"]] == [("HOM Hitter 1", 1.0)], "his home run chance, graded"
    assert [(p["market"], p["result"]) for p in row["props"]] == [("total_bases", 1.0), ("strikeouts", 1.0)]
    summ = REC.summary([row])
    assert {"total_bases", "pa", "outs", "strikeouts_pitched"} <= set(summ["players"]) and summ["tds"]["n"] == 1
    # the day's second game reads its own final and its own lines
    two = dict(sim, game_number=2)
    final2 = REC.final_for(c, two, "mlb")
    assert final2 == {"away": 7, "home": 1, "season": 2026, "period": "2026-07-04", "leg": 2}, final2
    assert REC.lines_for(c, final2, "HOM", "AWY", "mlb") == {
        REC.name_key("HOM Hitter 1"): {"hits": 0.0, "total_bases": 0.0, "home_runs": 0.0, "pa": 4.0}}
    assert REC.path_for("/x", "2026-07-04", "AWY", "HOM", "mlb", 2).name == "2026-07-04_AWY_HOM_G2.json.gz"
    assert REC.path_for("/x", "2026-07-04", "AWY", "HOM", "mlb").name == "2026-07-04_AWY_HOM.json.gz"
    assert SB.file_name({"date": "2026-07-04", "away": "AWY", "home": "HOM", "game_number": 2}, "mlb") == \
        "mlb_sim_2026-07-04_AWY_HOM_G2.json"
    assert REC.record_name("mlb") == "mlb_simrecord.json" and SB.state_path("mlb").name == "simgame_mlb.json"


# ---- the page -----------------------------------------------------------------------------------------------------
def _node():
    import shutil
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def _page(sim: dict, body: str) -> dict:
    """Runs ``body`` (JavaScript with `sim` and `T`, the page's own pieces) against js/simdiamond.js in Node and returns
    what it prints (one JSON line). The program goes through a file: the page and the sim are too long for an
    argument."""
    import subprocess
    js = (ROOT / "web" / "js" / "simdiamond.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));\n"
            "const T = window.QBSimDiamond._test;\n" + body)
    with tempfile.TemporaryDirectory() as d:
        pj, sj = Path(d) / "p.js", Path(d) / "s.json"
        pj.write_text(prog)
        sj.write_text(json.dumps(sim))
        r = subprocess.run([_node(), str(pj), str(sj)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_the_page_plays_each_pitch_and_its_box_score_is_the_engines():
    """The page plays the replay pitch by pitch (each pitch its own moment, the last one with how the at-bat ended), and
    the box score it builds from the rows is the engine's own, to the hit: read before the final, every hitter's and
    pitcher's counts match the replay's box."""
    if not _node():
        print("      (skipped: no node)")
        return
    sim = D.run(_inputs(), trials=1500, date="2026-07-04", cal_rounds=2, cal_trials=300)
    got = _page(sim, """
const out = {};
for (const [kind, g] of Object.entries(sim.replays)) {
  const steps = T.stepsOf(g);
  const rows = g.plays;
  const want = rows.reduce((a, r) => a + (r[3] === 0 ? Math.max(1, (r[16] || []).length) : 1), 0);
  // the moment before the final: every plate appearance played
  const t = T.tally(sim, g, steps, steps.length - 2);
  const ix = {}; sim.stats.forEach((n, i) => { ix[n] = i; });
  const bad = [];
  for (const [i, row] of Object.entries(g.box)) {
    const x = t.P.get(Number(i)) || {};
    const pairs = [["pa", "pa"], ["ab", "ab"], ["h", "hits"], ["hr", "home_runs"], ["rbi", "rbis"], ["bb", "walks"],
      ["so", "strikeouts"], ["r", "runs"], ["sb", "stolen_bases"], ["cs", "caught_stealing"], ["tb", "total_bases"],
      ["outs", "outs"], ["soa", "strikeouts_pitched"], ["bba", "walks_allowed"], ["ha", "hits_allowed"],
      ["np", "pitches"], ["bf", "batters_faced"]];
    pairs.forEach(([a, b]) => {
      if ((x[a] || 0) !== row[ix[b]]) bad.push([sim.roster[i][0], a, x[a] || 0, row[ix[b]]]);
    });
  }
  const last = T.tally(sim, g, steps, steps.length - 1);
  // a moment inside an at-bat: its pitches so far on the page, and the count
  const mid = steps.findIndex((x) => !x.done && x.k === 2);
  const st = { sim, game: g, steps, s: mid, file: "f", kind };
  const d = T.dOf(st);
  const pitchRows = d.events.filter((e) => e.kind === "pitch");
  out[kind] = { steps: steps.length, want, bad, score: last.score, final: [g.away, g.home], hits: last.hits,
    ghits: g.hits, midPitches: pitchRows.length,
    midDone: d.events.some((e) => e.kind === "atbat" && e.at_bat === pitchRows[0].at_bat),
    live: d.live, cur: d.current.batter, plays: d.plays.length,
    finalBanner: (T.bannerFor({ sim, game: g, steps }, steps.length - 1) || {}).title };
}
console.log(JSON.stringify(out));
""")
    for kind, x in got.items():
        assert x["steps"] == x["want"], (kind, x["steps"], x["want"])
        assert not x["bad"], (kind, x["bad"][:8])
        assert x["score"] == x["final"] and x["hits"] == x["ghits"], (kind, x)
        assert x["midPitches"] == 2 and not x["midDone"], (kind, x)
        assert x["live"]["state"] == "live" and x["cur"], (kind, x)
        assert x["finalBanner"].startswith("FINAL"), (kind, x["finalBanner"])
    assert "typical" in got and len(got) >= 3


def test_the_page_names_each_result_as_the_live_feed_does():
    if not _node():
        print("      (skipped: no node)")
        return
    rows = {"k": [1, 1, 0, 0, 0, 0, 1, D.K, 0, 1, 0, 0, 0, 3, 0, []],
            "hr": [2, 1, 0, 0, 0, 0, 1, D.HR, 2, 1, 0, 2, 0, 3, 0, [3]],
            "gidp": [3, 1, 0, 0, 0, 0, 1, D.GO, 0, 2, 0, 0, 0, 1, D.F_DP, []],
            "sf": [4, 1, 0, 0, 0, 0, 1, D.FO, 1, 2, 0, 1, 0, 1, D.F_SF, [5]],
            "err": [5, 1, 0, 0, 0, 0, 1, D.GO, 0, 1, 1, 0, 0, 1, D.F_ERR, []],
            "po": [6, 1, 0, 0, 0, 0, 1, D.PO, 0, 1, 0, 0, 0, 1, 0, []]}
    got = _page({"stats": []}, "const rows = " + json.dumps(rows) + ";\n"
                 "const out = {}; for (const [k, r] of Object.entries(rows)) out[k] = T.eventOf(r);\n"
                 "out.count = T.countOf([['FF',95,0,2,'B'],['SL',85,0,2,'F'],['SL',85,0,2,'F'],['CH',86,0,2,'F'],"
                 "['FF',95,0,2,'S']], 5);\nout.bases = T.basesOf(5);\nconsole.log(JSON.stringify(out));")
    assert got["k"] == ["Strikeout", "strikeout"] and got["hr"] == ["Home Run", "home_run"]
    assert got["gidp"] == ["Grounded Into DP", "grounded_into_double_play"] and got["sf"] == ["Sac Fly", "sac_fly"]
    assert got["err"] == ["Field Error", "field_error"] and got["po"] == ["Pop Out", ""]
    assert got["count"] == [1, 3], "a foul with two strikes is no third strike"
    assert got["bases"] == [1, 3]
    # the field order the page reads is the engine's
    assert D.FIELDS[:16] == ("n", "inning", "half", "kind", "side", "a", "b", "cat", "rbi", "outs", "bases", "away",
                             "home", "pitches", "flag", "scored")


def test_our_picks_are_followed_through_the_game_in_the_park():
    """The lineups panel follows each of our picks through the game being played (picksNowHTML): a hitter's number or a
    pitcher's off his own line so far, won once an over clears the line or lost once an under passes it, the rest at
    the final."""
    if not _node():
        print("      (skipped: no node)")
        return
    sim = {"roster": [["Lead Off", 0, "CF"], ["Big Bat", 1, "1B"], ["Home Ace", 1, "P"]],
           "props": [{"player": "Lead Off", "market": "hits", "side": "OVER", "line": 0.5},
                     {"player": "Big Bat", "market": "total_bases", "side": "UNDER", "line": 1.5},
                     {"player": "Home Ace", "market": "strikeouts", "side": "OVER", "line": 6.5},
                     {"player": "Big Bat", "market": "singles", "side": "UNDER", "line": 0.5},
                     {"player": "Lead Off", "market": "fantasy_score", "side": "OVER", "line": 7.5}]}
    body = ("const T_ = { P: new Map([[0, {h: 1, tb: 1}], [1, {h: 1, tb: 4, hr: 1}], [2, {soa: 5, outs: 15}]]) };\n"
            "process.stdout.write(JSON.stringify({mid: T.picksNowHTML(sim, T_, false),"
            " end: T.picksNowHTML(sim, T_, true)}));")
    got = _page(sim, body)
    mid, end = got["mid"], got["end"]
    assert "OUR PICKS IN THIS GAME" in mid and mid.count('class="sg-bx-row sg-pk') == 4 and "FANTASY" not in mid
    assert 'sg-pk hit"><small>OVER 0.5 HITS</small><b>Lead Off</b><span>1 ✓' in mid, mid
    assert 'sg-pk miss"><small>UNDER 1.5 TOTAL BASES</small><b>Big Bat</b><span>4 ✗' in mid, mid
    # a home run is no single: the under holds until the final, then wins
    assert '"sg-bx-row sg-pk"><small>UNDER 0.5 SINGLES</small><b>Big Bat</b><span>0</span>' in mid, mid
    assert 'sg-pk hit"><small>UNDER 0.5 SINGLES</small><b>Big Bat</b><span>0 ✓' in end, end
    # the pitcher's strikeouts are his own (soa), short of the line at the final
    assert 'sg-pk miss"><small>OVER 6.5 STRIKEOUTS</small><b>Home Ace</b><span>5 ✗' in end, end
    js = (ROOT / "web" / "js" / "simdiamond.js").read_text()
    assert "picksNowHTML(sim, T_, !!T_.over)" in js


def test_the_game_in_brief_in_the_park():
    """2026-12-02 (js/simdiamond.js recapOf, as js/simgame.js's): the game shown in a few sentences, closed under the
    park until opened: the final, the hit that put the winner ahead for good (a solo shot, a two-run double), the big
    bats off the game's own box."""
    import subprocess
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simdiamond.js").read_text()
    # n, inning, half, kind, side, batter, pitcher, result, rbi, outs, bases, away, home, pitches, flags, scored,
    # the pitches, the ball in play: the visitors' solo home run in the first, the home side's two-run double in the
    # bottom of the seventh
    pitch = [["FF", 95.0, 0.0, 2.5, "X"]]
    rows = [[1, 1, 0, 0, 0, 0, 8, 6, 1, 0, 0, 1, 0, 1, 0, [0], pitch, [100, 100, 380, "fly_ball", 105, 28]],
            [2, 7, 1, 0, 1, 5, 9, 4, 2, 1, 0, 1, 2, 1, 0, [5, 6], pitch, [150, 150, 300, "line_drive", 100, 12]]]
    roster = [["Away Zero", 0, "B", "CF", "1"], ["Away One", 0, "B", "SS", "2"], ["Away Two", 0, "B", "C", "3"],
              ["Away Three", 0, "B", "1B", "4"], ["Away Four", 0, "B", "LF", "5"], ["Home Five", 1, "B", "CF", "6"],
              ["Home Six", 1, "B", "SS", "7"], ["Home Seven", 1, "B", "C", "8"], ["Home Ace", 1, "P", "P", "9"],
              ["Away Ace", 0, "P", "P", "10"]]
    sim = {"league": "mlb", "away": "AWY", "home": "HOM", "roster": roster, "starters": [9, 8]}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimDiamond._test;\n"
            "process.stdout.write(JSON.stringify([T.recapOf(I.sim, {away: 1, home: 2, innings: 9, plays: I.rows}),\n"
            "  T.recapOf(I.sim, {away: 1, home: 2, innings: 11, plays: I.rows})]));")
    r = subprocess.run([node, "-e", prog], input=json.dumps({"rows": rows, "sim": sim}), capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr
    nine, extra = json.loads(r.stdout)
    assert nine.startswith("<p>HOM beat AWY 2–1. HOM went ahead for good in the bottom of the seventh on Home Five’s "
                           "two-run double."), nine
    assert "Away Zero (AWY) went 1 for 1 with a home run and one RBI" in nine, nine
    assert extra.startswith("<p>HOM beat AWY 2–1 in 11 innings."), extra
    assert "        ${recapBlock(sim, st.game)}\n        <section class=\"srk-cards\" id=\"sdm-cards\"" in js


def test_a_reader_follows_a_player_in_the_park():
    """2026-12-02: a man in either lineup, or the pitcher on the mound, is followed (js/simdiamond.js renderOrder,
    wire), and "Next: <name>" jumps to the first pitch of his next plate appearance (a pitcher's: the next man he
    faces) or his next steal try (touchOf); an inning's start or end is nobody's."""
    import subprocess
    # n, inning, half, kind, side, a, b: 7 bats against 3, 8 steals on 3, 3 ends the inning on the mound, a sub
    rows = [[0, 1, 0, 0, 0, 7, 3], [1, 1, 0, 1, 0, 8, 3], [2, 1, 0, 6, 0, -1, 3], [3, 2, 0, 4, 1, -1, 9]]
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simdiamond.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimDiamond._test;\n"
            "process.stdout.write(JSON.stringify([7, 3, 8, 9].map((p) => R.map((r) => T.touchOf(r, p)))"
            ".concat([R.map((r) => T.touchOf(r, null))])));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(rows), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    seven, three, eight, nine, none = json.loads(r.stdout)
    assert seven == [True, False, False, False] and three == [True, True, False, False]
    assert eight == [False, True, False, False] and nine == [False] * 4 and none == [False] * 4
    assert 'data-sdm-follow="${p}" role="button" tabindex="0"' in js and 'data-sdm-follow="${m}"' in js
    assert 'if (what === "touch") return stepTo(st, nextWhere(st, (x) => x.k <= 1 && touchOf(rows[x.j], st.follow)));' in js
    assert 'data-sdm="touch" title="Jump to his next at-bat" hidden>Next at-bat</button>' in js


def test_the_sim_pages_open_for_baseball():
    """The Sim tab opens for the MLB, the game page carries the button, the list and the record read the league's own
    files, and the page loads js/simdiamond.js for a baseball game; a doubleheader's later game opens its own file."""
    app = (ROOT / "web" / "js" / "app.js").read_text()
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    sg = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'nfl: [], mlb: ["race"],' in app
    assert 'const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport)' in det
    assert 'mlb: "mlb_simindex.json"' in sg and 'mlb: "mlb_simrecord.json"' in sg
    assert 'loadRoom("js/simdiamond.js")' in sg and "window.QBSimDiamond.mount(el, ctx, KIT, head)" in sg
    assert '${leg > 1 && leg < 10 ? `_G${leg}` : ""}.json`' in sg
    css = (ROOT / "web" / "css" / "simgame.css").read_text()
    assert ".sdm-main" in css and ".sdm-mound" in css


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
