"""An NBA under on rebounds plus assists rides no ticket, and goes behind on a report's card (14 December 2026).

The owner, of the NBA's game reports and parlays: "we do a lot of under assists and under rebounds that are not
hitting". On the public record (web/data/record.json, read 14 December) the rebounds-plus-assists unders the reports
posted went 15-26 (-1.51u on 41, the worst market and side on the reports, whose other picks hit 66%), that market's
game parlay legs hit 14 of 30 where we said 55%, and on the Most Likely book its unders hit 56.5% where we said 57.5%
(649). An assists under alone hit 64.7% where we said 59.9% (320, +5.7%) and is kept. These hold:

  * an NBA under on rebounds plus assists is kept off every ticket (gameparlays.RECORD_OFF_LEGS, `off_parlays`);
    its over, an assists under, and every other league's are not, and QB_RECORD_OFF_LEGS=off turns the rule off;
  * the board keeps the pick (it is still a single), and the legs the tickets are made of leave it out;
  * on a report's card it goes behind every other bet (gamereport._card_doubted).

Run directly: `python3 tests/test_an_nba_rebounds_and_assists_under_rides_no_ticket.py`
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
    return {"player": player, "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "position": "F",
            "market": market, "market_label": market, "side": side, "line": line, "odds": odds, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def test_the_rule_names_the_nba_under_on_rebounds_plus_assists_alone():
    off = GP.record_off_leg
    for side in ("UNDER", "Under", "under", "NO"):
        assert off("nba", {"market": "reb_ast", "side": side, "line": 9.5}), side
        assert GP.off_parlays("nba", {"market": "reb_ast", "side": side, "line": 9.5}) == "record_off"
    # A steals under joined it on 15 December (tests/test_an_nba_steals_under_rides_no_ticket.py).
    for m, s in (("reb_ast", "OVER"), ("ast", "UNDER"), ("reb", "UNDER"), ("reb", "OVER"), ("stl", "OVER"),
                 ("pra", "UNDER")):
        assert not off("nba", {"market": m, "side": s, "line": 5.5}), (m, s)
    for league in ("nhl", "wnba", "cbb", "nfl"):
        assert not off(league, {"market": "reb_ast", "side": "UNDER", "line": 9.5}), league
    assert "record_off" in GP.OFF_PARLAY_WORDS and "rebounds plus assists" in GP.OFF_PARLAY_WORDS["record_off"]
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert not off("nba", {"market": "reb_ast", "side": "UNDER", "line": 9.5})
        assert GP.off_parlays("nba", {"market": "reb_ast", "side": "UNDER", "line": 9.5}) == ""
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_the_board_keeps_the_pick_and_no_ticket_takes_it():
    game = {"home": "BOS", "away": "NYK", "date": "2099-11-12", "kickoff": "19:30"}
    rows = [_nba_row("Glass Cleaner", "reb_ast", "Under", 9.5, 0.66), _nba_row("Point Guard", "ast", "Under", 7.5, 0.66),
            _nba_row("Good Wing", "reb", "Over", 4.5, 0.66), _nba_row("Stretch Big", "reb_ast", "Over", 8.5, 0.66)]
    board = {"date": "2099-11-12", "games": [game], "most_likely": rows, "recommendations": []}
    legs = {l["player"] for l in GP.legs_for(board, "nba")}
    assert legs == {"Point Guard", "Good Wing", "Stretch Big"}, legs
    assert len(board["most_likely"]) == 4, "nothing is taken off the board"
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert "Glass Cleaner" in {l["player"] for l in GP.legs_for(board, "nba")}, "the switch puts it back"
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_on_a_reports_card_it_goes_behind_every_other_bet():
    assert GR._card_doubted("nba", _nba_row("Glass Cleaner", "reb_ast", "Under", 9.5, 0.70))
    assert not GR._card_doubted("nba", _nba_row("Point Guard", "ast", "Under", 7.5, 0.66))
    assert not GR._card_doubted("nba", _nba_row("Stretch Big", "reb_ast", "Over", 8.5, 0.66))
    card = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert "or _gp.record_off_leg(sport, r)" in card
    # The card puts the doubted bets behind the rest (its order, unchanged by this rule). Since 15 December the bets
    # it does not doubt are `kept`, an NFL card's seats taken by the pick our record backs (`_record_seated`).
    assert "kept = [r for r in bets if r not in doubted]" in card
    assert "ordered = kept + doubted" in card


def test_the_record_behind_the_rule_is_in_its_words():
    assert GP.RECORD_OFF_LEGS["nba"][0] == ("reb_ast", "UNDER")
    for words in ("went 15-26 (37%, -1.51u on 41 picks", "hit 14 of 30 where we said", "hit 56.5% where we said 57.5%",
                  "hit 64.7% where we said 59.9% (320, +5.7%)", "Switch: QB_RECORD_OFF_LEGS=off"):
        assert words in SRC, words
    body = SRC[SRC.index("def off_parlays("):SRC.index("def scorer_legs(") if "def scorer_legs(" in SRC else None]
    assert body.index("if one_play_leg(sport, leg):") < body.index("if record_off_leg(sport, leg):") \
        < body.index("if sport not in OFF_PARLAY_SPORTS:")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
