"""A carries pick against a back's snap share that just jumped is held (step AJD, 29 November 2026).

Ethan, 29 November: "create new ideas that could help select better picks". The idea: a back's role jumps, the book
moves his carries line that week, and the board's base (his form) takes weeks to believe it. Measured: backs whose
share of the snaps rose more than ten points in their last game got more carries than the base in all ten seasons
2017-2026, and fewer in all ten when it fell (roletrendfit.py); our own 2026 carries picks against such a move went
12-33. What these hold:

  * the move is his share in the last game he played less the mean of the three he played before it, read from the
    snap counts before this week, for backs only, with four games at least;
  * "against" is an over on a share that fell more than ten points, or an under on one that rose more than ten;
  * only carries picks are held (rushing yards went 17-15, receivers showed nothing), never a game row, never a pick
    already posted; the held pick says why, in words that name no one's pronoun;
  * the NFL build reads the moves off the same snap counts as the line check and hands them to the Most Likely
    board, whose held-back list journals and grades what it holds; every other league's board is untouched.

    python3 tests/test_a_carries_pick_against_a_jumping_role_is_held.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import likelyboard as LB  # noqa: E402
from engine import roletrend as T  # noqa: E402


def _snaps(shares, who="Sam Back", team="NYJ", pos="RB"):
    return [{"game_type": "REG", "week": w, "team": team, "position": pos, "player": who, "offense_pct": s}
            for w, s in shares]


def test_the_move_is_his_last_game_against_the_three_before():
    t = T.moves(_snaps([(1, 0.40), (2, 0.50), (3, 0.60), (4, 0.80)]), before_week=5)
    k = (T._team("NYJ"), T._name("Sam Back"))
    assert t[k] == {"last": 0.8, "before": 0.5, "move": 0.3}
    # Week 5 is this week's game: not read. A missed week is skipped (his games, not the team's).
    t = T.moves(_snaps([(1, 0.4), (2, 0.5), (4, 0.6), (6, 0.3), (7, 0.9)]), before_week=7)
    assert t[k]["last"] == 0.3 and t[k]["before"] == 0.5
    assert T.moves(_snaps([(1, 0.4), (2, 0.5), (3, 0.6)]), before_week=4) == {}, "four games at least"
    assert T.moves(_snaps([(1, 0.4), (2, 0.5), (3, 0.6), (4, 0.9)], pos="WR"), before_week=5) == {}, "backs only"
    la = T.moves(_snaps([(1, 0.4), (2, 0.5), (3, 0.6), (4, 0.9)], team="LAR"), before_week=5)
    assert T.move_of(la, "LA", "Sam Back") == 0.4 and T.move_of(la, "LAR", "sam back") == 0.4
    assert T.move_of(la, "NYJ", "Sam Back") is None


def test_against_is_an_over_on_a_fall_or_an_under_on_a_rise():
    assert T.against("OVER", -0.11) and T.against("under", 0.25)
    assert not T.against("OVER", 0.30) and not T.against("UNDER", -0.30), "with the move is fine"
    assert not T.against("OVER", -0.10) and not T.against("UNDER", 0.10), "a move of ten points is level"
    assert not T.against("OVER", None)


def _table():
    return T.moves(_snaps([(1, 0.62), (2, 0.66), (3, 0.64), (4, 0.41)]), before_week=5)


def test_only_a_carries_pick_against_the_move_is_held():
    tab = _table()
    over = {"player": "Sam Back", "team": "NYJ", "market": "rush_att", "side": "OVER", "line": 14.5}
    note = T.hold_note(over, tab)
    assert note == ("held back: the back's share of the snaps fell from 64% to 41% last game, and our carries picks "
                    "against a move that size went 12-33 this season"), note
    for word in (" his ", " her ", " he ", " she "):
        assert word not in f" {note} "
    assert T.hold_note(dict(over, side="UNDER"), tab) is None, "the under goes with the move"
    assert T.hold_note(dict(over, market="rush_yds"), tab) is None, "rushing yards went 17-15: not held"
    assert T.hold_note(dict(over, market="receptions"), tab) is None
    assert T.hold_note(dict(over, kind="game"), tab) is None
    assert T.hold_note(dict(over, player="Someone Else"), tab) is None


def test_the_stamp_marks_new_picks_and_spares_a_posted_one():
    tab = _table()
    rows = [{"player": "Sam Back", "team": "NYJ", "market": "rush_att", "side": "OVER"},
            {"player": "Sam Back", "team": "NYJ", "market": "rush_att", "side": "OVER", "locked": True},
            {"player": "Sam Back", "team": "NYJ", "market": "rush_att", "side": "UNDER", "trend_hold": "stale"}]
    assert T.stamp(rows, tab) == 1
    assert rows[0]["trend_hold"].startswith("held back: the back's share")
    assert "trend_hold" not in rows[1] and "trend_hold" not in rows[2]
    assert T.stamp([dict(rows[0])], None) == 0, "no table, no hold"
    was = os.environ.get(T.HOLD_ENV)
    os.environ[T.HOLD_ENV] = "off"
    try:
        assert T.stamp([dict(rows[0])], tab) == 0, "switched off, no hold"
    finally:
        if was is None:
            os.environ.pop(T.HOLD_ENV, None)
        else:
            os.environ[T.HOLD_ENV] = was
    assert LB.held_reason({"trend_hold": "held back: x"}, {}) == "held back: x"
    assert LB.held_reason({"trend_hold": "held back: x", "locked": True}, {}) is None


def test_the_nfl_build_hands_the_moves_to_the_board():
    src = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    at = src.index("snap_trends = _rtrend.moves(_snaps, before_week=args.week)")
    assert src.index("_snaps = _lsc(args.season)") < at < src.index("_five = _olh.starting_five(_snaps") + 400, \
        "one read of the snap counts for the line check and the backs"
    assert 'result["likely_board"] = _lb.build(result, record=_rec, trends=snap_trends)' in src
    lb = (ROOT / "engine" / "likelyboard.py").read_text(encoding="utf-8")
    body = lb[lb.index("def build(result: dict"):lb.index("\ndef _past(")]
    assert "trends: dict | None = None" in body and "trend_held = _trend.stamp([pool[k] for k in order], trends)" in body
    assert body.index("_paper.stamp(") < body.index("_trend.stamp(") < body.index("why_held = held_reason(r, checks)")
    assert '"trend_held": trend_held' in body


def test_the_fit_reads_the_same_move():
    src = (ROOT / "roletrendfit.py").read_text(encoding="utf-8")
    assert "from engine import roletrend as T" in src and "T.moves(snaps, before_week=w)" in src
    assert T.RECORD == {"carries_against": (12, 33), "rushing_against": (29, 48)}
    doc = " ".join(T.__doc__.split())
    assert "in all ten seasons (×1.04 to ×1.18)" in doc and "fewer in all ten (×0.85 to ×0.99)" in doc


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
