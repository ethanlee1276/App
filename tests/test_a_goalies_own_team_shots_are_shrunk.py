"""A goalie's own team's shots allowed are shrunk toward the league, as the opponent's are (step AJZ, 30 Nov 2026).

The shots a goalie faces are his team's shots allowed a game times the opponent's shots taken. The opponent's number
was always shrunk n/(n+20) toward the league; his own team's was read raw. Shrinking it the same way read the shots
a team faced closer in every season of five held out.

    python3 tests/test_a_goalies_own_team_shots_are_shrunk.py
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
TEAMS = {"BOS": {"sog_against": 34.0, "sog_for": 30.0, "n": 20}, "NYR": {"sog_against": 26.0, "sog_for": 30.0, "n": 20}}


def test_his_teams_shots_allowed_are_pulled_toward_the_league():
    avg = (34.0 + 26.0) / 2
    got = M.own_shots_allowed(TEAMS, "BOS")
    assert abs(got - (avg + (34.0 - avg) * 20 / 40)) < 1e-12, "n/(n+20) of the way from the league's 30 to 34"
    assert M.own_shots_allowed(TEAMS, "NYR") < 30.0 < M.own_shots_allowed(TEAMS, "BOS")
    assert M.own_shots_allowed(TEAMS, "XXX") is None
    many = {"BOS": dict(TEAMS["BOS"], n=200), "NYR": TEAMS["NYR"]}
    assert M.own_shots_allowed(many, "BOS") > got, "the more games behind it, the less it is pulled"


def test_the_saves_read_uses_it_and_the_switch_turns_it_off():
    shrunk = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR")
    old = os.environ.get(M.OWN_SHOTS_ENV)
    try:
        os.environ[M.OWN_SHOTS_ENV] = "off"
        raw = M.goalie_projection(GOALIE, {"sv": 0.9}, TEAMS, "BOS", "NYR")
        assert M.own_shots_allowed(TEAMS, "BOS") == 34.0 and not M.own_shots_shrunk_on()
    finally:
        if old is None:
            os.environ.pop(M.OWN_SHOTS_ENV, None)
        else:
            os.environ[M.OWN_SHOTS_ENV] = old
    assert shrunk["shots"] < raw["shots"], "a leaky team's goalie faces fewer shots once its number is shrunk"
    assert abs(shrunk["shots"] / raw["shots"] - 32.0 / 34.0) < 1e-2


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
