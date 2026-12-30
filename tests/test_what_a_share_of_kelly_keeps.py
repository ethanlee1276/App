"""The two Kelly calculators say what a share of Kelly keeps, and how the site stakes (30 December 2026).

Why us said a quarter to a fifth of Kelly "gives up little growth" and that "the engines here stake fractional Kelly for
exactly that reason". The Toolbox said a quarter to a tenth "keeps most of the growth". A quarter keeps about 44% of
it, a fifth 36%, a tenth 19%. And the size of a pick has come off its price since 31 October (engine/staking.py: Kelly
only says no); the UFC's picks alone are a share of Kelly (engine/ufc/grade.py).

    python3 tests/test_what_a_share_of_kelly_keeps.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = " ".join((ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8").split())
TOOLS = " ".join((ROOT / "web" / "js" / "extras.js").read_text(encoding="utf-8").split())


def _kept(p, odds, share):
    """The growth kept by staking ``share`` of full Kelly on a bet of chance ``p``, as a part of full Kelly's."""
    b = odds / 100.0 if odds > 0 else 100.0 / -odds
    full = (b * p - (1 - p)) / b
    grow = lambda f: p * math.log(1 + b * f) + (1 - p) * math.log(1 - f)     # noqa: E731
    return grow(full * share) / grow(full)


def test_the_words_are_what_the_arithmetic_says():
    for p, odds in ((0.55, -110), (0.60, -130), (0.35, 220), (0.52, 100), (0.12, 900)):
        assert 0.40 < _kept(p, odds, 0.25) < 0.50, "a little under half"
        assert 0.72 < _kept(p, odds, 0.5) < 0.78, "three quarters"
        assert _kept(p, odds, 0.2) < 0.40 and _kept(p, odds, 0.1) < 0.25, "not little, and not most"
    assert "A quarter of Kelly keeps a little under half the growth and a quarter of the swing." in APP
    assert ("Half of it keeps three quarters of the growth and half the swing; a quarter keeps a little under half the "
            "growth and a quarter of the swing.") in TOOLS
    for old in ("gives up little growth", "keeps most of the growth"):
        assert old not in APP and old not in TOOLS, old


def test_the_site_says_how_it_stakes():
    assert "Here the price sets a pick’s stake; only the UFC’s are a share of Kelly." in APP
    assert "engines here stake fractional Kelly" not in APP
    # What that says is what the code does: one price, one size, whatever the chance; and the UFC's size moves with it.
    from engine import staking
    assert staking.kelly_units(0.60, -110) == staking.kelly_units(0.70, -110) > 0, "the price sets the size"
    assert staking.kelly_units(0.40, -110) == 0, "Kelly still says no"
    from engine.ufc import grade
    assert 0 < grade.stake_fraction(0.53, -110, 75) < grade.stake_fraction(0.55, -110, 75), "a share of Kelly moves with it"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
