"""H23: the picks posted against their own projection, read against the rest before anything changes.

9 December 2026. The heartbeat's new contradiction count read college basketball's board, on its first night, at 12
picks whose own projection sits on the other side of their line (engine/contradictions' PROJECTION: an over whose
projection is under its line, an under whose projection is over it). A reader sees the site's own number argue with
its pick. H23 (docs/AUDIT_2026-12_PLAN.md) asks whether those picks also win less above their price; registered before
the read was built, read with `python3 homecheck.py crossed` (engine/crossedread). What is held here:
  * a pick is crossed exactly as the contradiction check reads it: an over under its projection's line, an under over
    it, but not an under at a small count's line within half a point (a small count's mean sits above its median),
    and never a market with no projection;
  * the journal is read only (every query a SELECT), every settled pick with a projection, side and line;
  * the test waits for FORWARD_N decided crossed picks from REGISTERED, every league pooled, and passes only when the
    crossed picks' +BE is below the rest's with the difference's 95% interval clear of zero; history is printed as
    description, by league and by category.

Run directly: `python3 tests/test_picks_against_their_own_projection_are_read.py`
"""
from __future__ import annotations

import os
import random
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import contradictions, crossedread as CR, ledger  # noqa: E402


def test_crossed_is_the_contradiction_checks_own_rule():
    assert CR.crossed("Over", 24.5, 22.0) is True and CR.crossed("OVER", 24.5, 26.0) is False
    assert CR.crossed("Under", 8.5, 9.4) is True and CR.crossed("under", 8.5, 7.1) is False
    assert CR.crossed("Under", 2.5, 2.8) is False, "a small count's under within half a point is the likelier side"
    assert CR.crossed("Under", 2.5, 3.2) is True
    assert CR.crossed("Over", 0.5, 0.3, "anytime_td") is None, "no projection worth the name"
    assert CR.crossed("Over", None, 3) is None and CR.crossed("Yes", 1.5, 2) is None
    assert (CR.SKEW_LINE, CR.SKEW_GAP) == (contradictions.SKEW_LINE, contradictions.SKEW_GAP), "one rule, one place"


def _journal(path, rows):
    conn = ledger.connect(path)
    for r in rows:
        conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
                     "projection, stake_units, status, pnl_units, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     r)
    conn.commit()
    return conn


def _rows(day, n, cross, win_rate, seed, sport="cbb", category="likely"):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        won = rnd.random() < win_rate
        proj = 22.0 if cross else 27.0
        out.append((f"{day}T18:00", sport, day, day, f"P{seed}-{i}", "pts", "OVER", 24.5, "FanDuel", -150, 0.62,
                    proj, 1.0, "won" if won else "lost", 0.667 if won else -1.0, category))
    return out


def test_history_is_description_and_the_test_waits_for_its_sample():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(os.path.join(d, "ledger.db"),
                        _rows("2026-12-01", 60, True, 0.45, 1) + _rows("2026-12-01", 200, False, 0.62, 2)
                        + _rows("2026-12-10", 40, True, 0.40, 3))
        rs = CR.rows(conn)
        assert len(rs) == 300 and {r["crossed"] for r in rs} == {CR.CROSSED, CR.ALONG}
        state, words = CR.verdict(rs)
        assert state == "waiting" and words.startswith("waiting: 40 of 300 decided crossed picks from 2026-12-09")
        text = "\n".join(CR.report(conn))
        assert "THE TEST (forward rows, every league and category pooled): waiting" in text
        assert "== history, to the day before 2026-12-09 · every league (description, not the test)" in text
        assert "  sport cbb: crossed n60" in text and "  category likely: crossed n60" in text
        conn.close()


def test_the_test_passes_only_on_a_gap_clear_of_zero():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(os.path.join(d, "a.db"), _rows("2026-12-10", 320, True, 0.42, 4)
                        + _rows("2026-12-10", 900, False, 0.62, 5))
        state, words = CR.verdict(CR.rows(conn))
        assert state == "pass" and "the owner's call" in words, words
        conn.close()
        conn = _journal(os.path.join(d, "b.db"), _rows("2026-12-10", 320, True, 0.61, 6)
                        + _rows("2026-12-10", 900, False, 0.62, 7))
        state, words = CR.verdict(CR.rows(conn))
        assert state == "fail" and "keep posting them" in words, words
        conn.close()


def test_the_read_writes_nothing_and_homecheck_names_it():
    src = open(os.path.join(ROOT, "engine", "crossedread.py"), encoding="utf-8").read()
    for word in ("INSERT", "UPDATE ", "DELETE", "CREATE ", "DROP "):
        assert word not in src, word
    import homecheck
    assert "crossed" in homecheck.CHECKS and homecheck.CHECKS["crossed"][2] is False, "its own command, not in `all`"
    runbook = open(os.path.join(ROOT, "docs", "WHEN_YOU_ARE_HOME.md"), encoding="utf-8").read()
    assert "`python3 homecheck.py crossed`" in runbook


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
