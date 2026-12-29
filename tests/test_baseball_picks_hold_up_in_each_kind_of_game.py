"""How each baseball pick holds up: his side winning by five or more, by two to four, by one, losing the same way, a game of
few runs and one of many (29 December 2026; engine/scriptodds.MLB_STEPS, twelve seasons of box scores).

What these hold:
  * a baseball game has its kinds: six margins and two run counts, in plain words, off the moneyline and the total;
  * the run line (a fixed run and a half) is never read as a margin;
  * every bet our baseball boards carry has its numbers, by its own line (one hit is not two);
  * a starter's outs die when his side is routed; a hitter's bases want his side to win big; strikeouts like few runs;
  * how often each kind happens is what 27,622 games did: one-run finals, routs, few runs and many.

    python3 tests/test_baseball_picks_hold_up_in_each_kind_of_game.py
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as GR                                 # noqa: E402
from engine import scriptodds as K                                  # noqa: E402

GAME = {"home": "CHC", "away": "PHI", "date": "2027-04-20", "home_ml": 130, "away_ml": -150, "spread": 1.5, "total": 8.5}
EVEN = {"home": "CHC", "away": "PHI", "home_ml": -110, "away_ml": -110, "total": 8.5}


def _bet(market, line, team="PHI", side="OVER", player="A Man"):
    return {"player": player, "team": team, "market": market, "side": side, "line": line}


def test_the_kinds_are_said_in_runs():
    sh = K.shares("mlb", GAME)
    assert (sh["fav"], sh["dog"]) == ("PHI", "CHC"), sh
    cols = K.columns("mlb", sh)
    assert [c["words"] for c in cols] == [
        "PHI winning by 5 or more", "PHI winning by 2 to 4", "PHI winning by 1", "CHC winning by 1", "CHC winning by 2 to 4",
        "CHC winning by 5 or more", "a game of 5 runs or fewer", "a game of 12 runs or more"], cols
    assert [c["short"] for c in cols] == ["5+", "2–4", "1", "1", "2–4", "5+", "0–5", "12+"], cols
    assert cols[6]["group"] == cols[7]["group"] == "Runs"


def test_a_run_line_is_no_margin():
    assert K.shares("mlb", {"home": "CHC", "away": "PHI", "spread": -1.5, "total": 8.5}) is None
    assert K.shares("mlb", GAME) == K.shares("mlb", dict(GAME, spread=-1.5)), "who gives the run and a half says nothing"


def test_how_often_each_kind_happens_is_what_the_games_did():
    m, t = K.shares("mlb", EVEN)["margin"], K.shares("mlb", EVEN)["total"]
    assert abs(m[2] + m[3] - .280) < .01 and abs(m[0] + m[5] - .279) < .01, m
    assert abs(t[0] - .242) < .01 and abs(t[2] - .257) < .01, t
    # Colorado: 11.9% and 45.8% at 11.5 runs a game.
    low, _, high = K.shares("mlb", dict(EVEN, total=11.0))["total"]
    assert abs(low - .119) < .02 and abs(high - .458) < .02, (low, high)


def test_every_bet_a_baseball_board_carries_has_its_numbers_by_its_line():
    sh = K.shares("mlb", GAME)
    for market, line in (("hits", .5), ("hits", 1.5), ("total_bases", .5), ("total_bases", 1.5), ("total_bases", 2.5),
                         ("total_bases", 3.5), ("home_runs", .5), ("strikeouts", 5.5), ("outs", 17.5), ("rbis", .5), ("runs", .5)):
        got = K.pick("mlb", _bet(market, line), .6, sh)
        assert got and abs(sum(a * w for a, w in zip(got["margin"], sh["margin"])) - .6) < 1e-6, (market, line, got)
    one, two = (K.pick("mlb", _bet("hits", x), .3, sh)["total"] for x in (.5, 1.5))
    assert two[0] < one[0] and two[2] > one[2], "two hits want a game of many runs more than one does"
    assert K.pick("mlb", _bet("stolen_bases", .5), .2, sh) is None, "nothing is made up for a bet with no table"


def test_what_hurts_whom():
    sh = K.shares("mlb", GAME)
    outs = K.pick("mlb", _bet("outs", 17.5), .55, sh)
    assert outs["margin"].index(min(outs["margin"])) == 5 and outs["margin"][5] < .30, outs
    ks, tb = K.pick("mlb", _bet("strikeouts", 5.5), .55, sh), K.pick("mlb", _bet("total_bases", 1.5), .4, sh)
    assert ks["total"][0] > .60 and ks["total"][2] < .47, "a starter's strikeouts like a game of few runs"
    assert tb["margin"][0] > .55 and tb["margin"][5] < .34 and tb["total"][0] < tb["total"][2], tb
    # The other club's man reads the same table from his own side.
    home = K.pick("mlb", _bet("total_bases", 1.5, team="CHC"), .4, sh)["margin"]
    assert home.index(max(home)) == 5 and home.index(min(home)) == 0, home


def test_the_report_carries_the_section():
    picks = [(_bet("total_bases", 1.5, "PHI", "UNDER", "Bryson Stott"), .66, "Bryson Stott under 1.5 total bases"),
             (_bet("hits", .5, "PHI", "OVER", "Trea Turner"), .67, "Trea Turner over 0.5 hits"),
             (_bet("strikeouts", 5.5, "PHI", "OVER", "Zack Wheeler"), .60, "Zack Wheeler over 5.5 strikeouts")]
    c = types.SimpleNamespace(sport="mlb", g=GAME, result={"games": [GAME]}, away="PHI", home="CHC")
    items = [{"pick": w, "chance": p, "player": b["player"], "team": b["team"], "bet": b} for b, p, w in picks]
    s = GR.sec_kinds(c, [{"key": "card", "blocks": [{"type": "picks", "items": items}]}])
    grid = s["blocks"][1]
    assert [r[0] for r in grid["rows"]] == [w for _b, _p, w in picks], grid
    assert (grid["heat"]["low"], grid["heat"]["high"], grid["heat"]["cuts"]) == (5, 12, [5, 2, 1]), grid["heat"]
    assert grid["head"][2:] == ["PHI by 5+", "PHI by 2–4", "PHI by 1", "CHC by 1", "CHC by 2–4", "CHC by 5+", "Runs 0–5", "Runs 12+"], grid["head"]
    # What was measured and what it was checked on are two sets of seasons (scriptodds.MLB_STEPS), and the note says so.
    assert "the 2015 to 2023 baseball seasons, then checked on the three after" in grid["note"] and "under the total" not in grid["note"], grid["note"]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"\n{n} tests passed.")
