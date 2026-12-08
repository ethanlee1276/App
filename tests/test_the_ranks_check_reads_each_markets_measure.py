"""The ranks check reads each market's measured ranking beside tonight's Most Likely funnel for it.

8 December 2026, the audit's 4.7 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Of the 177 NBA rows turned down today, 95 were
for 'no measured ranking for this market yet'. Backfill each market's ranking AUC from history in every sport, so the
markets that rank well can join the pool." Which markets those were, and whether each was never measured or measured
under the bar, is on the box: engine/rankfit's store and the boards' own funnels. `python3 homecheck.py ranks` prints
both side by side. What is held here: every market rankfit would measure is listed for its league; a stored AUC
reads with its pairs and date, one under likely.MIN_RANK_AUC says so, a market with none says it was never measured
here; tonight's funnel reads offered, priced, kept, shown and what refused the rest; the check is not in `all`.

Run directly: `python3 tests/test_the_ranks_check_reads_each_markets_measure.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import rankfit  # noqa: E402

STORE = {"nba:pts": {"auc": 0.7312, "n": 41234, "fitted_at": "2026-12-02"},
         "nba:stl": {"auc": 0.571, "n": 9000, "fitted_at": "2026-12-02"}}
BOARDS = {"nba": {"likely_census_by_kind": {"prop": {"markets": {
    "pts": {"offered": 40, "priced": 38, "kept": 12, "shown": 8, "refused": {"under the likelihood floor": 20}},
    "tov": {"offered": 30, "priced": 30, "kept": 0, "shown": 0,
            "refused": {"no measured ranking for this market yet": 30}}}}}}}


def test_each_market_reads_its_measure_and_its_funnel():
    text = "\n".join(homecheck.ranks(STORE, BOARDS))
    for sport, markets in rankfit.MARKETS.items():
        assert f"== {sport.upper()}" in text, sport
        for m in markets:
            assert f"\n  {m:<14} " in text, (sport, m)
    assert "pts            AUC 0.731 on 41,234 pairs, 2026-12-02  | tonight: offered 40, priced 38, kept 12, shown 8; " \
           "refused: under the likelihood floor 20" in text
    assert "stl            AUC 0.571 on 9,000 pairs, 2026-12-02 — under the 0.6 bar" in text
    assert "tov            never measured here (under 2,000 pairs)  | tonight: offered 30, priced 30, kept 0, " \
           "shown 0; refused: no measured ranking for this market yet 30" in text
    assert "== MLB (no board file here)" in text
    assert homecheck.CHECKS["ranks"][2] is False


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
