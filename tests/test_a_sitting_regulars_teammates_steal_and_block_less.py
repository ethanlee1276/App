"""A sitting regular's teammates steal and block less (step AKC, 30 November 2026).

The share AJY reads (the ruled-out regulars' share of the club's points over its last ten games) moves steals and
blocks the other way: on five NBA seasons of box scores, each held out, with minutes as played, a teammate's steals a
minute ran ``1 - 0.25 * vacated`` of his recent rate and his blocks ``1 - 0.32 * vacated``, closer in every season.
Turnovers moved too little to read; only the NBA board prices these counts.

    python3 tests/test_a_sitting_regulars_teammates_steal_and_block_less.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import context as C                              # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402


def test_steals_and_blocks_drop_with_the_points_share_left():
    m, note = C.usage_factor("nba", "stl", 0.40, ["Star"])
    assert m == round(1 - 0.25 * 0.40, 4)
    assert note.startswith("Star out tonight (40% of the team's points over its last 10)") and "-10%" in note
    assert "the rest steal less a minute" in note
    b, bnote = C.usage_factor("nba", "blk", 0.40, ["Star"])
    assert b == round(1 - 0.32 * 0.40, 4) and "-13%" in bnote and "the rest block less a minute" in bnote
    assert C.usage_factor("nba", "tov", 0.30, ["Star"]) == (1.0, None), "turnovers moved too little to read"
    for league in ("cbb", "wnba"):
        for stat in ("stl", "blk"):
            assert C.usage_factor(league, stat, 0.30, ["Star"]) == (1.0, None), (league, stat)
    assert C.usage_factor("nba", "stl", 0.0, []) == (1.0, None)
    assert C.usage_factor("nba", "stl", 0.01, ["Star"]) == (1.0, None), "a drop under half a percent reads as none"


def test_its_switch_is_its_own():
    old_d, old_u = os.environ.get(C.DEFENCE_ENV), os.environ.get(C.USAGE_ENV)
    try:
        os.environ[C.DEFENCE_ENV] = "off"
        assert C.usage_factor("nba", "stl", 0.30, ["Star"]) == (1.0, None) and not C.defence_on()
        assert C.usage_factor("nba", "pts", 0.30, ["Star"])[0] > 1.0, "the points step stays on"
        os.environ.pop(C.DEFENCE_ENV, None)
        os.environ[C.USAGE_ENV] = "off"
        assert C.usage_factor("nba", "blk", 0.30, ["Star"])[0] < 1.0, "the points switch leaves it on"
        assert C.usage_factor("nba", "pts", 0.30, ["Star"]) == (1.0, None)
    finally:
        for key, old in ((C.DEFENCE_ENV, old_d), (C.USAGE_ENV, old_u)):
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old


def _prop(**kw):
    p = {"player": "A Wing", "team": "BOS", "opponent": "NYK", "market": "stl", "line": 1.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 8, "values": [2.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_reads_it_through_the_usage_slot():
    flat = project(_prop())
    down = project(_prop(usage_mult=0.92, usage_note="Star out tonight"))
    assert down["projection"] < flat["projection"]
    assert "usage" in [st.get("key") for st in (down["chain"].get("steps") or [])]
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_um, _un = (_usage_factor(args.league, prop.market, _vs, _vnames, mix=_mix)" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
