"""Kickoff weather for the NFL slate.

WHAT WAS THERE BEFORE, and it was not a forecast. The board's weather
came from the nflverse schedule's `temp` and `wind` columns, which
nflverse fills from the game's OWN box score — so every outdoor game on
a forward board arrived blank and took the engine's mild-day prior of
60°F and 6 mph. On 2026-08-26 that prior was flagged as one
(`Weather.measured`) so it could stop posing as a reading, and the card
started saying "weather not pulled". This is the other half: actually
pulling it.

COLLEGE HAS DONE THIS SINCE 2026-08-24 and this is deliberately the same
machine. `engine/cfb/wx.fetch_forecast`, `pick_hour` and `compass` take
a latitude, a longitude, a date and a kickoff instant and return
temp/wind/direction at the nearest hour; none of that is college-shaped,
and re-implementing it here would be two copies of one join drifting
apart. What the NFL needed was the two things college gets from its own
feeds — WHERE the stadium is and WHEN the ball is kicked:

  * WHERE comes from `engine.stadiums.STADIUM_COORDS`, a table checked
    against two others already in this repo rather than taken on trust
    (see its own note, and tests/test_nflwx.py).
  * WHEN comes from `engine.fatigue.kickoff_instant`, which joins the
    board's bare Eastern "20:20" to the game's own date. That join was
    written for capture lag and this is its second reader — the reason
    the NFL could not ask for a forecast at the kickoff HOUR before it
    existed was that the NFL had no kickoff hour, only a clock.

A MISS IS A MISS, which is the rule the whole weather layer now runs on.
An unknown stadium, a refused forecast, a kickoff too far out for the
16-day board: the game keeps the prior and keeps `measured=False`, the
card keeps saying "weather not pulled", and nothing is invented. A dome
is answered without asking anybody — climate control is a fact about a
building.

Standard library; the fetcher is injectable so the join tests offline,
exactly as the college one does.
"""

from __future__ import annotations

from .fatigue import kickoff_instant
from .models import Weather
from .stadiums import STADIUM_COORDS

#: Roof values that mean the weather is indoors. `open` is a retractable
#: roof that is OPEN — outdoor weather — and reading it as a dome would
#: skip a forecast for a game being played in the rain.
INDOOR_ROOFS = ("dome", "closed")

#: A RETRACTABLE ROOF NOBODY HAS CALLED YET IS CLOSED (2026-11-12). nflverse
#: writes a game's roof only once it is played, so every coming game at the
#: five retractable roofs (Arizona, Atlanta, Dallas, Houston, Indianapolis)
#: arrives blank, and the board pulled a forecast and priced it as open air:
#: Sunday's 49ers at the Cowboys took a 15 mph wind and a 56% chance of rain
#: (passing yards −12%). The played games say otherwise — 2016-2025, 362 of
#: those clubs' 412 home games were played closed, and the 48 played open
#: were fair days (wind 5 mph on average, none in rain, 47°F the coldest).
#: A roof that opens only in fine weather leaves nothing to price either
#: way, so a blank roof at a retractable stadium reads as closed. A roof the
#: schedule does call ("open", "closed") is taken as written.
RETRACTABLE_CLOSED = {"games": 412, "closed": 362, "open": 48, "seasons": "2016-2025"}


def retractable_unset(g) -> bool:
    """True for a game at a retractable-roof stadium whose roof the schedule
    has not called (and not a neutral site, which keeps its own venue)."""
    if getattr(g, "neutral_site", False):
        return False
    if str(getattr(g, "roof", "") or "").strip():
        return False
    from .stadiums import STADIUMS
    s = STADIUMS.get(str(getattr(g, "home", "") or "").upper())
    return bool(s and s.roof == "retractable")

#: The precipitation chance at which the board's own layers already call
#: it rain (`engine/weather.py` reads `w.rain or w.precip_chance >= 0.6`),
#: and the temperature below which that precipitation is snow.
PRECIP_LIKELY = 0.6
FREEZING_F = 32.0


