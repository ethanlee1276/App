"""Free live MLB data: the MLB Stats API and Open-Meteo weather.

Both APIs are free and keyless:

  * **MLB Stats API** (statsapi.mlb.com) — schedule, venues, probable
    pitchers, confirmed lineups, and per-player game logs.
  * **Open-Meteo** (api.open-meteo.com) — hourly forecast at each park's
    coordinates for temperature, wind speed/direction, humidity and
    precipitation probability.

Some managed/sandboxed environments block these hosts; calls then raise
:class:`DataUnavailable` with instructions, and cached JSON under
``data/cache/`` is used when present — the same pattern as the NFL feeds.
This module currently covers the schedule + weather layer (real games,
probable pitchers, park mapping, live conditions); lineups and per-player
game logs are the next adapter phase.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ...sources.fetch import CACHE_DIR, USER_AGENT, DataUnavailable, _status_of, not_the_feed
from ..models import MLBGame, MLBWeather, Pitcher

STATS_BASE = "https://statsapi.mlb.com/api/v1"
METEO_BASE = "https://api.open-meteo.com/v1/forecast"

#: MLB's own photo CDN, keyed by the person id we already carry on every
#: prop. This is why MLB faces did NOT need the ESPN athlete-id join that
#: looked unavoidable: the Stats API hands us `person.id` for every hitter
#: and pitcher we price, and MLB serves that id's headshot itself.
#:
#: BE CLEAR ABOUT WHAT THIS IS. Unlike the NBA and WNBA faces, which take a
#: href straight out of ESPN's box score, this path is CONSTRUCTED. The
#: Stats API does not publish a photo URL, so there is nothing to take. That
#: makes it the same kind of guess as `limit=400` and the User-Agent 403,
#: and it is written to cost nothing when wrong: `assets.py --probe` checks
#: it, and on the page a bad URL falls to the untransformed version and then
#: to the team-coloured chip — which is exactly what MLB props draw today.
#:
#: The `w_180,q_auto` segment is not decoration. `facePreview` resizes a
#: Cloudinary URL by replacing the FIRST path segment after /image/upload/,
#: so a URL with no transform segment there would have `v1` eaten instead
#: and 404 every face. It is also a working URL in its own right, which is
#: what the <img>'s first-error fallback swaps to.
HEADSHOT = ("https://img.mlbstatic.com/mlb-photos/image/upload/"
            "w_180,q_auto/v1/people/{pid}/headshot/67/current")


def headshot_url(person_id) -> str:
    """MLB's headshot for a Stats API person id, or "" if there isn't one."""
    try:
        pid = int(person_id)
    except (TypeError, ValueError):
        return ""
    return HEADSHOT.format(pid=pid) if pid > 0 else ""

#: His action photo, off the same CDN and the same id (2026-10-14, Ethan:
#: the hit page's head shows him at the plate, not his headshot): the
#: wide shot MLB's own player pages lead with. CONSTRUCTED the way the
#: headshot is, and written to cost nothing when wrong: no default image
#: is asked for, so a man with none answers 404 and the page falls back to
#: his headshot (js/chart-mlb.js). `w_480` is the drawing's width twice.
ACTION_PHOTO = ("https://img.mlbstatic.com/mlb-photos/image/upload/"
                "w_480,q_auto:best/v1/people/{pid}/action/hero/current")


def action_url(person_id) -> str:
    """MLB's action photo for a Stats API person id, or ""."""
    try:
        pid = int(person_id)
    except (TypeError, ValueError):
        return ""
    return ACTION_PHOTO.format(pid=pid) if pid > 0 else ""

# MLB Stats API team id -> our abbreviation.
TEAM_ID_ABBR = {
    108: "LAA", 109: "ARI", 110: "BAL", 111: "BOS", 112: "CHC", 113: "CIN",
    114: "CLE", 115: "COL", 116: "DET", 117: "HOU", 118: "KC", 119: "LAD",
    120: "WSH", 121: "NYM", 133: "OAK", 134: "PIT", 135: "SD", 136: "SEA",
    137: "SF", 138: "STL", 139: "TBR", 140: "TEX", 141: "TOR", 142: "MIN",
    143: "PHI", 144: "ATL", 145: "CWS", 146: "MIA", 147: "NYY", 158: "MIL",
}

# Venue name fragment -> our park key (extend alongside parks.PARKS).
VENUE_PARK = {
    "wrigley": "wrigley", "coors": "coors", "loandepot": "loandepot",
    "yankee": "yankee", "fenway": "fenway", "oracle": "oracle",
    "petco": "petco", "great american": "gabp", "tropicana": "tropicana",
    "chase": "chase",
    "rate field": "rate", "guaranteed rate": "rate",
    "progressive": "progressive", "comerica": "comerica",
    "kauffman": "kauffman", "target field": "target",
    "daikin": "daikin", "minute maid": "daikin",
    "angel stadium": "angel", "sutter": "sutter",
    "t-mobile": "tmobile", "globe life": "globelife",
    "rogers centre": "rogers", "truist": "truist",
    "citi field": "citi", "citizens bank": "cbp",
    "nationals park": "nationals", "american family": "amfam",
    "busch": "busch", "pnc": "pnc", "dodger": "dodger",
    "camden": "camden", "oriole park": "camden",
}

