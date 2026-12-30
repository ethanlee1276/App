"""Bet-tracking ledger + bankroll — the self-evaluation system.

Logs every recommendation the model makes, grades each against the real outcome
as results come in, and tracks running performance and bankroll over time. This
is the piece that answers, over a real season, "is the model actually any good?"

  * **Bankroll-aware sizing** — each unit is a configurable percent of the
    *current* bankroll, so dollar stakes scale with the roll (proper bankroll
    management); the model's fractional-Kelly ``stake_units`` sets how many units.
  * **Grading** — an Over hits when the actual clears the line; pushes are
    returned; P&L is computed from the American price.
  * **Reporting** — record (W-L-P), ROI, units and dollars won, closing-line
    value, and breakdowns by grade and market.

SQLite (stdlib), a separate ``data/ledger.db`` from the data warehouse. Logging
is idempotent per (sport, date, player, market).
"""

from __future__ import annotations

import contextlib as _contextlib
import datetime
import hashlib
import json
import functools as _functools
import math
import os
import re
import sqlite3
import statistics
import threading as _threading
import time as _time
from operator import itemgetter as _itemgetter
from pathlib import Path

from . import markets as _markets
from .db import column_exists_or_raise
from .odds import american_to_decimal

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "ledger.db"

#: Markets that settle against a GAME rather than a player's stat line —
#: the main lines. Everything not in here is a player prop.
#:
#: One list, two callers, on purpose. The settler needs it to know whether
#: to look for a games row or a player log; account_health needs it to score
#: product mix. A second copy would drift the day a market is added, and the
#: failure would be silent in both places at once.
GAME_MARKETS = ("moneyline", "total", "spread", "team_total")

#: Buckets that DO NOT grade from the history database, whatever market
#: name they wear.
#:
#: Both put something other than a player in the `player` column and both
#: grade somewhere else entirely: `predmarket` carries an exchange ticker
#: and is settled by resolve_predmarket against the exchange's own
#: settlements; `ufc` carries a fighter no player_game_logs row will ever
#: name and is settled by settle_ufc from the MMA results feed. A UFC pick
#: is also stored with market='moneyline', so every audit that selects on
#: GAME_MARKETS sweeps it up.
#:
#: THIS IS THE THIRD TIME THAT HAS COST SOMETHING. The no-show sweep
#: offered to void 104 live desk tickets as scratched lineup players
#: (2026-08-18). `why_open` aged 130 September contracts off their journal
#: date and called them stuck (2026-08-23). And the doctor's grade-evidence
#: check looked for a `games` row behind 11 settled UFC bets — there has
#: never been one, there never will be, and it named `--settle all` as the
#: fix, which cannot help. Every one of those was an audit asking a
#: question that is not true of these two buckets, so the answer lives at
#: module scope where the next audit will find it rather than inside
#: whichever function was written last.
GRADED_ELSEWHERE = ("predmarket", "ufc")

# ``category`` separates the headline record ('main' — picks we stand
# behind) from measurement-only buckets ('longshot' — the HR board, tracked
# to learn whether it finds value, never mixed into the record). It is part
# of the pick key so a player recommended AND watchlisted the same night
# journals in both buckets.
#
# THE PICK KEY is `bets_pick_key` below, not a table constraint. Until
# 2026-09-30 it was UNIQUE (sport, date, player, market, category), and
# every writer is INSERT OR IGNORE, so three different picks collapsed
# into the first one silently (audit A2-5): an MLB doubleheader's second
# game (leg 2 is a different game), the other SIDE of a market the model
# turned around on later in the day (a claim the board published and the
# record never held), and — deliberately still collapsed — the same pick
# re-quoted at a new price, where the FIRST price journaled is the claim.
# The key now carries `side` and `leg`; a re-quote the key still refuses
# is written to journal_dropped.jsonl beside the journal (`_insert_bet`).
_BETS_TABLE = """
CREATE TABLE IF NOT EXISTS bets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, sport TEXT, date TEXT, player TEXT, market TEXT,
    side TEXT, line REAL, book TEXT, odds INTEGER,
    projection REAL, hit_prob REAL, edge REAL, confidence REAL, grade TEXT,
    stake_units REAL, stake_dollars REAL,
    status TEXT DEFAULT 'open', actual REAL,
    pnl_units REAL, pnl_dollars REAL, closing_line REAL,
    category TEXT DEFAULT 'main',
    game_day TEXT, leg INTEGER
);
"""

#: One pick per (sport, settle key, player, market, bucket, side, game).
#: `leg` NULL is a single game and reads as leg 1, so a row written before
#: the schedule named a doubleheader and one written after it are the
#: same pick; only leg 2 is a new one. Side is upper-cased so an "Over"
#: from one writer is the "OVER" of another.
PICK_KEY_SQL = (
    "CREATE UNIQUE INDEX IF NOT EXISTS bets_pick_key ON bets "
    "(sport, date, player, market, category, "
    "UPPER(COALESCE(side, '')), COALESCE(leg, 1))")

#: The forecast log: what we said, when we said it, chained.
#:
#: "Permanent and time-stamped" is a promise until it is checkable. This
#: makes it checkable. Each row's hash covers the row's own content AND the
#: previous row's hash, so editing or deleting any past forecast changes
#: every hash after it — and `verify_forecast_log` finds the first break.
#: Publishing the head hash is what turns that into a public commitment:
#: a reader who wrote down last week's head can prove nothing before it
#: moved.
#:
#: It stores the FORECAST ONLY — never the outcome, the P&L or the closing
#: line. Those arrive later and would have to be written into a row that is
#: supposed to be frozen. The bets table remains the mutable record of what
#: happened; this is the immutable record of what was claimed beforehand.
_FORECAST_LOG = """
CREATE TABLE IF NOT EXISTS forecast_log (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    sealed_ts TEXT, bet_id INTEGER UNIQUE,
    ts TEXT, sport TEXT, date TEXT, player TEXT, market TEXT, side TEXT,
    line REAL, odds INTEGER, hit_prob REAL, category TEXT,
    prev_hash TEXT, hash TEXT
);
"""

#: WHAT THE HEADLINE SAID, AND WHEN IT CHANGED.
#:
#: `day_top_pick` names one pick across every league and the refresh
#: cycle republishes it every few minutes, overwriting the last answer.
#: So the day's claim exists only for as long as the current cycle, and
#: which league won a given day is nowhere on disk once tomorrow starts.
#: It cannot be recomputed afterwards either: the ranking turns on which
#: WITNESS backed the fair, and `bets` carries odds and edge but not
#: `evidence`.
#:
#: This is that history, and it deliberately settles nothing. There is a
#: real open question about what a "Top Pick" record should count — the
#: cross-league winner can legitimately change during the morning as more
#: leagues journal their picks, so "first cycle wins" favours whichever
#: league builds first while "last cycle wins" means the early reader saw
#: a headline that is not the one recorded. Both are answerable FROM this
#: table and neither is baked INTO it. Recording the sequence costs
#: nothing and keeps both doors open; not recording it closes both, one
#: day at a time, permanently.
#:
#: ONE ROW PER CHANGE, not per cycle. The dedupe is on the identity of
#: the claim — league plus the journal key plus whether it was a
#: below-bar lean — and not on price, because `odds_history` is already
#: the price tape and a second one here would bury the question this
#: table exists to answer under a few hundred re-quotes a day.
_TOP_PICK_LOG = """
CREATE TABLE IF NOT EXISTS top_pick_log (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, date TEXT, sport TEXT, player TEXT, market TEXT,
    side TEXT, line REAL, odds INTEGER, evidence TEXT, below_bar TEXT,
    note TEXT
);
"""

SCHEMA = _BETS_TABLE + _FORECAST_LOG + _TOP_PICK_LOG + """
CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT);
"""

#: EVERY CHANGE TO A JOURNALED ROW, KEPT (audit P0-1, 2026-09-30).
#:
#: The site audit found the journal honest by convention and not by
#: construction: twenty code paths rewrote settled rows — eight of them on
#: the five-minute loop — two deleted rows every night, and nothing kept
#: the old values. The forecast chain below proves what was CLAIMED; it
#: never looked at what happened to the row afterwards. So a re-grade, a
#: moved category or a deleted duplicate left no mark a reader could check.
#:
#: This is that mark. A DATABASE TRIGGER writes it, not the code paths,
#: for the reason `seal_forecasts` is a sweep: a hook on each writer is a
#: hook the next writer forgets, and a hand-typed UPDATE on the box would
#: skip every one of them. The trigger cannot be skipped by anything short
#: of dropping it, and `integrity_report` checks that it is still there.
#:
#: The rows are append-only (two more triggers refuse an edit or a delete
#: of a sealed row) and hash-chained by `seal_audit`, so the log of changes
#: is itself tamper-evident. `reason` is advisory: the code that knows why
#: it is writing says so through `audit_reason`, and a write nobody
#: labelled reads as NULL rather than as a guess.
_BETS_AUDIT = """
CREATE TABLE IF NOT EXISTS bets_audit (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    bet_id INTEGER, ts TEXT, action TEXT, reason TEXT,
    old TEXT, new TEXT, prev_hash TEXT, hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_bets_audit_bet ON bets_audit(bet_id);
"""

#: The columns a change to which is a change to the record: what was
#: claimed, what it was staked, how it was graded, what it closed at,
#: which book it counts in, and when it was published relative to the
#: game. Notes and tags (`why_note`, `loss_cause`, `team`, `evidence`)
#: are metadata and do not open an audit row. The tuple is part of the
#: trigger's SQL, so changing it means a new trigger name (the `_v1`).
AUDIT_FIELDS = ("sport", "date", "player", "market", "side", "line", "book",
                "odds", "hit_prob", "edge", "grade", "stake_units",
                "stake_dollars", "status", "actual", "pnl_units",
                "pnl_dollars", "closing_line", "closing_odds", "category",
                "game_day", "lead_min", "leg")

#: The fields a re-grade is reported on (`recent_regrades`).
REGRADE_FIELDS = ("status", "actual", "pnl_units", "stake_units", "side",
                  "line", "odds", "category", "closing_line", "closing_odds")

AUDIT_GENESIS = "qellys-bets-audit-v1"


def _audit_triggers_sql() -> str:
    def obj(prefix):
        return "json_object(" + ", ".join(
            f"'{f}', {prefix}.{f}" for f in AUDIT_FIELDS) + ")"
    changed = " OR ".join(f"OLD.{f} IS NOT NEW.{f}" for f in AUDIT_FIELDS)
    reason = "(SELECT value FROM config WHERE key='audit_reason')"
    now = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"
    return f"""
CREATE TRIGGER IF NOT EXISTS bets_audit_update AFTER UPDATE ON bets
WHEN {changed}
BEGIN
  INSERT INTO bets_audit (bet_id, ts, action, reason, old, new)
  VALUES (OLD.id, {now}, 'update', {reason}, {obj('OLD')}, {obj('NEW')});
END;
CREATE TRIGGER IF NOT EXISTS bets_audit_delete BEFORE DELETE ON bets
BEGIN
  INSERT INTO bets_audit (bet_id, ts, action, reason, old, new)
  VALUES (OLD.id, {now}, 'delete', {reason}, {obj('OLD')}, NULL);
END;
CREATE TRIGGER IF NOT EXISTS bets_audit_no_update BEFORE UPDATE ON bets_audit
WHEN OLD.hash IS NOT NULL
BEGIN
  SELECT RAISE(ABORT, 'bets_audit is append-only: a sealed row cannot change');
END;
CREATE TRIGGER IF NOT EXISTS bets_audit_no_delete BEFORE DELETE ON bets_audit
BEGIN
  SELECT RAISE(ABORT, 'bets_audit is append-only: rows cannot be deleted');
END;
"""


AUDIT_TRIGGERS = ("bets_audit_update", "bets_audit_delete",
                  "bets_audit_no_update", "bets_audit_no_delete")


def _install_audit(conn) -> None:
    """The audit table, its triggers, and the forecast log's version-2
    columns. Idempotent; runs from `connect` after every column the
    triggers name exists."""
    conn.executescript(_BETS_AUDIT + _audit_triggers_sql())
    for col, kind in (("v", "INTEGER"), ("lead_min", "REAL")):
        try:
            conn.execute(f"ALTER TABLE forecast_log ADD COLUMN {col} {kind}")
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)


#: THE LABEL IS THE CONNECTION'S OWN (2026-10-14). It used to be a row in
#: the shared `config` table, written at the top of the block and left
#: uncommitted so no other writer could see it — which made every labelled
#: block hold the journal's write lock from its first line to its last.
#: The settle pass is one such block, minutes long on the box, and every
#: board build that came to journal its picks in that time waited out the
#: 30-second busy timeout and gave up: "Bet journal skipped: database is
#: locked", 198 lock errors in three days, four of the last two runs of
#: every board's journal skipped. Now the label sits in a TEMP table (each
#: connection has its own, and writing it locks nothing in the journal),
#: and a TEMP trigger copies it onto this connection's audit rows. The
#: main trigger still reads `config` for a write nobody labelled, so a
#: hand-typed UPDATE on the box reads NULL exactly as before.
_AUDIT_CTX_SQL = """
CREATE TEMP TABLE IF NOT EXISTS audit_ctx (reason TEXT);
CREATE TEMP TRIGGER IF NOT EXISTS audit_ctx_label AFTER INSERT ON main.bets_audit
WHEN (SELECT reason FROM audit_ctx LIMIT 1) IS NOT NULL
BEGIN
  UPDATE bets_audit SET reason = (SELECT reason FROM audit_ctx LIMIT 1) WHERE seq = NEW.seq;
END;
"""


def _set_audit_ctx(conn, reason) -> None:
    conn.execute("DELETE FROM audit_ctx")
    if reason is not None:
        conn.execute("INSERT INTO audit_ctx (reason) VALUES (?)", (reason,))
    # Committed at once: the temp write opened a transaction, and one left
    # open would pin a read snapshot that turns this connection's next
    # journal write into an instant "database is locked".
    conn.commit()


@_contextlib.contextmanager
def audit_reason(conn, reason: str):
    """Label every journal write inside the block with `reason`.

    Nests: the outer label comes back when the inner block ends. The label
    is this connection's alone (see _AUDIT_CTX_SQL), so it never lands on
    another writer's row and never holds the journal's lock; the block's
    own writes are committed on the way out, as they always were. A
    connection without the audit table (or none) just runs the block
    unlabelled."""
    prev = None
    ok = conn is not None
    if ok:
        try:
            conn.executescript(_AUDIT_CTX_SQL)
            row = conn.execute("SELECT reason FROM audit_ctx LIMIT 1").fetchone()
            prev = row[0] if row else None
            _set_audit_ctx(conn, reason)
        except sqlite3.Error:
            ok = False
    try:
        yield
    finally:
        if ok:
            try:
                conn.commit()
                _set_audit_ctx(conn, prev)
            except sqlite3.Error:
                pass


def _audited(reason: str):
    """Decorator: run a journal writer under `audit_reason(conn, reason)`.
    The connection is the first positional argument or `conn=`."""
    def deco(fn):
        @_functools.wraps(fn)
        def inner(*args, **kwargs):
            conn = kwargs.get("conn", args[0] if args else None)
            if not isinstance(conn, sqlite3.Connection):
                return fn(*args, **kwargs)
            with audit_reason(conn, reason):
                return fn(*args, **kwargs)
        return inner
    return deco


#: THE NAME-SHAPE FALLBACK, READ ONCE A PASS (2026-11-07). A prop whose
#: player has no stat row under his own name reads every row of its day and
#: market and compares normalized names, and so does its neighbour-day read
#: and the regrade. A Saturday's open college props asked the same day's
#: file once per prop, every five-minute settle pass: the grading phase alone
#: ran 419 seconds on the box. Inside `name_index()` each (day, market) read
#: is normalized once and kept for the pass; outside it, nothing changes.
#: Per thread, and keyed by connection as well as by query, so an index
#: is never shared by two threads or read against another database.
_NAME_LOCAL = _threading.local()
_NAME_SQL = ("SELECT player, value, team, game_id FROM player_game_logs "
             "WHERE {where} AND market=?")


def _name_index_now() -> dict | None:
    """This thread's open name index, or None."""
    return getattr(_NAME_LOCAL, "index", None)


@_contextlib.contextmanager
def name_index():
    """Keep the name-shape fallback's reads for the length of this block
    (the settle pass's grade and regrade). The history file is only read
    inside one, so its rows cannot change under the index."""
    outer = _name_index_now()
    if outer is None:
        _NAME_LOCAL.index = {}
    try:
        yield
    finally:
        if outer is None:
            _NAME_LOCAL.index = None


#: WHERE A GRADING PASS'S TIME GOES (2026-11-07). The settle pass's phases
#: on the heartbeat put a game day's grading at six minutes of every pass,
#: and the phase is one call. `settle_from_history` keeps, per thread, the
#: seconds its costly reads took this pass: the purchased closes
#: (`closes`, one read of odds_history per sport and market graded), our
#: own snapshot file (`snapshot_read`: one read for the line, price and
#: same-book closes, `_PassSnapshots`, with `snapshot_reads` and
#: `snapshot_whole` counting them and `snapshot_from` the first day the
#: recent read serves; `same_book` the same book's lookups), the game
#: lines' closes, the no-show sweep and the
#: loss tagging, beside how many bets were open and the whole call
#: (`total`); what the named parts leave is finding each bet's stat row.
#: The settle pass carries them to the heartbeat (chores.settle.phases
#: .grade_parts) through `take_grade_parts`.
_GRADE_LOCAL = _threading.local()


def take_grade_parts() -> dict:
    """This thread's last grading pass by part (seconds, to 0.1), and
    forget it: ``{}`` when no pass has run since the last take."""
    parts = getattr(_GRADE_LOCAL, "parts", None) or {}
    _GRADE_LOCAL.parts = None
    return {k: (round(v, 1) if isinstance(v, float) else v) for k, v in parts.items()}


@_contextlib.contextmanager
def _grade_part(parts: dict, name: str):
    """Add this block's seconds to ``parts[name]``."""
    t0 = _time.monotonic()
    try:
        yield
    finally:
        _add_part(parts, name, t0)


def _add_part(parts: dict, name: str, t0: float) -> None:
    """Add the seconds since ``t0`` (a `time.monotonic`) to ``parts[name]``."""
    parts[name] = parts.get(name, 0.0) + (_time.monotonic() - t0)


def _name_rows(hist_conn, where: str, wargs, market: str, target: str) -> list:
    """The stat rows whose normalized player name is ``target`` among this
    day's ``market`` rows (``where``/``wargs``, as `_hist_where` builds them)."""
    from .sources.oddsapi import normalize_name
    sql = _NAME_SQL.format(where=where)
    args = (*wargs, market)
    index = _name_index_now()
    if index is None:
        return [c for c in hist_conn.execute(sql, args)
                if normalize_name(c["player"]) == target]
    key = (id(hist_conn), sql, args)
    idx = index.get(key)
    if idx is None:
        idx = {}
        for c in hist_conn.execute(sql, args):
            idx.setdefault(normalize_name(c["player"]), []).append(c)
        index[key] = idx
    return list(idx.get(target, ()))


DEFAULTS = {"starting_bankroll": "1000", "unit_pct": "1.0",
            "bankroll": "1000",
            # OFF unless deliberately turned on. A default that
            # silently stopped betting real money would be a worse
            # surprise than one that silently kept going.
            "paper_mode": "0"}


def _migrate(conn) -> None:
    """Rebuild a pre-category bets table in place, preserving every row.

    SQLite can't alter a UNIQUE constraint, so the one-time upgrade renames,
    recreates with ``category`` in the key, copies, and drops."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(bets)").fetchall()]
    if not cols or "category" in cols:
        return
    keep = ("id, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, edge, confidence, grade, stake_units, "
            "stake_dollars, status, actual, pnl_units, pnl_dollars, closing_line")
    conn.executescript(
        "ALTER TABLE bets RENAME TO bets_v1;\n"
        + _BETS_TABLE +
        f"INSERT INTO bets ({keep}, category) "
        f"SELECT {keep}, 'main' FROM bets_v1;\n"
        "DROP TABLE bets_v1;")


def _old_pick_key(conn) -> bool:
    """True while `bets` still carries a table-level UNIQUE constraint —
    the pre-2026-09-30 key without `side` and `leg`."""
    try:
        return any(r[3] == "u" for r in conn.execute("PRAGMA index_list(bets)"))
    except sqlite3.OperationalError:
        return False


def _rekey(conn, path) -> dict:
    """Rebuild `bets` without its old UNIQUE constraint, keeping every row,
    every id and the id sequence (audit A2-5).

    SQLite cannot drop a table constraint, so this is the documented
    rebuild: new table, copy, drop, rename — in ONE transaction, after a
    copy of the whole file is taken with the backup API, so a failure at
    any step leaves the journal exactly as it was and a file to compare.
    The audit triggers are dropped first (a DROP TABLE must not read as
    every bet deleted) and re-installed by `_install_audit` straight
    after. No row's content changes, so no audit row is owed; the day it
    happened is kept in config as `pick_key_v2`."""
    if not _old_pick_key(conn):
        return {"rebuilt": False}
    import time as _time
    backup = None
    if str(path) != ":memory:":
        bdir = Path(path).parent / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        backup = bdir / f"{Path(path).stem}-pre-pick-key-{_time.strftime('%Y%m%d-%H%M%S')}.db"
        dest = sqlite3.connect(str(backup))
        try:
            conn.commit()
            conn.backup(dest)
        finally:
            dest.close()
    info = conn.execute("PRAGMA table_info(bets)").fetchall()
    defs, names = [], []
    for _cid, name, ctype, notnull, dflt, pk in info:
        names.append(f'"{name}"')
        if pk:
            defs.append(f'"{name}" INTEGER PRIMARY KEY AUTOINCREMENT')
            continue
        d = f'"{name}" {ctype or ""}'.rstrip()
        if notnull:
            d += " NOT NULL"
        if dflt is not None:
            d += f" DEFAULT {dflt}"
        defs.append(d)
    keep = [r[0] for r in conn.execute(
        "SELECT sql FROM sqlite_master WHERE tbl_name='bets' AND sql IS NOT NULL "
        "AND type IN ('index', 'trigger') AND name NOT LIKE 'bets_audit_%'")]
    seq = conn.execute("SELECT seq FROM sqlite_sequence WHERE name='bets'").fetchone()
    n_before = conn.execute("SELECT COUNT(*) FROM bets").fetchone()[0]
    cols = ", ".join(names)
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("DROP TRIGGER IF EXISTS temp.bets_stamp_model_sha")
        for t in AUDIT_TRIGGERS[:2]:                   # the two ON bets
            conn.execute(f"DROP TRIGGER IF EXISTS {t}")
        conn.execute(f"CREATE TABLE bets_rekey ({', '.join(defs)})")
        conn.execute(f"INSERT INTO bets_rekey ({cols}) SELECT {cols} FROM bets")
        conn.execute("DROP TABLE bets")
        conn.execute("ALTER TABLE bets_rekey RENAME TO bets")
        if seq is not None:
            conn.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) "
                         "WHERE name='bets'", (seq[0],))
        for sql in keep:
            conn.execute(sql)
        n_after = conn.execute("SELECT COUNT(*) FROM bets").fetchone()[0]
        if n_after != n_before:
            raise sqlite3.DatabaseError(
                f"pick-key rebuild copied {n_after} of {n_before} rows")
        conn.execute("INSERT OR REPLACE INTO config (key, value) VALUES "
                     "('pick_key_v2', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    print(f"  journal re-keyed: {n_before} rows kept; side and leg are in "
          f"the pick key now" + (f" (backup {backup})" if backup else ""))
    return {"rebuilt": True, "rows": n_before, "backup": str(backup or "")}


def _ensure_pick_key(conn, path) -> None:
    """The pick key, on a journal of any age: rebuild off the old
    constraint once, then the index (a no-op every time after)."""
    _rekey(conn, path)
    conn.execute(PICK_KEY_SQL)


#: WHERE A REFUSED RE-QUOTE IS WRITTEN — beside the journal file.
DROPPED_LOG = "journal_dropped.jsonl"
DROPPED_MAX_BYTES = 5 * 1024 * 1024
_DROPPED_SEEN: set = set()


def _insert_columns(sql: str, params) -> dict:
    """Map an `INSERT ... (cols) VALUES (...)` onto its values: `?` takes
    the next parameter, anything else is the literal written in the SQL."""
    head, _, tail = sql.partition(") VALUES (")
    cols = [c.strip() for c in head[head.index("(") + 1:].split(",")]
    vals, depth, cur = [], 0, ""
    for ch in tail[:tail.rindex(")")]:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            vals.append(cur.strip()); cur = ""
        else:
            cur += ch
    vals.append(cur.strip())
    it, out = iter(params), {}
    for c, v in zip(cols, vals):
        # An expression around parameters (`UPPER(?)`) consumes each of
        # them; the column is read as the first — close enough for a log.
        taken = [next(it) for _ in range(v.count("?"))]
        out[c] = taken[0] if taken else v.strip("'")
    return out


def _db_file(conn) -> str:
    try:
        for row in conn.execute("PRAGMA database_list"):
            if row[1] == "main":
                return row[2] or ""
    except sqlite3.Error:
        pass
    return ""


class _Skipped:
    """What `_insert_bet` hands back for a row it chose not to write."""
    rowcount = 0
    lastrowid = None


#: THE MEASUREMENT BUCKETS KEEP ONE SIDE A DAY. Side joined the pick key
#: for the claims a reader is shown (picks, the Most Likely board, the
#: Pick of the Day): the other side, later in the day, is a second claim
#: and the record should hold it. The samplers are not claims. Their
#: docstrings have always said "one journal key per player and market"
#: and both sides of one prop flagged on one day is the same observation
#: twice, graded as a guaranteed split. These writers pass one_side=True.
def _side_taken(conn, row: dict) -> bool:
    """Is the OTHER side of this row already journaled today? (The same
    side goes on to the insert, which refuses it and logs a re-quote.)"""
    return conn.execute(
        "SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? "
        "AND category=? AND COALESCE(leg, 1)=? AND UPPER(COALESCE(side, '')) != ? LIMIT 1",
        (row.get("sport"), row.get("date"), row.get("player"), row.get("market"),
         row.get("category") or "main", row.get("leg") or 1,
         str(row.get("side") or "").upper())).fetchone() is not None


def _insert_bet(conn, sql: str, params, one_side: bool = False):
    """Every journal writer's INSERT OR IGNORE, with the ignore made
    visible (audit A2-5). A row the pick key refuses because the SAME pick
    is already journaled at the same line and price is the normal case on
    a five-minute loop and says nothing. One refused at a DIFFERENT line
    or price is a re-quote the record will not hold — the first price is
    the claim, by design — and it is written once per process to
    journal_dropped.jsonl beside the journal, with the row it lost to.
    The log never raises: a journal write must not fail over its own
    diary."""
    if one_side and _side_taken(conn, _insert_columns(sql, params)):
        return _Skipped()
    cur = conn.execute(sql, params)
    if cur.rowcount:
        return cur
    try:
        row = _insert_columns(sql, params)
        side = str(row.get("side") or "").upper()
        leg = row.get("leg") or 1
        kept = conn.execute(
            "SELECT id, line, odds, ts FROM bets WHERE sport=? AND date=? "
            "AND player=? AND market=? AND category=? "
            "AND UPPER(COALESCE(side, ''))=? AND COALESCE(leg, 1)=?",
            (row.get("sport"), row.get("date"), row.get("player"),
             row.get("market"), row.get("category") or "main", side,
             leg)).fetchone()
        if kept is None:
            return cur
        same = (kept[1] == row.get("line")
                and (kept[2] or 0) == int(row.get("odds") or 0))
        if same:
            return cur
        key = (row.get("sport"), row.get("date"), row.get("player"),
               row.get("market"), row.get("category"), side, leg,
               row.get("line"), row.get("odds"))
        if key in _DROPPED_SEEN:
            return cur
        _DROPPED_SEEN.add(key)
        where = _db_file(conn)
        if not where:
            return cur
        log = Path(where).parent / DROPPED_LOG
        if log.exists() and log.stat().st_size > DROPPED_MAX_BYTES:
            log.replace(log.with_suffix(".jsonl.1"))
        entry = {"ts": datetime.datetime.now(datetime.timezone.utc)
                 .isoformat(timespec="seconds"),
                 "sport": row.get("sport"), "date": row.get("date"),
                 "player": row.get("player"), "market": row.get("market"),
                 "category": row.get("category") or "main", "side": side,
                 "leg": leg, "line": row.get("line"), "odds": row.get("odds"),
                 "book": row.get("book"), "kept_id": kept[0],
                 "kept_line": kept[1], "kept_odds": kept[2], "kept_ts": kept[3]}
        with log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except Exception:                                         # noqa: BLE001
        pass
    return cur


#: Journals this PROCESS has already brought up to schema, and the
#: `PRAGMA schema_version` each was left at (see `db.needs_schema`). Kept
#: apart from `db._SCHEMA_DONE` because the two modules own different
#: schemas over what may be different files; one shared map would let a
#: journal connection skip its work on the strength of a history
#: connection having run something else.
_SCHEMA_DONE: dict = {}


#: The repository root (data/models lives under it).
ROOT_DIR = Path(__file__).resolve().parents[1]

_MODEL_DIGEST: dict = {}


def models_digest(folder: str | Path | None = None) -> str:
    """Eight hex characters naming the model files as they stand: every
    file directly under data/models (gitignored, so the commit alone does
    not say which fit priced a row). Re-hashed only when a file's size or
    mtime moves, so asking per connection costs a directory listing.

    A FILE BEING SAVED IS NOT A MODEL YET (2026-12-29). The fitters write
    "<name>.tmp" and rename it, and one renamed between the listing and the
    look at its size raised FileNotFoundError out of `connect`, so whatever
    was opening the journal at that moment failed. The half-written copy is
    left out, and so is a file that goes while this is looking."""
    import hashlib as _hl
    folder = Path(folder) if folder is not None else ROOT_DIR / "data" / "models"
    try:
        named = sorted(f for f in folder.iterdir() if f.suffix != ".tmp")
    except OSError:
        named = []
    files, stats = [], []
    for f in named:
        try:
            if f.is_file():
                st = f.stat()
                stats.append((f.name, st.st_size, st.st_mtime_ns))
                files.append(f)
        except OSError:
            continue
    key = (str(folder),) + tuple(stats)
    if key not in _MODEL_DIGEST:
        h = _hl.sha256()
        for f in files:
            h.update(f.name.encode() + b"\0")
            try:
                h.update(f.read_bytes())
            except OSError:
                pass
        _MODEL_DIGEST.clear()
        _MODEL_DIGEST[key] = h.hexdigest()[:8]
    return _MODEL_DIGEST[key]


_CODE_SHA: list = []


def model_sha() -> str:
    """WHAT PRICED THIS ROW (audit 2026-09-30, B8-2): "<commit>[+dirty]:<models>".

    The commit is read once per process — the code a process runs is the
    code it loaded, and an update restarts it. The model digest is read
    per call because the weekly fitters rewrite those files under a
    running process."""
    if not _CODE_SHA:
        from .calibhistory import code_version
        _CODE_SHA.append(code_version() or "nogit")
    return f"{_CODE_SHA[0]}:{models_digest()}"


def _stamp_model_sha(conn) -> None:
    """A per-connection TEMP trigger that stamps `model_sha` on every row
    inserted into `bets` without one — every insert path, present and
    future, with nothing to remember. Only rows stamped as written in the
    last day: a row copied in from an old table (a migration's INSERT ...
    SELECT) was not priced by this code and must not be told it was.
    `model_sha` is not an audited field, so the stamp opens no audit row."""
    sha = model_sha().replace("'", "''")
    try:
        conn.execute("DROP TRIGGER IF EXISTS temp.bets_stamp_model_sha")
        conn.execute(
            "CREATE TEMP TRIGGER bets_stamp_model_sha AFTER INSERT ON bets "
            "WHEN NEW.model_sha IS NULL AND NEW.ts >= "
            "strftime('%Y-%m-%dT%H:%M:%S', 'now', '-1 day') "
            f"BEGIN UPDATE bets SET model_sha = '{sha}' WHERE id = NEW.id; END")
    except sqlite3.OperationalError:
        pass                  # a connection without the column: nothing to stamp


def change_stamp(path: str | Path | None = None) -> tuple:
    """What says the journal changed: the (mtime, size) of the file and of its write-ahead log.

    A settle commits into the log first (WAL, engine/db.tune) and the file itself moves only when the log is
    checkpointed into it, so the file's own time alone can stand still over fresh settles (step AGP, 25 November
    2026). A copy of an answer kept against this pair is answered again until a write lands in either."""
    base = str(path if path is not None else DEFAULT_DB)
    out = []
    for f in (base, base + "-wal"):
        try:
            st = os.stat(f)
            out.append((st.st_mtime_ns, st.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    # WAL + a busy timeout, from the one place that explains why — see
    # engine/db.tune(). The refresher journals this file while the
    # settler grades and the server answers /api/record off it.
    from .db import tune as _db_tune
    # DEFAULT_DB is resolved at call time, not bound at import — a test (or
    # anything else) that repoints the module's DEFAULT_DB must actually win.
    path = Path(path if path is not None else DEFAULT_DB)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    _db_tune(conn)
    # ONCE PER FILE PER PROCESS. The schema script and the ALTER probes
    # below are all writes, they all take the exclusive lock, and after
    # the first connection in a process they all do nothing. See
    # `db.needs_schema` for what that cost on the droplet.
    from .db import needs_schema as _needs_schema
    if not _needs_schema(conn, path, _SCHEMA_DONE):
        _stamp_model_sha(conn)
        return conn
    _migrate(conn)
    conn.executescript(SCHEMA)
    # Doubleheader leg (1/2) — lets the settler grade a DH bet against the
    # RIGHT game's stat line. NULL = single game or pre-migration row.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN leg INTEGER")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # Projected vs actual minutes — the basketball spec calls this the
    # single fastest diagnostic, and it is: if losses cluster on minutes
    # misses the rotation pipeline is broken, and if the minutes were right
    # and the results weren't, it's efficiency or variance. No other pair
    # of columns separates those two failure modes.
    # Minutes from bet log to the game's scheduled start (capture_lag) and
    # the hr_env dimensions: the park's HR index, signed wind toward CF at
    # pick time (+out/−in, NULL = unknown or indoors), and the roof state.
    # NULL = unknown at pick time (or pre-migration row).
    # …plus lineup_status: the batting slot at pick time (0 = not listed,
    # NULL = unknown/not a batter prop) and whether the card was official
    # or projected — the PA half of every batter prop, journaled.
    # …plus the three columns that make a corrected market refittable.
    # hit_prob is the claim AFTER both corrections — the calibration
    # temperature and the shrink toward the market — so a temperature
    # refitted on it would be a correction learned from corrected claims.
    # raw_prob is the same claim before the market shrink, and cal_temp /
    # cal_bias are the correction that was live when the row was logged;
    # calibrate.undo_temperature inverts the pair exactly. Captured now so
    # the history exists whenever that refit is actually wanted.
    #
    # The contract for any future refit is `cal_temp IS NOT NULL`: a row
    # that records its correction can be un-corrected, and one that does
    # not, cannot. NULL means pre-migration, or one of the paper-track
    # buckets (pricedout / loose / longshot), which write their own
    # inserts and do not capture this. Those rows are excluded rather than
    # assumed uncorrected — assuming is how the compounding starts.
    # …and closing_odds, which is what makes CLV work at all on a book like
    # this one. closing_line measures movement in LINE points, and a
    # home-run prop is quoted OVER 0.5 and closes at 0.5 — it cannot move.
    # On a journal that is two-thirds home runs, 84% of CLV readings were
    # ties by construction and the average was computed off whatever few
    # markets happened to have a movable line. Those markets move on PRICE,
    # the snapshots have carried it all along, and nothing read it.
    for col in ("proj_minutes", "actual_minutes", "lead_min", "park_hr",
                "wind_out", "roofed", "lineup_slot", "lineup_conf",
                "rest_days", "body_clock", "pen_own", "pen_opp",
                "raw_prob", "cal_temp", "cal_bias", "closing_odds",
                # The FIELD's fair at pick time, and how many books it
                # was. `edge` is measured against the book we shopped
                # to, which moves the benchmark with the outlier; this
                # is what it would have been measured against instead.
                # Evidence only — nothing prices from it. bookcheck.py.
                # WHICH BOOK LED the move against or with us, as a flag:
                # 1 when a sharp book went first, 0 when a recreational
                # one did, NULL when nothing moved. Journaled so the miner
                # can test §4's claim that the first mover carries the
                # information. Evidence only — nothing prices from it.
                "move_first_sharp",
                # §5's velocity tell: mph against his own recent baseline,
                # NULL on every row it was not measured for (hitter props,
                # and pitchers without a comparable baseline). NULL is not
                # "steady" — see losspatterns.velo_band.
                "velo_delta",
                # How deep he has been GOING, averaged over recent starts —
                # a projection knowable at pick time. Never tonight's
                # actual depth: that is the future when the bet is placed.
                "tto_proj",
                # §6's coverage tell: the OPPOSING defence's zone rate,
                # 0-1, from participation data already played. NFL props
                # only, NULL everywhere else — and NULL is not "balanced",
                # see losspatterns.coverage_band.
                "opp_zone_rate",
                "fair_consensus", "consensus_books",
                # The de-vigged CLOSE for the bet's own side (audit P1-2):
                # the field at close, the same kind of number as
                # `fair_consensus` at pick time, so CLV can compare the
                # field with the field instead of our shopped price with
                # the median. NULL where the close was one-sided.
                "closing_fair",
                # What line movement DID to this pick, which nothing
                # recorded until 2026-08-07. engine/quality.apply_movement
                # shifts the score by +/-4 (+/-7 on steam), can raise the
                # letter, and REJECTS the pick outright when the drop puts
                # it under 70 — while linemoves.py's docstring said for
                # months that movement was "purely informational … because
                # we haven't measured its predictive value on our own
                # picks yet". It was never informational, and the reason
                # given for believing it was is the reason this column has
                # to exist: you cannot measure a signal you do not store.
                #
                # move_delta is the signed quality points actually applied,
                # NULL when no movement was observed for the prop. Rejected
                # picks land in the `loose` bucket carrying a negative one,
                # which is what makes the veto's own record readable.
                "move_delta", "move_steam",
                # THE BOARD'S CHANCE BEFORE THE PRICE TOOK BACK ITS GAP
                # (likelyboard.trust_price, 2026-10-17), NULL where it did
                # not: `hit_prob` is what the page showed, and this is what
                # pricetrust.py re-tests the rule on, picks made after it.
                "trust_from",
                # WHO STEPS UP (engine/stepup, step AEC, 24 November 2026): the teammate step the pick was priced
                # with (engine/teammates' `mate_card`, applied), NULL where none moved it, so the record says how
                # the picks a teammate's absence raised have done. Stamped by `_stamp_team`; nothing back-fills.
                "mate_mult"):
        try:
            conn.execute(f"ALTER TABLE bets ADD COLUMN {col} REAL")
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    try:
        # The measured cause of a loss (engine/causes.py): "blowout (…)",
        # "short run (…)", or "variance". NULL = not yet swept.
        conn.execute("ALTER TABLE bets ADD COLUMN loss_cause TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # §11's human layer: the tag is a controlled vocabulary (mineable),
    # the note is free text (readable). engine/whytags.py owns the menus.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN why_tag TEXT")
        conn.execute("ALTER TABLE bets ADD COLUMN why_note TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # THE DAY THE GAME WAS ACTUALLY PLAYED, beside the settle key.
    #
    # `date` is a JOIN KEY, not a calendar date, and for the NFL it is a
    # week label — "2026-W01", from nflverse's slate key. That is not an
    # oversight to fix in place: NFL results are filed in the history DB
    # under season + period "001", `_hist_where` resolves the label onto
    # them, and this file already says twice what happens if you put an
    # ISO day there instead — "a TD bet dated with the game's ISO Sunday
    # would query a period nothing is filed under and sit open forever".
    #
    # So the settle key stays, and the calendar gets a column of its own.
    # Everything that asks a DATE question — the profit calendar, the
    # equity curve, every `date >= ?` window — was reading the join key
    # and getting a label, which does three things at once:
    #
    #   * every Week 1 bet collapses into one bucket on the calendar;
    #   * "W" sorts above every digit, so that bucket lands at the far
    #     right of the curve no matter when the games were played;
    #   * `date >= '2026-08-01'` is TRUE for every week label ever
    #     written, so a one-month window silently contains every NFL bet
    #     in the journal.
    #
    # NULL on every row written before this column existed, which is what
    # `day_expr` below falls back for.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN game_day TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # THE PLAYER'S TEAM, 2026-09-14. Five college rows sat open because
    # the player had no earlier stat row to read a team off, and without
    # a team the settler cannot find his game. Stamped by `_stamp_team`
    # at every prop writer; NULL on rows written before it existed.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN team TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    try:
        # WHICH WITNESS SAID THE PRICE WAS WRONG — "exchange", "sharp",
        # "market" or "model" (`potd.evidence`).
        #
        # THE JOURNAL RECORDED FIFTY-SEVEN COLUMNS AND NOT THIS ONE.
        # `raw_prob`, `cal_temp`, `cal_bias`, `closing_odds`,
        # `fair_consensus`, `move_delta`, `velo_delta`, `opp_zone_rate` —
        # every signal somebody thought to store, and never the one that
        # says what the bet was selected ON. So "are the sharp-anchored
        # rows carrying the book, and the model rows dragging CLV to
        # -0.12?" could not be asked of the record at all, by any query,
        # and the Edge book's 828 settled rows cannot answer it.
        #
        # This module has already learned the lesson three times and
        # written it down each time: `cal_temp` exists because "you
        # cannot measure a signal you do not store"; `shrink_in_force`
        # because "a row that does not remember what priced it cannot be
        # re-judged"; `move_delta` because movement was called "purely
        # informational" for months while it was rejecting picks. This is
        # the fourth.
        #
        # ONLY THE BOOKS THAT PRICE AGAINST A FAIR WRITE IT, and that
        # boundary is deliberate rather than another forgotten column
        # (see `game_day`, which eight of eleven inserts omitted). A
        # witness is the answer to "whose number says this price is
        # wrong", and a long shot, a prediction market, a form pick or a
        # UFC card is not selected that way. Stamping them "model" would
        # be inventing a fact about how they were chosen. The rule is
        # pinned in tests/test_the_journal_remembers_its_witness.py.
        #
        # IT ONLY PAYS FORWARD: nothing retro-fills the rows already
        # settled, it makes the question answerable from here on.
        conn.execute("ALTER TABLE bets ADD COLUMN evidence TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # WHAT PRICED THIS ROW (audit 2026-09-30, B8-2) — see `model_sha`.
    # NULL on every row written before it; nothing back-fills a guess.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN model_sha TEXT")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # WHAT THE VENUE KEPT, in basis points of the stake (audit 2026-09-30,
    # B7-1). Exchange rows only; NULL on a sportsbook and on every row
    # written before fees were counted.
    try:
        conn.execute("ALTER TABLE bets ADD COLUMN fee_bps INTEGER")
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # The pick key (audit A2-5) — after every column exists, before the
    # audit triggers, which the one-time rebuild drops and this re-installs.
    _ensure_pick_key(conn, path)
    conn.execute(POTD_INDEX_SQL)         # it names `game_day`, so after that column too
    # The audit trail and the forecast log's version-2 columns — AFTER
    # every column the triggers name exists, BEFORE the first sweep below
    # writes, so that sweep's changes are logged like any other.
    _install_audit(conn)
    # THE BENCH, APPLIED WHEREVER THE LEDGER OPENS. Idempotent, and a
    # sweep rather than a command for the reason `seal_forecasts` is one:
    # a manual step gets run on one machine and forgotten on the next.
    # Never fatal — a benched league still in the headline is wrong, but
    # a ledger that will not open is worse.
    try:
        bench_existing(conn)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  benched leagues not applied ({type(exc).__name__}: "
              f"{exc}) — WNBA rows may still be in the headline record")
    # ONLY THE MISSING DEFAULTS ARE WRITTEN (the box, 2026-10-06: the close
    # repair died at this INSERT with "database is locked" while the settler
    # held the write lock). Every key is normally there already, and a read
    # never waits in WAL mode; asking for the lock to change nothing lost it.
    have = {r[0] for r in conn.execute("SELECT key FROM config").fetchall()}
    for k, v in DEFAULTS.items():
        if k not in have:
            conn.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    # AFTER every migration above, never before: the schema work is itself
    # a schema change, so a version recorded up front is the one we were
    # about to move off.
    from .db import mark_schema as _mark_schema
    _mark_schema(conn, path, _SCHEMA_DONE)
    _stamp_model_sha(conn)
    return conn


# --- config / bankroll ------------------------------------------------------
def get_cfg(conn, key: str) -> str:
    row = conn.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
    return row[0] if row else DEFAULTS.get(key, "")


def set_cfg(conn, key: str, value) -> None:
    conn.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()


# --- the calendar day, kept apart from the settle key -----------------------

#: A real calendar day and nothing else. `date.fromisoformat` is NOT a
#: validator here: on Python 3.11+ it accepts "2026-W01" and returns
#: 2025-12-29 without complaint, so a parse-only guard would hand the
#: calendar a confident wrong answer instead of no answer. Shape first.
_ISO_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def game_day_for(row: dict, slate_date: str = "") -> str:
    """The calendar day this bet's game is played, or "" if unknowable.

    Tried in order of how directly each field means "the day this game
    is played": the row's own `game_date` (the NFL's comes from
    nflverse's `gameday`, a real local date), then the row's `date`,
    then the slate's. Every candidate goes through the shape check, so a
    week label falls through to the next one rather than becoming a day.

    `commence_time` IS DELIBERATELY NOT CONSULTED, though every odds row
    carries one. It is a UTC instant, and a Sunday-night kickoff is
    00:20Z on Monday — slicing ten characters off it files half the NFL
    week on the wrong day. That is the same UTC drift `_journal_longshot_rows`
    already documents costing thirty home-run bets their settle.
    """
    for cand in (row.get("game_date"), row.get("date"), slate_date):
        text = str(cand or "").strip()
        if _ISO_DAY_RE.match(text):
            return text
    return ""


def day_expr(table: str = "") -> str:
    """SQL for "the day this bet belongs to", for grouping and windowing.

    ONE EXPRESSION, because there are several readers and they must agree
    — a calendar that buckets one way and a footer that sums another is
    the disagreement `pnl_curve`'s own comment was written about.

    Falls back to `date` for rows journalled before `game_day` existed.
    That leaves the NFL's old week-labelled rows exactly where they were,
    which is wrong but is not made wrong BY this: they carry no day, and
    inventing one would be worse than showing the label. `--backfill-days`
    is what actually moves them.
    """
    p = f"{table}." if table else ""
    return f"COALESCE(NULLIF({p}game_day, ''), {p}date)"


def newest_first(table: str = "") -> str:
    """SQL's ORDER BY for "newest first": the day the game was played, not the label the row is filed under.

    THE NFL FILES BY WEEK, AND A WEEK SORTS AFTER EVERY DATE ("2026-W16" > "2026-12-28"). Ordered by `date`, the
    Record's lists across leagues held NFL rows and nothing else from September on: on 29 December 2026 all sixty of
    "Settled bets, newest first", all forty of the report picks' and all forty of Over/Under's were week 16's, and the
    basketball and hockey graded the night before were on none of them. A row that never had a game day has only its
    label to go by, and stands after every dated one."""
    p = f"{table}." if table else ""
    return (f"CASE WHEN {p}game_day > '' THEN {p}game_day WHEN {p}date GLOB '????-??-??*' THEN {p}date ELSE '' END DESC, "
            f"{p}date DESC, {p}id DESC")


def _newest_key(r) -> tuple:
    """`newest_first` over rows already read (each with its ``day``, ``date`` and ``id``), for `max` and `sorted`."""
    day = str(r["day"] or "")
    return (day if _ISO_DAY.match(day) else "", str(r["date"] or ""), int(r["id"]))


def set_paper_mode(conn, on: bool) -> None:
    """Stop (or resume) putting money on the picks.

    Deliberately a stored config value rather than a command-line flag on
    the nightly build: the whole point is that it survives until it is
    deliberately turned off, and a flag has to be remembered every night
    by the person who least wants to think about it.
    """
    set_cfg(conn, "paper_mode", "1" if on else "0")


def paper_mode(conn) -> bool:
    return str(get_cfg(conn, "paper_mode") or "0") == "1"


def configure_bankroll(conn, starting: float | None = None, unit_pct: float | None = None) -> None:
    if starting is not None:
        set_cfg(conn, "starting_bankroll", starting)
        set_cfg(conn, "bankroll", starting)     # reset current to starting
    if unit_pct is not None:
        set_cfg(conn, "unit_pct", unit_pct)


def bankroll(conn) -> float:
    return float(get_cfg(conn, "bankroll"))


# --- logging ----------------------------------------------------------------
# Markets that are long shots by nature — plus-money, low-probability
# swings. They are measured in their own bucket at a flat nominal stake
# and must NEVER enter the headline record: a board of +650 home-run
# darts loses most nights by design, and mixing that into the main W-L
# and ROI makes the record describe the dart board instead of the picks
# the model actually stands behind. ``log_longshots`` journals them.
LONGSHOT_MARKETS = {"home_runs", "anytime_td", "first_td", "first_basket",
                    # The NBA's double-doubles and triple-doubles (engine/nbadoubles, 7 December 2026).
                    "double_double", "triple_double"}


#: Game markets whose cards are priced through `engine.gamebets.temper`,
#: i.e. every one that answers to a measured market haircut.
SHRUNK_GAME_MARKETS = ("moneyline", "spread", "total", "team_total")


@_audited("void_unmeasured")
def void_unmeasured_game_bets(conn, sport: str = "nfl",
                              markets=SHRUNK_GAME_MARKETS,
                              dry_run: bool = True) -> list:
    """Void OPEN game bets that were priced before the haircut was measured.

    Ethan, 2026-08-30: "i would say void them, we should only be tracking
    new nfl bets that created by the new models we are currently working
    on."

    WHICH ROWS, AND WHY THEY ARE IDENTIFIABLE. `gamebets.temper` shrinks a
    claim toward the close, and the credibility ceiling refuses any raw
    disagreement over MAX_CREDIBLE_EDGE first — so the largest edge that
    can survive is 0.10 x shrink. At every value `engine.gamecal` has
    actually measured that caps a game edge at 0.003 to 0.009; only the
    0.5 fallback, in force before anything was measured, reaches 0.05.
    An open game bet whose edge sits above the measured ceiling therefore
    could not have been priced by the model that ships.

    `cal_temp` records the haircut on every card written after 2026-08-30,
    so newer rows say this about themselves. Older ones are identified by
    the arithmetic instead, which is why this reads the edge rather than
    trusting a column that did not exist when they were written.

    VOIDED, NOT DELETED. The row stays with status='void', zero P&L and a
    note saying what happened — a record that loses its own history is
    worse than one that carries an explained mistake, and the next person
    to wonder why NFL game bets start in September deserves the answer.

    Returns the rows it touched; `dry_run` leaves them alone.
    """
    from .gamebets import MAX_CREDIBLE_EDGE
    from .gamecal import shrink_for
    marks = ",".join("?" * len(markets))
    rows = conn.execute(
        f"SELECT id, market, ts, edge, stake_units, grade FROM bets "
        f"WHERE sport=? AND market IN ({marks}) "
        f"AND status NOT IN ('won','lost','void') ORDER BY ts",
        (sport, *markets)).fetchall()
    hit = []
    for r in rows:
        # A TEAM TOTAL IS PRICED WITH THE TOTAL'S HAIRCUT.
        # `gamebets.price_team_total` passes market="total" to `temper`,
        # so asking gamecal for a "team_total" key returns None and the
        # row is skipped — which would have left three of the twelve
        # standing while their nine siblings were voided.
        key = "total" if r["market"] == "team_total" else r["market"]
        shrink = shrink_for(sport, key)
        if shrink is None:
            # Nothing measured for this market even now: the fallback is
            # still in force, so its rows are not evidence of a SUPERSEDED
            # calibration and this is not the tool for them.
            continue
        ceiling = MAX_CREDIBLE_EDGE * float(shrink)
        if float(r["edge"] or 0.0) <= ceiling:
            continue
        hit.append({"id": r["id"], "market": r["market"], "ts": r["ts"],
                    "edge": float(r["edge"] or 0.0), "ceiling": ceiling,
                    "stake_units": float(r["stake_units"] or 0.0)})
    if not dry_run and hit:
        note = ("Voided 2026-08-30: priced on the 0.5 market-haircut guess "
                "before engine.gamecal measured one. The measured haircut "
                "caps a game edge far below this row's, so the model that "
                "ships could not have placed it.")
        conn.executemany(
            "UPDATE bets SET status='void', pnl_units=0, pnl_dollars=0, "
            "why_note=? WHERE id=?",
            [(note, h["id"]) for h in hit])
        conn.commit()
    return hit


def journal_skip_reason(r: dict, only_recommended: bool = True,
                        kick: dict | None = None, now=None) -> str | None:
    """Why this recommendation will NOT be journaled — or None if it will.

    ``kick`` is the board's team → kickoff map (`_kickoff_map`) for the
    in-play refusal at the end, ``now`` a clock for tests.

    The four conditions below used to live inline in the loop, which meant
    the only way to find out why a pick shown on the board never reached
    the journal was to read the loop and reason about it. A prop can be
    displayed as recommended and still be skipped here, and when that
    happens it is invisible everywhere downstream: no journal row, no
    Record entry, and nothing on the Live tab while its game is running.

    Naming it in one place lets --why-pick report the real reason instead
    of a guess, and lets the loop below use the same function, so the
    explanation cannot drift from the behaviour.
    """
    # A pick the record alone refused goes on paper (engine/paperhold): it
    # is journaled, at the measurement stake, so these two do not strand it.
    held = record_held(r)
    if only_recommended and not r.get("recommended") and not held:
        return f"not recommended (grade {r.get('grade', '?')})"
    if r.get("has_market") is False:
        return ("no real book price — the edge is against a proxy line, and "
                "journaling it would put fictional P&L in the record")
    if r.get("market") in LONGSHOT_MARKETS:
        return f"{r.get('market')} is a long shot — journaled to its own bucket"
    stake = float(r.get("stake_units", 0) or 0)
    if stake <= 0 and not held:
        return ("stake is 0.00u — Kelly says this price is not beatable at "
                "our probability, so there is no bet to record")
    return in_play_reason(r, kick, now)


#: THE MOST LIKELY BOOKS, WHERE EVERY ROW IS A BOARD'S OWN PRE-GAME CLAIM (step AEF, 24 November 2026). The window
#: below lets a row far past its kickoff through as history, and nothing that journals is a replay (every caller is
#: a live build), yet the loss miner found 113 NFL catches and 83 receiving-yards picks on the board and the bold
#: book journaled after their game's start, said 78% and 74%, hit 53% and 49%: a week's board rebuilt after the
#: scoreboard had moved on, its finished games read as not started (rules.clock_says_started answers False past the
#: window). A claim made after the game is no claim, so in these books a row is refused from its own kickoff to
#: STRICT_START_WINDOW_MIN after it: longer than any board's slate lives (a board reads back only its own slate,
#: likely.previous_board, and an NFL slate is its week), while a row older than that is still history, a fixture or
#: a replay, as the window below calls it. The parlays' legs keep that window: a ticket is journaled only when every
#: leg has its row.
STRICT_START_CATEGORIES = ("likely", "likely_live", "board", "bold", "held", "td_scenario", "matchup_td",
                           "matchup_prop", "plan_gap")
STRICT_START_WINDOW_MIN = 7 * 24 * 60


def in_play_reason(r: dict, kick: dict | None = None, now=None, strict: bool = False) -> str | None:
    """Why this row cannot be journaled NOW: its game is under way, or over.

    THE JOURNAL IS THE LAST LINE OF DEFENCE, and on 2026-09-14 it had no
    line here at all. Broncos at Chiefs kicked off at 8:15pm; the NFL
    build ran at 8:52pm, 10:32pm and 10:51pm with every game "scheduled"
    (the launcher never passed `--live`, so nothing upstream knew), and
    this journal placed Adam Trautman over 1.5 receptions in the first
    quarter, Bo Nix over 217.5 passing yards and Evan Engram over 3.5
    receptions in the third, and a game-total under 48.5 in the fourth
    with 41 points already on the board. Every one of them a pre-game
    price taken in play, on the public record.

    THREE WITNESSES, ANY ONE ENOUGH. The row's own `live` and `started`
    flags (the pipeline's, from the scoreboard overlay) and the game's
    own kickoff by the clock — `_lead_min`, the same derivation that
    stamps `lead_min` on every row, read against `rules.IN_PLAY_WINDOW_MIN`:
    inside that window after kickoff a price is being taken in play or
    after the whistle; past it the row is history (a replay, a
    backtest), which the price ceilings already keep off a live board.
    A row with no clock and no flag answers None, as `_lead_min` does —
    refusing on a missing field would refuse real bets.
    """
    from .rules import IN_PLAY_WINDOW_MIN
    if r.get("live"):
        return "the game is under way — a pre-game price cannot be taken in play"
    if r.get("started"):
        return ("the game has already been played — a pre-game price cannot "
                "be taken after the whistle")
    lead = _lead_min(r, kick, now=now)
    if lead is not None and -IN_PLAY_WINDOW_MIN < lead <= 0:
        return (f"kicked off {abs(lead):.0f} min ago by its own schedule — "
                f"a pre-game price cannot be taken in play")
    if strict and lead is not None and -STRICT_START_WINDOW_MIN < lead <= 0:
        # STRICT_START_CATEGORIES: past the in-play window, through the week.
        return (f"kicked off {abs(lead) / 60:.0f} hours ago by its own schedule — "
                f"a board's claim is journaled before its game, never after")
    return None


def _kickoff_map(result: dict) -> dict:
    """team → kickoff stamp, from the result's own games list. Every
    sport's board carries kickoffs (they come off the odds events), so
    the capture_lag clock is derived HERE, once, for all of them.

    AND FOOTBALL'S IS A BARE CLOCK, which is why `lead_min` was NULL on
    every NFL and CFB pick this journal has ever held. `minutes_until`
    refuses "20:20" and is right to — a clock with no date is no
    instant — but the date was never missing. It sits two keys away in
    the same game row, and the zone is the documented Eastern that
    `engine/fatigue` already does its body-clock arithmetic in. So the
    two are joined here, by the stdlib, with daylight saving carried
    properly rather than by a fixed offset that is wrong for four months
    of a season.

    Capture lag is the dimension that answers "did we take this price
    too early", and on markets that self-close that is not a footnote.
    The blind-spot miner has never once been able to convict on it.
    """
    from .fatigue import kickoff_instant
    kick: dict = {}
    for g in result.get("games") or []:
        k = g.get("kickoff") or g.get("commence_time")
        if not k:
            continue
        # A bare "HH:MM" becomes an instant when the row knows its day;
        # anything already carrying a date or a zone is left alone.
        if len(str(k)) <= 5:
            k = kickoff_instant(g.get("date") or "", k) or k
        for side in ("home", "away"):
            if g.get(side):
                kick[g[side]] = k
    return kick


def _game_day_map(result: dict) -> dict:
    """team → the calendar day of its game, from the result's own games
    list (the slate's local date, the same one `_kickoff_map` joins its
    clock to); only ISO days, so a week label never becomes one.

    THE ROWS THAT CARRY NO DAY OF THEIR OWN (Ethan, 2026-10-02: the
    Record page read "The record covers NaN days so far"). A matchup pick
    or a touchdown scenario row has no `game_date`, and on the NFL the
    slate's `date` is a week label, so `game_day_for` found nothing and
    the row was filed under "2026-W04" — a bucket no calendar or window
    can hold. Its team's game is on the slate it was built from."""
    days: dict = {}
    for g in result.get("games") or []:
        d = str(g.get("date") or "").strip()
        if not _ISO_DAY_RE.match(d):
            continue
        for side in ("home", "away"):
            if g.get(side):
                days[g[side]] = d
    return days


def _weather_map(result: dict) -> dict:
    """team → (wind_mph, roofed) from the board's own games.

    THE OTHER HALF OF THE SAME HOLE. Football props have carried
    `wind_out` and `roofed` since the miner grew a wind band — see
    engine/betting.py, which builds exactly this pair for every prop —
    and football GAME BETS carried neither, because the game-bet row
    never had the keys and nothing looked them up. So "totals in the
    wind", the single most-cited weather effect in football, was a slice
    the miner could not convict on, on the only market where it is
    obviously the story.

    Same convention as the prop path, deliberately, or the two would
    pool into one slice with two meanings: indoors is NO wind dimension
    (the roof band already says roof, and a duplicate would double-count
    the same fact), and football's wind is unsigned magnitude because
    football has no "out to center".
    """
    out: dict = {}
    for g in result.get("games") or []:
        w = g.get("weather") or {}
        roofed = bool(w.get("dome"))
        if not roofed:
            roofed = str(g.get("roof") or "").strip().lower() in (
                "dome", "closed", "indoor", "indoors", "retractable-closed")
        wind = None
        # `measured` absent means the board predates the flag; CFB says
        # the same thing with `weather_checked`. Either way an unflagged
        # number is not journaled as one.
        checked = bool(w.get("measured") or g.get("weather_checked"))
        if not roofed and checked:
            try:
                wind = round(float(w.get("wind_mph")), 1)
            except (TypeError, ValueError):
                wind = None
        if wind is None and not roofed:
            continue                  # nothing measured — say nothing
        for side in ("home", "away"):
            if g.get(side):
                out[g[side]] = (wind, roofed)
    return out


def _lead_min(r: dict, kick: dict | None = None, now=None) -> float | None:
    """Minutes to this pick's start, for every board's shape of clock.

    ONE PLACE, because there were three and they disagreed. The props
    path read `kickoff` and fell back to the team map; the long-shot
    path read `game_kickoff` and never saw the map at all; the game-bet
    path did not journal the dimension. All three land here now, and a
    bare football clock is joined to its own date on the way — see
    `_kickoff_map` for why that was NULL for the life of the journal.
    """
    from .fatigue import kickoff_instant
    from .losspatterns import minutes_until
    kick = kick or {}
    stamp = (r.get("kickoff") or r.get("game_kickoff")
             or r.get("commence_time")
             or kick.get(r.get("team") or "")
             or kick.get(r.get("opponent") or "")
             or kick.get(r.get("home") or "") or kick.get(r.get("away") or ""))
    if stamp and len(str(stamp)) <= 5:
        stamp = kickoff_instant(r.get("game_date") or r.get("date") or "",
                                stamp) or stamp
    return minutes_until(stamp, now)


def _stamp_team(conn, cur, r) -> None:
    """Write the row's team onto the bet just journaled, when it has one.

    Separate from the INSERT so the prop writers' positional VALUES lists
    stay as they are; `INSERT OR IGNORE` leaves rowcount 0 and lastrowid
    stale on a duplicate, so only a fresh row is stamped.
    """
    team = str((r.get("team") if hasattr(r, "get") else "") or "").strip()
    if cur.rowcount and team:
        conn.execute("UPDATE bets SET team=? WHERE id=?", (team, cur.lastrowid))
    # AND THE TEAMMATE STEP IT WAS PRICED WITH (engine/stepup.mate_mult, step AEC), on the same fresh row.
    if cur.rowcount:
        from .stepup import mate_mult
        mm = mate_mult(r)
        if mm is not None:
            conn.execute("UPDATE bets SET mate_mult=? WHERE id=?", (mm, cur.lastrowid))


def _edge_book(conn, sport, category: str) -> str:
    """The book an Edge pick journals to. A LEAGUE THE STAKE RULE HAS STOPPED
    (engine/stakeplan EDGE_STOP: 100 graded at z ≤ −2.0) journals on paper —
    no dollars — until its Edge book climbs back above z −1.0. The staked
    record reads the rule itself, so these rows carry no units there either."""
    if category == "main":
        from . import stakeplan as _stakeplan
        if not _stakeplan.edge_staked(sport, _plan=stake_plan(conn)):
            return "paper"
    return category


#: THE EDGE PICKS THE RECORD REFUSED, on paper (engine/paperhold): the bets
#: the board would have posted but for a slice the journal convicted, a
#: stopped shelf or a confirmed hypothesis. A measurement, like the Most
#: Likely board's held-back picks: the flat measurement stake, never a
#: dollar, never in the headline record (not in BOOK).
EDGE_HELD_CATEGORY = "edge_held"
EDGE_HELD_STAKE = 0.1


def record_held(r: dict) -> bool:
    """A pick the record alone refused (``record_hold``), so it goes on paper."""
    return bool(r.get("record_hold")) and not r.get("recommended")


def journaled_already(conn, r: dict, sport: str, date: str) -> bool:
    """Is this pick in the journal already, in any book? One pick, one row."""
    return conn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? AND side=? LIMIT 1",
                        (sport, date, r.get("player"), r.get("market"),
                         str(r.get("side") or "OVER").upper())).fetchone() is not None


def log_recommendations(conn, result: dict, only_recommended: bool = True) -> int:
    """Insert open bets from a pipeline result dict. Stake dollars are sized
    from the current bankroll: stake_units × unit_pct% × bankroll."""
    from .losspatterns import minutes_until
    from .calibrate import correction_for as cal_correction
    sport = result.get("sport", "nfl")
    date = result.get("date", "")
    unit_dollars = float(get_cfg(conn, "unit_pct")) / 100.0 * bankroll(conn)
    # PAPER MODE. Ethan, 2026-08-09, after the CLV read came back
    # indistinguishable from zero on a cleaned instrument: keep the whole
    # machine running and stop putting money on it.
    #
    # Everything downstream is unchanged — picks are made, journaled,
    # settled against real results, and measured for CLV exactly as
    # before. Only two things differ. The row is filed under 'paper'
    # rather than 'main', so it never touches the headline record; and
    # its dollar stake is zero, because no dollars moved.
    #
    # stake_units is KEPT AS SIZED. That is the whole point: the paper
    # book has to answer "what would this have returned", and a stake of
    # zero cannot. `category` is what makes it costless, not the size.
    paper = str(get_cfg(conn, "paper_mode") or "0") == "1"
    benched = is_benched(sport)
    category = book_for(sport, paper)
    category = _edge_book(conn, sport, category)
    # The sides this build's Most Likely list took, for the shared-side bench (`shared_book`).
    from .stakeplan import likely_sides as _likely_sides
    likely = _likely_sides(result.get("most_likely"))
    # The side a pick takes sizes its stake (stakeplan.SIDE_TILT, step AJI): once, wherever it is asked first.
    from .stakeplan import tilt_stakes as _tilt_stakes
    _tilt_stakes(result.get("recommendations"), sport, today=result.get("date"))
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    kick = _kickoff_map(result)
    n = 0
    for r in result.get("recommendations", []):
        # One predicate, used by the loop AND by --why-pick, so the reason
        # the report gives is the reason the code acted on. Proxy prices,
        # long shots, zero stakes and games already under way are all
        # excluded; see the function.
        if journal_skip_reason(r, only_recommended, kick):
            continue
        # ON PAPER (engine/paperhold): a pick the record alone refused is
        # journaled at the measurement stake, no dollars, in its own book,
        # with every feature the miner slices on — so the slice keeps a
        # record to come back on. Ethan, 2026-11-15: "so we can still learn".
        held = record_held(r)
        if held and journaled_already(conn, r, sport, date):
            continue
        stake_units = EDGE_HELD_STAKE if held else float(r.get("stake_units", 0) or 0)
        # Read the correction HERE, in the same process that just priced
        # the pick, so what lands in the row is what was actually applied
        # rather than whatever the store holds by the time it settles.
        temp, bias = cal_correction(sport, r["market"])
        # MLB edge overs go on paper (PAPER_PROP_SIDES), still sized; so does
        # a benched market's pick (stakeplan.MARKET_BENCH, `market_book`).
        row_book = EDGE_HELD_CATEGORY if held else market_book(
            conn, edge_price_book(prop_book(category, sport, r.get("side", "OVER")), r.get("odds", -110)),
            sport, r.get("market"))
        # …and an Edge pick on a side the same build's Most Likely list took (stakeplan.SHARED_BENCH, step AJG).
        row_book = shared_book(conn, row_book, sport, r, likely)
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, "
            "market, side, line, "
            "book, odds, projection, hit_prob, edge, confidence, grade, stake_units, "
            "stake_dollars, status, category, leg, proj_minutes, lead_min, "
            "park_hr, wind_out, roofed, lineup_slot, lineup_conf, rest_days, "
            "body_clock, pen_own, pen_opp, raw_prob, cal_temp, cal_bias, "
            "fair_consensus, consensus_books, move_delta, move_steam, "
            "move_first_sharp, velo_delta, tto_proj, opp_zone_rate, "
            "evidence) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, "
            "?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            # `date` is the SETTLE KEY and stays whatever the sport files
            # its results under; `game_day` is the calendar. For every
            # daily sport they are the same string. For the NFL the first
            # is "2026-W01" and the second is the Sunday.
            (game_day_for(r, date),
             now, sport, date, r["player"], r["market"], r.get("side", "OVER"),
             r["line"], r.get("book", ""), r.get("odds", -110), r.get("projection"),
             r.get("hit_prob"), r.get("edge"), r.get("confidence"), r.get("grade"),
             stake_units,
             # Zero dollars in paper mode, and it must be zero rather than
             # small: `performance` sums this column for the dollar P&L,
             # and a paper book that moves the dollar line is not paper.
             0.0 if (paper or benched or row_book in ("paper", EDGE_HELD_CATEGORY))
             else round(stake_units * unit_dollars, 2),
             row_book,
             # Which doubleheader leg this bet belongs to — the settler
             # grades against that game's stat line, not a coin flip.
             r.get("game_number") if r.get("doubleheader") else None,
             # The minutes this bet assumed. Basketball props are minutes
             # bets wearing a stat's name; without this column a loss can't
             # be attributed to the rotation read or to the shooting.
             r.get("proj_minutes"),
             # capture_lag: minutes to the game's scheduled start at log
             # time, from the rec's own clock or the board's games list.
             _lead_min(r, kick),
             # hr_env: the park's HR index and the wind toward CF at pick
             # time — measured now, mined nightly, so "wind out at
             # Wrigley" becomes a slice the tribunal can convict.
             r.get("park_hr"), r.get("wind_out"),
             1 if r.get("roofed") else 0 if r.get("roofed") is not None
             else None,
             # lineup_status: the PA half of a batter prop.
             r.get("lineup_slot"),
             1 if r.get("lineup_confirmed") else 0
             if r.get("lineup_confirmed") is not None else None,
             # fatigue: days of rest and the kickoff hour on this team's
             # own clock. Journaled so the miner can decide, on our record,
             # whether a short week or a 10am body clock is a real pocket.
             r.get("rest_days"), r.get("body_clock"),
             # bullpen: weighted relief innings behind this pick, both
             # sides — the measurement the existing multiplier never had.
             r.get("pen_own"), r.get("pen_opp"),
             # The claim before the market shrink, and the correction that
             # produced it. Together they invert (calibrate.undo_temperature)
             # back to the model's own uncorrected number — the only pairs a
             # refit of an already-corrected market could honestly learn on.
             r.get("raw_prob"), temp, bias,
             # The field at pick time, beside the book we shopped to.
             r.get("fair_consensus"), r.get("consensus_books"),
             # What line movement did to this pick's quality score, stamped
             # by quality.apply_movement itself. NULL means no movement was
             # observed for the prop, which is not the same as a movement
             # of zero — the veto's record has to be able to tell "the
             # market did not move" from "the market moved and we ignored
             # it". movecheck.py reads exactly this pair.
             r.get("move_delta"), r.get("move_steam"),
             r.get("move_first_sharp"), r.get("velo_delta"),
             r.get("tto_proj"), r.get("opp_zone_rate"),
             # WHICH WITNESS SAID THE PRICE WAS WRONG. See the
             # migration note on the column: fifty-seven things were
             # journalled and never the one that says what the bet
             # was selected ON.
             evidence_for(r)))
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    # Recommended game bets journal too (sharp-anchor picks live or die by
    # forward results). Moneylines store player = the team picked, line 0.5,
    # side OVER, actual 1/0 — so the standard grader applies. Totals store
    # player = the matchup key (AWAY@HOME) with the real line and side.
    _wx = _weather_map(result)
    for r in result.get("game_bets", []):
        if not r.get("recommended"):
            continue
        # Never a game under way or over — `in_play_reason`, the same
        # refusal the props loop above makes through `journal_skip_reason`.
        if in_play_reason(r, kick):
            continue
        bt = r.get("bet_type")
        if bt == "moneyline":
            player, market = r.get("pick", ""), "moneyline"
            side, line = "OVER", 0.5
        elif bt == "total":
            player = (r.get("matchup") or "").replace(" ", "")
            market = "total"
            side, line = (r.get("side") or "OVER").upper(), float(r.get("line") or 0)
        elif bt == "spread":
            # player = the team laid. The line is stored NEGATED so the
            # standard side-aware grader applies unchanged: a spread bet
            # covers when the team's margin beats the number, i.e.
            # margin > -spread — so actual = margin, line = -spread,
            # side = OVER, and margin == -spread grades as the push it is.
            player, market = r.get("team", ""), "spread"
            side, line = "OVER", -float(r.get("line") or 0)
        elif bt == "team_total":
            player = r.get("team", "")
            market = "team_total"
            side, line = (r.get("side") or "OVER").upper(), float(r.get("line") or 0)
        else:
            continue
        if not player:
            continue
        stake_units = float(r.get("stake_units", 0) or 0)
        if stake_units <= 0:
            continue                     # not a bet — see above
        # Past the price cap, or a league the stake rule has stopped: paper.
        g_book = edge_price_book(category, r.get("odds", -110))
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, "
            "market, side, line, "
            "book, odds, projection, hit_prob, edge, confidence, grade, stake_units, "
            "stake_dollars, status, leg, rest_days, body_clock, lead_min, "
            "wind_out, roofed, evidence, category, raw_prob, cal_temp) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (game_day_for(r, date),
             now, sport, date, player, market, side, line,
             r.get("book", "best"), r.get("odds", -110), None,
             r.get("win_prob"), r.get("edge"), r.get("confidence"),
             r.get("grade"), stake_units,
             # NO DOLLARS ON A BENCHED LEAGUE. The units stay as
             # sized — that is what keeps the bench measurable —
             # and only the money stops. Nor on a paper row (the
             # price cap, or a league the stake rule has stopped).
             0.0 if (benched or g_book == "paper") else round(stake_units * unit_dollars, 2),
             r.get("game_number") if r.get("doubleheader") else None,
             # Fatigue, for the side this bet is about. A short week or a
             # 10am body clock is a spread's business at least as much as a
             # prop's — this row carried no dimension at all, so half the
             # NFL journal was invisible to the miner even once the props
             # started reporting. Empty for a GAME total, which is about
             # both teams and belongs to neither; see pipeline._finish_bet.
             r.get("rest_days"), r.get("body_clock"),
             # capture_lag, for the side of the board where a line moves
             # most: a spread taken on Tuesday and the same spread taken
             # an hour before kickoff are different bets, and the miner
             # could not tell them apart because this column was never
             # filled in on a game bet at all.
             _lead_min(r, kick),
             # The weather this game was priced under. A total in a
             # fifteen-mile wind is the most-cited effect in football
             # betting and the miner had no column to convict it in.
             *_wx.get(r.get("team") or r.get("home") or "", (None, None)),
             # THE WITNESS, ON THE GAME BETS TOO. `log_recommendations`
             # writes the Edge book through TWO inserts, props and
             # game bets, and stamping only the first is precisely
             # how `game_day` came to be missing from eight inserts
             # of eleven.
             evidence_for(r),
             # THE BOOK, WRITTEN OUT. This insert named no category
             # at all and leaned on the schema's `DEFAULT 'main'`,
             # so a bench applied only at the props loop above would
             # have left every game bet on a benched league going
             # straight to the headline.
             g_book,
             # THE RAW INPUTS, as a prop keeps them (audit 2026-09-30,
             # B8-1): the engine's own number before the market blend,
             # and the shrink in force — enough to re-derive the row.
             r.get("engine_raw_prob"), r.get("cal_temp")))
        n += cur.rowcount
    conn.commit()
    return n


# Long-shot markets we can actually settle from ingested game logs —
# journaling unsettleable bets would just accumulate rows stuck open
# forever. anytime_td settles from the weekly-stats TD rows
# (engine.ingest.nfl_td_rows) that maintenance ingests all season.
SETTLEABLE_LONGSHOTS = {"home_runs", "anytime_td",
                        # First touchdown (2026-10-31), graded off the
                        # play-by-play's first scorer — engine/firsttd.settle,
                        # run from the settle loop beside settle_from_history.
                        "first_td",
                        # First basket, the NBA's (engine/firstbasket.settle),
                        # graded off the box's shots and free throws.
                        "first_basket",
                        # The NHL's goal scorers (engine/nhl/scorers, 7 December
                        # 2026), graded off his goals in the box score: the
                        # `anytime_goal` game-log row, as OVER 0.5.
                        "anytime_goal",
                        # The NBA's double-doubles and triple-doubles (engine/
                        # nbadoubles, 7 December 2026), graded off his box score
                        # by counting his stats at 10 or more (`_counted_rows`).
                        "double_double", "triple_double"}


def log_longshots(conn, result: dict, flat_stake: float = 0.1) -> int:
    """Journal the Long Shots board — the board's picks, and nothing else.

    The board is three rows: the value picks, topped up from the
    most-likely ranking. Those go to ``category='longshot'`` at a small flat
    stake with zero dollar exposure, and that is the record the Record page
    scores.

    THE WATCHLIST IS NO LONGER JOURNALED. It used to write every
    real-priced home run on the slate to ``category='longshot_watch'`` as a
    calibration sample — a couple of hundred rows a night, which was most of
    the journal by volume and all of the noise in it. The measurement it
    bought (does the model's claimed probability beat the market's implied
    one?) is real but it was never worth two hundred rows an evening in a
    bucket nobody reads, and it made every audit, every settle pass and
    every stuck-bet report a wall of names.

    What that costs, stated plainly: the long-shot calibration sample now
    grows three a night instead of two hundred, so it will take far longer
    to say anything about the HR model's probabilities. Existing
    longshot_watch rows are left alone — they are real measurements already
    taken — but nothing adds to them.
    """
    sport = result.get("sport", "mlb")
    date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    # Never a game under way or over — see `in_play_reason`. A long-shot
    # row carries `game_kickoff` (an instant on baseball, a bare Eastern
    # clock beside `game_date` on football), which is clock enough.
    kick = _kickoff_map(result)
    rows = [r for r in (result.get("long_shots") or [])
            if not in_play_reason(r, kick)]
    n = _journal_longshot_rows(conn, rows, sport, date, now, "longshot", flat_stake)
    conn.commit()
    return n


#: How deep into the likelihood board to journal: ALL OF IT (None).
#:
#: It was ten from 2026-08-30 to 2026-09-25, chosen when this bucket was
#: a measurement nobody read: `tdbacktest.board_report` found the signal
#: in the top rows and the old watchlist had buried every audit under two
#: hundred names a night. Then the board became the product. Ethan,
#: 2026-09-25, with the Live tab open during Falcons-Packers: a Packers
#: back over 9.5 rushing yards they had seen on Most Likely was nowhere on
#: it — "it's still an issue that you have not solved."
#:
#: TEN WAS ROWS, NOT PICKS. The board is one list in probability order
#: across the whole NFL week, so by Thursday, with Sunday priced, the ten
#: likeliest rows of the WEEK were journaled and everything under them —
#: most of what the page showed, and most of tonight's game — was posted,
#: bet by readers, and never tracked, graded or shown on Live. The site
#: says "every pick journaled at its real book price and graded in
#: public"; every row the board publishes is a pick, so every row is
#: journaled. A caller can still pass a depth; none does.
LIKELY_JOURNAL_DEPTH = None


@_audited("repair_inverted_sides")
def repair_inverted_likely_sides(conn) -> dict:
    """Flip the home-run rows `log_most_likely` journaled on the wrong side.

    THE BUG IS FIXED IN THE WRITER; THIS IS THE ROWS IT ALREADY WROTE.
    A likelihood board cannot show a home-run OVER — P(a hitter homers)
    is 0.05-0.15 and `likely.MIN_PROB` refuses anything under 0.30 — so
    a `home_runs` row in this bucket carrying `side='OVER'` with a
    probability above a coin flip is not a bet anyone could have made.
    It is the UNDER's probability wearing the OVER's side, and it was
    graded as the over.

    THE TEST IS DELIBERATELY NARROW. `hit_prob > 0.5` on `home_runs`
    alone, in the `likely` bucket alone. It is not "everything that
    looks wrong" — a repair that guesses is how a data error becomes two
    data errors, and `anytime_td` is excluded precisely because an OVER
    above 0.5 is a real bet there (a bell-cow can be 55% to score).

    THE ROW IS RE-OPENED RATHER THAN RE-SCORED HERE. Flipping the stored
    result by hand would mean a second copy of the settle arithmetic
    living in a repair function, and the one nobody looks at is the one
    that drifts. So the side is corrected, the grade is cleared, and the
    next `settle_from_history` pass grades it through the same path as
    everything else.

    Idempotent: once flipped, the rows no longer match.

    THE CONNECTION HAS TO BE THIS MODULE'S. Ethan, 2026-09-16, running
    the runbook line I wrote: `sqlite3.OperationalError: no such table:
    bets`. There are two databases — `db.DEFAULT_DB` is history.db, which
    holds games and player logs, and `ledger.DEFAULT_DB` is ledger.db,
    which holds `bets` — and the paste said `db.connect()`. The raw
    sqlite error names the table and not the mistake, so it is caught
    here and named, because a repair that reports a missing table is
    indistinguishable from a repair that found nothing to do.
    """
    try:
        conn.execute("SELECT 1 FROM bets LIMIT 1")
    except sqlite3.OperationalError as exc:
        raise RuntimeError(
            f"this connection has no `bets` table ({exc}) — the journal "
            f"lives in {DEFAULT_DB}, so open it with `ledger.connect()`; "
            f"`db.connect()` opens the stats database and has no journal "
            f"in it") from exc
    # A row whose UNDER twin is already journaled is left alone: since
    # side joined the pick key (audit A2-5) the flip would collide, and
    # the UNDER that exists is the claim that was actually made.
    rows = conn.execute(
        "SELECT id FROM bets b WHERE category='likely' AND market='home_runs' "
        "AND side='OVER' AND hit_prob > 0.5 AND NOT EXISTS (SELECT 1 FROM bets u "
        "WHERE u.sport=b.sport AND u.date=b.date AND u.player=b.player "
        "AND u.market=b.market AND u.category=b.category AND u.side='UNDER' "
        "AND COALESCE(u.leg, 1)=COALESCE(b.leg, 1))").fetchall()
    ids = [r["id"] for r in rows]
    if ids:
        conn.executemany(
            "UPDATE bets SET side='UNDER', status='open', pnl_units=NULL, "
            "pnl_dollars=NULL WHERE id=?", [(i,) for i in ids])
        conn.commit()
    return {"flipped": len(ids), "reopened_for_regrade": len(ids)}


#: LEAGUES WHOSE STAKED MOST LIKELY PICK MUST COVER ITS PRICE (Ethan,
#: 2026-10-09, choosing "stake only when we cover the price"). The college
#: loss audit that morning: the staked college picks claimed 63% and hit
#: 63% — an honest number — at prices that needed 65%, so the book lost by
#: construction (127-76, -4.1%). The board ranks on how likely a pick is,
#: never on its price, and in college the likely picks were dear. A college
#: pick is staked only when the chance the board shows is at least what its
#: price needs to break even; below that it is journaled on paper — still
#: published, still graded — and its card says "price too high to stake".
#: The NFL was not in it then: its staked book was winning and was not asked.
#:
#: EVERY LEAGUE BUT THE NBA SINCE 29 NOVEMBER 2026 (step AJB; Ethan, asked whether Most Likely should stop staking
#: the picks marked "Priced above our number" and keep showing them marked: "1 and 2 yes"). The Record that day,
#: every graded Most Likely pick priced above our number: the NFL's 1,707 hit 61.8% where their prices needed 65.0%
#: (-16.6 units), college's 1,036 hit 60.6% for 64.7% (-8.1), baseball's 1,236 65.6% for 66.2% (-4.3), hockey's
#: 1,918 65.6% for 66.5% (-2.3). THE NBA IS LEFT OUT BECAUSE ITS RECORD SAYS THE OPPOSITE: its 2,505 hit 66.9% where
#: they needed 65.4% (+15.0 units), our NBA chance running low on them, and the NBA is the one league staking Most
#: Likely today; papering them would cut the part of its book that pays. Judged as the card says the two numbers,
#: whole points (`covers_price`, the tag's own rule in engine/likelyboard.mark_price), so a pick is never papered for
#: "needs 60%, we give it 60%".
PRICE_COVER_SPORTS = ("cfb", "nfl", "wnba", "nhl", "mlb", "cbb", "ufc")


def covers_price(prob, odds) -> bool | None:
    """Does this chance reach what the price needs to break even? None
    when either is missing. In whole points, as the card says them and as
    the "Priced above our number" tag judges it (engine/likelyboard
    .mark_price), so the stake and the tag never disagree."""
    be = implied_breakeven(odds)
    try:
        p = float(prob)
    except (TypeError, ValueError):
        return None
    return None if be is None else round(p * 100) >= round(be * 100)


def log_most_likely(conn, result: dict, flat_stake: float = 0.1,
                    depth=LIKELY_JOURNAL_DEPTH, category: str = "likely",
                    grade_label: str = "Likely", clock=None) -> int:
    """Journal the top of the likelihood board to its own bucket.

    ``clock`` is the moment the in-play check judges a row's start against (``in_play_reason``'s ``now``): None, the
    real clock, for every build; a caller that chose its rows at a given moment (engine/shadowbook's Likely Pick of the
    Day) passes that moment, so the choice and the check agree.

    ``category='likely'``, a small flat stake and ZERO dollar exposure —
    the same shape as the long-shot bucket, and for the same reason. This
    is a measurement, not a position: the board claims to rank who
    actually hits, and until it has a settled record that claim rests on
    a backtest. Nothing here touches the headline record.

    NO NEW SETTLE PATH. `settle_from_history` selects open bets with no
    category filter and every market this board carries — anytime_td,
    rush_yds, rec_yds, receptions, pass_yds — is a `player_game_logs`
    market, so these grade themselves on the same pass as everything
    else. The game rows the board carries since 2026-09-02 (moneylines,
    by measurement) are written in the exact shapes `log_recommendations`
    uses for the same markets, so `_game_actual` grades them too.

    THE PROBABILITY JOURNALED IS THE ONE THE PAGE SHOWED. `model_prob`,
    not the raw model number and not the recommendation's `hit_prob`:
    the question this bucket exists to answer is whether the figure a
    reader acted on was true.
    """
    sport = result.get("sport", "nfl")
    date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    rows = list(result.get("most_likely") or [])
    if depth is not None:
        rows = rows[:max(0, int(depth))]
    kick = _kickoff_map(result)
    team_days = _game_day_map(result)
    n = 0
    # STAKED, OR STILL A MEASUREMENT — and the BREAKER decides, not the
    # league list alone. `live_verdict` is asked ONCE here rather than
    # per row, because it queries the journal and this loop can carry a
    # hundred rows; the answer cannot change mid-slate.
    # ANOTHER BUCKET, SAME RULES: the touchdown scenarios (engine
    # /tdscenarios) journal through here under their own ``category`` on
    # paper only, so their record never mixes with the Most Likely book.
    staked = likely_is_staked(sport, conn) if category == "likely" else False
    from .stakeplan import alt_papered as _alt_papered
    brk = live_verdict(conn, sport) if staked else None
    unit_dollars = (float(get_cfg(conn, "unit_pct")) / 100.0 * bankroll(conn)
                    if staked else 0.0)
    stopped_bands = [(b["lo"], b["hi"]) for b in (brk or {}).get("bands", [])
                     if b["verdict"] == "stop"]
    book_stopped = bool(brk and brk["verdict"] == "stop")

    def _stake_for(prob) -> float:
        """This row's stake after the breaker. 0.0 means the pick is
        still published and still graded — just not with money on it."""
        if not staked or book_stopped:
            return flat_stake if not staked else 0.0
        try:
            pr = float(prob)
        except (TypeError, ValueError):
            return LIKELY_LIVE_STAKE
        for lo, hi in stopped_bands:
            if lo <= pr < hi:
                return 0.0
        return LIKELY_LIVE_STAKE
    for r in rows:
        market = r.get("market", "")
        try:
            odds = int(r.get("odds") or 0)
        except (TypeError, ValueError):
            continue
        # `likely.build` already refuses a proxy price and an insane one.
        # Repeated here for the reason the long-shot journal gives: the
        # journal is the last line of defence against fictional P&L, and
        # a board filter is one refactor away from not being one.
        if not r.get("player") or abs(odds) < 100 \
                or (r.get("book") or "").lower() == "proxy":
            continue
        if r.get("model_prob") is None:
            continue
        # A RESERVE ROW IS NOT A RESULT. `likely.build` ships rows from
        # below the floor when nothing cleared it, so the page is never
        # blank (Ethan, 2026-09-08: "Also I don't want an empty boar
        # either we need to have picks period"). They are labelled on the
        # card, and they must not enter the book: this bucket exists to
        # answer whether the figure a reader acted on was true, and rows
        # the board itself says did not clear the bar would make that
        # number answer a different question on every quiet night —
        # quietly, and only on the nights the record is thinnest.
        #
        # Asked here as well as in the builder, for the reason the proxy
        # guard above gives in its own words: the journal is the last
        # line of defence against fictional P&L, and a board filter is
        # one refactor away from not being one.
        if r.get("reserve"):
            continue
        # A BOLD ROW (engine/boldcheck) is on the board for the reader and
        # in its own paper bucket ("bold") for the record — never in the
        # staked Most Likely book until that record says it wins.
        if category == "likely" and r.get("bold"):
            continue
        # A LOCKED PICK IS JOURNALED LIKE ANY OTHER, at the number it went
        # up at (likely._locked carries it). It used to be skipped on the
        # grounds that it "was journaled when it went up" — true only for
        # the ten rows the old depth reached, so a pick posted eleventh
        # and then locked was on the board until kickoff and in no book.
        # One that WAS journaled is refused below as a pick already in
        # the book, so the lock never makes a second bet.
        # A PROJECTED LINEUP IS A GUESS ABOUT WHO PLAYS, NOT A BET — the rule
        # `_journal_longshot_rows` has kept since 2026-07-26 (31 of 58 long
        # shots were projected hitters who sat) and the edge book keeps
        # upstream (an unconfirmed hitter is "On deck", not recommended).
        # This book reads every prop row, recommended or not, so it needs
        # the rule itself: baseball has no absent-player grade
        # (ABSENT_RULE_SPORTS), and a staked hitter who sat would stay open
        # for good. The row journals on the first build after the card
        # posts, if it is still on top. Found by the site audit, 2026-09-24.
        if r.get("lineup_confirmed") is False:
            continue
        # NEVER A GAME UNDER WAY OR OVER — see `in_play_reason`. The board
        # refuses `live` and `started` rows itself (`likely.admissible`),
        # and it read those flags off a slate that, on 2026-09-14, had
        # never been told a game was live: Adam Trautman over 1.5
        # receptions journaled here at 8:52pm, thirty-seven minutes into
        # Broncos-Chiefs. The row's own kickoff is the witness that needs
        # no feed. In the Most Likely books, any time past it
        # (STRICT_START_CATEGORIES, step AEF).
        if in_play_reason(r, kick, now=clock, strict=category in STRICT_START_CATEGORIES):
            continue
        player = r["player"]
        if r.get("kind") == "game" or market in GAME_MARKETS:
            keys = game_row_keys(r, market)
            if keys is None:
                continue
            player, market, side, line = keys
        else:
            # NORMALISED SO IT CAN ACTUALLY GRADE, and the first cut of
            # this could not. `_grade_side_aware` computes
            # `actual > b["line"]` and compares the side against "OVER" —
            # so a touchdown row journaled as the board renders it (side
            # "yes", line None) raises a TypeError on the settle pass
            # and, if it survived that, would invert its own result.
            # `_journal_longshot_rows` writes OVER/0.5 for exactly this
            # reason; a second bucket carrying the same markets needs
            # the same normalisation, not a copy of the display shape.
            side, line = str(r.get("side") or "OVER").upper(), r.get("line")
            if market in LONGSHOT_MARKETS:
                # NORMALISE THE LINE, NEVER THE SIDE. The first version
                # wrote `side, line = "OVER", 0.5`, and the LINE half is
                # the whole reason this branch exists: a "yes/no" row
                # carries none and `_grade_side_aware` needs one. The
                # side half was written when this board showed nothing
                # but overs, and it silently survived the day the board
                # began admitting unders (2026-09-02).
                #
                # WHAT IT COST, read off `likely_report` on 2026-09-06:
                # home runs claimed 94.0% and hit 10.0% over 10 settled
                # rows. Both halves of that are right and they describe
                # different bets — 94% is P(NO home run), which is why
                # the row was on a board called Most Likely at all, and
                # 10% is how often a hitter homers, which is the bet
                # this line rewrote it into. Those ten rows were 42.8%
                # of the entire book's losses, and they were the whole
                # of its "the top band is overconfident" reading: strip
                # them and the 75%+ band's miss falls inside its own
                # noise band.
                #
                # A home-run OVER cannot reach this board — P(homer) is
                # 0.05-0.15 and `likely.MIN_PROB` is 0.30 — so EVERY
                # home-run row here is an under, and every one of them
                # was inverted. `anytime_td` escaped only because
                # `from_watch` is its one maker and it always says yes.
                side = "UNDER" if side in ("UNDER", "NO") else "OVER"
                line = 0.5
        if line is None:
            # Nothing to grade against. A row that can never settle is
            # the failure `log_longshots` retired the watchlist over —
            # it sits open forever and turns every audit into a wall.
            continue
        # The NFL settles on its WEEK label; every other sport on the
        # game's own date. Same fork, and the same reason, as
        # `_journal_longshot_rows` — a bet dated one day off its own
        # result cannot settle.
        row_date = date if sport == "nfl" \
            else str(r.get("game_date") or "").strip() or date
        # PER ROW, because the breaker can cut one BAND and leave the
        # rest of the board staked. A row it stops goes back to the
        # paper book at the paper stake: still published, still graded,
        # no money on it — so the record keeps answering whether
        # stopping was the right call.
        # ONE PICK, ONE ROW, WHICHEVER BOOK IT LANDED IN. The table's key
        # carries the category, and the breaker can move a band between
        # the paper and staked books from one build to the next — so a
        # pick journaled on paper would be journaled AGAIN, staked, the
        # build its band came back. Every published row journals now, and
        # every refresh republishes them, so the book asks itself.
        if conn.execute(
                "SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? "
                "AND market=? AND category IN (?, ?) LIMIT 1",
                (sport, row_date, player, market, category,
                 LIKELY_LIVE_CATEGORY if category == "likely" else category)).fetchone():
            continue
        stake_units = _stake_for(r.get("model_prob"))
        # PRICE FIRST, IN COLLEGE (PRICE_COVER_SPORTS): a pick our own chance
        # says loses money at this price rides on paper, not money.
        if staked and sport in PRICE_COVER_SPORTS:
            short = covers_price(r.get("model_prob"), odds) is False
            r["price_short"] = short
            if short:
                stake_units = 0.0
        # …AND AN ALTERNATE LINE, IN THE NBA (stakeplan.ALT_PAPER, step AJJ): its ladder's bigger hold ate the edge
        # the main line keeps, so it rides on paper and its card says so.
        if staked and stake_units and _alt_papered(sport, r, row_date):
            r["alt_unstaked"] = True
            stake_units = 0.0
        row_category = (LIKELY_LIVE_CATEGORY if stake_units and staked
                        else category)
        grade = LIKELY_LIVE_GRADE if row_category == LIKELY_LIVE_CATEGORY \
            else grade_label
        if not stake_units:
            stake_units = flat_stake
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, "
            "side, line, book, odds, projection, hit_prob, edge, confidence, "
            "grade, stake_units, stake_dollars, lead_min, status, category, "
            "evidence, raw_prob, trust_from, fair_consensus, consensus_books) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?, ?, ?)",
            # THE CALENDAR DAY, STAMPED HERE TOO — see `game_day_for`.
            # Eleven inserts write this table and only three filled this
            # column. `date` is the SETTLE KEY and for football it is a
            # WEEK ("2026-W01"); `game_day` is what every window reads
            # (`day_expr`), so a row without it can never be inside any
            # calendar window `maintenance._open_bet_days` can build.
            #
            # Measured on the droplet 2026-09-11: 134 open NFL rows in a
            # bucket called "2026-W01" — the Most Likely board, the stale
            # flags and the long shots, every one of them journalled by an
            # insert below this line. Ethan, that morning: "None of the nfl
            # bets from the past 2 nights for the most likely or the edge
            # bets have settled."
            (game_day_for(r, date) or team_days.get(r.get("team") or "")
             or team_days.get(player) or "",
             now, sport, row_date, player, market,
             side, line, r.get("book", ""), odds,
             r.get("projection"), r.get("model_prob"),
             # NOT an edge claim. This board is ranked on probability and
             # never on price, so the column carries the gap against the
             # book only as evidence — the thing being scored is
             # `hit_prob` above.
             None if r.get("implied_prob") is None
             else round(float(r["model_prob"]) - float(r["implied_prob"]), 4),
             None, grade, stake_units,
             round(stake_units * unit_dollars, 2)
             if row_category == LIKELY_LIVE_CATEGORY else 0.0,
             # MINUTES TO KICKOFF AT JOURNAL TIME, the column the other
             # three books have carried since capture lag shipped and
             # this one never did. Ethan, 2026-09-15, after the KC-DEN
             # rows: a sweep for "every bet placed after its game
             # started" could answer for the edge, long-shot and stale
             # books and had to guess at this one by reading timestamps
             # against kickoff windows by hand. A measurement book that
             # cannot say when its rows were taken cannot defend its own
             # calibration.
             _lead_min(r, kick), row_category,
             # The witness behind this row's fair. A likelihood
             # row ranked on the market's number and one a sharp
             # book anchored are different bets with the same
             # shape, and the record could not tell them apart.
             evidence_for(r),
             # THE BOARD'S RAW CHANCE beside the shown one, when the
             # record's correction moved it (engine/likelycal) — the claim
             # before that shrink, as `raw_prob` is for the edge book's
             # market shrink, so the next fit reads the raw claim and never
             # compounds its own correction.
             r.get("board_raw_prob"),
             r.get("trust_from"),
             # THE MARKET'S CHANCE, where three or more books quote both
             # sides (likelyboard.trust_price's ``market_prob``, or the
             # field engine/paperhold read), and how many books: the gap a
             # paper hold bands this pick on, kept for the measurement that
             # decides whether its kind comes back. Written FOR THE OVER, as
             # the edge book writes this column (`_bet_clv_matched`).
             _over_fair(r.get("market_prob", r.get("field_prob")), side),
             r.get("market_books") or r.get("field_books")))
        _stamp_team(conn, cur, r)
        n += cur.rowcount or 0
    conn.commit()
    return n


def _over_fair(side_chance, side):
    """The over's de-vigged chance from this side's, rounded, or None —
    `fair_consensus` is the over's on every row that carries it."""
    try:
        v = float(side_chance)
    except (TypeError, ValueError):
        return None
    if not 0.0 < v < 1.0:
        return None
    return round(1.0 - v if str(side or "").upper() in ("UNDER", "NO") else v, 4)


#: The Pick of the Day's own book. Kept apart from every other category
#: for the reason the likelihood book is: it answers a different
#: question, and a reader who cannot tell two records apart on the page
#: has the problem the journal would have had without this column.
POTD_CATEGORY = "potd"

#: EVERY LEAGUE WHOSE BUILD NAMES A PICK OF THE DAY. The record carries
#: each one's book, an empty one included, so the Record page says
#: "Nothing settled yet" under that league rather than leaving the section
#: out (Ethan, 2026-10-14: "we only show the pick of the day record for nfl
#: and mlb but no other sport"). The fight card joined 2026-10-14 ("do
#: 1-11", to "A Pick of the Day for the UFC card?": yes), its pick named
#: off the fights Pinnacle priced (`potd.fight_lines`) and settled by
#: `settle_ufc` like every other fight row.
#: Men's college basketball joined 2026-11-13 with its board (on
#: probation: a probation league's pick is named and graded like any other).
POTD_LEAGUES = ("nfl", "cfb", "mlb", "nba", "wnba", "nhl", "ufc", "cbb")

#: How many settled Picks of the Day the Record page gets as receipts.
#: One a day per sport, so this is about a fortnight across six books —
#: enough to read the run, short of a wall of names.
POTD_RECENT_LIMIT = 40

#: THE GAME REPORTS' OWN BOOK (engine/reportbets.CATEGORY, 2026-11-16; Ethan:
#: "all bets and parlays made from the game reports should be categorized as
#: 'report' bets under each sport on the record page"). Every pick a report
#: posts, journaled the Most Likely way under its own name. A lens on picks
#: the other books hold (a card pick is a Most Likely pick too), so it is in
#: no headline, no chip count (`RECOMMENDED_CATEGORIES`) and no other book's
#: total; the Record page draws it on its own, with the reports' parlays
#: (`two_leg.game`) beside it.
REPORT_CATEGORY = "report"
REPORT_RECENT_LIMIT = 40

#: THE ROWS A LEAGUE'S OWN VIEW OF THOSE LISTS DRAWS (js/record.js rpPicksHTML and recPotdSection cut the pooled list to
#: the league chosen and show ten). A busy week in one league filled all forty, and the others' views were empty.
LEAGUE_ROWS = 10
#: THE GAME REPORTS' OWN PICKS (8 December 2026; Ethan: "make sure all the game reports records and roi and all
#: that shit is wrapped into the main record"). A virtual book `books_sql` reads: the report book's rows no book
#: of the headline (POOLED_BOOKS) holds a staked row for — a matchup read's pick, a breakout's, a fade's, the
#: picks only a report posts. A card pick is a Most Likely pick too, and that one is the board's to count, once,
#: however the headline counts the board's picks (`everything_parts`).
REPORT_OWN = "report_own"
#: THE OVER/UNDER PAGE'S BOOK (engine/overunder.CATEGORY, 7 December 2026): every pick the page posts, on paper,
#: drawn on its own on the Record page like the report book, in no headline and no other book's total.
OVERUNDER_CATEGORY = "overunder"

#: A FLAT UNIT, AND NO DOLLARS. The unit is 1.0 rather than the 0.1 the
#: measurement books use, because this book has exactly one row a day
#: per sport and its record is meant to read as a record — "11-5, +2.4u"
#: — rather than as a tenth-scale sample. The dollars are zero because
#: it is still a published claim being scored, not the money book: the
#: edge board owns dollar exposure and mixing the two would put a
#: showcase pick inside the bankroll's own curve.
POTD_STAKE = 1.0
#: THE LIKELY PICK OF THE DAY'S GRADE (engine/likelypotd; the owner switched the Pick of the Day to it on 16 December
#: 2026). The same book (category ``potd``), its own grade, so the record shows the two eras apart and a card held to a
#: lock can tell a Likely pick from a game line journaled before the switch reached the box (`potd.relock`).
LIKELY_POTD_GRADE = "Likely Pick of the Day"

#: How far back the Pick of the Day's sit-out count looks, in calendar days.
POTD_DAYS_WINDOW = 28


def potd_days(conn, days: int = POTD_DAYS_WINDOW, today: str | None = None) -> dict:
    """How often the Pick of the Day names one: per league, the slates it
    had in the last `days` days and how many of them carried a pick.

    Ethan, 2026-10-29, after a run of NO BET cards: "do all 3" — the first
    of which was to measure how often the card comes up empty. Measured
    here so it is a number on the record rather than a feeling, and public
    like the rest of the record: a count of days, nothing about a bet.

    A SLATE IS A DAY THE LEAGUE JOURNALED A GAME ROW (WITNESSED_BOOKS, by
    `game_day`), on the league's pick weekdays (potd.PICK_WEEKDAYS: an NFL
    Saturday was never a pick day). THROUGH YESTERDAY, never today: today's
    count would say whether today has a pick, and that is the paid card.
    Benched leagues are left out, as they are of the rest of the record.
    """
    from .potd import PICK_WEEKDAYS, slate_day
    end = datetime.date.fromisoformat((today or slate_day())[:10])
    lo = (end - datetime.timedelta(days=int(days))).isoformat()
    books = WITNESSED_BOOKS
    rows = conn.execute(
        "SELECT sport, game_day, MAX(category = ?) FROM bets "
        f"WHERE category IN ({','.join('?' * len(books))}) "
        "AND game_day >= ? AND game_day < ? "
        "AND game_day GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' "
        "GROUP BY sport, game_day",
        (POTD_CATEGORY, *books, lo, end.isoformat())).fetchall()
    by: dict = {}
    every: dict = {}
    for sport, day, picked in rows:
        if sport not in POTD_LEAGUES or is_benched(sport):
            continue
        weekdays = PICK_WEEKDAYS.get(sport)
        if weekdays and datetime.date.fromisoformat(day).weekday() not in weekdays:
            continue
        s = by.setdefault(sport, {"slates": 0, "picked": 0})
        s["slates"] += 1
        s["picked"] += 1 if picked else 0
        every[day] = every.get(day, False) or bool(picked)
    return {"days": int(days), "through": (end - datetime.timedelta(days=1)).isoformat(),
            "slates": len(every), "picked": sum(every.values()), "by_sport": by}


def log_pick_of_the_day(conn, payload: dict) -> int:
    """Journal one Pick of the Day. Returns 1 if a row was written.

    Ethan, 2026-09-15: "We will record the 'Pick of the day' record on
    the record page correlated too the sport, and it will have its own
    spot on the record page so we can see how it's doing."

    THREE REFUSALS, AND EACH IS THE FEATURE RATHER THAN A GUARD.

    A ROW THE SELECTOR ITSELF REFUSED IS NEVER RECORDED. `potd.build`
    still returns the best available on a day when nothing clears its
    bars, flagged `below_bar`, so the page is never blank. That flag is
    the whole difference between the two things the page can show, and a
    book padded with rows the selector declined would answer "how do our
    picks do" with "how does our best guess do on the days we had
    nothing", quietly, and only on the thinnest days.

    THE FIRST QUALIFYING PICK OF THE DAY IS THE DAY'S PICK. The boards
    rebuild all day; without this, a sport could churn through picks
    until settle time and the record would keep whichever one happened
    to be showing when the grader ran — choosing, in effect, after
    seeing how the day was going. Locked on the JOURNAL day rather than
    the game's, because "pick of the day" is a claim made on a day. The
    table's own unique key (sport, date, player, market, category) then
    stops the same bet being recorded twice across two days.

    AND NEVER A GAME ALREADY UNDER WAY — `in_play_reason`, the same rule
    every other book answers to since 2026-09-15.
    """
    sport = str(payload.get("sport") or "").strip()
    pick = payload.get("pick")
    date = str(payload.get("date") or "")
    if not sport or not isinstance(pick, dict):
        return 0
    if pick.get("below_bar"):
        return 0
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    # ONE A LEAGUE A DAY, AND THE DAY IS THE GAME'S (16 December 2026). This asked "has this league journaled a
    # pick on today's UTC date" until then, and the site's day is the Eastern one. After 7 PM Eastern the UTC date
    # is tomorrow's, so an evening pick for one of tonight's late games found that date empty, was journaled as a
    # second pick for tonight, and took tomorrow's place: the next day's pick, the one its card showed as BET all
    # day, was refused here, never graded, and the card was never held to it (relock_potd finds a lock only on
    # its game's day). The live journal on 16 December held 15 December's SAS moneyline in the 16th's place, so
    # the Pacers' moneyline on the NBA card could not be recorded, and the day's top pick named nobody ("the
    # board has changed its pick since the one it locked today"). Now the lock is the pick's own game day
    # (game_day_for, the date it is filed and settled under), and a row with no game day keeps its UTC date.
    if potd_day_taken(conn, sport, game_day_for(pick, date) or now[:10]):
        return 0
    keys = potd_row_key(pick)
    if keys is None:
        return 0
    player, market, side, line = keys
    try:
        odds = int(pick.get("odds") or 0)
    except (TypeError, ValueError):
        return 0
    if abs(odds) < 100 or (pick.get("book") or "").lower() == "proxy":
        return 0
    if in_play_reason(pick):
        return 0
    # NOR A HITTER ON A PROJECTED LINEUP — the rule `log_most_likely` keeps
    # (the site audit, 2026-09-24). The first pick journaled is the day's
    # pick, so a scratch here would lock the day to a bet that can never
    # grade: baseball has no absent-player rule. Not journaled, not locked;
    # the day's pick is the first one whose card has posted.
    if pick.get("lineup_confirmed") is False:
        return 0
    # The NFL settles on its WEEK label and every other sport on the
    # game's own date — the same fork `log_most_likely` makes, and for
    # the same reason: a bet dated one day off its own result cannot
    # settle.
    row_date = date if sport == "nfl" \
        else str(pick.get("game_date") or "").strip() or date
    # THE CLAIM IT WAS MADE ON. A game line no model of ours priced
    # (`potd.game_lines`) carries no `model_prob`; its claim is the fair the
    # card printed, and the book's claimed-against-actual reads that.
    claim = pick.get("model_prob")
    if claim is None:
        claim = pick.get("fair_prob")
    cur = _insert_bet(conn,
        "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, "
        "side, line, book, odds, projection, hit_prob, edge, confidence, "
        "grade, stake_units, stake_dollars, lead_min, status, category, "
        "evidence) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?)",
        (game_day_for(pick, date), now, sport, row_date, player, market,
         side, float(line), pick.get("book", ""), odds,
         pick.get("projection"), claim,
         None if pick.get("implied_prob") is None or pick.get("model_prob") is None
         else round(float(pick["model_prob"]) - float(pick["implied_prob"]), 4),
         None, LIKELY_POTD_GRADE if "likely" in (pick.get("source"), payload.get("source")) else "Pick of the Day",
         POTD_STAKE, 0.0,
         _lead_min(pick, _kickoff_map(payload)), POTD_CATEGORY,
         # The witness behind the fair this pick was priced
         # against. `potd.evidence` chose the tier the card
         # printed, so record and card cannot disagree.
         evidence_for(pick)))
    _stamp_team(conn, cur, pick)
    conn.commit()
    return cur.rowcount or 0


#: THE DAY A PICK OF THE DAY ROW BELONGS TO, in SQL: its game's day (Eastern, `game_day`), or for a row journaled
#: before that column was filled, the UTC date it was written, the only day such a row has. The lock
#: (`log_pick_of_the_day`) and every reader of it (`locked_potd_picks`, `potd_results`) ask through this one
#: expression, so they cannot disagree about which day a row is.
POTD_DAY_SQL = "(CASE WHEN COALESCE(game_day, '') <> '' THEN game_day ELSE substr(ts, 1, 10) END)"

#: THE PICK OF THE DAY ROWS OF ONE DAY, the question the lock and its readers ask, and the index that answers it: a
#: few hundred rows of the journal's hundred thousand, filed by their day. Every build and page that asked read the
#: whole journal for them, off the disk when it was not in memory (29 December 2026: 30.6 MB for a journal of 102,006
#: rows, a page or two with the index; the football board's look took 11.8 and 4.2 seconds on the box, some of which
#: its next read of the journal, for the open bets, now waits for instead). The category is written out, not bound, so
#: that the question names the part of the table the index covers.
POTD_ON_DAY_SQL = f"category='{POTD_CATEGORY}' AND {POTD_DAY_SQL}=?"
POTD_INDEX_SQL = (f"CREATE INDEX IF NOT EXISTS bets_potd_day ON bets ({POTD_DAY_SQL}, ts) "
                  f"WHERE category='{POTD_CATEGORY}'")


def potd_day_taken(conn, sport: str, day: str) -> bool:
    """Has ``sport`` already journaled its Pick of the Day for ``day`` (its game's day, Eastern)?"""
    return conn.execute(
        f"SELECT 1 FROM bets WHERE {POTD_ON_DAY_SQL} AND sport=? LIMIT 1",
        (str(day or "")[:10], sport)).fetchone() is not None


def journal_potd(card: dict, conn=None,
                 path: str | None = "web/data/record.json") -> str:
    """Journal the day's pick ONCE THE CARD EXISTS; the build-log line.

    Ethan, 2026-10-14: "we only show the pick of the day record for nfl
    and mlb but no other sport." The college and basketball builds called
    `log_pick_of_the_day` inside their journal blocks, which run BEFORE
    `potd.attach` puts the card on the board — so they journaled an
    absent card on every build since the feature shipped (2026-09-15),
    and the college card's BET picks were shown and never scored. The
    NFL and MLB builds journal after the attach; that is the order this
    is called in: attach, relock (`relock_potd`), publish, then this.

    THE RECORD IS EXPORTED WHEN A ROW IS WRITTEN, because those two
    builds have already run `settle_and_export` by now and the pick would
    otherwise wait a whole cycle to read as riding. Never raises: a busy
    journal costs the log a warning line, never the build its board.
    """
    own = conn is None
    try:
        if own:
            conn = connect()
        if not log_pick_of_the_day(conn, card or {}):
            return ""
        if path:
            export_json(conn, path)
        return "Pick of the Day: recorded."
    except Exception as exc:                                  # noqa: BLE001
        return f"⚠️  Pick of the Day journal skipped: {exc}"
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:                                 # noqa: BLE001
                pass


def is_game_row(row: dict) -> bool:
    """Is this a whole-game bet rather than one player's line?

    ONE DEFINITION, and it earns that the moment a second reader appears.
    `potd_row_key` asks it to pick the right key shape; `potd.disqualify`
    asks it because the Pick of the Day is game markets only (Ethan,
    2026-09-15: "i do want the pick of the day to be moneylines and
    spreads only for all sports ... feels like relying on one player is
    more volitole"). Two copies of this drift the day one of them learns
    about a market the other has not.

    BOTH TESTS, because either can be missing. `kind` is what the maker
    stamped and is the honest answer where it exists; `GAME_MARKETS`
    catches a row that arrived without one — an older board, a hand-built
    payload, a journal row read back.
    """
    if not isinstance(row, dict):
        return False
    return (row.get("kind") == "game"
            or str(row.get("market") or "") in GAME_MARKETS)


def potd_row_key(pick: dict):
    """``(player, market, side, line)`` this pick is JOURNALED under, or None.

    ONE COPY, and it earns that the moment a second reader appears.
    `log_pick_of_the_day` derives this to write the row; the cross-league
    chooser has to derive the SAME tuple to ask "is this the pick this
    league already locked today". Two copies of a derivation that negates
    a spread and rewrites a moneyline as OVER 0.5 is exactly how one book
    ends up right and another wrong — which is `game_row_keys`’ own
    stated lesson, one level down.
    """
    if not isinstance(pick, dict):
        return None
    market = str(pick.get("market") or "")
    player = str(pick.get("player") or "")
    side = str(pick.get("side") or "OVER").upper()
    line = pick.get("line")
    if is_game_row(pick):
        keys = game_row_keys(pick, market)
        if keys is None:
            return None
        player, market, side, line = keys
    if not player or line is None or not market:
        return None
    return player, market, side, line


def _claim_identity(top: dict) -> tuple:
    """What makes two headline claims the same claim.

    League, the journal key, and whether it was a below-bar lean. NOT the
    price: a re-quote is the same claim at a new number, and `odds_history`
    is already the tape for that.
    """
    pick = (top or {}).get("pick")
    if not isinstance(pick, dict):
        return ("", "", "", "", None, "")
    keys = potd_row_key(pick) or ("", "", "", None)
    return ((str(top.get("sport") or ""),) + tuple(keys)
            + (str(pick.get("below_bar") or ""),))


def record_top_pick_claim(conn, top: dict) -> int:
    """Append what the headline says, IF it has changed. Returns rows written.

    Never raises into the refresh cycle: a history that cannot be written
    must not take down the page it is a history of.

    AN ABSENCE IS A CLAIM TOO. "no top pick today" is what the page said,
    and a log that recorded only the days with a pick would answer "how
    does the Top Pick do" without ever mentioning the days it declined to
    name one — which is the same selective silence `log_pick_of_the_day`
    refuses when it keeps below-bar rows off the record.
    """
    try:
        import datetime as _dt
        date = str((top or {}).get("date") or "")[:10]
        if not date:
            return 0
        now = _dt.datetime.utcnow().isoformat(timespec="seconds")
        want = _claim_identity(top)
        last = conn.execute(
            "SELECT sport, player, market, side, line, below_bar "
            "FROM top_pick_log WHERE date=? ORDER BY seq DESC LIMIT 1",
            (date,)).fetchone()
        if last is not None:
            have = (str(last["sport"] or ""), str(last["player"] or ""),
                    str(last["market"] or ""), str(last["side"] or ""),
                    last["line"], str(last["below_bar"] or ""))
            if have == want:
                return 0
        pick = (top or {}).get("pick")
        pick = pick if isinstance(pick, dict) else {}
        odds = pick.get("odds")
        try:
            odds = int(odds) if odds is not None else None
        except (TypeError, ValueError):
            odds = None
        conn.execute(
            "INSERT INTO top_pick_log (ts, date, sport, player, market, "
            "side, line, odds, evidence, below_bar, note) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (now, date, want[0], want[1], want[2], want[3], want[4], odds,
             str(pick.get("evidence") or ""), want[5],
             str((top or {}).get("note") or "")))
        conn.commit()
        return 1
    except Exception:                                         # noqa: BLE001
        return 0


def top_pick_claims(conn, date: str) -> list:
    """Every headline this day carried, oldest first."""
    try:
        rows = conn.execute(
            "SELECT ts, sport, player, market, side, line, odds, evidence, "
            "below_bar, note FROM top_pick_log WHERE date=? ORDER BY seq",
            (str(date or "")[:10],)).fetchall()
    except Exception:                                         # noqa: BLE001
        return []
    return [dict(r) for r in rows]


def recent_top_pick_claims(conn, days: int = 14, today: str | None = None) -> list:
    """``[{"date", "claims": [...]}]`` for the last ``days`` days, newest
    first — every headline the Top Pick carried, in order, published so a
    reader who saw a different pick at 9 a.m. can find it (audit A1-5).
    Days with no claim at all are left out."""
    import datetime as _dt
    end = _dt.date.fromisoformat(today) if today else _dt.datetime.utcnow().date()
    out = []
    for k in range(days):
        day = (end - _dt.timedelta(days=k)).isoformat()
        claims = top_pick_claims(conn, day)
        if claims:
            out.append({"date": day, "claims": claims})
    return out


def read_only(path: str | Path | None = None) -> sqlite3.Connection:
    """`db.read_only` against the journal — see it for why a reader takes
    no schema locks. Kept as a name here because every caller in this
    module reaches for the journal and should not have to name it."""
    from .db import read_only as _read_only
    return _read_only(path if path is not None else DEFAULT_DB)


def evidence_for(row: dict) -> str:
    """Which witness backed this bet's fair, for the journal.

    `potd.evidence` IS THE RULE and is not restated here. It reads
    `exchange_fair`, `sharp_anchored`/`sharp_fair` and `prob_source` off
    the row the card was built from, so a journalled tier can never
    disagree with the tier the reader was shown — which is the whole
    value of storing it.

    Never raises, and the guard is deliberately broad: this runs inside
    the insert loop for every bet on every board, and a row shaped
    unexpectedly must cost its own label, not the night's journal.
    """
    try:
        from . import potd as _potd
        return str(_potd.evidence(row or {}) or "")
    except Exception:                                         # noqa: BLE001
        return ""


def relock_potd(payload: dict, most_likely=None, conn=None,
                day: str | None = None) -> dict:
    """The published Pick of the Day card, re-pointed at today's LOCK.

    THE ONE CALL A BUILD MAKES, immediately before it publishes. See
    `potd.relock` for what this is for and why the board row is
    preferred over the journaled one; this is the half that knows where
    the lock lives.

    NEVER RAISES AND NEVER BLANKS THE CARD. A build must not die because
    the journal was busy, and a card that vanished on a locked database
    would be indistinguishable from a day with no pick. On any trouble
    the payload comes back exactly as it went in — which is the
    pre-lock behaviour, and is wrong in a way a reader can at least see,
    rather than wrong in a way nobody can.
    """
    from . import potd as _potd
    own = conn is None
    try:
        if own:
            conn = read_only()
        # THE LOCK IS SHOWN ON ITS GAME'S DAY, EASTERN, AND NO OTHER.
        # Ethan, 2026-09-29: Monday night's NFL pick (PHI@CHI under,
        # journaled 00:06 UTC — Monday 8:06 PM Eastern) was still the card
        # all of Tuesday, game long over. The lock was looked up by the
        # journal's UTC date, which for an evening pick in the East is
        # the next day. Now: the Eastern day's picks are journaled on that
        # UTC date or the one after, and only a pick whose game is TODAY
        # (Eastern) is put back on the card.
        if (payload or {}).get("off_day"):
            return dict(payload or {})
        today = str(day or _potd.slate_day())[:10]
        sport = str((payload or {}).get("sport") or "")
        # Since 16 December 2026 the lock and its reader are both keyed on the game's day (`POTD_DAY_SQL`), so
        # today's lock is one question; until then this tried today's UTC date and the next. A row with no game day
        # is read by the UTC date it was written, and is still shown only when that is today.
        entry = locked_potd_picks(conn, today, strict=True).get(sport)
        gday = str((entry or {}).get("game_day") or "")[:10]
        if not entry or (gday and gday != today):
            return dict(payload or {})
        return _potd.relock(payload, most_likely, entry["_key"],
                            journal_pick={k: v for k, v in entry.items()
                                          if k != "_key"})
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  Pick of the Day lock not applied ("
              f"{type(exc).__name__}: {exc}) — the card is tonight's "
              f"board choice, which may not be what was journaled today")
        return dict(payload or {})
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:                                 # noqa: BLE001
                pass


def locked_potd_keys(conn, day: str) -> dict:
    """``{sport: (player, market, side, line)}`` — today’s LOCKED picks.

    THE CLAIM A LEAGUE HAS ALREADY MADE. `log_pick_of_the_day` writes the
    first qualifying pick of each journal day and refuses every later one,
    precisely so a sport cannot churn picks until settle time and have the
    record keep whichever happened to be showing. That lock exists in the
    `bets` table and nowhere else, so anything ranking picks ACROSS
    leagues has to read it rather than invent a second one — two locks
    that can disagree is worse than none, because the disagreement is
    invisible from the page.

    Keyed on the JOURNAL day (`ts`), which is what the lock itself is
    keyed on. Returns ``{}`` on any database trouble: a cross-league
    chooser that cannot read the lock must publish nothing rather than
    fall back to ranking whatever is currently on the boards, which is
    the behaviour the lock exists to prevent.
    """
    return {sport: pick["_key"]
            for sport, pick in locked_potd_picks(conn, day).items()}


def potd_results(conn, day: str) -> dict:
    """``{sport: {"status", "units", "_key"}}`` — today's locked picks that
    have been GRADED, read off the same first-of-the-journal-day row the lock
    is (`locked_potd_picks`).

    2026-11-03 (Ethan, on the audit's "the free Pick of the Day travels": a
    share card with "result once settled"): the day's file says how its pick
    went once it has, so the page and the picture a reader shares say it too.
    The record is free; this is that record's newest row, beside its card.
    ``_key`` is the lock's own tuple, so a caller matches a card to its row
    the way the lock does, never a second derivation. {} on any trouble: a
    result is a nicety, never worth the file.
    """
    try:
        # The day is the lock's own (`POTD_DAY_SQL`): the game's day, not the UTC date it was journaled on.
        rows = conn.execute(
            "SELECT sport, player, market, side, line, status, pnl_units FROM bets "
            f"WHERE {POTD_ON_DAY_SQL} ORDER BY ts",
            (str(day or "")[:10],)).fetchall()
    except Exception:                                         # noqa: BLE001
        return {}
    out: dict = {}
    seen: set = set()
    for sport, player, market, side, line, status, pnl in rows:
        sport = str(sport or "")
        if not sport or sport in seen:
            continue           # the FIRST of the day is the day's pick
        seen.add(sport)
        if status in ("won", "lost", "push"):
            out[sport] = {"status": status, "units": round(float(pnl or 0), 2),
                          "_key": (str(player or ""), str(market or ""), str(side or "").upper(),
                                   None if line is None else float(line))}
    return out


def locked_potd_picks(conn, day: str, strict: bool = False) -> dict:
    """``{sport: card-shaped dict}`` — today’s LOCKED picks, read back.

    THE OTHER HALF OF THE LOCK. `locked_potd_keys` above answers "is the
    board still showing what it claimed", which is enough to REFUSE a
    replacement and not enough to SHOW the claim. On 2026-09-15 the MLB
    card had drifted to a below-bar lean because the locked pick's price
    had run out of the band, and nothing could put it back: the key alone
    is not a card. `potd.relock` needs a row.

    IT IS THE FALLBACK, NOT THE SOURCE. What the journal stores is what a
    bet needs to settle — side, line, book, price. It does not store
    which witness stood behind the fair, so a card built from here can
    say what the pick IS but not how good the reason was, and `relock`
    prefers the row still on the board for exactly that reason. This is
    for the day the row genuinely leaves the board.

    `implied_prob` is recovered rather than stored: `log_pick_of_the_day`
    writes `edge` as model minus implied, so implied is model minus edge.
    One derivation, and it is that one inverted.

    Returns ``{}`` on any database trouble — same contract as the keys
    reader above, and for the same reason: a chooser that cannot read the
    lock must publish nothing rather than rank whatever is on the boards.

    ``strict`` RAISES INSTEAD, and exists because {} means two different
    things to two different callers. To a chooser, "could not read" and
    "nothing locked" both correctly mean "do not claim a lock". To
    `relock_potd` they are opposites: one is a quiet day, the other is a
    build about to publish a card that contradicts the record, and it has
    to be able to say which. Same query either way — the contract varies,
    the derivation does not.
    """
    out: dict = {}
    try:
        # BY THE GAME'S DAY (16 December 2026), as the lock itself now is (`POTD_DAY_SQL`): an evening pick in
        # the East is journaled after midnight UTC, and read by that UTC date it was taken for the next day's.
        rows = conn.execute(
            "SELECT sport, player, market, side, line, book, odds, "
            "hit_prob, edge, projection, date, ts, game_day, grade FROM bets "
            f"WHERE {POTD_ON_DAY_SQL} ORDER BY ts",
            (str(day or "")[:10],)).fetchall()
    except Exception:                                         # noqa: BLE001
        # A ledger from before `game_day` existed: the same query without it.
        try:
            rows = conn.execute(
                "SELECT sport, player, market, side, line, book, odds, "
                "hit_prob, edge, projection, date, ts, NULL, grade FROM bets "
                "WHERE category=? AND substr(ts,1,10)=? ORDER BY ts",
                (POTD_CATEGORY, str(day or "")[:10])).fetchall()
        except Exception:                                     # noqa: BLE001
            if strict:
                raise
            return {}
    for r in rows:
        g = (lambda k, i: r[k] if hasattr(r, "keys") else r[i])
        sport = str(g("sport", 0) or "")
        if not sport or sport in out:
            continue           # the FIRST of the day is the day's pick
        line = g("line", 4)
        model = g("hit_prob", 7)
        edge_pts = g("edge", 8)
        implied = (None if model is None or edge_pts is None
                   else round(float(model) - float(edge_pts), 4))
        out[sport] = {
            "player": str(g("player", 1) or ""),
            "market": str(g("market", 2) or ""),
            "side": str(g("side", 3) or "").upper(),
            "line": None if line is None else float(line),
            "book": str(g("book", 5) or ""),
            "odds": None if g("odds", 6) is None else int(g("odds", 6)),
            "model_prob": None if model is None else float(model),
            "implied_prob": implied,
            "projection": g("projection", 9),
            "game_date": str(g("date", 10) or ""),
            "locked_at": str(g("ts", 11) or ""),
            # Its grade: a Likely pick's own (LIKELY_POTD_GRADE) or the Pick of the Day's (`potd.relock`).
            "locked_grade": str(g("grade", 13) or ""),
            # The calendar day the GAME is played (Eastern) — `date` is a
            # week label for football. `relock_potd` shows a lock only on
            # its game's day.
            "game_day": str((r[12] if not hasattr(r, "keys") else r["game_day"]) or ""),
            # The tuple the lock is keyed on, carried so the two readers
            # cannot derive it two different ways.
            "_key": (str(g("player", 1) or ""), str(g("market", 2) or ""),
                     str(g("side", 3) or "").upper(),
                     None if line is None else float(line)),
        }
    return out


def game_row_keys(r: dict, market: str):
    """``(player, market, side, line)`` for a GAME row, or None to skip.

    THE SHAPES `log_recommendations` WRITES FOR THE SAME MARKETS, so
    `_game_actual` grades a row from any book with no new settle path: a
    moneyline is the team at OVER 0.5, a total the matchup key at its
    line, a spread the team at the NEGATED number (the grader compares a
    margin against it), a team total the team at its number. A board's
    own `player` is the pick label ("KC ML"), which reads well on a page
    and matches nothing in the games table.

    ONE COPY, because there are now three books that need it. This lived
    inline in `log_most_likely` and the Pick of the Day needed the same
    twenty lines; a second copy is how the negated spread ends up right
    in one book and wrong in another, which is this module's own
    most-repeated lesson.
    """
    bt = r.get("bet_type") or market
    if bt == "moneyline":
        player, side, line = r.get("team") or "", "OVER", 0.5
    elif bt == "total":
        player = (r.get("matchup") or "").replace(" ", "")
        side, line = str(r.get("side") or "OVER").upper(), r.get("line")
    elif bt == "spread":
        player, side = r.get("team") or "", "OVER"
        line = None if r.get("line") is None else -float(r["line"])
    elif bt == "team_total":
        player = r.get("team") or ""
        side, line = str(r.get("side") or "OVER").upper(), r.get("line")
    else:
        return None
    if not player or line is None:
        return None
    return player, bt, side, float(line)


def _journal_longshot_rows(conn, rows, sport, date, now, category,
                           flat_stake) -> int:
    n = 0
    for r in rows:
        market = r.get("market", "home_runs")
        if market not in SETTLEABLE_LONGSHOTS:
            continue
        try:
            odds = int(r.get("odds") or 0)
        except (TypeError, ValueError):
            continue
        # Real prices only: the boards already filter, but the journal is
        # the last line of defense against a proxy or mis-lined price.
        # Plus-money is required of HOME RUNS alone (their window starts
        # at +250, so a minus price there IS a data error); the TD
        # windows deliberately reach to -150/-200 (engine/longshots.py),
        # and refusing those here would journal only the long half of a
        # board the record claims to grade whole. |odds| < 100 is no
        # American price at all — -105 exists, -95 does not.
        if not r.get("player") or abs(odds) < 100 \
                or (r.get("book") or "").lower() == "proxy":
            continue
        if market == "home_runs" and odds <= 100:
            continue
        # A projected-lineup hitter is a guess about who plays, not a bet.
        # The board still shows him (caveated); the journal waits for the
        # confirmed lineup — otherwise every rest day strands a third of
        # the night's rows as no-shows that can never settle.
        if r.get("lineup_confirmed") is False:
            continue
        if category == "longshot_watch":
            # A pick also sits on the watchlist. One measurement per bet —
            # the record bucket already has him tonight.
            dup = conn.execute(
                "SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? "
                "AND market=? AND category='longshot'",
                (sport, str(r.get("game_date") or "").strip() or date,
                 r["player"], market)).fetchone()
            if dup:
                continue
        # The GAME's own date, not the slate label. A 9pm Eastern first
        # pitch is already tomorrow in UTC, so a slate stamped off a UTC
        # clock can sit a day ahead of the date the box score is filed
        # under — and a bet dated one day off its own result cannot settle.
        # Measured on a real journal: thirty home-run bets dated 07-27 whose
        # players were every one of them logged on 07-26.
        #
        # EXCEPT THE NFL, whose settle key is the WEEK. Its results are
        # filed under season + period "005" and _hist_where resolves that
        # from the "2026-W05" slate label — a TD bet dated with the
        # game's ISO Sunday would query a period nothing is filed under
        # and sit open forever. The drift this fallback repairs cannot
        # happen weekly anyway: a week label has no UTC midnight to cross.
        row_date = date if sport == "nfl" \
            else str(r.get("game_date") or "").strip() or date
        from .losspatterns import minutes_until
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, status, category, lead_min, "
            "park_hr, wind_out, roofed, lineup_slot, lineup_conf) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', "
            "?, ?, ?, ?, ?, ?, ?)",
            # The calendar day — see the note in `log_most_likely`.
            (game_day_for(r, date),
             now, sport, row_date, r["player"], market, "OVER", 0.5,
             r.get("book", ""), odds, None, r.get("model_prob"),
             r.get("edge", r.get("ev_per_unit")), r.get("confidence"),
             r.get("grade", "Watch"), flat_stake, 0.0, category,
             # capture_lag matters MOST here: home runs are the volume, the
             # market that self-closed, and the tail price stale lines hurt.
             _lead_min(r),
             # hr_env: this is the board park and wind exist to explain.
             r.get("park_hr"), r.get("wind_out"),
             1 if r.get("roofed") else 0 if r.get("roofed") is not None
             else None,
             r.get("lineup_slot"),
             1 if r.get("lineup_confirmed") else 0
             if r.get("lineup_confirmed") is not None else None),
            one_side=True)
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    return n


# Stale-line flags journal only on markets whose results we actually ingest;
# anything else would sit open forever and eventually void wrongly. NFL
# yardage markets settle from the weekly stats maintenance ingests Aug–Feb;
# NBA stat markets from the CDN boxscores it ingests Oct–Jun.
STALE_SETTLEABLE = {"total_bases", "hits", "home_runs",
                    "pass_yds", "rush_yds", "rec_yds", "receptions",
                    "pts", "reb", "ast", "fg3m",
                    # Anytime touchdown, since 2026-09-07: it settles from
                    # the same `anytime_td` game-log rows the long-shot
                    # book grades on (SETTLEABLE_LONGSHOTS), as OVER 0.5.
                    # Both football boards feed their touchdown quotes to
                    # the scan (`pipeline.td_scan_rows`, cfb_build), so
                    # the stale signal is sampled on the one prop market
                    # the football edge boards actually stake.
                    "anytime_td"}


# The looser-gates sampler settles from the same ingested logs as the
# main record; only settleable, calibration-open markets journal.
LOOSE_SETTLEABLE = {"total_bases", "hits", "strikeouts"}


def log_priced_out(conn, result: dict, flat_stake: float = 0.1) -> int:
    """Journal the picks the model liked and Kelly refused — 'pricedout'.

    A prop can carry a real grade and still size at 0.00u, because the edge
    bar compares us to the de-vigged fair number while Kelly compares us to
    the price on offer: beat fair by 2% and the vig can still eat it. Those
    used to be flagged recommended, shown on the board, and skipped by the
    journal — landing in no bucket at all.

    They are not bets and never get dollars. They are the empirical answer
    to "was Kelly right to refuse?": paper-track at a flat stake, grade
    nightly, read the bucket's win rate against the prices it declined. If
    this bucket is consistently profitable at those prices, the sizing is
    too strict. If it burns, the refusal was correct and the board is
    better off without them.
    """
    sport = result.get("sport", "mlb")
    date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    n = 0
    for r in result.get("priced_out") or []:
        if r.get("market") in LONGSHOT_MARKETS:
            continue                      # the HR board keeps its own record
        try:
            odds = int(r.get("odds") or 0)
        except (TypeError, ValueError):
            continue
        # A proxy price is not a price anyone declined; there is nothing to
        # learn from grading against a number no book offered.
        if (not r.get("player") or not odds
                or (r.get("book") or "").lower() == "proxy"
                or r.get("has_market") is False):
            continue
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'pricedout')",
            # The calendar day — see the note in `log_most_likely`.
            (game_day_for(r, date),
             now, sport, date, r["player"], r["market"],
             (r.get("side") or "OVER").upper(), float(r.get("line") or 0),
             r.get("book", ""), odds, r.get("projection"), r.get("hit_prob"),
             r.get("edge"), r.get("confidence"), r.get("grade", "?"),
             flat_stake, 0.0),
            one_side=True)
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    conn.commit()
    return n


def priced_out_report(conn) -> dict:
    """Was Kelly right to refuse these? The bucket's own scorecard."""
    p = performance(conn, category="pricedout")
    p["recent"] = recent_settled(conn, limit=15, category="pricedout")
    return p


def log_near_misses(conn, result: dict, flat_stake: float = 0.1) -> int:
    """Journal the props that JUST missed the bar — category='loose'.

    The standing question "should the filters be looser?" gets an
    empirical answer: paper-track the near-misses at a flat stake with
    zero dollar exposure, grade them nightly, and read the bucket's ROI.
    Profitable over 100+ graded → loosen the real gates. Burning → the
    gates were right. Never mixed into the headline record.
    """
    sport = result.get("sport", "mlb")
    date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    n = 0
    for r in result.get("near_miss") or []:
        if r.get("market") not in LOOSE_SETTLEABLE:
            continue
        try:
            odds = int(r.get("odds") or 0)
        except (TypeError, ValueError):
            continue
        if not r.get("player") or not odds or (r.get("book") or "").lower() == "proxy":
            continue
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, move_delta, move_steam, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'loose')",
            # The calendar day — see the note in `log_most_likely`.
            (game_day_for(r, date),
             now, sport, date, r["player"], r["market"],
             (r.get("side") or "OVER").upper(), float(r.get("line") or 0),
             r.get("book", ""), odds, None, r.get("hit_prob"), r.get("edge"),
             None, r.get("grade", "Near miss"), flat_stake, 0.0,
             # THE point of this bucket for the movement question. A pick
             # the movement veto killed lands here with quality just under
             # 70 and, without these two, is indistinguishable from a prop
             # that simply graded low. That is the whole population whose
             # outcomes say whether the veto earns its keep.
             r.get("move_delta"), r.get("move_steam")),
            one_side=True)
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    conn.commit()
    return n


#: EVERY LEAGUE'S NEAR-MISSES, ON PAPER (step AJN, 30 November 2026; Ethan, 29 November: "create new ideas that
#: could help select better picks ... edge bets ... for all sports"). Baseball's sampler above has journaled the
#: props that just missed its bar since August, and it answered its question: 3,577 graded at a flat 0.1u made +2.7%,
#: its unders 1,111-605 (+9.6 units) where its overs broke even. No other league had one, so whether the football,
#: basketball and hockey Edge bars sit in the right place could not be read anywhere: the record grades only what a
#: board posted. This journals, each build, the props a board priced at a real book and did NOT post whose value per
#: unit at our own chance is no worse than NEAR_EV_FLOOR — the best NEAR_PER_BUILD of them, best first — flat 0.1u,
#: no dollars, in the same looser-gates book (category 'loose'): never staked, never in the headline record, graded
#: by the settle pass like every other row. `near_miss_book` reads it back per league and side. It promotes nothing:
#: a league's bar moves only by a later step made with that record in hand.
#:
#: The markets each league's settle pass already grades (the Edge and Most Likely books journal all of them):
#: football's volume and yardage markets, basketball's box-score counts, hockey's skater and goalie counts.
#: Touchdowns and the other long shots keep their own book (LONGSHOT_MARKETS).
NEAR_PROP_MARKETS = frozenset({
    "receptions", "rec_yds", "rush_yds", "rush_att", "pass_yds", "pass_att", "pass_cmp", "pass_td", "pass_int",
    "rush_rec_yds", "tackles_ast", "kick_pts",
    "pts", "reb", "ast", "fg3m", "stl", "blk", "reb_ast", "pra", "pts_reb", "pts_ast",
    "fgm", "ftm", "stl_blk",
    "sog", "points", "assists", "goals", "saves", "blocks"})
#: How far below break-even a prop's value per unit may sit and still count as a near-miss: three cents a unit, about
#: a point and a half of chance at an even price.
NEAR_EV_FLOOR = -0.03
#: The most near-misses one build journals. A board rebuilds every few minutes and a re-quoted prop keeps its first
#: row (the pick key), so this bounds each build, not the day.
NEAR_PER_BUILD = 40
#: The grade a near-miss row carries, so the record can tell it from baseball's.
NEAR_GRADE = "Near miss"


def near_ev(p: float, odds: int) -> float:
    """Value per unit staked at chance ``p`` and American ``odds``."""
    dec = 1.0 + (odds / 100.0 if odds > 0 else 100.0 / -odds)
    return p * (dec - 1.0) - (1.0 - p)


def log_prop_near_misses(conn, result: dict, flat_stake: float = 0.1, limit: int = NEAR_PER_BUILD) -> int:
    """Journal a board's near-miss props — category 'loose', on paper (NEAR_PROP_MARKETS above).

    ``result`` is the board's own payload (or the part of it a build hands the journal): its ``recommendations`` are
    read, and a row counts when the board did not post it (not ``recommended``, not a pick the record alone held, which
    `log_recommendations` already papers), it carries a real book's price (``has_market`` not False, a named book that
    is not a proxy), our chance and the price are numbers, its market is in NEAR_PROP_MARKETS, its game has not
    started (`in_play_reason`, strict: from kickoff through the week), and its value per unit at our chance is at
    least NEAR_EV_FLOOR. Best value first, at
    most ``limit``. Returns how many rows were written. The sport is named or nothing is written (`log_stale_flags`
    says why a default here would file one league's rows under another's)."""
    sport = str(result.get("sport") or "").strip().lower()
    if not sport:
        raise ValueError("log_prop_near_misses needs the sport in the payload")
    date = result.get("date", "")
    kick = _kickoff_map(result)
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    cands = []
    for r in result.get("recommendations") or []:
        if not isinstance(r, dict) or r.get("recommended") or record_held(r):
            continue
        if r.get("market") not in NEAR_PROP_MARKETS or r.get("has_market") is False or not r.get("player"):
            continue
        if str(r.get("book") or "").strip().lower() in ("", "proxy"):
            continue
        try:
            odds = int(r.get("odds"))
            p = float(r.get("hit_prob"))
            line = float(r.get("line"))
        except (TypeError, ValueError):
            continue
        if not odds or not 0.0 < p < 1.0:
            continue
        ev = near_ev(p, odds)
        # STRICT, as the Most Likely books are (STRICT_START_CATEGORIES): a board rebuilt after a game's start can
        # still carry its props, at prices taken in play, and a near-miss is a pre-game claim or nothing.
        if ev < NEAR_EV_FLOOR or in_play_reason(r, kick, strict=True):
            continue
        cands.append((ev, r, odds, p, line))
    cands.sort(key=lambda c: -c[0])
    n = 0
    for ev, r, odds, p, line in cands[:max(0, int(limit))]:
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, move_delta, move_steam, lead_min, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'loose')",
            (game_day_for(r, date), now, sport, date, r["player"], r["market"],
             str(r.get("side") or "OVER").upper(), line, r.get("book", ""), odds, r.get("projection"),
             round(p, 4), round(ev, 4), None, NEAR_GRADE, flat_stake, 0.0,
             r.get("move_delta"), r.get("move_steam"), _lead_min(r, kick)),
            one_side=True)
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    conn.commit()
    return n


def near_miss_book(conn, since: str | None = None) -> dict:
    """``{sport: {"n", "w", "l", "net_u", "staked", "roi", "sides": {side: {...}}, "markets": {market: {side:
    {...}}}}}`` — the looser-gates book (category 'loose') per league, split by the side each near-miss took, the
    record step AJN's question is read on (does a league's bar leave money behind, and on which side?). Settled rows
    only; a push risked nothing and stays out of the stake, as everywhere on the record."""
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    args: tuple = ((since,) if since else ()) + _bargs

    def cell() -> dict:
        return {"n": 0, "w": 0, "l": 0, "net_u": 0.0, "staked": 0.0}

    def add(c: dict, r) -> None:
        c["n"] += r["n"]; c["w"] += r["w"] or 0; c["l"] += r["l"] or 0
        c["net_u"] += r["u"]; c["staked"] += r["s"]

    def done(c: dict) -> dict:
        c["roi"] = round(c["net_u"] / c["staked"], 4) if c["staked"] else 0.0
        c["net_u"], c["staked"] = round(c["net_u"], 2), round(c["staked"], 2)
        return c
    out: dict = {}
    for r in conn.execute(
            "SELECT sport, market, UPPER(COALESCE(side, 'OVER')) side, COUNT(*) n, SUM(status='won') w, "
            "SUM(status='lost') l, COALESCE(SUM(pnl_units),0) u, "
            "COALESCE(SUM(CASE WHEN status='push' THEN 0 ELSE stake_units END),0) s "
            "FROM bets WHERE category='loose' AND status IN ('won','lost','push')" + win
            + " GROUP BY sport, market, UPPER(COALESCE(side, 'OVER'))", args):
        if not r["sport"]:
            continue
        sp = out.setdefault(r["sport"], {**cell(), "sides": {}, "markets": {}})
        add(sp, r)
        add(sp["sides"].setdefault(r["side"], cell()), r)
        add(sp["markets"].setdefault(r["market"], {}).setdefault(r["side"], cell()), r)
    for sp in out.values():
        done(sp)
        for c in sp["sides"].values():
            done(c)
        for m in sp["markets"].values():
            for c in m.values():
                done(c)
    return out


def loose_report(conn, since: str | None = None) -> dict:
    """The looser-gates scoreboard: flat-stake record for the near-miss
    bucket, plus the decision framing the Record page renders."""
    p = performance(conn, category="loose", since=since)
    p["recent"] = recent_settled(conn, limit=15, category="loose", since=since)
    return p


# --- the prediction desk (Kalshi paper book) --------------------------------
# Ethan, 2026-08-11: "I've never once seen a recommended bet for our
# prediction market." These three functions are the missing spine: the
# desk's recommendations journal at a flat paper stake, resolve against
# the exchange's own settlements, and report as their own bucket — the
# identical earn-your-stakes contract the loose book runs under. A
# hundred-plus graded rows deciding promotion, not a feeling.

PREDMARKET_FLAT_STAKE = 0.1


def _price_to_american(prob: float) -> int:
    """The American odds a binary price implies — display + ROI math."""
    p = min(max(float(prob), 0.01), 0.99)
    return int(round(-100 * p / (1 - p))) if p >= 0.5 \
        else int(round(100 * (1 - p) / p))


def log_predmarket(conn, recs: list[dict], date: str | None = None) -> int:
    """Journal the desk's recommendations — category='predmarket'.

    One row per market ticker per day (the bets table's unique key, with
    the ticker in the player column). The price PAID is the side's own:
    buying NO at a 41-cent YES market costs 59 cents. hit_prob records
    what the desk claimed, so calibration can grade the claim later.
    """
    date = date or datetime.date.today().isoformat()
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    n = 0
    for r in recs:
        if not r.get("rec") or not r.get("ticker") or r.get("prob") is None:
            continue
        side = r.get("rec_side") or "YES"
        cost = float(r["prob"]) if side == "YES" else 1 - float(r["prob"])
        # THE PRICE PAID, fee included (audit 2026-09-30, B7-1): ROI and
        # CLV grade against what the contract actually cost. `line` keeps
        # the quoted price the desk saw; `edge` is the net edge when the
        # desk computed one; `fee_bps` says how much the venue kept.
        from .exchangefees import fee_bps as _fee_bps, paid as _paid
        fee = r.get("fee_bps")
        fee = int(fee) if fee is not None else _fee_bps("kalshi", cost)
        edge_net = r.get("net_edge_pts", r.get("edge_pts"))
        model_p = r.get("model_p")
        p_side = (float(model_p) if side == "YES" else 1 - float(model_p)) \
            if model_p is not None else None
        # THE DAY THE CONTRACT IS ABOUT, not the day the desk spoke.
        # This insert never wrote `game_day` at all, so every row left
        # here NULL and `day_expr` fell back to `date` — which for this
        # bucket alone is the RECOMMENDATION day. The two can be a month
        # apart: on 2026-08-11 the desk journaled 130 NFL game contracts
        # for September, and every one of them bucketed into August on
        # the profit calendar, the curve and the settle window.
        #
        # `predmarket_event_date` exists for exactly this and was written
        # against the same problem one layer down; reading the ticker
        # here is what stops the hole opening again on every new row.
        # Falls back to the slate date when a ticker carries no date,
        # which is the state every row was already in.
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (ts, sport, date, game_day, player, "
            "market, side, line, book, odds, hit_prob, edge, grade, "
            "stake_units, stake_dollars, status, category, fee_bps) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'predmarket', ?)",
            (now, r.get("sport", "kalshi"), date,
             predmarket_event_date(r["ticker"]) or date, r["ticker"],
             r.get("desk", "kalshi_ml"), side, round(cost * 100, 1),
             "kalshi", _price_to_american(_paid("kalshi", cost)), p_side,
             (edge_net or 0) / 100.0,
             r.get("title", "")[:60] or "Desk", PREDMARKET_FLAT_STAKE,
             0.0, fee),
            one_side=True)
        n += cur.rowcount
    conn.commit()
    return n


#: The event date Kalshi encodes in a game ticker: KXNFLGAME-26SEP13DALNYG-DA
#: is the Dallas/NY game on 2026-09-13. Two-digit year, three-letter month,
#: two-digit day, always preceded by a dash.
_PM_TICKER_DATE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")
_PM_MONTHS = {m: i + 1 for i, m in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
     "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"))}


def predmarket_event_date(ticker: str | None) -> str | None:
    """The ISO date a Kalshi ticker's contract is ABOUT, or None.

    THE HOLE THIS CLOSES. `log_predmarket` stores the day the desk made
    the recommendation, because the bets table has one date column and
    every other bucket journals on its slate date. For a prediction
    market those are not the same day and can be a month apart: on
    2026-08-11 the desk journaled 130 NFL game contracts for September.

    Everything downstream that asks "should this have graded by now?"
    was reading the journal date, so all 130 looked two weeks overdue
    the moment they were written — the doctor called them stuck, and
    `--settle all` swept twelve dead days finding `0 game(s)` on each,
    forever. The date is right there in the ticker; nothing had read it.

    Returns None for anything unparseable, and callers must treat that
    as "unknown", never as "fine" — an undated contract that really is
    stranded still needs to be visible.
    """
    m = _PM_TICKER_DATE.search(str(ticker or "").upper())
    if not m:
        return None
    mon = _PM_MONTHS.get(m.group(2))
    if not mon:
        return None
    try:
        return datetime.date(2000 + int(m.group(1)), mon,
                             int(m.group(3))).isoformat()
    except ValueError:
        return None                      # 26FEB30 and friends


def open_predmarket_tickers(conn, today: str | None = None) -> list[str]:
    """Open contracts worth asking the exchange to settle.

    A market cannot settle before its own event, so a September contract
    journaled in August is a request that can only ever come back
    unsettled. During a football season the open book is mostly those,
    and asking about all of them is a settlement pull that grows with the
    schedule instead of with the work.

    The cutoff is TOMORROW, not today, and anything whose ticker carries
    no readable date is always included: a day of slack costs one batch,
    and a contract we stop asking about is a contract that never grades —
    which is the failure this whole change exists to remove.
    """
    today = today or datetime.date.today().isoformat()
    try:
        cutoff = (datetime.date.fromisoformat(today)
                  + datetime.timedelta(days=1)).isoformat()
    except ValueError:
        cutoff = None
    out = []
    for r in conn.execute(
            "SELECT DISTINCT player FROM bets WHERE category='predmarket' "
            "AND status='open'"):
        ev = predmarket_event_date(r["player"]) if cutoff else None
        if ev is None or ev <= cutoff:
            out.append(r["player"])
    return out


def resolve_predmarket(conn, results: dict) -> int:
    """Grade open desk bets against exchange settlements.

    ``results``: {ticker: "yes" | "no"} for markets that finalized. A
    binary market cannot push. A win pays the odds journaled beside it,
    which are the price paid with the exchange's fee in it.

    IT PAID THE QUOTED PRICE UNTIL 30 DECEMBER 2026. The fee went into `odds` on 30 September (`log_predmarket`), and a
    win still paid (1-c)/c on the quote in `line`: 544 wins were each paid about 7% over the odds they are listed at,
    and the Record's game-winner desk read +8.75u over 2,392 settled where those odds give +0.26u."""
    n = 0
    for row in conn.execute(
            "SELECT id, player, side, line, odds, stake_units FROM bets "
            "WHERE category='predmarket' AND status='open'").fetchall():
        res = (results.get(row["player"]) or "").lower()
        if res not in ("yes", "no"):
            continue
        won = (row["side"] or "YES").lower() == res
        odds = float(row["odds"] or 0) or _price_to_american((row["line"] or 50.0) / 100.0)
        stake = row["stake_units"] or PREDMARKET_FLAT_STAKE
        pnl = round(stake * (odds / 100.0 if odds > 0 else 100.0 / -odds), 4) if won else -stake
        conn.execute(
            "UPDATE bets SET status=?, pnl_units=?, pnl_dollars=0 WHERE id=?",
            ("won" if won else "lost", pnl, row["id"]))
        n += 1
    conn.commit()
    return n


#: A contract whose event is this far past and which the exchange no
#: longer returns at all is not going to settle — the market was
#: withdrawn or the ticker was never one the exchange knew.
PREDMARKET_LOST_DAYS = 14
PREDMARKET_LOST_NOTE = ("Voided: the exchange no longer lists this contract "
                        f"{PREDMARKET_LOST_DAYS} days after its event.")
PREDMARKET_CANCELLED_NOTE = "Voided: the exchange cancelled this contract."


@_audited("settle_predmarket")
def settle_predmarket(conn, fetch=None, today: str | None = None) -> dict:
    """Grade every open desk ticket the exchange has finalised.

    THIS WAS NEVER WIRED. `resolve_predmarket` takes ``{ticker: "yes"|"no"}``
    and nothing in production ever built that mapping — the settlement
    pull (`kalshi.fetch_markets_by_tickers`) existed, the grader existed,
    and no line joined them. Ethan, 2026-09-14: 103 desk tickets open on
    the Record page, the oldest from August.

    ``fetch(tickers) -> raw market objects`` is injectable; the default is
    the exchange pull. Only tickets whose event date is today or past are
    asked about (an undated ticker is asked about too — unknown is not
    "fine").
    A returned market with a yes/no result grades; one the exchange
    cancelled voids; one the exchange no longer lists at all, more than
    PREDMARKET_LOST_DAYS after its event, voids with the note saying so.
    A fetch that fails changes nothing.
    """
    import datetime as _dt
    today_d = _dt.date.fromisoformat(today) if today else _dt.date.today()
    rows = conn.execute(
        "SELECT id, player, date, game_day FROM bets "
        "WHERE category='predmarket' AND status='open'").fetchall()
    asked: dict = {}
    for r in rows:
        when = predmarket_event_date(r["player"]) or r["game_day"] or None
        # TODAY'S EVENTS ARE ASKED ABOUT TOO (2026-10-13). This skipped
        # `when >= today`, so a ticket on tonight's game was first asked
        # about tomorrow. A market still open answers with no result and
        # grades nothing; the request is one batch either way.
        if when and when > today_d.isoformat():
            continue                     # the event has not happened
        asked[r["player"]] = when
    out = {"checked": len(asked), "settled": 0, "voided": 0, "error": ""}
    if not asked:
        return out
    if fetch is None:
        from .sources.kalshi import fetch_markets_by_tickers as fetch
    try:
        markets = fetch(sorted(asked))
    except Exception as exc:                                 # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    results: dict = {}
    cancelled: list = []
    seen: set = set()
    for m in markets or []:
        t = str((m or {}).get("ticker") or "")
        if t not in asked:
            continue
        seen.add(t)
        res = str(m.get("result") or "").lower()
        status = str(m.get("status") or "").lower()
        if res in ("yes", "no"):
            results[t] = res
        elif status in ("cancelled", "canceled", "voided"):
            cancelled.append(t)
    out["settled"] = resolve_predmarket(conn, results)
    lost_before = (today_d - _dt.timedelta(days=PREDMARKET_LOST_DAYS)).isoformat()
    # A CONTRACT THE PULL DID NOT RETURN IS NOT YET A WITHDRAWN ONE. The
    # batch pull keeps going when one batch fails, so an unseen ticker
    # can be a dropped batch rather than a delisted market. The old
    # unseen ones are asked about again, on their own, and only a pull
    # that answers and still omits them says they are gone. A pull that
    # raises voids nothing.
    lost = [t for t, when in asked.items()
            if t not in seen and t not in cancelled and when and when < lost_before]
    if lost:
        try:
            confirm = {str((m or {}).get("ticker") or "") for m in (fetch(sorted(lost)) or [])}
        except Exception as exc:                             # noqa: BLE001
            out["error"] = f"{type(exc).__name__}: {exc}"
            confirm = set(lost)                              # nothing is voided
        lost = [t for t in lost if t not in confirm]
    for t in asked:
        if t in cancelled:
            note = PREDMARKET_CANCELLED_NOTE
        elif t in lost:
            note = PREDMARKET_LOST_NOTE
        else:
            continue
        cur = conn.execute(
            "UPDATE bets SET status='void', pnl_units=0, pnl_dollars=0, why_note=? "
            "WHERE category='predmarket' AND status='open' AND player=?", (note, t))
        out["voided"] += cur.rowcount
    conn.commit()
    return out


def predmarket_report(conn, since: str | None = None) -> dict:
    """The desk's own scoreboard — never mixed into the headline record."""
    p = performance(conn, category="predmarket", since=since)
    p["recent"] = recent_settled(conn, limit=15, category="predmarket", since=since)
    return p


def log_stale_flags(conn, result: dict, flat_stake: float = 0.1) -> int:
    """Journal the scanner's stale-line flags — the sampler for our best-
    measured signal.

    A book pricing a side ≥1pt cheaper than the field's consensus beat the
    eventual close 64.8% of the time (+1.49pt CLV, z=11.6) on 30k harvested
    quotes. That was measured on CLOSES; this bucket measures the thing
    that matters — does TAKING the flagged price make money at settlement?
    Flat stake, zero dollars, category='stale', never in the headline
    record. Pre-game flags only: an in-play price is stale for reasons the
    scanner can't see.

    The journal key has no side column, so if both sides of one prop are
    flagged the same day, only the larger gap (rows arrive gap-sorted)
    journals — fine for a measurement bucket.
    """
    # THE SPORT IS NAMED OR NOTHING IS WRITTEN, and the default that used
    # to sit here is the reason. It was `"mlb"`, and `nfl_build` called
    # this with its raw slate payload — which carries a `date` and no
    # `sport` key at all. So every NFL stale-line flag was journalled as a
    # BASEBALL bet. Measured on the droplet 2026-09-10: 107 open rows with
    # sport='mlb' and date='2026-W01' across pass_yds, rush_yds, rec_yds,
    # receptions and anytime_td — which is `STALE_SETTLEABLE`'s football
    # half exactly.
    #
    # They can never settle. `_hist_where` turns sport='mlb' + a week
    # label into `sport='mlb' AND period='2026-W01'`, and no baseball row
    # is ever filed under an NFL week, so the lookup comes back empty for
    # ever and reads as the ordinary "results not in yet". Two further
    # costs, both silent: the shadow book's per-sport verdict for the NFL
    # was measuring an empty sample, and the MLB record's open count was
    # carrying a hundred football bets.
    #
    # A DEFAULT CANNOT BE RIGHT HERE. Six leagues journal through this
    # function and the sibling journal calls disagreed about the fallback
    # — `log_longshots` guessed "mlb", `log_most_likely` guessed "nfl" —
    # which is proof that neither guess was reasoned. Raising is what
    # makes a mislabel impossible instead of invisible; every call site
    # stamps the sport, and tests/test_stale_flag_sport.py holds them to
    # it, so this can only fire on a caller nobody has written yet.
    sport = result.get("sport") or ""
    if not sport:
        raise ValueError(
            "log_stale_flags needs the sport in the payload — a default "
            "here filed every NFL flag as a baseball bet (2026-09-10)")
    slate_date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    rows = ((result.get("market_scan") or {}).get("stale")) or []
    # HAS THIS SPORT'S BOOK EARNED THE EDGE BOOK? Asked once per slate,
    # not per row, so one verdict governs the whole day's flags.
    #
    # A promoted flag is journaled as an EDGE BET INSTEAD OF a shadow
    # one — not as well as. The same bet in two books would be counted
    # twice by `book_records` and would let the sampler keep grading the
    # consequences of its own promotion. The settled rows that earned
    # the promotion stay exactly where they are, as the evidence.
    promoted = stale_promoted(conn, sport)
    kick = _kickoff_map(result)
    category = "main" if promoted else "stale"
    stake = STALE_PROMOTED_STAKE if promoted else flat_stake
    grade = STALE_PROMOTED_GRADE if promoted else "Stale"
    n = 0
    for r in rows:
        if in_play_reason(r, kick):
            continue
        market = r.get("market") or ""
        if market not in STALE_SETTLEABLE or not r.get("player"):
            continue
        try:
            odds = int(r.get("odds"))
            line = float(r.get("line"))
        except (TypeError, ValueError):
            continue
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, lead_min, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?)",
            # Slate-level date first: it's the key settling maps to the
            # history DB (NFL journals '2025-W05', not the game's ISO day).
            # …and the calendar day beside it — see `log_most_likely`.
            # THE GAME'S OWN DATE outside the NFL, as every other journal
            # does (`log_most_likely`, `_journal_longshot_rows`): a college
            # flag raised on Thursday for a Saturday game was filed under
            # Thursday, and the settler looks a day either side of it.
            (game_day_for(r, slate_date or ""),
             now, sport,
             (slate_date or r.get("date")) if sport == "nfl"
             else (str(r.get("game_date") or "").strip() or slate_date or r.get("date")),
             r["player"], market,
             (r.get("side") or "OVER").upper(), line, r.get("book", ""), odds,
             None,
             # hit_prob = the field's consensus implied — what the flag
             # claims the true price is; edge = the gap being sampled.
             r.get("consensus"), (r.get("gap_pts") or 0) / 100.0,
             None, grade, stake, 0.0, _lead_min(r, kick), category),
            one_side=True)
        _stamp_team(conn, cur, r)
        n += cur.rowcount
    conn.commit()
    return n


def stale_report(conn, since: str | None = None) -> dict:
    """The stale-line sampler's scoreboard: flat-stake record, hit rate vs
    the break-even the taken prices implied, and the consensus the flags
    claimed. If hit rate can't beat the taken price's break-even, the
    measured CLV never cashes and the signal stays display-only."""
    # The headline was windowed and the hit-rate row was not, so one
    # panel disagreed with itself (2026-08-24 six-day review).
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    p = performance(conn, category="stale", since=since)
    row = conn.execute(
        "SELECT AVG(CASE WHEN odds > 0 THEN 100.0 / (odds + 100.0) "
        "            ELSE -odds / (100.0 - odds) END) AS taken_p, "
        "AVG(hit_prob) AS consensus_p, AVG(edge) AS avg_gap, "
        "SUM(status='won') AS w, COUNT(*) AS n "
        "FROM bets WHERE category='stale' AND status IN ('won','lost')" + win,
        wargs).fetchone()
    p["avg_taken_implied"] = round(row["taken_p"], 4) if row["taken_p"] is not None else None
    p["avg_consensus_implied"] = (round(row["consensus_p"], 4)
                                  if row["consensus_p"] is not None else None)
    p["avg_gap_pts"] = round(row["avg_gap"] * 100, 2) if row["avg_gap"] is not None else None
    p["actual_hit_rate"] = round(row["w"] / row["n"], 4) if row["n"] else None
    p["recent"] = recent_settled(conn, limit=15, category="stale",
                                 since=since)
    return p


#: Settled stale flags a sport needs before its verdict is a claim. Two
#: hundred at a 52% break-even puts one standard error at 3.5 points —
#: enough to tell 64% from 52%, which is the gap the CLV measurement
#: predicts, and not enough to be fooled by a lucky fortnight.
STALE_PROMOTE_MIN_N = 200
#: …and the hit rate has to clear the break-even by this many standard
#: errors. Two, the same bar `engine.gamecal` and `engine.nflinfo` hold
#: a coefficient to.
STALE_PROMOTE_Z = 2.0


def stale_verdict(conn, since: str | None = None,
                  min_n: int = STALE_PROMOTE_MIN_N,
                  min_z: float = STALE_PROMOTE_Z) -> dict:
    """Per sport: does TAKING the stale price pay, and may it become a pick?

    THE MEASUREMENT THIS DECIDES ON. `marketscan.stale_quotes` flags a
    book pricing a side at least a point under the field's consensus;
    on 30,448 harvested quotes that price beat the eventual close 64.8%
    of the time (+1.49 points of CLV, z = 11.6). Closing-line value is
    the professional's evidence of an edge, and it is not the same as
    money: a flag can beat the close and still lose to the vig. So
    every flag is journaled as a shadow bet — flat 0.1u, category
    'stale', never in the headline record — and this reads that book.

    THE RULE, so a promotion is arithmetic and not a mood: a sport's
    flags become a pick when they have ``min_n`` settled results, the
    hit rate clears the AVERAGE BREAK-EVEN OF THE PRICES ACTUALLY TAKEN
    by ``min_z`` standard errors, and the flat-stake ROI is positive.
    Break-even is per bet (−110 needs 52.4%, +120 needs 45.5%) and is
    averaged over the book's own prices, so a sport whose flags sit on
    longer prices is not held to a bar that belongs to another.

    PER SPORT, because the books, the markets and the liquidity differ.
    A baseball verdict says nothing about football's flags, and the
    NFL's own book only began with the season. Returns
    ``{sport: {n, wins, hit_rate, break_even, se, z, roi, verdict, why}}``;
    a sport with no settled flags is absent, and ``verdict`` is either
    "promote" or "hold" with ``why`` naming the guard that held it.
    Nothing here promotes anything — the pipeline that would act on a
    "promote" is a separate change, made with this number in hand.
    """
    import math as _math
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    rows = conn.execute(
        "SELECT sport, "
        "  COUNT(*) AS n, "
        "  SUM(status='won') AS w, "
        "  AVG(CASE WHEN odds > 0 THEN 100.0 / (odds + 100.0) "
        "           ELSE -odds / (100.0 - odds) END) AS be, "
        "  SUM(COALESCE(pnl_units, 0)) AS pnl, "
        "  SUM(COALESCE(stake_units, 0)) AS staked "
        "FROM bets WHERE category='stale' AND status IN ('won','lost')" + win +
        " GROUP BY sport", wargs).fetchall()
    out: dict = {}
    for r in rows:
        n, w, be = int(r["n"]), int(r["w"] or 0), float(r["be"] or 0.0)
        if not n or not 0.0 < be < 1.0:
            continue
        hit = w / n
        se = _math.sqrt(be * (1.0 - be) / n)
        z = (hit - be) / se if se > 0 else 0.0
        roi = (float(r["pnl"] or 0.0) / float(r["staked"])) if r["staked"] else 0.0
        if n < min_n:
            verdict, why = "hold", f"{n} settled flags, needs {min_n}"
        elif z < min_z:
            zs = f"{z:+.1f}"
            verdict, why = "hold", (f"hit rate {hit:.1%} is {'0.0' if zs in ('-0.0', '+0.0') else zs} standard errors "
                                    f"from the {be:.1%} break-even, needs {min_z:+.1f}")
        elif roi <= 0:
            verdict, why = "hold", f"flat-stake ROI {roi:+.1%} — beats the rate, not the vig"
        else:
            verdict, why = "promote", (f"{hit:.1%} over a {be:.1%} break-even on {n} flags, "
                                       f"z {z:+.1f}, ROI {roi:+.1%}")
        # Six places: the Record prints these to a tenth beside `why`, and the NFL's 42.05...% rounded to four first
        # read "42.0% break-even" under "the 42.1% break-even" (30 December 2026).
        out[r["sport"]] = {"n": n, "wins": w, "hit_rate": round(hit, 6),
                           "break_even": round(be, 6), "se": round(se, 4),
                           "z": round(z, 2), "roi": round(roi, 4),
                           "verdict": verdict, "why": why}
    return out


#: What a PROMOTED stale flag is staked at, per bet.
#:
#: FLAT, and flat on purpose. The evidence that earns a promotion is a
#: flat-stake ROI over 200+ settled flags at the prices actually taken —
#: so the bet that evidence licenses is the one it measured. Kelly would
#: size on a win probability the sampler never estimated: the flag says
#: "this price is a point below the field", not "this side wins 58% of
#: the time". Sizing on a number nobody measured is how the 0.5 guess
#: cost twelve NFL bets in August (see `measured_shrink`).
#:
#: Deliberately smaller than a full unit. A promotion says the signal
#: has cleared a bar, not that it is the best thing on the board, and
#: the first real-money run of any promoted book is itself evidence.
STALE_PROMOTED_STAKE = 0.5

#: The grade a promoted flag carries, so the edge book can be cut by it.
#: The Record page's Grade split then shows promoted-stale rows as their
#: own line inside the edge book — if the signal decays after promotion,
#: that is where it shows, separately from the model's own picks.
STALE_PROMOTED_GRADE = "Stale edge"


def stale_promoted(conn, sport: str, since: str | None = None) -> bool:
    """Has this sport's stale-line book EARNED a place in the edge book?

    Ethan, 2026-09-19: "us not having any edge bets for cfb in 2 weeks is
    a problem so we need to fix that." College's model cannot supply
    them — `gamecal` measures its disagreement with the line at a
    NEGATIVE slope over 2,016 games, so `temper` shrinks every edge to
    nothing and the board correctly grades Pass. Reopening that path
    would stake money on a signal measured to lose.

    The stale-line book is the other way in, and it was built for
    exactly this: it bets a PRICE DISAGREEMENT — a book a point below
    the field's consensus — not an opinion about who wins. It has been
    journaling since the season opened so it could earn its way up, and
    `stale_verdict` has been computing the answer every export. Nothing
    has ever read it. Its own docstring says so: "the pipeline that
    would act on a promote is a separate change, made with this number
    in hand." This is that change.

    THE BAR IS ARITHMETIC, not a mood, and it is `stale_verdict`'s: 200+
    settled flags, a hit rate clearing the average break-even OF THE
    PRICES ACTUALLY TAKEN by two standard errors, and a positive
    flat-stake ROI. Nothing here can lower it.

    FAILS CLOSED. Any error reading the journal returns False. The
    opposite default is what `measured_shrink` documents as having cost
    real money: a board that reverts to a guess when a file will not
    open, and says nothing. Here the safe direction is obvious — not
    promoting costs a missed bet, wrongly promoting stakes money on an
    unverified signal.
    """
    try:
        v = stale_verdict(conn, since=since).get(sport) or {}
        return v.get("verdict") == "promote"
    except Exception:                                         # noqa: BLE001
        return False


def log_form_picks(conn, result: dict, team_form: dict,
                   flat_stake: float = 0.1) -> int:
    """The team-form sampler: for every slate game where a HOT team meets a
    COLD one (form gap ≥ the bar), journal the hot side's moneyline at the
    REAL book price, flat 0.1u, category='form'.

    This is the measurement the "we're missing hot teams" instinct needs:
    streaks are the most public stat in sports, so the default assumption is
    the market already prices them. The sampler finds out — at the prices we
    could actually bet — and the fixed promotion bar (100+ graded, z ≥ 2,
    positive ROI) decides whether form ever becomes a recommendation input.
    Settles automatically through the existing moneyline path (player = the
    team picked, line 0.5, side OVER, actual 1/0).
    """
    from .mlb.teamform import FORM_GAP_BAR, form_score
    sport = result.get("sport", "mlb")
    slate_date = result.get("date", "")
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    scores = {t: form_score(f) for t, f in (team_form or {}).items()}
    n = 0
    for g in result.get("games", []):
        home, away = g.get("home"), g.get("away")
        sh, sa = scores.get(home), scores.get(away)
        if sh is None or sa is None or abs(sh - sa) < FORM_GAP_BAR:
            continue
        hot, _hot_score = (home, sh) if sh > sa else (away, sa)
        odds = g.get("home_ml") if hot == home else g.get("away_ml")
        if not odds:
            continue                      # no real price — nothing to sample
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'form')",
            # The calendar day — see the note in `log_most_likely`.
            (game_day_for(g, slate_date or ""),
             now, sport, slate_date or g.get("date"), hot, "moneyline",
             "OVER", 0.5, "best", int(odds), None,
             # edge column carries the form gap being sampled.
             None, round(abs(sh - sa), 3), None, "Form", flat_stake, 0.0),
            one_side=True)
        n += cur.rowcount
    conn.commit()
    return n


def form_report(conn, since: str | None = None) -> dict:
    """The form sampler's scoreboard: does backing hot teams at real prices
    make money? Mirrors stale_report; graded nightly with everything else."""
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    p = performance(conn, category="form", since=since)
    row = conn.execute(
        "SELECT AVG(CASE WHEN odds > 0 THEN 100.0 / (odds + 100.0) "
        "            ELSE -odds / (100.0 - odds) END) AS taken_p, "
        "AVG(edge) AS avg_gap, SUM(status='won') AS w, COUNT(*) AS n "
        "FROM bets WHERE category='form' AND status IN ('won','lost')" + win,
        wargs).fetchone()
    p["avg_taken_implied"] = round(row["taken_p"], 4) if row["taken_p"] is not None else None
    p["avg_form_gap"] = round(row["avg_gap"], 3) if row["avg_gap"] is not None else None
    p["actual_hit_rate"] = round(row["w"] / row["n"], 4) if row["n"] else None
    p["recent"] = recent_settled(conn, limit=15, category="form",
                                 since=since)
    return p


#: ONE FIGHT, ONE BET (30 December 2026). The card's own date is the day of its first bout still ahead
#: (`ufc_build.select_card`), so it moves with the clock, and a pick up from Friday to Sunday was journaled under each
#: of those days and graded each time: 49 settled picks were 32 fights, and the record's 20-29 at +20.4% was 11-21 at
#: -3.0% with each fight once. A pick is filed under its own bout's day, and a man with a pick inside this many days of
#: it has that bet already: nobody fights twice in three days, and the first price is the claim.
UFC_SAME_FIGHT_DAYS = 3


def log_ufc_picks(conn, result: dict) -> int:
    """Journal the UFC card's picks — category='ufc', its own probation
    bucket (docs pattern: a newly opened gate earns its way into any
    headline through its own graded record, never by assertion).

    player = the fighter picked, market = moneyline, line 0.5, side OVER,
    actual 1/0 — the standard grader applies. Real prices only."""
    if result.get("status") != "card" or not result.get("picks"):
        return 0
    from .simfightboard import _et_date
    bout_day = {str(name): _et_date(b["commence"]) for b in result.get("sim_bouts") or [] if b.get("commence")
                for name in (b.get("a"), b.get("b")) if name}
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    n = 0
    for p in result["picks"]:
        odds = p.get("odds")
        date = bout_day.get(str(p.get("pick"))) or result.get("event_date", "")
        if not odds or not p.get("pick") or not date:
            continue
        if conn.execute("SELECT 1 FROM bets WHERE category='ufc' AND player=? AND date<>? "
                        "AND ABS(julianday(date) - julianday(?)) <= ? LIMIT 1",
                        (p["pick"], date, date, UFC_SAME_FIGHT_DAYS)).fetchone():
            continue
        cur = _insert_bet(conn,
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, "
            "line, book, odds, projection, hit_prob, edge, confidence, grade, "
            "stake_units, stake_dollars, status, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', 'ufc')",
            # A no-op for a daily sport, whose `date` already IS the
            # day — stamped anyway so the rule holds at every insert
            # rather than at the ones somebody remembered.
            (game_day_for(p, date),
             now, "ufc", date, p["pick"], "moneyline", "OVER", 0.5,
             p.get("book", ""), int(odds), None, p.get("p_final"),
             p.get("edge"), None, "Pick",
             float(p.get("stake_units") or 0), 0.0),
            one_side=True)
        n += cur.rowcount
    conn.commit()
    return n


#: A card this far past with no completed bout for the fighter is a
#: bout that did not happen — scratched, postponed off the card, or a
#: name the results feed spells differently — and a book voids a bout
#: that does not happen. Ethan, 2026-09-14: one UFC row from August
#: still open on the Record page, a month after the card.
UFC_UNRESOLVED_DAYS = 10
UFC_UNRESOLVED_NOTE = ("Voided: no completed bout for this fighter within "
                       f"{UFC_UNRESOLVED_DAYS} days of the card — scratched, "
                       "moved, or unmatched in the results feed.")


@_audited("settle_ufc")
def settle_ufc(conn, fetch_result=None, today=None) -> int:
    """Settle open UFC picks from post-card results.

    ``fetch_result(name, since_date)`` defaults to the ESPN MMA lookup;
    injectable for tests. won → 1/0 through the standard side-aware
    grader; a draw/NC voids, exactly as a book would. A card
    UFC_UNRESOLVED_DAYS past with still no completed bout voids too,
    with the note saying so."""
    import datetime as _dt
    if fetch_result is None:
        from .sources.espnmma import latest_result as fetch_result
    today = today or _dt.date.today()
    settled = 0
    for b in conn.execute("SELECT * FROM bets WHERE status='open' "
                          "AND sport='ufc'").fetchall():
        try:
            since = _dt.date.fromisoformat(b["date"])
        except (TypeError, ValueError):
            continue
        # A CARD STILL AHEAD (9 December 2026). The lookup reads a bout only on or after the pick's day and on or
        # before today (espnmma.latest_result), and the unresolved void waits UFC_UNRESOLVED_DAYS past the card, so
        # a pick whose card is after today can neither grade nor void. Asking cost every settle pass about thirteen
        # cached reads a fighter (17.5 s a pass on the box with next Saturday's card open) and ESPN's requests every
        # six hours. Asked from the card's day on.
        if since > today:
            continue
        try:
            res = fetch_result(b["player"], since)
        except Exception:
            continue
        if not res:
            if (today - since).days > UFC_UNRESOLVED_DAYS:
                conn.execute("UPDATE bets SET status='void', pnl_units=0, "
                             "pnl_dollars=0, why_note=? WHERE id=?",
                             (UFC_UNRESOLVED_NOTE, b["id"]))
                settled += 1
            continue                       # card not fought/ingested yet
        if res.get("won") is None:
            conn.execute("UPDATE bets SET status='void', pnl_units=0, "
                         "pnl_dollars=0 WHERE id=?", (b["id"],))
        else:
            _settle_one(conn, b, 1.0 if res["won"] else 0.0, None)
        settled += 1
    conn.commit()
    return settled


def _fights(conn, since: str | None = None) -> tuple:
    """The settled fight picks as (each fight's first row, [(a later row of the same fight, its first row)])."""
    rows = conn.execute("SELECT id, player, date, status, stake_units, pnl_units FROM bets WHERE category='ufc' "
                        "AND status IN ('won','lost','push') AND stake_units > 0"
                        + (" AND date >= ?" if since else "") + " ORDER BY date, id", (since,) if since else ()).fetchall()
    first, kept, again = {}, [], []
    for r in rows:
        try:
            day = datetime.date.fromisoformat(r["date"])
        except (TypeError, ValueError):
            continue
        was = first.get(r["player"])
        if was is None or (day - was[0]).days > UFC_SAME_FIGHT_DAYS:
            first[r["player"]] = (day, r)
            kept.append(r)
        else:
            again.append((r, was[1]))
    return kept, again


#: OFF UNTIL THE OWNER SAYS YES (30 December 2026). On, the settle pass retires the seventeen rows that are a fight
#: entered again: each stays in the journal as a void naming the row it repeats (`_drop_duplicate`, what every other
#: doubled row has become since audit P0-1), and the UFC record reads 11-21, -0.23u, -3.0% everywhere in place of
#: 20-29, +2.45u, +20.4%. Off, the rows are left alone and the pages say the fights' own record beside the count.
RETIRE_REPEATED_FIGHTS = False


@_audited("ufc_repeats")
def retire_repeated_fights(conn) -> int:
    """Retire the rows that are a fight entered again; how many. Nothing while the switch is off, or once clean."""
    again = _fights(conn)[1] if RETIRE_REPEATED_FIGHTS else []
    for row, first in again:
        _drop_duplicate(conn, row["id"], first["id"])
    if again:
        conn.commit()
    return len(again)


def _each_fight_once(conn, since: str | None = None) -> dict | None:
    """The settled fight picks with each fight once, at its first price: {"entries", "fights", "wins", "losses",
    "net_units", "units_staked", "roi", "note"}, or None when no fight is in the journal twice.

    The rows graded again under a later day of the same weekend (UFC_SAME_FIGHT_DAYS) are still counted by every other
    figure, because a settled row is never changed; until they are retired the pages say the fights' own record too."""
    kept, again = _fights(conn, since)
    if not again:
        return None
    won, lost = (sum(r["status"] == s for r in kept) for s in ("won", "lost"))
    units, staked = (round(sum(r[k] or 0 for r in kept), 2) for k in ("pnl_units", "stake_units"))
    roi = units / staked if staked else 0.0
    note = (f"{len(kept) + len(again)} entries for {len(kept)} fights: a pick that stayed up over a weekend was entered again each day "
            f"until 30 December. With each fight once, at its first price: {won}-{lost}, {units:+.2f}u, {roi:+.1%}."
            .replace(" -", " \u2212"))
    return {"entries": len(kept) + len(again), "fights": len(kept), "wins": won, "losses": lost, "net_units": units,
            "units_staked": staked, "roi": round(roi, 4), "note": note}


def ufc_report(conn, since: str | None = None) -> dict:
    """The UFC bucket's scoreboard — same shape the other probation
    buckets export, graded fight by fight."""
    p = performance(conn, category="ufc", since=since)
    p["recent"] = recent_settled(conn, limit=15, category="ufc", since=since)
    p["each_fight_once"] = _each_fight_once(conn, since)
    return p


# --- settling ---------------------------------------------------------------
def _grade_side_aware(b, actual: float) -> tuple[str, float]:
    """(status, pnl_units) for a bet at a given actual — SIDE-AWARE.

    ``actual > line`` is only a win for an OVER — grading unders with the
    over's rule inverts half the journal, the same bug that once inverted the
    backtest's P&L."""
    side = (b["side"] or "OVER").upper()
    if actual == b["line"]:
        return "push", 0.0
    won = (actual > b["line"]) == (side == "OVER")
    if won:
        return "won", (american_to_decimal(b["odds"]) - 1.0) * (b["stake_units"] or 0.0)
    return "lost", -(b["stake_units"] or 0.0)


def _settle_one(conn, b, actual: float, closing_line: float | None,
                actual_minutes: float | None = None,
                closing_odds: float | None = None) -> None:
    """Grade one open bet and advance the bankroll.

    ONLY WHILE IT IS OPEN (30 December 2026). After a restart a build and the settle lane can grade the same bets at the
    same time: each bet came out right and its dollars went into the bankroll twice (two passes over 300 bets, 5 runs of
    5: 422 to 512 for 711), and the bankroll sets the dollar stake of every later bet."""
    status, pnl_u = _grade_side_aware(b, actual)
    pnl_d = round(pnl_u / b["stake_units"] * b["stake_dollars"], 2) if b["stake_units"] else 0.0
    graded = conn.execute(
        "UPDATE bets SET status=?, actual=?, pnl_units=?, pnl_dollars=?, "
        "closing_line=?, actual_minutes=?, closing_odds=? WHERE id=? AND status='open'",
        (status, actual, round(pnl_u, 4), pnl_d, closing_line,
         actual_minutes,
         int(closing_odds) if closing_odds is not None else None,
         b["id"])).rowcount
    if graded:
        set_cfg(conn, "bankroll", round(bankroll(conn) + pnl_d, 2))


def _leg_row(rows, leg):
    """The stat row for a KNOWN doubleheader leg. Leg 1 owns the plain
    game_id; later legs carry the ``-G{n}`` suffix the ingest stamps in
    chronological order (MLB's game log is oldest-first). None when the
    bet doesn't know its leg or the row isn't there."""
    if not leg:
        return None
    leg = int(leg)
    for r in rows:
        gid = str((r["game_id"] if "game_id" in r.keys() else "") or "")
        tail = gid.rsplit("-G", 1)
        n = int(tail[1]) if len(tail) == 2 and tail[1].isdigit() else 1
        if n == leg:
            return r
    return None


def _pick_dh_game(games_rows, b, actual_fn):
    """Resolve which games row a TEAM-market bet grades against.

    Singles pass straight through (once final). On a doubleheader day a
    bet that knows its leg takes that game; a legacy bet without one
    settles only if the outcome is identical either way — and once every
    leg is final with the outcomes still disagreeing, it voids: grading
    against a coin-flip choice of game would be invention, and leaving
    it open forever is phantom exposure. Returns (row_or_None, verdict)
    where verdict is "void" or None (None row = wait).
    """
    rows = list(games_rows or [])
    finals = [g for g in rows
              if g["home_score"] is not None and g["away_score"] is not None]
    if len(rows) <= 1:
        return (finals[0] if finals else None), None
    picked = _leg_row(rows, b["leg"] if "leg" in b.keys() else None)
    if picked is not None:
        if picked["home_score"] is None or picked["away_score"] is None:
            return None, None            # our leg isn't final yet
        return picked, None
    if not finals:
        return None, None
    outcomes = {_grade_side_aware(b, actual_fn(g))[0] for g in finals}
    if len(outcomes) == 1 and len(finals) == len(rows):
        return finals[0], None
    if len(outcomes) > 1 and len(finals) == len(rows):
        return None, "void"
    return None, None                    # partial day — wait for the rest


def _team_day_final(hist_conn, where, wargs, log_row) -> bool:
    """True only with POSITIVE evidence the team's whole day is final —
    games rows exist and every one has a score. No games rows = no
    evidence = False; voiding an ambiguous bet needs proof, not absence."""
    team = log_row["team"] if "team" in log_row.keys() else None
    if not team:
        return False
    r = hist_conn.execute(
        f"SELECT COUNT(*), COALESCE(SUM(home_score IS NOT NULL), 0) "
        f"FROM games WHERE {where} AND (home=? OR away=?)",
        (*wargs, team, team)).fetchone()
    tot, fin = int(r[0] or 0), int(r[1] or 0)
    return bool(tot) and fin == tot


def _team_day_unfinished(hist_conn, where, wargs, log_row) -> bool:
    """True when the stat row's team has a game that day WITHOUT a final
    score in the games table — meaning the row may be a partial line from a
    game in progress, and nothing should grade against it yet. Unknown team
    or no game rows = no evidence either way → False (legacy behavior; the
    ingest layer separately withholds same-day rows for teams in play)."""
    team = log_row["team"] if "team" in log_row.keys() else None
    if not team:
        return False
    r = hist_conn.execute(
        f"SELECT COUNT(*), COALESCE(SUM(home_score IS NOT NULL), 0) "
        f"FROM games WHERE {where} AND (home=? OR away=?)",
        (*wargs, team, team)).fetchone()
    tot, fin = int(r[0] or 0), int(r[1] or 0)
    return bool(tot) and fin < tot


def _too_early_to_grade(hist_conn, where, wargs, log_row, bet_date: str) -> bool:
    """Should this stat row be treated as evidence yet?

    Two guards, because one signal was never enough:

      * _team_day_unfinished — the team HAS a game row that day without a
        final score. Positive evidence of a game in play. Catches nothing
        when the row is missing entirely.
      * that missing row is the actual bug. parse_results only writes games
        that FINISHED, so a game not yet started has no row at all, the
        first guard abstained, and the settler graded tonight's props
        against a stat line of zeros — every UNDER a winner, every OVER a
        loser, hours before first pitch. That is the wall of ticks and
        crosses on the Record page for games nobody has played.

    So on TODAY's and future dates the burden of proof flips: grade only
    with positive confirmation that the team's day is final. A game that
    has not started is, by definition, today or later — which is exactly
    where the strict rule bites and nowhere else.

    Older dates keep the permissive rule on purpose. Their games ARE over;
    absence of a games row there means thin ingest coverage (backfilled
    player logs predate the games table for whole seasons), and being
    strict would strand every one of those bets as open forever. So the
    strict window self-heals: a genuinely finished game that never got
    ingested waits a day, then grades.

    The window is today OR YESTERDAY because the two dates compared are not
    on the same clock — a 9pm Eastern first pitch is already tomorrow in
    UTC, so on a UTC box "today" turns strict off at the exact hour night
    games are being played.
    """
    if _team_day_unfinished(hist_conn, where, wargs, log_row):
        return True
    strict_from = (datetime.date.today()
                   - datetime.timedelta(days=1)).isoformat()
    if str(bet_date or "") >= strict_from:
        return not _team_day_final(hist_conn, where, wargs, log_row)
    return False


def _day_was_ingested(hist_conn, where: str, wargs: list) -> bool:
    """Does the history DB know anything about this day's games at all?

    Without this the audit below flags everything. A date with no game rows
    tells us nothing — the day may predate the games table, or belong to a
    sport that never stored scores. Absence of THIS team's final is only
    evidence when the day itself was ingested.
    """
    return bool(hist_conn.execute(
        f"SELECT COUNT(*) FROM games WHERE {where}", wargs).fetchone()[0])


def _team_day_not_final(hist_conn, where: str, wargs: list, team: str) -> bool:
    """True unless this team has a game with a FINAL SCORE that day.

    Deliberately stricter than _team_day_unfinished, which abstains when
    there are no game rows for the team. That abstention is the whole
    problem: parse_results only stores FINAL games, so a game in progress
    has no row at all, the guard returned False, and the settler graded
    against a partial stat line. For a repair pass the burden of proof runs
    the other way — confirm the game finished, or treat the grade as
    suspect.
    """
    if not team:
        return False
    n = hist_conn.execute(
        f"SELECT COUNT(*) FROM games WHERE {where} AND (home=? OR away=?) "
        f"AND home_score IS NOT NULL", (*wargs, team, team)).fetchone()[0]
    return not n


def premature_settles(conn, hist_conn) -> list[dict]:
    """Bets graded against a game that had not finished. Read-only.

    The ingest used to store partial stat lines from games in progress (see
    engine/ingest.py — the withholding guard read a field nobody filled), so
    the settler could grade a bet mid-game. An OVER already past its line
    lands on the right answer early; an UNDER grades as WON in the fourth
    inning and then the man doubles.

    A row is suspect when its day WAS ingested, the player has a stat line
    for it, and the player's team has no game with a final score that day.

    The day-ingested precondition is skipped inside the strict window (see
    _too_early_to_grade). It exists so a date that predates the games table
    doesn't flag its whole slate, but a graded bet on a game that has not
    STARTED is the loudest version of this bug and produces no games rows
    at all — the precondition was hiding exactly the rows worth showing.
    """
    out: list[dict] = []
    strict_from = (datetime.date.today()
                   - datetime.timedelta(days=1)).isoformat()
    for b in conn.execute(
            "SELECT * FROM bets WHERE status IN ('won','lost','push') "
            "ORDER BY date, player"):
        where, wargs = _hist_where(b)
        try:
            if (str(b["date"] or "") < strict_from
                    and not _day_was_ingested(hist_conn, where, wargs)):
                continue
            rows = hist_conn.execute(
                f"SELECT * FROM player_game_logs WHERE {where} AND player=? "
                f"AND market=?", (*wargs, b["player"], b["market"])).fetchall()
        except Exception:
            continue
        if not rows:
            # A bet graded through the DATE-SHAPE fallback has no row on its
            # own date at all — the settler reached back a day for it. Those
            # are the ones the fallback graded against last night's stat line
            # while tonight's game had not started, so the audit has to look
            # where the settler looked or it cannot see them. Without this it
            # skipped exactly the bets the repair exists to reopen.
            try:
                rows, wargs = _neighbour_day_rows_raw(hist_conn, b, where,
                                                      wargs)
            except Exception:
                continue
            if not rows:
                continue                # graded from something else entirely
            # The team is playing on the bet's OWN date and has not finished:
            # the grade came from the wrong game. _neighbour_day_rows now
            # refuses this case going forward; this finds the ones already in
            # the journal from when it did not.
            _, own_args = _hist_where(b)
            if _team_day_unfinished(hist_conn, where, own_args, rows[0]):
                out.append(_suspect(b, rows[0]))
            continue
        team = rows[0]["team"] if "team" in rows[0].keys() else ""
        if not _team_day_not_final(hist_conn, where, wargs, team):
            continue
        out.append(_suspect(b, rows[0]))
    return out


def _suspect(b, row) -> dict:
    """One row of the premature-settle audit. Reports what it touched rather
    than a count — this feeds a tool that edits a betting record."""
    return {
        "id": b["id"], "sport": b["sport"], "date": b["date"],
        "player": b["player"], "market": b["market"], "side": b["side"],
        "line": b["line"], "category": b["category"],
        "team": (row["team"] if "team" in row.keys() else "") or "",
        "status": b["status"], "actual": b["actual"],
        "pnl_dollars": b["pnl_dollars"] or 0.0,
        "pnl_units": b["pnl_units"] or 0.0,
    }


@_audited("repair_premature")
def repair_premature(conn, hist_conn, apply: bool = False) -> dict:
    """Reopen prematurely graded bets and drop the partial rows they used.

    Dry by default. Applying does three things in one transaction, and all
    three are required:

      * the bet returns to 'open' with its result fields cleared;
      * the bankroll is REVERSED by that bet's dollars, because _settle_one
        advanced it — reopening without this leaves phantom P&L behind;
      * the partial stat rows are deleted, because a re-settle would
        otherwise reach the same verdict from the same bad data.

    Returns what it did (or would do), never a bare count: this edits a
    betting record, and "47 rows repaired" is not something anyone can
    check afterwards.
    """
    rows = premature_settles(conn, hist_conn)
    plan = {"suspect": rows, "applied": bool(apply),
            "bankroll_before": bankroll(conn),
            "dollars_reversed": round(sum(r["pnl_dollars"] for r in rows), 2),
            "logs_deleted": 0}
    if not apply or not rows:
        plan["bankroll_after"] = plan["bankroll_before"] - (
            plan["dollars_reversed"] if rows else 0.0)
        return plan
    emptied: set = set()
    for r in rows:
        conn.execute(
            "UPDATE bets SET status='open', actual=NULL, pnl_units=NULL, "
            "pnl_dollars=NULL WHERE id=?", (r["id"],))
        b = conn.execute("SELECT * FROM bets WHERE id=?", (r["id"],)).fetchone()
        where, wargs = _hist_where(b)
        try:
            cur = hist_conn.execute(
                f"DELETE FROM player_game_logs WHERE {where} AND player=? "
                f"AND market=?", (*wargs, r["player"], r["market"]))
            plan["logs_deleted"] += cur.rowcount
            if cur.rowcount:
                emptied.add(b["sport"])
        except Exception:
            pass
    set_cfg(conn, "bankroll",
            round(plan["bankroll_before"] - plan["dollars_reversed"], 2))
    conn.commit()
    hist_conn.commit()
    # A delete can free a rowid the next row takes back, so the kept
    # game-log reads of those sports are dropped (engine/logcache.forget).
    from . import logcache
    for sport in emptied:
        logcache.forget(sport)
    plan["bankroll_after"] = bankroll(conn)
    return plan


def _snapshot_stream(want, siblings: bool = False, since: float | None = None,
                     start: int | None = None):
    """The snapshot file for these bets: every row when ``want`` is None,
    else only the lines whose text names a wanted market and player
    (`linemoves.stream_wanted`, which says why: the settle pass parsed the
    whole file up to three times a pass, and the builds ran out of time).
    ``siblings``: their first-initial-and-surname kin too (`_wanted_rows`).
    ``since`` (an epoch, with ``want``): only the lines stamped from about
    then on; ``start``: from that byte offset on (`_PassSnapshots`)."""
    from .linemoves import stream_history, stream_wanted
    return (stream_history() if want is None
            else stream_wanted(want, siblings=siblings, since=since, start=start))


def _wanted_rows(rows, want, siblings: bool = False):
    """Only the snapshots of the bets being settled.

    THE BOX'S HISTORY IS 2.7 MILLION ROWS (2026-10-08, 444 MB), and the two
    snapshot readers below grouped all of it to answer a handful of open
    bets — over 2 GB even with linemoves keeping only a close's fields, and
    the settle chores were killed for it. ``want`` is the open bets'
    ``{(normalized player, market)}``; every row of those keys is kept, so
    each of their closes, legs and stamps is exactly what the whole file
    gives. ``None`` keeps everything (a caller that wants the full map).

    ``siblings`` (2026-11-06) also keeps, in a wanted market, every player
    who shares a wanted one's first initial and surname: a close reader
    sees a quote set filed under two such players only with both halves in
    hand (`linemoves._Copies`), and the one copied from may hold no bet."""
    if want is None:
        yield from rows
        return
    from .linemoves import _loose
    from .sources.oddsapi import normalize_name
    markets = {m for _p, m in want}
    kin = {(_loose(n), m) for n, m in want} if siblings else set()
    names: dict = {}
    for r in rows:
        m = r.get("market")
        if m not in markets:
            continue
        p = r.get("player") or ""
        n = names.get(p)
        if n is None:
            n = names[p] = normalize_name(p)
        if (n, m) in want or (kin and (_loose(n), m) in kin):
            yield r


def _snapshot_closes(want=None, since: float | None = None, start: int | None = None) -> dict:
    """``{(normalized player, market, date): closing line}`` from the free
    line-move snapshots. The fallback CLV source: harvested odds_history
    closes cost credits and only exist for backtested dates, while these
    snapshots accrue on every paid live pull anyway."""
    try:
        # STREAMED, AND HONESTLY WORTH ABOUT 3 MB. This runs inside
        # `settle_from_history`, which every board build calls at the end
        # of every cycle, so it looked like a twin of the `todays_rows`
        # case that took the NFL build to 1.6 GB. It is not, and the
        # measurement said so: 536 MB against 533 on a 400,000-row file.
        #
        # `closing_lines_by_date` groups with `grouped.setdefault(key,
        # []).append(r)` — it RETAINS every row — so the peak is set while
        # grouping, and removing the file-as-a-string underneath it does
        # not lower a maximum reached later. Streaming still drops two
        # full copies of the file and cannot be worse, so it stays; the
        # number is small and saying otherwise would be inventing one.
        #
        # The real saving here would be to stop holding whole rows in
        # `grouped` and keep only the fields the reduce needs. That is a
        # change to the settling path and wants its own measurement.
        from .linemoves import closing_lines_by_date
        # With the wanted players' loose-key kin, so a copy is seen whole
        # and left out (`linemoves._Copies`, 2026-11-06).
        return closing_lines_by_date(_wanted_rows(_snapshot_stream(want, siblings=True, since=since,
                                                                   start=start),
                                                  want, siblings=True))
    except Exception as exc:     # noqa: BLE001
        # NEVER LET CLV BOOKKEEPING BLOCK SETTLING — and never let it fail
        # in silence either. `{}` here is indistinguishable from "no
        # snapshots have accrued yet", so a corrupt history file or a
        # renamed column would take CLV to zero and read as a quiet
        # Tuesday. CLV is the verdict metric this whole Pick of the Day
        # feature is measured on (docs/PICK_OF_THE_DAY.md §7), so its
        # source going dark is the last thing that should be inferred
        # from an absence.
        print(f"  ⚠️  CLV closes unavailable — {type(exc).__name__}: {exc}. "
              f"Settling continues; closing-line value will read empty "
              f"until this is fixed.")
        return {}


def _close_line_of(b, dates, who, harvested: dict, snaps_of) -> tuple:
    """``(harvested close or None, closing line or None)`` for one settled
    player prop: THE ONE RULE settling (`settle_from_history`) and the line
    repair (`repair_closing_lines`) both read.

    The harvested close first, never from after the bet's own kickoff
    (audit P0-2); one that nothing proves pre-game gives way to a snapshot
    close cut at a RECORDED start, which is proven. No harvested close:
    our own recorded snapshots, so CLV accrues without spending credits.
    ``snaps_of`` hands back the snapshot index, so a caller that holds it
    lazily reads it only when a close needs it. Both indexes take a day's
    close at the sportsbooks' number, never an exchange's ladder
    (`db.close_quote`, `linemoves.closing_lines_by_date`)."""
    close = _pregame_close(close_at(harvested or {}, who, dates), b)
    if close is not None and not _close_proven(close, b):
        stamped = getattr(snaps_of(), "stamped", ())
        if any((who, b["market"], d) in stamped for d in dates):
            close = None
    if close:
        return close, float(close["line"])
    snap = snaps_of()
    return None, next((v for v in (snap.get(_leg_key(snap, (who, b["market"], d), b))
                                   for d in dates) if v is not None), None)


def _snapshot_price_close(index, b, who: str, dates) -> dict:
    """``{"over", "under"}``: this bet's price close in our own snapshots
    (`_snapshot_close_odds`'s index), or ``{}``.

    UNDER ITS OWN DATE, THEN ITS CLOSE DAYS (2026-11-08). The index files a
    close under its game's day, and this read it under the bet's ``date``
    alone: a daily sport's date is that day, but an NFL bet's is its week's
    label ("2026-W10"), which no close is ever filed under, so not one NFL
    bet ever took its price close (or the field's fair close the matched
    CLV reads) from the snapshots; only a purchased close or the same
    book's gave it a price. The line close has always read the bet's
    `close_dates`; the price close reads them too, after its own date, so a
    daily sport's bet reads exactly what it did."""
    ln = round(float(b["line"]), 1) if b["line"] is not None else None
    for d in [b["date"]] + [x for x in (dates or []) if x != b["date"]]:
        got = index.get(_leg_key(index, (who, b["market"], d, ln), b))
        if got:
            return got
    return {}


def _close_odds_from(close: dict | None, bet_line, side: str | None):
    """The bet's side of a HARVESTED close, or None if it isn't its close.

    `db.closing_odds_by_date` hands back ``line``, ``over_odds`` and
    ``under_odds`` for the day's last snapshot. Three ways this is not
    the price of the bet in hand, and each returns None rather than a
    number that would be silently wrong:

    * no harvested row for that player and date at all;
    * the row closed at a DIFFERENT line — a price at another line is a
      different bet (see `linemoves.closing_odds_by_date`, where reading
      one as CLV inverted the measurement by 18 points on the bets whose
      line had moved most);
    * the side wasn't offered. 0 is the parser's word for "not quoted",
      not a price of zero — many props are Over-only, and treating the
      missing under as a number is how a phantom edge gets recorded on a
      bet nobody could have placed.
    """
    if not close:
        return None
    line = close.get("line")
    if bet_line is not None and line is not None:
        try:
            if round(float(line), 1) != round(float(bet_line), 1):
                return None
        except (TypeError, ValueError):
            return None
    key = "under_odds" if (side or "OVER").upper() == "UNDER" else "over_odds"
    price = close.get(key)
    try:
        price = int(price) if price is not None else 0
    except (TypeError, ValueError):
        return None
    if not price or abs(price) < 100:
        # 0 is "not quoted"; anything inside +/-100 is not a legal
        # American price at all. `repair_closing_odds` applies the same
        # floor to the snapshot store — a rule about PRICES, so it holds
        # wherever the price came from.
        return None
    return price


def _snapshot_close_odds(markets=None, want=None, since: float | None = None,
                         start: int | None = None) -> dict:
    """``{(player, market, date): {"over": px, "under": px}}``.

    The price companion to :func:`_snapshot_closes`. Same free source, and
    the one that makes CLV mean anything on a fixed-line market: a
    home-run prop's LINE closes at 0.5 every night, so line CLV there is a
    zero that says nothing, while the price moves all evening.

    BOTH SIDES since 2026-08-09. It returned the over alone, and the
    caller keyed on (player, market, date) with no side, so every UNDER
    bet banked the OVER's close as its own — see
    `linemoves.closing_odds_by_date` for how that surfaced.
    """
    try:
        # Streamed, with the same small honest saving `_snapshot_closes`
        # above measures — `closing_odds_by_date` groups the same way.
        from .linemoves import closing_odds_by_date
        if markets:
            # Only the markets the caller will ask about (the close repair,
            # one sport at a time): the box OOM-killed the all-sport run at
            # 1.37 GB on 2026-10-06.
            return closing_odds_by_date(r for r in _wanted_rows(_snapshot_stream(want, siblings=True),
                                                                want, siblings=True)
                                        if r.get("market") in markets)
        return closing_odds_by_date(_wanted_rows(_snapshot_stream(want, siblings=True, since=since,
                                                                  start=start),
                                                 want, siblings=True))
    except Exception:            # never let CLV bookkeeping block settling
        return {}


#: How long before its game a snapshot can have been taken. Each snapshot is
#: filed under its game's Eastern day (`linemoves._slate_day`), and a prop is
#: quoted at most days ahead (the NFL's for the whole week, from Tuesday,
#: before the boards bought tonight's games only). Twice that, so a player's
#: last read before a missed week sits inside the read too (`linemoves._Copies`
#: judges a shared quote set on each name's own earlier reads).
SNAPSHOT_LEAD_DAYS = 14
#: An open bet whose last close day is this recent sets where the settle
#: pass's read of the snapshot file starts (`_snapshot_floor`); an older one
#: that turns out to be gradable is served by a read of the whole file. A
#: college receiving bet waits up to PLAY_FILE_DAYS (5) for the play file
#: before it grades, so a week: those never cost a whole read.
SNAPSHOT_RECENT_DAYS = 7
#: The most of the snapshot file (by bytes) the settle pass reads in one go
#: for its three close readers, each holding its rows at once; past it each
#: reads on its own (`_PassSnapshots._read`). Three readers' slimmed rows on a
#: third of the file weigh about what one reader's held on the whole of it.
ONE_READ_MAX_SHARE = 1 / 3
_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _snapshot_share(since: float, start: int | None = None) -> float:
    """The share of the snapshot file's bytes a read from ``since`` covers
    (`linemoves.stream_wanted` starts where this measures), or from the
    byte offset ``start`` when one is given; 0.0 with no file."""
    from . import linemoves
    path = Path(linemoves.HISTORY_PATH)
    try:
        size = path.stat().st_size
        if not size:
            return 0.0
        if start is None:
            start = linemoves.since_offset(since, path)
        return max(0.0, (size - int(start or 0)) / size)
    except OSError:
        return 0.0


def _snapshot_bet_days(hist_conn, bets) -> dict:
    """``{(sport, date): [ISO day]}``: each open prop's days, its
    `close_dates` (a football week's every game day) and its own date when
    that is a day."""
    seen: dict = {}
    for b in bets:
        if not b["player"] or not b["date"] or b["market"] in GAME_MARKETS:
            continue
        wk = (b["sport"], b["date"])
        if wk not in seen:
            try:
                days = [str(d) for d in close_dates(hist_conn, b) if d and _ISO_DAY.match(str(d))]
            except Exception:                                  # noqa: BLE001
                days = []
            if _ISO_DAY.match(str(b["date"])):
                days.append(str(b["date"]))
            seen[wk] = days
    return seen


def _snapshot_floor(hist_conn, bets, today=None, bet_days=None) -> tuple:
    """``(first day, epoch)``: the earliest day a recent open bet can close
    on, and the Eastern midnight SNAPSHOT_LEAD_DAYS before it, where the
    settle pass's read of the snapshot file starts; ``(None, None)`` when no
    open prop is recent (the pass then reads the whole file, as it did).
    A bet's days are its `close_dates` and its own date when that is a day
    (`_snapshot_bet_days`, or ``bet_days`` when already worked out)."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    from .linemoves import SLATE_TZ
    tz = ZoneInfo(SLATE_TZ)
    today = today or _dt.datetime.now(tz).date()
    cut = (today - _dt.timedelta(days=SNAPSHOT_RECENT_DAYS)).isoformat()
    seen = bet_days if bet_days is not None else _snapshot_bet_days(hist_conn, bets)
    firsts = [min(days) for days in seen.values() if days and max(days) >= cut]
    if not firsts:
        return None, None
    covered = min(firsts)
    start = _dt.date.fromisoformat(covered) - _dt.timedelta(days=SNAPSHOT_LEAD_DAYS)
    return covered, _dt.datetime(start.year, start.month, start.day, tzinfo=tz).timestamp()


class _PassSnapshots:
    """The settle pass's three reads of our own snapshot file, as one read
    of its recent part.

    THE GRADE SPENT 393 OF ITS 402 SECONDS HERE (19:15, Saturday 7 November,
    152 bets graded): the line closes (`snapshot_lines`, 152 s), the price
    closes (`snapshot_prices`, 145 s) and the same book's close (`same_book`,
    96 s), each its own read of the whole season's file for the open bets'
    players. Now one read feeds all three (`linemoves.LineCloses`,
    `linemoves.OddsCloses`, `closebook.SameBookCloses.begin`), each building
    exactly what its own read built from the same rows, and the read starts
    at the earliest day a recent open bet can close on, less
    SNAPSHOT_LEAD_DAYS (`_snapshot_floor`). Every snapshot of a day's games
    is filed under that day and taken within the lead of it, so a bet whose
    every day is at or after that first day gets the closes the whole file
    gives. A bet that can close on an earlier day, one graded late, is
    served by a read of the whole file, once a pass. A read that fails is
    done the old way, each reader on its own.

    THE LEAD WAS STILL MOST OF THE READ (20:26, 7 November: 83 of the
    grade's 90 seconds, from 15 October for bets from the 29th). The file's
    day index (`linemoves.day_offsets`) says where each day's first row
    begins, so the recent read starts at the first row of the days the open
    props close on (``days``), less `linemoves.DAY_INDEX_LEAD_S` for each
    player's earlier quotes of his own (`linemoves.day_start`), and never
    before the lead did: every row of every day it serves is read. A copied
    quote set (`linemoves._Copies`) that a name's earlier read would place,
    with no such read in what was read, has its names' copies judged again
    from the lead, on their rows alone (`_replay`); every other name's are
    already what a read from the lead makes. Every pass while the index is
    still being built reads from the lead, as before."""

    def __init__(self, want, bets, hist_conn, close_days, parts, today=None):
        self.want, self.bets, self.hist = want, bets, hist_conn
        self.close_days, self.parts = close_days, parts
        bet_days = _snapshot_bet_days(hist_conn, bets)
        self.first_day, self.since = _snapshot_floor(hist_conn, bets, today, bet_days=bet_days)
        #: Every day an open prop can close on from the first day on: the
        #: days the recent read is for.
        self.days = ({d for days in bet_days.values() for d in days if d >= self.first_day}
                     if self.first_day else set())
        #: Where the recent read starts in the file (`linemoves.day_start`):
        #: the first row of any of those days, less the lead for each
        #: player's earlier quotes. None until the day index reaches the
        #: end of the file: the read then starts at ``since``, as it did.
        self.start = None
        if self.first_day:
            parts["snapshot_from"] = self.first_day
            self.start = self._day_start()
        self._reads: dict = {}
        #: The same-book reader's purchased closes, one read a pass.
        self._harvest: dict = {}
        #: Whether a close has asked for the line index yet this pass: the
        #: same-book close counts its stamped keys only from then on, as it
        #: did when that index was read lazily (`_same_book_close`).
        self.lines_asked = False

    def _day_start(self):
        """The recent read's first byte from the file's day index, brought up
        to date first (a few new lines a pass; its first build a budget's
        worth a pass), when it is past where the lead starts. A day whose
        rows began before the lead (none should: it is the lead's own rule)
        leaves the read at the lead, as it was, so the read is never longer
        than before. Its seconds go on ``snapshot_index``, the share of the
        file the index covers on ``snapshot_indexed``."""
        from . import linemoves
        t0 = _time.monotonic()
        try:
            held = linemoves.day_offsets(budget=linemoves.DAY_INDEX_BUDGET)
            if held and held.get("size"):
                self.parts["snapshot_indexed"] = round(min(1.0, held["end"] / held["size"]), 2)
            start = linemoves.day_start(sorted(self.days), index=held) if held else None
            if start is None or self.since is None:
                return None
            lead = linemoves.since_offset(self.since)
            return start if lead is not None and start > lead else None
        except Exception as exc:                                # noqa: BLE001
            print(f"  ⚠️  the snapshot file's day index failed ({type(exc).__name__}: {exc}); "
                  "the read starts at the lead")
            return None
        finally:
            _add_part(self.parts, "snapshot_index", t0)

    def covers(self, b, dates) -> bool:
        """Whether the recent read serves this bet: its close days and its
        own date (when it is a day) all days the read is for (at or after
        its first day, an open prop's)."""
        if self.first_day is None or not dates:
            return False
        if any(str(d) not in self.days for d in dates):
            return False
        own = str(b["date"] or "")
        return not (_ISO_DAY.match(own) and own not in self.days)

    def for_bet(self, b, dates) -> dict:
        """``{"lines", "odds", "samebook"}`` from a read that covers this bet."""
        key = "recent" if self.covers(b, dates) else "whole"
        got = self._reads.get(key)
        if got is None:
            got = self._reads[key] = self._read(self.since if key == "recent" else None)
        return got

    def _read(self, since) -> dict:
        """The three readers' answers from ``since`` on (None: the whole
        file, each reader on its own, exactly as before). The recent part is
        one read when it is at most ONE_READ_MAX_SHARE of the file, so the
        three readers' rows held at once never outweigh one reader's on the
        whole file (the box has 1 GB); a larger part, each reader on its
        own, from ``since``. A read that fails is done the old way."""
        t0 = _time.monotonic()
        got = None
        if since is not None:
            start = self.start if since == self.since else None
            try:
                if start is not None:
                    share = _snapshot_share(since, start)
                    self.parts["snapshot_share"] = round(share, 2)
                    got = (self._one_read(since, start) if share <= ONE_READ_MAX_SHARE
                           else self._each_read(since, start))
                    if got is None:
                        # A copy only an earlier read can place, on the
                        # readers' own path: every reader again, from the lead.
                        self.parts["snapshot_unsure"] = self.parts.get("snapshot_unsure", 0) + 1
                        self.parts["snapshot_lead"] = self.parts.get("snapshot_lead", 0) + 1
                if got is None:
                    share = _snapshot_share(since)
                    self.parts["snapshot_share"] = round(share, 2)
                    got = self._one_read(since) if share <= ONE_READ_MAX_SHARE else self._each_read(since)
            except Exception as exc:                            # noqa: BLE001
                got = None
                print(f"  ⚠️  one read of the snapshot file failed ({type(exc).__name__}: "
                      f"{exc}); each close reader reads it on its own")
        if got is None:
            got = {"lines": _snapshot_closes(self.want),
                   "odds": _snapshot_close_odds(want=self.want),
                   "samebook": {"_close_days": self.close_days}}
        _add_part(self.parts, "snapshot_read", t0)
        self.parts["snapshot_reads"] = self.parts.get("snapshot_reads", 0) + 1
        if since is None:
            self.parts["snapshot_whole"] = self.parts.get("snapshot_whole", 0) + 1
        return got

    def _each_read(self, since, start=None):
        """Each reader on its own, from ``since`` (or the byte offset
        ``start``: None when a copied set there is one only an earlier read
        can place, as `_one_read`)."""
        from .closebook import SameBookCloses
        lines = _snapshot_closes(self.want, since=since, start=start)
        odds = _snapshot_close_odds(want=self.want, since=since, start=start)
        if start is not None and (getattr(lines, "unsure", False) or getattr(odds, "unsure", False)):
            return None
        sb = SameBookCloses(self.hist, days=self.close_days, since=since, start=start)
        sb._cache = self._harvest
        sb.prepare([dict(r) for r in self.bets if r["market"] not in GAME_MARKETS])
        return {"lines": lines, "odds": odds,
                "samebook": {"_samebook": sb, "_close_days": self.close_days}}

    def _one_read(self, since, start=None):
        """The three readers fed by one read from ``since`` (or the byte
        offset ``start``). From ``start``, the copies of every name group the
        read could not judge alone (`linemoves._Copies.partway_groups`: a
        copied quote set that found a name with no read of his own in what
        was read, among them) are judged again from ``since`` (`_replay`);
        None when that cannot be done, for the caller to read everything
        from ``since``."""
        from .closebook import SameBookCloses
        from .linemoves import LineCloses, OddsCloses
        lines, odds = LineCloses(), OddsCloses()
        sb = SameBookCloses(self.hist, days=self.close_days)
        sb._cache = self._harvest
        sb.begin([dict(r) for r in self.bets if r["market"] not in GAME_MARKETS])
        for r in _wanted_rows(_snapshot_stream(self.want, siblings=True, since=since, start=start),
                              self.want, siblings=True):
            lines.add(r)
            odds.add(r)
            sb.add(r)
        sb.finish()
        if start is not None:
            lines.copies.found()                 # every pull judged, the last ones too
            odds.copies.found()
            groups = lines.copies.partway_groups() | odds.copies.partway_groups()
            if lines.copies.unsure_groups or odds.copies.unsure_groups:
                self.parts["snapshot_unsure"] = self.parts.get("snapshot_unsure", 0) + 1
            if groups and not self._replay(since, groups, lines, odds):
                return None
        return {"lines": lines.index(), "odds": odds.index(),
                "samebook": {"_samebook": sb, "_close_days": self.close_days}}

    def _replay(self, since, groups, lines, odds) -> bool:
        """Judge again, from ``since``, the copies of these ``(market, first
        initial and surname)`` groups, on their own rows, and hand the two
        close readers those judgements in place of theirs for these groups.
        False (nothing changed) when a group holds no wanted name to read
        it by, which `_wanted_rows` never lets through.

        ONE NAME'S ROWS AGAIN, NOT EVERY WANTED ROW (9 November, 22:55: the
        grade 48 seconds, 42 of them the snapshot read, read twice: once from
        the day index, until a copy there named a man with no read of his own
        in it, then all of it again from the lead, a third of the file).
        `_Copies` keeps its state by name and market and judges a copy on the
        names sharing its first initial and surname alone, so a group's
        judgements depend on its own rows, in the file's order, and nothing
        else. Each of these groups is judged again here on exactly the rows
        a read from the lead hands it, so its judgements are that read's;
        every other group's already are (`_Copies.partway_groups`). Only
        these names' rows are parsed: a pass over the text, a second or two,
        where reading every wanted row again was half a minute. (Two ways a
        group's own rows could still judge apart from the whole read, which
        this does not guard: a pull whose rows another writer interleaved
        past `_Copies.KEEP` other pulls, which the whole read takes as two
        pulls and this as the one written; and more than `_Copies.WAITING`
        copies waiting at once, which the whole read settles early.)"""
        from .linemoves import LineCloses, OddsCloses, _loose
        t0 = _time.monotonic()
        want = {(n, m) for n, m in self.want if (m, _loose(n)) in groups}
        if {(m, _loose(n)) for n, m in want} != groups:
            return False
        again_lines, again_odds = LineCloses(), OddsCloses()
        for r in _wanted_rows(_snapshot_stream(want, siblings=True, since=since), want, siblings=True):
            again_lines.add(r)
            again_odds.add(r)
        lines.copies = _GroupCopies(lines.copies, again_lines.copies, groups)
        odds.copies = _GroupCopies(odds.copies, again_odds.copies, groups)
        _add_part(self.parts, "snapshot_replay", t0)
        self.parts["snapshot_replay_groups"] = self.parts.get("snapshot_replay_groups", 0) + len(groups)
        return True


class _GroupCopies:
    """A close reader's `linemoves._Copies` with some groups judged by
    another read: `found` is ``own``'s for every ``(market, first initial
    and surname)`` group but ``groups``, and ``again``'s for those
    (`_PassSnapshots._replay`)."""

    unsure = False

    def __init__(self, own, again, groups):
        self._own, self._again, self._groups = own, again, set(groups)
        self.unsure_groups: set = set()

    def found(self) -> dict:
        from .linemoves import _loose
        groups = self._groups
        out = {k: v for k, v in self._own.found().items() if (k[1], _loose(k[0])) not in groups}
        out.update((k, v) for k, v in self._again.found().items() if (k[1], _loose(k[0])) in groups)
        return out


# NFL slates journal under the week label the site shows ('2025-W05');
# results land in the history DB as period '005' within a season.
_NFL_WEEK_DATE = re.compile(r"^(\d{4})-W(\d{1,2})$")


def week_label_day(label) -> str:
    """The Thursday an NFL week label's week opens ("2026-W01" → "2026-09-10"),
    "" for anything else. For ORDERING a row that `backfill_game_days` could not
    place, never for filing one: the season opens the Thursday after Labor Day.

    A text sort put "2026-W01" after every November day, so the Record page's
    curve ran "2026-08-06 → 2026-W01" with Week 1's units drawn last (11 rows
    still on the label, 18 November 2026)."""
    m = _NFL_WEEK_DATE.match(str(label or ""))
    if not m:
        return ""
    import datetime as _dt
    sept1 = _dt.date(int(m.group(1)), 9, 1)
    labor = sept1 + _dt.timedelta(days=(7 - sept1.weekday()) % 7)
    return (labor + _dt.timedelta(days=3 + 7 * (int(m.group(2)) - 1))).isoformat()


def _hist_where(b) -> tuple[str, list]:
    """SQL fragment + args locating this bet's results in the history DB.

    MLB journals ISO dates that ARE the log period, so sport+period is
    enough. An NFL bet's '2025-W05' maps to period '005' — and a bare
    week number repeats every season, so the season must join too or a
    2026 bet could settle against a 2025 stat line."""
    m = _NFL_WEEK_DATE.match(b["date"] or "")
    if b["sport"] == "nfl" and m:
        return ("sport=? AND season=? AND period=?",
                [b["sport"], int(m.group(1)), f"{int(m.group(2)):03d}"])
    return "sport=? AND period=?", [b["sport"], b["date"]]


def close_dates(hist_conn, b, team: str | None = None) -> list:
    """The calendar date(s) a closing price for this bet could be filed under.

    ONE PREDICATE, TWO READERS — `settle_from_history` and
    `repair_closing_odds` — for the same reason `_hist_where` is one
    function: they must agree, or a bet gets a close on one pass and loses
    it on the next.

    THE BUG THIS EXISTS FOR, measured 2026-09-06 with three days to the
    first Week 1 kickoff. Both closing-line indexes are keyed by CALENDAR
    date: `closing_odds_by_date` files a harvested price under
    `taken_at[:10]`, and `closing_lines_by_date` files a free snapshot
    under the day its timestamp falls in. Both lookups then indexed with
    `bet["date"]` — which for the daily sports IS a calendar date, and for
    the NFL is a week label like "2026-W01". Those can never match, so no
    NFL bet could ever be given a closing line, and the failure reads as
    the ordinary "no close harvested yet" rather than as a defect.

    It mattered more than it looks: CLV is the one edge this book has
    actually measured (+2.05% ± 0.27%, t = +7.5, over 931 bets), and the
    football half of that would have been silently absent all season.

    `games.date` is the bridge, and passing a TEAM narrows it to one
    fixture. Without a team the whole week is returned, latest first: a
    close is the last price before kickoff, so when several days in a week
    carry a snapshot for a player, the later one is the better answer.
    """
    date = str(b["date"] or "")
    m = _NFL_WEEK_DATE.match(date)
    if not m:
        # Daily sports: the slate label already IS the calendar date, and
        # this must stay a pure pass-through — every non-football bet in
        # the journal grades through here.
        return [date]
    q = ("SELECT DISTINCT date FROM games WHERE sport=? AND season=? "
         "AND period=? AND date IS NOT NULL")
    args = [b["sport"], int(m.group(1)), f"{int(m.group(2)):03d}"]
    if team:
        q += " AND (home=? OR away=?)"
        args += [team, team]
    try:
        return [r[0] for r in hist_conn.execute(q + " ORDER BY date DESC",
                                                args)]
    except Exception:                                      # noqa: BLE001
        # An unreadable or pre-migration history DB means no bridge, which
        # is the state this code was already in. Never block settling.
        return []


def _week_team(hist_conn, b, cache: dict | None = None) -> str | None:
    """The team on the player's own stat line for an NFL week bet: what the
    settle path narrows `close_dates` with (its ``row["team"]``), so a
    repair reads the one day he played, as settling did (2026-11-06).

    A repair read the whole week, latest day first, and a copy filed under
    his name on another day of it outranked the close settling had banked
    (Amon-Ra St. Brown's 78.5 became A.J. Brown's 62.0). None for a daily
    sport's bet, whose date is already the day, and when no stat line is
    found: the whole week, as before. ``cache`` holds one week's names at
    a time, so a repair asks the history once a week, not once a bet."""
    if not _NFL_WEEK_DATE.match(str(b["date"] or "")):
        return None
    from .sources.oddsapi import normalize_name
    where, wargs = _hist_where(b)
    k = (where, tuple(wargs))
    book = None if cache is None else cache.get(k)
    if book is None:
        exact: dict = {}
        loose: dict = {}
        try:
            for r in hist_conn.execute(f"SELECT player, team FROM player_game_logs WHERE {where}", wargs):
                if r[1]:
                    exact.setdefault(r[0], r[1])
                    loose.setdefault(normalize_name(r[0] or ""), r[1])
        except Exception:                                      # noqa: BLE001
            exact, loose = {}, {}
        book = (exact, loose)
        if cache is not None:
            cache[k] = book
    exact, loose = book
    return exact.get(b["player"]) or loose.get(normalize_name(b["player"] or ""))


def _close_was_copy(snap, b, who: str, dates, had) -> bool:
    """Did ``had`` come from another player's quotes (`linemoves._Copies`)?
    True when one of the bet's keys over ``dates`` held a copy and every
    row's close there, the copy counted, is ``had``."""
    copied = getattr(snap, "copied", None) or {}
    if not copied or had is None:
        return False
    for d in dates:
        k = _leg_key(snap, (who, b["market"], d), b)
        v = copied.get(k)
        if v is not None and abs(float(v) - float(had)) < 1e-9:
            return True
    return False


#: A week-labelled NFL row the history could not place, tried again no sooner than this (step AHL, `retry_after`).
GAME_DAY_RETRY_S = 12 * 3600
#: And at most this many such rows tried in one settle pass, the never-tried and the longest-waiting first. Five, not
#: the first day's twenty: the live box's first pass tried twenty of its 64 such rows at 6.9 s each (137.9 s of the
#: pass), so twenty a pass made a two-minute peak twice a day where five make half a minute (step AHN).
GAME_DAY_TRIES_PER_PASS = 5
GAME_DAY_TRIES_SQL = ("CREATE TABLE IF NOT EXISTS game_day_tries "
                      "(bet_id INTEGER PRIMARY KEY, tried_at REAL, why TEXT)")


@_audited("backfill_game_days")
def backfill_game_days(conn, hist_conn=None, dry_run: bool = False, retry_after: float | None = None,
                       per_pass: int = GAME_DAY_TRIES_PER_PASS) -> dict:
    """Give rows journalled before `game_day` existed the day they were played.

    Only ever FILLS a NULL. It never overwrites a stamped row and never
    touches `date`, which is the settle key — a backfill that moved the
    key would unsettle the journal to tidy a chart.

    Four ways to place a row, tried hardest-evidence first, and it stops
    rather than guessing:

      1. `date` is already an ISO day. Every daily sport lands here and
         the answer is exact — a copy, not an inference.
      2. An NFL prop: the player's own log row names the game he played
         in that week, and `games.date` is that game's kickoff day.
      3. An NFL game bet: `player` IS the team (moneyline, spread and
         team_total all store it there), so the week narrows to that
         team's one fixture. A game TOTAL stores the matchup key instead,
         which is `games.game_id` with the spaces taken out.
      4. The week has exactly one date anyway — a Thursday-only week, or
         a season whose ingest holds one game.

    Anything else stays NULL and is counted as unresolved, which is the
    honest answer: `day_expr` then falls back to the week label, and a
    row sitting in a bucket labelled "2026-W01" is at least visibly a
    week rather than invisibly the wrong Sunday.
    """
    from .db import connect as _hist
    close = hist_conn if hist_conn is not None else _hist()
    out = {"filled": 0, "unresolved": 0, "by_route": {}, "by_reason": {}, "retried": 0, "waiting": 0}
    rows = conn.execute(
        "SELECT id, sport, date, player, market, category FROM bets "
        "WHERE game_day IS NULL OR game_day = ''").fetchall()
    # A WEEK THAT WOULD NOT PLACE A ROW IS NOT ASKED AGAIN EVERY PASS (step AHL, 25 November 2026; Ethan: "Ok keep
    # going and work more on these issues as they are not fixed"). On the live box this function took 573.3 s of every
    # settle pass's 575.3 s of preparation, a pass every quarter hour on the box's one core: the week-labelled NFL
    # rows no route places were asked again each time, each with a read of every row of the player's NFL career,
    # twice. With `retry_after` (the settle pass's), such a row is tried again only that many seconds after its last
    # try, at most `per_pass` of them a pass, the never-tried and the longest-waiting first; a row whose date is a day
    # is placed at once as before. Without it (the --backfill-days command), every row is tried, as before.
    tried: dict = {}
    if retry_after is not None:
        try:
            conn.execute(GAME_DAY_TRIES_SQL)
            tried = {int(r[0]): float(r[1] or 0) for r in conn.execute("SELECT bet_id, tried_at FROM game_day_tries")}
        except sqlite3.DatabaseError:
            retry_after, tried = None, {}
    now = _time.time()
    due = None
    if retry_after is not None:
        weekly = [b for b in rows if b["sport"] == "nfl" and _NFL_WEEK_DATE.match(str(b["date"] or ""))
                  and str(b["category"] or "") != "predmarket"]
        ready = sorted((b for b in weekly if now - tried.get(int(b["id"]), 0.0) >= retry_after),
                       key=lambda b: (tried.get(int(b["id"]), 0.0), int(b["id"])))
        due = {int(b["id"]) for b in ready[:max(0, int(per_pass))]}
        out["waiting"] = len(weekly) - len(due)
    for b in rows:
        day, route, why = "", "", "not an NFL week label and not a day"
        text = str(b["date"] or "")
        # 0. A PREDICTION-MARKET CONTRACT, WHOSE TICKER KNOWS BETTER THAN
        #    ITS DATE COLUMN. This has to run BEFORE route 1, and that
        #    ordering is the whole point: a Kalshi row's `date` IS an ISO
        #    day, so route 1 matched it, copied it, and called the job
        #    done — filing a September contract under the August day the
        #    desk recommended it. Route 1's "a copy, not an inference" is
        #    true and is the wrong copy for this one bucket.
        if str(b["category"] or "") == "predmarket":
            ev = predmarket_event_date(b["player"])
            if ev:
                day, route, why = ev, "ticker event date", ""
        if not day and _ISO_DAY_RE.match(text):
            day, route, why = text, "already a day", ""
        else:
            m = _NFL_WEEK_DATE.match(text)
            if m and b["sport"] == "nfl":
                if due is not None and int(b["id"]) not in due:
                    continue                                   # tried lately: counted as waiting above
                season, period = int(m.group(1)), f"{int(m.group(2)):03d}"
                day, route, why = _week_day_for(close, b, season, period)
                out["retried"] += 1
                if not day and due is not None and not dry_run:
                    conn.execute("INSERT OR REPLACE INTO game_day_tries (bet_id, tried_at, why) VALUES (?,?,?)",
                                 (int(b["id"]), now, why))
        if not day:
            out["unresolved"] += 1
            out["by_reason"][why] = out["by_reason"].get(why, 0) + 1
            continue
        out["by_route"][route] = out["by_route"].get(route, 0) + 1
        out["filled"] += 1
        # `filled` counts what a real run WOULD write, so a dry run and
        # the run that follows it report the same number — a preview
        # whose figures move when you commit is not a preview.
        if not dry_run:
            conn.execute("UPDATE bets SET game_day=? WHERE id=?",
                         (day, b["id"]))
    if not dry_run:
        conn.commit()
    return out


def _week_day_for(hist_conn, b, season: int, period: str) -> tuple:
    """(day, how, why) for one NFL bet inside a week.

    On failure `day` and `how` are empty and `why` names the ACTUAL
    reason, because the first version of this printed one guess for all
    of them: "most of these are weeks the history database has not
    ingested yet". On the 2026-09-09 run that was false for nearly every
    remaining row — the week was ingested, which is how 24 game bets and
    104 props were placed from it. What was missing was the player.
    Advice that names the wrong cause sends the reader to run an ingest
    that changes nothing, and then to distrust the tool when it does.
    """
    player = str(b["player"] or "").strip()
    clubs = False
    try:
        # 2. The player's own log row — the strongest evidence there is,
        #    because it says which game he was ON THE FIELD for.
        if player:
            r = hist_conn.execute(
                "SELECT DISTINCT g.date FROM player_game_logs l "
                "JOIN games g ON g.sport=l.sport AND g.season=l.season "
                " AND g.period=l.period AND g.game_id=l.game_id "
                "WHERE l.sport='nfl' AND l.season=? AND l.period=? "
                " AND l.player=? AND g.date IS NOT NULL",
                (season, period, player)).fetchall()
            if len(r) == 1:
                return r[0][0], "player log", ""
        # 2b. THE PLAYER'S TEAM, when every team he could be on played
        #     the same day. A Week 1 prop has no log row yet — the game
        #     has not been played — so route 2 finds nothing, which is
        #     exactly the state 206 rows were in on 2026-09-09.
        #
        #     His team from other weeks is not evidence about THIS week:
        #     players change clubs, and a wrong team is a wrong Sunday,
        #     which is the invisible error this whole function refuses to
        #     make. But it does not have to be. Take every team he has
        #     ever logged for, look up when each of them plays this week,
        #     and if those dates agree the answer holds no matter which
        #     team is the right one. That is not an inference about the
        #     player at all; it is a fact about the schedule.
        #
        #     Most of an NFL week is Sunday, so this places the bulk of a
        #     slate and stands down on the Thursday and Monday games —
        #     which are the ones where being wrong would matter most.
        if player:
            r = hist_conn.execute(
                "SELECT DISTINCT g.date FROM games g WHERE g.sport='nfl' "
                "AND g.season=? AND g.period=? AND g.date IS NOT NULL "
                "AND (g.home IN (SELECT DISTINCT +team FROM player_game_logs "
                "                WHERE sport='nfl' AND player=?) "
                " OR  g.away IN (SELECT DISTINCT +team FROM player_game_logs "
                "                WHERE sport='nfl' AND player=?))",
                (season, period, player, player)).fetchall()
            if len(r) == 1:
                return r[0][0], "player's clubs all play that day", ""
            clubs = bool(r)
        # 3. A game bet: the team, or the matchup key with spaces removed.
        if player:
            r = hist_conn.execute(
                "SELECT DISTINCT date FROM games WHERE sport='nfl' "
                "AND season=? AND period=? AND date IS NOT NULL "
                "AND (home=? OR away=? OR REPLACE(game_id,' ','')=?)",
                (season, period, player, player, player)).fetchall()
            if len(r) == 1:
                return r[0][0], "team or matchup", ""
        # 4. A week with one date needs no evidence about the row at all.
        r = hist_conn.execute(
            "SELECT DISTINCT date FROM games WHERE sport='nfl' "
            "AND season=? AND period=? AND date IS NOT NULL",
            (season, period)).fetchall()
        if len(r) == 1:
            return r[0][0], "only one day that week", ""
        if not r:
            return "", "", ("the week is not in the history database — "
                            "`python3 ingest.py nfl --refresh` adds it")
        if clubs:
            return "", "", ("this player's possible clubs play on different "
                            "days that week, so the schedule does not "
                            "settle it")
        if player:
            return "", "", ("no team on file for this player — a rookie, or "
                            "a name the logs spell differently. The player's own game "
                            "log places the player the moment the week is played")
    except Exception:                                      # noqa: BLE001
        # A pre-migration or unreadable history DB means no bridge, which
        # is the state every one of these rows is already in. Never let a
        # backfill be the thing that breaks the journal.
        return "", "", "the history database could not be read"
    return "", "", "no route placed it"


def _bet_kickoff(b):
    """The bet's scheduled start, as an aware UTC datetime, or None.

    `ts` is the naive-UTC journal time and `lead_min` the minutes from it
    to the scheduled start, stamped by `_lead_min` in the same write — so
    their sum is the kickoff the bet was made against. Either missing (a
    legacy row, a board with no clock) and there is nothing to cut at."""
    try:
        ts, lead = b["ts"], b["lead_min"]
    except (IndexError, KeyError):
        return None
    if not ts or lead is None:
        return None
    try:
        t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        lead = float(lead)
    except (TypeError, ValueError):
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return t + datetime.timedelta(minutes=lead)


def _pregame_close(close, b):
    """``close`` when it was taken before the bet's own kickoff, else None.

    THE HARVEST HAD NO PRE-GAME CUT (audit 2026-09-30, P0-2). It snapshots
    one hour a day — 23:00 UTC by default — so an afternoon game's row is
    a price from the seventh inning, and it was banked as that bet's close
    with nothing checking it. Rows written since carry the game's start and
    are cut where they are read (`db._in_play`); this is the cut for every
    row that doesn't, made against the bet's own clock. No kickoff on the
    bet, or no stamp on the row: the close stands, as it did before."""
    if not close:
        return None
    ko = _bet_kickoff(b)
    if ko is None:
        return close
    stamp = close.get("taken_at") if hasattr(close, "get") else None
    if not stamp:
        return close
    try:
        taken = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return close
    if taken.tzinfo is None:
        taken = taken.replace(tzinfo=datetime.timezone.utc)
    return None if taken >= ko else close


def _close_proven(close, b) -> bool:
    """Whether a harvested close is KNOWN to be pre-game: its row carries
    the game's start (so `db` cut it), or the bet's kickoff checked it."""
    return bool(close and (close.get("commence_time")
                           or _bet_kickoff(b) is not None))


def _leg_key(index, key: tuple, b) -> tuple:
    """The key to read a snapshot close under, for this bet's game.

    `linemoves` files a doubleheader's games apart (``key + (leg,)``) as
    well as the first game under the plain key. A bet that knows its leg
    reads its own game on such a day; any other day, or a bet with no
    leg, reads the plain key exactly as before."""
    try:
        leg = b["leg"]
    except (IndexError, KeyError):
        leg = None
    if leg and (key + (1,)) in index:
        return key + (int(leg),)
    return key


def _close_days(hist_conn, bets) -> dict:
    """``{(sport, market): {ISO day}}``: every day these bets' closes can be
    filed under, the union of each one's `close_dates` (a whole NFL week,
    which holds the one day a team narrows it to). The settle pass reads
    the purchased closes for these days only (`db._day_windows`), which
    answers each of its lookups exactly as the whole tape does. A market
    with no day found is left out, so its read stays whole."""
    weeks: dict = {}
    out: dict = {}
    for b in bets:
        if not b["player"] or not b["date"] or b["market"] in GAME_MARKETS:
            continue
        wk = (b["sport"], b["date"])
        if wk not in weeks:
            try:
                weeks[wk] = [d for d in close_dates(hist_conn, b) if d]
            except Exception:                                  # noqa: BLE001
                weeks[wk] = []
        if weeks[wk]:
            out.setdefault((b["sport"], b["market"]), set()).update(weeks[wk])
    return out


def close_at(index: dict, player: str, dates: list):
    """First close found for `player` across `dates`, or None.

    The list is ordered by `close_dates`; taking the first hit rather than
    the last keeps that ordering meaningful.
    """
    for d in dates:
        hit = index.get((player, d))
        if hit is not None:
            return hit
    return None


#: A bet older than this whose game is long finished is not "waiting" —
#: something is stopping it, and the difference matters because one of them
#: needs patience and the other needs a fix.
STUCK_AFTER_DAYS = 2

#: Fewer distinct players than this on a date with games means the day was
#: only partly ingested — a full MLB slate stores several hundred. Below the
#: bar, a missing player says nothing about that player.
THIN_DAY_PLAYERS = 120


def _logged_within(hist_conn, b, want: str, days: int = 1) -> str | None:
    """The nearby date this player IS logged on, if any.

    Only meaningful for ISO dates; a week label has no neighbours.
    """
    import datetime as _dt

    from .sources.oddsapi import normalize_name
    # NFL week labels are not ISO week dates, and Python ≥3.11 parses
    # "2026-W01" as 2025-12-29 instead of raising — the ValueError guard
    # below stopped guarding. A week has no neighbouring days.
    if _NFL_WEEK_DATE.match(str(b["date"] or "")):
        return None
    try:
        d0 = _dt.date.fromisoformat(b["date"] or "")
    except ValueError:
        return None
    # Previous day FIRST: that is the one the settle will actually use, and
    # a report naming a day the grader ignores is worse than silent.
    for off in (-1, 1):
        if abs(off) > days:
            continue
        d = (d0 + _dt.timedelta(days=off)).isoformat()
        rows = hist_conn.execute(
            "SELECT DISTINCT player FROM player_game_logs "
            "WHERE sport=? AND period=?", (b["sport"], d))
        if any(normalize_name(r[0]) == want for r in rows):
            return d
    return None


def never_resolving_game(hist_conn, b, log_row, today=None) -> bool:
    """True when the team's scoreless game on the bet's date can NEVER get
    a score — so no amount of re-ingesting will release the settle guard.

    `parse_results` returns completed, SCORED games and nothing else
    (mlbstats.py: it skips anything whose `abstractGameState` is not Final,
    anything whose `codedGameState` is C/D/T — cancelled, postponed,
    suspended — and anything missing a score). It therefore cannot write a
    scoreless row at all. A scoreless row on a PAST date was written by the
    schedule/odds side for a fixture that was then never played.

    `db.coverage_gaps` already draws exactly this conclusion and flags such
    days `repairable=False`; the stuck report simply never asked it. That
    is how seventeen bets came to carry the instruction "Ingest the finals:
    python3 ingest.py mlb --dates 2026-07-27 --refresh" for twelve days —
    a command that provably does nothing, printed four lines above the same
    tool's own "nothing a re-ingest would fill".

    Measured on Ethan's DB, 2026-08-08: 2026-07-27 held 12 MLB game rows,
    11 with finals; the twelfth was CLE @ CIN, and every one of those
    seventeen bets is on a CIN or CLE player.

    THREE conditions, and the third is the one that keeps this honest.

    STRICTLY the past. A game in progress right now is scoreless for an
    entirely ordinary reason, and calling that unresolvable would void live
    bets. ``today`` is a parameter rather than a call to the wall clock so
    the answer does not change depending on when it is asked — the first
    cut read `date.today()` and disagreed with the `today` its own caller
    had been handed.

    THE DAY MUST SHOW IT WAS INGESTED — at least one OTHER game that date
    carrying a final. Without this the rule is too strong, and wrongly so:
    a scoreless row on a past date also describes a day nobody has fetched
    yet, where "ingest the finals" is exactly the right advice and voiding
    would throw away a bet that is about to grade. Ethan's 2026-07-27 had
    11 of 12 games scored, which is what makes the twelfth a fixture rather
    than a gap.
    """
    import datetime as _dt
    day = str(b["date"] or "")
    try:
        d = _dt.date.fromisoformat(day)
    except ValueError:
        return False                     # a week label has no day to judge
    ref = today or _dt.date.today().isoformat()
    try:
        if d >= _dt.date.fromisoformat(str(ref)):
            return False
    except ValueError:
        return False
    team = log_row["team"] if "team" in log_row.keys() else None
    if not team:
        return False
    r = hist_conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(home_score IS NOT NULL), 0) "
        "FROM games WHERE sport=? AND period=? AND (home=? OR away=?)",
        (b["sport"], day, team, team)).fetchone()
    tot, fin = int(r[0] or 0), int(r[1] or 0)
    if not tot or fin >= tot:
        return False
    day_fin = hist_conn.execute(
        "SELECT COALESCE(SUM(home_score IS NOT NULL), 0) FROM games "
        "WHERE sport=? AND period=?", (b["sport"], day)).fetchone()[0]
    return int(day_fin or 0) > 0


def _date_shift_repair_note(hist_conn, b, found_on: str,
                            today=None) -> str:
    """Why the neighbour-day repair has not graded this bet, in one line.

    "Logged under the next day" used to end with "tell me and I will fix
    the join" — but the join HAS a repair, and seventeen bets sat behind it
    anyway. The report and the repair share every guard below, so when a
    bet is stuck the report names the exact guard refusing instead of
    promising a fix that already shipped.
    """
    if found_on > str(b["date"] or ""):
        # Logged the day AFTER the bet. No mechanism explains a bet dated
        # before its own game — the UTC drift only ever pushes bets ahead.
        # The likely truth is that his real game on the bet's date was
        # never stored.
        return (f"logged the day AFTER the bet — that direction is never "
                f"the UTC drift; the player's game on {b['date']} was probably never "
                f"stored. Re-ingest it: python3 ingest.py {b['sport']} "
                f"--dates {b['date']} --refresh")
    where, wargs = _hist_where(b)
    rows, alt = _neighbour_day_rows_raw(hist_conn, b, where, wargs)
    if not rows:
        return (f"the player is logged on {found_on}, but with no {b['market']} stat "
                f"row — that market was not stored for that day. Re-ingest "
                f"it: python3 ingest.py {b['sport']} --dates {found_on} "
                f"--refresh")
    if _team_day_unfinished(hist_conn, where, wargs, rows[0]):
        # Two very different situations wearing one message. The guard is
        # right either way — it refuses to grade a bet whose own game might
        # still be out there — but the REMEDY is opposite, and for twelve
        # days this printed the one that cannot work.
        if never_resolving_game(hist_conn, b, rows[0], today):
            return (f"{rows[0]['team']}'s game on {b['date']} has no final "
                    f"score and never will — a scoreless row on a past date "
                    f"is a postponed, cancelled or suspended fixture, and "
                    f"the results ingest only ever writes completed, scored "
                    f"games. Re-ingesting cannot fill it, so this bet cannot "
                    f"grade and is not waiting on anything. A prop on a game "
                    f"that was not played is a VOID: python3 launch.py "
                    f"--void-unplayed (dry run; add --apply to write it)")
        return (f"{rows[0]['team']} has a game on {b['date']} with no final "
                f"score stored, so the repair cannot rule out that the bet "
                f"is about THAT game. Ingest the finals: python3 ingest.py "
                f"{b['sport']} --dates {b['date']} --refresh")
    strict_from = (datetime.date.today()
                   - datetime.timedelta(days=1)).isoformat()
    if (str(b["date"] or "") >= strict_from
            and not _day_was_ingested(hist_conn, where, wargs)):
        return ("too recent to reach back safely — the strict window lifts "
                "in a day and it grades on the next pass")
    if _too_early_to_grade(hist_conn, where, alt, rows[0], b["date"]):
        return (f"cannot confirm the {found_on} game finished. Ingest that "
                f"date's finals: python3 ingest.py {b['sport']} --dates "
                f"{found_on} --refresh")
    return ("nothing is refusing — the repair can grade this; run "
            "python3 launch.py --settle all")


@_audited("relabel_cross_league")
def relabel_cross_league(conn, hist_conn) -> int:
    """Re-file open hoops bets journaled under the other league's name.

    The NBA build runs as BOTH leagues, and for a while it journaled every
    pick as sport='nba' while the settle sweep read args.league — so WNBA
    bets sat where no WNBA ingest could ever reach them, reported as "no
    results ingested" on days the NBA does not even play. The build is
    fixed; this repairs the rows it already wrote.

    Strict on purpose: only OPEN bets, and only when the player appears in
    exactly ONE league's game logs. A name in both pools (or neither) is
    left alone — flipping on a guess would move the bet from one wrong
    place to another.
    """
    from .sources.oddsapi import normalize_name
    from .db import folded_names
    open_rows = {here: conn.execute(
        "SELECT id, player FROM bets WHERE sport=? AND status='open' "
        "AND player IS NOT NULL", (here,)).fetchall() for here in ("nba", "wnba")}
    if not any(open_rows.values()):
        return 0
    # EACH LEAGUE'S NAMES OFF ITS KEPT LIST (step AHH, 25 November 2026). This read every stored NBA and WNBA name
    # off the logs on every settle pass; db.folded_names keeps the stored names on disk and grows the list by the rows
    # added since (read whole again after a day, or when rows are taken out). The names as stored, normalized here,
    # so the kept list is never one folded another way.
    pools = {lg: {normalize_name(n) for n in folded_names(hist_conn, "player_game_logs", "sport=?", (lg,))}
             for lg in ("nba", "wnba")}
    moved = 0
    for here, there in (("nba", "wnba"), ("wnba", "nba")):
        for r in open_rows[here]:
            want = normalize_name(r["player"] or "")
            if want and want in pools[there] and want not in pools[here]:
                conn.execute("UPDATE bets SET sport=? WHERE id=?",
                             (there, r["id"]))
                moved += 1
    conn.commit()
    return moved


@_audited("relabel_football")
def repair_football_filed_as_baseball(conn) -> int:
    """Re-file open bets journalled as baseball under an NFL week label.

    The companion to `relabel_cross_league`, which does the same job for
    the two hoops leagues. `log_stale_flags` defaulted its sport to "mlb"
    and `nfl_build` handed it a payload with no sport key, so every NFL
    stale-line flag landed in the baseball book — 107 of them open on the
    droplet when this was found (2026-09-10). The writer is fixed; this
    repairs the rows it already wrote.

    THE PREDICATE IS A PROOF, NOT A GUESS, which is the whole reason this
    can run unattended where `relabel_cross_league` has to check a name
    against two player pools. `bets.date` for baseball is an ISO day — it
    is the slate label, and MLB slates are days. A WEEK label is the
    NFL's format and only the NFL's: college football journals calendar
    dates too (`cfb_build` passes `args.date`). So a row with sport='mlb'
    and a date matching `_NFL_WEEK_DATE` cannot be a baseball bet under
    any reading, and there is no second league it might belong to.

    Open rows only. A settled row already has its verdict and its P&L in
    a book somebody has read; moving it would rewrite two sports' history
    to fix a label, which is worse than leaving one wrong label behind.
    """
    ids = [r[0] for r in conn.execute(
        "SELECT id, date FROM bets WHERE sport='mlb' AND status='open' "
        "AND date IS NOT NULL").fetchall()
        if _NFL_WEEK_DATE.match(str(r[1] or ""))]
    for bid in ids:
        conn.execute("UPDATE bets SET sport='nfl' WHERE id=?", (bid,))
    if ids:
        conn.commit()
    return len(ids)


def _why_open_predmarket(b, date: str, today_d,
                         older_than: int) -> dict | None:
    """A prediction-market contract's own stuck test, or None if it isn't.

    A Kalshi row cannot be judged the way every other bucket is, on two
    counts, and judging it that way is what put 130 healthy contracts in
    the doctor's stuck list:

      * its journal date is the day the DESK recommended it, not the day
        the event happens — read the event date off the ticker instead;
      * it grades against the exchange's own settlements
        (`resolve_predmarket`), never against ingested game results, so
        `_hist_where` can only ever come back empty and "no results
        ingested" is a diagnosis pointing at a fix that cannot work.

    A contract whose event has not happened is not stuck at all. One whose
    event is done and which is still open is waiting on the exchange, and
    the fix is a desk build, not an ingest.
    """
    ev = predmarket_event_date(b["player"])
    ref, reason = (ev, "waiting on the exchange") if ev \
        else (date, "contract has no dated ticker")
    # fromisoformat does not fail on a week label — on Python ≥3.11
    # "2026-W1" quietly becomes a date in the previous December, which is
    # how football got aged 215 days into the past once already. A
    # contract journaled under one has no readable age at all.
    if _NFL_WEEK_DATE.match(ref or ""):
        return {"id": b["id"], "sport": b["sport"], "date": date,
                "player": b["player"], "market": b["market"],
                "age_days": older_than, "reason": reason, "event_date": ev}
    try:
        age = (today_d - datetime.date.fromisoformat(ref)).days
    except ValueError:
        return None
    if age < older_than:
        return None                       # the event has not happened yet
    return {"id": b["id"], "sport": b["sport"], "date": date,
            "player": b["player"], "market": b["market"],
            "age_days": age, "reason": reason,
            "event_date": ev}


def why_open(conn, hist_conn, today: str, older_than: int = STUCK_AFTER_DAYS
             ) -> list[dict]:
    """Every still-open bet whose day is done, and WHY it has not graded.

    `--settle all` sweeping back to a date weeks old is the symptom: those
    days keep re-appearing because something on them can never settle, and
    the sweep has no way to say so. It re-ingests, finds nothing new to
    match, reports zero, and leaves them open to be swept again tomorrow.

    Each returned row carries a ``reason`` naming which lookup failed:

      no results ingested   — nothing stored for that sport/date at all;
                              the ingest is the fix
      player has no log     — results ARE stored and this player is not in
                              them: a scratch, a DNP, or a name the journal
                              spells differently from the feed
      market not ingested   — the player played, but this stat was never
                              stored for him
      game not found        — a game-level bet (moneyline/total/spread)
                              whose game is not in the results

    Nothing here writes. It is a report, so it can be run on a live journal
    without deciding anything.
    """
    from .sources.oddsapi import normalize_name

    # No `date < ?` in the SQL. Journal dates are not all ISO: NFL writes
    # "2026-W1", and string-comparing that against "2026-08-01" puts it in
    # the FUTURE ("W" sorts above "0"), so every football bet was filtered
    # out of this report before it was looked at — on the one sport where a
    # stranded bet would sit unnoticed until the next season. Age is decided
    # below, where the week label has a branch.
    rows = conn.execute(
        "SELECT * FROM bets WHERE status='open' ORDER BY date").fetchall()
    out: list[dict] = []
    import datetime as _dt
    try:
        today_d = _dt.date.fromisoformat(today)
    except ValueError:
        today_d = _dt.date.today()

    for b in rows:
        date = b["date"] or ""
        if (b["category"] if "category" in b.keys() else "") == "predmarket":
            # Judged on its own terms — event date off the ticker, graded
            # by the exchange. None of the history lookups below can say
            # anything true about a Kalshi contract.
            pm = _why_open_predmarket(b, date, today_d, older_than)
            if pm:
                out.append(pm)
            continue
        # An NFL week label is NOT an ISO week date, and on Python ≥3.11
        # fromisoformat("2026-W01") happily returns 2025-12-29 — which
        # aged September's football 215 days into the PAST and put seven
        # future game bets in the doctor's stuck list. Detect the label
        # explicitly; a week is judged on content, never on the calendar
        # ISO thinks it means.
        real_age = not _NFL_WEEK_DATE.match(date)
        if real_age:
            try:
                age = (today_d - _dt.date.fromisoformat(date)).days
            except ValueError:
                age = older_than
                real_age = False
        else:
            # A WEEK LABEL IS NOT A DATE — BUT `game_day` BESIDE IT IS.
            #
            # This used to read `age = older_than`, which makes every
            # week-labelled bet old enough to be called stuck, including
            # one whose game has not kicked off. The game branch below
            # grew its own guard when that bit ("a week that has not
            # been PLAYED is the calendar working"); the PROP branch
            # never got one, so a player prop on an unplayed week fell
            # through to the thin-day test and was reported as "day
            # barely ingested" — which it is, because the games are
            # tomorrow.
            #
            # Ethan, 2026-09-19: 143 NFL bets under that heading, and
            # the re-ingest command printed beside them named 09-20 and
            # 09-21 — this weekend's games, a day and two days in the
            # FUTURE. Nothing was stuck. The whole block was the doctor
            # not knowing what day it was.
            #
            # `game_day` is stamped on every journal row for exactly
            # this reason, so the age is now the real one and the
            # week-label fudge is gone. A bet whose game has not been
            # played is younger than the window and never reaches the
            # reasons below.
            gd = b["game_day"] if "game_day" in b.keys() else None
            try:
                age = (today_d - _dt.date.fromisoformat(str(gd))).days
                real_age = True
            except (TypeError, ValueError):
                age = older_than
        if age < older_than:
            continue
        where, wargs = _hist_where(b)
        extra: dict = {}
        game_market = b["market"] in GAME_MARKETS
        n_games = hist_conn.execute(
            f"SELECT COUNT(*) FROM games WHERE {where}", wargs).fetchone()[0]
        n_logs = hist_conn.execute(
            f"SELECT COUNT(*) FROM player_game_logs WHERE {where}",
            wargs).fetchone()[0]

        if game_market:
            # Judge the bet's OWN game, and judge finals, not row
            # existence. The schedule ingest writes September's W01 rows
            # in August with NULL scores, and "n_games > 0 → game not
            # found" put seven future bets in the doctor's stuck list on
            # Ethan's first nightly — a week that has not been PLAYED is
            # the calendar working, not a bet stuck.
            rows_g, actual_fn = _game_bet_evidence(hist_conn, b, where, wargs)
            if not rows_g and b["sport"] == "cfb":
                # The settler falls back to the neighbouring day for a
                # college game (the Hawaii-UNLV UTC drift). Not doing the
                # same here reported a bet as stranded that the next
                # settle pass grades without help.
                nrows, nfn = _neighbour_game_evidence(hist_conn, b, where, wargs)
                if nrows:
                    rows_g, actual_fn = nrows, nfn
            finals = [r for r in rows_g
                      if r["home_score"] is not None
                      and r["away_score"] is not None]
            if finals:
                # ASK THE SETTLER'S OWN DECIDER, do not re-derive it.
                #
                # This said "gradeable now" whenever ANY row was final,
                # and `settle_from_history` does not settle on that. It
                # calls `_pick_dh_game`, which WAITS when the bet names a
                # leg that is not final yet, and waits again when only
                # part of a multi-game day is in. Both cases have a final
                # row, so both were reported as gradeable.
                #
                # The doctor's own advice then made it worse: "run
                # `--settle all`; if they survive it, tell me." The
                # settler runs every five minutes, so of course it
                # survived — it was never going to grade, and the report
                # sent Ethan chasing a bug in the settler that was really
                # two functions answering the same question differently.
                # Ethan, 2026-09-19, one NFL bet reading "gradeable now".
                #
                # One question, one function. Same reason `_hist_where`
                # and `close_dates` are each written once.
                g, verdict = _pick_dh_game(rows_g, b, actual_fn)
                if g is not None:
                    reason = "gradeable now"
                elif verdict == "void":
                    reason = "voids on the next pass"
                else:
                    reason = "waiting on the rest of the day"
            elif rows_g and not real_age:
                continue          # scheduled, unplayed week — not stuck
            else:
                reason = ("no results ingested" if not n_games
                          else "game not found")
        elif _waits_for_play_file(hist_conn, b):
            # Not stuck: the box score is in and the play file that may
            # show him thrown at is not yet (PLAY_FILE_MARKETS).
            reason = "waiting on the college play file"
        elif not n_logs:
            reason = "no results ingested"
        else:
            want = normalize_name(b["player"] or "")
            names = {normalize_name(r[0]) for r in hist_conn.execute(
                f"SELECT DISTINCT player FROM player_game_logs WHERE {where}",
                wargs)}
            if want not in names:
                # "player has no log" is two different problems wearing one
                # label, and they need opposite fixes. Either the DAY is
                # thin — a partial ingest, where the answer is to re-fetch
                # it — or the day is complete and this one name is spelled
                # differently from the feed's, which is a name-map fix.
                # A count and the nearest name separate them.
                extra["day_players"] = len(names)
                extra["day_games"] = n_games
                import difflib
                near = difflib.get_close_matches(want, names, n=1, cutoff=0.8)
                if near:
                    extra["closest"] = near[0]
                # Before blaming the name or the player: is he logged on the
                # day NEXT DOOR? A 10pm Pacific first pitch is already
                # tomorrow in UTC, so a slate date and a game date can
                # disagree by one — and that is neither a DNP nor a spelling
                # problem, it is a boundary problem with its own fix.
                found_on = _logged_within(hist_conn, b, want, days=1)
                if found_on:
                    extra["logged_on"] = found_on
                    extra["repair"] = _date_shift_repair_note(
                        hist_conn, b, found_on, today)
                    reason = "logged under the next day"
                elif len(names) < THIN_DAY_PLAYERS:
                    reason = "day barely ingested"
                else:
                    reason = "player has no log"
            else:
                # A SUMMED MARKET is on file when its parts are — the
                # settler reads it that way (DERIVED_MARKETS), so this does.
                parts = DERIVED_MARKETS.get((b["sport"], b["market"]), (b["market"],))
                marks = ",".join("?" * len(parts))
                has = hist_conn.execute(
                    f"SELECT COUNT(DISTINCT market) FROM player_game_logs WHERE {where} "
                    f"AND market IN ({marks})", (*wargs, *parts)).fetchone()[0]
                reason = "market not ingested" if has < len(parts) else "gradeable now"
                if reason == "gradeable now":
                    # ASK THE SETTLER'S OWN GUARD TOO (10 December 2026), the rule of `_pick_dh_game` above for the
                    # props. The settler will not grade a stat line while the player's team has a game that day
                    # with no final score (`_too_early_to_grade`), and this said "gradeable now" past it: the 00y
                    # paste had 116 MLB picks under that heading two months after the season, which the settler
                    # had refused on every pass. The games holding them are named.
                    rows = _stat_rows(hist_conn, b, where, wargs)
                    if rows and _too_early_to_grade(hist_conn, where, wargs, rows[0], b["date"]):
                        reason = "held by a game with no final score"
                        extra["unfinished"] = _unfinished_games(hist_conn, where, wargs, rows[0])
        out.append({"id": b["id"], "sport": b["sport"], "date": date,
                    "player": b["player"], "market": b["market"],
                    "age_days": age, "reason": reason, **extra})
    return out


def unplayed_bets(conn, hist_conn, today=None, sports=None) -> list[dict]:
    """Open bets whose own game was never played, and so can never grade.

    A prop on a postponed, cancelled or suspended fixture is no-action at
    every book, and leaving it open forever is phantom exposure that also
    keeps the day in `--settle all`'s sweep list for good. This finds them;
    it does not write.

    DELIBERATELY NARROW. It only claims a bet when the bet's own team has a
    scoreless game row on the bet's own PAST date — the same test
    `db.coverage_gaps` uses to call a day unrepairable. It does not reach
    for bets that are merely ungraded, and it says nothing about a day still
    in play.
    """
    # CHEAP FIRST (2026-10-01: 184.7 s a settle on the box once #44 ran
    # this every cycle). A bet can only qualify on a PAST day that holds a
    # scoreless game row AND a final (never_resolving_game's own terms), so
    # that is asked once per (sport, day), only past open bets are read,
    # and a day's player -> team map is built once instead of once per bet.
    import datetime as _dt
    ref = str(today or _dt.date.today().isoformat())
    where, args = "status='open' AND date < ?", [ref]
    if sports:
        where += " AND sport IN (%s)" % ",".join("?" * len(sports))
        args += list(sports)
    day_ok: dict = {}
    names: dict = {}

    def _day_can_hold(sport, day):
        k = (sport, day)
        if k not in day_ok:
            r = hist_conn.execute(
                "SELECT COALESCE(SUM(home_score IS NULL), 0), "
                "COALESCE(SUM(home_score IS NOT NULL), 0) FROM games "
                "WHERE sport=? AND period=?", (sport, day)).fetchone()
            day_ok[k] = int(r[0] or 0) > 0 and int(r[1] or 0) > 0
        return day_ok[k]

    out: list[dict] = []
    for b in conn.execute(
            f"SELECT * FROM bets WHERE {where} ORDER BY date, sport", args
    ).fetchall():
        if not b["date"] or "-W" in str(b["date"]):
            continue
        if not _day_can_hold(b["sport"], str(b["date"])):
            continue
        team = _game_bet_team(b) if b["market"] in GAME_MARKETS \
            else _bet_team(hist_conn, b, names)
        if not team:
            continue
        if not never_resolving_game(hist_conn, b, {"team": team}, today):
            continue
        r = hist_conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(home_score IS NOT NULL), 0) "
            "FROM games WHERE sport=? AND period=? AND (home=? OR away=?)",
            (b["sport"], b["date"], team, team)).fetchone()
        tot, fin = int(r[0] or 0), int(r[1] or 0)
        out.append({"id": b["id"], "sport": b["sport"], "date": b["date"],
                    "player": b["player"], "market": b["market"],
                    "team": team, "games": tot, "finals": fin,
                    "stake_units": b["stake_units"] if "stake_units" in b.keys()
                    else None})
    return out


def _game_bet_team(b) -> str | None:
    """The team a GAME-level bet is on, read off the bet itself.

    THE HOLE THIS CLOSES. `_bet_team` finds a team by looking the bet's
    `player` up in `player_game_logs`, which is right for a prop and can
    never work for a game bet: `player` there is not a person. Moneyline,
    spread and team_total store the TEAM in that column, and total stores
    the matchup key `AWAY@HOME`. Neither ever matches a player name, so
    `unplayed_bets` returned None and skipped every game bet — which meant
    a moneyline on a postponed fixture could not be voided by the tool
    built to void bets on postponed fixtures.

    That is the doctor's "game not found" bucket. Six of them were sitting
    open on 2026-08-09 with `--settle all` as the advice, and settling
    cannot help: the game was never played, so no re-ingest will ever
    produce the score the settler is waiting for.

    Either half of a matchup key is enough — `never_resolving_game` asks
    whether that team has a scoreless row on that date, and both halves of
    a postponed game do.
    """
    p = str(b["player"] or "").strip()
    if not p:
        return None
    if "@" in p:
        # AWAY@HOME, with a possible doubleheader suffix (`-G2`) that is
        # part of neither team's name.
        home = p.split("@", 1)[1]
        return home.split("-G")[0].strip() or None
    return p


def _day_men(hist_conn, sport: str, day: str) -> list:
    """Every ``(player, club)`` with a stat row one sport filed on one day, each once, in the clubs' order; kept for
    the length of a name index.

    WITH THE SEASONS NAMED (29 December 2026). No index of the history file starts with a sport and a day, so asked
    without a season a day's rows were a walk of every row of the sport: 16.9 and 6.9 seconds of every settle pass on
    the box, for the clubs of ten open baseball picks of a season gone by, and most of the no-show sweep's 23.0 and
    23.5. Every season on file is named (one seek each, engine/logcache.stored_seasons), so a day's rows are found
    whatever season they were filed under, and by the table's own key. The two plus signs keep the question off the
    indexes that start with a man or a club, which walk the sport again to list either."""
    from . import logcache
    index = _name_index_now()
    key = ("day_men", id(hist_conn), sport, str(day))
    got = index.get(key) if index is not None else None
    if got is None:
        seasons, unnamed = logcache.stored_seasons(hist_conn, sport)
        got = []
        if seasons or unnamed:
            # A row filed under no season is found by asking for the day alone.
            among, named = ("", []) if unnamed else (f"AND season IN ({','.join('?' * len(seasons))}) ", seasons)
            got = sorted(((r[0], r[1]) for r in hist_conn.execute(
                f"SELECT DISTINCT +player, +team FROM player_game_logs WHERE sport=? {among}AND period=?",
                (sport, *named, day))), key=lambda m: str(m[1] or ""))
        if index is not None:
            index[key] = got
    return got


def _bet_team(hist_conn, b, cache: dict | None = None) -> str | None:
    """Which team the bet's player was on, from the results themselves.

    Read from the neighbouring day's log when the bet's own day has none —
    which is the whole situation here: the player has no row on the bet's
    date precisely because his game was never played.
    """
    from .sources.oddsapi import normalize_name
    want = normalize_name(b["player"] or "")
    if not want:
        return None
    import datetime as _dt
    # Same ≥3.11 landmine as _logged_within: a week label must not be
    # read as the ISO week it is not.
    if _NFL_WEEK_DATE.match(str(b["date"] or "")):
        return None
    try:
        d0 = _dt.date.fromisoformat(str(b["date"] or ""))
    except ValueError:
        return None
    for off in (0, -1, 1):
        d = (d0 + _dt.timedelta(days=off)).isoformat()
        # One pass per (sport, day), first team per name as before.
        key = (b["sport"], d)
        m = cache.get(key) if cache is not None else None
        if m is None:
            m = {}
            for man, club in _day_men(hist_conn, b["sport"], d):
                if club:
                    m.setdefault(normalize_name(man), club)
            if cache is not None:
                cache[key] = m
        if want in m:
            return m[want]
    return None


@_audited("void_unplayed")
def void_unplayed(conn, rows: list[dict]) -> int:
    """Mark the given bets void — no action, zero P&L. Returns the count.

    Separate from `unplayed_bets` so the caller can show the list first.
    A settlement that surprises the person holding the journal is worse
    than one that waits for a keystroke.
    """
    return _void_rows(conn, rows)


def _void_rows(conn, rows: list[dict]) -> int:
    n = 0
    for r in rows:
        # rowcount off THIS statement's cursor. `conn.total_changes` is
        # cumulative for the connection, so testing it per row counts every
        # write the connection has ever made and returns 1 forever.
        cur = conn.execute(
            "UPDATE bets SET status='void', pnl_units=0, pnl_dollars=0 "
            "WHERE id=? AND status='open'", (r["id"],))
        n += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
    conn.commit()
    return n


#: The leagues whose unplayed picks void on the settle clock (audit O4,
#: roadmap #44). Baseball only: `never_resolving_game` rests on the MLB
#: results ingest skipping C/D/T (cancelled, postponed, suspended) games,
#: and the other leagues' ingests make no such promise — they keep the
#: manual `--void-unplayed`.
AUTO_VOID_SPORTS = ("mlb",)
#: How old the game must be. A suspended game resumed inside this window
#: grades normally when its final lands; past it the pick is waiting on
#: nothing, and an open pick older than three days was the audit's metric.
AUTO_VOID_AFTER_DAYS = 3


@_audited("auto_void_unplayed")
def auto_void_unplayed(conn, hist_conn, today=None) -> list[dict]:
    """Void the picks `unplayed_bets` finds, for AUTO_VOID_SPORTS, once the
    game is AUTO_VOID_AFTER_DAYS old. Returns the rows voided.

    The same finder and the same write as `--void-unplayed --apply`; what
    the command needed a person for — deciding the list was right — is the
    two guards above. Every void lands in `bets_audit` under its own
    reason, so a reader of the audit can tell the clock's voids from the
    hand-run ones."""
    import datetime as _dt
    ref = _dt.date.fromisoformat(str(today)) if today else _dt.date.today()
    cutoff = (ref - _dt.timedelta(days=AUTO_VOID_AFTER_DAYS)).isoformat()
    rows = [r for r in unplayed_bets(conn, hist_conn, ref.isoformat(), sports=AUTO_VOID_SPORTS)
            if r["sport"] in AUTO_VOID_SPORTS and str(r["date"]) <= cutoff]
    if not rows:
        return []
    _void_rows(conn, rows)
    done = {r[0] for r in conn.execute(
        "SELECT id FROM bets WHERE status='void' AND id IN (%s)"
        % ",".join("?" * len(rows)), [r["id"] for r in rows])}
    return [r for r in rows if r["id"] in done]


def _neighbour_day_rows_raw(hist_conn, b, where: str, wargs: list):
    """This player's stat rows on the day before, when his own is empty.

    Returns ``(rows, wargs)`` — the args are handed back rewritten to the
    date that answered, so everything downstream (the doubleheader check,
    the day-finished guard) reasons about the right day.

    RAW: no judgement about whether reaching back is legitimate. That lives
    in ``_neighbour_day_rows``. The split exists because the settle path and
    the repair path need opposite things from the same lookup — the settler
    must refuse the illegitimate case, and the audit must be able to FIND
    the bets a previous version of the settler graded that way. An audit
    built on the guarded version cannot see them, which is exactly how the
    repair tool came to be blind to the grades it exists to reopen.
    """
    import datetime as _dt

    from .sources.oddsapi import normalize_name
    if "period=?" not in where:
        return [], wargs
    # Week labels have no neighbouring days; ≥3.11 would otherwise read
    # "2026-W01" as 2025-12-29 and query days nothing is filed under.
    if _NFL_WEEK_DATE.match(str(b["date"] or "")):
        return [], wargs
    try:
        d0 = _dt.date.fromisoformat(b["date"] or "")
    except ValueError:
        return [], wargs
    target = normalize_name(b["player"] or "")
    # The PREVIOUS day only, and the direction is not a preference — it is
    # the geography. Every mechanism that produces this drift labels a US
    # evening game with a UTC clock, and 9pm Eastern is 01:00 the NEXT day
    # in UTC. So a bet carrying the shift always sits AHEAD of its result,
    # never behind it.
    #
    # "Exactly one neighbour" was the first guard here and it was useless
    # for baseball: teams play most days, so a regular is logged on both
    # sides of any date and every bet stayed ambiguous. Twenty-four of
    # thirty survived it. Direction is the discriminator that actually
    # separates the case, and a match on date+1 keeps being refused —
    # nothing explains a bet dated BEFORE its own game, so grading one
    # would be inventing a reason.
    # BOTH SHAPES OF DRIFT, 2026-09-14. This reached back ONE day, which
    # is baseball's: a 9pm first pitch labels the slate a day AHEAD of the
    # box score. College is the other way round — a night game's box
    # score is filed under the UTC date, one day AFTER the bet — and eight
    # college props sat open for two days beside their own stat lines.
    # College looks forward first, then back; everyone else keeps the
    # single day-before read they had. Both college days answering is a
    # coin flip, and the bet stays open rather than graded on one.
    offsets = (1, -1) if b["sport"] == "cfb" else (-1,)
    found = []
    for off in offsets:
        d = (d0 + _dt.timedelta(days=off)).isoformat()
        alt = list(wargs)
        alt[-1] = d
        rows = _name_rows(hist_conn, where, alt, b["market"], target)
        if rows:
            found.append((rows, alt))
    if len(found) != 1:
        return [], wargs
    return found[0]


def _neighbour_day_rows(hist_conn, b, where: str, wargs: list):
    """The neighbour-day rows, but only when reaching back is legitimate.

    THE REASON THE BET'S OWN DAY IS EMPTY DECIDES WHETHER THIS IS LEGAL.

    Two mechanisms leave a bet with no stat row on its own date, and they
    want opposite treatment:

      * the date-shape drift — the game WAS played, and its box score is
        filed one day back. Reaching back is the repair.
      * the ingest's withholding guard — the game has NOT been played, so
        the row is deliberately absent until the team's day is final.

    Nothing distinguished them, and the second case happens every single
    evening: today's rows are withheld by design, the player is logged
    yesterday because baseball teams play most days, and this fallback then
    graded TONIGHT'S bet against LAST NIGHT'S stat line, hours before first
    pitch. The withholding guard was manufacturing the exact precondition
    this fallback treats as evidence — the two fixes were undoing each
    other, which is why the premature grades survived the first repair.

    The neighbour row carries the team, and that is what the bet's own day
    can be asked about: if the team is playing on the bet's own date and the
    game has not finished, the bet is about THAT game and there is no
    neighbour to find.

    Deliberately the LOOSE check and not _too_early_to_grade. The strict arm
    wants positive proof the team's day is final, and on a day the team does
    not play there is no such proof to be had — demanding it refuses every
    genuine date-shape repair, which is the bug this fallback exists to fix.
    Positive evidence of a live game is the only thing that separates the
    two cases here.

    The limit, stated plainly: this leans on the slate ingest writing a
    games row for tonight's fixtures before they finish. MLB does —
    mlb_rows_from_slate writes them scoreless — and MLB is where the
    premature grades were appearing. A sport that writes no row until a game
    is final gets no protection from this line, and relies on the guard in
    the settle loop instead.
    """
    rows, alt = _neighbour_day_rows_raw(hist_conn, b, where, wargs)
    if not rows:
        return [], wargs
    if _team_day_unfinished(hist_conn, where, wargs, rows[0]):
        return [], wargs
    # HIS TEAM PLAYED, AND FINISHED, ON THE BET'S OWN DATE (28 December 2026): the bet is on that
    # game and he was not in it. The check above only asks for a game still going, so an NBA or an
    # NHL man who sat out the second of two nights running was graded on the first: 291 settled rows
    # since 29 September (193 won, 98 lost), Kris Murray's rebounds of 27 December "won" with the 3
    # he took on the 26th. The no-show sweep voids him instead. College football keeps its look
    # forward: its teams never play on two days running, so a neighbour row there is the drift.
    if b["sport"] != "cfb" and _team_day_final(hist_conn, where, wargs, rows[0]):
        return [], wargs
    # And refuse when the bet's own day is invisible. The check above reads
    # the games table for the bet's date; if the slate was never ingested
    # there is nothing there to read, "no unfinished game" means "no
    # information", and inside the strict window that is not a licence to
    # reach back a day. Outside the window it is: an old date with no games
    # rows is ordinary thin coverage, and refusing there would retire the
    # date-shape repair for every backfilled season.
    strict_from = (datetime.date.today()
                   - datetime.timedelta(days=1)).isoformat()
    if (str(b["date"] or "") >= strict_from
            and not _day_was_ingested(hist_conn, where, wargs)):
        return [], wargs
    return rows, alt


#: The leagues the settler graded on the night before for a man who sat out (`_neighbour_day_rows`, before 28
#: December 2026), and the void's reason, so the sweep that reopens a void with no box score behind it leaves it be.
SAT_OUT_SPORTS = ("nba", "wnba", "cbb", "nhl")
SAT_OUT_NOTE = ("Did not play: his team's box score for the day is in and he is not in it. Voided, "
                "the way a book voids a scratch.")
#: A box score with fewer of his team's players than this is not one to call a man absent from.
SAT_OUT_BOX = 5


def _namesake_line(hist_conn, b, where: str, wargs: list) -> list:
    """The line that day of the other man who has his name, in hockey, where two men in one room did (engine/nhlnames).

    Until 29 December 2026 Vancouver's two Elias Petterssons were one name here. On the two nights the center sat out,
    the defenseman's line stood under it and graded the center's bets: four, all "won", +.33u."""
    from .nhlnames import namesakes
    return [r for own in (namesakes(b["player"]) if b["sport"] == "nhl" else ()) for r in hist_conn.execute(
        f"SELECT value, team, game_id FROM player_game_logs WHERE {where} AND market=? AND player=?",
        (*wargs, b["market"], own))]


def _sat_out_and_graded(hist_conn, b, where: str, wargs: list) -> bool:
    """Was this settled prop graded on the night before, or on another man of his name, when he sat out the game?

    Only with every part of it on file: the number the bet was graded on is his line of the day before (or the
    other man's that day), his team's game on the bet's date is final, that game's box score is in, and he is
    nowhere in it."""
    if b["sport"] not in SAT_OUT_SPORTS or b["actual"] is None or (b["category"] or "") in GRADED_ELSEWHERE:
        return False
    from .sources.oddsapi import normalize_name

    def graded_on(rows):
        return len(rows) == 1 and abs(float(rows[0]["value"]) - float(b["actual"])) <= 1e-9
    rows, _alt = _neighbour_day_rows_raw(hist_conn, b, where, wargs)
    if not graded_on(rows):
        rows = _namesake_line(hist_conn, b, where, wargs)
    if not graded_on(rows) or not _team_day_final(hist_conn, where, wargs, rows[0]):
        return False
    box = {normalize_name(man) for man, club in _day_men(hist_conn, b["sport"], b["date"]) if club == rows[0]["team"]}
    return len(box) >= SAT_OUT_BOX and normalize_name(b["player"] or "") not in box


ABSENT_VOID_NOTE = ("Did not play: the game is final, the stat file covers every "
                    "team that played, and this player has no snap on it — voided, "
                    "the way a book voids a scratch.")
ABSENT_ZERO_NOTE = ("Played, no line: the game is final and the stat file has snaps "
                    "for this player but no stat in this market — graded at zero.")
#: Sports whose absent players are graded by `_absent_player_verdict`
#: inside the settle loop. The end-of-loop no-show sweep skips these: two
#: rules for one question would let the looser one grade first, which is
#: exactly what happened when the sweep voided a player off a stat file
#: that had not finished landing.
ABSENT_RULE_SPORTS = ("nfl", "cfb")

#: A COLLEGE RECEIVER WAITS FOR THE PLAY FILE. Ethan's call, 2026-10-13
#: (runbook H, step 53): "Also add both from my calls, the CFB and nba
#: things." A college box score lists only a player with a stat, so a
#: receiver thrown at who caught nothing is not in it, and the book grades
#: him at zero — he played. The college play file names the man every pass
#: was thrown at, and the nightly writes that game as a 0 in these markets
#: (engine/sources/cfbstats, ZERO_WHEN; anytime_td is written for every man
#: the file has), which the settle loop grades like any row. So a bet in
#: one of these markets is not voided off the box score alone: it waits
#: until the play file has read his team's game, and only a man still
#: absent then is voided. A game the file has not reached in
#: `PLAY_FILE_DAYS` falls back to the old rule. Nothing settled before is
#: touched: a void is never re-graded (`resettle_mismatches` reads won,
#: lost and push only).
PLAY_FILE_MARKETS = ("receptions", "rec_yds", "rec_td", "anytime_td")
PLAY_FILE_DAYS = 5


def _nfl_week_files(hist_conn, season: int, period: str) -> tuple:
    """``(filed, on the snap file, had snaps)`` for one NFL week: the clubs with a row of the official file (a game
    id without ``-box``), the clubs on the snap file, and the normalized names of the men with a snap. Read once for
    the length of a name index (the settle pass), as `_cfb_day_files` reads a college day's.

    THE WALK THIS SAVES (29 December 2026). The absent-player rule asked both files again for every waiting pick,
    and since 25 November a question for the distinct clubs of a week has been answered off the club index
    (db.TEAM_INDEX): every NFL row of every season, to list 32 clubs. 33.0 and 21.5 seconds of a grading pass on the
    box, for 122 and 138 picks. ``+team`` leaves the question to the table's own key (sport, season, period), here
    and wherever else one names a season, a day or a man."""
    from .sources.oddsapi import normalize_name
    index = _name_index_now()
    key = ("nfl_week_files", id(hist_conn), int(season), str(period))
    got = index.get(key) if index is not None else None
    if got is None:
        filed = {r[0] for r in hist_conn.execute(
            "SELECT DISTINCT +team FROM player_game_logs WHERE sport='nfl' "
            "AND season=? AND period=? AND game_id NOT LIKE '%-box'", (season, period))}
        snaps = hist_conn.execute(
            "SELECT player, team, value FROM player_game_logs WHERE sport='nfl' "
            "AND season=? AND period=? AND market='snap_pct'", (season, period)).fetchall()
        got = (filed, {r[1] for r in snaps}, {normalize_name(r[0]) for r in snaps if (r[2] or 0) > 0})
        if index is not None:
            index[key] = got
    return got


def _absent_player_verdict(hist_conn, b):
    """``"void"``, ``"zero"``, ``"wait"`` or ``None`` for a prop whose
    player has no stat row on any day the settler looked. ``"wait"`` is a
    college bet waiting for the play file (`PLAY_FILE_MARKETS`); it and
    ``None`` both leave the bet open.

    THE RULE, Ethan's call on 2026-09-14, after sixteen Sunday NFL rows
    and eight college rows stayed open beside complete stat files: a
    player absent from a stat file is either a scratch or a player who
    never touched the ball, and the book grades those differently — a
    scratch is void, an active player is graded at zero. What separates
    them is the snap count, which the usage ingest stores per player-week.

    So, for the NFL: every game on the bet's calendar day must be final,
    the official file must list every team that played that day (a file
    that is still landing proves nothing), and the week's snap file must
    be in. Then a player WITH snaps and no stat is zero; a player with
    NO snaps is void. Any earlier link missing leaves the bet open — an
    open bet is visible and honest, a wrong grade is neither.

    College has no snap file. Its box score lists only players with a
    stat, so absence from a final, ingested box cannot separate the two
    cases, and the bet is voided — the conservative grade. The player's
    team is read off his own earlier stat rows, since the journal keeps
    no team on a bet.
    """
    from .sources.oddsapi import normalize_name
    if b["market"] in GAME_MARKETS:
        return None
    if b["category"] in GRADED_ELSEWHERE:
        return None          # a ticker or a fighter — see GRADED_ELSEWHERE
    sport = b["sport"]
    if sport not in ABSENT_RULE_SPORTS:
        return None
    target = normalize_name(b["player"] or "")
    if sport == "nfl":
        m = _NFL_WEEK_DATE.match(b["date"] or "")
        if not m:
            return None
        season, period = int(m.group(1)), f"{int(m.group(2)):03d}"
        day = b["game_day"] if "game_day" in b.keys() else None
        # A ROW JOURNALLED BEFORE `game_day` EXISTED asks the backfill's own
        # placement (`_week_day_for`) — his snap row, his teams' schedule,
        # a one-date week — rather than staying open for good. Found
        # 2026-09-25: Jake Tonges, anytime TD in week 1, 12% of the snaps
        # and no stat row, open a fortnight, because the backfill placed
        # rows by the player's log and this rule needed the day to look
        # at the log. Neither could start.
        if not day:
            day = _week_day_for(hist_conn, b, season, period)[0]
        if not day:
            return None
        games = hist_conn.execute(
            "SELECT home, away, home_score, away_score FROM games "
            "WHERE sport='nfl' AND season=? AND period=? AND date=?",
            (season, period, day)).fetchall()
        if not games or any(g["home_score"] is None or g["away_score"] is None
                            for g in games):
            return None
        played = {t for g in games for t in (g["home"], g["away"])}
        filed, on_snaps, had_snaps = _nfl_week_files(hist_conn, season, period)
        if not played <= filed:
            return None
        # The snap file lands separately from the stat file and can land
        # in part: every team that played that day must be on it, or a
        # whole team's starters would read as scratches.
        if not played <= on_snaps:
            return None
        return "zero" if target in had_snaps else "void"
    # College from here.
    return _college_absent(hist_conn, b, target)[0]


_CFB_TEAM_SQL = ("SELECT player, team, period FROM player_game_logs WHERE sport='cfb' "
                 "AND period BETWEEN ? AND ? AND team IS NOT NULL AND team != '' "
                 "ORDER BY period DESC")


#: THE SAME WINDOW THROUGH THE SEASON, for the settle pass. `_CFB_TEAM_SQL`
#: names no season, and no index serves a day range without one: it plans
#: as a walk of every college stat row the box keeps, every season and
#: market, then a sort. Inside a name index it ran once per distinct bet
#: date every pass, for each teamless college prop still waiting (37.6 of
#: the 18:10 pass's 38.7 grading seconds on 7 November, after the day
#: files were fixed). This reads one span through the primary key
#: (sport, season, period), the seasons a day in it can carry (its own year
#: and the one before, as `_cfb_day_files`), each player's team per day once.
_CFB_TEAM_SPAN_SQL = ("SELECT DISTINCT player, team, period FROM player_game_logs "
                      "WHERE sport='cfb' AND season IN ({marks}) AND period BETWEEN ? AND ? "
                      "AND team IS NOT NULL AND team != '' ORDER BY period DESC, team")

#: How far back a teamless college prop looks for his team (`_college_absent`).
CFB_TEAM_LOOKBACK_DAYS = 45


def _cfb_team_span(open_rows) -> tuple | None:
    """``(since, until)`` covering every open teamless college prop's own
    window (`CFB_TEAM_LOOKBACK_DAYS` before its date, to its date), or None
    when there is none: the one span the settle pass reads."""
    lo = hi = None
    for b in open_rows:
        if b["sport"] != "cfb" or b["market"] in GAME_MARKETS:
            continue
        if b["category"] in GRADED_ELSEWHERE:
            continue
        if ("team" in b.keys() and b["team"]):
            continue
        try:
            d0 = datetime.date.fromisoformat(b["date"] or "")
        except ValueError:
            continue
        since = (d0 - datetime.timedelta(days=CFB_TEAM_LOOKBACK_DAYS)).isoformat()
        until = d0.isoformat()
        lo = since if lo is None or since < lo else lo
        hi = until if hi is None or until > hi else hi
    return (lo, hi) if lo else None


def _recent_cfb_team(hist_conn, since: str, until: str, target: str):
    """The team on ``target``'s newest college stat row between the two
    days, or None: the first such row in ``_CFB_TEAM_SQL``'s order.

    Inside a name index (the settle pass) one span is read once a pass
    (`_CFB_TEAM_SPAN_SQL`: the pass's own span, `cfb_team_span`, when the
    settle noted one that holds this window, else this window), each name
    normalized once, and every teamless open college prop asks a dict. On
    a day two rows of one name name two teams, the span keeps them in team
    order where the plain read keeps its scan's; a name is one player's
    nearly always, and the settle grades a prop only off a final game of
    that team."""
    from .sources.oddsapi import normalize_name
    index = _name_index_now()
    if index is None:
        for r in hist_conn.execute(_CFB_TEAM_SQL, (since, until)):
            if normalize_name(r["player"]) == target:
                return r["team"]
        return None
    span = index.get("cfb_team_span")
    lo, hi = span if span and span[0] <= since and until <= span[1] else (since, until)
    key = (id(hist_conn), "cfb_team_rows", lo, hi)
    days = index.get(key)
    if days is None:
        try:
            years = {int(lo[:4]), int(hi[:4])}
        except ValueError:
            years = set()
        seasons = sorted(years | {y - 1 for y in years})
        days, names = {}, {}
        if seasons:
            sql = _CFB_TEAM_SPAN_SQL.format(marks=",".join("?" * len(seasons)))
            for raw, team, period in hist_conn.execute(sql, (*seasons, lo, hi)):
                n = names.get(raw)
                if n is None:
                    n = names[raw] = normalize_name(raw)
                days.setdefault(n, []).append((period, team))
        index[key] = days
        index["cfb_team_reads"] = index.get("cfb_team_reads", 0) + 1
    for period, team in days.get(target, ()):
        if since <= period <= until:
            return team
    return None


def _cfb_roster_team(hist_conn, player: str, season: int):
    """`cfbroster.team_of`, with the roster file parsed once a season and
    each school's code resolved once, for the length of a name index.

    Outside one it is `team_of` itself. Inside (the settle pass), the
    file `roster_schools` parses (every college player, each name
    normalized) and the season's schedule `school_key` reads stay in hand
    for the pass: each teamless prop the six-week window cannot place
    asked both afresh, every pass while it waited."""
    from .cfbroster import roster_schools, school_key, team_of
    from .sources.oddsapi import normalize_name
    index = _name_index_now()
    if index is None:
        return team_of(hist_conn, player, season)
    rk = ("cfb_roster_schools", int(season))
    schools = index.get(rk)
    if schools is None:
        schools = index[rk] = roster_schools(season)
    school = schools.get(normalize_name(player or ""))
    if not school:
        return None
    sk = ("cfb_school_key", id(hist_conn), int(season), school)
    if sk not in index:
        index[sk] = school_key(hist_conn, season, school)
    return index[sk]


def _cfb_day_files(hist_conn, periods) -> tuple | None:
    """``(filed, play file, first TD)``: the teams with any college stat row,
    with one from the play file (a game id without ``-box``), and with a
    ``first_td`` row, on these days; read once for the length of a name
    index, None outside one (the callers ask their own queries then).

    THE SCAN THIS SAVES (2026-11-07). The absent-player rule asks those
    three things per bet with `sport='cfb' AND period IN (..) AND team=?`.
    No index covers a day and a team without the season, so each one
    walked every college stat row the box has stored, every season, and
    when the answer was no (a box score or a play file not in yet) it
    walked all of them to say so, for every bet waiting on it, every
    pass: 54 to 121 seconds of the settle pass on the 7 November evening
    (grade_parts.absent). This reads the days through the primary key
    (sport, season, period). A college season is named for the year it
    starts, so a day's rows carry its own year or the one before, and
    those two seasons hold every row the per-bet queries could find."""
    index = _name_index_now()
    if index is None or not periods:
        return None
    try:
        years = {int(str(p)[:4]) for p in periods}
    except ValueError:
        return None
    key = ("cfb_day_files", id(hist_conn), tuple(periods))
    got = index.get(key)
    if got is None:
        seasons = sorted(years | {y - 1 for y in years})
        # +team: off the club index, which walks every college row (`_nfl_week_files`).
        q = ("SELECT DISTINCT +team, game_id NOT LIKE '%-box', market='first_td' "
             "FROM player_game_logs WHERE sport='cfb' "
             f"AND season IN ({','.join('?' * len(seasons))}) "
             f"AND period IN ({','.join('?' * len(periods))})")
        filed, playfile, first_td = set(), set(), set()
        for team, nonbox, ftd in hist_conn.execute(q, (*seasons, *periods)):
            filed.add(team)
            if nonbox:
                playfile.add(team)
            if ftd:
                first_td.add(team)
        got = index[key] = (filed, playfile, first_td)
    return got


#: WHICH LINK HOLDS EACH COLLEGE PROP (2026-11-10). The settle pass sent
#: 112 college props through the absent-player rule at 03:17 on 10
#: November, 5.4 seconds of its grading, and said neither where the seconds
#: went nor whether those props wait on something that will come (a play
#: file, a box score) or on something that never will (a team for a man no
#: feed places). Inside the pass's name index each one is counted under the
#: link it stops at, and the rule's three reads are timed; the grade's parts
#: carry both to the heartbeat (`absent_why_cfb`, `absent_cfb_<read>`).
#: "nothing final yet" is a prop whose days hold no final college game at
#: all (its game not yet played); "no final" is one whose team's game is
#: missing on days other games finished, which is worth a look.
#: Outside an index (the settle check's `absent_blocker`) nothing is kept.
_ABSENT_WHY_KEY = "absent_why_cfb"
_ABSENT_LAPS_KEY = "absent_laps_cfb"


def _absent_tally(why: str) -> None:
    index = _name_index_now()
    if index is not None:
        tally = index.setdefault(_ABSENT_WHY_KEY, {})
        tally[why] = tally.get(why, 0) + 1


def _absent_lap(read: str, t0: float) -> float:
    now = _time.monotonic()
    index = _name_index_now()
    if index is not None:
        laps = index.setdefault(_ABSENT_LAPS_KEY, {})
        laps[read] = laps.get(read, 0.0) + (now - t0)
    return now


def _college_absent(hist_conn, b, target):
    """``(verdict, why)`` — the college half of `_absent_player_verdict`.
    ``why`` names the link that holds the bet open, so the settle check
    can say which one (`absent_blocker`); the verdict is the rule's own."""
    t0 = _time.monotonic()
    try:
        d0 = datetime.date.fromisoformat(b["date"] or "")
    except ValueError:
        _absent_tally("bad date")
        return None, "its date is not a calendar day"
    lo = (d0 - datetime.timedelta(days=1)).isoformat()
    hi = (d0 + datetime.timedelta(days=1)).isoformat()
    # NOTHING FINAL YET, NOTHING TO LOOK UP (2026-11-10). At 03:58 on 10
    # November 111 of the 112 college props the pass sent here stopped at
    # "no final game a day either side", props on games not yet played,
    # and all 7.3 of the rule's seconds went to finding each man's team
    # first. Inside the pass's name index, the days are asked once whether
    # any college game on them is final at all; when none is, the bet waits
    # as it would have, with no team looked up. The settle check
    # (`absent_blocker`, outside an index) still names the team.
    index = _name_index_now()
    if index is not None:
        fk = ("cfb_any_final", id(hist_conn), lo, hi)
        if fk not in index:
            index[fk] = hist_conn.execute(
                "SELECT 1 FROM games WHERE sport='cfb' AND period BETWEEN ? AND ? "
                "AND home_score IS NOT NULL AND away_score IS NOT NULL LIMIT 1",
                (lo, hi)).fetchone() is not None
        if not index[fk]:
            _absent_lap("finals", t0)
            _absent_tally("nothing final yet")
            return None, "no college game a day either side of the date is final yet"
    # The team: off the bet where the writer stamped it, else off the
    # player's own earlier stat rows. Five 09-12 rows had neither — a
    # first-appearance freshman has no history — which is why the bet
    # now carries it.
    team = (b["team"] if "team" in b.keys() else None) or None
    if not team:
        since = (d0 - datetime.timedelta(days=CFB_TEAM_LOOKBACK_DAYS)).isoformat()
        team = _recent_cfb_team(hist_conn, since, d0.isoformat(), target)
    if not team:
        # THE ROSTER FILE, third. A first appearance has no history and
        # a row from before the bet carried its team has no stamp; the
        # cached cfbfastR roster names his school (engine/cfbroster).
        try:
            team = _cfb_roster_team(hist_conn, b["player"] or "",
                                    d0.year if d0.month >= 8 else d0.year - 1)
        except Exception:                                # noqa: BLE001
            team = None
    t0 = _absent_lap("team", t0)
    if not team:
        _absent_tally("no team")
        return None, ("no team for the player — none stamped on the bet, no stat row in the "
                      "45 days before, not on the cached roster")
    # ONE FIXTURE, however many rows. The games table holds the same
    # college game twice — once keyed AWAY@HOME, once by its ESPN id —
    # and a night game's two rows can even sit a day apart (Hawaii-UNLV,
    # 09-05 and 09-06). Three 09-12 rows with a team and a final game
    # stayed open because "exactly one games row" counted two.
    finals = hist_conn.execute(
        "SELECT period, home, away FROM games WHERE sport='cfb' AND period BETWEEN ? AND ? "
        "AND (home=? OR away=?) AND home_score IS NOT NULL AND away_score IS NOT NULL",
        (lo, hi, team, team)).fetchall()
    fixtures = {(g["home"], g["away"]) for g in finals}
    t0 = _absent_lap("finals", t0)
    if len(fixtures) != 1:
        _absent_tally("no final" if not fixtures else "two finals")
        return None, (f"{team} has no final game a day either side of the date" if not fixtures
                      else f"{team} has {len(fixtures)} final games a day either side — the rule needs one")
    periods = sorted({g["period"] for g in finals})
    marks = ",".join("?" * len(periods))
    # Inside the settle pass, the three file checks below read the days
    # once for every team (`_cfb_day_files`); elsewhere, as they were.
    files = _cfb_day_files(hist_conn, periods)
    filed = (team in files[0]) if files is not None else hist_conn.execute(
        f"SELECT 1 FROM player_game_logs WHERE sport='cfb' AND period IN ({marks}) "
        f"AND team=? LIMIT 1", (*periods, team)).fetchone()
    t0 = _absent_lap("files", t0)
    if not filed:
        _absent_tally("box not filed")
        return None, f"{team}'s game is final but its box score is not filed"
    if b["market"] == "first_td":
        # FIRST TOUCHDOWN (2026-10-31): the box score writes `first_td` only
        # when the summary's scoring plays named a scorer it could find
        # (cfbdata.mark_first_td). With no such row for the game, the
        # first scorer is unknown, and the bet waits; with them, a man
        # absent from them was not in the box and voids, as any prop.
        marked = (team in files[2]) if files is not None else hist_conn.execute(
            f"SELECT 1 FROM player_game_logs WHERE sport='cfb' AND period IN ({marks}) "
            f"AND team=? AND market='first_td' LIMIT 1", (*periods, team)).fetchone()
        if not marked:
            _absent_tally("first td unknown")
            return None, f"{team}'s first touchdown has no scorer on file yet"
    if b["market"] in PLAY_FILE_MARKETS and (datetime.date.today() - d0).days < PLAY_FILE_DAYS:
        # The box score is in; the play file, which would show him thrown
        # at, may not be (see PLAY_FILE_MARKETS). Its rows carry no `-box`.
        read = (team in files[1]) if files is not None else hist_conn.execute(
            f"SELECT 1 FROM player_game_logs WHERE sport='cfb' AND period IN ({marks}) "
            f"AND team=? AND game_id NOT LIKE '%-box' LIMIT 1", (*periods, team)).fetchone()
        if not read:
            _absent_tally("play file")
            return "wait", f"waiting for the play file on {team}'s game (up to {PLAY_FILE_DAYS} days)"
    _absent_tally("void")
    return "void", "the absent-player rule voids it — the settle has not run since"


def absent_blocker(hist_conn, b) -> str:
    """Words for why a college prop with no stat line is still open — the
    link of the absent-player rule it stops at — or ``""`` where the rule
    does not apply. Read-only; the settle check prints it."""
    if b["sport"] != "cfb" or b["market"] in GAME_MARKETS or b["category"] in GRADED_ELSEWHERE:
        return ""
    from .sources.oddsapi import normalize_name
    verdict, why = _college_absent(hist_conn, b, normalize_name(b["player"] or ""))
    if verdict is None and " has no final game a day either side" in why:
        # WHERE HIS TEAM'S GAME IS, then: a date the bet missed by two days
        # and a game the history never stored read alike until this says
        # which (box run, 2026-10-17: FAU, UNM, BOIS, ARMY).
        team = why.split(" has no final game", 1)[0]
        near = _nearest_final(hist_conn, team, b["date"])
        why += (f"; its nearest final on file is {near[0]} ({near[1]:+d} days)" if near
                else "; no final for it on file within a week")
    return why


def _nearest_final(hist_conn, team: str, day: str):
    """``(date, days off)`` of ``team``'s nearest final college game within a
    week of ``day``, or None."""
    try:
        d0 = datetime.date.fromisoformat(str(day or "")[:10])
    except ValueError:
        return None
    lo, hi = ((d0 + datetime.timedelta(days=n)).isoformat() for n in (-7, 7))
    best = None
    for r in hist_conn.execute(
            "SELECT DISTINCT period FROM games WHERE sport='cfb' AND period BETWEEN ? AND ? "
            "AND (home=? OR away=?) AND home_score IS NOT NULL AND away_score IS NOT NULL",
            (lo, hi, team, team)):
        try:
            off = (datetime.date.fromisoformat(str(r[0])[:10]) - d0).days
        except ValueError:
            continue
        if best is None or abs(off) < abs(best[1]):
            best = (str(r[0])[:10], off)
    return best


def _waits_for_play_file(hist_conn, b) -> bool:
    """True for a college bet the absent-player rule is holding for the
    play file: a `PLAY_FILE_MARKETS` bet whose man has no row a day either
    side of its date. The stuck report asks it, so a bet waiting a few days
    for the file is not called stuck."""
    if b["sport"] != "cfb" or b["market"] not in PLAY_FILE_MARKETS:
        return False
    from .sources.oddsapi import normalize_name
    try:
        d0 = datetime.date.fromisoformat(str(b["date"] or "")[:10])
    except ValueError:
        return False
    want = normalize_name(b["player"] or "")
    lo, hi = ((d0 + datetime.timedelta(days=n)).isoformat() for n in (-1, 1))
    if any(normalize_name(r[0]) == want for r in hist_conn.execute(
            "SELECT DISTINCT player FROM player_game_logs WHERE sport='cfb' "
            "AND period BETWEEN ? AND ?", (lo, hi))):
        return False
    return _absent_player_verdict(hist_conn, b) == "wait"


def _neighbour_game_evidence(hist_conn, b, where, wargs):
    """A college game row filed a day either side of the bet's date.

    A college games row's period is its UTC date; the bet's date is the
    Eastern game day. Three likely rows on Hawaii-UNLV (09-05 ET, filed
    09-06) sat open nine days for this. Exactly one neighbour may answer
    — both answering means two games and no way to pick — and NFL bets,
    keyed by week, never come here."""
    import datetime as _dt
    if "period=?" not in where:
        return [], None
    try:
        d0 = _dt.date.fromisoformat(b["date"] or "")
    except ValueError:
        return [], None
    found = []
    for off in (1, -1):
        alt = list(wargs)
        alt[-1] = (d0 + _dt.timedelta(days=off)).isoformat()
        rows, fn = _game_bet_evidence(hist_conn, b, where, alt)
        if rows:
            found.append((rows, fn))
    if len(found) != 1:
        return [], None
    return found[0]


def _game_bet_evidence(hist_conn, b, where, wargs):
    """Current games rows + the actual-function for a TEAM-market bet.

    One definition, two callers — the settler and the repair pass — for the
    same reason GAME_MARKETS is one tuple: these used to live only inside
    ``settle_from_history``, which meant ``resettle_mismatches`` could not
    re-derive a game bet's actual and had to exempt team markets on the
    ASSUMPTION that "they only ever settle from final scores". The NBA
    schedule parser broke that assumption (it passed live in-progress scores
    into the games table), and the exemption turned a bad grade into a
    permanent one: props graded off partial stats self-healed on the next
    pass, game bets never did.
    """
    # EITHER SPELLING OF THE CLUB (2026-10-14). The basketball history is
    # ESPN's, which spells six NBA and six WNBA clubs its own way (GS, NY,
    # LV, WSH...); a bet carries the league's (GSW, NYK, LVA, WAS...), and a
    # moneyline on the Aces could never meet a game stored under "LV". The
    # games row is found under any spelling and the sides compared as the
    # league spells them; `nbacodes.py` rewrote the NBA's rows, the WNBA's
    # are matched here as they stand.
    from .divisions import canonical as _canon, spellings as _spellings
    me = _canon(b["sport"], b["player"])
    mine = _spellings(b["sport"], b["player"])
    marks = ",".join("?" * len(mine))
    if b["market"] == "moneyline":
        rows = hist_conn.execute(
            f"SELECT home, away, home_score, away_score, game_id "
            f"FROM games WHERE {where} AND (home IN ({marks}) OR away IN ({marks}))",
            (*wargs, *mine, *mine)).fetchall()

        def actual(row):
            pick_home = _canon(b["sport"], row["home"]) == me
            # Stored as line 0.5 / side OVER: actual 1.0 = pick won.
            return 1.0 if ((row["home_score"] > row["away_score"])
                           == pick_home) else 0.0
        return rows, actual
    if b["market"] == "total":
        # player = the matchup key (AWAY@HOME); actual = combined score.
        # LIKE catches doubleheader legs' -G suffixes.
        rows = hist_conn.execute(
            f"SELECT home, away, home_score, away_score, game_id "
            f"FROM games WHERE {where} AND (game_id=? OR game_id LIKE ?)",
            (*wargs, b["player"], b["player"] + "-G%")).fetchall()
        if not rows:
            # THE KEY CAN BE HALF-UNRESOLVABLE, AND THE GAME IS STILL THE
            # GAME. A college buy game stores its FCS side as `espn:<id>`
            # because it has no FBS abbreviation, so the row is keyed
            # `espn:9999@MIZ` while the board — which reads the
            # scoreboard, where every side has one — bet `UAPB@MIZ`. The
            # exact key cannot match and the total sat open for ever
            # (2026-09-06).
            #
            # `where` is already scoped to this sport and this DATE, and a
            # team plays once a day, so naming either side is enough to
            # find the fixture. Ambiguity is refused rather than guessed:
            # more than one distinct game matching means the key does not
            # identify a fixture, and grading against a coin-flip choice
            # would put a wrong number in the record — which is worse than
            # an open bet, because nothing downstream can tell it from a
            # right one.
            away_tok, _, home_tok = str(b["player"] or "").partition("@")
            if away_tok and home_tok:
                both = sorted(set(_spellings(b["sport"], home_tok)) | set(_spellings(b["sport"], away_tok)))
                bm = ",".join("?" * len(both))
                near = hist_conn.execute(
                    f"SELECT home, away, home_score, away_score, game_id "
                    f"FROM games WHERE {where} AND (home IN ({bm}) OR away IN ({bm}))",
                    (*wargs, *both, *both)).fetchall()
                if len({r["game_id"] for r in near}) == 1:
                    rows = near
        return rows, (lambda r: float(r["home_score"]) + float(r["away_score"]))
    # spread / team_total: player = the team; its own margin or score.
    rows = hist_conn.execute(
        f"SELECT home, away, home_score, away_score, game_id "
        f"FROM games WHERE {where} AND (home IN ({marks}) OR away IN ({marks}))",
        (*wargs, *mine, *mine)).fetchall()

    def actual(row):
        home_side = _canon(b["sport"], row["home"]) == me
        if b["market"] == "spread":
            return float((row["home_score"] - row["away_score"])
                         if home_side
                         else (row["away_score"] - row["home_score"]))
        return float(row["home_score"] if home_side else row["away_score"])
    return rows, actual


#: MARKETS THAT ARE A SUM OF STORED ONES, graded off their parts
#: (2026-10-13). The basketball boards price points + rebounds + assists
#: (`oddsapi.NBA_ODDS_TO_MARKET`, the WNBA spec's headline market) and add
#: it up from the logs at build time — but no ingest ever stored a `pra`
#: row, so a journaled PRA pick found no stat line, `_absent_player_verdict`
#: does not cover basketball, and the no-show sweep saw the player's other
#: rows and left him to "the normal settle path". It stayed open for good.
#: Ethan, 2026-10-13: "It should not take a day for all bets to settle."
DERIVED_MARKETS = {("nba", "pra"): ("pts", "reb", "ast"),
                   ("wnba", "pra"): ("pts", "reb", "ast"),
                   ("cbb", "pra"): ("pts", "reb", "ast"),
                   # The NBA's two-stat combos (2026-10-13, hoops.COMBOS).
                   ("nba", "pts_reb"): ("pts", "reb"),
                   ("nba", "pts_ast"): ("pts", "ast"),
                   ("nba", "reb_ast"): ("reb", "ast"),
                   # Steals + blocks, a market on trial (14 December 2026, hoops.TRIAL_SUMS).
                   ("nba", "stl_blk"): ("stl", "blk")}


#: MARKETS GRADED BY COUNTING (engine/nbadoubles, 7 December 2026): his stats at 10 or more out of COUNTED_PARTS,
#: two for a double-double and three for a triple-double. A game is graded only where COUNTED_NEED are all on file;
#: steals or blocks missing count as under ten (a 10-steal or 10-block game is the rarest line a box score holds).
COUNTED_MARKETS = {("nba", "double_double"): 2, ("nba", "triple_double"): 3}
COUNTED_PARTS = ("pts", "reb", "ast", "stl", "blk")
COUNTED_NEED = ("pts", "reb", "ast")


def _counted_rows(hist_conn, b, where: str, wargs: list) -> list:
    """Stat rows for a counted market, one per game: ``[{value, team, game_id}]``, value 1.0 where he reached ten
    in enough of COUNTED_PARTS and 0.0 where he did not, for every game with all of COUNTED_NEED on file."""
    need = COUNTED_MARKETS.get((b["sport"], b["market"]))
    if not need:
        return []
    from .sources.oddsapi import normalize_name
    target = normalize_name(b["player"] or "")
    marks = ",".join("?" * len(COUNTED_PARTS))
    sql = (f"SELECT player, market, value, team, game_id FROM player_game_logs "
           f"WHERE {where} AND market IN ({marks})")
    mine = [r for r in hist_conn.execute(sql, (*wargs, *COUNTED_PARTS))
            if normalize_name(r["player"]) == target]
    games: dict = {}
    for r in mine:
        g = games.setdefault(r["game_id"], {"team": r["team"], "game_id": r["game_id"], "parts": {}})
        g["parts"][r["market"]] = float(r["value"] or 0.0)
    out = []
    for g in games.values():
        if not set(COUNTED_NEED) <= set(g["parts"]):
            continue
        tens = sum(1 for v in g["parts"].values() if v >= 10)
        out.append({"value": 1.0 if tens >= need else 0.0, "team": g["team"], "game_id": g["game_id"]})
    return out


def _derived_rows(hist_conn, b, where: str, wargs: list) -> list:
    """Stat rows for a summed market, one per game, built from its parts:
    ``[{value, team, game_id}]`` for every game where the player has EVERY
    part on file. A game missing a part is left out rather than summed
    short — a partial sum is a wrong number, and an open bet is not."""
    parts = DERIVED_MARKETS.get((b["sport"], b["market"]))
    if not parts:
        return []
    from .sources.oddsapi import normalize_name
    target = normalize_name(b["player"] or "")
    marks = ",".join("?" * len(parts))
    sql = (f"SELECT player, market, value, team, game_id FROM player_game_logs "
           f"WHERE {where} AND market IN ({marks})")
    args = (*wargs, *parts)
    index = _name_index_now()
    if index is None:
        mine = [r for r in hist_conn.execute(sql, args)
                if normalize_name(r["player"]) == target]
    else:
        # THE DAY'S PARTS READ ONCE A PASS (2026-11-07), as `_name_rows`
        # does: every open prop in a summed market read the whole day's
        # rows of its parts and normalized every name, waiting or not,
        # every pass. Same rows, in the same order, for each name.
        key = (id(hist_conn), sql, args)
        idx = index.get(key)
        if idx is None:
            idx = {}
            for c in hist_conn.execute(sql, args):
                idx.setdefault(normalize_name(c["player"]), []).append(c)
            index[key] = idx
        mine = idx.get(target, ())
    games: dict = {}
    for r in mine:
        g = games.setdefault(r["game_id"], {"team": r["team"], "game_id": r["game_id"],
                                            "parts": {}})
        g["parts"][r["market"]] = float(r["value"] or 0.0)
    return [{"value": sum(g["parts"].values()), "team": g["team"], "game_id": g["game_id"]}
            for g in games.values() if set(g["parts"]) == set(parts)]


#: The game markets whose close the board's game lines carry: a moneyline
#: on its side's price, a total on its number, a spread on its club's
#: number. A team total keeps none (the board's lines store no team total).
#:
#: THE SPREAD JOINED 2026-10-17. Ethan's doctor run: "mlb spread (0/21)" —
#: every settled run line went ungraded on the close, because the spread
#: was left out on the reasoning that `_bet_clv` reads a line as an
#: over/under. It does, and a spread is journaled to fit exactly that: the
#: club at the NEGATED number, side OVER (`game_row_keys`). So the close is
#: banked the same way — the club's closing spread, negated — and a club
#: laid at −2.5 that closes −3.5 reads +1, the market having come to us.
#: Derived from GAME_MARKETS, so the market list keeps its one definition.
GAME_CLOSE_MARKETS = tuple(m for m in GAME_MARKETS if m != "team_total")


def _line_opens_ro():
    """The board's game lines (engine/lineopen, in the crowd database),
    read-only, or None when there are none to read. Never created here.

    No file, or no table in it, is a quiet day (no board has written its
    lines yet) and says nothing. A store that is there and cannot be read
    leaves the same None — no game line gets a close this run — so that
    says so, once: the settle opens this once a run."""
    try:
        from . import crowd
        path = Path(crowd.DB_PATH)
        if not path.exists():
            return None
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
        if not conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                            "AND name='line_opens'").fetchall():
            conn.close()
            return None
        return conn
    except Exception as exc:                                   # noqa: BLE001
        print(f"  ⚠️  game-line closes skipped, the board's lines unreadable: {exc}")
        return None


def _game_close(closes_cache, hist_conn, b, g, n_games: int = 1) -> tuple:
    """``(closing_line, closing_odds)`` for a settled game bet: the last
    current line the board saw for its game before kickoff. Never raises.

    FOUND 2026-10-15 in Ethan's `closecheck.py --sport nfl` paste: every
    NFL moneyline bet (31 of 31) had no close. The game-line branch of the
    settle graded the bet and banked nothing, because the stores the props
    close from (the purchased history, our own prop snapshots) carry no game
    lines. The board's own game lines do: engine/lineopen writes each game's
    numbers every build into `now_*` columns and stops at kickoff, so the
    row left standing is the last pregame price the board read — the same
    best-of-the-books number a line shopper could still take. A moneyline
    closes on its side's price (`closing_odds`; `_bet_price_clv` reads it), a
    total on the total (`closing_line`; `_bet_clv` reads an over or under),
    a spread on its club's number, negated as the journal stores the bet.
    The game is found as the grade found it: the clubs under either
    spelling, on the slate's day — which every board files its games under,
    so a daily sport matches exactly (a baseball series is the same two
    clubs night after night). Football's bet carries a week, read through
    `close_dates`, and takes the day either side as well: a pair meets once
    a week, and the history's calendar can sit a day off the board's
    Eastern one on a night game. A doubleheader (``n_games`` > 1) is
    refused: the store keeps one row per pair per day, and which leg's
    price it ended on is a guess."""
    if g is None or b["market"] not in GAME_CLOSE_MARKETS or n_games > 1:
        return None, None
    if "_line_opens" not in closes_cache:
        closes_cache["_line_opens"] = _line_opens_ro()
    lo = closes_cache["_line_opens"]
    if lo is None:
        return None, None
    try:
        from .divisions import canonical as _canon, spellings as _spellings
        sport = b["sport"]
        homes, aways = _spellings(sport, g["home"]), _spellings(sport, g["away"])
        dates = close_dates(hist_conn, b, team=g["home"]) or [str(b["date"] or "")[:10]]
        if _NFL_WEEK_DATE.match(str(b["date"] or "")):
            one = datetime.timedelta(days=1)
            days = [datetime.date.fromisoformat(str(d)[:10]) for d in dates]
            dates = sorted({str(d + k * one) for d in days for k in (-1, 0, 1)})
        mark = lambda xs: ",".join("?" * len(xs))              # noqa: E731
        # fetchall, not fetchone: the statement runs to its end and lets go
        # of its read lock, so a board writing its lines never waits on us.
        rows = lo.execute(
            f"SELECT now_home_ml, now_away_ml, now_total, now_spread FROM line_opens WHERE sport=? "
            f"AND home IN ({mark(homes)}) AND away IN ({mark(aways)}) AND date IN ({mark(dates)}) "
            f"AND now_ts IS NOT NULL ORDER BY now_ts DESC LIMIT 1",
            (sport, *homes, *aways, *dates)).fetchall()
        if not rows:
            return None, None
        row = rows[0]
        if b["market"] == "total":
            return (float(row[2]) if row[2] is not None else None), None
        home_side = _canon(sport, g["home"]) == _canon(sport, b["player"])
        if b["market"] == "spread":
            # `now_spread` is the HOME club's number (crowd.home_spread);
            # the away club's is its negative, and the bet's line is its
            # club's number negated.
            if row[3] is None:
                return None, None
            club = float(row[3]) if home_side else -float(row[3])
            return -club + 0.0, None
        px = row[0] if home_side else row[1]
        return None, (int(px) if px and abs(int(px)) >= 100 else None)
    except Exception as exc:                                   # noqa: BLE001
        # Named once a run: no close is what a quiet night also leaves.
        if not closes_cache.get("_game_close_warned"):
            closes_cache["_game_close_warned"] = True
            print(f"  ⚠️  game-line close skipped: {type(exc).__name__}: {exc}")
        return None, None


#: How far back a no-show void with no box score behind it is looked for (reopen_boxless_voids).
BOXLESS_LOOKBACK_DAYS = 14
#: Leagues whose bets and box scores file a club under one code: a box is looked for by the bet's own team.
BOX_BY_TEAM = ("nba",)


def _box_filed(hist_conn, b, cache: dict, where: str, wargs: list) -> bool:
    """Is a box score filed for this bet's game: any player's line for his team that day (any team's, for a bet
    that names none)? Cached per (sport, date) in ``cache``."""
    key = (b["sport"], b["date"])
    if key not in cache:
        cache[key] = {str(club or "").upper() for _man, club in _day_men(hist_conn, *key)}
    teams = cache[key]
    # by his own team only where the bets and the box file a club under one code (the NBA's, engine/divisions);
    # elsewhere any box filed that day says the day's boxes are being read
    team = str((b["team"] if "team" in b.keys() else "") or "").upper() if b["sport"] in BOX_BY_TEAM else ""
    return bool(teams) and (not team or team in teams)


def reopen_boxless_voids(conn, hist_conn, never=()) -> int:
    """Reopen the props the no-show sweep voided with no box score filed for the game (no reason noted, in a sport
    the absent-player rule does not grade), from the last BOXLESS_LOOKBACK_DAYS days. They are graded, or voided
    again, once the box lands. Never raises; the count reopened."""
    import datetime as _d
    since = (_d.date.today() - _d.timedelta(days=BOXLESS_LOOKBACK_DAYS)).isoformat()
    try:
        rows = conn.execute("SELECT * FROM bets WHERE status='void' AND why_note IS NULL AND date>=? "
                            "AND player IS NOT NULL AND player<>''", (since,)).fetchall()
    except Exception:                                         # noqa: BLE001
        return 0
    cache: dict = {}
    ids = []
    for b in rows:
        if (b["sport"] in ABSENT_RULE_SPORTS or b["market"] in GAME_MARKETS or b["category"] in never
                or not _ISO_DAY.match(str(b["date"] or ""))):
            continue
        where, wargs = _hist_where(b)
        try:
            if not _box_filed(hist_conn, b, cache, where, wargs):
                ids.append(b["id"])
        except Exception:                                     # noqa: BLE001
            continue
    for i in ids:
        conn.execute("UPDATE bets SET status='open', pnl_units=NULL, pnl_dollars=NULL WHERE id=? AND status='void'",
                     (i,))
    if ids:
        conn.commit()
    return len(ids)


def grade_inputs(hist_conn, today=None) -> list | None:
    """WHAT A GRADE READS THAT CAN TURN AN OPEN BET GRADABLE (9 December 2026; docs/SPEED_2026-12.md, "Build and settle
    wall time"): today's date (the strict window for today's and yesterday's bets, `_too_early_to_grade`, and the play
    file's days count from it), the stat rows (every ingest writes them by INSERT OR REPLACE, so each lands past the
    highest rowid), the college box values (`boxsettle`), and the games (a final is a new row or a score written into
    one). Cheap on the box's history: two highest-rowid lookups and one pass over the games. `settle_from_history` is a
    function of these and the open bets, so a pass whose inputs match the last full grade's, with the journal unmoved,
    can grade nothing new (maintenance.grade_due decides). None when any of it cannot be read: the pass then grades."""
    try:
        logs = hist_conn.execute("SELECT max(rowid) FROM player_game_logs").fetchone()[0]
        g = hist_conn.execute("SELECT max(rowid), count(*), total(home_score IS NOT NULL AND away_score IS NOT NULL) "
                              "FROM games").fetchone()
        try:
            box = hist_conn.execute("SELECT max(rowid) FROM box_values").fetchone()[0]
        except sqlite3.OperationalError:
            box = None                                   # a history from before the table
        return [str(today or datetime.date.today()), logs, box, g[0], g[1], int(g[2] or 0)]
    except Exception:                                    # noqa: BLE001 — unread means the pass grades, never guesses
        return None


def _stat_rows(hist_conn, b, where: str, wargs) -> list:
    """A prop bet's stat rows on its own day, found the way the settler finds them: the name as journaled, then its
    shape (feeds disagree on accents and suffixes), then a summed market's parts (DERIVED_MARKETS), then a counted
    market's (COUNTED_MARKETS). One lookup for the settler and for `why_open`, so the doctor's "gradeable now" is the
    settler's own answer (10 December 2026)."""
    from .sources.oddsapi import normalize_name
    rows = hist_conn.execute(
        f"SELECT value, team, game_id FROM player_game_logs WHERE {where} "
        f"AND market=? AND player=?",
        (*wargs, b["market"], b["player"])).fetchall()
    if not rows:
        rows = _name_rows(hist_conn, where, wargs, b["market"], normalize_name(b["player"]))
    if not rows:
        rows = _derived_rows(hist_conn, b, where, wargs)
    if not rows:
        rows = _counted_rows(hist_conn, b, where, wargs)
    return rows


def _unfinished_games(hist_conn, where: str, wargs, log_row) -> list:
    """The stat row's team's games that day with no final score, ``AWAY@HOME`` (or the row's id): what
    `_team_day_unfinished` holds a grade for, named so a stuck bet's reason can say which."""
    team = log_row["team"] if "team" in log_row.keys() else None
    if not team:
        return []
    return [str(r[0] or f"{r[2]}@{r[1]}") for r in hist_conn.execute(
        f"SELECT game_id, home, away FROM games WHERE {where} AND (home=? OR away=?) AND home_score IS NULL",
        (*wargs, team, team))]


@_audited("settle")
def settle_from_history(conn, hist_conn, sport: str | None = None) -> int:
    """Auto-settle open bets straight from the history database.

    Actuals come from ``player_game_logs`` (each bet's slate date + market),
    closing lines from harvested ``odds_history`` — no hand-built actuals
    file. Run it any time after results ingest; bets whose games haven't been
    ingested yet simply stay open.
    """
    from .sources.oddsapi import normalize_name
    from . import db as hist_db

    q = "SELECT * FROM bets WHERE status='open'"
    args: list = []
    if sport:
        q += " AND sport=?"
        args.append(sport)

    closes_cache: dict = {}
    settled = 0
    parts: dict = {}
    _GRADE_LOCAL.parts = parts
    t_call = _time.monotonic()
    _open_rows = conn.execute(q, args).fetchall()
    parts["open"] = len(_open_rows)
    # The snapshot closes are read for these bets only (see _wanted_rows).
    _want = {(normalize_name(b["player"]), b["market"]) for b in _open_rows}
    # And the purchased closes for the days these bets can close on only
    # (`_close_days`, `db._day_windows`): each bet's close is looked up
    # under its own `close_dates`, every one of them among these.
    closes_cache["_close_days"] = _close_days(hist_conn, _open_rows)
    # Our own snapshot file, read once for the three close readers and from
    # the days these bets can close on (`_PassSnapshots`), when a close
    # first needs it.
    _snapfile = _PassSnapshots(_want, _open_rows, hist_conn, closes_cache["_close_days"], parts)
    # One span of college stat rows for every teamless college prop's team
    # (`_recent_cfb_team`), read once inside the pass's name index.
    _index = _name_index_now()
    if _index is not None:
        _span = _cfb_team_span(_open_rows)
        if _span:
            _index["cfb_team_span"] = _span
    for b in _open_rows:
        # ONE BET AT A TIME, COMMITTED (2026-10-14). The pass used to commit
        # once, after the last bet, so its first grade held the journal's
        # write lock through every later bet's reads — the snapshot files
        # included — and every board that came to journal its picks in the
        # meantime gave up after 30 seconds ("Bet journal skipped:
        # database is locked"). Each bet's grade stands on its own, so
        # each is committed before the next is read.
        if conn.in_transaction:
            conn.commit()
        where, wargs = _hist_where(b)
        if b["market"] in GAME_MARKETS:
            t_game = _time.monotonic()
            rows, actual_fn = _game_bet_evidence(hist_conn, b, where, wargs)
            if not rows and b["sport"] == "cfb":
                # Hawaii-UNLV, 2026-09-05 Eastern, is the games row dated
                # 09-06: the same UTC drift the props get, for the game
                # markets — see `_neighbour_game_evidence`.
                nrows, nfn = _neighbour_game_evidence(hist_conn, b, where, wargs)
                if nrows:
                    rows, actual_fn = nrows, nfn
            g, verdict = _pick_dh_game(rows, b, actual_fn)
            _add_part(parts, "game_rows", t_game)
            if verdict == "void":
                conn.execute("UPDATE bets SET status='void', pnl_units=0, "
                             "pnl_dollars=0 WHERE id=?", (b["id"],))
                settled += 1
                continue
            if g is None:
                continue
            with _grade_part(parts, "game_close"):
                _cl, _co = _game_close(closes_cache, hist_conn, b, g, n_games=len(rows))
            _settle_one(conn, b, actual_fn(g), _cl, closing_odds=_co)
            settled += 1
            continue
        t_rows = _time.monotonic()
        rows = _stat_rows(hist_conn, b, where, wargs)
        if not rows:
            # DATE-SHAPE fallback. A 9pm Eastern first pitch is already
            # tomorrow in UTC, so a slate labelled from a UTC clock can sit
            # one day ahead of the date the box score is filed under —
            # measured on a real journal: thirty home-run bets dated 07-27
            # whose players are all logged on 07-26.
            #
            # Narrow on purpose. It applies only when the bet's OWN date has
            # no log for this player at all, and exactly ONE neighbouring
            # date does. If both neighbours have one, the day is ambiguous
            # and the bet stays open — grading against a coin-flip choice of
            # game would put a wrong number in the record, which is worse
            # than an open bet because nothing downstream can tell it from a
            # right one.
            rows, wargs = _neighbour_day_rows(hist_conn, b, where, wargs)
        _add_part(parts, "stat_rows", t_rows)
        if not rows:
            # THE PLAYER IS NOT IN THE FILE. Until 2026-09-14 that left the
            # bet open forever; sixteen Sunday rows and eight college rows
            # sat that way beside complete stat files. `_absent_player_verdict`
            # says which of two things it means — see it for the rule.
            t_absent = _time.monotonic()
            verdict = _absent_player_verdict(hist_conn, b)
            _add_part(parts, "absent", t_absent)
            if b["sport"] in ABSENT_RULE_SPORTS:
                # Which half of the rule, and over how many bets.
                _add_part(parts, f"absent_{b['sport']}", t_absent)
                parts[f"absent_n_{b['sport']}"] = parts.get(f"absent_n_{b['sport']}", 0) + 1
            if verdict == "void":
                conn.execute("UPDATE bets SET status='void', pnl_units=0, "
                             "pnl_dollars=0, why_note=? WHERE id=?",
                             (ABSENT_VOID_NOTE, b["id"]))
                settled += 1
            elif verdict == "zero":
                _settle_one(conn, b, 0.0, None)
                conn.execute("UPDATE bets SET why_note=? WHERE id=?",
                             (ABSENT_ZERO_NOTE, b["id"]))
                settled += 1
            continue
        # Confirm the game FINISHED — do not merely fail to prove it did not.
        # On today's slate that means positive proof; see _too_early_to_grade.
        # The cost is that a bet whose game genuinely finished but never got
        # ingested stays OPEN rather than being graded — visible, honest,
        # and surfaced by the doctor's stuck-bets check, where a wrong grade
        # is invisible and permanent.
        t_early = _time.monotonic()
        early = _too_early_to_grade(hist_conn, where, wargs, rows[0], b["date"])
        _add_part(parts, "too_early", t_early)
        if early:
            continue
        if len(rows) > 1:
            # DOUBLEHEADER day: one stat row per leg (game_id suffix -G2 on
            # the second). A bet that KNOWS its leg grades against that
            # game's line; a legacy bet without one settles only when the
            # outcome is identical either way — and once the day is fully
            # final with the legs still disagreeing, it VOIDS: grading it
            # against a coin-flip choice of game would be invention, and
            # leaving it open forever is a slow leak of phantom exposure.
            picked = _leg_row(rows, b["leg"] if "leg" in b.keys() else None)
            if picked is None:
                def _wins(v):
                    over = (b["side"] or "OVER").upper() != "UNDER"
                    if v == b["line"]:
                        return "push"
                    return (v > b["line"]) == over
                outcomes = {_wins(float(r["value"])) for r in rows}
                if len(outcomes) > 1:
                    # Void needs PROOF the day ended with the legs still
                    # disagreeing; without games rows, keep waiting.
                    if _team_day_final(hist_conn, where, wargs, rows[0]):
                        conn.execute(
                            "UPDATE bets SET status='void', pnl_units=0, "
                            "pnl_dollars=0 WHERE id=?", (b["id"],))
                        settled += 1
                    continue
                picked = rows[0]
            rows = [picked]
        row = rows[0]

        ck = (b["sport"], b["market"])
        if ck not in closes_cache:
            with _grade_part(parts, "closes"):
                closes_cache[ck] = hist_db.closing_odds_by_date(
                    hist_conn, *ck, days=closes_cache["_close_days"].get(ck))
        # `row` is this player's stat line, so its team names the fixture
        # and narrows an NFL week to the one day he played.
        _team = row["team"] if "team" in row.keys() else None
        _dates = close_dates(hist_conn, b, _team)
        _who = normalize_name(b["player"])

        def _snaps():
            # Our own snapshots, read once and only when a close needs them.
            _snapfile.lines_asked = True
            return _snapfile.for_bet(b, _dates)["lines"]
        close, close_line = _close_line_of(b, _dates, _who, closes_cache[ck], _snaps)
        # The closing PRICE, which is the only thing that moves on a
        # fixed-line market.
        #
        # THE HARVESTED CLOSE FIRST, and that is a fix rather than an
        # ordering preference. `close` above is a purchased, dated,
        # book-attributed row that carries `over_odds` and `under_odds`
        # — and this function read its LINE and threw its PRICE away,
        # looking only in our own free snapshots. On 2026-08-27 the
        # droplet held 15,990 harvested `mlb hits` prices and 48,007
        # `total_bases`, every one of them paid for, and not one settled
        # prop bet in the journal carried a closing price. CLV is the
        # measurement that decides whether a model is allowed to keep
        # betting, and for props it was running on whatever the live
        # pulls happened to have caught.
        #
        # Same two rules the snapshot lookup below spells out, because
        # they are properties of the QUESTION and not of the source:
        # THE SIDE MATTERS (an UNDER scored against the OVER's close is
        # measured against the opposite of what it bought), and the LINE
        # IS PART OF THE KEY (a price at a different line is a different
        # bet, and reading one as CLV inverts exactly the cases where the
        # line moved — which is where the information is).
        close_odds = _close_odds_from(close, b["line"], b["side"])
        # The de-vigged close for this side, from the SAME source as the
        # price just taken (audit P1-2; `_bet_clv_matched`).
        close_fair = (_close_fair_from(close, b["line"], b["side"])
                      if close_odds is not None else None)
        if close_odds is None:
            # No harvested price for this side at this line — fall back to
            # our own recorded snapshots, which cost nothing and accrue on
            # every pull that was already paid for.
            _odds_ix = _snapfile.for_bet(b, _dates)["odds"]
            _sides = _snapshot_price_close(_odds_ix, b, _who, _dates)
            close_odds = _sides.get(
                "under" if (b["side"] or "OVER").upper() == "UNDER" else "over")
            close_fair = _close_fair_from(_sides, None, b["side"])
        # Capture the minutes actually played alongside the result, so the
        # journal can answer "did we lose because the rotation read was
        # wrong, or because she shot 3-for-12?" — the one question that
        # separates a pipeline bug from variance.
        actual_minutes = None
        if b["sport"] in ("nba", "wnba", "cbb"):
            m = hist_conn.execute(
                f"SELECT value FROM player_game_logs WHERE {where} "
                f"AND market='min' AND player=? AND game_id=?",
                (*wargs, b["player"], row["game_id"])).fetchone()
            if m:
                actual_minutes = float(m["value"])
            # ZERO MINUTES IS A SCRATCH, NOT A ZERO (NBA readiness, the site
            # audit's follow-up, 2026-09-24). The NBA's box score lists every
            # player on the roster, a scratch included, with 0:00 and a row of
            # zeros — so a player who sat had his over graded LOST and his
            # under WON. The book voids a player who does not play, and so
            # does this journal (Ethan's rule, 2026-09-14: "a scratch is
            # void"); the WNBA's box score leaves him out, which the no-show
            # sweep below already voids. Team markets never reach here.
            if actual_minutes is not None and actual_minutes <= 0:
                conn.execute("UPDATE bets SET status='void', pnl_units=0, pnl_dollars=0 "
                             "WHERE id=?", (b["id"],))
                settled += 1
                continue
        # THE SAME BOOK'S CLOSE, else the best one (engine/closebook; Ethan,
        # 2026-10-04: "yes do it"). The lookups above bank one arbitrary
        # book's quote, or the median of them, beside the best price on the
        # screen — which reads as the market moving toward us when nothing
        # moved. The fair close (`close_fair`) stays the market's, as it was.
        _read = _snapfile.for_bet(b, _dates)
        with _grade_part(parts, "same_book"):
            _px = _same_book_close(_read["samebook"], hist_conn, _open_rows, b, _dates,
                                   stamped=(getattr(_read["lines"], "stamped", ()) or ())
                                   if _snapfile.lines_asked else ())
        if _px is not None:
            close_odds = _px
        _settle_one(conn, b, float(row["value"]), close_line,
                    actual_minutes=actual_minutes, closing_odds=close_odds)
        if close_fair is not None:
            conn.execute("UPDATE bets SET closing_fair=? WHERE id=?",
                         (round(close_fair, 4), b["id"]))
        settled += 1

    # --- Void the no-shows ---------------------------------------------
    # A pick journaled from a projected lineup whose player never took the
    # field has no result and never will — the book voids that bet, and the
    # journal mirrors the book. Strictly gated: only on a day whose slate
    # is FULLY final and ingested (anything less is "not settled yet"), and
    # only when the player has no stat row of any kind that day. Voids
    # carry zero P&L and are excluded from every record aggregate.
    #
    # ONLY FOR BETS WHOSE "player" IS A PLAYER. Two categories put
    # something else in that column and grade somewhere else entirely:
    # predmarket rows carry an exchange TICKER (graded by
    # resolve_predmarket against the exchange's own settlements) and ufc
    # rows carry a fighter no player_game_logs row will ever name (graded
    # by settle_ufc, where a draw/NC is the only legitimate void). Both
    # ride the underlying sport's slate date, so on any fully-final day
    # this sweep saw "no stat row" and voided REAL open positions — found
    # 2026-08-18 when the doctor promised to void 104 live desk tickets
    # as scratched lineup players.
    t_noshow = _time.monotonic()
    NEVER_NOSHOW = GRADED_ELSEWHERE
    day_state: dict = {}
    day_players: dict = {}
    day_teams: dict = {}
    voided = 0
    # A FINAL WITH NO BOX SCORE VOIDED PLAYERS WHO PLAYED (3 December 2026). With ESPN refusing the box, the NBA's
    # finals for 2 December came from BALLDONTLIE without player lines, every game of the day read final, and this
    # sweep voided the props it could not find a line for (Keldon Johnson's rebounds, De'Aaron Fox's steals) as
    # no-shows. Now a player is a no-show only when his team's box score is filed; and the ones voided with no box
    # behind them are reopened here, to be graded when the box lands.
    reopened = reopen_boxless_voids(conn, hist_conn, NEVER_NOSHOW)
    if reopened:
        print(f"  reopened {reopened} prop(s) voided as no-shows with no box score filed for the game")
    # Heal what the unguarded sweep already broke: a voided desk ticket
    # is always wrong (nothing legitimately voids predmarket rows today),
    # so reopen them for the exchange grader. Idempotent, no rows = free.
    # ONLY THE UNEXPLAINED ONES (audit 2026-09-30, A2-2). `settle_predmarket`
    # now voids on purpose — a cancelled market, a contract delisted past
    # its event — and says why in `why_note`. Reopening those too was a
    # void/reopen ping-pong every cycle; a void with a reason stays void.
    cur = conn.execute("UPDATE bets SET status='open' "
                       "WHERE category='predmarket' AND status='void' "
                       "AND why_note IS NULL")
    if cur.rowcount:
        print(f"  reopened {cur.rowcount} desk ticket(s) a no-show sweep "
              f"had wrongly voided — the exchange grades those")
    conn.commit()                       # …and the sweep below reads unlocked
    for b in conn.execute(q, args).fetchall():
        if conn.in_transaction:
            conn.commit()
        # Team-level markets never void via the no-show rule — teams play.
        if b["market"] in GAME_MARKETS or not b["date"]:
            continue
        if b["category"] in NEVER_NOSHOW:
            continue
        if b["sport"] in ABSENT_RULE_SPORTS:
            continue        # graded in the loop by _absent_player_verdict
        key = (b["sport"], b["date"])
        where, wargs = _hist_where(b)
        if key not in day_state:
            r = hist_conn.execute(
                f"SELECT COUNT(*), SUM(CASE WHEN home_score IS NOT NULL "
                f"THEN 1 ELSE 0 END) FROM games WHERE {where}",
                wargs).fetchone()
            day_state[key] = (int(r[0] or 0), int(r[1] or 0))
        tot, fin = day_state[key]
        if not tot or fin < tot:
            continue
        if key not in day_players:
            day_players[key] = {normalize_name(man) for man, _club in _day_men(hist_conn, *key)}
        if normalize_name(b["player"]) in day_players[key]:
            continue            # he played — the normal settle path owns him
        if not _box_filed(hist_conn, b, day_teams, where, wargs):
            continue            # no box score filed for his game yet: a final alone is no word on who played
        conn.execute("UPDATE bets SET status='void', pnl_units=0, pnl_dollars=0 "
                     "WHERE id=?", (b["id"],))
        voided += 1

    conn.commit()
    parts["noshow"] = _time.monotonic() - t_noshow
    # Tag each fresh loss with its measured cause (blowout / short run /
    # variance) while the history rows are at hand — the nightly
    # postmortem narrates these tags instead of guessing at causes.
    with _grade_part(parts, "causes"):
        try:
            from .causes import backfill as _tag_loss_causes
            _tag_loss_causes(conn, hist_conn)
        except Exception:                              # noqa: BLE001
            pass                 # a tagging hiccup must never block settling
    if closes_cache.get("_line_opens") is not None:
        closes_cache["_line_opens"].close()
    if _index is not None and _index.get("cfb_team_reads"):
        parts["absent_team_reads"] = _index["cfb_team_reads"]
    if _index is not None and _index.get(_ABSENT_WHY_KEY):
        # Which link each college prop stopped at, and the rule's reads.
        parts["absent_why_cfb"] = dict(sorted(_index[_ABSENT_WHY_KEY].items()))
        for read, secs in (_index.get(_ABSENT_LAPS_KEY) or {}).items():
            parts[f"absent_cfb_{read}"] = secs
    parts["total"] = _time.monotonic() - t_call
    return settled + voided


@_audited("regrade")
def resettle_mismatches(conn, hist_conn, since: str | None = None) -> list[dict]:
    """Audit every settled stat bet against the CURRENT history rows and
    fix any wrong grade. ``since`` (ISO date) audits only bets whose day
    (`day_expr`) is on or after it: the five-minute settle pass asks about
    the last week, and the daily chores audit the whole journal.

    The premature-settle bug graded bets off partial stat lines from games
    still in progress ("lost" at 0 total bases in the 4th inning). Once the
    real final numbers land, this pass finds every settled bet whose stat
    row now disagrees with the actual it was graded on, re-grades it
    side-aware, restates its P&L and the bankroll, and reports what moved.
    Idempotent — a clean journal is a no-op.

    A basketball or hockey prop graded on the night before because the man sat
    out the bet's own game is voided here (`_sat_out_and_graded`, 28 December
    2026): the settler stopped making that grade, and the ones it had made put
    themselves right on the next pass.

    Team markets are audited too, against the CURRENT games rows. They were
    exempt here for years, on the reasoning that "they only ever settle from
    final scores" — which was an assumption about the parsers, not a
    property of the settler, and the NBA schedule parser broke it by passing
    live in-progress scores into the games table. A total graded UNDER off a
    halftime 97 stayed wrong FOREVER under the exemption, because the very
    pass built to heal partial-data grades refused to look at it.
    """
    from .sources.oddsapi import normalize_name
    fixed = []
    marks = ", ".join("?" for _ in GAME_MARKETS)
    recent, rargs = (f" AND {day_expr()} >= ?", (since,)) if since else ("", ())
    for b in conn.execute(
            f"SELECT * FROM bets WHERE status IN ('won','lost','push') "
            f"AND market IN ({marks}){recent}", (*GAME_MARKETS, *rargs)).fetchall():
        # NEVER OFF A GAME ROW FROM TODAY OR YESTERDAY (audit P0-1). The
        # games table has held live scores (the NBA parser, above), and a
        # settled total re-graded off a halftime number flips back later —
        # a public record oscillating between cycles. A game two days old
        # is final by any feed's clock; before that, leave the grade alone.
        day = (b["game_day"] if "game_day" in b.keys() and b["game_day"]
               else b["date"])
        if str(day or "") >= (datetime.date.today()
                              - datetime.timedelta(days=1)).isoformat():
            continue
        where, wargs = _hist_where(b)
        rows, actual_fn = _game_bet_evidence(hist_conn, b, where, wargs)
        g, _verdict = _pick_dh_game(rows, b, actual_fn)
        if g is None:
            # No final row to audit against — a game mid-play, a dropped
            # postponement, an ambiguous doubleheader. Correcting needs
            # evidence; absence is not it.
            continue
        actual = actual_fn(g)
        if b["actual"] is not None and abs(actual - float(b["actual"])) < 1e-9:
            continue          # graded on the number that stands — correct
        status, pnl_u = _grade_side_aware(b, actual)
        pnl_d = round(pnl_u / b["stake_units"] * b["stake_dollars"], 2) \
            if b["stake_units"] else 0.0
        conn.execute(
            "UPDATE bets SET status=?, actual=?, pnl_units=?, pnl_dollars=? "
            "WHERE id=?", (status, actual, round(pnl_u, 4), pnl_d, b["id"]))
        fixed.append({"date": b["date"], "player": b["player"],
                      "market": b["market"], "was": b["status"], "now": status,
                      "actual": actual})
    for b in conn.execute(
            f"SELECT * FROM bets WHERE status IN ('won','lost','push') "
            f"AND market NOT IN ({marks}){recent}", (*GAME_MARKETS, *rargs)).fetchall():
        where, wargs = _hist_where(b)
        rows = hist_conn.execute(
            f"SELECT value, team, game_id FROM player_game_logs WHERE {where} "
            f"AND market=? AND player=?",
            (*wargs, b["market"], b["player"])).fetchall()
        if not rows:
            target = normalize_name(b["player"])
            rows = _name_rows(hist_conn, where, wargs, b["market"], target)
        if len(rows) > 1:
            # Doubleheader day: a bet that knows its leg re-checks against
            # that game's row; without one, ambiguity stays untouchable.
            picked = _leg_row(rows, b["leg"] if "leg" in b.keys() else None)
            rows = [picked] if picked is not None else rows
        if not rows and _sat_out_and_graded(hist_conn, b, where, wargs):
            conn.execute("UPDATE bets SET status='void', actual=NULL, pnl_units=0, pnl_dollars=0, "
                         "why_note=? WHERE id=?", (SAT_OUT_NOTE, b["id"]))
            fixed.append({"date": b["date"], "player": b["player"], "market": b["market"],
                          "was": b["status"], "now": "void", "actual": None})
            continue
        if len(rows) != 1:
            continue          # missing or ambiguous (doubleheader) — leave it
        if _too_early_to_grade(hist_conn, where, wargs, rows[0], b["date"]):
            continue          # game still running — its numbers aren't evidence
        actual = float(rows[0]["value"])
        if b["actual"] is not None and abs(actual - float(b["actual"])) < 1e-9:
            continue          # graded on the number that stands — correct
        status, pnl_u = _grade_side_aware(b, actual)
        pnl_d = round(pnl_u / b["stake_units"] * b["stake_dollars"], 2) \
            if b["stake_units"] else 0.0
        conn.execute(
            "UPDATE bets SET status=?, actual=?, pnl_units=?, pnl_dollars=? "
            "WHERE id=?", (status, actual, round(pnl_u, 4), pnl_d, b["id"]))
        fixed.append({"date": b["date"], "player": b["player"],
                      "market": b["market"], "was": b["status"], "now": status,
                      "actual": actual})
    if fixed:
        conn.commit()
        recompute_bankroll(conn)
        # A regrade can flip a loss either way: re-run the cause sweep so
        # a new loss gets its tag and a reversed one loses its stale tag.
        try:
            from .causes import backfill as _tag_loss_causes
            _tag_loss_causes(conn, hist_conn)
        except Exception:                          # noqa: BLE001
            pass
    return fixed


@_audited("settle")
def settle(conn, actuals: dict[tuple[str, str], float], sport: str | None = None,
           date: str | None = None, closing: dict[tuple[str, str], float] | None = None) -> int:
    """Grade open bets against actual results. ``actuals`` maps (player, market)
    -> the stat the player posted. Updates each settled bet's P&L and advances
    the bankroll.

    ``closing`` supplies closing lines for CLV; when omitted they're derived
    automatically from the recorded line-move snapshots, so closing-line value
    accrues without any manual bookkeeping."""
    q = "SELECT * FROM bets WHERE status='open'"
    args: list = []
    if sport:
        q += " AND sport=?"; args.append(sport)
    if date:
        q += " AND date=?"; args.append(date)

    from .sources.oddsapi import normalize_name
    open_rows = conn.execute(q, args).fetchall()
    dated: dict = {}
    if closing is None:
        try:
            # DATED snapshots, keyed (player, market, date). The undated map
            # keys on (player, market) alone, which in a sport that plays
            # every night resolves to the last price ever seen for that
            # prop — a July bet could take August's line as its "close".
            # Read for these bets only (_wanted_rows).
            dated = _snapshot_closes({(normalize_name(b["player"]), b["market"]) for b in open_rows
                                      if (b["player"], b["market"]) in actuals})
        except Exception:      # never let CLV bookkeeping block settling
            dated = {}
        closing = {}
    settled = 0
    for b in open_rows:
        key = (b["player"], b["market"])
        if key not in actuals:
            continue
        close = closing.get(key)
        if close is None:
            close = dated.get((normalize_name(b["player"]), b["market"],
                               b["date"]))
        _settle_one(conn, b, float(actuals[key]), close)
        settled += 1
    conn.commit()
    return settled


# --- reporting --------------------------------------------------------------
def _claim_gap(bets) -> dict:
    """Did the board's stated confidence come true, over these bets?

    THE NUMBER THE ERA SECTION IS TITLED AFTER. "Model eras — did the
    re-tune work?" has been answerable only in W-L, ROI and CLV, and all
    three need a season to say anything: a 50-bet era swings ±10 points
    of ROI on variance alone. The claim gap converges far faster, because
    every settled bet contributes a measurement rather than a coin flip
    on the P&L — which is the same asymmetry calibhistory's docstring
    makes about sweeps against the forward record.

    It is also the only number that says whether the model is HONEST as
    opposed to lucky. A board claiming 60% on picks that land 48% is
    wrong about itself by twelve points, and every edge, EV figure and
    Kelly stake is wrong with it, whatever the ROI happens to be doing.

    THE SHIPPED CLAIM, NOT THE RAW ONE. `hit_prob` is what the board
    actually showed after every correction, and what the board showed is
    what the era IS. shapecheck reads raw on purpose — it is fitting a
    correction and must not measure one already applied — but that is a
    different question from "was the page telling the truth".

    Pushes are excluded: a push is not a claim that came true or failed.
    """
    rows = [b for b in bets
            if b["status"] in ("won", "lost") and b["hit_prob"] is not None]
    n = len(rows)
    if not n:
        return {"n": 0, "claimed": None, "landed": None, "gap": None,
                "se": None}
    claimed = sum(float(b["hit_prob"]) for b in rows) / n
    landed = sum(1 for b in rows if b["status"] == "won") / n
    se = math.sqrt(max(landed * (1.0 - landed), 1e-9) / n)
    return {"n": n, "claimed": round(claimed, 4), "landed": round(landed, 4),
            "gap": round(landed - claimed, 4), "se": round(se, 4)}


#: A PRICE NEAR EVEN IS THE MARKET'S OWN LINE (29 December 2026). A book sells one prop at several lines, and the close we
#: keep is its main one. So a pick on an easier rung (rebounds over 5.5 at -210, the main line 7.5) read "+2.0, beat the
#: close" every time, though nothing had moved, and one lost was called a good bet. A line that moves goes both ways, a
#: rung only one: of the 20,756 different props picked since 20 October (Edge, Most Likely, reports), those taken at 46
#: to 54 in a hundred closed 494 our way and 269 against us, and it told: the first won 52.8 where 52.1 was needed, the
#: second 43.1 where 50.9 was. Dearer than that, 9,228 "closed our way" to 326, and those at 62 and over won 65.5 where
#: 68.3 was needed. Cheaper than 46 it turns round, 37 to 95: a harder rung.
MAIN_LINE_CHANCE = (0.46, 0.54)


def _took_the_main_line(b) -> bool:
    """Whether the price a pick was taken at says its line was the market's own. A game's spread and total are always
    the main one here (no other is bought), and a row with no price is not doubted."""
    def _get(k):
        try:
            return b[k]
        except (KeyError, IndexError):
            return None
    chance = None if _get("market") in GAME_MARKETS else implied_breakeven(_get("odds"))
    return chance is None or MAIN_LINE_CHANCE[0] <= round(chance, 4) <= MAIN_LINE_CHANCE[1]


def _line_move(b) -> float | None:
    """How far the market's closing line sits from the one a settled bet took, in line points, positive when that is our
    way (an over wants the line to RISE, an under wants it to fall). None with no close. It says nothing about value:
    a pick at an easier line than the market's own is points ahead of the close the moment it is made (`_bet_clv`)."""
    if b["closing_line"] is None:
        return None
    move = b["closing_line"] - b["line"]
    return move if (b["side"] or "OVER").upper() == "OVER" else -move


def _bet_clv(b) -> float | None:
    """Side-aware closing-line value for one settled bet, in line points (`_line_move`): positive means the market moved
    our way. None when the close is at another line because the pick was: `MAIN_LINE_CHANCE`."""
    move = _line_move(b)
    return None if move and not _took_the_main_line(b) else move


def _harvested_closes(hist_conn, sport: str | None = None) -> dict:
    """``{(sport, market): {(norm_player, date): close}}`` from the harvest.

    One pass per (sport, market) `odds_history` actually holds; the caller
    indexes into it. Never raises — an empty or unreadable history DB
    means no harvested closes, which is the state every fresh clone is in
    and is not an error.

    THE CONNECTION IS REQUIRED, and passing None is a supported answer
    meaning "no harvest available" rather than "go and find one". This
    could perfectly well open `db.DEFAULT_DB` itself, the way half a dozen
    modules here do — and then `repair_closing_odds`, which several tests
    call with the ledger connection alone, would read the box's 168MB of
    ingested history. `run_tests.py` states the doctrine that forbids it
    ("THE SUITE MUST NOT READ THE BOX IT IS RUNNING ON") and sandboxes
    three doors for it; the history DB is a fourth, still open, and this
    is not the change that should be walking through it. Production
    callers pass the connection they already have.
    """
    from . import db as _hist_db
    out: dict = {}
    if hist_conn is None:
        return out
    try:
        pairs = hist_conn.execute(
            "SELECT DISTINCT sport, market FROM odds_history"
            + (" WHERE sport=?" if sport else ""), (sport,) if sport else ()).fetchall()
    except Exception:                                      # noqa: BLE001
        return out
    for row in pairs:
        sport, market = str(row[0] or ""), str(row[1] or "")
        if sport and market:
            try:
                out[(sport, market)] = _hist_db.closing_odds_by_date(
                    hist_conn, sport, market)
            except Exception:                              # noqa: BLE001
                continue
    return out


@_audited("repair_closing_odds")
def _same_book_close(cache: dict, hist_conn, bets, b, dates, stamped=None):
    """The close of the book ``b`` was posted at, else the best close across
    books, or None (engine/closebook). Built once per run over ``bets`` —
    one stream of the snapshot file — and kept in ``cache``. Never raises:
    a close is bookkeeping, and bookkeeping must not stop a settle."""
    try:
        if b["market"] in GAME_MARKETS or not b["player"]:
            return None
        sb = cache.get("_samebook")
        if sb is None:
            from .closebook import SameBookCloses
            # The settle pass's open bets' days (`_close_days`); a repair
            # passes none and reads each market's whole tape.
            sb = SameBookCloses(hist_conn, days=cache.get("_close_days"))
            sb.prepare([dict(r) for r in bets if r["market"] not in GAME_MARKETS])
            cache["_samebook"] = sb
        # The stamped keys settling already loaded, if it did — never a
        # fresh stream of the snapshot file just for this.
        if stamped is None:
            stamped = getattr(cache.get("_snapshots"), "stamped", ()) or ()
        return sb.close_for(dict(b), list(dates or []), stamped)
    except Exception as exc:                                  # noqa: BLE001
        # Named once a run: the bet keeps the older close it already had,
        # which a quiet night also produces, so the miss must say so.
        if not cache.get("_samebook_warned"):
            cache["_samebook_warned"] = True
            print(f"  ⚠️  same-book close skipped, older close kept: {exc}")
        return None


def fill_game_closes(conn, hist_conn, apply: bool = False,
                     sport: str | None = None) -> dict:
    """Give a SETTLED game bet the close the settle would bank today, when
    it has none. Fill-only: a close already banked is never touched.

    A settled bet never settles again, so a market `_game_close` learned to
    close after the bet was graded keeps its hole for good — every run line
    graded before the spread joined `GAME_CLOSE_MARKETS` (2026-10-17), and
    every moneyline or total graded on a night the board's lines were
    unreadable. The game is found as the settle finds it and the close read
    from the same store by the same function, so this and the settle cannot
    disagree. A moneyline fills `closing_odds`; a total or spread fills
    `closing_line`. Returns a census; writes only when ``apply``."""
    out = {"examined": 0, "filled": 0, "no_line": 0, "no_game": 0,
           "by_market": {}, "sample": [], "applied": apply}
    if hist_conn is None:
        return out
    cols = {"moneyline": "closing_odds", "total": "closing_line", "spread": "closing_line"}
    q = ("SELECT * FROM bets WHERE status IN ('won','lost','push') AND market IN "
         "('moneyline','total','spread') AND ((market='moneyline' AND closing_odds IS NULL) "
         "OR (market IN ('total','spread') AND closing_line IS NULL))")
    args: list = []
    if sport:
        q += " AND sport=?"
        args.append(sport)
    cache: dict = {}
    for b in conn.execute(q, args).fetchall():
        if b["sport"] == "ufc":
            continue
        out["examined"] += 1
        where, wargs = _hist_where(b)
        try:
            rows, actual_fn = _game_bet_evidence(hist_conn, b, where, wargs)
            if not rows and b["sport"] == "cfb":
                nrows, nfn = _neighbour_game_evidence(hist_conn, b, where, wargs)
                if nrows:
                    rows, actual_fn = nrows, nfn
            g, _v = _pick_dh_game(rows, b, actual_fn)
        except Exception:                                    # noqa: BLE001
            g = None
        if g is None:
            out["no_game"] += 1
            continue
        cl, co = _game_close(cache, hist_conn, b, g, n_games=len(rows))
        val = co if b["market"] == "moneyline" else cl
        if val is None:
            out["no_line"] += 1
            continue
        out["filled"] += 1
        key = f"{b['sport']} {b['market']}"
        out["by_market"][key] = out["by_market"].get(key, 0) + 1
        if len(out["sample"]) < 8:
            out["sample"].append((b["date"], b["sport"], b["market"], b["player"],
                                  b["line"], val))
        if apply:
            col = cols[b["market"]]
            conn.execute(f"UPDATE bets SET {col}=? WHERE id=? AND {col} IS NULL",
                         (int(val) if col == "closing_odds" else float(val), b["id"]))
    if apply:
        conn.commit()
    lo = cache.get("_line_opens")
    if lo is not None:
        try:
            lo.close()
        except Exception:                                    # noqa: BLE001
            pass
    return out


#: The boards that name no favourite: every league's but the NFL's (step ADT).
SPREAD_SIGN_SPORTS = ("mlb", "nba", "wnba", "nhl", "cbb", "cfb")


def repair_spread_closes(conn, hist_conn, apply: bool = False,
                         sport: str | None = None) -> dict:
    """Re-derive the banked close of every settled spread bet in a league
    whose board names no favourite, from the stored pregame lines, by the
    settle's own function (`_game_close`). Writes only a close that
    differs; dry run unless ``apply``. Returns a census.

    WHY (step ADT, 2026-11-24). crowd.home_spread took the home club for the
    favourite on every board but the NFL's, so a road favourite's line went
    into the store on the other side of zero and each spread bet on its game
    banked a close there: a run line taken at −1.5 "closed" at +1.5, a
    three-run closing-line value. The Record showed baseball's run lines at
    an average of +2.0 and the NBA's picks of the day at −6.0. The store is
    mended once (engine/lineopen.repair_signs, every board build runs it);
    a settled bet never settles again, so its close is re-read here. A close
    already right is left alone, and so is every bet the store has no line
    for."""
    out = {"examined": 0, "changed": 0, "same": 0, "no_line": 0, "no_game": 0,
           "by_sport": {}, "sample": [], "applied": apply}
    if hist_conn is None:
        return out
    sports = [s for s in SPREAD_SIGN_SPORTS if not sport or s == sport]
    if not sports:
        return out
    q = ("SELECT * FROM bets WHERE status IN ('won','lost','push') AND market='spread' "
         f"AND closing_line IS NOT NULL AND sport IN ({','.join('?' * len(sports))})")
    cache: dict = {}
    for b in conn.execute(q, sports).fetchall():
        out["examined"] += 1
        where, wargs = _hist_where(b)
        try:
            rows, actual_fn = _game_bet_evidence(hist_conn, b, where, wargs)
            if not rows and b["sport"] == "cfb":
                nrows, nfn = _neighbour_game_evidence(hist_conn, b, where, wargs)
                if nrows:
                    rows, actual_fn = nrows, nfn
            g, _v = _pick_dh_game(rows, b, actual_fn)
        except Exception:                                    # noqa: BLE001
            g = None
        if g is None:
            out["no_game"] += 1
            continue
        cl, _co = _game_close(cache, hist_conn, b, g, n_games=len(rows))
        if cl is None:
            out["no_line"] += 1
            continue
        if abs(float(cl) - float(b["closing_line"])) < 1e-9:
            out["same"] += 1
            continue
        out["changed"] += 1
        out["by_sport"][b["sport"]] = out["by_sport"].get(b["sport"], 0) + 1
        if len(out["sample"]) < 8:
            out["sample"].append((b["date"], b["sport"], b["player"], b["line"],
                                  b["closing_line"], float(cl)))
        if apply:
            conn.execute("UPDATE bets SET closing_line=? WHERE id=?", (float(cl), b["id"]))
    if apply:
        conn.commit()
    lo = cache.get("_line_opens")
    if lo is not None:
        try:
            lo.close()
        except Exception:                                    # noqa: BLE001
            pass
    return out


def repair_closing_odds(conn, apply: bool = False, hist_conn=None, sport: str | None = None) -> dict:
    """Re-derive every settled bet's banked closing price, side- and
    line-aware, from the harvested closes and the raw snapshots.

    WHY IT IS NEEDED. `closing_odds` is written at settle time, and until
    2026-08-09 the code that wrote it had two faults: it read the OVER
    price whatever side the bet took, and it ignored the line, so a close
    quoted at a different number was banked as if it were the same bet.
    Both are fixed, but a settled bet never settles again — the wrong
    values sit in the column forever, and `performance` reads them for
    the site's CLV figure and the nightly prose.

    `stakecheck --clv` sidesteps this by rebuilding from the snapshots
    every run and ignoring the banked column entirely. That was the right
    call for a report. It is not a fix for the stored data.

    HARVESTED CLOSES FIRST, added 2026-08-27. This read the free
    snapshots alone, so it could only ever recover what our own live
    pulls happened to catch — while `odds_history` held 15,990 purchased
    `mlb hits` closing prices and 48,007 `total_bases`, and every settled
    prop bet in the journal carried no closing price at all. Same
    precedence and the same side/line rules as the settle path, through
    the one helper both call.

    Rows whose correct close cannot be found are set to NULL rather than
    left alone: a value known to have been written by the broken path is
    worse than no value, because nothing downstream can tell it is wrong.

    Returns a summary; writes only when `apply` is true.
    """
    from .sources.oddsapi import normalize_name
    # ONE SPORT AT A TIME when asked (``sport``): the all-sport run held
    # every sport's harvested and snapshot closes at once and the box
    # killed it for memory (1.37 GB, 2026-10-06). Only that sport's bets,
    # its harvested closes and the snapshot rows of its markets are read.
    _markets = None
    if sport:
        _markets = {r[0] for r in conn.execute(
            "SELECT DISTINCT market FROM bets WHERE sport=? AND status IN ('won','lost','push')",
            (sport,)).fetchall()}
    snaps = _snapshot_close_odds(_markets)
    # The harvested closes as well, on the same precedence the settle path
    # uses. Without this the repair can only ever reach what our own free
    # pulls happened to catch, while thousands of PURCHASED closing prices
    # sit unread in `odds_history` — which is the state this found on
    # 2026-08-27 and the reason a settled prop record carried no CLV.
    harvested = _harvested_closes(hist_conn, sport)
    rows = conn.execute(
        "SELECT id, sport, player, market, date, side, line, odds, "
        "closing_odds, ts, lead_min, leg, book, game_day FROM bets "
        "WHERE status IN ('won','lost','push')" + (" AND sport=?" if sport else ""),
        (sport,) if sport else ()
    ).fetchall()
    _sb_cache: dict = {}
    # The snapshot index's stamped keys, as (player, market, date).
    _snap_stamped = {k[:3] for k in getattr(snaps, "stamped", ())}
    fixed = cleared = agreed = filled = kept = 0
    changes: list = []      # filled: had nothing, gains a close
    over_sample: list = []  # OVERWRITTEN: had a value, gets another
    clear_sample: list = [] # cleared: had a value, loses it
    _teams: dict = {}
    for b in rows:
        # The day he played, as settling reads it (`_week_team`, 2026-11-06).
        _team = _week_team(hist_conn, b, _teams)
        _dates = (close_dates(hist_conn, b, _team) if _team else []) or close_dates(hist_conn, b)
        _who = normalize_name(b["player"])
        # The settle path's cut, so the two never disagree: nothing from
        # after the bet's own kickoff, and a stamped snapshot close beats
        # a harvested one nothing proves pre-game (audit P0-2).
        _hc = _pregame_close(
            close_at(harvested.get((b["sport"], b["market"]), {}),
                     _who, _dates), b)
        if _hc is not None and not _close_proven(_hc, b) and any(
                (_who, b["market"], _d) in getattr(snaps, "stamped", ())
                for _d in _dates):
            _hc = None
        want = _close_odds_from(_hc, b["line"], b["side"])
        # The de-vigged close beside the price, same source (audit P1-2).
        want_fair = _close_fair_from(_hc, b["line"], b["side"]) if want is not None else None
        if want is None:
            _ln = round(float(b["line"]), 1) if b["line"] is not None else None
            sides = next(
                (v for v in (snaps.get(_leg_key(snaps, (_who, b["market"], _d, _ln), b))
                             for _d in _dates) if v is not None), None) or {}
            want_fair = _close_fair_from(sides, None, b["side"])
            want = sides.get(
                "under" if (b["side"] or "OVER").upper() == "UNDER" else "over")
            if want is not None and abs(float(want)) < 100:
                want = None        # not a legal American price; see linemoves
        # The same book's close, else the best one — the rule settling
        # banks by (engine/closebook). The fair close is untouched.
        _px = _same_book_close(_sb_cache, hist_conn, rows, b, _dates, _snap_stamped)
        if _px is not None:
            want = _px
        if apply and want is not None and want_fair is not None:
            # Fill-only: a de-vigged close is new evidence beside a price,
            # never a rewrite of one.
            conn.execute("UPDATE bets SET closing_fair=? WHERE id=? AND closing_fair IS NULL",
                         (round(want_fair, 4), b["id"]))
        had = b["closing_odds"]
        if want is None and had is None:
            continue
        if want is None and b["market"] in GAME_CLOSE_MARKETS and b["sport"] != "ufc":
            # A game line's close is banked at settle off the board's game
            # lines (`_game_close`), which this pass does not read. Not
            # finding it here is not evidence against it, so it is kept —
            # and counted apart, because it was not checked (2026-10-15).
            kept += 1
            continue
        if had is not None and want is not None and int(had) == int(want):
            agreed += 1
            continue
        # THREE OUTCOMES, COUNTED APART. The first dry run reported 2065
        # "rewritten" and sampled twelve, and all twelve were (none) ->
        # price — rows that simply had no close and now gain one. That is
        # pure coverage and it is safe. The rows that had a value and get
        # a DIFFERENT one are the only ones where something is being
        # overwritten, and they were invisible in a sample taken from the
        # front of the scan. A dry run that cannot show you the risky
        # subset is not doing the job a dry run exists to do.
        if want is None:
            cleared += 1
            kind = "cleared"
        elif had is None:
            filled += 1
            kind = "filled"
        else:
            fixed += 1
            kind = "overwritten"
        row = (b["date"], b["player"], b["side"], b["market"], b["line"],
               had, want)
        if kind == "overwritten" and len(over_sample) < 12:
            over_sample.append(row)
        elif kind == "cleared" and len(clear_sample) < 6:
            clear_sample.append(row)
        elif kind == "filled" and len(changes) < 6:
            changes.append(row)
        if apply:
            conn.execute("UPDATE bets SET closing_odds=? WHERE id=?",
                         (int(want) if want is not None else None, b["id"]))
    if apply:
        conn.commit()
    return {"settled": len(rows), "agreed": agreed, "overwritten": fixed,
            "filled": filled, "cleared": cleared, "kept": kept,
            "sample": changes, "overwritten_sample": over_sample,
            "cleared_sample": clear_sample, "applied": apply}


def repair_closing_lines(conn, apply: bool = False, hist_conn=None, sport: str | None = None) -> dict:
    """Re-read every settled player prop's closing LINE by the rule the
    settle path reads it by today (`_close_line_of`).

    WHY (2026-11-05). Until today both close readers let an exchange's
    ladder in (`db.close_quote`, `linemoves.closing_lines_by_date`): on the
    public receipts 1,062 of 2,537 settled NBA picks carried a close 3 or
    more away from their own line, Zach Edey's rebounds at 9.5 and 10.5
    "closing" at 19.5. A settled bet never settles again, so those values
    sit in `closing_line` for ever, and the Record page's closing-line value
    and the audits read them.

    Unlike the price repair, a close this pass cannot find is KEPT, not
    cleared: a line was never read off the wrong side or the wrong number,
    so the old value is as likely right as wrong, and losing a right one
    costs coverage for nothing. Only a close found and different is
    rewritten, and a missing one filled. Game lines are left alone (their
    close is banked at settle off the board's game lines). Grades, stakes
    and P&L are never touched.

    One sport at a time when asked (``sport``), for the reason the price
    repair gives (the all-sport run outgrew the box's memory). Returns a
    summary; writes only when `apply` is true."""
    from .sources.oddsapi import normalize_name
    harvested = _harvested_closes(hist_conn, sport)
    rows = conn.execute(
        "SELECT id, sport, player, market, date, side, line, closing_line, ts, lead_min, "
        "leg, book, game_day FROM bets WHERE status IN ('won','lost','push')"
        + (" AND sport=?" if sport else ""), (sport,) if sport else ()).fetchall()
    # Only these bets' snapshot rows, as the settle path reads them (`_wanted_rows`).
    _want = {(normalize_name(b["player"]), b["market"]) for b in rows if b["market"] not in GAME_MARKETS}
    snaps: dict = {}

    def _snaps():
        if "s" not in snaps:
            snaps["s"] = _snapshot_closes(_want)
        return snaps["s"]
    agreed = overwritten = filled = unchecked = game_lines = never = 0
    copied = cleared = 0
    over_sample: list = []
    fill_sample: list = []
    copy_sample: list = []
    why_items: list = []
    copy_items: list = []
    moves: dict = {}
    teams: dict = {}
    for b in rows:
        if b["market"] in GAME_MARKETS:
            game_lines += 1
            continue
        who = normalize_name(b["player"])
        # THE DAY HE PLAYED, as settling reads it (2026-11-06, `_week_team`):
        # an NFL week narrowed to his team's game, the whole week only when
        # no stat line names his team.
        wide = close_dates(hist_conn, b)
        team = _week_team(hist_conn, b, teams)
        dates = (close_dates(hist_conn, b, team) if team else []) or wide
        _close, want = _close_line_of(b, dates, who,
                                      harvested.get((b["sport"], b["market"]), {}), _snaps)
        had = b["closing_line"]
        # A CLOSE THAT WAS ANOTHER PLAYER'S QUOTES (2026-11-06,
        # `linemoves._Copies`): re-read from his own when he has any, and
        # cleared when he has none. Its old value came from the same copy,
        # so keeping it, as an unfound close is kept, would keep the copy.
        was_copy = had is not None and (want is None or abs(float(had) - float(want)) >= 1e-9) \
            and _close_was_copy(_snaps(), b, who, list(dict.fromkeys(list(dates) + list(wide))), had)
        if was_copy:
            if want is None:
                cleared += 1
            else:
                copied += 1
            if len(copy_sample) < 12:
                copy_sample.append((b["date"], b["player"], b["side"], b["market"], b["line"], had, want))
                copy_items.append((b, dates, who, _close))
            if apply:
                conn.execute("UPDATE bets SET closing_line=? WHERE id=?",
                             (None if want is None else float(want), b["id"]))
            continue
        if want is None:
            if had is None:
                never += 1
            else:
                unchecked += 1
            continue
        if had is not None and abs(float(had) - float(want)) < 1e-9:
            agreed += 1
            continue
        row = (b["date"], b["player"], b["side"], b["market"], b["line"], had, want)
        if had is None:
            filled += 1
            if len(fill_sample) < 6:
                fill_sample.append(row)
        else:
            overwritten += 1
            moves.setdefault(b["market"], []).append(abs(float(had) - float(want)))
            if len(over_sample) < 12:
                over_sample.append(row)
                why_items.append((b, dates, who, _close))
        if apply:
            conn.execute("UPDATE bets SET closing_line=? WHERE id=?", (float(want), b["id"]))
    if apply:
        conn.commit()
    # EVERY BET COUNTED (2026-11-06): the summary's lines add up to the
    # bets examined. Game lines are left to the settle's own close, and a
    # prop with no close then and none found now has nothing to compare.
    return {"settled": len(rows), "agreed": agreed, "overwritten": overwritten,
            "filled": filled, "unchecked": unchecked, "game_lines": game_lines,
            "never": never, "copied": copied, "cleared": cleared,
            "overwritten_sample": over_sample,
            "overwritten_why": [] if apply else explain_closes(hist_conn, why_items),
            "copied_sample": copy_sample,
            "copied_why": [] if apply else explain_closes(hist_conn, copy_items),
            "moves": {m: (len(v), statistics.median(v)) for m, v in sorted(moves.items())},
            "sample": fill_sample, "applied": apply}


def explain_closes(hist_conn, items) -> list:
    """WHERE EACH SAMPLED CLOSE CAME FROM (2026-11-06), one line a bet, for
    the person reading a dry run. ``items`` are ``(bet, dates, normalized
    player, harvested close or None)``, as `_close_line_of` read them.

    Ethan's NFL dry run would rewrite 3,844 closes, two week-1 receivers'
    both to 62.0, and a close can only be judged against the books it came
    from. A harvested close names every book's last pre-game quote that day
    (the one priced nearest even is the close, marked *); a snapshot close
    names every book at the day's last pre-game read (the sportsbooks'
    median is the close; an exchange's rungs are listed apart, since they
    count only when no sportsbook quoted). Read-only; never raises."""
    want = {(who, b["market"]) for b, _d, who, close in items if not close}
    books: dict = {}
    if want:
        try:
            from .linemoves import closing_books_by_date
            books = closing_books_by_date(_wanted_rows(_snapshot_stream(want, siblings=True), want,
                                                       siblings=True))
        except Exception:                                      # noqa: BLE001
            books = {}
    out = []
    for b, dates, who, close in items:
        try:
            out.append(_harvest_why(hist_conn, b, who, close) if close
                       else _snapshot_why(books, b, dates, who))
        except Exception as exc:                               # noqa: BLE001
            out.append(f"not readable here ({type(exc).__name__}: {exc})")
    return out


def _px(v) -> str:
    try:
        v = int(v)
    except (TypeError, ValueError):
        return "-"
    return f"{v:+d}" if v else "-"


def _harvest_why(hist_conn, b, who, close) -> str:
    import datetime as _dt
    from . import db as _hist_db
    from .odds import is_exchange
    day = str(close.get("taken_at") or "")[:10]
    nxt = (_dt.date.fromisoformat(day) + _dt.timedelta(days=1)).isoformat()
    q = ("SELECT book, line, over_odds, under_odds, taken_at" + _hist_db._commence_sql(hist_conn)
         + " FROM odds_history WHERE sport=? AND market=? AND player=? AND taken_at >= ? AND taken_at < ?"
         + " ORDER BY taken_at")
    last: dict = {}
    for r in hist_conn.execute(q, (b["sport"], b["market"], who, day, nxt)):
        if _hist_db._in_play(r):
            continue
        last[r["book"]] = r
    if not last:
        return f"harvest {day}: {close.get('book')} {close.get('line')} (its day's other quotes not found by name)"
    quotes = sorted(last.values(), key=lambda r: (is_exchange(r["book"] or ""), str(r["book"])))
    parts = [f"{r['book']} {float(r['line']):g} ({_px(r['over_odds'])}/{_px(r['under_odds'])})"
             + ("*" if r["book"] == close.get("book") else "")
             + (" [exchange]" if is_exchange(r["book"] or "") else "") for r in quotes]
    return f"harvest {day}: " + ", ".join(parts)


def _snapshot_why(books: dict, b, dates, who) -> str:
    import datetime as _dt
    from .odds import is_exchange

    def _at(ts):
        return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def _copies(d):
        # The reads left out as another player's quotes (2026-11-06,
        # `linemoves._Copies`), with the names they were filed under too.
        left = (getattr(books, "left", None) or {}).get((who, b["market"], d)) or []
        return "; ".join(f"{_at(ts)} left out, the same quotes filed under "
                         f"{' and '.join(n.title() for n in names)} too" for ts, names in left[-2:])
    for d in dates:
        hit = books.get(_leg_key(books, (who, b["market"], d), b))
        if not hit:
            gone = _copies(d)
            if gone:
                return f"snapshots: every pre-game read was another player's quotes too ({gone})"
            continue
        ts, quotes = hit
        sb = [f"{bk} {ln:g}" for bk, ln in quotes if not is_exchange(bk)]
        ex = [f"{bk} {ln:g}" for bk, ln in quotes if is_exchange(bk)]
        line = f"snapshots, last pre-game read {_at(ts)}: " + (", ".join(sb) or "no sportsbook")
        line += (f"; exchange, left out: {', '.join(ex)}" if ex and sb else
                 f"; exchange only: {', '.join(ex)}" if ex else "")
        gone = _copies(d)
        return line + (f"; {gone}" if gone else "")
    return "snapshots: this bet's last pre-game read was not found here"


def _bet_price_clv(b) -> float | None:
    """CLV in PROBABILITY POINTS, from the price rather than the line.

    The measurement line-based CLV cannot make. A home-run prop is quoted
    OVER 0.5 and closes at 0.5 — the line is incapable of moving, so its
    CLV is 0 forever and the whole market is invisible to the instrument.
    Those props move on price, and a home-run over taken at +400 that
    closes at +350 was a good bet by exactly the evidence CLV exists to
    give.

    Positive means the market moved TOWARD our side after we bet: the
    closing price is shorter than the one we took, so we got the better
    number. Stated in implied-probability points so it is comparable
    across prices — 2 points at +400 and 2 points at −150 are the same
    amount of having been right, where "50 cents of odds" is not.

    BOTH SIDES since 2026-08-09. This was OVER-only, and the reason given
    was sound at the time: the snapshots recorded the OVER price alone, so
    an under would have had to be scored against ``1 − P(over at close)``,
    which is not the same quantity — the vig means an over and an under at
    one book do not sum to 1, and that 4–5 point hold would swamp a signal
    measured in single points.

    That reason is gone. `linemoves.record_snapshots` never wrote
    `under_odds` at all, which is what made the over the only price
    available; it writes both now, and the settle path banks the price for
    the side the bet actually took. So an under is scored against the
    under's own close, and no 1−p substitution happens anywhere.

    It does not reach backwards. Snapshots taken before that fix hold no
    under price, so historical unders return None here exactly as they
    always did — `repair_closing_odds` will clear rather than invent them.
    """
    try:
        close = b["closing_odds"]
    except (KeyError, IndexError):
        return None                      # pre-migration row
    if close is None or not b["odds"]:
        return None
    from .odds import american_to_prob
    try:
        took = american_to_prob(int(b["odds"]))
        closed = american_to_prob(int(close))
    except (TypeError, ValueError):
        return None
    return closed - took


def _close_fair_from(src, bet_line, side: str | None) -> float | None:
    """The de-vigged close for the bet's side, or None.

    ``src`` is a harvested close (``line``, ``over_odds``, ``under_odds``)
    or a snapshot close (``over``, ``under``). Both prices must be real
    American prices: a one-sided close cannot be de-vigged without an
    assumed hold, and an assumption is not a close. A close at another
    line is another bet (`_close_odds_from`'s rule)."""
    if not src or not hasattr(src, "get"):
        return None
    line = src.get("line")
    if bet_line is not None and line is not None:
        try:
            if round(float(line), 1) != round(float(bet_line), 1):
                return None
        except (TypeError, ValueError):
            return None
    over = src.get("over_odds", src.get("over"))
    under = src.get("under_odds", src.get("under"))
    try:
        over, under = int(float(over)), int(float(under))
    except (TypeError, ValueError):
        return None
    if abs(over) < 100 or abs(under) < 100:
        return None
    from .odds import devig_two_way
    fo, fu = devig_two_way(over, under)
    return fu if (side or "OVER").upper() == "UNDER" else fo


def _bet_clv_matched(b) -> float | None:
    """CLV in probability points, THE FIELD AGAINST THE FIELD (audit P1-2).

    `_bet_price_clv` scores the price we shopped to — the best on the
    screen — against the field's median close, and shopping selects the
    price furthest from the field: a +150 taken where the field sat at
    +130 reads as value with no movement at all. Here the benchmark at
    pick time is the field's de-vigged fair (`fair_consensus`, journaled
    for the over) and at close the field's de-vigged close for the same
    side (`closing_fair`). Positive = the field moved toward our side."""
    def _get(k):
        try:
            return b[k]
        except (KeyError, IndexError):
            return None
    fc, cf = _get("fair_consensus"), _get("closing_fair")
    if fc is None or cf is None:
        return None
    try:
        fc, cf = float(fc), float(cf)
    except (TypeError, ValueError):
        return None
    at_pick = 1.0 - fc if (_get("side") or "OVER").upper() == "UNDER" else fc
    return round(cf - at_pick, 6)


#: A price that moved less than this, in probability, did not move: -110 to -112 is .0045, -110 to -115 is .011.
CLV_STILL = 0.0075


def process_grade(b) -> str | None:
    """Grade the DECISION, not the outcome.

    A won bet that closed worse than we took it got lucky; a lost bet that
    beat the close was a good bet that didn't land. Judging bets by result
    alone is how people talk themselves into bad process — this column is
    the antidote. None when nothing at the close can say.

    The price our own line closed at speaks first (29 December 2026): it is
    the same bet twice, on any rung. The field's fair price where both ends
    have one (`_bet_clv_matched`), else what we were charged. Only without
    either does the line's own move speak, and only on a main line."""
    return _clv_grade(_bet_clv(b), _bet_clv_matched(b), _bet_price_clv(b))


def _clv_grade(clv: float | None, matched: float | None = None, price: float | None = None) -> str | None:
    """`process_grade` of a bet whose three closing values are already worked out."""
    move = matched if matched is not None else price
    if move is not None:
        return "flat" if abs(move) < CLV_STILL else ("good" if move > 0 else "bad")
    if clv is None:
        return None
    if clv > 0:
        return "good"
    return "flat" if clv == 0 else "bad"


#: A slice needs this many bets WITH a captured close before its average
#: CLV is worth acting on. Same order as the miner's MIN_N: below it the
#: confidence band is wider than any signal the number could carry.
CLV_MIN_N = 40


def _clv_leadtime(conn, since: str | None):
    """Both books' lead-time cuts, never fatal to the export."""
    try:
        from .clvboard import leadtime
        return {"main": leadtime(conn, "main", since),
                "likely": leadtime(conn, "likely", since)}
    except Exception:                                        # noqa: BLE001
        return {}


def _clv_board(conn, since: str | None):
    """The scoreboard, or an empty one. Never raises into the export: a
    presentation layer must not be able to stop the record publishing."""
    try:
        from .clvboard import scoreboard
        return scoreboard(conn, since=since)
    except Exception:                                        # noqa: BLE001
        return {"rows": [], "totals": {}, "min_n": CLV_MIN_N}


def clv_coverage(conn, category: str = "main",
                 since: str | None = None) -> dict:
    """How much of the record actually has a closing line — per sport.

    CLV is the fastest-accruing evidence a bettor has: it grades the
    decision the moment the game starts, without waiting for the result.
    That only holds if the closes are real and plentiful, so this reports
    coverage before anything is built on top of it. ``ready`` says a
    sport has cleared ``CLV_MIN_N`` captured closes — the bar for its
    average to mean anything.
    """
    out: dict = {}
    for sp in TRACKED_SPORTS:
        if is_benched(sp):
            continue
        # Windowed with the record: this prints "N of M settled picks
        # have a close", and an M that disagrees with the settled count
        # above it reads as one of the two numbers being wrong.
        q = ("SELECT * FROM bets WHERE status IN ('won','lost','push') "
             "AND category=? AND stake_units > 0 AND sport=?")
        cargs: list = [category, sp]
        if since:
            q += " AND date >= ?"
            cargs.append(since)
        bets = conn.execute(q, cargs).fetchall()
        if not bets:
            continue
        clvs = [c for c in (_bet_clv(b) for b in bets) if c is not None]
        mclvs = [c for c in (_bet_clv_matched(b) for b in bets) if c is not None]
        settled = len(bets)
        # A close stored is a close stored: the average below reads only those on the pick's own line or a main one.
        stored = sum(1 for b in bets if b["closing_line"] is not None)
        out[sp] = {
            "settled": settled,
            "with_close": stored,
            # Field against field (audit P1-2), with its own count.
            "matched_n": len(mclvs),
            "avg_matched_clv": round(sum(mclvs) / len(mclvs), 4) if mclvs else None,
            "coverage": round(stored / settled, 3) if settled else 0.0,
            "avg_clv": round(sum(clvs) / len(clvs), 3) if clvs else None,
            "beat_close": (round(sum(1 for c in clvs if c > 0) / len(clvs), 3)
                           if clvs else None),
            "ready": len(clvs) >= CLV_MIN_N,
        }
    tot = sum(v["settled"] for v in out.values())
    got = sum(v["with_close"] for v in out.values())
    return {"by_sport": out, "settled": tot, "with_close": got,
            "coverage": round(got / tot, 3) if tot else 0.0,
            "min_n": CLV_MIN_N,
            "ready_sports": sorted(s for s, v in out.items() if v["ready"])}


def implied_breakeven(odds) -> float | None:
    """The win rate one American price needs just to break even."""
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if not o:
        return None
    return (100.0 / (o + 100.0)) if o > 0 else (-o / (-o + 100.0))


def _book_breakeven(bets) -> float | None:
    """The average break-even across the prices a book actually took.

    Not a −110 assumption. A book of −200 favourites needs 66.7% and a
    book of +150 dogs needs 40%, and printing 52.4% beside either is a
    statement about a book nobody made.
    """
    rates = [r for r in (implied_breakeven(b["odds"]) for b in bets
                         if b["status"] != "push") if r is not None]
    return (sum(rates) / len(rates)) if rates else None


#: THE BOOK, as one thing. Ethan, 2026-08-13: "Combine our paper record
#: and normal money record. Combined all won and loss picks and continue
#: on recording how we usually do."
#:
#: This is the right unit of account and it always was, because paper mode
#: never changed a pick. `log_recommendations` does
#: `category = "paper" if paper else "main"` and touches nothing else —
#: same model, same projections, same gates, same pick_side, same
#: settlement. The two categories are one strategy either side of a
#: bookkeeping switch, so measuring them apart split one sample into two
#: underpowered halves and invited exactly the reading Ethan drew off it.
#:
#: WHAT STAYS SEPARATE, AND WHY IT HAS TO. Paper rows staked zero DOLLARS.
#: Their units are real (stakes are kept as sized, which is the whole
#: point of the book), so unit ROI pools honestly. Dollars do not: pooling
#: them would put money through the bankroll that was never at risk. Every
#: dollar figure below therefore stays real-money-only, and the payload
#: says which is which rather than leaving the reader to assume.
#: THE HEADLINE RECORD'S BOOKS — every category that is real money.
#:
#: `likely_live` joined on 2026-09-21. Ethan: "I wanna raise stake and
#: put real money on the most likely paper bets and add all that to the
#: record". It had been staking real dollars since 2026-09-19 and
#: sitting outside the number those dollars moved, which made the
#: headline a record of SOME of the money — and a money record that
#: leaves money out is the one thing this page exists not to be.
#:
#: `likely` is NOT here and must not join it. Those rows are paper: they
#: were never staked, and counting a bet nobody placed would overstate
#: the record in the direction that flatters it. The line is the money,
#: not the book.
#:
#: Written as a literal rather than `LIKELY_LIVE_CATEGORY`, which is
#: defined fifteen hundred lines below this. A test pins the two
#: together so they cannot drift apart.
BOOK = ("main", "paper", "likely_live")
#: THE ONE MOST LIKELY BOARD'S JOURNAL (engine/likelyboard): every pick the
#: board posts, at the tier it went up at, on paper.
BOARD_CATEGORY = "board"

#: The rows journaled at a nominal stake with no dollars behind them —
#: the paper book, the Most Likely list where it is not staked, and the
#: one board's own picks (all on paper). `performance` counts them as
#: `paper_bets`, so a record that pools them can say how much of itself
#: was ever at risk (moneySplitHTML).
PAPER_BOOKS = ("paper", "likely", BOARD_CATEGORY)


def books_sql(cats, table: str = "bets") -> tuple[str, list]:
    """``(sql, args)`` selecting the rows of ``cats``, a tuple of books.

    WITH THE BOARD, EACH PICK ONCE (Ethan, 2026-10-02: "it feels like all
    these numbers are not adding up and we are not telling the truth").
    Since 2026-09-26 the Most Likely picks a reader sees are the one
    board's, journaled under `board`; the headline counted `likely` and
    `likely_live` only, so every board pick that was not also at the top
    of the old list (the matchup picks, the touchdown scenarios, the rest
    of the tiers) was in no headline at all, and the Record led with a
    number the board's own losses never reached.

    The board carries the Most Likely book's picks too, so adding it
    plainly would count those twice. A board row is therefore counted
    only when the Most Likely book holds no staked row for the same pick
    (sport, settle key, player, market — the key both books dedupe on —
    and side, so the other side of a market is still its own pick); when
    it does, that row stands for the pick, at its own stake. The rule
    only applies when the tuple carries both; the board on its own is
    every board row.
    """
    cats = tuple(cats)
    plain = [c for c in cats if c not in (BOARD_CATEGORY, REPORT_OWN)]
    parts, args = [], []
    if plain:
        parts.append(f"{table}.category IN ({','.join('?' * len(plain))})")
        args += plain
    if REPORT_OWN in cats:
        # A report's pick that no headline book holds at a stake (REPORT_OWN): the same key as the board's below.
        parts.append(
            f"({table}.category=? AND NOT EXISTS (SELECT 1 FROM bets t "
            f"WHERE t.sport={table}.sport AND t.date={table}.date "
            f"AND t.player={table}.player AND t.market={table}.market "
            f"AND UPPER(COALESCE(t.side,''))=UPPER(COALESCE({table}.side,'')) "
            f"AND t.category IN ({','.join('?' * len(POOLED_BOOKS))}) "
            f"AND t.stake_units > 0))")
        args += [REPORT_CATEGORY, *POOLED_BOOKS]
    if BOARD_CATEGORY in cats:
        twins = [c for c in LIKELY_BOOKS if c in cats]
        if twins:
            parts.append(
                f"({table}.category=? AND NOT EXISTS (SELECT 1 FROM bets t "
                f"WHERE t.sport={table}.sport AND t.date={table}.date "
                f"AND t.player={table}.player AND t.market={table}.market "
                f"AND UPPER(COALESCE(t.side,''))=UPPER(COALESCE({table}.side,'')) "
                f"AND t.category IN ({','.join('?' * len(twins))}) "
                f"AND t.stake_units > 0))")
            args += [BOARD_CATEGORY, *twins]
        else:
            parts.append(f"{table}.category=?")
            args.append(BOARD_CATEGORY)
    if not parts:
        return "0", []
    return "(" + " OR ".join(parts) + ")", args


#: LEAGUES BENCHED FROM THE RECORD, and the book their rows go to.
#:
#: Ethan, 2026-09-21: *"Stop recording WNBA on the record and make it
#: paper till we make the model better and remove wnba from the record
#: so it's not hurting us."*
#:
#: PAPER IS NOT WHAT HE WANTED, and that is the whole reason this exists.
#: `paper_mode` is one global switch, not a per-league one — and `BOOK`
#: above is ("main", "paper"), because on 2026-08-13 they asked for the two
#: to be combined: "Combine our paper record and normal money record."
#: So filing a league as paper stops the DOLLARS and leaves every unit,
#: win, loss and ROI point of it sitting in the headline. It would not
#: have removed WNBA from the number it was hurting.
#:
#: A benched league goes to a category OUTSIDE `BOOK`, which is what
#: takes it out of `performance` — and it is still shown, under its own
#: heading in `SHADOW_SECTIONS`, because a league that silently
#: disappears from a record page is the misleading kind of quiet this
#: project keeps having to fix. Its picks are still made, still
#: journaled, still graded: the bench is where we find out whether the
#: model got better.
#:
#: REVERSIBLE BY EMPTYING THE TUPLE. Nothing else has to move.
BENCH_CATEGORY = "benched"
BENCHED_SPORTS = ("wnba",)


@_audited("bench")
def bench_existing(conn) -> dict:
    """Move every benched league's Edge rows out of the headline book.

    ``{sport: moved}`` — idempotent, so running it twice moves nothing
    the second time.

    A SWEEP RATHER THAN A ONE-OFF COMMAND, for the reason
    `seal_forecasts` is one: a manual step is a step that gets run on one
    machine and forgotten on the next. This is called from the migration
    path, so any ledger that opens is already benched.

    THE SEALED FORECAST LOG IS NOT TOUCHED AND DOES NOT BREAK. It keeps
    its own copy of `category` and `verify_forecast_log` recomputes from
    that copy, so the chain stays green; `seal_forecasts` joins on
    `bet_id` and will not re-seal a row it has already sealed. What the
    log records is what was CLAIMED at the time — that these were
    main-book picks — which remains true and is the whole point of it.
    This table records what was decided afterwards. The two answer
    different questions and are supposed to be able to differ.

    OPEN ROWS MOVE TOO. A bet still running on a benched league would
    otherwise settle into the headline days after the league left it.
    """
    moved: dict = {}
    for sport in BENCHED_SPORTS:
        marks = ",".join("?" * len(BOOK))
        # LOOK BEFORE TAKING THE LOCK (the box, 2026-10-06: "benched leagues
        # not applied (OperationalError: database is locked)" every hour in
        # live_build). Once a league is benched there is nothing left to
        # move, but an UPDATE still asks for the write lock and loses it to
        # the settler. A read never waits in WAL mode, so the sweep only
        # writes when it has work.
        if not conn.execute(f"SELECT 1 FROM bets WHERE sport=? AND category IN ({marks}) LIMIT 1",
                            (sport, *BOOK)).fetchone():
            continue
        cur = conn.execute(
            f"UPDATE bets SET category=?, stake_dollars=0.0 "
            f"WHERE sport=? AND category IN ({marks})",
            (BENCH_CATEGORY, sport, *BOOK))
        if cur.rowcount:
            moved[sport] = cur.rowcount
    if moved:
        conn.commit()
    return moved


#: The markets "our number against the line" leaves out: a yes-or-no market's
#: number is a chance, not a count, and a home run's line sits at half of one.
NUMBER_SKIP_MARKETS = frozenset(LONGSHOT_MARKETS) | {"anytime_goal", "first_goal", "first_basket", "first_td"}
#: A market is listed on its own once this many of its picks have finished.
NUMBER_MARKET_MIN = 20


def number_vs_line(conn, sport: str | None = None, since: str | None = None) -> dict:
    """OUR NUMBER AGAINST THE LINE (2026-11-16; Ethan: "see if the data we were
    giving them were correct or not"). Over every finished player pick with
    our projection, its line and what he did — each pick once, whichever books
    hold it — how often our number was nearer what happened than the book's
    line, how often the line was, and how often they were level:
    {"picks", "closer", "farther", "level", "by_market": {market: [closer, picks]}}
    (a market listed once NUMBER_MARKET_MIN of its picks have finished). Less
    the bench, as every figure on the page is.

    AND HOW FAR OUR NUMBER RAN, ONE WAY OR THE OTHER (step AIN, 27 November
    2026). Nearer or farther says nothing of a number that runs low every
    night: the NBA's report picks hit their rebound and assist overs more often
    than we said (67% and 70%, where we said 62% and 60%) and their unders far
    less (rebounds-and-assists unders 8 of 24, where we said 56%), which is what
    a projection set too low does. ``gap_by_market``: {market: {"games", "gap",
    "over", "under"}}, each player's game in a market once (whatever its line
    or side, in whichever books), ``gap`` the average of what happened less our
    number (above zero, ours ran low), ``over`` and ``under`` the share of games
    above and below it. A measurement: nothing reads it to move a number.

    BY THE SIDE WE PICKED (the step after AIN). A number that runs low overall can be the picks and not the number:
    an over is picked where ours sits above the line, so its misses lean one way and an under's the other.
    ``gap_by_side``: {market: {"over": {"games", "gap"}, "under": {...}}} over the games picked on one side only
    (a game picked both ways, at two lines, is in neither), for each market ``gap_by_market`` lists."""
    q = ("SELECT sport, date, player, market, UPPER(COALESCE(side, '')), line, COALESCE(leg, 1), projection, actual "
         "FROM bets WHERE status IN ('won', 'lost', 'push') AND projection IS NOT NULL AND line IS NOT NULL "
         "AND actual IS NOT NULL AND player IS NOT NULL AND player != '' "
         f"AND market NOT IN ({','.join('?' * len(GAME_MARKETS))}) "
         f"AND COALESCE(category, 'main') NOT IN ({','.join('?' * len(GRADED_ELSEWHERE))})")
    args: list = [*GAME_MARKETS, *GRADED_ELSEWHERE]
    if sport:
        q += " AND LOWER(sport) = ?"
        args.append(str(sport).lower())
    else:
        tail, extra = off_record_sql()
        q += tail
        args += list(extra)
    if since:
        q += " AND date >= ?"
        args.append(since)
    seen: set = set()
    once: set = set()
    out = {"picks": 0, "closer": 0, "farther": 0, "level": 0, "by_market": {}, "gap_by_market": {}}
    markets: dict = {}
    gaps: dict = {}             # market -> [games, sum of (what happened - ours), games above ours, games below]
    sides: dict = {}            # game -> [the sides picked, its miss]
    for sp, day, player, market, side, line, leg, proj, actual in conn.execute(q, args).fetchall():
        if str(market or "") in NUMBER_SKIP_MARKETS:
            continue
        game = (str(sp).lower(), day, player, market, leg)
        if side in ("OVER", "UNDER"):
            sides.setdefault(game, [set(), None])[0].add(side)
        if game not in once:
            try:
                miss = float(actual) - float(proj)
            except (TypeError, ValueError):
                miss = None
            if miss is not None:
                once.add(game)
                if game in sides:
                    sides[game][1] = miss
                g = gaps.setdefault(str(market), [0, 0.0, 0, 0])
                g[0] += 1
                g[1] += miss
                g[2] += miss > 0
                g[3] += miss < 0
        k = (str(sp).lower(), day, player, market, side, line, leg)
        if k in seen:
            continue
        seen.add(k)
        try:
            ours, theirs = abs(float(actual) - float(proj)), abs(float(actual) - float(line))
        except (TypeError, ValueError):
            continue
        out["picks"] += 1
        m = markets.setdefault(str(market), [0, 0])
        m[1] += 1
        if ours < theirs:
            out["closer"] += 1
            m[0] += 1
        elif ours > theirs:
            out["farther"] += 1
        else:
            out["level"] += 1
    out["by_market"] = {k: v for k, v in sorted(markets.items(), key=lambda kv: -kv[1][1])
                        if v[1] >= NUMBER_MARKET_MIN}
    out["gap_by_market"] = {k: {"games": v[0], "gap": round(v[1] / v[0], 2), "over": round(v[2] / v[0], 3),
                                "under": round(v[3] / v[0], 3)}
                            for k, v in sorted(gaps.items(), key=lambda kv: -kv[1][0]) if v[0] >= NUMBER_MARKET_MIN}
    by_side: dict = {}
    for (_sp, _day, _player, market, _leg), (picked, miss) in sides.items():
        if miss is None or len(picked) != 1 or str(market) not in out["gap_by_market"]:
            continue
        b = by_side.setdefault(str(market), {}).setdefault(next(iter(picked)).lower(), [0, 0.0])
        b[0] += 1
        b[1] += miss
    out["gap_by_side"] = {k: {sd: {"games": n, "gap": round(t / n, 2)} for sd, (n, t) in sorted(v.items())}
                          for k, v in by_side.items()}
    return out


def off_record_sql(column: str = "sport") -> tuple[str, tuple]:
    """The SQL tail that keeps a benched league out of a pooled figure.

    ``(" AND LOWER(sport) NOT IN (?)", ("wnba",))``, or ``("", ())`` when
    nothing is benched — so a query it is appended to is byte-identical
    to what it was before any of this existed.

    ONE FRAGMENT, APPENDED TO THE WINDOW EVERY POOLED REPORT ALREADY
    BUILDS. The Record page's sections are eight functions with two to
    five queries each, and threading a filter through some of them and
    not the rest is how a page ends up showing one set of leagues in its
    totals and another in its rows — which is the failure
    `likely_report`'s own comment warns about, four hundred lines down.

    READ-SIDE ON PURPOSE. The Edge book takes the bench by MOVING its
    rows, which is also what zeroes their dollars. No other book is
    re-categorised, because `potd` is the key the day-lock, the relock
    and the live tracker all query by, `longshot_watch` is written by a
    promotion scan that reads `longshot`, and the settler routes on
    `GRADED_ELSEWHERE`. Renaming those would not bench a league; it
    would break the machinery that grades it — and the bench is only
    worth anything if the picks keep being graded.

    It is also why this covers rows placed BEFORE the bench with no
    migration at all: the filter is on the league, never on what a row
    happens to be filed as.
    """
    if not BENCHED_SPORTS:
        return "", ()
    marks = ",".join("?" * len(BENCHED_SPORTS))
    return (f" AND LOWER({column}) NOT IN ({marks})",
            tuple(sp.lower() for sp in BENCHED_SPORTS))


def is_benched(sport) -> bool:
    """Is this league's record benched — picks made, no money, not in the
    headline?"""
    return str(sport or "").lower() in BENCHED_SPORTS


#: EDGE PROPS STILL PICKED, JOURNALED AND GRADED, BUT ON PAPER — no dollars.
#: `(sport, side)`. Ethan, 2026-09-29, shown MLB edge overs losing 26
#: units over the summer (hits overs 89-110, strikeout overs 18-32):
#: "keep the bets but make it paper". Player props only; a game bet is
#: journaled with side OVER whatever it is and is not what lost.
PAPER_PROP_SIDES = {("mlb", "OVER")}

#: A NEW LEAGUE STARTS ON PAPER. Every Edge row it makes — props and game
#: bets — is journaled, sized and graded like any other, under `paper`, so
#: its record exists before a dollar does. Hockey joined 2026-10-03 with a
#: model nothing has graded yet; it leaves this tuple when its paper
#: record earns it, and nothing else has to move.
PAPER_SPORTS = ("nhl",)


def edge_price_book(category: str, odds) -> str:
    """An Edge pick past the stake rule's price cap (engine/stakeplan
    EDGE_MAX_ODDS, +130) journals on paper: posted, graded and tracked, no
    dollars. The record's long prices hit 37.6% where the price said 41.1%.
    The staked record reads the cap itself (stakeplan.replay), so these rows
    carry no units there either; stake_units stays as sized, like every
    paper row, so the paper book can say what they would have returned."""
    if category == "main":
        from . import stakeplan as _stakeplan
        if _stakeplan.priced_out("edge", odds):
            return "paper"
    return category


def market_book(conn, category: str, sport, market) -> str:
    """A BENCHED MARKET'S EDGE PICK JOURNALS ON PAPER (engine/stakeplan
    MARKET_BENCH; Ethan, 2026-11-18: "bench and learn"): posted, graded and
    tracked, no dollars, until its record since the bench lifts it. The
    staked record reads the bench itself (stakeplan.replay); stake_units
    stays as sized, like every paper row."""
    if category == "main":
        from . import stakeplan as _stakeplan
        if _stakeplan.market_benched(sport, market, _plan=stake_plan(conn)):
            return "paper"
    return category


def shared_book(conn, category: str, sport, r: dict, likely: set) -> str:
    """AN EDGE PICK ON A SIDE MOST LIKELY ALSO TOOK JOURNALS ON PAPER (engine/stakeplan SHARED_BENCH, step AJG):
    the same player, market and side as one of the build's Most Likely picks, in a league the bench names. Posted,
    graded and tracked, no dollars, until its record since the bench lifts it; stake_units stays as sized, like
    every paper row. The staked record reads the bench itself (stakeplan.replay)."""
    if category == "main" and likely:
        from . import stakeplan as _stakeplan
        k = _stakeplan.pick_key(r)
        if k is not None and k in likely and _stakeplan.shared_benched(sport, _plan=stake_plan(conn)):
            return "paper"
    return category


def prop_book(category: str, sport, side) -> str:
    """The book one Edge PROP row goes to: `category` (from `book_for`),
    moved to paper when its sport and side are in PAPER_PROP_SIDES."""
    if category == "main" and (str(sport or "").lower(),
                               str(side or "OVER").upper()) in PAPER_PROP_SIDES:
        return "paper"
    return category


def book_for(sport, paper: bool) -> str:
    """The category a fresh Edge-book row belongs to.

    ONE ANSWER FOR EVERY WRITER. `log_recommendations` files props and
    game bets through two separate inserts, and a bench honoured by one
    of them is not a bench — the same shape as `game_day`, which eight
    inserts of eleven forgot.
    """
    if is_benched(sport):
        return BENCH_CATEGORY
    if str(sport or "").lower() in PAPER_SPORTS:
        return "paper"
    return "paper" if paper else "main"


#: The one shape an ``only_ids`` table name may take: a temp table the
#: caller filled with the bet ids to keep (engine/stakeplan's staked picks).
_ONLY_IDS_RE = re.compile(r"^(temp\.)?[a-z_][a-z0-9_]*$")


def _only_ids_sql(only_ids: str | None) -> str:
    """" AND id IN (SELECT id FROM <table>)", or "" with no table."""
    if not only_ids:
        return ""
    if not _ONLY_IDS_RE.match(str(only_ids)):
        raise ValueError(f"not a table name: {only_ids!r}")
    return f" AND id IN (SELECT id FROM {only_ids})"


def _said(bets) -> float | None:
    """The mean chance journaled (``hit_prob``) on the decided bets, four places, or None."""
    ps = []
    for b in bets:
        try:
            if b["status"] in ("won", "lost") and b["hit_prob"] is not None:
                ps.append(float(b["hit_prob"]))
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return round(sum(ps) / len(ps), 4) if ps else None


#: ASK THE RECORD (the December audit's idea 12, docs/IDEAS.md; the brief's own example: "How do our NBA rebound
#: unders do on back-to-backs?"). The splits Ask may ask for, each a fixed bucket of a settled pick read off a column
#: the journal keeps: no question writes SQL. `rest` reads `rest_days` (the days since the team's last game, so 1 is
#: the second night of a back-to-back; the basketball and hockey builds journal it), `price` the price taken, `side`
#: and `book` themselves.
RECORD_SPLITS = ("rest", "side", "price", "book")
#: Each split's buckets in the order an answer lists them.
SPLIT_ORDER = {
    "rest": ("second night of a back-to-back", "one day off", "two or more days off", "rest not recorded"),
    "side": ("overs", "unders", "game-line sides"),
    "price": ("-200 or shorter", "-199 to -150", "-149 to -101", "even money or longer"),
}
#: Under this many decided picks a bucket's numbers are said to be thin.
SPLIT_THIN = 30


def split_bucket(split: str, row) -> str:
    """The bucket a settled pick falls in for ``split`` (RECORD_SPLITS)."""
    def get(k):
        try:
            return row[k]
        except (KeyError, IndexError):
            return None
    if split == "rest":
        d = get("rest_days")
        if d is None:
            return "rest not recorded"
        d = int(d)
        return "second night of a back-to-back" if d <= 1 else "one day off" if d == 2 else "two or more days off"
    if split == "side":
        s = str(get("side") or "").upper()
        return "overs" if s == "OVER" else "unders" if s == "UNDER" else "game-line sides"
    if split == "price":
        try:
            o = float(get("odds"))
        except (TypeError, ValueError):
            return "no price"
        return ("-200 or shorter" if o <= -200 else "-199 to -150" if o <= -150 else "-149 to -101" if o < -100
                else "even money or longer")
    if split == "book":
        return str(get("book") or "no book")
    raise ValueError(f"no split {split!r}")


def record_split(conn, split: str, sport: str | None = None, market: str | tuple | None = None,
                 side: str | None = None,
                 since: str | None = None, category: str | tuple[str, ...] | None = None) -> dict:
    """The record's settled picks cut by ``split`` (RECORD_SPLITS), each bucket in the Record's own terms: W-L, units,
    return, the hit rate, what we said and what the price said. Read as `performance` reads its book: the record's
    books (the headline's, POOLED_BOOKS, unless ``category`` names others), staked rows only, a benched league out
    unless it is named, and ``since`` the record's epoch by default. ``market`` and ``side`` narrow it first."""
    if split not in RECORD_SPLITS:
        raise ValueError(f"no split {split!r}")
    cats = POOLED_BOOKS if category is None else ((category,) if isinstance(category, str) else tuple(category))
    books, bargs = books_sql(cats)
    q = (f"SELECT * FROM bets WHERE status IN ('won','lost','push') AND {books} AND stake_units > 0")
    args: list = list(bargs)
    if sport:
        q += " AND sport=?"; args.append(sport)
    else:
        ex = tuple(str(x).lower() for x in BENCHED_SPORTS)
        if ex:
            q += f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"; args += list(ex)
    if market:
        keys = (market,) if isinstance(market, str) else tuple(market)
        q += f" AND market IN ({','.join('?' * len(keys))})"; args += list(keys)
    if side:
        q += " AND UPPER(side)=?"; args.append(str(side).upper())
    q += " AND date >= ?"; args.append(min(since or RECORD_EPOCH, RECORD_EPOCH))
    if since and since > RECORD_EPOCH:              # a narrower window goes by the day of the game (`settled_page`)
        q += f" AND {day_expr()} >= ?"; args.append(since)
    acc: dict = {}
    for r in conn.execute(q, args).fetchall():
        b = acc.setdefault(split_bucket(split, r), {"w": 0, "l": 0, "p": 0, "u": 0.0, "s": 0.0, "be": [], "said": []})
        st = r["status"]
        b["w" if st == "won" else "l" if st == "lost" else "p"] += 1
        b["u"] += float(r["pnl_units"] or 0.0)
        if st != "push":
            b["s"] += float(r["stake_units"] or 0.0)
            x = implied_breakeven(r["odds"])
            if x is not None:
                b["be"].append(x)
            if r["hit_prob"] is not None:
                b["said"].append(float(r["hit_prob"]))
    order = SPLIT_ORDER.get(split, ())
    out = []
    for name in sorted(acc, key=lambda k: (order.index(k) if k in order else len(order), -sum(
            acc[k][x] for x in "wlp"), k)):
        b = acc[name]
        dec = b["w"] + b["l"]
        out.append({"bucket": name, "wins": b["w"], "losses": b["l"], "pushes": b["p"],
                    "net_units": round(b["u"], 2), "roi": round(b["u"] / b["s"], 4) if b["s"] else None,
                    "win_rate": round(b["w"] / dec, 4) if dec else None,
                    "said": round(sum(b["said"]) / len(b["said"]), 4) if b["said"] else None,
                    "breakeven": round(sum(b["be"]) / len(b["be"]), 4) if b["be"] else None,
                    "thin": dec < SPLIT_THIN})
    return {"split": split, "sport": sport or "all",
            "market": market if market is None or isinstance(market, str) else list(market),
            "side": (side or "").lower() or None,
            "since": since or RECORD_EPOCH, "settled": sum(x["wins"] + x["losses"] + x["pushes"] for x in out),
            "buckets": out}


#: The columns `performance` and what it calls read, and no others: it runs about ninety times an export, over up to
#: every settled bet, and SQLite hands back each column of each row it is asked for (59 of them for a bet).
PERFORMANCE_COLUMNS = (
    "id", "date", "status", "side", "line", "odds", "book", "grade", "market", "category", "hit_prob", "stake_units",
    "pnl_units", "pnl_dollars", "closing_line", "closing_odds", "closing_fair", "fair_consensus")


def performance(conn, sport: str | None = None,
                category: str | tuple[str, ...] = BOOK,
                since: str | None = None,
                exclude_sports: tuple[str, ...] | None = None,
                only_ids: str | None = None) -> dict:
    # ``only_ids`` names a table of bet ids to keep — the picks the stake
    # rule staked (engine/stakeplan) — so the staked record is this same
    # arithmetic over a subset, every field of it, not a second copy.
    # ``stake_units > 0`` everywhere below: rows staked at zero were never
    # bets (an old grading bug shipped picks the vig had already eaten).
    # Counting them would inflate the W-L column with wagers nobody could
    # have won a unit on. They're reported separately as ``unstaked``.
    cats = (category,) if isinstance(category, str) else tuple(category)
    books, bargs = books_sql(cats)
    # A journal from before one of the columns is read as it was: without it.
    have = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    cols = ", ".join(c for c in PERFORMANCE_COLUMNS if c in have)
    q = (f"SELECT {cols} FROM bets WHERE status IN ('won','lost','push') "
         f"AND {books} AND stake_units > 0")
    args: list = list(bargs)
    if sport:
        q += " AND sport=?"; args.append(sport)
    # A BENCHED LEAGUE LEAVES EVERY POOLED FIGURE, and it is the DEFAULT
    # here rather than an argument each caller remembers to pass. This
    # function is the arithmetic under a dozen Record-page sections, and
    # "an option the callers opt into" is the same shape as `game_day`,
    # which eight inserts of eleven forgot. Ethan, 2026-09-21: "I don't
    # want wnba Past bet or new bet on the record page." See
    # `off_record_sql` for why the bench is read-side.
    #
    # A SCOPED READ IS NEVER FILTERED. `sport="wnba"` is somebody asking
    # for the bench by name — at the terminal, or from `homecheck.py
    # record` — and that is the only way anyone finds out whether the
    # model got better. Pass `exclude_sports=()` for the true unfiltered
    # total; `None` means "the benched leagues", read live, so emptying
    # that tuple puts a league back without restarting anything.
    ex = () if sport else tuple(
        str(x).lower() for x in
        (BENCHED_SPORTS if exclude_sports is None else exclude_sports))
    exq = (f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"
           if ex else "")
    q += exq; args += list(ex)
    # `date >= ?` across mixed date formats, which needs stating exactly
    # because the obvious summary of it is wrong. NFL journals week
    # labels ("2026-W1") and everything else journals ISO days, and a
    # string comparison sorts them by their YEAR prefix first — so
    # "2024-W05" lands correctly BELOW a 2026 epoch, while "2026-W1" lands
    # above every day in its own year because "W" sorts above any digit.
    #
    # That is the right answer at the year level and the safe direction
    # inside the epoch's own year: a week from the current season is
    # included rather than silently dropped. (The remaining edge is a
    # January week of a season that started the previous autumn, which is
    # counted in with its season. For a display window that is the side to
    # err on.) An earlier draft of this comment claimed week labels always
    # sort above any ISO date; they do not, and a 2024 test caught it.
    if since:
        q += " AND date >= ?"; args.append(since)
    q += _only_ids_sql(only_ids)
    bets = conn.execute(q, args).fetchall()

    uq = (f"SELECT COUNT(*) FROM bets WHERE status IN ('won','lost','push') "
          f"AND {books} "
          f"AND (stake_units IS NULL OR stake_units <= 0)")
    uargs: list = list(bargs)
    if sport:
        uq += " AND sport=?"; uargs.append(sport)
    uq += exq; uargs += list(ex)
    if since:
        uq += " AND date >= ?"; uargs.append(since)
    unstaked = conn.execute(uq, uargs).fetchone()[0]

    wins = sum(1 for b in bets if b["status"] == "won")
    losses = sum(1 for b in bets if b["status"] == "lost")
    pushes = sum(1 for b in bets if b["status"] == "push")
    graded = wins + losses
    staked_u = sum(b["stake_units"] for b in bets if b["status"] != "push")
    net_u = sum(b["pnl_units"] or 0 for b in bets)
    net_d = sum(b["pnl_dollars"] or 0 for b in bets)
    # EACH BET'S CLV, WORKED OUT ONCE (29 December 2026): the average, the process record and the five splits below
    # each worked it out again for every bet, seven times over.
    each_clv = [_bet_clv(b) for b in bets]
    clvs = [c for c in each_clv if c is not None]
    each_price = [_bet_price_clv(b) for b in bets]
    pclvs = [c for c in each_price if c is not None]
    each_matched = [_bet_clv_matched(b) for b in bets]
    mclvs = [c for c in each_matched if c is not None]
    # Process record: of the bets where we know the close, how many were
    # good decisions regardless of result — plus the two honesty counters
    # (wins that got lucky, losses that were still good bets).
    process = {"good": 0, "flat": 0, "bad": 0,
               "lucky_wins": 0, "unlucky_losses": 0}
    for b, clv, matched, price in zip(bets, each_clv, each_matched, each_price):
        g = _clv_grade(clv, matched, price)
        if g is None:
            continue
        process[g] += 1
        if b["status"] == "won" and g == "bad":
            process["lucky_wins"] += 1
        elif b["status"] == "lost" and g == "good":
            process["unlucky_losses"] += 1

    # Three readouts for the site's analytics footer (Ethan's desktop
    # render, 2026-08-11), each from the journal rather than invented:
    #   avg_price   — the average implied probability of the prices this
    #                 book actually took, expressed back in American odds.
    #                 A plain mean of American ints is arithmetic on two
    #                 different scales (+150 and −110 do not average to
    #                 +20 of anything); probabilities average cleanly.
    #   returned_u  — gross units back on wins (stake + pnl), the "total
    #                 won" a book's cashier would report. Wins only, to
    #                 match `units_staked` (stake at risk, pushes
    #                 excluded): with pushes counted here and not there,
    #                 the page's ledger line read "176.3u staked · 249.3u
    #                 returned · net +60.29u", which does not add up.
    #                 Now returned = staked + net, always.
    #   best_streak — longest run of consecutive wins in slate order.
    probs = [p for p in (implied_breakeven(b["odds"]) for b in bets
                         if b["odds"] is not None) if p]
    avg_price = None
    if probs:
        p = sum(probs) / len(probs)
        avg_price = int(round(-100 * p / (1 - p))) if p >= 0.5 \
            else int(round(100 * (1 - p) / p))
    returned_u = sum((b["stake_units"] or 0) + (b["pnl_units"] or 0)
                     for b in bets if b["status"] == "won")
    best_streak = run = 0
    for b in sorted(bets, key=lambda b: (b["date"] or "", b["id"])):
        if b["status"] == "won":
            run += 1
            best_streak = max(best_streak, run)
        elif b["status"] == "lost":
            run = 0

    def bucket(field):
        out: dict[str, dict] = {}
        clv_lists: dict[str, list] = {}
        for b, c in zip(bets, each_clv):
            k = (field(b) if callable(field) else b[field]) or "?"
            d = out.setdefault(k, {"w": 0, "l": 0, "net_u": 0.0})
            if b["status"] == "won": d["w"] += 1
            elif b["status"] == "lost": d["l"] += 1
            d["net_u"] += b["pnl_units"] or 0
            if c is not None:
                clv_lists.setdefault(k, []).append(c)
        # CLV per bucket — the spec's "which module is actually earning"
        # readout, available long before the win-loss record means anything.
        for k, moves in clv_lists.items():
            out[k]["avg_clv"] = round(sum(moves) / len(moves), 3)
        return out

    return {
        "settled": len(bets), "wins": wins, "losses": losses, "pushes": pushes,
        "win_rate": (wins / graded) if graded else 0.0,
        # The win rate this book ACTUALLY has to clear, averaged over each
        # bet's own price. The page used to print a flat "break-even ≈
        # 52.4% at −110" beside it, which is the right number only for a
        # book of −110s. A book that buys short prices needs far more: on
        # this journal the real bar is around 58%, so 47% read as five
        # points short when it was ten. That is the site being reassuring
        # and wrong about the one number a bettor checks first.
        "breakeven": _book_breakeven(bets),
        # WHAT WE SAID (the December audit's section 11): the chance we gave the decided bets, on average, so every
        # product's page can lead with its own line in the Record's language — hit, we said, the price said. None
        # where no decided bet carries a chance.
        "said": _said(bets),
        "units_staked": round(staked_u, 2), "net_units": round(net_u, 2),
        "roi": (net_u / staked_u) if staked_u else 0.0,
        # REAL MONEY ONLY, and it is that way by construction rather than
        # by filter: a paper row settles with pnl_dollars 0 because no
        # dollars were ever at risk on it. Pooling the books in units is
        # honest; pooling them in dollars would run money through the
        # bankroll that never existed. The two counts below say the split
        # out loud so a reader never has to infer it from a suspiciously
        # small dollar figure beside a large unit one.
        "net_dollars": round(net_d, 2),
        "money_bets": sum(1 for b in bets
                          if b["status"] != "push" and (b["pnl_dollars"] or 0)),
        "paper_bets": sum(1 for b in bets if b["category"] in PAPER_BOOKS),
        "avg_price": avg_price,
        "returned_units": round(returned_u, 2),
        "best_streak": best_streak,
        "starting_bankroll": float(get_cfg(conn, "starting_bankroll")),
        "bankroll": bankroll(conn),
        # SPORT-SCOPED, and it was not. Every other number in this dict
        # honours the `sport` argument; this one counted the whole
        # journal, so `performance(conn, "mlb")` reported football's open
        # bets as baseball's. Invisible while one board was live, and
        # exactly wrong the moment six are.
        # THE BENCH COMES OUT OF THIS ONE TOO, and it was the last leak
        # — a perfectly shaped one. Every settled figure in this dict
        # read clean while the open count beside them still carried the
        # league, so a section would have printed "0 settled · 2 open"
        # for a league the page is not supposed to know exists.
        "open": conn.execute(
            f"SELECT COUNT(*) FROM bets WHERE status='open' "
            f"AND {books}"
            + (" AND sport=?" if sport else "") + exq
            + " AND stake_units > 0",
            ((tuple(bargs) + (sport,)) if sport else tuple(bargs))
            + tuple(ex)).fetchone()[0],
        "unstaked": unstaked,
        "avg_clv": (sum(clvs) / len(clvs)) if clvs else None,
        # CLV coverage, because an average over 44% of the book is not a
        # book-wide number and was reading as one.
        "clv_n": len(clvs),
        # …and the price version, in probability points. On a fixed-line
        # market this is the ONLY CLV there is: the line closes where it
        # opened every night, so avg_clv reads 0 and says nothing, while
        # the price moved all evening. Reported apart rather than mixed —
        # line points and probability points are different units and
        # averaging them together would be arithmetic on two things.
        "avg_price_clv": (sum(pclvs) / len(pclvs)) if pclvs else None,
        "price_clv_n": len(pclvs),
        # …and the like-for-like one (audit P1-2): the field's fair at pick
        # against the field's de-vigged close. The price CLV above flatters
        # a shopped book by construction; the two are shown side by side.
        "avg_matched_clv": (sum(mclvs) / len(mclvs)) if mclvs else None,
        "matched_clv_n": len(mclvs),
        "process": process,
        "by_grade": bucket("grade"), "by_market": bucket("market"),
        "by_side": bucket("side"), "by_book": bucket("book"),
        # EACH MARKET BY SIDE (step AIX; Ethan's answer, 29 November 2026: "2, yes"): "receptions|UNDER". An over
        # and an under on one market are opposite bets, and the Record's market split pooled them. A game's
        # winner and its spread are said by team, not over and under, so those keep one row each.
        "by_market_side": bucket(lambda b: (b["market"] or "?") if b["market"] in ("moneyline", "spread")
                                 else f"{b['market'] or '?'}|{str(b['side'] or '?').upper()}"),
    }


def summary(conn, sport: str | None = None) -> str:
    p = performance(conn, sport)
    roll_delta = p["bankroll"] - p["starting_bankroll"]
    lines = [
        f"Ledger{f' · {sport.upper()}' if sport else ''}: "
        f"{p['settled']} settled ({p['wins']}-{p['losses']}-{p['pushes']}), "
        f"{p['open']} open",
        f"  Win rate {p['win_rate']:.1%}   ROI {p['roi']:+.1%}   "
        f"net {p['net_units']:+.2f}u",
        f"  Bankroll ${p['starting_bankroll']:.0f} → ${p['bankroll']:.2f} "
        f"({roll_delta:+.2f}, {roll_delta / p['starting_bankroll']:+.1%})",
    ]
    if p["avg_clv"] is not None:
        lines.append(f"  Closing-line value {p['avg_clv']:+.2f} pts avg")
    if p["by_grade"]:
        lines.append("  By grade:")
        for g, d in sorted(p["by_grade"].items(), key=lambda kv: -(kv[1]["w"] + kv[1]["l"])):
            lines.append(f"    {g:>11}: {d['w']}-{d['l']}  ({d['net_u']:+.2f}u)")
    if p["by_side"]:
        parts = [f"{s or '?'} {d['w']}-{d['l']} ({d['net_u']:+.2f}u)"
                 for s, d in sorted(p["by_side"].items())]
        lines.append("  By side:  " + "   ".join(parts))
    return "\n".join(lines)


# The dates each model re-tune shipped, oldest first. A bet is graded
# against the era it was journaled in, so "did the re-tune work" is
# answered by the journal itself instead of by memory. Append a row here
# on the next re-tune; everything downstream (report, Record page) follows.
MODEL_ERAS = [
    {"key": "v1", "label": "Original model", "start": None},
    {"key": "v2", "label": "Re-tuned gates — Scalpy 2.0 + pro NFL model",
     "start": "2026-07-29"},
    # THE BIGGEST CHANGE THIS MODEL HAS EVER HAD TO ITS OWN NUMBERS, and
    # it was not in this list until 2026-08-23 — so the Record page has
    # been blending eleven days of a differently-priced board into the
    # era before it, which is exactly what era_report's own docstring
    # says it exists to prevent.
    #
    # Four commits landed on 2026-08-12/13 and two of them move every
    # figure on the board:
    #
    #   07f313e  the selection haircut. stakecheck measured the model
    #            over-claiming by 9-10 points on the props it PICKS —
    #            51.5% claimed against 42.5% landed, and 59.7% against
    #            49.7% — so every edge, EV and Kelly stake was computed
    #            from a probability that far too high. Every claim now
    #            comes down before anything is derived from it.
    #   44e58b6  the price sets the stake, not the grade.
    #   5c8a839  the sloped ladder floor.
    #   b3b10c8  a second calibration knob, gated by a held-out judge.
    #
    # Starting 08-13 rather than 08-12: the haircut landed at 22:40 UTC,
    # so the boards priced on the 12th were mostly built before it. The
    # 13th is the first full day the new numbers ran.
    {"key": "v3",
     "label": "Claims cut to what our picks land; the price sets the stake",
     "start": "2026-08-13"},
]


#: The date the PUBLIC record starts counting from. Journaling is
#: unaffected — every row ever written is still in the database, still
#: graded, still training the model.
#:
#: Ethan, 2026-08-23: "i just dont want our data to be in the red since
#: when we first started in july the model wasnt tuned yet and its not
#: whats pulling bets now so we are displayong something thats hurting
#: us." That is a fair reading of what the number MEANS — a −22% ROI
#: earned by gates that no longer exist says nothing about the model
#: running tonight, which is the argument era_report below was written
#: to make — and it is only fair while the page SAYS SO. A record scoped
#: to a start date without a line admitting it is a curated record, and
#: this site's whole claim is that it grades in public. So:
#:
#:   * nothing is deleted. `all_time` in the export carries the full
#:     unscoped numbers, and the page links to them.
#:   * the page states the start date and how many settled picks sit
#:     before it, permanently, next to the headline.
#:   * every surface that quotes the record uses this one constant —
#:     including the paywall's proof block, which reads the same file.
#:
#: WORTH KNOWING: this is not an era boundary. MODEL_ERAS puts the big
#: re-tunes at 2026-07-29 and 2026-08-13, and the 13th is where the
#: claims were cut to what our picks actually land — "the biggest change
#: this model has ever had to its own numbers". 08-06 sits between them,
#: so it is a date, not a change. If the argument is ever challenged,
#: 2026-08-13 is the one that defends itself.
RECORD_EPOCH = "2026-08-06"


def era_report(conn) -> dict:
    """The headline record split at every model re-tune.

    A −22% ROI earned by gates that no longer exist says nothing about the
    model running tonight. Each era keeps its own W-L / ROI / CLV (and
    per-sport split), so the re-tune's effect is measured, not vibed.
    Category='main' only — the samplers already grade themselves.
    """
    starts = [e["start"] for e in MODEL_ERAS]
    eras = []
    for i, e in enumerate(MODEL_ERAS):
        start, end = e["start"], starts[i + 1] if i + 1 < len(starts) else None
        # The whole book, same as the headline — an era is a period of
        # the model's life, and paper mode did not start a new model.
        where = (f"category IN ({','.join('?' * len(BOOK))}) "
                 f"AND stake_units > 0")
        _b, _ba = off_record_sql()
        where += _b
        args: list = list(BOOK) + list(_ba)
        if start:
            where += " AND date >= ?"
            args.append(start)
        if end:
            where += " AND date < ?"
            args.append(end)
        bets = conn.execute(
            f"SELECT * FROM bets WHERE {where} "
            f"AND status IN ('won','lost','push')", args).fetchall()
        wins = sum(1 for b in bets if b["status"] == "won")
        losses = sum(1 for b in bets if b["status"] == "lost")
        net = sum(b["pnl_units"] or 0.0 for b in bets)
        staked = sum(b["stake_units"] or 0.0 for b in bets
                     if b["status"] in ("won", "lost"))
        clvs = [c for c in (_bet_clv(b) for b in bets) if c is not None]
        by_sport: dict[str, dict] = {}
        for b in bets:
            d = by_sport.setdefault(b["sport"], {"w": 0, "l": 0, "net_u": 0.0})
            if b["status"] == "won":
                d["w"] += 1
            elif b["status"] == "lost":
                d["l"] += 1
            d["net_u"] += b["pnl_units"] or 0.0
        # Rounded once, at the end (30 December 2026): rounded at every bet, stakes of a twentieth of a unit drifted, and
        # the NFL's 2,571 bets read +1.87u here and +2.14u on the NFL's own Record.
        for d in by_sport.values():
            d["net_u"] = round(d["net_u"], 2)
        eras.append({
            "key": e["key"], "label": e["label"], "from": start, "to": end,
            "settled": len(bets), "wins": wins, "losses": losses, "pushes": len(bets) - wins - losses,
            "net_units": round(net, 2),
            "roi": round(net / staked, 4) if staked else 0.0,
            "avg_clv": round(sum(clvs) / len(clvs), 3) if clvs else None,
            "clv_n": len(clvs),
            "claim": _claim_gap(bets),
            "open": conn.execute(
                f"SELECT COUNT(*) FROM bets WHERE {where} AND status='open'",
                args).fetchone()[0],
            "by_sport": by_sport,
        })
    return {"eras": eras, "current": MODEL_ERAS[-1]["key"]}


def pnl_curve(conn, sport: str | None = None,
              since: str | None = None,
              category: tuple[str, ...] = BOOK,
              only_ids: str | None = None) -> list[dict]:
    """Cumulative settled P&L by slate date — the Record page's equity curve.

    One point per date with anything settled: that day's net units, the
    running total, and how many bets graded. `category` is the book the
    curve is drawn over: the edge book by default, the whole journal for
    the pooled record (POOLED_BOOKS)."""
    cats = tuple(category)
    # Everything a DATE RANGE needs to state its own record, so the site
    # never has to fall back on all-time numbers under a windowed chart.
    #
    # Ethan, 2026-08-13, on the phone: "when I click the 1 week button
    # here for the record, it still displays all the information from our
    # all time record." He is right, and the data for the fix was already
    # half here — w, l and staked have ridden along since this function
    # was written, and the tiles never read them.
    #
    # Two more are added because a window CANNOT derive them:
    #   * dollars, which are not units × a constant. A paper row settles
    #     with pnl_dollars 0 by construction, so scaling a window's units
    #     by the all-time dollars-per-unit would run money through the
    #     bankroll that never existed.
    #   * the break-even, which is the mean of each bet's OWN implied
    #     rate. A week of −200 favourites needs 66.7% and a week of +150
    #     dogs needs 40%; carrying the all-time average into either is
    #     the same category of error, one column over. The sum and the
    #     count ride separately so any set of days can be averaged
    #     without weighting one day's price by another day's volume.
    be = ("CASE WHEN odds > 0 THEN 100.0 / (odds + 100.0) "
          "ELSE -odds / (-odds + 100.0) END")
    graded = "status != 'push' AND odds IS NOT NULL AND odds != 0"
    # `staked` is stake AT RISK — pushes excluded — so the ROI the curve's
    # footer derives from it (net ÷ staked over the window) is the same
    # ROI the verdict prints from performance(). It was not: this summed
    # every stake, the verdict skipped the pushes, and the page carried
    # both numbers for one book.
    # THE CALENDAR DAY, not the settle key. `date` is a join key whose
    # NFL value is a week label, and this query groups, windows and
    # ORDERs by it — so before `game_day` existed, every Week 1 NFL bet
    # landed in one bucket, that bucket sorted to the far right of the
    # curve ("W" outranks every digit), and `date >= ?` was TRUE for a
    # week label whatever the window asked for. A one-month chart quietly
    # contained every NFL bet in the journal.
    day = day_expr()
    _books, _bargs = books_sql(cats)
    q = (f"SELECT {day} AS date, SUM(pnl_units) AS day_u, COUNT(*) AS n, "
         "SUM(status='won') AS w, SUM(status='lost') AS l, "
         "SUM(CASE WHEN status='push' THEN 0 ELSE stake_units END) AS staked, "
         "SUM(COALESCE(pnl_dollars, 0)) AS day_d, "
         "SUM(CASE WHEN status='push' THEN 0 ELSE COALESCE(stake_dollars, 0) END) AS staked_d, "
         f"SUM(CASE WHEN {graded} THEN {be} ELSE 0 END) AS be_sum, "
         f"SUM(CASE WHEN {graded} THEN 1 ELSE 0 END) AS be_n "
         "FROM bets "
         "WHERE status IN ('won','lost','push') "
         f"AND {_books} "
         "AND stake_units > 0")
    args: list = list(_bargs)
    if sport:
        q += " AND sport=?"
        args.append(sport)
    else:
        # THE CURVE HAS TO MATCH THE HEADLINE ABOVE IT, benched leagues
        # included. `performance` drops them; a curve that did not would
        # draw a line the number beside it disagrees with — and per the
        # note below, the curve is the more convincing of the two, so the
        # disagreement would read as the headline lying.
        _b, _ba = off_record_sql()
        q += _b
        args += list(_ba)
    # The curve has to start where the headline starts, or the page shows
    # a running total that disagrees with the number above it — and the
    # curve is the more convincing of the two, so the disagreement would
    # read as the headline lying.
    if since:
        q += f" AND {day} >= ?"
        args.append(since)
    q += _only_ids_sql(only_ids)
    q += f" GROUP BY {day} ORDER BY {day}"
    out, cum = [], 0.0
    # A week label sits at its week, not after every dated day (`week_label_day`).
    rows = sorted(conn.execute(q, args), key=lambda r: week_label_day(r["date"]) or str(r["date"] or ""))
    for r in rows:
        cum += r["day_u"] or 0.0
        # w/l/staked ride along so the site can compute an HONEST stat
        # block for any date range (Ethan's analytics render, 2026-08-11)
        # instead of showing all-time numbers under a 1-month chart.
        out.append({"date": r["date"], "day_u": round(r["day_u"] or 0.0, 2),
                    "cum_u": round(cum, 2), "n": r["n"],
                    "w": r["w"] or 0, "l": r["l"] or 0,
                    "staked": round(r["staked"] or 0.0, 2),
                    "day_d": round(r["day_d"] or 0.0, 2),
                    "staked_d": round(r["staked_d"] or 0.0, 2),
                    "be_sum": round(r["be_sum"] or 0.0, 4),
                    "be_n": r["be_n"] or 0})
    return out


def edge_state(conn, sport: str | None = None,
               since: str | None = None, category: tuple | None = None) -> dict:
    """Where the edge book stands past its last settled day: the bets still
    ``open`` (waiting on a result), the day of the ``oldest_open``, and the
    day the ``last_placed`` bet belongs to, whatever became of it.

    Ethan, 2026-10-13, on the Record page: "the mlb profit calander isn't
    updating, it's stuck on September". The calendar draws `pnl_curve`'s
    settled days, so a month with nothing settled was simply not there, and
    the page could not say whether the bets were waiting on results or the
    board had stopped placing them. These three facts say which.

    The calendar's own book and stake rule, its benched-league rule for
    the pooled scope and its window, so the two can never disagree:
    ``category`` is the book, the edge picks (EDGE_BOOKS, the cells the page
    draws since 2026-09-30) unless the Most Likely half (LIKELY_HALF) is
    asked for. Only rows whose day is a calendar date count: an old NFL
    row keyed by a week label sorts after every date and is no day at all."""
    day = day_expr()
    books, bargs = books_sql(EDGE_BOOKS if category is None else category)
    where = (f"{books} AND stake_units > 0 "
             f"AND {day} GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*'")
    args: list = list(bargs)
    if sport:
        where += " AND sport=?"
        args.append(sport)
    else:
        _b, _ba = off_record_sql()
        where += _b
        args += list(_ba)
    if since:
        where += f" AND {day} >= ?"
        args.append(since)
    r = conn.execute(
        f"SELECT SUM(status='open'), MIN(CASE WHEN status='open' THEN {day} END), "
        f"MAX({day}) FROM bets WHERE {where}", args).fetchone()
    return {"open": int(r[0] or 0),
            "oldest_open": (str(r[1])[:10] if r[1] else None),
            "last_placed": (str(r[2])[:10] if r[2] else None)}


def drawdown_factor(conn, sport: str | None = None,
                    drawdown_u: float = 10.0) -> float:
    """§10 drawdown circuit-breaker (docs/NFL_MODEL.md).

    After a 10-unit peak-to-trough drawdown (10% of bankroll at the standard
    1u = 1%), every stake is cut in half until the peak is recovered.
    Drawdowns are when systems start chasing; halving stakes makes the worst
    case survivable and removes the mathematical possibility of ruin.

    Returns 0.5 while in drawdown, else 1.0. Measured on the settled main
    journal — the same numbers the Record page shows."""
    peak = cum = 0.0
    for point in pnl_curve(conn, sport=sport):
        cum = point["cum_u"]
        peak = max(peak, cum)
    return 0.5 if (peak - cum) >= drawdown_u else 1.0


#: The columns a receipt carries, in the order they are written. Named
#: here rather than built from `SELECT *` so the file's shape is a
#: decision: a column added to `bets` for some internal purpose should
#: not silently start appearing in a public download.
RECEIPT_COLUMNS = (
    "date", "sport", "category", "player", "market", "side", "line",
    "odds", "book", "stake_units", "status", "pnl_units", "hit_prob",
    "closing_line", "grade",
)


def receipts(conn, since: str | None = None) -> list[dict]:
    """EVERY settled pick, every bucket, oldest first — the download.

    Ethan, 2026-08-25: *"Track record page with receipts … downloadable
    history, no cherry-picking."*

    Three decisions, and each is the whole point of the file:

    * NO CATEGORY FILTER. `recent_settled` defaults to `main` because
      that is the headline record; a receipts file that quietly dropped
      the long shots, the loose bucket and the prediction-market picks
      would be the cherry-picking this exists to disprove. The category
      rides as a column instead, so the buckets stay separable by
      whoever is checking.
    * OLDEST FIRST, unlike every on-screen list. A spreadsheet is read
      forwards and a running total only means something in that order.
    * SETTLED ONLY. An open pick has no result to audit, and including
      one would let a reader compute a record that includes bets that
      have not happened yet.
    """
    q = ("SELECT date, sport, category, player, market, side, line, odds, "
         "book, stake_units, status, pnl_units, hit_prob, closing_line, grade "
         "FROM bets WHERE status IN ('won','lost','push') AND stake_units > 0")
    args: list = []
    if since:
        q += " AND date >= ?"
        args.append(since)
    rows = conn.execute(q + " ORDER BY date ASC, id ASC", args).fetchall()
    return [dict(r) for r in rows]


def receipts_csv_gz(conn) -> bytes:
    """The same rows as `receipts`, as the file people download, gzip-packed and written a row at a time: the site
    keeps it between downloads, so the whole list is never in memory at once."""
    import csv
    import io
    import zlib
    pack, out, buf = zlib.compressobj(6, zlib.DEFLATED, 31), [], io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(RECEIPT_COLUMNS)
    for i, r in enumerate(conn.execute(
            f"SELECT {', '.join(RECEIPT_COLUMNS)} FROM bets WHERE status IN ('won','lost','push') AND stake_units > 0 "
            "ORDER BY date ASC, id ASC"), 1):
        w.writerow(tuple(r))
        if i % 500 == 0:
            out.append(pack.compress(buf.getvalue().encode("utf-8")))
            buf.seek(0)
            buf.truncate()
    out += [pack.compress(buf.getvalue().encode("utf-8")), pack.flush()]
    return b"".join(out)


def _recap_or_empty(conn) -> dict:
    """The week's recap, or an empty one: a recap that fails must never
    cost the Record page its export."""
    try:
        from .recap import recap
        return recap(conn)
    except Exception:                                        # noqa: BLE001
        return {"books": []}


def _potd_days_or_empty(conn) -> dict:
    """`potd_days`, or nothing: a count that fails must never cost the
    Record page its export."""
    try:
        return potd_days(conn)
    except Exception:                                        # noqa: BLE001
        return {}


#: What a pick's grade against its close reads beyond what its lists show (`_bet_price_clv`, `_bet_clv_matched`): asked
#: for with the row, and taken off it before the page gets it.
GRADE_COLUMNS = ("closing_odds", "closing_fair", "fair_consensus")


def _settled_row(r, *keep: str) -> dict:
    """A settled pick's row as the Record's lists send it: its closing-line value, its grade and its loss's cause
    worked out, and the columns only the grade reads left out, but for those named."""
    d = dict(r)
    c = _bet_clv(r)
    d["clv"] = round(c, 3) if c is not None else None
    d["process"] = process_grade(r)
    d["cause"] = d.pop("loss_cause")
    d.pop("id", None)
    for k in GRADE_COLUMNS:
        if k not in keep:
            d.pop(k, None)
    return d


def recent_settled(conn, limit: int = 30,
                   category: str | tuple[str, ...] = "main",
                   sport: str | None = None,
                   since: str | None = None,
                   exclude_sports: tuple[str, ...] | None = None,
                   only_ids: str | None = None, each: int = 0) -> list[dict]:
    """The last settled picks, newest first — the site's receipts.

    Newest by the day the game was played (`newest_first`), and a row filed
    under a week carries that ``day`` beside its ``date``. ``each``: every
    league's newest that many are always on the list, over ``limit`` if it
    takes that, for a list a page also cuts to one league.

    Each row carries its side-aware CLV and process grade so the page can
    show "won but got lucky" / "lost but beat the close" honestly.

    `category` takes a tuple as well as a string, the same way
    `performance` does, because a book can span more than one of them —
    the Most Likely record is `likely` before 2026-09-19 and
    `likely_live` after, and a receipts list that showed only half of it
    would go quiet on the day the board started playing for money.
    """
    cats = (category,) if isinstance(category, str) else tuple(category)
    _books, _bargs = books_sql(cats)
    q = (f"SELECT id, {day_expr()} AS day, date, sport, player, market, side, line, odds, grade, status, "
         "pnl_units, hit_prob, closing_line, stake_units, loss_cause, "
         f"why_tag, why_note, {', '.join(GRADE_COLUMNS)} FROM bets "
         "WHERE status IN ('won','lost','push') "
         f"AND {_books} "
         "AND stake_units > 0")
    args: list = list(_bargs)
    if since:
        q += " AND date >= ?"
        args.append(since)
    if sport:
        q += " AND sport=?"
        args.append(sport)
    # THE RECEIPTS MATCH THE TOTAL ABOVE THEM, by the same default and
    # for the same reason: a list still showing a benched league's
    # losses under a total that no longer counts them reads as a bug in
    # the arithmetic. Scoped reads are untouched — see `performance`.
    ex = () if sport else tuple(
        str(x).lower() for x in
        (BENCHED_SPORTS if exclude_sports is None else exclude_sports))
    if ex:
        q += f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"
        args += list(ex)
    q += _only_ids_sql(only_ids)
    last = f" ORDER BY {newest_first()} LIMIT ?"
    rows = conn.execute(q + last, (*args, limit)).fetchall()
    if each and not sport and len(rows) >= limit:            # a list cut short may have cut a whole league off
        on = {r["id"] for r in rows}
        for (sp,) in conn.execute("SELECT DISTINCT sport " + q[q.index("FROM bets"):], args).fetchall():
            rows += [r for r in conn.execute(q + " AND sport=?" + last, (*args, sp, each)).fetchall() if r["id"] not in on]
        rows.sort(key=_newest_key, reverse=True)
    out = [_settled_row(r) for r in rows]
    for d in out:
        if d["day"] == d["date"]:                            # its date says it: only a week's rows need both
            del d["day"]
    return out


#: One page of the Record's settled-bet list (settled_page).
SETTLED_PAGE_SIZE = 50


def _settled_where(sport: str | None = None, kind: str | None = None, result: str | None = None,
                   since: str | None = None) -> tuple[str, list]:
    """`settled_page`'s rows as a WHERE clause and its arguments (its docstring says which)."""
    books, bargs = books_sql(own_book(sport) or POOLED_BOOKS)
    where = ("WHERE status IN ('won','lost','push') AND stake_units > 0 "
             f"AND {books} AND date >= ?")
    args: list = [*bargs, RECORD_EPOCH]
    if since and since > RECORD_EPOCH:
        where += f" AND {day_expr()} >= ?"
        args.append(since)
    if sport:
        where += " AND sport=?"
        args.append(sport)
    else:
        ex = tuple(str(x).lower() for x in BENCHED_SPORTS)
        if ex:
            where += f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"
            args += list(ex)
    marks = ",".join("?" * len(GAME_MARKETS))
    if kind == "props":
        where += f" AND market NOT IN ({marks})"
        args += list(GAME_MARKETS)
    elif kind == "lines":
        where += f" AND market IN ({marks})"
        args += list(GAME_MARKETS)
    if result in ("won", "lost", "push"):
        where += " AND status=?"
        args.append(result)
    return where, args


def newest_settled(conn, sport: str | None = None) -> dict | None:
    """The row `settled_page` lists first, read alone: its stored fields, no count and no page (step AGZ, 25
    November 2026). The sign-up screen shows the newest graded pick, and read it as the Record's first page (a count
    of every settled bet, fifty rows each graded for its process): 564 ms of the server's time on the live site,
    again each time the record changed."""
    where, args = _settled_where(sport)
    ask = (f"SELECT id, {day_expr()} AS day, date, sport, player, market, side, line, odds, book, grade, status, "
           "pnl_units, hit_prob FROM bets " + where)
    # One league's rows are all filed one way, so its last label holds its newest; the day settles it inside a week (a row
    # with no day of its own after the dated ones, as on the page: its label would sort above them).
    last = f" ORDER BY date DESC, {newest_first()} LIMIT 1"
    # A LEAGUE AT A TIME (29 December 2026, the speed pass). `bets_pick_key` starts with the league and its date, so
    # one league's newest is a step from the end of its rows; over every league at once SQLite reads the whole table
    # and sorts it. The live site still said 746 ms for this one row; on a made ledger of 102,006 bets, 60 to 4 ms.
    if sport:
        rows = [conn.execute(ask + last, args).fetchone()]
    else:
        rows, at = [], conn.execute("SELECT MIN(sport) FROM bets").fetchone()[0]
        while at is not None:
            rows.append(conn.execute(ask + " AND sport=?" + last, (*args, at)).fetchone())
            at = conn.execute("SELECT MIN(sport) FROM bets WHERE sport > ?", (at,)).fetchone()[0]
    # …and across leagues by the day it was played: a week's label is after every date (`newest_first`).
    row = max((r for r in rows if r is not None), key=_newest_key, default=None)
    return {k: row[k] for k in row.keys() if k != "id"} if row else None


def settled_page(conn, sport: str | None = None, kind: str | None = None,
                 result: str | None = None, since: str | None = None,
                 offset: int = 0) -> dict:
    """A page of the HEADLINE record's settled bets, newest first.

    Ethan's product audit, 2026-09-23, item 17: the Record as "a
    financial terminal" — every bet, filterable, with the model's
    number, the price, the close and the CLV on each row. The record
    file ships the RECENT_LIMIT most recent; this is the rest of the
    list, a page at a time, behind /api/record/bets.

    THE SAME ROWS AS THE HEADLINE ABOVE IT: POOLED_BOOKS, staked,
    settled, on or after RECORD_EPOCH by `date` (performance's own
    floor), benched leagues out of the unscoped list (recent_settled's
    rule). A narrower window is read on the CALENDAR day (`day_expr`),
    the one the running P&L buckets on — the page's window is cut from
    that curve, so the list and the chart agree about which days are in.

    `kind` is "props" or "lines" (GAME_MARKETS); `result` is won,
    lost or push. `total` counts every row the filters match, so the
    page can say how many there are rather than how many it has.

    A league with a book of its own (OWN_BOOK_SPORTS: UFC's fight picks)
    pages that book on its own scope — the rows its headline counts.
    """
    where, args = _settled_where(sport, kind, result, since)
    total = conn.execute("SELECT COUNT(*) FROM bets " + where, args).fetchone()[0]
    offset = max(0, int(offset or 0))
    # The page's fifty are picked by number first, so the sort carries three fields a row and not twenty-five: on 33,270
    # settled picks of a made ledger 36 ms instead of 52, and 27 in the old order.
    rows = conn.execute(
        f"SELECT date, {day_expr()} AS day, sport, player, market, side, line, "
        "odds, book, grade, status, pnl_units, hit_prob, closing_line, "
        f"stake_units, loss_cause, {', '.join(GRADE_COLUMNS)} FROM bets WHERE id IN (SELECT id FROM bets " + where
        + f" ORDER BY {newest_first()} LIMIT ? OFFSET ?) ORDER BY {newest_first()}",
        (*args, SETTLED_PAGE_SIZE, offset)).fetchall()
    return {"rows": [_settled_row(r, "closing_odds") for r in rows], "total": total, "offset": offset,
            "limit": SETTLED_PAGE_SIZE}


#: The most rows the strategy lab is handed in one answer (newest kept).
LAB_LIMIT = 20000


def lab_rows(conn, limit: int = LAB_LIMIT) -> dict:
    """Every settled pick of the headline record, compact, for the
    strategy lab (js/extras.js labHTML): ``{"cols": [...], "rows": [[...]]}``.

    Ethan, 2026-10-17: "invent new tools ... make our website better". The
    lab lets a reader test a rule — "college unders priced −150 or better"
    — against every pick we have graded, and says how much of what it
    finds luck could have produced. THE SAME ROWS AS THE HEADLINE
    (`settled_page`): POOLED_BOOKS, staked, settled, on or after
    RECORD_EPOCH, benched leagues out. Each row says which half of the
    record it is (`edge` or `likely`), and carries only what the record
    page already shows: the day, league, kind of market, side, price, our
    chance, the result and the units. Oldest first, so the lab's running
    total reads left to right."""
    books, bargs = books_sql(POOLED_BOOKS)
    where = ("WHERE status IN ('won','lost','push') AND stake_units > 0 "
             f"AND {books} AND date >= ?")
    args: list = [*bargs, RECORD_EPOCH]
    ex = tuple(str(x).lower() for x in BENCHED_SPORTS)
    if ex:
        where += f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"
        args += list(ex)
    rows = conn.execute(
        f"SELECT {day_expr()} AS day, sport, market, side, odds, hit_prob, status, pnl_units, "
        "stake_units, category FROM bets " + where + " ORDER BY day DESC, id DESC LIMIT ?",
        (*args, int(limit))).fetchall()
    out = []
    for r in reversed(rows):
        try:
            odds = int(r["odds"])
        except (TypeError, ValueError):
            continue
        if abs(odds) < 100:
            continue
        out.append([str(r["day"] or "")[:10], str(r["sport"] or "").lower(),
                    "line" if r["market"] in GAME_MARKETS else "prop", str(r["market"] or ""),
                    str(r["side"] or "").upper()[:5], odds,
                    round(float(r["hit_prob"]), 4) if r["hit_prob"] is not None else None,
                    str(r["status"])[0], round(float(r["pnl_units"] or 0.0), 4),
                    round(float(r["stake_units"] or 0.0), 4),
                    "likely" if r["category"] in LIKELY_HALF else "edge"])
    return {"cols": ["day", "sport", "kind", "market", "side", "odds", "claimed", "result",
                     "units", "staked", "book"], "rows": out, "epoch": RECORD_EPOCH}


def settled_on(conn, date: str, sport: str | None = None,
               categories: tuple | None = None) -> list[dict]:
    """Every settled pick on one slate date — the profit calendar's tap.

    Ethan, 2026-09-05: "a profit calendar on record page ... tap a day to
    see its bets."

    THE SAME BOOK THE CURVE DRAWS. `pnl_curve` sums ('main', 'paper') with
    a stake, and the calendar's cells are its days, so the rows behind a
    cell come from the same two categories and the same stake rule — or
    the cell and its list disagree. The Most Likely book keeps its own
    record and never appears here, for the reason it never shares a
    headline. Each row carries the side-aware CLV and process grade the
    receipts carry, so one cell's list reads like the list below it.

    TWO CALENDARS SINCE 2026-10-13 (Ethan: "There should be a profit
    calendar for both edge bets and most likely bets for all sports").
    ``categories`` is the book the tapped calendar draws, and the page's
    endpoint always names it (server._record_day): the edge picks
    (EDGE_BOOKS, the cells the page has drawn since 2026-09-30) or the Most
    Likely half (LIKELY_HALF), whose board picks the Most Likely list also
    holds are one row each, as in its record (`books_sql`). Left out, it is
    BOOK, the same default `pnl_curve` has, so the ledger's own readouts
    keep counting one book. A third since 27 November 2026: the game
    reports' picks (REPORT_BOOK, `report_calendar`).
    """
    # THE CELL'S OWN DAY. The cells are `pnl_curve`'s days, and it groups
    # by `day_expr()` — the game day, falling back to `date`. This matched
    # `date` alone, which for the NFL is a week label ("2026-W03"), so a
    # Sunday cell read "131-85 · +2.4u" and its list said "No settled bets
    # on this day" (Ethan's screenshot, 2026-09-28).
    cats = BOOK if categories is None else tuple(categories)
    if BOARD_CATEGORY in cats:
        books, bargs = books_sql(cats)          # each pick once (see books_sql)
        where = f"AND {books} AND stake_units > 0"
    else:
        marks = ",".join("?" * len(cats))
        where, bargs = f"AND category IN ({marks}) AND stake_units > 0", list(cats)
    q = ("SELECT date, sport, player, market, side, line, odds, grade, status, "
         "pnl_units, hit_prob, closing_line, stake_units, loss_cause, "
         f"why_tag, why_note, {', '.join(GRADE_COLUMNS)} FROM bets "
         f"WHERE status IN ('won','lost','push') AND {day_expr()}=? {where}")
    args: list = [date, *bargs]
    if sport:
        q += " AND sport=?"
        args.append(sport)
    else:
        # ALL BETS' CELL LEAVES A BENCHED LEAGUE OUT (`pnl_curve`), so its list does too, or the cell and the
        # rows behind it disagree (step AIM, 27 November 2026).
        _b, _ba = off_record_sql()
        q += _b
        args += list(_ba)
    rows = conn.execute(q + " ORDER BY id", args).fetchall()
    return [_settled_row(r) for r in rows]


#: A split has to earn its own chart. Below this many graded picks the
#: confidence band is wider than any miss it could show, so the row would
#: report noise with the authority of a measurement. The aggregate already
#: covers those bets — they are not dropped, just not given a headline.
SPLIT_MIN_N = 40

#: Days from journaling a pick to the event it resolves on. `ts` carries a
#: full timestamp and `date` is the slate day, so both are cut to a day
#: before subtracting — otherwise a pick published at 6pm for tomorrow's
#: game measures 0.75 days and floors to zero.
_HORIZON_SQL = "CAST(julianday(date) - julianday(substr(ts, 1, 10)) AS INTEGER)"

#: Horizon buckets, in days. Open-ended at the top because a futures bet has
#: no natural ceiling — and the label is chosen so a board where everything
#: lands in one bucket reads as "we only bet tonight", which is true and
#: worth knowing, rather than as a broken chart.
HORIZON_BUCKETS = [
    ("Same day", 0, 1),
    ("1–3 days", 1, 4),
    ("4–14 days", 4, 15),
    ("15+ days", 15, None),
]

#: Log loss is unbounded at the ends — a 0% forecast on something that
#: happened costs infinity, which would make one row swallow the whole
#: score and turn an honesty metric into a single-row lottery. Clamping to
#: 1e-4 caps the worst single bet at ~9.2, which is severe enough to hurt
#: and finite enough to average.
LOGLOSS_CLAMP = 1e-4


def _log_loss_one(p: float, won: float) -> float:
    """Cost of one forecast under the logarithmic rule."""
    import math
    p = min(max(p, LOGLOSS_CLAMP), 1.0 - LOGLOSS_CLAMP)
    return -(won * math.log(p) + (1.0 - won) * math.log(1.0 - p))


def calibration(conn, category: str = "main", bucket_pts: int = 5,
                since: str | None = None, sport: str | None = None,
                market: str | None = None,
                horizon: tuple[int, int | None] | None = None) -> dict:
    """Predicted vs realized, in probability buckets — the public honesty page.

    Groups every settled won/lost bet by the model's claimed hit probability
    (5-point buckets by default) and reports what actually happened in each,
    with a ±1.96·√(p(1−p)/n) band so small samples read as "too early", not
    as verdicts. Also scores the model's Brier against the market's own fair
    probability ON THE SAME BETS (fair = hit_prob − edge, since edge was
    stored as model-minus-fair at bet time): if we can't out-forecast the
    price we bet at, its cut taken out, the edge story is fiction. That is
    the price AT THE BET, not the close, and every page says so.

    Brier is reported alongside LOG LOSS, and the pair is the point. Both are
    strictly proper — neither can be gamed by shading probabilities toward
    50% — but they punish a confident miss very differently. Say 95% and be
    wrong: Brier charges 0.90, log loss charges 3.00. A model that is nearly
    right most nights and catastrophically wrong occasionally looks fine on
    Brier alone, and that is exactly the failure mode that empties a
    bankroll. Publishing only the gentler number is a choice, so we publish
    both.

    ECE — the average distance from the diagonal, weighted by how many bets
    sit in each bucket — is the one number that summarises the reliability
    diagram. It answers "when this model says a number, how far off is it
    typically", which neither Brier nor log loss answers, because both mix
    calibration together with resolution."""
    from math import sqrt
    q = ("SELECT hit_prob, edge, status, side, fair_consensus FROM bets "
         "WHERE status IN ('won','lost') AND category=? AND hit_prob IS NOT NULL")
    args: list = [category]
    if since:
        # Era-scoped: judge the model running NOW on its own picks only.
        q += " AND date >= ?"
        args.append(since)
    if sport:
        # Sport-scoped: an aggregate calibration answers "is the SYSTEM
        # honest", which is worth knowing and is not the question a person
        # tuning one model is asking. A baseball model that reads 4 points
        # hot and a football model 4 points cold cancel to a perfect line
        # nobody should trust.
        q += " AND sport=?"
        args.append(sport)
    if market:
        # Per-market: the study's point is that calibration degrades on thin
        # markets, and an aggregate hides exactly that. A model 3 points hot
        # on total bases and 3 cold on strikeouts averages to a clean line.
        q += " AND market=?"
        args.append(market)
    if horizon is not None:
        # Days between journaling a pick and the event it resolves on. A
        # tonight prop and a season-long futures bet answer different
        # questions and should not share a chart.
        lo, hi = horizon
        q += " AND " + _HORIZON_SQL + " >= ?"
        args.append(lo)
        if hi is not None:
            q += " AND " + _HORIZON_SQL + " < ?"
            args.append(hi)
    rows = conn.execute(q, args).fetchall()
    nb = max(1, 100 // bucket_pts)
    buckets: list[dict] = [{"lo": i * bucket_pts, "hi": (i + 1) * bucket_pts,
                            "n": 0, "_p": 0.0, "_w": 0} for i in range(nb)]
    se_model = 0.0
    se_market = 0.0
    ll_model = 0.0
    ll_market = 0.0
    n_market = 0
    se_cons = ll_cons = se_model_cons = 0.0
    n_cons = 0
    for r in rows:
        p = min(max(float(r["hit_prob"]), 0.0), 1.0)
        won = 1.0 if r["status"] == "won" else 0.0
        b = buckets[min(int(p * 100) // bucket_pts, nb - 1)]
        b["n"] += 1
        b["_p"] += p
        b["_w"] += won
        se_model += (p - won) ** 2
        ll_model += _log_loss_one(p, won)
        if r["edge"] is not None:
            fair = min(max(p - float(r["edge"]), 0.01), 0.99)
            se_market += (fair - won) ** 2
            ll_market += _log_loss_one(fair, won)
            n_market += 1
        # THE FIELD'S fair on the same bet (audit P1-3). `fair` above is
        # the book we bet — the outlier shopping picked — so "the market"
        # there is the one book most likely to be wrong in our favour.
        if r["fair_consensus"] is not None:
            fc = float(r["fair_consensus"])
            fc = 1.0 - fc if (r["side"] or "OVER").upper() == "UNDER" else fc
            fc = min(max(fc, 0.01), 0.99)
            se_cons += (fc - won) ** 2
            se_model_cons += (p - won) ** 2
            ll_cons += _log_loss_one(fc, won)
            n_cons += 1
    out_buckets = []
    for b in buckets:
        if not b["n"]:
            continue
        pred = b["_p"] / b["n"]
        act = b["_w"] / b["n"]
        ci = 1.96 * sqrt(pred * (1.0 - pred) / b["n"])
        out_buckets.append({
            "lo": b["lo"], "hi": b["hi"], "n": b["n"],
            "predicted": round(pred, 4), "actual": round(act, 4),
            "ci": round(ci, 4), "in_band": abs(act - pred) <= ci})
    n = len(rows)
    # ECE over the buckets we actually have. Weighted by bucket population,
    # so a five-bet bucket miles off the diagonal cannot outvote a
    # thousand-bet bucket sitting on it.
    ece = (sum(b["n"] * abs(b["actual"] - b["predicted"]) for b in out_buckets) / n
           if n and out_buckets else None)
    return {
        "n": n, "bucket_pts": bucket_pts, "buckets": out_buckets, "since": since,
        "brier_model": round(se_model / n, 4) if n else None,
        "brier_market": round(se_market / n_market, 4) if n_market else None,
        "brier_market_basis": "the book we bet",
        "brier_consensus": round(se_cons / n_cons, 4) if n_cons else None,
        "logloss_consensus": round(ll_cons / n_cons, 4) if n_cons else None,
        "n_consensus": n_cons,
        # ON THE SAME BETS (30 December 2026). Our error over every pick stood beside the field's over the picks that
        # have a field price (2,930 against 2,058 on the record that morning), so the two could differ by which picks
        # were counted and nothing else: ours on those same picks is what the field's is held against.
        "brier_model_consensus": round(se_model_cons / n_cons, 4) if n_cons else None,
        "brier_edge_consensus": round((se_cons - se_model_cons) / n_cons, 4) if n_cons else None,
        # Positive = the model out-forecasts the de-vigged market prices on
        # its own picks; negative = the market knew better.
        "brier_edge": (round(se_market / n_market - se_model / n, 4)
                       if n and n_market else None),
        # Same comparison under the harsher proper rule. The two can and do
        # disagree — that disagreement is a finding, not a bug: it means the
        # gap between model and market is concentrated in the confident
        # tails rather than spread evenly across the book.
        "logloss_model": round(ll_model / n, 4) if n else None,
        "logloss_market": round(ll_market / n_market, 4) if n_market else None,
        "logloss_edge": (round(ll_market / n_market - ll_model / n, 4)
                         if n and n_market else None),
        "ece": round(ece, 4) if ece is not None else None,
    }


#: Fields the hash covers, in a fixed order. Order is part of the hash, so
#: this tuple is a format version: changing it invalidates every hash after
#: the change and the chain will read as broken from that point. Append a
#: new log rather than editing this.
FORECAST_FIELDS = ("bet_id", "ts", "sport", "date", "player", "market",
                   "side", "line", "odds", "hit_prob", "category")

#: The chain's anchor. A first row still needs something to hash against,
#: and a literal beats an empty string because "" is also what a NULL
#: prev_hash reads as after a bad migration.
GENESIS_HASH = "qellys-forecast-log-v1"


#: VERSION 2 of the chain (audit P0-1, 2026-09-30). Version 1 hashed what
#: was claimed and nothing about WHEN relative to the game, and its seal
#: time was a naive local clock outside the hash. Version 2 adds the lead
#: time the journal stamped (minutes to the scheduled start) and the seal
#: time, in UTC with its zone, so "published before kickoff" is under the
#: hash too. Rows already sealed keep version 1 and still verify; the
#: first version-2 row chains onto the last version-1 hash, so the chain
#: is one chain. Never edit either tuple — add a version.
FORECAST_FIELDS_V2 = FORECAST_FIELDS + ("lead_min", "sealed_ts")

#: The journal fields a sealed forecast is compared against in
#: `verify_forecast_log`: a difference is drift, and drift with no audit
#: row behind it is a change nobody can account for.
DRIFT_FIELDS = ("sport", "date", "player", "market", "side", "line", "odds",
                "hit_prob", "category")


def _link(prev: str, values) -> str:
    """One link of a chain: the link before it and the row's values, hashed.
    Values are rendered with repr-free, locale-free formatting (nothing for
    a missing one, six decimals for a float, the rest as written) so the
    same row hashes identically on any machine.

    BOTH CHAINS ARE SEALED AND WALKED THROUGH HERE (29 December 2026). Every
    cycle walks the two of them whole, inside the web server, and so does
    every export. A walk called a function for each value of each row, 1.4
    million calls over 102,006 forecasts, with the whole table in memory (108
    MB, and 148 of the change log). Every link is still worked out again and
    compared, with one call a row and one row in hand (`_plain`)."""
    return hashlib.sha256("\x1f".join([prev, *[
        "" if v is None else v if v.__class__ is str else f"{v:.6f}" if isinstance(v, float) else str(v)
        for v in values]]).encode("utf-8")).hexdigest()


def _plain(conn, sql: str):
    """A query's rows one at a time as plain tuples, and the place of each
    column in them. A read can fail part way through the rows, too."""
    cur = conn.cursor()
    cur.row_factory = None
    cur.execute(sql)
    return cur, {c[0]: i for i, c in enumerate(cur.description)}


def _forecast_hash(prev_hash: str, row: dict, v: int = 1) -> str:
    """One forecast's link (`_link`), off a row by its fields' names."""
    fields = FORECAST_FIELDS_V2 if int(v or 1) >= 2 else FORECAST_FIELDS
    return _link(prev_hash or GENESIS_HASH, [row.get(f) for f in fields])


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seal_forecasts(conn) -> int:
    """Append every journaled pick not already in the log. Returns how many.

    Called once after journaling rather than wired into each INSERT. There
    are eight-plus places that write a bet, several of them per-sport, and
    a new one gets added every time a sport does; a hook per site is a hook
    that will be forgotten. A sweep cannot be forgotten, and it is
    idempotent, so running it twice is free.

    Ordered by bet id so the chain is deterministic: two runs over the same
    journal produce the same head hash. New rows are version 2.
    """
    conn.executescript(_FORECAST_LOG)
    _install_audit(conn)
    head = conn.execute(
        "SELECT hash FROM forecast_log ORDER BY seq DESC LIMIT 1").fetchone()
    prev = head["hash"] if head else GENESIS_HASH
    rows = conn.execute(
        "SELECT b.id AS bet_id, b.ts, b.sport, b.date, b.player, b.market, "
        "b.side, b.line, b.odds, b.hit_prob, b.category, b.lead_min FROM bets b "
        "LEFT JOIN forecast_log f ON f.bet_id = b.id "
        "WHERE f.bet_id IS NULL ORDER BY b.id").fetchall()
    n = 0
    now = _utc_now_iso()
    for r in rows:
        d = dict(r)
        d["sealed_ts"] = now
        h = _forecast_hash(prev, d, 2)
        conn.execute(
            "INSERT OR IGNORE INTO forecast_log (sealed_ts, bet_id, ts, sport,"
            " date, player, market, side, line, odds, hit_prob, category,"
            " lead_min, v, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,2,?,?)",
            (now, d["bet_id"], d["ts"], d["sport"], d["date"], d["player"],
             d["market"], d["side"], d["line"], d["odds"], d["hit_prob"],
             d["category"], d["lead_min"], prev, h))
        prev = h
        n += 1
    conn.commit()
    return n


def _same(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return str(a) == str(b)


def verify_forecast_log(conn, drift: bool = True) -> dict:
    """Recompute every link. Reports the FIRST break, not just a boolean.

    A chain that says only "broken" is nearly useless — the whole value is
    knowing where, because everything before the break is still proven.

    And then checks the chain against the journal it protects (audit P0-1):
    every sealed forecast is compared with its row in `bets`. `drifted`
    counts forecasts the journal no longer matches (a moved side, line,
    price, category — or a row that is gone, `missing`); `unexplained`
    counts the drifts with no row in `bets_audit` behind them. Drift is not
    by itself wrong — a duplicate moved to its own book drifts — but a
    drift nobody logged is exactly what this exists to surface. Rows edited
    before the audit trail existed show up here, once, as unexplained.

    ``drift=False`` leaves that second check out (and its three counts off
    the answer): the loop's every-cycle seal reads only whether the chain
    holds, and the drift walk read the whole journal for it every cycle
    (2026-11-09). The daily heads, the record export, the nightly
    integrity report and the doctor all still ask for it.
    """
    nothing = {"ok": True, "n": 0, "head": None, "broken_at": None,
               "drifted": 0, "unexplained": 0, "missing": 0}
    try:
        rows, at = _plain(conn, "SELECT * FROM forecast_log ORDER BY seq")
    except Exception:                                  # noqa: BLE001
        return nothing
    # A log from before version 2 has no column for a row's version.
    was, link, v = at["prev_hash"], at["hash"], at.get("v")
    v1, v2 = (_itemgetter(*[at[f] for f in fields if f in at])
              for fields in (FORECAST_FIELDS, FORECAST_FIELDS_V2))
    prev, n = GENESIS_HASH, 0
    try:
        for r in rows:
            n += 1
            said = v2 if v is not None and (r[v] or 1) >= 2 else v1
            if r[was] != prev or _link(prev, said(r)) != r[link]:
                seq = r[at["seq"]]
                return {"ok": False, "n": n + sum(1 for _ in rows), "head": None,
                        "broken_at": seq, "verified_through": seq - 1}
            prev = r[link]
    except sqlite3.DatabaseError:                      # the read failed part way
        return nothing
    out = {"ok": True, "n": n, "head": prev if n else None,
           "broken_at": None, "verified_through": n}
    if drift:
        out.update(_forecast_drift(conn))
    return out


def _forecast_drift(conn) -> dict:
    """The sealed forecasts the journal no longer matches. The database puts
    each beside its bet and hands over the pairs that are not alike to the
    letter, a few hundred of 102,000; `_same` judges those, as it judged
    every pair when both tables were read out for it."""
    n = len(DRIFT_FIELDS)
    pairs = _plain(
        conn, "SELECT f.bet_id, b.id, " + ", ".join(f"{t}.{c}" for t in "fb" for c in DRIFT_FIELDS)
        + " FROM forecast_log f LEFT JOIN bets b ON b.id = f.bet_id WHERE b.id IS NULL OR NOT ("
        + " AND ".join(f"f.{c} IS b.{c}" for c in DRIFT_FIELDS) + ")")[0].fetchall()
    try:
        audited = {r[0] for r in conn.execute(
            "SELECT DISTINCT bet_id FROM bets_audit")} if pairs else set()
    except sqlite3.OperationalError:
        audited = set()
    drifted = unexplained = missing = 0
    for bet_id, bet, *both in pairs:
        if bet is None:
            missing += 1
        elif all(_same(a, b) for a, b in zip(both[:n], both[n:])):
            continue
        drifted += 1
        if bet_id not in audited:
            unexplained += 1
    return {"drifted": drifted, "unexplained": unexplained, "missing": missing}


#: What a change-log link covers, in the order it is hashed.
AUDIT_LINK_FIELDS = ("seq", "bet_id", "ts", "action", "reason", "old", "new")


def _audit_hash(prev_hash: str, r) -> str:
    return _link(prev_hash or AUDIT_GENESIS, [r[k] for k in AUDIT_LINK_FIELDS])


def seal_audit(conn) -> int:
    """Chain every unsealed `bets_audit` row, in order. Idempotent."""
    try:
        head = conn.execute("SELECT hash FROM bets_audit WHERE hash IS NOT NULL "
                            "ORDER BY seq DESC LIMIT 1").fetchone()
        rows = conn.execute("SELECT * FROM bets_audit WHERE hash IS NULL "
                            "ORDER BY seq").fetchall()
    except sqlite3.OperationalError:
        return 0
    prev = head["hash"] if head else AUDIT_GENESIS
    for r in rows:
        h = _audit_hash(prev, r)
        conn.execute("UPDATE bets_audit SET prev_hash=?, hash=? WHERE seq=?",
                     (prev, h, r["seq"]))
        prev = h
    conn.commit()
    return len(rows)


def verify_audit_log(conn) -> dict:
    """Recompute the audit chain; report the first break and how many rows
    are still waiting to be sealed."""
    nothing = {"ok": True, "n": 0, "head": None, "broken_at": None, "pending": 0}
    try:
        rows, at = _plain(conn, "SELECT * FROM bets_audit ORDER BY seq")
    except sqlite3.OperationalError:
        return nothing
    was, link = at["prev_hash"], at["hash"]
    said = _itemgetter(*[at[f] for f in AUDIT_LINK_FIELDS])
    prev = AUDIT_GENESIS
    n = pending = 0
    try:
        for r in rows:
            if r[link] is None:
                pending += 1
                continue
            if pending or r[was] != prev or _link(prev, said(r)) != r[link]:
                return {"ok": False, "n": n + pending + 1 + sum(1 for _ in rows), "head": None,
                        "broken_at": r[at["seq"]], "verified_through": n, "pending": pending}
            prev = r[link]
            n += 1
    except sqlite3.OperationalError:                   # the read failed part way
        return nothing
    return {"ok": True, "n": n, "head": prev if n else None, "broken_at": None,
            "verified_through": n, "pending": pending}


def recent_regrades(conn, limit: int = 50) -> dict:
    """Changes to picks that had already SETTLED, newest first, for the
    public record: what changed, from what, to what, and why (when the
    code said). A first grading (open → won) is not a re-grade and is not
    listed; a deletion always is."""
    import json as _json
    # THE FIRST GRADINGS ARE LEFT IN THE DATABASE (2026-11-08). Every grade
    # is an 'update' row here, so the journal's whole grading history came
    # back and had both its JSON halves parsed, every export (4.4 s of the
    # record's 52.7 at 20:08 on 7 November), to keep the few that changed a
    # SETTLED pick. SQLite's own JSON reader drops the rest first, by the
    # loop's own rule below (a row with no new half, or an old status that
    # was already settled); a database without it reads them all, as before.
    try:
        try:
            rows = conn.execute(
                "SELECT * FROM bets_audit WHERE action IN ('update', 'delete') "
                "AND (new IS NULL OR new = '' OR json_extract(old, '$.status') "
                "IN ('won', 'lost', 'push', 'void')) ORDER BY seq DESC").fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc):
                raise
            rows = conn.execute("SELECT * FROM bets_audit WHERE action IN "
                                "('update', 'delete') ORDER BY seq DESC").fetchall()
    except sqlite3.OperationalError:
        return {"n": 0, "recent": []}
    out = []
    for r in rows:
        old = _json.loads(r["old"] or "{}")
        new = _json.loads(r["new"]) if r["new"] else None
        if new is not None and old.get("status") not in ("won", "lost", "push", "void"):
            continue
        changes = ({f: [old.get(f), None] for f in ("status",)} if new is None else
                   {f: [old.get(f), new.get(f)] for f in REGRADE_FIELDS
                    if not _same(old.get(f), new.get(f))})
        if not changes:
            continue
        out.append({"ts": r["ts"], "bet_id": r["bet_id"], "action": r["action"],
                    "reason": r["reason"], "sport": old.get("sport"),
                    "date": old.get("game_day") or old.get("date"),
                    "player": old.get("player"), "market": old.get("market"),
                    "side": old.get("side"), "line": old.get("line"),
                    "changes": changes})
    return {"n": len(out), "recent": out[:limit]}


def _db_dir(conn) -> Path | None:
    try:
        f = conn.execute("PRAGMA database_list").fetchone()[2]
    except Exception:                                  # noqa: BLE001
        return None
    return Path(f).parent if f else None


HEADS_FILE = "forecast_heads.jsonl"


def recent_heads(conn, n: int = 30) -> list:
    """The last `n` daily chain heads written by `record_heads`."""
    import json as _json
    d = _db_dir(conn)
    path = d / HEADS_FILE if d else None
    if not path or not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines()[-n:]:
        try:
            out.append(_json.loads(line))
        except ValueError:
            continue
    return out


def record_heads(conn, post: bool = True) -> dict | None:
    """Once per UTC day: write both chain heads to `forecast_heads.jsonl`
    beside the ledger, and post them outside the box when
    `QB_HEADS_WEBHOOK` is set (a Discord-style webhook: JSON `content`).

    An archive the operator keeps beside the journal proves nothing on its
    own — whoever can rewrite the journal can rewrite the file — which is
    why the post exists and why the heads also ride the public
    `record.json`, where anyone can save them. Returns the entry written,
    or None when today's is already there."""
    import json as _json
    import os
    d = _db_dir(conn)
    if d is None:
        return None
    # TODAY'S HEADS ARE CHECKED WHEN THEY ARE WRITTEN, NOT ON EVERY CYCLE
    # (2026-11-09). The day's entry was looked for only after both chains
    # had been sealed and walked end to end, so every cycle of the loop
    # walked both twice (the seal step walks them just before this), and
    # threw the second walk away on every cycle but the day's first.
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    last = recent_heads(conn, 1)
    if last and last[-1].get("day") == day:
        return None
    seal_forecasts(conn)
    seal_audit(conn)
    f, a = verify_forecast_log(conn), verify_audit_log(conn)
    entry = {"day": day, "at": _utc_now_iso(),
             "forecast_head": f.get("head"), "forecast_n": f.get("n"),
             "audit_head": a.get("head"), "audit_n": a.get("n"),
             "ok": bool(f.get("ok") and a.get("ok")),
             "drifted": f.get("drifted"), "unexplained": f.get("unexplained")}
    with open(d / HEADS_FILE, "a", encoding="utf-8") as fh:
        fh.write(_json.dumps(entry, sort_keys=True) + "\n")
    url = os.environ.get("QB_HEADS_WEBHOOK", "").strip()
    if post and url:
        try:
            import urllib.request
            body = _json.dumps({"content": (
                f"Qellys Book chain heads {day}: forecasts {entry['forecast_n']} "
                f"head {entry['forecast_head']} · changes {entry['audit_n']} "
                f"head {entry['audit_head']}")}).encode("utf-8")
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as exc:                       # noqa: BLE001
            print(f"  ⚠️  chain heads not posted ({type(exc).__name__}) — "
                  f"kept in {HEADS_FILE}")
    return entry


def integrity_report(conn) -> dict:
    """Everything the nightly check asks of the journal: both chains
    verify, the audit triggers are still installed, and how many sealed
    forecasts drifted without a logged change."""
    names = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='trigger'")}
    return {"triggers": all(t in names for t in AUDIT_TRIGGERS),
            "forecast": verify_forecast_log(conn),
            "audit": verify_audit_log(conn)}


def _prereg_block(conn) -> dict:
    """Preregistered tests, evaluated against the journal.

    Registered forward on Ethan's instruction (2026-08-13) after
    `gradecheck` declined to convict the B+ bucket: 2.1 standard errors
    is not enough when the bucket was chosen for looking bad. See
    engine/prereg.py for the three properties that make it a
    preregistration rather than a note.
    """
    try:
        from . import prereg
        # `prereg.ROW_SQL`, not a copy of it. This query and the one in
        # launch.py had drifted — `market` was added here and not there —
        # and a market-scoped test filtered its whole population away on
        # the path that did not have it.
        return {"tests": prereg.report(prereg.rows_for(conn))}
    except Exception:                                         # noqa: BLE001
        return {"tests": []}


def _hypothesis_lab_block() -> dict:
    """The stored hypothesis-lab state, for export_json. Store-read only —
    a missing store is the designed empty state, never a failure."""
    try:
        from . import hypotheses as hyp
        store = hyp.load()
        hyps = store.get("hypotheses") or []
        return {
            "generated": store.get("generated"),
            "retested": store.get("retested"),
            "model": store.get("model"),
            "hypotheses": hyps,
            "watchlist": store.get("watchlist") or [],
            "n_confirmed": sum(1 for h in hyps
                               if h.get("status") == "confirmed"),
            "n_rejected": sum(1 for h in hyps
                              if h.get("status") == "rejected"),
            "n_collecting": sum(1 for h in hyps
                                if h.get("status") == "collecting"),
            "n_closed": sum(1 for h in hyps
                            if h.get("action") == "close"),
        }
    except Exception:                              # noqa: BLE001
        return {"hypotheses": [], "watchlist": [], "n_confirmed": 0,
                "n_rejected": 0, "n_collecting": 0, "n_closed": 0}


def restated_performance(conn, sport: str | None = None,
                         since: str | None = None) -> dict:
    """The same graded picks, re-sized on TODAY's staking scale.

    The official record is receipts — stakes as the bets were actually
    made, including the era when every path sized off a twenty-unit
    ruler and a conviction play weighed the same as a lottery ticket.
    This view answers Ethan's question about that era honestly: what
    would the record and ROI read if every settled pick had been priced
    and staked by the CURRENT model? Read-only, computed fresh from
    journaled probability, price and grade — history itself is never
    edited.

    TWO changes are replayed, and the second is the one that moves it.

    * The stake: the price ladder, 1u = 1% of bankroll, no grade cap.
    * The CLAIM: the selection haircut. This is the important one.
      Re-sizing alone answers "what if we had bet these differently",
      which is a smaller question than the one worth asking — the
      haircut changes WHICH bets exist, because a probability shifted
      down by nine points stops clearing break-even at its own price and
      Kelly refuses it outright. Restating the stakes while leaving the
      claims uncorrected would describe a model that never existed:
      today's sizing on yesterday's optimism.

    A pick today's Kelly refuses at its HAIRCUT probability and journaled
    price is EXCLUDED and counted, because today's model would not have
    made that bet at all.

    WHAT THIS IS NOT. It is not the record and the page must never let it
    be read as one. Ethan, 2026-08-16: "our roi shows the right number
    ... it should get better with our changes." The record cannot get
    better from a code change — those bets were made at those stakes and
    the money moved. What CAN answer their question is this: the same
    nights, priced by the model we have now. If the changes are worth
    anything, the gap between this line and the record is where it shows
    up first — long before enough new bets settle to prove it forward.

    MAIN only, exactly like performance(): the headline record describes
    the picks the model stands behind, and the long-shot dimes have their
    own bucket with their own scoreboard — blending them back in here
    would re-create, in the restated view, the exact pollution the
    buckets exist to prevent.
    """
    from .odds import american_to_decimal
    from .selectionfit import apply_haircut
    from .staking import kelly_units
    q = ("SELECT sport, status, odds, hit_prob, grade FROM bets "
         "WHERE status IN ('won','lost','push') "
         f"AND category IN ({','.join('?' * len(BOOK))})")
    args: list = list(BOOK)
    if sport:
        q += " AND sport=?"
        args.append(sport)
    else:
        # The same rule as `performance`, which this is the re-sized
        # twin of: pooled leaves the bench out, scoped answers in full.
        _b, _ba = off_record_sql()
        q += _b
        args += list(_ba)
    # Same window as the record it sits beside. This line's whole job is
    # to be COMPARED with the headline — "the same nights, priced by the
    # model we have now" — and two lines drawn over different nights are
    # not a comparison.
    if since:
        q += " AND date >= ?"
        args.append(since)
    wins = losses = pushes = excluded = 0
    staked = net = 0.0
    for b in conn.execute(q, args):
        p, odds = b["hit_prob"], b["odds"]
        if p is None or odds is None or not 0.0 < float(p) < 1.0:
            excluded += 1
            continue
        # The haircut FIRST, on the sport that bet was made in. Applying
        # it here and not at all is the difference between "what if we
        # had sized these differently" and "what would today's model have
        # done" — and only the second is worth printing beside a record.
        p = apply_haircut(str(b["sport"] or "").lower(), float(p))
        # The grade no longer scales a stake — the price does (see
        # engine/staking.py's ladder). It still picks the Kelly fraction
        # used as the VETO, which is the only job it has left here.
        grade = str(b["grade"] or "")
        frac = 0.5 if grade == "A+" else 0.25
        stake = kelly_units(float(p), int(odds), frac)
        if stake <= 0:
            excluded += 1
            continue
        if b["status"] == "push":
            pushes += 1
            continue
        staked += stake
        if b["status"] == "won":
            wins += 1
            net += stake * (american_to_decimal(int(odds)) - 1.0)
        else:
            losses += 1
            net -= stake
    return {"settled": wins + losses + pushes, "wins": wins,
            "losses": losses, "pushes": pushes,
            "units_staked": round(staked, 2), "net_units": round(net, 2),
            "roi": (net / staked) if staked else 0.0,
            "excluded": excluded}


def _prose_block() -> dict:
    """The prose lanes' stored output, for export_json. Store-read only —
    the export path must never be able to spend a token — and guarded so a
    missing store never costs the export."""
    try:
        from . import prose
        return prose.site_block()
    except Exception:                              # noqa: BLE001
        return {}


def _loss_patterns_block(conn) -> dict:
    """The miner's view of this journal, for export_json: the one the settle
    pass's learning step saved (losspatterns.refresh, after fresh grades and
    at most hourly), which is the one every board's veto reads; mined here
    only while nothing is saved. Guarded like every other block: a mining
    failure must never cost the export.

    READ, NOT RE-MINED (2026-11-08), as `_selection_haircut_block` reads its
    store: the page shows the closures picks are actually refused under. It
    re-mined the whole journal every export instead, 9.9 s of the record's
    52.7 at 20:08 on 7 November, every ten minutes, to show a result the
    vetoes would not use until the next learning step saved it."""
    try:
        from . import losspatterns as lp
        stored = lp.load()
        if isinstance(stored, dict) and "findings" in stored and "closed" in stored:
            return stored
        return lp.mine(lp.records_from_ledger(conn))
    except Exception:                              # noqa: BLE001
        return {"n_records": 0, "tested": 0, "findings": [], "closed": []}


def _board_learning_block() -> dict:
    """engine/boardlearn's last report. Guarded: never costs the export."""
    try:
        from . import boardlearn
        return boardlearn.report()
    except Exception:                              # noqa: BLE001
        return {}


def _selection_haircut_block() -> dict:
    """selectionfit's stored verdict, for export_json.

    Reads the STORE rather than refitting, so the page always shows the
    correction the board was actually priced with. Refitting here would
    print a number no pick has ever been sized on — which is the exact
    kind of "true but not what happened" the Record page exists to avoid.
    """
    try:
        from . import selectionfit
        return selectionfit.report()
    except Exception:                              # noqa: BLE001
        return {}


def learning_coverage(conn, st: dict) -> dict:
    """Every tracked sport's place in the learning ladder — including the
    sports that have NO row in it, which is the whole point.

    Ethan, 2026-09-14, reading "The model tunes itself": "It's only
    showing mlb and nothing about nfl or CFB ... We need to make sure
    nfl and CFB is getting the same treatment the mlb gets." The
    treatment IS the same — the journal fitter needs `MIN_SAMPLES`
    graded bets per market before it fits a temperature, and the NFL's
    prop corrections must be fitted on book-priced pairs
    (`engine.propcal`) or the market runs uncorrected — but the page
    showed only the sports that had cleared those floors, so a sport
    that had not looked untreated instead of early. This block says,
    per sport and per market, which floor it is under and how far from
    it, from the journal's own counts and the prop calibrator's stored
    pairs. Never a bare absence.
    """
    from .journalfit import MIN_SAMPLES as JOURNAL_MIN
    per: dict = {}
    try:
        for r in conn.execute(
                "SELECT sport, market, COUNT(*) AS n FROM bets "
                "WHERE status IN ('won','lost') AND hit_prob IS NOT NULL "
                "GROUP BY sport, market"):
            per[(str(r["sport"] or ""), str(r["market"] or ""))] = int(r["n"] or 0)
    except Exception:                              # noqa: BLE001
        per = {}
    tuned = {(m.get("sport"), m.get("market")): m for m in (st.get("markets") or [])}
    book: dict = {}
    book_need = None
    try:
        from . import propcal
        pairs = propcal.load_pairs()
        book = {m: len(v) for m, v in (pairs.get("markets") or {}).items()}
        book_need = int(propcal.MIN_BOOK_PAIRS)
    except Exception:                              # noqa: BLE001
        book, book_need = {}, None
    out: dict = {}
    for sp in TRACKED_SPORTS:
        markets: dict = {}
        names = {m for (s, m) in per if s == sp} | {m for (s, m) in tuned if s == sp}
        if sp == "nfl":
            names |= set(book)
        for m in sorted(names):
            n = per.get((sp, m), 0)
            row: dict = {"journal_n": n, "need": int(JOURNAL_MIN)}
            if (sp, m) in tuned:
                row["state"] = "tuned"
                row["note"] = tuned[(sp, m)].get("reading") or "tuned"
            elif sp == "nfl" and book_need is not None and m in book:
                row["book_pairs"], row["book_need"] = book[m], book_need
                if book[m] < book_need:
                    row["state"] = "uncorrected"
                    row["note"] = (f"against the close: {book[m]} of {book_need} "
                                   f"book-priced pairs — runs uncorrected until "
                                   f"the harvest fills it")
                else:
                    row["state"] = "fit due"
                    row["note"] = "book-priced pairs on file; the weekly refit fits it"
            elif n < JOURNAL_MIN:
                row["state"] = "collecting"
                row["note"] = f"collecting: {n} of {JOURNAL_MIN} graded journal bets"
            else:
                row["state"] = "fit due"
                row["note"] = f"{n} graded journal bets — the next settle pass fits it"
            markets[m] = row
        out[sp] = {
            "settled": sum(n for (s, _m), n in per.items() if s == sp),
            "tuned": sum(1 for r in markets.values() if r["state"] == "tuned"),
            "collecting": sum(1 for r in markets.values() if r["state"] != "tuned"),
            "markets": markets,
        }
    return out


def _with_coverage(st: dict, conn) -> dict:
    try:
        st = dict(st or {})
        st["coverage"] = learning_coverage(conn, st)
    except Exception:                              # noqa: BLE001
        pass
    return st


def _with_records(hl: dict, conn) -> dict:
    """The hypothesis lab's per-sport record counts and the floor a claim
    needs, so a sport with no hypothesis can say how far it is from one
    instead of reading as skipped."""
    try:
        from .losspatterns import MIN_N
        hl = dict(hl or {})
        counts = {sp: 0 for sp in TRACKED_SPORTS}
        for r in conn.execute(
                "SELECT sport, COUNT(*) AS n FROM bets WHERE status IN "
                "('won','lost') AND hit_prob IS NOT NULL GROUP BY sport"):
            if r["sport"] in counts:
                counts[r["sport"]] = int(r["n"] or 0)
        hl["coverage"] = counts
        hl["min_n"] = int(MIN_N)
    except Exception:                              # noqa: BLE001
        pass
    return hl


def _self_tuning_block() -> dict:
    """self_tuning_report with its own history connection, for export_json.

    Guarded because export runs everywhere — settle passes, CI, fresh
    clones with no stats DB. sqlite would invent an empty file on connect,
    which is harmless here (trend simply returns nothing), but a raise
    must never cost the record export."""
    try:
        from . import db as hist_db
        h = hist_db.connect()
        try:
            return self_tuning_report(h)
        finally:
            h.close()
    except Exception:                              # noqa: BLE001
        return self_tuning_report(None)


def self_tuning_report(hist_conn=None) -> dict:
    """The learning loop, made visible.

    Everything reported here already happens nightly with no human in it:
    ``calibrate.fit`` reads every settled bet, refits one temperature per
    market (T > 1 pulls probabilities toward 50% — the model ran hot;
    T < 1 pushes them out — it ran shy), a fit that runs to the edge of its
    search range closes that market by itself, and ``calibhistory`` stamps
    every sweep with the commit that produced it so "is it getting better"
    has an answer with causes attached.

    None of that was on the site. A learning loop nobody can see is
    indistinguishable from a static model — and worse, the honest answer to
    "does this thing adjust to its own results?" was YES while every page
    implied nothing of the sort. This block is that answer, rendered.
    """
    import json

    from . import calibrate as cal
    out = {"markets": [], "trend": {}, "last_refit": None,
           "closed": [], "improving": 0, "tracked": 0}
    # calibrate.load() is the runtime accessor and deliberately strips the
    # stored file to {key: (temperature, intercept)} — all the correction
    # path needs. This report needs the whole fit record (samples, Brier
    # before/after), so it reads the file save() wrote. cal.DEFAULT_PATH is
    # read at call time on purpose: a default argument freezes at import
    # and silently ignores a repointed path (tests, tools).
    stored: dict = {}
    try:
        p = Path(cal.DEFAULT_PATH)
        if p.is_file():
            raw = json.loads(p.read_text())
            if isinstance(raw, dict):
                stored = raw
    except (ValueError, OSError):
        stored = {}
    for key, d in sorted(stored.items()):
        if not isinstance(d, dict):
            continue
        try:
            t = float(d["temperature"])
        except (KeyError, TypeError, ValueError):
            continue
        k_sport, _, k_market = key.partition(":")
        sport = d.get("sport") or (k_sport if k_market else "")
        market = d.get("market") or k_market or key
        boundary = t <= cal.GRID_MIN + 1e-9 or t >= cal.GRID_MAX - 1e-9
        if boundary:
            # The fitter wanted a bigger correction than the search allows:
            # its own way of saying "unreliable here, not merely
            # miscalibrated". is_reliable() reads the same signal and the
            # engines hard-pass the market — no human decided that.
            out["closed"].append({"sport": sport, "market": market})
        out["markets"].append({
            "sport": sport, "market": market,
            "temperature": round(t, 3),
            "samples": int(d.get("samples", 0) or 0),
            "brier_before": d.get("brier_before"),
            "brier_after": d.get("brier_after"),
            "at_boundary": boundary,
            "reading": ("closed by its own fit" if boundary
                        else "ran hot — tempered toward 50%" if t > 1.05
                        else "ran shy — pushed outward" if t < 0.95
                        else "clean"),
        })
    try:
        mt = Path(cal.DEFAULT_PATH).stat().st_mtime
        out["last_refit"] = datetime.datetime.fromtimestamp(mt)\
            .isoformat(timespec="seconds")
    except OSError:
        pass
    # Rung two: the recency-dial fits (engine/formfit.py) — the model's
    # own recipe, refit from outcomes. "Default kept" rows ship too: a
    # dial the record examined and left alone is part of the story.
    try:
        from . import formfit as ff
        out["weights"] = ff.report(ff.DEFAULT_PATH)
    except Exception:                              # noqa: BLE001
        out["weights"] = []
    # Rung three: per-player memory (engine/playerfit.py) — who the blend
    # misreads, with "memory off" rows shipped too: a memory the record
    # tried and rejected is part of the story.
    try:
        from . import playerfit as pfit
        out["players"] = pfit.report(pfit.DEFAULT_PATH)
    except Exception:                              # noqa: BLE001
        out["players"] = []
    if hist_conn is not None:
        try:
            from . import calibhistory as ch
            for sport in sorted({m["sport"] for m in out["markets"]
                                 if m["sport"]} or {"mlb"}):
                tr = ch.trend(hist_conn, sport)
                if tr:
                    out["trend"][sport] = tr
                    out["improving"] += sum(1 for v in tr.values()
                                            if v.get("improved"))
                    out["tracked"] += len(tr)
        except Exception:                          # noqa: BLE001
            pass
    return out


def _replay_summary() -> dict:
    """The last Lab run's public summary; `{}` when absent or unreadable."""
    try:
        from .lab import published_summary
        return published_summary()
    except Exception as exc:                                  # noqa: BLE001
        # Not {} — that is what "the Lab has not run yet" looks like.
        return {"unreadable": type(exc).__name__}


def calibration_splits(conn, category: str = "main", since: str | None = None,
                       sport: str | None = None, min_n: int = SPLIT_MIN_N) -> dict:
    """Calibration broken out by market and by horizon.

    The study's fifth lesson: calibration degrades on thin markets and on
    long horizons, and an aggregate hides both. A model reading three points
    hot on total bases and three cold on strikeouts averages to a line that
    looks perfect and is not — the same argument that already split this
    report by sport, applied one level down.

    Two honesty rules, both about not over-claiming from a small board:

      * a split needs ``min_n`` graded picks to get a row at all, and the
        ones that don't clear it are COUNTED and reported rather than
        silently dropped, so "we only show four of eleven markets" is
        visible;
      * if every pick lands in one horizon bucket, the horizon split is
        returned with ``degenerate: True``. That is the true answer for a
        board that only bets tonight, and it should read as a fact about our
        betting rather than as a chart with one bar.
    """
    base = dict(category=category, since=since, sport=sport)

    markets: list[dict] = []
    q = ("SELECT market, COUNT(*) n FROM bets WHERE status IN ('won','lost') "
         "AND category=? AND hit_prob IS NOT NULL")
    args: list = [category]
    if since:
        q += " AND date >= ?"
        args.append(since)
    if sport:
        q += " AND sport=?"
        args.append(sport)
    q += " GROUP BY market ORDER BY n DESC"
    counts = conn.execute(q, args).fetchall()
    held_back = 0
    for r in counts:
        if (r["n"] or 0) < min_n:
            held_back += 1
            continue
        rep = calibration(conn, market=r["market"], **base)
        if rep.get("n"):
            rep["market"] = r["market"]
            markets.append(rep)

    horizons: list[dict] = []
    for label, lo, hi in HORIZON_BUCKETS:
        rep = calibration(conn, horizon=(lo, hi), **base)
        if rep.get("n"):
            rep["label"] = label
            rep["lo_days"] = lo
            rep["hi_days"] = hi
            horizons.append(rep)
    occupied = [h for h in horizons if h["n"] >= min_n]

    return {
        "markets": markets,
        "markets_held_back": held_back,
        "min_n": min_n,
        "horizons": horizons,
        # One bucket holding everything is not a distribution. Say so.
        "horizon_degenerate": len(occupied) < 2,
    }


# Account-health scoring weights — how much each behavior pattern
# contributes to a book's 0–100 limit-risk estimate. They sum to 100.
HEALTH_MIN_BETS = 5
HEALTH_W_CLV = 40          # books limit closing-line beaters first
HEALTH_W_CONCENTRATION = 20  # living in one low-limit prop market
HEALTH_W_PROP_MIX = 15     # a book of nothing but props has no cover
HEALTH_W_STAKES = 13       # precise, model-sized stakes read sharp
HEALTH_W_VOLUME = 12       # sheer graded volume at one shop

#: Signals a risk desk uses that this journal structurally cannot see. Named
#: rather than omitted: a score that quietly drops four of seven inputs
#: implies a completeness it does not have, and the reason each one is
#: missing is different and worth saying.
HEALTH_BLIND_SPOTS = [
    ("Bet timing after a line move",
     "we know when WE published a pick, not when you placed a bet — "
     "deriving one from the other would be inventing a number"),
    ("Promo and free-bet behavior", "not tracked; this tool takes no money"),
    ("Funding pattern (money in and out)", "same — no account is linked, by design"),
    ("Device, IP and browser fingerprint",
     "deliberately out of scope: watching these is how you'd be tempted to "
     "spoof them, and that is account fraud rather than bankroll management"),
]


#: Journal "books" no risk desk sits behind, left off the account-health cards: a game bet journaled at the best
#: price across books ("best") was placed at no one book, and the Record page drew a limit-risk card for a book
#: called "best", with advice for it (27 November 2026). "?" is a row with no book at all.
HEALTH_NOT_BOOKS = ("best", "?")


def _market_said(key: str) -> str:
    """A journal market id said in a sentence, in engine/markets' words: "pass_yds" → "passing yards",
    "anytime_td" → "anytime TD" (an abbreviation keeps its capitals). The Record page's card said the id itself,
    "57% of volume is pass_yds" (27 November 2026); the My Bets card already said words (app.js MB_PROP_WORDS)."""
    return " ".join(w if w[:2].isupper() else w.lower() for w in _markets.label(key).split())


def account_health(conn, since: str | None = None) -> dict:
    """Estimate, per book, how 'sharp' this journal looks to a risk desk.

    Books don't publish limit criteria, but the patterns they act on are
    well known: consistently beating the close, hammering one prop market,
    and precise non-round stakes. This scores OUR OWN journaled behavior
    against those patterns — 0 (recreational-looking) to 100 (walking
    limit-risk) — with the drivers and the concrete actions that would
    lower it. It is inference from our own betting record, nothing more:
    no insider knowledge of any book's actual risk rules."""
    q = ("SELECT * FROM bets WHERE status IN ('won','lost','push') "
         "AND category='main'")
    args: list = []
    if since:
        q += " AND date >= ?"
        args.append(since)
    bets = conn.execute(q, args).fetchall()
    by_book: dict[str, list] = {}
    for b in bets:
        by_book.setdefault(b["book"] or "?", []).append(b)

    books = []
    for book, rows in by_book.items():
        if len(rows) < HEALTH_MIN_BETS or book in HEALTH_NOT_BOOKS:
            continue
        # CLV beat rate — the strongest limit signal a book can see.
        clvs = [c for c in (_bet_clv(b) for b in rows) if c is not None]
        beat_rate = (sum(1 for c in clvs if c > 0) / len(clvs)) if clvs else None
        clv_pts = (beat_rate if beat_rate is not None else 0.5) * HEALTH_W_CLV
        # Market concentration — share of volume in the single busiest market.
        mkts: dict[str, int] = {}
        for b in rows:
            mkts[b["market"] or "?"] = mkts.get(b["market"] or "?", 0) + 1
        top_market, top_n = max(mkts.items(), key=lambda kv: kv[1])
        conc = top_n / len(rows)
        conc_pts = conc * HEALTH_W_CONCENTRATION
        # Product mix — share of volume in player props rather than main
        # lines. A DIFFERENT signal from concentration, and the pair is why
        # both are scored: "40% of volume is home runs" is concentration,
        # "94% of volume is props" is mix, and a book spread evenly across
        # eight prop markets scores clean on the first while being exactly
        # the profile the study describes. Props and niche markets carry the
        # lowest limits, so they are where limiting starts before it spreads.
        prop_n = sum(1 for b in rows if (b["market"] or "") not in GAME_MARKETS)
        prop_share = prop_n / len(rows)
        mix_pts = prop_share * HEALTH_W_PROP_MIX
        # Stake pattern — fraction of dollar stakes that aren't round $5s.
        staked = [b["stake_dollars"] for b in rows if b["stake_dollars"]]
        sharp_stakes = (sum(1 for s in staked if abs(s / 5.0 - round(s / 5.0)) > 1e-9)
                        / len(staked)) if staked else 0.0
        stake_pts = sharp_stakes * HEALTH_W_STAKES
        # Volume exposure — graded bets at this one shop, saturating at 100.
        vol_pts = min(len(rows) / 100.0, 1.0) * HEALTH_W_VOLUME

        score = round(clv_pts + conc_pts + mix_pts + stake_pts + vol_pts)
        band = "low" if score < 35 else ("moderate" if score <= 65 else "elevated")

        drivers = []
        if beat_rate is not None:
            drivers.append(f"beats the close on {beat_rate:.0%} of tracked bets"
                           + (" — the #1 pattern risk desks act on"
                              if beat_rate >= 0.55 else ""))
        said = _market_said(top_market)
        drivers.append(f"{conc:.0%} of volume is {said}")
        if prop_share >= 0.8:
            drivers.append(f"{prop_share:.0%} of volume is player props — the "
                           "lowest-limit markets on the board, and where "
                           "limiting starts before it spreads")
        elif prop_share <= 0.4:
            drivers.append(f"{1 - prop_share:.0%} of volume is main lines, which "
                           "is the deepest, most tolerant part of the book")
        if sharp_stakes > 0.5:
            drivers.append("stakes are precise model-sized amounts, not round numbers")
        actions = []
        if conc >= 0.5:
            # A main line on top is told to spread out, not to add main lines: "mix in main-line bets
            # (sides/totals) so spread isn't 53% of your volume here" was the card's advice to a book that was
            # all main lines already.
            actions.append(f"mix in other markets so {said} isn't {conc:.0%} of your volume here"
                           if top_market in GAME_MARKETS else
                           f"mix in main-line bets (sides/totals) so {said} isn't {conc:.0%} of your volume here")
        elif prop_share >= 0.8:
            # Only when concentration DIDN'T already say it — otherwise the
            # card gives the same advice twice in two different sentences.
            actions.append("add sides and totals — spread across eight prop "
                           "markets still reads as an all-props account, and "
                           "main lines are where a book has room to take you on")
        if sharp_stakes > 0.5:
            actions.append("round stakes to the nearest $5 — precision costs "
                           "almost nothing in EV and reads recreational")
        if len(by_book) == 1:
            actions.append("open a second book and split volume — one outlet "
                           "is a single point of failure")
        if score > 65:
            actions.append("route your most limit-prone plays (props with big "
                           "CLV) to the book you care least about keeping")
        books.append({
            "book": book, "bets": len(rows), "score": score, "band": band,
            "beat_close_rate": round(beat_rate, 3) if beat_rate is not None else None,
            "avg_clv": round(sum(clvs) / len(clvs), 3) if clvs else None,
            "top_market": top_market, "top_market_said": said, "concentration": round(conc, 3),
            "prop_share": round(prop_share, 3),
            "sharp_stake_rate": round(sharp_stakes, 3),
            "drivers": drivers, "actions": actions})
    books.sort(key=lambda d: -d["score"])
    return {
        "books": books,
        "disclaimer": ("Inferred from this site's own journaled picks — "
                       "an estimate of how sharp our action looks, not "
                       "knowledge of any sportsbook's actual risk rules, "
                       "and nothing about any reader's account."),
        # Shipped WITH the score, not buried under it. Four of the seven
        # signals a risk desk uses are not in this number, and a reader who
        # can't see which ones will over-trust it.
        "blind_spots": [{"signal": s, "why": w} for s, w in HEALTH_BLIND_SPOTS],
    }


def longshot_report(conn, since: str | None = None) -> dict:
    """The Long Shots scoreboard.

    The W-L / ROI record covers ONLY ``category='longshot'`` — the board's
    actual picks. The calibration readout ("does the model's claimed
    probability beat the books' implied?") deliberately spans picks AND the
    watchlist: it is a measurement, and the bigger sample is what made the
    MIN_MODEL_PROB quartile analysis possible. The watchlist's own burn
    rate is reported separately so nobody mistakes it for a record.
    """
    # `since` REACHES EVERY QUERY, not just the signature. This accepted
    # the parameter and used it nowhere — so the epoch-scoped export
    # shipped an all-time Long Shots record directly under the page's
    # "record shown from <epoch>" disclosure, the exact headline/panel
    # disagreement the 2026-08-23 "EVERYTHING" pass was for. Found in the
    # 2026-08-24 six-day review.
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    p = performance(conn, category="longshot", since=since)
    row = conn.execute(
        "SELECT COUNT(*) AS n, AVG(hit_prob) AS model_p, "
        "AVG(100.0 / (odds + 100.0)) AS implied_p, "
        "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) AS actual_p "
        "FROM bets WHERE category IN ('longshot', 'longshot_watch') "
        "AND status IN ('won','lost') AND odds > 0" + win, wargs).fetchone()
    p["calibration_n"] = row["n"] or 0
    p["avg_model_prob"] = round(row["model_p"], 4) if row["model_p"] is not None else None
    p["avg_implied_prob"] = round(row["implied_p"], 4) if row["implied_p"] is not None else None
    p["actual_hit_rate"] = round(row["actual_p"], 4) if row["actual_p"] is not None else None
    p["recent"] = recent_settled(conn, limit=15, category="longshot",
                                 since=since)
    # The watchlist sample, kept visibly apart: every real-priced homer on
    # the slate, graded at a nominal flat stake purely to tune the model.
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(status='won'), 0) AS w, "
        "COALESCE(SUM(pnl_units), 0) AS u, COALESCE(SUM(stake_units), 0) AS s "
        "FROM bets WHERE category='longshot_watch' "
        "AND status IN ('won','lost')" + win, wargs).fetchone()
    p["watch"] = {
        "graded": row["n"] or 0, "wins": row["w"] or 0,
        "net_units": round(row["u"], 2),
        "roi": round(row["u"] / row["s"], 4) if row["s"] else 0.0,
        # Open picks are not windowed: a pick is open NOW whatever day
        # it was journaled, and hiding pre-epoch open bets would make the
        # count disagree with the settle loop that still owes them.
        # …but NOT the bench. This is the one place the window and the
        # league filter part company, and riding them on the same string
        # is exactly how this count kept a benched league after every
        # other figure had dropped it.
        "open": conn.execute(
            "SELECT COUNT(*) FROM bets WHERE category='longshot_watch' "
            "AND status='open'" + _bench, _bargs).fetchone()[0],
    }
    # Which long-shot markets carry the bucket, and at what price. Average
    # odds matter here in a way they don't for the main record: a +250
    # board and a +900 board that both hit 12% are wildly different bets.
    row = conn.execute(
        "SELECT COUNT(*) n, AVG(odds) avg_odds, MIN(odds) min_odds, "
        "MAX(odds) max_odds FROM bets WHERE category='longshot' "
        "AND status IN ('won','lost')" + win, wargs).fetchone()
    p["avg_odds"] = round(row["avg_odds"]) if row["avg_odds"] is not None else None
    p["odds_range"] = ([row["min_odds"], row["max_odds"]]
                       if row["n"] else None)
    p["by_sport"] = {}
    # Each league's price break-even beside what we said (`said`, `breakeven`), so the Long Shots page leads with its
    # own line in the Record's language (the December audit's section 11, `product_lines`).
    be: dict = {}
    for r in conn.execute("SELECT sport, odds FROM bets WHERE category='longshot' "
                          "AND status IN ('won','lost')" + win, wargs):
        x = implied_breakeven(r["odds"])
        if x is not None:
            be.setdefault(r["sport"], []).append(x)
    for r in conn.execute(
            "SELECT sport, COUNT(*) n, SUM(status='won') w, AVG(hit_prob) said, "
            "COALESCE(SUM(pnl_units),0) u FROM bets WHERE category='longshot' "
            "AND status IN ('won','lost')" + win + " GROUP BY sport", wargs):
        xs = be.get(r["sport"]) or []
        p["by_sport"][r["sport"]] = {"n": r["n"], "w": r["w"],
                                     "net_u": round(r["u"], 2),
                                     "said": round(r["said"], 4) if r["said"] is not None else None,
                                     "breakeven": round(sum(xs) / len(xs), 4) if xs else None}
    return p


#: Settled rows before this report will offer a verdict at all.
#:
#: DERIVED, NOT PICKED. The question is whether a claimed hit rate is
#: true, and the standard error on a rate is sqrt(p(1-p)/n), worst at
#: p=0.5. To resolve a ten-point calibration gap at two standard errors:
#: n = (2 * 0.5 / 0.10)^2 = 100. Below that the report says so and
#: refuses the verdict, because the alternative is what this codebase has
#: now done three times — reading the first dozen settled rows as a
#: finding and building on it.
LIKELY_VERDICT_N = 100

#: THE LEAGUES WHOSE LIKELIHOOD BOARD IS STAKED WITH REAL MONEY.
#:
#: Ethan, 2026-09-19, having been shown the number and asked: *"yeah id
#: rather stake regardless."* His call, made with the arithmetic in
#: front of him, and it is written here rather than implied so nobody
#: later reads this book's existence as evidence that it cleared a bar.
#:
#: IT DID NOT CLEAR A BAR. What the MLB paper record actually showed on
#: the day this was switched on:
#:
#:     586 settled, 407-179, claimed 66.4% and hit 69.5%
#:     paper ROI +2.1% at an implied average price of -213
#:     standard error +/-2.8%  ->  z = 0.75
#:     95% interval  -3.4% .. +7.6%
#:
#: Zero is inside that interval. For +2.1% to reach the z >= 2.0 the
#: stale book must clear before IT is allowed to stake, this board would
#: need roughly 4,200 settled rows — seven times what it has. And the
#: per-band shape argues against the board as a unit at all:
#:
#:     45-60%   125 settled   -3.9%
#:     60-75%   394 settled   +6.4%
#:     75-101%   67 settled  -12.0%
#:
#: Every dollar of the headline lives in one band, and the MOST
#: confident band is the worst. A real edge usually strengthens where
#: the model is surest.
#:
#: WHY IT IS ITS OWN BOOK. `performance` reads ('main','paper'), so
#: nothing here can move the Edge book's ROI, its curve or its verdict.
#: A signal this thin must be able to fail in public without taking the
#: honest number down with it — and if it pays, it will have done so on
#: its own line, which is worth more than a footnote in someone else's.
#: EXTENDED 2026-09-19, same conversation: *"after that do this for all
#: the other sports with most likely paper bets."*
#:
#: MLB is the only one of these with a record worth the name. The others
#: were switched on by the same instruction, and the honest note is that
#: their samples are far smaller — the football seasons are two and three
#: weeks old — so for most of them this is not "a thin edge staked
#: anyway", it is a board with no settled record at all being staked from
#: the start. `homecheck.py record` prints each league's n, ROI and z so
#: that is visible rather than assumed.
#: WNBA LEFT THIS LIST ON 2026-09-21, benched with the rest of its
#: record (see `BENCHED_SPORTS`). "Make it all paper" means no WNBA money
#: anywhere, and this board stakes 0.25u of real dollars — leaving it
#: here would have kept baseball-sized money on the one league Ethan
#: asked to stop paying for.
LIKELY_LIVE_SPORTS = ("mlb", "nfl", "cfb", "nba")

#: Flat, and SMALLER than the stale book's promoted stake (0.5u).
#:
#: Flat because the evidence is a flat-stake paper ROI; Kelly would size
#: on a win probability the band table above shows is worst exactly
#: where it is highest. Smaller because that book cleared its bar and
#: this one is going live below its own.
LIKELY_LIVE_STAKE = 0.25

#: Its own bucket, so the paper history is never rewritten by the thing
#: it licensed — the same rule the stale promotion is tested on. The 586
#: settled rows stay `likely` and keep answering the question they were
#: asked; only rows journaled from today forward carry money.
LIKELY_LIVE_CATEGORY = "likely_live"
LIKELY_LIVE_GRADE = "Likely (staked)"

#: BOTH HALVES OF ONE BOARD'S RECORD.
#:
#: The rows written before 2026-09-19 sit in `likely` and the ones
#: written after sit in `likely_live`, but they are the same board
#: making the same selections at the same prices — the only difference
#: is whether money rode on them. The Most Likely record has to span
#: both or it freezes at the 586 it had on the day it was staked and
#: never shows a reader how the live rows are doing, which is the
#: opposite of what staking them was for.
#:
#: THE HEADLINE IS STILL UNTOUCHED: `performance` defaults to BOOK =
#: ("main","paper") and neither of these is in it.
LIKELY_BOOKS = ("likely", LIKELY_LIVE_CATEGORY)

#: THE WHOLE JOURNAL, ONE RECORD. Ethan, 2026-09-22: "we want both
#: records and all that shit combined so we can display 1 roi." BOOK
#: already holds the staked Most Likely rows (likely_live, since
#: 2026-09-19); the paper ones (likely) were the last book outside it,
#: and the Record page led with two headline records because of it.
#: This is the headline's book now — every row the site journals at a
#: real price — and `pooled_report` is how it reaches the site, which
#: seats it where the edge book sat (app.js adoptPooledRecord) and keeps
#: the edge book beside it, so the two still read side by side. Nothing
#: about how either book is graded changes; only which rows the top
#: number counts, and the paper share is said next to it.
POOLED_BOOKS = BOOK + ("likely", BOARD_CATEGORY)
#: THE MOST LIKELY HALF, EACH PICK ONCE: the Most Likely list's books and
#: the one board's picks the list does not hold (`books_sql`). EDGE_BOOKS
#: and this are POOLED_BOOKS row for row.
LIKELY_HALF = LIKELY_BOOKS + (BOARD_CATEGORY,)
#: The edge board on its own — the rows the edge board journals, staked
#: or paper — for the verdict's side-by-side. BOOK also carries the
#: staked Most Likely rows, which the Most Likely report counts too, so
#: two cards built from BOOK and LIKELY_BOOKS would count those rows
#: twice and fail to add up to the one number above them. These two do:
#: EDGE_BOOKS + LIKELY_BOOKS + the board's own picks (`books_sql`: a board
#: pick the Most Likely book already holds counts once) is POOLED_BOOKS.
EDGE_BOOKS = ("main", "paper")

#: A LEAGUE WHOSE PICKS JOURNAL UNDER A BOOK OF THEIR OWN. UFC's fight picks
#: are category 'ufc' (Scalpy MMA's picks, `ufc_report`), kept out of every
#: all-sports headline until a real sample says they belong there. Its own
#: scope read the edge book, which UFC never writes to, so the UFC tab said
#: 0-0-0 beside 43 journaled fights — Ethan, 2026-11-15, with the screenshot:
#: "the ufc record page isn't recording bets and is showing other sports".
#: A league named here reads its own book on its own scope: the headline,
#: the verdict, the calendar and its day taps, and the settled list. The
#: all-sports figures never count it (BOOK and POOLED_BOOKS do not name it).
OWN_BOOK_SPORTS = {"ufc": ("ufc",)}

#: What that book is called on the page's lead.
OWN_BOOK_LABELS = {"ufc": "UFC fight picks"}


def own_book(sport) -> tuple | None:
    """The book a league keeps of its own (OWN_BOOK_SPORTS), or None."""
    return OWN_BOOK_SPORTS.get(str(sport or "").strip().lower())


def edge_books_for(sport) -> tuple:
    """The book a league's headline, calendar and settled list read: its
    own where it keeps one, else the edge picks (EDGE_BOOKS)."""
    return own_book(sport) or EDGE_BOOKS


def pooled_report(conn, sport: str | None = None,
                  since: str | None = None) -> dict:
    """The headline record over POOLED_BOOKS — the same three pieces the
    edge book exports (overall, curve, recent), so the site can seat it
    where the edge book sat and every surface reads one number — and
    the edge board alone (`edge`, EDGE_BOOKS) for the verdict's card."""
    return {
        "books": list(POOLED_BOOKS),
        "overall": performance(conn, sport, category=POOLED_BOOKS, since=since),
        "edge": performance(conn, sport, category=EDGE_BOOKS, since=since),
        # THE MOST LIKELY HALF, EACH PICK ONCE: the Most Likely list's own
        # book and the one board's picks it does not hold (`books_sql`).
        # EDGE_BOOKS and this are POOLED_BOOKS row for row, so the page's
        # edge tile and Most Likely tile add up to the combined one —
        # Ethan, 2026-10-02: "it feels like all these numbers are not
        # adding up".
        "likely": performance(conn, sport, category=LIKELY_HALF, since=since),
        # The edge board's own curve and receipts: since 2026-09-30 it is
        # the HEADLINE (audit P1-1), so its ribbon's form dots and the
        # running P&L must be its own rows, not the pooled journal's.
        "edge_curve": pnl_curve(conn, sport, since=since, category=EDGE_BOOKS),
        "edge_recent": recent_settled(conn, RECENT_LIMIT, category=EDGE_BOOKS,
                                      sport=sport, since=since),
        "curve": pnl_curve(conn, sport, since=since, category=POOLED_BOOKS),
        "recent": recent_settled(conn, RECENT_LIMIT, category=POOLED_BOOKS,
                                 sport=sport, since=since),
    }

#: What a part of the main record keeps of a tally: `performance`'s headline fields, and its days.
EVERYTHING_FIELDS = ("settled", "wins", "losses", "pushes", "net_units", "units_staked", "roi")
#: What a part keeps of each of its days: what `recRangeTotals` (js/record.js) cuts a window from.
EVERYTHING_DAY_FIELDS = ("date", "n", "w", "l", "staked", "day_u", "cum_u")


def _everything_part(perf: dict, curve: list) -> dict:
    """A part of the main record: its tally and its days, nothing else (the page adds the parts up)."""
    out = {k: perf.get(k) for k in EVERYTHING_FIELDS}
    out["curve"] = [{k: p.get(k) for k in EVERYTHING_DAY_FIELDS} for p in curve or []]
    return out


def everything_parts(conn, sports=(), since: str | None = None) -> dict:
    """THE MAIN RECORD, EVERYTHING IN IT (8 December 2026). Ethan: "make sure all the game reports records and roi
    and all that shit is wrapped into the main record and also all the sgpx records is wrapped into the main record
    too."

    What the game reports and the SGPX post that the record the page leads with does not already hold, as three
    parts the page adds to that record (app.js everythingTotals), overall and per league:

      * ``report_own``: the report picks no headline book holds (REPORT_OWN). A report's card pick is a Most Likely
        pick too, and that one counts where the record counts the board's picks, once;
      * ``game_parlays``: every game's parlays — its three-leg, two-leg and scorer tickets;
      * ``sgpx``: the SGPX tickets, every kind.

    The tickets are counted as the Record page's parlay cards count them (parlayledger.ticket_totals: each game's
    set at its start, one unit a ticket), so each part is the sum of a section the page already shows. Each part is
    a tally and its days (`_everything_part`), so a window of the record can be cut from it as the headline's is.
    ``{"overall": parts, "by_sport": {league: parts}}``; a league with a book of its own (OWN_BOOK_SPORTS) has none.
    Never breaks the export: a part that cannot be read is left out, and the export's log says so."""
    from . import parlayledger
    out: dict = {"overall": {}, "by_sport": {sp: {} for sp in sports if not own_book(sp)}}
    try:
        for scope, parts in (("", out["overall"]), *((sp, out["by_sport"][sp]) for sp in out["by_sport"])):
            parts["report_own"] = _everything_part(
                performance(conn, scope or None, category=(REPORT_OWN,), since=since),
                pnl_curve(conn, scope or None, since=since, category=(REPORT_OWN,)))
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the game reports' own picks not read for the main record ({type(exc).__name__}: {exc})")
    for key, sources in (("game_parlays", None), ("sgpx", parlayledger.SGPX_SOURCES)):
        try:
            got = parlayledger.ticket_totals(conn, sources, since=since)
        except Exception as exc:                              # noqa: BLE001
            print(f"  ⚠️  the {key} not read for the main record ({type(exc).__name__}: {exc})")
            continue
        out["overall"][key] = got["overall"]
        for sp, parts in out["by_sport"].items():
            parts[key] = got["by_sport"].get(sp) or parlayledger._ticket_tally([])
    return out


#: The books whose rows are SELECTED by disagreeing with a fair, and so
#: the books for which "which witness said so" is a question with an
#: answer. The Edge book (`BOOK`) is the one `performance` reports and
#: the one this was added for.
#:
#: Sits beside `LIKELY_BOOKS` because it is the same kind of statement —
#: which categories a rule covers — and because a second list of
#: category names living somewhere else is how the two drift apart.
WITNESSED_BOOKS = BOOK + (POTD_CATEGORY,) + LIKELY_BOOKS


def stake_plan(conn=None) -> dict:
    """What the stake rule (engine/stakeplan, v4) says per league, as the
    last export stored it: {sport: {"edge": {...}, "likely": {...}}}. {}
    before the first export, and every reader treats {} as the rule's
    defaults — Edge staked, Most Likely tracked."""
    own = conn is None
    try:
        if own:
            conn = connect()
        raw = get_cfg(conn, STAKE_PLAN_KEY)
        got = json.loads(raw) if raw else {}
        return got if isinstance(got, dict) else {}
    except Exception:                                         # noqa: BLE001
        return {}
    finally:
        if own and conn is not None:
            with _contextlib.suppress(Exception):
                conn.close()


#: Where the export keeps the stake rule's answer (the config table), so
#: the journal and every board read one stored plan rather than walking the
#: record again on every pick.
STAKE_PLAN_KEY = "stake_plan"


def likely_is_staked(sport, conn=None) -> bool:
    """Is this league's likelihood board playing for money?

    A BENCHED LEAGUE NEVER IS, asked here rather than trusted to the list
    above: two places that have to be edited together are two places one
    of them gets edited alone.

    AND SINCE 2026-10-31 THE RECORD DECIDES (engine/stakeplan, v4; Ethan:
    "find what bets and what unit bets ... works best for our ROI to be
    positive and our units to be positive, and then we need to implement
    that"). A Most Likely book is tracked for its hit rate and staked only
    once it has beaten the price — 200 graded at z ≥ +2.0 — because across
    7,542 graded picks the board won 60.8% and lost 1.4% at the juice it
    pays. LIKELY_LIVE_SPORTS is no longer the switch; it stays as the list
    of leagues that were staked from 2026-09-19 under the old rule.
    """
    if is_benched(sport):
        return False
    from . import stakeplan
    return stakeplan.likely_staked(sport, _plan=stake_plan(conn))


#: THE DEMOTION BAR — the half that was missing when these boards were
#: staked.
#:
#: The stale book had to CLEAR a bar (200 settled, z >= 2.0, positive
#: ROI) before it was allowed to risk a penny. The likelihood boards were
#: switched on below their own bar at Ethan's call on 2026-09-19, four of
#: them with no settled record at all — and nothing anywhere would have
#: told them if one of them started bleeding. They would have found out by
#: reading the Record page and noticing.
#:
#: A promotion bar with no demotion bar is not a policy, it is an
#: opinion about the first day.
#:
#: WHY THESE NUMBERS. At this board's prices a settled bet's return has a
#: standard deviation near 0.68, so at 100 settled the standard error on
#: the ROI is about 6.8 points. z <= -2.0 therefore means roughly -13.5%,
#: which at a flat 0.25u is about 3.4 units — a real but survivable loss
#: to be near-certain the book is losing rather than unlucky. Stopping
#: sooner stops good books on noise; stopping later is paying tuition for
#: a lesson already learned.
LIVE_STOP_MIN_N = 100
LIVE_STOP_Z = -2.0

#: Loud, but does not touch the stake. The gap between this and the stop
#: is where a human should be looking, which is the whole point of
#: saying it out loud before it becomes a decision.
LIVE_REVIEW_Z = -1.0

#: A band needs its own sample before its own record means anything.
#: Smaller than the book's, because a band is a quarter of a board and
#: waiting for 100 in each would mean never cutting one.
LIVE_BAND_MIN_N = 60


def _verdict_from(n, roi, hit, min_n) -> tuple:
    """``(verdict, z, why)`` for one staked record, book or band."""
    if not n or n < min_n:
        return "run", None, (f"{n or 0} settled, {min_n} needed before this "
                             f"can be judged")
    z = _roi_z(hit, roi, n)
    if z is None:
        return "run", None, f"{n} settled, no usable price to measure against"
    if z <= LIVE_STOP_Z:
        return "stop", z, (f"{roi:+.1%} over {n} settled (z {z:+.2f}) — clear "
                           f"of the noise band on the losing side")
    if z <= LIVE_REVIEW_Z:
        return "review", z, (f"{roi:+.1%} over {n} settled (z {z:+.2f}) — "
                             f"losing, but not yet past doubt")
    return "run", z, f"{roi:+.1%} over {n} settled (z {z:+.2f})"


def live_verdict(conn, sport, since: str | None = None) -> dict:
    """Should this league's staked likelihood board still be staked?

    ``{"verdict": run|review|stop, "z", "why", "bands": {...}}``.

    READS ONLY THE STAKED ROWS. The paper history is a different
    question asked of a different sample — it is what licensed the
    stake, and letting it vote on whether the stake is working would let
    586 old rows outvote the evidence that matters.

    ON A READ FAILURE IT RETURNS "run", NOT "stop", and that is the one
    place this file does not fail closed. The safe-by-default reading
    would be to stop betting when the breaker cannot see; the reason it
    does not is that Ethan asked for these boards to be staked, and a
    database hiccup silently cancelling their bets is a surprise they did
    not agree to. The caller says out loud that the check could not run,
    which is the honest version of carrying on.
    """
    out = {"sport": sport, "verdict": "run", "z": None, "why": "",
           "bands": [], "n": 0, "roi": None, "readable": True}
    try:
        # THE BANDS ARE JUDGED FIRST, and the book is then judged on what
        # is LEFT. Otherwise one bleeding band drags the whole board over
        # the stop line and the parts that were working get pulled with
        # it — which is exactly the MLB shape this was written for:
        # -3.9% / +6.4% / -12.0%, every dollar in the middle band. Cut
        # the band, keep the board; and if every band is cut, the board
        # has nothing left to stake anyway.
        def _cut(lo, hi):
            r = conn.execute(
                "SELECT COUNT(*) n, SUM(status='won') w, "
                "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
                "FROM bets WHERE sport=? AND category=? AND stake_units > 0 "
                "AND status IN ('won','lost') "
                + ("AND hit_prob >= ? AND hit_prob < ?" if lo is not None
                   else "AND 1=1"),
                (sport, LIKELY_LIVE_CATEGORY)
                + ((lo, hi) if lo is not None else ())).fetchone()
            n = int(r["n"] or 0)
            roi = (r["u"] / r["s"]) if r["s"] else None
            hit = (float(r["w"]) / n) if n else None
            return n, roi, hit

        for lo, hi in LIKELY_BANDS:
            bn, broi, bhit = _cut(lo, hi)
            v, bz, why = _verdict_from(bn, broi, bhit, LIVE_BAND_MIN_N)
            out["bands"].append({"lo": lo, "hi": hi, "n": bn, "roi": broi,
                                 "z": bz, "verdict": v, "why": why})

        keep = [(b["lo"], b["hi"]) for b in out["bands"]
                if b["verdict"] != "stop"]
        if len(keep) == len(out["bands"]):
            n, roi, hit = _cut(None, None)          # nothing cut: the lot
        else:
            tot = [_cut(lo, hi) for lo, hi in keep]
            n = sum(t[0] for t in tot)
            won = sum((t[2] or 0) * t[0] for t in tot)
            # Units, not an average of averages — a band with six rows
            # must not weigh the same as one with six hundred.
            u = sum((t[1] or 0) * t[0] for t in tot)
            roi = (u / n) if n else None
            hit = (won / n) if n else None
        out["n"], out["roi"] = n, roi
        out["verdict"], out["z"], out["why"] = _verdict_from(
            n, roi, hit, LIVE_STOP_MIN_N)
        cut = [b for b in out["bands"] if b["verdict"] == "stop" and b["n"]]
        if cut and not n:
            # EVERY BAND THAT HAD ANYTHING IN IT HAS BEEN CUT. Judging
            # the remainder would report "0 settled, 100 needed" about a
            # book that has just had all of its evidence thrown out for
            # losing — a sentence that reads like patience and means the
            # opposite. Nothing would be staked either way; the label
            # has to agree with that.
            out["verdict"] = "stop"
            out["why"] = ("every band with a record has been cut for "
                          "losing: " + "; ".join(b["why"] for b in cut))
    except Exception as exc:                                  # noqa: BLE001
        out["readable"] = False
        out["why"] = f"the breaker could not read the journal — {exc}"
    return out


def likely_stake_for(conn, sport, model_prob) -> float:
    """The stake this row actually gets, after the breaker has spoken.

    0.0 sends it back to the paper book: the board goes on publishing
    and grading the pick, and stops risking money on it. That is the
    demotion, and it is the same shape as the promotion — the bet is
    still journaled, so the record keeps answering whether stopping was
    right.
    """
    if not likely_is_staked(sport, conn):
        return 0.0
    v = live_verdict(conn, sport)
    if v["verdict"] == "stop":
        return 0.0
    # THE SIZE IS READ OFF THE RECORD, NOT TYPED IN. Ethan, 2026-09-21:
    # "we need to figure out what unit sizes and money sizes makes the
    # most sense". A constant cannot answer that — it was 0.25u because
    # 0.25u was a cautious number on the day the board was staked, and
    # it would still have been 0.25u after a thousand settled rows said
    # otherwise. `likelysize` sizes on the lower bound of the measured
    # edge, divided by the measured same-slate correlation and held
    # under a one-night exposure cap, so the stake grows as the evidence
    # does and shrinks on its own if the board turns.
    from . import likelysize as _size
    base = _size.staked_units(conn, sport)
    try:
        p = float(model_prob)
    except (TypeError, ValueError):
        return base
    for b in v["bands"]:
        if b["lo"] <= p < b["hi"] and b["verdict"] == "stop":
            # ONE BAND CUT, THE REST LEFT ALONE. On the day this shipped
            # the MLB paper record ran -3.9% / +6.4% / -12.0% across its
            # bands: every dollar in one of them and the most confident
            # band the worst. Pulling the whole board for that would
            # throw away the part that was working.
            return 0.0
    return base


def likely_category(sport, conn=None) -> str:
    """Which book this league's likelihood rows are journaled to.

    ONE ANSWER, asked by the journal, the board guide and the tests
    alike. Written as a function on the day every league was staked,
    because up to then "the likely book" was a constant string and
    twelve places had it typed in — so the split could not be made
    without each of them quietly meaning the wrong book.
    """
    return LIKELY_LIVE_CATEGORY if likely_is_staked(sport, conn) else "likely"

#: The bands the claimed probability is checked in. Wider than the
#: betting bands on purpose: this board runs from MIN_PROB (0.30) up, and
#: a band needs rows in it more than it needs to be narrow.
LIKELY_BANDS = ((0.30, 0.45), (0.45, 0.60), (0.60, 0.75), (0.75, 1.01))


#: Settled rows a single SHELF needs before its ROI is worth acting on.
#:
#: NOT `LIKELY_VERDICT_N`, which gates the whole board's promotion to
#: real money and is rightly larger. This is the smaller question — "is
#: this one market's number distinguishable from noise" — and it is
#: still not small: at 40 flat bets the two-standard-error band on the
#: ROI is about +/-32 points, which is why a shelf showing -6% at n=27
#: is not a shelf that has been shown to lose.
#:
#: CHOSEN, NOT MEASURED, and said so on the constant rather than implied
#: by its use. It is the n at which the band drops under a third, which
#: is the point where the sign of a double-digit ROI starts to mean
#: something. Move it when there is a reason, not when a shelf is
#: inconvenient.
LIKELY_MARKET_MIN_N = 40


#: The one Most Likely board's tiers, as `engine/likelyboard` journals them
#: (the tier is the grade) — top first.
BOARD_TIERS = ("Top pick", "Strong", "Worth a look")


def board_report(conn, since: str | None = None, sport: str | None = None) -> dict:
    """THE ONE BOARD, BY TIER (engine/likelyboard). Ethan, 2026-09-26, on
    the plan: one record, broken down by tier, so it says whether Top picks
    really hit more than Worth a look. Every row is journaled on paper
    under category 'board' with its tier as the grade; this reads them back.

    Per tier: settled (won+lost), W-L, pushes, open, how often it hit
    against what we claimed, and the flat-stake ROI at the price shown."""
    _bench, _bargs = ("", ()) if sport else off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    sw = " AND sport=?" if sport else ""
    sargs: tuple = (sport,) if sport else ()
    tiers = []
    sums = {"w": 0, "l": 0, "push": 0, "open": 0, "pnl": 0.0, "staked": 0.0,
            "claim_sum": 0.0}
    for label in BOARD_TIERS:
        r = conn.execute(
            "SELECT SUM(status='won') w, SUM(status='lost') l, SUM(status='push') p, "
            "SUM(status='open') o, AVG(CASE WHEN status IN ('won','lost') THEN hit_prob END) claimed, "
            "SUM(CASE WHEN status IN ('won','lost','push') THEN pnl_units ELSE 0 END) pnl, "
            "SUM(CASE WHEN status IN ('won','lost') THEN stake_units ELSE 0 END) staked "
            "FROM bets WHERE category='board' AND grade=?" + win + sw,
            (label,) + wargs + sargs).fetchone()
        w, l = int(r["w"] or 0), int(r["l"] or 0)
        n = w + l
        tiers.append({
            "tier": label, "settled": n, "w": w, "l": l, "push": int(r["p"] or 0),
            "open": int(r["o"] or 0),
            "claimed": round(r["claimed"], 4) if r["claimed"] is not None else None,
            "actual": round(w / n, 4) if n else None,
            "units": round(float(r["pnl"] or 0.0), 3),
            "roi": round(float(r["pnl"] or 0.0) / float(r["staked"]), 4) if r["staked"] else None,
        })
        sums["w"] += w
        sums["l"] += l
        sums["push"] += int(r["p"] or 0)
        sums["open"] += int(r["o"] or 0)
        sums["pnl"] += float(r["pnl"] or 0.0)
        sums["staked"] += float(r["staked"] or 0.0)
        sums["claim_sum"] += float(r["claimed"] or 0.0) * n
    # THE WHOLE BOARD IN ONE LINE (Ethan, 2026-10-02: "all these numbers
    # are not adding up"): the three tiers summed, so the total a reader
    # adds up in their head is printed, and is the same total the
    # headline's Most Likely half carries.
    n = sums["w"] + sums["l"]
    total = {"settled": n, "w": sums["w"], "l": sums["l"], "push": sums["push"],
             "open": sums["open"],
             "claimed": round(sums["claim_sum"] / n, 4) if n else None,
             "actual": round(sums["w"] / n, 4) if n else None,
             "units": round(sums["pnl"], 3),
             "roi": round(sums["pnl"] / sums["staked"], 4) if sums["staked"] else None}
    # FROM WHEN, so the page can say which picks these are: the board
    # began on 2026-09-26, and the Most Likely book beside it goes back
    # further. The earliest calendar day (a week label sorts after it).
    first = conn.execute(
        f"SELECT MIN({day_expr()}) FROM bets WHERE category='board'" + win + sw,
        wargs + sargs).fetchone()[0]
    return {"sport": sport or "", "tiers": tiers, "total": total,
            "settled": n, "open": sums["open"], "first_day": first or ""}


def likely_report(conn, since: str | None = None,
                  sport: str | None = None) -> dict:
    """The Most Likely scoreboard — the paper record, read back.

    ``sport`` cuts the whole report to one league. Ethan, 2026-09-10:
    "the most likley paper bets for nfl are not showing on nfl. and the
    most likley paper bets for mlb ar enot showing on lb and so forth."
    The Record page has a scope per sport and this report had no way to
    answer one, so the page dropped the entire section on every scope but
    "All bets" — the paper book was readable only pooled, which for a
    standing order to make EACH sport's board pay ("make sure you dont
    stop testing each sport until the most likley for eavh sport is
    making money and positive roi", 2026-09-01) is the wrong cut.

    Every query below takes the filter, so a scoped report's bands, its
    market shelves, its open count, its receipts and its VERDICT are all
    that sport's own — not a pooled number wearing a sport's label.

    Ethan, 2026-08-30: "we should also record the bets on the most likley
    page and if it does good then we will attack money and roi and shit
    to it."

    The recording half shipped in `log_most_likely`. This is the other
    half, and without it the bucket was write-only: rows journaled every
    night, graded on the same settle pass as everything else, and read by
    nothing. A measurement nobody can read is not a measurement.

    TWO DIFFERENT TESTS, REPORTED SEPARATELY, because a board can pass
    one and fail the other and the difference decides what to do next:

      * IS THE NUMBER TRUE — we said 68%, did 68% of them land? This is
        the claim the page actually makes, and the only one the model was
        built to make. `calibration`.
      * WOULD IT HAVE MADE MONEY at the price shown? `roi`. A perfectly
        calibrated board still loses to the vig, which is exactly what
        the 22k-row replay said it would (-5% to -7.4% claimed at every
        depth), so passing the first test is not passing this one.

    Attaching money is gated on the SECOND, and the verdict says which
    test the numbers currently answer.
    """
    # A SCOPED READ STILL ANSWERS IN FULL. `sport="wnba"` is somebody
    # asking for the bench — at the terminal, or from `homecheck.py
    # record` — and that is the only way anyone finds out whether the
    # model got better. It is the POOLED report the Record page renders,
    # and only that one, the bench comes out of.
    _bench, _bargs = ("", ()) if sport else off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    wargs: tuple = ((since,) if since else ()) + _bargs
    # ONE FILTER, APPENDED TO EVERY QUERY IN THIS FUNCTION. Threading it
    # through some of them and not others is how a page ends up printing
    # one sport's calibration beside every sport's ROI.
    sw = " AND sport=?" if sport else ""
    sargs: tuple = (sport,) if sport else ()
    p = performance(conn, sport=sport, category=LIKELY_BOOKS, since=since)
    graded = ("AND status IN ('won','lost') AND category IN "
              "('likely','likely_live')")

    row = conn.execute(
        "SELECT COUNT(*) n, AVG(hit_prob) claimed, "
        "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual "
        "FROM bets WHERE 1=1 " + graded + win + sw,
        wargs + sargs).fetchone()
    n = row["n"] or 0
    claimed = row["claimed"]
    actual = row["actual"]
    cal = {"n": n,
           "claimed": round(claimed, 4) if claimed is not None else None,
           "actual": round(actual, 4) if actual is not None else None,
           "gap": (round(actual - claimed, 4)
                   if None not in (claimed, actual) else None)}
    # HOW BIG THE GAP HAS TO BE BEFORE IT MEANS ANYTHING, carried beside
    # it rather than left to the reader. Two standard errors on the
    # observed rate; a gap inside this band is not evidence of anything.
    cal["noise_band"] = (round(2.0 * ((actual * (1 - actual) / n) ** 0.5), 4)
                         if n and actual is not None else None)
    cal["real"] = bool(cal["gap"] is not None and cal["noise_band"] is not None
                       and abs(cal["gap"]) > cal["noise_band"])
    p["calibration"] = cal

    # Per band, because an average hides the shape. A board that is right
    # at 40% and wrong at 75% has an average that looks fine and a top
    # that cannot be trusted — and the top is what a reader bets.
    p["bands"] = []
    for lo, hi in LIKELY_BANDS:
        r = conn.execute(
            "SELECT COUNT(*) n, AVG(hit_prob) claimed, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE hit_prob >= ? AND hit_prob < ? "
            + graded + win + sw,
            (lo, hi) + wargs + sargs).fetchone()
        if not r["n"]:
            continue
        p["bands"].append({
            "lo": lo, "hi": hi, "n": r["n"],
            "claimed": round(r["claimed"], 4),
            "actual": round(r["actual"], 4),
            "roi": round(r["u"] / r["s"], 4) if r["s"] else 0.0})

    # Per market, which is what the page's shelves are. If touchdowns
    # hold up and passing does not, that is a shelf-level decision and
    # an average across all five would never show it.
    p["by_market"] = {}
    for r in conn.execute(
            "SELECT market, COUNT(*) n, SUM(status='won') w, "
            "AVG(hit_prob) claimed, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE 1=1 " + graded + win + sw
            + " GROUP BY market", wargs + sargs):
        # `mn`, NOT `n`. This loop used to rebind the whole board's
        # settled count — set 90 lines up from the calibration query and
        # read 90 lines down by `p["enough"]` — to whichever market
        # happened to come last out of GROUP BY. So a 160-row NFL board
        # whose last shelf was a 2-row spread reported `enough: False`,
        # and the page answered a reader who had long since cleared the
        # bar with "100 needed before this can say anything".
        mn, stake = r["n"], r["s"]
        roi = (r["u"] / stake) if stake else 0.0
        # HOW MUCH OF THAT ROI IS THE SAMPLE TALKING, for each shelf.
        #
        # The whole-board verdict has carried a noise band and an
        # `enough` gate since it shipped; this table carried neither, and
        # it is the table a shelf gets cut from. Ethan's 2026-09-16 run
        # printed `pass_td  2 bets  -22.20%` beside `total_bases  216
        # bets  +2.98%` in the same column with nothing to say the first
        # number is two coin flips. Acting on it is exactly the error
        # this repo has already made twice today with the MAX_EV band and
        # the underdog split.
        #
        # The band is the same two-standard-error rule `calibration`
        # uses, applied to the per-bet returns rather than the hit rate:
        # a flat stake means the standard error of the ROI is the spread
        # of the per-bet results over sqrt(n), and at a flat unit the
        # worst case per bet is bounded, so 2/sqrt(n) is the honest
        # order of magnitude without storing every gain.
        band = round(2.0 / (mn ** 0.5), 4) if mn else None
        p["by_market"][r["market"]] = {
            "n": mn, "w": r["w"],
            "claimed": round(r["claimed"], 4) if r["claimed"] is not None else None,
            "actual": round(r["actual"], 4) if r["actual"] is not None else None,
            "roi": round(roi, 4),
            "roi_band": band,
            # ENOUGH TO ACT ON is a separate question from the sign of
            # the ROI, and keeping them apart is the point: a shelf can
            # be deeply negative and still not be cuttable.
            #
            # THE SHELF'S OWN COUNT. This read `n`, the whole book's, so
            # every shelf of a book past forty settled said "enough" —
            # Anytime TD at 12 of 13 among them (Ethan, 2026-10-02).
            "enough": bool(mn >= LIKELY_MARKET_MIN_N),
            "needed": LIKELY_MARKET_MIN_N}

    # A YES/NO MARKET, BY SIDE. Ethan, 2026-10-02: "No way we have hit
    # 12/13 TD picks bc I've seen more then that loose." A scorer row is
    # either "he scores" (OVER 0.5) or "he does not" (UNDER 0.5): opposite
    # bets at opposite prices, and one line for both read as twelve
    # touchdowns out of thirteen. Each side is its own row on the page.
    #
    # EVERY MARKET, BY SIDE, SINCE STEP AIX (Ethan's answer, 29 November
    # 2026: "2, yes"): an over and an under on one market are opposite bets
    # too, and the record of one side was hidden in the other's. The pooled
    # row stays for every reader of it; the page draws a row per side.
    for r in conn.execute(
            "SELECT market, UPPER(COALESCE(side,'')) side, COUNT(*) n, "
            "SUM(status='won') w, AVG(hit_prob) claimed, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE 1=1 "
            + graded + win + sw + " GROUP BY market, UPPER(COALESCE(side,''))",
            wargs + sargs):
        shelf = p["by_market"].get(r["market"])
        if shelf is None:
            continue
        shelf.setdefault("sides", {})[r["side"]] = {
            "n": r["n"], "w": r["w"],
            "claimed": round(r["claimed"], 4) if r["claimed"] is not None else None,
            "actual": round(r["actual"], 4) if r["actual"] is not None else None,
            "roi": round(r["u"] / r["s"], 4) if r["s"] else 0.0,
            "enough": bool(r["n"] >= LIKELY_MARKET_MIN_N)}

    # PRICED ABOVE OUR NUMBER (step AIW; Ethan's answer, 29 November 2026: "3, C"). The list keeps every pick and
    # marks the ones whose price needs a bigger chance to break even than ours (engine/likelyboard.mark_price); this
    # keeps how each kind does, so whether those picks are the losing ones is read off the record, not guessed. The
    # price's own break-even (its American odds, the margin in them) against the chance journaled, whole points as
    # the card says them.
    _needs = ("(CASE WHEN odds < 0 THEN (-odds) * 1.0 / (100.0 - odds) WHEN odds > 0 THEN 100.0 / (odds + 100.0) END)")
    p["by_price"] = {}
    for r in conn.execute(
            f"SELECT CASE WHEN ROUND({_needs} * 100) > ROUND(hit_prob * 100) THEN 'above' ELSE 'within' END k, "
            "COUNT(*) n, SUM(status='won') w, AVG(hit_prob) claimed, "
            f"AVG({_needs}) needs, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE odds IS NOT NULL AND odds != 0 AND hit_prob IS NOT NULL "
            + graded + win + sw + " GROUP BY k", wargs + sargs):
        p["by_price"][r["k"]] = {
            "n": r["n"], "w": r["w"],
            "claimed": round(r["claimed"], 4) if r["claimed"] is not None else None,
            "needs": round(r["needs"], 4) if r["needs"] is not None else None,
            "actual": round(r["actual"], 4) if r["actual"] is not None else None,
            "units": round(r["u"], 2), "roi": round(r["u"] / r["s"], 4) if r["s"] else 0.0,
            "enough": bool(r["n"] >= LIKELY_MARKET_MIN_N)}

    # Per sport, with the same two tests the headline gets — Ethan,
    # 2026-09-01: "make sure you dont stop testing each sport until the
    # most likley for eavh sport is making money and positive roi."
    # That is a standing order, so it is an instrument, not a task: every
    # sport's likely book carries its own calibration gap and ROI here,
    # and a sport under the settle floor says how far it has to go
    # instead of pretending its early number is a verdict.
    p["by_sport"] = {}
    for r in conn.execute(
            "SELECT sport, COUNT(*) n, SUM(status='won') w, "
            "AVG(hit_prob) claimed, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE 1=1 " + graded + win + sw + " GROUP BY sport",
            wargs + sargs):
        entry = {"n": r["n"], "w": r["w"], "net_u": round(r["u"], 2),
                 "claimed": (round(r["claimed"], 4)
                             if r["claimed"] is not None else None),
                 "actual": (round(r["actual"], 4)
                            if r["actual"] is not None else None),
                 "roi": round(r["u"] / r["s"], 4) if r["s"] else 0.0,
                 "enough": r["n"] >= LIKELY_VERDICT_N}
        if not entry["enough"]:
            entry["note"] = (f"{r['n']} of {LIKELY_VERDICT_N} settles — "
                             f"no verdict yet, keep it journaling")
        p["by_sport"][r["sport"]] = entry

    # Per sport AND market for the GAME rows the board carries since
    # 2026-09-02 (moneylines ranked; spreads, totals and team totals as
    # labelled leans, Ethan's call). `by_market` above pools sports, and
    # an NFL moneyline and an MLB one are different models — so whether
    # the leans drag or lift a sport's book is read here, per sport,
    # rather than guessed from a pooled line.
    p["by_sport_market"] = {}
    for r in conn.execute(
            "SELECT sport, market, COUNT(*) n, SUM(status='won') w, "
            "AVG(hit_prob) claimed, "
            "AVG(CASE WHEN status='won' THEN 1.0 ELSE 0.0 END) actual, "
            "COALESCE(SUM(pnl_units),0) u, COALESCE(SUM(stake_units),0) s "
            "FROM bets WHERE market IN (%s) " % ",".join("?" * len(GAME_MARKETS))
            + graded + win + sw + " GROUP BY sport, market",
            tuple(GAME_MARKETS) + wargs + sargs):
        p["by_sport_market"].setdefault(r["sport"], {})[r["market"]] = {
            "n": r["n"], "w": r["w"],
            "claimed": round(r["claimed"], 4) if r["claimed"] is not None else None,
            "actual": round(r["actual"], 4) if r["actual"] is not None else None,
            "roi": round(r["u"] / r["s"], 4) if r["s"] else 0.0}

    # `sw` carries the SPORT scope; `_bench` carries the leagues that are
    # off the page. They are separate here because this query skips the
    # date window that `win` — which carries the bench for every other
    # query in this function — is glued to.
    p["open"] = conn.execute(
        "SELECT COUNT(*) FROM bets WHERE category IN ('likely','likely_live') "
        "AND status='open'" + sw + _bench, sargs + _bargs).fetchone()[0]
    p["recent"] = recent_settled(conn, limit=15, category=LIKELY_BOOKS,
                                 sport=sport, since=since)
    p["sport"] = sport or ""
    p["needed"] = LIKELY_VERDICT_N
    # READ FROM `calibration`, WHICH CANNOT BE SHADOWED. The bare `n`
    # this used travelled ninety lines through three loops to get here,
    # and one of them rebound it. A value that has to survive that
    # distance to be right should not be a local.
    p["enough"] = (cal.get("n") or 0) >= LIKELY_VERDICT_N
    # Whether THIS league's board is playing for money, so the verdict
    # can say so. A page that reports a book's record without saying
    # whether it is staked is describing two different things with one
    # sentence.
    p["staked"] = likely_is_staked(sport, conn)
    # WHICH LEAGUES, AND AT WHAT SIZE — because the page's copy is
    # written from this and the POOLED report has no sport to ask about.
    # `likely_is_staked(None)` is False, so the pooled section read "no
    # money staked" over a book that has had real dollars in it since
    # 2026-09-19. The pooled view is a mix, and it has to be able to say
    # so rather than pick the comfortable half.
    p["staked_sports"] = ([sport] if sport and p["staked"]
                          else [] if sport
                          else [sp for sp in TRACKED_SPORTS
                                if likely_is_staked(sp, conn)])
    p["stake_units"] = LIKELY_LIVE_STAKE
    # WHICH ROWS HAD MONEY ON THEM, AND FROM WHEN. The section's title said
    # "staked" over a book that is paper before 2026-09-19 (Ethan,
    # 2026-10-02: "we are not telling the truth"); the page now says how
    # many of the settled rows were paper and when the money began.
    sp_row = conn.execute(
        "SELECT SUM(category='likely') paper, SUM(category='likely_live') money, "
        f"MIN(CASE WHEN category='likely_live' THEN {day_expr()} END) money_from, "
        f"MAX(CASE WHEN category='likely_live' THEN {day_expr()} END) money_to "
        "FROM bets WHERE status IN ('won','lost') AND category IN ('likely','likely_live')"
        + win + sw, wargs + sargs).fetchone()
    p["paper_settled"] = int(sp_row["paper"] or 0)
    p["money_settled"] = int(sp_row["money"] or 0)
    p["money_from"] = sp_row["money_from"] or ""
    # AND UNTIL WHEN, for a list that carries nothing now, with the graded picks it takes to be staked again: the page
    # called a book "ZERO dollars" that had carried stakes from September to 14 December.
    p["money_to"] = sp_row["money_to"] or ""
    from .stakeplan import LIKELY_GO as _go
    p["stake_bar"] = _go["n"]
    p["verdict"] = _likely_verdict(p)
    return p


def _likely_verdict(p: dict) -> str:
    """One sentence a person can act on, or a refusal to give one.

    THE REFUSAL IS THE POINT. Every wrong turn in this bucket's history
    has been a small sample read as a result — a 493-row replay whose
    actual column flipped sign five times, a calibration curve chosen on
    a z of -0.38. With fewer than `LIKELY_VERDICT_N` settled rows the
    honest output is the row count, not a verdict dressed up with a
    hedge, because a hedged verdict still gets acted on.
    """
    cal, n = p.get("calibration") or {}, (p.get("calibration") or {}).get("n", 0)
    if not n:
        return ("Nothing has settled yet. The board is journaled every "
                "night at no risk and grades itself on the same pass as "
                "every other bet.")
    if not p.get("enough"):
        return (f"{n} settled, {p['needed']} needed before this can say "
                f"anything. At this sample a ten-point miss and a run of "
                f"luck look identical, so no verdict is offered.")
    roi = p.get("roi")
    # PLAIN WORDS (Ethan, 2026-10-02, reading this sentence on the Record
    # page: "we are not telling the truth"). It carried a z-score, a
    # 61,854-bet horizon and a constant's name; a reader got none of it.
    # The two tests below are unchanged — only how they are said.
    honest = (f"We said {cal['claimed']:.0%}, they hit {cal['actual']:.0%} "
              f"over {n} settled")
    if not cal.get("real"):
        honest += " — the hit rate is holding up"
    elif cal["gap"] > 0:
        honest += " — hitting more often than we said"
    else:
        honest += " — hitting less often than we said, a real miss"
    # THE SECOND TEST, NEVER FOLDED INTO THE FIRST. A calibrated board
    # that loses to the vig is the expected outcome, not a contradiction,
    # and money is gated on this half.
    clear_win = False
    if roi is not None:
        honest += f". At the prices taken they returned {roi:+.1%}"
        z = _roi_z(cal.get("actual"), roi, n)
        if z is not None and abs(z) < 2.0:
            # THE SENTENCE THIS REPLACED SAID "money stays off until that
            # is positive over a sample this size" — and on 2026-09-19 it
            # said it while the number WAS positive (+2.1%), so it read as
            # a refusal whose own condition had already been met and told
            # a reader nothing about what would change the answer. A
            # positive sign is not the test; being distinguishable from
            # zero is. The count that would tell is said only while it is
            # within reach — ten times the sample at most; past that a
            # number this close to zero is simply too small to tell.
            need = _roi_n_for_z(cal.get("actual"), roi, 2.0)
            honest += (" — too close to break-even to call a profit or a loss yet"
                       + (f"; about {need:,.0f} settled would settle it if "
                          f"the number holds" if need and need <= 10 * n else ""))
        elif z is not None:
            clear_win = roi > 0
            honest += (" — a real profit, more than luck explains" if roi > 0 else
                       " — a real loss, more than bad luck explains")
        staked = p.get("staked")
        stake = p.get("stake_units")
        honest += ((f". Staked with real money ({stake}u a pick)" if stake
                    else ". Staked with real money")
                   + ("." if clear_win else
                      ", before the record has shown it pays.")
                   if staked else
                   ". No money is staked on this book.")
    return honest


def _roi_z(hit_rate, roi, n) -> float | None:
    """How many standard errors the flat-stake ROI is from zero.

    The hit rate and the ROI together pin the average price actually
    taken, and that is what sets the spread of a single bet's return —
    so no extra column is needed to say whether a number this size on a
    sample this size means anything. `stale_verdict` gates money on the
    same idea; this book had no such test at all, which is how "+2.1%"
    came to read as a green light.
    """
    try:
        p, roi, n = float(hit_rate), float(roi), int(n)
        if not 0 < p < 1 or n < 2:
            return None
        b = (roi + (1 - p)) / p                    # decimal payout - 1
        if b <= 0:
            return None
        sd = (p * (b - roi) ** 2 + (1 - p) * (-1 - roi) ** 2) ** 0.5
        return round(roi / (sd / n ** 0.5), 2) if sd else None
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _roi_n_for_z(hit_rate, roi, target_z) -> float | None:
    """The settled count at which THIS ROI would reach `target_z`.

    A refusal that does not say what would change it is a slower way of
    saying nothing — the same complaint the injury report earned on the
    same day.
    """
    try:
        p, roi = float(hit_rate), float(roi)
        if not 0 < p < 1 or not roi:
            return None
        b = (roi + (1 - p)) / p
        if b <= 0:
            return None
        sd = (p * (b - roi) ** 2 + (1 - p) * (-1 - roi) ** 2) ** 0.5
        return (target_z * sd / abs(roi)) ** 2
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def open_by_day(conn, today: str) -> list[dict]:
    """Open picks grouped by slate date, newest first.

    "70 open" is never a useful number on its own: tonight's picks are
    supposed to be open, picks from a finished day are a symptom, and the
    two are indistinguishable in a total. Each entry carries ``stale``
    (the day is over, so these should already have graded) so a caller can
    say which kind it is looking at, and ``gradeable_by_date`` — whether a
    per-date results pass could close anything here at all, which is what
    keeps `--settle all` out of days holding nothing but exchange
    contracts.
    """
    # Per ROW, not a GROUP BY: a prediction-market contract's slate date
    # is the day the desk recommended it, and the day its event actually
    # happens is encoded in the ticker. Deciding "this day is over" off
    # the journal date alone marked twelve future NFL days stale in
    # August and sent `--settle all` back through every one of them,
    # nightly, finding `0 game(s)` each time.
    by_day: dict = {}
    ripe: dict = {}          # something here really should have graded
    gradeable: dict = {}     # a per-DATE results pass could grade something
    for r in conn.execute(
            "SELECT date, category, player FROM bets WHERE status='open'"):
        d = r["date"] or ""
        cat = r["category"] or "main"
        counts = by_day.setdefault(d, {})
        counts[cat] = counts.get(cat, 0) + 1
        if cat == "predmarket":
            # Graded by resolve_predmarket against exchange settlements —
            # a date ingest has nothing to offer it, ever. An undated
            # ticker still counts as ripe so it cannot hide.
            ev = predmarket_event_date(r["player"])
            if ev is None or ev < today:
                ripe[d] = True
        else:
            gradeable[d] = True
            if bool(d) and d < today:
                ripe[d] = True
    return [{"date": d, "counts": by_day[d], "total": sum(by_day[d].values()),
             "stale": bool(d) and d < today and ripe.get(d, False),
             "gradeable_by_date": gradeable.get(d, False)}
            for d in sorted(by_day, reverse=True)]


#: The reasons an open bet has not graded, in the order that matters for
#: acting on them. READY is the diagnostic one: a ready bet still open
#: means the settle PASS is not running — not that results are missing.
OPEN_REASONS = {
    "ready": "ready to grade — results are in; a settle pass will close it",
    "waiting": "waiting — the game is not confirmed final yet",
    "exchange": "a prediction-market contract — it grades when the "
                "exchange settles it and the next desk build reads that "
                "settlement. There is nothing to ingest",
    "no_results": "no results for this date in the history DB yet — "
                  "ingest has not reached it",
    "no_statline": "game is in, but this player has no stat line "
                   "(did not play, or a name the feed spells differently)",
    "no_grade_source": "this market has no automatic results source right "
                       "now (e.g. NFL/CFB preseason player props)",
}


def explain_open(conn, hist_conn, today: str | None = None) -> dict:
    """Say, per open bet, WHY it has not settled — reusing the settler's
    own lookups so the answer matches what a real settle pass would find.

    This exists because "the bets aren't settling" has three completely
    different fixes and they are indistinguishable from the record page:

      * READY bets prove the settle PASS is not running (the server is not
        up, or the nightly job was never installed) — nothing is wrong with
        the data, it just needs `--settle`.
      * NO_RESULTS bets mean the results ingest has not reached that date —
        a feed/reachability problem, not a settle problem.
      * NO_STATLINE / NO_GRADE_SOURCE bets cannot grade from what exists:
        a DNP, a name mismatch, or a market (preseason props) with no feed.

    Never raises: a diagnostic that can crash is one more thing to debug.
    """
    import datetime as _dt
    today = today or _dt.date.today().isoformat()
    from .sources.oddsapi import normalize_name

    def _reason(b) -> str:
        try:
            where, wargs = _hist_where(b)
            if b["market"] in GAME_MARKETS:
                rows, _ = _game_bet_evidence(hist_conn, b, where, wargs)
                # A game ROW is not a game RESULT: the schedule ingest
                # writes W1 rows in August with NULL scores, and calling
                # those "ready" sent Ethan to --settle all for bets whose
                # games are a month out — the tool contradicting itself
                # in back-to-back commands. Finals only.
                final = [r for r in rows
                         if r["home_score"] is not None
                         and r["away_score"] is not None]
                if final:
                    return "ready"
                if rows:
                    return "waiting"
                # No game row at all. Preseason team markets DO have
                # finals, so the only "no grade source" case here is a
                # genuinely missing feed date — report it as such.
                return ("no_results" if not _day_was_ingested(
                    hist_conn, where, wargs) else "no_statline")
            # Player market: mirror settle_from_history's join exactly.
            rows = hist_conn.execute(
                f"SELECT value FROM player_game_logs WHERE {where} "
                f"AND market=? AND player=?",
                (*wargs, b["market"], b["player"])).fetchall()
            if not rows:
                target = normalize_name(b["player"])
                rows = [c for c in hist_conn.execute(
                            f"SELECT player FROM player_game_logs "
                            f"WHERE {where} AND market=?",
                            (*wargs, b["market"]))
                        if normalize_name(c["player"]) == target]
            if rows:
                return ("waiting" if _too_early_to_grade(
                    hist_conn, where, wargs, rows[0], b["date"]) else "ready")
            # Nothing logged for this player. Distinguish "day not ingested"
            # from "day is in, player absent" — different fixes. "In" means
            # the day has ANY logs for this sport/period (games-table
            # presence is not enough — whole seasons of player logs were
            # backfilled before the games table existed).
            day_in = bool(hist_conn.execute(
                f"SELECT 1 FROM player_game_logs WHERE {where} LIMIT 1",
                wargs).fetchone()) or _day_was_ingested(hist_conn, where,
                                                        wargs)
            if day_in:
                # NFL/CFB preseason player props have no weekly-stats source
                # until the regular season; name that rather than blaming a
                # DNP the feed would actually have logged.
                if (b["sport"] in ("nfl", "cfb")
                        and "pre" in (b["date"] or "").lower()):
                    return "no_grade_source"
                return "no_statline"
            return "no_results"
        except Exception:                                       # noqa: BLE001
            return "no_results"

    buckets: dict = {k: [] for k in OPEN_REASONS}
    for b in conn.execute("SELECT * FROM bets WHERE status='open'").fetchall():
        # A Kalshi contract is in its own bucket for the same reason it is
        # in why_open's: `_reason` below runs the history lookups a settle
        # pass runs, and none of them can say anything true about a market
        # the EXCHANGE grades. Sent through them, 130 healthy contracts
        # came out as NO_RESULTS — with "check the feeds" as the advice.
        pm = (b["category"] if "category" in b.keys() else "") == "predmarket"
        ev = predmarket_event_date(b["player"]) if pm else None
        day = str((b["game_day"] if "game_day" in b.keys() else "") or b["date"] or "")
        item = {"id": b["id"], "sport": b["sport"], "date": b["date"],
                "market": b["market"], "player": b["player"],
                "side": b["side"] if "side" in b.keys() else None,
                "line": b["line"] if "line" in b.keys() else None,
                # For a contract, "the day is over" means the EVENT is
                # over — its date column is the day the desk picked it.
                # An NFL pick's is its week: the day is its game's.
                "stale": (bool(ev) and ev < today) if pm
                else bool(_ISO_DAY.match(day)) and day < today}
        if pm:
            item["event_date"] = ev
        buckets["exchange" if pm else _reason(b)].append(item)
    return {
        "total": sum(len(v) for v in buckets.values()),
        "buckets": {k: v for k, v in buckets.items()},
        "counts": {k: len(v) for k, v in buckets.items()},
    }


def unstaked_scorecard(conn) -> dict:
    """Were the 0.00-unit picks actually profitable? Measure, don't argue.

    They win often — that's not the question. The question is whether they
    won often enough to beat the prices they were offered at. This reports
    the realized hit rate against the average break-even those odds imply,
    plus the flat-stake P&L they would have produced."""
    rows = conn.execute(
        "SELECT odds, status FROM bets WHERE category='main' "
        "AND (stake_units IS NULL OR stake_units <= 0) "
        "AND status IN ('won','lost')").fetchall()
    if not rows:
        return {"n": 0}
    wins = sum(1 for r in rows if r["status"] == "won")
    be = sum(1.0 / american_to_decimal(r["odds"]) for r in rows) / len(rows)
    net = sum((american_to_decimal(r["odds"]) - 1.0) if r["status"] == "won"
              else -1.0 for r in rows)
    hit = wins / len(rows)
    return {"n": len(rows), "wins": wins, "losses": len(rows) - wins,
            "hit_rate": round(hit, 4), "break_even": round(be, 4),
            "edge_pts": round((hit - be) * 100, 2),
            "roi": round(net / len(rows), 4)}


@_audited("resize_unstaked")
def resize_unstaked(conn, stake_units: float = 0.1) -> int:
    """Give already-journaled zero-stake picks a flat stake and real P&L.

    A grading bug once shipped picks the vig had already eaten, and Kelly
    sized them at 0.00 units — so they sat in the journal as wins and
    losses worth nothing, and the profit (or loss) they actually produced
    never showed on the record. This sizes every one of them at a flat
    ``stake_units`` and recomputes P&L from the price and result, exactly
    like the long-shot bucket: units only, no dollars, measurement not
    a claim that money was placed."""
    rows = conn.execute(
        "SELECT id, odds, status FROM bets "
        "WHERE category='main' AND (stake_units IS NULL OR stake_units <= 0)"
    ).fetchall()
    n = 0
    for r in rows:
        if r["status"] == "won":
            pnl = round((american_to_decimal(r["odds"]) - 1.0) * stake_units, 4)
        elif r["status"] == "lost":
            pnl = -stake_units
        else:
            pnl = 0.0            # push, or still open
        conn.execute(
            "UPDATE bets SET stake_units=?, pnl_units=? WHERE id=?",
            (stake_units, pnl if r["status"] in ("won", "lost", "push") else None,
             r["id"]))
        n += 1
    conn.commit()
    return n


def recompute_bankroll(conn) -> float:
    """Rebuild the bankroll from the main journal's realized dollars.

    The running value is advanced bet-by-bet as things settle, so any
    repair that moves or re-sizes rows leaves it stale. This restates it
    from what the record actually says."""
    start = float(get_cfg(conn, "starting_bankroll"))
    total = conn.execute(
        "SELECT COALESCE(SUM(pnl_dollars), 0) FROM bets WHERE category='main' "
        "AND status IN ('won','lost','push')").fetchone()[0] or 0.0
    val = round(start + total, 2)
    set_cfg(conn, "bankroll", val)
    return val


def _drop_duplicate(conn, bet_id: int, kept_id: int) -> None:
    """Retire a duplicate journal row WITHOUT deleting it (audit P0-1).

    These sweeps used to DELETE the copy, which is the one change a public
    journal cannot make and still call itself permanent: the row simply
    stopped existing, its sealed forecast pointed at nothing, and nothing
    said why. Now it moves to a `dropped:<book>` category that no report
    reads, becomes a void so no settled-row query counts it, and says which
    row it duplicated. The audit trigger keeps what it was."""
    conn.execute(
        "UPDATE bets SET category='dropped:' || category, status='void', "
        "why_note=? WHERE id=?",
        (f"duplicate of #{kept_id} — kept as a void so the journal loses no row",
         bet_id))


@_audited("split_watch")
def split_watch_from_longshots(conn) -> int:
    """Repair: move watchlist rows out of the Long Shots record bucket.

    The journal used to put the ENTIRE watchlist — every real-priced homer
    on the slate, often 100+ names a night — into ``category='longshot'``
    alongside the (max three) picks, so the Long Shots W-L was scoring the
    dart board. Watchlist rows are identifiable by their grade ('Watch';
    picks always carry a real grade) and move to ``longshot_watch`` with
    their settled P&L intact. Safe to run every build — a no-op once clean.
    """
    rows = conn.execute(
        "SELECT id, sport, date, player, market FROM bets "
        "WHERE category='longshot' AND grade='Watch'").fetchall()
    moved = 0
    for r in rows:
        dup = conn.execute(
            "SELECT id FROM bets WHERE sport=? AND date=? AND player=? "
            "AND market=? AND category='longshot_watch'",
            (r["sport"], r["date"], r["player"], r["market"])).fetchone()
        if dup:
            _drop_duplicate(conn, r["id"], dup["id"])
        else:
            conn.execute(
                "UPDATE bets SET category='longshot_watch' WHERE id=?",
                (r["id"],))
        moved += 1
    conn.commit()
    return moved


@_audited("move_longshots")
def move_longshots_out_of_main(conn, stake_units: float = 0.1) -> int:
    """Relocate already-journaled long-shot markets into their own bucket.

    Home-run and anytime-TD props that cleared the main board were being
    journaled twice — once in the headline record, once in the long-shot
    bucket. The headline record is supposed to describe the picks the
    model stands behind, not a board of plus-money darts, so the main
    copies are moved out (or dropped when the long-shot copy already
    exists) and the bankroll is restated."""
    marks = ",".join("?" for _ in LONGSHOT_MARKETS)
    rows = conn.execute(
        f"SELECT * FROM bets WHERE category='main' AND market IN ({marks})",
        tuple(LONGSHOT_MARKETS)).fetchall()
    moved = 0
    for r in rows:
        dup = conn.execute(
            "SELECT id FROM bets WHERE sport=? AND date=? AND player=? "
            "AND market=? AND category='longshot'",
            (r["sport"], r["date"], r["player"], r["market"])).fetchone()
        if dup:
            _drop_duplicate(conn, r["id"], dup["id"])
        else:
            if r["status"] == "won":
                pnl = round((american_to_decimal(r["odds"]) - 1.0) * stake_units, 4)
            elif r["status"] == "lost":
                pnl = -stake_units
            elif r["status"] == "push":
                pnl = 0.0
            else:
                pnl = None                    # still open
            conn.execute(
                "UPDATE bets SET category='longshot', stake_units=?, "
                "stake_dollars=0, pnl_units=?, pnl_dollars=0 WHERE id=?",
                (stake_units, pnl, r["id"]))
        moved += 1
    conn.commit()
    recompute_bankroll(conn)
    return moved


# Every board that journals a bet. Polymarket is deliberately absent: its
# flags are not wagers in this ledger, they are graded in
# `predmarkets.json` by their own report card, and folding a
# prediction-market flag rate into a betting P&L would make both numbers
# mean nothing.
TRACKED_SPORTS = ("nfl", "cfb", "mlb", "nba", "wnba", "nhl", "ufc", "cbb")


def sport_report(conn, sport: str,
                 since: str | None = None) -> dict:
    """One sport's whole record — the tuning view.

    The combined page answers "is the system making money", which is the
    question an owner asks. This answers "is THIS model any good", which
    is the question the next change to it depends on, and the aggregate
    actively hides it: a baseball model reading four points hot and a
    football model reading four points cold average to a perfect
    calibration line nobody should trust.
    """
    if own_book(sport):
        return _own_book_report(conn, sport, own_book(sport), since=since)
    perf = performance(conn, sport, since=since)
    # THE SPORT'S OWN all_time, so the page's "N earlier settled picks
    # are not in these numbers" note can be true on a sport scope. It
    # read the whole journal's count: the NFL page said fifteen earlier
    # picks were held out when the NFL had never journaled one — they
    # were baseball's (2026-09-06).
    everything = performance(conn, sport) if since else perf
    return {
        "sport": sport,
        "overall": perf,
        "pooled": pooled_report(conn, sport, since=since),
        "all_time": {
            "overall": everything,
            "hidden_settled": max(0, everything["settled"] - perf["settled"]),
        },
        "curve": pnl_curve(conn, sport, since=since),
        # What the calendar says past its last settled day (edge_state).
        "edge_state": edge_state(conn, sport, since=since),
        "recent": recent_settled(conn, RECENT_LIMIT, sport=sport, since=since),
        "calibration": calibration(conn, sport=sport),
        "calibration_era": calibration(conn, since=MODEL_ERAS[-1]["start"],
                                       sport=sport),
        # Enough graded bets for the numbers above to mean anything. Stated
        # rather than implied: a 3-1 record is not a 75% win rate, and a
        # page that shows one without the other invites exactly that read.
        "thin": perf.get("settled", 0) < MIN_GRADED_FOR_SIGNAL,
        "min_graded": MIN_GRADED_FOR_SIGNAL,
    }


def _own_book_report(conn, sport: str, cats: tuple, since: str | None = None) -> dict:
    """`sport_report`'s shape over a league's own book (OWN_BOOK_SPORTS):
    the headline, the curve the calendar draws, what is still open, the
    settled rows and the calibration, all of that book and that league.

    No ``pooled`` block: the page seats ``pooled.edge`` over ``overall``
    (app.js adoptPooledRecord), and the pooled books do not hold this
    one, so the scope would read zero again. Its ``label`` names it on
    the page's lead in place of "Edge picks"."""
    perf = performance(conn, sport, category=cats, since=since)
    perf["label"] = f"{OWN_BOOK_LABELS.get(sport, sport.upper() + ' picks')} · graded in public"
    everything = performance(conn, sport, category=cats) if since else perf
    return {
        "sport": sport,
        "own_book": list(cats),
        "overall": perf,
        "all_time": {
            "overall": everything,
            "hidden_settled": max(0, everything["settled"] - perf["settled"]),
        },
        "curve": pnl_curve(conn, sport, since=since, category=cats),
        "edge_state": edge_state(conn, sport, since=since, category=cats),
        "recent": recent_settled(conn, RECENT_LIMIT, category=cats, sport=sport, since=since),
        "calibration": calibration(conn, category=cats[0], sport=sport),
        "calibration_era": calibration(conn, category=cats[0], since=MODEL_ERAS[-1]["start"],
                                       sport=sport),
        "thin": perf.get("settled", 0) < MIN_GRADED_FOR_SIGNAL,
        "min_graded": MIN_GRADED_FOR_SIGNAL,
    }


# Below this, a per-sport record is a small sample wearing a percentage.
# Not a gate on showing it — hiding your own results is its own dishonesty
# — but the page says so next to every rate it prints.
MIN_GRADED_FOR_SIGNAL = 30

#: How many settled picks the Record page's receipts list carries, per
#: sport and for the whole journal. It was 20 per sport and 30 pooled,
#: and the page's own button said "Show all 20 settled picks" beside a
#: verdict reading 193 settled — the list was capped and said it was
#: complete (2026-09-06). The page now names the cap; this is what it
#: names. Sixty rows cost about a kilobyte gzipped on the exported file
#: and are more than a phone scrolls.
RECENT_LIMIT = 60




#: Where the last export's game-parlay section spent its seconds (the
#: two-leg pools and their backtest left it 2026-11-16). The settle pass puts it on its phases as
#: ``export_two_leg`` (engine/maintenance._export_record): the section took
#: 63.7 of the export's 144.9 seconds at 04:36 on 10 November, with nothing
#: to say which half.
TWO_LEG_LAST: dict = {}


def _stepup_record(conn, since) -> dict:
    """engine/stepup.bet_record, less the bench; {} when it cannot be read."""
    try:
        from .stepup import bet_record
        return {sp: x for sp, x in bet_record(conn, since).items() if not is_benched(sp)}
    except Exception:                                        # noqa: BLE001
        return {}


def _game_parlay_record(conn) -> dict:
    """Each league's record of its game parlays and their legs
    (parlayledger.game_parlay_record); never breaks the export."""
    try:
        from . import parlayledger
        rec = parlayledger.game_parlay_record(conn)
    except Exception as exc:                                  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}
    _recent_finals(rec)
    # THE SGPX PARLAYS (engine/sgpx, step ACI), beside each league's game parlays, each kind by its own name.
    try:
        from . import parlayledger
        for sp, kinds in parlayledger.game_parlay_record(conn, sources=parlayledger.SGPX_SOURCES).items():
            rec.setdefault(sp, {}).update(kinds)
    except Exception as exc:                                  # noqa: BLE001
        # Said in the export's log, not in the record: every key of it is a league the page draws.
        print(f"  ⚠️ the SGPX parlays' record not read ({type(exc).__name__}: {exc})")
    _recent_faces(rec)
    return rec


def _recent_faces(rec: dict, stored: dict | None = None) -> int:
    """EACH NEWEST TICKET'S LEGS WEAR THEIR FACES (step AIT, 28 November 2026). Ethan, with a screenshot of a
    finished game's tickets on the Record, each wearing drawn helmets with initials: "Also fix how there is no
    headshots on the game report record page here". The journal keeps no photo, so each leg of the newest
    tickets, the SGPX ones too, is given its sport's stored photo (engine/boardfaces.record_faces, which never
    raises and says when it fails). ``stored``: {sport: photos}, when the caller has them. How many got one."""
    from . import boardfaces
    n = 0
    for sport, kinds in (rec or {}).items():
        if not isinstance(kinds, dict):
            continue
        legs = [leg for block in kinds.values() if isinstance(block, dict)
                for t in block.get("recent") or [] if isinstance(t, dict) for leg in t.get("legs") or []]
        if legs:
            n += boardfaces.record_faces([(legs, None)], sport,
                                         stored=None if stored is None else stored.get(sport) or {})
    return n


_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _recent_finals(rec: dict, hist_path=None) -> int:
    """EACH NEWEST TICKET'S GAME, FINAL (step ACC, 22 November 2026). Ethan, with a screenshot of a betting
    app's "Recently Settled" list: "each leg is highlighted green if it won, and if it's highlighted red, that
    leg lost". The Record draws each of the newest tickets that way, each leg over its game's final score and
    day ("409 · PIT 18 – 38 CIN · Final 11/15", app.js settledTicketHTML), so each carries its game's score
    (``final``: {"home", "away"}) and kickoff day (``day``) off the history's games table, found the way a bet
    is graded (`_hist_where`: an NFL ticket's week, any other's day). A game the table does not hold is left
    as it was, and the page says the clubs and the day alone. Never breaks the export: returns how many it
    found."""
    found = 0
    try:
        from .db import DEFAULT_DB as _HIST, read_only as _read_only
        path = Path(hist_path if hist_path is not None else _HIST)
        # A box without the history has no finals to give, and opening it would leave an empty file behind.
        if not path.is_file():
            return 0
        hist = _read_only(path)
    except Exception:                                         # noqa: BLE001
        return 0
    try:
        for sport, kinds in (rec or {}).items():
            if not isinstance(kinds, dict):
                continue
            for block in kinds.values():
                for t in (block.get("recent") or []) if isinstance(block, dict) else []:
                    away, _, home = str(t.get("game") or "").partition("@")
                    if not away or not home or not t.get("date"):
                        continue
                    where, args = _hist_where({"sport": sport, "date": str(t["date"])})
                    row = hist.execute(
                        f"SELECT home_score, away_score, date FROM games WHERE {where} AND home=? AND away=? "
                        "AND home_score IS NOT NULL AND away_score IS NOT NULL LIMIT 1",
                        (*args, home, away)).fetchone()
                    if not row:
                        continue
                    t["final"] = {"home": row[0], "away": row[1]}
                    day = str(row[2] or "") or (str(t["date"]) if _ISO_DAY.match(str(t["date"])) else "")
                    if day:
                        t["day"] = day[:10]
                    found += 1
    except Exception:                                         # noqa: BLE001
        pass
    finally:
        hist.close()
    return found


def _two_leg_record(conn) -> dict:
    """Each game's parlays on the record (parlayledger.report_game_parlays) as
    ``game``: the three-leg tickets and the scorer pairs, tracked from their
    first day (2026-11-14). Never breaks the export.

    THE TWO-LEG PARLAYS RETIRED FROM THE RECORD (2026-11-16; Ethan: "retire the
    2 leg parlays record and shit"). Their pools' record and the backtest that
    paired every graded day of our past picks left the Record page with them,
    and the export stopped working them out: the backtest alone took up to a
    minute of the settle pass's export (55.8 s on 7 November). Their tickets
    stay in the journal; tools/parlay_study.py still reads them."""
    import time as _time
    out: dict = {}
    TWO_LEG_LAST.clear()
    t0 = _time.monotonic()
    try:
        from . import parlayledger
        out["game"] = parlayledger.report_game_parlays(conn)
    except Exception as exc:                                  # noqa: BLE001
        out["game"] = {"error": f"{type(exc).__name__}: {exc}"}
    TWO_LEG_LAST.update(report_s=round(_time.monotonic() - t0, 1))
    return out


def _parlay_report(conn) -> dict:
    """The parlay bucket, or an empty one. Imported here rather than at the
    top so parlayledger stays a leaf module — it reads this file's tables and
    reuses its CLV, and a top-level import either way would be a cycle."""
    try:
        from . import parlayledger
        return parlayledger.report(conn)
    except Exception:          # never let the parlay bucket break the record
        return {"graded": 0, "open": 0, "probation": True}


def _edge_rows(conn, category: str = "main",
               since: str | None = None) -> list[dict]:
    """Settled bets in the shape the information test wants."""
    q = ("SELECT status, hit_prob, odds FROM bets WHERE status IN "
         "('won','lost') AND category=? AND stake_units > 0")
    args: list = [category]
    if since:
        q += " AND date >= ?"
        args.append(since)
    return [dict(r) for r in conn.execute(q, args)]


def record_edge_run(conn, category: str = "main",
                    since: str | None = None) -> dict | None:
    """Measure and bank the information test. Called from the settle, so
    the series grows on its own.

    The measurement that made this worth automating took a terminal and a
    person remembering to run it — which in practice means it gets run
    when something feels wrong, exactly the moment least able to tell a
    real change from the mood that prompted the check.
    """
    from . import edgehistory
    rows = _edge_rows(conn, category, since=since)
    return edgehistory.record(conn, rows, category=category,
                              clv=_edge_clv(conn, category, since))


def _edge_clv(conn, category: str = "main",
              since: str | None = None) -> dict | None:
    """The panel's second instrument: mean price CLV and its error.

    One implementation, used by the banked run AND by the live snapshot —
    they print the same "over N bets with a close" sentence, and two
    copies of this arithmetic is two chances for those N to differ.
    """
    try:
        q = ("SELECT side, odds, closing_odds FROM bets WHERE status IN "
             "('won','lost') AND category=?")
        args: list = [category]
        if since:
            q += " AND date >= ?"
            args.append(since)
        clvs = [c for c in (_bet_price_clv(b) for b in conn.execute(q, args))
                if c is not None]
        if not clvs:
            return None
        mean = sum(clvs) / len(clvs)
        var = (sum((c - mean) ** 2 for c in clvs) / (len(clvs) - 1)
               if len(clvs) > 1 else 0.0)
        return {"clv_mean": mean, "clv_se": (var / len(clvs)) ** 0.5,
                "clv_n": len(clvs)}
    except Exception:                                       # noqa: BLE001
        return None


def _edge_snapshot(conn, category: str = "main",
                   since: str | None = None) -> dict | None:
    """The information test as it stands RIGHT NOW over the displayed window.

    MEASURED FRESH RATHER THAN READ BACK. Ethan, 2026-08-23, pointing at
    the panel's header: "fix where it says 500 bets" — it read "558
    settled bets" beside a 431-pick record, because this returned the
    last BANKED run and every banked run was measured over the whole
    journal.

    Banking is still right for the trend: each stored run is what the
    test said on the night it ran, and rewriting those would be inventing
    a history. But the headline number is a statement about the record on
    screen, so it is computed over the same bets that record covers.
    """
    from . import edgehistory
    if not since:
        return edgehistory.latest(conn, category)
    rows = _edge_rows(conn, category, since=since)
    m = edgehistory.measure(rows)
    if m is None:
        return None            # all winners or all losers: AUC undefined
    m["category"] = category
    # The denominator the "Data quality" tile needs: won/lost staked rows
    # in this window — the rows the test COULD use. measure() then drops
    # any without a stored probability, so eligible - n is exactly "how
    # many settled picks have no probability". The tile used to derive
    # this from overall.settled instead, which counts PUSHES — so one
    # push made the panel read "Partial — 1 settled pick(s) have no
    # stored probability" forever, a false sentence about data integrity
    # on the panel whose whole job is being believed (2026-08-24 review).
    m["eligible"] = len(rows)
    for k, v in (_edge_clv(conn, category, since) or {}).items():
        m[k] = v
    return m


def _edge_series(conn, category: str = "main") -> list[dict]:
    from . import edgehistory
    return edgehistory.series(conn, category)


#: The Record page's section order and reader-facing names, keyed by the
#: ledger categories each section pools. Ethan, 2026-09-01: "the edge
#: bets have a certain section and record spot, the most likely bets
#: have a record spot, and excetra."
BOOK_SECTIONS = (
    ("edge", "Edge bets", ("main", "paper")),
    ("likely", "Most Likely", ("likely",)),
    # ITS OWN LINE, NOT FOLDED INTO EITHER NEIGHBOUR. Staked from
    # 2026-09-19 at Ethan's call, below its own bar and knowingly (see
    # LIKELY_LIVE_SPORTS). Beside "Most Likely" it would be read as that
    # book's record, which is a different question answered by a
    # different sample; inside "Edge bets" it would move the one number
    # in this project that has been kept honest the longest.
    ("likely_live", "Most Likely — staked", (LIKELY_LIVE_CATEGORY,)),
    ("longshots", "Long Shots", ("longshot",)),
)

#: THE OTHER BOOKS, so a league's scope can show every bet it placed.
#:
#: Ethan, 2026-09-19: "i want all bets shown on the record page that had
#: been placed and cfb isnt showing that." College football's journal
#: holds 210 rows under `stale` on top of the three books above, and a
#: sport's scope drew none of them: the panels that render these buckets
#: — `recStaleSection`, `recFormSection`, `recLooseSection` — are written
#: `scoped ? "" : X`, whole-journal only, because their payloads have no
#: per-sport cut. So the rows existed, were graded, and appeared nowhere
#: a reader could scope to.
#:
#: These are SHADOW BOOKS and stay shadow books. Nothing here is in the
#: headline: `performance` defaults to BOOK = ("main","paper"), so the
#: P&L, the curve and the verdict cannot see them. What changes is only
#: that a league's own page admits they exist.
#:
#: `potd` and `ufc` are deliberately absent — `recPotdSection` already
#: takes `potd_by_sport[scope]` and `recUfcSection` draws the UFC card,
#: both on the sport's own scope. Listing them here would print one
#: book's record twice on one screen, which is the failure the ROI
#: comment in `book_records` was written for.
#: WHAT A SCOPE CHIP COUNTS: picks the site RECOMMENDED.
#:
#: Ethan, 2026-09-19, looking at the chip row after the first version of
#: `journaled_counts` shipped: "why is it showing we have so many bets
#: recorded now". MLB read 7,951. Its recommended books hold 1,724 —
#: edge 743, Most Likely 586, Long Shots 395. The other ~6,200 were the
#: SAMPLERS: 3,040 looser-gates rows, 2,433 stale-line flags, 370 desk
#: contracts, 327 form rows. Those are measurements the engine runs on
#: its own; nobody was ever told to bet one. Counting them on a badge
#: that reads "MLB 7951" overstates what this site recommended by four
#: times, and a record that overstates is the one thing this page
#: exists not to do.
#:
#: So the chip counts these books and the shadow ones are SHOWN without
#: being counted — visible under "Also tracked, never staked", outside
#: every total. `potd` and `ufc` join the three headline books here
#: because both are real recommendations with their own section.
RECOMMENDED_CATEGORIES = tuple(
    c for _k, _l, cs in BOOK_SECTIONS for c in cs) + (POTD_CATEGORY, "ufc")

SHADOW_SECTIONS = (
    ("stale", "Stale-line flags", ("stale",)),
    ("form", "Form sampler", ("form",)),
    ("loose", "Looser gates", ("loose",)),
    ("longshot_watch", "Long-shot watch", ("longshot_watch",)),
    ("predmarket", "Prediction desk", ("predmarket",)),
)


def journaled_counts(conn, since: str | None = None) -> dict:
    """``{"all": {settled, open}, "by_sport": {sp: {settled, open}}}``.

    WHAT THE SCOPE CHIPS COUNT, and the reason this exists rather than
    the chips reading a book.

    Their own comment promises "rows journaled in that scope, open and
    settled together", and it was computed from `overall`, which is
    `performance(...)` — the EDGE book, staked. Every other book was
    outside it. So college football's chip read 0 beside a page holding
    246 graded Most Likely rows and 210 stale-line flags, and UFC's read
    0 beside eighteen graded fights. Ethan, 2026-09-19: "i want all bets
    shown on the record page that had been placed."

    Counted with NO STAKE FILTER — that is the half that was broken, and
    it is why a probation league read 0 — but over `RECOMMENDED_CATEGORIES`
    only. The first version of this counted every category and MLB's chip
    jumped to 7,951 against 1,724 actual recommendations; see that
    constant for why the samplers are shown without being counted.

    The sports still sum to "All bets" because both come from this one
    scan. They would NOT have with no category filter at all: `weather`
    is journaled (2,589 desk contracts) and is not in TRACKED_SPORTS, so
    it has no chip, and its rows landed in the total with nothing under
    it to account for them — 13,093 on the badge against 10,417 summed
    beneath. Every category counted here belongs to a board with a chip.

    VOIDS ARE EXCLUDED. A voided bet was refunded — no result, no stake
    at risk — and every panel on the page leaves it out, so counting it
    in the badge would put a number on the chip that nothing under it
    adds up to. The 119 college voids are the case that made this worth
    stating.
    """
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    # THE BOARD'S PICKS COUNT HERE TOO, each once (`books_sql`): since
    # 2026-09-26 they are the Most Likely picks a reader sees, and a chip
    # that left them out could never add up to the sections under it.
    books, bk_args = books_sql(RECOMMENDED_CATEGORIES + (BOARD_CATEGORY,))
    args: tuple = tuple(bk_args) + ((since,) if since else ()) + _bargs
    out: dict = {}
    tot = {"settled": 0, "open": 0}
    for r in conn.execute(
            "SELECT sport, "
            "SUM(status IN ('won','lost','push')) s, "
            "SUM(status='open') o "
            "FROM bets WHERE status IN ('won','lost','push','open') "
            f"AND {books}"
            + win + " GROUP BY sport", args):
        if not r["sport"]:
            continue
        out[r["sport"]] = {"settled": r["s"] or 0, "open": r["o"] or 0}
        tot["settled"] += r["s"] or 0
        tot["open"] += r["o"] or 0
    return {"all": tot, "by_sport": out}


def book_records(conn, since: str | None = None, sections=None) -> dict:
    """``{sport: {section: {label, n, w, l, push, net_u, roi, markets}}}``.

    One scan, grouped by sport × category × market, so the Record page
    can give every book its own record spot per sport, with per-market
    rows underneath (labeled by ``markets.words`` on the page — the
    homers/touchdowns/hits/rebounds words, never retyped). Sections a
    sport has never journaled are simply absent, and markets ride inside
    their section sorted by volume so the busiest line leads.

    ``sections`` picks WHICH books to report and defaults to the three
    the Record page leads with. Pass ``SHADOW_SECTIONS`` for the
    quarantined ones instead — same scan, same arithmetic, a different
    slice — rather than writing a second copy of this ROI math, which is
    the one place a push must stay out of the denominator.
    """
    sections = BOOK_SECTIONS if sections is None else tuple(sections)
    _bench, _bargs = off_record_sql()
    win = (" AND date >= ?" if since else "") + _bench
    args: tuple = ((since,) if since else ()) + _bargs
    cat_to_sec = {c: key for key, _, cats in sections for c in cats}
    labels = {key: label for key, label, _ in sections}
    out: dict = {}
    for r in conn.execute(
            "SELECT sport, category, market, COUNT(*) n, "
            "SUM(status='won') w, SUM(status='lost') l, "
            "SUM(status='push') p, COALESCE(SUM(pnl_units),0) u, "
            # STAKE AT RISK, the same denominator performance() uses: a
            # pushed bet handed its stake back and risked nothing, so it
            # is not in the ROI's denominator. Counting it here put two
            # ROIs for ONE book on one screen — +34.2% on the verdict and
            # +31.9% on the "Edge bets" header under it (2026-09-06).
            "COALESCE(SUM(CASE WHEN status='push' THEN 0 ELSE stake_units END),0) s "
            "FROM bets WHERE status IN ('won','lost','push')" + win
            + " GROUP BY sport, category, market", args):
        sec = cat_to_sec.get(r["category"])
        if not sec or not r["sport"]:
            continue
        sport = out.setdefault(r["sport"], {})
        book = sport.setdefault(sec, {
            "label": labels[sec], "n": 0, "w": 0, "l": 0, "push": 0,
            "net_u": 0.0, "staked": 0.0, "markets": {}})
        book["n"] += r["n"]; book["w"] += r["w"] or 0
        book["l"] += r["l"] or 0; book["push"] += r["p"] or 0
        book["net_u"] += r["u"]; book["staked"] += r["s"]
        m = book["markets"].setdefault(r["market"], {
            "n": 0, "w": 0, "l": 0, "net_u": 0.0, "staked": 0.0})
        m["n"] += r["n"]; m["w"] += r["w"] or 0; m["l"] += r["l"] or 0
        m["net_u"] += r["u"]; m["staked"] += r["s"]
    for sport in out.values():
        for book in sport.values():
            book["roi"] = (round(book["net_u"] / book["staked"], 4)
                           if book["staked"] else 0.0)
            book["net_u"] = round(book["net_u"], 2)
            book["staked"] = round(book["staked"], 2)
            for m in book["markets"].values():
                m["roi"] = (round(m["net_u"] / m["staked"], 4)
                            if m["staked"] else 0.0)
                m["net_u"] = round(m["net_u"], 2)
                m["staked"] = round(m["staked"], 2)
    return out


def _benched_settled(conn, since: str | None = None) -> int:
    """How many settled, staked rows the bench keeps off this record.

    Scoped per league on purpose — a scoped read is never filtered, so
    this is the one call that can still see them.
    """
    n = 0
    for sp in BENCHED_SPORTS:
        try:
            n += performance(conn, sp, category=BOOK + (BENCH_CATEGORY,),
                             since=since)["settled"]
        except Exception:                                     # noqa: BLE001
            continue
    return n


from . import zeno as _zeno                                      # noqa: E402


#: The settle lane's own state (engine/maintenance.STATE_PATH); its
#: `last_settle_ts` says when its last pass began.
LANE_STATE = ROOT_DIR / "data" / "cache" / "maintenance.json"
#: What the lane's child is doing now (launch.chore_child): a `step` and
#: its `since` while a pass runs, both None between passes.
LANE_RUN = ROOT_DIR / "data" / "cache" / "chores_settle.json"
#: A build leaves the settle to the lane while the lane's last pass began
#: this recently, or while one is running. Fifteen minutes was the first
#: cut and it never fired on the box: a pass there runs six minutes and
#: more, and the stamp (its start, written at its end) read 17 minutes old
#: beside a pass in progress (box run, 2026-10-17).
LANE_ALIVE_S = 40 * 60
#: A pass "running" longer than this is the lane's own kill ceiling
#: (launch.CHORE_TIMEOUT_S): a state file that old is a dead child's.
LANE_RUN_MAX_S = 45 * 60
#: Set when a build journals while the lane owns the record; the lane's next
#: pass exports record.json when it is set (engine/maintenance.settle_open).
RECORD_DIRTY = ROOT_DIR / "data" / "cache" / "record_dirty"


def settle_lane_alive(now: float | None = None) -> bool:
    """Is the settle lane running a pass now, or did its last pass begin
    within LANE_ALIVE_S? False when neither file says so — the builds then
    settle as they always did."""
    import time as _time
    now = now if now is not None else _time.time()

    def _read(path):
        try:
            d = json.loads(path.read_text())
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}
    run = _read(LANE_RUN)
    since = run.get("since")
    if run.get("step") and isinstance(since, (int, float)) and 0 <= now - since < LANE_RUN_MAX_S:
        return True
    last = _read(LANE_STATE).get("last_settle_ts")
    return isinstance(last, (int, float)) and 0 <= now - last < LANE_ALIVE_S


def mark_record_dirty() -> None:
    try:
        RECORD_DIRTY.parent.mkdir(parents=True, exist_ok=True)
        RECORD_DIRTY.write_text("1")
    except OSError:
        pass


def record_dirty() -> bool:
    return RECORD_DIRTY.exists()


def clear_record_dirty() -> None:
    try:
        RECORD_DIRTY.unlink()
    except OSError:
        pass


def settle_and_export(conn, hist_conn, sport: str | None = None,
                      logged: int | None = None,
                      path="web/data/record.json", defer: bool | None = None) -> int:
    """THE BUILDERS' ONE DOOR to the record (audit #53): settle this
    league's open bets from history, then publish record.json. Returns the
    number settled.

    `logged` is what the build just journaled. None exports every time
    (the NFL and MLB builders always did); a number exports only when
    something was logged or settled (the NBA and college builders' rule),
    so a quiet cycle does not rewrite the file for nothing. The order and
    the rule now live here, not in five copies.

    LEFT TO THE LANE WHILE THE LANE IS ALIVE (box run, 2026-10-17): this
    was the whole of the NFL build's slowest stage, 184 of its 846 seconds,
    and most of college's 533-second one, on a box that kills a build at
    600 — while the settle lane (engine/maintenance.settle_open) settles
    every league and exports the same file every five minutes anyway. So
    a build with a live lane journals, marks the record changed and goes;
    the lane's next pass exports it. A build with no live lane (a dead
    lane, a machine with none) settles here exactly as before.
    """
    if defer is None:
        defer = settle_lane_alive()
    if defer:
        if logged is None or logged:
            mark_record_dirty()
        print("  record: settle and export left to the settle lane (running, or passed "
              f"within {LANE_ALIVE_S // 60} min)")
        return 0
    import time as _time
    t0 = _time.time()
    settled = settle_from_history(conn, hist_conn, sport=sport)
    t1 = _time.time()
    if logged is None or logged or settled:
        export_json(conn, path)
    # Which half the time went to, on the build's own log: the two were one
    # 90-to-320-second stage on the box and nothing said which.
    print(f"  record: no live settle lane — settled {settled} {sport or 'all'} bet(s) in "
          f"{t1 - t0:.0f}s, record exported in {_time.time() - t1:.0f}s")
    return settled


#: The sections of record.json that only the Record page reads (renderRecord
#: and its rooms in web/js/app.js, which fetch the whole file themselves).
#: record_head.json is the record without them, for every other surface.
#: tests/test_the_site_feels_quick.py holds this list to the page: a key
#: here that any other function starts reading fails the suite.
#: The game parlays' kinds, the Record page's first family (web/js/record.js GP_FAMILIES); the SGPX family is every
#: kind whose name starts "sgpx".
PRODUCT_LINE_PARLAYS = ("three", "two", "scorers", "scorers3")


def product_lines(rec: dict) -> dict:
    """EACH PRODUCT PAGE'S OWN LINE (9 December 2026; the December audit's section 11, docs/QELLYS_FULL_AUDIT_PROMPT.md:
    "Every product's page leads with its own line in the Record's language ('hit X% · we said Y% · the price said
    Z%'), plus units"). ``{product: {league: {settled, win_rate, said, breakeven, net_units[, take]}}}`` from the
    record's own blocks, so a page's line is the Record page's number exactly: Most Likely (`likely_by_sport`), the
    Edge board alone (`by_sport[league].pooled.edge`, the Record's Edge row), the game report picks, Over/Under and the
    Pick of the Day (their `*_by_sport`), the Long Shots (`longshots.by_sport`), and the game parlays and the SGPX, the
    Record page's two families (`game_parlay_record`), whose units are at our take price (``take``). A few hundred
    bytes, kept in the slim copy the product pages read (record_head.json); a league with nothing settled is left
    out. web/js/prodline.js draws it."""
    def rate(v):
        return round(float(v), 4) if v is not None else None

    def line(b, n_key="settled", u_key="net_units"):
        if not isinstance(b, dict) or int(b.get(n_key) or 0) <= 0:
            return None
        n = int(b[n_key])
        wr = b.get("win_rate") if "win_rate" in b else (int(b.get("w") or 0) / n)
        return {"settled": n, "win_rate": rate(wr), "said": rate(b.get("said")),
                "breakeven": rate(b.get("breakeven")), "net_units": round(float(b.get(u_key) or 0.0), 2)}

    def family(kinds: dict, names) -> dict | None:
        bs = [kinds.get(k) for k in names]
        bs = [b for b in bs if isinstance(b, dict) and int(b.get("graded") or 0) > 0]
        if not bs:
            return None
        n = sum(int(b["graded"]) for b in bs)
        said = (sum(float(b["chance"]) * int(b["graded"]) for b in bs) / n
                if all(b.get("chance") is not None for b in bs) else None)
        return {"settled": n, "win_rate": rate(sum(int(b.get("wins") or 0) for b in bs) / n), "said": rate(said),
                "breakeven": None, "net_units": round(sum(float(b.get("net_units") or 0.0) for b in bs), 2),
                "take": True}

    out: dict = {}

    def put(product, sport, x):
        if x:
            out.setdefault(product, {})[sport] = x

    for product, key in (("likely", "likely_by_sport"), ("report", "report_by_sport"),
                         ("overunder", "overunder_by_sport"), ("potd", "potd_by_sport")):
        for sp, b in (rec.get(key) or {}).items():
            put(product, sp, line(b))
    for sp, s in (rec.get("by_sport") or {}).items():
        put("edge", sp, line(((s or {}).get("pooled") or {}).get("edge")))
    for sp, b in ((rec.get("longshots") or {}).get("by_sport") or {}).items():
        put("longshots", sp, line(b, n_key="n", u_key="net_u"))
    gp = rec.get("game_parlay_record") or {}
    for sp, kinds in gp.items():
        if not isinstance(kinds, dict):
            continue
        put("parlays", sp, family(kinds, PRODUCT_LINE_PARLAYS))
        put("sgpx", sp, family(kinds, sorted(k for k in kinds if str(k).startswith("sgpx"))))
    # THE UFC's FIGHT PICKS, its one book, each fight staked at the size it earns (docs/MODEL_AUDIT_UFC.md fix 3: "say
    # on the UFC page how few fights the record holds and what its swing is"): the units staked ride beside the line,
    # so the page can say how far one standard error moves its units.
    ufc = ((rec.get("by_sport") or {}).get("ufc") or {}).get("overall")
    x = line(ufc)
    if x:
        x["staked"] = round(float(ufc.get("units_staked") or 0.0), 2)
        once = (rec.get("ufc_record") or {}).get("each_fight_once")
        if once:
            x["note"] = once["note"]        # 49 entries are 32 fights (_each_fight_once): the line says so too
        put("ufc", "ufc", x)
    return out


RECORD_PAGE_ONLY = (
    "predmarket", "shadow_books", "loss_patterns", "hypothesis_lab",
    "edge_now", "edge_trend", "self_tuning", "board_learning", "regrades",
    "prereg", "audit_log", "forecast_heads", "likely_by_sport",
    "clv_leadtime", "market_words", "likely_calendar",
    # The game report picks' calendar beside it (report_calendar, step AIM).
    "report_calendar",
    # Our number against the line, on the Record page's Calibration room only.
    "number_vs_line", "number_vs_line_by_sport",
    # Each league's game parlays and their legs, on the Record page only.
    "game_parlay_record",
    # 29 December 2026 (the speed pass): 14 more sections the slim copy had gathered since October and no other page
    # reads. Every page of the site was opened with the record watched for what is read off it.
    "calibration_splits", "overunder_by_sport", "overunder_recent", "book_records", "report_recent", "clv_board",
    "potd_claims", "calibration_era", "board_by_sport", "restated", "stale_verdicts", "stepup_record", "near_miss_book",
    "forecast_log",
)

#: The same, for the sections whose names are ordinary words (the page's code says "parlays" and "likely" about other
#: things, so the check on RECORD_PAGE_ONLY cannot read them). tests/test_the_first_record_is_a_small_file.py holds
#: these to every function that is handed the slim copy. The sign-up tour's last step still says how many picks are graded
#: (js/account.js introSteps), so ``all_time`` keeps those three counts.
HEAD_ALSO_LEAVES_OUT = ("by_sport", "parlays", "likely", "all_time")


def head_copy(rec: dict) -> dict:
    """THE FIRST SCREEN'S COPY of the record (record_head.json): what a page other than the Record reads, and nothing
    else. Every visit downloads it. Measured on the live file of 28 December 2026: 1,243,892 bytes, 210 KB on the wire,
    of which one league's sections each (``by_sport``) were half and no page read them; with this 304 KB and 60 KB.

    The pooled book keeps its three totals. Its own days and rows go with the days and rows of the picks we stake where
    those exist, because js/app.js adoptPooledRecord then shows those (``staked``) and never looks at the others."""
    head = {k: v for k, v in rec.items() if k not in RECORD_PAGE_ONLY and k not in HEAD_ALSO_LEAVES_OUT}
    ever = (rec.get("all_time") or {}).get("overall") or {}
    head["all_time"] = {"overall": {k: ever[k] for k in ("settled", "wins", "losses") if k in ever}}
    pooled = head.get("pooled")
    if isinstance(pooled, dict) and pooled.get("overall"):
        st = head.get("staked") if isinstance(head.get("staked"), dict) else {}
        led = bool((st.get("overall") or {}).get("settled"))
        drop = {"curve", "recent"}
        if led and st.get("curve"):
            drop.add("edge_curve")
        if led and st.get("recent"):
            drop.add("edge_recent")
        head["pooled"] = {k: v for k, v in pooled.items() if k not in drop}
    return head


#: The fields a calendar cell and its month line read; the curve's running
#: totals and windows are the edge record's, not the calendar's.
CALENDAR_FIELDS = ("date", "day_u", "n", "w", "l")


def _book_calendar(conn, cats: tuple, since: str | None = None, every: bool = True, need: bool = False) -> dict:
    """``{"all": {"days", "state"}, sport: {...}}`` for the book ``cats``: its settled days through `pnl_curve`, so
    a calendar's days, stake rule, benched rule and window are the edge calendar's exactly, and the same three facts
    past its last settled day (`edge_state`). Every league with a record scope, and All bets; with ``every`` false,
    a scope whose book has no row at all (no settled day, nothing placed) is left out. With ``need``, an All bets day
    keeps what its picks' prices had to win to break even as well (the curve's ``be_sum`` over ``be_n``)."""
    def one(sport):
        fields = CALENDAR_FIELDS + (("be_sum", "be_n") if need and sport is None else ())
        days = [{k: p[k] for k in fields}
                for p in pnl_curve(conn, sport, since=since, category=cats)]
        return {"days": days, "state": edge_state(conn, sport, since=since, category=cats)}
    out = {}
    for sp in (None, *TRACKED_SPORTS):
        if sp is not None and is_benched(sp):
            continue
        cal = one(sp)
        if every or cal["days"] or cal["state"]["last_placed"]:
            out[sp or "all"] = cal
    return out


def likely_calendar(conn, since: str | None = None) -> dict:
    """THE MOST LIKELY PROFIT CALENDAR (Ethan, 2026-10-13: "There should be
    a profit calendar for both edge bets and most likely bets for all
    sports"). ``{"all": {"days", "state"}, sport: {...}}``: the Most Likely
    half (LIKELY_HALF, each pick once) by slate day, through `pnl_curve`
    so its days, stake rule, benched rule and window are the edge
    calendar's exactly, and the same three facts past its last settled
    day (`edge_state`). Every league with a record scope, and All bets.

    Page-only (RECORD_PAGE_ONLY): only the Record page draws a calendar,
    and the slim copy every other page reads stays as it was."""
    return _book_calendar(conn, LIKELY_HALF, since)


#: The game reports' book as a calendar reads it: `pnl_curve`, `edge_state` and `settled_on` take a tuple of books.
REPORT_BOOK = (REPORT_CATEGORY,)


def report_calendar(conn, since: str | None = None) -> dict:
    """THE GAME REPORT PICKS' PROFIT CALENDAR (Ethan, 27 November 2026, on the Record page's calendar: "Also we
    should have a calander for game report picks too"). The report book (REPORT_CATEGORY: every pick a game report
    posts, 0.1 unit each, the numbers "The Game Report Picks and Parlays" prints) by slate day, drawn the way
    `likely_calendar` draws the Most Likely half (`_book_calendar`). A scope whose reports have posted no pick
    (baseball and UFC on 27 November) is left out, so its Record page offers no switch to an empty calendar.

    AND THEIR TICKETS (8 December 2026; Ethan, with a screenshot of this calendar: "make sure the units from the sgp
    and sgpx are being put on the calander too, not just the specific picks"). Each game's parlays and the SGPX
    tickets the reports post are on it now (parlayledger.ticket_calendar): each counted as its card on the Record
    counts it, at a unit a ticket, on the day of its last game. A day's cell is all of it, its W-L each pick and each
    ticket once, and ``parts`` says what each part added ("picks", "parlays", "sgpx": n, w, l, u), so a ticket's
    unit is never hidden inside a day of tenth-unit picks. Until then the parlays were left off because one ticket
    outweighs ten picks; the parts are how the page says so.

    AND WHAT A NORMAL NIGHT IS (30 December 2026, engine/nightrange): ``night`` on a day with parlays, how many of them
    our own chances said would land, the range 8 nights in 10 should fall in, and how many are still to be graded.
    An All bets day keeps what its picks needed too (``be_sum``, ``be_n``): the report book's own ``breakeven`` is one
    number for the whole record, and the page's card on a year needs that year's days.

    Page-only (RECORD_PAGE_ONLY), like the Most Likely calendar."""
    cal = _book_calendar(conn, REPORT_BOOK, since, every=False, need=True)
    nights: dict = {}
    try:
        from . import parlayledger
        tickets = parlayledger.ticket_calendar(conn, since=since, nights=nights)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the game reports' tickets not put on their calendar ({type(exc).__name__}: {exc})")
        return cal
    for scope, days in tickets.items():
        if scope != "all" and (scope not in TRACKED_SPORTS or is_benched(scope) or own_book(scope)):
            continue
        c = cal.get(scope)
        if c is None:
            c = cal[scope] = {"days": [], "state": edge_state(conn, None if scope == "all" else scope, since=since,
                                                              category=REPORT_BOOK)}
        by = {d["date"]: d for d in c["days"]}
        for day, parts in days.items():
            d = by.get(day) or by.setdefault(day, {"date": day, "day_u": 0.0, "n": 0, "w": 0, "l": 0})
            picks = {"n": d["n"], "w": d["w"], "l": d["l"], "u": d["day_u"]} if d["n"] else None
            for t in parts.values():
                d["n"] += t["n"]
                d["w"] += t["w"]
                d["l"] += t["l"]
                d["day_u"] = round(d["day_u"] + t["u"], 2)
            d["parts"] = {**({"picks": picks} if picks else {}), **parts}
            # …and what its parlays should have landed (parlayledger.fill_nights, 30 December 2026): beside the parts, not
            # one of them, since what is in ``parts`` is added up.
            if (nights.get(scope) or {}).get(day):
                d["night"] = nights[scope][day]
        # In the curve's own order: a week label sits at its week (`week_label_day`).
        c["days"] = sorted(by.values(), key=lambda d: week_label_day(d["date"]) or str(d["date"] or ""))
    return cal


def export_json(conn, path) -> None:
    """Write the journal's performance to a JSON file the website renders.

    Called after every settle, so the Track Record page always reflects the
    latest graded picks without anyone touching a terminal."""
    import datetime as _dt
    import json as _json
    from pathlib import Path as _Path
    # THE PUBLIC RECORD STARTS AT RECORD_EPOCH; the journal does not.
    # Everything before it is still in the database, still graded, still
    # training the model — see the constant for the whole argument and
    # the conditions it is fair under. `all_time` below is the unscoped
    # answer, exported beside the scoped one so the page can show what it
    # is leaving out rather than quietly leaving it out.
    since = RECORD_EPOCH
    # ONE SCAN PER WINDOW. This ran performance(conn) three times — once
    # for all_time.overall and twice more inside hidden_settled — and
    # performance(conn, since=...) twice, each a full pass over every
    # settled bet, on a path the settle loop executes every five minutes
    # on a one-core box. show_epoch() already did it the cheap way.
    allp = performance(conn)
    scoped = performance(conn, since=since)
    # HIS TICKETS ARE THE PRODUCT, HIS TOTALS THE PROOF (Ethan,
    # 2026-09-26: "you only get access to the bets if you paid"). The
    # free half rides record.json; the bets go to their own paid board.
    # The tickets Claude wrote from slips they sent (data/zeno_manual.json)
    # come in first — idempotent, and never fails the export.
    try:
        _zeno.import_manual()
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️  Zeno's hand-written tickets not imported — {type(exc).__name__}: {exc}")
    _zeno_block, _zeno_tickets = _zeno.split(_zeno.block_or_empty())
    # THE RECORD THE PAGE SHOWS AS THE MODEL'S (`pooled`: the edge board
    # and the Most Likely board as one — app.js adoptPooledRecord seats it
    # as `overall`). The combined line adds Zeno to THIS, not to the edge
    # book alone: Ethan, 2026-09-26, "my bets plus the sites bets does not
    # equal that" — the tile under it read 1236-867-9, +4.3u, while the
    # combined one had added him to the edge book's 588-539, +2.1u.
    _pooled = pooled_report(conn, since=since)
    # THE RECORD AT OUR STAKES (engine/stakeplan, v4, 2026-10-31): every
    # graded pick of the headline record at the stake the rule would have
    # given it on its day — Edge picks on the price ladder, Most Likely
    # picks tracked until a league's book beats the price. One read and one
    # walk for every page; the plan it ends on is stored for the journal.
    try:
        from . import stakeplan as _stakeplan
        _staked = _stakeplan.staked_reports(
            conn, sports=[sp for sp in TRACKED_SPORTS if not is_benched(sp)], since=since)
        set_cfg(conn, STAKE_PLAN_KEY, json.dumps(_staked.get("plan") or {}, sort_keys=True))
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  staked record skipped — {type(exc).__name__}: {exc}")
        _staked = {}
    # THE MAIN RECORD, EVERYTHING IN IT (8 December 2026): what the game reports and the SGPX post beyond the
    # record the page leads with, as parts it adds to that record (`everything_parts`).
    try:
        _everything = everything_parts(conn, sports=[sp for sp in TRACKED_SPORTS if not is_benched(sp)],
                                       since=since)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the main record's parts skipped — {type(exc).__name__}: {exc}")
        _everything = {"overall": {}, "by_sport": {}}
    out = {
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "record_epoch": since,
        # The reader's word for every market id, shipped rather than
        # retyped in the front end. The Record page's splits table had a
        # hand-kept copy of this and it had drifted: it spelled the
        # basketball markets `points`/`rebounds`/`assists` while the
        # journal stores `pts`/`reb`/`ast`, so those rows rendered raw
        # beside "Total Bases" and "Outs Recorded". See engine/markets.
        "market_words": _markets.words(),
        "all_time": {
            "overall": allp,
            "curve_from": (pnl_curve(conn) or [{}])[0].get("date"),
            # The count that makes the disclosure concrete: "N settled
            # picks before this date are journaled and still train the
            # model" is a fact a reader can weigh. "Some" is not.
            "hidden_settled": max(0, allp["settled"] - scoped["settled"]),
            # AND WHAT THE BENCH TAKES OUT, counted the same way and for
            # the same reason the line above exists: "exported beside the
            # scoped one so the page can show what it is leaving out
            # rather than quietly leaving it out."
            #
            # A benched league's rows are journaled, graded, and absent
            # from every figure on this page. That is what was asked for
            # and it is the right call for the league — but a public
            # betting record that silently drops a league is the one
            # shape this project cannot ship, because every other
            # exclusion on this page is disclosed and a reader has no
            # way to tell which kind they are looking at.
            #
            # A COUNT, NOT THE ROWS. No league is named, no bet is
            # shown, nothing here is scoped to: Ethan, 2026-09-21, "I
            # don't want wnba Past bet or new bet on the record page."
            "benched_settled": _benched_settled(conn, since),
        },
        "overall": scoped,
        "pooled": _pooled,
        # The game reports' own picks, every game's parlays and the SGPX tickets: the parts the page adds to its
        # headline so the main record holds all of them (`everything_parts`; app.js everythingTotals).
        "everything": _everything["overall"],
        # The record the site leads with since 2026-10-31 (engine/stakeplan):
        # its overall, curve and newest rows, and what the rule stakes next.
        "staked": {k: _staked[k] for k in ("overall", "curve", "recent", "plan")
                   if k in _staked},
        "mlb": performance(conn, "mlb", since=since),
        "nfl": performance(conn, "nfl", since=since),
        "curve": pnl_curve(conn, since=since),
        "edge_state": edge_state(conn, since=since),
        # The Most Likely calendar, every scope (likely_calendar).
        "likely_calendar": likely_calendar(conn, since=since),
        # The game report picks' calendar, every scope with a pick (report_calendar).
        "report_calendar": report_calendar(conn, since=since),
        "recent": recent_settled(conn, RECENT_LIMIT, since=since),
        "model_eras": era_report(conn),
        "longshots": longshot_report(conn, since=since),
        # THE PAPER BOOK, READ BACK. `log_most_likely` has journaled this
        # bucket every night since it shipped and nothing ever read it —
        # a write-only measurement, which is the same as no measurement.
        # Ethan, 2026-08-30: "if it does good then we will attack money
        # and roi and shit to it." This is what "does good" is checked
        # against.
        "likely": likely_report(conn, since=since),
        # THE ONE MOST LIKELY BOARD, BY TIER (engine/likelyboard), pooled
        # and per sport — a sport with nothing in the book is omitted.
        "board": board_report(conn, since=since),
        "board_by_sport": {
            sp: rep for sp, rep in
            ((sp, board_report(conn, since=since, sport=sp))
             for sp in TRACKED_SPORTS if not is_benched(sp))
            if rep.get("settled") or rep.get("open")},
        # THE SAME REPORT, PER SPORT. The Record page has a scope per
        # league, and this section had no per-sport cut to render — so the
        # page dropped it entirely on every scope but "All bets". Ethan,
        # 2026-09-10: "the most likley paper bets for nfl are not showing
        # on nfl. and the most likley paper bets for mlb ar enot showing
        # on lb and so forth."
        #
        # It is the pooled report's own function with a filter, so a
        # sport's bands, shelves, receipts and verdict are all computed on
        # that sport's rows — a page cannot show one league's calibration
        # beside every league's ROI, because there is no path here that
        # mixes them.
        #
        # A sport with nothing in this book is OMITTED rather than emitted
        # empty: the renderer draws nothing for an absent entry, and six
        # empty blobs with their own receipt lists is weight in a payload
        # every visitor downloads.
        "likely_by_sport": {
            sp: rep for sp, rep in
            ((sp, likely_report(conn, since=since, sport=sp))
             for sp in TRACKED_SPORTS if not is_benched(sp))
            if rep.get("settled") or rep.get("open")},
        # THE PICK OF THE DAY'S OWN BOOK, pooled and per sport. Ethan,
        # 2026-09-15: "it will have its own spot on the record page so
        # we can see how it's doing." One row a day per sport, flat
        # stake, so the pooled figure and the per-sport cut are both
        # readable as a plain record rather than a rate.
        # LESS THE BENCH, pooled AND per sport — Ethan, 2026-09-21: "I
        # don't want wnba Past bet or new bet on the record page." The
        # picks are still made and still graded; the page just does not
        # carry them. See `off_record_sql`.
        # THE GAME REPORTS' BOOK (`REPORT_CATEGORY`), pooled and per sport, with
        # its receipts, less the bench like the books beside it. Every league
        # with a row in it; the page draws a league's own on its scope.
        "report": performance(conn, category=REPORT_CATEGORY, since=since),
        "report_by_sport": {
            sp: rep for sp, rep in
            ((sp, performance(conn, sp, REPORT_CATEGORY, since=since))
             for sp in TRACKED_SPORTS if not is_benched(sp))
            if rep.get("settled") or rep.get("open")},
        "report_recent": recent_settled(conn, REPORT_RECENT_LIMIT, category=REPORT_CATEGORY,
                                        since=since, each=LEAGUE_ROWS),
        # THE OVER/UNDER PAGE'S BOOK (engine/overunder.CATEGORY), pooled and per sport, with its receipts.
        "overunder": performance(conn, category=OVERUNDER_CATEGORY, since=since),
        "overunder_by_sport": {
            sp: rep for sp, rep in
            ((sp, performance(conn, sp, OVERUNDER_CATEGORY, since=since))
             for sp in TRACKED_SPORTS if not is_benched(sp))
            if rep.get("settled") or rep.get("open")},
        "overunder_recent": recent_settled(conn, REPORT_RECENT_LIMIT, category=OVERUNDER_CATEGORY, since=since,
                                           each=LEAGUE_ROWS),
        # THE PICKS A TEAMMATE'S ABSENCE MOVED (engine/stepup.bet_record, step AEC), by league and book.
        "stepup_record": _stepup_record(conn, since),
        # THE GAME REPORTS' PARLAYS, LEAGUE BY LEAGUE: tickets, legs, markets and
        # the newest tickets with every leg (parlayledger.game_parlay_record).
        "game_parlay_record": _game_parlay_record(conn),
        # OUR NUMBER AGAINST THE LINE, pooled and per league (`number_vs_line`).
        "number_vs_line": number_vs_line(conn, since=since),
        "number_vs_line_by_sport": {
            sp: x for sp, x in ((sp, number_vs_line(conn, sp, since=since))
                                for sp in TRACKED_SPORTS if not is_benched(sp)) if x["picks"]},
        "potd": performance(conn, category=POTD_CATEGORY, since=since),
        # EVERY LEAGUE THAT NAMES ONE, an empty book included (`POTD_LEAGUES`).
        "potd_by_sport": {
            sp: rep for sp, rep in
            ((sp, performance(conn, sp, POTD_CATEGORY, since=since))
             for sp in TRACKED_SPORTS if not is_benched(sp))
            if rep.get("settled") or rep.get("open") or sp in POTD_LEAGUES},
        # The receipts under it: every settled pick, newest first, so the
        # section can show the run rather than only its total.
        "potd_recent": recent_settled(conn, POTD_RECENT_LIMIT,
                                      category=POTD_CATEGORY, since=since, each=LEAGUE_ROWS),
        # HOW OFTEN IT NAMES ONE — the slates of the last four weeks and
        # how many carried a pick (`potd_days`). Through yesterday.
        "potd_days": _potd_days_or_empty(conn),
        # Per sport × per book × per market — the Record page's section
        # spots (edge / most likely / long shots), with the market rows
        # the page labels via market_words above.
        "book_records": book_records(conn, since=since),
        # THE SAME SCAN, THE QUARANTINED BOOKS. Per sport, so a league's
        # scope can account for every row it placed instead of only the
        # three books it leads with — Ethan, 2026-09-19, on college
        # football's 210 stale rows appearing nowhere they could scope to.
        # Never pooled into any headline: see SHADOW_SECTIONS.
        "shadow_books": book_records(conn, since=since,
                                     sections=SHADOW_SECTIONS),
        # The scope chips' counts — every book, no stake filter, so the
        # badge matches what the scope draws. See `journaled_counts`.
        "journaled": journaled_counts(conn, since=since),
        "stale_flags": stale_report(conn, since=since),
        # Per sport, with the bar it has to clear — see `stale_verdict`.
        "stale_verdicts": stale_verdict(conn, since=since),
        "form_sampler": form_report(conn, since=since),
        "loose_sampler": loose_report(conn, since=since),
        # …and every league's near-misses in it, by side (`log_prop_near_misses`, step AJN).
        "near_miss_book": near_miss_book(conn, since=since),
        # THE PREDICTION DESK — Kalshi paper book (sports cross-model +
        # weather-vs-forecast), earning its stakes on the same terms as
        # every other unproven bucket. See docs/PREDICTION_DESK.md.
        "predmarket": predmarket_report(conn, since=since),
        "ufc_record": ufc_report(conn, since=since),
        # THE WEEK IN ONE CARD (engine/recap; Ethan, 2026-10-04): the last
        # seven days of each published book, which the Record page leads with.
        "weekly_recap": _recap_or_empty(conn),
        # IS THERE AN EDGE AT ALL — the 2026-08-09 finding, kept live
        # rather than re-derived by hand. `edge_now` is the latest run,
        # `edge_trend` the series. See docs/THE_INFORMATION_TEST.md.
        "edge_now": _edge_snapshot(conn, since=since),
        "edge_trend": _edge_series(conn),
        # THE PAPER BOOK as a summary. Note that it is not a book kept
        # OUTSIDE the record: `overall` above defaults to BOOK, which is
        # ("main", "paper"), so these rows are already in every headline
        # number. This line exists so the export still says how much of
        # that pool was staked on paper.
        "paper": performance(conn, category="paper", since=since),
        # ZENO'S RECORD — Ethan's own sportsbook tickets, from its own
        # store and never from this journal. Two provenances, two rows
        # on the page; the one line that adds them is `combined` below,
        # and it always shows the split. Public like the rest of this
        # file; the only write path is the owner token. Never fails the
        # export: a missing store is an empty block. See engine/zeno.py.
        "zeno": _zeno_block,
        # EVERYTHING WE'VE BET: the model's scoped record and Zeno's
        # tickets in one line, the split always beside it (Ethan,
        # 2026-09-26). `overall` above stays the model's alone.
        # On the staked record since 2026-10-31: the model's half of "everything
        # we've bet" is the picks that carry units.
        "combined": _zeno.combined((_staked.get("overall") if _staked else None)
                                   or _pooled["overall"], _zeno_block),
        "paper_mode": paper_mode(conn),
        # `paper_recent` — the hundred paper rows themselves — was dropped
        # on 2026-08-20 along with the Record page panel that was its only
        # reader (Ethan: "we dont really need that area any more").
        #
        # Say the consequence plainly rather than let it be discovered: no
        # page now LISTS an individual paper bet, because `recent_settled`
        # defaults to category="main". Their totals are unaffected — every
        # headline number above pools both books — but the row-by-row
        # receipts below them are money rows only. If those rows are ever
        # wanted back, the honest fix is to widen the main receipts list to
        # BOOK rather than to re-add a second list beside it, since the
        # curve those receipts sit under already counts them.
        # Per-sport, so each model can be tuned on its own evidence rather
        # than on the average of six.
        # SCOPED, and the first draft of this was not — which is the
        # whole bug Ethan hit. "the record page still shows us down 20
        # units … and thats for every spot on the page." The per-sport
        # tabs read THIS block, so leaving it all-time meant the headline
        # said one thing and every tab beside it said another.
        #
        # The reasoning that left it unscoped was wrong on its own terms:
        # this is the WEBSITE's payload and nothing else reads it. The
        # tuning that needs every row — the miner, the calibration fits,
        # the era split — runs in Python against the database, which is
        # untouched. "we will keep all the other data that we dont
        # display for ourselves" is exactly right, and the database is
        # where that data lives.
        # A BENCHED LEAGUE HAS NO ENTRY AND NO CHIP. These two lines are
        # what the Record page's scope selector is built from, so a key
        # here is a league a reader can click to — which is the whole of
        # what Ethan asked to stop: "I don't want wnba Past bet or new
        # bet on the record page."
        # A league with a book of its own (OWN_BOOK_SPORTS) has no staked
        # cut: the stake rule is the edge and Most Likely books', and an
        # all-zero one would be read ahead of its record (askbot, the page).
        "by_sport": {sp: {**sport_report(conn, sp, since=since),
                          "staked": ({} if own_book(sp) else
                                     ((_staked.get("by_sport") or {}).get(sp) or {})),
                          "everything": _everything["by_sport"].get(sp) or {}}
                     for sp in TRACKED_SPORTS if not is_benched(sp)},
        "tracked_sports": [sp for sp in TRACKED_SPORTS
                           if not is_benched(sp)],
        # …AND WHICH LEAGUES THOSE ARE, so a board page can say the true
        # thing instead of the default one. WNBA's Pick-of-the-Day line
        # falls back to "No settled Picks of the Day yet in this league"
        # when its record is absent, and for a benched league that
        # sentence is simply false — there are settled picks; they are
        # on paper. A page that cannot tell "none yet" from "not
        # published" will pick the wrong one every time.
        "benched_sports": list(BENCHED_SPORTS),
        "calibration": calibration(conn, since=since),
        # The same chart scoped to the CURRENT model era — the all-time
        # chart is dominated by picks from gates that no longer exist.
        "calibration_era": calibration(conn, since=MODEL_ERAS[-1]["start"]),
        # By market and by horizon: an aggregate hides a model that is hot
        # on one market and cold on another, which is the pair of errors
        # most worth finding.
        "calibration_splits": calibration_splits(conn, since=since),
        # THE REPLAY BESIDE THE JOURNAL (audit B1-1): the Lab's walk-forward
        # over stored history, calibration numbers only, so the journal's
        # Brier is not the only forecast evidence for a league. {} until
        # the weekly Lab has run.
        "replay": _replay_summary(),
        # The selection haircut. Sits beside the calibration chart because
        # it is the same question asked of a different population: that
        # chart grades the probability surface, this grades the SUBSET we
        # bet, and the gap between them is what selecting on our own
        # estimation error costs. Emitted even when nothing is applied —
        # "measured and calibrated" and "never measured" have to be
        # distinguishable on the page.
        "selection_haircut": _selection_haircut_block(),
        # Sealed first, so the published head covers everything journaled up
        # to this export rather than lagging it by a run.
        "forecast_log": (seal_forecasts(conn), verify_forecast_log(conn))[1],
        # Every change to a journaled row, chained (audit P0-1): the chain's
        # head and length, the recent changes to SETTLED picks with their
        # before and after, and the daily heads anyone can save.
        "audit_log": (seal_audit(conn), verify_audit_log(conn))[1],
        "regrades": recent_regrades(conn),
        "potd_claims": recent_top_pick_claims(conn),
        "forecast_heads": recent_heads(conn),
        # The learning loop, rendered: nightly temperatures, self-closed
        # markets, and the sweep trend. Own history connection, own guard —
        # a missing stats DB (CI, fresh clone) yields an empty block, never
        # a failed export.
        "self_tuning": _with_coverage(_self_tuning_block(), conn),
        # The blind-spot miner: slices of the record whose stated
        # probabilities systematically missed, under false-discovery
        # control. Mined fresh from THIS journal so the page always shows
        # the record it sits on; the persisted store the pick-time veto
        # reads is refreshed at settle time.
        "loss_patterns": _loss_patterns_block(conn),
        # The Most Likely board's own record, sliced by maker, market and
        # claim, and the corrections it adopted from it — engine/boardlearn
        # runs on every settle pass; this reads its last report.
        "board_learning": _board_learning_block(),
        # The hypothesis lab: LLM-proposed slice intersections and the
        # tribunal's verdicts. Read from the store — the export never
        # calls an API; the paid propose step is CLI-only.
        "hypothesis_lab": _with_records(_hypothesis_lab_block(), conn),
        "prereg": _prereg_block(conn),
        # The prose lanes: the nightly postmortem and the weekly model
        # brief, read from their stores — the paid calls happen in the
        # settle pass (capped) and the CLI, never here.
        "prose": _prose_block(),
        # The record re-sized on today's staking scale — receipts above
        # stay receipts; this answers "what WOULD it read" without ever
        # editing a settled row.
        "restated": {"overall": restated_performance(conn, since=since),
                     "by_sport": {sp: restated_performance(conn, sp,
                                                           since=since)
                                  for sp in TRACKED_SPORTS
                                  if not is_benched(sp)}},
        "account_health": account_health(conn, since=since),
        # How much of the record has a real closing line behind it — the
        # honest prerequisite for anything that wants to reason from CLV.
        "clv_coverage": clv_coverage(conn, since=since),
        # The model-versus-market scoreboard, cut by sport AND market
        # (engine/clvboard). clv_coverage answers "can we grade this
        # sport at all"; this answers "does it beat the close", one
        # market at a time, with the sample size beside every number.
        "clv_board": _clv_board(conn, since),
        # WHEN we bet, graded against the close — both books. The models
        # show no edge over the closing price; whether our EARLY prices
        # beat it is the money question, and it accrues on every settled
        # pick instead of waiting on win-loss variance.
        "clv_leadtime": _clv_leadtime(conn, since),
        # §13: the parlay record is reported SEPARATELY and never blended.
        # Its own key, its own tables, its own notional — nothing above this
        # line moves when a ticket settles.
        "parlays": _parlay_report(conn),
        # EACH GAME'S PARLAYS (`two_leg.game`): the key kept from the two-leg
        # parlays, whose own record retired from the page 2026-11-16.
        "two_leg": _two_leg_record(conn),
    }
    # EACH PRODUCT PAGE'S OWN LINE (`product_lines`), from the blocks above so it is the Record page's number, and in
    # the slim copy below, which the product pages read.
    try:
        out["product_lines"] = product_lines(out)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the product lines skipped — {type(exc).__name__}: {exc}")
    p = _Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # Atomic: the Record page polls this file while every settle pass
    # rewrites it — an in-place write hands a poll that lands mid-write
    # a truncated JSON (the same race gate.publish and the profiles
    # already guard against).
    import os as _os
    # One temp file PER PROCESS (audit #53): five builders and the chores
    # export here, and a shared "record.json.tmp" let one process swap in
    # another's half-written copy.
    tmp = p.with_suffix(p.suffix + f".{_os.getpid()}.tmp")
    # Compact (the speed pass, 2026-10-09): the page fetches this on its
    # first screen, and the indentation was ~40% of the bytes.
    tmp.write_text(_json.dumps(out, separators=(",", ":")))
    _os.replace(tmp, p)
    # THE FIRST SCREEN'S COPY (the speed pass, 2026-10-09). Measured on the
    # box: the record is the heaviest thing Home downloads (170 KB on the
    # wire), and over half of it — the prediction desk, the loss patterns,
    # the hypothesis lab, the edge series, the audit trail — is read only
    # by the Record page, which loads this whole file for itself. The same
    # record without those sections, written beside it on every export.
    head = head_copy(out)
    hp = p.with_name("record_head.json")
    htmp = hp.with_suffix(hp.suffix + f".{_os.getpid()}.tmp")
    htmp.write_text(_json.dumps(head, separators=(",", ":")))
    _os.replace(htmp, hp)
    # The paid half, beside it: web/data/zeno.json (a locked stub for the
    # public) and its full copy for members. Never fails the export.
    try:
        _zeno.publish_tickets(_zeno_tickets, p.parent)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️  Zeno's tickets not published — {type(exc).__name__}: {exc}")
