"""A sitting regular's assists go to the rest (step AKB, 30 November 2026).

The points step (AJY) hands a ruled-out regular's share of the club's points to the men who play; the passes he makes
went nowhere. On five NBA seasons of box scores, each held out, with minutes as played: a teammate's assists ran
``1 + lift * vacated`` past his recent rate, ``vacated`` the ruled-out regulars' share of the club's ASSISTS over its
last ten games. Closer in every season for assists and for rebounds + assists by its assists part; points + assists,
the three-stat combo, college and the WNBA read as before.

    python3 tests/test_a_sitting_regulars_assists_go_to_the_rest.py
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
    def man(team, mins, pts, ast, games=DAYS):
        return {"team": team, "by_week": {d: {"min": mins, "pts": pts, "ast": ast} for d in games}}
    return {"Point": man("BOS", 34.0, 18.0, 9.0), "Wing": man("BOS", 32.0, 22.0, 3.0), "Big": man("BOS", 30.0, 16.0, 2.0),
            "Guard": man("BOS", 30.0, 14.0, 4.0), "Bench": man("BOS", 12.0, 6.0, 2.0),
            "Other": man("NYK", 36.0, 40.0, 12.0)}


def test_the_ruled_out_regulars_share_of_the_clubs_assists():
    hist = _hist()
    share, names = C.vacated_share("BOS", ["Point", "Bench"], hist, DAYS, stat="ast")
    assert names == ["Point"], "a bench man is not a regular"
    assert abs(share - 90.0 / 200.0) < 1e-12                    # 10 x 9 of 10 x (9 + 3 + 2 + 4 + 2)
    pts_share, _ = C.vacated_share("BOS", ["Point"], hist, DAYS)
    assert abs(pts_share - 180.0 / 760.0) < 1e-12, "the points share is read as before"


def test_assists_and_rebounds_plus_assists_move_and_nothing_else():
    m, note = C.assist_factor("nba", "ast", 0.45, ["Point"])
    assert m == round(1 + 0.19 * 0.45, 4)
    assert note.startswith("Point out tonight (45% of the team's assists over its last 10)") and "+9%" in note
    mix = {"pts": 20.0, "reb": 6.0, "ast": 4.0}
    assert C.assist_factor("nba", "reb_ast", 0.45, ["Point"], mix=mix)[0] == round(1 + 0.19 * 0.45 * 4 / 10, 4)
    for stat in ("pts", "reb", "fg3m", "pra", "pts_ast", "pts_reb", "stl"):
        assert C.assist_factor("nba", stat, 0.45, ["Point"], mix=mix) == (1.0, None), stat
        assert not C.assist_reads("nba", stat), stat
    for league in ("cbb", "wnba"):
        assert C.assist_factor(league, "ast", 0.45, ["Point"]) == (1.0, None), league
        assert not C.assist_reads(league, "ast"), league
    assert C.assist_reads("nba", "ast") and C.assist_reads("nba", "reb_ast")
    assert C.assist_factor("nba", "ast", 0.0, []) == (1.0, None)
    assert C.assist_factor("nba", "reb_ast", 0.45, ["Point"]) == (1.0, None), "a combo needs his mix"


def test_the_points_step_still_leaves_both_markets_alone():
    mix = {"pts": 20.0, "reb": 6.0, "ast": 4.0}
    for stat in ("ast", "reb_ast"):
        assert C.usage_factor("nba", stat, 0.30, ["Point"], mix=mix) == (1.0, None), stat


def test_the_switch_turns_it_off():
    old = os.environ.get(C.ASSIST_ENV)
    try:
        os.environ[C.ASSIST_ENV] = "off"
        assert C.assist_factor("nba", "ast", 0.45, ["Point"]) == (1.0, None)
        assert not C.assist_on() and not C.assist_reads("nba", "ast")
    finally:
        if old is None:
            os.environ.pop(C.ASSIST_ENV, None)
        else:
            os.environ[C.ASSIST_ENV] = old


def _prop(**kw):
    p = {"player": "A Wing", "team": "BOS", "opponent": "NYK", "market": "ast", "line": 4.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 8, "values": [4.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_build_hands_it_over():
    flat = project(_prop())
    up = project(_prop(usage_mult=1.08, usage_note="Point out tonight (45% of the team's assists over its last 10)"))
    assert up["projection"] > flat["projection"]
    assert "usage" in [st.get("key") for st in (up["chain"].get("steps") or [])]
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "if _assist_reads(args.league, prop.market):" in build
    assert '_days.get(h["team"]) or [], stat="ast")' in build
    assert "_anames = [n for n in _anames if n != prop.player]" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
