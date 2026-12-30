"""NBA and WNBA from ESPN's public API — including the history.

The original WNBA source pointed at ``cdn.wnba.com`` on the theory that the
league runs the same stack as the NBA and would therefore publish the same
JSON at the same paths. That was a guess made without a way to verify it,
and on Ethan's machine it returned something that wasn't JSON for every
date in the season.

This module is the answer that does not require a guess. ESPN's site API
already feeds NFL live scores and the entire college football board in
this repo, in exactly this shape, against endpoints that demonstrably
work:

    /apis/site/v2/sports/basketball/wnba/scoreboard?dates=YYYYMMDD
    /apis/site/v2/sports/basketball/wnba/summary?event={id}

The scoreboard gives the day's games and finals; the summary gives the box
score. Both are keyless.

**The box-score parse reads by column NAME, never by position.** ESPN
returns a ``names`` array alongside each athlete's ``stats`` array, and
the order of those columns is not a promise anyone made us. Indexing by
position would work until the day a column moved, and the failure would
be silent — minutes quietly read as rebounds, and a board full of
confident nonsense. Mapping by name costs nothing and cannot drift.
"""

from __future__ import annotations

from . import fetch as _fetch
from .fetch import DEFAULT_AGENT, fetch_json, DataUnavailable, NotTheFeed, reads, row_by_row
from .names import tidy_team_name
from .. import divisions as _divisions

ROOT = "https://site.api.espn.com/apis/site/v2/sports"

# The only thing that differs between the two basketball leagues is the
# path. Keeping them in one module rather than two is the point: a second
# copy of a box-score parser drifts, and the first symptom would be one
# league quietly missing a stat the other has.
LEAGUES = {
    "nba": f"{ROOT}/basketball/nba",
    "wnba": f"{ROOT}/basketball/wnba",
    # MEN'S COLLEGE BASKETBALL (2026-11-13, Ethan: "we need to add college
    # basketball"): the same API family and the same box-score columns.
    "cbb": f"{ROOT}/basketball/mens-college-basketball",
}

#: WHAT A COLLEGE SCOREBOARD MUST ASK FOR. Without ``groups=50`` (Division
#: I) ESPN answers with the day's featured games only, a few dozen of the 60
#: to 150 a college night holds, and its default page would cut a Saturday
#: off besides — the same lesson `livescores.SCOREBOARD_QUERY` learned for
#: college football's ``groups=80``.
SCOREBOARD_QUERY = {"cbb": "&groups=50&limit=500"}

#: Periods of regulation: four quarters, but two halves in college.
REG_PERIODS = {"cbb": 2}


def team_key(team: dict, league: str = "") -> str:
    """One side's code in the league's own vocabulary.

    THE PRO LEAGUES: ESPN's abbreviation (the NBA's clubs are re-keyed to
    the league's own codes at ingest, as before).

    COLLEGE: ESPN's abbreviation for a Division I school, and ``espn:{id}``
    for anyone else. A college night is Division I against Division I
    mostly, and against a small school in a November "buy game" now and
    then; ESPN's codes are unique among the 365 Division I schools but not
    beyond them (measured on two seasons of ESPN's own scoreboards: TEX was
    Texas and Texas A&M-San Antonio, CAL California and Calvary, UNI
    Northern Iowa and Union (TN)). A Division I school carries its
    conference's id on the scoreboard and a small school carries none, so
    the rule needs no table: the code is kept only where it is unique, and
    a small school can never be filed under a Division I code. ``espn:{id}``
    is the codebase's own spelling for a side with no usable code
    (`cfbdata._team_key`)."""
    abbr = str((team or {}).get("abbreviation") or "").strip()
    ident = str((team or {}).get("id") or "").strip()
    if league == "cbb":
        conf = str((team or {}).get("conferenceId") or "").strip()
        if abbr and conf:
            if ident:
                DI_SEEN[ident] = abbr
            return abbr
        # A SUMMARY'S TEAM CARRIES NO CONFERENCE (the box score's and the
        # header's team dicts are the short ones), so a Division I school
        # read there is known by the id a scoreboard already tied to its
        # code — in this process (`DI_SEEN`), or by an earlier build
        # (`cbbteams.load_ids`). Only an id no scoreboard ever placed in
        # Division I is a small school.
        known = (DI_SEEN.get(ident) or _stored_ids().get(ident)) if ident else ""
        if known:
            return known
        return f"espn:{ident}" if ident else abbr
    return abbr


#: ``{ESPN team id: code}`` for the Division I schools this process has read
#: off a scoreboard (`team_key`).
DI_SEEN: dict = {}
_STORED: list = []