# Park coordinates for the weather lookup (starter set).
PARK_COORDS = {
    "wrigley": (41.948, -87.656), "coors": (39.756, -104.994),
    "loandepot": (25.778, -80.220), "yankee": (40.829, -73.926),
    "fenway": (42.346, -71.097), "oracle": (37.778, -122.389),
    "petco": (32.707, -117.157), "gabp": (39.097, -84.507),
    "tropicana": (27.768, -82.653), "chase": (33.445, -112.067),
    "rate": (41.830, -87.634), "progressive": (41.496, -81.685),
    "comerica": (42.339, -83.049), "kauffman": (39.051, -94.480),
    "target": (44.982, -93.278), "daikin": (29.757, -95.356),
    "angel": (33.800, -117.883), "sutter": (38.580, -121.513),
    "tmobile": (47.591, -122.332), "globelife": (32.747, -97.084),
    "rogers": (43.641, -79.389), "truist": (33.891, -84.468),
    "citi": (40.757, -73.846), "cbp": (39.906, -75.166),
    "nationals": (38.873, -77.007), "amfam": (43.028, -87.971),
    "busch": (38.623, -90.193), "pnc": (40.447, -80.006),
    "dodger": (34.074, -118.240), "camden": (39.284, -76.622),
}

# Park orientation = compass bearing (degrees from true north) from home plate
# toward center field. This is what turns an absolute wind bearing into a
# park-relative in/out/cross classification. Values are approximate published
# orientations — good enough for the 45°/135° buckets, refine per park as
# needed. Dome/retractable parks are included but only matter when the roof is
# open.
PARK_ORIENTATION = {
    "wrigley": 30,     # CF to the NNE
    "coors": 5,        # CF roughly north
    "loandepot": 40,   # retractable (usually closed)
    "yankee": 78,      # CF to the ENE
    "fenway": 45,      # CF to the NE
    "oracle": 88,      # CF roughly east, toward the bay
    "petco": 5,        # CF roughly north
    "gabp": 115,       # CF to the ESE, toward the river
    "tropicana": 45,   # dome
    "chase": 22,       # retractable
    "rate": 127,       # CF to the SE
    "progressive": 20,
    "comerica": 150,
    "kauffman": 45,
    "target": 90,
    "daikin": 345,     # retractable (usually closed in summer)
    "angel": 65,
    "sutter": 60,
    "tmobile": 45,     # retractable
    "globelife": 5,    # retractable (usually closed in summer)
    "rogers": 0,       # retractable
    "truist": 45,
    "citi": 30,
    "cbp": 10,
    "nationals": 30,
    "amfam": 120,      # retractable
    "busch": 60,
    "pnc": 115,
    "dodger": 25,
    "camden": 30,
}


def _ang_diff(a: float, b: float) -> float:
    """Smallest absolute angle between two compass bearings (0-180)."""
    d = abs((a - b) % 360.0)
    return min(d, 360.0 - d)


def relative_wind(from_deg: float, cf_bearing: float,
                  out_thresh: float = 45.0, in_thresh: float = 135.0) -> str:
    """Classify wind relative to a park.

    ``from_deg`` is the meteorological direction the wind blows *from* (as
    Open-Meteo reports it). Air therefore travels toward ``from_deg + 180``.
    When that travel bearing points toward center field the wind is blowing
    *out*; when it points back toward home plate it's blowing *in*.
    """
    blow_to = (from_deg + 180.0) % 360.0
    delta = _ang_diff(blow_to, cf_bearing)
    if delta <= out_thresh:
        return "out"
    if delta >= in_thresh:
        return "in"
    return "cross"


