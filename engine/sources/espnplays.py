"""Live football drives from ESPN's game summary.

    https://site.api.espn.com/apis/site/v2/sports/football/{league}/summary?event={id}

WRITTEN AGAINST A PAYLOAD THAT WAS LOOKED AT FIRST. `espnprobe.py` ran on
the droplet on 2026-09-05 during a live college game (event 401856664,
state "in") and printed the structure — key names, types, lengths, the
values of numbers and booleans, never a play's text. This module reads
exactly the keys it reported and nothing it did not:

    drives: {current: <drive>, previous: [<drive>, ...]}
    drive:  id, team{abbreviation, displayName, id, ...}, offensivePlays,
            yards, start{period{number}, yardLine, text},
            timeElapsed{displayValue}, plays[...], description
    play:   id, sequenceNumber, period{number}, clock{displayValue},
            start{down, distance, yardLine, yardsToEndzone, team},
            end{...}, statYardage, type{text, abbreviation, id},
            scoringPlay, isTurnover, isPenalty, awayScore, homeScore,
            text, wallclock, modified

Top-level `plays` and `scoringPlays` were ABSENT on that live game, so
the drives block is the only football source and this reads no other.

BASKETBALL WAS SEEN ON A FINISHED GAME, NOT A LIVE ONE. Four WNBA probes
ran between games (2026-09-04, 2026-09-05 three times) and showed no
`plays`; `--prefer post --date` then read the Aug 30 final, event
401857186, and printed the shape a basketball summary keeps:

    plays: [<play>, ...]                       # 392 on a finished game
    play:  id, sequenceNumber, period{number, displayValue},
           clock{displayValue}, team{id}, participants[{athlete{id}}],
           type{id, text}, scoringPlay, shootingPlay, scoreValue,
           pointsAttempted, awayScore, homeScore, coordinate{x, y},
           wallclock, text, shortDescription

No `drives`, no `scoringPlays`; `header` and `boxscore{players, teams}`
alongside. A basketball play names its team and its players BY ID ONLY,
so the row's `team` and `player` are looked up rather than read: the
team through the scoreboard's competitor ids (the same `team.id` that
`cfbdata._team_key` falls back on), the player through
`boxscore.players[].statistics[].athletes[].athlete{id, displayName}`,
which is the exact read `espnhoops.parse_summary` has built the NBA and
WNBA boards from for weeks. Whether a LIVE payload carries the same
`plays` block is the one thing a finished game cannot show; the first
in-progress probe is the confirmation, and a payload without it yields
no plays and says so.

TWO THINGS THE PROBE SHOWED THAT DECIDE THE CODE BELOW. First,
`drives.current` and the single entry in `drives.previous` were
byte-for-byte the same shape and size — the same drive — so `previous`
evidently carries every drive so far INCLUDING the one in progress, and
concatenating the two would print the current drive twice. Plays are
de-duplicated by their own `id`, which is correct under either reading.
Second, a drive's `team` dict carries the same fields the scoreboard's
competitor `team` does, so `livescores._side_key` resolves it into the
board's own vocabulary and a play's team label matches the card's
`home`/`away` by construction rather than by luck.

WHAT IS NEVER READ. A play's `text` (and basketball's
`shortDescription`) and a drive's `description` are ESPN's written
account of the game. `espnprobe` reported them as `str(110)`, `str(64)`,
`str(9)` and `str(23)` on purpose, and this module composes every row
from the numbers beside them — down, distance, yard line, yards gained,
the type label, the score, the points a shot was worth — the same
position `engine/mlb/sources/pbp.recent_plays` takes with MLB's
`description`, and the injuries page's news section before it.

ONE THING IS READ OUT OF THAT PROSE AND IT IS NOT PROSE: WHO WAS ON THE
PLAY. Ethan, 2026-09-10: "Ok dont use there exact sentence then. We can
still use that idea tho too push free information the public can view."
A football play carries no athlete id — the probe found `teamParticipants`
keyed by TEAM and nothing finer — so the only field linking a play to a
person is the sentence, and a play-by-play that cannot say who caught the
ball is not one.

`_football_players` closes that gap without taking any expression: it
matches the sentence against the BOX SCORE'S OWN ROSTER and keeps the
names it recognises. Nothing is parsed out of the prose and nothing is
stored from it — the input is a closed list of people already in this
payload as structured athlete records, the output is which of them the
play mentions, and the sentence is discarded in the same breath. A name
is a fact about the game and free to anyone; the paragraph is ESPN's
writing and stays theirs. The row's wording is the site's own.

NFL IS INFERRED, NOT YET SEEN. The NFL probe ran pre-game and showed no
drives (correct for a game that has not kicked off). It is the same
`sports/football` API one segment over, so this module serves both — and
the first live NFL game is the confirmation. A payload with no `drives`
yields no plays and says so, rather than an empty strip that reads as
"nothing has happened yet".
"""

from __future__ import annotations

import functools
import json
import re

from .fetch import DEFAULT_AGENT, fetch_espn_text, fetch_text
from .livescores import ESPN_SCOREBOARD, _side_key, endzone_to_yard_line

#: One segment different from the scoreboard, per league.
ESPN_SUMMARY = {lg: url[:-len("scoreboard")] + "summary"
                for lg, url in ESPN_SCOREBOARD.items()}

#: The leagues whose summary carries `drives`.
FOOTBALL = ("nfl", "cfb")

#: The leagues whose summary carries a top-level `plays` list — seen on
#: a finished WNBA game (event 401857186). NBA is the same
#: `sports/basketball` API one segment over, exactly as NFL is to CFB,
#: and is served on the same inference: confirmed by its first live game.
HOOPS = ("nba", "wnba", "cbb")

#: Hockey: the same `sports/{sport}/{league}/summary` family, read with
#: the basketball reader (a top-level `plays` list, each play naming its
#: period, clock, team, participants, type and the score after it). Ethan,
#: 2026-10-04: "Nhl play by plays are not working" — the league had no
#: source at all and every live card said so. The shape is ESPN's shared
#: summary shape, not yet seen on a live hockey game from this box; a
#: summary that carries no `plays` list is reported as such
#: (`livescore_build.attach_plays`, state "no_feed"), never as a quiet
#: game. The rows are `kind: "hockey"` so the page words them as hockey.
HOCKEY = ("nhl",)

