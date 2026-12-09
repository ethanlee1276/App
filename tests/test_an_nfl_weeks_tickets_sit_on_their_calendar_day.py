"""An NFL ticket filed under its week sits on its calendar day in the audit's reads (10 December 2026).

The box's first paste of the audit's reads (RUN_NEXT 00v and 00w): H10 read "fails: 187 of 868 replaced before their
start (21.5%): the lock is not keeping what was posted", while the same read's history said the other leagues had 0
of 2,111 replaced since the lock. Every one of the 187 was an NFL ticket. The NFL files a ticket under its week
("2026-W14"), and as text that sorts after every December day, so the forward split (games from 9 December), the
since-the-lock split and the scoreboard's 7-day and 30-day windows all took the NFL's whole season: its three-leg
tickets read 497 in the 7 days, the 30 days and the record alike, and H9's forward count (it switches the Best Parlays
page by itself at 150) carried the NFL's whole season. A ticket's day is now `parlayledger.ticket_day`, the record
pages' own: its date where it is one, else the day it was journaled. A daily league's ticket is the control.

    python3 tests/test_an_nfl_weeks_tickets_sit_on_their_calendar_day.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger, parlayledger  # noqa: E402
from engine import scoreboard as SB  # noqa: E402
from engine import ticketaudit as TA  # noqa: E402


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    parlayledger.ensure_schema(conn)
    n = 0

    def add(sport, date, at_start, ts, won=False, source="game_three"):
        nonlocal n
        n += 1
        conn.execute(
            "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, grade, modeled_joint, status, "
            "pnl_units, at_start, tier) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (ts, sport, date, f"k{n}", "sgp", 3, source, "AWAY@HOME", 0.3, "won" if won else "lost",
             2.0 if won else -1.0, at_start, "strong" if at_start else None))
    # The NFL in October, before the lock: a version replaced two days before its game, and the one kept.
    add("nfl", "2026-W05", 0, "2026-10-02T12:00:00")
    add("nfl", "2026-W05", 1, "2026-10-04T15:30:00", won=True)
    # The NFL this week, after the lock and the registration: one kept.
    add("nfl", "2026-W15", 1, "2026-12-14T19:00:00")
    # A daily league, the control: one before the registration and one after.
    add("nba", "2026-12-05", 1, "2026-12-05T23:00:00")
    add("nba", "2026-12-10", 1, "2026-12-10T23:00:00", won=True)
    conn.commit()
    return conn


def test_a_week_labelled_ticket_reads_its_journal_day():
    assert parlayledger.ticket_day({"date": "2026-W05", "ts": "2026-10-04T15:30:00"}) == "2026-10-04"
    assert parlayledger.ticket_day({"date": "2026-12-05", "ts": "2026-12-06T01:00:00"}) == "2026-12-05"
    assert "2026-W05" > "2026-12-09", "the text order that put October's NFL in December's windows"


def test_the_forward_and_lock_splits_put_the_nfl_where_its_games_were():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rs = TA.rows(conn)
        days = sorted((r["sport"], r["date"], r["day"]) for r in rs)
        assert ("nfl", "2026-W05", "2026-10-02") in days and ("nfl", "2026-W15", "2026-12-14") in days
        fwd = TA.forward(rs)
        assert sorted((r["sport"], r["date"]) for r in fwd) == [("nba", "2026-12-10"), ("nfl", "2026-W15")]
        # H10's forward count: two tickets, none replaced (October's replaced version is history, before the lock).
        assert "2 of 300 decided tickets" in TA.h10(rs)[1] and "(0 replaced)" in TA.h10(rs)[1]
        text = "\n".join(TA.report(conn))
        # History: October's two NFL tickets before the lock (the replaced one among them), the NBA's 5 December one
        # since; forward: this week's two, since the lock, none replaced.
        assert "before the lock: 1 of 2 replaced before their start" in text, text
        assert "since the lock (2026-11-22): 0 of 1 replaced before their start" in text, text
        assert "since the lock (2026-11-22): 0 of 2 replaced before their start" in text, text
        conn.close()


def test_the_scoreboard_windows_take_the_nfl_by_its_day():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        week = SB.parlay_summary(conn, "game_three", since="2026-12-03")
        # This week's NFL ticket and the NBA's 5 and 10 December ones; never October's NFL two.
        assert week["tickets"] == 3, week
        record = SB.parlay_summary(conn, "game_three")
        assert record["tickets"] == 5, record
        nfl_week = SB.parlay_summary(conn, "game_three", since="2026-12-03", sport="nfl")
        assert nfl_week["tickets"] == 1 and nfl_week["hit"] == 0.0, nfl_week
        # The control: a daily league's window is its dates, as before.
        assert SB.parlay_summary(conn, "game_three", since="2026-12-06", sport="nba")["tickets"] == 1
        conn.close()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
