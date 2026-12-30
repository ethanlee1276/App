"""Live NFL scores from ESPN's public scoreboard API.

    https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard

Keyless and free. The parser is pure and unit-tested; the fetch wrapper caches
briefly (live data moves fast) and degrades to :class:`DataUnavailable` when the
host is blocked. ``attach_live`` overlays the current state onto a slate's games
by matching team abbreviations.
"""

from __future__ import annotations

import json
import re

from .fetch import (fetch_text, fetch_espn_text, DataUnavailable, DEFAULT_AGENT, STALE_SERVED, _cache_path, copy_age,
                    row_by_row)
from ..models import LiveStatus

ESPN_NFL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"

#: Every league whose scoreboard has this shape. ONE PAYLOAD SHAPE, four
#: leagues — the situation block is football-only and simply absent for
#: basketball, which the parser below already fails open on.
#: ESPN's group id for Division I-A (FBS) — the same constant
#: `cfbdata` keys its own college pulls on.
FBS_GROUP = "80"

ESPN_SCOREBOARD = {
    "nfl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard",
    "cfb": ("https://site.api.espn.com/apis/site/v2/sports/football/"
            "college-football/scoreboard"),
    "nba": "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
    "wnba": "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard",
    # Hockey (2026-10-03): scores, state and the period clock only — no
    # play-by-play parser for it, which `attach_plays` says on the card.
    "nhl": "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard",
    # Men's college basketball (2026-11-13): Division I, asked for below.
    "cbb": ("https://site.api.espn.com/apis/site/v2/sports/basketball/"
            "mens-college-basketball/scoreboard"),
}

#: What the scoreboard needs ASKED FOR, per league. Appended by
#: `fetch_rows`; the table above stays bare endpoint URLs because
#: `espnplays.ESPN_SUMMARY` derives the summary endpoint from them by
#: swapping the last segment, and a query string on the end would make
#: that slice cut into the wrong characters.
#:
#: COLLEGE IS NOT OPTIONAL HERE, and this file shipped without it.
#: `cfbdata.fetch_scoreboard` has said why since the day it was written
#: — "ESPN defaults to a couple of dozen events and a September Saturday
#: has 60+, so the default would silently drop half the slate" — and it
#: passes `groups` and `limit` for exactly that reason. The LIVE path
#: called the same endpoint bare, so the fast board saw ESPN's default
#: handful and every other college game was missing from `live_cfb.json`
#: altogether: no score, no state, no plays, and no deep file to open.
#: Ethan, 2026-09-19: "none of the live play by play is working for CFB
#: games." The same rule honoured in one place and not the other, which
#: is the defect shape this repo keeps paying for.
#:
#: The other three leagues have a slate small enough that the default
#: covers it — 16 NFL games, a dozen hoops — so they ask for nothing and
#: the entry is absent rather than empty.
SCOREBOARD_QUERY = {"cfb": f"?groups={FBS_GROUP}&limit=900",
                    # College basketball: Division I (group 50) and a page
                    # that holds a Saturday's 150 games, the board's own ask
                    # (`espnhoops.SCOREBOARD_QUERY`).
                    "cbb": "?groups=50&limit=500"}

#: The letter a live period is written with (``P2``, ``H1``, ``Q3``).
PERIOD_LETTER = {"nhl": "P", "cbb": "H"}

#: The least a college conference's own live page is held (`fetch_rows`).
CFB_GROUP_TTL = 60

# ESPN abbreviations that differ from nflverse.
ESPN_ABBR = {"WSH": "WAS", "LAR": "LA"}

def _abbr(a: str) -> str:
    return ESPN_ABBR.get(a, a)


