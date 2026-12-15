"""A sim played again for a man ruled out since its file goes first, in its pass and in the lane (15 December 2026).

The heartbeat's live check read "The nba sims still play a man ruled out (outs 2, left 2, kept 0)" on the 14 December
evening slate. On the one-processor box a pass plays about one game inside its budget, and the two NBA replays waited
behind games that started sooner, in the NBA's own pass and behind other leagues' passes in the lane. A game with no
file shows no sim; a file that plays a man who will not play shows a wrong one (the owner, 2 December: "I see Puka
Nacua in the rams vs chiefs sim but he's out for mcl surgery"). These hold:

  * in a pass (simgame_build.order), a game played again for a man ruled out goes before every other game of its
    tier, however soon they start; the rest keep their order;
  * in the lane (launch._sim_order), a league whose last pass left such a game goes first, after only a league whose
    last pass is stale; the rest keep their order.

Run directly: `python3 tests/test_a_ruled_out_replay_goes_first.py`
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_a_pass_plays_the_ruled_out_replay_before_sooner_games():
    import simgame_build as B
    rows = [(0, "2099-01-01T23:00Z", "", 0, "new"), (0, "2099-01-02T03:00Z", "", 1, "out"),
            (0, "2099-01-01T22:00Z", "", 2, "posted"), (1, "2099-01-01T21:00Z", "", 3, "spread"),
            (2, "2099-01-01T20:00Z", "2099-01-01T05:00:00", 4, "drift"), (0, "2099-01-02T02:00Z", "", 5, "out")]
    assert [r[3] for r in B.order(rows)] == [5, 1, 2, 0, 3, 4], B.order(rows)
    # with no replay for a man ruled out, the order stands as it was
    plain = [r for r in rows if r[4] != "out"]
    assert [r[3] for r in B.order(plain)] == [2, 0, 3, 4]


def test_the_lane_reads_a_league_holding_such_a_replay_first():
    import launch
    now = dt.datetime(2099, 1, 1, 22, 0)
    t = now.timestamp()

    def at(minutes_ago):
        return (now - dt.timedelta(minutes=minutes_ago)).isoformat()
    state = {"nba": {"at": at(10), "left": 2, "out_left": 2, "next": "2099-01-02T03:00Z"},
             "cbb": {"at": at(5), "left": 6, "next": "2099-01-01T23:00Z"},
             "nhl": {"at": at(3 * 60), "left": 0},
             "nfl": {"at": at(20), "left": 0}}
    keep = launch._simgame_public
    launch._simgame_public = lambda league="nfl": state.get(league, {})
    try:
        assert launch._sim_order(["cbb", "nfl", "nba", "nhl"], now=t) == ["nhl", "nba", "cbb", "nfl"]
        # once played, the NBA takes its place by its soonest game again
        state["nba"] = {"at": at(1), "left": 1, "out_left": 0, "next": "2099-01-02T03:00Z"}
        assert launch._sim_order(["cbb", "nfl", "nba", "nhl"], now=t) == ["nhl", "cbb", "nba", "nfl"]
        state["nba"]["out_left"] = "x"
        assert launch._sim_order(["nba", "cbb"], now=t) == ["cbb", "nba"], "a misread count is no replay"
    finally:
        launch._simgame_public = keep


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
