"""The heartbeat counts the second Long Shots boards: the NBA's double-doubles and triple-doubles and hockey's goal
scorers, as numbers only.

8 December 2026. The NBA's double-double and triple-double long shots (+300 and longer: engine/nbadoubles) and
hockey's goal scorers (engine/nhl/scorers) are paid keys, stripped from the public board (engine/gate PAID_KEYS), so
nobody outside a member's page could see a build made them: the public copy says `doubles: {}` on a night they were
built and on a night they were not. The board's counts on the heartbeat (launch._board_counts) carry each board's
games priced, players priced, picks and the unpriced players our numbers list; no pick and no name rides there. What
is held here:
  * a board carrying them is counted, each key its own four numbers;
  * a board without them, or with an empty one, says nothing of them;
  * both stay paid keys on the public copy.

Run directly: `python3 tests/test_the_heartbeat_counts_the_second_long_shots_boards.py`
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
from engine import gate  # noqa: E402


def _counts(board: dict) -> dict:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "board.json")
        with open(path, "w") as fh:
            json.dump(board, fh)
        return launch._board_counts(path)


def test_a_board_carrying_them_is_counted_as_numbers_only():
    row = {"player": "A Guard", "team": "ATL", "market": "double_double", "odds": 340, "p": 0.27}
    board = {"doubles": {"rows": [row, dict(row, player="A Center")], "picks": [row], "games": 2, "quoted": 14,
                         "by_game": {"BOS@ATL": [row]}, "ours": [{"player": "A Wing"}] * 3, "window": [300, 2500]},
             "goal_scorers": {"rows": [], "picks": [], "games": 0, "quoted": 0, "ours": [{"player": "A Skater"}],
                              "why": "No prices yet"}}
    got = _counts(board)
    assert got.get("doubles") == {"games": 2, "quoted": 14, "picks": 1, "ours": 3}, got
    assert got.get("goal_scorers") == {"games": 0, "quoted": 0, "picks": 0, "ours": 1}, got
    assert "A Guard" not in json.dumps(got) and "A Skater" not in json.dumps(got), "no name rides the heartbeat"


def test_a_board_without_them_says_nothing_of_them():
    got = _counts({"most_likely": [], "doubles": {}})
    assert "doubles" not in got and "goal_scorers" not in got, got


def test_both_stay_paid_keys_on_the_public_copy():
    assert "doubles" in gate.PAID_KEYS and "goal_scorers" in gate.PAID_KEYS


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
