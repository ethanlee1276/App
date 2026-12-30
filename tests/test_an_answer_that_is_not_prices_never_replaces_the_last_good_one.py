"""An answer that is not prices never replaces the last good prices, and never stops a board.

30 December 2026, the audit of what happens when something breaks. The odds reader wrote whatever came back over the
last paid copy and read it afterwards: an empty page, HTML, half a page, or an error in place of a game's prices
therefore cost the good copy, and the build died of it (a JSONDecodeError, which no build catches), as did every free
build after it until the next paid pull. The write itself was not whole either: a full disk or a restart in the middle
of it left half a file.

Run directly: `python3 tests/test_an_answer_that_is_not_prices_never_replaces_the_last_good_one.py`
"""
import datetime as dt
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import oddsbudget as B                                        # noqa: E402
from engine.sources import oddsapi as O                                  # noqa: E402

BASE = "https://api.the-odds-api.com/v4/sports/basketball_nba"
SOON = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
GONE = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
GAME = {"id": "e1", "commence_time": SOON, "home_team": "Boston Celtics", "away_team": "Miami Heat", "bookmakers": [
    {"key": "draftkings", "markets": [{"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": -150},
                                                                  {"name": "Miami Heat", "price": 130}]}]}]}
#: address, the file its answer is kept in, a good answer
ASKS = ((f"{BASE}/events/e1/odds?apiKey=k&markets=h2h", "odds_event_nba_e1_x.json", GAME),
        (f"{BASE}/odds?apiKey=k&markets=h2h", "odds_board_nba_lines.json", [GAME]),
        (f"{BASE}/events?apiKey=k", "odds_events_nba.json", [{k: v for k, v in GAME.items() if k != "bookmakers"}]))


class _Resp:
    headers = {"x-requests-remaining": "900", "x-requests-used": "100", "x-requests-last": "1"}

    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Feed:
    """The feed answering ``body``, with a cache folder and ledgers of its own."""

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.kept = (urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG)
        urllib.request.urlopen = lambda req, timeout=None: _Resp(self.body)
        O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG = self.dir, self.dir / "b.json", self.dir / "s.jsonl"
        return self

    def __exit__(self, *a):
        urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG = self.kept


def _bad(good):
    whole = json.dumps(good).encode()
    return {"empty": b"", "half": whole[:len(whole) // 2], "html": b"<html><body>Service Unavailable</body></html>",
            "null": b"null", "error": b'{"message": "try again later"}',
            "other shape": json.dumps(good[0] if isinstance(good, list) else [good]).encode()}


def test_the_last_good_prices_answer_and_stay_on_the_disk():
    for url, name, good in ASKS:
        for what, body in _bad(good).items():
            with _Feed(body) as f:
                (f.dir / name).write_text(json.dumps(good))
                data, _q = O._request(url, name, ttl=0)
                assert data == good, (name, what, data)
                assert json.loads((f.dir / name).read_text()) == good, (name, what, "the good copy was written over")
                assert O._request(url, name, cache_only=True)[0] == good, (name, what)


def test_with_no_copy_it_is_the_one_error_every_build_catches():
    for url, name, good in ASKS:
        for what, body in _bad(good).items():
            with _Feed(body) as f:
                try:
                    O._request(url, name, ttl=0)
                except O.OddsAPIError:
                    pass
                else:
                    raise AssertionError((name, what, "passed for prices"))
                assert not list(f.dir.glob("odds_*")), (name, what, "kept")


def test_an_empty_list_never_hides_a_game_to_come():
    url, name, good = ASKS[1]
    with _Feed(b"[]") as f:
        (f.dir / name).write_text(json.dumps(good))
        assert O._request(url, name, ttl=0)[0] == good
        # …and between seasons, or once the last game has started, an empty list is the answer
        (f.dir / name).write_text(json.dumps([{**GAME, "commence_time": GONE}]))
        assert O._request(url, name, ttl=0)[0] == [] and json.loads((f.dir / name).read_text()) == []


def test_a_good_answer_replaces_the_copy_whole_or_not_at_all():
    url, name, good = ASKS[0]
    new = {**GAME, "bookmakers": GAME["bookmakers"] * 2}
    with _Feed(json.dumps(new).encode()) as f:
        (f.dir / name).write_text(json.dumps(good))
        write = Path.write_text

        def full(self, text, *a, **k):
            write(self, text[:40])
            raise OSError(28, "No space left on device")
        Path.write_text = full
        try:
            data, _q = O._request(url, name, ttl=0)
        finally:
            Path.write_text = write
        assert data == new, "the prices just paid for are still handed back"
        assert json.loads((f.dir / name).read_text()) == good, "a full disk cut the last good copy"
        assert [p.name for p in f.dir.glob("odds_*")] == [name], "a half-written file was left behind"
        assert O._request(url, name, ttl=0)[0] == new and json.loads((f.dir / name).read_text()) == new


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
