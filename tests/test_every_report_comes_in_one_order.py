"""Every league's game report comes in one order, under one set of names (7 December 2026).

Ethan: "I feel like those [game report pages] look different between sports, so we need to fix that. Make sure
everything matches visually as well." Each league's report listed its sections in its own order (basketball: the
facts, the line, how the game should go, the matchup, the absences, the players, the last meeting...; hockey: the
watch before the injuries and the last meeting after both; baseball: the weather before the injuries), and the same
section went by two names ("Injuries" and "Injuries and availability", "The last meeting" and "When they last met").
What these hold (engine/gamereport.REPORT_ORDER, report_order; engine/leaguereport):
  * every league's sections are shown in the NFL's order, the report Ethan calls dialed in, each league's own
    sections in the NFL's places, and the NFL's own order is unchanged by it;
  * a section the order does not name keeps its place after the named ones;
  * the sections are still written in each league's own order (only the showing moves), and the same section has
    one name in every league.

    python3 tests/test_every_report_comes_in_one_order.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as R  # noqa: E402
from engine import leaguereport as L  # noqa: E402


def _keys(fns):
    """The section keys a tuple of section builders writes, read off each builder's own source."""
    import inspect
    import re
    out = []
    for fn in fns:
        if fn is R.sec_parlays:
            out.append("parlays")
            continue
        m = re.findall(r'_section\("([a-z_]+)"', inspect.getsource(fn))
        assert m, fn.__name__
        out.append(m[0])
    return out


def test_the_nfls_own_order_is_the_order():
    nfl = _keys(R.SECTIONS)
    assert list(R.report_order({k: k for k in nfl})) == nfl, "the NFL's report reads as it did"
    assert set(nfl) <= set(R.REPORT_ORDER)


def test_every_leagues_sections_sit_in_the_nfls_places():
    for name, (fns, _short) in (("nba", L.NBA), ("nhl", L.NHL), ("mlb", L.MLB)):
        keys = _keys(fns)
        assert set(keys) <= set(R.REPORT_ORDER), (name, set(keys) - set(R.REPORT_ORDER))
        shown = list(R.report_order({k: k for k in keys}))
        rank = [R.REPORT_ORDER.index(k) for k in shown]
        assert rank == sorted(rank), (name, shown)
        # the common landmarks in the NFL's places: the facts, the line, who is out, the players, the parlays, the end
        common = [k for k in shown if k in ("facts", "meetings", "market", "injuries", "watch", "parlays", "before")]
        nfl = [k for k in R.REPORT_ORDER if k in common]
        assert common == nfl, (name, common)
    assert list(R.report_order({"facts": 1, "zzz": 2, "before": 3, "aaa": 4})) == ["facts", "before", "zzz", "aaa"]


def test_finish_shows_the_order_and_still_writes_each_leagues_own():
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    i = src.index("def finish(c: Ctx, sections_fns, short_fn) -> dict:")
    body = src[i:src.index("\ndef ", i + 10)]
    assert "    for fn in sections_fns:\n" in body, "written in the league's own order"
    assert body.index("_parlays_from_picks(c, built)") < body.index("    built = report_order(built)\n") \
        < body.index("    short = short_fn(c, built)")


def test_one_name_a_section():
    lr = (ROOT / "engine" / "leaguereport.py").read_text(encoding="utf-8")
    gr = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert '_section("injuries", "Injuries"' not in lr.replace('"Injuries and availability"', "")
    assert lr.count('_section("injuries", "Injuries and availability"') == 3
    assert '"The last meeting"' not in lr and lr.count('_section("meetings", "When they last met"') == 2
    assert '_section("injuries", "Injuries and availability"' in gr
    assert '_section("meetings", "When they last met"' in gr


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
