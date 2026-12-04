"""A football player's passing and receiving yards read tonight's venue (step AKT, 1 December 2026).

The NFL number read no venue at all. On five seasons walked the way the live slate builds a prop, a quarterback at
home passed for 7% more against our number than on the road, and a receiver gained 4% more. A step of home x f and
road / f read the board's line closer in every season; sized on the three newest seasons (the league's home edge has
shrunk), it is x1.011 for passing yards and x1.004 for receiving yards. Catches and rushing read no venue, nor does a
neutral site, college, or the walks' stand-in game; NFL_HOME_STEP=off undoes it.

    python3 tests/test_nfl_home_field_reads_passing_and_receiving_yards.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import projection as P                                 # noqa: E402
from engine.models import Game, GameLog, Prop, SportsbookLine, Team, Weather, DefenseProfile  # noqa: E402

OPP = Team(abbr="X", name="X", defense=DefenseProfile(team="X"))


def _prop(team, market="pass_yds", value=250.0, pos="QB"):
    logs = [GameLog(week=5 - j, opponent="", value=value) for j in range(4)]
    return Prop(player="Q B", team=team, opponent="X", position=pos, market=market, logs=logs, career_avg=value,
                vs_opponent_avg=None, lines=[SportsbookLine("proxy", value - 0.5, -110, -110)], aux={})


def _game(**kw):
    return Game(home="KC", away="DEN", weather=Weather(dome=True), **kw)


def _switch(value):
    old = os.environ.get(P.HOME_STEP_ENV)
    if value is None:
        os.environ.pop(P.HOME_STEP_ENV, None)
    else:
        os.environ[P.HOME_STEP_ENV] = value
    return old


def _mean(team, market="pass_yds", game=None, sport="nfl", value=250.0, pos="QB"):
    return P.build_projection(_prop(team, market, value, pos), game or _game(), OPP, sport=sport).mean


def test_a_quarterback_passes_for_more_at_home_and_less_on_the_road():
    old = _switch(None)
    try:
        home, road = _mean("KC"), _mean("DEN")
        base = _mean("KC", game=_game(neutral_site=True))
    finally:
        _switch(old)
    assert abs(home / base - 1.011) < 1e-9 and abs(road / base - 1.0 / 1.011) < 1e-9


def test_a_receivers_yards_move_by_a_quarter_of_the_step():
    old = _switch(None)
    try:
        home = _mean("KC", "rec_yds", value=60.0, pos="WR")
        base = _mean("KC", "rec_yds", game=_game(neutral_site=True), value=60.0, pos="WR")
    finally:
        _switch(old)
    assert abs(home / base - 1.004) < 1e-9


def test_catches_and_rushing_read_no_venue():
    old = _switch(None)
    try:
        for market, value, pos in (("receptions", 5.0, "WR"), ("rush_yds", 70.0, "RB")):
            assert _mean("KC", market, value=value, pos=pos) == _mean("DEN", market, value=value, pos=pos), market
            assert P.home_step(market, _game(), "KC") == (1.0, "")
    finally:
        _switch(old)


def test_no_venue_at_a_neutral_site_in_college_or_on_the_walks_stand_in():
    old = _switch(None)
    try:
        assert P.home_step("pass_yds", _game(neutral_site=True), "KC") == (1.0, "")
        assert P.home_step("pass_yds", _game(), "KC", sport="cfb") == (1.0, "")
        stand_in = Game(home="HOME", away="AWAY", weather=Weather(dome=True))
        assert P.home_step("pass_yds", stand_in, "HOME") == (1.0, ""), "the walks' game has no venue"
        assert P.home_step("pass_yds", _game(), "NYJ") == (1.0, ""), "a team in neither seat reads none"
        assert P.home_step("pass_yds", None, "KC") == (1.0, "")
    finally:
        _switch(old)


def test_the_switch_off_reads_no_venue():
    old = _switch("off")
    try:
        assert _mean("KC") == _mean("DEN")
        assert P.home_step("pass_yds", _game(), "KC") == (1.0, "")
    finally:
        _switch(old)


def test_the_chain_and_the_card_say_it():
    old = _switch(None)
    try:
        home = P.build_projection(_prop("KC"), _game(), OPP, sport="nfl")
        road = P.build_projection(_prop("DEN"), _game(), OPP, sport="nfl")
        flat = P.build_projection(_prop("KC"), _game(neutral_site=True), OPP, sport="nfl")
    finally:
        _switch(old)
    step = [s for s in home.chain["steps"] if s["key"] == "venue"]
    assert len(step) == 1 and step[0]["label"] == "Home field"
    assert abs(home.chain["mean"] - home.mean) < 1e-6, "the chain's arithmetic lands on the number"
    assert any(r.startswith("At home: pass yds") for r in home.reasons)
    assert any(r.startswith("On the road: pass yds") for r in road.reasons)
    assert not [s for s in flat.chain["steps"] if s["key"] == "venue"], "no step where nothing moved"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
