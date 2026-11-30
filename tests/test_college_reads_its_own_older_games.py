"""College basketball reads its own older games (step AKE, 30 November 2026).

The rates read (a player's rebounds and assists read past his twenty with his older games and his role's league rate)
borrowed the NBA's pair. On five college seasons, each held out, college's own were closer in every season:
rebounds (0.3, 50), assists (0.15, 50). The NBA's are unchanged.

    python3 tests/test_college_reads_its_own_older_games.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import rates as RT              # noqa: E402


def test_each_league_reads_its_pair():
    assert RT.params("reb", "cbb") == (0.3, 50.0) and RT.params("ast", "cbb") == (0.15, 50.0)
    assert RT.params("reb", "nba") == (0.5, 25.0) and RT.params("ast", "nba") == (0.3, 25.0)
    assert RT.params("stl", "cbb") == RT.PARAMS["stl"], "college prices no steals: unmeasured, the NBA's"
    assert RT.params("reb", None) == RT.PARAMS["reb"]


def _read(league):
    return {"recent": {"reb": (60.0, 300.0), "ast": (20.0, 300.0)}, "older": {"reb": (80.0, 600.0),
            "ast": (40.0, 600.0)}, "starter": True, "league": league}


def test_the_blend_uses_it():
    raw, got = RT.blended("reb", _read("cbb"))
    prior = RT.LEAGUE_BY["cbb"][True]["reb"]
    assert raw == 60.0 / 300.0
    assert abs(got - (60.0 + 0.3 * 80.0 + 50.0 * prior) / (300.0 + 0.3 * 600.0 + 50.0)) < 1e-12
    _raw, nba = RT.blended("reb", _read("nba"))
    p_nba = RT.LEAGUE_BY["nba"][True]["reb"]
    assert abs(nba - (60.0 + 0.5 * 80.0 + 25.0 * p_nba) / (300.0 + 0.5 * 600.0 + 25.0)) < 1e-12


def test_the_switch_turns_it_off():
    old = os.environ.get(RT.PARAMS_ENV)
    try:
        os.environ[RT.PARAMS_ENV] = "off"
        assert RT.params("reb", "cbb") == RT.PARAMS["reb"] and RT.params("ast", "cbb") == RT.PARAMS["ast"]
    finally:
        if old is None:
            os.environ.pop(RT.PARAMS_ENV, None)
        else:
            os.environ[RT.PARAMS_ENV] = old


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
