"""The basketball sims rotate like a real night: each man's share of the floor swings by his role (engine/simcourt
nightly_swing, JIT_SD_LO, JIT_SD_HI, JIT_FULL, JIT_RANGE).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 NBA regular seasons' box scores (each man's minutes about his own last ten games) a real night
moves a 35-minute starter's minutes by 5.7 and a 13-minute reserve's by 7.7; the sims moved them by 4.5 and 2.4, so a
reserve's points came out steadier than the league's (an 8-point reserve 0.54 of his points either way where the
league's are 0.64). What is held here:
  * the swing grows as a man's minutes shrink, the starter's and the deep reserve's each its own, and in a
    40-minute game (college, the WNBA) by his share of the game;
  * in the suite's NBA game a starter's and a reserve's minutes move about as the league's do, and the calibration still
    brings every rotation man to his own minutes on average;
  * a reserve's points spread like the league's reserves', a star's like the league's stars';
  * the engine says it plays differently (VERSION 3), so every kept game is played again.

Run directly: `python3 tests/test_basketball_sims_rotate_like_a_real_night.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simcourt as C  # noqa: E402

_RUN: dict = {}


def _games(n: int = 900):
    """The suite's NBA game, calibrated, played n times: (match, {player: {minutes, points}})."""
    if "nba" not in _RUN:
        import importlib
        inputs = importlib.import_module("test_sim_basketball")._inputs()
        m = C.Match(inputs)
        C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=3, trials=300)
        M = m.pack()
        n_p = len(m.players)
        out = {p: {"min": [], "pts": []} for p in range(n_p)}
        for i in range(n):
            st = [0] * (n_p * C.NS)
            C.play(random.Random(90_000 + i).random, M, st)
            for p in range(n_p):
                mn = st[p * C.NS + C.MIN]
                out[p]["min"].append(mn / 60.0 if mn > 100 else mn)
                out[p]["pts"].append(st[p * C.NS + C.PTS])
        _RUN["nba"] = (m, out)
    return _RUN["nba"]


def test_the_swing_grows_as_a_mans_minutes_shrink():
    assert C.nightly_swing(C.JIT_FULL) == C.JIT_SD_LO == 0.2
    assert C.nightly_swing(C.JIT_FULL - C.JIT_RANGE) == C.JIT_SD_HI == 0.6
    assert C.nightly_swing(40.0) == 0.2 and C.nightly_swing(5.0) == 0.6, "held at both ends"
    xs = [C.nightly_swing(m) for m in range(8, 41)]
    assert xs == sorted(xs, reverse=True)
    # the packed game carries each man's own swing, by the minutes the board gives him
    m, _out = _games()
    swings = m.pack()[-2]                                # the last: each man's chance he plays (PLAYS)
    assert len(swings) == len(m.players)
    assert all(abs(s - C.nightly_swing(t / pl)) < 1e-12 for s, t, pl in zip(swings, m.target_min, m.plays))
    # a 40-minute game swings by the share of the game: 33 of 40 as 39.6 of 48, 16 of 40 as 19.2 of 48
    assert C.nightly_swing(33.0, 40) == C.nightly_swing(39.6) == C.JIT_SD_LO
    assert abs(C.nightly_swing(16.0, 40) - C.nightly_swing(19.2)) < 1e-12
    assert C.nightly_swing(16.0, 40) < C.nightly_swing(16.0)


def test_a_starters_and_a_reserves_minutes_move_like_the_leagues():
    m, out = _games()
    by_name = {m.players[p][0]: p for p in range(len(m.players))}
    starter, reserve = by_name["HOM PG"], by_name["HOM C8"]
    sd_s = statistics.pstdev(out[starter]["min"])
    sd_r = statistics.pstdev(out[reserve]["min"])
    assert 4.8 <= sd_s <= 6.8, sd_s          # the league's 5.7 at 35 a night (a tenth of it the ten games' own noise)
    assert 5.2 <= sd_r <= 8.2, sd_r          # 7.1-7.7 for 13-19 a night; the flat draw played him 3.0
    # every rotation man still plays his own minutes on average
    for p in range(len(m.players)):
        want = m.target_min[p]
        if want >= 14 and m.players[p][0].startswith("HOM"):
            got = sum(out[p]["min"]) / len(out[p]["min"])
            assert abs(got - want) < 1.6, (m.players[p][0], got, want)


def test_points_spread_like_the_leagues_by_role():
    m, out = _games()
    by_name = {m.players[p][0]: p for p in range(len(m.players))}

    def spread(name):
        xs = out[by_name[name]]["pts"]
        mu = sum(xs) / len(xs)
        return mu, statistics.pstdev(xs) / mu
    mu, s = spread("HOM PG")
    assert mu > 18 and 0.31 <= s <= 0.42, (mu, s)       # the league's 0.37 for a 20-point starter
    mu, s = spread("HOM F7")
    assert 6 < mu < 10 and 0.55 <= s <= 0.75, (mu, s)    # the league's 0.64 for an 8-point reserve


def test_every_kept_basketball_game_is_played_again():
    assert C.VERSION == 3


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
