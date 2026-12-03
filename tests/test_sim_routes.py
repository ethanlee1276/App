"""Each pass in the Sim Game runs a route (engine/simroutes, engine/simgame, web/js/simgame.js).

Ethan, 2026-12-01: "Make sure we are using the route charts and shit for each player too too kinds guess what routes
players can be running and shit like that. And we can go more in depth on that and look at defense and how they
guard certain players and teams as a whole."

What is held here:
  * the routes come from the route chart's table: the league's routes by who runs them, each receiver's own routes
    and depth, each defense's targets against it by depth;
  * a receiver's own catch rate and yards a catch are kept whatever his routes (the board's projections set them);
  * his own routes and his depth tilt his mix, and an offense leans toward the depth a defense gives up the most at;
  * every throw a replayed game records says its route and how far the ball went, and the play adds up;
  * the page says the route and draws it.

Run directly: `python3 tests/test_sim_routes.py`
"""
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402
from engine import simroutes as R  # noqa: E402


def _sim_tests():
    """The Sim Game's own test helpers (tests/test_sim_game.py), read when a test asks: a test file imports no
    module beside the app's own at the top (tests/test_doctor)."""
    import importlib
    return importlib.import_module("test_sim_game")


#: The league's routes, roughly as 2025 charted them: (targets, air yards, its spread, caught, after the catch, picked)
NUMS = {"QUICK OUT": (3475, 5.5, 3.0, 0.75, 3.0, 0.01), "HITCH/CURL": (3363, 8.5, 3.5, 0.72, 2.5, 0.015),
        "GO": (1690, 27.0, 8.0, 0.38, 4.0, 0.04), "SCREEN": (1680, -2.0, 2.0, 0.88, 7.5, 0.005),
        "IN/DIG": (1653, 13.0, 4.0, 0.62, 3.5, 0.03), "DEEP OUT": (1396, 14.0, 4.0, 0.6, 2.5, 0.03),
        "SHALLOW CROSS/DRAG": (1244, 3.5, 2.0, 0.8, 5.5, 0.01), "SLANT": (1158, 6.0, 3.0, 0.7, 4.5, 0.02),
        "POST": (1100, 20.0, 7.0, 0.5, 5.0, 0.035), "SWING": (979, -1.0, 2.0, 0.85, 5.5, 0.005),
        "CORNER": (803, 17.0, 6.0, 0.52, 3.0, 0.03), "WHEEL": (174, 15.0, 6.0, 0.5, 6.0, 0.02),
        "TEXAS/ANGLE": (156, 4.0, 2.0, 0.72, 4.0, 0.01)}
BASE = {"behind": [3000.0, 2550.0, 18000.0], "short": [9000.0, 6700.0, 55000.0], "mid": [5000.0, 2900.0, 45000.0],
        "deep": [2500.0, 900.0, 26000.0]}


def _routes(defense=None, players=None) -> dict:
    lg = {g: {r: list(v) for r, v in NUMS.items()} for g in ("WR", "TE")}
    lg["RB"] = {r: list(NUMS[r]) for r in ("SWING", "SCREEN", "TEXAS/ANGLE", "WHEEL", "SHALLOW CROSS/DRAG")}
    return {"league": lg, "players": players or {}, "base": BASE, "defense": defense or {}}


def _expect(tab):
    """A table's catch rate and yards a catch across its routes."""
    prev, c, y = 0.0, 0.0, 0.0
    for k, cum, air, _sd, catch, yac, _f in tab:
        p = cum - prev
        prev = cum
        c += p * catch
        y += p * catch * (air + yac)
    return c, y / c


def test_a_receiver_keeps_his_own_catch_rate_and_yards_a_catch():
    for pos, catch, ypc in (("WR", 0.66, 13.0), ("WR", 0.58, 16.5), ("TE", 0.74, 10.0), ("RB", 0.8, 7.5)):
        tab = R.table(_routes(), "HOM", "AWY", "Somebody", pos, catch, ypc)
        c, y = _expect(tab)
        assert abs(c - catch) < 0.005, (pos, c, catch)
        assert abs(y - ypc) / ypc < 0.06, (pos, y, ypc)
        assert tab[-1][1] == 1.0 and all(0 <= t[0] < len(R.ROUTES) for t in tab)
    # a back runs a back's routes
    rb = {R.ROUTES[t[0]] for t in R.table(_routes(), "HOM", "AWY", "A Back", "RB", 0.8, 7.5)}
    assert rb <= {"SWING", "SCREEN", "TEXAS/ANGLE", "WHEEL", "SHALLOW CROSS/DRAG"}, rb