def _read_cached_json(path):
    """Parse a cache file, or None if it is missing/empty/corrupt.

    A truncated or empty cache file (interrupted write, a 200 with an empty
    body, a full disk) used to raise a raw JSONDecodeError straight out of
    this module — past every caller that only guards DataUnavailable, which
    is how one bad file killed the whole nightly auto-settle with
    "Expecting value: line 1 column 1". An unreadable cache is a MISS, not
    a fatal error."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _write_cache(path: Path, body: str) -> None:
    """Write beside, then replace — so a reader never sees half a file.

    The house pattern (`server.py:_save_profile`, `memecoins.py`), with one
    difference that matters here. Those two hold a lock and can share one
    fixed `.tmp`; this one cannot. `statslogs.build_live_slate` now puts
    several requests in flight at once, and `launch.py` runs `mlb_build.py`
    and `live_build.py` as subprocesses beside an in-process ingest thread,
    all writing this one directory. So there are N writers racing the SAME
    `cache_name`, and a fixed temp name would only move the race down a
    level and tear the temp file instead. The name carries the writer's
    identity — process and thread — and `os.replace` within a directory is
    atomic, so every reader gets the whole old file or the whole new one.

    WHAT A TORN FILE ACTUALLY COSTS, since it is worth being accurate about:
    `_read_cached_json` already turns an unparseable cache into a MISS, so
    the damage is a re-fetch rather than a wrong number. That still makes it
    worth fixing — a re-fetch is request amplification aimed straight at the
    rate limit the pool size below exists to respect.
    """
    tmp = path.with_name(f"{path.name}.{os.getpid()}."
                         f"{threading.get_ident():x}.tmp")
    try:
        tmp.write_text(body)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)          # no-op after a good replace


#: How many requests this process keeps in flight during the warm passes.
#:
#: THE CAP IS THE RATE LIMIT. statsapi.mlb.com is free and keyless and
#: publishes no quota, which is not the same as not having one — three
#: hundred simultaneous requests off one droplet is how a season ends with
#: the server's IP blocked. Eight is picked to fit the budget with room to
#: spare rather than to go as fast as the wire allows: a cold build asks for
#: ~750 responses at a measured ~0.6s each, which is ~57s at eight in
#: flight, against the 180s ceiling `launch.py:_run_build` kills a build at.
#:
#: `QB_MLB_WORKERS` moves it, clamped to 1..16. Setting it to 1 restores the
#: strictly sequential behaviour this replaced, which is the first thing to
#: try if MLB ever does start refusing us.
FETCH_WORKERS = 8

#: Statuses that mean "stop asking US", as opposed to "not that resource".
#: `solrpc.py` learned this one the expensive way: a burst that gets 429ed
#: writes no cache, so the next tick fires the identical burst, forever.
#:
#: 403 is in the set and 404 is not, and the difference is the whole point.
#: A 404 is about ONE player — standing the wave down on it would drop
#: everyone else on the slate. A 403 is about the CLIENT: this repo's own
#: documented 403 (`sources/fetch.py`, the ESPN User-Agent) was a rule about
#: who was asking, not about what was asked for, and so is a sandbox proxy
#: refusing statsapi outright. Neither gets better on the next request.
BACKOFF_STATUS = {403, 429, 503}


def _workers() -> int:
    try:
        n = int(os.environ.get("QB_MLB_WORKERS") or FETCH_WORKERS)
    except ValueError:
        n = FETCH_WORKERS
    return max(1, min(16, n))


def fetch_many(fetch, args, workers: int | None = None) -> list:
    """``[fetch(*a) for a in args]`` — same list, a few at a time.

    Used to WARM the cache ahead of code that then runs unchanged. Every
    entry in ``args`` is an argument tuple and must be hashable; repeats are
    collapsed, which is not just a saving but a correctness point: the whole
    reason a cold build makes 300 game-log requests instead of 870 is that
    `_get_json` dedupes on the cache file, and three threads missing the
    same file at the same instant would undo that.

    A call that fails yields ``None`` in its slot and nothing else. That is
    deliberate and it is what makes this safe to add: the sequential code
    behind a warm pass still makes the same call, still handles
    `DataUnavailable` its own way, and a warm pass that fails outright
    leaves the build exactly as correct — and as slow — as it was before.

    The one failure it does not shrug off is the host refusing us. On the
    first such status the remaining requests in the wave are dropped: they
    cannot succeed, and every one of them digs the hole deeper.

    TWO LIMITS WORTH KNOWING, neither of which can make a board wrong:

    * The dedup is on the ARGUMENT TUPLE, not on the cache file. Every
      caller here is one-request-per-argument except `projected_lineup`,
      whose second request is keyed on a gamePk the FIRST one returned — so
      two teams whose last game was against each other miss that one
      boxscore together. Measured on a slate with no cards posted: 14
      duplicated requests out of 649, and none sequentially. That is the
      price of pooling a two-deep chain whole, it buys about 30 requests'
      worth of parallelism on the same path, and atomic writes make the
      collision safe rather than corrupting. Keyed on the file instead, it
      would need a lock in `_get_json` — on every fetch in the module, to
      save 2%.
    * The cap is per WAVE and per PROCESS. `launch.py` can have
      `mlb_build.py`, `live_build.py` and an in-process ingest all warming
      at once, so the real ceiling against statsapi is a small multiple of
      this. Eight is chosen low enough for that to still be polite.
    """
    order: dict = {}
    unique: list = []
    for a in args:
        if a not in order:
            order[a] = len(unique)
            unique.append(a)
    if not unique:
        return []

    out: list = [None] * len(unique)
    stop = threading.Event()

    def one(job) -> None:
        i, a = job
        if stop.is_set():
            return
        try:
            out[i] = fetch(*a)
        except DataUnavailable as exc:
            if getattr(exc, "status", None) in BACKOFF_STATUS:
                stop.set()                   # fuel off
        except Exception:                    # noqa: BLE001 — warming only
            pass

    n = _workers() if workers is None else max(1, min(16, int(workers)))
    jobs = list(enumerate(unique))
    if n > 1 and len(jobs) > 1:
        try:
            with ThreadPoolExecutor(max_workers=min(n, len(jobs))) as pool:
                list(pool.map(one, jobs))
        except Exception:                # noqa: BLE001
            # `one` swallows what the FETCH raises; this catches what the
            # POOL raises — "can't start new thread" on a loaded box, most
            # of all. A warm-up is not allowed to be the thing that fails a
            # build, so falling back to the caller's own pace is the whole
            # remedy: the sequential pass behind this one is unchanged and
            # would have made these calls anyway.
            for job in jobs:
                one(job)
    else:
        for job in jobs:
            one(job)
    return [out[order[a]] for a in args]


def _get_json(url: str, cache_name: str, ttl: int = 900, timeout: int = 30) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / cache_name
    if path.exists() and 0 <= time.time() - path.stat().st_mtime < ttl:         # 0 <= : see fetch.fetch_text
        fresh = _read_cached_json(path)
        if fresh is not None:
            return fresh                     # …otherwise fall through and refetch
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
        data = json.loads(body)              # parse BEFORE caching
        # null, {}, a list, or the server's own error with a 200: never over the last good copy (30 December 2026)
        if path.exists() and not_the_feed(data, _read_cached_json(path), espn=False):
            raise ValueError("the answer is not the table that was asked for")
        _write_cache(path, body)             # never cache an unparseable body
        return data
    except Exception as exc:
        stale = _read_cached_json(path) if path.exists() else None
        if stale is not None:
            return stale
        raise DataUnavailable(
            f"Could not fetch {url}: {exc}. This host may be blocked by the "
            f"environment's egress policy — run where statsapi.mlb.com / "
            f"api.open-meteo.com are reachable, or place a cached response at "
            f"{path}.",
            # Carry the HTTP status the way the nflverse loaders already do.
            # `fetch_many` below reads it to tell "the host is asking us to
            # slow down" apart from "that game has no boxscore" — opposite
            # situations that were previously the same opaque exception.
            status=_status_of(exc),
        ) from exc


def park_weather(park_key: str, first_pitch: str | None = None) -> MLBWeather:
    """The forecast at a park for the hour of FIRST PITCH, via Open-Meteo.

    WHAT THIS WAS: Open-Meteo's ``current=`` reading — the conditions at
    the park at the moment the board was built, cached per park and not
    per game. A 7:05 game priced at ten in the morning was priced on the
    morning's temperature and wind, and a slate built the night before
    on the night before's. Ethan, 2026-09-25: "if it's raining today and
    a game is on Sunday, the model isn't displaying picks like it will be
    raining on that day." It was, here.

    Now the hourly board for the UTC day of first pitch (the schedule's
    own ``gameDate``, an ISO instant) and the hour nearest it, cached per
    park per day. No first pitch, or no hour within two of it, is the
    neutral default — the same answer a refused forecast gets — never a
    reading taken at another time.

    Wind direction relative to the park (in/out/cross) needs each park's
    orientation; unmapped parks read 'cross' (neutral)."""
    coords = PARK_COORDS.get(park_key)
    if not coords or not first_pitch:
        return MLBWeather()
    from ...cfb.wx import nearest_hour
    from ...nflwx import utc_day
    day = utc_day(first_pitch)
    lat, lon = coords
    from ...sources import nws
    if nws.source() == "nws":
        # The National Weather Service (2026-11-06, `engine.sources.nws`):
        # the same hourly table, every US park; Toronto's is a miss.
        data = nws.forecast(float(lat), float(lon), ttl=1800)
    else:
        url = (f"{METEO_BASE}?latitude={lat}&longitude={lon}"
               f"&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,"
               f"wind_direction_10m,precipitation_probability"
               f"&temperature_unit=fahrenheit&wind_speed_unit=mph"
               f"&timezone=UTC&start_date={day}&end_date={day}")
        data = _get_json(url, f"meteo_{park_key}_{day}.json", ttl=1800)
    i = nearest_hour(data, str(first_pitch))
    if i is None:
        return MLBWeather()
    hourly = data.get("hourly") or {}

    def col(key):
        vals = hourly.get(key) or []
        return vals[i] if i < len(vals) else None
    temp, wind = col("temperature_2m"), col("wind_speed_10m")
    if temp is None or wind is None:
        return MLBWeather()
    cf_bearing = PARK_ORIENTATION.get(park_key)
    bearing = col("wind_direction_10m")
    if cf_bearing is not None and bearing is not None:
        wind_dir = relative_wind(float(bearing), cf_bearing)
    else:
        wind_dir = "cross"
    hum, precip = col("relative_humidity_2m"), col("precipitation_probability")
    return MLBWeather(
        roof_closed=False,
        temp_f=float(temp),
        wind_mph=float(wind),
        wind_dir_rel=wind_dir,
        humidity=float(hum if hum is not None else 50.0) / 100.0,
        precip_chance=float(precip or 0.0) / 100.0,
        measured=True,
        source="met-norway" if (data or {}).get("source") == "met-norway" else "",
    )


def parse_results(schedule_json: dict) -> list[dict]:
    """Final scores from a schedule payload — pure, so it unit-tests offline.

    Only completed games are returned; anything still scheduled/in-progress (or
    missing a score) is skipped, so the history DB never learns from a partial
    game. Each row is ``{date, home, away, home_score, away_score, venue}``.
    """
    out: list[dict] = []
    for day in schedule_json.get("dates", []):
        for g in day.get("games", []):
            status = g.get("status", {}) or {}
            if status.get("abstractGameState") != "Final":
                continue
            # Suspended/cancelled games can be "Final" with no real result.
            if (status.get("codedGameState") or "") in {"C", "D", "T"}:
                continue
            teams = g.get("teams", {}) or {}
            home_t, away_t = teams.get("home", {}) or {}, teams.get("away", {}) or {}
            home = TEAM_ID_ABBR.get((home_t.get("team") or {}).get("id"),
                                    (home_t.get("team") or {}).get("abbreviation", ""))
            away = TEAM_ID_ABBR.get((away_t.get("team") or {}).get("id"),
                                    (away_t.get("team") or {}).get("abbreviation", ""))
            hs, as_ = home_t.get("score"), away_t.get("score")
            if not home or not away or hs is None or as_ is None:
                continue
            out.append({
                "date": (g.get("officialDate") or g.get("gameDate", ""))[:10],
                "home": home, "away": away,
                "home_score": float(hs), "away_score": float(as_),
                "venue": (g.get("venue", {}) or {}).get("name", ""),
                # Doubleheader leg — without it both legs share one game_id
                # in the history DB and the second's score ERASES the first.
                "game_number": int(g.get("gameNumber") or 1),
            })
    return out


# Games that will never produce a score: cancelled, postponed, or suspended
# with no result. The schedule keeps listing them, but waiting on them is
# waiting forever.
DEAD_GAME_STATES = {"C", "D", "T"}


def _game_is_resolved(g: dict) -> bool:
    """Has this game reached a state it will never leave?

    Final counts, and so does postponed/cancelled — a postponed game is not
    pending, it is not happening on this date at all. Anything else
    (scheduled, warmup, in progress) can still change.
    """
    status = g.get("status", {}) or {}
    return (status.get("abstractGameState") == "Final"
            or (status.get("codedGameState") or "") in DEAD_GAME_STATES)


def schedule_is_settled(schedule_json: dict) -> bool:
    """True when every game in the payload has reached a final state."""
    return all(_game_is_resolved(g)
               for day in schedule_json.get("dates", [])
               for g in day.get("games", []))


def parse_abandoned(schedule_json: dict) -> list[dict]:
    """Games the schedule says were postponed, cancelled or suspended.

    These are the ones that never get a score. Left sitting in the history
    DB as a scoreless row they look identical to a game still in progress,
    which is what the settle guard checks — so every bet on either team
    that day stays open forever, waiting on a game that will never be
    played. Callers use this to tell the two apart."""
    out: list[dict] = []
    for day in schedule_json.get("dates", []):
        for g in day.get("games", []):
            status = g.get("status", {}) or {}
            if (status.get("codedGameState") or "") not in DEAD_GAME_STATES:
                continue
            teams = g.get("teams", {}) or {}
            home_t, away_t = teams.get("home", {}) or {}, teams.get("away", {}) or {}
            home = TEAM_ID_ABBR.get((home_t.get("team") or {}).get("id"),
                                    (home_t.get("team") or {}).get("abbreviation", ""))
            away = TEAM_ID_ABBR.get((away_t.get("team") or {}).get("id"),
                                    (away_t.get("team") or {}).get("abbreviation", ""))
            if not home or not away:
                continue
            out.append({
                "date": (g.get("officialDate") or g.get("gameDate", ""))[:10],
                "home": home, "away": away,
                "game_number": int(g.get("gameNumber") or 1),
                "state": status.get("detailedState") or "Postponed",
            })
    return out


def fetch_schedule(start: str, end: str) -> dict:
    """Raw schedule payload for a date range (inclusive), one request.

    Cached for a day, because a date whose games have all finished is
    immutable — but NEVER cached when something was still in progress at
    capture time. That snapshot is provisional: replaying it for the next
    24 hours is how a settle pass run at 4 AM kept reporting the same
    "8/10 games final" it saw at 11 PM, and graded nothing.
    """
    url = (f"{STATS_BASE}/schedule?sportId=1"
           f"&startDate={start}&endDate={end}")
    cache = f"mlb_results_{start}_{end}.json"
    data = _get_json(url, cache, ttl=86400)
    if not schedule_is_settled(data):
        # Whatever we just used — cache hit or fresh fetch — is provisional.
        # Drop it and go back to the wire once, so a caller asking after the
        # last out gets the last out.
        path = CACHE_DIR / cache
        try:
            path.unlink()
        except OSError:
            pass
        data = _get_json(url, cache, ttl=0)
        # Still unsettled means the games really are in progress. Don't let
        # that snapshot linger either.
        if not schedule_is_settled(data):
            try:
                path.unlink()
            except OSError:
                pass
    return data


#: The stats API's names for a season's four dates, and ours.
_SEASON_DATES = (("regular_start", "regularSeasonStartDate"), ("regular_end", "regularSeasonEndDate"),
                 ("post_start", "postSeasonStartDate"), ("post_end", "postSeasonEndDate"))


def parse_season_dates(payload: dict) -> dict:
    """``{"regular_start", "regular_end", "post_start", "post_end"}`` (ISO
    dates, or None) from a ``/seasons`` payload."""
    s = ((payload or {}).get("seasons") or [{}])[0] or {}
    return {ours: (str(s.get(theirs))[:10] if s.get(theirs) else None) for ours, theirs in _SEASON_DATES}


def season_dates(season: int, ttl: int = 86400) -> dict:
    """When this season's regular season and postseason begin and end,
    from the league's own calendar (``/api/v1/seasons``). Cached a day.
    Raises DataUnavailable when the host cannot be reached and nothing
    is cached — the caller keeps its fallback."""
    url = f"{STATS_BASE}/seasons?sportId=1&season={int(season)}"
    return parse_season_dates(_get_json(url, f"mlb_season_{int(season)}.json", ttl=ttl))


#: The league's letters for the season's own games: the regular season and the four postseason rounds. Spring training
#: (S), exhibitions (E) and the All-Star Game (A) are nobody's slate.
SEASON_TYPES = ("R", "F", "D", "L", "W")


def season_games(sched: dict) -> dict:
    """The schedule with the season's own games alone (a row without a letter counts as one). MLB's builds wake on 3 March
    2027 (engine/oddsplan.resting), three weeks before Opening Day, and would have put every spring training game on the
    board with a report: nobody plays a full one, and nothing here is priced off one (engine/seasonstage)."""
    return {**(sched or {}), "dates": [
        {**day, "games": [g for g in day.get("games") or [] if str(g.get("gameType") or "R") in SEASON_TYPES]}
        for day in (sched or {}).get("dates") or []]}


def next_game_day(date: str, days: int = 5) -> str | None:
    """The first day after ``date`` (within ``days``) on which the league
    lists a game that is not postponed or cancelled — or None. One cached
    request for the whole window. Raises DataUnavailable when the host
    cannot be reached and nothing is cached."""
    import datetime as _d
    d0 = _d.date.fromisoformat(date[:10])
    start, end = (d0 + _d.timedelta(days=1)).isoformat(), (d0 + _d.timedelta(days=max(1, days))).isoformat()
    url = f"{STATS_BASE}/schedule?sportId=1&startDate={start}&endDate={end}"
    data = season_games(_get_json(url, f"mlb_schedule_{start}_{end}.json", ttl=900))
    for day in sorted(data.get("dates") or [], key=lambda x: str(x.get("date") or "")):
        for g in day.get("games") or []:
            if ((g.get("status") or {}).get("codedGameState") or "") not in DEAD_GAME_STATES:
                return str(day.get("date") or "")[:10] or None
    return None


def build_games(date: str, with_weather: bool = True) -> list[MLBGame]:
    """Real games for a date (YYYY-MM-DD) with probable pitchers and, where
    the park is mapped, live weather."""
    url = (f"{STATS_BASE}/schedule?sportId=1&date={date}"
           f"&hydrate=probablePitcher,venue")
    data = season_games(_get_json(url, f"mlb_schedule_{date}.json", ttl=900))

    games: list[MLBGame] = []
    for day in data.get("dates", []):
        for g in day.get("games", []):
            teams = g.get("teams", {})
            home = teams.get("home", {}).get("team", {})
            away = teams.get("away", {}).get("team", {})
            home_ab = TEAM_ID_ABBR.get(home.get("id"), home.get("abbreviation", ""))
            away_ab = TEAM_ID_ABBR.get(away.get("id"), away.get("abbreviation", ""))
            venue = (g.get("venue", {}).get("name") or "").lower()
            park = next((k for frag, k in VENUE_PARK.items() if frag in venue),
                        "generic")

            pitchers = {}
            for side, ab in (("home", home_ab), ("away", away_ab)):
                pp = teams.get(side, {}).get("probablePitcher")
                if pp:
                    pitchers[ab] = Pitcher(name=pp.get("fullName", "TBD"),
                                           throws=pp.get("pitchHand", {}).get("code", "R"))

            weather = MLBWeather()
            if with_weather and park in PARK_COORDS:
                try:
                    weather = park_weather(park, g.get("gameDate"))
                except DataUnavailable:
                    pass

            games.append(MLBGame(home=home_ab, away=away_ab, park=park,
                                 weather=weather, pitchers=pitchers,
                                 lineups_confirmed=False))
    return games


# --- transactions (the IL wire) ---------------------------------------------
def parse_transactions(data: dict) -> list[dict]:
    """Normalize the Stats API transactions payload. Pure, fixture-tested."""
    out = []
    for t in (data or {}).get("transactions", []) or []:
        person = ((t.get("person") or {}).get("fullName")) or ""
        if not person:
            continue
        team_id = ((t.get("toTeam") or {}).get("id")) \
            or ((t.get("fromTeam") or {}).get("id")) or 0
        out.append({
            "date": t.get("date") or t.get("effectiveDate") or "",
            "player": person,
            "team": TEAM_ID_ABBR.get(team_id, ""),
            "type": t.get("typeDesc") or t.get("typeCode") or "",
            "desc": t.get("description") or "",
        })
    return out


def _roster_entry(e: dict) -> dict:
    """One roster row, in the shape the page and the ledger expect."""
    person = e.get("person") or {}
    return {
        "name": person.get("fullName", ""),
        "position": ((e.get("position") or {}).get("abbreviation") or "").upper(),
        "number": e.get("jerseyNumber") or None,
        "status": ((e.get("status") or {}).get("description") or ""),
        "person_id": person.get("id") or 0,
        # The hydrated person carries his birth date (the birthday line on
        # a game's page, engine/rosters); the per-team fallback may not.
        "born": str(person.get("birthDate") or "")[:10],
        # …and his size and hometown, which his player page's header and Bio menu say as every league's do
        # (22 November 2026: Aaron Judge's page had no height, weight or age where Josh Allen's had all three).
        "height": str(person.get("height") or "").strip() or None,
        "weight": person.get("weight") or None,
        "birthplace": ", ".join(str(x) for x in (person.get("birthCity"),
                                                 person.get("birthStateProvince") or person.get("birthCountry"))
                                if x) or None,
    }


def _rosters_per_team(teams: list[dict], ttl: int) -> dict:
    """The documented per-team roster endpoint, one call per club.

    THE FALLBACK EXISTS BECAUSE THE CHEAP PATH WENT QUIET. Ethan's
    diagnostic on 2026-08-13 returned 30 teams and `has roster? False`:
    `hydrate=roster(person)` is being ignored, so every club came back
    without the key the parser reads, `fetch_active_rosters` returned {}
    WITHOUT RAISING, and the rosters page fell back to appearances — where
    pitchers never bat and therefore do not exist. Half a roster, no
    error, for days.

    Thirty requests instead of one is the price, and it is the right
    trade: this is a keyless endpoint on a six-hour cache behind a daily
    build. A parameter that can be silently stopped honouring should not
    be the only way to answer "who is on this team".
    """
    out: dict[str, list] = {}
    for t in teams:
        tid = t.get("id")
        ab = TEAM_ID_ABBR.get(tid, (t.get("abbreviation") or "").upper())
        if not tid or not ab:
            continue
        try:
            # `hydrate=person`: the fallback's rows carry the birth date, size and hometown the hydrated
            # path's do (a player page's header read none of them when this path answered).
            blob = _get_json(
                f"{STATS_BASE}/teams/{tid}/roster?rosterType=active&hydrate=person",
                f"mlb_roster_{tid}_person.json", ttl=ttl)
        except Exception:                                     # noqa: BLE001
            continue          # one club short beats no page at all
        players = [_roster_entry(e) for e in (blob.get("roster") or [])]
        players = [p for p in players if p["name"]]
        if players:
            out[ab] = players
    return out


def fetch_active_rosters(ttl: int = 21600) -> dict:
    """{team_abbr: [{name, position, number, status, person_id}]} — every
    club's ACTIVE roster.

    TTL six hours: a trade-deadline move shows up the same afternoon,
    which is the whole reason this exists — the rosters page used to be
    built from our own game logs, where a player joins his new club only
    after he has PLAYED for it and we have ingested that game, and where a
    reliever never appears at all because relievers get no props and
    therefore no log rows. "Who is on the team" is a question the league
    answers directly; deriving it from appearances was answering a
    different question and calling it the same one.

    TWO PATHS, IN PRICE ORDER. The hydrate parameter folds all thirty
    rosters into a single response and is tried first. When it comes back
    unhydrated — which is what happened on 2026-08-13, 30 teams and not
    one `roster` key — the per-team endpoint takes over. See
    `_rosters_per_team` for why the extra requests are worth it.
    """
    data = _get_json(
        f"{STATS_BASE}/teams?sportId=1&hydrate=roster(person)",
        "mlb_active_rosters.json", ttl=ttl)
    teams = data.get("teams", []) or []
    out = _parse_hydrated(teams)
    if out:
        return out
    if teams:
        # LOUD, not silent. The previous version of this failure printed
        # nothing anywhere and cost a week of pitcher-less rosters.
        print("  ⚠️  MLB: hydrate=roster(person) returned no rosters for any "
              f"of {len(teams)} teams — falling back to the per-team "
              "endpoint (30 requests).")
        return _rosters_per_team(teams, ttl)
    return out


def cached_active_rosters() -> dict:
    """`fetch_active_rosters`' answer off the files it last cached, whatever
    their age — and never a request.

    FOR A PAGE'S REQUEST PATH. Ethan, 2026-10-14, on the pick page's hit
    tracker: "the hit tracker won't load or takes forever too load". Every
    chart's face was looked up through `fetch_active_rosters`, which asks
    statsapi whenever its six-hour cache has aged out — one request, or
    thirty-one while the hydrate is being ignored (`_rosters_per_team`),
    each allowed thirty seconds, inside the reader's request and once for
    every chart the page asked for at the same moment. Where statsapi is
    out of reach that was 357 of a hit tracker's 413 ms, on every request.

    The board build refreshes these files every sweep
    (`rosters.identity_map`), so a page reading them is at most a sweep
    behind — and a photo is built from a person id that does not change.
    """
    data = _read_cached_json(CACHE_DIR / "mlb_active_rosters.json")
    out = _parse_hydrated((data.get("teams") or []) if isinstance(data, dict) else [])
    if out:
        return out
    for tid, ab in TEAM_ID_ABBR.items():
        blob = _read_cached_json(CACHE_DIR / f"mlb_roster_{tid}.json")
        entries = (blob.get("roster") or []) if isinstance(blob, dict) else []
        players = [p for p in (_roster_entry(e) for e in entries) if p["name"]]
        if players:
            out[ab] = players
    return out


def _parse_hydrated(teams: list[dict]) -> dict:
    """Rosters out of the hydrated /teams response, or {} if unhydrated."""
    out: dict[str, list] = {}
    for t in teams:
        ab = TEAM_ID_ABBR.get(t.get("id"),
                              (t.get("abbreviation") or "").upper())
        if not ab:
            continue
        players = []
        # The hydrated roster arrives as {"roster": [...]} on some API
        # versions and as a bare list on others. Assuming the dict shape
        # made the list shape raise AttributeError — which the builder's
        # fallback swallowed, so every pitcher silently vanished from the
        # page while the dict-shaped test fixture stayed green.
        r = t.get("roster") or {}
        entries = (r.get("roster") or []) if isinstance(r, dict) else r
        for e in entries or []:
            players.append(_roster_entry(e))
        players = [p for p in players if p["name"]]
        if players:
            out[ab] = players
    return out


def fetch_transactions(start: str, end: str, ttl: int = 21600) -> list[dict]:
    """Roster transactions over a date range — one free request covers all
    30 teams' IL placements/activations, trades, recalls and options."""
    url = f"{STATS_BASE}/transactions?startDate={start}&endDate={end}"
    return parse_transactions(
        _get_json(url, f"mlb_tx_{start}_{end}.json", ttl=ttl))


