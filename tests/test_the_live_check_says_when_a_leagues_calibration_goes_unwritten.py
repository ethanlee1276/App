"""The live check says when a league in season has gone weeks without its calibration being refitted (14 December 2026).

The NBA's threes went missing from its board: the 12-point clamp killed 97 of the 114 threes the books quoted both
ways, and the calibration under them was the one fitted on 17 October. The league's weekly refit had finished round
after round while its temperature step wrote none of its eleven markets, and nothing said so: the bug scan's fit ages
read each store's file date, and the calibration store is shared, rewritten every week by college's fit and the NFL's.
These hold (engine/deepfit, launch, engine/livecheck):

  * `temperature_ages` gives each league's calibration fit days (newest, oldest), counting only calibrate.py's own
    entries (basis "history", or none): not the journal fitter's, the book fitter's, or the alternate rungs' keys;
  * an entry with no day is counted as undated, and a store that will not read gives {};
  * the heartbeat's weekly deep refit carries it (`_temperatures_public`);
  * the live check warns for a league in season whose newest fit is older than TEMPS_STALE_DAYS, and says nothing for
    a league out of season or one refitted inside the window;
  * and it warns for a league whose OLDEST fit is past the same bar while its newest is inside it (15 December 2026):
    reading the newest alone, the rule fell silent the moment one market was written, and that is exactly where the
    NBA stood that morning — newest the 15th, oldest still 17 October, seven of its eleven markets on the old fit.

Run directly: `python3 tests/test_the_live_check_says_when_a_leagues_calibration_goes_unwritten.py`
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import deepfit as D       # noqa: E402
from engine import livecheck as LC    # noqa: E402


def _store(entries: dict) -> str:
    d = tempfile.mkdtemp()
    p = os.path.join(d, "calibration.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(entries, fh)
    return p


STORE = {
    "nba:fg3m": {"temperature": 1.1, "fitted_at": "2026-10-17", "basis": "history"},
    "nba:reb": {"temperature": 0.9, "fitted_at": "2026-10-17"},
    "nba:reb@ladder": {"temperature": 1.0, "fitted_at": "2026-12-13", "basis": "history"},
    "nba:ast": {"temperature": 1.0, "fitted_at": "2026-12-12", "basis": "journal"},
    "cbb:pts": {"temperature": 1.0, "fitted_at": "2026-11-29", "basis": "history"},
    "cbb:ast": {"temperature": 1.0, "basis": "history"},
    "nfl:receptions": {"temperature": 1.0, "fitted_at": "2026-12-10", "basis": "book"},
    "mlb:hits": {"temperature": 1.0, "fitted_at": "2026-09-20", "basis": "history"},
}


def test_each_league_reads_its_own_fits_and_nobody_elses():
    got = D.temperature_ages(cal_path=_store(STORE))
    # by_market joined on 2026-12-21 so the warning can name the markets left behind; the counts and the two days
    # are unchanged, and each league's own markets are named, the other leagues' never.
    assert got["nba"] == {"markets": 2, "newest": "2026-10-17", "oldest": "2026-10-17", "undated": 0,
                          "by_market": {"fg3m": "2026-10-17", "reb": "2026-10-17"}}, got["nba"]
    assert got["cbb"] == {"markets": 2, "newest": "2026-11-29", "oldest": "2026-11-29", "undated": 1,
                          "by_market": {"ast": None, "pts": "2026-11-29"}}, got["cbb"]
    assert "nfl" not in got, "the book fitter's entries are not the temperature step's"
    assert got["mlb"]["newest"] == "2026-09-20"
    assert D.temperature_ages(cal_path=os.path.join(tempfile.mkdtemp(), "none.json")) == {}


def test_the_heartbeat_carries_them_on_the_weekly_deep_refit():
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert 'jobs["deepfit"]["temperatures"] = temps' in src and "def _temperatures_public()" in src
    assert "D.temperature_ages()" in src


def _warnings(temps: dict, season: set, today="2026-12-14"):
    now = dt.datetime.fromisoformat(today + "T12:00:00").timestamp()
    hb = {"weekly": {"deepfit": {"exit": 0, "ended": today + "T10:57:31", "last": "deep refit: round of x: done",
                                 "temperatures": temps}}}
    return [p for p in LC._weekly(hb, now, {"season": season}) if "calibration was" in p["what"]]


def test_a_league_in_season_weeks_without_a_fit_is_a_warning():
    temps = D.temperature_ages(cal_path=_store(STORE))
    got = _warnings(temps, {"nba", "cbb", "nfl"})
    assert len(got) == 1 and got[0]["level"] == LC.WARN, got
    what = got[0]["what"]
    assert "The NBA's calibration was last fitted on 2026-10-17, 58 days ago" in what, what
    assert "none of its 2 markets since" in what, what


def test_a_market_left_behind_is_named_though_the_league_was_refitted_today():
    """The NBA as the live site had it on 15 December: refitted that day, its oldest market still October's."""
    got = _warnings({"nba": {"markets": 11, "newest": "2026-12-14", "oldest": "2026-10-17", "undated": 0}},
                    {"nba"}, today="2026-12-14")
    assert len(got) == 1 and got[0]["level"] == LC.WARN, got
    what = got[0]["what"]
    assert "refitted on 2026-12-14, but the oldest of its 11 markets is still the fit of 2026-10-17, 58 days old" \
        in what, what
    assert "leaving the rest on an old fit" in what, what


def test_a_league_whose_markets_were_all_written_says_nothing_either_way():
    assert _warnings({"nba": {"markets": 11, "newest": "2026-12-14", "oldest": "2026-12-01", "undated": 0}},
                     {"nba"}, today="2026-12-14") == [], "13 days is inside the window"


def test_a_league_weeks_behind_on_both_is_said_once():
    """A league nothing has written at all reads as the one finding, not two."""
    got = _warnings({"nba": {"markets": 11, "newest": "2026-10-17", "oldest": "2026-10-17", "undated": 0}},
                    {"nba"}, today="2026-12-14")
    assert len(got) == 1 and "none of its 11 markets since" in got[0]["what"], got


def test_a_league_out_of_season_or_inside_the_window_says_nothing():
    temps = D.temperature_ages(cal_path=_store(STORE))
    assert _warnings(temps, {"cbb", "mlb"} - {"mlb"}) == [], "college's 15 days are inside the window"
    assert _warnings(temps, set()) == [], "MLB at rest is not asked"
    assert LC.TEMPS_STALE_DAYS == 21
    assert _warnings({"nba": {"markets": 11, "newest": None, "oldest": None, "undated": 11}}, {"nba"}) == []


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
