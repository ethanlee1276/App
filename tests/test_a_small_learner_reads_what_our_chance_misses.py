"""A small learner per league reads what our chance misses, fitted on history and judged forward (H12's first half).

9 December 2026, the December audit's section 8, method 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "A residual learner on
top of each projection: a small gradient-boosted or regularised model trained on what the hand rules missed, with
monotonic constraints wherever the direction is known, and gated on held-out log-loss. The tests stay stdlib; the fit
can run wherever the box's environment allows and ship as coefficients"). `python3 homecheck.py residual`
(engine/residread). What is held here:
  * each pick's features come off its journaled reads only, an under's fair turned, a missing read flagged;
  * where the market carries what our chance doesn't, the learner weighs it and beats ours on picks it never saw;
  * our chance and the market's are never weighed below zero (the monotone hold), and a learner that adds nothing
    stays near ours;
  * the verdict waits for FORWARD_N and asks units as well as log-loss; the read writes nothing.

Run directly: `python3 tests/test_a_small_learner_reads_what_our_chance_misses.py`
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import residread as RR  # noqa: E402


def _pick(rnd, day, truth_from="fair"):
    """A pick whose truth is the market's fair (truth_from "fair") or ours ("ours"); the other read is noise around it."""
    true = rnd.uniform(0.35, 0.8)
    noisy = min(max(true + rnd.gauss(0, 0.15), 0.05), 0.95)
    ours, fair = (noisy, true) if truth_from == "fair" else (true, noisy)
    side = "OVER" if rnd.random() < 0.5 else "UNDER"
    fair_over = fair if side == "OVER" else 1 - fair
    won = rnd.random() < true
    return {"sport": "nba", "day": day, "won": won, "ours": ours, "odds": -120,
            "x": RR.features({"hit_prob": ours, "side": side, "fair_consensus": fair_over, "odds": -120,
                              "projection": 5.0, "line": 4.5})}


def test_features_come_off_the_journaled_reads():
    x = RR.features({"hit_prob": 0.6, "side": "UNDER", "fair_consensus": 0.45, "odds": -150, "projection": 3.0,
                     "line": 4.5})
    assert len(x) == len(RR.NAMES) and x[0] == 1.0
    assert abs(x[1] - math.log(0.6 / 0.4)) < 1e-9
    assert abs(x[2] - math.log(0.55 / 0.45)) < 1e-9, "the under's fair: 1 - the over's"
    assert abs(x[3] - 1.5 / math.sqrt(5.5)) < 1e-9, "the projection 1.5 under the line, toward the under"
    assert abs(x[4] - math.log(0.6 / 0.4)) < 1e-9 and x[5] == 0.0 and x[6] == 0.0 and x[7] == 0.0
    bare = RR.features({"hit_prob": 0.6, "side": "OVER"})
    assert bare[2] == bare[1] and bare[6] == 1.0 and bare[7] == 1.0, "a missing read is flagged, not invented"
    assert RR.features({"side": "OVER"}) is None


def test_where_the_market_knows_more_the_learner_weighs_it_and_wins_held_out():
    rnd = random.Random(3)
    hist = [_pick(rnd, "2026-11-20") for _ in range(3000)]
    model = RR.fit(hist)
    b = dict(zip(RR.NAMES, model["b"]))
    assert b["fair"] > b["ours"] >= 0.0, b
    fwd = [_pick(rnd, "2026-12-12") for _ in range(2000)]
    j = RR.judge(fwd, model)
    assert j["diff"] + j["ci"] < 0, j
    assert RR.verdict(j)[0] in ("pass", "fail") and RR.verdict(RR.judge(fwd[:10], model))[0] == "waiting"


def test_the_chances_are_never_weighed_below_zero_and_an_empty_learner_stays_near_ours():
    rnd = random.Random(5)
    # the market's fair runs against the result: a free fit would weigh it negative; the hold keeps it at zero
    hist = []
    for _ in range(3000):
        r = _pick(rnd, "2026-11-20", truth_from="ours")
        r["x"][2] = -r["x"][1] * 2.0
        hist.append(r)
    model = RR.fit(hist)
    b = dict(zip(RR.NAMES, model["b"]))
    assert b["fair"] == 0.0 and b["ours"] > 0.5, b
    fwd = [_pick(rnd, "2026-12-12", truth_from="ours") for _ in range(1500)]
    j = RR.judge(fwd, RR.fit([_pick(rnd, "2026-11-20", truth_from="ours") for _ in range(3000)]))
    assert abs(j["diff"]) < 0.01, j


def test_the_report_and_its_command():
    assert "residual" in homecheck.CHECKS and homecheck.CHECKS["residual"][2] is False
    src = (ROOT / "engine" / "residread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", "open(", ".commit("):
        assert word not in src, word
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE bets (sport TEXT, status TEXT, side TEXT, line REAL, odds INTEGER, hit_prob REAL, "
                 "fair_consensus REAL, projection REAL, pnl_units REAL, stake_units REAL, category TEXT, date TEXT, "
                 "game_day TEXT, ts TEXT)")
    lines = RR.report(conn)
    assert lines[0].startswith("RESIDUAL (H12's first half") and "0 passed, 0 failed, 0 waiting" in lines[1], lines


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
