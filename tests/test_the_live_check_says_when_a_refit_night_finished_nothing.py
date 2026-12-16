"""The live check says when the weekly deep refit spent its whole night and finished no piece (16 December 2026).

The nightly run of 16 December read a heartbeat whose deep refit had run 51 minutes of its 50 and whose own last
word was "deep refit: round of 2026-12-09: nothing done this run; left for the next: nfl, cfb, nba_count, nba,
cbb_count, cbb, nfl_props". That is the shape behind the complaint the nightly check was built for: the round of
9 December still owed seven pieces a week on, and the NBA's count markets still corrected today's board with the
calibration of 17 October. Nothing read the line. The round's own rule waits for ROUND_WARN_DAYS and then blames the
fifty-minute budget for time the run did spend, and the rule above it only catches a run the box killed inside a
piece (no exit code, a piece's start as its last word). A run that was given its night, ended properly and wrote
nothing had no rule at all.

What is held here (engine/livecheck):

  * a finished run whose last line says "round of <date>: nothing done this run", given REFIT_NOTHING_MIN minutes or
    more, is a warning that names the minutes, the pieces the round still owes and the part-way line;
  * a run still going is not judged, and neither is a short one: a run stopped early is the rules above it
    ("stopped inside a piece", a weekly job past its week), not this one;
  * a run that finished a piece says nothing here, however little else it did.

Run directly: `python3 tests/test_the_live_check_says_when_a_refit_night_finished_nothing.py`
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as LC    # noqa: E402

#: The live site's own, as the nightly run of 16 December 2026 read it.
LAST = ("deep refit: round of 2026-12-09: nothing done this run; left for the next: nfl, cfb, nba_count, nba, "
        "cbb_count, cbb, nfl_props; part-way: nfl (recency dial done), cbb (recency dial done)")
ROUND = {"round": "2026-12-09", "left": ["nfl", "cfb", "nba_count"], "done": ["ladder"],
         "part_way": ["nfl (recency dial done)"]}


def _found(**over):
    e = {"exit": None, "running": False, "cut_off": False, "ended": "2026-12-16T02:00:05", "minutes": 51,
         "last": LAST, "round": ROUND}
    e.update(over)
    now = dt.datetime.fromisoformat("2026-12-16T11:09:00").timestamp()
    hb = {"weekly": {"deepfit": e}}
    return [p for p in LC._weekly(hb, now, {"season": set()}) if "finished no piece" in p["what"]]


def test_a_night_spent_with_no_piece_finished_is_a_warning():
    got = _found()
    assert len(got) == 1, got
    p = got[0]
    assert p["level"] == LC.WARN and p["part"] == "weekly.deepfit", p
    assert "ran 51 minutes and finished no piece" in p["what"], p["what"]
    assert "the round of 2026-12-09 still owes nfl, cfb, nba_count" in p["what"], p["what"]
    assert "part-way: nfl (recency dial done)" in p["what"], p["what"]
    assert "engine/deepfit run_round" in p["look"], p["look"]


def test_a_run_that_finished_a_piece_says_nothing():
    assert _found(last="deep refit: round of 2026-12-09: nba_count done this run; left for the next: nfl") == []
    assert _found(last="deep refit: round of 2026-12-09 complete — nfl this run") == []


def test_a_short_run_and_a_running_one_are_left_to_the_other_rules():
    """A run stopped early is the rules above this one; a run still going has not said anything yet."""
    assert _found(minutes=12) == [], "a run that did not get its night is not this finding"
    assert _found(running=True, minutes=51) == []
    assert _found(minutes=None) == []
    assert LC.REFIT_NOTHING_MIN == 40


def test_the_round_s_own_rule_still_speaks_for_itself():
    """Both rules read the same entry: this one on the night, the other on the round's age."""
    now = dt.datetime.fromisoformat("2026-12-20T11:09:00").timestamp()
    hb = {"weekly": {"deepfit": {"exit": None, "running": False, "cut_off": False, "ended": "2026-12-20T02:00:05",
                                 "minutes": 51, "last": LAST, "round": ROUND}}}
    got = [p["what"] for p in LC._weekly(hb, now, {"season": set()})]
    assert sum(1 for w in got if "finished no piece" in w) == 1, got
    assert sum(1 for w in got if "still owes nfl, cfb, nba_count after 11 days" in w) == 1, got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