# --- official batting splits (vs LHP / vs RHP) ------------------------------
def parse_batting_splits(payload: dict) -> dict[int, dict]:
    """``{person_id: {"vl": {"pa", "slg", "hr"}, "vr": {...}}}`` — pure."""
    out: dict[int, dict] = {}
    for p in (payload or {}).get("people", []) or []:
        pid = p.get("id")
        if not pid:
            continue
        for st in p.get("stats", []) or []:
            for sp in st.get("splits", []) or []:
                code = ((sp.get("split") or {}).get("code") or "").lower()
                if code not in ("vl", "vr"):
                    continue
                s = sp.get("stat", {}) or {}

                def _num(key):
                    try:
                        return float(s.get(key) or 0)
                    except (TypeError, ValueError):
                        return 0.0
                out.setdefault(int(pid), {})[code] = {
                    "pa": int(_num("plateAppearances")),
                    "slg": _num("slg"),
                    "hr": int(_num("homeRuns")),
                }
    return out


def fetch_batting_splits(person_ids, season: int, ttl: int = 86400,
                         chunk: int = 40) -> dict[int, dict]:
    """Official season splits for many hitters in a few batched requests —
    the ``people`` endpoint hydrates stats for up to dozens of ids per
    call, so a full slate costs a handful of cached-daily fetches."""
    ids = sorted({int(i) for i in person_ids if i})
    out: dict[int, dict] = {}
    for i in range(0, len(ids), chunk):
        part = ids[i:i + chunk]
        idstr = ",".join(str(x) for x in part)
        url = (f"{STATS_BASE}/people?personIds={idstr}"
               f"&hydrate=stats(group=[hitting],type=[statSplits],"
               f"sitCodes=[vl,vr],season={season})")
        cache = f"mlb_splits_{season}_{part[0]}_{part[-1]}_{len(part)}.json"
        try:
            out.update(parse_batting_splits(_get_json(url, cache, ttl=ttl)))
        except DataUnavailable:
            continue          # a missing chunk degrades, never blocks
    return out
