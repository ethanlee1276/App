"""The sim lane keeps its own clock (launch.SIM_CLOCK_S, `_sim_clock_tick`).

2 December, the evening before the bettable-finals fix reached tonight's NBA games: the sim lane was started only at
the top of each board cycle, and a cycle on a busy night runs half an hour. Its run ended at 23:14Z (its thirty
minutes spent) and the next began only at 23:42Z, when a restart began a cycle, so none of the night's eleven NBA
games was played again before the first tip. The settle lane had the same trouble once and was given a clock of its
own; the sim lane now has one too. What is held here:
  * a run starts within the minute while a league has games left, and never while a run is going (the lane's thread,
    or, after a restart into new code, the old run's child holding the lane's lock);
  * with nothing left anywhere (or only a resting league's), the clock starts nothing: the cycle's own kick reads
    the boards as before;
  * the lock check leaves the lock free for the run it lets start;
  * the clock is started beside the settle clock.

Run directly: `python3 tests/test_the_sim_lane_keeps_its_own_clock.py`
"""
import fcntl
import os
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def test_a_run_starts_only_with_work_left_and_none_going():
    import launch
    kicks = []

    def kick():
        kicks.append(1)
        return "started"
    assert launch._sim_clock_tick(work=False, held=False, kick=kick) == "" and kicks == [], "nothing left: no run"
    assert launch._sim_clock_tick(work=True, held=True, kick=kick) == "" and kicks == [], "an old run holds the lock"
    assert launch._sim_clock_tick(work=True, held=False, kick=kick) == "started" and kicks == [1]
    # the lane's own "still running" answer comes back as it is
    assert launch._sim_clock_tick(work=True, held=False, kick=lambda: "still running") == "still running"


def test_games_left_anywhere_is_work_and_a_resting_league_is_not():
    import launch
    saved = (launch._simgame_public, launch._resting_board, launch._sim_out_pending)
    state = {lg: {"left": 0} for lg in launch.SIM_LEAGUES}
    resting, outs = set(), set()
    launch._simgame_public = lambda league="nfl": state.get(league, {})
    launch._resting_board = lambda name, now=None: name in resting
    launch._sim_out_pending = lambda league, injuries_path=None: league in outs
    try:
        assert launch._sim_work_left() is False, "every league played out"
        state["nba"] = {"left": 8}
        assert launch._sim_work_left() is True
        resting.add("nba")
        assert launch._sim_work_left() is False, "a resting league's games are the cycle's to read"
        resting.clear()
        state["nba"] = {"left": 0}
        outs.add("nfl")
        assert launch._sim_work_left() is True, "a file playing a man ruled out since is work"
        outs.clear()
        state["cbb"] = {"left": "x"}
        assert launch._sim_work_left() is False, "a misread starts nothing"
    finally:
        launch._simgame_public, launch._resting_board, launch._sim_out_pending = saved


def test_the_lock_check_sees_an_old_run_and_leaves_the_lock_free():
    import launch
    with tempfile.TemporaryDirectory() as tmp:
        lock = Path(tmp) / "chores_sim.lock"
        assert launch._sim_lane_held(lock) is False, "no run: free (and the file is made, not emptied)"
        with open(lock, "w") as old_run:
            fcntl.flock(old_run, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert launch._sim_lane_held(lock) is True, "the old run's child still holds it"
        assert launch._sim_lane_held(lock) is False
        with open(lock, "w") as new_run:
            fcntl.flock(new_run, fcntl.LOCK_EX | fcntl.LOCK_NB)   # the run the clock lets start takes it at once
        assert launch._sim_lane_held(Path(tmp) / "missing" / "chores_sim.lock") is False, "never raises"


def test_the_clock_is_started_beside_the_settle_clock():
    import launch
    src = Path(ROOT, "launch.py").read_text(encoding="utf-8")
    assert 'threading.Thread(target=_sim_clock, daemon=True, name="sim-clock").start()' in src
    assert src.index('name="settle-clock").start()') < src.index('name="sim-clock").start()')
    assert launch.SIM_CLOCK_S <= 60, "within the minute"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