#: ONE FETCH PER POLL, which is the floor: the scoreboard loop runs
#: every `LIVE_FAST_S` — twelve seconds — and nothing is gained by
#: caching a summary for longer than the gap between the two builds
#: that would read it.
#:
#: This was thirty, "one refetch per two or three polls", written when
#: the argument was that a drive only moves a few times a minute. That
#: is true of a DRIVE and false of the thing on the screen: this cache
#: holds the play list itself, so a play that happened was up to thirty
#: seconds old before the builder had even seen it, and everything
#: downstream added to that. It was the largest single term in the
#: delay Ethan reported on 2026-09-10 watching a live game.
#:
#: WHAT IT COSTS, said plainly, because the number it replaces was
#: chosen for cost. One keyless request per live game per poll, capped
#: at `livescore_build.PLAYS_MAX_GAMES` (eight) — so five a minute per
#: game, forty a minute on the worst college Saturday, against sixteen
#: before. No odds credits either way. The ceiling that matters is this
#: box's one core, and the cap is what holds it: eight summaries is
#: eight whatever the clock says. If a Saturday ever does show it, the
#: lever is the CAP, not this — a game past the cap keeps its score and
#: says so, which is a better failure than every game running a minute
#: behind.
#:
#: FOUR, NOT TWELVE (2026-10-25). Twelve was "the loop's period", and the
#: loop got faster (launch.SCORES_FAST_S, five asleep plus the pass) when
#: Ethan timed the site against their television at about forty-five
#: seconds behind. The rule above is unchanged: under one pass, so every
#: pass reads the play list afresh. The other readers of this cache (the
#: live-bet tracker, the settle) get a summary at most four seconds old.
LIVE_TTL = 4


def summary_name(league: str, event_id: str) -> str:
    """The name one game's summary is cached under (and noted under in fetch.STALE_SERVED when an ask fails)."""
    return f"espn_{league}_live_{event_id}.json"


def fetch_summary(league: str, event_id: str, ttl: int = LIVE_TTL) -> dict:
    """One game's summary, cached under its own live name.

    `espn_{league}_live_{event}.json` — the `espn_nfl_` / `espn_cfb_`
    prune prefixes already cover it, so a season of live games does not
    accumulate. NO User-Agent header: `fetch.DEFAULT_AGENT` is the
    sentinel for "send none", which is what every ESPN endpoint here
    accepts and what a custom string gets a 403 for.
    """
    url = f"{ESPN_SUMMARY[league]}?event={event_id}"
    text = fetch_espn_text(url, summary_name(league, event_id), ttl=ttl,
                           user_agent=DEFAULT_AGENT, fetch=fetch_text)
    return json.loads(text)


#: ESPN's own stamp of when a play happened (`wallclock`, both shapes the
#: docstring above lists), as UTC. The Live tab's feed of every game's big
#: plays (Real's main screen, 2026-10-25) orders plays from different games
#: by it; a clock and a quarter cannot be compared across two games.
_WALL = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?(\.\d+)?Z$")


def _wallclock(p: dict) -> str:
    v = str((p or {}).get("wallclock") or "").strip()
    return v[:20] if _WALL.match(v) else ""


_BIG_RUNPASS = re.compile(r"rush|run|pass|reception|scramble", re.I)
_BIG_RETURN = re.compile(r"return|punt|kickoff", re.I)
_BIG_FOOTBALL = re.compile(r"sack|interception|fumble|blocked|safety", re.I)
_BIG_HOOPS = re.compile(r"dunk|block|steal|alley|technical|flagrant", re.I)


def big_play(row: dict) -> bool:
    """A play a room talks about — the twin of app.js `playIsBig`, which
    reads the same rows: a score, a turnover, a run or pass of twenty
    yards (a flag on a kick carries the try's distance, so a gain counts
    only on a run or a pass), a return of forty, a sack; a three, a dunk,
    a block or a steal; a goal or a penalty — and, since 2026-10-25, any
    play that moved the game (its rating, engine/playmoments), whatever
    kind it is: a late basket that swings a close game is a big play."""
    e = str((row or {}).get("event") or "")
    kind = (row or {}).get("kind")
    try:
        from engine.playmoments import BIG
        if float((row or {}).get("rating") or 0) >= BIG:
            return True
    except (TypeError, ValueError, ImportError):
        pass
    if kind == "football":
        gain = abs(_int(row.get("yards")) or 0) if _BIG_RUNPASS.search(e) and not row.get("penalty") else 0
        ret = (_int(row.get("yards")) or 0) if _BIG_RETURN.search(e) else 0
        return bool(row.get("scoring") or row.get("turnover") or gain >= 20 or ret >= 40
                    or _BIG_FOOTBALL.search(e))
    if kind == "hoops":
        return bool((row.get("scoring") and _int(row.get("points")) == 3) or _BIG_HOOPS.search(e))
    return bool(row.get("scoring") or re.search(r"goal|penalty|fight", e, re.I))


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _drives(payload: dict) -> list[dict]:
    """Every drive so far, in order, the one in progress last."""
    block = (payload or {}).get("drives") or {}
    if not isinstance(block, dict):
        return []
    out = list(block.get("previous") or [])
    cur = block.get("current")
    if isinstance(cur, dict):
        out.append(cur)
    return [d for d in out if isinstance(d, dict)]


def football_plays(payload: dict, league: str = "cfb",
                   limit: int = 6, home: str = "", away: str = "") -> list[dict]:
    """The last completed plays, newest last, as STRUCTURED rows.

    A row is composed from the fields the probe reported and never from
    `text`. `team` is the DRIVE's team resolved through `_side_key`, so
    it is the same string the card's `home`/`away` carry. `event` is
    ESPN's type label ("Rush", "Pass Reception", "Punt") — a category,
    not a sentence — and is what the MLB row calls its `event` too, so
    one renderer filter serves both.

    De-duplicated by play `id`: `drives.previous` was observed to include
    the drive in progress, and without this the current drive prints
    twice. Newest LAST because that is how a play-by-play reads.

    ``home`` and ``away`` are the card's own keys, and giving them is
    what lets a row carry `spot` — see `_football_row`. Without them the
    rows are exactly what they were, minus that one key.
    """
    # ONE ROSTER PER PAYLOAD, not per play: `_athletes` walks the whole
    # box score, and doing that a hundred and fifty times a game to
    # answer the same question would be the expensive way to be correct.
    roster = tuple(_athletes(payload).values())
    rows: list[dict] = []
    seen: set = set()
    for drive in _drives(payload):
        team = _side_key(drive.get("team") or {}, league)
        for p in drive.get("plays") or []:
            if not isinstance(p, dict):
                continue
            pid = str(p.get("id") or "")
            if pid and pid in seen:
                continue
            if pid:
                seen.add(pid)
            rows.append(_football_row(p, team, home, away, roster))
    _stuck_clocks(rows, league)
    _rate(rows, league, payload)
    return rows[-limit:] if limit and limit > 0 else rows


def _stuck_clocks(rows: list[dict], league: str) -> None:
    """COLLEGE FOOTBALL'S CLOCK MOVES ONLY WHERE ITS FEED SETS IT (30 December 2026): a punt, a time-out, most scores.
    Every play between two of those carries the clock of the last one, so Oklahoma State at Clemson had eleven plays,
    three and a half minutes of the game, all at "Q1 13:34", and a run at 1:49 after an interception at 1:39. A clock
    the quarter has already shown is no reading, and the row keeps its quarter alone: 81 of that game's first 107 plays.
    A touchdown takes the clock of the kickoff after it."""
    if league != "cfb":
        return
    seen: set = set()
    for i, r in enumerate(rows):
        at = (r["period"], r["clock"])
        if at in seen:
            nxt = rows[i + 1] if i + 1 < len(rows) else {}
            up = (nxt.get("period"), nxt.get("clock"))
            scored = r["scoring"] and "kickoff" in str(nxt.get("event")).lower() and up[0] == at[0] and up not in seen
            r["clock"] = up[1] if scored else ""
        seen.add(at)