def _default_forecast(lat, lon, date, kickoff):
    from .cfb.wx import fetch_forecast, pick_hour, ttl_for
    return pick_hour(fetch_forecast(lat, lon, date, ttl=ttl_for(kickoff)), kickoff)


def utc_day(instant: str) -> str:
    """The UTC calendar day of an ISO instant ("2026-09-27T20:20:00-04:00"
    is 2026-09-28 in UTC); the string's own first ten characters when it
    carries no zone."""
    import datetime as _dt
    try:
        t = _dt.datetime.fromisoformat(str(instant).replace("Z", "+00:00"))
    except ValueError:
        return str(instant)[:10]
    if t.tzinfo is None:
        return str(instant)[:10]
    return t.astimezone(_dt.timezone.utc).date().isoformat()


def coords_for(team: str):
    """The stadium the HOME team plays in, or None.

    A neutral site never takes the home team's stadium — a London or
    Munich game given New Jersey's weather would be invented. It finds
    its own through `venue_coords`, or keeps the prior.
    """
    return STADIUM_COORDS.get(str(team or "").upper())


#: The international sites the schedule names at a neutral game, keyed by
#: a word of the schedule's own `stadium` text (nflverse, 2019-2026:
#: "Maracana Stadium", "Tottenham Stadium", "Allianz Arena", "FC Bayern
#: Munich Stadium", "Estadio Banorte" — the Azteca renamed …). 2026-09-23:
#: Ravens at Cowboys in Rio was the one outdoor game on the week-3 board
#: without a forecast, because the location column says only "Neutral".
NEUTRAL_VENUES = (
    ("maracana", (-22.912, -43.230)),
    ("tottenham", (51.604, -0.066)),
    ("wembley", (51.556, -0.280)),
    ("allianz", (48.219, 11.625)),
    ("bayern", (48.219, 11.625)),
    ("deutsche bank park", (50.069, 8.646)),
    ("frankfurt", (50.069, 8.646)),
    ("olympiastadion", (52.515, 13.239)),
    ("corinthians", (-23.545, -46.474)),
    ("neo quimica", (-23.545, -46.474)),
    ("azteca", (19.303, -99.150)),
    ("banorte", (19.303, -99.150)),
    ("bernabeu", (40.453, -3.688)),
    ("croke", (53.361, -6.251)),
    ("stade de france", (48.924, 2.360)),
    ("melbourne cricket", (-37.820, 144.983)),
)


#: WHAT THE BUILDING IS, by the same words: the open-air grounds. nflverse
#: fills a future game's roof from the home team's own stadium until the
#: game is played, so 2026's schedule read "dome" for the Melbourne
#: Cricket Ground (the Rams'), Stade de France (the Saints') and Munich's
#: Allianz Arena (the Lions') — an open-air game priced as if indoors,
#: with no forecast pulled (found 2026-10-19, reading the game report).
#: Frankfurt's and the Bernabéu's roofs can close, so the schedule's own
#: word stands there.
OPEN_AIR_ABROAD = ("maracana", "tottenham", "wembley", "allianz", "bayern", "olympiastadion",
                   "corinthians", "neo quimica", "azteca", "banorte", "croke", "stade de france",
                   "melbourne cricket")


