"""A pick on an easier line than the market's own did not beat the close by being easier (engine/ledger).

A book sells one prop at several lines, and the close we keep is its main one. Most Likely and the reports mostly buy an
easier rung: rebounds over 5.5 at -210 where the main line is 7.5. The Record called every one of those "+2.0, beat the
close" though nothing had moved, and one that lost "a good bet, bad night": on 29 December 2026 it said that of 9,273 of
19,937 likely picks, against 749 the other way. These hold:

  * the line's own move is read only where the price says the pick was on the main line (near even), on a game's spread
    or total, or where the line is the close's own;
  * what the market did is read first from the price the pick's own line closed at, the field's fair price before ours,
    and a price that hardly moved did not move;
  * a stored close still counts as stored, a parlay leg kept with the old number is not believed, and the page does not
    say "no close" of a pick whose price at the close is known.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import clvboard, ledger as L, parlayledger                                               # noqa: E402


def _pick(**kw):
    return {"market": "reb", "side": "OVER", "line": 5.5, "odds": -210, "closing_line": 7.5, "closing_odds": None,
            "fair_consensus": None, "closing_fair": None, "status": "lost", **kw}


def test_an_easier_rung_reads_nothing_from_the_main_lines_close():
    for p in (_pick(), _pick(status="won"), _pick(side="UNDER", line=9.5), _pick(line=9.5, odds=190),
              _pick(side="UNDER", line=5.5, odds=170)):
        assert L._bet_clv(p) is None and L.process_grade(p) is None, p


def test_a_main_line_that_moved_is_read_both_ways():
    for odds in (-115, -110, 100, 105):
        for side, close, want in (("OVER", 8.5, 1.0), ("OVER", 6.5, -1.0), ("UNDER", 6.5, 1.0), ("UNDER", 8.5, -1.0)):
            p = _pick(side=side, line=7.5, odds=odds, closing_line=close)
            assert L._bet_clv(p) == want and L.process_grade(p) == ("good" if want > 0 else "bad"), p


def test_a_close_at_the_picks_own_line_is_read_at_any_price():
    for odds in (-400, -210, -110, 145, 600):
        assert L._bet_clv(_pick(line=7.5, odds=odds)) == 0.0 and L.process_grade(_pick(line=7.5, odds=odds)) == "flat"


def test_a_games_own_lines_are_always_the_main_one():
    for market in ("spread", "total", "team_total"):
        assert L._bet_clv(_pick(market=market, line=3.0, odds=-135, closing_line=4.5)) == 1.5, market
    assert L._bet_clv(_pick(line=3.0, odds=-135, closing_line=4.5)) is None, "a prop at the same price is a rung"


def test_the_price_of_the_picks_own_line_speaks_before_the_lines_move():
    for close, want in ((-250, "good"), (-212, "flat"), (-208, "flat"), (-185, "bad")):
        assert L.process_grade(_pick(closing_odds=close)) == want, close
    main = _pick(line=7.5, odds=-110, closing_line=8.5, closing_odds=-140)
    assert L._bet_clv(main) == 1.0 and L.process_grade(main) == "good"
    assert L.process_grade({**main, "closing_odds": 105}) == "bad", "the same line got cheaper: the market went the other way"


def test_the_fields_fair_price_speaks_before_the_one_we_were_charged():
    p = _pick(odds=-195, closing_odds=-180, fair_consensus=0.61, closing_fair=0.65)
    assert L.process_grade(p) == "good" and L.process_grade({**p, "closing_fair": 0.612}) == "flat"
    assert L.process_grade({**p, "closing_fair": None}) == "bad"
    under = _pick(side="UNDER", odds=-195, fair_consensus=0.39, closing_fair=0.58)
    assert L.process_grade(under) == "bad", "the under's own fair was 61 in a hundred"


def _journal():
    conn = L.connect(":memory:")
    rows = [("Rung", "lost", 5.5, -210, 7.5, None)] * 6 + [("Rung", "won", 5.5, -210, 7.5, -260)] * 3 \
        + [("Main", "lost", 7.5, -110, 8.5, None), ("Main", "won", 7.5, -110, 6.5, None), ("None", "won", 7.5, -110, None, None)]
    for i, (who, st, line, odds, close, price) in enumerate(rows):
        conn.execute("INSERT INTO bets (sport,date,player,market,side,line,odds,status,stake_units,pnl_units,category,"
                     "closing_line,closing_odds) VALUES ('nba','2026-12-20',?,'reb','OVER',?,?,?,1,0,'main',?,?)",
                     (f"{who} {i}", line, odds, st, close, price))
    conn.commit()
    return conn


def test_the_records_totals_count_moves_only_and_still_say_how_many_closes_are_kept():
    conn = _journal()
    o = L.performance(conn)
    assert (o["settled"], o["clv_n"], o["avg_clv"], o["price_clv_n"]) == (12, 2, 0.0, 3), o
    assert o["process"] == {"good": 4, "flat": 0, "bad": 1, "lucky_wins": 1, "unlucky_losses": 1}, o["process"]
    cov = L.clv_coverage(conn)["by_sport"]["nba"]
    assert (cov["with_close"], cov["coverage"], cov["avg_clv"], cov["beat_close"]) == (11, round(11 / 12, 3), 0.0, 0.5), cov
    board = clvboard.scoreboard(conn)
    assert (board["totals"]["with_close"], board["totals"]["avg_clv"], board["rows"][0]["with_any_close"]) == (11, 0.0, 11), board


def test_every_list_grades_a_pick_as_the_total_above_it_does():
    conn = _journal()
    conn.execute("UPDATE bets SET fair_consensus=0.60, closing_fair=0.66 WHERE player='Rung 0'")
    conn.commit()
    want = L.performance(conn)["process"]
    lists = {"recent": L.recent_settled(conn, limit=50), "page": L.settled_page(conn, sport="nba")["rows"],
             "day": L.settled_on(conn, "2026-12-20")}
    for name, rows in lists.items():
        got = {k: sum(1 for r in rows if r["process"] == k) for k in ("good", "flat", "bad")}
        assert len(rows) == 12 and got == {k: want[k] for k in got} and want["good"] == 5, (name, got, want)
        assert not any("closing_fair" in r or "fair_consensus" in r for r in rows), name
    assert "closing_odds" in lists["page"][0] and "closing_odds" not in lists["recent"][0]


def test_a_leg_kept_with_the_old_number_is_not_believed():
    conn = L.connect(":memory:")
    parlayledger.ensure_schema(conn)
    conn.execute("INSERT INTO parlays (id, sport, date, legs_key, status) VALUES (1,'nba','2026-12-20','k','lost')")
    for n, (line, odds, close, old) in enumerate(((5.5, -210, 7.5, 2.0), (3.5, -180, 4.5, 1.0), (7.5, -110, 7.0, -0.5))):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, odds, status, closing_line, clv) "
                     "VALUES (1,?,?,'reb','OVER',?,?,'won',?,?)", (n, f"P{n}", line, odds, close, old))
    assert parlayledger._leg_clv(conn) == {"avg": -0.5, "n": 1}


def test_the_page_says_no_close_only_where_there_was_none():
    if not shutil.which("node"):
        print("  (no node: the chip not drawn)")
        return
    js = (ROOT / "web/js/record.js").read_text(encoding="utf-8")
    body = js[js.index("function recSettledRow("):]
    chain = body[body.index("let procChip"):body.index("// Cause chip:")]
    rows = [{"status": "won", "process": "flat", "clv": None}, {"status": "won", "process": "good", "clv": None},
            {"status": "lost", "process": "good", "clv": None}, {"status": "won", "process": "bad", "clv": None},
            {"status": "won", "process": None, "clv": None}, {"status": "won", "process": "good", "clv": 1.5}]
    out = subprocess.run(["node", "-e", f"""
      const iconMark = () => "";
      const chip = (b) => {{ const won = b.status === "won"; {chain}
        return procChip.replace(/<[^>]*>/g, "").trim(); }};
      console.log(JSON.stringify({json.dumps(rows)}.map(chip)));"""], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    assert json.loads(out.stdout) == ["", "", "beat close", "lucky", "no close", "+1.5 CLV"], out.stdout


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
        except AssertionError as e:
            bad += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(tests)} tests, {bad} failed" if bad else f"{len(tests)} tests passed.")
    sys.exit(1 if bad else 0)
