"""The weak legs ride no ticket and go behind on a report's card (engine/gameparlays.RECORD_OFF_LEGS, 15 December 2026).

Shown the parlay legs that hit furthest under what we said on the public record (read 15 December), the owner: "Yes to
the weak legs". Each market's legs over every ticket kind, and the sides its report picks (the tickets' legs) take:

  * hockey's shots on goal 397 of 632 (62.8%, said 66.0%), both sides off; its goals 174 of 297 (58.6%, said 61.2%),
    every one an under, off;
  * the NFL's passing touchdowns 26 of 48 (54.2%, said 62.9%), both sides off;
  * college football's rushing yards 83 of 142 (58.5%, said 64.4%) and passing yards 58 of 98 (59.2%, said 64.6%): the
    overs off, the rushing unders (11-5 on Most Likely) kept;
  * the NBA's blocks 64 of 101 (63.4%, said 65.5%): the unders off, the overs (31-11 on Most Likely) kept; its threes
    58 of 94 (61.7%, said 63.5%): the overs off, the unders (240-131 on Most Likely) kept.

These hold: each is kept off every ticket (`off_parlays`), the board keeps the pick as a single, each goes behind the
player's other picks on a report's card, the kept sides and every other league ride as before, and
QB_RECORD_OFF_LEGS=off puts them all back.

Run directly: `python3 tests/test_the_weak_legs_ride_no_ticket.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP          # noqa: E402
from engine import gamereport as GR           # noqa: E402

SRC = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")

OFF = {"nhl": (("sog", "OVER"), ("sog", "UNDER"), ("goals", "UNDER")),
       "nfl": (("pass_td", "OVER"), ("pass_td", "UNDER")),
       "cfb": (("rush_yds", "OVER"), ("pass_yds", "OVER")),
       "nba": (("blk", "UNDER"), ("fg3m", "OVER"))}
KEPT = {"nhl": (("goals", "OVER"), ("points", "UNDER"), ("assists", "UNDER"), ("saves", "OVER")),
        "nfl": (("pass_yds", "OVER"), ("receptions", "OVER"), ("rec_yds", "OVER")),
        "cfb": (("rush_yds", "UNDER"), ("pass_yds", "UNDER"), ("receptions", "OVER"), ("rec_yds", "OVER")),
        "nba": (("blk", "OVER"), ("fg3m", "UNDER"), ("reb", "OVER"), ("ast", "OVER"), ("pts", "OVER"))}


def _row(player, market, side, team="HOM", opp="AWY", p=0.66):
    return {"player": player, "team": team, "opponent": opp, "home": team, "away": opp, "position": "F",
            "market": market, "market_label": market, "side": side, "line": 1.5, "odds": -200, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def test_each_weak_leg_is_kept_off_and_the_rest_ride():
    for sport, pairs in OFF.items():
        for m, s in pairs:
            leg = {"market": m, "side": s, "line": 1.5}
            assert GP.record_off_leg(sport, leg) and GP.off_parlays(sport, leg) == "record_off", (sport, m, s)
    for sport, pairs in KEPT.items():
        for m, s in pairs:
            assert not GP.record_off_leg(sport, {"market": m, "side": s, "line": 1.5}), (sport, m, s)
    for league in ("cbb", "wnba"):
        for m in ("blk", "fg3m", "sog", "goals", "pass_td", "rush_yds", "pass_yds"):
            assert not GP.record_off_leg(league, {"market": m, "side": "UNDER", "line": 1.5}), (league, m)
    words = GP.OFF_PARLAY_WORDS["record_off"]
    for w in ("hockey shots on goal", "NFL passing touchdowns", "college rushing and passing yards overs",
              "NBA threes overs"):
        assert w in words, w
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert not any(GP.record_off_leg(sp, {"market": m, "side": s}) for sp, ps in OFF.items() for m, s in ps)
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_the_board_keeps_them_and_no_ticket_takes_them():
    game = {"home": "HOM", "away": "AWY", "date": "2099-11-12", "kickoff": "19:30"}
    rows = [_row("Shooter", "sog", "Over"), _row("Keeper Of None", "goals", "Under"),
            _row("Two Way", "points", "Under"), _row("Setter", "assists", "Under")]
    board = {"date": "2099-11-12", "games": [game], "most_likely": rows, "recommendations": []}
    legs = {l["player"] for l in GP.legs_for(board, "nhl")}
    assert legs == {"Two Way", "Setter"}, legs
    assert len(board["most_likely"]) == 4, "nothing is taken off the board"


def test_on_a_reports_card_each_goes_behind_the_others():
    for sport, pairs in OFF.items():
        for m, s in pairs:
            assert GR._card_doubted(sport, _row("Weak Leg", m, s)), (sport, m, s)
    assert not GR._card_doubted("nhl", _row("Two Way", "points", "Under"))
    assert not GR._card_doubted("nba", _row("Rim Guard", "blk", "Over"))
    assert not GR._card_doubted("nba", _row("Cold Hand", "fg3m", "Under")), "a threes under keeps its seat"


def test_the_record_behind_them_is_in_their_words():
    for words in ('"Yes to', "397 of 632 (62.8%, said 66.0%)", "174 of 297 (58.6%, said 61.2%)",
                  "26 of 48 (54.2%, said 62.9%)", "83 of 142 (58.5%, said 64.4%)", "58 of 98 (59.2%",
                  "64 of 101 (63.4%, said 65.5%)", "58 of 94 (61.7%, said 63.5%)", "the rushing unders (11-5",
                  "the overs (31-11 on Most Likely", "240-131 (+3.07u) on Most Likely"):
        assert words in SRC, words


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
