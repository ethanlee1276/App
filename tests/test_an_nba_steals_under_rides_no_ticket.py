"""An NBA under on steals rides no ticket, and goes behind on a report's card (15 December 2026).

The owner: "the nba game reports are losing a lot of parlays due too under steal picks. We need to remove those". On
the public record (read 15 December) the steals legs of every NBA ticket kind hit 266 of 411 (64.7%) where we said
about 66%, 109 of 173 (63.0%) on the three-leg tickets: the weakest of the frequent NBA legs (rebounds 66.5%, assists
71.1%). As report picks the steals unders went 144-75 (-0.78u); on the Most Likely book 379-175 (+2.08u), so the single
stays on the board. These hold:

  * an NBA under on steals is kept off every ticket (gameparlays.RECORD_OFF_LEGS through `off_parlays`, so the
    three-leg, two-leg and SGPX tickets alike, the SGPX being made of the games' posted legs); its over, a blocks
    under and every other league's steals are not, and QB_RECORD_OFF_LEGS=off puts it back;
  * the board keeps the pick, and the legs the tickets are made of leave it out;
  * on a report's card it goes behind every other bet, so a player's other pick takes his seat.

Run directly: `python3 tests/test_an_nba_steals_under_rides_no_ticket.py`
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


def _nba_row(player, market, side, line, p, odds=-220):
    return {"player": player, "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "position": "G",
            "market": market, "market_label": market, "side": side, "line": line, "odds": odds, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def test_an_nba_steals_under_is_kept_off_and_nothing_else_new_is():
    for side in ("UNDER", "Under", "under", "NO"):
        leg = {"market": "stl", "side": side, "line": 1.5}
        assert GP.record_off_leg("nba", leg) and GP.off_parlays("nba", leg) == "record_off", side
    # A blocks under joined on 15 December (tests/test_the_weak_legs_ride_no_ticket.py).
    for m, s in (("stl", "OVER"), ("blk", "OVER"), ("ast", "UNDER"), ("reb", "OVER"), ("stl_blk", "UNDER")):
        assert not GP.record_off_leg("nba", {"market": m, "side": s, "line": 1.5}), (m, s)
    for league in ("cbb", "wnba", "nhl"):
        assert not GP.record_off_leg(league, {"market": "stl", "side": "UNDER", "line": 1.5}), league
    assert "or on steals" in GP.OFF_PARLAY_WORDS["record_off"]
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert not GP.record_off_leg("nba", {"market": "stl", "side": "UNDER", "line": 1.5})
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_the_board_keeps_it_and_no_ticket_takes_it():
    game = {"home": "BOS", "away": "NYK", "date": "2099-11-12", "kickoff": "19:30"}
    rows = [_nba_row("Ball Hawk", "stl", "Under", 1.5, 0.68), _nba_row("Point Guard", "ast", "Over", 6.5, 0.66),
            _nba_row("Rim Runner", "reb", "Over", 7.5, 0.66), _nba_row("Thief", "stl", "Over", 0.5, 0.66)]
    board = {"date": "2099-11-12", "games": [game], "most_likely": rows, "recommendations": []}
    legs = {l["player"] for l in GP.legs_for(board, "nba")}
    assert legs == {"Point Guard", "Rim Runner", "Thief"}, legs
    assert len(board["most_likely"]) == 4, "nothing is taken off the board"
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert "Ball Hawk" in {l["player"] for l in GP.legs_for(board, "nba")}, "the switch puts it back"
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_on_a_reports_card_it_goes_behind_every_other_bet():
    assert GR._card_doubted("nba", _nba_row("Ball Hawk", "stl", "Under", 1.5, 0.72))
    assert not GR._card_doubted("nba", _nba_row("Thief", "stl", "Over", 0.5, 0.66))


def test_the_record_behind_it_is_in_its_words():
    assert ("stl", "UNDER") in GP.RECORD_OFF_LEGS["nba"] and ("reb_ast", "UNDER") in GP.RECORD_OFF_LEGS["nba"]
    for words in ("hit 266 of 411 (64.7%)", "109 of 173 (63.0%) on the three-leg tickets", "144-75 (-0.78u)",
                  "379-175 (+2.08u at 0.1u a pick)", "We need to remove those"):
        assert words in SRC, words


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
