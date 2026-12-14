"""The NBA's first-basket picks are off (engine/firstbasket, 14 December 2026).

The owner, asked "Should we stop posting the NBA's first-basket Long Shots?": yes, and of the game reports, "The whole
point of our game reports is to give our winning bets". They landed 16 of 265 (6.0%) where their prices needed 8.6%
and we said 11.1% (-7.85u), and no correction fitted on the nights before each pick priced them better (H19). What
these hold:

  * the board still works out the picks its rule would make; the build holds them (`hold`): no pick on the Long
    Shots page, none journaled (the journal reads the board's ``long_shots``), and ``picks_off`` says why; the
    switch puts them back without a deploy;
  * a game report's "Who scores first" keeps its table of our chance against the best price, as information, with
    no "Our call" column and a note that says these are not picks, and lists no pick above it;
  * the Long Shots page says the board's own sentence, not "no price beats our chance tonight".

Run directly: `python3 tests/test_the_nba_first_basket_picks_are_off.py`
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import firstbasket as FB  # noqa: E402

T = importlib.import_module("test_nba_reports_say_who_scores_first")


def _board():
    picks = [dict(T.ROWS[1], ev=0.11, grade="First Basket")]
    return {"rows": [dict(r) for r in T.ROWS], "picks": picks, "ours": [], "games": 1, "quoted": 4}


def test_the_build_holds_the_picks_unless_the_switch_says_on():
    fb = FB.hold(_board(), env={})
    assert fb["picks"] == [] and [p["player"] for p in fb["held"]] == ["Bam Adebayo"], fb
    assert fb["picks_off"] == FB.PICKS_OFF_WHY and "16 of 265" in fb["picks_off"]
    assert len(fb["rows"]) == 4, "every quoted scorer stays, as information"
    on = FB.hold(_board(), env={FB.PICKS_ENV: "on"})
    assert [p["player"] for p in on["picks"]] == ["Bam Adebayo"] and "picks_off" not in on and "held" not in on
    assert FB.picks_on({}) is False and FB.picks_on({FB.PICKS_ENV: "off"}) is False
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    i = src.index("_fb = _fbk.hold(_fb)")
    assert i < src.index('out["first_basket"] = _fb', i) < src.index('out["long_shots"] = _fb["picks"]', i), \
        "held before the board's Long Shots (and so the journal, which reads them) are filled"


def test_a_report_keeps_the_table_and_calls_no_pick():
    rep = T._report(FB.hold(_board(), env={}))
    sec = next(s for s in rep["sections"] if s.get("key") == "scorers")
    text = T.R.to_text(rep)
    assert "to score first: +" not in text, "no pick listed above the table"
    assert "Bam Adebayo (MIA)" in text and "Celtics score the game's first points" in text, "the board stays"
    table = next(b for b in sec["blocks"] if b.get("type") == "table")
    assert table["head"] == ["Scorer", "Ours", "Early shots", "Fair", "Best price"], table["head"]
    assert all(len(r) == 5 and "Pick" not in r for r in table["rows"]), table["rows"]
    assert "These are not picks" in table["note"] and "16 of 265" in table["note"], table["note"]
    # With the switch on the section is the one it was: the picks named, the column there.
    on = T._report(FB.hold(_board(), env={FB.PICKS_ENV: "on"}))
    sec_on = next(s for s in on["sections"] if s.get("key") == "scorers")
    t_on = next(b for b in sec_on["blocks"] if b.get("type") == "table")
    assert t_on["head"][-1] == "Our call" and any("Pick" in r for r in t_on["rows"])


def test_the_long_shots_page_says_why_there_are_none():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    body = js[js.index("function renderLongShots()"):]
    body = body[:body.index("\nfunction ")]
    assert "const off = fs.b.picks_off;" in body
    assert '${off ? escapeHtml(off) : picks.length' in body
    assert '${off ? "" : " Tracked on paper."}' in body, "a list that is not picks is not tracked"


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for _name, fn in tests:
        fn()
    print(f"{len(tests)} tests passed.")
