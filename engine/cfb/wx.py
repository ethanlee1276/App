"""Kickoff weather for the college slate.

Ethan, 2026-08-24: "can you now work on the cfb weather next."

The pieces existed on three shelves and nobody had joined them. ESPN's
scoreboard already names each game's VENUE and says whether it is indoor
(engine/sources/cfbdata stores both, plus a `weather_checked: False`
stamped per §2, waiting). CollegeFootballData's /venues endpoint carries
latitude and longitude for every college stadium — the one thing the
front end's old excuse ("no weather feed covers college venues") was
actually about, unlocked by the CFBD key the talent prior already needs.
And Open-Meteo answers hourly forecasts keylessly, the same service the
MLB board has read per-park all season.

JOINED ON THE VENUE, NOT THE HOME TEAM, deliberately: a neutral-site
game — a kickoff classic in Atlanta, a bowl — is played where it is
played, and the home school's stadium can be a thousand miles from the
weather that matters. ESPN names the actual venue per game; CFBD knows
where that venue is.

FORECAST AT THE KICKOFF HOUR, not "current". A Saturday slate is built
days ahead, and current conditions on Wednesday say nothing about
Saturday night. Open-Meteo's hourly forecast covers 16 days; the hour
nearest kickoff is the reading.

A MISS IS A MISS. A venue CFBD does not list, a forecast that will not
answer, a kickoff too far out — the game simply keeps
`weather_checked: False` and the card keeps saying "weather not
pulled". Nothing is invented; §2 stays intact.

Pure joins, tested offline; the two fetchers cache and degrade like
every other source here.
"""

from __future__ import annotations

import datetime as _dt

VENUES_TTL = 30 * 24 * 3600      # stadiums do not move
FORECAST_TTL = 3 * 3600
#: FRESHER NEAR KICKOFF (15 December 2026). A pick posts 75 to 90 minutes before kickoff, and a forecast read three
#: hours before that is the one it was made on. Within NEAR_KICKOFF_S of kickoff the forecast is read again after
#: NEAR_TTL.
NEAR_KICKOFF_S = 6 * 3600
NEAR_TTL = 45 * 60
#: The game's first hours read for the hardest rain and the strongest gust (`pick_hour`): kickoff's and the next two.
GAME_HOURS = 3


def ttl_for(kickoff_iso: str, now=None) -> int:
    """How long a forecast for this kickoff may be kept: NEAR_TTL within NEAR_KICKOFF_S of it, else FORECAST_TTL."""
    try:
        ko = _dt.datetime.fromisoformat(str(kickoff_iso).replace("Z", "+00:00"))
        if ko.tzinfo is None:
            ko = ko.replace(tzinfo=_dt.timezone.utc)
        now = now or _dt.datetime.now(_dt.timezone.utc)
        return NEAR_TTL if -3600 <= (ko - now).total_seconds() <= NEAR_KICKOFF_S else FORECAST_TTL
    except (TypeError, ValueError):
        return FORECAST_TTL

#: Eight-way compass from a bearing, for the card's "12mph NW".
_COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def compass(bearing: float | None) -> str:
    if bearing is None:
        return ""
    return _COMPASS[int(((float(bearing) % 360) + 22.5) // 45) % 8]


def fetch_venues() -> list:
    """Every college venue CFBD knows, with coordinates. Needs the key."""
    from ..sources import cfbd
    return cfbd._get("/venues", {}, "cfbd_venues.json", ttl=VENUES_TTL)


def venue_index(rows: list) -> dict:
    """{normalized venue name: {lat, lon, dome}}.

    Normalized with cfbdata.name_key — the same treatment ESPN's names
    get — so "Sanford Stadium" joins "Sanford Stadium" whatever the two
    feeds did about punctuation and case.
    """
    from ..sources.cfbdata import name_key
    out: dict = {}
    for v in rows or []:
        name = (v.get("name") or "").strip()
        lat, lon = v.get("latitude"), v.get("longitude")
        if not name or lat is None or lon is None:
            continue
        out[name_key(name)] = {"lat": float(lat), "lon": float(lon),
                               "dome": bool(v.get("dome"))}
    return out


def fetch_forecast(lat: float, lon: float, date: str, ttl: int = FORECAST_TTL) -> dict:
    """The hourly board for one place and day, from the source the boards
    read (`engine.sources.nws.source`, 2026-11-06): the National Weather
    Service's (US venues; public domain, commercial use allowed), or
    Open-Meteo's (keyless; its free API is for non-commercial use). The two
    come back in one shape, so `pick_hour` reads either. The NFL's kickoff
    reading comes through here too (`engine.nflwx`)."""
    from ..sources import nws
    if nws.source() == "nws":
        return nws.forecast(lat, lon, ttl=ttl)
    from ..sources.fetch import fetch_json
    # The rain amount and the gusts beside the chance and the wind (15 December 2026): how hard, not only how likely.
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat:.4f}&longitude={lon:.4f}"
           "&hourly=temperature_2m,wind_speed_10m,wind_direction_10m,"
           "precipitation_probability,precipitation,wind_gusts_10m"
           "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch"
           f"&timezone=UTC&start_date={date}&end_date={date}")
    return fetch_json(url, f"cfb_wx_{lat:.2f}_{lon:.2f}_{date}.json",
                      ttl=ttl)


