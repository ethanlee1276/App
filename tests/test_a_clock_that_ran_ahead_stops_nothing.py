"""The box's clock runs a day ahead, things are written, and the clock is put right: nothing waits a day.

30 December 2026, the audit of what happens when something breaks. A copy on disk was "fresh" while its age was under
its limit, and a copy dated tomorrow has an age below nothing: no feed was asked again until that hour came, no league
bought a price, and no bet settled.

    python3 tests/test_a_clock_that_ran_ahead_stops_nothing.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import ledger, maintenance                                   # noqa: E402
from engine import oddsbudget as B                                       # noqa: E402
from engine.mlb.sources import mlbstats                                  # noqa: E402
from engine.sources import espnmma, fetch, oddsapi                       # noqa: E402

DAY = 86400.0
TMP = Path(tempfile.mkdtemp(prefix="clock"))
GAME = [{"id": "1", "sport_key": "basketball_nba", "commence_time": "2026-12-31T00:00:00Z", "home_team": "A",
         "away_team": "B", "bookmakers": []}]


class _Answer(io.BytesIO):
    status, headers = 200, {"x-requests-remaining": "9", "x-requests-used": "1", "x-requests-last": "1"}


def _asked(module, ask, body, aged):
    """How many times the address was opened for a copy ``aged`` seconds old (below nothing: dated in the future)."""
    n, kept, folder = [], urllib.request.urlopen, module.CACHE_DIR
    module.CACHE_DIR = Path(tempfile.mkdtemp(dir=TMP))
    copy = module.CACHE_DIR / "c.json"
    copy.write_text(json.dumps(body))
    os.utime(copy, (time.time() - aged,) * 2)
    urllib.request.urlopen = lambda *a, **k: (n.append(1), _Answer(json.dumps(body).encode()))[1]
    try:
        ask()
    finally:
        urllib.request.urlopen, module.CACHE_DIR = kept, folder
    return len(n)


def test_a_copy_dated_tomorrow_is_asked_for_again():
    url = "https://feed.test/c.json"
    readers = {
        "a feed's text": (fetch, lambda: fetch.fetch_text(url, "c.json", ttl=600), {"a": 1}),
        "a feed's table": (fetch, lambda: fetch.fetch_json(url, "c.json", ttl=600), {"a": 1}),
        "the odds feed": (oddsapi, lambda: oddsapi._request(url, "c.json", ttl=600), GAME),
        "baseball": (mlbstats, lambda: mlbstats._get_json(url, "c.json", ttl=600), {"a": 1}),
        "the fights": (espnmma, lambda: espnmma._get_json(url, "c.json", ttl=600), {"a": 1}),
    }
    for who, (module, ask, body) in readers.items():
        got = {aged: _asked(module, ask, body, aged) for aged in (60, 700, -DAY)}
        assert got == {60: 0, 700: 1, -DAY: 1}, f"{who}: asked {got} times by the copy's age"


def test_a_last_pull_or_a_wait_dated_tomorrow_holds_no_price_back():
    now, path = time.time(), TMP / "budget.json"

    def buys(**kept):
        B.save(B.BudgetState(remaining=60000, **kept), path)
        return B.should_refresh(20, now=now, path=path, sport="nba", kickoffs=[now + 4 * 3600], credits=200)

    assert buys()[0], buys()
    assert buys(last_refresh_ts=now + DAY, sport_last_refresh={"nba": now + DAY})[0]
    assert buys(retry_after={"nba": now + DAY})[0]
    # …and what they are for still holds: a pull just made, and the wait after one that failed.
    assert not buys(last_refresh_ts=now - 60, sport_last_refresh={"nba": now - 60})[0]
    assert not buys(retry_after={"nba": now + 300})[0]
    assert not buys(retry_after={"nba": now + B.SHORT_PULL_RETRY_S})[0]


def test_bets_settle_after_a_pass_dated_tomorrow():
    now, state, began, kept = time.time(), TMP / "maint.json", [], ledger.connect

    def journal(*a, **k):
        began.append(1)
        raise RuntimeError("far enough: the pass has begun")

    ledger.connect = journal
    try:
        for last, want in ((now - 60, 0), (now + DAY, 1)):
            began.clear()
            state.write_text(json.dumps({"last_settle_ts": last}))
            maintenance.settle_open(log=lambda *a: None, state_path=state, now=now)
            assert len(began) == want, (last - now, began)
    finally:
        ledger.connect = kept


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