def _side_key(team: dict, league: str = "nfl") -> str:
    """One side's identifier IN THE LEAGUE BOARD'S OWN VOCABULARY.

    THE MERGE IS THE WHOLE REASON THIS IS FUSSY. `app.js`'s fetchAllLive
    joins a fast scoreboard row to its board row on `away@home`, keeps
    the fast fields (score, clock) and the board's (the odds grid, the
    live win-probability track). A key that does not match does not
    error — it falls through to the fast row alone, and the card silently
    loses its lines and its chart. Ethan, 2026-08-18, when wholesale
    replacement did exactly that: "the live probablility chart definitly
    doesnt show or work."

    So each league resolves the way its own board resolves, and NOT by
    my reading of ESPN's abbreviations:

      nfl   `oddsapi.TEAM_ABBR` keyed on the full name, which is the
            nflverse code the board carries. ESPN writes WSH and LAR
            where nflverse writes WAS and LA; `ESPN_ABBR` is the older
            fixup and stays as the fallback.
      nba   `oddsapi.NBA_TEAM_ABBR` -> the NBA CDN's `teamTricode`,
            which is what `nbadata.parse_schedule_day` stores. ESPN and
            the CDN disagree on at least GS/GSW, NO/NOP, NY/NYK, SA/SAS,
            UTAH/UTA and WSH/WAS — six of thirty, so guessing the codes
            would have broken a fifth of the league's merges.
      wnba  `oddsapi.WNBA_TEAM_ABBR`, same parser, same reason.
      cfb   `cfbdata._team_key`, called rather than copied. It is the
            function the college board itself keys on, including its
            `espn:{id}` fallback for a school with no abbreviation —
            which is most of an opening-weekend slate.

    Falls back to the feed's own abbreviation when a name is not in the
    table (an expansion team, a rename). The merge then misses and the
    card shows without its lines, which is the degradation this function
    exists to make rare rather than one it can promise never happens.
    """
    if league == "cfb":
        from .cfbdata import _team_key
        return _team_key(team)
    if league == "cbb":
        # The college basketball board's own key, called rather than
        # copied: ESPN's code for a Division I school, ``espn:{id}`` for a
        # small one (`espnhoops.team_key`).
        from .espnhoops import team_key
        return team_key(team, "cbb")
    name = (team.get("displayName") or "").strip()
    abbr = (team.get("abbreviation") or "").strip()
    try:
        from .oddsapi import TEAM_ABBR, NBA_TEAM_ABBR, WNBA_TEAM_ABBR, NHL_TEAM_ABBR
        table = {"nfl": TEAM_ABBR, "nba": NBA_TEAM_ABBR,
                 "wnba": WNBA_TEAM_ABBR, "nhl": NHL_TEAM_ABBR}.get(league) or {}
    except Exception:                                       # noqa: BLE001
        table = {}
    if league == "nhl" and not table.get(name):
        from ..divisions import canonical
        return canonical("nhl", abbr)          # ESPN's TB / NJ / LA onto the league's own
    return table.get(name) or (_abbr(abbr) if league == "nfl" else abbr)


def _state(espn_state: str) -> str:
    return {"pre": "scheduled", "in": "live", "post": "final"}.get(espn_state, "scheduled")


#: ESPN status names under which the game is "in" but the clock is NOT
#: running. Each maps to the word the card leads with; the feed's own
#: `detail` ("Delayed - Lightning") is appended when it says more.
#:
#: ESPN keeps `type.state: "in"` through every one of these, so a reader
#: that looks only at the state draws the last down and distance for the
#: whole delay as though the ball were about to be snapped — which is
#: exactly what the live tab did through an NFL weather delay on
#: 2026-09-21 (Ethan: "it just sat there thinking it was in the middle
#: of a play").
HOLD_STATUSES = {
    "STATUS_DELAYED": "Delayed",
    "STATUS_RAIN_DELAY": "Rain delay",
    "STATUS_SUSPENDED": "Suspended",
    "STATUS_HALFTIME": "Halftime",
    "STATUS_END_PERIOD": "End of period",
    "STATUS_END_OF_HALF": "End of half",
    "STATUS_END_OF_REGULATION": "End of regulation",
}


