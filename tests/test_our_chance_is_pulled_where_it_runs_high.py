"""Our chance is pulled partway toward even where the record says it runs high (step AJB, 29 November 2026).

Ethan's answer, 29 November: "1 and 2 yes". The test on the public Record: NFL yardage unders (Edge, 223 picks)
said 57.4% and hit 52.5%, college passing yards (Edge, 206) said 59.2% and hit 54.9%, and moving our chance for the
side we picked a quarter of the way toward even fit both better; NBA points overs, NFL yardage overs and Most
Likely's NFL yardage overs were honest already and are not moved. What these hold:

  * the pull is 25% in probit units for those groups and nothing for any other (engine/sidepull.PULL), never past
    50%, a number that is not one left alone;
  * the Edge card pulls the side it picked, after the selection haircut, its edge moving with it;
  * Most Likely pulls a number it priced itself (its fit, an anchored card's raw read, a rung of its ladder, a
    posted pick's chance today) inside its league, and leaves the Edge card's already-pulled chance as it is, so
    no number is pulled twice; outside a league's board nothing moves;
  * the input check prices in the board's league.

    python3 tests/test_our_chance_is_pulled_where_it_runs_high.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import likely as LK  # noqa: E402
from engine import sidepull as S  # noqa: E402


def test_the_groups_and_how_far():
    assert set(S.PULL) == {("nfl", "rec_yds", "UNDER"), ("nfl", "rush_yds", "UNDER"), ("nfl", "pass_yds", "UNDER"),
                           ("nfl", "rush_rec_yds", "UNDER"), ("cfb", "pass_yds", "OVER"),
                           ("cfb", "pass_yds", "UNDER")}
    assert all(k == 0.25 for k in S.PULL.values())
    assert round(S.pulled("nfl", "rec_yds", "UNDER", 0.60), 4) == 0.5753
    assert round(S.pulled("nfl", "rec_yds", "under", 0.574), 4) == 0.5556, "the test's own average pick"
    assert S.pulled("nfl", "rec_yds", "OVER", 0.60) == 0.60, "the overs were honest"
    assert S.pulled("nba", "pts", "OVER", 0.60) == 0.60 and S.pulled("nfl", "receptions", "UNDER", 0.6) == 0.6
    assert round(S.pulled("cfb", "pass_yds", "OVER", 0.70), 4) == 0.653
    assert round(S.pulled("cfb", "pass_yds", "UNDER", 0.45), 4) == 0.4625, "toward even from either side"
    for p in (0.51, 0.75, 0.95):
        assert 0.5 < S.pulled("nfl", "pass_yds", "UNDER", p) < p, "never past even"
    assert S.pulled("nfl", "rec_yds", "UNDER", None) is None and S.pulled("nfl", "rec_yds", "UNDER", "x") == "x"


def test_the_edge_card_pulls_the_side_it_picked():
    src = (ROOT / "engine" / "betting.py").read_text(encoding="utf-8")
    at = src.index("        hit, edge = apply_selection(hit, edge, sport)      # see apply_selection")
    seg = src[at:at + 700]
    assert "_cut = _side_pulled(sport, prop.market, side, hit)" in seg
    assert "hit, edge = _cut, edge + (_cut - hit)" in seg, "the edge moves with the hit; the fair is untouched"
    assert seg.index("_side_pulled(") < seg.index("raw_out = hit_raw"), "after the side is chosen, before the card"


def _row(**kw):
    return dict({"player": "A Back", "market": "rush_yds", "side": "UNDER", "line": 60.5, "projection": 55.0,
                 "proj_std": 18.0, "hit_prob": 0.6, "has_market": True}, **kw)


def test_most_likely_pulls_what_it_priced_itself_in_its_league():
    plain = LK._prob_at(_row(), "rush_yds", "under", 60.5)
    with S.league("nfl"):
        here = LK._prob_at(_row(), "rush_yds", "under", 60.5)
        over = LK._prob_at(_row(), "rush_yds", "over", 60.5)
        # The Edge card's own chance is pulled already (engine/betting): the main line's shown number keeps it.
        edge_main = LK._main_shown(_row(), "rush_yds")
        anchored = LK._main_shown(_row(sharp_anchored=True, raw_prob=0.6), "rush_yds")
    with S.league("nba"):
        elsewhere = LK._prob_at(_row(), "rush_yds", "under", 60.5)
    assert plain == elsewhere, "outside the league's board nothing moves"
    assert here == round(S.pulled("nfl", "rush_yds", "UNDER", plain), 4) and here < plain
    assert over == round(1 - plain, 4), "the over is not pulled"
    assert edge_main == 0.6, "not pulled twice"
    assert round(anchored, 4) == 0.5753, "an anchored card's raw read is the board's own"


def test_the_ladder_and_the_board_price_inside_their_league():
    src = (ROOT / "engine" / "likely.py").read_text(encoding="utf-8")
    for head in ("def build(", "def past_cap_rows(", "def from_prop("):
        at = src.index(head)
        assert src[:at].endswith("@_in_league\n"), head
    assert getattr(LK.build, "__wrapped__", None) is not None
    at = src.index("def rungs(")
    body = src[at:src.index("\ndef ", at + 10)]
    assert 'if source != "sharp":' in body and "p = pulled_here(market, side, p)" in body, \
        "a rung our curve priced is pulled; a sharp book's fair is not ours to move"
    at = src.index("def from_prop(")
    body = src[at:src.index("\ndef ", at + 10)]
    assert 'if source == "mixture" or (row.get("sharp_anchored") and row.get("raw_prob") is not None):' in body
    ic = (ROOT / "engine" / "inputcheck.py").read_text(encoding="utf-8")
    assert "with _league(sport):\n            w = wiring(board)" in ic, "the input check prices as the board did"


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
