"""The Pick of the Day check says how much of the record was written after its game's day (16 December 2026).

Until 16 December the journal kept one pick a league per UTC date, and an evening pick (after midnight UTC, still the
evening in the East) took the next day's place, so the record held picks the card never showed all day and missed
the ones it did (tests/test_the_days_pick_is_locked_on_its_games_day.py). `potdcheck.evening_lines` says, per
league, how many of the record's picks were written on their game's day and how many after it, each with how they
did, and the game days that hold two picks, so the record can be read knowing what the lock did to it.

    python3 tests/test_the_check_counts_the_evening_picks.py
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import potdcheck                                              # noqa: E402
from engine import ledger                                     # noqa: E402


def _journal():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))
    rows = [  # ts (UTC), sport, game_day, status, units
        ("2026-12-14T16:00:00", "nba", "2026-12-14", "lost", -1.0),     # a day pick
        ("2026-12-15T00:40:00", "nba", "2026-12-14", "won", 0.83),      # the 14th's evening, in the 15th's place
        ("2026-12-16T00:30:00", "nba", "2026-12-15", "won", 0.51),      # the 15th's evening, in the 16th's place
        ("2026-12-15T19:00:00", "cbb", "2026-12-15", "won", 0.96),      # a day pick
        ("2026-12-16T15:51:00", "nba", "2026-12-16", "open", None),     # today's, riding
    ]
    for i, (ts, sport, gday, status, pnl) in enumerate(rows):
        conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, status, pnl_units, "
                     "category, game_day) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (ts, sport, gday, f"TEAM{i}", "moneyline", "OVER", 0.5, "FanDuel", -120, status, pnl,
                      ledger.POTD_CATEGORY, gday))
    conn.commit()
    return conn


def test_each_league_splits_its_picks_by_when_they_were_written():
    lines = potdcheck.evening_lines(_journal())
    nba = next(line for line in lines if line.strip().startswith("nba"))
    assert "on the game's day 2 (0-1-0, -1.00u)" in nba, nba
    assert "after it 2 (2-0-0, +1.34u)" in nba, nba
    assert "game days with two picks 1" in nba, nba
    cbb = next(line for line in lines if line.strip().startswith("cbb"))
    assert "on the game's day 1 (1-0-0, +0.96u)" in cbb and "after it 0 (0-0-0, +0.00u)" in cbb, cbb


def test_it_reads_through_the_checks_own_read_only_connection():
    """`main` opens the journal read-only with rows as sqlite3.Row; the read unpacks those too."""
    conn = _journal()
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    conn.close()
    ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    ro.row_factory = sqlite3.Row
    try:
        assert any("after it 2" in line for line in potdcheck.evening_lines(ro))
    finally:
        ro.close()


def test_an_empty_journal_says_so():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))
    assert potdcheck.evening_lines(conn) == ["when the picks were written: none journaled"]


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
