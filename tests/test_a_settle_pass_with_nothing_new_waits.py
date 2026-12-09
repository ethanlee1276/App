"""A settle pass with nothing new to read waits, and grades the moment anything it reads moves (9 December 2026).

docs/SPEED_2026-12.md, "Build and settle wall time": of 220 settle passes the public heartbeat kept from 21 November
to 9 December, 203 graded nothing and spent a median 26 s grading all the same (42 to 75 s a pass on 8 December, with
655 to 1,365 picks open), every five minutes, on the box's one CPU. A grade reads the open bets and the history, so:

  * ledger.grade_inputs reads what can turn an open bet gradable: the date (the strict window for today's and
    yesterday's bets counts from it), the stat rows' highest rowid (every ingest writes them by INSERT OR REPLACE), the
    college box values' and the games' (a final is a new row or a score written into one, counted);
  * maintenance.grade_due grades when the history or the date moved since the last full grade, when the pass's own prep
    placed or re-filed a journal row, by hand, when the inputs cannot be read, and at most GRADE_FULL_EVERY_S after the
    last full grade whatever else, so a pick journaled late for a finished game waits half an hour at most;
  * settle_open grades through it, keeps the inputs and the time of each full grade, and the heartbeat says why it
    graded or that it waited (`grade_why`);
  * the week's re-settle waits with it (live, 11.1 s of a pass that graded nothing): a stat line a bet could now
    disagree with is a changed row, and a changed row is a new highest rowid the inputs read.

    python3 tests/test_a_settle_pass_with_nothing_new_waits.py
"""
from __future__ import annotations

import datetime as dt
import inspect
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, ledger, maintenance as M                      # noqa: E402

DAY = dt.date(2026, 12, 9)


def _hist():
    return db.connect(Path(tempfile.mkdtemp()) / "h.db")


def test_the_inputs_move_with_every_result_and_the_date_and_nothing_else():
    H = _hist()
    first = ledger.grade_inputs(H, DAY)
    assert first[0] == "2026-12-09" and ledger.grade_inputs(H, DAY) == first, "read twice, the same"
    # a stat row lands
    H.execute("INSERT OR REPLACE INTO player_game_logs (sport, season, period, game_id, player, market, value) "
              "VALUES ('nba', 2026, '2026-12-08', 'g1', 'A. Player', 'points', 21)")
    H.commit()
    after_row = ledger.grade_inputs(H, DAY)
    assert after_row != first and after_row[1] != first[1]
    # the same row written again (an ingest's INSERT OR REPLACE) still moves it: the replaced row takes a new rowid
    H.execute("INSERT OR REPLACE INTO player_game_logs (sport, season, period, game_id, player, market, value) "
              "VALUES ('nba', 2026, '2026-12-08', 'g1', 'A. Player', 'points', 22)")
    H.commit()
    again = ledger.grade_inputs(H, DAY)
    assert again[1] != after_row[1]
    # a game scheduled, then its final written into the same row
    H.execute("INSERT INTO games (sport, season, period, game_id, home, away) VALUES "
              "('nba', 2026, '2026-12-08', 'g1', 'BOS', 'NYK')")
    H.commit()
    scheduled = ledger.grade_inputs(H, DAY)
    assert scheduled != again
    H.execute("UPDATE games SET home_score=110, away_score=104 WHERE game_id='g1'")
    H.commit()
    final = ledger.grade_inputs(H, DAY)
    assert final != scheduled and final[5] == scheduled[5] + 1, "a final written into its row counts"
    # a college box value
    H.execute("INSERT INTO box_values (sport, period, home, away, player, market, value) VALUES "
              "('cbb', '2026-12-08', 'DUKE', 'UNC', 'B. Player', 'points', 14)")
    H.commit()
    boxed = ledger.grade_inputs(H, DAY)
    assert boxed != final and boxed[2] != final[2]
    # the next day
    assert ledger.grade_inputs(H, DAY + dt.timedelta(days=1))[0] == "2026-12-10"
    assert ledger.grade_inputs(H, DAY + dt.timedelta(days=1))[1:] == boxed[1:]


def test_unreadable_inputs_are_none_and_a_pass_then_grades():
    H = _hist()
    H.close()
    assert ledger.grade_inputs(H, DAY) is None
    assert M.grade_due({"grade_inputs": ["2026-12-09", 1, None, 1, 1, 1], "grade_full_ts": 100.0}, None, 101.0) \
        == "inputs unread"