def hold_for(stype: dict) -> str:
    """Why the clock is stopped, or "" while play is live."""
    name = str((stype or {}).get("name") or "").upper()
    word = HOLD_STATUSES.get(name, "")
    if not word:
        # A delay the name did not spell out but the prose did — "Delayed"
        # in shortDetail with a plain STATUS_IN_PROGRESS has been seen.
        prose = str((stype or {}).get("shortDetail") or "").strip()
        if prose.lower().startswith(("delay", "suspend", "rain delay")):
            word = prose
        else:
            return ""
    detail = str((stype or {}).get("detail") or "").strip()
    # "End of period" reads better as ESPN's own "End of 3rd".
    if name in ("STATUS_END_PERIOD", "STATUS_END_OF_HALF") and detail:
        return detail
    if detail and detail.lower() != word.lower() and \
            not detail.lower().startswith(word.lower()):
        return f"{word} \u2014 {detail}"
    return detail if detail.lower().startswith(word.lower()) else word


# "at DEN 45", "DEN 45", "MID 50", "at BUF 3". The side is a 2-5 letter
# abbreviation and the yard is 1-50; anything else is not a spot.
#
# FIVE, NOT FOUR. The pro codes are all two or three letters and the
# original bound was written against them. College is where it bites:
# UMASS, UCONN, UMBC and their like are five, and at four the regex does
# not match AT ALL — not a wrong spot, no spot, so the field position
# silently never appears for those schools. Found 2026-09-07 while
# working out why a college card had no field strip.
_SPOT_RE = re.compile(r"\b([A-Z]{2,5})\s+(\d{1,2})\s*$")


