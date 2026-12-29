"""The two proof chains are walked with one call a row, and answer as they always did (29 December 2026).

Every pick is sealed into a chain the day it is made, and every change to the record into another, so nobody can edit
either afterwards without it showing. The whole of both is walked in every cycle, inside the web server, and again in
every export of the record. Each walk held the whole table in memory and called a function for every value of every
row, and the export then read every bet out of the journal to find the few hundred that had moved. Every link is still
worked out again and compared. What this holds, against the old functions kept here word for word:

  * a link is the link it was, whatever its values are, and a chain sealed by either code is proven by the other;
  * whole, broken at any row in any way, cut short or with rows waiting: the same answer, to the last field;
  * the same picks count as moved, missing and unexplained, a number a hair away still the same number;
  * a walk makes one call a row, judges only the pairs that differ and holds one row at a time;
  * a log from before the chain's second version, an empty one and none at all answer as they did, and so does one
    whose read fails part way.

Fixture ledgers in a temp directory, never the box's. Run directly:
`python3 tests/test_the_proof_chains_are_walked_once_a_row.py`
"""
import hashlib
import json
import random
import sqlite3
import sys
import tempfile
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger                                          # noqa: E402

FIELDS = ("bet_id", "ts", "sport", "date", "player", "market", "side", "line", "odds", "hit_prob", "category")
FIELDS_V2 = FIELDS + ("lead_min", "sealed_ts")
DRIFT = ("sport", "date", "player", "market", "side", "line", "odds", "hit_prob", "category")
GENESIS, AUDIT_GENESIS = "qellys-forecast-log-v1", "qellys-bets-audit-v1"


# --- the functions as they were, word for word but for their names ------------
def _was_fmt(v) -> str:
    return "" if v is None else (f"{v:.6f}" if isinstance(v, float) else str(v))