def _stored_ids() -> dict:
    """The id map earlier builds stored (`cbbteams.load_ids`), read once."""
    if not _STORED:
        try:
            from .. import cbbteams
            _STORED.append(cbbteams.load_ids())
        except Exception:                                   # noqa: BLE001
            _STORED.append({})
    return _STORED[0]


def _logo(team: dict) -> str:
    """The team's logo URL as the feed hands it (never built from the id)."""
    if not isinstance(team, dict):
        return ""
    if isinstance(team.get("logo"), str) and team["logo"].startswith("http"):
        return team["logo"]
    for lg in team.get("logos") or []:
        href = (lg or {}).get("href") if isinstance(lg, dict) else None
        if isinstance(href, str) and href.startswith("http"):
            return href
    return ""


def _rank(competitor: dict) -> int | None:
    """The poll rank ESPN prints beside a college team (1-25), or None."""
    cur = ((competitor or {}).get("curatedRank") or {}).get("current")
    try:
        cur = int(cur)
    except (TypeError, ValueError):
        return None
    return cur if 1 <= cur <= 25 else None

BASE = LEAGUES["wnba"]
SCOREBOARD = BASE + "/scoreboard"
SUMMARY = BASE + "/summary"


def _base(league: str) -> str:
    return LEAGUES.get(league, BASE)

# ESPN's box-score column names → our market keys. Anything not listed is
# ignored rather than guessed at.
STAT_MAP = {"MIN": "min", "PTS": "pts", "REB": "reb", "AST": "ast",
            "3PT": "fg3m",
            # Stored since 2026-10-13 beside the CDN's own (nbadata), for the
            # charts and the reads; no board prices them.
            "STL": "stl", "BLK": "blk", "TO": "tov",
            # THE SHOTS AND THE GLASS (2026-10-20, Ethan: "We need offense vs
            # defense"): field goals and free throws made and tried, threes
            # tried and offensive rebounds — what a team's possessions are
            # counted from, and with them pace, the per-100 ratings and the
            # four factors (engine/nba/teams). Read off the same box, no board
            # prices them. FG and FT carry "made-tried" as 3PT does (MADE_TRIED).
            "FG": "fgm", "FT": "ftm", "OREB": "oreb"}

#: The "made-tried" columns and the two markets each one fills.
MADE_TRIED = {"FG": ("fgm", "fga"), "3PT": ("fg3m", "fg3a"), "FT": ("ftm", "fta")}


def _season_of(date: str, league: str) -> int:
    """The season a date belongs to, labelled by the year it STARTED.

    Lives in ``engine.seasons`` now — the ingest that writes the label and
    the queries that read it must never disagree about which year a March
    game belongs to.
    """
    from ..seasons import season_of
    return season_of(league, date)


def _num(raw) -> float | None:
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return None


def _venue(raw) -> dict:
    """The scoreboard's venue as ``{"name", "city", "state"}`` (only the parts it names); {} when it has none."""
    if not isinstance(raw, dict):
        return {}
    addr = raw.get("address") if isinstance(raw.get("address"), dict) else {}
    out = {"name": str(raw.get("fullName") or raw.get("name") or "").strip(),
           "city": str(addr.get("city") or "").strip(), "state": str(addr.get("state") or "").strip()}
    return {k: v for k, v in out.items() if v}


