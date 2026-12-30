"""nflverse injury-report adapter.

Feeds the engine's injury module with real weekly injury reports:
  * primarily, the **own-player hold** — props on players listed
    Questionable/Doubtful/Out are suppressed by the rules engine;
  * secondarily, knock-on matchup effects (an opposing DT or tackle ruled out
    shifts run/pass projections).

Like weekly stats, nflverse injuries live in GitHub *release* assets, which some
egress policies block. The loader falls back to a local CSV at
``data/cache/injuries_<season>.csv`` — export it once with nfl_data_py.

A caveat worth stating: the injury report carries only a player's position, not
depth-chart or coverage detail. So knock-on effects treat a ruled-out starter at
a position generically — distinguishing an *elite* CB from a depth CB, or LT
from RT, needs a depth-chart / player-grades source (a later phase). The
own-player hold, which is the most important rule, needs none of that.

TWO SOURCES SINCE 2026-09-07, and the reason is a roster move. The
weekly report is the club's filed designation for the game: Questionable,
Doubtful, Out. It is filed Wednesday to Friday, nflverse republishes it
on its own schedule, and this box re-downloads it twice a day. It does
NOT list a man placed on injured reserve — he is off the active roster
and files nothing — and it cannot list a Saturday move at all. Ethan,
2026-09-07: "RB2 Isiah Pacheco is now out till October 11th ... make
sure we are adjusting if needed and reading this data and adjusting
everything live." The site had been reading that news since August —
ESPN's keyless current-status board feeds the injuries page and the
news tape — but nothing carried it to the model. `live_injuries` turns
that board into the same `Injury` objects, `merge_injuries` lays it over
the weekly report (a man on both keeps the more severe designation), and
`attach_injuries_to_slate` takes the merged list. The live board is
cache-served inside `espninjuries.INJURY_TTL`, so the model is at most
ten minutes plus one build behind ESPN.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .fetch import (fetch_csv, load_local_csv, CACHE_DIR, DataUnavailable, has_columns,
                    release_unavailable)
from .nflverse import _s  # shared "first non-empty key" helper
from ..models import Injury


def _injuries_urls(season: int) -> list[str]:
    base = "https://github.com/nflverse/nflverse-data/releases/download"
    return [
        f"{base}/injuries/injuries_{season}.csv",
        f"{base}/injuries/injuries_{season}.csv.gz",
    ]


# nflverse report_status -> engine status.
STATUS_MAP = {
    "out": "OUT",
    "doubtful": "DOUBTFUL",
    "questionable": "QUESTIONABLE",
    "injured reserve": "IR",
    "ir": "IR",
}

# Position -> engine "role" for knock-on effects (see module docstring caveat).
# Only positions the injury engine reasons about are mapped; others pass through
# lowercased and simply won't trigger a knock-on rule.
POSITION_ROLE = {
    "T": "OT", "OT": "OT", "LT": "LT", "RT": "OT",
    "DT": "dt", "NT": "nt",
    "CB": "cb1", "DB": "cb1",
}


#: The columns the report is nothing without: with none of these three names for the status it lists nobody as out.
REPORT_NEEDS = has_columns(("full_name", "player_name", "player_display_name"), ("team", "recent_team"), "week",
                           ("report_status", "game_status", "status"))


def load_injuries(season: int) -> list[dict]:
    """Weekly injury reports for a season, from release URLs or a local CSV."""
    local = CACHE_DIR / f"injuries_{season}.csv"
    # No exists() short-circuit — the worst place of all for the freeze
    # test_roster_freshness documents: injury reports change DAILY in
    # season, and a file cached in Week 1 would apply Week 1's OUT list
    # to every board for the rest of the year. fetch_csv's TTL decides.
    last_err = None
    for url in _injuries_urls(season):
        try:
            return fetch_csv(url, f"injuries_{season}.csv", good=REPORT_NEEDS)
        except DataUnavailable as exc:
            last_err = exc
    raise release_unavailable(
        "injury reports", season, local,
        f"nfl.import_injuries([{season}]).to_csv('{local}', index=False)",
        _injuries_urls(season), last_err)


def _map_status(raw: str) -> str:
    return STATUS_MAP.get(raw.strip().lower(), "")


def injuries_for_week(rows: list[dict], week: int) -> list[Injury]:
    """Parse the feed into engine Injury objects for one week.

    Rows with no actionable game status (blank report_status) are skipped — they
    are practice-report noise, not game designations.
    """
    out: list[Injury] = []
    for r in rows:
        if _s(r, "week", default="") != str(week):
            continue
        status = _map_status(_s(r, "report_status", "game_status", "status"))
        if not status:
            continue
        player = _s(r, "full_name", "player_name", "player_display_name")
        if not player:
            continue
        position = _s(r, "position", default="").upper()
        out.append(Injury(
            player=player,
            team=_s(r, "team", "recent_team"),
            position=position,
            role=POSITION_ROLE.get(position, position.lower()),
            status=status,
        ))
    return out


@dataclass
class InjuryAttachResult:
    total: int = 0
    holds: list[str] = field(default_factory=list)   # props suppressed by own injury
    by_status: dict = field(default_factory=dict)
    #: How many designations each source contributed, and how many the
    #: live board added that the weekly report did not have — the number
    #: that says whether the second source is doing anything.
    weekly: int = 0
    live: int = 0
    live_added: int = 0
    #: Set when the weekly report could not be fetched and the live board
    #: carried the slate alone. None when the weekly report was read.
    weekly_error: str | None = None
    #: (team, player, was) for each man active after his club's inactives (step ACA).
    cleared: list = field(default_factory=list)


# --- the live board -----------------------------------------------------------

# ESPN status -> engine status. The exact strings the NFL board uses; the
# substring rules in `_map_live_status` catch the reserve lists ESPN
# spells several ways. "Day-To-Day" is deliberately unmapped: on the NFL
# board it is a practice note, not a game designation, and holding every
# prop on it would empty the board every Wednesday.
LIVE_STATUS_MAP = {
    "out": "OUT",
    "doubtful": "DOUBTFUL",
    "questionable": "QUESTIONABLE",
    "injured reserve": "IR",
}

#: A Questionable or Doubtful designation is a statement about ONE game.
#: The feed keeps re-filing a current one, so a row older than this is
#: last week's and is dropped. OUT and IR are standing statuses — a man
#: on reserve stays listed, correctly, for as long as he is on it.
#:
#: SEVEN DAYS IS THE FALLBACK, NOT THE RULE. The first build with the
#: live board (2026-09-07, a Monday) held 66 props, 56 of them on
#: Questionable — Friday's designations for games played Sunday, three
#: days old and inside any flat window, on men who had played. A
#: designation is stale the moment its game has been played, so the
#: build hands `live_injuries` the slate's own week: a Questionable filed
#: before this team's game week began (`WEEK_LEAD_DAYS` before its
#: kickoff date) is last week's and is dropped. See `week_starts`.
LIVE_DESIGNATION_DAYS = 7
#: Clubs file practice reports from Wednesday and designations on Friday
#: for a Sunday game; five days before kickoff is the Tuesday, the first
#: day a filing can be about THIS game.
WEEK_LEAD_DAYS = 5

#: Which designation wins when the weekly report and the live board both
#: list a man. The hold is conservative by design: it lifts when
#: inactives confirm, not when one feed sounds cheerier than the other.
SEVERITY = {"IR": 3, "OUT": 3, "DOUBTFUL": 2, "QUESTIONABLE": 1}


def _map_live_status(raw) -> str:
    k = (raw or "").strip().lower()
    if k in LIVE_STATUS_MAP:
        return LIVE_STATUS_MAP[k]
    if "reserve" in k or "unable to perform" in k or "non-football" in k:
        return "IR"
    if "suspen" in k:
        return "OUT"
    return ""


def week_starts(slate) -> dict[str, float]:
    """For every team on the slate, the epoch second its game week began:
    `WEEK_LEAD_DAYS` before the date of its game. A game with no date
    contributes nothing, and a team not on the slate has no props to
    hold, so it needs no answer."""
    import datetime as _dt
    out: dict[str, float] = {}
    for g in getattr(slate, "games", None) or []:
        try:
            d = _dt.date.fromisoformat(str(getattr(g, "date", "") or "")[:10])
        except ValueError:
            continue
        start = _dt.datetime.combine(d - _dt.timedelta(days=WEEK_LEAD_DAYS),
                                     _dt.time.min, tzinfo=_dt.timezone.utc).timestamp()
        for team in (g.home, g.away):
            out[team] = start
    return out


def live_injuries(rows: list[dict], now: float | None = None,
                  since: dict[str, float] | None = None,
                  team_key=None) -> list[Injury]:
    """ESPN's NFL board (`espninjuries.parse_injuries` rows) as engine
    `Injury` objects, keyed the way the slate keys teams.

    Newest filing per player, return notices unmapped, team names folded
    to the slate's abbreviations (a team the table cannot key is dropped
    rather than guessed), game-week designations aged out, and an undated
    Questionable dropped outright — with no date it can never age out,
    which is the standing-claim trap the injuries page already closes for
    return notices.

    ``since`` is `week_starts(slate)`: a Questionable or Doubtful filed
    before its team's week began is about a game already played and is
    dropped. A team missing from it falls back to the flat
    `LIVE_DESIGNATION_DAYS` window.

    ``team_key`` maps ESPN's team name to the slate's key — the NFL's
    abbreviation table by default; college passes its school resolver
    (load_cfb_injuries).
    """
    from .espninjuries import current_rows, drop_old_designations, _parse_iso_ts
    from .oddsapi import TEAM_ABBR
    team_key = team_key or TEAM_ABBR.get
    cutoff = (now if now is not None else time.time()) - LIVE_DESIGNATION_DAYS * 86400
    since = since or {}
    out: list[Injury] = []
    # A row past a year is one the feed never retired (espninjuries.DESIGNATION_MAX_DAYS: college's 2020 "Out").
    for r in drop_old_designations(current_rows(rows), now=now):
        # A cleared-to-play notice carries status "Active", which maps
        # to nothing below — the page's `is_return` test is not needed
        # here, and a second guard doing the same job would be one more
        # rule announced in prose and enforced in two places.
        status = _map_live_status(r.get("status"))
        if not status:
            continue
        team = team_key(r.get("team") or "")
        if not team:
            continue
        if status in ("QUESTIONABLE", "DOUBTFUL"):
            stamp = _parse_iso_ts(r.get("date"))
            if stamp is None or stamp < since.get(team, cutoff):
                continue
        position = (r.get("pos") or "").upper()
        out.append(Injury(player=r.get("player") or "", team=team,
                          position=position,
                          role=POSITION_ROLE.get(position, position.lower()),
                          status=status))
    return [i for i in out if i.player]


def load_cfb_injuries(games: list[dict], lookup: dict, note: dict | None = None) -> list[Injury]:
    """ESPN's college-football injury board as `Injury` objects keyed the way
    the college board keys schools (cfbdata.resolve_team), aged against each
    school's game week. College had the feed (espninjuries.LEAGUES["cfb"],
    drawn on the Injuries page) and its build never read it — Ethan,
    2026-09-26: "every single issue we ran into ... make sure every single
    thing is done for college football".

    THE SCHOOLS' OWN FILINGS LAID OVER IT (decision 20, step ADB): each
    school's newest conference availability report for its game, from the
    box's cache, by the rule in engine/sources/cfbavail. ``note``, when
    given, is filled with what the filings did. Raises what ESPN's fetch
    raises only when no school has filed either."""
    import datetime as _dt
    from .espninjuries import fetch_injuries, parse_injuries
    from .cfbdata import resolve_team
    from . import cfbavail
    since: dict[str, float] = {}
    for g in games or []:
        try:
            d = _dt.date.fromisoformat(str(g.get("date") or "")[:10])
        except ValueError:
            continue
        start = _dt.datetime.combine(d - _dt.timedelta(days=WEEK_LEAD_DAYS), _dt.time.min,
                                     tzinfo=_dt.timezone.utc).timestamp()
        for t in (g.get("home"), g.get("away")):
            if t:
                since[t] = start
    def key(name):
        return resolve_team(name, lookup)
    filed = cfbavail.filed_for(games, lookup) if cfbavail.on() else []
    try:
        rows = parse_injuries(fetch_injuries("cfb"))
    except Exception:                                        # noqa: BLE001
        if not filed:
            raise
        rows = []
    board = live_injuries(rows, since=since, team_key=key)
    merged, said = cfbavail.overlay(board, cfbavail.espn_dates(rows, key), filed)
    if note is not None:
        # Whose game-day report is in (step ADF): every school that filed for its game owes one, and its newest
        # filing is it once that filing is the game-day report.
        note.update(said, espn=len(board), espn_read=bool(rows), due=sorted({r["team"] for r in filed}),
                    final=sorted({r["team"] for r in filed if r.get("final")}))
    return merged


def status_by_player(injuries: list[Injury]) -> dict:
    """{(team, normalised name): status} for stamping priced rows."""
    from .oddsapi import normalize_name
    return {(i.team, normalize_name(i.player)): i.status for i in injuries or [] if i.player}


def load_live_injuries(slate=None) -> list[Injury]:
    """Fetch (cache-served inside `espninjuries.INJURY_TTL`) and parse the
    live NFL board, aged against ``slate``'s game week when one is given.
    Raises whatever the fetch raises when there is no cache to fall back
    on; the caller decides what a missing live board costs, and for the
    build it costs a note, never the board."""
    from .espninjuries import fetch_injuries, parse_injuries
    return live_injuries(parse_injuries(fetch_injuries("nfl")),
                         since=week_starts(slate) if slate is not None else None)


def merge_injuries(weekly: list[Injury], live: list[Injury]) -> tuple[list[Injury], int]:
    """The weekly report with the live board laid over it: one row per
    (team, player); a man on both keeps the more severe designation, on
    the weekly row (whose role the depth charts may already have refined).
    Returns ``(merged, added)`` where ``added`` counts rows only the live
    board had."""
    from .oddsapi import normalize_name
    by: dict[tuple[str, str], Injury] = {}
    for inj in weekly:
        by[(inj.team, normalize_name(inj.player))] = inj
    # A CLUB THAT HAS FILED ITS GAME DESIGNATIONS HAS SAID WHO IS
    # QUESTIONABLE (2026-11-14). ESPN's board keeps a designation after the
    # club drops it: on the morning of the Commanders–Giants game it still
    # had Skattebo and McCarthy questionable, where the Giants' final report
    # listed only Malik Harrison (Ethan's own report caught it: "Treat
    # ESPN's widget as stale"). So once a club's weekly report carries a
    # game designation, the live board's questionable or doubtful tag on a
    # man the club did not list is dropped. Its OUT and reserve moves still
    # land — those are what the live board is for.
    filed = {inj.team for inj in weekly if inj.status in ("OUT", "DOUBTFUL", "QUESTIONABLE")}
    added = 0
    for inj in live:
        key = (inj.team, normalize_name(inj.player))
        prev = by.get(key)
        if prev is None:
            if inj.team in filed and inj.status in ("QUESTIONABLE", "DOUBTFUL"):
                continue
            by[key] = inj
            added += 1
        elif SEVERITY.get(inj.status, 0) > SEVERITY.get(prev.status, 0):
            prev.status = inj.status
    return list(by.values()), added


def _spell_like_slate(injuries: list[Injury], slate) -> None:
    """The hold compares names exactly (`injuries.player_injury_status`),
    and the weekly report and the slate spell names from the same nflverse
    universe, so that was always safe. A live-board row is spelled ESPN's
    way; where a prop on the slate normalises to the same man on the same
    team, the row takes the slate's spelling so the hold can see it."""
    from .oddsapi import normalize_name
    want = {(p.team, normalize_name(p.player)): p.player for p in slate.props}
    for inj in injuries:
        hit = want.get((inj.team, normalize_name(inj.player)))
        if hit and hit != inj.player:
            inj.player = hit


