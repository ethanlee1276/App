"""A bet on how many outs a starter gets has its number on the Live tab (29 December 2026).

The live box score was read for hits, total bases, home runs and strikeouts, never for outs. A pick on outs said
"tracking" with no number all game, and "final" with no result until the night's grading.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.livepicks import assemble_live_picks
from engine.mlb.livestats import current_pitchers, parse_live_stats


def _box(ids=(1,)):
    return {"teams": {"home": {"pitchers": list(ids), "players": {
        "ID1": {"person": {"fullName": "Ace Arm"},
                "stats": {"batting": {}, "pitching": {"strikeOuts": 5, "inningsPitched": "5.2", "battersFaced": 22}}},
        "ID2": {"person": {"fullName": "Late Man"},
                "stats": {"pitching": {"strikeOuts": 0, "inningsPitched": "0.1", "battersFaced": 1}}}}},
        "away": {"players": {}}}}


def _rows(line, side, state="live", ids=(1,)):
    game = {"home": "LAD", "away": "SF", "game_number": 1,
            "live": {"state": state, "period": "Top 6th", "home_score": 3, "away_score": 2,
                     "situation": {"inning": 6, "half": "Top", "outs": 2}}}
    bet = {"player": "Ace Arm", "market": "outs", "side": side, "line": line, "odds": -110, "stake_units": 0.5}
    rec = {"player": "Ace Arm", "market": "outs", "market_label": "Outs Recorded", "team": "LAD", "opponent": "SF",
           "game_number": 0}
    box = _box(ids)
    return assemble_live_picks([bet], [rec], [game], parse_live_stats(box), pitching=current_pitchers(box))[0]


def test_innings_are_read_as_outs():
    assert parse_live_stats(_box())["ace arm"]["outs"] == 17
    assert parse_live_stats(_box())["late man"]["outs"] == 1


def test_a_live_bet_on_outs_shows_its_number():
    r = _rows(17.5, "OVER")
    assert (r["current"], r["status"]) == (17.0, "tracking"), r
    assert _rows(16.5, "OVER")["status"] == "cleared"
    assert _rows(16.5, "UNDER")["status"] == "busted"


def test_a_starter_still_pitching_has_no_chance_and_one_who_left_is_decided():
    r = _rows(17.5, "UNDER")
    assert r["live_prob"] is None and r["still_in"] is True, r
    out = _rows(17.5, "UNDER", ids=(1, 2))
    assert out["live_prob"] == 1.0 and out["still_in"] is False, out
    assert _rows(17.5, "OVER", ids=(1, 2))["live_prob"] == 0.0
    assert (_rows(16.5, "OVER", ids=(1, 2))["live_prob"], _rows(16.5, "UNDER", ids=(1, 2))["live_prob"]) == (1.0, 0.0)


def test_a_man_who_has_not_taken_the_mound_is_not_out_of_the_game():
    """The bottom of the first is to come: the box score lists the other side's pitcher alone."""
    game = {"home": "LAD", "away": "SF", "game_number": 1,
            "live": {"state": "live", "period": "Top 1st", "home_score": 0, "away_score": 0,
                     "situation": {"inning": 1, "half": "Top", "outs": 1}}}
    box = {"teams": {"home": {"pitchers": [1], "players": {
        "ID1": {"person": {"fullName": "Home Arm"}, "stats": {"pitching": {"strikeOuts": 1, "inningsPitched": "0.1"}}}}},
        "away": {"pitchers": [], "players": {
            "ID9": {"person": {"fullName": "Ace Arm"}, "stats": {"pitching": {"strikeOuts": 0, "inningsPitched": "0.0"}}}}}}}
    for side in ("OVER", "UNDER"):
        bet = {"player": "Ace Arm", "market": "outs", "side": side, "line": 17.5, "odds": -110, "stake_units": 0.5}
        rec = {"player": "Ace Arm", "market": "outs", "market_label": "Outs Recorded", "team": "SF", "opponent": "LAD", "game_number": 0}
        r = assemble_live_picks([bet], [rec], [game], parse_live_stats(box), pitching=current_pitchers(box))[0]
        assert (r["status"], r["live_prob"]) == ("tracking", None), r
    assert _rows(17.0, "OVER", ids=(1, 2))["live_prob"] is None, "a push is not a loss"


def test_a_final_says_won_or_lost_at_once():
    assert _rows(17.5, "UNDER", "final", (1, 2))["status"] == "won_pending"
    assert _rows(17.5, "OVER", "final", (1, 2))["status"] == "lost_pending"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
