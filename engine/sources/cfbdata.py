"""College football from ESPN's public scoreboard API.

    https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard

Keyless, free, and — unusually for this project — it carries almost the
whole model in one payload. :mod:`engine.cfb.model` decides everything from
*how hard the market is looking at this game*, and the four inputs that
question needs are all here: each team's conference, its curated ranking,
the kickoff time, and the day of the week.

Three things in here are load-bearing and easy to get wrong:

**The weekday must be Eastern, not UTC.** A Saturday 8pm ET kickoff is
Sunday 00:00 UTC, and a Wednesday MACtion game is Thursday in UTC. Read
naively, every marquee night game would be stamped a weeknight and handed
the low-attention haircut — the model would claim a soft number on the
most-watched window of the week. So the conversion runs US DST rules and
is tested against exactly those two cases.

**An unknown conference is not a soft conference.** ESPN identifies a
team's league by a numeric ``conferenceId``. The built-in table below is
overridden by the live groups feed when it is reachable, and when a name
can't be resolved the game goes out with an empty conference — which
``attention_tier`` deliberately reads as *standard*, never as "nobody is
watching this."

**134 teams don't belong in a checked-in file.** Colours, nicknames and
abbreviations come off the teams feed at build time and ride in the
payload, so the board renders real identities without a hand-maintained
list going stale every time a school rebrands or the FBS expands.

Pure parsers, unit-tested without network; the fetch wrappers cache and
degrade to :class:`DataUnavailable` like every other source here.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import unicodedata

from .fetch import DEFAULT_AGENT, ODD_ROW, fetch_json, DataUnavailable, reads, row_by_row
from .names import tidy_team_name

BASE = "https://site.api.espn.com/apis/site/v2/sports/football/college-football"
SCOREBOARD = BASE + "/scoreboard"
TEAMS = BASE + "/teams"
GROUPS = BASE + "/groups"

FBS_GROUP = "80"          # ESPN's group id for Division I-A (FBS)
UNRANKED = 99             # what curatedRank.current says when nobody ranks you

# ESPN conference group ids. This is a FALLBACK: fetch_conferences() replaces
# it from the live feed whenever that is reachable, because conferences in
# this sport move around constantly. Anything not resolved here comes out
# empty, and empty means "unknown", not "soft" — see attention_tier().
CONFERENCE_IDS = {
    "1": "ACC", "4": "Big 12", "5": "Big Ten", "8": "SEC", "9": "Pac-12",
    "12": "Conference USA", "15": "MAC", "17": "Mountain West",
    "18": "FBS Independents", "37": "Sun Belt",
    # 20 WAS "American" AND IT IS THE BIG SKY (30 December 2026), off the season's own scoreboard: the playoff race
    # listed thirteen schools under the American with no conference game played, Idaho St and Montana St first on 0-0,
    # and they are the Big Sky's thirteen. An FCS league by name: neither a power conference nor one of the race's
    # ten, so the rules on which games are bet read it as they did.
    "20": "Big Sky",
    # 151 WAS "FCS" AND IT IS THE AMERICAN. Derived, not recalled, by
    # `assets.py --conf-table`: two independent Saturdays — 2025-11-01 and
    # 2025-11-29 — both resolve 151 to the American Athletic Conference,
    # unanimously, off a join that matched 50 of 50 teams on each slate.
    # Every other id checked on those runs came back matching, so the method
    # is not simply disagreeing with everything.
    #
    # Which id the other FCS leagues carry is still unknown, and deliberately
    # not guessed. Unknown is handled correctly already: an unresolved conference
    # comes out empty, and `attention_tier` reads empty as STANDARD, never as
    # "nobody is watching" — see the header note above.
    "151": "American",
}

# The power conferences, spelled the way engine.cfb.model expects them.
CONFERENCE_ALIASES = {
    "atlantic coast conference": "ACC",
    "southeastern conference": "SEC",
    "big ten conference": "Big Ten",
    "big 12 conference": "Big 12",
    "pac-12 conference": "Pac-12",
    "american athletic conference": "American",
    "mid-american conference": "MAC",
    "mountain west conference": "Mountain West",
    "sun belt conference": "Sun Belt",
    "conference usa": "Conference USA",
    # CFBD's spellings, measured 2026-08-08 against a real slate. It drops
    # the trailing "Conference", so the aliases above miss it and the same
    # league arrives under two names depending on which feed answered. That
    # showed up as `15 MAC -> RENAMED -> Mid-American`, which is not
    # realignment, it is two spellings of the same thing.
    "mid-american": "MAC",
    "american athletic": "American",
    "mountain west": "Mountain West",
    "sun belt": "Sun Belt",
    "big ten": "Big Ten",
    "big 12": "Big 12",
    "cusa": "Conference USA",
}


# --- time: the Eastern weekday is what "weeknight game" means ---------------
def _dst_bounds(year: int) -> tuple[_dt.date, _dt.date]:
    """US daylight time: second Sunday in March → first Sunday in November."""
    march = _dt.date(year, 3, 1)
    first_sun = march + _dt.timedelta(days=(6 - march.weekday()) % 7)
    nov = _dt.date(year, 11, 1)
    return first_sun + _dt.timedelta(days=7), nov + _dt.timedelta(days=(6 - nov.weekday()) % 7)


def to_eastern(iso_utc: str) -> _dt.datetime | None:
    """A UTC ISO stamp as naive US Eastern wall-clock time."""
    s = (iso_utc or "").strip().replace("Z", "+00:00")
    if not s:
        return None
    try:
        t = _dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if t.tzinfo is not None:
        t = t.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    start, end = _dst_bounds(t.year)
    offset = -4 if start <= t.date() < end else -5
    return t + _dt.timedelta(hours=offset)


def weekday_et(iso_utc: str) -> str:
    """'Saturday', 'Wednesday', … in the time zone the sport is played in."""
    t = to_eastern(iso_utc)
    return t.strftime("%A") if t else ""


# --- names ------------------------------------------------------------------
_PUNCT = re.compile(r"[^a-z0-9 ]+")


def name_key(name: str) -> str:
    """Loose key for joining team names across feeds.

    The ampersand COLLAPSES rather than expanding to "and": 'Texas A&M' and
    'Texas A M' have to produce the same key, and no feed in this pipeline
    actually spells it out — expanding would have made the two spellings
    disagree and silently dropped a paid-for line.
    """
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    # An apostrophe COLLAPSES too, and for the opposite reason from the
    # ampersand: ESPN spells "Hawai'i Rainbow Warriors" and the odds feed
    # spells "Hawaii Rainbow Warriors", and turning the mark into a space
    # ("hawai i") made the two disagree — so every Hawai'i price failed to
    # join and the school was a counted miss on every board it was quoted
    # on (CFB readiness audit, 2026-09-02). "Ragin' Cajuns" and "Ragin
    # Cajuns" are the same words either way.
    s = s.replace("'", "").replace("\u2019", "")
    s = s.lower().replace("&", " ").replace("-", " ").replace(".", " ")
    s = _PUNCT.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


#: Book spellings ESPN does not carry, keyed and valued as `name_key`
#: output. Read off the droplet's own match on 2026-09-05: 76 events, 13
#: matched the slate, and these four were the unresolved schools —
#: every one a book writing the long form of a name ESPN shortens.
BOOK_SCHOOL_ALIASES = {
    "appalachian state": "app state",
    "southern mississippi": "southern miss",
    "citadel": "the citadel",
    "ut rio grande valley": "utrgv",
    # COLLEGE BASKETBALL'S FOUR (9 December 2026, the board's own odds_drops): the book's names for four schools
    # ESPN calls otherwise, and every one of their games dropped from the night's lines and its props pull. UMKC is
    # ESPN's Kansas City, Fort Wayne its Purdue Fort Wayne, Tenn-Martin its UT Martin, Cal Baptist its California
    # Baptist.
    "umkc": "kansas city",
    "fort wayne": "purdue fort wayne",
    "tenn martin": "ut martin",
    "cal baptist": "california baptist",
}


def resolve_team(name: str, lookup: dict[str, str]) -> str:
    """Best abbreviation for a team name from another feed, or ''.

    Books quote "Miami (OH) RedHawks"; ESPN's short name is "Miami (OH)".
    Trying the full string first and then peeling nicknames off the end
    joins those without a hand-written alias table — and returning '' when
    nothing matches is what keeps an unmatched school visible as a counted
    miss instead of a game that quietly never got priced.
    """
    key = name_key(name)
    if not key:
        return ""
    words = key.split()
    for cut in range(0, min(2, len(words) - 1) + 1):
        hit = lookup.get(" ".join(words[:len(words) - cut]))
        if hit:
            return hit
    # THE BOOK'S LONG FORM OF A NAME ESPN SHORTENS. Tried last, so an
    # alias can never shadow a school the lookup already knows.
    # NEVER INTO THE SCHOOL'S OWN WORDS (9 December 2026): a swapped name is peeled back to ESPN's spelling of the
    # school and no further, or "kansas city kangaroos" would end at "kansas", Kansas, on a night it plays.
    for book, espn in BOOK_SCHOOL_ALIASES.items():
        if key == book or key.startswith(book + " "):
            swapped = espn + key[len(book):]
            w = swapped.split()
            for cut in range(0, min(2, len(w) - len(espn.split())) + 1):
                hit = lookup.get(" ".join(w[:len(w) - cut]))
                if hit:
                    return hit
    return ""


def conference_name(raw: str) -> str:
    """Normalise a conference to the spelling the model's power set uses."""
    r = (raw or "").strip()
    return CONFERENCE_ALIASES.get(r.lower(), r)


