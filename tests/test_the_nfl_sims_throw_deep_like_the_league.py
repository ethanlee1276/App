"""The NFL sims throw deep as the league does: a charted route's depth is drawn from the route's own shape and a deep
ball is caught less often the deeper it goes (engine/simgame _depth_table, _shape_table, DEPTH_N, DEPTH_Z_MAX;
engine/simroutes DEPTH_SKEW, CATCH_DEPTH, SHAPE_P, SHAPE_MIN, _shape).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2025 regular season's charted targets (nflverse participation's routes against play-by-play's air
yards, 16,894) and the league's own route table, the sims drew a route's depth on a bell curve cut at three spreads:
40 yards in the air on 0.90% of charted targets and 50 on 0.05%, where the league's went 1.64% and 0.21%; and a deep
ball was caught as often as a short one on the same route, where a go caught averages 22.8 yards in the air against
the go thrown's 24.7. What is held here:
  * a route's depth draw has mean 0 and spread 1, the route's own skew, and no throw past DEPTH_Z_MAX spreads;
  * the route chart carries each route's own shape where it has SHAPE_MIN charted targets, a game's slice keeps it,
    and the game draws from it;
  * on the field a deep route runs past two and a half spreads as the league's do (the cut bell curve: 0.3%), and
    a go's and a post's catches sit shallower than their throws;
  * the engine says it plays differently (VERSION 7), so every kept game is played again.

Run directly: `python3 tests/test_the_nfl_sims_throw_deep_like_the_league.py`
"""
from __future__ import annotations

import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402
from engine import simroutes as R  # noqa: E402

_GAMES: dict = {}


def _helpers(name: str):
    """A sibling test file's helpers, read when a test asks (a test imports nothing beside the app at the top)."""
    import importlib
    return importlib.import_module(name)


def _moments(xs):
    n = len(xs)
    mu = sum(xs) / n
    sd = (sum((x - mu) ** 2 for x in xs) / n) ** 0.5
    sk = sum(((x - mu) / sd) ** 3 for x in xs) / n
    return mu, sd, sk


def _post_shape() -> list:
    """A post's depth as the 2025 league's charted posts run (two throws: a dig's depth and a shot's), at SHAPE_P."""
    return [-1.946, -1.552, -1.509, -1.295, -1.209, -1.038, -0.866, -0.78, -0.694, -0.609, -0.523, -0.437, -0.351,
            -0.265, -0.18, -0.094, 0.078, 0.164, 0.421, 0.764, 1.279, 1.708, 2.137, 2.414, 2.608, 2.737, 2.865]


def _games(n: int = 300):
    """The suite's game played with the route chart's fixture and a post of the league's own shape: (match, [(route,
    air, caught)])."""
    if "routes" not in _GAMES:
        inp = _helpers("test_sim_game")._inputs(spread=-3.0, total=45.0)
        routes = _helpers("test_sim_routes")._routes()
        routes["shape"] = {"POST": _post_shape()}
        inp["routes"] = routes
        m = S.Match(inp)
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
        M = m.pack()
        out = []
        for i in range(n):
            rec, rx = [], []
            S.play(random.Random(80_000 + i).random, M, [0] * (len(m.players) * S.NS), rec, rx)
            thrown = [r for r in rec if r[7] in (S.PASS, S.INC, S.INTERCEPTED)]
            for r, (rt, air) in zip(thrown, rx):
                if rt >= 0 and not r[11] & S.F_HAIL:
                    out.append((R.ROUTES[rt], air, r[7] == S.PASS, 100 - r[6]))
        _GAMES["routes"] = (m, out)
    return _GAMES["routes"]


def test_a_routes_depth_draw_has_its_own_skew_and_is_held():
    flat = S._depth_table(0.0)
    assert len(flat) == S.DEPTH_N
    mu, sd, sk = _moments(flat)
    assert abs(mu) < 1e-9 and abs(sd - 1.0) < 1e-9 and abs(sk) < 1e-6 and 3.2 < max(flat) < 3.4
    post = S._depth_table(R.DEPTH_SKEW["POST"])
    mu, sd, sk = _moments(post)
    assert abs(mu) < 1e-9 and abs(sd - 1.0) < 1e-9 and 0.7 < sk < 1.1, sk
    assert max(post) <= S.DEPTH_Z_MAX + 0.05, "no post thrown 78 yards in the air"
    # the cut bell curve put 0.3% of throws past two and a half spreads; the league's routes 0.7-2.6%
    assert 0.015 < sum(1 for z in post if z >= 2.5) / S.DEPTH_N < 0.03
    # the league's skews and catches by depth: the post runs longest to the right of the deep routes, and every deep
    # route is caught less often the deeper it goes
    assert R.DEPTH_SKEW["POST"] > R.DEPTH_SKEW["GO"] > 0
    assert all(R.CATCH_DEPTH[r] < 0 for r in ("GO", "POST", "CORNER", "DEEP OUT"))
    assert R.CATCH_DEPTH["POST"] < R.CATCH_DEPTH["GO"] < R.CATCH_DEPTH_ELSE / 2


