"""A college player's rushing yards and pass attempts read tonight's venue (step AKU, 1 December 2026).

College props read no venue at all. On 2023-2025 walked the way the college board builds a prop, a back at home ran
for 10% more against our number than on the road, and a quarterback at home threw 6% fewer passes (the home side leads
and runs, the road side trails and throws). Held out by season, rushing yards at half the fitted step (x1.026) and
pass attempts at the whole step (x0.967 at home) read closer in every season on every check; the other college
markets read none, nor does a neutral site or a bowl; CFB_HOME_STEP=off undoes it and leaves the NFL's step alone.

    python3 tests/test_cfb_home_field_reads_rushing_yards_and_pass_attempts.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import projection as P                                 # noqa: E402
from engine.models import Game, GameLog, Prop, SportsbookLine, Team, Weather, DefenseProfile  # noqa: E402

OPP = Team(abbr="X", name="X", defense=DefenseProfile(team="X"))


def _prop(team, market, value, pos):
    logs = [GameLog(week=6 - j, opponent="", value=value) for j in range(5)]
    return Prop(player="C Player", team=team, opponent="X", position=pos, market=market, logs=logs, career_avg=value,
                vs_opponent_avg=None, lines=[SportsbookLine("proxy", value - 0.5, -110, -110)], aux={})


def _game(**kw):
    return Game(home="UGA", away="BAMA", weather=Weather(dome=True), **kw)


def _switch(env, value):
    old = os.environ.get(env)
    if value is None:
        os.environ.pop(env, None)
    else:
        os.environ[env] = value
    return old


def _mean(team, market="rush_yds", value=80.0, pos="RB", game=None, sport="cfb"):
    return P.build_projection(_prop(team, market, value, pos), game or _game(), OPP, sport=sport).mean


def test_a_college_back_runs_for_more_at_home_and_less_on_the_road():
    old = _switch(P.HOME_STEP_CFB_ENV, None)
    try:
        home, road = _mean("UGA"), _mean("BAMA")
        base = _mean("UGA", game=_game(neutral_site=True))
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old)
    assert abs(home / base - 1.026) < 1e-9 and abs(road / base - 1.0 / 1.026) < 1e-9


def test_a_college_quarterback_throws_less_at_home_and_more_on_the_road():
    old = _switch(P.HOME_STEP_CFB_ENV, None)
    try:
        home = _mean("UGA", "pass_att", 32.0, "QB")
        road = _mean("BAMA", "pass_att", 32.0, "QB")
        base = _mean("UGA", "pass_att", 32.0, "QB", game=_game(neutral_site=True))
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old)
    assert abs(home / base - 0.967) < 1e-9 and abs(road / base - 1.0 / 0.967) < 1e-9
    assert road > base > home


def test_the_other_college_markets_read_no_venue():
    old = _switch(P.HOME_STEP_CFB_ENV, None)
    try:
        for market, value, pos in (("rec_yds", 60.0, "WR"), ("receptions", 5.0, "WR"), ("pass_yds", 240.0, "QB"),
                                   ("pass_cmp", 20.0, "QB"), ("rush_att", 15.0, "RB")):
            assert P.home_step(market, _game(), "UGA", sport="cfb") == (1.0, ""), market
            assert _mean("UGA", market, value, pos) == _mean("BAMA", market, value, pos), market
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old)


def test_no_venue_at_a_neutral_site_or_on_the_walks_stand_in_and_no_table_crosses_leagues():
    old = _switch(P.HOME_STEP_CFB_ENV, None)
    try:
        assert P.home_step("rush_yds", _game(neutral_site=True), "UGA", sport="cfb") == (1.0, ""), "bowls, title games"
        stand_in = Game(home="HOME", away="AWAY", weather=Weather(dome=True))
        assert P.home_step("rush_yds", stand_in, "HOME", sport="cfb") == (1.0, "")
        assert P.home_step("rush_yds", _game(), "UGA", sport="nfl") == (1.0, ""), "the NFL's rushing reads no venue"
        assert P.home_step("pass_yds", _game(), "UGA", sport="cfb") == (1.0, ""), "college passing yards read none"
        assert P.home_step("rush_yds", _game(), "UGA", sport="nba") == (1.0, "")
        assert P.home_step("rush_yds", _game(), "TEX", sport="cfb") == (1.0, ""), "a team in neither seat"
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old)


def test_each_leagues_switch_turns_off_only_its_own_step():
    old_cfb = _switch(P.HOME_STEP_CFB_ENV, "off")
    old_nfl = _switch(P.HOME_STEP_ENV, None)
    try:
        assert P.home_step("rush_yds", _game(), "UGA", sport="cfb") == (1.0, "")
        assert P.home_step("pass_yds", _game(), "UGA", sport="nfl")[0] == 1.011, "the NFL's step stays on"
        _switch(P.HOME_STEP_CFB_ENV, None)
        _switch(P.HOME_STEP_ENV, "off")
        assert P.home_step("rush_yds", _game(), "UGA", sport="cfb")[0] == 1.026, "college's stays on"
        assert P.home_step("pass_yds", _game(), "UGA", sport="nfl") == (1.0, "")
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old_cfb)
        _switch(P.HOME_STEP_ENV, old_nfl)


def test_the_chain_and_the_card_say_it():
    old = _switch(P.HOME_STEP_CFB_ENV, None)
    try:
        back = P.build_projection(_prop("UGA", "rush_yds", 80.0, "RB"), _game(), OPP, sport="cfb")
        qb = P.build_projection(_prop("BAMA", "pass_att", 32.0, "QB"), _game(), OPP, sport="cfb")
        qb_home = P.build_projection(_prop("UGA", "pass_att", 32.0, "QB"), _game(), OPP, sport="cfb")
    finally:
        _switch(P.HOME_STEP_CFB_ENV, old)
    step = [s for s in back.chain["steps"] if s["key"] == "venue"]
    assert len(step) == 1 and step[0]["label"] == "Home field"
    assert abs(back.chain["mean"] - back.mean) < 1e-6, "the chain's arithmetic lands on the number"
    assert any(r.startswith("At home: rush yds run higher at home than on the road") for r in back.reasons)
    assert any(r.startswith("On the road: pass attempts run higher on the road than at home") for r in qb.reasons)
    assert any(r.startswith("At home: pass attempts run lower at home than on the road") for r in qb_home.reasons)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
