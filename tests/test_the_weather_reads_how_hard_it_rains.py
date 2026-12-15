"""The weather reads how hard it will rain and gust, and reads it fresher near kickoff (15 December 2026).

The owner: "maybe we need too use a better and more in depth way of finding weather and seeing how hard it's actually
raining or wind". The kickoff reading said how LIKELY rain was and the sustained wind, from a forecast up to three
hours old when a pick posted. These hold (engine/cfb/wx, engine/sources/nws, engine/nflwx, engine/pipeline,
engine/gamereport):

  * Open-Meteo is asked for the rain amount (inches) and the gusts beside the chance; the kickoff reading keeps the
    hardest hour of rain and the strongest gust over the game's first three hours;
  * the NWS's grid data gives the same two (millimetres over its periods, km/h), read into the hourly table's own
    columns in the boards' units; where the NWS names no grid data the reading is as it was;
  * within six hours of kickoff a forecast is read again after 45 minutes, three hours otherwise;
  * the NFL's Weather and the board's game carry both; the game report says the gusts and how hard it rains;
  * a heavy hour (0.30 in. or more) makes a wet game harsh (engine/weather.harsh).

Run directly: `python3 tests/test_the_weather_reads_how_hard_it_rains.py`
"""
from __future__ import annotations

import datetime as dt
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as R                 # noqa: E402
from engine import nflwx                           # noqa: E402
from engine import weather as W                    # noqa: E402
from engine.cfb import wx                          # noqa: E402
from engine.sources import nws                     # noqa: E402

#: Open-Meteo's own hourly shape, UTC, with the two new columns.
OPEN_METEO = {"hourly": {
    "time": ["2026-12-13T17:00", "2026-12-13T18:00", "2026-12-13T19:00", "2026-12-13T20:00", "2026-12-13T21:00"],
    "temperature_2m": [40.1, 39.0, 38.2, 37.5, 37.0],
    "wind_speed_10m": [12.0, 14.0, 15.0, 16.0, 13.0],
    "wind_direction_10m": [300, 310, 315, 320, 320],
    "precipitation_probability": [70, 85, 90, 90, 60],
    "precipitation": [0.04, 0.08, 0.33, 0.12, 0.02],
    "wind_gusts_10m": [22.0, 25.0, 31.0, 28.0, 20.0]}}


def test_the_kickoff_reading_keeps_the_hardest_hour_and_the_strongest_gust():
    got = wx.pick_hour(OPEN_METEO, "2026-12-13T13:00:00-05:00")       # 18:00 UTC: 18, 19 and 20 read
    assert got == {"temp_f": 39, "wind_mph": 14, "wind_dir": "NW", "precip_chance": 0.85, "precip_in": 0.33,
                   "gust_mph": 31}, got
    # a table without the two columns reads as it did
    bare = {"hourly": {k: v for k, v in OPEN_METEO["hourly"].items() if k not in ("precipitation", "wind_gusts_10m")}}
    assert "precip_in" not in wx.pick_hour(bare, "2026-12-13T13:00:00-05:00")


def test_open_meteo_is_asked_for_both_in_inches_and_mph():
    import os
    from engine.sources import fetch as F
    seen = {}
    real, saved = F.fetch_json, os.environ.pop(nws.ENV_SOURCE, None)
    F.fetch_json = lambda url, name, ttl=0, **kw: seen.update(url=url, ttl=ttl) or {"hourly": {}}
    try:
        wx.fetch_forecast(42.7738, -78.787, "2026-12-13", ttl=wx.NEAR_TTL)
    finally:
        F.fetch_json = real
        if saved is not None:
            os.environ[nws.ENV_SOURCE] = saved
    assert "precipitation,wind_gusts_10m" in seen["url"] and "precipitation_unit=inch" in seen["url"], seen
    assert seen["ttl"] == wx.NEAR_TTL


GRID = {"properties": {
    "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [
        {"validTime": "2026-11-08T18:00:00+00:00/PT6H", "value": 15.24},
        {"validTime": "2026-11-09T00:00:00+00:00/PT6H", "value": None},
        {"validTime": "not an interval", "value": 3.0}]},
    "windGust": {"uom": "wmoUnit:km_h-1", "values": [
        {"validTime": "2026-11-08T18:00:00+00:00/PT1H", "value": 48.28032},
        {"validTime": "2026-11-08T19:00:00+00:00/PT2H", "value": 56.32704}]}}}
PERIODS = {"properties": {"periods": [
    {"startTime": "2026-11-08T13:00:00-05:00", "temperature": 48, "temperatureUnit": "F",
     "probabilityOfPrecipitation": {"value": 80}, "windSpeed": "14 mph", "windDirection": "NW"},
    {"startTime": "2026-11-08T14:00:00-05:00", "temperature": 47, "temperatureUnit": "F",
     "probabilityOfPrecipitation": {"value": 90}, "windSpeed": "15 mph", "windDirection": "NW"}]}}