def _rate(rows: list[dict], league: str, payload: dict) -> None:
    """Each play's moment — the rating, the win chance it moved, and a
    tie, a lead or a walk-off (engine/playmoments) — over every row, oldest
    first, before the caller keeps its slice. It never costs the plays."""
    try:
        from engine import playmoments
        playmoments.enrich(rows, league, playmoments.espn_win_chances(payload))
    except Exception:                                        # noqa: BLE001
        pass


def _football_row(p: dict, team: str, home: str = "",
                  away: str = "", roster=()) -> dict:
    """One play as the structured row the card and the page both draw.

    `spot` IS THE ONE DERIVED FIELD HERE and it is only present when it
    resolved. Everything else on this row is a value ESPN wrote; `spot`
    is `start.yardsToEndzone` turned into the site's own 0-100 field
    position by `endzone_to_yard_line`, which needs to know which side
    is driving — hence ``home`` and ``away``. Callers that do not pass
    them get rows without the key, which is the same rule `yard_line`
    and `possession` follow on the scoreboard: absent, never null, so a
    reader can tell "not known" from "no such thing".

    NOTE WHAT `spot` MEANS, because it is not the same fact as the
    scoreboard's `live.yard_line`. This is where the play was SNAPPED
    FROM. The scoreboard's is where the ball sits ready for the NEXT
    snap. On a 40-yard completion they are forty yards apart, and a
    reader that treats them as interchangeable will draw the ball in the
    wrong half of the field on exactly the plays worth watching.

    The raw `yard_line` stays on the row untouched and unused by any
    drawing — see the warning in `livescores.spot_to_yard_line` about
    its zero point.

    `players` NAMES WHO DID IT, and is the other derived field here.
    Ethan, 2026-09-10: "we should show what player go what reception or
    yard you know what i mean, jot just +19 reception."

    A basketball play carries `participants[].athlete.id` and resolves
    straight through `_athletes`. The probe found no athlete id anywhere
    on a football play — what it has is `teamParticipants`, a list of
    two, keyed by TEAM — so the only field connecting this play to a
    person is the sentence. `_football_players` reads it against the box
    score's own roster and keeps only the names; ESPN's wording is never
    stored and never published. See that function for why a roster match
    is the safe shape and why it refuses rather than guesses.

    Absent rather than empty when nothing resolved, like `spot` above.
    """
    pid = str(p.get("id") or "")
    start = p.get("start") or {}
    ptype = p.get("type") or {}
    row = {
        "kind": "football",
        "id": pid,
        "period": _int((p.get("period") or {}).get("number")),
        "clock": str((p.get("clock") or {}).get("displayValue") or ""),
        "team": team,
        "event": (ptype.get("text") or ptype.get("abbreviation")
                  or "Play"),
        "down": _int(start.get("down")) or None,
        "distance": _int(start.get("distance")),
        "yard_line": _int(start.get("yardLine")),
        "yards": _int(p.get("statYardage")) or 0,
        "scoring": bool(p.get("scoringPlay")),
        "turnover": bool(p.get("isTurnover")),
        "penalty": bool(p.get("isPenalty")),
        "away_score": _int(p.get("awayScore")),
        "home_score": _int(p.get("homeScore")),
    }
    at = _wallclock(p)
    if at:
        row["at"] = at
    who = _football_players(p.get("text"), roster)
    if who:
        row["players"] = who
    row.update(_football_facts(p.get("text"), roster, row["event"], home, away))
    spot = endzone_to_yard_line(start.get("yardsToEndzone"), home, away, team)
    if spot is not None:
        row["spot"] = spot
    return row


def football_drives(payload: dict, league: str = "cfb",
                    home: str = "", away: str = "") -> list[dict]:
    """Every drive so far WITH its plays, oldest first, the one in
    progress last — the shape a play-by-play page reads.

    THE DRIVE, NOT THE PLAY, IS THE UNIT HERE. `football_plays` flattens
    for the card's last-six strip; a page that shows a whole game reads
    better a drive at a time — who had the ball, for how many plays and
    yards, and what came of it. Composed from the same verified fields
    (`offensivePlays`, `yards`, `timeElapsed`, `start`) and the same row
    composer, never from a drive's `description`.

    DE-DUPLICATED BY DRIVE ID, LAST COPY WINS. The probe showed the drive
    in progress in both `previous` and `current`; whichever the summary
    lists later is the fresher copy, so it replaces the earlier one
    rather than the earlier one suppressing it — a drive that gained a
    play between the two listings keeps the play. Within a drive, plays
    de-duplicate by their own id. `scoring` is derived from the plays
    rather than read off a drive flag the probe did not list.
    """
    roster = tuple(_athletes(payload).values())
    by_id: dict[str, dict] = {}
    order: list[str] = []
    for n, drive in enumerate(_drives(payload)):
        did = str(drive.get("id") or "") or f"drive-{n}"
        team = _side_key(drive.get("team") or {}, league)
        rows: list[dict] = []
        seen: set = set()
        for p in drive.get("plays") or []:
            if not isinstance(p, dict):
                continue
            pid = str(p.get("id") or "")
            if pid and pid in seen:
                continue
            if pid:
                seen.add(pid)
            rows.append(_football_row(p, team, home, away, roster))
        entry = {
            "id": did,
            "team": team,
            "plays": rows,
            "offensive_plays": _int(drive.get("offensivePlays")) or 0,
            "yards": _int(drive.get("yards")) or 0,
            "elapsed": str((drive.get("timeElapsed") or {}).get("displayValue")
                           or ""),
            "start_yard_line": _int((drive.get("start") or {}).get("yardLine")),
            "period": _int(((drive.get("start") or {}).get("period") or {})
                           .get("number")),
            "scoring": any(r["scoring"] for r in rows),
        }
        # HOW THE DRIVE ENDED (2026-10-09, Ethan's ESPN screenshots: the
        # app heads every drive "Touchdown", "Punt", "Field Goal"). ESPN's
        # `displayResult` / `result` is that one label — a category, like
        # a play's type text, not its `description`, which stays unread.
        result = _drive_result(drive)
        if result:
            entry["result"] = result
        _underway(entry, drive)
        if did not in by_id:
            order.append(did)
        by_id[did] = entry
    out = [by_id[d] for d in order]
    # THE PAGE'S PLAYS ARE RATED TOO (30 December 2026). Only the card's six were (`football_plays`), and the page's
    # file is written from here: 0 of the 92 plays in Oklahoma State at Clemson's file had a win chance, so football's
    # page had no Win chance line, no play of the game and no big-moment alert, where basketball's had all three.
    every = [r for d in out for r in d["plays"]]
    _stuck_clocks(every, league)
    _rate(every, league, payload)
    return out


#: A drive result longer than this is a sentence, not a label, and is
#: not stored (the prose rule, `_football_players`).
_RESULT_MAX = 24