# --- parsers (pure) ---------------------------------------------------------
#: What one page of the groups feed holds. Measured: every division came
#: back with exactly 25 teams, four divisions, 100 total — a page size, not
#: a roster. A map this size describes nothing and must not be used to
#: filter anything, because the schools it omits are omitted by pagination
#: rather than by fact.
GROUP_PAGE = 25


def parse_group_divisions(payload: dict) -> dict[str, str]:
    """``{espn team id: NCAA division}`` from ESPN's groups feed.

    DIVISION, NOT CONFERENCE, and the distinction cost a shipped mistake.
    Measured 2026-08-08 from Ethan's machine, the tree is::

        {status, groups: [ {name, abbreviation, children: [
            {name, abbreviation, teams: [ {id, name, ... } ]} ]} ]}

    and the four ``children`` are **FBS, FCS, NCAA Division II, NCAA
    Division III**. There are no conference nodes in it at any depth. An
    earlier version of this function assumed the level below the top held
    conferences and wired its answer into ``parse_scoreboard``, which would
    have labelled Alabama's conference "FBS" — dropping every power-five
    school out of ``attention_tier``'s power set and pricing the SEC as
    though nobody was watching. That wiring is gone.

    Two further facts about the group nodes, both load-bearing:

    * **they carry no id.** Only teams do. So ``{group_id: name}`` — what
      this module has asked this endpoint for since it was written — was
      never buildable from it, which is why ``fetch_conferences`` reports
      nothing while the feed is perfectly healthy.
    * **the team lists are paginated at 25.** So this map is not a complete
      enumeration of anything and cannot be used as a membership test.

    It is kept because division membership is the honest thing this feed
    does carry, and because a complete version of it would be the D-I filter
    ``assets.py --audit cfb`` still needs. Callers must check the size
    against ``GROUP_PAGE`` before trusting it as a list.
    """
    out: dict[str, str] = {}

    def walk(node, label: str = "", depth: int = 0):
        if depth > 6 or not isinstance(node, dict):
            return
        name = conference_name((node.get("shortName") or node.get("name")
                                or node.get("abbreviation") or "").strip())
        if depth == 0:
            here = name if node.get("teams") else ""
        else:
            here = label or name
        for t in (node.get("teams") or []):
            if not isinstance(t, dict):
                continue
            tid = str(t.get("id") or "").strip()
            if tid and here:
                out[tid] = here
        for key in ("children", "groups", "conferences"):
            for kid in (node.get(key) or []):
                walk(kid, here, depth + 1)

    body = payload
    try:                            # the sports[0].leagues[0] envelope
        league = payload["sports"][0]["leagues"][0]
        if isinstance(league, dict):
            body = {**league, **{k: v for k, v in payload.items()
                                 if k != "sports"}}
    except (KeyError, IndexError, TypeError):
        pass
    for key in ("groups", "children", "conferences"):
        for row in (body.get(key) or []):
            walk(row)
    return out


def parse_conferences(payload: dict) -> dict[str, str]:
    """``{group_id: conference name}`` from ESPN's groups feed.

    Several shapes are in the wild for this endpoint, so the whole tree is
    walked rather than betting the conference layer on one of them.

    THE NESTING IS THE POINT. Asking for ``groups=80`` can answer with the
    FBS group itself and the conferences hanging off its ``children``. Read
    one level deep, that payload yields exactly one entry — ``{"80": "FBS"}``
    — and every real conference is missed while the fetch reports success.
    That failure looks identical from the outside to the feed being down,
    which is why this walks down instead of guessing which level to read.
    """
    out: dict[str, str] = {}

    # THE ENVELOPE. This API wraps its collections in
    # sports[0].leagues[0].<thing> — `parse_teams` has unwrapped exactly that
    # since it was written, and this function never did. Measured on Ethan's
    # machine 2026-08-08: all three URL shapes REACHED the host and returned
    # valid JSON, and all three parsed to nothing. A feed that answers and
    # yields zero conferences is not a feed that is down; it is a reader
    # looking at the wrong level.
    try:
        league = payload["sports"][0]["leagues"][0]
        if isinstance(league, dict):
            payload = {**league, **{k: v for k, v in payload.items()
                                    if k != "sports"}}
    except (KeyError, IndexError, TypeError):
        pass                       # already unwrapped, or a different shape

    def walk(node, depth=0):
        if depth > 4 or not isinstance(node, dict):
            return                              # cycles are not a thing here,
        gid = str(node.get("groupId") or node.get("id") or "").strip()
        name = (node.get("shortName") or node.get("name")
                or node.get("abbreviation") or "").strip()
        if gid and name:
            out[gid] = conference_name(name)
        for key in ("children", "groups", "conferences"):
            for kid in (node.get(key) or []):
                walk(kid, depth + 1)

    for key in ("groups", "children", "conferences"):
        for row in (payload.get(key) or []):
            walk(row)
    return out


def conference_ids(live: dict[str, str] | None = None) -> dict[str, str]:
    """Every conference group id we can name, live feed layered on top.

    The built-in table is the floor and the live feed is the improvement,
    never the other way round — ``fetch_conferences`` answers ``{}`` when
    the groups endpoint is unreachable, and a caller that used that answer
    alone would decide this sport has no conferences at all.

    It exists as a function because it had two callers with two behaviours:
    ``parse_scoreboard`` merged correctly and `assets.py --audit` did not,
    so the audit read every school as unaffiliated and fell back to checking
    ESPN's whole 756-row college database.
    """
    return {**CONFERENCE_IDS, **(live or {})}


