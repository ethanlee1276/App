"""Every row on the Record names its market in words (15 December 2026).

Found after the self-tuning rows (tests/test_the_record_names_every_tuned_market.py): six more of the Record's rows
printed the journal's own key, read off the public record of 15 December. The looser-gates and stale-line books'
recent bets ("UNDER 8.5 tackles_ast", "OVER 2.5 kick_pts"), the regrade log, the self-tuning dials ("pass_yds") and
players ("fg3m"), and the Pick of the Day's claims ("spread"). Each now names it through the engine's words
(`marketWord`, record.json's market_words; a tuned key through `recTunedMarket`).

The one row left as it is: the Polymarket desk's, whose `market` is the market's own question as Polymarket words it.

Run directly: `python3 tests/test_every_record_row_names_its_market.py`
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    i = REC.index(f"function {name}(")
    return REC[i:REC.index("\n}\n", i)]


def test_no_row_prints_a_market_key_raw():
    raw = re.compile(r"escapeHtml\((?:String\()?\w+\.market(?: \|\| \"\")?\)?\)")
    pm = _fn("recPolymarketSection")
    found = [m.group(0) for m in raw.finditer(REC) if m.start() not in range(REC.index(pm), REC.index(pm) + len(pm))]
    assert found == [], found
    assert raw.search(pm), "Polymarket's own question stays as Polymarket words it"


def test_each_of_the_six_rows_names_it_through_the_engine():
    assert "marketWord(x.market)" in _fn("recRegrades")
    tuned = _fn("recSelfTuningSection")
    assert "recTunedMarket(w.market)" in tuned and "recTunedMarket(p.market)" in tuned
    for name in ("recLooseSection", "recStaleSection"):
        assert "${escapeHtml(marketWord(b.market))}" in _fn(name), name
    assert "marketWord(c.market)" in REC[REC.index("const what = (c) => c.player"):][:400]


if __name__ == "__main__":
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