def test_the_pass_grades_only_for_a_reason():
    inputs = ["2026-12-09", 40, 3, 7, 7, 5]
    t = 1_000_000.0
    kept = {"grade_inputs": list(inputs), "grade_full_ts": t}
    # nothing moved, five minutes on: it waits
    assert M.grade_due(kept, list(inputs), t + 300) is None
    # and every reason it grades
    assert M.grade_due({}, list(inputs), t) == "first"
    assert M.grade_due(kept, list(inputs), t + 300, force=True) == "forced"
    assert M.grade_due(kept, list(inputs), t + 300, moved=2) == "journal moved"
    assert M.grade_due(kept, ["2026-12-10", *inputs[1:]], t + 300) == "new date"
    assert M.grade_due(kept, ["2026-12-09", 41, 3, 7, 7, 5], t + 300) == "new results", "a stat row"
    assert M.grade_due(kept, ["2026-12-09", 40, 3, 7, 7, 6], t + 300) == "new results", "a final"
    assert M.grade_due(kept, ["2026-12-09", 40, 4, 7, 7, 5], t + 300) == "new results", "a box value"
    assert M.grade_due(kept, list(inputs), t + M.GRADE_FULL_EVERY_S) == "half hour"
    assert M.grade_due(kept, list(inputs), t + M.GRADE_FULL_EVERY_S - 1) is None
    assert M.GRADE_FULL_EVERY_S == 1800


def test_the_settle_pass_grades_through_it_and_says_why():
    src = inspect.getsource(M.settle_open)
    i = src.index("inputs = ledger.grade_inputs(hconn, today)")
    block = src[i:src.index('phases["grade_parts"]', i) + 80]
    assert "why = grade_due(state, inputs, now, force=force, moved=moved_rows)" in block
    assert block.index("if why:") < block.index("settled = ledger.settle_from_history(lconn, hconn)")
    assert 'state["grade_inputs"], state["grade_full_ts"] = inputs, now' in block, "kept with each full grade"
    assert 'phases["grade_why"] = why or "nothing new"' in block
    assert 'phases["grade_parts"] = ledger.take_grade_parts() if why else {}' in block
    # every prep step that moves a journal row counts
    for step in ('moved_rows += int(bf.get("filled") or 0)', "moved_rows += int(moved or 0)",
                 "moved_rows += int(refiled or 0)", "moved_rows += int(strays or 0)"):
        assert step in src, step
    assert src.index("moved_rows = 0") < src.index('moved_rows += int(bf.get("filled") or 0)') < i


def test_the_weeks_resettle_waits_with_the_grade():
    src = inspect.getsource(M.settle_open)
    i = src.index("fixed = []\n        if why:")
    block = src[i:src.index('lap("resettle")', i)]
    assert "with ledger.name_index():" in block and "fixed = ledger.resettle_mismatches(" in block
    assert src.index('phases["grade_why"] = why or "nothing new"') < i, "after the grade has said why"
    # it rests on this: a stat line written again with a changed number goes in under a new highest rowid
    H = _hist()
    row = ("INSERT OR REPLACE INTO player_game_logs (sport, season, period, game_id, player, market, value) "
           "VALUES ('nba', 2026, '2026-12-08', 'g1', 'A. Player', 'points', ?)")
    H.execute(row, (21,))
    H.commit()
    before = ledger.grade_inputs(H, DAY)
    db.upsert_player_logs(H, [{"sport": "nba", "season": 2026, "period": "2026-12-08", "game_id": "g1",
                               "player": "A. Player", "market": "points", "value": 21}])
    H.commit()
    assert ledger.grade_inputs(H, DAY) == before, "the same line written again moves nothing"
    db.upsert_player_logs(H, [{"sport": "nba", "season": 2026, "period": "2026-12-08", "game_id": "g1",
                               "player": "A. Player", "market": "points", "value": 23}])
    H.commit()
    assert ledger.grade_inputs(H, DAY) != before, "a corrected line moves the inputs, so the next pass re-settles"


def test_a_grade_is_a_function_of_what_the_inputs_name():
    """The rule rests on this: grading's clock reads are the date's (today and yesterday's strict window, the play
    file's days), never the hour, so an unchanged history on an unchanged date grades what it graded."""
    src = inspect.getsource(ledger.settle_from_history)
    assert "_time.time()" not in src and "datetime.now(" not in src
    # the grade keeps its audit reason: the inputs' reader sits above the decorator, never between it and the grade
    whole = Path(ledger.__file__).read_text(encoding="utf-8")
    assert '@_audited("settle")\ndef settle_from_history(' in whole
    assert whole.index("def grade_inputs(") < whole.index('@_audited("settle")\ndef settle_from_history(')


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
