"""Which picks the price moves toward by the close is read off what each knew when posted (H15's first half).

9 December 2026, the December audit's section 8, method 5 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "A close-movement model.
Predict which way a line moves before the close, take the side the market is moving toward, and time posts where CLV
says to"). `python3 homecheck.py closes` (engine/closeread). What is held here:
  * each pick's features come off its journaled reads (the gap, the fair turned for an under, the hours before the
    start, the side, the vig paid), and the label is the journal's own price CLV above zero;
  * where the market does move toward our gap, the model sorts it (AUC above a half held out) and its likeliest third
    beats the close; where it doesn't, the AUC sits near a half;
  * the AUC's interval is Hanley and McNeil's; the verdict waits for FORWARD_N; the read writes nothing.

Run directly: `python3 tests/test_which_picks_the_close_moves_toward_is_read.py`
"""
from __future__ import annotations

import math
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import closeread as CR  # noqa: E402


def _row(rnd, day, informative=True):
    fair = rnd.uniform(0.4, 0.7)
    gap = rnd.gauss(0, 0.06)
    ours = min(max(fair + gap, 0.05), 0.95)
    side = "OVER" if rnd.random() < 0.5 else "UNDER"
    p_move = 1 / (1 + math.exp(-(gap * 25))) if informative else 0.5
    moved = rnd.random() < p_move
    clv = abs(rnd.gauss(0.02, 0.01)) * (1 if moved else -1)
    won = rnd.random() < fair + (gap * 0.5 if informative else 0.0)
    return {"sport": "nba", "day": day, "moved": moved, "clv": clv, "won": won, "fair": fair,
            "x": CR.features({"hit_prob": ours, "side": side, "fair_consensus": fair if side == "OVER" else 1 - fair,
                              "odds": -115, "lead_min": rnd.uniform(30, 900)})}


def test_features_come_off_the_journaled_reads():
    x = CR.features({"hit_prob": 0.62, "side": "UNDER", "fair_consensus": 0.45, "odds": -120, "lead_min": 120})
    assert len(x) == len(CR.NAMES) and x[0] == 1.0
    assert abs(x[1] - (0.62 - 0.55)) < 1e-9, "the gap against the under's fair"
    assert abs(x[3] - math.log1p(2.0)) < 1e-9 and x[4] == 0.0
    assert abs(x[5] - (120 / 220 - 0.55)) < 1e-9, "the vig paid: the price's chance less the fair"
    assert CR.features({"hit_prob": 0.6, "side": "OVER"}) is None, "no fair, no row"
    assert CR.features({"hit_prob": 0.6, "side": "OVER", "fair_consensus": 0.5})[3] == 0.0, "no lead time: zero"


def test_the_auc_and_its_interval():
    a, ci = CR.auc([(0.9, True), (0.8, True), (0.2, False), (0.1, False)])
    assert a == 1.0 and ci is not None
    a, _ = CR.auc([(0.5, True), (0.5, False)])
    assert a == 0.5, "a tie counts half"
    assert CR.auc([(0.4, True)]) == (None, None)


def test_where_the_close_follows_our_gap_the_model_sorts_it():
    rnd = random.Random(11)
    model = CR.fit([_row(rnd, "2026-11-20") for _ in range(3000)])
    assert dict(zip(CR.NAMES, model["b"]))["gap"] > 0.5
    j = CR.judge([_row(rnd, "2026-12-12") for _ in range(1500)], model)
    assert j["auc"] - j["auc_ci"] > 0.5, j
    top, bottom = j["thirds"][-1], j["thirds"][0]
    assert top["clv"] > 0 > bottom["clv"] and top["wap"] > bottom["wap"], j["thirds"]
    assert CR.verdict(j)[0] == "pass" and CR.verdict(CR.judge([_row(rnd, "2026-12-12")], model))[0] == "waiting"
    # where it doesn't, a half
    model = CR.fit([_row(rnd, "2026-11-20", informative=False) for _ in range(3000)])
    j = CR.judge([_row(rnd, "2026-12-12", informative=False) for _ in range(1500)], model)
    assert abs(j["auc"] - 0.5) < 0.05 and CR.verdict(j)[0] == "fail", j


def test_the_report_and_its_command():
    assert "closes" in homecheck.CHECKS and homecheck.CHECKS["closes"][2] is False
    src = (ROOT / "engine" / "closeread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", "open(", ".commit("):
        assert word not in src, word
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE bets (sport TEXT, status TEXT, side TEXT, line REAL, odds INTEGER, hit_prob REAL, "
                 "fair_consensus REAL, closing_line REAL, closing_odds INTEGER, lead_min REAL, market TEXT, "
                 "category TEXT, date TEXT, game_day TEXT, ts TEXT)")
    conn.execute("INSERT INTO bets VALUES ('nba','won','OVER',4.5,-110,0.6,0.55,4.5,-130,90,'reb','likely',"
                 "'2026-12-07','2026-12-07','2026-12-07T15:00')")
    rows = CR.rows(conn)
    assert len(rows) == 1 and rows[0]["moved"] is True and rows[0]["won"] is True, rows
    lines = CR.report(conn)
    assert lines[0].startswith("CLOSES (H15's first half") and "0 passed, 0 failed, 0 waiting" in lines[1], lines


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
