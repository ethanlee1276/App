"""A finished baseball game is filed off a box score read then, never off the Live tab's kept copy (29 December 2026;
engine/mlb/fulllines.final_box). The Live tab keeps a box score five minutes, and the old copy longer when the site
does not answer; a final filed from one of those kept a man's line from the ninth inning for the whole season.

    python3 tests/test_a_baseball_finals_box_is_read_after_the_last_out.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ingest                                           # noqa: E402
from engine.mlb import fulllines as F                               # noqa: E402
from engine.mlb.sources import mlbstats as M                        # noqa: E402
from engine.sources.fetch import DataUnavailable                    # noqa: E402

DAY = "2027-04-20"


def _box(hits):
    man = {"person": {"fullName": "Aaron Judge", "id": 1}, "position": {"abbreviation": "RF"}, "battingOrder": "200",
           "stats": {"batting": {"atBats": 4, "hits": hits, "homeRuns": 0, "totalBases": hits, "plateAppearances": 4,
                                 "runs": 0, "rbi": 0, "baseOnBalls": 0, "strikeOuts": 0}, "pitching": {}}}
    return {"teams": {"home": {"players": {"ID1": man}, "batters": [1]}, "away": {"players": {}, "batters": []}}}


SLATE = types.SimpleNamespace(props=[], date=DAY, games=[types.SimpleNamespace(
    home="NYY", away="BOS", game_pk=77, game_number=1, sched_state="final", live=None, park="yankee", total=8.5)])


def _with(answer, call):
    """``call()`` with the Live tab's cache holding a one-hit box score of game 77 and the site answering ``answer``."""
    t = Path(tempfile.mkdtemp())
    (t / "mlb_box_77.json").write_text(json.dumps(_box(1)), encoding="utf-8")
    keep = (M.CACHE_DIR, F.box_uncached)
    M.CACHE_DIR = t
    F.box_uncached = answer
    try:
        return call()
    finally:
        M.CACHE_DIR, F.box_uncached = keep


def test_the_page_and_the_grade_take_the_final_not_the_kept_copy():
    full = _with(lambda pk: _box(3), lambda: F.slate_rows(SLATE, DAY))
    assert {r["value"] for r in full if r["market"] == "hits"} == {3.0}, full
    graded = _with(lambda pk: _box(3), lambda: ingest.mlb_box_rows(SLATE, DAY, []))
    assert {r["value"] for r in graded if r["market"] == "hits"} == {3.0}, graded


def test_no_answer_leaves_the_day_for_the_next_read():
    def dead(pk):
        raise OSError("no answer")
    for call in (lambda: F.slate_rows(SLATE, DAY), lambda: ingest.mlb_box_rows(SLATE, DAY, [])):
        try:
            got = _with(dead, call)
        except DataUnavailable as exc:
            assert "77" in str(exc) and "OSError" in str(exc)
        else:
            raise AssertionError(f"filed from the old copy: {got}")


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"\n{n} tests passed.")