# --- ACTIVE AFTER THE INACTIVES (step ACA, 22 November 2026) ----------------------------------------------------
#: Ethan, the Sunday: "clearly that information is being conveyed and we're not reporting it. So we need to be having
#: that information on hand and using that data to our advantage." ESPN's board files each club's game-day
#: inactives as "Out" with the note "inactive" within minutes (the Ravens' seven at 11:32 AM ET on 22 November, two
#: minutes after the lists came out), and keeps a questionable man who is active at "Questionable" until kickoff:
#: Baker Mayfield still read "Questionable" on the board after his game's injury list had dropped him, and the hold
#: on a questionable man's own props (engine/injuries.CONCERN_STATUSES) kept every one of his props off the board
#: through his game. Once a club's list is on the board for its game (at least INACTIVES_MIN rows filed as inactive
#: since INACTIVES_LEAD_S before kickoff), every man it still lists questionable, doubtful or a game-time decision
#: who is not on it is active: his own props are priced, and no teammate is priced as if he sat. NFL only (college
#: posts no list). Off without a deploy: ``sudo ./deploy/setenv.sh QB_ACTIVE_AFTER_INACTIVES off``.
INACTIVES_LEAD_S = 100 * 60
INACTIVES_MIN = 3
INACTIVES_ENV = "QB_ACTIVE_AFTER_INACTIVES"
_INACTIVE = re.compile(r"^\s*inactive\.?\s*$|\b(?:is|was|been|declared|listed as) inactive\b", re.I)


