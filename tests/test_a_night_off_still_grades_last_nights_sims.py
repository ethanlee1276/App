"""A league whose board turns to a date with no games still grades last night's sims (9 December 2026).

The NBA had no games on 9 December. Its sim passes read the new board, found no games and noted "no board" before
the record pass, so 8 December's kept games waited a game day for their grading and the heartbeat's NBA line lost the
record's counts. The "no games" pass (a board with games, none priced) always graded; the night off now grades the
same way, and notes the same counts.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import simgame_build  # noqa: E402

COUNTS = {"graded": 3, "record": 41, "learned": {"games": 12}, "score": {"finals": [41, 1, 9, 20]}}


def _run(board: dict, league: str = "nba"):
    """``main`` on ``board`` with the record pass stubbed: (exit code, the leagues it graded, the noted state)."""
    asked = []
    real = simgame_build.record_pass

    def stub(full_dir, league="nfl"):
        asked.append(league)
        return dict(COUNTS)
    simgame_build.record_pass = stub
    try:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "board.json"
            path.write_text(json.dumps(board))
            state = Path(d) / f"simgame_{league}.json"
            code = simgame_build.main(["--league", league, "--board", str(path), "--out", str(Path(d) / "full"),
                                       "--state", str(state)])
            doc = json.loads(state.read_text())
    finally:
        simgame_build.record_pass = real
    return code, asked, doc


def test_a_board_with_no_games_grades_the_kept_ones():
    code, asked, doc = _run({"date": "2026-12-09", "sport": "nba", "games": [], "status": "no games today"})
    assert code == 0
    assert asked == ["nba"], "the night off ran no record pass"
    assert doc["result"] == "no board"
    assert doc["graded"] == 3 and doc["record"] == 41
    assert doc["score"] == {"finals": [41, 1, 9, 20]} and doc["learned"] == {"games": 12}
    assert doc["at"]


def test_a_missing_board_file_grades_too():
    """No board on disk at all (a league before its first build): the kept games are still graded, and the
    record pass never raises (it says so in its own counts)."""
    asked = []
    real = simgame_build.record_pass
    simgame_build.record_pass = lambda full_dir, league="nfl": asked.append(league) or {}
    try:
        with tempfile.TemporaryDirectory() as d:
            state = Path(d) / "simgame_cbb.json"
            code = simgame_build.main(["--league", "cbb", "--board", str(Path(d) / "absent.json"),
                                       "--out", str(Path(d) / "full"), "--state", str(state)])
            doc = json.loads(state.read_text())
    finally:
        simgame_build.record_pass = real
    assert code == 0 and asked == ["cbb"]
    assert doc["result"] == "no board" and doc["graded"] == 0 and doc["record"] == 0


def test_the_no_board_branch_grades_before_it_returns():
    """The source's order, read directly: the record pass sits inside the no-board branch, before its return (a
    control: the branch's note alone, with the pass removed, fails the first test above)."""
    import inspect
    src = inspect.getsource(simgame_build.main)
    branch = src[src.index("if not board:"):]
    branch = branch[:branch.index("return 0")]
    assert "record_pass(full_dir, league)" in branch
    assert 'result="no board"' in branch and "score=rec.get(\"score\")" in branch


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
