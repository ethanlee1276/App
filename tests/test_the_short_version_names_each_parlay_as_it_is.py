"""A report's short version names each parlay as what it is (28 December 2026).

Every league's games post two-leg parlays of player props, and the card's line for one said "The touchdown pair":
an NBA report read "The touchdown pair: Jokic over 24.5 points + ...". So the three-leg one is the parlay, the
two-leg one is the two-leg parlay, and only a pair of scorers is the touchdown pair (football) or the scorer pair
(hockey).

    python3 tests/test_the_short_version_names_each_parlay_as_it_is.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as G  # noqa: E402


def _built(*kinds):
    item = {"price_line": "36% by our numbers · fair +178 · take it at +192 or better",
            "legs": [{"pick": "Player A over 24.5 points"}, {"pick": "Player B over 5.5 assists"}]}
    return {"parlays": {"blocks": [{"type": "h", "text": "x"}]
                        + [{"type": "parlays", "kind": k, "items": [item]} for k in kinds]}}


def _heads(sport, *kinds):
    return [line.split(":", 1)[0] for line in G._card_parlay(_built(*kinds), sport)]


def test_each_kind_has_its_own_name_in_every_league():
    for sport in ("nba", "cbb", "wnba", "mlb"):
        assert _heads(sport, "three", "two") == ["The parlay", "The two-leg parlay"], sport
    assert _heads("nfl", "three", "two", "scorers") == ["The parlay", "The two-leg parlay", "The touchdown pair"]
    assert _heads("cfb", "scorers") == ["The touchdown pair"]
    assert _heads("nhl", "three", "two", "scorers") == ["The parlay", "The two-leg parlay", "The scorer pair"]


def test_the_line_still_carries_its_legs_and_price_and_skips_the_long_shots():
    got = G._card_parlay(_built("two", "scorers3"), "nba")
    assert got == ["The two-leg parlay: Player A over 24.5 points + Player B over 5.5 assists — "
                   "36% by our numbers; take it at +192 or better"], got


def test_the_card_tells_it_which_league_it_is_writing_for():
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert "_card_parlay(built, c.sport)" in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