def _was_forecast_hash(prev_hash: str, row: dict, v: int = 1) -> str:
    fields = FIELDS_V2 if int(v or 1) >= 2 else FIELDS
    parts = [prev_hash or GENESIS]
    for f in fields:
        parts.append(_was_fmt(row.get(f)))
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def _was_same(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return str(a) == str(b)


def _was_verify(conn, drift: bool = True) -> dict:
    try:
        rows = conn.execute(
            "SELECT * FROM forecast_log ORDER BY seq").fetchall()
    except Exception:                                  # noqa: BLE001
        return {"ok": True, "n": 0, "head": None, "broken_at": None,
                "drifted": 0, "unexplained": 0, "missing": 0}
    prev = GENESIS
    keys = rows[0].keys() if rows else []
    for r in rows:
        v = (r["v"] if "v" in keys else None) or 1
        fields = FIELDS_V2 if v >= 2 else FIELDS
        d = {f: r[f] for f in fields}
        if r["prev_hash"] != prev or _was_forecast_hash(prev, d, v) != r["hash"]:
            return {"ok": False, "n": len(rows), "head": None,
                    "broken_at": r["seq"], "verified_through": r["seq"] - 1}
        prev = r["hash"]
    out = {"ok": True, "n": len(rows), "head": prev if rows else None,
           "broken_at": None, "verified_through": len(rows)}
    if drift:
        out.update(_was_drift(conn, rows))
    return out


def _was_drift(conn, rows) -> dict:
    cur = {r["id"]: r for r in conn.execute(
        "SELECT id, " + ", ".join(DRIFT) + " FROM bets")}
    try:
        audited = {r[0] for r in conn.execute(
            "SELECT DISTINCT bet_id FROM bets_audit")}
    except sqlite3.OperationalError:
        audited = set()
    drifted = unexplained = missing = 0
    for r in rows:
        b = cur.get(r["bet_id"])
        if b is None:
            missing += 1
        elif all(_was_same(r[f], b[f]) for f in DRIFT):
            continue
        drifted += 1
        if r["bet_id"] not in audited:
            unexplained += 1
    return {"drifted": drifted, "unexplained": unexplained, "missing": missing}


def _was_audit_hash(prev_hash: str, r) -> str:
    parts = [prev_hash or AUDIT_GENESIS] + [
        _was_fmt(r[k]) for k in ("seq", "bet_id", "ts", "action",
                                 "reason", "old", "new")]
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def _was_verify_audit(conn) -> dict:
    try:
        rows = conn.execute("SELECT * FROM bets_audit ORDER BY seq").fetchall()
    except sqlite3.OperationalError:
        return {"ok": True, "n": 0, "head": None, "broken_at": None, "pending": 0}
    prev = AUDIT_GENESIS
    n = pending = 0
    for r in rows:
        if r["hash"] is None:
            pending += 1
            continue
        if pending or r["prev_hash"] != prev or _was_audit_hash(prev, r) != r["hash"]:
            return {"ok": False, "n": len(rows), "head": None,
                    "broken_at": r["seq"], "verified_through": n, "pending": pending}
        prev = r["hash"]
        n += 1
    return {"ok": True, "n": n, "head": prev if n else None, "broken_at": None,
            "verified_through": n, "pending": pending}


# --- the journals -------------------------------------------------------------
def _journal(rng, n=40, changes=12):
    """A journal of ``n`` picks sealed in three sittings, the first few as version 1 as the box's oldest are, with a
    change log behind it."""
    conn = ledger.connect(Path(tempfile.mkdtemp()) / "ledger.db")
    ledger.configure_bankroll(conn, starting=1000, unit_pct=1)
    names = ("A Judge", "José Ramírez", "", "O'Neal", "x\x1fy", "村上")
    for i in range(n):
        conn.execute(
            "INSERT INTO bets (ts, sport, date, player, market, side, line, odds, hit_prob, edge, stake_units, "
            "stake_dollars, status, category, lead_min) VALUES (?,?,?,?,?,?,?,?,?,0.05,1.0,10.0,'open',?,?)",
            (f"2026-09-01T16:{i % 60:02d}:00", rng.choice(("mlb", "nfl", "nba")), rng.choice(("2026-09-01", "2026-W01")),
             rng.choice(names) + str(i), rng.choice(("hits", "pass_yds")), rng.choice(("OVER", "UNDER", None)),
             rng.choice((1.5, 0.0, -0.0, 3, 274.123456789, None, 1e-7)), rng.choice((-110, 145, None, -110.5)),
             rng.choice((0.6, 0.5712345678, 1, None)), rng.choice(("main", "likely", None)),
             rng.choice((180, 12.25, None, -4.0))))
        if i == 5:
            prev = GENESIS
            for r in conn.execute("SELECT id AS bet_id, ts, sport, date, player, market, side, line, odds, hit_prob, "
                                  "category FROM bets ORDER BY id").fetchall():
                d = dict(r)
                link = _was_forecast_hash(prev, d)
                conn.execute(f"INSERT INTO forecast_log (sealed_ts, {', '.join(FIELDS)}, prev_hash, hash) "
                             f"VALUES ({', '.join('?' * 14)})",
                             ("2026-09-01T12:00:00", *[d[f] for f in FIELDS], prev, link))
                prev = link
        elif i in (n // 2, n - 1):
            ledger.seal_forecasts(conn)
    for _ in range(changes):
        conn.execute("UPDATE bets SET line = ?, status = ? WHERE id = ?",
                     (rng.choice((2.5, 9.0, None)), rng.choice(("won", "lost")), rng.randint(1, n)))
    conn.commit()
    ledger.seal_audit(conn)
    return conn


def _open_the_seals(conn):
    """The journal's own guards taken off, as a hand that meant to edit it would."""
    for t in ledger.AUDIT_TRIGGERS:
        conn.execute(f"DROP TRIGGER IF EXISTS {t}")
    conn.commit()


def _agree(conn, why=""):
    now, was = ledger.verify_forecast_log(conn), _was_verify(conn)
    assert now == was and list(now) == list(was), (why, now, was)
    alone, before = ledger.verify_forecast_log(conn, drift=False), _was_verify(conn, drift=False)
    assert alone == before and list(alone) == list(before), (why, alone, before)
    changes, before = ledger.verify_audit_log(conn), _was_verify_audit(conn)
    assert changes == before and list(changes) == list(before), (why, changes, before)
    return now, changes


def test_a_link_is_the_link_it_was():
    rng = random.Random(7)
    pool = [None, "", "x", "José", "a\x1fb", "None", 0, -110, 10 ** 15, True, 0.0, -0.0, 1.5, 0.1 + 0.2, 1e-7, -2.5e-7,
            0.0000005, 1234567.8901234, float("inf"), b"\x00\xff"]
    for _ in range(600):
        row = {f: rng.choice(pool + [rng.uniform(-300, 300)]) for f in FIELDS_V2}
        prev, v = rng.choice(("", None, GENESIS, "ab" * 32)), rng.choice((None, 1, 2, 3))
        assert ledger._forecast_hash(prev, row, v) == _was_forecast_hash(prev, row, v), (prev, v, row)
        change = {k: rng.choice(pool) for k in ("seq", "bet_id", "ts", "action", "reason", "old", "new")}
        assert ledger._audit_hash(prev, change) == _was_audit_hash(prev, change), (prev, change)
    assert ledger._forecast_hash(GENESIS, {}) == _was_forecast_hash(GENESIS, {}), "a field a row has not got"


def test_each_code_proves_what_the_other_sealed():
    conn = _journal(random.Random(1))
    now, changes = _agree(conn)
    assert now["ok"] and now["n"] == 40 and changes["ok"] and changes["n"] >= 10, (now, changes)
    versions = {r[0] for r in conn.execute("SELECT v FROM forecast_log")}
    assert versions == {None, 2}, "both of the chain's versions are walked"
    # Sealed by the old functions from the first row, and proven by today's.
    prev = GENESIS
    for r in conn.execute("SELECT * FROM forecast_log ORDER BY seq").fetchall():
        link = _was_forecast_hash(prev, dict(r), r["v"] or 1)
        assert (r["prev_hash"], r["hash"]) == (prev, link)
        prev = link
    prev = AUDIT_GENESIS
    for r in conn.execute("SELECT * FROM bets_audit ORDER BY seq").fetchall():
        assert (r["prev_hash"], r["hash"]) == (prev, _was_audit_hash(prev, r))
        prev = r["hash"]


def test_a_chain_tampered_with_anywhere_is_answered_as_it_was():
    broke = 0
    for seed in range(60):
        rng = random.Random(seed)
        conn = _journal(rng, n=16, changes=6)
        _open_the_seals(conn)
        table, cols = rng.choice((("forecast_log", FIELDS_V2 + ("prev_hash", "hash")),
                                  ("bets_audit", ("bet_id", "ts", "action", "reason", "old", "new", "prev_hash", "hash"))))
        for _ in range(rng.randint(1, 2)):
            seq = rng.choice([r[0] for r in conn.execute(f"SELECT seq FROM {table}")])
            how = rng.random()
            if how < 0.55:
                conn.execute(f"UPDATE OR IGNORE {table} SET {rng.choice(cols)} = ? WHERE seq = ?",
                             (rng.choice((None, "x", 1, 2, 0.123456789, "", GENESIS)), seq))
                if table == "forecast_log" and how < 0.1:    # or passed off as another version's row
                    conn.execute("UPDATE forecast_log SET v = ? WHERE seq = ?", (rng.choice((None, 0, 1, 2, 3)), seq))
            elif how < 0.75:
                conn.execute(f"DELETE FROM {table} WHERE seq = ?", (seq,))
            elif how < 0.9:                                  # a change so small the link does not carry it
                conn.execute("UPDATE forecast_log SET hit_prob = hit_prob + 1e-8 WHERE seq = ?", (seq,))
            else:
                conn.execute("UPDATE bets_audit SET hash = NULL, prev_hash = NULL WHERE seq > ?", (seq,))
        conn.commit()
        now, changes = _agree(conn, f"seed {seed}")
        broke += not (now["ok"] and changes["ok"])
    assert broke > 30, f"{broke} of 60 chains were broken by the tampering"
    # A row's version says which fields its link covers, and is not under the link itself.
    conn = _journal(random.Random(5), n=16, changes=0)
    for seq, versions in ((2, (0, 1, 2, 3)), (12, (3, 2, 1, 0, None))):
        for v in versions:
            conn.execute("UPDATE forecast_log SET v = ? WHERE seq = ?", (v, seq))
            now, _changes = _agree(conn, f"row {seq} as version {v}")
            assert now["ok"] == ((seq == 12) == ((v or 1) >= 2)), (seq, v, now)
        conn.execute("UPDATE forecast_log SET v = ? WHERE seq = ?", (None if seq == 2 else 2, seq))
    # Rows gone before the break: it is named by its own number, and every row there is counted.
    conn.execute("DELETE FROM forecast_log WHERE seq < 3")
    now, _changes = _agree(conn, "the first two rows gone")
    assert (now["broken_at"], now["n"], now["verified_through"]) == (3, 14, 2), now
    # The change log: the link before edited and nothing else, and a row waiting in the middle of the sealed ones.
    for how, waiting in (("prev_hash = 'x'", 0), ("prev_hash = NULL, hash = NULL", 1)):
        conn = _journal(random.Random(6), n=16, changes=0)
        for i in range(1, 9):
            conn.execute("UPDATE bets SET stake_units = ? WHERE id = ?", (2.0 + i, i))
        conn.commit()
        assert ledger.seal_audit(conn) == 8
        _open_the_seals(conn)
        conn.execute(f"UPDATE bets_audit SET {how} WHERE seq = 5")
        _now, changes = _agree(conn, how)
        assert changes == {"ok": False, "n": 8, "head": None, "broken_at": 5 + waiting, "verified_through": 4,
                           "pending": waiting}, changes
    # And a row slipped in ahead of them all, which breaks no link: nothing sealed may follow one that waits.
    conn = _journal(random.Random(8), n=16, changes=0)
    conn.execute("UPDATE bets SET stake_units = 3.0 WHERE id < 4")
    conn.commit()
    assert ledger.seal_audit(conn) == 3
    conn.execute("INSERT INTO bets_audit (seq, bet_id, ts, action) VALUES (0, 1, 'now', 'update')")
    _now, changes = _agree(conn, "a row slipped in")
    assert changes == {"ok": False, "n": 4, "head": None, "broken_at": 1, "verified_through": 0, "pending": 1}, changes


def test_the_same_picks_count_as_moved_missing_and_unexplained():
    for seed in range(25):
        rng = random.Random(1000 + seed)
        conn = _journal(rng, n=20, changes=0)
        _open_the_seals(conn)
        for _ in range(rng.randint(0, 9)):
            bet, how = rng.randint(1, 20), rng.random()
            if how < 0.2:
                conn.execute("DELETE FROM bets WHERE id = ?", (bet,))
            elif how < 0.4:                                  # a hair away is the same number
                conn.execute("UPDATE bets SET line = line + 1e-11, hit_prob = hit_prob - 1e-12 WHERE id = ?", (bet,))
            else:
                field = rng.choice(DRIFT)
                conn.execute(f"UPDATE bets SET {field} = ? WHERE id = ?",
                             (rng.choice((None, "x", 1, 1.0, -110, 2.5)), bet))
            if rng.random() < 0.4:
                conn.execute("INSERT INTO bets_audit (bet_id, ts, action) VALUES (?, 'now', 'update')", (bet,))
        if seed % 5 == 0:
            conn.execute("UPDATE forecast_log SET bet_id = NULL WHERE seq = 20")
            conn.execute("UPDATE forecast_log SET hash = ? WHERE seq = 20", (_was_forecast_hash(
                conn.execute("SELECT hash FROM forecast_log WHERE seq = 19").fetchone()[0],
                dict(conn.execute("SELECT * FROM forecast_log WHERE seq = 20").fetchone()), 2),))
        conn.commit()
        now, _changes = _agree(conn, f"seed {seed}")
        assert now["ok"] and {"drifted", "unexplained", "missing"} <= set(now), now
        assert seed % 5 or now["missing"] >= 1, "a sealed pick with no bet is missing"
    conn = _journal(random.Random(3), changes=0)
    conn.execute("UPDATE bets SET line = 99.5 WHERE id IN (3, 4)")
    conn.commit()
    ledger.seal_audit(conn)
    assert {k: ledger.verify_forecast_log(conn)[k] for k in ("drifted", "unexplained", "missing")} == {
        "drifted": 2, "unexplained": 0, "missing": 0}, "two moved, and the change log says so"


def _calls(fn):
    """How many Python functions ``fn`` calls, itself left out."""
    n = [0]

    def seen(_frame, event, _arg):
        n[0] += event == "call"
    keep = sys.getprofile()
    sys.setprofile(seen)
    try:
        fn()
    finally:
        sys.setprofile(keep)
    return n[0] - 1


def _held(fn):
    """The most memory Python held while ``fn`` ran, in bytes."""
    tracemalloc.start()
    try:
        fn()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_a_walk_makes_one_call_a_row_and_judges_only_the_pairs_that_differ():
    conn = _journal(random.Random(11), n=300, changes=0)
    # The link, and on Python before 3.12 the list inside it. The rest is said once a walk, however long the chain.
    a_row, once = 1 if sys.version_info >= (3, 12) else 2, 100
    got = _calls(lambda: ledger.verify_forecast_log(conn, drift=False))
    assert got <= 300 * a_row + once, f"{got} calls to walk 300 forecasts"
    got = _calls(lambda: ledger.verify_forecast_log(conn))
    assert got <= 300 * a_row + once, f"{got} calls to walk 300 forecasts and find that none has moved"
    for i in range(1, 201):
        conn.execute("UPDATE bets SET stake_units = ? WHERE id = ?", (2.0 + i, i))
    conn.commit()
    ledger.seal_audit(conn)
    got = _calls(lambda: ledger.verify_audit_log(conn))
    assert ledger.verify_audit_log(conn)["n"] == 200 and got <= 200 * a_row + once, f"{got} calls to walk 200 changes"


def test_a_walk_holds_one_row_at_a_time():
    conn = _journal(random.Random(12), n=300, changes=0)
    for i in range(400):                                     # ten picks changed over and over, the rest as sealed
        conn.execute("UPDATE bets SET stake_units = ?, line = ? WHERE id = ?", (2.0 + i, i + 0.5, 1 + i % 10))
    conn.commit()
    ledger.seal_audit(conn)
    for name, walk, was in (
            ("the picks", lambda: ledger.verify_forecast_log(conn, drift=False), lambda: _was_verify(conn, drift=False)),
            ("the picks and the journal", lambda: ledger.verify_forecast_log(conn), lambda: _was_verify(conn)),
            ("the changes", lambda: ledger.verify_audit_log(conn), lambda: _was_verify_audit(conn))):
        walk(), was()                                        # what is made once is made
        now, before = _held(walk), _held(was)
        assert now * 3 < before, f"{name}: {now:,} bytes held to walk them, {before:,} when the whole table was"


def _answer(fn):
    try:
        return fn()
    except sqlite3.Error as exc:
        return f"{type(exc).__name__}: {exc}"


def test_a_read_that_fails_part_way_is_answered_as_it_was():
    conn = _journal(random.Random(13), n=300, changes=0)
    for i in range(300):
        conn.execute("UPDATE bets SET stake_units = ? WHERE id = ?", (2.0 + i, 1 + i))
    conn.commit()
    ledger.seal_audit(conn)
    walks = ((ledger.verify_forecast_log, _was_verify), (ledger.verify_audit_log, _was_verify_audit),
             (lambda c: ledger.verify_forecast_log(c, drift=False), lambda c: _was_verify(c, drift=False)))
    # Stopped by the database after so many hundred of its own steps, a few rows in and most of the way through.
    for now, was in walks:
        for hundreds in (0, 1, 5, 25):
            said = []
            for fn in (now, was):
                left = [hundreds]

                def stop():
                    left[0] -= 1
                    return left[0] < 0
                conn.set_progress_handler(stop, 100)
                said.append(_answer(lambda: fn(conn)))
                conn.set_progress_handler(None, 0)
            assert said[0] == said[1] and said[1]["ok"] and said[1]["n"] == 0, (hundreds, said)
    # And by a page of the table that is spoiled on the disk.
    path = Path(conn.execute("PRAGMA database_list").fetchone()[2])
    size = conn.execute("PRAGMA page_size").fetchone()[0]
    links = [conn.execute(f"SELECT hash FROM {t} WHERE seq = 250").fetchone()[0] for t in ("forecast_log", "bets_audit")]
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    conn.close()
    whole = path.read_bytes()
    wanted = ({"ok": True, "n": 0, "head": None, "broken_at": None, "drifted": 0, "unexplained": 0, "missing": 0},
              "DatabaseError: database disk image is malformed")
    for link, walk, want in zip(links, walks, wanted):
        held = bytearray(whole)
        start = held.index(link.encode()) // size * size
        held[start:start + size] = b"\xff" * size
        path.write_bytes(held)
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        said = [_answer(lambda: fn(conn)) for fn in walk]
        conn.close()
        assert said == [want, want], said


def test_an_older_log_an_empty_one_and_none_at_all_answer_as_they_did():
    def bare(sql=""):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(sql)
        return conn
    for conn in (bare(), bare(ledger._FORECAST_LOG)):
        for drift in (True, False):
            try:
                was = _was_verify(conn, drift)
            except sqlite3.OperationalError as exc:            # a log and no journal: it stopped, and still does
                was = str(exc)
            try:
                now = ledger.verify_forecast_log(conn, drift)
            except sqlite3.OperationalError as exc:
                now = str(exc)
            assert ("no such table: bets" in now) if isinstance(was, str) else now == was, (now, was)
        assert ledger.verify_audit_log(conn) == _was_verify_audit(conn)
    # The first version's table, with no column for a version or a lead time.
    old = bare(ledger._FORECAST_LOG + "CREATE TABLE bets (id INTEGER PRIMARY KEY, " + ", ".join(DRIFT) + ");")
    assert "v" not in {r[1] for r in old.execute("PRAGMA table_info(forecast_log)")}
    prev = GENESIS
    for i in range(1, 6):
        d = dict(zip(FIELDS, (i, "t", "mlb", "2026-09-01", f"P{i}", "hits", "OVER", 1.5, -110, 0.6, "main")))
        link = _was_forecast_hash(prev, d)
        old.execute(f"INSERT INTO forecast_log (sealed_ts, {', '.join(FIELDS)}, prev_hash, hash) VALUES "
                    f"({', '.join('?' * 14)})", ("t", *d.values(), prev, link))
        old.execute(f"INSERT INTO bets (id, {', '.join(DRIFT)}) VALUES ({', '.join('?' * 10)})",
                    (i, *[d[f] for f in DRIFT]))
        prev = link
    assert ledger.verify_forecast_log(old) == _was_verify(old) == {
        "ok": True, "n": 5, "head": prev, "broken_at": None, "verified_through": 5, "drifted": 0, "unexplained": 0,
        "missing": 0}
    old.execute("UPDATE bets SET side = 'UNDER' WHERE id = 2")
    assert ledger.verify_forecast_log(old) == _was_verify(old) and _was_verify(old)["unexplained"] == 1, (
        "no change log: a moved pick is unexplained")
    old.execute("UPDATE forecast_log SET odds = 100 WHERE seq = 4")
    assert ledger.verify_forecast_log(old) == _was_verify(old) and _was_verify(old)["broken_at"] == 4
    json.dumps(ledger.verify_forecast_log(old))                # it goes on the record page as it is


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
