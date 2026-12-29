"""The chooser's rule that a receiver needs his side behind can be turned off, and is on until the owner says (29 December
2026; engine/gameparlays.script_need, engine/parlayplan "catch_any", QB_CATCH_ANY_SCRIPT).

Which three parlays a game posts is chosen by a rule of thumb about who each leg needs ahead. One line of it is wrong: "teams
throw when behind", so a catch needs his side chasing. Ten NFL seasons say receivers of a side beaten by 15 or more pass
their usual yards in 31% of games, 40% in all. Rebuilt without it, 36 of 162 football games would have posted other parlays
(+29.0 units, its error 18), which is a change to which tickets post: built, off, and the owner's to say. What these hold:

  * with the switch unset nothing moves: the rule reads as it did, word for word;
  * with it on a catch leans nowhere, over or under, and no other bet's lean moves;
  * then two sides' receivers do not pull against each other, and a real night's parlays are made without that note;
  * a game with no catch on it posts the same parlays either way.

    python3 tests/test_a_catch_is_not_taken_to_need_his_side_behind.py
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gameparlays as GP                                            # noqa: E402
from engine import parlayplan as PP                                             # noqa: E402

SWITCH = "QB_CATCH_ANY_SCRIPT"
GAME = {"home": "DET", "away": "GB", "spread": -2.5, "total": 47.5}
CATCHES = ("receptions", "rec_yds", "targets")
REST = ("rush_yds", "rush_att", "rush_rec_yds", "pass_yds", "pass_att", "pass_cmp", "anytime_td")


class _set:
    """The switch set to ``word`` for a while ("" is unset), then as it was."""
    def __init__(self, word):
        self.word = word

    def __enter__(self):
        self.was = os.environ.pop(SWITCH, None)
        if self.word:
            os.environ[SWITCH] = self.word

    def __exit__(self, *_):
        os.environ.pop(SWITCH, None)
        if self.was is not None:
            os.environ[SWITCH] = self.was


def _need(market, side, team, word=""):
    with _set(word):
        return GP.script_need({"player": "A Man", "market": market, "side": side, "team": team, "line": 4.5}, GAME)


def _leg(player, team, market, line, p=.66, side="OVER", odds=-180):
    return {"player": player, "team": team, "opponent": "DET" if team == "GB" else "GB", "home": "DET", "away": "GB",
            "market": market, "side": side, "line": line, "p": p, "odds": odds, "book": "draftkings", "pool": "edge"}


def _made(legs, word):
    """(the three-leg parlays, the two-leg ones) a game makes of these legs."""
    with _set(word):
        return [[(sorted(l["player"] for l in t["legs"]), t["need_margin"], list(t["caveats"])) for t in GP.tickets_of(
            "nfl", GAME, copy.deepcopy(legs), picks={GP._leg_id(l) for l in legs}, size=n)[k]] for n, k in ((3, "threes"), (2, "twos"))]


def test_unset_the_rule_reads_as_it_did():
    with _set(""):
        assert PP.on("catch_any") is False and PP.RULES["catch_any"][:2] == (SWITCH, False), "the owner's to say"
        assert not any("catch" in w for w in PP.in_force())
    for m in CATCHES:
        assert _need(m, "OVER", "DET") == {"margin": -1, "points": 0, "why_points": "",
                                           "why_margin": "DET chasing or trading scores — teams throw when behind"}, m
        assert _need(m, "UNDER", "GB") == {"margin": -1, "points": 0, "why_points": "",
                                           "why_margin": "GB ahead — a leading team throws less late"}, m


def test_on_a_catch_leans_nowhere_and_nothing_else_moves():
    for m in CATCHES:
        for side in ("OVER", "UNDER"):
            for team in ("DET", "GB"):
                assert _need(m, side, team, "on") == {"margin": 0, "points": 0, "why_margin": "", "why_points": ""}, (m, side)
    for m in REST:
        for side in ("OVER", "UNDER"):
            for team in ("DET", "GB"):
                was = _need(m, side, team)
                assert _need(m, side, team, "on") == was and (was["margin"] or was["points"]), (m, side, was)


def test_two_sides_receivers_do_not_pull_against_each_other():
    a, b = _leg("Sam LaPorta", "DET", "receptions", 3.5), _leg("Tucker Kraft", "GB", "receptions", 3.5)
    with _set(""):
        fits, _rho, _why, said = GP.pair_link("nfl", a, b, GAME)
        assert fits and GP.PULL_APART in said
    with _set("on"):
        fits, _rho, _why, said = GP.pair_link("nfl", a, b, GAME)
        assert fits and said == "", said
        # A back's yards still want his side ahead: two sides' backs do pull apart.
        back = GP.pair_link("nfl", _leg("Jahmyr Gibbs", "DET", "rush_yds", 60.5), _leg("Josh Jacobs", "GB", "rush_yds", 60.5), GAME)
        assert GP.PULL_APART in back[3], back


def test_a_night_of_catches_is_made_without_the_note():
    legs = [_leg("Sam LaPorta", "DET", "receptions", 3.5, .70), _leg("Amon-Ra St. Brown", "DET", "rec_yds", 60.5, .68),
            _leg("Tucker Kraft", "GB", "receptions", 3.5, .69), _leg("Romeo Doubs", "GB", "rec_yds", 40.5, .67)]
    was, now = _made(legs, ""), _made(legs, "on")
    assert all(len(x) >= 2 for x in was + now), (was, now)
    assert any(m for made in was for _men, m, _c in made) and not any(m for made in now for _men, m, _c in made)
    assert any(GP.PULL_APART in " ".join(c) for made in was for _men, _m, c in made)
    assert not any(GP.PULL_APART in " ".join(c) or GP.APART_NOTE in c for made in now for _men, _m, c in made), now
    # The two likeliest legs are on two sides: with the rule they were kept apart from the likeliest pair's place.
    assert now[1][0][0] == ["Sam LaPorta", "Tucker Kraft"], now[1]


def test_a_game_with_no_catch_posts_the_same():
    legs = [_leg("Jahmyr Gibbs", "DET", "rush_yds", 60.5, .70), _leg("Jared Goff", "DET", "pass_yds", 220.5, .66),
            _leg("Josh Jacobs", "GB", "rush_att", 13.5, .68), _leg("Jordan Love", "GB", "pass_yds", 210.5, .65)]
    assert _made(legs, "") == _made(legs, "on") and _made(legs, "")[1]


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