def _count(v):
    """A small count the feed gives as a number or a numeric string (a
    side's timeouts left); None for anything else, a bool included."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v if 0 <= v <= 9 else None
    t = str(v if v is not None else "").strip()
    return int(t) if t.isdigit() and int(t) <= 9 else None


def spot_to_yard_line(text: str, home: str, away: str):
    """Absolute field position from a spot string, or None.

    0 is the HOME team's goal line and 100 is the away end zone; see the
    convention on :class:`LiveStatus`.

    WHY THE TEXT AND NOT A NUMBER. ESPN's situation block does carry a
    numeric `yardLine`, but its zero point is not documented and differs
    between the endpoints — read wrong it puts the ball on the opposite
    forty, which on a drawing is not a rounding error, it is the other
    team driving. The prose spot names the side explicitly, and the side
    is the only thing that was ever ambiguous. When the abbreviation is
    neither team's (ESPN writes "MID 50" at midfield, and college feeds
    use school codes we do not map) the yard still resolves if it is 50,
    and otherwise this returns None and nothing is drawn.
    """
    m = _SPOT_RE.search((text or "").strip())
    if not m:
        return None
    side, yard = _abbr(m.group(1)), int(m.group(2))
    if not 0 <= yard <= 50:
        return None
    if side == home:
        return float(yard)
    if side == away:
        return float(100 - yard)
    return 50.0 if yard == 50 else None


def endzone_to_yard_line(to_endzone, home: str, away: str, team: str):
    """The same absolute field position, from a play's `yardsToEndzone`.

    Same convention as :func:`spot_to_yard_line` — 0 is the HOME goal
    line, 100 the away end zone — from a different reading of the same
    fact, because the two feeds do not both carry the same one.

    WHY THIS FIELD IS SAFE WHEN `yardLine` IS NOT. The objection above
    is about an undocumented ZERO POINT, and `yardsToEndzone` does not
    have one to get wrong: it names its own reference in its own name.
    It is the distance from the ball to the end zone the offence is
    attacking, so the side that is driving is the whole conversion.
    Home attacks 100, away attacks 0; that is the convention restated,
    not a new assumption about it.

    SEEN LIVE BEFORE IT WAS READ. `espnprobe.py` printed it on a college
    game in progress on 2026-09-05 (event 401856658, state "in") inside
    every play's `start` block — see docs/DROPLET_CHECKS.md and the
    shape at the top of `espnplays`.

    A team that is neither side, a missing distance, or one outside the
    hundred yards of a football field returns None, and nothing draws.

    THE ARGUMENT ORDER MIRRORS `spot_to_yard_line` deliberately —
    reading, then home, then away — with the extra input appended.
    Writing this signature the other way round cost a wrong test on the
    day it was added: swapping `team` with `home` does not raise, it
    silently answers as though the other side had the ball, and every
    number it returns is a plausible field position.
    """
    try:
        yards = float(to_endzone)
    except (TypeError, ValueError):
        return None
    if not 0 <= yards <= 100:
        return None
    if team and team == home:
        return 100.0 - yards
    if team and team == away:
        return yards
    return None


def parse_espn_scoreboard(data: dict) -> dict[frozenset, LiveStatus]:
    """Map an ESPN scoreboard payload to {frozenset({home, away}): LiveStatus}.

    A thin view over `parse_espn_rows`, which is the parse. This key
    THROWS AWAY which side is home — deliberately, because `attach_live`
    matches a slate game on the pair and not on the order — and that loss
    is exactly why a second reader cannot use it: `live_build.py` needed
    home and away to draw a card, could not recover them from a
    frozenset, and had to re-read the raw MLB payload alongside the
    parser to get them back. Its docstring says what the first draft did
    instead: sorted the two alphabetically, which would have swapped the
    teams on roughly half the cards. One parse, one place identity is
    decided, and the lossy view derived from it rather than beside it.
    """
    return {frozenset((r["home"], r["away"])): r["live"]
            for r in parse_espn_rows(data)}


def espn_carriers(comp: dict) -> tuple[list, list]:
    """(national, local) carriers named on an ESPN competition.

    `broadcasts[].names` is the national list as ESPN prints it under
    the score; `geoBroadcasts` is every market with its `market.type`
    ("National", "Home", "Away") and the carrier's `media.shortName`.
    Television and streaming only — a radio call is not a place to
    watch — and each name once, in the feed's own order. Both lists
    come back empty, not None, when the block is absent; the caller
    decides what absence means.
    """
    nat: list = []
    loc: list = []
    def _add(into: list, name) -> None:
        n = str(name or "").strip()
        if n and n not in nat and n not in loc:
            into.append(n)
    def _geo(g: dict) -> None:
        kind = str(((g.get("type") or {}).get("shortName")) or "").lower()
        if kind and kind not in ("tv", "streaming", "web"):
            return
        name = (g.get("media") or {}).get("shortName")
        market = str(((g.get("market") or {}).get("type")) or "").lower()
        _add(nat if market == "national" else loc, name)
    for b in comp.get("broadcasts") or []:
        b = b if isinstance(b, dict) else {}
        # A game summary's header (engine/gamearchive, a past game's page) names each carrier as the
        # scoreboard's `geoBroadcasts` does, with its `media` and its `market` as a block, not `names`:
        # the NFL's finished games drew no network where the live loop's finals said "NBA TV" (22 November
        # 2026).
        if isinstance(b.get("media"), dict):
            _geo(b)
            continue
        if str(b.get("market") or "national").lower() == "national":
            for n in b.get("names") or []:
                _add(nat, n)
    for g in comp.get("geoBroadcasts") or []:
        _geo(g if isinstance(g, dict) else {})
    return nat, loc


@row_by_row("events")
def parse_espn_rows(data: dict, league: str = "nfl") -> list[dict]:
    """An ESPN scoreboard payload → one row per game, sides named.

    ``{event_id, home, away, home_name, away_name, home_id, away_id,
    live}`` where ``live`` is a :class:`LiveStatus`. ``event_id`` is
    ESPN's own, which is the handle every deeper endpoint takes
    (`summary?event=`), so a row from here is enough to go and ask for
    more about that game. ``home_id``/``away_id`` are ESPN's team ids —
    the same `team.id` the possession lookup below already keys on — kept
    because a basketball play names its team by that id and nothing else
    (`espnplays.hoops_plays`), and the summary's own team dicts have not
    been looked at.
    """
    out: list[dict] = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors", [])
        home = away = None
        home_name = away_name = ""
        home_id = away_id = ""
        # A SCHOOL BELOW DIVISION I is keyed "espn:<id>" (espnhoops.team_key),
        # which no card should print: its own abbreviation rides along for
        # the cards to name it by ("ERKA", 2026-11-14).
        abbrs: dict = {}
        hs = as_ = None
        by_id: dict[str, str] = {}
        for c in competitors:
            team = c.get("team", {}) or {}
            ab = _side_key(team, league)
            name = (team.get("displayName") or team.get("shortDisplayName")
                    or team.get("name") or "")
            tid = str(c.get("team", {}).get("id", ""))
            if tid:
                by_id[tid] = ab
            score = c.get("score")
            score = int(score) if str(score).lstrip("-").isdigit() else None
            if c.get("homeAway") == "home":
                home, hs, home_name, home_id = ab, score, name, tid
            else:
                away, as_, away_name, away_id = ab, score, name, tid
            if str(ab).startswith("espn:") and team.get("abbreviation"):
                abbrs["home_abbr" if c.get("homeAway") == "home" else "away_abbr"] = str(team["abbreviation"])
        if not home or not away:
            continue
        status = ev.get("status", {}) or comp.get("status", {})
        stype = status.get("type", {})
        state = _state(stype.get("state", "pre"))
        period = stype.get("shortDetail", "") if state != "live" else ""
        hold = hold_for(stype) if state == "live" else ""
        sit = comp.get("situation", {}) or {}
        # Where the ball is, and who has it. Both are drawn on the card art
        # and both fail open: a spot that will not parse leaves `yard_line`
        # None and the field is drawn exactly as it was before this
        # existed. `possessionText` is the spot on its own ("DEN 45");
        # `downDistanceText` carries it on the tail of the down ("2nd & 7
        # at DEN 45"), and the same regex reads either.
        yard = None
        if state == "live":
            yard = (spot_to_yard_line(sit.get("possessionText", ""), home, away)
                    if sit.get("possessionText") else None)  # noqa: E501
            if yard is None:
                yard = spot_to_yard_line(sit.get("downDistanceText", ""), home, away)
        live = LiveStatus(
            state=state, home_score=hs, away_score=as_,
            # Hockey's periods are P, college basketball's halves H (H3 is
            # its first overtime), everyone else's quarters Q.
            period=(f"{PERIOD_LETTER.get(league, 'Q')}{status.get('period')}"
                    if state == "live" and status.get("period") else period),
            # NO CLOCK AND NO DOWN THROUGH A HOLD. The feed freezes both
            # where the game stopped, and a frozen "2nd & 7 · 4:12" reads
            # as a live one. The hold word is what the card shows instead.
            clock=(status.get("displayClock", "")
                   if state == "live" and not hold else ""),
            detail=("" if hold else sit.get("downDistanceText", "")),
            hold=hold,
            start_time=ev.get("date", ""),
            yard_line=yard,
            possession=(by_id.get(str(sit.get("possession", "")), "")
                        if state == "live" else ""),
        )
        # EACH SIDE'S TIMEOUTS LEFT (Ethan, 2026-11-16, circling the score:
        # "Add so we can see how many timeouts each team has"). Football's
        # situation block names them `homeTimeouts` and `awayTimeouts`. Kept
        # only for a game in progress and only when both read as a count, so
        # a block without them draws no bars rather than empty ones.
        if state == "live":
            tos = {ha: _count(sit.get(f"{ha}Timeouts")) for ha in ("home", "away")}
            if all(v is not None for v in tos.values()):
                live.timeouts = tos
        # Where to watch it: only when the feed named a carrier, so a
        # scoreboard without the block leaves None, not [].
        nat, loc = espn_carriers(comp)
        if nat or loc:
            live.tv, live.tv_local = nat, loc
        out.append({"event_id": str(ev.get("id", "") or ""),
                    "home": home, "away": away,
                    "home_name": home_name, "away_name": away_name,
                    "home_id": home_id, "away_id": away_id,
                    "live": live, **abbrs})
    return out


def fetch_rows(league: str = "nfl", ttl: int = 30, copy_only: bool = False) -> list[dict]:
    """One league's live board. Raises `DataUnavailable` like its neighbours.

    ``ttl`` is short because this is read on the launcher's live clock;
    the caller decides how short. ESPN 403s an unfamiliar User-Agent, so
    the shared DEFAULT_AGENT is not optional here.

    ``copy_only``: parse the copies kept from the last answers and ask
    nothing — the live builder's read while ESPN is not answering, so a
    refusing host is asked once a minute rather than every few seconds.
    What was read is left in `LAST_READ`.
    """
    url = ESPN_SCOREBOARD.get(league)
    if not url:
        raise DataUnavailable(f"no ESPN scoreboard configured for {league!r}")
    base = url
    url += SCOREBOARD_QUERY.get(league, "")
    name = f"espn_{league}_scoreboard.json"
    LAST_READ.pop(league, None)

    def read(u: str, cache: str, keep: int) -> str:
        if not copy_only:
            return fetch_espn_text(u, cache, ttl=keep, user_agent=DEFAULT_AGENT, fetch=fetch_text)
        try:
            return _cache_path(cache).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise DataUnavailable(f"no kept copy of {cache}") from exc

    text = read(url, name, ttl)
    LAST_READ[league] = {"asked": not copy_only, "age_s": copy_age(name),
                         "failed": dict(STALE_SERVED.get(name) or {}) or None}
    payload = json.loads(text)
    if league == "cfb":
        # ESPN CUTS THE COLLEGE ANSWER at about two dozen games whatever
        # `limit` says (cfbdata.SCOREBOARD_CUT_AT; Saturday 7 November:
        # 25 of a full slate, Michigan and Michigan State not among them),
        # so a long one is filled in from each FBS conference's own board.
        # Those pages hold at least a minute: eleven asks every thirty
        # seconds is not a rate to put on the host every league reads.
        from .cfbdata import schools_only, whole_slate
        payload = schools_only(whole_slate(payload, lambda gid: json.loads(read(
            f"{base}?groups={gid}&limit=900", f"espn_cfb_scoreboard_g{gid}.json",
            max(int(ttl), CFB_GROUP_TTL)))))
    return parse_espn_rows(payload, league)


#: WHAT THE LAST `fetch_rows` OF EACH LEAGUE READ (2026-12-03): whether it asked ESPN or read the kept copy only,
#: how old the copy it parsed is, and, when an ask failed and the copy stood in for it, what went wrong
#: (fetch.STALE_SERVED). ESPN stopped answering the box at about 17:40Z on 2 December and nothing downstream could
#: tell: the copy parsed like an answer. The live builder reads this to know an old copy from a live one.
LAST_READ: dict = {}


def fetch_live() -> dict[frozenset, LiveStatus]:
    # ESPN 403s an unfamiliar User-Agent; see fetch.DEFAULT_AGENT.
    text = fetch_espn_text(ESPN_NFL, "espn_nfl_scoreboard.json", ttl=30,
                           user_agent=DEFAULT_AGENT, fetch=fetch_text)
    return parse_espn_scoreboard(json.loads(text))


def _near_in_time(a: str, b: str, days: int = 1) -> bool:
    """Are these two dates within ``days`` of each other?

    NOT equality, and the reason is a real fixture: DAL @ NYG kicks at
    20:20 Eastern on 2026-09-13, which is 00:20 UTC on the 14th. ESPN
    stamps its dates UTC and nflverse stores the local gameday, so every
    Sunday-night and Monday-night game disagrees by one. Requiring an exact
    match would silently switch the live board off for exactly the games
    people watch it during.

    Unparseable either side returns True — the caller falls back to the
    team match rather than dropping a live score over a bad string.
    """
    import datetime as _dt
    try:
        d1 = _dt.date.fromisoformat((a or "")[:10])
        d2 = _dt.date.fromisoformat((b or "")[:10])
    except ValueError:
        return True
    return abs((d1 - d2).days) <= days


#: A KICKOFF THE SCHEDULE HAS WRONG (step ACF, 22 November 2026). That Sunday the board had the Steelers at the
#: Eagles at 4:25 PM and the Jaguars at the Giants at 1 PM; ESPN's scoreboard had them the other way round, and the
#: Steelers' game was in its first quarter while the board held its picks to post at 3:10 and read the two clubs'
#: inactives as a list for a later game. The NFL moves games between windows (a flex, a cross-flex) and the season
#: schedule the build reads can lag the move; ESPN's scoreboard carries the game's own time on the day. So a game
#: the scoreboard lists at KICKOFF_MOVED_MIN or more from the schedule's time, on the same Eastern day, takes the
#: scoreboard's time before anything is timed off it: the inactives' window, the picks' post time, the board's own
#: clock. A time to be decided (midnight Eastern) and a move to another day are left alone, and said.
KICKOFF_MOVED_MIN = 10


def _schedule_start(day: str, kickoff: str):
    """The schedule's start as an aware UTC datetime: an ISO time, or a bare Eastern "13:00" beside its day."""
    import datetime as _dt
    import re as _re
    from zoneinfo import ZoneInfo
    k = str(kickoff or "").strip()
    try:
        if "T" in k:
            t = _dt.datetime.fromisoformat(k.replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=_dt.timezone.utc)
        m = _re.match(r"^(\d{1,2}):(\d{2})$", k)
        d = _dt.date.fromisoformat(str(day or "")[:10])
        if not m:
            return None
        return _dt.datetime(d.year, d.month, d.day, int(m.group(1)), int(m.group(2)),
                            tzinfo=ZoneInfo("America/New_York"))
    except (TypeError, ValueError):
        return None


