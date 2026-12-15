"""Hockey's shots on goal we put at 70% or more ride no ticket, SGPX included (engine/gameparlays.RECORD_OFF_BANDS,
engine/sgpx.legs_of; 15 December 2026).

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning and returning positive
roi". The box's own loss-pattern finder (the public record's loss_patterns, 15 December, 88,573 graded rows): hockey's
shots on goal we put at 70% or more, 435 of them, hit 61.1% where we said 71.9% (z -5.0), at -235 to -250 where a bet
needs about 70%; taken whole hockey's shots hit what we say (821 of 1,298 on Most Likely). SGPX takes the games'
posted legs likeliest first, so its hockey tickets took these first: their shots legs graded 13 of 48 where we said
about 70%. These hold:

  * a hockey shots leg at 70% or more, either side, a ticket's ``p`` or a board row's ``model_prob``, is kept off every
    ticket (`off_parlays` names it "record_off") and goes behind on a report's card; one under 70% rides and keeps its
    seat, as do hockey's points and assists at any chance and every football market;
  * the board keeps the single;
  * SGPX takes no such leg, from a game's ticket posted before the rule included;
  * QB_RECORD_OFF_LEGS=off puts it back with the rest.

Run directly: `python3 tests/test_hockeys_likeliest_shots_ride_no_ticket.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP          # noqa: E402
from engine import gamereport as GR           # noqa: E402
from engine import sgpx as SG                 # noqa: E402

SRC = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")


def _leg(player, market, side, p, line=1.5):
    return {"player": player, "team": "TOR", "market": market, "side": side, "line": line, "odds": -240, "p": p}


def _row(player, market, side, p, team="HOM", opp="AWY"):
    return {"player": player, "team": team, "opponent": opp, "home": team, "away": opp, "position": "F",
            "market": market, "market_label": market, "side": side, "line": 1.5, "odds": -240, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def test_the_band_is_hockey_shots_at_seventy_and_up():
    assert GP.RECORD_OFF_BANDS == {"nhl": (("sog", 0.70),)}
    for p in (0.70, 0.7, 0.72, 0.81):
        leg = _leg("Hot Shooter", "sog", "OVER", p)
        assert GP.record_off_leg("nhl", leg) and GP.off_parlays("nhl", leg) == "record_off", p
    assert GP.record_off_leg("nhl", _leg("Quiet Night", "sog", "UNDER", 0.71)), "either side"
    assert GP.record_off_leg("nhl", {"market": "sog", "side": "Over", "model_prob": 0.74}), "a board row's chance"
    for p in (0.6999, 0.65, 0.5):
        assert not GP.record_off_leg("nhl", _leg("Volume Shooter", "sog", "OVER", p)), p
        assert GP.off_parlays("nhl", _leg("Volume Shooter", "sog", "OVER", p)) == "", p
    assert not GP.record_off_leg("nhl", {"market": "sog", "side": "OVER"}), "no chance read: no band"
    assert not GP.record_off_leg("nhl", {"market": "sog", "side": "OVER", "p": "n/a"})
    # Hockey's other markets at any chance, and the football markets the finder named at 70%+, ride as before.
    for m, s in (("points", "UNDER"), ("assists", "UNDER"), ("assists", "OVER"), ("saves", "OVER")):
        assert not GP.record_off_leg("nhl", _leg("Two Way", m, s, 0.78)), (m, s)
    for sp, m in (("nfl", "receptions"), ("nfl", "pass_yds"), ("cfb", "rec_yds"), ("nba", "reb"), ("cbb", "reb")):
        assert not GP.record_off_leg(sp, _leg("Sure Thing", m, "OVER", 0.80)), (sp, m)
    words = GP.OFF_PARLAY_WORDS["record_off"]
    assert "hockey shots on goal we put at 70% or more" in words, words
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert not GP.record_off_leg("nhl", _leg("Hot Shooter", "sog", "OVER", 0.75))
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_the_board_keeps_them_and_no_ticket_takes_them():
    game = {"home": "HOM", "away": "AWY", "date": "2099-11-12", "kickoff": "19:30"}
    rows = [_row("Hot Shooter", "sog", "Over", 0.72), _row("Volume Shooter", "sog", "Over", 0.66),
            _row("Two Way", "points", "Under", 0.74), _row("Setter", "assists", "Under", 0.68)]
    board = {"date": "2099-11-12", "games": [game], "most_likely": rows, "recommendations": []}
    legs = {l["player"] for l in GP.legs_for(board, "nhl")}
    assert legs == {"Volume Shooter", "Two Way", "Setter"}, legs
    assert len(board["most_likely"]) == 4, "nothing is taken off the board"


def test_on_a_reports_card_it_goes_behind_the_others():
    assert GR._card_doubted("nhl", _row("Hot Shooter", "sog", "Over", 0.72))
    assert not GR._card_doubted("nhl", _row("Volume Shooter", "sog", "Over", 0.66)), "under 70% keeps its seat"
    assert not GR._card_doubted("nhl", _row("Two Way", "points", "Under", 0.74))


def test_sgpx_takes_none_from_a_ticket_posted_before_the_rule():
    hot, cool = _leg("Hot Shooter", "sog", "OVER", 0.72), _leg("Volume Shooter", "sog", "OVER", 0.66)
    under, assists = _leg("Two Way", "points", "UNDER", 0.74, line=0.5), _leg("Setter", "assists", "UNDER", 0.68, 0.5)
    x = {"home": "TOR", "away": "MTL", "game": "MTL@TOR",
         "threes": [{"legs": [hot, under, assists]}], "twos": [{"legs": [hot, cool]}]}
    got = [l["player"] for l in SG.legs_of(x, "props", "nhl")]
    assert got == ["Two Way", "Setter", "Volume Shooter"], got
    # Football's likeliest legs ride SGPX as before (its SGPX legs at those chances hit).
    nfl = {"home": "KC", "away": "BUF", "game": "BUF@KC",
           "threes": [{"legs": [dict(_leg("Sure Hands", "receptions", "OVER", 0.80), team="KC"),
                                dict(_leg("Big Arm", "pass_yds", "OVER", 0.78, line=219.5), team="BUF")]}]}
    assert [l["player"] for l in SG.legs_of(nfl, "props", "nfl")] == ["Sure Hands", "Big Arm"]
    os.environ["QB_RECORD_OFF_LEGS"] = "off"
    try:
        assert "Hot Shooter" in [l["player"] for l in SG.legs_of(x, "props", "nhl")], "the switch puts it back"
    finally:
        os.environ.pop("QB_RECORD_OFF_LEGS", None)


def test_the_record_behind_it_is_in_its_words():
    for words in ("we wanna make sure the game", "435 of them", "hit 61.1% where we said 71.9% (z -5.0)",
                  "821 of 1,298, 63.3%", "396 of 613, 64.6% where we said 65.7%", "13 of 48 since 8 December",
                  "146\n#: of 229 (63.8%) where we said 70.5%", "-6.59u over 107 tickets", "12 of 12"):
        assert words in SRC, words


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
