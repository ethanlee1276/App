"""A back's carries follow a jump in the back's snap share (engine/snapfall CARRIES, step AJM, 29 November 2026).

Ethan, 29 November: "ok keep going and work harder and do more ideas like i was saying". engine/roletrend (step AJD)
held Most Likely carries picks against a back's snap move, but the number never moved, so every other list kept
making them: this season's carries unders after a rise of 15 points went 5-16. Measured (snapfallfit.py, 2017-2026,
against the average game): a rise of 15 points or more 1.127 of the average game's carries, more in all ten seasons.
A fall of 10 or more ran 0.923 and fewer in all ten, but its 2025 fold came out worse, so it moves no number (the
Most Likely board's hold, engine/roletrend, answers it). What these hold:

  * the build stamps backs' moves beside receivers', and counts both;
  * a back's carries take ×1.04 after a rise past 15 points, nothing after a smaller rise or any fall, no other
    market (rushing yards and a back's catches showed nothing), no other position, never a first game back after two
    or more missed games (engine/firstback's), never another league, never with QB_SNAP_FALL off;
  * the projection prices it in the lineup step and the card says so, in words that name no one's pronoun;
  * the fit reads the same sizes, and the fit map says where it lands.

    python3 tests/test_a_backs_carries_follow_the_snap_move.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import snapfall as SF  # noqa: E402
from engine.models import (DefenseProfile, Game, GameLog, Prop, SportsbookLine, Team, Weather,  # noqa: E402
                           RECEPTIONS, RUSH_YDS)


def _snaps(shares, who="Joe Mixon", team="HOU", pos="RB"):
    return [{"game_type": "REG", "week": w, "team": team, "position": pos, "player": who, "offense_pct": s}
            for w, s in shares]


def _prop(player="Joe Mixon", pos="RB", market="rush_att", value=16.0):
    return Prop(player=player, team="HOU", opponent="TEN", position=pos, market=market,
                logs=[GameLog(w, "x", value) for w in (5, 4, 3, 2, 1)], career_avg=value, vs_opponent_avg=None,
                lines=[SportsbookLine("book", value - 0.5, -110, -110)], usage_role="rb1")


def _game(last, before=0.60, pos="RB", who="Joe Mixon"):
    g = Game(home="HOU", away="TEN", weather=Weather())
    SF.stamp([g], _snaps([(1, before), (2, before), (3, before), (4, before), (5, last)], who=who, pos=pos), 6)
    return g


def _switch(value):
    was = os.environ.get(SF.HOLD_ENV)
    if value is None:
        os.environ.pop(SF.HOLD_ENV, None)
    else:
        os.environ[SF.HOLD_ENV] = value
    return was


def test_the_size_is_the_one_that_passed():
    assert SF.CARRIES == {"rise": (0.15, 1.04)} and SF.CARRIES_FALL_READ == 0.10
    assert SF.CARRIES_MEASURED == {"rise": 1.127, "fall": 0.923} and SF.BACKS == frozenset({"RB", "HB", "FB"})


def test_the_build_stamps_backs_beside_receivers():
    g = Game(home="HOU", away="TEN", weather=Weather())
    rows = (_snaps([(1, 0.6), (2, 0.6), (3, 0.6), (4, 0.6), (5, 0.8)])
            + _snaps([(1, 0.85), (2, 0.85), (3, 0.85), (4, 0.85), (5, 0.5)], who="Nico Collins", pos="WR"))
    assert SF.stamp([g], rows, before_week=6) == 2, "a back's rise and a receiver's fall"
    assert set(g.snap_moves["HOU"]) == {"joe mixon", "nico collins"}, g.snap_moves


def test_carries_follow_a_rise_and_only_a_rise():
    m, why = SF.effect(_prop(), _game(0.80))
    assert m == 1.04 and why == ("Snap share rose: Joe Mixon played 80% of the offense's snaps last game, up from 60% "
                                 "over the three before, and since 2017 backs after a rise that size came in about "
                                 "13% over their usual carries (measured) (×1.04)"), why
    for word in (" his ", " her ", " he ", " she ", " him "):
        assert word not in f" {why} ", word
    assert SF.effect(_prop(), _game(0.72)) == (1.0, ""), "a rise of 12 points is not a rise past 15"
    assert SF.effect(_prop(), _game(0.75)) == (1.0, ""), "a rise of exactly 15 points is not past it"
    assert SF.effect(_prop(), _game(0.45)) == (1.0, ""), "a fall failed 2025: the Most Likely hold answers it"
    assert SF.effect(_prop(), _game(0.20)) == (1.0, "")
    assert SF.effect(_prop(market=RUSH_YDS, value=70.0), _game(0.80)) == (1.0, ""), "rushing yards showed nothing"
    assert SF.effect(_prop(market=RECEPTIONS, value=3.0), _game(0.80)) == (1.0, ""), "nor a back's catches"
    assert SF.effect(_prop(pos="WR", player="Nico Collins"), _game(0.80, pos="WR", who="Nico Collins")) == (1.0, "")
    assert SF.effect(_prop(), _game(0.80), sport="cfb") == (1.0, "")
    back = _game(0.90)
    back.first_back = {"HOU": {"weeks": [1, 2, 3, 4, 5, 6, 7], "listed": {}, "played": {}}}
    assert SF.effect(_prop(), back) == (1.0, ""), "a first game back after two missed games is engine/firstback's"
    was = _switch("off")
    try:
        assert SF.effect(_prop(), _game(0.80)) == (1.0, ""), "switched off"
    finally:
        _switch(was)


def test_the_projection_prices_it_in_the_lineup_step():
    from engine.projection import build_projection
    opp = Team(abbr="TEN", name="TEN", defense=DefenseProfile(team="TEN"))
    base = build_projection(_prop(), Game(home="HOU", away="TEN", weather=Weather()), opp)
    up = build_projection(_prop(), _game(0.80), opp)
    down = build_projection(_prop(), _game(0.45), opp)
    assert abs(up.mean / base.mean - 1.04) < 1e-6 and abs(down.mean / base.mean - 1.0) < 1e-6
    steps = {s["key"]: s for s in up.chain["steps"]}
    assert steps["lineup"]["mult"] == 1.04 and "Snap share rose" in steps["lineup"]["why"]


def test_the_fit_reads_the_same_sizes_and_the_map_says_where_it_lands():
    src = (ROOT / "snapfallfit.py").read_text(encoding="utf-8")
    assert '("A BACK\'S FALL", SF.BACKS, ("rush_att",), lambda m: m < -SF.CARRIES_FALL_READ, -1)' in src
    assert '("A BACK\'S RISE", SF.BACKS, ("rush_att",), lambda m: m > SF.CARRIES["rise"][0], +1)' in src
    from engine import wiremap
    row = [r for r in wiremap.FITS if r[0] == "snapfallfit"]
    assert row and "carries" in row[0][3]
    doc = " ".join(SF.__doc__.split())
    assert "but the 2025 fold came out worse, so a fall stays" in doc and "5-16" in doc


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