def _drive_result(drive: dict) -> str:
    for key in ("displayResult", "result"):
        v = str((drive or {}).get(key) or "").strip()
        if v and len(v) <= _RESULT_MAX:
            return v
    return ""


def _underway(out: dict, drive: dict) -> None:
    """A drive still being played, without ESPN's two placeholders: until it ends its time is filed "0:00" and its start
    as yard line 0, a goal line. All seven running drives recorded on 29 December 2026 (Oklahoma State at Clemson) had
    both, and each had its real ones once it was over; the cards said "2 plays, 0 yards, 0:00" and the field under the
    score drew the drive from the goal line. The start is the first snap's own spot (a kickoff is filed "1st and 10" too,
    at the spot it was kicked from), and the time is left out."""
    if out.get("result"):
        return
    if out["elapsed"] == "0:00":
        out["elapsed"] = ""
    if not out["start_yard_line"]:
        snaps = (p.get("start") or {} for p in drive.get("plays") or [] if isinstance(p, dict)
                 and "kickoff" not in str((p.get("type") or {}).get("text") or "").lower())
        out["start_yard_line"] = next((_int(s.get("yardLine")) for s in snaps if _int(s.get("down"))), None)


def current_drive(payload: dict, league: str = "cfb") -> dict | None:
    """The drive in progress as numbers: team, plays, yards, time.

    Composed from `offensivePlays`, `yards` and `timeElapsed` rather than
    from `description`, which is ESPN's sentence saying the same thing.
    None when the payload has no current drive — between drives, at the
    half, or on a payload with no drives block at all.
    """
    block = (payload or {}).get("drives") or {}
    cur = block.get("current") if isinstance(block, dict) else None
    if not isinstance(cur, dict):
        return None
    out = {
        "team": _side_key(cur.get("team") or {}, league),
        "plays": _int(cur.get("offensivePlays")) or 0,
        "yards": _int(cur.get("yards")) or 0,
        "elapsed": str((cur.get("timeElapsed") or {}).get("displayValue")
                       or ""),
        "start_yard_line": _int((cur.get("start") or {}).get("yardLine")),
        "period": _int(((cur.get("start") or {}).get("period") or {})
                       .get("number")),
    }
    result = _drive_result(cur)
    if result:
        out["result"] = result
    _underway(out, cur)
    return out


# ═══ THE GAMECAST'S OTHER ROOMS (2026-10-09) ═════════════════════════════
#
# Ethan, with three screenshots of ESPN's app on a live Bucs-Cowboys
# game: "I want the page to look like ESPN's app … see the live game
# leaders and shit and see the actual play by play and all of that. We
# should have the box score and all of that." The summary the deep file
# is already built from carries all of it — the whole box score (every
# group, every column), each team's game totals, and the two records in
# the header — and the page had been reading four markets of it.
#
# EVERY NUMBER, NONE OF THE WRITING. A box score is a table of numbers
# under labels ("C/ATT", "YDS"); a team stat is a label and a value
# ("3rd down efficiency", "5-12"); a record is "2-2". Those are facts
# anybody can read off a scoreboard. ESPN's sentences — a play's `text`,
# a drive's `description`, an athlete's `summary` blurb — are theirs,
# and nothing below reads them (tests/test_pbp_files
# .test_prose_never_reaches_a_deep_file holds the file to it).
#
# THE SHAPE READ IS THE ONE ALREADY VERIFIED: `boxscore.players[]
# .statistics[]` with `labels` (`names` on hoops), `athletes[].athlete
# {id, displayName, position}` and `athletes[].stats[]` — the read
# `espnhoops.parse_summary` and `nflpreseason.parse_boxscore` have
# built boards from for weeks. `boxscore.teams[].statistics[]` and
# `header.competitions[].competitors[].record[]` are read defensively:
# a payload without them yields nothing, never a wrong table.

#: A stat string longer than this is not a stat.
_STAT_MAX = 16


def _clean_stat(v) -> str:
    """A stat as a short string; ESPN's "--" (not applicable) reads as
    nothing, so a row of dashes is a row with no stats."""
    s = str(v if v is not None else "").strip()
    if s == "--" or len(s) > _STAT_MAX:
        return ""
    return s


def summary_box(payload: dict, league: str = "nfl") -> list[dict]:
    """``[{team, groups: [{name, labels, rows: [{name, stats, pos?, id?}]}]}]``
    — the whole box score, every group ESPN lists, in its order.

    `team` is the board's own key (`_side_key`); a block whose team does
    not resolve is kept under ESPN's abbreviation so nothing is lost. A
    row with no stats at all is dropped; "0" is a stat.
    """
    out: list[dict] = []
    box = (payload or {}).get("boxscore") or {}
    for block in box.get("players") or []:
        if not isinstance(block, dict):
            continue
        tinfo = block.get("team") or {}
        team = _side_key(tinfo, league) or str(tinfo.get("abbreviation") or "")
        groups: list[dict] = []
        for grp in block.get("statistics") or []:
            if not isinstance(grp, dict):
                continue
            labels = [_clean_stat(x) for x in (grp.get("labels") or grp.get("names") or [])]
            # HOCKEY'S SHOTS ON GOAL ARE THE COLUMN "S" (30 December 2026). The one ESPN calls "SOG" was 0 for all 236 skaters of the
            # seven games recorded that night while "S" held 290 shots, the league's own count in every one of the 195 rows with a
            # line in both: each player on a finished game's page read "0 SOG".
            if league in HOCKEY and "S" in labels:
                labels = [{"S": "SOG", "SOG": "SHOOTOUT"}.get(x, x) for x in labels]
            rows: list[dict] = []
            for ath in grp.get("athletes") or []:
                if not isinstance(ath, dict):
                    continue
                info = ath.get("athlete") or {}
                name = str(info.get("displayName") or "").strip()
                stats = [_clean_stat(x) for x in (ath.get("stats") or [])]
                if not name or not any(stats):
                    continue
                row: dict = {"name": name, "stats": stats}
                pos = str(((info.get("position") or {}).get("abbreviation")) or "").strip()
                if pos:
                    row["pos"] = pos
                aid = str(info.get("id") or "").strip()
                if aid:
                    row["id"] = aid
                # WHO STARTED (2026-10-15): the live basketball page tracks
                # the five on the floor from the starters and the
                # substitutions, and ESPN's box marks a starter as such.
                if ath.get("starter") is True:
                    row["starter"] = True
                rows.append(row)
            if labels and rows:
                groups.append({"name": str(grp.get("name") or grp.get("text") or ""),
                               "labels": labels, "rows": rows})
        if team and groups:
            out.append({"team": team, "groups": groups})
    return out


