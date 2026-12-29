"""Every reason under a play points the play's way, or says it does not.

Ethan, 2026-10-06, on the game page's Plays that fit: "make sure
everything here is adding up and everything we say and are doing make
sense." Kendre Miller's UNDER 29.5 rushing yards listed "Script: favored
in a shootout — everyone eats" — a reason for the over — and every under
carried the over's yardage line ("a bet on his role AND a big play").

The leans here are engine/gamescript's own, made from a line, so the words
and the direction read from them cannot part. Since 2026-12-29 a big
underdog's script lowers its receivers' catches and yards and leaves its
attempts alone; it was read as lifting all three (measured the other way).

Run directly: `python3 tests/test_a_play_s_reasons_point_its_way.py`
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.gameplan import _fit_reason, script_sign            # noqa: E402
from engine.gamescript import for_team                          # noqa: E402


def _lean(spread, total, team="DET", sport="nfl"):
    return {"lean": for_team(spread, total, "DET", "NO", team, sport)["lean"]}


SHOOTOUT = _lean(-3.0, 52.5)
CLOCK = _lean(-7.5, 49.5)
TRAIL = _lean(-7.5, 49.5, "NO")
CLOSE = _lean(-3.0, 41.5)


def test_the_script_knows_which_way_it_pushes_each_market():
    assert [script_sign(SHOOTOUT["lean"], m) for m in ("rec_yds", "receptions", "pass_att", "rush_yds")] == [1, 1, 1, 0]
    assert [script_sign(CLOCK["lean"], m) for m in ("rush_yds", "rush_att", "rush_rec_yds", "rec_yds", "pass_att")] == \
        [1, 1, 1, 0, 0], "the favorite's backs gain; its passing stays about the same"
    assert [script_sign(TRAIL["lean"], m) for m in ("rush_yds", "rush_att", "receptions", "rec_yds", "pass_yds")] == \
        [-1, -1, -1, -1, -1]
    assert [script_sign(TRAIL["lean"], m) for m in ("pass_att", "pass_cmp", "pass_td", "anytime_td")] == [0, 0, 0, 0], \
        "a team that falls behind doesn't throw more, so nothing is said for or against its attempts"
    assert script_sign(CLOSE["lean"], "rec_yds") == script_sign(_lean(0.0, 45.0)["lean"], "rec_yds") == 0
    # College says the same directions in its own numbers.
    for m in ("rush_yds", "rec_yds", "pass_att"):
        assert script_sign(_lean(-14.0, 60.0, "NO", "cfb")["lean"], m) == script_sign(TRAIL["lean"], m), m


def test_an_under_never_lists_a_script_for_the_over_as_its_reason():
    why = _fit_reason({"side": "UNDER", "market": "rush_yds", "game_script": CLOCK})
    assert not any(w.startswith("Script:") for w in why), why
    assert f"Against it — the script: {CLOCK['lean']}." in why
    # A script that backs the under is a reason for it: a big underdog's receivers get less, and it said the opposite.
    why = _fit_reason({"side": "UNDER", "market": "rec_yds", "game_script": TRAIL})
    assert any(w.startswith("Script: usually behind late") for w in why), why
    # A script that says nothing of his market is no reason for either side, so it is left off (an over listed it
    # until 2026-12-29: a receiver's catches over read "Script: … its backs run for about 6% more").
    for side in ("UNDER", "OVER"):
        for market, gs in (("rec_yds", CLOSE), ("receptions", CLOCK), ("pass_att", TRAIL), ("rush_yds", SHOOTOUT)):
            why = _fit_reason({"side": side, "market": market, "game_script": gs})
            assert not any("cript:" in w for w in why), (side, market, why)


def test_an_over_keeps_its_script_and_says_when_it_is_against():
    assert f"Script: {SHOOTOUT['lean']}." in _fit_reason(
        {"side": "OVER", "market": "receptions", "game_script": SHOOTOUT})
    for m in ("rush_yds", "receptions"):
        assert f"Against it — the script: {TRAIL['lean']}." in _fit_reason(
            {"side": "OVER", "market": m, "game_script": TRAIL}), m


def test_the_yardage_line_is_worded_for_the_side_and_the_market():
    over = _fit_reason({"side": "OVER", "market": "rec_yds"})
    under = _fit_reason({"side": "UNDER", "market": "rush_yds"})
    assert over[-1].startswith("Yardage — a bet on the role AND a big play; the catches")
    assert under[-1] == "Yardage under — one long play can beat it; the carries under is the steadier way in."


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in fns:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(fns)} tests passed.")
