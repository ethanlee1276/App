"""Every NBA game report says who scores first: the first-basket board (engine/leaguereport.nba_first_basket).

7 December, Ethan: "make sure we have every data point possible, every tool possible, every resource possible ...
Make sure the most likely picks, game reports, and sims are all getting the correct data and the right data and
using everything correctly". The NBA's Long Shots are first baskets (engine/firstbasket: the opening tip, the first
shot, each man's share of his team's shots in the first three minutes), but its game reports never said them, while
the NFL's report has its touchdown board and hockey's its goal-scorer board. What is held here:
  * the report's scorers section (after Players to watch, before the parlays) says each team's chance to score
    first, the board's picks with their price and book, and a table of the game's priced scorers by our chance:
    ours, his early-shot share, the fair price, the best price and our call;
  * with no first-basket price on file: our likeliest first scorers and the price that would make each a pick;
  * a game the first-basket board has nothing for has no such section, and another game's rows never show.

Run directly: `python3 tests/test_nba_reports_say_who_scores_first.py`
"""
from __future__ import annotations

import copy
import importlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import gamereport as R  # noqa: E402
from engine import leaguereport as L  # noqa: E402

GAME = "MIA@BOS"


def _row(player, team, prob, odds, book, share, team_first, fair, game=GAME):
    imp = 100 / (odds + 100)
    return {"player": player, "team": team, "game": game, "market": "first_basket", "side": "YES", "line": 0.5,
            "prob": prob, "odds": odds, "book": book, "implied": round(imp, 4), "share": share,
            "team_first": team_first, "fair_odds": fair, "priced": True}


ROWS = [_row("Jayson Tatum", "BOS", 0.168, 500, "FanDuel", 0.29, 0.58, 495),
        _row("Bam Adebayo", "MIA", 0.101, 1000, "DraftKings", 0.24, 0.42, 890),
        _row("Jaylen Brown", "BOS", 0.120, 600, "FanDuel", 0.21, 0.58, 733),
        _row("Somebody Else", "LAL", 0.30, 300, "FanDuel", 0.4, 0.6, 233, game="LAL@GSW")]


def _report(first_basket):
    E = importlib.import_module("test_every_league_gets_a_game_report")
    board, meta = E._nba_board()
    board = copy.deepcopy(board)
    if first_basket is not None:
        board["first_basket"] = first_basket
    L.attach(board, "nba", meta=meta)
    return board["game_reports"][0]


def test_the_report_says_who_scores_first():
    picks = [dict(ROWS[1], ev=0.11, grade="First Basket")]
    rep = _report({"rows": ROWS, "picks": picks, "ours": []})
    keys = [s["key"] for s in rep["sections"]]
    assert "scorers" in keys and keys.index("defense") < keys.index("scorers") < keys.index("before"), keys
    assert R.REPORT_ORDER.index("watch") < R.REPORT_ORDER.index("scorers") < R.REPORT_ORDER.index("parlays")
    sec = next(s for s in rep["sections"] if s["key"] == "scorers")
    assert sec["title"] == "Who scores first", sec["title"]
    text = R.to_text(rep)
    assert "Celtics score the game's first points 58% of the time by our numbers, Heat 42%" in text, text
    assert "Bam Adebayo (MIA) to score first: +1000 at DraftKings, 10% by our numbers against 9% in the price" in text
    table = next(b for b in sec["blocks"] if b.get("type") == "table")
    assert table["title"] == "The first-basket board"
    assert table["head"] == ["Scorer", "Ours", "Early shots", "Fair", "Best price", "Our call"], table["head"]
    assert table["rows"] == [["Jayson Tatum (BOS)", "17%", "29%", "+495", "+500 FanDuel", "—"],
                             ["Jaylen Brown (BOS)", "12%", "21%", "+733", "+600 FanDuel", "—"],
                             ["Bam Adebayo (MIA)", "10%", "24%", "+890", "+1000 DraftKings", "Pick"]], table["rows"]
    assert "Somebody Else" not in text, "another game's scorers never show"
    assert "from +250 to +2500" in table["note"] and "first three minutes" in table["note"]
    assert not re.search(r"\b(he|him|his)\b", table["note"]), "the board's note names no one by a pronoun"


def test_without_a_price_it_says_our_likeliest_and_the_price_that_would_make_a_pick():
    ours = [{"player": "Jayson Tatum", "team": "BOS", "game": GAME, "prob": 0.168, "team_first": 0.58,
             "share": 0.29, "need_odds": 545},
            {"player": "Bam Adebayo", "team": "MIA", "game": GAME, "prob": 0.101, "team_first": 0.42,
             "share": 0.24, "need_odds": 989}]
    rep = _report({"rows": [], "picks": [], "ours": ours})
    text = R.to_text(rep)
    assert "No first-basket prices are on file for this game yet" in text, text
    assert "Jayson Tatum (BOS): 17% by our numbers — a pick at +545 or longer" in text, text
    assert "Celtics score the game's first points 58% of the time" in text


def test_a_game_without_first_basket_numbers_has_no_such_section():
    for fb in (None, {"rows": [ROWS[3]], "picks": [], "ours": []}):
        keys = [s["key"] for s in _report(fb)["sections"]]
        assert "scorers" not in keys, keys


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
