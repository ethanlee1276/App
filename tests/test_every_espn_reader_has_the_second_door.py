"""Every reader of ESPN's site API asks its web address too when the first refuses.

ESPN's site.api.espn.com has refused the box since 2 December 2026; site.web.api.espn.com answers the same paths, and
the shared readers (fetch.fetch_json, fetch.fetch_espn_text) ask it second. Three readers still asked only the first.
One was a page of the site: a past game asked for by its day and its two sides (/api/game?league=nfl&date=...&home=...),
which is how every NFL and NHL game is asked for (their schedules carry no ESPN number), answered "the game's feed did
not answer", read on the live site on 30 December (three asks of three, HTTP 503). The other two were the preseason's schedule and box scores, due in August, and the
look at the NBA's starting fives, which is switched off and would have reported that they can't be read.

Run directly: `python3 tests/test_every_espn_reader_has_the_second_door.py`
"""
import ast
import datetime as dt
import io
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gamearchive as G, nbafives as F              # noqa: E402
from engine.sources import fetch as Q, nflpreseason as P        # noqa: E402

DAY = {"events": [{"id": "401810001", "date": "2026-12-02T00:00Z", "status": {"type": {"state": "post", "completed": True}},
                   "competitions": [{"competitors": [
                       {"homeAway": "home", "score": "101", "team": {"id": "2", "abbreviation": "BOS", "displayName": "Boston Celtics"}},
                       {"homeAway": "away", "score": "99", "team": {"id": "14", "abbreviation": "MIA", "displayName": "Miami Heat"}}]}]}]}
ASKED = []


def _open(req, timeout=None):
    url = req.full_url
    ASKED.append(url)
    if url.startswith("https://site.api.espn.com/"):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(b"<html>"))
    assert url.startswith("https://site.web.api.espn.com/"), url
    return io.BytesIO(json.dumps(DAY).encode())


def _refused(fn):
    """``fn()`` with the first door shut and nothing kept on the disk."""
    keep = (urllib.request.urlopen, Q.CACHE_DIR, dict(Q.STALE_SERVED))
    urllib.request.urlopen, Q.CACHE_DIR = _open, Path(tempfile.mkdtemp())
    del ASKED[:]
    try:
        return fn()
    finally:
        urllib.request.urlopen, Q.CACHE_DIR = keep[:2]
        Q.STALE_SERVED.clear()
        Q.STALE_SERVED.update(keep[2])


def test_a_past_game_is_found_through_the_second_door():
    for league in ("nfl", "cfb", "nba", "wnba", "nhl", "cbb"):
        rows = _refused(lambda: G.day_games(league, dt.date(2026, 12, 1)))
        assert len(rows) == 1 and rows[0]["event_id"] == "401810001", (league, rows)
        assert "dates=20261201" in ASKED[-1] and len(ASKED) == 2, (league, ASKED)
    row = _refused(lambda: G.find("nba", dt.date(2026, 12, 1), "BOS", "MIA"))
    assert row and row["event_id"] == "401810001", row


def test_the_preseason_and_the_fives_too():
    assert _refused(lambda: P.fetch_scoreboard(2026, week=1)) == DAY and "week=1" in ASKED[-1]
    assert _refused(lambda: P.fetch_boxscore("401")) == DAY and ASKED[-1].endswith("summary?event=401")
    assert _refused(lambda: F._page("402")) == DAY and ASKED[-1].endswith("summary?event=402")


def test_when_neither_answers_it_is_said():
    def shut(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b""))
    keep = urllib.request.urlopen, Q.CACHE_DIR
    urllib.request.urlopen, Q.CACHE_DIR = shut, Path(tempfile.mkdtemp())
    try:
        G.day_games("nba", dt.date(2026, 12, 1))
    except Q.DataUnavailable as exc:
        assert exc.status == 403
    else:
        raise AssertionError("a day nobody could read came back as a day without games")
    finally:
        urllib.request.urlopen, Q.CACHE_DIR = keep


#: What an ESPN site address is built from in this code.
_ESPN = ("site.api.espn.com", "ESPN_SCOREBOARD", "ESPN_NFL", "_base(")


def test_no_other_reader_hands_an_espn_address_to_the_one_door_reader():
    """A file that builds a site.api address and reads text gives it to `fetch_espn_text` (`fetch_json` asks both)."""
    odd = []
    for p in [*(ROOT / "engine").rglob("*.py"), *ROOT.glob("*.py")]:
        src = p.read_text(encoding="utf-8")
        if p.name == "fetch.py" or "fetch_text(" not in src or not any(w in src for w in _ESPN):
            continue
        calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)
                 and getattr(n.func, "id", getattr(n.func, "attr", "")) == "fetch_text" and n.args]
        for c in calls:
            said = ast.get_source_segment(src, c.args[0]) or ""
            if any(w in said for w in (*_ESPN, "_url(", "boxscore_url(")) and "kalshi" not in said.lower():
                odd.append(f"{p.relative_to(ROOT)}:{c.lineno} {said[:60]}")
            elif isinstance(c.args[0], ast.Name) and "ESPN_SCOREBOARD" in src and "fetch_espn_text" not in src:
                odd.append(f"{p.relative_to(ROOT)}:{c.lineno} {said[:60]}")
    # ESPN's fantasy service is another address altogether (lm-api-reads.fantasy.espn.com), with doors of its own.
    odd = [o for o in odd if "espnfantasy" not in o]
    assert not odd, odd


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