@row_by_row()
def parse_teams(payload: dict) -> dict[str, dict]:
    """``{abbr: {name, nick, primary, alt, id}}`` from ESPN's teams feed.

    This is the identity the board draws with. It ships in the slate JSON
    rather than a checked-in file — 134 teams is exactly the kind of list
    that rots quietly.

    ONE ABBREVIATION, TWO SCHOOLS (2026-11-16). The feed carries every
    division (761 schools), and "OSU" is both Ohio State (ESPN id 194) and
    Ohio State Newark (3161). Keyed by abbreviation, the later row won: the
    board's map drew Ohio State as "Ohio State Newark Titans" in black, the
    college build's id map lost 194 so Ohio State's history stayed keyed
    "espn:194" (the copies of step TM, Jeremiah Smith's "espn:194" games),
    and the roster page fetched Newark's roster for "OSU" and had no
    Buckeyes. The school the feed describes in full keeps the abbreviation
    (`_identity_rank`); the other is keyed by its id, "espn:3161", the form
    a school below Division I already takes here (ingest.ESPN_KEY_PREFIX).
    """
    out: dict[str, dict] = {}
    rank: dict[str, tuple] = {}
    try:
        rows = payload["sports"][0]["leagues"][0]["teams"]
    except (KeyError, IndexError, TypeError):
        rows = payload.get("teams") or []
    for row in rows:
        t = row.get("team", row) or {}
        abbr = (t.get("abbreviation") or "").strip()
        if not abbr:
            continue
        mine = _identity_rank(t)
        if abbr in out:
            held = out[abbr]
            if mine < rank[abbr]:
                if held.get("id"):
                    out[f"espn:{held['id']}"] = held
                out.pop(abbr)
            else:
                if str(t.get("id") or ""):
                    abbr = f"espn:{t.get('id')}"
                else:
                    continue
        rank[abbr] = mine
        color = (t.get("color") or "").strip().lstrip("#")
        alt = (t.get("alternateColor") or "").strip().lstrip("#")
        # No conference marker is read here. One was added on the guess that
        # this payload carries `conferenceId`, so that `--audit cfb` could
        # tell a Big Ten school from a JUCO; measured, it does not, and the
        # groups feed enumerates conference membership by team id anyway.
        # See `parse_group_teams`. A field nothing reads, on a guess the
        # measurement contradicted, in a map that ships 756 rows to the
        # browser, is not worth keeping for the day it might be true.
        row = {
            "id": str(t.get("id") or ""),
            "name": tidy_team_name(t.get("displayName"), t.get("location")) or t.get("location") or abbr,
            "nick": t.get("shortDisplayName") or t.get("location") or abbr,
            "primary": f"#{color}" if color else "",
            "alt": f"#{alt}" if alt else "",
        }
        # THE SCHOOL'S OWN NAME, WHERE NEITHER OF THE OTHERS SAYS IT (step ADV, 2026-11-24). CFBD names a school
        # the way ESPN's `location` does ("Eastern Michigan"); the map kept ESPN's full name ("Eastern Michigan
        # Eagles") and its short one ("E Michigan"), neither of which that is, so 30 of the 138 schools CFBD rated
        # this season joined to nothing: tonight's two MAC games went unscanned, and the talent, blue-chip and
        # returning-production priors skipped those schools. Kept only where it is a new spelling, so the map
        # shipped to the page grows by the few schools ESPN shortens.
        loc = " ".join(str(t.get("location") or "").split())
        if loc and name_key(loc) not in {name_key(row["name"]), name_key(row["nick"]), name_key(abbr)}:
            row["school"] = loc
        out[abbr] = row
    return out


def _identity_rank(t: dict) -> tuple:
    """Which of two schools sharing an abbreviation keeps it, lowest first.

    The feed has no division on a team (`parse_teams`), but it describes a
    Division I program in full and a placeholder school barely: logos, an
    alternate colour, a colour that is not black, then the lower id (ESPN
    numbered the established programs first: Ohio State 194, Newark 3161)."""
    color = (t.get("color") or "").strip().lstrip("#").lower()
    ident = str(t.get("id") or "")
    return (0 if t.get("logos") else 1,
            0 if (t.get("alternateColor") or "").strip() else 1,
            0 if color and color != "000000" else 1,
            int(ident) if ident.isdigit() else 10 ** 9)


def team_lookup(teams: dict[str, dict]) -> dict[str, str]:
    """``{loose name key: abbr}`` for joining odds-feed team names.

    Every spelling a book might use — full name, school, nickname — points
    at the same abbreviation.
    """
    out: dict[str, str] = {}
    for abbr, t in teams.items():
        for variant in (t.get("name"), t.get("nick"), abbr):
            k = name_key(variant or "")
            if k:
                out.setdefault(k, abbr)
    # THE SCHOOL'S OWN NAME (`parse_teams` "school", step ADV), CFBD's spelling: after every other spelling, so it
    # never takes a name another school already answers to, and only where one school has it — two schools sharing
    # a place name join to neither, the safe way to be wrong.
    schools: dict[str, set] = {}
    for abbr, t in teams.items():
        k = name_key(t.get("school") or "") if isinstance(t, dict) else ""
        if k:
            schools.setdefault(k, set()).add(abbr)
    for k, abbrs in schools.items():
        if len(abbrs) == 1 and k not in out:
            out[k] = next(iter(abbrs))
    return out


def _rank(competitor: dict) -> int | None:
    cur = (competitor.get("curatedRank") or {}).get("current")
    try:
        cur = int(cur)
    except (TypeError, ValueError):
        return None
    return cur if 1 <= cur < UNRANKED else None


def _score(raw) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _split_pair(raw) -> tuple[float, float] | None:
    """ESPN's "22/35" → (22.0, 35.0), or None when it is not that shape."""
    try:
        a, b = str(raw or "").split("/", 1)
        return float(a), float(b)
    except (TypeError, ValueError):
        return None


def _team_key(team: dict) -> str:
    """A stable identifier for one side, or "" if there is genuinely none.

    THE ABBREVIATION IS NOT ALWAYS THERE, AND THAT USED TO DELETE THE
    GAME. `parse_scoreboard` discarded any event whose two competitors
    did not both carry `abbreviation`, and ESPN's FBS scoreboard
    (groups=80) routinely returns an FBS host against a non-FBS visitor
    whose team object has a displayName and an id but no abbreviation.

    Opening weekend is when that pairing is most concentrated — most of
    the slate is FBS-vs-FCS — so the filter deleted most of the biggest
    Saturday of the year and left the handful of FBS-vs-FBS games behind.
    Reported 2026-08-31: "there was one instance on saturday where i did
    see one live game but that was it."

    `espn:{id}` is the fallback because this codebase already speaks it
    (`ingest.ESPN_KEY_PREFIX`, `cfbfastr`), so a side named that way
    joins the same lookups as any other rather than becoming a second
    kind of team key.
    """
    abbr = (team.get("abbreviation") or "").strip()
    if abbr:
        return abbr
    ident = str(team.get("id") or "").strip()
    return f"espn:{ident}" if ident else ""


#: The sides of college's all-star games, none of them a school's: the Senior Bowl's National and American, the Hula
#: Bowl's Kai and Aina, the Shrine Bowl's East and West. The Hula Bowl is on 9 January 2027, the Senior Bowl on the 30th.
ALL_STAR_SIDES = frozenset({"american", "national", "east", "west", "north", "south", "kai", "aina"})


def all_star_side(name) -> bool:
    """"National", "West Team", "Team Kai": a side picked for an all-star game."""
    plain = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.findall("[a-z]+", plain) if w != "team") in ALL_STAR_SIDES


def schools_only(board: dict) -> dict:
    """The day's board less its all-star games. They leave it as it is read, so the build counts a day with nothing else as
    a day with no game and looks ahead to the next one: on 8 January 2027 that is the semifinals, not the Hula Bowl."""
    def stars(ev):
        try:
            sides = ((ev.get("competitions") or [{}])[0]).get("competitors") or []
            return bool(sides) and all(all_star_side((c.get("team") or {}).get("displayName")) for c in sides)
        except ODD_ROW:
            return False                # parse_scoreboard leaves a row nobody can read out, and says so
    events = (board or {}).get("events") or []
    kept = [ev for ev in events if not stars(ev)]
    return board if len(kept) == len(events) else dict(board, events=kept)


