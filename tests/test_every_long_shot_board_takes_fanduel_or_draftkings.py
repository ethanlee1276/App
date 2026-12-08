"""Hockey's goal scorers and the first-scorer boards price and pick at FanDuel or DraftKings, as every other board does.

8 December 2026, the check-in on the main books (engine/odds.MAIN_BOOKS; Ethan: "the main books everyone uses is
FanDuel and draft kings"). Every board refused a pick neither main book posts (Most Likely, the gates, the long shots,
the game bets, the double-doubles), but two were missed: hockey's goal scorers (engine/nhl/scorers) shopped the best
"to score" price at any book a reader can take, BetMGM's or Caesars' over FanDuel's, and picked at it; and the first
scorer's pick (engine/firsttd.pick: the NFL's first touchdown and the NBA's first basket) took the shop's fallback, the
field's price when neither main book quoted him. What is held here:
  * a goal scorer's price is FanDuel's or DraftKings', whichever pays more, wherever either quotes him; a skater
    neither posts still shows the field's price;
  * a goal scorer or a first scorer priced at another book is never a pick, and the same row at a main book is;
  * with the rule off (QB_MAIN_BOOKS=off) every book shops and picks again.

Run directly: `python3 tests/test_every_long_shot_board_takes_fanduel_or_draftkings.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import firsttd  # noqa: E402
from engine.nhl import scorers  # noqa: E402


def _q(book, odds, line=0.5):
    return {"book": book, "line": line, "over_odds": odds}


def _scorer(book, odds=400, prob=0.28, game="NYR@CAR", player="A Winger"):
    return {"player": player, "team": "NYR", "game": game, "odds": odds, "prob": prob, "book": book,
            "credible": True}


def _first(book, odds=900, prob=0.14, game="BOS@ATL", player="A Guard"):
    return {"player": player, "team": "BOS", "game": game, "odds": odds, "prob": prob, "book": book}


def test_a_goal_scorers_price_is_a_main_books_wherever_one_quotes_him():
    lines = [_q("BetMGM", 450), _q("FanDuel", 400), _q("DraftKings", 380), _q("Caesars", 430)]
    assert scorers.yes_price(lines) == (400, "FanDuel")
    assert scorers.yes_price([_q("BetMGM", 450), _q("Caesars", 430)]) == (450, "BetMGM"), "shown at the field's"


def test_a_pick_at_another_book_is_never_made_and_the_same_at_a_main_book_is():
    assert scorers.pick([_scorer("BetMGM")]) == []
    assert [r["book"] for r in scorers.pick([_scorer("DraftKings")])] == ["DraftKings"]
    assert firsttd.pick([_first("Caesars")], max_prob=None) == []
    assert [r["book"] for r in firsttd.pick([_first("FanDuel")], max_prob=None)] == ["FanDuel"]


def test_with_the_rule_off_every_book_shops_and_picks():
    keep = os.environ.get("QB_MAIN_BOOKS")
    os.environ["QB_MAIN_BOOKS"] = "off"
    try:
        lines = [_q("BetMGM", 450), _q("FanDuel", 400)]
        assert scorers.yes_price(lines) == (450, "BetMGM")
        assert [r["book"] for r in scorers.pick([_scorer("BetMGM")])] == ["BetMGM"]
        assert [r["book"] for r in firsttd.pick([_first("Caesars")], max_prob=None)] == ["Caesars"]
    finally:
        if keep is None:
            os.environ.pop("QB_MAIN_BOOKS", None)
        else:
            os.environ["QB_MAIN_BOOKS"] = keep


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
