"""The gap test reads the Most Likely books' history by our chance less the market's fair, held out by date.

8 December 2026, the audit's section 4.6 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Bucket the rows by our chance minus the
price's: -10 to -5, -5 to 0, 0 to +5, +5 to +10. Split the buckets by market and by each market's measured AUC. In
each bucket, read the hit rate against the price-said rate." H1 in docs/AUDIT_2026-12_PLAN.md was written before it
ran. `python3 homecheck.py gaptest` prints it (engine/gaptest). What is held here:
  * the buckets' edges, and the gap read against the market's fair for the pick's own side (an under's fair is one
    less the over's);
  * a pick the Most Likely list and the one board both journaled counts once; the staked and paper Edge books do not
    count; a pick with no fair is counted and left out;
  * each league splits at its median day, every row of a day on one side;
  * the positive buckets read by the market's AUC band and by market; the command writes nothing and is not in `all`.

Run directly: `python3 tests/test_the_gap_test_reads_the_most_likely_history.py`
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import gaptest as G  # noqa: E402
from engine import ledger  # noqa: E402


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    rows = [
        # (day, category, player, market, side, hit_prob, fair_consensus (the over's), status, odds)
        ("2026-12-01", "likely", "A", "pts", "OVER", 0.62, 0.58, "won", -140),     # +4 -> 0 to +5
        ("2026-12-01", "board", "A", "pts", "OVER", 0.62, 0.58, "won", -140),      # the same pick again
        ("2026-12-02", "likely", "B", "reb", "UNDER", 0.60, 0.43, "lost", -135),   # fair 0.57 -> +3
        ("2026-12-03", "likely_live", "C", "ast", "OVER", 0.57, 0.65, "won", -180),  # -8 -> -10 to -5
        ("2026-12-04", "board", "D", "pts", "OVER", 0.70, 0.62, "won", -160),      # +8 -> +5 to +10
        ("2026-12-05", "likely", "E", "pts", "OVER", 0.66, None, "won", -150),     # no fair
        ("2026-12-05", "main", "F", "pts", "OVER", 0.60, 0.55, "lost", -110),      # the Edge book: not here
        ("2026-12-06", "likely", "G", "pts", "OVER", 0.80, 0.55, "won", -300),     # +25: outside ten points
    ]
    for i, (day, cat, player, market, side, hp, fc, status, odds) in enumerate(rows):
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
            "stake_units, status, pnl_units, category, fair_consensus) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (f"{day}T1{i}:00", "nba", day, day, player, market, side, 20.5, "FanDuel", odds, hp, 1.0, status,
             0.7 if status == "won" else -1.0, cat, fc))
    conn.commit()
    return conn


def test_the_buckets_and_the_bands():
    assert G.bucket(-0.10) == "-10 to -5" and G.bucket(-0.0001) == "-5 to 0" and G.bucket(0.0) == "0 to +5"
    assert G.bucket(0.05) == "+5 to +10" and G.bucket(0.10) == "+5 to +10" and G.bucket(0.1001) is None
    assert G.auc_band(0.71) == "AUC 0.70+" and G.auc_band(0.65) == "AUC 0.60-0.70"
    assert G.auc_band(0.55) == G.auc_band(None) == "under 0.60 or none"


def test_each_pick_once_against_its_own_sides_fair():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rs = G.rows(conn)
        conn.close()
    got = {r["player"]: r for r in rs}
    assert set(got) == {"A", "B", "C", "D", "E", "G"}, "the Edge book is not the test's; A once"
    assert abs(got["B"]["gap"] - 0.03) < 1e-9 and got["B"]["bucket"] == "0 to +5", "an under's fair: 1 - 0.43"
    assert got["C"]["bucket"] == "-10 to -5" and got["D"]["bucket"] == "+5 to +10"
    assert got["E"]["gap"] is None and got["G"]["bucket"] is None


def test_the_halves_split_at_the_median_day():
    rs = [{"day": f"2026-12-0{k}"} for k in (1, 1, 2, 3, 4, 4)]
    early, late = G.halves(rs)
    assert [r["day"] for r in early] == ["2026-12-01", "2026-12-01", "2026-12-02"]
    assert [r["day"] for r in late] == ["2026-12-03", "2026-12-04", "2026-12-04"]


def test_the_report_reads_by_band_and_market_and_writes_nothing():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        before = conn.total_changes
        text = "\n".join(G.report(conn, aucs={("nba", "pts"): 0.74, ("nba", "reb"): 0.63}))
        assert conn.total_changes == before
        homecheck_text = "\n".join(homecheck.gaptest(conn))
        conn.close()
    assert "6 picks; 5 with a fair; 4 inside ten points" in text, text
    assert "== NBA (4 picks, 2026-12-01 to 2026-12-04; the later half from 2026-12-03)" in text, text
    assert "0 to +5     n 2 hit 50.0% fair 57.5% WAP -7.5" in text, text
    assert "-10 to -5   n 1 hit 100.0% fair 65.0%" in text
    assert "0 to +10, AUC 0.70+" in text and "0 to +10, AUC 0.60-0.70" in text
    assert "pts            AUC 0.74" in text
    assert homecheck_text.startswith("GAP TEST"), homecheck_text[:80]
    assert homecheck.CHECKS["gaptest"][2] is False


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
