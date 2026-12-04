"""A busy history file that already has its tables still opens (4 December 2026).

On the morning of 4 December every board build died at engine/db.connect's schema step, "database is locked",
while another writer held the file: Most Likely, the game reports and the Sim Games stopped. The tables were all
there. Now a connect that cannot take the lock for the schema step goes on when the core tables are in place (the
next connect migrates); a new file still raises. And the heartbeat reads the file's journal mode and log size.

    python3 tests/test_a_busy_history_file_still_opens.py
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db  # noqa: E402


def _short_wait():
    orig = db.tune
    db.tune = lambda conn: (orig(conn), conn.execute("PRAGMA busy_timeout=100"))[0]
    return orig


def test_a_busy_file_with_its_tables_opens():
    p = os.path.join(tempfile.mkdtemp(), "h.db")
    db.connect(p).close()
    db._SCHEMA_DONE.clear()
    w = sqlite3.connect(p, timeout=0.1)
    w.execute("BEGIN IMMEDIATE")
    orig = _short_wait()
    try:
        c = db.connect(p)
        assert c.execute("SELECT COUNT(*) FROM games").fetchone()[0] == 0
    finally:
        db.tune = orig
        w.rollback()


def test_a_busy_new_file_still_says_so():
    p = os.path.join(tempfile.mkdtemp(), "n.db")
    w = sqlite3.connect(p, timeout=0.1)
    w.execute("PRAGMA journal_mode=WAL")
    w.execute("CREATE TABLE other (a)")
    w.commit()
    w.execute("BEGIN IMMEDIATE")
    orig = _short_wait()
    try:
        db.connect(p)
    except sqlite3.OperationalError as exc:
        assert "locked" in str(exc)
    else:
        raise AssertionError("a file without its tables must not be handed back half made")
    finally:
        db.tune = orig
        w.rollback()


def test_the_heartbeat_reads_the_files_mode():
    p = os.path.join(tempfile.mkdtemp(), "s.db")
    db.connect(p).close()
    st = db.status(p)
    assert st["journal"] == "wal" and st["db_mb"] is not None
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert '"history_db": _history_db_public(),' in src


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
