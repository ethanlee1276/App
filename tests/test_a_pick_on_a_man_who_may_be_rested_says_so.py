"""In the last week a pick on a starter his team may rest says so, and nothing says it is on a list it was kept off.

29 December 2026, week 18 walked on this season's data. A Most Likely touchdown posted before the team clinched stays
up as posted (posted picks never change), and its note read "No book is quoting this number right now", which was not
so; a game's plan called two overs the last-week rule had taken off "Shown on Most Likely".

    python3 tests/test_a_pick_on_a_man_who_may_be_rested_says_so.py
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameplan as GP                                 # noqa: E402
from engine import lastgame as LG                                 # noqa: E402

ROW = {"chance": 0.8, "announced": False, "said": None, "why": "division", "seed": 1, "open": False, "gap": None,
       "men": [{"player": "Lead Back", "pos": "RB"}], "next": []}


def _board(**row):
    back = {"player": "Lead Back", "team": "BUF", "market": "anytime_td", "side": "yes", "line": None, "odds": -150,
            "model_prob": 0.6, "warnings": ["Thin history"]}
    under = {"player": "Lead Back", "team": "BUF", "market": "rush_yds", "side": "UNDER", "line": 70.5, "odds": -110,
             "recommended": True}
    other = {"player": "Next Back", "team": "BUF", "market": "rush_yds", "side": "OVER", "line": 20.5, "odds": -110}
    posted = dict(back, locked=True, lock_why="no longer offered",
                  lock_note="No book is quoting this number right now. Shown at the price we posted.")
    return {"last_game": {"BUF": dict(ROW, **row)}, "most_likely": [posted], "recommendations": [under, other],
            "likely_board": {"rows": [dict(back)]}}


def _bet(r):
    return {k: r.get(k) for k in ("player", "market", "side", "line", "odds", "model_prob", "recommended", "locked")}


def test_every_pick_on_him_says_it_once_and_no_bet_changes():
    b = _board()
    was = [_bet(r) for r in b["most_likely"] + b["recommendations"] + b["likely_board"]["rows"]]
    assert LG.warn_picks(b) == 3
    LG.warn_picks(b)                                             # a pick carried from build to build
    assert [_bet(r) for r in b["most_likely"] + b["recommendations"] + b["likely_board"]["rows"]] == was
    td = b["likely_board"]["rows"][0]["warnings"]
    assert len(td) == 2 and "80%" in td[0] and "taken off early" in td[0] and td[1] == "Thin history", td
    assert "given back" in b["recommendations"][0]["warnings"][0] and not b["recommendations"][1].get("warnings")


def test_a_posted_pick_says_what_changed():
    b = _board()
    LG.warn_picks(b)
    note = b["most_likely"][0]["lock_note"]
    assert "may rest him" in note and "Shown as posted" in note and "No book" not in note


def test_a_posted_under_keeps_its_own_note_and_every_list_is_read():
    b = _board()
    was = b["most_likely"][0]["lock_note"]
    b["most_likely"][0].update(side="UNDER", market="rush_yds", line=70.5)
    b["long_shots"] = [{"player": "Lead Back", "team": "BUF", "market": "anytime_td", "side": "YES"}]
    b["longshot_watch"] = [dict(b["long_shots"][0])]
    assert LG.warn_picks(b) == 5
    assert b["most_likely"][0]["lock_note"] == was, "a rest is no trouble to his under"
    assert b["long_shots"][0]["warnings"] and b["longshot_watch"][0]["warnings"]


def test_a_team_that_plays_on_marks_nobody_and_takes_its_note_back():
    b = _board()
    LG.warn_picks(b)
    b["last_game"] = {"BUF": dict(ROW, chance=0.1)}
    assert LG.warn_picks(b) == 0
    assert b["likely_board"]["rows"][0]["warnings"] == ["Thin history"]
    empty = {"most_likely": [{"player": "A", "team": "BUF"}]}
    assert LG.warn_picks(empty) == 0 and "warnings" not in empty["most_likely"][0], "no other week is touched"


def _gap_row(**kw):
    return dict({"player": "Lead Back", "team": "BUF", "opponent": "NYJ", "home": "BUF", "away": "NYJ",
                 "market": "rec_yds", "market_label": "Receiving Yards", "side": "OVER", "line": 9.5, "odds": -110,
                 "book": "FanDuel", "raw_prob": 0.80, "fair_prob": 0.50, "hit_prob": 0.62, "projection": 16.0,
                 "recent_values": [12, 15, 18, 11, 22, 3, 14, 19, 12, 30]}, **kw)


def test_the_plan_never_says_a_bet_is_on_a_list_it_was_kept_off():
    g = {"home": "BUF", "away": "NYJ"}
    words = lambda r: GP.gaps(g, [r])[0]["why"]                  # noqa: E731
    why = "BUF is already in the playoffs"
    assert "Not taken: BUF is already in the playoffs." in words(_gap_row(no_over=why))
    assert "Shown on Most Likely" not in words(_gap_row(no_over=why))
    assert "Not taken" not in words(_gap_row()) and "Not taken" not in words(_gap_row(no_over=why, side="UNDER"))


def test_the_plan_names_the_rest_under_what_changes_the_read():
    g = {"home": "BUF", "away": "NYJ"}
    got = GP.watch_items(g, {}, [], {"BUF": dict(copy.deepcopy(ROW))})
    assert len(got) == 1 and got[0]["team"] == "BUF" and "may rest Lead Back" in got[0]["text"], got
    assert GP.watch_items(g, {}, []) == [] == GP.watch_items(g, {}, [], {"BUF": dict(ROW, chance=0.1)})


def test_the_pick_of_the_day_is_not_an_over_the_rule_leaves():
    """The board keeps a posted touchdown up; the day's one pick, chosen after the team was in, is the next row."""
    from datetime import datetime
    from engine import shadowbook as SB
    from engine import stakes
    row = lambda p, side: {"player": p, "team": "BUF", "market": "rush_yds", "side": side, "line": 60.5, "odds": -115,      # noqa: E731
                           "book": "FanDuel", "tier": "top", "model_prob": 0.62, "game_date": "2027-01-10"}
    board = {"likely_board": {"rows": [row("Lead Back", "OVER"), row("Next Back", "OVER")]}, "games": [],
             "playoff_picture": {"final_week": {"BUF": {"why": "division", "settled": True,
                                                        "men": {stakes._name("Lead Back"): "RB"}}}}}
    pick = lambda b: (SB.likely_pick(b, "nfl", datetime(2027, 1, 10, 15, 0))[0] or {}).get("player")      # noqa: E731
    assert pick(board) == "Next Back"
    assert pick(dict(board, playoff_picture={})) == "Lead Back", "in every other week the first row"
    board["likely_board"]["rows"][0]["side"] = "UNDER"
    assert pick(board) == "Lead Back", "his under may be the pick"


def test_ask_reads_the_rest_with_no_stray_space():
    from engine import askbot as AB
    rows = [{"player": "Starters", "team": "BUF", "position": "", "status": "May be rested", "text": "a."},
            {"player": "Lead Back", "team": "BUF", "position": "RB", "status": "Questionable", "text": "b."},
            {"text": "Rain."}]
    got = AB.plan_facts({"game_plans": [{"game": "NYJ@BUF", "steps": [{"key": "watch", "rows": rows}]}]},
                        {"home": "BUF", "away": "NYJ"})["watch"]
    assert got == ["Starters (BUF, may be rested): a.", "Lead Back (BUF RB, questionable): b.", "Weather: Rain."], got


def test_the_build_asks():
    src = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    assert src.index("_lb.harmonize(result)") < src.index("_lgw.warn_picks(result)") < src.index("gate.publish(result, args.out)")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in tests:
        f()
    print(f"{len(tests)} tests passed.")
