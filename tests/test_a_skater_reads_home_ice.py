"""A hockey skater's number reads home ice (step AJW, 30 November 2026).

The team model has had home ice since the start; a skater's own number read his recent games as if every one were on
neutral ice. On five NHL seasons of box scores, each held out, ``1 + lift * (home tonight - his rate's home share)``
was closer in every season for shots on goal, points, assists and blocked shots (home skaters block fewer). Goals tied
one season and read as before.

    python3 tests/test_a_skater_reads_home_ice.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nhl import model as M                                 # noqa: E402


def _games(n=20, home_every=2, toi=18.0):
    return [{"date": f"2026-11-{30 - i:02d}", "toi": toi, "sog": 3.0, "points": 1.0, "assists": 0.5, "goals": 0.4,
             "blocks": 1.0, "home": 1 if i % home_every == 0 else 0} for i in range(n)]


def test_tonights_rink_against_his_rates_home_share():
    games = _games()
    num = sum(M._w(i, M.RATE_HALF_LIFE) * 18.0 for i in range(20) if i % 2 == 0)
    den = sum(M._w(i, M.RATE_HALF_LIFE) * 18.0 for i in range(20))
    share = num / den
    assert abs(M.home_factor("sog", 1, games) - (1 + 0.046 * (1 - share))) < 1e-12
    assert abs(M.home_factor("sog", 0, games) - (1 - 0.046 * share)) < 1e-12
    assert M.home_factor("blocks", 1, games) < 1.0 < M.home_factor("blocks", 0, games), "home skaters block fewer"
    assert M.home_factor("points", 1, games) > M.home_factor("sog", 1, games), "points carry the most"


def test_goals_unknown_rinks_and_the_switch_read_nothing():
    games = _games()
    assert M.home_factor("goals", 1, games) == 1.0 and M.home_factor("anytime_goal", 1, games) == 1.0
    assert M.home_factor("sog", None, games) == 1.0
    assert M.home_factor("sog", 1, [{"toi": 18.0}]) == 1.0, "games without a home flag read nothing"
    old = os.environ.get(M.HOME_ENV)
    try:
        os.environ[M.HOME_ENV] = "off"
        assert M.home_factor("sog", 1, games) == 1.0 and not M.home_on()
    finally:
        if old is None:
            os.environ.pop(M.HOME_ENV, None)
        else:
            os.environ[M.HOME_ENV] = old


def test_the_projection_multiplies_it_in_and_the_build_passes_the_rink():
    p = {"position": "C", "team": "BOS", "games": _games()}
    league = {"F": {"sog": 8.0, "points": 2.5, "goals": 1.0, "assists": 1.5, "blocks": 2.0, "sh": 0.1}}
    flat = M.skater_projection(p, "sog", league, {}, "")
    home = M.skater_projection(p, "sog", league, {}, "", home=1)
    road = M.skater_projection(p, "sog", league, {}, "", home=0)
    assert road["mean"] < flat["mean"] < home["mean"]
    assert home["home_factor"] > 1.0 and flat["home_factor"] == 1.0
    goals = M.skater_projection(p, "goals", league, {}, "", home=1)
    assert goals["home_factor"] == 1.0
    build = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert "home=home_of.get(prop.team)) if p else None" in build
    assert 'home_of[g["home"]], home_of[g["away"]] = 1, 0' in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
