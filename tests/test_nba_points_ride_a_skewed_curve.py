"""A night's points on a skewed curve: built (step AKK) and held (step AKM, 1 December 2026).

The NBA's points and the combos holding them are priced on a normal curve (sd = CV x mean). AKK priced them instead on
the count curve rebounds and assists ride (a negative binomial with the same mean and spread); at the spreads in
engine/hoops.py it read the main line closer in every season. But the live build prices with the spreads it fits from
the league's own logs (engine/hoops_fit: points 0.80 x the mean, not 0.30), and at those the count curve read the main
line worse in every season, points and every combo. So it is held: the normal prices unless NBA_SKEWED_POINTS=on.

    python3 tests/test_nba_points_ride_a_skewed_curve.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import hoops                       # noqa: E402
from engine.nba import prob as P               # noqa: E402


def _switch(value):
    old = os.environ.get(P.SKEWED_ENV)
    if value is None:
        os.environ.pop(P.SKEWED_ENV, None)
    else:
        os.environ[P.SKEWED_ENV] = value
    return old


def _restore(old):
    if old is None:
        os.environ.pop(P.SKEWED_ENV, None)
    else:
        os.environ[P.SKEWED_ENV] = old


def test_held_the_nba_prices_points_on_the_normal():
    old = _switch(None)
    try:
        for stat in ("pts", "pra", "pts_reb", "pts_ast", "reb_ast"):
            assert not P.skewed(stat, hoops.NBA), stat
        want = round(P.p_over_normal(20.0, 19.5, P.sd_for("pts", 20.0, hoops.NBA)), 4)
        assert P.p_over("pts", 20.0, 19.5, hoops.NBA) == want
        assert P.p_over("pts", 25.0, 24.5, hoops.NBA) > 0.5, "half a point under the mean is a little over even"
    finally:
        _restore(old)


def test_switched_on_the_nbas_points_and_combos_ride_the_count_curve():
    old = _switch("on")
    try:
        for stat, mu, line in (("pts", 20.0, 19.5), ("pts", 31.0, 33.5), ("pra", 35.0, 31.5),
                               ("pts_reb", 24.0, 22.5), ("pts_ast", 26.0, 27.5), ("reb_ast", 12.0, 10.5)):
            cv = hoops.NBA.sd_cv[stat]
            assert P.skewed(stat, hoops.NBA), stat
            assert P.p_over(stat, mu, line, hoops.NBA) == round(P.p_over_negbin(mu, line, cv), 4), (stat, line)
    finally:
        _restore(old)


def test_switched_on_a_nights_median_sits_under_its_mean():
    old = _switch("on")
    try:
        skew = P.p_over("pts", 25.0, 24.5, hoops.NBA)
        normal = P.p_over_normal(25.0, 24.5, P.sd_for("pts", 25.0, hoops.NBA))
        assert skew < 0.5 < normal, (skew, normal)
        # ... and the rebounds and threes curves are untouched.
        assert P.p_over("reb", 8.0, 7.5, hoops.NBA) == round(P.p_over_negbin(8.0, 7.5, hoops.NBA.sd_cv["reb"]), 4)
    finally:
        _restore(old)


def test_college_and_the_wnba_keep_the_normal_even_switched_on():
    old = _switch("on")
    try:
        _college_and_wnba()
    finally:
        _restore(old)


def _college_and_wnba():
    for tune in (hoops.CBB, hoops.WNBA):
        assert not P.skewed("pts", tune) and not P.skewed("pra", tune), tune.key
        want = round(P.p_over_normal(20.0, 19.5, P.sd_for("pts", 20.0, tune)), 4)
        assert P.p_over("pts", 20.0, 19.5, tune) == want, tune.key


def test_only_on_turns_it_on():
    for value in ("off", "", "maybe", "0"):
        old = _switch(value)
        try:
            assert not P.skewed("pts", hoops.NBA), value
        finally:
            _restore(old)
    old = _switch("off")
    try:
        want = round(P.p_over_normal(20.0, 19.5, P.sd_for("pts", 20.0, hoops.NBA)), 4)
        assert P.p_over("pts", 20.0, 19.5, hoops.NBA) == want
    finally:
        _restore(old)


def test_switched_on_the_market_read_inverts_the_same_curve():
    old = _switch("on")
    try:
        mean = P.implied_mean("pts", 22.5, 0.55, hoops.NBA)
        assert mean is not None and abs(P.p_over("pts", mean, 22.5, hoops.NBA) - 0.55) < 0.002, mean
    finally:
        _restore(old)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