@row_by_row("events")
def parse_scoreboard(payload: dict,
                     conferences: dict[str, str] | None = None) -> list[dict]:
    """An ESPN scoreboard payload → the game dicts the CFB model reads.

    Everything ``attention_tier`` needs is set here; everything the two
    refusals need (§2.3 quarterback, §2.4 December participation) is
    deliberately NOT — those come from a source that actually knows, and
    until then they stay false so the play is held rather than guessed.

    CONFERENCE COMES FROM ``conferenceId`` AND NOTHING ELSE. A previous
    version preferred a {team id: conference} map off the groups feed, on
    the assumption that the level below the top of that tree held
    conferences. Measured 2026-08-08, it holds NCAA DIVISIONS — the map came
    back naming every school's conference "FBS" or "NCAA Division II". That
    is not a conference, it would have dropped every power-five school out
    of ``attention_tier``'s power set, and the board would have gone on
    pricing as though nobody was watching the SEC.
    """
    confs = conference_ids(conferences)
    games: list[dict] = []
    for ev in payload.get("events", []) or []:
        comp = (ev.get("competitions") or [{}])[0]
        home = away = None
        for c in comp.get("competitors", []) or []:
            team = c.get("team") or {}
            side = {
                "abbr": _team_key(team),
                "name": tidy_team_name(team.get("displayName"), team.get("location")),
                "conference": conference_name(
                    confs.get(str(team.get("conferenceId") or ""), "")),
                "rank": _rank(c),
                "score": _score(c.get("score")),
            }
            if c.get("homeAway") == "home":
                home = side
            else:
                away = side
        # A SIDE WE CANNOT NAME AT ALL, which is rarer than it was.
        # `_team_key` now falls back to the ESPN id, so this drops only
        # an event carrying neither an abbreviation nor an id — genuinely
        # unidentifiable, rather than merely not-FBS.
        if not home or not away or not home["abbr"] or not away["abbr"]:
            continue

        status = (comp.get("status") or ev.get("status") or {})
        stype = status.get("type") or {}
        state = {"pre": "scheduled", "in": "live",
                 "post": "final"}.get(stype.get("state", "pre"), "scheduled")
        kickoff = ev.get("date") or comp.get("date") or ""
        venue = comp.get("venue") or {}
        games.append({
            "game_id": str(ev.get("id") or comp.get("id") or ""),
            "home": home["abbr"], "away": away["abbr"],
            "home_name": home["name"], "away_name": away["name"],
            "home_conference": home["conference"],
            "away_conference": away["conference"],
            "home_rank": home["rank"], "away_rank": away["rank"],
            "home_score": home["score"], "away_score": away["score"],
            "kickoff": kickoff,
            "date": (to_eastern(kickoff).date().isoformat()
                     if to_eastern(kickoff) else ""),
            "weekday": weekday_et(kickoff),
            "neutral_site": bool(comp.get("neutralSite")),
            "conference_game": bool(comp.get("conferenceCompetition")),
            "week": (ev.get("week") or {}).get("number"),
            "season": (ev.get("season") or {}).get("year"),
            "season_type": (ev.get("season") or {}).get("type"),
            "state": state,
            "completed": bool(stype.get("completed")),
            "detail": stype.get("shortDetail", ""),
            "venue": venue.get("fullName", ""),
            "indoor": bool(venue.get("indoor")),
            # The event's own billing — "College Football Playoff
            # Quarterfinal at the Rose Bowl" — which names a playoff game's
            # round and bowl (engine/cfprace's bracket, 2026-11-03).
            "notes": next((str(n.get("headline") or "") for n in comp.get("notes") or []
                           if isinstance(n, dict) and n.get("headline")), ""),
            # NAMES BEFORE KEYS in the fallback. `abbr` may now be an
            # `espn:NNN` id for a side ESPN gave no abbreviation, which
            # is a fine lookup key and a poor thing to read on a card.
            "label": (ev.get("shortName")
                      or f"{away['name'] or away['abbr']} @ "
                         f"{home['name'] or home['abbr']}"),
            # §2 — nothing here confirms a quarterback or a bowl roster.
            "qb_confirmed": False,
            "participation_verified": False,
            "weather_checked": False,
        })
    return games


def game_rows(games: list[dict]) -> list[dict]:
    """Finished games as rows for ``db.upsert_games``.

    Only completed games: a scoreless row for a game in progress is what
    the settle guard reads as "still playing", and writing partial scores
    would grade bets against a half-played result.
    """
    rows = []
    for g in games:
        if not g.get("completed") or g.get("home_score") is None:
            continue
        rows.append({
            "sport": "cfb", "season": g.get("season") or 0,
            "period": g.get("date") or "", "game_id": g["game_id"],
            "home": g["home"], "away": g["away"],
            "home_score": g["home_score"], "away_score": g["away_score"],
            "extra": json.dumps({"week": g.get("week"),
                                 "neutral": g.get("neutral_site"),
                                 "conference_game": g.get("conference_game")}),
        })
    return rows


def weather_rows(games: list[dict]) -> list[dict]:
    """Kickoff weather as rows for ``db.upsert_games`` — one per game the
    forecast could answer for.

    WHY THIS EXISTS AT ALL. `engine.cfb.wx` has pulled a real hourly
    forecast at the kickoff hour for every college venue since
    2026-08-24, and every one of them was drawn on a card and thrown
    away: `cfbfastr.parse_schedule` writes ``"temp": None, "wind":
    None``, so measured on 2026-09-07 the games table held 3,133 college
    games and NOT ONE with a temperature or a wind. The college
    information test therefore could not ask the one question college
    game lines have shown any slope on at all — whether weather moves a
    total — because the column it would read was empty by construction.

    SEPARATE FROM `game_rows`, AND DELIBERATELY SO. That one writes
    finished games; this one writes the FORWARD slate, where a forecast
    is the only weather there is. `upsert_games` was built for exactly
    this pair ("ranged results carry final scores but no weather,
    per-day slates carry park/weather context but NULL scores") and its
    merge never lets one erase the other.

    ``extra`` IS NOT WRITTEN. A non-NULL value would win the merge and
    blank the week / neutral-site / conference flags `game_rows` stores
    there — and `engine.cfbinfo` reads the neutral flag on every game.
    Leaving it out is what keeps the two writers from fighting.

    WHAT THE NUMBER MEANS, said once here because the NFL's means
    something else: this is the FORECAST at the kickoff hour, which is
    what we would have known when the bet was priced. nflverse fills its
    temp and wind from the box score AFTER the game, so an NFL
    total-against-recorded-wind backtest flatters itself with weather
    nobody had. College's cannot: the only source for these columns is
    this one.
    """
    rows = []
    for g in games or []:
        if not g.get("weather_checked"):
            continue                   # a miss is a miss; nothing invented
        w = g.get("weather") or {}
        dome = bool(w.get("dome"))
        row = {
            "sport": "cfb", "season": g.get("season") or 0,
            "period": g.get("date") or "", "game_id": g.get("game_id") or "",
            "home": g.get("home") or "", "away": g.get("away") or "",
            "roof": "dome" if dome else "outdoor",
        }
        if not row["period"] or not row["game_id"]:
            continue
        if dome:
            # Climate control is a fact about a building, and the same
            # numbers `engine.nflwx` answers a dome with.
            row["temp"], row["wind"] = 70.0, 0.0
        else:
            if w.get("temp_f") is None or w.get("wind_mph") is None:
                continue
            row["temp"] = float(w["temp_f"])
            row["wind"] = float(w["wind_mph"])
        rows.append(row)
    return rows


# --- fetch wrappers ---------------------------------------------------------
#: THE FBS CONFERENCES, by ESPN group id: the table above less the Big Sky
#: (20), an FCS league (151 is the American, derived from two slates).
FBS_CONFERENCE_GROUPS = ("1", "4", "5", "8", "9", "12", "15", "17", "18", "37", "151")

#: AN FBS ANSWER THIS LONG MAY HAVE BEEN CUT. Saturday 7 November 2026, at
#: 6 PM Eastern: the college board and the live file each held exactly 25
#: games (twenty in play, five of the noon finals, not one of the evening's,
#: Michigan and Michigan State among them), asked with ``limit=900``; and the
#: playoff race's standings, built off the same feed, had Nebraska 1-2 and
#: Penn State 3-3 in November. ESPN hands back about two dozen events
#: whatever ``limit`` says. Ethan: "we are missing so many cfb teams". A
#: conference's own board is under that on any day, so a day whose FBS
#: answer is this long is asked again conference by conference
#: (`whole_slate`).
SCOREBOARD_CUT_AT = 20


def _fbs_side(ev: dict) -> bool:
    """Does one of the event's two teams play in an FBS conference?"""
    comp = (ev.get("competitions") or [{}])[0] or {}
    return any(str(((c or {}).get("team") or {}).get("conferenceId") or "")
               in FBS_CONFERENCE_GROUPS for c in comp.get("competitors") or [])