def _venue_key(name: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()


def venue_coords(name: str):
    """A neutral site's coordinates from the schedule's stadium name, or None."""
    key = _venue_key(name)
    return next((c for word, c in NEUTRAL_VENUES if word in key), None)


def venue_roof(name: str) -> str | None:
    """"outdoors" for an open-air ground abroad the schedule names
    (OPEN_AIR_ABROAD), else None — a roof that can close, or a building
    we do not know, keeps the schedule's own word."""
    key = _venue_key(name)
    return "outdoors" if any(word in key for word in OPEN_AIR_ABROAD) else None


def abroad(day) -> bool:
    """Is a neutral-site game on this day (YYYY-MM-DD) played outside the country? In the season it always has been
    (Rio, London, Munich ...). In January and February it is the Super Bowl, or a playoff game moved for a fire or a
    storm, at one of the league's own stadiums: 19 of 19 since the 2009 season, none abroad. A day not known is read as the
    season's."""
    return str(day or "")[5:7] not in ("01", "02")


def host_of(name: str) -> str:
    """The club whose stadium the schedule names ("SoFi Stadium" -> LA), "" for a building that is not the league's."""
    from .stadiums import STADIUMS
    key = _venue_key(name)
    if not key:
        return ""
    return next((t for t, s in STADIUMS.items() if _venue_key(s.name) == key), "") or (
        "NO" if "superdome" in key else "")


def attach(games, forecast=None) -> int:
    """Stamp a real forecast on every game we can honestly answer for.

    Mutates each ``Game``'s ``weather`` and returns how many were
    stamped. Domes count: they are answered, just not by asking.
    """
    fc = forecast or _default_forecast
    stamped = 0
    for g in games or []:
        roof = str(getattr(g, "roof", "") or "").strip().lower()
        w = getattr(g, "weather", None)
        if retractable_unset(g):
            g.weather = Weather(dome=True, temp_f=70.0, wind_mph=0.0, measured=True,
                                retractable=True)
            stamped += 1
            continue
        if roof in INDOOR_ROOFS or (w is not None and w.dome):
            # Answered without asking anybody — climate control is a fact
            # about a building. The flag is SET here rather than assumed
            # from the source: a Game handed in from anywhere else would
            # otherwise be indoors and unmeasured at the same time, which
            # is two different sentences on the same card.
            g.weather = Weather(dome=True, temp_f=70.0, wind_mph=0.0,
                                measured=True)
            stamped += 1
            continue
        # THE SUPER BOWL IS AT A STADIUM WE KNOW (`host_of`): an open one gets its forecast like any other game.
        coords = ((venue_coords(getattr(g, "venue", "")) or (
                       None if abroad(getattr(g, "date", "")) else coords_for(host_of(getattr(g, "venue", "")))))
                  if getattr(g, "neutral_site", False) else coords_for(getattr(g, "home", "")))
        if not coords:
            continue
        when = getattr(g, "kickoff", "") or ""
        # A full ISO kickoff (a live feed stamped it) is already an
        # instant; the schedule's bare Eastern clock needs its own date.
        if len(str(when)) <= 5:
            when = kickoff_instant(getattr(g, "date", "") or "", when) or ""
        if not when:
            continue
        try:
            # The board is requested in UTC, so it is asked for the UTC
            # DAY of kickoff: a Sunday-night game kicks off on Monday UTC,
            # and Sunday's board has no hour within two of it.
            got = fc(coords[0], coords[1], utc_day(when), when)
        except Exception:                                 # noqa: BLE001
            got = None                     # a refused forecast is a miss
        if not got:
            continue
        temp = float(got.get("temp_f", 60.0))
        precip = float(got.get("precip_chance") or 0.0)
        # RAIN AND SNOW ARE DERIVED, and narrowly. `engine/weather.py`
        # and `engine/touchdowns.py` both read these booleans and both
        # already treat `precip_chance >= 0.6` as rain themselves, so the
        # threshold is theirs rather than a new one invented here; snow
        # is that same precipitation at or below freezing. Open-Meteo's
        # hourly board carries a precipitation TYPE we do not request —
        # if these two ever need to be better than an inference, that is
        # the field to ask for rather than a cleverer rule.
        likely = precip >= PRECIP_LIKELY
        g.weather = Weather(
            dome=False,
            temp_f=temp,
            wind_mph=float(got.get("wind_mph", 0.0)),
            wind_dir=str(got.get("wind_dir") or ""),
            precip_chance=precip,
            rain=likely and temp > FREEZING_F,
            snow=likely and temp <= FREEZING_F,
            measured=True,
            forecast=True,
            source=str(got.get("source") or ""),
            # how hard: the game's hardest hour of rain (inches) and its strongest gust (mph), where read
            precip_in=got.get("precip_in"),
            gust_mph=got.get("gust_mph"),
        )
        stamped += 1
    return stamped