def inactives_posted(rows, games, team_key=None, now: float | None = None) -> dict:
    """{team: {normalized names}} for each slate team whose game-day inactives list is on ESPN's board (``rows``:
    espninjuries.parse_injuries rows) for its game in ``games`` (the slate's): its kickoff less than
    INACTIVES_LEAD_S away (or under way), at least INACTIVES_MIN rows filed as inactive since then."""
    import os
    if str(os.environ.get(INACTIVES_ENV, "on")).strip().lower() in ("off", "0", "false", "no"):
        return {}
    from .espninjuries import _parse_iso_ts
    from .oddsapi import TEAM_ABBR, normalize_name
    from ..gameparlays import game_start
    team_key = team_key or TEAM_ABBR.get
    now = time.time() if now is None else now
    windows: dict = {}
    for g in games or []:
        start = game_start({"kickoff": getattr(g, "kickoff", "") or "", "date": getattr(g, "date", "") or ""})
        if start is None:
            continue
        t0 = start.timestamp()
        if t0 - INACTIVES_LEAD_S <= now <= t0 + 5 * 3600:
            for team in (getattr(g, "home", ""), getattr(g, "away", "")):
                windows[team] = (t0 - INACTIVES_LEAD_S, t0 + 5 * 3600)
    names: dict = {}
    for r in rows or []:
        if str(r.get("status") or "").strip().lower() != "out" or not _INACTIVE.search(str(r.get("comment") or "")):
            continue
        team = team_key(r.get("team") or "")
        win = windows.get(team)
        stamp = _parse_iso_ts(r.get("date"))
        if win and stamp is not None and win[0] <= stamp <= win[1]:
            names.setdefault(team, set()).add(normalize_name(r.get("player") or ""))
    return {t: v for t, v in names.items() if len(v) >= INACTIVES_MIN}