def whole_slate(board: dict, ask) -> dict:
    """The FBS answer with each conference's own answer joined in, when the
    FBS one may have been cut (`SCOREBOARD_CUT_AT`).

    ``ask(group_id)`` returns that conference's payload for the same day.
    Events join by id, the FBS answer's own copy first; a conference's
    event joins only when one of its teams plays in an FBS conference (a
    group id that names an FCS league adds nothing). A conference that
    cannot be fetched is left out and named. The payload gains ``_asked``:
    ``{"fbs": the FBS answer's count, "added": {group: new events},
    "missed": [groups]}``. A short answer is returned as it came.
    """
    events = list((board or {}).get("events") or [])
    if len(events) < SCOREBOARD_CUT_AT:
        return board
    seen = {str(e.get("id")) for e in events if isinstance(e, dict) and e.get("id")}
    added: dict = {}
    missed: list = []
    for gid in FBS_CONFERENCE_GROUPS:
        try:
            page = ask(gid) or {}
        except Exception:                                    # noqa: BLE001
            missed.append(gid)
            continue
        n = 0
        for ev in page.get("events") or []:
            eid = str((ev or {}).get("id") or "") if isinstance(ev, dict) else ""
            if eid and eid not in seen and _fbs_side(ev):
                seen.add(eid)
                events.append(ev)
                n += 1
        if n:
            added[gid] = n
    out = dict(board)
    out["events"] = events
    out["_asked"] = {"fbs": len((board or {}).get("events") or []),
                     "added": added, "missed": missed}
    return out


def fetch_scoreboard(date: str, ttl: int = 300) -> dict:
    """One day's board. ``date`` is ISO (YYYY-MM-DD).

    ``limit`` matters: ESPN defaults to a couple of dozen events and a
    September Saturday has 60+, so the default would silently drop half the
    slate — including exactly the unwatched games this model is built for.

    …AND IT IS NOT ENOUGH: ESPN cuts the answer at about two dozen whatever
    it says (`SCOREBOARD_CUT_AT`), so a long answer is filled in from each
    FBS conference's own board for the day (`whole_slate`), each cached
    beside the FBS one.
    """
    day = date.replace("-", "")
    url = f"{SCOREBOARD}?dates={day}&groups={FBS_GROUP}&limit=900"
    board = fetch_json(url, f"espn_cfb_{day}.json", ttl=ttl,
                       user_agent=DEFAULT_AGENT, good=reads(parse_scoreboard, "events"))
    return schools_only(whole_slate(board, lambda gid: fetch_json(
        f"{SCOREBOARD}?dates={day}&groups={gid}&limit=900",
        f"espn_cfb_{day}_g{gid}.json", ttl=ttl, user_agent=DEFAULT_AGENT)))


RANKINGS = BASE + "/rankings"


def parse_rankings(payload: dict) -> dict:
    """The poll the playoff race ranks by (engine/cfprace): the selection
    committee's once it has released one (Nov 3 in 2026), the AP Top 25
    before it. ``{"name", "kind": "cfp"|"ap", "date", "ranks": {abbr: n}}``;
    ``{}`` when neither poll is in the payload. Keys are the scoreboard's
    own (`_team_key`), so a rank joins the game it is printed beside."""
    def kind(poll: dict) -> str:
        t = str(poll.get("type") or "").lower()
        nm = str(poll.get("name") or poll.get("shortName") or "").lower()
        if t == "cfp" or "playoff" in nm:
            return "cfp"
        if t == "ap" or nm.startswith("ap "):
            return "ap"
        return ""
    found: dict = {}
    for poll in (payload or {}).get("rankings") or []:
        if isinstance(poll, dict) and kind(poll) and kind(poll) not in found:
            found[kind(poll)] = poll
    for k in ("cfp", "ap"):
        poll = found.get(k)
        if not poll:
            continue
        ranks = {}
        for row in poll.get("ranks") or []:
            try:
                cur = int(row.get("current"))
            except (TypeError, ValueError):
                continue
            key = _team_key(row.get("team") or {})
            if key and 1 <= cur <= 25:
                ranks[key] = cur
        if ranks:
            return {"name": poll.get("name") or ("CFP Rankings" if k == "cfp" else "AP Top 25"),
                    "kind": k, "date": str(poll.get("date") or "")[:10], "ranks": ranks}
    return {}


def fetch_rankings(ttl: int = 3 * 3600) -> dict:
    """This week's polls, keyless, off the same API as the scoreboard."""
    return fetch_json(RANKINGS, "espn_cfb_rankings.json", ttl=ttl,
                      user_agent=DEFAULT_AGENT)


ROSTER = BASE + "/teams/{team_id}/roster"


def parse_team_roster(payload: dict) -> dict:
    """``{normalised name: position}`` for one team, this season.

    THE WEEK-ONE HALF OF THE TRANSFER PROBLEM. Usage is filed under the
    school a player produced for, so a summer transfer is invisible to a
    board that looks him up under the two teams in front of it. From week
    two his own box scores place him; in week one nobody has played, and
    this is the only published source that says where he is now.

    Keyed on the ESPN team id, which is what `games` already stores — so
    the join is exact rather than a school-name match.

    Athletes arrive grouped ("offense", "defense", "specialTeam") with
    the real position on each item. The group label is kept as a fallback
    because a payload that changes shape should cost a coarser position,
    not an empty roster.
    """
    out: dict = {}
    for norm, a, fallback in _athletes(payload):
        pos = a.get("position")
        if isinstance(pos, dict):
            pos = pos.get("abbreviation") or pos.get("name") or ""
        out[norm] = str(pos or fallback).upper()
    return out


def _athletes(payload: dict):
    """``(normalised name, athlete, group label)`` for one roster payload.

    Extracted so `parse_team_roster` and `parse_team_headshots` walk the
    SAME payload by the same rule rather than each carrying a copy of it.
    Two readers of one feed that disagree about which athletes exist is a
    bug waiting for a payload change to expose it — and this repo made
    exactly that mistake with the odds slate's day filter on 2026-09-03.
    """
    from .oddsapi import normalize_name
    for group in (payload or {}).get("athletes") or []:
        if not isinstance(group, dict):
            continue
        fallback = str(group.get("position") or "").upper()
        for a in group.get("items") or []:
            if not isinstance(a, dict):
                continue
            name = (a.get("fullName") or a.get("displayName") or
                    " ".join(x for x in (a.get("firstName"),
                                         a.get("lastName")) if x))
            if not str(name).strip():
                continue
            yield normalize_name(str(name)), a, fallback


def parse_team_people(payload: dict) -> list[dict]:
    """Everyone on one team's roster, spelled the way a reader types it.

    Ethan, 2026-09-19: *"a lot of CFB player dont show up in the player
    search."*

    `parse_team_roster` normalises the name away, because the lookup it
    serves joins on the normalised key. A SEARCH needs the display
    spelling back — "A.J. Terrell Jr.", not "a j terrell" — so this walks
    the same `_athletes` rule and keeps the string ESPN published.

    THE THIRD READER OF ONE PAYLOAD, ON PURPOSE. `_athletes` already
    exists so `parse_team_roster` and `parse_team_headshots` cannot
    disagree about which athletes are on a team; a reader that walked the
    payload its own way would be the bug that helper was extracted to
    prevent.
    """
    out: list[dict] = []
    for _norm, a, fallback in _athletes(payload):
        name = (a.get("fullName") or a.get("displayName") or
                " ".join(x for x in (a.get("firstName"),
                                     a.get("lastName")) if x))
        pos = a.get("position")
        if isinstance(pos, dict):
            pos = pos.get("abbreviation") or pos.get("name") or ""
        shot = a.get("headshot")
        if isinstance(shot, dict):
            shot = shot.get("href")
        url = str(shot or "").strip()
        out.append({
            "player": str(name).strip(),
            "position": str(pos or fallback).upper(),
            # Same rule as `parse_team_headshots`: anything that is not a
            # URL yields no face, because the page draws the helmet for an
            # absent one and a broken image for a wrong one.
            "headshot": url if url.startswith("http") else "",
            "number": str(a.get("jersey") or "").strip(),
            # The rest of what ESPN's roster says of him: his size, his class ("Junior") and his hometown,
            # which his player page's header and Bio menu say (22 November 2026).
            "height": str(a.get("displayHeight") or "").strip(),
            "weight": str(a.get("displayWeight") or "").strip(),
            "class": _class_of(a),
            "birthplace": _place_of(a),
        })
    return out


def _class_of(a: dict) -> str:
    """A college player's class as ESPN says it ("Junior", "Redshirt Sophomore"), or ""."""
    x = a.get("experience")
    if isinstance(x, dict):
        return str(x.get("displayValue") or "").strip()
    return ""