def test_the_route_chart_carries_each_routes_shape():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE targets (sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, air_yards REAL, complete INTEGER, yac REAL, yards REAL, "
              "interception INTEGER, route TEXT)")
    rows = []
    for i in range(R.SHAPE_MIN + 60):          # a go: mostly 15-30 yards, one in six a shot at 40-50
        air = 15.0 + (i % 16) if i % 6 else 40.0 + (i % 11)
        rows.append(("nfl", 2025, "5", "g", f"a{i}", "Deep Threat", "HOM", "AWY", "WR", air, i % 3 == 0, 3.0, air,
                     0, "GO"))
    for i in range(R.SHAPE_MIN - 1):           # a slant one short of a shape of its own
        rows.append(("nfl", 2025, "5", "g", f"b{i}", "Slot Man", "HOM", "AWY", "WR", 4.0 + i % 5, 1, 4.0, 9.0, 0,
                     "SLANT"))
    c.executemany("INSERT INTO targets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    d = R.read(c, ["HOM", "AWY"], 2026)
    assert set(d["shape"]) == {"GO"}, "a route short of SHAPE_MIN draws the skew of DEPTH_SKEW instead"
    go = d["shape"]["GO"]
    assert len(go) == len(R.SHAPE_P) and go == sorted(go)
    assert go[-1] > 1.5 and go[0] > -1.5, "the shots past one and a half spreads, nothing as far short"
    g = R.for_game(d, "HOM", "AWY", {"HOM": {"Deep Threat"}, "AWY": set()})
    assert g["shape"] == d["shape"]
    # the game draws between the shape's points: its slices sit where the shape says, set back to mean 0, spread 1
    t = S._shape_table(go)
    mu, sd, sk = _moments(t)
    assert abs(mu) < 1e-9 and abs(sd - 1.0) < 1e-9 and sk > 0.5
    k = R.SHAPE_P.index(0.9)
    assert abs(t[int(0.9 * S.DEPTH_N)] - go[k]) < 0.25, (t[int(0.9 * S.DEPTH_N)], go[k])
    # a match with the shape packs it for its posts; without one, a route draws the skew of DEPTH_SKEW
    m, _out = _games()
    tabs = [e for side in m.route_tables() for tab in side if tab for e in tab]
    assert all(len(e) == 9 for e in tabs)
    for e in tabs:
        name = R.ROUTES[e[0]]
        want = S._shape_table(_post_shape()) if name == "POST" else S._depth_table(R.DEPTH_SKEW.get(name, 0.0))
        assert e[7] is want, name
        assert abs(e[8] - 2.718281828 ** -R.CATCH_DEPTH.get(name, R.CATCH_DEPTH_ELSE)) < 1e-6


def test_a_deep_ball_runs_long_and_is_caught_shallower():
    _m, out = _games()
    for name in ("GO", "POST", "CORNER"):
        air = [a for r, a, _c, _y in out if r == name]
        assert len(air) > 500, (name, len(air))
        mu, sd, _sk = _moments(air)
        far = sum(1 for a in air if a >= mu + 2.5 * sd) / len(air)
        assert far > 0.007, (name, far)                   # the cut bell curve: 0.3-0.5%
        # the catch by depth in the open field: inside the 40 the end zone caps a throw's depth and takes its own
        # catch chance (EZ_ODDS: tests/test_the_nfl_sims_score_near_the_goal_like_the_league), so a deep route's
        # catches there sit nearer the goal than its throws for a reason of their own
        far_air = [a for r, a, _c, y in out if r == name and y > 40]
        caught = [a for r, a, c, y in out if r == name and c and y > 40]
        assert len(caught) > 200, (name, len(caught))
        lag = sum(caught) / len(caught) - sum(far_air) / len(far_air)
        if name != "CORNER":                              # a corner's slope is the shallowest (-0.14): within noise
            assert lag < -0.3, (name, lag)                # the league's: a go's -1.9, a post's -2.3
    # a hitch runs long to the right: its tall end further from its middle than its short end
    hitch = sorted(a for r, a, _c, _y in out if r == "HITCH/CURL")
    p5, p50, p95 = (hitch[int(q * len(hitch))] for q in (0.05, 0.5, 0.95))
    assert p95 - p50 > p50 - p5, (p5, p50, p95)


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 7              # 7 for this; 8 since (tests/test_the_nfl_sims_keep_the_leagues_pace)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
