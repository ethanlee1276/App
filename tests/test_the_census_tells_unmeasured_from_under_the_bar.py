"""The Most Likely census tells a market never measured from one measured under the bar.

8 December 2026, the audit's 4.7 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Of the 177 NBA rows turned down today, 95 were
for 'no measured ranking for this market yet'." That one line said two things: a market this box never measured
(engine/rankfit has no AUC for it: it needs measuring) and a market it measured under likely.MIN_RANK_AUC (measured
and failed). The census now says which (likely.UNMEASURED, likely.UNDER_BAR), and a market at the bar still ranks.

Run directly: `python3 tests/test_the_census_tells_unmeasured_from_under_the_bar.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import likely as K  # noqa: E402

AUCS = {("nba", "stl"): 0.55, ("nba", "pts"): 0.72}


def _row(market):
    return {"player": "Shai Gilgeous-Alexander", "team": "OKC", "market": market, "side": "OVER", "line": 1.5,
            "odds": -120, "book": "fanduel", "hit_prob": 0.30, "has_market": True}


def test_never_measured_and_under_the_bar_are_two_lines():
    keep = K.rank_auc
    K.rank_auc = lambda sport, market: AUCS.get((sport, market))
    try:
        census: dict = {}
        assert K.from_prop(_row("tov"), lambda *a, **k: True, sport="nba", census=census) is None
        assert K.from_prop(_row("stl"), lambda *a, **k: True, sport="nba", census=census) is None
        assert census == {K.UNMEASURED: 1, K.UNDER_BAR: 1}, census
        # A market at the bar gets past this door (here it falls to the floor: its chance is 30%).
        census = {}
        K.from_prop(_row("pts"), lambda *a, **k: True, sport="nba", census=census)
        assert K.UNMEASURED not in census and K.UNDER_BAR not in census, census
    finally:
        K.rank_auc = keep
    assert K.UNMEASURED == "no measured ranking for this market yet", "the census's old words, kept for the old case"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
