"""H14's first half: our chance blended with the market's fair, one weight per league and market (9 December 2026).

The audit's section 4 found the one board's picks priced above our own chance losing in every league; method 4 of
docs/METHODS_2026-12.md stacks the sources the journal keeps, and its first half is our chance pulled toward the
market's fair at pick time. engine/blendread reads it without touching a pick: each market's weight fitted on the
history before 9 December, judged on the rows since, beside the close. What is held here:
  * an under's fair is the over's turned, as the CLV read turns it;
  * the weight is the one that predicted history best (a market whose two sources err by as much the opposite way
    gets the middle), and the better single source is chosen there too;
  * a market passes only at 300 decided forward rows with the blend's log-loss below that source's and the paired
    interval clear of zero; under 300 it waits; a market with under 100 history rows gets no weight;
  * it is read-only, its own homecheck command (not part of `all`), and in the runbooks.

Run directly: `python3 tests/test_our_chance_blended_with_the_market_is_read_per_market.py`
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import blendread, ledger  # noqa: E402

SRC = (ROOT / "engine" / "blendread.py").read_text(encoding="utf-8")


_SEQ = [0]


def _add(conn, sport, market, day, ours, fair, won, side="OVER", close=None):
    _SEQ[0] += 1                      # one player a row: the journal keeps one row a pick (bets_pick_key)
    conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
                 "fair_consensus, closing_fair, stake_units, status, pnl_units, category) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (day + "T12:00", sport, day, day, f"P{_SEQ[0]}", market, side, 0.5, "FanDuel", -150, ours, fair,
                  close, 1.0,
                  "won" if won else "lost", 0.0, "board"))


def _kind(conn, sport, market, days, n, truth, ours, fair):
    """``n`` rows, ``truth`` of each ten won, spread over ``days``."""
    for i in range(n):
        _add(conn, sport, market, days[i % len(days)], ours, fair, (i % 10) < round(truth * 10),
             close=truth)


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    hist = [f"2026-11-{k:02d}" for k in range(1, 29)]
    fwd = ["2026-12-09", "2026-12-10", "2026-12-11"]
    # NBA points: our chance 0.10 high and the market's 0.10 low, both ways round, so the middle is exact.
    _kind(conn, "nba", "points", hist, 100, 0.7, 0.8, 0.6)
    _kind(conn, "nba", "points", hist, 100, 0.5, 0.6, 0.4)
    _kind(conn, "nba", "points", fwd, 300, 0.7, 0.8, 0.6)
    _kind(conn, "nba", "points", fwd, 300, 0.5, 0.6, 0.4)
    # NHL shots: a weight, and too few forward rows for a verdict.
    _kind(conn, "nhl", "sog", hist, 120, 0.6, 0.7, 0.6)
    _kind(conn, "nhl", "sog", fwd, 40, 0.6, 0.7, 0.6)
    # College points: under the history a weight needs.
    _kind(conn, "cbb", "points", hist, 50, 0.6, 0.7, 0.6)
    conn.commit()
    return conn


def test_an_unders_fair_is_the_overs_turned():
    assert abs(blendread.side_fair(0.7, "UNDER") - 0.3) < 1e-9
    assert blendread.side_fair(0.7, "OVER") == 0.7 and blendread.side_fair(0.7, "Celtics") == 0.7
    assert blendread.side_fair(None, "OVER") is None and blendread.side_fair(1.0, "OVER") == blendread.HI


def test_the_weight_is_the_one_that_predicted_history_best():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rs = blendread.by_market([r for r in blendread.rows(conn) if r["day"] < blendread.REGISTERED])
        w, single = blendread.fit(rs[("nba", "points")])
        assert w == 0.5, w
        assert single == "fair", "0.10 too sure at 70% costs more than 0.10 too unsure: the fair loses less"
        w2, single2 = blendread.fit(rs[("nhl", "sog")])
        assert w2 == 0.0 and single2 == "fair", "the market's fair alone is right in that market"
        conn.close()


def test_a_market_passes_only_on_its_forward_rows_and_waits_short_of_them():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        every = blendread.rows(conn)
        fwd = blendread.by_market([r for r in every if r["day"] >= blendread.REGISTERED])
        j = blendread.judge(fwd[("nba", "points")], 0.5, "fair")
        assert j["n"] == 600 and j["blend"] < j["fair"] < j["ours"] and j["diff"] + j["ci"] < 0, j
        assert blendread.verdict(j)[0] == "pass"
        assert blendread.verdict(blendread.judge(fwd[("nhl", "sog")], 0.0, "fair"))[0] == "waiting"
        out = "\n".join(blendread.report(conn))
        assert "1 passed, 0 failed, 1 waiting" in out, out
        assert "nba points: w 0.50, better single fair · forward pass (600)" in out, out
        assert "nhl sog: w 0.00, better single fair · forward waiting (40 of 300)" in out, out
        assert "cbb points" not in out.split("== history's later half")[0], "under 100 history rows, no weight"
        assert "close 0." in out, "the close beside them"
        conn.close()


def test_it_reads_and_never_writes_and_the_runbooks_carry_it():
    low = SRC.lower()
    for verb in ("insert ", "update ", "delete ", "create ", "drop ", "replace "):
        assert verb not in low.replace("replace(", ""), verb
    import homecheck
    fn, words, in_all = homecheck.CHECKS["blend"]
    assert fn is homecheck.blend and not in_all and words.startswith("BLEND: H14's first half")
    assert "homecheck.py blend > /tmp/blend.txt" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "`python3 homecheck.py blend`" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text(encoding="utf-8")
    plan = (ROOT / "docs" / "AUDIT_2026-12_PLAN.md").read_text(encoding="utf-8")
    assert "`homecheck.py blend` (engine/blendread)" in plan


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
