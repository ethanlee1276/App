"""The NFL sims break long plays and go for it on fourth down as the league does (engine/simgame BREAK_SCALE and
BREAK_ALPHA, YAC_ALPHA, CATCH_SIGMA and CATCH_SPLICE, GO_TABLE, CFB_GO).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Measured against the 2024-26 regular seasons' play-by-play (nflverse): the sims made a third of the league's 50-yard
catches and runs, scored a quarter fewer touchdowns from outside the red zone, and went for it on fourth and three or
four near midfield one time in ten where the league goes one in two. What is held here:
  * a designed run reaches 20, 30, 40 and 50 yards about as often as the league's (2.15%, 0.90%, 0.48%, 0.26%), and
    a back still averages his own yards a carry;
  * a catch with no charted route is his yards a catch times a draw of unit mean whose long end is the league's
    (twice his average 10.3% of the time, three times 3.3%, four 1.1%, five 0.40%);
  * a charted route's yards after the catch keep the route's mean and run on as the league's do: a mid-depth catch
    reaches 20 yards after it far more than the exponential's one in 230;
  * fourth downs in the first three quarters are gone for at the league's rate by distance and field, and college
    still goes for it about twice a game;
  * the game still runs the league's plays and touchdowns.

Run directly: `python3 tests/test_the_nfl_sims_break_long_plays_and_go_for_it.py`
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_GAMES: dict = {}


def _helpers(name: str):
    """A sibling test file's helpers, read when a test asks (a test imports nothing beside the app at the top)."""
    import importlib
    return importlib.import_module(name)


def _games(kind: str = "nfl", n: int = 600) -> list:
    """n calibrated games of the test teams: [(records, routes thrown)]; "routes" plays the route chart's table,
    "cfb" college football's rules; "long" is the NFL's 1,800 games for the catch's long end."""
    if kind not in _GAMES:
        n = 1800 if kind == "long" else n
        inp = _helpers("test_sim_game")._inputs(spread=-3.0, total=55.0 if kind == "cfb" else 45.0)
        if kind == "routes":
            inp["routes"] = _helpers("test_sim_routes")._routes()
        if kind == "cfb":
            inp["league"] = "cfb"
        m = S.Match(inp)
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
        M = m.pack()
        out = []
        for i in range(n):
            rec, rx = [], []
            S.play(random.Random(70_000 + i).random, M, [0] * (len(m.players) * S.NS), rec, rx)
            out.append((rec, rx))
        _GAMES[kind] = (m, out)
    return _GAMES[kind]


def _share(xs, t):
    return sum(1 for x in xs if x >= t) / len(xs)


def test_a_run_breaks_long_as_often_as_the_leagues():
    m, games = _games()
    runs = [r[8] for rec, _rx in games for r in rec if r[7] == S.RUN and not r[11] & S.F_SCRAMBLE]
    assert len(runs) > 20_000
    for t, lo, hi in ((20, 0.017, 0.028), (30, 0.0068, 0.0125), (40, 0.0032, 0.0066), (50, 0.0014, 0.0040)):
        assert lo <= _share(runs, t) <= hi, (t, _share(runs, t))
    # the exponential break it replaces made too many twenty-yard runs and a third of the fifty-yard ones
    assert S.BREAK_MEAN == S.BREAK_SCALE / (S.BREAK_ALPHA - 1.0) and 8.0 < S.BREAK_MEAN < 13.0
    # a back still averages his own yards a carry: the ordinary run's mean is solved with the break's mean
    rb = next(i for i, p in enumerate(m.players) if p[0] == "HOM Back")
    carries = [r[8] for rec, _rx in games for r in rec if r[7] == S.RUN and r[9] == rb]
    want = next(u[2] for u in m.rush[1] if u[0] == rb) * m.eff[1]
    assert abs(sum(carries) / len(carries) - want) < 0.45, (sum(carries) / len(carries), want)


