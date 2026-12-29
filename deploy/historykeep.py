#!/usr/bin/env python3
"""The part of data/history.db that cannot be fetched again, packed small.

    python3 deploy/historykeep.py save data/history.db OUT.jsonl.gz
    python3 deploy/historykeep.py check OUT.jsonl.gz [data/history.db]
    python3 deploy/historykeep.py restore OUT.jsonl.gz data/history.db

WHY (29 December 2026). deploy/backup.sh copies history.db whole when the disk
has one and a half times its size free. The file reached 11.8 GB with 9.4 GB
free, so it was skipped every night. Most of it is games and logs that the
ingest reads again; these four tables are not:

  odds_history      every sportsbook price we stored, bought or caught once
  injury_events     when each injury was first seen, by our own clock
  calibration_runs  how honest the odds were, run by run
  game_officials    the crews, from game summaries that may not stay up

`save` streams them straight into a gzip, so it needs only the packed size
free: 600,000 made-up prices were 102 MB in the database and 9.1 MB packed, in
2.7 s and 24 MB of memory. One read transaction, so the copy is one moment's.
Written beside the name with .partial and renamed when it is whole.

`restore` adds the rows a database lacks and changes none it has. Standard
library only.
"""
from __future__ import annotations

import gzip
import json
import os
import sqlite3
import sys

TABLES = ("odds_history", "injury_events", "calibration_runs", "game_officials")
CHUNK = 5000


def save(db: str, out: str) -> dict:
    """{table: rows} written to ``out``. Raises rather than leave half a file."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    part, n = out + ".partial", {}
    try:
        conn.execute("BEGIN")
        with gzip.open(part, "wt", compresslevel=1, encoding="utf-8") as fh:
            for t in TABLES:
                made = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
                if made is None:
                    continue
                cur = conn.execute(f"SELECT * FROM {t}")
                fh.write(json.dumps({"table": t, "columns": [c[0] for c in cur.description], "sql": made[0]}) + "\n")
                n[t] = 0
                while True:
                    rows = cur.fetchmany(CHUNK)
                    if not rows:
                        break
                    fh.writelines(json.dumps(list(r), separators=(",", ":")) + "\n" for r in rows)
                    n[t] += len(rows)
            fh.write(json.dumps({"end": n}) + "\n")
        os.replace(part, out)
    finally:
        conn.close()
        if os.path.exists(part):
            os.remove(part)
    return n


def _lines(path: str):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)


def counts(path: str) -> dict:
    """{table: rows} read back out of a packed file. ValueError when it stops short."""
    n, at, end = {}, None, None
    for x in _lines(path):
        if isinstance(x, dict) and "table" in x:
            at = x["table"]
            n[at] = 0
        elif isinstance(x, dict):
            end = x.get("end")
        else:
            n[at] += 1
    if end != n:
        raise ValueError("it stops short")
    return n


def check(path: str, live: str | None = None) -> tuple:
    """(ok, what to print)."""
    try:
        n = counts(path)
    except (OSError, EOFError, ValueError, KeyError) as exc:
        return False, f"  unreadable: {exc}"
    said = "  " + ", ".join(f"{v} {k}" for k, v in n.items())
    if live and os.path.exists(live):
        conn = sqlite3.connect(f"file:{live}?mode=ro", uri=True)
        try:
            lost = [t for t in TABLES if not n.get(t) and conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
                and conn.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone()]
        finally:
            conn.close()
        if lost:
            return False, said + "\n  EMPTY IN THE BACKUP but not live: " + ", ".join(lost)
    return bool(n), said if n else "  no tables at all"


def restore(path: str, db: str) -> dict:
    """{table: rows added} to ``db``, which may be new."""
    counts(path)                                     # whole, or nothing is touched
    conn = sqlite3.connect(db, timeout=30)
    added, sql, batch, t = {}, "", [], ""

    def flush():
        if batch:
            was = conn.total_changes
            conn.executemany(sql, batch)
            added[t] += conn.total_changes - was
            batch.clear()
    try:
        for x in _lines(path):
            if isinstance(x, dict):
                flush()
                if "table" not in x:
                    break
                t = x["table"]
                if t not in TABLES:
                    raise ValueError(f"not a table this keeps: {t}")
                if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone() is None:
                    conn.execute(x["sql"])
                cols = [c for c in x["columns"] if c.isidentifier()]
                sql = f"INSERT OR IGNORE INTO {t} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
                added[t] = 0
            else:
                batch.append(x)
                if len(batch) >= CHUNK:
                    flush()
        conn.commit()
    finally:
        conn.close()
    return added


def main(argv: list) -> int:
    if len(argv) == 3 and argv[0] == "save":
        n = save(argv[1], argv[2])
        print("  " + (", ".join(f"{v} {k}" for k, v in n.items()) or "none of its tables are here"))
        return 0
    if len(argv) in (2, 3) and argv[0] == "check":
        ok, said = check(argv[1], argv[2] if len(argv) == 3 else None)
        print(said)
        return 0 if ok else 1
    if len(argv) == 3 and argv[0] == "restore":
        for t, k in restore(argv[1], argv[2]).items():
            print(f"  {t}: {k} rows added")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
