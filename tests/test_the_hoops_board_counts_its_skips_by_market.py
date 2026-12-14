"""The basketball boards count their skipped props by market, with the way the model leans where the model and
market gap kills them (engine/nba/pipeline._skips_by_market, 14 December 2026).

The owner: "every game report and all parlays and all picks is either just rebounds or assists or steals". On the
NBA board of 14 December the books quoted 114 players' threes on both sides (engine/propmenu's count per market) and 15
threes reached Most Likely, where every other market kept most of its quotes; all 187 of the board's skips were "model
and market disagree" (the humility clamp: past 12 points apart, an input is wrong). The census said why props died and
never which market; now each skipped prop is counted under its market, with the clamp's share and the mean gap on the
over (our over's chance less the market's).

    python3 tests/test_the_hoops_board_counts_its_skips_by_market.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.hoops import NBA                                              # noqa: E402
from engine.nba.pipeline import _skips_by_market, run_nba_slate           # noqa: E402


def _prop(player, **kw):
    base = {"player": player, "team": "DET", "opponent": "BKN", "market": "pts",
            "line": 15.5, "over_odds": -110, "under_odds": -110,
            "book": "FanDuel", "minutes": [30, 29, 31, 28, 30],
            "values": [16, 14, 18, 12, 15], "is_starter": True,
            "spread": -3.0, "is_favorite": True, "rest": "1day", "freshness": 0.5}
    base.update(kw)
    return base


def test_each_skip_is_counted_under_its_market_with_the_clamps_lean():
    props = [
        # threes far over a line the book prices even: the model's over is far above the market's
        _prop("Shooter A", market="fg3m", line=0.5, values=[5, 6, 5, 6, 5]),
        _prop("Shooter B", market="fg3m", line=0.5, values=[6, 5, 6, 5, 6]),
        # points far under a line the book prices even: the model's over is far below the market's
        _prop("Scorer C", line=30.5, values=[8, 9, 7, 8, 9]),
        # one game: a thin sample, skipped before any price is read
        _prop("Thin D", market="fg3m", minutes=[22], values=[2], is_starter=False),
        # a prop the board prices
        _prop("Plain E"),
    ]
    r = run_nba_slate(props, tune=NBA)
    got = r["skips_by_market"]
    assert set(got) == {"fg3m", "pts"}, got
    assert got["fg3m"]["skipped"] == 3 and got["fg3m"]["disagree"] == 2, got
    assert got["fg3m"]["over_gap"] > 0.12, "the model's over far above the market's"
    assert got["pts"] == {"skipped": 1, "disagree": 1, "over_gap": got["pts"]["over_gap"]}, got
    assert got["pts"]["over_gap"] < -0.12, "the model's over far below the market's"
    # the same skips the census counts, every one of them under a market
    assert sum(v["skipped"] for v in got.values()) == r["counts"]["skipped"] == 4, (got, r["counts"])
    assert r["gate_census"].get("model and market disagree by") == 3, r["gate_census"]


def test_a_count_and_a_mean_never_a_prop():
    r = run_nba_slate([_prop("Shooter A", market="fg3m", line=0.5, values=[5, 6, 5, 6, 5])], tune=NBA)
    text = json.dumps(r["skips_by_market"])
    assert "Shooter" not in text and "line" not in text and "odds" not in text, text


def test_control_no_clamp_kill_is_no_lean_and_no_skip_is_no_row():
    assert _skips_by_market([{"kind": "skip", "why": "thin sample", "stat": "ast"}]) == \
        {"ast": {"skipped": 1, "disagree": 0, "over_gap": None}}
    assert _skips_by_market([{"kind": "skip", "why": "thin sample"}]) == {}, "a skip with no market is not guessed"
    assert run_nba_slate([_prop("Plain E")], tune=NBA)["skips_by_market"] == {}


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
