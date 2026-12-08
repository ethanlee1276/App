"""A goalie faces fewer shots at home (step AJX, 30 November 2026).

His team's shots allowed and the opponent's shots taken are read over home and road games alike, but a side at home
faces fewer: on five NHL seasons of box scores, each held out, a team's shots faced read ``1 - 0.044 * (home - 0.5)``
past its recent shots allowed times the opponent's shots taken, closer in every season.

    python3 tests/test_a_goalie_faces_fewer_shots_at_home.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nhl import model as M                                 # noqa: E402

GOALIE = {"position": "G", "team": "BOS",
          "games": [{"date": f"2026-11-{29 - i:02d}", "shots_against": 30.0, "saves": 27.5, "started": True}
                    for i in range(10)]}
TEAMS = {"BOS": {"sog_against": 30.0, "sog_for": 31.0, "n": 20}, "NYR": {"sog_against": 29.0, "sog_for": 30.0, "n": 20}}


def test_home_faces_fewer_and_the_road_more():
    flat = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR")
    home = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR", home=1)
    road = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR", home=0)
    assert home["mean"] < flat["mean"] < road["mean"]
    assert home["home_factor"] == round(1 - 0.044 * 0.5, 3) and road["home_factor"] == round(1 + 0.044 * 0.5, 3)
    assert flat["home_factor"] == 1.0
    assert abs(home["shots"] / flat["shots"] - (1 - 0.022)) < 1e-3


def test_the_skaters_switch_turns_it_off_and_the_build_passes_the_rink():
    old = os.environ.get(M.HOME_ENV)
    try:
        os.environ[M.HOME_ENV] = "off"
        off = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR", home=1)
        assert off["home_factor"] == 1.0
    finally:
        if old is None:
            os.environ.pop(M.HOME_ENV, None)
        else:
            os.environ[M.HOME_ENV] = old
    build = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert build.count("home=home_of.get(prop.team)) if p else None") == 1, "the goalies"
    assert ('home=home_of.get(prop.team),\n                                       att_fit=att_fit if prop.market == "sog" '
            'else None) if p else None') in build, "the skaters"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
