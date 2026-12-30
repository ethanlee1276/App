"""A feed that answers with nothing, a web page or half a file is a feed that did not answer: the last copy stands.

30 December 2026, the audit of what happens when something breaks. `fetch_text` reads every table the NFL board is
built from (rosters, weekly stats, injuries, snap counts), the live scoreboards and ESPN's box scores. It kept whatever
came back with a 200, and trusted it for the copy's whole time: up to twelve hours in which the NFL's injury report had
nobody on it, so nobody was held.

Run directly: `python3 tests/test_an_empty_page_never_replaces_a_table.py`
"""
import io
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.sources import fetch as F, injuries as I             # noqa: E402

REPORT = ("season,week,team,full_name,position,report_status\n2026,17,KC,Rashee Rice,WR,Out\n"
          "2026,17,BUF,Josh Allen,QB,Questionable\n")
HTML = "<!DOCTYPE html>\n<html><head><title>Unicorn!</title></head><body>We're having a really bad day.</body></html>"


class _Feed:
    """The feed answers ``body``; the last good copy of ``name`` is a day old on the disk (unless it is None)."""

    def __init__(self, body, name, had):
        self.body, self.name, self.had = body, name, had

    def __enter__(self):
        self.was = urllib.request.urlopen, F.CACHE_DIR, I.CACHE_DIR
        F.CACHE_DIR = I.CACHE_DIR = Path(tempfile.mkdtemp())
        urllib.request.urlopen = lambda req, timeout=None: io.BytesIO(self.body.encode())
        self.path = F.CACHE_DIR / self.name
        if self.had is not None:
            self.path.write_text(self.had, encoding="utf-8")
            old = time.time() - 86400
            os.utime(self.path, (old, old))
        F.STALE_SERVED.clear()
        return self

    def __exit__(self, *a):
        urllib.request.urlopen, F.CACHE_DIR, I.CACHE_DIR = self.was
        F.STALE_SERVED.clear()


def test_the_injury_report_keeps_its_names():
    for body in ("", "\n\n", HTML, HTML.lower(), "season,week,team,full_name,position,report_status\n"):
        with _Feed(body, "injuries_2026.csv", REPORT) as f:
            held = I.injuries_for_week(I.load_injuries(2026), 17)
            assert [(h.player, h.status) for h in held] == [("Rashee Rice", "OUT"), ("Josh Allen", "QUESTIONABLE")], (body, held)
            assert f.path.read_text() == REPORT and F.copy_age(f.name) > 80000, (body, "the copy was written over or made young")
            assert F.STALE_SERVED[f.name]["error"].startswith("ValueError: answered with"), F.STALE_SERVED


def test_a_scoreboard_keeps_its_games():
    good = '{"events": [{"id": "1"}]}'
    for body in ("", HTML, '{"events": [{"id": "1"}, {"id": ', '[{"id": 1}, '):
        with _Feed(body, "espn_nfl_scoreboard.json", good) as f:
            assert F.fetch_text("https://feed.example/s", f.name, ttl=30) == good, body
            assert f.path.read_text() == good, body


def test_with_no_copy_it_is_said_and_nothing_is_kept():
    for name in ("injuries_2026.csv", "espn_nfl_scoreboard.json", "feed.xml"):
        for body in ("", HTML) if name != "feed.xml" else ("",):
            with _Feed(body, name, None) as f:
                try:
                    F.fetch_text("https://feed.example/s", name)
                except F.DataUnavailable as exc:
                    assert "answered with" in str(exc), exc
                else:
                    raise AssertionError((name, body, "an answer that is nothing was taken for the file"))
                assert not f.path.exists(), (name, body)


def test_what_may_be_right_is_kept():
    fine = (("injuries_2027.csv", "season,week,team\n", None), ("injuries_2027.csv", "season,week,team\n", "season,week,team\n"),
            ("games.csv", REPORT, "season\n"), ("league.json", "null", '{"a": 1}'), ("board.json", '{"events": []}\n', '{"events": [1]}'),
            ("list.json", "[]", "[1]"), ("feed.xml", "<html>a feed of its own</html>", "old"))
    for name, body, had in fine:
        with _Feed(body, name, had) as f:
            assert F.fetch_text("https://feed.example/s", name) == body and f.path.read_text() == body, (name, body)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
