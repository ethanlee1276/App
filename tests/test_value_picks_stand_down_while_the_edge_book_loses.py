"""Value picks stand down while their league's Edge book is losing (engine/valuepick.paused, 16 December 2026).

The owner, asked whether the value picks should go off by themselves if they start losing: "Yes". Built switched
off (QB_VALUE_PAUSE), with what it would have done on the public record in valuepick.PAUSE's note; on
since the owner's yes of 17 December 2026. What these hold:

  * with the pause on, a league whose last 100 graded Edge book props lose at z -1.5 or under names no value pick;
  * they come back once those last 100 climb above it (newer winners push the losers out);
  * fewer than 100 graded, another book's picks and game lines do not count, and another league is untouched;
  * it is on unless QB_VALUE_PAUSE is off, and with it off the value picks are named whatever the record says.

    python3 tests/test_value_picks_stand_down_while_the_edge_book_loses.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import valuepick as V                                  # noqa: E402

VP = __import__("test_a_report_names_its_games_value_picks")
_rec, _ledger, DAY = VP._rec, VP._ledger, VP.DAY


def _graded(conn, sport, results, day="2099-11-01", category="main", market="receptions", start=0):
    """Graded picks at -110 each, oldest first: "W" won, "L" lost."""
    for i, r in enumerate(results, start):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, odds, stake_units, status, category)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (sport, day, f"P{i}", market, "UNDER", 4.5, -110, 1.0, "won" if r == "W" else "lost", category))
    conn.commit()


def _game():
    return {"sport": "nfl", "date": DAY, "most_likely": [],
            "recommendations": [_rec("Value Man", p=0.56, odds=105)]}


def _pause(value):
    was = os.environ.get(V.PAUSE_ENV)
    if value is None:
        os.environ.pop(V.PAUSE_ENV, None)
    else:
        os.environ[V.PAUSE_ENV] = value
    return was


def _named(conn):
    return [r["player"] for r in V.for_game(_game(), ("MIN", "SF"), "nfl", conn=conn)]


def test_a_losing_edge_book_names_no_value_pick_with_the_pause_on():
    conn = _ledger()
    _graded(conn, "nfl", "W" * 40 + "L" * 60)              # 40-60 at -110: -23.6% flat, z about -2.6
    was = _pause("on")
    try:
        stop = V.paused(conn, "nfl")
        assert stop and stop["n"] == 100 and stop["z"] <= V.PAUSE["z"], stop
        assert _named(conn) == [], "paused"
    finally:
        _pause(was)


def test_they_come_back_once_the_last_hundred_climb_above_the_bar():
    conn = _ledger()
    _graded(conn, "nfl", "W" * 40 + "L" * 60)
    _graded(conn, "nfl", "W" * 60, day="2099-11-08", start=100)    # a newer week: the last 100 are 60-40
    was = _pause("on")
    try:
        assert V.paused(conn, "nfl") is None, V.paused(conn, "nfl")
        assert _named(conn) == ["Value Man"]
    finally:
        _pause(was)


def test_only_a_full_hundred_of_the_leagues_own_edge_props_counts():
    was = _pause("on")
    try:
        conn = _ledger()
        _graded(conn, "nfl", "L" * 99)
        assert V.paused(conn, "nfl") is None, "fewer than 100 graded"
        conn = _ledger()
        _graded(conn, "nfl", "W" * 50)
        _graded(conn, "nfl", "L" * 100, category="paper", start=50)
        _graded(conn, "nfl", "L" * 100, market="spread", start=150)
        _graded(conn, "nba", "L" * 100, start=250)
        assert V.paused(conn, "nfl") is None, "paper picks, game lines and another league are not the Edge props"
        assert V.paused(conn, "nba") is not None, "the NBA's own losing book"
        assert _named(conn) == ["Value Man"]
    finally:
        _pause(was)


def test_on_since_the_owners_yes_and_off_by_its_switch():
    conn = _ledger()
    _graded(conn, "nfl", "L" * 100)
    was = _pause(None)
    try:
        assert V.pause_on(), "on since the owner's yes of 17 December 2026"
        assert _named(conn) == [], "a losing book names none"
        for off in ("off", "0", "no", " FALSE "):
            os.environ[V.PAUSE_ENV] = off
            assert not V.pause_on(), off
            assert _named(conn) == ["Value Man"], off
    finally:
        _pause(was)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok {fn.__name__}")
    print(f"{len(fns)} tests passed.")