def summary_team_stats(payload: dict, league: str = "nfl") -> dict:
    """``{team: [{name, label, value}]}`` — each side's game totals as ESPN
    lists them (first downs, total yards, possession, third downs…), in
    its order. Empty when the summary carries none."""
    out: dict = {}
    box = (payload or {}).get("boxscore") or {}
    for block in box.get("teams") or []:
        if not isinstance(block, dict):
            continue
        tinfo = block.get("team") or {}
        team = _side_key(tinfo, league) or str(tinfo.get("abbreviation") or "")
        rows = []
        for st in block.get("statistics") or []:
            if not isinstance(st, dict):
                continue
            value = _clean_stat(st.get("displayValue"))
            label = str(st.get("label") or st.get("name") or "").strip()
            if not value or not label or len(label) > 40:
                continue
            rows.append({"name": str(st.get("name") or ""), "label": label, "value": value})
        if team and rows:
            out[team] = rows
    return out


def summary_injuries(payload: dict, league: str = "nfl") -> list[dict]:
    """``[{team, player, status, detail}]`` — the injury list on the game's
    summary, each side's, as ESPN keeps it (Ethan, 2026-10-25, on Real:
    "It has live injuries"). Fields only — the status word and the body
    part ESPN files it under — never a written note. Read tolerantly:
    a block this box has not seen costs that block alone."""
    out: list[dict] = []
    for block in (payload or {}).get("injuries") or []:
        if not isinstance(block, dict):
            continue
        tinfo = block.get("team") or {}
        team = _side_key(tinfo, league) or str(tinfo.get("abbreviation") or "")
        for i in block.get("injuries") or []:
            if not isinstance(i, dict):
                continue
            ath = i.get("athlete") or {}
            name = str(ath.get("displayName") or ath.get("fullName") or "").strip()
            status = str(i.get("status") or (i.get("type") or {}).get("description") or "").strip()
            det = i.get("details") if isinstance(i.get("details"), dict) else {}
            side = str(det.get("side") or "")
            part = " ".join(x for x in ("" if side.lower() in ("", "not specified") else side,
                                        str(det.get("type") or "")) if x).strip()
            if name and status:
                out.append({"team": team, "player": name,
                            "status": status[:1].upper() + status[1:], "detail": part})
    return out[:60]


def team_records(payload: dict, league: str = "nfl") -> dict:
    """``{team: "2-2"}`` from the summary's header, where ESPN carries each
    side's season record. Empty when it does not."""
    out: dict = {}
    hdr = (payload or {}).get("header") or {}
    for comp in (hdr.get("competitions") or [])[:1]:
        for side in (comp or {}).get("competitors") or []:
            if not isinstance(side, dict):
                continue
            tinfo = side.get("team") or {}
            team = _side_key(tinfo, league) or str(tinfo.get("abbreviation") or "")
            recs = side.get("record") or side.get("records") or []
            if isinstance(recs, dict):
                recs = [recs]
            summary = ""
            for r in recs:
                if not isinstance(r, dict):
                    continue
                v = _clean_stat(r.get("summary") or r.get("displayValue"))
                if v and re.fullmatch(r"\d{1,2}-\d{1,2}(-\d{1,2})?", v):
                    summary = v
                    break
            if team and summary:
                out[team] = summary
    return out


def _athletes(payload: dict) -> dict[str, str]:
    """ESPN athlete id → display name, from the box score.

    The read `espnhoops.parse_summary` makes — `boxscore.players[]
    .statistics[].athletes[].athlete{id, displayName}` — and no other,
    because that one has produced the hoops boards for weeks and the
    rest of the block has not been looked at. A play names its
    participants by id alone, so without this the card could say "Jump
    Shot" but not who took it.
    """
    out: dict[str, str] = {}
    box = (payload or {}).get("boxscore") or {}
    for block in box.get("players") or []:
        if not isinstance(block, dict):
            continue
        for group in block.get("statistics") or []:
            for ath in (group or {}).get("athletes") or []:
                info = (ath or {}).get("athlete") or {}
                aid = str(info.get("id") or "")
                name = str(info.get("displayName") or "").strip()
                if aid and name:
                    out[aid] = name
    return out


#: Everything ESPN puts in brackets on a play — "(tackle by C.Gonzalez)",
#: "(J.Doe kick)". Cut before matching, so a tackler is never mistaken for
#: the man who carried the ball. A structural cut on a parenthetical, not
#: a judgement about what the words mean.
_FB_AFTER = re.compile(r"[(\[]")

#: HOW THE OFFENCE LINED UP, OR WHEN, IN BRACKETS AHEAD OF THE FIRST NAME:
#: "(Shotgun) J.Goff pass deep right to J.Williams", "(No Huddle, Shotgun)
#: D.Maye ...", "(9:06 - 1st) ...". Cutting at the first bracket, which is
#: there for the tackler AFTER the play, cut these sentences before their
#: first word, so every shotgun snap came out with nobody in it — most of an
#: NFL game's passes. Ethan's NE @ DET page, 2026-11-15: a 56-yard touchdown
#: read "The Lions for a 56-yard touchdown." These are taken off the front
#: first, and only from the front.
_FB_LEAD = re.compile(r"^\s*(?:[(\[][^)\]]*[)\]]\s*)+")


#: WHAT ELSE A PLAY'S SENTENCE SAYS THAT IS A FACT, read the way the names
#: are: against CLOSED LISTS, never kept as words. Ethan, 2026-11-15, on the
#: live page: "the wording in the live play by play screen is confusing and
#: doesnt make much snese and is lacking detail of whats happening." Where a
#: pass went (six places: short or deep, left, middle or right), which gap a
#: run took (seven), the foul a flag was for (the rulebook's names, below),
#: and the defender the play names after it — the man who made the tackle,
#: the sack or the breakup. Each is one value from a list written here or a
#: name from the box score's roster; the sentence is discarded as before,
#: and the row's wording stays the site's own (app.js footballLine).
_FB_PASS_DIR = re.compile(r"\bpass(?:\s+incomplete)?\s+(short|deep)\s+(left|middle|right)\b", re.I)
_FB_RUN_DIR = re.compile(r"\b(left end|left tackle|left guard|up the middle|right guard|right tackle|right end)\b", re.I)
#: Stored as a code, never the feed's phrase (test_gamecast holds the deep
#: file to carrying none of ESPN's writing): a pass is its depth and side,
#: "dr" deep right, "sm" short middle; a run its gap. The page words them
#: (app.js FB_DIR, gamecast DV_DIR).
_FB_GAP_CODE = {"left end": "le", "left tackle": "lt", "left guard": "lg", "up the middle": "mid",
                "right guard": "rg", "right tackle": "rt", "right end": "re"}
_FB_SCRAMBLE = re.compile(r"\bscrambles?\b", re.I)
_FB_TOUCHBACK = re.compile(r"\btouchback\b", re.I)
_FB_FAIR_CATCH = re.compile(r"\bfair catch\b", re.I)

