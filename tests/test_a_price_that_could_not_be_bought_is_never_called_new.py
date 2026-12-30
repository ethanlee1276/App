"""A price that could not be bought again is never called new.

30 December 2026, the audit of what happens when something breaks. When the odds feed does not answer, the reader
hands back the last copy it kept, and nothing in the answer said so. Four readers date a price by "I have just asked
for it": college football's player prices called a three-day-old copy zero seconds old and priced the board on it, the
live line wrote the old in-play price down as the price of that minute, an uploaded slip said "prices pulled just now",
and the fights' price history recorded a move that never was.

Run directly: `python3 tests/test_a_price_that_could_not_be_bought_is_never_called_new.py`
"""
import datetime as dt
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import cfb_build as C                                                     # noqa: E402
from engine import livelines as LL, oddsbudget as B, slipodds as SO       # noqa: E402
from engine.sources import oddsapi as O                                   # noqa: E402

NOW = dt.datetime.now(dt.timezone.utc)
SOON, STARTED = ((NOW + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ") for h in (3, -1))
os.environ["ODDS_API_KEY"] = "k"


def _event(start, *, live=False):
    markets = [{"key": "h2h", "outcomes": [{"name": "Toledo Rockets", "price": -150},
                                           {"name": "Bowling Green Falcons", "price": 130}]}]
    if not live:
        markets.append({"key": "player_anytime_td", "outcomes": [
            {"name": "Yes", "description": "Runner A", "price": -155}]})
    return {"id": "e0", "commence_time": start, "home_team": "Toledo Rockets",
            "away_team": "Bowling Green Falcons", "bookmakers": [{"key": "draftkings", "markets": markets}]}


class _Resp:
    headers = {"x-requests-remaining": "900", "x-requests-used": "100", "x-requests-last": "1"}

    def __init__(self, data):
        self.body = json.dumps(data).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Feed:
    """The feed: ``answer`` (a payload) or, with None, no answer at all. Its files are its own."""

    def __init__(self, answer=None):
        self.answer = answer

    def _open(self, req, timeout=None):
        if self.answer is None:
            raise TimeoutError("timed out")
        return _Resp(self.answer)

    def keep(self, name, data, hours):
        (self.dir / name).write_text(json.dumps(data))
        t = time.time() - hours * 3600
        os.utime(self.dir / name, (t, t))

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.kept = (urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG)
        urllib.request.urlopen = self._open
        O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG = self.dir, self.dir / "b.json", self.dir / "s.jsonl"
        return self

    def __exit__(self, *a):
        urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG = self.kept


def _college(feed_answer, hours):
    """College football's paid pull with a copy ``hours`` old on the disk: (scorers, note, oldest age)."""
    games = [{"game_id": "g0", "home": "TOL", "away": "BGSU", "kickoff": SOON,
              "home_conference": "MAC", "away_conference": "MAC"}]
    priced = {"g0": {"event_id": "e0", "spread": (-3.0, -110, -110), "total": (50.5, -110, -110)}}
    with _Feed(feed_answer) as f:
        f.keep(O.event_cache_name("e0", C.PLAYER_MARKETS, None, "cfb"), _event(SOON), hours)
        scorers, _lines, note, age = C.attach_player_quotes(games, priced, cache_only=False, now=NOW, cap=1)
    return scorers, note, age


def test_the_answer_says_when_it_is_the_last_copy():
    url = "https://api.the-odds-api.com/v4/sports/americanfootball_ncaaf/events/e0/odds?apiKey=k&markets=h2h"
    for answer, old in ((None, True), ({"message": "busy"}, True), (_event(SOON), False)):
        with _Feed(answer) as f:
            f.keep("odds_event_cfb_e0_x.json", _event(SOON), 5)
            data, quota = O._request(url, "odds_event_cfb_e0_x.json", ttl=0)
            assert data["id"] == "e0" and quota.stale is old, (answer, quota)


def test_college_never_prices_a_board_on_a_three_day_old_copy_it_could_not_replace():
    scorers, note, age = _college(None, 72)
    assert scorers == {}, f"a three-day-old price was taken for one just bought: {scorers} {note}"
    # an hour old is still shown, with its hour on it
    scorers, note, age = _college(None, 1)
    assert scorers and age is not None and 3500 < age < 3800, (note, age)
    # and a pull that lands is new, whatever was on the disk
    scorers, note, age = _college(_event(SOON), 72)
    assert scorers and age == 0.0, (note, age)


def test_an_old_live_price_is_not_written_down_as_this_minutes():
    names = {"Toledo Rockets": "TOL", "Bowling Green Falcons": "BGSU"}
    for answer, rows in ((None, 0), ([_event(STARTED, live=True)], 1)):
        with _Feed(answer) as f:
            f.keep("odds_board_cfb_live.json", [_event(STARTED, live=True)], 0.7)
            got, note = LL.pull_and_record("cfb", names, now=time.time(), path=f.dir / "live.jsonl", force=True)
            assert got == rows and (f.dir / "live.jsonl").exists() is bool(rows), (got, note)


def test_an_uploaded_slip_is_not_told_an_old_price_is_new():
    with _Feed(None) as f:
        f.keep(O.event_cache_name("e0", ["h2h"], None, "cfb", O.SLIP_LANE), _event(SOON), 5)
        try:
            SO._fetch("e0", ["h2h"], "cfb")
        except O.OddsAPIError:
            pass
        else:
            raise AssertionError("a five-hour-old price came back as one pulled just now")
    with _Feed(_event(SOON)):
        assert SO._fetch("e0", ["h2h"], "cfb")["id"] == "e0"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
