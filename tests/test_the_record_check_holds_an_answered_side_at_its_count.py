"""The record check holds a report side already answered at the count it had then, and reads the picks graded since on
their own (engine/recordcheck.HANDLED, 14 December 2026).

The record keeps one count a report market and side since mid-November. The NBA's rebounds-plus-assists unders were
15-26 when they came off every ticket (gameparlays.RECORD_OFF_LEGS); read live the same afternoon, the check still
called them bad, and would every night until their old picks aged out: a nightly report that cries wolf is skimmed.
At its pinned count the side is a note and the check passes; its picks graded since are read by the same bars as any
side; a side not answered, or a count under its pin (a void, a re-grade), reads as before.

    python3 tests/test_the_record_check_holds_an_answered_side_at_its_count.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import recordcheck as RC   # noqa: E402

KEY = "report.nba.reb_ast|UNDER"


def _record(side="reb_ast|UNDER", w=15, l=26):
    return {"report_by_sport": {"nba": {"by_market_side": {
        "reb|OVER": {"w": 400, "l": 190, "net_u": 0.4}, "ast|OVER": {"w": 300, "l": 140, "net_u": 0.5},
        side: {"w": w, "l": l, "net_u": -1.51}}}}}


def test_pinned_at_the_fix():
    assert RC.HANDLED == {KEY: {"w": 15, "l": 26, "since": "2026-12-14",
                                "by": "kept off every ticket (gameparlays.RECORD_OFF_LEGS)"}}, RC.HANDLED


def test_at_its_count_it_is_a_note_and_the_check_passes():
    got = RC.report_sides(_record())
    assert [(p["part"], p["level"]) for p in got] == [(KEY, RC.NOTE)], got
    assert got[0]["what"] == ("NBA game report reb_ast unders, 15-26 when they were kept off every ticket "
                              "(gameparlays.RECORD_OFF_LEGS) on 2026-12-14; none graded since."), got[0]["what"]
    d = tempfile.mkdtemp()
    rp = os.path.join(d, "record.json")
    json.dump(_record(), open(rp, "w"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = RC.main(["--file", rp])
    out = buf.getvalue()
    assert code == 0 and "nothing runs off what we said" in out and "  ✓  NBA game report reb_ast unders" in out, out


def test_its_picks_since_are_read_on_their_own():
    few = RC.report_sides(_record(w=15 + 3, l=26 + 1))
    assert [p["level"] for p in few] == [RC.NOTE] and few[0]["what"].endswith("; 3-1 graded since."), few
    # thirty since, at a third, where the league's other report picks hit two in three: bad, on its own count
    bad = RC.report_sides(_record(w=15 + 10, l=26 + 20))
    assert [(p["part"], p["level"]) for p in bad] == [(KEY, RC.BAD)], bad
    assert "went 10-20 since 2026-12-14 (33%)" in bad[0]["what"], bad[0]["what"]
    # since, at the rest's rate: a note
    fine = RC.report_sides(_record(w=15 + 20, l=26 + 10))
    assert [p["level"] for p in fine] == [RC.NOTE] and fine[0]["what"].endswith("; 20-10 graded since."), fine


def test_control_a_side_not_answered_and_a_count_under_its_pin_read_as_before():
    got = RC.report_sides(_record(side="pra|UNDER"))
    assert [(p["part"], p["level"]) for p in got] == [("report.nba.pra|UNDER", RC.BAD)], got
    assert "went 15-26 (37%, -1.51u)" in got[0]["what"], got[0]["what"]
    under = RC.report_sides(_record(w=14, l=26))               # a void took a win away: read whole, as any side
    assert [(p["part"], p["level"]) for p in under] == [(KEY, RC.BAD)] and "went 14-26" in under[0]["what"], under


def test_a_note_sorts_after_the_problems_and_never_fails_the_run():
    rec = _record()
    rec["report_by_sport"]["nba"]["by_market_side"]["pra|UNDER"] = {"w": 15, "l": 26, "net_u": -1.0}
    found = RC.check(rec)
    assert [p["level"] for p in found] == [RC.BAD, RC.NOTE], found
    d = tempfile.mkdtemp()
    rp = os.path.join(d, "record.json")
    json.dump(rec, open(rp, "w"))
    with redirect_stdout(io.StringIO()):
        assert RC.main(["--file", rp]) == 1, "the unanswered side fails the run"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
