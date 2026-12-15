"""The weak legs ride no ticket and go behind on a report's card (engine/gameparlays.RECORD_OFF_LEGS, 15 December 2026).

Shown the parlay legs that hit furthest under what we said on the public record (read 15 December), the owner: "Yes to
the weak legs". Read by ticket kind, the three- and two-leg tickets (made of the reports' own picks; SGPX only combines
the legs they posted), and the sides each market's report picks (the tickets' legs) take:

  * the NFL's passing touchdowns 19 of 37 (51.4%, said 62.0%), both sides off;
  * college football's rushing yards 48 of 82 (58.5%, said 64.0%): the overs off, the unders (11-5 on Most Likely) kept;
  * the NBA's blocks 61 of 98 (62.2%, said 65.5%): the unders off, the overs (31-11 on Most Likely) kept; its threes
    58 of 94 (61.7%, said 63.5%): the overs off, the unders (240-131 on Most Likely) kept;
  * hockey's goals 148 of 214 (69.2%, said 71.0%), every one an under, off.

NOT off, though put to the owner as weak: hockey's shots on goal (385 of 594, 64.8%, said 65.7%) and college passing
yards (36 of 57, 63.2%, said 64.1%) hit what we said on those tickets. The numbers put to the owner took every ticket
kind together, and the misses were the SGPX tickets'; hockey's goals were put with the goal-scorer tickets' goal overs
mixed in.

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

OFF = {"nhl": (("goals", "UNDER"),),
       "nfl": (("pass_td", "OVER"), ("pass_td", "UNDER")),
       "cfb": (("rush_yds", "OVER"),),
       "nba": (("blk", "UNDER"), ("fg3m", "OVER"))}
KEPT = {"nhl": (("sog", "OVER"), ("sog", "UNDER"), ("goals", "OVER"), ("points", "UNDER"), ("assists", "UNDER"),
                ("saves", "OVER")),
        "nfl": (("pass_yds", "OVER"), ("receptions", "OVER"), ("rec_yds", "OVER")),
        "cfb": (("rush_yds", "UNDER"), ("pass_yds", "OVER"), ("pass_yds", "UNDER"), ("receptions", "OVER"),
                ("rec_yds", "OVER")),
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
    for w in ("hockey goals unders", "NFL passing touchdowns", "college rushing yards overs", "NBA threes overs"):
        assert w in words, w
    # Shots on goal are named only at 70% or more (RECORD_OFF_BANDS, 15 December 2026:
    # tests/test_hockeys_likeliest_shots_ride_no_ticket.py); under that they ride, as KEPT says.
    assert "shots on goal" not in words.replace("hockey shots on goal we put at 70% or more", "")
    assert "passing yards" not in words, words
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
    assert legs == {"Shooter", "Two Way", "Setter"}, "a shots leg rides; a goals under does not: %s" % legs
    assert len(board["most_likely"]) == 4, "nothing is taken off the board"


def test_on_a_reports_card_each_goes_behind_the_others():
    for sport, pairs in OFF.items():
        for m, s in pairs:
            assert GR._card_doubted(sport, _row("Weak Leg", m, s)), (sport, m, s)
    assert not GR._card_doubted("nhl", _row("Two Way", "points", "Under"))
    assert not GR._card_doubted("nhl", _row("Shooter", "sog", "Over")), "a shots leg keeps its seat"
    assert not GR._card_doubted("cfb", _row("Pocket Passer", "pass_yds", "Over")), "a passing-yards over keeps it"
    assert not GR._card_doubted("nba", _row("Rim Guard", "blk", "Over"))
    assert not GR._card_doubted("nba", _row("Cold Hand", "fg3m", "Under")), "a threes under keeps its seat"


def test_the_record_behind_them_is_in_their_words():
    for words in ('"Yes to', "19 of 37 (51.4%, said 62.0%)", "48 of 82 (58.5%, said 64.0%;",
                  "61 of 98 (62.2%, said 65.5%)", "58 of 94 (61.7%, said 63.5%)", "148 of 214 (69.2%, said 71.0%)",
                  "the rushing unders (11-5", "the overs (31-11 on Most Likely", "240-131 (+3.07u) on Most Likely",
                  # Why the shots and passing yards ride, and what the owner was first shown.
                  "385 of 594 (64.8%, said 65.7%)", "36 of 57 (63.2%, said 64.1%)", "397 of 632, 62.8%",
                  "58 of 98, 59.2%", "shots 12 of 38", "174 of 297 (58.6%, said 61.2%)"):
        assert words in SRC, words


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
