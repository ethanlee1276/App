"""College basketball's own older-games pair, held (step AKE, 30 November 2026; held at step AKL, 1 December).

The rates read (a player's rebounds and assists read past his twenty with his older games and his role's league rate)
borrowed the NBA's pair. On five college seasons, each held out, college's own -- rebounds (0.3, 50), assists
(0.15, 50) -- were closer on the squared error in every season, but the chance at the main line read worse in every
season for both, so college reads the NBA's pair again unless ``CBB_OWN_RATES=on``. The NBA's are unchanged.

    python3 tests/test_college_reads_its_own_older_games.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import rates as RT              # noqa: E402


def _with(value):
    old = os.environ.get(RT.PARAMS_ENV)
    if value is None:
        os.environ.pop(RT.PARAMS_ENV, None)
    else:
        os.environ[RT.PARAMS_ENV] = value
    return old


def _restore(old):
    if old is None:
        os.environ.pop(RT.PARAMS_ENV, None)
    else:
        os.environ[RT.PARAMS_ENV] = old


def test_college_reads_the_nbas_pair_while_held():
    old = _with(None)
    try:
        assert RT.params("reb", "cbb") == RT.PARAMS["reb"] and RT.params("ast", "cbb") == RT.PARAMS["ast"]
        assert RT.params("reb", "nba") == (0.5, 25.0) and RT.params("ast", "nba") == (0.3, 25.0)
        assert RT.params("stl", "cbb") == RT.PARAMS["stl"], "college prices no steals: unmeasured, the NBA's"
        assert RT.params("reb", None) == RT.PARAMS["reb"]
    finally:
        _restore(old)


def _read(league):
    return {"recent": {"reb": (60.0, 300.0), "ast": (20.0, 300.0)}, "older": {"reb": (80.0, 600.0),
            "ast": (40.0, 600.0)}, "starter": True, "league": league}


def test_the_switch_puts_colleges_own_back_and_the_blend_uses_it():
    old = _with("on")
    try:
        assert RT.params("reb", "cbb") == (0.3, 50.0) and RT.params("ast", "cbb") == (0.15, 50.0)
        raw, got = RT.blended("reb", _read("cbb"))
        prior = RT.LEAGUE_BY["cbb"][True]["reb"]
        assert raw == 60.0 / 300.0
        assert abs(got - (60.0 + 0.3 * 80.0 + 50.0 * prior) / (300.0 + 0.3 * 600.0 + 50.0)) < 1e-12
    finally:
        _restore(old)
    _raw, held = RT.blended("reb", _read("cbb"))
    p_cbb = RT.LEAGUE_BY["cbb"][True]["reb"]
    assert abs(held - (60.0 + 0.5 * 80.0 + 25.0 * p_cbb) / (300.0 + 0.5 * 600.0 + 25.0)) < 1e-12, "held: the NBA's pair"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