def active_filings(rows, games, team_key=None, now: float | None = None) -> dict:
    """{team: {normalized names}}: the men ESPN's board files "Active" inside their game's inactives window (since
    INACTIVES_LEAD_S before its kickoff). The board does this one man at a time and not for every club (on 22
    November: "Mayfield (foot/thumb) is listed as active Sunday at Detroit" at 11:36 AM ET, with no Buccaneers
    inactives on the board), so it clears a man by himself, whether or not his club's list is there."""
    import os
    if str(os.environ.get(INACTIVES_ENV, "on")).strip().lower() in ("off", "0", "false", "no"):
        return {}
    from .espninjuries import _parse_iso_ts
    from .oddsapi import TEAM_ABBR, normalize_name
    from ..gameparlays import game_start
    team_key = team_key or TEAM_ABBR.get
    now = time.time() if now is None else now
    windows: dict = {}
    for g in games or []:
        start = game_start({"kickoff": getattr(g, "kickoff", "") or "", "date": getattr(g, "date", "") or ""})
        if start is None:
            continue
        t0 = start.timestamp()
        if t0 - INACTIVES_LEAD_S <= now <= t0 + 5 * 3600:
            for team in (getattr(g, "home", ""), getattr(g, "away", "")):
                windows[team] = (t0 - INACTIVES_LEAD_S, t0 + 5 * 3600)
    out: dict = {}
    for r in rows or []:
        if str(r.get("status") or "").strip().lower() != "active":
            continue
        team = team_key(r.get("team") or "")
        win = windows.get(team)
        stamp = _parse_iso_ts(r.get("date"))
        if win and stamp is not None and win[0] <= stamp <= win[1]:
            out.setdefault(team, set()).add(normalize_name(r.get("player") or ""))
    return out