#: The fouls, as the rulebooks name them (NFL and NCAA), longest first when
#: matched so "Defensive Pass Interference" is never read as "Pass
#: Interference". The value kept is this list's spelling.
FOULS = (
    "False Start", "Offensive Holding", "Defensive Holding", "Holding",
    "Defensive Pass Interference", "Offensive Pass Interference", "Pass Interference",
    "Unnecessary Roughness", "Roughing the Passer", "Roughing the Kicker", "Running Into the Kicker",
    "Roughing the Holder", "Roughing the Snapper", "Delay of Game", "Defensive Delay of Game",
    "Encroachment", "Neutral Zone Infraction", "Defensive Offside", "Offensive Offside", "Offside",
    "Illegal Formation", "Illegal Shift", "Illegal Motion", "Illegal Procedure", "Illegal Substitution",
    "Illegal Block Above the Waist", "Illegal Block in the Back", "Illegal Blindside Block",
    "Illegal Crackback", "Illegal Peelback", "Illegal Double-Team Block", "Illegal Wedge", "Chop Block",
    "Clipping", "Low Block", "Illegal Use of Hands", "Face Mask", "Horse Collar Tackle",
    "Intentional Grounding", "Illegal Contact", "Unsportsmanlike Conduct", "Taunting", "Personal Foul",
    "Targeting", "Disqualification", "Leverage", "Leaping", "Tripping",
    "Lowering the Head to Initiate Contact", "Too Many Men on Field", "Defensive 12 On-field",
    "Offensive 12 On-field", "12 Men in the Huddle", "Ineligible Downfield Pass", "Ineligible Downfield Kick",
    "Illegal Forward Pass", "Illegal Touch Pass", "Illegal Touch Kick", "Kick Catch Interference",
    "Fair Catch Interference", "Invalid Fair Catch Signal", "Illegal Kick", "Illegal Bat", "Short Free Kick",
    "Kickoff Out of Bounds", "Free Kick Out of Bounds", "Delay of Kickoff", "Illegal Kickoff Formation",
    "Player Out of Bounds on Kick", "Player Out of Bounds on Punt", "Illegal Snap",
)
#: Other spellings the feeds use, to this list's.
_FOUL_ALIAS = {"facemask": "Face Mask", "face mask (15 yards)": "Face Mask", "horse collar": "Horse Collar Tackle"}
_FOUL_RE = re.compile(r"\b(%s)\b" % "|".join(
    re.escape(f) for f in sorted(set(FOULS) | {k for k in _FOUL_ALIAS if "(" not in k}, key=len, reverse=True)), re.I)
_FOUL_CANON = {f.lower(): f for f in FOULS}
#: Where a flag's account starts: "PENALTY on NE-M.Onwenu, False Start, 5
#: yards, enforced at ..." (the NFL) or "Texas Penalty, False Start (Kelvin
#: Banks Jr.) to the TEX 20" (college).
_FB_PEN_AT = re.compile(r"PENALTY\b|\bPenalty,")
_FB_PEN_TEAM = re.compile(r"PENALTY on ([A-Z]{2,4})\b")
_FB_YARDS = re.compile(r"\b(\d{1,2})\s+(?:yards?|yds?)\b", re.I)


def _football_facts(text: str, roster, event: str = "", home: str = "", away: str = "") -> dict:
    """The play's closed-list facts, each key only when it resolved.

    `dir` (where a pass went, "dr" deep right, or the gap a run took, "mid"
    up the middle: codes, `_FB_GAP_CODE`), `scramble`, `by` (the
    defenders named in the first bracket after the play: the tackle, the
    sack, the breakup — never a returner's tackler on a kick, never the
    man who tackled an interception's return), `touchback`, `fair_catch`,
    and a flag's `foul` (FOULS' spelling), `foul_by` (a roster name),
    `foul_team` (the side key, when the feed's abbreviation is one of this
    game's two), `foul_yards`, `foul_declined`, `offsetting`.
    """
    raw = _FB_LEAD.sub("", str(text or ""))
    if not raw.strip():
        return {}
    out: dict = {}
    e = str(event or "").lower()
    main = _FB_AFTER.split(raw, 1)[0]
    kick = "kickoff" in e or "punt" in e
    pen_at = _FB_PEN_AT.search(raw)
    # A flag inside the play's own clause (a college "Iowa Penalty, Offensive
    # Holding (Logan Jones)") ends the play's words there, and its bracket
    # names the man flagged, not a defender.
    pen_in_main = bool(pen_at) and pen_at.start() < len(main)
    play = main[:pen_at.start()] if pen_in_main else main
    # A flag that wiped the snap out ("Penalty" is the play) has no pass, run
    # or tackle to tell: only its foul.
    if not kick and not e.startswith("penalty") and "field goal" not in e and "extra point" not in e:
        m = _FB_PASS_DIR.search(play)
        if m:
            out["dir"] = m.group(1)[0].lower() + m.group(2)[0].lower()
        elif "pass" not in e and "sack" not in e and "interception" not in e:
            m = _FB_RUN_DIR.search(play)
            if m:
                out["dir"] = _FB_GAP_CODE[m.group(1).lower()]
        if _FB_SCRAMBLE.search(play):
            out["scramble"] = True
        if "interception" not in e and not pen_in_main:
            br = re.match(r"\s*\(([^)]*)\)", raw[len(main):])
            by = _names_in(br.group(1), roster) if br else []
            if by:
                out["by"] = by
    if kick:
        if _FB_TOUCHBACK.search(raw):
            out["touchback"] = True
        if _FB_FAIR_CATCH.search(raw):
            out["fair_catch"] = True
    if pen_at:
        seg = raw[pen_at.start():]
        stop = re.search(r"\.\s+(?=[A-Z(])", seg)
        seg = seg[:stop.start()] if stop else seg
        f = _FOUL_RE.search(seg)
        if f:
            word = f.group(1).lower()
            out["foul"] = _FOUL_ALIAS.get(word) or _FOUL_CANON.get(word) or f.group(1)
            y = _FB_YARDS.search(seg[f.end():])
            if y:
                out["foul_yards"] = int(y.group(1))
        who = _names_in(seg, roster)
        if who:
            out["foul_by"] = who[0]
        t = _FB_PEN_TEAM.search(seg)
        if t and t.group(1) in (home, away):
            out["foul_team"] = t.group(1)
        if re.search(r"\bdeclined\b", seg, re.I):
            out["foul_declined"] = True
        if re.search(r"\boffsetting\b", raw, re.I):
            out["offsetting"] = True
    return out


def _football_players(text: str, roster) -> list[str]:
    """Which of THIS GAME'S players a play involved, in order, or [].

    THE FACTS, NOT THE SENTENCE. Ethan, 2026-09-10, after the first cut
    of this carried ESPN's own wording: "Ok dont use there exact sentence
    then. We can still use that idea tho too push free information the
    public can view." He is drawing the right line, and it is the line
    the law draws too — who caught a pass is a fact, free to anyone; the
    paragraph ESPN wrote about it is their writing. `docs/LAUNCH.md` says
    to assume no right to the second, and `test_prose_never_reaches_a_
    deep_file` holds this repo to that.

    So the sentence is read here, in memory, and thrown away. What
    survives onto the row is a list of NAMES.

    IT IS A ROSTER MATCH, NOT A PARSE, and that is the whole reason this
    is safe enough to ship. `roster` is every player in this game's box
    score — structured athlete records, the same source a basketball row
    already resolves its name from. Nothing here invents a name or reads
    one out of prose; it asks which of a CLOSED LIST of people this play
    mentions. A name that is not on the team sheet cannot come out of
    this function.

    AMBIGUITY IS REFUSED, NOT GUESSED — the rule the rest of this file
    settles every hard case with. ESPN abbreviates a first name
    ("S.Darnold"), so two players sharing a surname and an initial
    produce the same match; when that happens BOTH are dropped and the
    row carries fewer names. A missing name reads as a plainer line. A
    wrong name reads exactly like a right one.
    """
    return _names_in(_FB_AFTER.split(_FB_LEAD.sub("", str(text or "")), 1)[0], roster)


