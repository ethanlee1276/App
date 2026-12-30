"""A feed's odd answer is a feed that did not answer, whichever address gave it: the last copy stands.

30 December 2026, the audit of what happens when something breaks. The NBA's real build was run on a made-up web with
one source broken at a time. A 503 from ESPN's injury board was answered with the last copy; a 200 holding a web page,
nothing at all or half a page threw the copy away, and `{}`, null or an error in JSON was kept over it. The board then
had nobody out, and a man ruled out was picked again (four picks where there should have been three). The schedule did
the same: `{}` later in the day put an empty board over the good one, null and a list stopped the build, and a page
whose games had gone by another name read "offseason".

Run directly: `python3 tests/test_a_bad_answer_never_puts_an_injured_man_back.py`
"""
import io
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

import nba_build as N                                             # noqa: E402
from engine.sources import espnhoops as H, fetch as F             # noqa: E402

NOW = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
CLUB = {"id": "2", "abbreviation": "BOS", "displayName": "Boston Celtics"}
BOARD = {"timestamp": NOW, "injuries": [{"id": "2", "displayName": "Boston Celtics", "injuries": [
    {"id": "9", "status": "Out", "date": NOW, "shortComment": "Out.",
     "athlete": {"displayName": "Jaylen Brown", "team": CLUB}, "type": {"description": "out", "abbreviation": "O"},
     "details": {"type": "Knee"}}]}]}
DAY = {"leagues": [], "events": [{"id": "401", "date": "2026-12-31T00:30Z", "status": {"type": {"state": "pre"}},
       "competitions": [{"competitors": [{"homeAway": "home", "team": CLUB},
                                         {"homeAway": "away", "team": {"id": "14", "abbreviation": "MIA", "displayName": "Miami Heat"}}]}]}]}
BAD = {"a list": b"[]", "nothing": b"", "a web page": b"<!DOCTYPE html><html>busy</html>", "half a page": json.dumps(BOARD).encode()[:90],
       "null": b"null", "{}": b"{}", "a word": b'"maintenance"', "an error": b'{"code": 500, "message": "oops"}'}
ESPN_BAD = {**BAD, "other names": b'{"injuriesX": [], "eventsX": []}',
            "emptied": b'{"timestamp": "x", "injuries": [], "events": [], "leagues": []}'}


class _Web:
    """Every address answers ``body``; ``name``'s copy, a day old, holds ``had``."""

    def __init__(self, body, name=None, had=None):
        self.body, self.name, self.had = body, name, had

    def __enter__(self):
        self.was = urllib.request.urlopen, F.CACHE_DIR, list(F._API_RESTING_UNTIL)
        F.CACHE_DIR, F._API_RESTING_UNTIL[0] = Path(tempfile.mkdtemp()), 0.0
        self.asked = []

        def answer(req, timeout=None):
            self.asked.append(req.full_url)
            if self.body is None:
                raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b""))
            return io.BytesIO(self.body)
        urllib.request.urlopen = answer
        if self.had is not None:
            self.path = F.CACHE_DIR / self.name
            self.path.write_text(json.dumps(self.had), encoding="utf-8")
            old = time.time() - 86400
            os.utime(self.path, (old, old))
        return self

    def __exit__(self, *a):
        urllib.request.urlopen, F.CACHE_DIR, F._API_RESTING_UNTIL[:] = self.was


def test_the_man_who_is_out_stays_out():
    for what, body in {**ESPN_BAD, "a 503": None}.items():
        with _Web(body, "espn_injuries_nba.json", BOARD) as w:
            held = N.hoops_injuries("nba")
            assert [v["status"] for v in held.values()] == ["Out"], (what, held)
            assert json.loads(w.path.read_text()) == BOARD and F.copy_age(w.name) > 80000, (what, "the copy was replaced or made young")
            assert len(w.asked) == 2 and "site.web.api" in w.asked[1], (what, "the second address was not asked", w.asked)


def test_the_days_games_stay():
    for what, body in {**ESPN_BAD, "a 503": None}.items():
        if what == "emptied":
            continue                          # each of its five doors has a copy of its own to be held against, or none
        with _Web(body, "espn_nba_20261230.json", DAY):
            games = H.parse_scoreboard(H.fetch_scoreboard("2026-12-30", league="nba"), "nba")
            assert [(g["home"], g["away"]) for g in games] == [("BOS", "MIA")], (what, games)
        with _Web(body):
            try:
                got = H.fetch_scoreboard("2026-12-30", league="nba")
            except F.DataUnavailable:
                pass
            else:
                raise AssertionError((what, "a page nobody could read came back as a day", got))


def test_any_other_feed_keeps_its_copy_too():
    url, had = "https://api-web.nhle.com/v1/score/2026-12-30", {"games": [{"id": 1}], "currentDate": "2026-12-30"}
    for what, body in {**BAD, "a 503": None}.items():
        with _Web(body, "nhl_score.json", had) as w:
            assert F.fetch_json(url, "nhl_score.json", ttl=60) == had, what
            assert json.loads(w.path.read_text()) == had, what


def test_baseball_and_the_fights_keep_theirs():
    """Two readers of their own, with the same rule since 30 December 2026: null, {}, a list or the server's own error
    with a 200 was kept over the last good copy, and read as a night without a game."""
    from engine.mlb.sources import mlbstats
    from engine.sources import espnmma
    had = {"dates": [{"games": [1]}]}
    for module in (mlbstats, espnmma):
        for what, body in {**BAD, "a 503": None, "baseball's own error": b'{"messageNumber": 1, "message": "oops"}'}.items():
            with _Web(body, "own.json", had) as w:
                kept, module.CACHE_DIR = module.CACHE_DIR, F.CACHE_DIR
                try:
                    assert module._get_json("https://feed.test/x", "own.json", ttl=60) == had, (module.__name__, what)
                    assert json.loads(w.path.read_text()) == had and len(w.asked) == 1, (module.__name__, what)
                finally:
                    module.CACHE_DIR = kept


def test_an_answer_that_may_be_right_is_taken():
    """A day without a game, a list that empties at a feed that is not ESPN's, a page of its own shape."""
    fine = (("https://site.api.espn.com/apis/x/scoreboard?dates=1", {"events": [], "leagues": []}, None),
            ("https://site.api.espn.com/apis/x/scoreboard?dates=1", {"events": []}, {"events": []}),
            ("https://api.example.com/risks", {"risks": []}, {"risks": ["a"]}),
            ("https://api.example.com/open", [], [1, 2]), ("https://api.example.com/new", {"b": 1}, {"a": 1}),
            ("https://api.example.com/first", {}, None))
    for url, new, had in fine:
        with _Web(json.dumps(new).encode(), "x.json", had):
            assert F.fetch_json(url, "x.json", ttl=60) == new, (url, new, had)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
