"""Hockey's Most Likely picks need a price our own number says is fair (28 December 2026).

The owner: "most likely picks have been struggling ... figure out what works, what doesn't, what we can filter in, filter
out". Of hockey's 5,304 settled Most Likely picks the 2,198 whose price our own chance covered made 44 units and the
3,106 whose price it did not lost 93, in both halves of the season (engine/likely.VALUE_FLOOR). What these hold:

  * a new hockey pick priced above our own number is no pick, and the list says so in its counts;
  * a pick already posted stays, whatever its price does after;
  * the reports' parlays and the Pick of the Day still see the row, where they see the ones the seat caps drop;
  * every other league, and the switch off, are as they were.

    python3 tests/test_a_hockey_likely_pick_needs_a_fair_price.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import likely as K  # noqa: E402

FAIR = {"player": "A Fair", "team": "NYR", "market": "sog", "side": "OVER", "line": 2.5, "model_prob": 0.66, "odds": -190}
DEAR = {"player": "B Dear", "team": "BOS", "market": "sog", "side": "OVER", "line": 1.5, "model_prob": 0.66, "odds": -210}


def _build(rows, sport="nhl", previous=None, env="on"):
    """The list from rows the prop maker has already read: (the players on it, the rows it hands back, its counts)."""
    real, was = K.from_prop, os.environ.get(K.VALUE_FLOOR_ENV)
    K.from_prop = lambda row, *_a, **_k: dict(row)
    os.environ[K.VALUE_FLOOR_ENV] = env
    try:
        cut, kinds = [], {}
        full = [dict({"kind": "prop", "book": "FanDuel", "implied_prob": 0.65, "market_label": "Shots", "reasons": []}, **r)
                for r in rows]
        got = K.build(full, sport=sport, cut=cut, census_by_kind=kinds, previous=previous, now="2026-12-28T22:00:00Z")
        return got, cut, kinds
    finally:
        K.from_prop = real
        os.environ.pop(K.VALUE_FLOOR_ENV) if was is None else os.environ.__setitem__(K.VALUE_FLOOR_ENV, was)


def _who(rows):
    return sorted(r["player"] for r in rows)


def test_the_price_is_asked_in_our_own_numbers():
    # 66% at -190 comes to 1.007, at -210 to 0.974; the bar is .99, and a plus price is read the same way.
    assert not K.too_dear(FAIR, "nhl") and K.too_dear(DEAR, "nhl")
    assert not K.too_dear(dict(FAIR, model_prob=.45, odds=125), "nhl") and K.too_dear(dict(FAIR, model_prob=.43, odds=125), "nhl")
    # What cannot be read is another bar's to refuse.
    assert not K.too_dear({"model_prob": None, "odds": -200}, "nhl") and not K.too_dear({"model_prob": .5}, "nhl")


def test_a_new_pick_priced_above_our_number_is_no_pick():
    got, cut, kinds = _build([FAIR, DEAR])
    assert _who(got) == ["A Fair"], _who(got)
    assert _who(cut) == ["B Dear"], "the parlays and the Pick of the Day still see it"
    assert kinds["prop"]["refused"].get(K.DEAR_WORDS) == 1, kinds["prop"]


def test_a_posted_pick_stays_when_its_price_gets_dearer():
    first, _c, _k = _build([dict(DEAR, odds=-185)])
    assert _who(first) == ["B Dear"]
    again, cut, _k = _build([DEAR, dict(FAIR, player="C New", odds=-215)], previous={"rows": first})
    assert _who(again) == ["B Dear"] and _who(cut) == ["C New"]


def test_other_leagues_and_the_switch_off_are_as_they_were():
    for sport in ("nba", "cbb", "nfl", "cfb", "mlb"):
        assert not K.too_dear(DEAR, sport), sport
    got, cut, _k = _build([FAIR, DEAR], env="off")
    assert _who(got) == ["A Fair", "B Dear"] and not cut


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