@functools.lru_cache(maxsize=256)
def _roster_patterns(roster: tuple) -> tuple:
    """Each roster name with its pattern, compiled once per game's roster:
    a play is read against it two or three times a poll (its names, the
    defenders after it, the man a flag names), every few seconds."""
    out = []
    for full in roster:
        parts = str(full or "").split()
        if len(parts) < 2:
            continue
        first, last = parts[0], " ".join(parts[1:])
        # "Sam Darnold", "S.Darnold" and "S. Darnold" all name the same
        # man; the surname must match whole ("Brown" is not "Browning").
        # The spelled-out form needs the space it is written with —
        # "Sam Darnold", not "SamDarnold". Without `\s+` on that branch
        # only the abbreviated form ever matched, which is most of an NFL
        # feed and none of a college one.
        # The end is "no letter follows" rather than a word boundary, so a
        # name that ends on its own full stop ("Kelvin Banks Jr.") matches
        # before a bracket or a comma, and "Brown" still never "Browning".
        out.append((full, re.compile(r"\b(?:%s\s+|%s\.\s?)%s(?!\w)" % (
            re.escape(first), re.escape(first[:1]), re.escape(last)))))
    return tuple(out)


def _names_in(words: str, roster) -> list[str]:
    """Which of the roster's names `words` mentions, in the order it does,
    a name two players could be dropped for both (`_football_players`)."""
    if not str(words or "").strip():
        return []
    try:
        pats = _roster_patterns(tuple(roster or ()))
    except TypeError:                                  # an unhashable name: no cache
        pats = _roster_patterns.__wrapped__(tuple(roster or ()))
    at: dict[int, set] = {}
    for full, pat in pats:
        m = pat.search(words)
        if m:
            at.setdefault(m.start(), set()).add(full)
    return [next(iter(who)) for _pos, who in sorted(at.items())
            if len(who) == 1]


def _sides_from_boxscore(payload: dict, league: str) -> dict[str, str]:
    """ESPN team id → the board's side key, from `boxscore.players[].team`.

    THE FALLBACK, not the source. `parse_summary` reads that dict's
    `abbreviation`; `id` beside it is the same ESPN team dict the
    scoreboard's competitor carries, and is resolved the same way, but
    the probe did not print this block and the scoreboard's ids are the
    verified route (see `hoops_plays`). A block with no ids maps nothing.
    """
    out: dict[str, str] = {}
    box = (payload or {}).get("boxscore") or {}
    for block in box.get("players") or []:
        team = (block or {}).get("team") if isinstance(block, dict) else None
        if not isinstance(team, dict):
            continue
        tid = str(team.get("id") or "")
        if tid:
            out[tid] = _side_key(team, league)
    return out


#: COLLEGE BASKETBALL'S PLAY CODES, IN WORDS (23 November). ESPN names the NBA's and the WNBA's plays as phrases
#: ("Driving Floating Jump Shot", "Defensive Rebound") and college basketball's as codes run together ("LayUpShot",
#: "MadeFreeThrow", "OfficialTVTimeOut"), and the Live tab's cards drew college's as written: "SF · Ben Oosterbaan —
#: LayUpShot +2", "NEV · Elijah Price — MadeFreeThrow miss". A code now reads as its words, and the few whose words
#: mislead read as the NBA's do: a free throw is "Free Throw" (the row's own chip says whether it went in), a lay-up
#: "Layup", a dunk "Dunk", a timeout "Timeout".
_EVENT_FIX = ((re.compile(r"^(?:made|missed)\s+free\s+throw\b", re.I), "Free Throw"),
              (re.compile(r"\blay\s*up\s+shot\b", re.I), "Layup"),
              (re.compile(r"\bdunk\s+shot\b", re.I), "Dunk"),
              (re.compile(r"\btime\s+out\b", re.I), "Timeout"),
              (re.compile(r"\bofficial\s+tv\s+timeout\b", re.I), "TV Timeout"))
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def event_label(text) -> str:
    """ESPN's play type label as words: a code run together is split ("JumpShot" -> "Jump Shot") and the misleading
    ones read as the NBA's do (`_EVENT_FIX`); a phrase is left as it is."""
    t = " ".join(str(text or "").split())
    if not t:
        return "Play"
    t = _CAMEL.sub(" ", t)
    for rx, to in _EVENT_FIX:
        t = rx.sub(to, t)
    return " ".join(t.split())


#: THE CARD'S FEW PLAYS ARE PLAYS (23 November). The Live tab's card keeps a game's last PLAYS_PER_GAME rows; a
#: basketball dead ball brings a run of substitutions and a dead-ball rebound, and on a college card they were half
#: of the six. Bookkeeping like that stays on the game's own page (its full list) and off the card.
_CARD_NOISE = re.compile(r"^(?:substitution|dead\s*ball\s*rebound)$", re.I)
#: …and hockey's: a stoppage (the faceoff after it is the play; the reason is on the game's page).
_CARD_NOISE_ICE = re.compile(r"^stoppage$", re.I)


def card_noise(row: dict) -> bool:
    """A row the Live tab's card leaves out: basketball's substitutions and dead-ball rebounds, hockey's
    stoppages. The game's own file keeps every play (Call It and the big plays read that list, not the card's)."""
    kind, e = (row or {}).get("kind"), str((row or {}).get("event") or "")
    return bool((kind == "hoops" and _CARD_NOISE.match(e)) or (kind == "hockey" and _CARD_NOISE_ICE.match(e)))


