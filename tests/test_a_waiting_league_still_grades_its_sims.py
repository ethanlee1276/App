"""A league sitting the sim lane's rounds out still has its finished games graded (KC at LA, 3 December)."""
import datetime as dt
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import launch  # noqa: E402
import simgame_build  # noqa: E402


def _due(state, now):
    real = launch._simgame_public
    launch._simgame_public = lambda league="nfl": state
    try:
        return launch._sim_record_due("nfl", now=now)
    finally:
        launch._simgame_public = real


def _iso(ts):
    return dt.datetime.fromtimestamp(ts).isoformat(timespec="seconds")


def test_a_started_game_is_graded_half_an_hour_after_the_last_pass():
    now = time.time()
    assert _due({"under_way": 1, "at": _iso(now - 3 * 3600)}, now)
    assert not _due({"under_way": 1, "at": _iso(now - 600)}, now)


def test_a_grading_since_counts_as_the_last_look():
    now = time.time()
    st = {"under_way": 1, "at": _iso(now - 3 * 3600), "graded_at": _iso(now - 600)}
    assert not _due(st, now)
    st["graded_at"] = _iso(now - 3600)
    assert _due(st, now)


def test_nothing_started_is_never_graded_while_waiting():
    now = time.time()
    assert not _due({"under_way": 0, "at": _iso(now - 9 * 3600)}, now)


def test_record_only_keeps_the_last_pass_and_notes_the_grading():
    real = simgame_build.record_pass
    simgame_build.record_pass = lambda full_dir, league="nfl": {"graded": 1, "record": 1, "score": {"exact": 0}}
    try:
        with tempfile.TemporaryDirectory() as d:
            state = Path(d) / "simgame_nfl.json"
            state.write_text(json.dumps({"at": "2026-12-04T09:43:24", "next": "2026-12-06T18:00Z", "left": 8,
                                         "under_way": 1, "record": 0}))
            assert simgame_build.record_only(Path(d), "nfl", state) == 0
            doc = json.loads(state.read_text())
    finally:
        simgame_build.record_pass = real
    assert doc["at"] == "2026-12-04T09:43:24" and doc["next"] == "2026-12-06T18:00Z" and doc["left"] == 8
    assert doc["record"] == 1 and doc["graded"] == 1 and doc["graded_at"] and doc["score"] == {"exact": 0}


def test_the_lane_grades_a_waiting_league():
    import inspect
    src = inspect.getsource(launch.refresh_simgame)
    assert "_sim_record_due(league)" in src and "--record-only" in src


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
