"""A goal scorer at +400 or longer can be given the market's own chance (engine/nhl/scorers, 29 December 2026).

This season's 99 long-shot scorers at +400 or longer scored 6.1% of the time where we said about 16% and the price needed
13.4%. With QB_NHL_LONG_PRICE on, our number never sits above the market's fair chance out there, so such a man is no
pick; a shorter price is read as before, and off (the default) nothing moves.

    python3 tests/test_a_long_goal_scorer_price_is_believed.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine.nhl import scorers as SC                                # noqa: E402

GAMES = [{"home": "COL", "away": "NYI", "date": "2099-12-07", "kickoff": "21:00"}]


def _rec(player, goals, yes, fair):
    return {"player": player, "team": "COL", "opponent": "NYI", "market": "anytime_goal", "line": 0.5, "side": "OVER",
            "projection": goals, "fair_prob": fair, "proj_minutes": 15.0, "position": "C", "reasons": [],
            "all_lines": [{"book": "FanDuel", "line": 0.5, "over_odds": yes, "under_odds": None}]}


ROWS = [_rec("Long Man", .27, 500, .16), _rec("At The Line", .30, 400, .186), _rec("Short Man", .385, 300, .235),
        _rec("Below The Price", .08, 600, .13)]


def _board(on):
    was = os.environ.pop(SC.PRICE_ENV, None)
    if on:
        os.environ[SC.PRICE_ENV] = "on"
    try:
        b = SC.board([dict(r) for r in ROWS], GAMES, "2099-12-07")
    finally:
        os.environ.pop(SC.PRICE_ENV, None)
        if was is not None:
            os.environ[SC.PRICE_ENV] = was
    return {r["player"]: r["prob"] for r in b["rows"]}, {r["player"] for r in b["picks"]}


def test_off_nothing_moves():
    prob, picks = _board(False)
    assert prob["Long Man"] > .18 and "Long Man" in picks, (prob, picks)


def test_on_a_long_price_is_believed_and_a_short_one_is_read_as_before():
    was, _p = _board(False)
    now, picks = _board(True)
    assert now["Long Man"] == .16 and now["At The Line"] == .186 and not {"Long Man", "At The Line"} & picks, (now, picks)
    assert now["Short Man"] == was["Short Man"] and "Short Man" in picks, (now, picks)
    assert now["Below The Price"] == was["Below The Price"] < .13, "a number under the market's is not raised"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
