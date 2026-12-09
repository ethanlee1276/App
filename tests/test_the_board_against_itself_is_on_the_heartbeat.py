"""The board's contradictions are counted on the public heartbeat after every build (the sims audit's fix #3).

9 December 2026, docs/SIMS_REPORTS_AUDIT_2026-12.md: "Run python3 -m engine.contradictions for each league in the
nightly checks, a SIM AGAINST or BOTH WAYS finding on the heartbeat." The heartbeat's per-board counts
(launch._board_counts) now carry `contradictions`, each kind engine/contradictions finds (an over and an under that
cannot both win, a report pick its game's kept sim puts well across its line), counts only, for every league the
checker reads; a league it does not read carries none, and a checker that fails costs the counts nothing.

Run directly: `python3 tests/test_the_board_against_itself_is_on_the_heartbeat.py`
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import launch  # noqa: E402

BOARD = {"recommendations": [{"player": "A Guard", "team": "BOS", "market": "pts", "side": "OVER", "line": 24.5,
                              "odds": -110, "hit_prob": 0.6, "recommended": True, "has_market": True,
                              "ev_per_unit": 0.02}],
         "most_likely": [{"player": "A Guard", "team": "BOS", "market": "pts", "side": "UNDER", "line": 20.5,
                          "odds": -110, "hit_prob": 0.6}]}


def _counts(name, board):
    d = tempfile.mkdtemp()
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(board, fh)
    keep = launch._full_copy
    launch._full_copy = lambda x: x
    try:
        return launch._board_counts(p)
    finally:
        launch._full_copy = keep


def test_an_over_and_an_under_that_cannot_both_win_is_counted():
    got = _counts("nba.json", BOARD)
    assert got["contradictions"] == {"BOTH WAYS": 1}, got
    assert got["most_likely"] == 1 and got["edge"] == 1, "the board's own counts as before"
    clean = dict(BOARD, most_likely=[dict(BOARD["most_likely"][0], side="OVER", line=22.5)])
    assert _counts("nba.json", clean)["contradictions"] == {}


def test_a_league_the_checker_does_not_read_carries_none_and_a_failure_costs_nothing():
    assert "contradictions" not in _counts("nhl.json", BOARD)
    from engine import contradictions as cx
    keep = cx.scan
    cx.scan = lambda *a, **k: 1 / 0
    try:
        got = _counts("nba.json", BOARD)
    finally:
        cx.scan = keep
    assert "contradictions" not in got and got["most_likely"] == 1


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
