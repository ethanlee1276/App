"""A page whose fields changed their names is not a day without a game, nor a league with nobody hurt.

The NBA's and the NHL's real builds were run with one field of one source under another name, one at a time (30 December
2026). An injury board without its "status" (or "athlete") read as nobody hurt, so a man ruled out was picked again; a
schedule without its "competitors", "abbreviation" or, for hockey, "games" read "offseason" or "no games today" over a
full board. Nothing was said anywhere, and the good copy was already gone.

Now such a page is tried on its own parser before it is kept: a page that lists rows of which none can be read is not
the page. The next address is asked, then the last copy answers with its real age, and with no copy the read fails and
the board says so. A day without a game and a club with nobody hurt are still taken as they are.

    python3 tests/test_a_page_whose_names_changed_is_not_an_empty_day.py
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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.sources import cfbdata, espnhoops, espninjuries, fetch as F, nhldata   # noqa: E402

DAY = "2026-12-31"
WHEN = "2026-12-31T23:30Z"


def _side(where, i, abbr, name):
    return {"homeAway": where, "team": {"id": i, "abbreviation": abbr, "displayName": name}}


GAMES = {"leagues": [], "events": [{"id": "401", "date": WHEN, "status": {"type": {"state": "pre"}}, "competitions": [
    {"competitors": [_side("home", "2", "BOS", "Boston Celtics"), _side("away", "14", "MIA", "Miami Heat")]}]}]}
ICE = {"currentDate": DAY, "games": [{"id": 1, "gameType": 2, "gameState": "FUT", "startTimeUTC": WHEN,
                                      "homeTeam": {"abbrev": "BOS"}, "awayTeam": {"abbrev": "MTL"}}]}
HURT = {"timestamp": WHEN, "injuries": [{"id": "2", "displayName": "Boston Celtics", "injuries": [
    {"id": "9", "status": "Out", "date": WHEN, "athlete": {"displayName": "Jaylen Brown"}}]}]}

#: the read, its copy's name, the good page, the names that carry it, a page of the day with nothing in it
READS = [
    (lambda: espnhoops.fetch_scoreboard(DAY, ttl=1, league="nba"), "espn_nba_20261231.json", GAMES,
     ("events", "competitions", "competitors", "team", "abbreviation", "homeAway"), {"events": [], "leagues": []}),
    (lambda: cfbdata.fetch_scoreboard(DAY, ttl=1), "espn_cfb_20261231.json", GAMES,
     ("events", "competitions", "competitors", "team"), {"events": [], "leagues": []}),
    (lambda: nhldata.fetch_score(DAY, ttl=1), "nhl_score_2026-12-31.json", ICE,
     ("games", "gameType", "homeTeam", "awayTeam", "abbrev"), {"currentDate": DAY, "games": []}),
    (lambda: espninjuries.fetch_injuries("nba"), "espn_injuries_nba.json", HURT, ("injuries", "status", "athlete"),
     {"timestamp": WHEN, "injuries": [{"id": "2", "displayName": "Boston Celtics", "injuries": []}]})]


def _renamed(page, name):
    if isinstance(page, dict):
        return {(k + "New" if k == name else k): _renamed(v, name) for k, v in page.items()}
    return [_renamed(v, name) for v in page] if isinstance(page, list) else page


def _ask(read, page, name=None, had=None):
    """``read()`` with every address answering ``page``; ``had`` is yesterday's copy. ``(what came, the copy now)``."""
    was = urllib.request.urlopen, F.CACHE_DIR, list(F._API_RESTING_UNTIL)
    F.CACHE_DIR, F._API_RESTING_UNTIL[0] = Path(tempfile.mkdtemp()), 0.0
    urllib.request.urlopen = lambda req, timeout=None: io.BytesIO(json.dumps(page).encode())
    path = F.CACHE_DIR / (name or "none")
    try:
        if had is not None:
            path.write_text(json.dumps(had), encoding="utf-8")
            os.utime(path, (time.time() - 86400,) * 2)
        try:
            got = read()
        except F.DataUnavailable as exc:
            got = exc
        return got, (json.loads(path.read_text()) if path.exists() else None), dict(espnhoops.door_status())
    finally:
        urllib.request.urlopen, F.CACHE_DIR, F._API_RESTING_UNTIL[:] = was


def test_the_last_good_page_answers_and_is_kept():
    for read, name, good, names, _empty in READS:
        for key in names:
            got, kept, _doors = _ask(read, _renamed(good, key), name, good)
            assert got == good and kept == good, (name, key, got)


def test_with_no_copy_the_read_fails_and_never_says_an_empty_day():
    for read, name, good, names, _empty in READS:
        for key in names:
            got, kept, _doors = _ask(read, _renamed(good, key), name)
            assert isinstance(got, F.DataUnavailable) and kept is None, (name, key, got)


def test_the_page_itself_and_a_day_with_nothing_in_it_are_taken():
    for read, name, good, _names, empty in READS:
        for page in (good, empty):
            got, kept, _doors = _ask(read, page, name)
            assert got == page and kept == page, (name, page, got)


def test_the_heartbeat_hears_that_the_page_changed_its_shape():
    read, name, good, _names, _empty = READS[0]
    _got, _kept, doors = _ask(read, _renamed(good, "competitors"), name, good)
    assert doors["site.api.espn.com"]["status"] == "shape", doors


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
