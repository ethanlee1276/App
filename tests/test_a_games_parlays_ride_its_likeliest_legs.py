"""A game's parlays ride its likeliest legs, and none our own board argues with (28 December 2026).

The owner: "we've collected enough data to where we can start learning from our own mistakes and figure out what works,
what doesn't, what we can filter in, filter out". Two of the rules that came of it (engine/parlayplan ``likeliest`` and
``no_argued``; engine/gameparlays.likeliest_first, argued_legs):

  * the report's card gives its seats by more than chance, and the parlays took them in that order. A game's first
    two-leg parlay is now the likeliest one its own legs make, and its first three-leg one too;
  * a leg our own Edge pick bets against, or that is one of the matchup shelf's picks at that number, rides no parlay
    (409 parlays carried one, and lost 108 units);
  * a parlay already posted stays exactly as posted, and with a rule off everything is as it was.

    python3 tests/test_a_games_parlays_ride_its_likeliest_legs.py
"""
from __future__ import annotations

import itertools
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP, parlayplan as PP  # noqa: E402

ALL_OFF = {env: "off" for env, _d, _w in PP.RULES.values()}


class _Env:
    """The switches as given, every other rule off, put back after."""

    def __init__(self, **kw):
        self.kw = dict(ALL_OFF, **kw)

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in self.kw}
        os.environ.update(self.kw)

    def __exit__(self, *_a):
        for k, v in self.was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _fix(name="test_the_parlays_are_made_of_the_reports_picks"):
    return __import__(name)


def _report(picks=None, change=None, sport="nfl", **env):
    """The shared fixture's game, its parlays built from its report's picks."""
    F = _fix()
    with _Env(**env):
        b = F.EG.board()
        if change:
            change(b)
        b["game_parlays"] = GP.build(b, sport)
        return b, GP.from_report(b, sport, F.GAME, F.PICKS if picks is None else picks)


def _names(t):
    return sorted(l["player"] for l in t["legs"])


def _on(x, key=("threes", "twos")):
    return {GP._pick_key(l) for k in key for t in x[k] for l in t["legs"]}


def test_a_games_first_parlays_are_the_likeliest_its_legs_make():
    b, was = _report()
    _b, now = _report(QB_LIKELIEST_LEGS="on", QB_FEWER_PARLAYS="on")
    assert (len(now["twos"]), len(now["threes"])) == (1, 1), (now.get("twos_note"), now.get("threes_note"))
    # Every leg is one the game's full set rode, each at the chance the board gave it.
    assert _on(now) <= _on(was)
    legs = {GP._leg_id(l): l for l in GP._board_legs(b, "nfl") if GP._pick_key(l) in _on(was)}
    for key, size in (("twos", 2), ("threes", 3)):
        every = [t for t in (GP.ticket("nfl", list(c), _fix().GAME) for c in itertools.combinations(legs.values(), size)) if t]
        best = max(float(t["joint"]) for t in every)
        got = now[key][0]
        # The likeliest there is, or a ticket with both clubs on it that is within the both-sides bar of it.
        assert float(got["joint"]) >= best - GP.SIDE_EDGE - 1e-9, (key, got["joint"], best)
        if float(got["joint"]) < best - 1e-9:
            assert len({l["team"] for l in got["legs"]}) == 2
        assert got.get("backups") is not None and all("p" in l for l in got["legs"])


def test_the_likeliest_legs_come_from_past_the_cards_first_seats():
    """Two picks and the board's own: the first two-leg parlay takes a likelier leg the report did not list, and the
    card says whose it is."""
    F = _fix()
    low = [F._pick("Rachaad White", "rush_yds", "OVER", 29.5, team="WAS"), F._pick("Cam Skattebo", "rush_att", "OVER", 11.5)]
    _b, was = _report(low, QB_FEWER_PARLAYS="on")
    _b, now = _report(low, QB_LIKELIEST_LEGS="on", QB_FEWER_PARLAYS="on")
    assert _names(was["twos"][0]) == ["Cam Skattebo", "Rachaad White"]
    assert float(now["twos"][0]["joint"]) > float(was["twos"][0]["joint"]) + 0.03, _names(now["twos"][0])
    outside = [l for l in now["twos"][0]["legs"] if GP._pick_key(l) not in {GP._pick_key(p) for p in low}]
    assert outside and now["twos"][0]["filled"] and any("this report's picks: " in c for c in now["twos"][0]["caveats"])
    assert now["twos_filled"] == 1


def test_a_posted_parlay_is_not_traded_for_a_likelier_one():
    F = _fix()
    low = [F._pick("Rachaad White", "rush_yds", "OVER", 29.5, team="WAS"), F._pick("Cam Skattebo", "rush_att", "OVER", 11.5)]
    b, was = _report(low, QB_FEWER_PARLAYS="on")
    mine = {"_tickets": {k: list(was[k]) for k in GP.LOCK_KINDS if was.get(k)},
            **{k: [GP.ident(t) for t in was[k]] for k in GP.LOCK_KINDS if was.get(k)}}
    _b, now = _report(low, QB_LIKELIEST_LEGS="on", QB_FEWER_PARLAYS="on")
    with _Env(QB_LIKELIEST_LEGS="on", QB_FEWER_PARLAYS="on"):
        assert GP.hold_posted(now, mine, sport="nfl")
    assert [GP.ident(t) for t in now["twos"]] == [GP.ident(t) for t in was["twos"]]


