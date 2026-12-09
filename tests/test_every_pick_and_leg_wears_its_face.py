"""Every pick and leg on a board wears its player's photo (engine/boardfaces.fill_all, called by gate.publish).

The owner, 9 December 2026, with a screenshot of the one board's Our picks (Jared Goff and Tyler Raridon, each an
initials chip): "Also we are missing headshots here and also on the parlay page and sgpx areas too". Each list took
its photo off the priced row it was copied from, and only the first-scorer boards and Long Shots were ever given one
afterwards (`boardfaces.fill`), so a pick whose row had none drew initials everywhere it went. What these hold:

  * one pass dresses every bet on a player the board carries: Most Likely, the one board's rows, the game's own
    parlays' legs, the SGPX tickets' legs, a game report's cards, with the face the board already holds for that
    name (its club's first), then the sport's stored photos;
  * a club bet, an injury list's row, a box score's row, a row that already has a face, the market scanner's rows
    and a census are left as they were; a name two photos claim with no club to settle it keeps its initials;
  * the stored photos are read once, and only when a row still needs one;
  * every board gets the pass from the one place boards are written, and a control without it stays bare;
  * a face never costs a board its publish.

Run directly: `python3 tests/test_every_pick_and_leg_wears_its_face.py`
"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import boardfaces, gate                                  # noqa: E402

GOFF = "https://static.www.nfl.com/image/upload/league/goff"
OTHER = "https://static.www.nfl.com/image/upload/league/someone-else"
RARIDON = "https://static.www.nfl.com/image/upload/league/raridon"
ALLEN_BUF = "https://static.www.nfl.com/image/upload/league/allen-buf"
ALLEN_JAX = "https://static.www.nfl.com/image/upload/league/allen-jax"


def _leg(player, team="DET", **kw):
    return {"player": player, "team": team, "market": "player_pass_yds", "side": "Over", "line": 249.5, **kw}


def _board():
    return {
        "sport": "nfl",
        "recommendations": [_leg("Jared Goff", headshot=GOFF)],
        "most_likely": [_leg("Jared Goff"), _leg("Tyler Raridon", market="player_receptions", line=1.5)],
        "likely_board": {"rows": [_leg("Jared Goff"), _leg("Tyler Raridon", market="player_receptions")]},
        "game_parlays": [{"game": "DET@GB", "tickets": [{"legs": [_leg("Jared Goff"),
                                                                   {"player": "Detroit Lions", "team": "DET",
                                                                    "market": "moneyline", "odds": -150}]}]}],
        "sgpx": {"day": [{"legs": [{"pick": "Jared Goff over 249.5 passing yards", "player": "Jared Goff",
                                    "team": "DET", "chance": 0.61}]}]},
        "game_reports": {"DET@GB": {"cards": [{"tickets": [{"legs": [_leg("Tyler Raridon")]}]}]}},
        "game_bets": [{"kind": "game", "player": "Lions -3.5", "team": "DET", "market": "spread", "odds": -110}],
        "games": [{"injuries": [{"player": "Jared Goff", "status": "Q"}],
                   "scorers": [{"player": "Tyler Raridon", "goals": 1}]}],
        "long_shots": [_leg("Jared Goff", headshot=OTHER)],
        "market_scan": {"middles": [_leg("Jared Goff")]},
        "likely_census": {"held": [_leg("Jared Goff")]},
    }


def _stored():
    return {boardfaces._norm("Tyler Raridon"): RARIDON, boardfaces._norm("Jared Goff"): OTHER,
            boardfaces._norm("Josh Allen"): ALLEN_JAX}


def test_one_pass_dresses_every_pick_and_leg():
    b = _board()
    got = boardfaces.fill_all(b, "nfl", stored=_stored())
    assert b["most_likely"][0]["headshot"] == GOFF, "the board's own photo comes before the stored one"
    assert b["most_likely"][1]["headshot"] == RARIDON, "then the sport's stored photos"
    assert [r["headshot"] for r in b["likely_board"]["rows"]] == [GOFF, RARIDON], "the one board's Our picks"
    assert b["game_parlays"][0]["tickets"][0]["legs"][0]["headshot"] == GOFF, "the game's own parlays"
    assert b["sgpx"]["day"][0]["legs"][0]["headshot"] == GOFF, "an SGPX ticket's leg in words"
    assert b["game_reports"]["DET@GB"]["cards"][0]["tickets"][0]["legs"][0]["headshot"] == RARIDON, "a report"
    assert got == {"filled": 7, "left": 0}, got


def test_what_is_left_as_it_was():
    b = _board()
    boardfaces.fill_all(b, "nfl", stored=_stored())
    assert "headshot" not in b["game_parlays"][0]["tickets"][0]["legs"][1], "a club's moneyline wears its mark"
    assert "headshot" not in b["game_bets"][0], "a club bet wears its mark"
    assert "headshot" not in b["games"][0]["injuries"][0], "an injury list's row grows no bytes"
    assert "headshot" not in b["games"][0]["scorers"][0], "a box score's row grows no bytes"
    assert b["long_shots"][0]["headshot"] == OTHER, "a row that has a face keeps it"
    assert "headshot" not in b["market_scan"]["middles"][0], "the scanner's rows wear the market's mark"
    assert "headshot" not in b["likely_census"]["held"][0], "a census is counts and reasons"


def test_a_name_two_photos_claim_keeps_its_initials_without_a_club():
    b = {"recommendations": [_leg("Josh Allen", team="BUF", headshot=ALLEN_BUF),
                             _leg("Josh Allen", team="JAX", headshot=ALLEN_JAX)],
         "most_likely": [_leg("Josh Allen", team="BUF"), _leg("Josh Allen", team="")]}
    got = boardfaces.fill_all(b, "nfl", stored=_stored())
    assert b["most_likely"][0]["headshot"] == ALLEN_BUF, "the club settles which"
    assert "headshot" not in b["most_likely"][1], "no club: initials, never the stored guess"
    assert got == {"filled": 1, "left": 1}, got


def test_the_stored_photos_are_read_once_and_only_when_needed():
    calls = []
    keep = boardfaces._stored_read_only
    boardfaces._stored_read_only = lambda sport: calls.append(sport) or _stored()
    try:
        dressed = {"recommendations": [_leg("Jared Goff", headshot=GOFF)], "most_likely": [_leg("Jared Goff")]}
        assert boardfaces.fill_all(dressed, "nfl") == {"filled": 1, "left": 0}
        assert calls == [], "the board's own photos were enough: the history is not opened"
        b = _board()
        boardfaces.fill_all(b, "nfl")
        assert calls == ["nfl"], calls
        assert b["most_likely"][1]["headshot"] == RARIDON
    finally:
        boardfaces._stored_read_only = keep


def _publish(board, label):
    root = Path(tempfile.mkdtemp())
    with contextlib.redirect_stdout(io.StringIO()) as said:
        pub, full = gate.publish(copy.deepcopy(board), root / "web" / "data" / label)
    return json.loads(Path(full).read_text()), json.loads(Path(pub).read_text()), said.getvalue()


def test_every_board_is_dressed_where_it_is_written():
    keep = boardfaces._stored_read_only
    boardfaces._stored_read_only = lambda sport: _stored()
    try:
        full, public, _ = _publish(_board(), "recommendations.json")
        assert full["likely_board"]["rows"][1]["headshot"] == RARIDON
        assert full["game_parlays"][0]["tickets"][0]["legs"][0]["headshot"] == GOFF
        assert full["sgpx"]["day"][0]["legs"][0]["headshot"] == GOFF
        assert "headshot" not in json.dumps(public.get("games")), "the free parts of the public copy are as they were"
        # CONTROL: the same board through the same publish with the pass taken away stays bare.
        keep_fill = boardfaces.fill_all
        boardfaces.fill_all = lambda result, sport, stored=None: {"filled": 0, "left": 0}
        try:
            bare, _, _ = _publish(_board(), "recommendations.json")
        finally:
            boardfaces.fill_all = keep_fill
        assert "headshot" not in bare["likely_board"]["rows"][1], "without the pass the one board draws initials"
        assert "headshot" not in bare["game_parlays"][0]["tickets"][0]["legs"][0]
    finally:
        boardfaces._stored_read_only = keep


def test_a_face_never_costs_a_publish():
    keep = boardfaces._bets_and_faces

    def boom(result):
        raise RuntimeError("boom")
    boardfaces._bets_and_faces = boom
    try:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            assert boardfaces.fill_all(_board(), "nba", stored={}) == {"filled": 0, "left": 0}
        assert "board faces skipped (nba, RuntimeError: boom)" in said.getvalue(), said.getvalue()
        full, _, printed = _publish(_board(), "nba.json")
        assert full["most_likely"][0]["player"] == "Jared Goff", "the board is written all the same"
        assert "board faces skipped (nba, RuntimeError: boom)" in printed, "and says why it has no faces"
    finally:
        boardfaces._bets_and_faces = keep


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
