"""The box's own weather path reaches the harsh-weather guard (15 December 2026).

The box reads the National Weather Service (QB_WEATHER_SOURCE=nws since 6 November, docs/RUN_NEXT.md section 9),
and the guard that keeps passing and receiving overs off a harsh game's parlays (engine/weather.harsh, 0b3f95f6)
was tested on Open-Meteo's shape. Week 15's first outdoor night games are Saturday 19 December's (Seattle at
Philadelphia, Chicago at Buffalo at 8:20 PM), so these run the NFL's path as the box runs it, the NWS's own replies
stubbed and nothing fetched (engine/nflwx.attach, engine/cfb/wx.fetch_forecast and pick_hour, engine/sources/nws):

  * a night of snow showers at 27°F is "snow likely";
  * cold rain at 36°F with an 18 mph wind is harsh, named by both; a mild, dry night is not;
  * a dome reads no forecast at all and is never harsh.

Run directly: `python3 tests/test_the_nws_reading_reaches_the_harsh_weather_guard.py`
"""
from __future__ import annotations

import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import nflwx                           # noqa: E402
from engine import weather as W                    # noqa: E402
from engine.sources import fetch as F              # noqa: E402
from engine.sources import nws                     # noqa: E402

HOURS = ("2026-12-19T19:00:00-05:00", "2026-12-19T20:00:00-05:00", "2026-12-19T21:00:00-05:00",
         "2026-12-19T22:00:00-05:00", "2026-12-19T23:00:00-05:00")
#: The grid's raw data: 6 mm over the six hours from 7 PM Eastern, gusts to 48 km/h.
GRID = {"properties": {
    "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [
        {"validTime": "2026-12-20T00:00:00+00:00/PT6H", "value": 6.0}]},
    "windGust": {"uom": "wmoUnit:km_h-1", "values": [
        {"validTime": "2026-12-20T00:00:00+00:00/PT6H", "value": 48.0}]}}}


def _periods(temp, pop, wind, sky):
    return {"properties": {"periods": [
        {"startTime": h, "temperature": temp, "temperatureUnit": "F", "probabilityOfPrecipitation": {"value": pop},
         "windSpeed": f"{wind} mph", "windDirection": "W", "shortForecast": sky} for h in HOURS]}}


def _game(home="BUF", away="CHI", roof="outdoors", kickoff="20:20", date="2026-12-19"):
    return types.SimpleNamespace(home=home, away=away, roof=roof, neutral_site=False, venue="", weather=None,
                                 kickoff=kickoff, date=date)


def _attach(g, periods):
    """nflwx.attach as the box runs it, the NWS's replies stubbed: (games attached, the URLs asked)."""
    asked = []

    def fake(url, name, ttl=0, **kw):
        asked.append(url)
        if "/points/" in url:
            return {"properties": {"forecastHourly": "https://api.weather.gov/gridpoints/BUF/40,60/forecast/hourly",
                                   "forecastGridData": "https://api.weather.gov/gridpoints/BUF/40,60"}}
        return periods if url.endswith("/hourly") else GRID
    real, saved = F.fetch_json, os.environ.get(nws.ENV_SOURCE)
    F.fetch_json = fake
    os.environ[nws.ENV_SOURCE] = "nws"
    try:
        return nflwx.attach([g]), asked
    finally:
        F.fetch_json = real
        if saved is None:
            os.environ.pop(nws.ENV_SOURCE, None)
        else:
            os.environ[nws.ENV_SOURCE] = saved


def test_a_snowy_buffalo_night_from_the_nws_is_harsh():
    g = _game()
    n, asked = _attach(g, _periods(27, 85, 16, "Snow Showers"))
    assert n == 1 and asked and all("api.weather.gov" in u for u in asked), asked
    w = g.weather
    assert (w.temp_f, w.wind_mph, w.precip_chance, w.snow) == (27.0, 16.0, 0.85, True), w
    assert w.gust_mph == 30 and w.precip_in == 0.04, w
    assert W.harsh(w) == "snow likely"


def test_cold_wind_driven_rain_is_harsh_and_a_mild_night_is_not():
    g = _game()
    _attach(g, _periods(36, 85, 18, "Rain"))
    assert g.weather.rain and not g.weather.snow, g.weather
    assert W.harsh(g.weather) == "rain likely with wind 18 mph and 36°F"
    g = _game()
    _attach(g, _periods(45, 20, 8, "Mostly Cloudy"))
    assert g.weather.measured and W.harsh(g.weather) is None, g.weather


def test_a_dome_is_never_harsh_and_reads_no_forecast():
    g = _game(home="LAC", away="SF", roof="dome", kickoff="20:15", date="2026-12-17")
    n, asked = _attach(g, _periods(27, 85, 16, "Snow Showers"))
    assert n == 1 and asked == [], asked
    assert g.weather.dome and W.harsh(g.weather) is None, g.weather


if __name__ == "__main__":
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