def _argue(b):
    """Our own Edge pick on the other side of Nabers's catches, and Isaiah Likely's on the matchup shelf."""
    b["recommendations"] = [{"player": "Malik Nabers", "team": "NYG", "market": "receptions", "side": "Under", "line": 5.5,
                             "recommended": True, "has_market": True, "odds": 120, "book": "FanDuel", "hit_prob": 0.5},
                            {"player": "Jayden Daniels", "team": "WAS", "market": "rush_yds", "side": "Under", "line": 24.5,
                             "recommended": False, "has_market": True, "odds": 150, "book": "FanDuel", "hit_prob": 0.3}]
    b["matchup_picks"] = [{"game": "WAS@NYG", "td": [], "props": [
        {"player": "Isaiah Likely", "team": "NYG", "market": "receptions", "side": "Over", "line": 3.5},
        {"player": "Chig Okonkwo", "team": "WAS", "market": "receptions", "side": "Over", "line": 3.5}]}]


def test_a_leg_our_own_board_argues_with_rides_no_parlay():
    who = lambda x: {k[0] for k in _on(x)}  # noqa: E731
    _b, was = _report(change=_argue)
    assert {"maliknabers", "isaiahlikely"} <= who(was), who(was)
    b, now = _report(change=_argue, QB_NO_ARGUED_LEGS="on")
    assert not {"maliknabers", "isaiahlikely"} & who(now), who(now)
    # A side the Edge list only looked at, and a matchup pick at another number, argue with nothing.
    assert {"jaydendaniels", "chigokonkwo"} <= who(now), who(now)
    with _Env(QB_NO_ARGUED_LEGS="on"):
        got = GP.argued_legs(b)
        legs = {l["player"]: GP.argued_leg(l, got) for l in GP._board_legs(_fix().EG.board(), "nfl")}
    assert legs["Malik Nabers"] == "edge" and legs["Isaiah Likely"] == "shelf" and not legs["Chig Okonkwo"]


def test_with_the_rules_off_the_board_is_as_it_was():
    with _Env():
        assert GP.argued_legs({"recommendations": [{"recommended": True, "player": "A", "side": "Over"}]}) == {}
    _b, x = _report()
    assert (len(x["threes"]), len(x["twos"])) == (3, 3)


def test_college_basketballs_two_leg_parlay_stays_as_it_was_chosen():
    assert GP.LIKELIEST_TWO_OFF == ("cbb",)
    leg = lambda who, p, team: {"player": who, "team": team, "market": "pts", "side": "OVER", "line": 9.5, "odds": -150,  # noqa: E731
                                "book": "DraftKings", "p": p, "pool": "likely"}
    legs = [leg("A", .70, "X"), leg("B", .69, "Y"), leg("C", .62, "X"), leg("D", .61, "Y")]
    game = {"home": "X", "away": "Y"}
    for sport, want in (("cbb", ["C", "D"]), ("nba", ["A", "B"])):
        two = GP.ticket(sport, [legs[2], legs[3]], game)
        other = GP.ticket(sport, [legs[0], legs[1]], game)
        assert two and other and other["joint"] > two["joint"]
        made2 = {"twos": [two, other]}
        with _Env(QB_FEWER_PARLAYS="on"):
            GP.likeliest_first(sport, game, {"threes": []}, made2, legs, {GP._leg_id(l) for l in legs})
        assert [_names(t) for t in made2["twos"]] == [want], (sport, [_names(t) for t in made2["twos"]])


def test_a_man_at_two_numbers_does_not_make_the_same_parlay_twice():
    """Over 15.5 and over 16.5 of one man, each beside the same second man, are one bet to the lists: with the switch on
    the game's second place goes to a different parlay, and the count stays."""
    leg = lambda who, p, team, line=9.5: {"player": who, "team": team, "market": "pts", "side": "OVER", "line": line,  # noqa: E731
                                          "odds": -150, "book": "DraftKings", "p": p, "pool": "likely"}
    legs = [leg("A", .70, "X", 15.5), leg("A", .69, "X", 16.5), leg("B", .68, "Y"), leg("C", .60, "X"), leg("D", .60, "Y")]
    game = {"home": "X", "away": "Y"}
    full = [GP.ticket("nfl", [legs[a], legs[b]], game) for a, b in ((0, 2), (1, 4), (3, 4))]
    assert all(full)
    for word, repeats in (("off", True), ("on", False)):
        made2 = {"twos": [dict(t) for t in full]}
        with _Env(QB_SAME_PARLAY_ONCE=word):
            GP.likeliest_first("nfl", game, {"threes": []}, made2, legs, {GP._leg_id(l) for l in legs})
        ids = [GP.ident(t) for t in made2["twos"]]
        assert len(ids) == 3, (word, [_names(t) for t in made2["twos"]])
        assert (len(set(ids)) < 3) is repeats, (word, [_names(t) for t in made2["twos"]])
        assert _names(made2["twos"][0]) == ["A", "B"], "the likeliest leads either way"
    assert PP.RULES["same_once"][:2] == ("QB_SAME_PARLAY_ONCE", True), "the owner's \"always 3\": one shown twice is not two"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
