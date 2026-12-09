"""The one board's picks priced above our own chance are read a tier down, before anything on the board moves.

9 December 2026, the audit's section 4 (docs/QELLYS_FULL_AUDIT_PROMPT.md): every league's Most Likely book, on the
public record, loses on the picks whose price needs a bigger chance than ours and breaks even or wins on the rest
(docs/MODEL_AUDIT_<SPORT>.md). That split is the whole record read after the fact, so it is where the idea came
from, not evidence for it: H8 in docs/AUDIT_2026-12_PLAN.md is registered first, and `python3 homecheck.py
withinfirst` (engine/withinfirst) is the read. What is held here:
  * "above" is the Record's own rule (the price's break-even against our chance, whole points, half up as SQLite's
    ROUND gives them) and agrees with the board's own mark (engine/likelyboard.mark_price) away from the half point;
  * re-tiering moves an above pick one tier down and leaves Worth a look's where they are; nothing leaves the list;
  * history is cut at its median day and printed as description; the test reads forward rows only, and waits for
    its registered sample before it says pass or fail;
  * the command writes nothing and is not part of `homecheck.py all`.

Run directly: `python3 tests/test_picks_priced_above_our_chance_are_read_a_tier_down.py`
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger, likelyboard  # noqa: E402
from engine import withinfirst as WF  # noqa: E402


def test_above_is_the_records_own_rule():
    # -150 needs 60.0%: 60% is within, 59.4% is above, 59.5% rounds half up to 60 (SQLite's ROUND) and is within
    assert WF.priced(-150, 0.60) == WF.WITHIN
    assert WF.priced(-150, 0.594) == WF.ABOVE
    assert WF.priced(-150, 0.595) == WF.WITHIN
    assert WF.priced(None, 0.6) is None and WF.priced(-150, None) is None and WF.priced(50, 0.6) is None
    # The board's own mark agrees away from the half point
    for odds in (-250, -180, -150, -120, -110, 105, 140):
        for p in (0.41, 0.48, 0.52, 0.553, 0.58, 0.612, 0.66, 0.72):
            row = {"odds": odds, "model_prob": p}
            marked = likelyboard.mark_price(row)
            assert marked == (WF.priced(odds, p) == WF.ABOVE), (odds, p)


def test_an_above_pick_drops_one_tier_and_nothing_leaves_the_list():
    assert WF.retier("Top pick", WF.ABOVE) == "Strong"
    assert WF.retier("Strong", WF.ABOVE) == "Worth a look"
    assert WF.retier("Worth a look", WF.ABOVE) == "Worth a look"
    assert WF.retier("Top pick", WF.WITHIN) == "Top pick" and WF.retier("Strong", None) == "Strong"


def _journal(d, forward_rows=0):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    rows = []
    # History: 1 to 10 December's first week. Top pick within at -110 wins 3 of 4; above at -200 (needs 66.7%,
    # we said 60%) wins 2 of 4. Strong within at +100 wins 1 of 2.
    for i, (day, grade, odds, hp, status, pnl) in enumerate([
            ("2026-12-01", "Top pick", -110, 0.60, "won", 0.909), ("2026-12-01", "Top pick", -110, 0.60, "won", 0.909),
            ("2026-12-02", "Top pick", -110, 0.60, "won", 0.909), ("2026-12-02", "Top pick", -110, 0.60, "lost", -1.0),
            ("2026-12-03", "Top pick", -200, 0.60, "won", 0.5), ("2026-12-03", "Top pick", -200, 0.60, "lost", -1.0),
            ("2026-12-04", "Top pick", -200, 0.60, "won", 0.5), ("2026-12-04", "Top pick", -200, 0.60, "lost", -1.0),
            ("2026-12-05", "Strong", 100, 0.55, "won", 1.0), ("2026-12-05", "Strong", 100, 0.55, "lost", -1.0)]):
        rows.append((day, "nba", grade, odds, hp, status, pnl, f"H{i}"))
    for i in range(forward_rows):
        # Forward: within picks at +100 win 9 in 10; above picks at -300 (needs 75%, we said 60%) win 1 in 10
        within = i % 2 == 0
        grade = "Top pick" if i % 4 < 2 else "Strong"
        won = (i // 2) % 10 != 0 if within else (i // 2) % 10 == 0
        odds = 100 if within else -300
        pnl = (1.0 if within else 0.333) if won else -1.0
        rows.append(("2026-12-10", "nhl", grade, odds, 0.60, "won" if won else "lost", pnl, f"F{i}"))
    for day, sport, grade, odds, hp, status, pnl, who in rows:
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, grade, "
            "stake_units, status, pnl_units, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (day + "T12:00", sport, day, day, who, "points", "OVER", 0.5, "FanDuel", odds, hp, grade, 1.0, status,
             pnl, "board"))
    # A row of another product is never read
    conn.execute(
        "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, grade, "
        "stake_units, status, pnl_units, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("2026-12-10T12:00", "nba", "2026-12-10", "2026-12-10", "X", "points", "OVER", 0.5, "FanDuel", -110, 0.6,
         "Top pick", 1.0, "won", 0.909, "likely"))
    conn.commit()
    return conn


def test_the_tiers_as_they_are_and_re_tiered():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rows = WF.board_rows(conn)
        assert len(rows) == 10 and {r["priced"] for r in rows} == {WF.WITHIN, WF.ABOVE}
        t = WF.tiers(rows)
        assert t["Top pick"]["as_is"]["n"] == 8 and t["Top pick"]["re_tiered"]["n"] == 4
        assert abs(t["Top pick"]["re_tiered"]["hit"] - 0.75) < 1e-9
        assert t["Strong"]["re_tiered"]["n"] == 6                     # its 2 within and Top pick's 4 above
        assert t["Top pick"]["within"]["n"] == 4 and t["Top pick"]["above"]["n"] == 4
        d_, ci = WF.difference(t["Top pick"]["within"], t["Top pick"]["above"])
        # within: hit 0.75 less 110/210; above: hit 0.5 less 2/3
        assert abs(d_ - ((0.75 - 110 / 210) - (0.5 - 2 / 3))) < 1e-9 and ci > 0
        early, later, cut = WF.split_history(rows)
        assert cut == "2026-12-03" and len(early) == 4 and len(later) == 6
        conn.close()


def test_the_test_waits_for_its_sample_then_reads_forward_rows_only():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward_rows=40)
        rows = WF.board_rows(conn)
        state, words = WF.verdict(rows)
        assert state == "waiting" and "40 of 1,000" in words
        old = WF.FORWARD_N
        try:
            WF.FORWARD_N = 40
            state, words = WF.verdict(rows)
            assert state == "pass", words
            assert "the owner's yes, 9 December 2026" in words
        finally:
            WF.FORWARD_N = old
        conn.close()
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward_rows=0)
        # History alone never passes or fails the test
        old = WF.FORWARD_N
        try:
            WF.FORWARD_N = 1
            assert WF.verdict(WF.board_rows(conn))[0] == "waiting"
        finally:
            WF.FORWARD_N = old
        conn.close()


def test_the_command_writes_nothing_and_is_not_in_all():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward_rows=8)
        before = conn.total_changes
        out = homecheck.withinfirst(conn)
        assert conn.total_changes == before
        text = "\n".join(out)
        assert text.startswith("WITHIN FIRST (H8, registered 2026-12-09)")
        assert "THE TEST (forward rows, every league pooled): waiting: 8 of 1,000" in text
        assert "== forward, from 2026-12-09 · every league" in text
        assert "history's later half, 2026-12-03" in text and "(description, not the test)" in text
        assert "Top pick, as it is: n 4" in text and "Top pick, re-tiered: n 2" in text
        assert "  nba: Top pick n4" in text
        conn.close()
    assert homecheck.CHECKS["withinfirst"][2] is False


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
