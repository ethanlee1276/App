"""The NFL sims call a first down as the league does, by the field: the nearer the goal, the more often a run.

8 December 2026 (Ethan: "go back and continue working on the sims and the game reports"). On first down the league
throws 46.1% of the time from its own half, 45.2% from 31-50 yards out, 41.6% from 21-30, 39.9% from 13-20, 33.1%
from 6-12 and 26.6% from 1-5 (2024-26 regular seasons, outside each half's last two minutes, weighted to the suite's
four prices); the sims threw 50.4-50.8% everywhere from their own half to the 6, and 42.3% from 1-5, their only field
term the goal line's (ytg <= 3). Second down was the league's already, its lean carrying the distance. The sims' early
downs inside the 20 left longer thirds, and their drives stalled into field goals 13-20 out more often than the
league's (docs/SIM_DATA_AUDIT.md 2c). FIRST_ZONE moves a first down's call to throw by the yards to the goal, and the
calibration holds each passer's attempts to his projection as before, so the throws go where the league's go. What is
held here:
  * FIRST_ZONE falls with the field, the NFL's only (college keeps its calls, its games to the bit);
  * on the field (the suite's match at spreads of 3 and 9, outside each half's last two minutes) a first down from the
    6-12 is a throw at least 8 points less often than one from the own half, as the league's is (13 points), where the
    sims' were level;
  * second down stays about as it was: its share from the 13-20 within a few points of the first down's own half;
  * the engine says it plays differently (the NFL's VERSION 31), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_run_more_near_the_goal_on_first_down.py`
"""
from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

THROWS = (S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
SNAPS = (S.RUN,) + THROWS
_RUN: dict = {}


def _shares(n: int = 500) -> dict:
    """First and second downs' share of throws by the yards to the goal, on the suite's match at spreads of 3 and 9 (a
    scramble counted with the runs, as the league's play-by-play counts it)."""
    if n not in _RUN:
        T = importlib.import_module("test_sim_game")
        c: dict = {}
        for spread, total, seed in ((-3.0, 45.5, 0), (-9.0, 44.0, 1)):
            m = S.Match(T._inputs(spread=spread, total=total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
            M = m.pack()
            for i in range(n):
                rec = []
                S.play(random.Random(7_700_000 + seed * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                for r in rec:
                    q, clk, down, yl, k = r[0], r[1], r[4], r[6], r[7]
                    if down not in (1, 2) or q > 4 or k not in SNAPS or (q in (2, 4) and clk <= 120):
                        continue
                    ytg = 100 - yl
                    z = "own" if ytg > 50 else "13-20" if 13 <= ytg <= 20 else "6-12" if 6 <= ytg <= 12 else None
                    if z is None:
                        continue
                    key = (down, z)
                    n0, t0 = c.get(key, (0, 0))
                    c[key] = (n0 + 1, t0 + (k in THROWS))
        _RUN[n] = {k: t / n for k, (n, t) in c.items() if n}
    return _RUN[n]


def test_the_lean_falls_with_the_field_and_is_the_nfls_alone():
    z = S.FIRST_ZONE
    assert len(z) == 6 and all(b <= a for a, b in zip(z, z[1:4])), z
    assert z[4] < z[0] - 0.4, "a first down from 6-12 leans well off the throw"
    assert all(v < 0 for v in z)
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert "if down == 1 and FIRST_ZONE and not cfb:" in src, "college keeps its own calls"


def test_a_first_down_near_the_goal_is_a_run_more_often():
    s = _shares()
    own, red = s[(1, "own")], s[(1, "6-12")]
    assert own - red >= 0.08, (own, red)
    assert 0.40 <= own <= 0.56, own
    assert red <= 0.44, red


def test_second_down_keeps_its_lean():
    s = _shares()
    assert 0.48 <= s[(2, "13-20")] <= 0.64, s[(2, "13-20")]
    assert 0.48 <= s[(2, "own")] <= 0.66, s[(2, "own")]


def test_the_engine_says_it_plays_differently():
    assert S.VERSION >= 31 and S.league_version("nfl") == S.VERSION


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