def _place_of(a: dict) -> str:
    """His hometown as ESPN gives it ("Miami Gardens, FL"), or ""."""
    b = a.get("birthPlace")
    if not isinstance(b, dict):
        return ""
    return ", ".join(str(x) for x in (b.get("city"), b.get("state") or b.get("country")) if x)


def parse_team_headshots(payload: dict) -> dict:
    """``{normalised name: headshot url}`` for everyone who has a face.

    Ethan, 2026-09-04: "can we make sure we get the head shots for
    college football for the players".

    THE FEED WAS ALREADY BEING FETCHED AND THE FACE THROWN AWAY.
    `fetch_team_roster` pulls this payload once per slate team on a
    day's cache — it is how a week-one transfer gets placed at all — and
    `parse_team_roster` kept the position and discarded every other
    field on the athlete. So the picture was arriving and nothing read
    it, which costs one dictionary rather than one request.

    TWO SHAPES, BECAUSE ESPN PUBLISHES BOTH. Site-API athletes carry the
    portrait either as a bare URL string or as ``{"href": ..., "alt":
    ...}``. Anything else — a missing key, a null, a dict with no href —
    yields NO entry rather than a guess: `visuals.playerAvatar` draws
    the team helmet when a row has no headshot, so an absent face is a
    finished design and a wrong URL is a broken image.

    COVERAGE IS PARTIAL AND THAT IS EXPECTED. Walk-ons and true
    freshmen frequently have no portrait; the NFL feed has the same gap
    (nflverse carries one for 2,816 roster players, not all of them).
    `cfb_build` prints the share it matched so a FEED that stops
    carrying faces is distinguishable from a JOIN that stopped finding
    them — the two look identical on the page and want opposite fixes.
    """
    out: dict = {}
    for norm, a, _fallback in _athletes(payload):
        shot = a.get("headshot")
        if isinstance(shot, dict):
            shot = shot.get("href")
        url = str(shot or "").strip()
        if url.startswith("http"):
            out[norm] = url
    return out


def fetch_team_roster(team_id: str, ttl: int = 24 * 3600) -> dict:
    """One team's current roster. A day's cache: rosters move slowly and
    a Saturday slate would otherwise re-ask for the same twenty teams."""
    ident = str(team_id).split(":")[-1]
    return fetch_json(ROSTER.format(team_id=ident),
                      f"espn_cfb_roster_{ident}.json", ttl=ttl,
                      user_agent=DEFAULT_AGENT)


def fetch_headshots(teams, ttl: int = 24 * 3600) -> dict:
    """``{normalised name: url}`` across every team on the slate.

    Rides the SAME cached roster fetch `tds.rosters_for` already makes
    once per slate team, so a full college Saturday adds no requests at
    all on any cycle where the transfer lookup has already run.

    Never raises and never blocks a board — a team whose roster will not
    load contributes no faces, and those players fall back to the drawn
    helmet, which is what every college card shows today.

    A name on two rosters keeps the first URL rather than flapping
    between them. `rosters_for` drops such a name because putting a back
    on the wrong side of a spread changes a bet; a portrait does not, and
    dropping the face of anyone who shares a name with a player at
    another school would cost more than the ambiguity does.
    """
    out: dict = {}
    for team in dict.fromkeys(t for t in teams if t):
        try:
            got = parse_team_headshots(fetch_team_roster(team, ttl=ttl))
        except Exception:                                     # noqa: BLE001
            continue
        for norm, url in got.items():
            out.setdefault(norm, url)
    return out


def fetch_people(team_ids: dict, ttl: int = 24 * 3600,
                 budget: float = 300.0) -> tuple[dict, list]:
    """``({abbr: [people]}, [abbrs that would not load])`` for the league.

    ``team_ids`` is ``{abbr: espn id}`` — `parse_teams` output, keyed the
    way the roster payload is keyed.

    A DAY'S CACHE, AND THE SLATE HAS ALREADY PAID FOR MOST OF IT. The
    transfer lookup and the headshot join both call `fetch_team_roster`
    for every team playing that day, so on a Saturday build this asks
    only for the schools that are idle.

    THE FAILURES COME BACK RATHER THAN VANISHING. A team whose roster
    will not load contributes nobody, and a build that quietly published
    110 of 134 schools would look exactly like a build that published all
    of them — which is the shape of failure this repo keeps shipping. The
    caller says the number out loud.

    AND THE LOOP IS ON A CLOCK. `fetch_json` waits 45 seconds before
    giving up, so a dark feed would cost 134 × 45s — an hour and a half
    inside a refresh stage that runs every forty-five minutes. On
    2026-09-05 one board that would not finish froze the other twelve;
    a per-team retry storm is the same bug with a different feed. Past
    the budget the rest of the league is MISSED, not skipped silently,
    and the page says how many.
    """
    import time
    out: dict = {}
    missed: list = []
    until = time.monotonic() + max(0.0, budget)
    for abbr, ident in (team_ids or {}).items():
        if not abbr or not ident:
            continue
        if time.monotonic() >= until:
            missed.append(abbr)
            continue
        try:
            people = parse_team_people(fetch_team_roster(ident, ttl=ttl))
        except Exception:                                     # noqa: BLE001
            missed.append(abbr)
            continue
        if people:
            out[abbr] = people
        else:
            missed.append(abbr)
    return out, missed


def fetch_teams(ttl: int = 7 * 24 * 3600) -> dict:
    url = f"{TEAMS}?limit=900&groups={FBS_GROUP}"
    return fetch_json(url, "espn_cfb_teams.json", ttl=ttl,
                      user_agent=DEFAULT_AGENT)


#: The shapes worth asking for, in the order worth asking. The first entry
#: is what this module has always sent; the rest exist because on Ethan's
#: machine, 2026-08-08, that one produced nothing while the teams feed on
#: the same host answered fine. Dropping the parameter is not a random
#: second guess — ``fetch_teams`` sends the identical ``groups=80`` and the
#: feed demonstrably ignores it there, which is a reason to doubt it means
#: anything on this endpoint either.
GROUP_CANDIDATES = [
    ("groups=80", f"{GROUPS}?groups={FBS_GROUP}", "espn_cfb_groups.json"),
    ("group=80", f"{GROUPS}?group={FBS_GROUP}", "espn_cfb_groups_g.json"),
    ("no filter", GROUPS, "espn_cfb_groups_all.json"),
    # Measured: every division came back with exactly GROUP_PAGE teams, so
    # the lists are paginated. `fetch_teams` already sends limit=900 against
    # this same API and gets 756 rows back, which is reason to think the
    # parameter is honoured here even though `groups` is not.
    ("limit=900", f"{GROUPS}?limit=900", "espn_cfb_groups_lim.json"),
]


#: The groups endpoint does not carry conference names, and asking it four
#: times per cache miss to be told so again is waste on every CFB build.
#:
#: MEASURED, three runs, 2026-08-08. All four URL shapes answer 200 with the
#: same payload: NCAA divisions, no id on any group node, team lists cut at
#: GROUP_PAGE. ``limit=900`` — the parameter that gets 756 rows out of this
#: same API's teams endpoint — does not lift the pagination either.
#:
#: So the build path stops asking. ``probe=True`` still goes to the wire, so
#: `assets.py --conferences` can re-check in one command if ESPN ever
#: changes it. This is a measurement, not a permanent verdict; it is just
#: not one worth re-taking on a schedule.
GROUPS_CARRY_CONFERENCES = False


def fetch_conferences(ttl: int = 7 * 24 * 3600,
                      report: list | None = None,
                      probe: bool = False) -> dict[str, str]:
    """Live conference names, or ``{}`` — which, measured, is always.

    It does NOT fall back to the built-in ids. ``conference_ids()`` layers
    those underneath, and a caller that skips it reads an empty answer as
    "this sport has no conferences" — which is what sent `--audit cfb`
    through all 756 schools.

    Without ``probe`` this makes no request at all. See
    ``GROUPS_CARRY_CONFERENCES``: the endpoint has been measured three times
    and does not carry what this asks for, so the four-request ladder was
    buying nothing on every build.
    """
    if not (probe or GROUPS_CARRY_CONFERENCES):
        if report is not None:
            report.append(("not asked", 0, "measured: this feed has no "
                           "conference names — --conferences to re-check"))
        return {}
    for label, url, cache in GROUP_CANDIDATES:
        try:
            payload = fetch_json(url, cache, ttl=ttl, user_agent=DEFAULT_AGENT)
        except DataUnavailable as exc:
            if report is not None:
                report.append((label, 0, f"unreachable: {exc}"))
            continue
        confs = parse_conferences(payload)
        # One entry is the parent group answering for itself — the "80: FBS"
        # case — not a conference list. Keep looking.
        usable = len(confs) > 1
        if report is not None:
            report.append((label, len(confs),
                           "ok" if usable else f"parsed {sorted(confs.items())}"))
        if usable:
            return confs
    return {}


