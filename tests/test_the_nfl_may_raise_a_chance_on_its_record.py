"""The record may raise an NFL Most Likely chance toward its price (the owner, 14 December 2026).

"Yes turn on NFL raises." The NFL's Most Likely anytime-touchdown picks went 53-17 (75.7%) where we said 60.1%,
+17% at their prices, over 70 picks and two weeks. The record's correction (engine/likelycal) could only lower an
NFL chance, so it could never show what those picks win; the NBA and hockey have been allowed to raise since 21
November. These hold:

  * the NFL is a league whose record may raise a chance, and its agreement correction runs; college football stays
    lowering only; `QB_RECORD_RAISES=off` and `QB_RECORD_AGREE=off` still hold the NFL back without a deploy;
  * an NFL pick whose group's correction says so rises toward the price (never above it) and says so;
  * the fit learns to raise from an NFL record whose picks beat what we said, and learns nothing from one whose
    picks won what we said: nothing is raised that the record has not earned.

Run directly: `python3 tests/test_the_nfl_may_raise_a_chance_on_its_record.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import likelycal as LC            # noqa: E402


def test_the_nfl_raises_and_college_football_does_not():
    assert LC.raises("nfl") and LC.agree_on("nfl"), "the NFL may raise, and its agreement correction runs"
    assert LC.raises("NFL"), "the league's name in any case"
    assert not LC.raises("cfb") and not LC.agree_on("cfb"), "college football stays lowering only"
    for name, check in (("QB_RECORD_RAISES", LC.raises), ("QB_RECORD_AGREE", LC.agree_on)):
        os.environ[name] = "off"
        try:
            assert not check("nfl"), name
        finally:
            os.environ.pop(name, None)


def test_an_nfl_touchdown_pick_rises_toward_its_price_and_says_so():
    store = {"nfl": {"groups": {"list|over": {"k": 0.5, "n": 70, "hit": 0.757, "claimed": 0.601}}}}
    row = {"player": "X", "market": "anytime_td", "side": "OVER", "odds": -200, "model_prob": 0.60,
           "sources": ["likely"]}
    q = LC.price_chance(-200)
    assert LC.apply([row], "nfl", store, agree={}) == 1
    assert 0.60 < row["model_prob"] <= q + 1e-9, (row["model_prob"], q)
    assert abs(row["model_prob"] - round(LC.shrink(0.60, q, 0.5, up=True), 4)) < 1e-9
    assert row["board_raw_prob"] == 0.60 and "where we said" in row.get("cal_note", ""), row


def test_the_fit_raises_only_what_the_nfl_record_earned():
    beat, held = [], []
    for i in range(200):                       # we said 60%, the price 64%; they hit 76% / 60%
        beat.append({"group": "list|over", "market": "anytime_td", "p": 0.60, "q": 0.64, "won": i % 100 < 76,
                     "game": f"g{i // 2}"})
        held.append({"group": "list|over", "market": "anytime_td", "p": 0.60, "q": 0.64, "won": i % 100 < 60,
                     "game": f"g{i // 2}"})
    up = LC.fit_groups(beat, up=LC.raises("nfl"))["list|over"]
    assert LC.shrink(0.60, 0.64, up["k"], up=True) > 0.60, up
    flat = LC.fit_groups(held, up=LC.raises("nfl"))["list|over"]
    assert abs(LC.shrink(0.60, 0.64, flat["k"], up=True) - 0.60) < 0.02, flat


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
