"""The hockey sims carry the night's run of play: one side has the puck more than its season says and the other the
less (engine/simrink TERR_SD), so a matchup's shots and saves move night to night as the league's do.

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 regular seasons' box scores (7,872 team-games, each side's shots on goal with its own team-season's
shooting and the opponent's allowing taken out) a matchup's shots move 5.96 a night, the two sides' nights run against
each other (correlation -0.125), and a starter's saves move 6.84; the sims' moved 5.72, -0.04 and 6.33, so a 35-save
night came one time in 18 where the league's come one in 11. What is held here:
  * the swing lifts one side by as much as it cuts the other, and its spread is the fitted one;
  * in the suite's match, played from the same seeds with the swing and without, a side's shots and a starter's saves
    spread as the league's do, and the two sides' shots run against each other;
  * goals, margins and shootouts stay the league's (the sims already matched them);
  * the engine says it plays differently (VERSION 2), so every kept hockey game is played again.

Run directly: `python3 tests/test_hockey_sims_carry_the_nights_run_of_play.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simrink as R  # noqa: E402

_RUN: dict = {}


def _games(swing: float | None = None, n: int = 3000):
    """The suite's match, calibrated once, played n times from the same seeds with the night's swing at ``swing``
    (None: the engine's own): [(away goals, home goals, extra, [away shots, home shots], [away starter's saves, home
    starter's saves])]."""
    key = R.TERR_SD if swing is None else swing
    if key not in _RUN:
        import importlib
        if "M" not in _RUN:
            m = R.Match(importlib.import_module("test_sim_hockey")._inputs())
            R.calibrate(m, R.base_seed("HOM", "AWY", "2026-12-06"), rounds=3, trials=400)
            _RUN["m"], _RUN["M"] = m, m.pack()
        m, M = _RUN["m"], _RUN["M"]
        keep = R.TERR_SD
        R.TERR_SD = key
        try:
            out = []
            for i in range(n):
                st = [0] * (len(m.players) * R.NS)
                res = R.play(random.Random(60_000 + i).random, M, st)
                shots = [sum(st[p * R.NS + R.SOG] for p, pl in enumerate(m.players) if pl[1] == side and pl[2] != "G")
                         for side in (0, 1)]
                saves = [st[M[13][side][0] * R.NS + R.SV] for side in (0, 1)]
                out.append((res[0], res[1], res[2], shots, saves))
        finally:
            R.TERR_SD = keep
        _RUN[key] = out
    return _RUN[key]


def _corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / len(a)
    return cov / (statistics.pstdev(a) * statistics.pstdev(b))


def test_the_swing_is_one_sides_gain_and_the_others_loss():
    assert 0.06 <= R.TERR_SD <= 0.10, "fitted between 0.06 (5.84, -0.08) and 0.09 (6.10, -0.13)"
    src = (ROOT / "engine" / "simrink.py").read_text()
    assert "terr = (math.exp(tau), math.exp(-tau))" in src, "the same swing, one way for each side"
    assert "amult[o] * terr[o]" in src, "it moves every attempt a side makes"


def _shape(games):
    shots = [s for g in games for s in g[3]]
    saves = [s for g in games for s in g[4]]
    r = _corr([g[3][0] for g in games], [g[3][1] for g in games])
    return statistics.pstdev(shots), r, statistics.pstdev(saves), sum(shots) / len(shots)


def test_shots_and_saves_move_night_to_night_as_the_leagues_do():
    # the same seeds with the swing and without it: every other draw the same, so the difference is the swing's
    sd_on, r_on, sv_on, mu_on = _shape(_games())
    sd_off, r_off, sv_off, _mu = _shape(_games(0.0))
    assert sd_on - sd_off > 0.1, (sd_on, sd_off)                  # six blocks of 1,500: +0.23 at 0.08, +0.29 at 0.09
    assert r_on - r_off < -0.03, (r_on, r_off)                    # -0.06 at 0.08, -0.08 at 0.09
    assert sv_on > sv_off, (sv_on, sv_off)
    assert 5.7 <= sd_on <= 6.3, sd_on                             # the league's 5.96 (the sims had 5.70)
    assert -0.2 <= r_on <= -0.06, r_on                            # the league's -0.125 (the sims had -0.045)
    assert 6.1 <= sv_on <= 7.0, sv_on                             # the league's 6.84 (the sims had 6.28)
    assert 26.5 <= mu_on <= 30.5


def test_goals_margins_and_shootouts_stay_the_leagues():
    games = _games()
    tot, mar, so = [], [], 0
    for a, h, extra, _s, _v in games:
        if extra == 2:                                            # the shootout's goal is no goal in the box
            a, h = (a - 1, h) if a > h else (a, h - 1)
            so += 1
        tot.append(a + h)
        mar.append(abs(a - h))
    n = len(games)
    assert 2.15 <= statistics.pstdev(tot) <= 2.65                 # the league's 2.32 (2.41 before)
    assert 0.03 <= so / n <= 0.10                                 # the league's 7.1%
    one = sum(1 for x in mar if x == 1) / n
    three = sum(1 for x in mar if x == 3) / n
    assert 0.28 <= one <= 0.42 and 0.17 <= three <= 0.28, (one, three)   # 32.8% and 23.5%


def test_every_kept_hockey_game_is_played_again():
    assert R.VERSION >= 2              # 2 for this; 3 since (tests/test_hockey_sims_ride_the_bench_by_the_score)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