def fetch_group_divisions(ttl: int = 7 * 24 * 3600,
                          report: list | None = None) -> dict[str, str]:
    """``{espn team id: NCAA division}`` off the groups feed.

    Diagnostic and audit use only — nothing in pricing reads this. See
    ``parse_group_divisions`` for why: the feed carries divisions, not
    conferences, and paginates its team lists at ``GROUP_PAGE``. Unlike
    ``fetch_conferences`` this still goes to the wire, because divisions ARE
    what it carries and a complete page would be usable; it is only ever
    called from the audit and the diagnostic, not from a build.
    """
    for label, url, cache in GROUP_CANDIDATES:
        try:
            payload = fetch_json(url, cache, ttl=ttl, user_agent=DEFAULT_AGENT)
        except DataUnavailable as exc:
            if report is not None:
                report.append((label, 0, f"unreachable: {exc}"))
            continue
        teams = parse_group_divisions(payload)
        if report is not None:
            note = "answered, no teams in it"
            if teams:
                note = ("ok" if len(teams) > GROUP_PAGE * 8
                        else f"TRUNCATED — a page is {GROUP_PAGE} per division")
            report.append((label, len(teams), note))
        if teams:
            return teams
    return {}


def load_games(date: str, ttl: int = 300) -> list[dict]:
    """A day's FBS slate, conference names resolved as far as they can be."""
    return parse_scoreboard(fetch_scoreboard(date, ttl=ttl),
                            fetch_conferences())


def load_range(start: str, end: str, ttl: int = 24 * 3600,
               conferences: dict[str, str] | None = None) -> list[dict]:
    """Every game across a date range, one keyless request per day.

    Days that can't be fetched are skipped rather than aborting the range —
    a rating built from 90% of the season beats no rating at all, and the
    fitted-vs-prior label downstream says which one is in force.

    """
    try:
        d0 = _dt.date.fromisoformat(start)
        d1 = _dt.date.fromisoformat(end)
    except ValueError:
        return []
    out: list[dict] = []
    day = d0
    while day <= d1:
        try:
            out += parse_scoreboard(fetch_scoreboard(day.isoformat(), ttl=ttl),
                                    conferences)
        except (DataUnavailable, ValueError):
            pass
        day += _dt.timedelta(days=1)
    return out


def load_results(start: str, end: str, ttl: int = 24 * 3600) -> list[dict]:
    """Completed games across a date range, for the ratings history."""
    return [g for g in load_range(start, end, ttl=ttl) if g["completed"]]


# ---------------------------------------------------------------------------
# Player box scores — the layer the sidebar said could not exist.
#
# HIDDEN_WHY carried "no free player-level feed covers 134 programs" for
# the Players, Trending and Rosters tabs, and the claim was stale the day
# it was written: the SAME keyless API this module already reads has a
# summary endpoint with the full box score, one request per game, exactly
# the shape espnhoops has ingested for the NBA and WNBA since August.
# (Ethan, 2026-08-24: "can we now work on CFB not having any of this
# info.")
#
# Football's box differs from basketball's in two ways this parser has to
# respect. Groups are POSITIONAL (passing / rushing / receiving), so the
# same column name means different markets in different groups — "YDS" is
# pass_yds in one block and rush_yds in the next — which is why the map
# below is keyed (group, column) and never column alone. And one player
# spans groups (a quarterback who scrambles appears in passing AND
# rushing), so rows merge by player before they are emitted.

SUMMARY = BASE + "/summary"

#: (group name, column label) → our market id. Labels are matched by
#: NAME within their group; reading by position would silently mis-assign
#: every stat the day ESPN moves a column. Vocabulary matches the NFL's
#: (engine/models.py MARKET_LABELS) so one player search speaks one
#: language across both footballs.
BOX_MARKETS = {
    ("passing", "YDS"): "pass_yds",
    # THE VOLUME MARKETS (2026-10-05), the same names the play feed
    # (engine/sources/cfbstats) writes so the two feeds agree on a
    # quarterback's day. "C/ATT" is one label holding two numbers and
    # is split below rather than read through `_score`.
    ("passing", "INT"): "pass_int",
    ("rushing", "CAR"): "carries",
    ("rushing", "YDS"): "rush_yds",
    ("receiving", "REC"): "receptions",
    ("receiving", "YDS"): "rec_yds",
    ("receiving", "TGTS"): "targets",     # present on some college feeds
    # Touchdown columns (2026-08-25): the anytime-TD long-shot board
    # journals its picks, and a journaled bet needs a result row to
    # settle against — these two sum into `anytime_td` in parse_summary.
    ("rushing", "TD"): "rush_td",
    ("receiving", "TD"): "rec_td",
}

#: When the athlete record carries no position of its own, the group he
#: appeared in first is the honest guess: group order is passing,
#: rushing, receiving, so quarterbacks resolve QB and backs RB. A tight
#: end falls to WR — a known, bounded mislabel, corrected automatically
#: whenever the feed does carry the real position.
GROUP_POS = {"passing": "QB", "rushing": "RB", "receiving": "WR"}


#: "Jalen Milroe 5 Yd Run (Will Reichard Kick)", "Ryan Williams 75 Yd pass
#: from Jalen Milroe (…)": ESPN's scoring text names the scorer first.
_TD_SCORER = re.compile(r"^\s*(.+?)\s+\d+\s*(?:yd|yds|yard|yards)\b", re.I)
#: The two scoring-play kinds an offence's player scores.
OFFENSE_TD_TYPES = ("rushing touchdown", "passing touchdown")


def first_touchdown(payload: dict) -> dict | None:
    """The game's first touchdown off the summary's scoring plays, in game
    order: {"player", "team", "offense"}; None when the summary carries no
    scoring plays or no touchdown among them (2026-10-31, the college
    first-touchdown board, engine/firsttd)."""
    tds = []
    for i, p in enumerate(payload.get("scoringPlays") or []):
        if not isinstance(p, dict):
            continue
        st = p.get("scoringType") or {}
        kind = str(st.get("abbreviation") or st.get("name") or "").strip().lower()
        ttext = str((p.get("type") or {}).get("text") or "").strip().lower()
        if kind not in ("td", "touchdown") and "touchdown" not in ttext:
            continue
        try:
            per = int((p.get("period") or {}).get("number") or 0)
        except (TypeError, ValueError):
            per = 0
        tds.append((per, i, p, ttext))
    if not tds:
        return None
    tds.sort(key=lambda t: t[:2])
    _per, _i, p, ttext = tds[0]
    m = _TD_SCORER.match(str(p.get("text") or ""))
    return {"player": m.group(1).strip() if m else "",
            "team": str((p.get("team") or {}).get("abbreviation") or "").strip(),
            "offense": ttext in OFFENSE_TD_TYPES}


def _same_player(a: str, b: str) -> bool:
    """One man under two spellings: the same name once punctuation, case
    and suffixes are gone, or the same first initial and surname."""
    def norm(x):
        x = unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower()
        x = _PUNCT.sub(" ", x)
        parts = [w for w in x.split() if w not in ("jr", "sr", "ii", "iii", "iv", "v")]
        return parts
    pa, pb = norm(a), norm(b)
    if not pa or not pb:
        return False
    return pa == pb or (pa[-1] == pb[-1] and pa[0][:1] == pb[0][:1])