def nearest_hour(payload: dict, kickoff_iso: str) -> int | None:
    """The index of the hourly reading nearest kickoff, or None when none
    sits within two hours — pure. Shared with MLB's first-pitch forecast
    (engine/mlb/sources/mlbstats.park_weather), which reads its own
    columns at the same hour."""
    hourly = (payload or {}).get("hourly") or {}
    times = hourly.get("time") or []
    if not times or len(kickoff_iso) < 13:
        return None
    try:
        ko = _dt.datetime.fromisoformat(kickoff_iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    # TO UTC BEFORE THE ZONE IS DROPPED. The board's hours are UTC; an
    # Eastern kickoff ("…T13:00:00-04:00", fatigue.kickoff_instant — the
    # NFL's) had its offset stripped and was read as 13:00 UTC, so every
    # NFL forecast was the reading four hours BEFORE kickoff (five after
    # daylight saving ends): 9 a.m. for a 1 p.m. game, 4 p.m. for Sunday
    # night. Found 2026-09-25 checking Ethan's "weather on a day the game
    # isn't on" question. College's kickoffs are UTC already and read the
    # same either way.
    if ko.tzinfo is not None:
        ko = ko.astimezone(_dt.timezone.utc)
    ko = ko.replace(tzinfo=None)
    best, gap = None, None
    for i, t in enumerate(times):
        try:
            at = _dt.datetime.fromisoformat(t)
        except ValueError:
            continue
        d = abs((at - ko).total_seconds())
        if gap is None or d < gap:
            best, gap = i, d
    if best is None or gap is None or gap > 2 * 3600:
        return None                    # nothing within two hours is a miss
    return best


def pick_hour(payload: dict, kickoff_iso: str) -> dict | None:
    """The hourly reading nearest kickoff — pure.

    Kickoff is an ISO instant in any zone (ESPN's UTC, the NFL's Eastern);
    the payload is requested in UTC and the kickoff is turned to UTC
    before the two are compared (`nearest_hour`).
    """
    best = nearest_hour(payload, kickoff_iso)
    if best is None:
        return None
    hourly = (payload or {}).get("hourly") or {}
    def col(key):
        vals = hourly.get(key) or []
        return vals[best] if best < len(vals) else None
    t = col("temperature_2m")
    w = col("wind_speed_10m")
    if t is None or w is None:
        return None
    out = {
        "temp_f": round(float(t)),
        "wind_mph": round(float(w)),
        "wind_dir": compass(col("wind_direction_10m")),
        "precip_chance": round(float(col("precipitation_probability") or 0)
                               / 100.0, 2),
    }
    # HOW HARD (15 December 2026): the hardest hour of rain and the strongest gust over the game's first GAME_HOURS,
    # where the source gives them (Open-Meteo's own columns; the NWS's grid data, engine/sources/nws.grid_extras).
    for key, name, nd in (("precipitation", "precip_in", 2), ("wind_gusts_10m", "gust_mph", 0)):
        vals = [v for v in (hourly.get(key) or [])[best:best + GAME_HOURS] if v is not None]
        try:
            if vals:
                out[name] = round(max(float(v) for v in vals), nd) if nd else int(round(max(float(v) for v in vals)))
        except (TypeError, ValueError):
            pass
    # A reading from MET Norway (a venue abroad, engine/sources/metno) says
    # so, for its credit on the page; every other reading is as it was.
    if (payload or {}).get("source") == "met-norway":
        out["source"] = "met-norway"
    return out


def attach(games: list, vidx: dict, forecast=None) -> int:
    """Stamp `weather` and flip `weather_checked` on every game we can
    honestly answer for. Returns how many were stamped.

    `forecast(lat, lon, date, kickoff)` is injectable so the join tests
    offline; the default wires fetch_forecast + pick_hour.
    """
    from ..sources.cfbdata import name_key

    def _default(lat, lon, date, kickoff):
        return pick_hour(fetch_forecast(lat, lon, date, ttl=ttl_for(kickoff)), kickoff)

    fc = forecast or _default
    stamped = 0
    for g in games:
        if g.get("indoor"):
            # ESPN says the roof exists; that IS the weather report.
            g["weather"] = {"dome": True}
            g["weather_checked"] = True
            stamped += 1
            continue
        venue = vidx.get(name_key(g.get("venue") or ""))
        if not venue:
            continue                   # unknown venue: stays unpulled
        if venue.get("dome"):
            g["weather"] = {"dome": True}
            g["weather_checked"] = True
            stamped += 1
            continue
        kick = g.get("kickoff") or ""
        date = kick[:10]
        if not date:
            continue
        try:
            w = fc(venue["lat"], venue["lon"], date, kick)
        except Exception:                                 # noqa: BLE001
            w = None                   # a refused forecast is a miss
        if not w:
            continue
        g["weather"] = dict(w, dome=False)
        g["weather_checked"] = True
        stamped += 1
    return stamped
