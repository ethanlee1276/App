"""The owner's phone says when the odds feed or one of the NFL's own tables has stopped.

30 December 2026, the audit of what happens when something breaks. A feed that fails, or changes its page, is answered
with its last good copy, which is right and which nobody was told about: the odds feed could refuse every ask for a day,
or nflverse rename a column and the NFL's board stand on the same week's stats until February, with every check green.

    python3 tests/test_the_owner_hears_when_a_feed_stops.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import oddsbudget, owneralerts as OA, ownerdesk as OD         # noqa: E402
from engine.sources import espninjuries, fetch as F, oddsapi             # noqa: E402

URL = "https://api.the-odds-api.com/v4/sports/basketball_nba/odds?apiKey=SECRETKEY&markets=h2h"
GAMES = [{"id": "1", "sport_key": "basketball_nba", "commence_time": "2026-12-31T00:00:00Z", "home_team": "A",
          "away_team": "B", "bookmakers": [{"key": "draftkings", "title": "DraftKings", "markets": [
              {"key": "h2h", "outcomes": [{"name": "A", "price": -110}, {"name": "B", "price": -110}]}]}]}]


class _Resp(io.BytesIO):
    headers = {"x-requests-remaining": "9000", "x-requests-used": "1", "x-requests-last": "1"}


class _Box:
    """A box of its own; ``ask(hours)`` asks the feed at that hour and ``answer`` says what it does."""

    def __enter__(self):
        d = Path(tempfile.mkdtemp())
        self.dir, self.t0 = d, time.time()
        self.was = (oddsapi.CACHE_DIR, F.CACHE_DIR, oddsbudget.STATE_PATH, urllib.request.urlopen, time.time,
                    OD._league_playing, espninjuries.CACHE_DIR)
        oddsapi.CACHE_DIR = F.CACHE_DIR = espninjuries.CACHE_DIR = d
        oddsbudget.STATE_PATH = d / "odds_budget.json"
        oddsbudget.save(oddsbudget.BudgetState(remaining=9000), oddsbudget.STATE_PATH)
        OD._league_playing = lambda league: True
        self.answer = None
        urllib.request.urlopen = lambda req, timeout=None: self.answer()
        return self

    def __exit__(self, *a):
        (oddsapi.CACHE_DIR, F.CACHE_DIR, oddsbudget.STATE_PATH, urllib.request.urlopen, time.time,
         OD._league_playing, espninjuries.CACHE_DIR) = self.was

    def ask(self, hours: float):
        now = self.t0 + hours * 3600
        time.time = lambda: now
        try:
            oddsapi._request(URL, "odds_nba.json", ttl=0)
        except oddsapi.OddsAPIError:
            pass
        return [p for p in OA.problems({"feeds": OD.feeds(now)}, now=now)]


def _fails(code=500, body=b"no"):
    def answer():
        raise urllib.error.HTTPError(URL, code, "no", {}, io.BytesIO(body))
    return answer


def test_an_odds_feed_that_keeps_failing_is_told_and_the_next_answer_ends_it():
    with _Box() as box:
        box.answer = lambda: _Resp(json.dumps(GAMES).encode())
        assert box.ask(0) == []
        box.answer = _fails()
        assert [box.ask(h) for h in (1, 1.2, 1.5, 2.5)] == [[]] * 4       # an hour and a half: not yet
        got = box.ask(3.5)
        assert [p["key"] for p in got] == ["odds-feed"], got
        assert "2.5 hours" in got[0]["title"] and "HTTP 500" in got[0]["body"], got
        assert "SECRETKEY" not in (box.dir / oddsapi.DOWN_FILE).read_text(encoding="utf-8")
        box.answer = lambda: _Resp(json.dumps(GAMES).encode())
        assert box.ask(3.6) == [] and not (box.dir / oddsapi.DOWN_FILE).exists()


def test_two_bad_answers_a_night_apart_are_not_an_outage():
    with _Box() as box:
        box.answer = _fails()
        assert box.ask(0) == [] and box.ask(9) == []


def test_credits_that_are_gone_are_the_credits_line_and_not_this_one():
    with _Box() as box:
        oddsbudget.save(oddsbudget.BudgetState(remaining=0), oddsbudget.STATE_PATH)
        box.answer = _fails(401, b'{"error_code":"OUT_OF_USAGE_CREDITS"}')
        assert [box.ask(h) for h in (0, .1, .2, .3, 3)] == [[]] * 5


def test_an_nfl_table_that_stopped_loading_is_told_while_the_league_plays():
    with _Box() as box:
        import datetime as dt
        from engine.pipeline import nfl_season_of
        stats = box.dir / f"player_stats_{nfl_season_of(dt.date.today().isoformat())}.csv"
        for name, hours in ((stats, 50), (box.dir / "games.csv", 11)):
            name.write_text("a,b\n1,2\n")
            os.utime(name, (box.t0 - hours * 3600,) * 2)
        got = OA.problems({"feeds": OD.feeds(box.t0)}, now=box.t0)
        assert [p["key"] for p in got] == ["feed-nfl"], got
        assert got[0]["title"] == "The NFL's player stats last loaded 2 days ago", got
        assert "schedule" not in got[0]["body"], got
        OD._league_playing = lambda league: False
        assert OD.feeds(box.t0)["tables"] == {}


def test_an_injury_list_that_stopped_is_told_while_the_league_plays():
    with _Box() as box:
        for league, hours in (("nba", 9), ("nhl", 7), ("nfl", 5), ("mlb", 200)):
            path = espninjuries._cache_file(league)
            path.write_text("{}")
            os.utime(path, (box.t0 - hours * 3600,) * 2)
        OD._league_playing = lambda league: league != "mlb"
        got = OA.problems({"feeds": OD.feeds(box.t0)}, now=box.t0)
        assert [p["key"] for p in got] == ["feed-injuries"], got
        assert got[0]["title"] == "The NBA injury list is 9 hours old", got
        assert "NHL (7 hours)" in got[0]["body"] and "NFL" not in got[0]["body"] and "MLB" not in got[0]["body"], got


def test_the_desk_asks_for_them():
    src = Path(OD.__file__).read_text(encoding="utf-8")
    assert 'out["feeds"] = _section(feeds, t)' in src[src.index("def health("):]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