@row_by_row("events")
def parse_scoreboard(payload: dict, league: str = "") -> list[dict]:
    """One day's games: ids, teams, finals.

    ``league`` decides the team codes (`team_key`: college keeps ESPN's code
    only for Division I) and how many periods make regulation; the pro
    leagues' rows are unchanged by it."""
    reg_n = REG_PERIODS.get(league, 4)
    out: list[dict] = []
    for ev in payload.get("events", []) or []:
        comp = (ev.get("competitions") or [{}])[0]
        home = away = None
        for c in comp.get("competitors", []) or []:
            # The display name rides along with the abbreviation. The odds
            # feed names teams in full ("Los Angeles Sparks") and this feed
            # names them by ESPN's own short code, so something has to hold
            # both halves of that join — and a hand-written table of the
            # league's abbreviations is the thing that rots every time a
            # team is added or renamed.
            t = c.get("team") or {}
            # REGULATION'S POINTS, when the feed carries the periods: the
            # NBA Cup's third tiebreaker leaves overtime out (engine/nbacup).
            per = [_num((x or {}).get("value")) for x in (c.get("linescores") or [])]
            side = {"abbr": team_key(t, league) if league == "cbb" else (t.get("abbreviation") or "").strip(),
                    "name": tidy_team_name(t.get("displayName") or t.get("name") or "", t.get("location")),
                    "score": _num(c.get("score")),
                    "reg": (sum(per[:reg_n]) if len(per) >= reg_n and None not in per[:reg_n] else None),
                    # Who the side is beyond its code: ESPN's id, the poll
                    # rank, the conference, and the identity a card draws
                    # (colours, logo, names). Carried for every league; the
                    # college board's teams table is built from them.
                    "id": str(t.get("id") or "").strip(),
                    "rank": _rank(c),
                    "conf": str(t.get("conferenceId") or "").strip(),
                    "info": {"name": tidy_team_name(t.get("displayName") or "", t.get("location")),
                             "short": (t.get("shortDisplayName") or "").strip(),
                             "loc": (t.get("location") or "").strip(),
                             "nick": (t.get("name") or "").strip(),
                             "abbr": (t.get("abbreviation") or "").strip(),
                             "primary": ("#" + str(t.get("color")).lstrip("#")) if t.get("color") else "",
                             "secondary": (("#" + str(t.get("alternateColor")).lstrip("#"))
                                           if t.get("alternateColor") else ""),
                             "logo": _logo(t)}}
            if c.get("homeAway") == "home":
                home = side
            else:
                away = side
        if not home or not away or not home["abbr"] or not away["abbr"]:
            continue
        status = (comp.get("status") or ev.get("status") or {})
        stype = status.get("type") or {}
        completed = bool(stype.get("completed"))
        # IN PROGRESS WAS NOT REPRESENTED AT ALL. This read `completed`
        # and nothing else, so the only two states a hoops game could
        # ever have here were "finished" and "not finished" — a game
        # actually being played was indistinguishable from one that had
        # not tipped. `cfbdata.parse_scoreboard` has carried the three
        # states since it was written; this one never did, and that is
        # why a WNBA board could not show a live game no matter how
        # fresh the fetch was (reported 2026-08-30, 8:56 PM, two games
        # from 3:00 and 5:00 still reading "lines post closer to
        # tip-off").
        state = {"pre": "scheduled", "in": "live",
                 "post": "final"}.get(stype.get("state", "pre"), "scheduled")
        out.append({
            "game_id": str(ev.get("id") or ""),
            # ESPN's season type: 1 preseason, 2 regular, 3 postseason. A
            # preseason box score is starters on half minutes, and stored
            # as a game it is the form a player carries into opening night
            # (NBA readiness, 2026-09-24) — ingest_day leaves it out.
            "preseason": ((ev.get("season") or {}).get("type") == 1),
            # …and the type itself (2 regular season, 3 postseason): the
            # NBA's futures simulate only the regular season still to play.
            "season_type": (ev.get("season") or {}).get("type"),
            "home": home["abbr"], "away": away["abbr"],
            "home_name": home["name"], "away_name": away["name"],
            # UNCHANGED, and deliberately: settlement reads these and a
            # third-quarter score written here would grade a bet against
            # a game still being played.
            "home_score": home["score"] if completed else None,
            "away_score": away["score"] if completed else None,
            # The running score, carried separately for the same reason.
            "live_home_score": home["score"],
            "live_away_score": away["score"],
            "state": state,
            "period": status.get("period"),
            "clock": stype.get("shortDetail") or status.get("displayClock") or "",
            "completed": completed,
            "kickoff": ev.get("date", ""),
            # The game's billing ("East Group B", an NBA Cup night), which
            # is how engine/nbacup tells a Cup game from a regular meeting.
            "notes": " · ".join(str(n.get("headline") or "") for n in (comp.get("notes") or [])
                                if isinstance(n, dict) and n.get("headline")),
            "home_reg": home["reg"] if completed else None,
            "away_reg": away["reg"] if completed else None,
            # ESPN's team ids, ranks, conferences and identities (above),
            # the neutral floor and the conference flag — college's reads.
            "home_id": home["id"], "away_id": away["id"],
            "home_rank": home["rank"], "away_rank": away["rank"],
            "home_conf": home["conf"], "away_conf": away["conf"],
            "home_info": home["info"], "away_info": away["info"],
            "neutral": bool(comp.get("neutralSite")),
            # WHERE IT IS PLAYED (14 December 2026): the arena and its town, so a game on a neutral floor names its
            # floor (the NBA Cup final's Spurs-Celtics read "Boston" on its card from the home side's city while the
            # game page, off the summary, put it at Hinkle Fieldhouse, Indianapolis). {} when the feed has none.
            "venue": _venue(comp.get("venue")),
            "conference_game": bool(comp.get("conferenceCompetition")),
            "broadcast": " · ".join(
                str(n) for b in (comp.get("broadcasts") or []) if isinstance(b, dict)
                for n in (b.get("names") or []) if n),
        })
    return out


