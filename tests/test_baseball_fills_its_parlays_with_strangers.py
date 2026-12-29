"""A baseball game short of its three parlays may pair one hitter's over with another's under (29 December 2026;
engine/mlb/unrelated). Two hitters' nights are as good as unrelated (0.002 across teams, 0.04 for teammates, 262,386
games), so the rule that parts them only left games short. Off until the owner says yes.

    python3 tests/test_baseball_fills_its_parlays_with_strangers.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as G                                 # noqa: E402

ENV = "QB_MLB_MIXED_BATS"
GAME = {"home": "MIN", "away": "PHI", "date": "2027-04-20"}


def _leg(player, team, market, side, line, p, odds=-140):
    return {"player": player, "team": team, "opponent": "PHI" if team == "MIN" else "MIN", "home": "MIN", "away": "PHI",
            "market": market, "side": side, "line": line, "p": p, "odds": odds, "book": "FanDuel", "source": "likely"}


# Two hitters' overs and three hitters' unders: today no trio of these is allowed but the three unders.
LEGS = [_leg("A", "MIN", "hits", "OVER", .5, .66), _leg("B", "PHI", "hits", "OVER", .5, .64),
        _leg("C", "MIN", "total_bases", "UNDER", 1.5, .66), _leg("D", "PHI", "total_bases", "UNDER", 1.5, .65),
        _leg("E", "PHI", "total_bases", "UNDER", 1.5, .62)]


def _made(sport="mlb", size=3, on="on", legs=LEGS):
    was = os.environ.get(ENV)
    os.environ[ENV] = on
    try:
        return G.tickets_of(sport, GAME, [dict(l) for l in legs], size=size)["threes" if size == 3 else "twos"]
    finally:
        os.environ.pop(ENV) if was is None else os.environ.__setitem__(ENV, was)


def test_a_short_game_gets_its_three():
    off, on = _made(on="off"), _made()
    assert len(off) < 3 and len(on) == 3, (len(off), len(on))
    # …and what it had is what it keeps.
    assert [G.ident(t) for t in off] == [G.ident(t) for t in on][:len(off)]
    added = on[len(off):]
    assert all(t["fill"] == "mixed" and t["filled"] for t in added), added
    for t in added:
        assert "stands on its own" in t["script"] and "almost nothing to do" in " ".join(t["caveats"]), t
        product = 1.0
        for l in t["legs"]:
            product *= l["p"]
        assert abs(t["joint"] - product) < .02, "strangers: the ticket's chance is the legs' multiplied"


def test_off_is_off_and_no_other_league_is_touched():
    assert "QB_MLB_MIXED_BATS" not in os.environ
    from engine.mlb import unrelated as U
    assert not U.on("mlb") and "mixed" in G.FILL_KINDS
    hoops = [dict(l, market={"hits": "pts", "total_bases": "reb"}[l["market"]]) for l in LEGS]
    assert [G.ident(t) for t in _made("nba", legs=hoops)] == [G.ident(t) for t in _made("nba", on="off", legs=hoops)]


def test_no_more_than_three_and_each_one_named():
    """More unrelated pairs and trios than a game has places for, some from the fill's lower shelf: three parlays, never
    more, and each one this step added is filed as its kind."""
    from engine.mlb import unrelated as U
    f = _leg("F", "MIN", "total_bases", "UNDER", 1.5, .62)
    cards = ((2, "twos", [LEGS[0], LEGS[2]], [LEGS[1], LEGS[3]]), (3, "threes", LEGS, [f]))
    was = os.environ.get(ENV)
    os.environ[ENV] = "on"
    try:
        assert U.on("mlb") and not U.on("nba") and not U.on("nhl"), "baseball alone"
        for size, key, main, last in cards:
            got = G.tickets_of("mlb", GAME, [dict(l) for l in main], size=size, extra=[], last=[dict(l) for l in last])[key]
            both = [t for t in got if U.mixed(t, GAME)]
            assert len(got) == 3 and both, (size, len(got))
            assert all(t["fill"] == "mixed" for t in both), [t.get("fill") for t in got]
        pairs = U.memo(LEGS, GAME)
        assert pairs and all(v[:2] == (True, 0.0) for v in pairs.values()), "strangers carry no link"
    finally:
        os.environ.pop(ENV) if was is None else os.environ.__setitem__(ENV, was)


def test_only_strangers_pair():
    from engine.mlb.unrelated import strangers
    k = _leg("Ace", "MIN", "strikeouts", "OVER", 5.5, .6)
    assert strangers(LEGS[0], LEGS[2]) and strangers(LEGS[0], LEGS[3])
    assert strangers(k, LEGS[0]), "a starter's strikeouts and his own side's hitter"
    assert not strangers(k, LEGS[1]), "his strikeouts and the men he is throwing to are not strangers"
    assert not strangers(LEGS[0], dict(LEGS[0], market="total_bases", side="UNDER")), "one man is no stranger to himself"


def test_the_record_can_name_the_kind():
    assert (ROOT / "web/js/record.js").read_text(encoding="utf-8").count('mixed: "unrelated picks, to make three"') == 2


def test_the_note_is_true_of_the_ticket_it_is_on():
    """A starter's strikeouts beside his own side's hitters is a mixed ticket with no hitter's under on it."""
    legs = [dict(_leg("Ace", "MIN", "strikeouts", "OVER", 5.5, .62)), LEGS[0]]
    on = _made(size=2, legs=legs)
    assert len(on) == 1 and not _made(size=2, on="off", legs=legs), on
    note = " ".join(on[0]["caveats"])
    assert "A starter's strikeouts beside his own team's hitters" in note and "One hitter over" not in note, note
    note = " ".join(_made()[-1]["caveats"])
    assert "One hitter over and one under" in note and "strikeouts" not in note, note


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"\n{n} tests passed.")
