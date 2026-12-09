"""The game reports' tickets are read by Best Parlays tier and by version, before anything on the page moves.

9 December 2026, the audit's section 5 (docs/PARLAY_AUDIT_2026-12.md): on the public record the Best Parlays page's
Top tier claimed the most and hit the least (50 of 131 two-leg tickets against 48% said), and the NBA's and NFL's
ticket versions replaced before their game lost (the NBA's three-leg ones hit 17% against about 30% said), almost all
before the lock of 21 November that keeps a posted ticket as posted. Both are registered (H9, H10 in
docs/AUDIT_2026-12_PLAN.md) and `python3 homecheck.py tickets` (engine/ticketaudit) is the read; H10 checks the lock
holds. What is held here:
  * a tier's line is the tickets that stood at the start and wore it; hit less what we said, with its interval;
  * a replaced version is measured by how long before its game's last kept version it was journaled;
  * each test reads forward games only and waits for its registered sample, then says holds or fails;
  * units are said to be at our take price unless a book's quote was logged;
  * the command writes nothing and is not part of `homecheck.py all`.

Run directly: `python3 tests/test_the_tickets_read_by_tier_and_by_version.py`
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger, parlayledger  # noqa: E402
from engine import ticketaudit as TA  # noqa: E402


def _journal(d, forward=0, top_hits=0.2):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    parlayledger.ensure_schema(conn)
    n = 0

    def add(sport, date, source, at_start, tier, joint, won, ts, quoted=None):
        nonlocal n
        n += 1
        conn.execute(
            "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, grade, modeled_joint, status, "
            "pnl_units, at_start, tier, quoted_dec) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (ts, sport, date, f"k{n}", "sgp", 2, source, "AWAY@HOME", joint, "won" if won else "lost",
             1.4 if won else -1.0, at_start, tier, quoted))
    # History (before 9 December): a Top two-leg ticket that lost, a Strong one that won (quoted at a book),
    # and a version replaced 5 hours before the kept one, lost.
    add("nba", "2026-12-05", "game_two", 1, "top", 0.48, False, "2026-12-05T23:00:00")
    add("nba", "2026-12-05", "game_two", 1, "strong", 0.42, True, "2026-12-05T23:00:00", quoted=2.6)
    add("nba", "2026-12-05", "game_three", 0, None, 0.30, False, "2026-12-05T18:00:00")
    for i in range(forward):
        top = i % 2 == 0
        # Top tickets hit `top_hits` of the time at 48% said; Strong ones half at 42% said.
        won = (i // 2) % 10 < int(top_hits * 10) if top else (i // 2) % 2 == 0
        add("nhl", "2026-12-10", "game_two", 1, "top" if top else "strong", 0.48 if top else 0.42, won,
            "2026-12-10T23:00:00")
    conn.commit()
    return conn


def test_a_tier_is_the_tickets_kept_at_the_start_and_a_replaced_version_has_its_lead():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rs = TA.rows(conn)
        assert len(rs) == 3 and {r["kind"] for r in rs} == {"two", "three"}
        rep = next(r for r in rs if r["at_start"] == 0)
        assert abs(rep["lead_h"] - 5.0) < 1e-9, "five hours before the game's last kept version"
        s = TA.summarize([r for r in rs if r["tier"] == "top"])
        assert (s["n"], s["wins"], s["hit"], s["said"]) == (1, 0, 0.0, 0.48) and abs(s["gap"] + 0.48) < 1e-9
        assert abs(s["ci"] - 1.96 * (0.48 * 0.52) ** 0.5) < 1e-9
        q = TA.summarize([r for r in rs if r["tier"] == "strong"])
        assert q["quoted"] == 1 and "1 at a book's quote" in TA.line("Strong", q)
        conn.close()


def test_each_test_waits_for_its_sample_then_reads_forward_games_only():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward=40)
        rs = TA.rows(conn)
        assert TA.h9(rs)[0] == "waiting" and "20 of 150" in TA.h9(rs)[1]
        assert TA.h10(rs)[0] == "waiting" and "40 of 300 decided tickets" in TA.h10(rs)[1] and "(0 replaced)" in TA.h10(rs)[1]
        keep10 = TA.FORWARD_ALL
        try:
            TA.FORWARD_ALL = 40
            assert TA.h10(rs)[0] == "holds", "none of the forward tickets replaced: the lock holds"
        finally:
            TA.FORWARD_ALL = keep10
        keep = TA.FORWARD_TOP
        try:
            TA.FORWARD_TOP = 20
            state, words = TA.h9(rs)
            assert state == "holds", words                  # Top hit 20% at 48% said; Strong 50% at 42%
            assert "owner's" in words
        finally:
            TA.FORWARD_TOP = keep
        conn.close()
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward=40, top_hits=0.5)
        keep = TA.FORWARD_TOP
        try:
            TA.FORWARD_TOP = 20
            assert TA.h9(TA.rows(conn))[0] == "fails", "Top at its claim does not hold"
        finally:
            TA.FORWARD_TOP = keep
        conn.close()


def test_the_command_writes_nothing_and_is_not_in_all():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward=4)
        before = conn.total_changes
        text = "\n".join(homecheck.tickets(conn))
        assert conn.total_changes == before
        assert text.startswith("TICKETS (H9 and H10, registered 2026-12-09)")
        assert "H9, the Top tier over-claims: waiting: 2 of 150" in text
        assert "== forward, games from 2026-12-09" in text and "== history, before 2026-12-09" in text
        assert "Top, every kind: n 1 · hit 0.0% · we said 48.0%" in text
        assert "replaced versions by how long before the game's last kept one: 3 to 12 hours n1" in text
        # Every fixture game is after the lock (21 November): one of history's three was replaced, none forward.
        assert "since the lock (2026-11-22): 1 of 3 replaced" in text and "before the lock" not in text
        assert "since the lock (2026-11-22): 0 of 4 replaced" in text
        assert "at our take price" in text
        conn.close()
    assert homecheck.CHECKS["tickets"][2] is False


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