def clear_the_active(injuries: list, posted: dict, active: dict | None = None) -> list:
    """Each injury listed questionable, doubtful or a game-time decision is ACTIVE (its old status kept as
    ``cleared``) when ESPN filed him "Active" in his game's window (``active``), or when his club's inactives are
    posted (``posted``) and he is not on the list. Returns the cleared."""
    from .oddsapi import normalize_name
    out = []
    for inj in injuries or []:
        if getattr(inj, "status", "") not in ("QUESTIONABLE", "DOUBTFUL", "GTD"):
            continue
        team, who = getattr(inj, "team", ""), normalize_name(getattr(inj, "player", ""))
        names = (posted or {}).get(team)
        if who in ((active or {}).get(team) or set()) or (names is not None and who not in names):
            inj.cleared = inj.status
            inj.status = "ACTIVE"
            out.append(inj)
    return out


def attach_injuries_to_slate(slate, season: int, week: int,
                             live: list[Injury] | None = None, inactives: dict | None = None,
                             active: dict | None = None) -> InjuryAttachResult:
    """Populate each game's injuries from the real feed and report which of the
    slate's prop players are themselves dinged (and will be held).

    ``live`` is the live board (`live_injuries`), merged over the weekly
    report when given. With a live board in hand a weekly report that
    cannot be fetched — nflverse's file is a 404 until it publishes a
    season's first week — no longer empties the slate: the live board
    carries it alone and `weekly_error` says so. With no live board the
    weekly failure raises as it always did.
    """
    weekly_error = None
    try:
        rows = load_injuries(season)
        week_injuries = injuries_for_week(rows, week)
    except DataUnavailable as exc:
        if live is None:
            raise
        week_injuries, weekly_error = [], str(exc)
    n_weekly = len(week_injuries)
    week_injuries, added = merge_injuries(week_injuries, live or [])
    if live:
        _spell_like_slate(week_injuries, slate)
    # Active after the inactives (step ACA): a club's list posted, a man still listed and not on it plays.
    cleared = clear_the_active(week_injuries, inactives or {}, active or {})

    by_team: dict[str, list[Injury]] = {}
    for inj in week_injuries:
        by_team.setdefault(inj.team, []).append(inj)

    for g in slate.games:
        g.injuries = by_team.get(g.home, []) + by_team.get(g.away, [])

    # Which prop players carry an injury designation of their own?
    from ..injuries import player_injury_status
    result = InjuryAttachResult(total=len(week_injuries), weekly=n_weekly,
                                live=len(live or []), live_added=added,
                                weekly_error=weekly_error)
    result.cleared = [(i.team, i.player, i.cleared) for i in cleared]
    for inj in week_injuries:
        result.by_status[inj.status] = result.by_status.get(inj.status, 0) + 1
    for prop in slate.props:
        game = next((g for g in slate.games
                     if prop.team in (g.home, g.away)
                     and prop.opponent in (g.home, g.away)), None)
        if game and player_injury_status(prop, game.injuries):
            result.holds.append(prop.player)
    return result