@row_by_row()                 # a box that cannot be read whole is that game waiting, never a man who did not play
def parse_summary(payload: dict) -> list[dict]:
    """A game summary → per-player stat rows.

    Columns are matched by NAME. ESPN gives a ``names``/``keys`` array per
    team block and an aligned ``stats`` array per athlete; reading by
    position would silently mis-assign every stat the day a column moves.
    """
    rows: list[dict] = []
    box = payload.get("boxscore") or {}
    for team_block in box.get("players", []) or []:
        team = ((team_block.get("team") or {}).get("abbreviation") or "").strip()
        # The side's ESPN id rides on every row: college keys a team by it
        # where its code is not unique (`team_key`), and the scoreboard,
        # not this block, knows which it is.
        team_id = str((team_block.get("team") or {}).get("id") or "").strip()
        for group in team_block.get("statistics", []) or []:
            names = [str(n).upper() for n in (group.get("names") or [])]
            if not names:
                continue
            for ath in group.get("athletes", []) or []:
                info = ath.get("athlete") or {}
                player = (info.get("displayName") or "").strip()
                if not player:
                    continue
                stats = ath.get("stats") or []
                vals: dict = {}
                for i, col in enumerate(names):
                    if col not in STAT_MAP or i >= len(stats):
                        continue
                    raw = stats[i]
                    if col == "MIN":
                        vals["min"] = _num(raw) or 0.0
                    elif col in MADE_TRIED:
                        # "5-11" → 5 made, 11 tried. Threes made always
                        # write (a "--" is 0, as it always was); the rest
                        # only when the box gives a number.
                        made, _sep, tried = str(raw).partition("-")
                        m_key, a_key = MADE_TRIED[col]
                        if col == "3PT":
                            vals["fg3m"] = _num(made) or 0.0
                        elif _num(made) is not None:
                            vals[m_key] = _num(made)
                        if _num(tried) is not None:
                            vals[a_key] = _num(tried)
                    else:
                        v = _num(raw)
                        if v is not None:
                            vals[STAT_MAP[col]] = v
                if not vals:
                    continue
                # Identity, which this parser used to read and throw away.
                # `info` already holds the athlete id and, on most
                # payloads, the photo URL — so a face for the NBA and WNBA
                # boards costs one dict lookup rather than a second feed.
                #
                # The URL is TAKEN, not reconstructed from the id. Building
                # `.../headshots/{league}/players/full/{id}.png` by hand is
                # the same class of guess that produced `limit=400` and the
                # User-Agent 403; a href the feed handed us cannot be wrong
                # about its own shape. The id is kept anyway, because it is
                # the only stable handle if a payload ever omits the href.
                shot = (info.get("headshot") or {})
                rows.append({
                    "player": player, "team": team, "team_id": team_id,
                    "position": "S" if ath.get("starter") else "B",
                    "stats": vals,
                    "espn_id": str(info.get("id") or ""),
                    "headshot": (shot.get("href") if isinstance(shot, dict)
                                 else str(shot or "")) or "",
                })
    return rows


#: A day that has not finished yet. The scoreboard carries the STATE of
#: every game — scheduled, in progress, final — and the score with it, so
#: on today's date it is a live feed and must be read like one. Five
#: minutes is what `cfbdata.fetch_scoreboard` uses for the same payload.
LIVE_TTL = 300


def _is_settled(date: str) -> bool:
    """Is this date over, so its scoreboard can never change again?

    The slate day rolls at 5 AM, not midnight (see `launch._slate_date`):
    a game that tips at 10 PM Pacific is still last night's, and treating
    it as settled at 00:01 would freeze it mid-fourth-quarter.
    """
    import datetime as _d
    try:
        asked = _d.date.fromisoformat(date)
    except ValueError:
        return False
    today = (_d.datetime.now() - _d.timedelta(hours=5)).date()
    return asked < today