def _share(tab, names):
    prev, out = 0.0, 0.0
    for t in tab:
        if R.ROUTES[t[0]] in names:
            out += t[1] - prev
        prev = t[1]
    return out


def test_his_own_routes_and_his_depth_tilt_his_mix():
    deep = {"GO", "POST"}
    plain = _share(R.table(_routes(), "HOM", "AWY", "X", "WR", 0.62, 13.0), deep)
    runner = {"HOM": {"Burner": {"routes": {"GO": 40, "POST": 20, "HITCH/CURL": 10}, "bands": {}}}}
    burner = _share(R.table(_routes(players=runner), "HOM", "AWY", "Burner", "WR", 0.62, 13.0), deep)
    assert burner > plain * 1.8, (burner, plain)
    # this season has no charted routes: his targets' depth alone tilts the league's mix
    rookie = {"HOM": {"Rookie": {"routes": {}, "bands": {"deep": 30, "short": 10}}}}
    tilted = _share(R.table(_routes(players=rookie), "HOM", "AWY", "Rookie", "WR", 0.62, 13.0), deep)
    assert tilted > plain * 1.3, (tilted, plain)


def test_the_offense_leans_toward_the_depth_a_defense_gives_up():
    deep = {"GO", "POST"}
    soft = {"AWY": {"deep": [200.0, 100.0, 4400.0], "short": [500.0, 370.0, 3000.0]}}   # deep: 22 a target, league 10.4
    plain = R.table(_routes(), "HOM", "AWY", "X", "WR", 0.62, 13.0)
    lean = R.table(_routes(defense=soft), "HOM", "AWY", "X", "WR", 0.62, 13.0)
    assert _share(lean, deep) > _share(plain, deep) * 1.15, (_share(lean, deep), _share(plain, deep))
    # and a throw deep against it is caught more often than his other throws' share of his catches would say
    go = lambda tab: next(t for t in tab if R.ROUTES[t[0]] == "GO")[4]  # noqa: E731
    assert go(lean) > go(plain), (go(lean), go(plain))
    # his catch rate is still his
    assert abs(_expect(lean)[0] - 0.62) < 0.005


