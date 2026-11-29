"""A receiver's or tight end's snap share, fallen 15 points or more, is priced under form (step AJL, 29 November 2026).

Ethan, 29 November: "ok keep going and work harder and do more ideas like i was saying". Measured (snapfallfit.py,
2017-2026, against an ordinary game on the board's base): a receiver or tight end whose share of the snaps in the
last game fell 15 points or more under the three games before came in under form the next game, catches 0.933 of the
average game and receiving yards 0.916; our 2026 overs after a fall that size went 18-15 where we said 64%. What
these hold:

  * the move is engine/roletrend's (the last game's share less the mean of the three before), read for receivers and
    tight ends here while the backs' table stays the backs';
  * the build stamps each game with each club's moves, off the snap counts it already reads;
  * the cut is MULT on catches and receiving yards only, for a receiver or tight end only, after a fall past FALL only
    (a rise, a level game, a back or a quarterback are untouched), never another league, never a first game back
    after two or more missed games (engine/firstback's), never with QB_SNAP_FALL off; the projection prices it in the
    lineup step and the card says why in words that name no one's pronoun;
  * the fit reads the live rule, and the fit map says where it lands.

    python3 tests/test_a_receivers_fallen_snap_share_comes_in_under_form.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import firstback as FB  # noqa: E402
from engine import roletrend as T  # noqa: E402
from engine import snapfall as SF  # noqa: E402
from engine.models import (DefenseProfile, Game, GameLog, Prop, SportsbookLine, Team, Weather,  # noqa: E402
                           RECEPTIONS, REC_YDS, RUSH_YDS)


def _snaps(shares, who="Nico Collins", team="HOU", pos="WR"):
    return [{"game_type": "REG", "week": w, "team": team, "position": pos, "player": who, "offense_pct": s}
            for w, s in shares]


def _prop(player="Nico Collins", team="HOU", pos="WR", market=RECEPTIONS, value=6.0, played=(1, 2, 3, 4, 5)):
    return Prop(player=player, team=team, opponent="TEN", position=pos, market=market,
                logs=[GameLog(w, "x", value) for w in sorted(played, reverse=True)], career_avg=value,
                vs_opponent_avg=None, lines=[SportsbookLine("book", value - 0.5, -110, -110)], usage_role="wr1")


def _game(shares=((1, 0.85), (2, 0.88), (3, 0.82), (4, 0.80), (5, 0.55)), **kw):
    g = Game(home="HOU", away="TEN", weather=Weather())
    SF.stamp([g], _snaps(shares, **kw), before_week=6)
    return g


def _switch(value):
    was = os.environ.get(SF.HOLD_ENV)
    if value is None:
        os.environ.pop(SF.HOLD_ENV, None)
    else:
        os.environ[SF.HOLD_ENV] = value
    return was


def test_the_move_is_read_for_receivers_and_tight_ends():
    rows = _snaps([(1, 0.85), (2, 0.88), (3, 0.82), (4, 0.55)]) + _snaps([(1, 0.7), (2, 0.7), (3, 0.7), (4, 0.4)],
                                                                         who="Joe Mixon", pos="RB")
    got = T.moves(rows, before_week=5, positions=SF.POSITIONS)
    assert list(got) == [(T._team("HOU"), T._name("Nico Collins"))]
    assert got[(T._team("HOU"), T._name("Nico Collins"))] == {"last": 0.55, "before": 0.85, "move": -0.3}
    assert list(T.moves(rows, before_week=5)) == [(T._team("HOU"), T._name("Joe Mixon"))], "the backs' table stays"
    assert SF.POSITIONS == frozenset({"WR", "TE"}) and SF.FALL == 0.15


def test_the_build_stamps_each_game_with_each_clubs_moves():
    g = Game(home="HOU", away="TEN", weather=Weather())
    other = Game(home="KC", away="DEN", weather=Weather())
    rows = (_snaps([(1, 0.85), (2, 0.88), (3, 0.82), (4, 0.80), (5, 0.55)])
            + _snaps([(1, 0.6), (2, 0.6), (3, 0.6), (4, 0.6), (5, 0.62)], who="Calvin Ridley", team="TEN")
            + _snaps([(1, 0.6), (2, 0.6), (3, 0.6), (4, 0.6), (5, 0.3)], who="Travis Kelce", team="KC", pos="TE"))
    assert SF.stamp([g, other], rows, before_week=6) == 2, "two falls of 15 points or more"
    assert set(g.snap_moves) == {"HOU", "TEN"} and set(other.snap_moves) == {"KC", "DEN"}
    assert g.snap_moves["HOU"][T._name("Nico Collins")]["move"] == -0.283, "55% against the 83% of weeks 2-4"
    assert other.snap_moves["KC"][T._name("Travis Kelce")]["last"] == 0.3 and other.snap_moves["DEN"] == {}
    build = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    i = build.index("_sfall.stamp(slate.games, _snaps, args.week)")
    assert i < build.index("del _snaps") < build.index("result = run_slate(slate")


def test_the_cut_reaches_receivers_after_a_fall_only():
    g = _game()
    m, why = SF.effect(_prop(), g)
    assert m == 0.97 and why == ("Snap share fell: Nico Collins played 55% of the offense's snaps last game, down from "
                                 "83% over the three before, and since 2017 receivers and tight ends after a fall that "
                                 "size came in about 7% under their usual catches (measured) (×0.97)"), why
    for word in (" his ", " her ", " he ", " she ", " him "):
        assert word not in f" {why} ", word
    assert SF.effect(_prop(market=REC_YDS, value=60.0), g)[1].endswith(
        "about 8% under their usual receiving yards (measured) (×0.98)")
    level = _game(((1, 0.80), (2, 0.80), (3, 0.80), (4, 0.80), (5, 0.66)))
    assert SF.effect(_prop(), level) == (1.0, ""), "a fall of 14 points is level"
    rise = _game(((1, 0.50), (2, 0.50), (3, 0.50), (4, 0.50), (5, 0.90)))
    assert SF.effect(_prop(), rise) == (1.0, ""), "a rise sized no lift"
    assert SF.effect(_prop(pos="TE"), _game(pos="TE"))[0] == 0.97
    assert SF.effect(_prop(pos="RB"), _game(pos="RB")) == (1.0, ""), "a back's catches showed nothing"
    assert SF.effect(_prop(market=RUSH_YDS, value=20.0), g) == (1.0, "")
    assert SF.effect(_prop(), g, sport="cfb") == (1.0, ""), "measured on the NFL only"
    assert SF.effect(_prop(player="Someone Else"), g) == (1.0, "")
    assert SF.effect(_prop(), Game(home="HOU", away="TEN", weather=Weather())) == (1.0, ""), "never stamped"
    back = _game()
    back.first_back = {"HOU": {"weeks": [1, 2, 3, 4, 5, 6, 7], "listed": {}, "played": {}}}
    assert FB.games_missed(_prop(), back) == [6, 7]
    assert SF.effect(_prop(), back) == (1.0, ""), "a first game back after two missed games is engine/firstback's"
    one = _game()
    one.first_back = {"HOU": {"weeks": [1, 2, 3, 4, 5, 6], "listed": {}, "played": {}}}
    assert SF.effect(_prop(), one)[0] == 0.97, "one game missed is still a fall"
    was = _switch("off")
    try:
        assert SF.effect(_prop(), g) == (1.0, ""), "switched off"
    finally:
        _switch(was)
    assert SF.MULT == {"receptions": 0.97, "rec_yds": 0.98}


def test_the_projection_prices_it_in_the_lineup_step():
    from engine.projection import build_projection
    opp = Team(abbr="TEN", name="TEN", defense=DefenseProfile(team="TEN"))
    base = build_projection(_prop(), Game(home="HOU", away="TEN", weather=Weather()), opp)
    now = build_projection(_prop(), _game(), opp)
    assert abs(now.mean / base.mean - 0.97) < 1e-6, (now.mean, base.mean)
    steps = {s["key"]: s for s in now.chain["steps"]}
    assert steps["lineup"]["mult"] == 0.97 and "Snap share fell" in steps["lineup"]["why"]
    assert any(r.startswith("Snap share fell: Nico Collins") for r in now.reasons)
    proj = (ROOT / "engine" / "projection.py").read_text(encoding="utf-8")
    assert "lineup_mult = _qb_mult * _mate_mult * _hurt_mult * _back_mult * _fall_mult" in proj


def test_the_fit_reads_the_live_rule_and_the_map_says_where_it_lands():
    src = (ROOT / "snapfallfit.py").read_text(encoding="utf-8")
    assert "T.moves(snaps, before_week=w, positions=positions)" in src and '"q": bool(flag(mv))' in src
    assert ('("A RECEIVER\'S OR TIGHT END\'S FALL", SF.POSITIONS, ("receptions", "rec_yds"), '
            'lambda m: m < -SF.FALL, -1)') in src
    assert ">= FB.MIN_MISSED:" in src and "one_se(FBF._scaled(train, r), sign)" in src
    assert "r = FBF._ratio(train)" in src, "against the average game: every game's level, the one calibration answers"
    assert "base *= FBF.hurt_mult(filed, wk, team, name, pos, market)" in src, "the questionable tag's cut is in the base"
    from engine import wiremap
    row = [r for r in wiremap.FITS if r[0] == "snapfallfit"]
    assert row and row[0][1] == "number" and row[0][2] == ("engine.snapfall",)
    doc = " ".join(SF.__doc__.split())
    assert "OUR OWN PICKS, 2026" in doc and "QB_SNAP_FALL" in doc and "read at 10, 15 and 20 points" in doc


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