def kickoff_from_scoreboard(g, live) -> str:
    """Move ``g``'s kickoff to the scoreboard's start when they are KICKOFF_MOVED_MIN or more apart on the same
    Eastern day (its old time kept as ``kickoff_moved``); returns "PIT@PHI 16:25 -> 13:00" when it moved, ""
    when not, and "PIT@PHI: ..." (left alone) for a move it will not make."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    try:
        t = _dt.datetime.fromisoformat(str(getattr(live, "start_time", "") or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    if t.tzinfo is None:
        return ""
    before = _schedule_start(getattr(g, "date", ""), getattr(g, "kickoff", ""))
    if before is None or abs((t - before).total_seconds()) < KICKOFF_MOVED_MIN * 60:
        return ""
    et, was = t.astimezone(ZoneInfo("America/New_York")), before.astimezone(ZoneInfo("America/New_York"))
    name = f"{getattr(g, 'away', '')}@{getattr(g, 'home', '')}"
    if (et.hour, et.minute) == (0, 0):
        return f"{name}: the scoreboard's time is to be decided, the schedule's {was:%H:%M} kept"
    if et.date() != was.date():
        return f"{name}: the scoreboard has it on {et.date().isoformat()}, the schedule's day kept"
    k = str(getattr(g, "kickoff", "") or "")
    g.kickoff_moved = k
    g.kickoff = t.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if "T" in k else f"{et:%H:%M}"
    return f"{name} {was:%H:%M} -> {et:%H:%M}"


def kickoffs_from_scoreboard(games) -> list:
    """`kickoff_from_scoreboard` for each game the scoreboard lists (matched as `attach_live` matches); the moves
    it made or declined, in words. Nothing when the scoreboard does not answer."""
    try:
        board = fetch_live()
    except DataUnavailable:
        return []
    said = []
    for g in games or []:
        live = board.get(frozenset((g.home, g.away)))
        if live and _near_in_time(getattr(live, "start_time", ""), getattr(g, "date", "")):
            moved = kickoff_from_scoreboard(g, live)
            if moved:
                said.append(moved)
    return said


def attach_live(slate) -> int:
    """Overlay live state onto a slate's games. Returns games matched.

    MATCHED ON TEAMS *AND* DATE, because teams alone is not a game.

    ESPN's scoreboard takes no season-type filter here — it returns whatever
    the NFL is playing today — so during August that is PRESEASON. The key
    is `frozenset({home, away})`, which ignores both the date and which side
    is home, so a preseason meeting between two teams that also face each
    other in Week 1 would paint its score straight onto the Week 1 card:
    a finished 17-13 sitting on a fixture a month away, on a board whose
    whole claim is that its numbers are real.

    It has never had a way to be caught, either. Nothing downstream settles
    from this overlay — the journal grades off `history.db` — so the failure
    is confined to the board, where it looks exactly like a working live
    score. Adding the preseason to the site is what made the collision
    reachable, so the guard goes in with it.

    A day of tolerance rather than equality; see `_near_in_time`.
    """
    try:
        board = fetch_live()
    except DataUnavailable:
        return 0
    n = 0
    for g in slate.games:
        live = board.get(frozenset((g.home, g.away)))
        if live and _near_in_time(getattr(live, "start_time", ""),
                                  getattr(g, "date", "")):
            g.live = live
            # …and its kickoff, where the schedule's is wrong (step ACF).
            kickoff_from_scoreboard(g, live)
            n += 1
    return n


def ingest_finals(conn, league: str = "nfl", ttl: int = 30) -> dict:
    """Fill in the final score on fixtures the schedule already knows.

    THE HALF-HOUR ETHAN WAITED. 2026-09-10, about thirty minutes after the
    Week 1 opener went final: "also none of the nfl bets settled from
    tonight yet. game ended about 30 mins ago". They could not have. A
    football game bet grades off `games.home_score`, and the only thing
    that has ever written one is the once-a-day nflverse schedule refresh
    in `maintenance.run_if_due` — so `docs/DROPLET_CHECKS.md` states the
    behaviour as designed: "Wednesday's final settles on Thursday's pass".
    Meanwhile the site had the score on screen the whole time, twelve
    seconds after it happened, off this very scoreboard.

    So this is the bridge, and every line of it is a guard:

    * IT ONLY EVER WRITES A FINAL. `attach_live`'s docstring ends with
      "nothing downstream settles from this overlay", which was true and
      is what made the overlay safe to be loose with. This one does
      settle, so an in-progress score must never reach the table — the
      settler cannot tell a partial score from a finished one, and
      `_game_bet_evidence` was written about exactly that failure on the
      NBA schedule parser: props graded off partial stats self-heal on
      the next pass, game bets never do.

    * IT ONLY EVER FILLS A BLANK. The UPDATE carries its own
      ``home_score IS NULL``, so a score already ingested from nflverse —
      the authority, corrected and official — can never be overwritten by
      a scoreboard reading.

    * IT NEVER CREATES A FIXTURE. Only an UPDATE, keyed on a row the
      schedule already wrote, so this cannot invent a game, cannot guess a
      season or a week, and cannot duplicate a row under a period it
      derived wrongly. A fixture nobody scheduled here simply waits for
      the daily pass, which is where it always waited.

    * AMBIGUITY IS REFUSED, NOT GUESSED. Two candidate rows for one pair
      means the pair does not identify a fixture, and grading against a
      coin-flip choice would put a wrong number in the record — worse than
      an open bet, because nothing downstream can tell it from a right one.

    Matched on the pair AND the date within a day (`_near_in_time`), for
    the reason that function exists: ESPN stamps UTC and nflverse stores
    the local gameday, so every Sunday-night kickoff disagrees by one.
    The date is also what keeps an August exhibition between two teams who
    also meet in Week 1 off the Week 1 row.

    Returns ``{"games": n, "waiting": n, "skipped": [...]}``. Raises
    `DataUnavailable` like its neighbours when the host is blocked.
    """
    result: dict = {"games": 0, "waiting": 0, "skipped": []}
    for r in fetch_rows(league, ttl=ttl):
        live = r["live"]
        if live.state != "final":
            if live.state == "live":
                result["waiting"] += 1
            continue
        if live.home_score is None or live.away_score is None:
            result["skipped"].append(
                f"{league} {r['away']}@{r['home']}: final with no score")
            continue
        rows = [g for g in conn.execute(
            "SELECT season, period, game_id, date FROM games "
            "WHERE sport=? AND home=? AND away=? AND home_score IS NULL",
            (league, r["home"], r["away"])).fetchall()
            if _near_in_time(g["date"] or "", live.start_time)]
        if len(rows) != 1:
            if len(rows) > 1:
                result["skipped"].append(
                    f"{league} {r['away']}@{r['home']}: {len(rows)} scheduled "
                    f"fixtures near {live.start_time[:10]} — refusing to guess")
            continue
        g = rows[0]
        conn.execute(
            "UPDATE games SET home_score=?, away_score=? WHERE sport=? AND "
            "season=? AND period=? AND game_id=? AND home_score IS NULL",
            (float(live.home_score), float(live.away_score), league,
             g["season"], g["period"], g["game_id"]))
        result["games"] += 1
    if result["games"]:
        conn.commit()
    return result