def test_read_takes_it_from_the_route_chart():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE targets (sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, air_yards REAL, complete INTEGER, yac REAL, yards REAL, "
              "interception INTEGER, route TEXT)")
    rows = []
    for i in range(30):
        rows.append(("nfl", 2025, "5", "g", f"a{i}", "Deep Threat", "HOM", "AWY", "WR", 28.0, i % 3 == 0, 3.0,
                     31.0 if i % 3 == 0 else 0.0, 0, "GO"))
        rows.append(("nfl", 2025, "5", "g", f"b{i}", "Slot Man", "HOM", "AWY", "WR", 5.0, 1, 4.0, 9.0, 0, "SLANT"))
    # this season: no routes, but depth, and the defense's targets against it
    for i in range(10):
        rows.append(("nfl", 2026, "9", "h", f"c{i}", "Deep Threat", "HOM", "XXX", "WR", 25.0, 0, None, 0.0, 0, ""))
        rows.append(("nfl", 2026, "9", "h", f"d{i}", "Somebody", "BBB", "AWY", "TE", 12.0, 1, 2.0, 14.0, 0, ""))
    c.executemany("INSERT INTO targets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    d = R.read(c, ["HOM", "AWY"], 2026)
    assert set(d["league"]["WR"]) == {"GO", "SLANT"} and d["league"]["WR"]["GO"][0] == 30
    assert abs(d["league"]["WR"]["GO"][1] - 28.0) < 1e-6 and abs(d["league"]["WR"]["GO"][3] - 1 / 3) < 0.01
    deep = d["players"]["HOM"]["Deep Threat"]
    assert deep["routes"] == {"GO": 30} and deep["bands"]["deep"] == 30 + 2 * 10
    assert d["defense"]["AWY"]["mid"][0] == 10.0 + 0 and d["base"]["deep"][0] > 0
    # a database the route chart was never built on reads nothing
    assert R.read(sqlite3.connect(":memory:"), ["HOM"], 2026) == {}
    # the game keeps its own players only
    g = R.for_game(d, "HOM", "AWY", {"HOM": {"Deep Threat"}, "AWY": set()})
    assert set(g["players"]["HOM"]) == {"Deep Threat"} and g["players"]["AWY"] == {}


def test_a_passer_and_a_defense_set_the_sacks_and_the_picks():
    # the league: one sack in fifteen dropbacks, one pick in forty throws
    press = {"league": [15000.0, 1000.0, 14000.0, 350.0],
             "teams": {"HOM": {"off": [500.0, 30.0, 470.0, 9.0]}, "AWY": {"def": [500.0, 55.0, 445.0, 20.0]}},
             "qbs": {"Sacked Often": [450.0, 50.0, 400.0, 6.0]}}
    s0, i0 = 0.066, 0.022
    plain = R.rates(press, "XXX", "YYY", "Nobody", s0, i0)
    assert plain == (s0, i0)
    # a defense that sacks and picks more than the league: more of both, shrunk toward the league
    s, i = R.rates(press, "XXX", "AWY", "Nobody", s0, i0)
    assert s0 < s < s0 * (55 / 500) / (1000 / 15000) and i0 < i, (s, i)
    # this passer is sacked more than his team: his own dropbacks count
    s2, _ = R.rates(press, "HOM", "AWY", "Sacked Often", s0, i0)
    s3, _ = R.rates(press, "HOM", "AWY", "Somebody Else", s0, i0)
    assert s2 > s3, (s2, s3)
    # never past twice or half the league's
    wild = {"league": [1000.0, 60.0, 900.0, 20.0], "teams": {"AWY": {"def": [9000.0, 5000.0, 4000.0, 3000.0]}}}
    assert R.rates(wild, "XXX", "AWY", "Nobody", s0, i0) == (round(s0 * 2, 5), round(i0 * 2, 5))
    assert R.rates({}, "HOM", "AWY", "Nobody", s0, i0) == (s0, i0)


def _inputs_with_routes(**kw):
    inp = _sim_tests()._inputs(**kw)
    inp["routes"] = _routes(defense={"AWY": {"deep": [200.0, 100.0, 4400.0]}})
    return inp


def test_every_throw_says_its_route_and_how_far_the_ball_went():
    out = S.run(_inputs_with_routes(), trials=800, date="2026-12-07", cal_rounds=2, cal_trials=400)
    seen = set()
    for kind, g in out["replays"].items():
        for r in g["plays"]:
            assert len(r) == len(S.FIELDS), (kind, r)
            if r[7] in (S.PASS, S.INC, S.INTERCEPTED) and r[10] >= 0:
                assert 0 <= r[S.RT] < len(R.ROUTES), (kind, r)
                seen.add(r[S.RT])
                if r[7] == S.PASS and not r[11] & S.F_HAIL:
                    # the yards: at least the depth of the throw (the run after the catch adds), or the score
                    assert r[8] >= min(r[S.AIR], 100 - r[6]) - 1 or r[8] == 100 - r[6], (kind, r)
            elif r[7] not in (S.PASS, S.INC, S.INTERCEPTED):
                assert r[S.RT] == -1, (kind, r)
        # the plays still add up to the engine's own box score
        assert _sim_tests()._box_from_plays(g["plays"]) == {int(p): v for p, v in g["box"].items()}, kind
    assert len(seen) >= 6, seen


def test_with_routes_the_players_still_do_what_the_board_says():
    proj = {"HOM": {"HOM Receiver 1": {"receptions": 7.5, "rec_yds": 92.0}}}
    inp = _inputs_with_routes(proj=proj)
    # the engine's own four rounds (CAL_ROUNDS): with three, the last round's games run 0.7-1.4 points above the
    # main run's for this match on the engines before and after a run's body (VERSION 9), and the home side landed
    # 1.0-1.3 under its 26.5
    out = S.run(inp, trials=2000, date="2026-12-07", cal_rounds=4, cal_trials=500)
    rec = next(p for p in out["players"] if p["name"] == "HOM Receiver 1")["lines"]
    assert abs(rec["receptions"]["mean"] - 7.5) / 7.5 < 0.1, rec["receptions"]
    assert abs(rec["rec_yds"]["mean"] - 92) / 92 < 0.12, rec["rec_yds"]
    for side in ("home", "away"):
        assert abs(out["points"][side] - out["implied"][side]) < 1.3, (out["points"], out["implied"])


def test_the_page_says_the_route_and_draws_it():
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    words = re.search(r"const ROUTE_WORDS = \[([^\]]*)\]", js).group(1)
    assert [w.strip().strip('"') for w in words.split(",")] == [w.upper() for w in R.ROUTE_WORDS]
    assert js.count("    (a) => [[0, 0]") == len(R.ROUTES)
    assert "RT = 17, AIR = 18" in js and S.RT == 17 and S.AIR == 18 and S.FIELDS[17:] == ("rt", "air")
    assert "ON A ${ROUTE_WORDS[routeOf(r)]}" in js and "fr.route" in js


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
