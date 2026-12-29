"""Every league can have its own second look, asked in one place (engine/secondlooks, 29 December 2026).

The NBA's bets have been read a second time, from the box scores alone, since 28 December. The owner, the day after: "NBA,
college football, NHL, MLB, they all need to be focused on more ... invent more things". What these hold:

  * the NBA's look answers as it did when it was asked by name;
  * a league without one refuses nothing, and one league's look never answers for another;
  * a league that gets one needs its own file and nothing else: a leg it refuses rides no parlay, and switched off it is as
    if it were not there;
  * a file that is there and does not load is a fault, not a league without a look.

    python3 tests/test_every_league_can_have_its_own_second_look.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP                             # noqa: E402
from engine import secondlooks as L                              # noqa: E402
from engine.nba import secondlook as NBA                         # noqa: E402

TABLE = {"men": {"star man": {"team": "BOS", "min": 34.0, "reb": [9.0, 9.2]},
                 "role man": {"team": "BOS", "min": 20.0, "reb": [2.0, 2.1]}}}


def _bet(who, market, side, line, odds):
    return {"player": who, "market": market, "side": side, "line": line, "odds": odds}


def _board(sport, look=None):
    market = "reb" if sport == "nba" else "assists"

    def ml(who, line, p, odds):
        return {"player": who, "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "position": "",
                "market": market, "market_label": market, "side": "Over", "line": line, "odds": odds, "book": "DraftKings",
                "model_prob": p, "implied_prob": p, "game_date": "2099-12-19", "reasons": ["x"]}
    return {"sport": sport, "date": "2099-12-19", "games": [{"home": "BOS", "away": "NYK", "date": "2099-12-19"}],
            "most_likely": [ml("Star Man", 5.5 if sport == "nba" else 0.5, .68, -200),
                            ml("Role Man", 3.5 if sport == "nba" else 0.5, .66, -170)],
            **({L.KEY: look} if look else {})}


def _hockey(on=True):
    """A made-up hockey look: it backs the star's assist and nobody else's."""
    m = types.ModuleType(L.MODULES["nhl"])
    m.on = lambda: on
    m.votes = lambda table, bet: 2 if bet["player"] == "Star Man" else 0
    m.refuses = lambda table, bet: m.votes(table, bet) == 0
    return m


def _riders(board, sport):
    return sorted(l["player"] for l in GP.legs_for(board, sport))


def _with(name, module, fn):
    was = sys.modules.get(name)
    sys.modules[name] = module
    try:
        return fn()
    finally:
        sys.modules.pop(name) if was is None else sys.modules.__setitem__(name, was)


def test_the_nbas_look_answers_as_it_did_when_asked_by_name():
    board = _board("nba", dict(TABLE))
    look = GP.second_look(board, "nba")
    assert look is board[L.KEY] and look["sport"] == "nba"
    bets = [_bet(w, "reb", s, n, o) for w in ("Star Man", "Role Man", "Nobody") for s in ("OVER", "UNDER")
            for n in (1.5, 5.5, 9.5) for o in (-250, -110, 180)]
    said = [(L.votes(look, b), L.refuses(look, b), GP.look_refuses(look, b)) for b in bets]
    assert said == [(NBA.votes(TABLE, b), NBA.refuses(TABLE, b), NBA.refuses(TABLE, b)) for b in bets]
    assert {v for v, _r, _g in said} >= {0, 2, None}, "the bets say something"
    assert _riders(_board("nba"), "nba") == ["Role Man", "Star Man"] and _riders(board, "nba") == ["Star Man"]
    was = os.environ.get(NBA.ENV)
    os.environ[NBA.ENV] = "off"
    try:
        assert GP.second_look(board, "nba") is None and _riders(board, "nba") == ["Role Man", "Star Man"]
    finally:
        os.environ.pop(NBA.ENV) if was is None else os.environ.__setitem__(NBA.ENV, was)


def test_a_league_without_one_refuses_nothing_and_one_league_never_answers_for_another():
    assert L.module("ufc") is None and L.module("") is None and L.module(None) is None
    for sport in ("ufc", "wnba"):
        assert L.tonight({L.KEY: dict(TABLE)}, sport) is None, sport
    assert L.tonight(None, "nba") is None and L.tonight({}, "nba") is None and L.tonight({L.KEY: {"men": {}}}, "nba") is None
    assert L.votes(None, _bet("Star Man", "reb", "OVER", 5.5, -170)) is None
    assert L.refuses(None, _bet("Role Man", "reb", "OVER", 3.5, -170)) is False
    # A board that carries the NBA's look answers for the NBA alone, whichever league asks first.
    assert _with(L.MODULES["nhl"], _hockey(), lambda: L.tonight({L.KEY: dict(TABLE, sport="nba")}, "nhl")) is None


def test_a_league_that_gets_one_needs_its_own_file_and_nothing_else():
    look = {"men": {"star man": {}, "role man": {}}}
    board = _board("nhl", look)
    name = L.MODULES["nhl"]
    assert _with(name, _hockey(), lambda: _riders(board, "nhl")) == ["Star Man"]
    assert look["sport"] == "nhl"
    assert _with(name, _hockey(False), lambda: _riders(board, "nhl")) == ["Role Man", "Star Man"], "switched off"
    assert _with(name, _hockey(), lambda: _riders(_board("nhl"), "nhl")) == ["Role Man", "Star Man"], "none made tonight"
    why = _with(name, _hockey(), lambda: GP._picks_census(board, "nhl", board["games"][0],
                                                          [_bet("Role Man", "assists", "OVER", .5, -170)]))
    assert why == {"not_backed": 1}, why


def test_a_file_that_does_not_load_is_a_fault():
    was = dict(L.MODULES)
    folder = Path(tempfile.mkdtemp())
    (folder / "qb_broken_look.py").write_text("import qb_no_such_module\n")
    sys.path.insert(0, str(folder))
    try:
        L.MODULES["nhl"] = "qb_no_look_at_all"
        assert L.module("nhl") is None, "no file, no look"
        L.MODULES["nhl"] = "qb_broken_look"
        try:
            L.module("nhl")
        except ModuleNotFoundError as exc:
            assert exc.name == "qb_no_such_module"
        else:
            raise AssertionError("a broken look read as a league without one")
    finally:
        sys.path.remove(str(folder))
        L.MODULES.clear()
        L.MODULES.update(was)


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"\n{len(fns)} tests passed.")
