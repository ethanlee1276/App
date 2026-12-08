"""The scoreboard reads every product's wins above price, two ways, and keeps parlay units at our take price apart.

8 December 2026, the audit's section 1 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "the target is more winning bets ...
measured so that it means users win more, not that prices got shorter." `python3 homecheck.py scoreboard` prints, by
league, window (7 days, 30 days, the whole record) and price band, each product's hit rate against the market's fair
chance at pick time (WAP; `fair_consensus` is the over's, so an under's is one less it) and against the posted price's
break-even (+BE; the Record's "the price said", the vig in), with 95% intervals, units, ROI and CLV; and each kind of
ticket's hits, legs, what independent legs would hit, the joint claimed, and units split between a book's quote and
our own take price (not money). What is held here:
  * the arithmetic, on a journal small enough to count by hand: hit, fair, WAP and +BE with their intervals, units;
  * an under's fair chance is the over's complement; the bands put each price where the brief says;
  * a ticket graded at our take price is never counted as money, and independent legs are the leg rate to the power
    of the legs;
  * the command opens nothing for writing and is not part of `homecheck.py all` (it is long).

Run directly: `python3 tests/test_the_scoreboard_reads_wins_above_price.py`
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger, parlayledger  # noqa: E402
from engine import scoreboard as SB  # noqa: E402

NOW = dt.datetime(2026, 12, 8, 21, 0)


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    parlayledger.ensure_schema(conn)
    rows = [
        # NHL Most Likely: four over -150 (fair 0.58), three won; one under +120 (over's fair 0.52, so 0.48), lost
        ("nhl", "likely", None, "won", -150, 0.62, 0.58, "OVER", 1.0, 0.667),
        ("nhl", "likely", None, "won", -150, 0.62, 0.58, "OVER", 1.0, 0.667),
        ("nhl", "likely", None, "won", -150, 0.62, 0.58, "OVER", 1.0, 0.667),
        ("nhl", "likely", None, "lost", -150, 0.62, 0.58, "OVER", 1.0, -1.0),
        ("nhl", "likely", None, "lost", 120, 0.50, 0.52, "UNDER", 1.0, -1.0),
        # NBA one board, Top pick: a -300 (heavier band) won
        ("nba", "board", "Top pick", "won", -300, 0.80, 0.74, "OVER", 1.0, 0.333),
    ]
    for i, (sport, cat, grade, status, odds, hp, fc, side, stake, pnl) in enumerate(rows):
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, grade, "
            "stake_units, status, pnl_units, category, fair_consensus) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-07T12:00", sport, "2026-12-07", "2026-12-07", f"P{i}", "points", side, 0.5, "FanDuel", odds,
             hp, grade, stake, status, pnl, cat, fc))
    for j, (status, quoted, pnl, lw, ll) in enumerate([("won", 6.0, 5.0, 3, 0), ("lost", None, -1.0, 2, 1),
                                                       ("lost", None, -1.0, 1, 2)]):
        cur = conn.execute(
            "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, quoted_dec, modeled_joint, "
            "status, legs_won, legs_lost, pnl_units, singles_pnl_units) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-07T12:00", "nfl", "2026-12-07", f"k{j}", "sgp", 3, "game_three", quoted, 0.30, status, lw, ll,
             pnl, 0.5))
        if status == "lost":
            conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, status) "
                         "VALUES (?,?,?,?,?,?)", (cur.lastrowid, 1, "Q", "receptions", "UNDER", "lost"))
    conn.commit()
    return conn


def test_the_arithmetic_on_a_journal_small_enough_to_count():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        rows = SB.bets_rows(conn, ("likely", "likely_live"), sport="nhl")
        s = SB.summarize(rows)
        assert s["n"] == 5 and abs(s["hit"] - 0.6) < 1e-9
        fairs = [0.58] * 4 + [0.48]                                  # the under's is one less the over's 0.52
        assert abs(s["fair"] - sum(fairs) / 5) < 1e-9 and abs(s["wap"] - (0.6 - sum(fairs) / 5)) < 1e-9
        se = math.sqrt(sum(p * (1 - p) for p in fairs)) / 5
        assert abs(s["wap_ci"] - 1.96 * se) < 1e-9
        bes = [0.6] * 4 + [100 / 220]
        assert abs(s["breakeven"] - sum(bes) / 5) < 1e-9 and abs(s["wap_be"] - (0.6 - sum(bes) / 5)) < 1e-9
        units = 0.667 * 3 - 2.0                                      # units to the cent; ROI unrounded
        assert s["units"] == round(units, 2) and abs(s["roi"] - units / 5) < 1e-9
        conn.close()


def test_the_bands_put_each_price_where_the_brief_says():
    assert [SB.band(o) for o in (-250, -181, -180, -141, -140, -111, -110, 110, 111, -300)] == [
        "-250..-181", "-250..-181", "-180..-141", "-180..-141", "-140..-111", "-140..-111", "-110..+110",
        "-110..+110", "plus", "heavier"]
    assert SB.fair_of({"fair_consensus": 0.52, "side": "UNDER"}) == 0.48
    assert abs(SB.implied(-150) - 0.6) < 1e-9 and abs(SB.implied(120) - 100 / 220) < 1e-9


def test_a_ticket_at_our_take_price_is_never_money():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        p = SB.parlay_summary(conn, "game_three")
        assert p["tickets"] == 3 and abs(p["hit"] - 1 / 3) < 1e-9
        assert abs(p["leg_hit"] - 6 / 9) < 1e-9 and abs(p["independent"] - (6 / 9) ** 3) < 1e-9
        assert p["units_quoted"] == 5.0 and p["n_quoted"] == 1 and p["units_take_price"] == -2.0
        assert p["killers"] == [("receptions under", 2)]
        line = SB.parlay_line("game 3-leg", p)
        assert "at our take price -2.00 (not money)" in line and "at a book's quote +5.00 (1 tickets)" in line
        conn.close()


def test_the_command_writes_nothing_and_is_not_in_all():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        before = conn.total_changes
        out = homecheck.scoreboard(conn, now=NOW)
        assert conn.total_changes == before
        text = "\n".join(out)
        assert "== nhl · 7d (from 2026-12-02)" in text and "Most Likely: n 5 · hit 60.0%" in text
        assert "ML board, Top pick: n 1" in text and "heavier n1" in text
        assert "game 3-leg: tickets 3" in text
        conn.close()
    assert homecheck.CHECKS["scoreboard"][2] is False


def test_a_window_starts_on_the_eastern_day_all_year():
    # 11:30 PM Eastern on 8 December is 04:30 UTC on the 9th (standard time, UTC-5): still the 8th's window. A
    # fixed four-hour offset (daylight time) called it the 9th for that hour every winter night.
    assert SB.since_of(7, dt.datetime(2026, 12, 9, 4, 30)) == "2026-12-02"
    assert SB.since_of(7, dt.datetime(2026, 12, 9, 5, 30)) == "2026-12-03"
    # And in summer, daylight time: 11:30 PM Eastern on 8 July is 03:30 UTC on the 9th.
    assert SB.since_of(1, dt.datetime(2026, 7, 9, 3, 30)) == "2026-07-08"
    assert SB.since_of(1, dt.datetime(2026, 7, 9, 4, 30)) == "2026-07-09"
    assert SB.since_of(None, NOW) is None

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