def test_a_catch_with_no_route_draws_the_leagues_long_end():
    t = S.tables(1.6)[0]
    assert len(t) == 2048 and abs(sum(t) / len(t) - 1.0) < 1e-9
    for x, want in ((2.0, 0.1032), (3.0, 0.0326), (4.0, 0.0111), (5.0, 0.0040)):
        got = _share(t, x)
        assert abs(got - want) <= 0.3 * want + 0.002, (x, got, want)
    # below the splice it is the gamma it was (the body was right); above it the lognormal's tail
    g = S._gamma_table(1.6)
    j = int(S.CATCH_SPLICE * len(t))
    assert abs(t[j // 2] / g[j // 2] - 1.0) < 0.05
    assert max(t) > 1.5 * max(g), "the longest catches reach past the gamma's (10 times his average, not 6)"
    # the gamma alone: 0.27% of catches go 50 yards or more, the splice about 0.36%. On 1,800 games (8 December; 600
    # before, where a hundred catches either way made 0.35% a coin flip: 0.371% on the NFL's VERSION 31, 0.334% on
    # 32; on these, 0.341% and 0.377%), between them, about two of chance's steps from each
    _m, games = _games("long")
    catches = [r[8] for rec, _rx in games for r in rec if r[7] == S.PASS]
    assert _share(catches, 50) > 0.0031, _share(catches, 50)


def test_a_charted_routes_yards_after_the_catch_run_on():
    _m, games = _games("routes")
    yac = {"mid": [], "deep": [], "short": [], "behind": []}
    for rec, rx in games:
        thrown = [r for r in rec if r[7] in (S.PASS, S.INC, S.INTERCEPTED)]
        assert len(thrown) == len(rx)
        for r, (rt, air) in zip(thrown, rx):
            if r[7] != S.PASS or rt < 0 or air >= 100 - r[6]:
                continue
            band = "behind" if air < 0 else "short" if air < S.YAC_MID else "mid" if air < S.YAC_DEEP else "deep"
            yac[band].append(r[8] - air)
    assert all(len(v) > 1_000 for v in yac.values()), {k: len(v) for k, v in yac.items()}
    # the exponential of the route's mean reached 20 yards after a mid-depth catch 0.43% of the time, 30 after a deep
    # one 0.11%: the league's 3.2% and 3.1% (since a route's own depth, tests/test_the_nfl_sims_throw_deep_like_the_
    # league, a deep catch is caught deeper, nearer the goal line, and has less field to run on: 0.37%)
    assert _share(yac["mid"], 20) > 0.009, _share(yac["mid"], 20)
    assert _share(yac["deep"], 30) > 0.003, _share(yac["deep"], 30)
    assert 0.002 < _share(yac["short"], 40) < 0.008, _share(yac["short"], 40)
    # a screen's tail stays short of the exponential's: 40 yards after it under 0.6% of the time (the league's 0.68%
    # on a 9-yard mean; the test's screens average about seven)
    assert _share(yac["behind"], 40) < 0.006, _share(yac["behind"], 40)
    assert S.YAC_ALPHA[0] > S.YAC_ALPHA[1] > 1.0 and S.YAC_ALPHA[2] > 1.0, "every shape has a mean"


def _fourth(games, field, dist):
    n = go = 0
    for rec, _rx in games:
        for r in rec:
            if r[4] != 4 or r[0] > 3 or r[7] not in SNAPS + (S.PUNT, S.FIELD_GOAL):
                continue
            ytg, d = 100 - r[6], r[5]
            if field[0] <= ytg <= field[1] and dist[0] <= d <= dist[1]:
                n += 1
                go += r[7] in SNAPS
    return go / max(1, n), n


def test_fourth_down_is_gone_for_at_the_leagues_rate():
    _m, games = _games()
    for field, dist, want in (((41, 49), (3, 4), 0.51), ((30, 40), (5, 7), 0.19), ((1, 29), (2, 2), 0.52),
                              ((50, 74), (1, 1), 0.61), ((75, 99), (3, 4), 0.0)):
        got, n = _fourth(games, field, dist)
        assert n >= 40, (field, dist, n)                 # 59-230 calls a cell over these 600 games
        # a cell holds 40-230 calls, so its own noise is up to 0.08: three of it, never under 0.12 (the call is the
        # table's and nothing else's before the fourth quarter; since a run's body, VERSION 9, these seeds' midfield
        # cell reads 0.64 of 111 and 1,800 other games' 0.486 of 391)
        assert abs(got - want) <= max(0.12, 3.0 * (want * (1.0 - want) / n) ** 0.5), (field, dist, got, want, n)
    assert len(S.GO_TABLE) == 5 and all(len(row) == 5 for row in S.GO_TABLE)
    assert all(0.0 <= p <= 1.0 for row in S.GO_TABLE for p in row)


def test_college_still_goes_for_it_about_twice_a_game():
    _m, games = _games("cfb", 500)
    tries = sum(1 for rec, _rx in games for r in rec if r[4] == 4 and r[7] in SNAPS) / len(games) / 2
    assert 1.75 <= tries <= 2.25, tries                 # college's 2.0 a team-game (the 2025 play file)
    assert S.CFB_GO == 1.3 and S.rules("cfb")["go"] == S.CFB_GO


def test_the_game_still_runs_the_leagues_plays_and_touchdowns():
    _m, games = _games()
    n = 2 * len(games)
    plays = sum(1 for rec, _rx in games for r in rec if r[7] in SNAPS) / n
    tds = sum(1 for rec, _rx in games for r in rec if r[7] in SNAPS and r[11] & S.F_TD and not r[11] & S.F_DEF) / n
    punts = sum(1 for rec, _rx in games for r in rec if r[7] == S.PUNT) / n
    assert 59.0 <= plays <= 63.0, plays          # the league's 61.1 runs and passes a team-game (2024-26)
    assert 2.2 <= tds <= 2.65, tds                # the league's 2.43 offensive touchdowns
    assert 3.5 <= punts <= 4.4, punts             # the league's 3.70
    assert S.VERSION >= 6               # 6 for this; 7 since (tests/test_the_nfl_sims_throw_deep_like_the_league)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
