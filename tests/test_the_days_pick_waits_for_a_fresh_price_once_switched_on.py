"""Switched on, the Pick of the Day is never named off a price more than six hours old. It ships switched off.

The rule is from 14 October 2026 (docs/PICK_OF_THE_DAY.md, 3l) and was lost on 16 December, when the Likely pick took
the selection over and never asked. 30 December: with the feed's credits gone, a fixture NBA board put a Pick of the
Day on the record off a price 40 hours old. It changes which pick goes up, so it waits for the owner's word.

    python3 tests/test_the_days_pick_waits_for_a_fresh_price_once_switched_on.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.pop("QB_LIKELY_POTD", None)
os.environ.pop("QB_POTD_FRESH_PRICE", None)

from engine import likelypotd, potd                                      # noqa: E402

T = __import__("test_the_shadow_book_logs_gaps_and_a_likely_pick")
HOUR = 3600
# T.NOW is 20:00Z on 8 December 2026.
OLD, NEW = "2026-12-08T11:00:00Z", "2026-12-08T19:00:00Z"


def _named(*rows):
    pick, why = T.SH.likely_pick(T._result([], board=list(rows)), "nba", now=T.NOW)
    return (pick or {}).get("player"), why


class _On:
    def __enter__(self):
        likelypotd.FRESH_PRICE_ONLY = True

    def __exit__(self, *a):
        likelypotd.FRESH_PRICE_ONLY = False


def test_it_ships_off_and_the_first_row_is_the_pick_as_before():
    assert likelypotd.FRESH_PRICE_ONLY is False, "the owner's word first, then this line"
    assert _named(T._brow("Old", -120, price_age_s=9 * HOUR), T._brow("Fresh", -120, price_age_s=60))[0] == "Old"


def test_on_an_old_price_is_passed_over_for_the_next_row():
    with _On():
        assert _named(T._brow("Old", -120, price_age_s=9 * HOUR), T._brow("Fresh", -120, price_age_s=60))[0] == "Fresh"
        assert _named(T._brow("Just bought", -120))[0] == "Just bought"          # a row with no age came with this build
        assert _named(T._brow("At the bar", -120, price_age_s=6 * HOUR))[0] == "At the bar"


def test_on_a_pick_already_up_is_asked_about_todays_price():
    up = dict(locked=True, price_age_s=60)                                       # a minute old when it went up
    with _On():
        assert _named(T._brow("Up, old now", -120, now_priced_at=OLD, **up), T._brow("Next", -120))[0] == "Next"
        assert _named(T._brow("Up, fresh", -120, now_priced_at=NEW, **up))[0] == "Up, fresh"
        assert _named(T._brow("Up, not said", -120, **up))[0] == "Up, not said"


def test_on_a_day_of_old_prices_names_none_and_says_why():
    with _On():
        got = potd.build_likely(T._result([], board=[T._brow("Old", -120, price_age_s=40 * HOUR)]), "nba", "2026-12-08",
                                now=T.NOW)
    assert got["pick"] is None
    assert got["note"] == ("No pick today: our newest prices are more than six hours old, and the pick goes up when "
                           "fresh ones come in"), got["note"]


def test_the_box_can_switch_it_either_way():
    try:
        for said, want in (("on", True), ("1", True), ("off", False), ("", False)):
            os.environ[likelypotd.FRESH_PRICE_ENV] = said
            assert likelypotd.fresh_price_only() is want, said
        with _On():
            assert likelypotd.fresh_price_only() is True
            os.environ[likelypotd.FRESH_PRICE_ENV] = "off"
            assert likelypotd.fresh_price_only() is False
    finally:
        os.environ.pop(likelypotd.FRESH_PRICE_ENV, None)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