def fetch_scoreboard(date: str, ttl: int | None = None,
                     league: str = "wnba") -> dict:
    """One day's board. ``ttl`` defaults to the day's own lifetime.

    SIX HOURS WAS THE DEFAULT AND IT FROZE THE LIVE BOARD. Reported
    2026-08-30 at 8:56 PM: two WNBA games that had tipped at 3:00 and
    5:00 still reading "lines post closer to tip-off", hours after they
    finished. The board itself was six minutes old — it was the
    SCOREBOARD UNDER it that was six hours old, so every game's state
    was a snapshot from before either had started.

    The old default's reasoning was sound and applied to the wrong days:
    "a finished day never changes, so history caches effectively forever
    and a re-run of a six-season backfill costs nothing." True of a
    finished day. Today is not one, and the same constant served both.

    So the lifetime now follows whether the day can still change. A
    backfill over past seasons keeps its month-long cache and costs
    nothing; today is read every five minutes like the live feed it is.
    """
    day = date.replace("-", "")
    if ttl is None:
        ttl = 30 * 24 * 3600 if _is_settled(date) else LIVE_TTL
        # A SETTLED DAY'S COPY TAKEN BEFORE ITS GAMES ENDED is read again (3 December 2026): 2 December's last copy
        # was taken before tip-off, when ESPN began refusing the box, and as a settled day's it was kept a month.
        if ttl > LIVE_TTL and _unfinished_copy(f"espn_{league}_{day}.json"):
            ttl = LIVE_TTL
    query = SCOREBOARD_QUERY.get(league, "&limit=60")
    q = f"dates={day}{query}"
    return _espn_json(f"{_base(league)}/scoreboard?{q}", f"espn_{league}_{day}.json", ttl, [
        (f"{_web_base(league)}/scoreboard?{q}", _games(league)),
        (CDN_CORE.format(sport=CDN_SPORT.get(league, league), page="scoreboard", query=q),
         lambda d: _games(league)((d.get("content") or {}).get("sbData") or {})),
        (f"{_base(league)}/scoreboard?{q}", _games(league), OUR_AGENT),
        (f"{_web_base(league)}/scoreboard?{q}", _games(league), OUR_AGENT)])


def fetch_summary(game_id: str, ttl: int = 30 * 24 * 3600,
                  league: str = "wnba") -> dict:
    return _espn_json(f"{_base(league)}/summary?event={game_id}", f"espn_{league}_box_{game_id}.json", ttl, [
        (f"{_web_base(league)}/summary?event={game_id}", _has("boxscore")),
        (CDN_CORE.format(sport=CDN_SPORT.get(league, league), page="boxscore", query=f"gameId={game_id}"),
         lambda d: _has("boxscore")(d.get("gamepackageJSON") or {})),
        (f"{_base(league)}/summary?event={game_id}", _has("boxscore"), OUR_AGENT),
        (f"{_web_base(league)}/summary?event={game_id}", _has("boxscore"), OUR_AGENT)])


# ESPN'S OTHER DOORS (3 December 2026). From 2 December 17:40Z ESPN's site API answered the box 403, and every
# basketball page stopped at 1 December (Ethan: "we need to find another way", not a paid feed). The same public
# scoreboards and box scores are served at ESPN's other addresses: the site API's web host, and the gamecast's
# `cdn.espn.com/core/<sport>/<page>?xhr=1` (the scoreboard under content.sbData, the box score as gamepackageJSON).
# Each read takes a copy still in its time, else asks the site API, then each other door in turn; a door that
# refuses (401, 403, 429) rests ALT_REST_S before it is asked again, so a refusing ESPN is not asked over and over;
# and when every door refuses, the last copy answers, as it always did.
WEB_ROOT = "https://site.web.api.espn.com/apis/site/v2/sports"
CDN_CORE = "https://cdn.espn.com/core/{sport}/{page}?xhr=1&{query}"
CDN_SPORT = {"nba": "nba", "wnba": "wnba", "cbb": "mens-college-basketball"}
ALT_REST_S = 1800
_REST_FILE = "espn_other_doors.json"


def _unfinished_copy(cache_name: str) -> bool:
    """Does the kept copy of a scoreboard still have a game not yet played or still being played?"""
    import json
    try:
        events = json.loads(_fetch._cache_path(cache_name).read_text(encoding="utf-8")).get("events") or []
    except (OSError, ValueError, AttributeError):
        return False
    def state(e):
        comp = (e.get("competitions") or [{}])[0] or {}
        return (((comp.get("status") or e.get("status") or {}).get("type")) or {}).get("state")
    return any(state(e) in ("pre", "in") for e in events if isinstance(e, dict))


def _box_copies(league: str, game_id: str) -> list:
    """The cache files a game's box score may be kept in: the site API's and each other door's (`_espn_json`)."""
    stem = f"espn_{league}_box_{game_id}"
    return [f"{stem}.json"] + [f"{stem}_door{n}.json" for n in range(1, 5)]


def _web_base(league: str) -> str:
    return _base(league).replace(ROOT, WEB_ROOT, 1)


def _has(key: str):
    return lambda d: d if isinstance(d, dict) and d.get(key) is not None else None


def _games(league: str):
    """The scoreboard's own test: the page lists its games, and where it lists any, one of them can be read."""
    good = reads(lambda page: parse_scoreboard(page, league), "events")
    return lambda d: d if good(d) else None


