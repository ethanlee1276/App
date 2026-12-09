"""The heartbeat counts the bets on a player each board carries and how many still draw initials
(engine/boardfaces.census, launch._board_counts).

9 December 2026. Every pick and leg on a board is given its player's photo at publish (engine/boardfaces.fill_all),
but the paid rows leave the public copy, so nobody outside a member's page could see whether a build's picks wear
their faces or not. The board's counts on the heartbeat carry two numbers: the bets on a player, and how many of them
have no photo. What is held here:
  * a board's bets are counted by the pass's own rules: a club bet, an injury row and a census row are not bets;
  * after the publish's pass the count of bare bets falls to the ones no photo anywhere could dress;
  * a board with no bet on a player says nothing of faces, and no name rides the heartbeat;
  * a board that cannot be walked is counted as nothing, never an error.

Run directly: `python3 tests/test_the_heartbeat_counts_bets_without_a_face.py`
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
from engine import boardfaces  # noqa: E402

FACE = "https://a.espncdn.com/i/headshots/nba/players/full/1.png"


def _counts(board: dict) -> dict:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "board.json")
        with open(path, "w") as fh:
            json.dump(board, fh)
        return launch._board_counts(path)


def _board():
    leg = {"player": "A Guard", "team": "ATL", "market": "points", "side": "Over", "line": 22.5}
    return {"recommendations": [dict(leg, headshot=FACE)],
            "most_likely": [dict(leg), dict(leg, player="A Rookie")],
            "game_parlays": [{"tickets": [{"legs": [dict(leg), {"player": "Hawks", "market": "moneyline"}]}]}],
            "games": [{"injuries": [{"player": "A Guard", "status": "Q"}]}],
            "likely_census": {"held": [dict(leg)]}}


def test_a_boards_bets_are_counted_by_the_passs_rules():
    got = _counts(_board())
    assert got.get("faces") == {"bets": 4, "bare": 3}, got
    assert "A Guard" not in json.dumps(got) and "A Rookie" not in json.dumps(got), "no name rides the heartbeat"


def test_after_the_pass_only_the_ones_no_photo_could_dress_are_bare():
    b = _board()
    assert boardfaces.fill_all(b, "nba", stored={}) == {"filled": 2, "left": 1}
    assert _counts(b).get("faces") == {"bets": 4, "bare": 1}, "A Rookie has no photo anywhere"


def test_a_board_with_no_bet_on_a_player_says_nothing_of_faces():
    got = _counts({"most_likely": [], "game_bets": [{"kind": "game", "player": "Hawks -3.5", "market": "spread"}]})
    assert "faces" not in got, got


def test_a_board_that_cannot_be_walked_is_nothing_never_an_error():
    keep = boardfaces._bets_and_faces

    def boom(result):
        raise RuntimeError("boom")
    boardfaces._bets_and_faces = boom
    try:
        assert boardfaces.census(_board()) == {}
        assert "faces" not in _counts(_board())
    finally:
        boardfaces._bets_and_faces = keep


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
