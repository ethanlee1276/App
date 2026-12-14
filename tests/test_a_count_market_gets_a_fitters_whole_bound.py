"""A count market's calibration child gets a fitter's whole bound, not a share of October's (14 December 2026).

The NBA's calibration under its board was the one fitted on 17 October. In October the whole temperature fit, every
market, took 17 minutes on the box. From 4 November its walk also prices four alternate rungs a game and reads shot
volume for points and threes, and the history kept growing, so the one child outran its 45 minutes round after round
and was set aside, its October fit standing. The count piece (engine/deepfit.COUNT_FITS) fits a market at a time,
threes first. Its cap was 20 minutes, a share of October's 17, and a market that ran the whole of its cap was set
aside for the week. Threes, one of the heavier markets, could miss the round that way. These hold:

  * the cap is a fitter's own bound (TIMEOUT_S, 45 minutes), and the run's time left bounds it first;
  * a market that takes 30 minutes is fitted and stamped, not set aside;
  * one that runs the whole 45 minutes is set aside for the round, as before.

    python3 tests/test_a_count_market_gets_a_fitters_whole_bound.py
"""
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The fixtures of the count piece's own test: a store with every count market fitted on 17 October on the wide curve,
# and calibrate.py as a child that takes the time it is told and stamps its market.
_spec = importlib.util.spec_from_file_location(
    "count_fits", ROOT / "tests" / "test_the_count_curves_fit_a_market_at_a_time.py")
CF = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CF)
D = CF.D


def test_the_cap_is_a_fitters_own_bound():
    assert D.COUNT_FIT_TIMEOUT_S == D.TIMEOUT_S == 45 * 60, D.COUNT_FIT_TIMEOUT_S


def test_threes_that_take_half_an_hour_are_fitted_not_set_aside():
    CF._fresh()
    box = CF._Box(each=60)
    box.slow_took = 30 * 60

    run = box.run

    def thirty(cmd, **kw):
        m = cmd[cmd.index("--market") + 1]
        if m == "fg3m":
            box.seen.append(("nba", m, (kw.get("env") or {}).get(CF.W.ENV["count"]), kw.get("timeout")))
            if box.slow_took > kw.get("timeout"):
                box.t += kw.get("timeout")
                raise CF.subprocess.TimeoutExpired(cmd, kw.get("timeout"))
            box.t += box.slow_took
            CF._stamp("nba", m)
            return CF._Done("  fg3m  5000 settled   Brier 0.2400 → 0.2380   T = 0.97  bias = +0.00\n")
        return run(cmd, **kw)

    lines, finished = D._run_count_fit("nba_count", "x.db", deadline=box.t + 50 * 60, round_of=CF.ROUND,
                                       run=thirty, clock=box.clock)
    first = box.seen[0]
    assert first[1] == "fg3m" and first[3] == 45 * 60, first
    assert any("fg3m fitted on the narrow curve in 30.0 min" in ln for ln in lines), lines
    assert not any("set aside" in ln for ln in lines), lines
    assert "fg3m" not in D.count_store("nba")["off_curve"], "threes carry the narrow stamp"
    assert CF.W.is_on("count"), "the switch follows the first market fitted"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
