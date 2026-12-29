"""In the NFL playoffs a team's second back does less: said on the report, in the numbers only when switched on.

Measured on 261 playoff games of second backs, 2015-2025: 25% fewer rushing yards and 16% fewer carries than their
usual (engine/playoffbacks). What these hold: with the switch off no projection moves, in the playoffs or out of them;
with it on, the second back's carries and rushing yards are cut and nobody else's; a man with too few games to have a
usual is not named, nor the man behind him.

    python3 tests/test_the_playoffs_second_back.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())



def _shut(*_a, **_k):
    raise OSError("no network in a test")


urllib.request.urlopen = _shut

from engine import playoffbacks as PB                            # noqa: E402
from engine.data_loader import Slate                             # noqa: E402
from engine.models import DefenseProfile, Game, GameLog, Prop, SportsbookLine, Team, Weather      # noqa: E402
from engine.projection import build_projection                   # noqa: E402


def _prop(name, team, market, each, games=8, pos="RB"):
    logs = [GameLog(week=17 - i, opponent="NYJ", value=each) for i in range(games)]
    return Prop(player=name, team=team, opponent="DET" if team == "SEA" else "SEA", position=pos, market=market, logs=logs,
                career_avg=each, vs_opponent_avg=None, lines=[SportsbookLine(book="FanDuel", line=each - 0.5,
                                                                             over_odds=-110, under_odds=-110)],
                usage_role="rb1", headshot="")


def _slate(playoff=True, third_games=8):
    g = Game(home="DET", away="SEA", weather=Weather(dome=True, temp_f=70, wind_mph=0), injuries=[], spread=-2.5, total=45.5,
             playoff=playoff)
    props = [_prop("Lead Back", "SEA", "rush_att", 16), _prop("Lead Back", "SEA", "rush_yds", 70),
             _prop("Second Back", "SEA", "rush_att", 7), _prop("Second Back", "SEA", "rush_yds", 30),
             _prop("Second Back", "SEA", "receptions", 1),
             _prop("New Back", "DET", "rush_att", 6, games=2), _prop("Lone Back", "DET", "rush_att", 15),
             _prop("Deep Back", "DET", "rush_att", 4, games=third_games)]
    teams = {t: Team(abbr=t, name=t, defense=DefenseProfile(team=t)) for t in ("SEA", "DET")}
    return Slate(date="2026-W19", teams=teams, games=[g], props=props)


def _numbers(slate):
    PB.stamp(slate)
    return {(p.player, p.market): build_projection(p, slate.games[0], slate.teams[p.opponent]).mean
            for p in slate.props}


def _with(word, make):
    was = os.environ.pop(PB.ENV, None)
    if word:
        os.environ[PB.ENV] = word
    try:
        return make()
    finally:
        os.environ.pop(PB.ENV, None)
        if was is not None:
            os.environ[PB.ENV] = was


def test_who_is_the_second_back():
    assert PB.second_backs(_slate()) == {"SEA": "Second Back"}, "Detroit's second has two games: nobody is named"
    assert PB.second_backs(_slate(playoff=False)) == {}


def test_with_the_first_back_out_the_second_is_the_first():
    """29 December 2026: in a made-up Wild Card week Seattle's lead back was hurt, his stand-in had run 24 times the week
    before, and the report called the stand-in the second back, who "gets less"."""
    from engine.models import Injury
    def named(status, who="Lead Back", team="SEA", third=False):
        s = _slate()
        if third:
            s.props.append(_prop("Third Back", "SEA", "rush_att", 4))
        s.games[0].injuries = [Injury(team=team, player=who, position="RB", role="", status=status)]
        return PB.second_backs(s)
    assert named("Out") == {} == named("IR") == named("Doubtful")
    assert named("Out", third=True) == {"SEA": "Third Back"}
    assert named("Questionable") == {"SEA": "Second Back"}
    s = _slate()
    s.games[0].injuries = [Injury(team="SEA", player=None, position="", role="", status=None)]
    assert PB.stamp(s) == {"SEA": "Second Back"}, "a listing with no name costs no board"
    s.games[0].injuries = None
    assert PB.stamp(s) == {"SEA": "Second Back"}
    assert named("Out", team="DET") == {"SEA": "Second Back"}, "another club's man of that name"


def test_off_nothing_moves_and_on_he_alone():
    season = _with("on", lambda: _numbers(_slate(playoff=False)))
    assert _with(None, lambda: _numbers(_slate())) == season, "off by default, and the season never reads it"
    on = _with("on", lambda: _numbers(_slate()))
    for k, v in on.items():
        want = PB.MULT.get(k[1], 1.0) if k[0] == "Second Back" else 1.0
        assert abs(v / season[k] - want) < 0.011, (k, v, season[k])


def test_the_numbers_are_the_measured_ones():
    assert PB.MULT == {"rush_yds": 0.75, "rush_att": 0.86}, "a new measure comes with new words (`say`, the module note)"
    assert "25% fewer yards" in PB.say({"SEA": "A"}, ["SEA"], str)


def test_the_line_says_whether_the_numbers_take_it():
    say = lambda: PB.say({"SEA": "Second Back"}, ["SEA", "DET"], lambda t: "Seahawks")      # noqa: E731
    off, on = _with(None, say), _with("on", say)
    assert "Second Back (Seahawks)" in off and off.endswith("do not count that") and on.endswith("Our numbers count that")
    assert PB.say({}, ["SEA", "DET"], str) == "" == PB.say(None, ["SEA"], str)


def test_the_schedule_says_a_playoff_game():
    src = (ROOT / "engine" / "sources" / "nflverse.py").read_text(encoding="utf-8")
    assert 'playoff=_s(r, "game_type", default="REG").upper() in ("WC", "DIV", "CON", "SB")' in src
    assert Game(home="A", away="B", weather=Weather(dome=True, temp_f=70, wind_mph=0), injuries=[]).playoff is False


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in tests:
        f()
    print(f"{len(tests)} tests passed.")
