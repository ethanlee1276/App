"""The tape's closing prices, kept from one look to the next and added to.

WHY. `odds_history` holds every price every board build has seen. The game-line fits (engine/gamecal) ask it for one
thing, each game's last price of a day (basketball's, engine/hoopscal: its last before the start), and read every row
of the market to find it. On the box that read was 247.5, 234.0, 91.6 and 207.5 seconds of four learning passes on 28
December 2026 (the heartbeat's "harvested closes"), as often as once an hour, for the few hundred rows that were new.

WHAT IS KEPT. The rows that are the last of their kind, the highest row number read, and how many of the market's rows
stood at or below it. The next look counts those off the index, reads the rows above the number alone, and lets each
take a kept row's place if it is later. The tape is only ever written by INSERT OR REPLACE
(engine/db.upsert_odds_history), which files a new or a changed row under a number above every other, so:

  * a new price, taken late or filed late for a day long past, is a row above the number, and is read;
  * a price written over or taken away leaves one row fewer at or below it, and the whole market is read again.

The whole market is also read when the code that picks the rows changes, when the kept file cannot be read, and once a
day in the quiet hours (`AFRESH_HOUR`): a row changed in place, which nothing here does, could stand a day at most.

ONLY THE PRODUCTION HISTORY FILE is kept (engine/logcache.enabled_for). The tests and the Lab open files of their own,
and their callers read them as they always did (`rows` answers None).

Standard library only.
"""
from __future__ import annotations

import contextlib
import datetime as _dt
import json
import os
import sqlite3
from typing import Callable, NamedTuple

from . import feedstate as _feedstate, logcache as _logcache

DIRNAME = "keptcloses"
#: Bumped when a kept file's shape changes, so an old one is read as none.
VERSION = 1
#: The hour (UTC) the day turns here: five in the morning in New York, after the night's last game and before the
#: morning's first. The first look after it reads each market whole.
AFRESH_HOUR = 10

#: What each market's last look did, by "sport market book": the rows it read, and why it read them all ("" when it
#: read the new ones alone). For the heartbeat (`told`); no fit reads it.
LAST: dict = {}

# A tape row, as it is read and kept.
ROWID, TAKEN, EVENT, HOME, AWAY, PLAYER, LINE, OVER, UNDER, START = range(10)
_COLS = "rowid, taken_at, event_id, home, away, player, line, over_odds, under_odds, commence_time"
_FROM = "FROM odds_history INDEXED BY idx_odds_hist_lookup WHERE sport=? AND market=?"
_COUNT = f"SELECT COUNT(*), TOTAL(rowid <= ?), MAX(rowid) {_FROM}"
_ROWS = f"SELECT {_COLS} {_FROM} AND book=? AND rowid > ? AND rowid <= ?"


class Rule(NamedTuple):
    """Which rows a close is read from (`asks`), and what each is the last of (`of`)."""
    name: str
    asks: Callable
    of: Callable


def _day(r) -> str:
    return str(r[TAKEN])[:10]


#: A total's or a spread's last whole quote of each day (engine/gamebacktest.game_line_closes).
DAY_LINE = Rule("dayline", lambda r: r[LINE] is not None and r[OVER] is not None and r[UNDER] is not None,
                lambda r: (_day(r), r[HOME], r[AWAY]))
#: A moneyline's last price of each day, a side at a time (engine/gamebacktest.moneyline_closes).
DAY_PRICE = Rule("dayprice", lambda r: True, lambda r: (_day(r), r[HOME], r[AWAY], r[PLAYER]))
#: A side's last price before its game started (engine/hoopscal.pregame_closes).
BEFORE_START = Rule("beforestart", lambda r: r[START] is not None and r[TAKEN] is not None and r[TAKEN] < r[START],
                    lambda r: (r[EVENT], r[PLAYER]))


def order(r) -> tuple:
    """A row's place in the tape's own order: the time it was taken, then the rest of the table's key, then its
    number (engine/gamebacktest.HARVEST_SEEK's ORDER BY; a missing part first, as SQLite sorts it)."""
    t, e, p = r[TAKEN], r[EVENT], r[PLAYER]
    return (t is not None, t or "", e is not None, e or "", p is not None, p or "", r[ROWID])


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def _today() -> str:
    return (_now() - _dt.timedelta(hours=AFRESH_HOUR)).date().isoformat()


def _path(rule: Rule, sport: str, market: str, book: str) -> str:
    return _feedstate.path(os.path.join(DIRNAME, f"{rule.name}-{sport}-{market}-{book}.json".lower()))


def _load(path: str, key: dict) -> tuple:
    """(what the file kept, "") when it was kept for `key`, or (None, why not)."""
    try:
        with open(path, encoding="utf-8") as fh:
            kept = json.load(fh)
    except FileNotFoundError:
        return None, "nothing kept yet"
    except (OSError, ValueError):
        return None, "the kept file could not be read"
    if not isinstance(kept, dict) or not (isinstance(kept.get("rows"), list) and isinstance(kept.get("top"), int)
                                          and isinstance(kept.get("count"), int)):
        return None, "the kept file could not be read"
    for name, why in (("v", "a new shape"), ("code", "new code"), ("db", "another history file"), ("day", "a new day")):
        if kept.get(name) != key[name]:
            return None, why
    return kept, ""


def _save(path: str, kept: dict) -> bool:
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(kept, fh)
        os.replace(tmp, path)
    except OSError:                 # not kept: the next look reads the market whole, as every look did
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        return False
    return True


def rows(conn, rule: Rule, sport: str, market: str, book: str) -> list | None:
    """The market's rows at one book that are the last of their kind by ``rule``, in no order; None when this is not
    the production history file, or one without the tape's index, and the caller reads the tape itself."""
    if not _logcache.enabled_for(conn):
        return None
    key = {"v": VERSION, "code": _logcache.code_hash(__file__), "db": _logcache.db_file(conn), "day": _today()}
    path = _path(rule, sport, market, book)
    kept, why = _load(path, key)
    cur = conn.cursor()
    cur.row_factory = None
    try:
        n, below, top = cur.execute(_COUNT, (kept["top"] if kept else 0, sport, market)).fetchone()
    except sqlite3.OperationalError as exc:
        if "no such index" not in str(exc):
            raise
        return None
    top = top or 0
    if kept and int(below) != kept["count"]:
        kept, why = None, "a kept price was written over or taken away"
    last = {}
    for r in kept["rows"] if kept else ():
        last[rule.of(r)] = (order(r), r)
    new, moved = 0, not kept or top != kept["top"]
    for r in cur.execute(_ROWS, (sport, market, book, kept["top"] if kept else -1, top)) if moved else ():
        new += 1
        if rule.asks(r):
            k, at = rule.of(r), order(r)
            if k not in last or at > last[k][0]:
                last[k] = (at, r)
    out = [r for _at, r in last.values()]
    if moved and not _save(path, {**key, "top": top, "count": n, "rows": [list(r) for r in out]}):
        why = (why + ", and it could not be kept").lstrip(", ")
    LAST[f"{sport} {market} {book}"] = (new, why)
    return out


def told() -> dict:
    """The last looks in few words: how many markets read their new rows alone, how many rows those were, and each
    market read whole, with why."""
    kept = [new for new, why in LAST.values() if not why]
    whole = {name: why for name, (_new, why) in LAST.items() if why}
    return {"kept": len(kept), "new_rows": sum(kept), **({"whole": whole} if whole else {})}
