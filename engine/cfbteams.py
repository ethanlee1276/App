"""The persisted CFB team map — the one thing between college football
and closing-line value.

THE GAP THIS CLOSES (docs/IDEAS.md, 2026-08-25). The nightly closing-odds
harvest is journal-driven: any night MLB or NFL bets journal, their
closes are harvested and CLV accrues. CFB was the deliberate exception,
and the blocker was never the API — it was a NAME. The odds-history
parsers key every price through ``SPORT_CONFIG[sport]["teams"]``, which
maps the book's spelling of a team ("Ohio State Buckeyes") to the
canonical abbreviation the journal stores. CFB's map is built at RUN
TIME inside cfb_build from the ESPN feed, because 134 schools across
conferences that reshuffle every other year is exactly the table that
rots the moment it is hardcoded. In memory during a build, gone
afterwards — so a harvest stored school names no settle pass could join
to a bet.

WHY A FILE AND NOT A CONSTANT. The map is still never hand-written. It
is HARVESTED FROM OUR OWN BUILDS: every cfb_build resolves the book's
names against the live ESPN feed to price its board, and this module
writes those resolutions down as it goes. The table therefore describes
the schools the books actually quoted us, accumulates across the season
as more teams appear, and self-corrects when a school is renamed —
because the next build that prices that game overwrites the entry.

ACCUMULATE, NEVER REPLACE. One Tuesday slate is a dozen games; the
season is 134 schools. A build writes what it learned ON TOP of what is
already stored, so the map grows monotonically instead of shrinking to
whatever was playing that night — which would make a harvest's coverage
depend on the day it happened to run.
"""

from __future__ import annotations

import json
import os

from . import feedstate as _feedstate

#: Beside the other feed state. Relative, like every feedstate path —
#: builds run from the repo root.
STATE_PATH = _feedstate.path("cfb_teams.json")

#: A book's team string longer than this is not a team string.
MAX_NAME = 80

#: The OTHER college naming problem, in its own file beside this one.
#: History comes off the sportsdataverse mirror keyed by ESPN's numeric
#: team id; the live board keys teams by abbreviation. When the teams
#: feed is unreachable — and a standard egress policy refuses it — the
#: backfill lands under ``espn:61`` and cannot join the ``UGA`` the
#: board prices, so four seasons of measured usage sit next to a board
#: that cannot see them. A build that DOES have the teams feed knows
#: both halves; this writes that down once so every later backfill keys
#: correctly from the start, and `engine.ingest.remap_cfb_team_keys`
#: rewrites what already landed.
IDS_PATH = _feedstate.path("cfb_ids.json")


#: A SCHOOL'S OTHER CODE, by the one its name, logo and roster are kept under (ESPN's own list of teams). ESPN's
#: scoreboard and play files spell these three another way and the stored games hold both: on 30 December 2026 the
#: Standings had Buffalo twice, 8-3 and 2-1, for a 9-4 season, and the race page printed "BUFF" and "AFA" for a name.
OTHER_CODES = {"BUFF": "BUF", "AFA": "AF", "ALB": "UALB"}


def site_code(code: str) -> str:
    """The one code this site keeps a school under."""
    return OTHER_CODES.get(code, code)


def load(path: str | None = None) -> dict:
    """``{book's spelling: canonical abbreviation}``, or ``{}``.

    Never raises. A missing or corrupt file means the harvest keys teams
    exactly as it did before this module existed — degraded, not broken,
    which is the only acceptable failure for a file that sits in the
    path of a nightly job.
    """
    try:
        with open(path or STATE_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.get("teams", {}).items()
            if k and v and len(str(k)) <= MAX_NAME}


def remember(pairs: dict, path: str | None = None) -> int:
    """Merge ``{book spelling: canonical}`` into the stored map.

    Returns the number of NEW names learned (0 when the build only saw
    schools already known, which is the common case late in a season).
    Never raises into a build: telemetry that can break a betting board
    is worse than telemetry that misses a night.
    """
    path = path or STATE_PATH
    clean = {str(k).strip(): str(v).strip() for k, v in (pairs or {}).items()
             if k and v and len(str(k).strip()) <= MAX_NAME}
    if not clean:
        return 0
    try:
        current = load(path)
        fresh = {k: v for k, v in clean.items() if current.get(k) != v}
        if not fresh:
            return 0
        current.update(clean)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"teams": dict(sorted(current.items()))}, fh, indent=2)
        os.replace(tmp, path)      # atomic: a torn map is worse than none
        return len(fresh)
    except OSError:
        return 0


def load_ids(path: str | None = None) -> dict:
    """``{ESPN team id: canonical abbreviation}``, or ``{}``.

    Never raises, for the same reason `load` does not: this sits in a
    nightly's path and a missing file means "key history the way it was
    keyed before", not "stop".
    """
    try:
        with open(path or IDS_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in (data.get("ids") or {}).items()
            if str(k).strip() and str(v).strip()}


def remember_ids(pairs: dict, path: str | None = None) -> int:
    """Merge ``{ESPN team id: abbreviation}`` into the stored map.

    Accumulates like `remember` and for the same reason: one build sees
    the teams that were playing, and a map that shrank to a Tuesday
    slate would make a backfill's keying depend on the night it ran.
    """
    path = path or IDS_PATH
    clean = {str(k).strip(): str(v).strip() for k, v in (pairs or {}).items()
             if str(k).strip() and str(v).strip()}
    if not clean:
        return 0
    try:
        current = load_ids(path)
        fresh = {k: v for k, v in clean.items() if current.get(k) != v}
        # ONE ABBREVIATION, ONE SCHOOL (2026-11-16). "OSU" was Ohio State
        # Newark's id here for weeks (cfbdata.parse_teams kept the feed's
        # later row); a build that gives it to Ohio State's id retires the
        # old pair, or a Newark row would still be keyed as the Buckeyes.
        claimed = {v: k for k, v in clean.items()}
        stale = [k for k, v in current.items() if k not in clean and claimed.get(v, k) != k]
        if not fresh and not stale:
            return 0
        for k in stale:
            current.pop(k, None)
        current.update(clean)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"ids": dict(sorted(current.items()))}, fh, indent=2)
        os.replace(tmp, path)      # atomic: a torn map is worse than none
        return len(fresh)
    except OSError:
        return 0