def test_the_nws_grid_gives_the_amount_and_the_gusts_in_the_boards_units():
    ex = nws.grid_extras(GRID)
    assert ex["2026-11-08T18:00"] == {"precipitation": 0.1, "wind_gusts_10m": 30.0}, ex
    assert ex["2026-11-08T20:00"] == {"precipitation": 0.1, "wind_gusts_10m": 35.0}
    assert ex["2026-11-08T23:00"] == {"precipitation": 0.1} and "2026-11-09T00:00" not in ex
    asked = []

    def fetch(url, cache_name, ttl):
        asked.append((url, cache_name))
        if "/points/" in url:
            return {"properties": {"forecastHourly": "https://api.weather.gov/gridpoints/BUF/40,60/forecast/hourly",
                                   "forecastGridData": "https://api.weather.gov/gridpoints/BUF/40,60"}}
        return PERIODS if url.endswith("/hourly") else GRID
    t = nws.forecast(42.7738, -78.787, ttl=600, fetch=fetch)
    assert [a[0] for a in asked][-1] == "https://api.weather.gov/gridpoints/BUF/40,60"
    assert asked[-1][1].startswith("nws_griddata_"), "its own cache, apart from the hourly and the points"
    assert t["hourly"]["precipitation"] == [0.1, 0.1] and t["hourly"]["wind_gusts_10m"] == [30.0, 35.0], t
    got = wx.pick_hour(t, "2026-11-08T13:00:00-05:00")
    assert got["precip_in"] == 0.1 and got["gust_mph"] == 35, got
    # a grid that will not answer keeps the hour as it was
    def broken(url, cache_name, ttl):
        if "/points/" in url:
            return fetch(url, cache_name, ttl)
        if url.endswith("/hourly"):
            return PERIODS
        raise OSError("503")
    t = nws.forecast(42.7738, -78.787, ttl=600, fetch=broken)
    assert "precipitation" not in t["hourly"] and wx.pick_hour(t, "2026-11-08T13:00:00-05:00")["wind_mph"] == 14


def test_a_forecast_is_read_again_sooner_near_kickoff():
    now = dt.datetime(2026, 12, 13, 15, 0, tzinfo=dt.timezone.utc)
    assert wx.ttl_for("2026-12-13T13:00:00-05:00", now=now) == wx.NEAR_TTL == 45 * 60
    assert wx.ttl_for("2026-12-14T20:20:00-05:00", now=now) == wx.FORECAST_TTL == 3 * 3600
    assert wx.ttl_for("not a time", now=now) == wx.FORECAST_TTL


def test_the_nfl_game_carries_both_and_the_report_says_them():
    g = types.SimpleNamespace(home="BUF", away="KC", roof="outdoors", neutral_site=False, venue="", weather=None,
                              kickoff="13:00", date="2026-12-13")
    n = nflwx.attach([g], forecast=lambda lat, lon, date, when: wx.pick_hour(OPEN_METEO, "2026-12-13T13:00:00-05:00"))
    assert n == 1 and g.weather.precip_in == 0.33 and g.weather.gust_mph == 31, g.weather
    assert W.harsh(g.weather) == "rain likely with 39°F and about 0.33 in. an hour"
    w = {"dome": False, "temp_f": 39.0, "wind_mph": 14.0, "precip_chance": 0.85, "rain": True, "measured": True,
         "forecast": True, "precip_in": 0.33, "gust_mph": 31}
    c = types.SimpleNamespace(sport="nfl", g={"weather": w, "conditions": {}, "stadium": {}}, ideas={})
    text = repr(R.sec_weather(c))
    assert "gusts to 31 mph" in text and "heavy at its hardest, about 0.33 in. an hour" in text, text
    calm = dict(w, gust_mph=16, precip_in=0.05)
    c.g["weather"] = calm
    text = repr(R.sec_weather(c))
    assert "gusts to" not in text and "light at its hardest, about 0.05 in. an hour" in text, text


def test_the_board_s_game_carries_both():
    from engine import pipeline as P
    from engine.models import Weather
    g = types.SimpleNamespace()
    src = (ROOT / "engine" / "pipeline.py").read_text()
    assert '**({"precip_in": w.precip_in} if getattr(w, "precip_in", None) is not None else {}),' in src
    assert '**({"gust_mph": w.gust_mph} if getattr(w, "gust_mph", None) is not None else {}),' in src
    assert Weather().precip_in is None and Weather().gust_mph is None, "unread until a source says"
    assert callable(P._game_to_dict) and g is not None


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