def _rests() -> dict:
    import json
    try:
        return json.loads(_fetch._cache_path(_REST_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _rest(host: str, now: float) -> None:
    import json
    got = _rests()
    got[host] = now + ALT_REST_S
    try:
        _fetch.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _fetch._cache_path(_REST_FILE).write_text(json.dumps(got), encoding="utf-8")
    except OSError:
        pass                                    # resting is a courtesy; a pass that cannot write it asks again


def _espn_json(url: str, cache_name: str, ttl: int, doors: list) -> dict:
    """``url``'s JSON, else the first other door's (``(url, unwrap[, agent])``, ``unwrap`` returning the page in the
    site API's shape or None, ``agent`` the User-Agent asked with), else the last copy; DataUnavailable when none
    answers. A copy still in its time answers with no read at all; a door that refused (401, 403, 429) rests
    ALT_REST_S, the site API's door too; and each door's last answer is noted for the heartbeat (door_status)."""
    import json
    import time
    now, rests = time.time(), _rests()
    # The first door is read by the web door's own test (the same page), as every other door is: a page whose games
    # had gone by another name came back as a night without any, and the board read "offseason" (30 December 2026).
    tries = [(url, cache_name, doors[0][1] if doors else (lambda d: d), DEFAULT_AGENT)] + [
        (d[0], cache_name.replace(".json", f"_door{n}.json"), d[1], d[2] if len(d) > 2 else DEFAULT_AGENT)
        for n, d in enumerate(doors, 1)]

    def shaped(unwrap, page):
        """The page in the site API's shape, or None for one that isn't (every page of ESPN's is a dictionary)."""
        return unwrap(page) if isinstance(page, dict) else None

    def taken(name):
        try:
            return _fetch._cache_path(name).stat().st_mtime
        except OSError:
            return 0.0

    def kept(name, unwrap, fresh):
        path = _fetch._cache_path(name)
        if not path.exists() or (fresh and now - path.stat().st_mtime >= ttl):
            return None
        try:
            return shaped(unwrap, json.loads(path.read_text(encoding="utf-8")))
        except ValueError:
            return None
    # THE NEWEST COPY ANSWERS, whichever door it came through (28 December 2026): a box score read again after its
    # league's corrections may come through another door than the first copy did, and the first copy, still in its
    # month, would have answered before it and put the old number back.
    newest = sorted(tries, key=lambda t: -taken(t[1]))
    for _u, name, unwrap, _a in newest:
        got = kept(name, unwrap, True)
        if got:
            return got
    first = None
    for door, name, unwrap, agent in tries:
        key = _door_key(door, agent)
        if rests.get(key, 0) > now:
            continue
        try:
            got = shaped(unwrap, fetch_json(door, name, ttl=ttl, user_agent=agent, stale_ok=False,
                                            good=lambda page: shaped(unwrap, page) is not None))
        except DataUnavailable as exc:
            first = first or exc
            _seen(key, "shape" if isinstance(exc, NotTheFeed) else getattr(exc, "status", None), now)
            if getattr(exc, "status", None) in (401, 403, 429):
                _rest(key, now)
                rests[key] = now + ALT_REST_S
            continue
        _seen(key, 200 if got else "shape", now)
        if got:
            return got
    for _u, name, unwrap, _a in newest:
        got = kept(name, unwrap, False)
        if got:
            return got
    raise first or DataUnavailable(f"Could not fetch {url}: ESPN refused every door within the last "
                                   f"{ALT_REST_S // 60} minutes")


#: OUR OWN NAME, ASKED TOO (3 December 2026). ESPN's refusals have turned on the User-Agent before: on 8 August it
#: refused "qellys-book/0.1" and answered urllib's own default (tests/test_espn_agent). From 2 December it refuses the
#: default, so each door is also asked under our own name. Neither is a browser's: both say what the client is.
OUR_AGENT = "qellys-book/0.2 (sports data reader)"
_SEEN_FILE = "espn_doors_seen.json"
#: A door's unchanged answer is noted again at most this often (the note is a file every reader shares).
SEEN_EVERY_S = 900


def _door_key(url: str, agent) -> str:
    return url.split("/")[2] + ("" if agent is DEFAULT_AGENT else " as " + str(agent).split("/")[0])


def _seen(key: str, status, now: float) -> None:
    """Note a door's last answer (200, "shape" for a page not as expected, an HTTP status, or None for no answer)."""
    import json
    path = _fetch._cache_path(_SEEN_FILE)
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        got = {}
    was = got.get(key) or {}
    if was.get("status") == status and now - float(was.get("at") or 0) < SEEN_EVERY_S:
        return
    got[key] = {"status": status, "at": round(now)}
    try:
        _fetch.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(got), encoding="utf-8")
    except OSError:
        pass


def door_status(now: float | None = None) -> dict:
    """Each ESPN door's last answer and how long ago, for the heartbeat: ``{door: {"status", "ago_s"}}``."""
    import json
    import time
    now = time.time() if now is None else now
    try:
        got = json.loads(_fetch._cache_path(_SEEN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: {"status": v.get("status"), "ago_s": round(now - float(v.get("at") or now))}
            for k, v in sorted(got.items()) if isinstance(v, dict)}


def load_day(date: str, ttl: int | None = None,
             league: str = "wnba") -> list[dict]:
    """``ttl=None`` lets the date decide — see `fetch_scoreboard`."""
    return parse_scoreboard(fetch_scoreboard(date, ttl=ttl, league=league), league=league)


def ingest_day(conn, date: str, league: str = "wnba",
               scores_only: bool = False) -> dict:
    """Store one date's finals and player logs.

    ``scores_only`` skips the per-game box scores. That is the difference
    between a six-season backfill taking an afternoon and taking a week,
    and final scores alone already unlock team ratings, the margin/total
    variance fits and settlement — everything except prop backtests.
    """
    from .. import db

    result: dict = {"games": 0, "player_logs": 0, "assets": 0, "skipped": []}
    arows: list[dict] = []
    try:
        games = load_day(date, league=league)
    except DataUnavailable as exc:
        result["skipped"].append(f"{league} scoreboard {date}: {exc}")
        return result

    grows, prows = [], []
    # THE NBA'S CLUBS IN THE LEAGUE'S OWN CODES (2026-10-14). The NBA's
    # nightly results moved here from the league's CDN, which spoke GSW,
    # NYK, NOP, SAS, UTA and WAS — the codes its odds, rosters and bets
    # use; ESPN says GS, NY, NO, SA, UTAH and WSH, and a moneyline on the
    # Warriors could never meet a games row filed under "GS". The WNBA's
    # rows are left as they have always been stored.
    club = ((lambda t: _divisions.canonical("nba", t)) if league == "nba" else (lambda t: t))
    from .. import hoopsexhibitions as _exh
    for g in games:
        if g.get("preseason"):
            continue                # never a result, never a player's form
        g = dict(g, home=club(g["home"]), away=club(g["away"]))
        # A LEAGUE'S GAME, BOTH SIDES ITS CLUBS (2026-11-17). ESPN files the
        # WNBA's All-Star Game ("SPO" against "COOP", 129-122) and an
        # exhibition against Nigeria's national team as games of the season,
        # and their box scores counted in every player's averages, form and
        # hit rates. Said, so a club that joins the league before
        # engine/divisions lists it shows up here (engine/hoopsexhibitions
        # removes what was stored before).
        if league in _exh.LEAGUES and not _exh.league_game(league, g["home"], g["away"]):
            result["skipped"].append(f"{league} {g['game_id']} {date}: {g['away']} at {g['home']} is not two "
                                     f"{league.upper()} clubs (an All-Star or exhibition game); not stored")
            continue
        grows.append({
            "sport": league, "season": _season_of(date, league), "period": date,
            "game_id": g["game_id"], "home": g["home"], "away": g["away"],
            "home_score": g["home_score"], "away_score": g["away_score"],
            "spread": 0.0, "total": None, "roof": "indoor",
            "surface": "hardwood", "temp": None, "wind": None, "extra": None,
        })
        if not g["completed"] or scores_only:
            continue                       # nothing to log from an unplayed game
        try:
            # A copy taken before the league finished correcting the day is asked for once more (`copy_is_early`).
            again = {"ttl": 0} if _fetch.copy_is_early(_box_copies(league, g["game_id"]), date) else {}
            summary = fetch_summary(g["game_id"], league=league, **again)
            players = parse_summary(summary)
        except DataUnavailable as exc:
            result["skipped"].append(f"{league} box {g['game_id']}: {exc}")
            continue
        # THE CREW, off the same summary (engine/officials): kept for the
        # day a crew's effect can be measured against the closing total.
        try:
            from .. import officials as _officials
            _officials.store(conn, league, g["game_id"], date, _officials.parse(summary))
        except Exception as exc:                              # noqa: BLE001
            result["skipped"].append(f"{league} officials {g['game_id']}: {exc}")
        # COLLEGE'S SHOT CHART (engine/nba/shots, 2026-11-13): every shot of
        # the final, off the summary in hand, into college's own table. The
        # NBA's are read by the nightly's own pass; college's cost no fetch.
        if league == "cbb":
            try:
                from .. import db as _sdb
                from ..nba import shots as _shots
                rows = _shots.fold_espn(summary, date, str(g["game_id"]), league="cbb")
                _sdb.upsert_cbb_shots(conn, rows or [_shots.empty_row(g["game_id"], date, "cbb")])
                result["shots"] = result.get("shots", 0) + len(rows)
            except Exception as exc:                          # noqa: BLE001
                result["skipped"].append(f"{league} shots {g['game_id']}: {exc}")
        opp = {g["home"]: g["away"], g["away"]: g["home"]}
        # College's sides by ESPN id (`team_key`): the box block's own code
        # can be a small school's that a Division I school shares.
        by_id = {g.get("home_id"): g["home"], g.get("away_id"): g["away"]}
        by_id.pop(None, None)
        by_id.pop("", None)
        for row in players:
            row = dict(row, team=(by_id.get(row.get("team_id")) or club(row["team"])
                                  if league == "cbb" else club(row["team"])))
            # Identity once per player per game, not once per market — the
            # same person appears in this loop for points, rebounds and
            # assists, and an id does not vary between them.
            if row.get("espn_id") or row.get("headshot"):
                arows.append({"sport": league, "player": row["player"],
                              "espn_id": row.get("espn_id", ""),
                              "headshot": row.get("headshot", ""),
                              "seen": date})
            for market, value in row["stats"].items():
                prows.append({
                    "sport": league, "season": _season_of(date, league),
                    "period": date,
                    "game_id": g["game_id"], "player": row["player"],
                    "team": row["team"], "opponent": opp.get(row["team"], ""),
                    "position": row["position"],
                    "home": 1 if row["team"] == g["home"] else 0,
                    "market": market, "value": value,
                })
    result["games"] = db.upsert_games(conn, grows)
    result["player_logs"] = db.upsert_player_logs(conn, prows)
    result["assets"] = db.upsert_player_assets(conn, arows)
    return result


# --- drop-in shims for the shared basketball build ---------------------------
# nba_build calls ``parse_schedule_day(fetch_schedule(), date)``, a shape
# that assumes a single season-wide schedule file. ESPN is per-day, so
# ``fetch_schedule`` has nothing to hand over and the day fetch happens
# inside ``parse_schedule_day``. The odd-looking signature is deliberate:
# it keeps ONE call site in nba_build for both leagues, and a second code
# path for the WNBA board is exactly how the two would drift apart.
def fetch_schedule(ttl: int = 21600) -> dict:
    return {}


def parse_schedule_day(_schedule: dict, date: str,
                       league: str = "wnba") -> list[dict]:
    """One day's games in the shape the shared build expects.

    ``DataUnavailable`` PROPAGATES. The first cut caught it and returned
    ``[]`` — the same value an honestly empty day returns — so on this
    path a dead feed was indistinguishable from a quiet Monday. The
    build's "unreachable" branch could never fire, and worse, its
    offseason lookback counted every dark day as *looked at and empty*:
    ten fetch failures in a row published "offseason" about a league in
    mid-season, on the strength of our own network being down. Every
    caller already handles the exception (the build says "unreachable",
    the lookback counts it as not-looked), so swallowing it here only
    destroyed the information they needed.
    """
    games = load_day(date, league=league)
    # THE STATE TRAVELS. This mapping listed six fields and dropped the
    # rest, so even once `parse_scoreboard` knew a game was live the
    # board never heard about it — the reason has to reach the page, not
    # merely exist upstream of it.
    return [{"game_id": g["game_id"], "home": g["home"], "away": g["away"],
             "home_name": g.get("home_name", ""),
             "away_name": g.get("away_name", ""),
             "kickoff": g.get("kickoff", ""),
             # College's reads (`parse_scoreboard`): ids, poll ranks,
             # conferences, the identity a card draws, the neutral floor.
             "home_id": g.get("home_id", ""), "away_id": g.get("away_id", ""),
             "home_rank": g.get("home_rank"), "away_rank": g.get("away_rank"),
             "home_conf": g.get("home_conf", ""), "away_conf": g.get("away_conf", ""),
             "home_info": g.get("home_info") or {}, "away_info": g.get("away_info") or {},
             "neutral": bool(g.get("neutral")),
             # Where it is played (14 December 2026): a neutral floor's card names it (nba_build `venue`).
             "venue": dict(g.get("venue") or {}),
             "conference_game": bool(g.get("conference_game")),
             "broadcast": g.get("broadcast", ""),
             "home_score": g["home_score"], "away_score": g["away_score"],
             "live_home_score": g.get("live_home_score"),
             "live_away_score": g.get("live_away_score"),
             "state": g.get("state", "scheduled"),
             "period": g.get("period"), "clock": g.get("clock", ""),
             "completed": g.get("completed", False),
             # ESPN's season type, carried so the build can drop the
             # preseason before anything is priced (as the CDN rows did).
             "preseason": bool(g.get("preseason"))}
            for g in games]
