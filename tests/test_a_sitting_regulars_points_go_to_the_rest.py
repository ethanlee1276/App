"""A sitting regular's points go to the rest (step AJY, 30 November 2026).

When a regular is ruled out the board already gives his minutes to the rotation; the shots he takes went nowhere. On
five seasons of box scores, each held out, with minutes as played: a teammate's points ran ``1 + lift * vacated``
past his recent rate, ``vacated`` the ruled-out regulars' share of the club's points over its last ten games. Closer
in every season in the NBA and college, and the combos that hold points by their points part.

    python3 tests/test_a_sitting_regulars_points_go_to_the_rest.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import context as C                              # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402

DAYS = [f"2026-11-{29 - i:02d}" for i in range(12)]          # newest first


def _hist():
    def man(team, mins, pts, games=DAYS):
        return {"team": team, "by_week": {d: {"min": mins, "pts": pts} for d in games}}
    return {"Star": man("BOS", 36.0, 30.0), "Wing": man("BOS", 32.0, 20.0), "Big": man("BOS", 30.0, 20.0),
            "Guard": man("BOS", 30.0, 20.0), "Bench": man("BOS", 12.0, 10.0),
            "Hurt Long": man("BOS", 34.0, 25.0, DAYS[8:]),             # out a while: not a regular any more
            "Other": man("NYK", 36.0, 40.0)}


def test_the_ruled_out_regulars_share_of_the_clubs_points():
    hist = _hist()
    share, names = C.vacated_share("BOS", ["Star", "Bench", "Hurt Long"], hist, DAYS)
    team = 10 * (30 + 20 + 20 + 20 + 10) + 2 * 25.0            # Hurt Long played two of the last ten, none of five
    assert names == ["Star"], "a bench man and a man out for weeks are not regulars"
    assert abs(share - 300.0 / team) < 1e-12
    assert C.vacated_share("BOS", [], hist, DAYS) == (0.0, [])
    assert C.vacated_share("BOS", ["Star"], hist, []) == (0.0, [])


def test_points_move_combos_by_their_points_part_and_nothing_else():
    m, note = C.usage_factor("nba", "pts", 0.30, ["Star"])
    assert m == round(1 + 0.235 * 0.30, 4)
    assert note.startswith("Star out tonight (30% of the team's points over its last 10)") and "+7%" in note
    mix = {"pts": 20.0, "reb": 5.0, "ast": 5.0}
    assert C.usage_factor("nba", "pra", 0.30, ["Star"], mix=mix)[0] == round(1 + 0.235 * 0.30 * 20 / 30, 4)
    assert C.usage_factor("nba", "pts_reb", 0.30, ["Star"], mix=mix)[0] == round(1 + 0.235 * 0.30 * 20 / 25, 4)
    assert C.usage_factor("cbb", "pts", 0.30, ["Star"])[0] == round(1 + 0.26 * 0.30, 4)
    for stat in ("reb", "ast", "fg3m", "reb_ast", "stl"):
        assert C.usage_factor("nba", stat, 0.30, ["Star"], mix=mix) == (1.0, None), stat
    assert C.usage_factor("wnba", "pts", 0.30, ["Star"]) == (1.0, None), "the WNBA's points were worse one season"
    assert C.usage_factor("nba", "pts", 0.0, []) == (1.0, None)


def test_the_switch_turns_it_off():
    old = os.environ.get(C.USAGE_ENV)
    try:
        os.environ[C.USAGE_ENV] = "off"
        assert C.usage_factor("nba", "pts", 0.30, ["Star"]) == (1.0, None) and not C.usage_on()
    finally:
        if old is None:
            os.environ.pop(C.USAGE_ENV, None)
        else:
            os.environ[C.USAGE_ENV] = old


def _prop(**kw):
    p = {"player": "A Wing", "team": "BOS", "opponent": "NYK", "market": "pts", "line": 20.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 8, "values": [20.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_build_hands_it_over():
    flat = project(_prop())
    up = project(_prop(usage_mult=1.07, usage_note="Star out tonight"))
    assert up["projection"] > flat["projection"]
    assert "usage" in [st.get("key") for st in (up["chain"].get("steps") or [])]
    assert "usage" not in [st.get("key") for st in (flat["chain"].get("steps") or [])]
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"usage_mult": _um, "usage_note": _un or "",' in build
    assert "_vnames = [n for n in _vnames if n != prop.player]" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
