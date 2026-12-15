"""Harsh weather keeps passing and receiving overs off the parlays and behind on the report card (15 December 2026).

The owner: "it doesn't really seem like weather is being looked into when selecting game report picks and parlays
for nfl ... we recommend passing yards or something when it's a super rainy game". Measured on the 2016-2026 regular
seasons (nflverse play-by-play, 5,692 team-games): the weather layer's average cuts are right, but in snow and in
rain that is cold or windy a team's passing finished under 70% of what the layer expected far more often than on a
fair day (24.3% of such rain games and 31.0% of snow games, against 14.7%). These hold (engine/weather.harsh,
engine/gameparlays.harsh_over and weather_leg, engine/gamereport._card_rows and sec_weather):

  * a game is harsh with snow likely, or rain likely at 15 mph or more, at 40°F or colder, or at a heavy rate; a
    mild rain, a fair day, an indoor game and an unread forecast are not; the NFL's weather and college's (a bare
    forecast hour) read alike;
  * in a harsh game a passing or receiving over rides no ticket and the census says "weather"; its unders, the
    running game and a fair game's overs ride as before; basketball never reads it; QB_WEATHER_LEGS=off turns it off;
  * on the report card such an over gives the player's seat to his other pick, and the weather section says why.

Run directly: `python3 tests/test_harsh_weather_keeps_passing_overs_off_the_parlays.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP          # noqa: E402
from engine import gamereport as R            # noqa: E402
from engine import ledger as L                # noqa: E402
from engine import weather as W               # noqa: E402
from engine.models import Weather             # noqa: E402

COLD_RAIN = {"dome": False, "temp_f": 37.0, "wind_mph": 13.0, "precip_chance": 0.85, "rain": True, "snow": False,
             "measured": True, "forecast": True}
FAIR = {"dome": False, "temp_f": 61.0, "wind_mph": 6.0, "precip_chance": 0.1, "rain": False, "snow": False,
        "measured": True, "forecast": True}


def test_what_makes_a_game_harsh():
    assert W.harsh(COLD_RAIN) == "rain likely with 37°F"
    assert W.harsh(dict(COLD_RAIN, temp_f=55.0, wind_mph=19.0)) == "rain likely with wind 19 mph"
    assert W.harsh(dict(COLD_RAIN, temp_f=55.0, wind_mph=8.0, precip_in=0.35)) == \
        "rain likely with about 0.35 in. an hour"
    assert W.harsh(dict(COLD_RAIN, temp_f=29.0, rain=False, snow=True)) == "snow likely"
    # a mild rain, a fair day, a roof, an unread forecast: not harsh
    assert W.harsh(dict(COLD_RAIN, temp_f=58.0, wind_mph=8.0)) is None
    assert W.harsh(FAIR) is None
    assert W.harsh({"dome": True}) is None
    assert W.harsh(dict(COLD_RAIN, measured=False)) is None
    assert W.harsh(None) is None and W.harsh("nonsense") is None
    # a chance under "likely" is no rain, however cold and windy
    assert W.harsh(dict(COLD_RAIN, precip_chance=0.4, rain=False)) is None
    # college's weather is the forecast hour alone: read the same way
    assert W.harsh({"temp_f": 39, "wind_mph": 9, "wind_dir": "NW", "precip_chance": 0.7, "dome": False}) == \
        "rain likely with 39°F"
    # a Weather reads the same as its dict
    assert W.harsh(Weather(temp_f=37.0, wind_mph=13.0, precip_chance=0.85, rain=True, measured=True)) == \
        "rain likely with 37°F"


GAMES = [{"home": "BUF", "away": "KC", "date": "2099-11-26", "kickoff": "20:20", "weather": dict(COLD_RAIN)},
         {"home": "LAR", "away": "SF", "date": "2099-11-26", "kickoff": "16:25", "weather": dict(FAIR)}]


def _row(player, team, opp, home, away, pos, market, side, line, p=0.66):
    return {"player": player, "team": team, "opponent": opp, "home": home, "away": away, "position": pos,
            "market": market, "market_label": market, "side": side, "line": line, "odds": -220,
            "book": "DraftKings", "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-26",
            "kickoff": "2099-11-26T20:20:00-05:00"}


def _board(sport="nfl"):
    return {"date": "2099-11-26", "games": [dict(g) for g in GAMES], "recommendations": [],
            "most_likely": [_row("Wet Passer", "BUF", "KC", "BUF", "KC", "QB", "pass_yds", "Over", 189.5),
                            _row("Wet Wideout", "BUF", "KC", "BUF", "KC", "WR", "rec_yds", "Over", 54.5),
                            _row("Wet Slot", "KC", "BUF", "BUF", "KC", "WR", "receptions", "Under", 4.5),
                            _row("Wet Back", "BUF", "KC", "BUF", "KC", "RB", "rush_yds", "Over", 59.5),
                            _row("Dry Passer", "LAR", "SF", "LAR", "SF", "QB", "pass_yds", "Over", 209.5)]}


class _World:
    """Nothing benched and no ledger, so only the weather moves a leg; the switch as given."""

    def __init__(self, switch=None):
        self.switch, self.was = switch, None

    def __enter__(self):
        self.was = (L.stake_plan, L.DEFAULT_DB, os.environ.get(GP.WEATHER_LEGS_ENV))
        L.stake_plan = lambda conn=None: {}
        L.DEFAULT_DB = Path("/nonexistent/ledger.db")
        if self.switch is None:
            os.environ.pop(GP.WEATHER_LEGS_ENV, None)
        else:
            os.environ[GP.WEATHER_LEGS_ENV] = self.switch
        GP._BOARD_LEGS.clear()
        return self

    def __exit__(self, *exc):
        L.stake_plan, L.DEFAULT_DB, was_env = self.was
        if was_env is None:
            os.environ.pop(GP.WEATHER_LEGS_ENV, None)
        else:
            os.environ[GP.WEATHER_LEGS_ENV] = was_env
        GP._BOARD_LEGS.clear()
        return False


def _legs(board, sport="nfl"):
    return {(l["player"], l["market"], str(l["side"]).upper()) for l in GP.legs_for(board, sport)}


def test_a_harsh_game_s_passing_and_receiving_overs_ride_no_ticket():
    with _World():
        legs = _legs(_board())
    assert ("Wet Passer", "pass_yds", "OVER") not in legs and ("Wet Wideout", "rec_yds", "OVER") not in legs, legs
    assert {("Wet Slot", "receptions", "UNDER"), ("Wet Back", "rush_yds", "OVER"),
            ("Dry Passer", "pass_yds", "OVER")} <= legs, "unders, the running game and a fair game ride as before"


def test_the_switch_and_the_leagues_the_weather_does_not_read():
    with _World("off"):
        legs = _legs(_board())
    assert ("Wet Passer", "pass_yds", "OVER") in legs and ("Wet Wideout", "rec_yds", "OVER") in legs
    with _World():
        assert GP.harsh_over("nba", {"market": "pass_yds", "side": "Over"}, COLD_RAIN) is None
        assert GP.harsh_over("cfb", {"market": "pass_yds", "side": "Over"}, COLD_RAIN) == "rain likely with 37°F"
        assert GP.harsh_over("nfl", {"market": "pass_yds", "side": "Under"}, COLD_RAIN) is None
        assert GP.harsh_over("nfl", {"market": "rush_yds", "side": "Over"}, COLD_RAIN) is None
        assert GP.weather_leg("nfl", {"market": "pass_yds", "side": "Over", "team": "BUF", "opponent": "KC"},
                              GP.weather_by_game(_board())) == "rain likely with 37°F"
        assert GP.weather_leg("nfl", {"market": "pass_yds", "side": "Over", "team": "LAR", "opponent": "SF"},
                              GP.weather_by_game(_board())) is None
        assert GP.weather_by_game({"games": "nonsense"}) == {}


def test_the_census_says_weather():
    picks = [{"player": "Wet Passer", "market": "pass_yds", "side": "OVER", "line": 189.5},
             {"player": "Wet Slot", "market": "receptions", "side": "UNDER", "line": 4.5}]
    with _World():
        fates = GP._picks_census(_board(), "nfl", dict(GAMES[0]), picks, now=dt.datetime(2099, 11, 26, 12, 0))
    assert fates == {"weather": 1, "strong": 1}, fates
    assert "weather" in GP.PICK_FATES


def _card(rows, weather):
    c = types.SimpleNamespace(featured=False, sport="nfl", home="BUF", away="KC", result={}, teams=("BUF", "KC"),
                              g={"weather": weather})
    was = R._card_pool
    R._card_pool = lambda _c, key="rows": list(rows)
    try:
        return [(r["player"], r["market"]) for r in R._card_rows(c)]
    finally:
        R._card_pool = was


def _card_row(player, market, p, side="OVER", team="BUF"):
    return {"player": player, "team": team, "opponent": "KC" if team == "BUF" else "BUF", "market": market,
            "side": side, "line": 4.5, "model_prob": p, "tier": "strong", "matchup_strength": 1, "lane": "prop",
            "home": "BUF", "away": "KC"}


def test_the_card_gives_the_seat_to_the_player_s_other_pick():
    rows = [_card_row("Wet Wideout", "rec_yds", 0.64), _card_row("Wet Wideout", "receptions", 0.62, side="UNDER"),
            _card_row("Wet Back", "rush_yds", 0.61)]
    with _World():
        assert _card(rows, COLD_RAIN)[0] == ("Wet Wideout", "receptions"), "his under takes the seat in the rain"
        assert _card(rows, FAIR)[0] == ("Wet Wideout", "rec_yds"), "his over keeps it on a fair day"
        # a player with only the over still has his pick on the card, behind the others
        only = [_card_row("Lone Wideout", "rec_yds", 0.66), _card_row("Wet Back", "rush_yds", 0.61)]
        assert _card(only, COLD_RAIN) == [("Wet Back", "rush_yds"), ("Lone Wideout", "rec_yds")]


def test_the_weather_section_says_why():
    c = types.SimpleNamespace(sport="nfl", g={"weather": dict(COLD_RAIN), "conditions": {}, "stadium": {}},
                              ideas={})
    sec = R.sec_weather(c)
    text = repr(sec)
    assert "Harsh weather (rain likely with 37°F)" in text and "ride none of the game's parlays" in text, text
    c.g["weather"] = dict(FAIR)
    assert "Harsh weather" not in repr(R.sec_weather(c))


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