def mark_first_td(rows: list[dict], payload: dict) -> bool:
    """Write ``first_td`` into the box score's rows: 1 for the man who scored
    the game's first touchdown, 0 for every other player with a touchdown
    column. An OFFENCE'S first touchdown is written only when its scorer is
    found in this box score — unidentified, nothing is written and its bets
    wait rather than grade against a guess (ledger._absent_player_verdict).
    A DEFENCE'S or a return's is written either way: whoever ran it back,
    no ball carrier or catcher scored first, and the man himself, when the
    box score lists him, gets his 1. Returns whether it wrote."""
    ft = first_touchdown(payload)
    if not ft or (ft["offense"] and not ft["player"]):
        return False
    scorer = next((r for r in rows if ft["player"] and r.get("team") == ft["team"]
                   and _same_player(r.get("player") or "", ft["player"])), None)
    if scorer is None and ft["offense"]:
        return False
    for r in rows:
        s = r.get("stats") or {}
        if r is scorer:
            s["first_td"] = 1.0
        elif "rush_td" in s or "rec_td" in s:
            s["first_td"] = 0.0
    return True


@row_by_row()                 # a box that cannot be read whole is that game waiting, never a man who did not play
def parse_summary(payload: dict) -> list[dict]:
    """A game summary → per-player rows: {player, team, position, stats,
    espn_id, headshot}. Same contract as espnhoops.parse_summary."""
    merged: dict[tuple, dict] = {}
    box = payload.get("boxscore") or {}
    for team_block in box.get("players", []) or []:
        team = ((team_block.get("team") or {}).get("abbreviation") or "").strip()
        for group in team_block.get("statistics", []) or []:
            gname = str(group.get("name") or "").strip().lower()
            labels = [str(x).upper() for x in
                      (group.get("labels") or group.get("names") or [])]
            if not labels:
                continue
            for ath in group.get("athletes", []) or []:
                info = ath.get("athlete") or {}
                player = (info.get("displayName") or "").strip()
                if not player:
                    continue
                stats = ath.get("stats") or []
                vals: dict = {}
                for i, col in enumerate(labels):
                    if gname == "passing" and col == "C/ATT" and i < len(stats):
                        cmp_att = _split_pair(stats[i])
                        if cmp_att:
                            vals["pass_cmp"], vals["pass_att"] = cmp_att
                        continue
                    mk = BOX_MARKETS.get((gname, col))
                    if mk is None or i >= len(stats):
                        continue
                    v = _score(stats[i])
                    if v is not None:
                        vals[mk] = v
                if "carries" in vals:
                    vals["rush_att"] = vals["carries"]
                if not vals:
                    continue
                pos = ((info.get("position") or {}).get("abbreviation")
                       if isinstance(info.get("position"), dict) else "") or ""
                shot = info.get("headshot") or {}
                row = merged.setdefault((team, player), {
                    "player": player, "team": team,
                    "position": pos.upper() or GROUP_POS.get(gname, ""),
                    "stats": {},
                    "espn_id": str(info.get("id") or ""),
                    "headshot": (shot.get("href") if isinstance(shot, dict)
                                 else str(shot or "")) or "",
                })
                if pos:
                    row["position"] = pos.upper()
                row["stats"].update(vals)
    # `anytime_td` is DERIVED here, where both halves of a player's day
    # are finally in one row — a back who ran one in and caught another
    # appears in two groups, and summing at column-parse time would see
    # only one of them. The ledger settles the long-shot board against
    # this market by name (SETTLEABLE_LONGSHOTS), so a player with either
    # TD column present gets the row, zeros included: "played and did not
    # score" is the result most anytime-TD bets settle against.
    out = list(merged.values())
    for row in out:
        s = row["stats"]
        if "rush_td" in s or "rec_td" in s:
            s["anytime_td"] = float(s.get("rush_td") or 0) \
                + float(s.get("rec_td") or 0)
    # Who scored the game's FIRST touchdown, off the scoring plays — the
    # market the college Long Shots grade on (engine/firsttd).
    mark_first_td(out, payload)
    return out


def fetch_summary(game_id: str, ttl: int = 30 * 24 * 3600) -> dict:
    """One game's box score. A month's cache: a final box never changes."""
    return fetch_json(f"{SUMMARY}?event={game_id}",
                      f"cfb_summary_{game_id}.json", ttl=ttl,
                      user_agent=DEFAULT_AGENT)


def one_row_a_game(rows) -> list[dict]:
    """``ingest_player_logs``' games, once each: {game_id: the ESPN number, period: the pair's earliest day a day
    or less before, home, away}, from games rows ordered by period. A row naming no ESPN number (the mirror's
    espn_game_id, else a numeric game id) still sets its pair's day; a number read once stays read."""
    days: dict = {}
    seen: set = set()
    out = []
    for g in rows:
        pair = (g["away"], g["home"])
        period = str(g["period"] or "")
        try:
            day = _dt.date.fromisoformat(period[:10])
        except ValueError:
            day = None
        stood = days.setdefault(pair, [])
        first = next((p for p, d in stood if day is not None and d is not None and abs((day - d).days) <= 1), None)
        if first is None:
            stood.append((period, day))
            first = period
        try:
            extra = json.loads(g["extra"] or "{}") or {}
        except (ValueError, TypeError, KeyError, IndexError):
            extra = {}
        gid = str(g["game_id"] or "")
        event = str(extra.get("espn_game_id") or "").strip() or (gid if gid.isdigit() else "")
        if not event or event in seen:
            continue
        seen.add(event)
        out.append({"game_id": event, "period": first, "home": g["home"], "away": g["away"]})
    return out


def ingest_player_logs(conn, start: str, end: str,
                       quiet: bool = False) -> dict:
    """Box scores for every completed CFB game already in the games table.

    WALKS OUR OWN ROWS, NOT THE SCOREBOARD AGAIN: `ingest.py cfb` has
    already stored each game with ESPN's own event id as game_id, so the
    summaries are one request per game with no second discovery pass.

    Failure shape mirrors espnhoops.ingest_day — a refused summary is a
    skipped game and a note, never a dead run, because ESPN is known to
    refuse this endpoint from some cloud IPs while serving the scoreboard
    happily to the same box.
    """
    from .. import db
    from ..seasons import season_of

    result: dict = {"games": 0, "player_logs": 0, "skipped": []}
    rows = conn.execute(
        "SELECT game_id, period, home, away, extra FROM games "
        "WHERE sport='cfb' AND period >= ? AND period <= ? "
        "AND home_score IS NOT NULL AND away_score IS NOT NULL "
        "ORDER BY period, game_id",
        (start, end)).fetchall()
    prows, arows = [], []
    # ONE SUMMARY A GAME, FILED ON ITS EARLIEST DAY (step AHV, 26 November
    # 2026). One game can sit in the games table twice, a night game's
    # Eastern and UTC days, and since the nightly rekey (ingest.
    # remap_cfb_game_ids) under away@home, whose summary ESPN cannot serve.
    # This filed one copy of the game's stat lines for every row: the event
    # is now the row's ESPN number (the mirror's espn_game_id, else a numeric
    # game id), read once, on the first day it appears, and filed under that
    # number, the id the play file's rows carry.
    for g in one_row_a_game(rows):
        try:
            players = parse_summary(fetch_summary(str(g["game_id"])))
        except DataUnavailable as exc:
            result["skipped"].append(f"cfb box {g['game_id']}: {exc}")
            continue
        result["games"] += 1
        opp = {g["home"]: g["away"], g["away"]: g["home"]}
        for row in players:
            if row.get("espn_id") or row.get("headshot"):
                arows.append({"sport": "cfb", "player": row["player"],
                              "espn_id": row.get("espn_id", ""),
                              "headshot": row.get("headshot", ""),
                              "seen": g["period"]})
            for market, value in row["stats"].items():
                prows.append({
                    "sport": "cfb", "season": season_of("cfb", g["period"]),
                    "period": g["period"], "game_id": str(g["game_id"]),
                    "player": row["player"], "team": row["team"],
                    "opponent": opp.get(row["team"], ""),
                    "position": row["position"],
                    "home": 1 if row["team"] == g["home"] else 0,
                    "market": market, "value": value,
                })
    result["player_logs"] = db.upsert_player_logs(conn, prows) if prows else 0
    if arows:
        db.upsert_player_assets(conn, arows)
    if not quiet and result["skipped"]:
        for note in result["skipped"][:3]:
            print(f"    skipped: {note}")
    return result