def hoops_plays(payload: dict, league: str = "wnba", limit: int = 6,
                sides: dict[str, str] | None = None) -> list[dict]:
    """The last plays of a basketball game, newest last, as STRUCTURED rows.

    ``sides`` maps ESPN's team id to the board's own side key — the
    caller has it from the scoreboard, whose competitor `team.id` is the
    field `cfbdata._team_key` already falls back on, so a play's `team`
    matches the card's `home`/`away` by the same route the score does.
    Without it the box score's team dicts are tried, and a team neither
    knows is written as `espn:{id}` rather than dropped — a play with a
    team is a fact even when the name is not to hand.

    `player` is the FIRST listed participant. The probe's one sample was
    the opening jump ball with three, and which of a shot's participants
    ESPN lists first (the shooter, on every summary this repo has
    looked at by hand) is a first-live-game check, not a promise.

    `event` is ESPN's type label ("Jump Shot", "Rebound", "Free Throw")
    — a category, not a sentence, the same thing the football row and
    the MLB row call `event`. `points` is `scoreValue`, the points the
    play put on the board (0 when it did not); `shot` is
    `shootingPlay`, so a miss can be told from a rebound.
    """
    plays = (payload or {}).get("plays")
    if not isinstance(plays, list):
        return []
    names = _athletes(payload)
    teams = dict(_sides_from_boxscore(payload, league))
    teams.update(sides or {})
    rows: list[dict] = []
    seen: set = set()
    for p in plays:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        if pid and pid in seen:
            continue
        if pid:
            seen.add(pid)
        tid = str((p.get("team") or {}).get("id") or "")
        parts = p.get("participants") or []
        ids = [str((((q or {}).get("athlete")) or {}).get("id") or "") if isinstance(q, dict) else ""
               for q in parts]
        aid = ids[0] if ids else ""
        ptype = p.get("type") or {}
        row = {
            "kind": "hockey" if league in HOCKEY else "hoops",
            "id": pid,
            "period": _int((p.get("period") or {}).get("number")),
            "clock": str((p.get("clock") or {}).get("displayValue") or ""),
            "team": (teams.get(tid) or (f"espn:{tid}" if tid else "")),
            "player": names.get(aid, ""),
            "event": event_label(ptype.get("text")),
            "scoring": bool(p.get("scoringPlay")),
            "shot": bool(p.get("shootingPlay")),
            "points": _int(p.get("scoreValue")) or 0,
            "points_attempted": _int(p.get("pointsAttempted")) or 0,
            "away_score": _int(p.get("awayScore")),
            "home_score": _int(p.get("homeScore")),
            "at": _wallclock(p),
        }
        # EVERY NAME ON THE PLAY (2026-10-15), in ESPN's order: the shooter
        # then the assist on a make or the block on a miss
        # (engine/nba/shots.fold_espn reads the same order), the two men in
        # a substitution, the two in a steal. Only when there is more than
        # one — `player` is the first already.
        if len(ids) > 1:
            row["players"] = [names.get(i, "") for i in ids]
        # A SHOOTOUT'S ROW IS NO GOAL OF THE GAME (30 December 2026, Nashville at Tampa Bay). It comes as a fifth period with no time on
        # the clock and carries the shootout's own score, 1-1 and 2-1 after 4-4, out of order: the page of that game listed an overtime
        # goal that made it 2-1 and named a miss, "Walk-off", its play of the game, and the same row would have gone out as an alert.
        if row["kind"] == "hockey" and row["period"] == 5 and row["clock"] in ("0:00", "0.0", ""):
            row.update(scoring=False, shot=False, points=0, away_score=None, home_score=None)
        # WHERE ON THE FLOOR, for the live court (basketball only): ESPN's
        # feet, the shooting team's basket at (25, 0) — the anchor
        # nbashotcheck.py held a real final to on 2026-10-14. A play with
        # no spot carries ESPN's far-off sentinel and gets none.
        if league in HOOPS:
            spot = _floor_spot(p.get("coordinate"))
            if spot:
                row["x"], row["y"] = spot
        rows.append(row)
    _rate(rows, league, payload)
    return rows[-limit:] if limit and limit > 0 else rows


#: ESPN puts a play with no spot (a free throw, a rebound) far off the
#: floor — the same bound `engine/nba/shots.ESPN_FLOOR` draws its line at.
OFF_FLOOR = 100.0


def _floor_spot(coord) -> tuple | None:
    """``(x, y)`` in ESPN's feet, rounded to a tenth, or None off the floor."""
    if not isinstance(coord, dict):
        return None
    try:
        x, y = float(coord.get("x")), float(coord.get("y"))
    except (TypeError, ValueError):
        return None
    if not (abs(x) <= OFF_FLOOR and abs(y) <= OFF_FLOOR):
        return None
    return round(x, 1), round(y, 1)


def hoops_linescores(payload: dict, league: str = "nba") -> dict:
    """``{team: [points in Q1, Q2, ...]}`` off the summary's header — the
    quarter-by-quarter line ESPN prints over its box score. Empty when the
    header carries none."""
    out: dict = {}
    hdr = (payload or {}).get("header") or {}
    for comp in (hdr.get("competitions") or [])[:1]:
        for side in (comp or {}).get("competitors") or []:
            if not isinstance(side, dict):
                continue
            tinfo = side.get("team") or {}
            team = _side_key(tinfo, league) or str(tinfo.get("abbreviation") or "")
            quarters = []
            for ls in side.get("linescores") or []:
                if not isinstance(ls, dict):
                    continue
                v = _int(ls.get("displayValue") if ls.get("displayValue") not in (None, "") else ls.get("value"))
                if v is None:
                    break
                quarters.append(v)
            if team and quarters:
                out[team] = quarters
    return out


def hoops_venue(payload: dict) -> dict:
    """``{name, city, state}`` — the building, off the summary's game info.
    Names, never a sentence; anything longer than a name is dropped."""
    venue = (((payload or {}).get("gameInfo") or {}).get("venue")) or {}
    addr = venue.get("address") or {}
    out = {}
    for key, value in (("name", venue.get("fullName")), ("city", addr.get("city")),
                       ("state", addr.get("state"))):
        v = str(value or "").strip()
        if v and len(v) <= 60:
            out[key] = v
    return out if out.get("name") else {}


def hoops_situation(payload: dict, league: str = "nba") -> dict:
    """What the scorer's table knows that the plays do not say outright:
    each side's timeouts left, its team fouls this period and whether it
    is in the bonus, and who has the ball — read off ESPN's `situation`
    block wherever the summary carries one (the header's competition, or
    the top level). NOT YET SEEN on a live NBA summary from the box: the
    probe (hoopsprobe.py) prints whether it is there. Anything absent is
    absent — the page draws no dots and no arrow it cannot stand behind,
    and nothing here is worked out from the plays."""
    hdr = (payload or {}).get("header") or {}
    comp = ((hdr.get("competitions") or [{}])[:1] or [{}])[0] or {}
    sit = comp.get("situation") or (payload or {}).get("situation") or {}
    if not isinstance(sit, dict) or not sit:
        return {}
    ids = {}
    for side in comp.get("competitors") or []:
        if isinstance(side, dict) and side.get("homeAway") in ("home", "away"):
            ids[str((side.get("team") or {}).get("id") or side.get("id") or "")] = side["homeAway"]
    out: dict = {}
    for ha in ("home", "away"):
        t = _int(sit.get(f"{ha}Timeouts"))
        if t is not None and 0 <= t <= 10:
            out.setdefault("timeouts", {})[ha] = t
        fouls = sit.get(f"{ha}Fouls")
        if isinstance(fouls, dict):
            n = _int(fouls.get("teamFouls"))
            if n is not None and 0 <= n <= 30:
                out.setdefault("fouls", {})[ha] = n
            state = str(fouls.get("bonusState") or "").strip().upper()
            if state and len(state) <= 16:
                out.setdefault("bonus", {})[ha] = state not in ("NONE", "NO_BONUS", "FALSE")
    pos = str(sit.get("possession") or "").strip()
    if pos and ids.get(pos):
        out["possession"] = ids[pos]
    return out
