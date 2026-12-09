"""Every day a league plays, playoffs and bowls and tournaments included, falls inside the window its games are stored in.

9 December 2026, the December audit's section 3 ("Season states: every sport's in-season, off-season and playoff
states, on every board"). Two tables say when a league plays: engine/oddsplan.SEASONS, the phases the boards, the odds
plan and the league row read (the regular season, then the playoffs, the bowls, the tournaments), and
engine/seasons.SEASON_WINDOWS, the dates the ingest walks and the season a game is filed under. engine/seasons says
why they must agree: "a window that is too narrow silently drops a playoff round". Checked 9 December: they agree on
every day of 2026 and 2027 for every league; this holds them to it, and to the season a phase's day is filed under
being the season its regular season began in (a January bowl is the autumn's season, an April final the October's).

Run directly: `python3 tests/test_every_played_day_is_inside_its_ingest_window.py`
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import oddsplan, seasons  # noqa: E402


def _days(first=dt.date(2026, 1, 1), last=dt.date(2027, 12, 31)):
    d = first
    while d <= last:
        yield d
        d += dt.timedelta(days=1)


def test_every_phase_day_is_inside_the_ingest_window_of_its_season():
    outside = []
    for lg in oddsplan.SEASONS:
        if lg == "ufc":
            continue                                   # the fights run all year; no window is walked for them
        assert lg in seasons.SEASON_WINDOWS, f"{lg}: a league the boards play with no ingest window"
        for d in _days():
            phase = oddsplan.season_phase(lg, d)
            if phase is None:
                continue
            start, end = seasons.window(lg, seasons.season_of(lg, d.isoformat()))
            if not start <= d.isoformat() <= end:
                outside.append((lg, d.isoformat(), phase))
    assert not outside, outside[:10]


def test_a_postseason_day_is_filed_under_the_season_that_began_before_it():
    for lg, day, began in (("nfl", "2027-01-24", 2026), ("cfb", "2027-01-11", 2026), ("nba", "2027-05-20", 2026),
                           ("nhl", "2027-06-10", 2026), ("cbb", "2027-04-05", 2026), ("mlb", "2027-10-30", 2027),
                           ("wnba", "2027-10-05", 2027)):
        assert oddsplan.season_phase(lg, dt.date.fromisoformat(day)) not in (None, "regular"), (lg, day)
        assert seasons.season_of(lg, day) == began, (lg, day)


def test_each_league_has_a_resting_stretch_except_the_fights():
    # The off-season is a state too: each league but the UFC has days with no phase, when its board rests
    # (bugscan leaves it out of the stale boards; the league row greys its button).
    for lg in oddsplan.SEASONS:
        rest = sum(1 for d in _days(dt.date(2027, 1, 1), dt.date(2027, 12, 31)) if oddsplan.season_phase(lg, d) is None)
        assert (rest == 0) == (lg == "ufc"), (lg, rest)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
