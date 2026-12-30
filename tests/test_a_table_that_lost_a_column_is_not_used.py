"""A table that lost a column, or its second half, is not the table.

The NFL's real build was run on nflverse's files with one column under another name at a time (30 December 2026). A
number the reader cannot find is read as 0: without "receiving_yards" every receiver had caught for nothing, without
"player_display_name" the season's games belonged to nobody and the board stood on last season's (200 props for 139),
and a schedule without "away_team" published two games against no one. A file cut half way was used as it came: the
season stopped in October. Nothing stopped, nothing said so, and the good copy had been written over.

Now each of the four tables a board stands on is asked for the columns it is nothing without before it is kept, and a
table whose last line breaks off is not kept over a whole one: the last copy answers with its age, and with no copy the
read fails, which the build answers already (the last board stays).

    python3 tests/test_a_table_that_lost_a_column_is_not_used.py
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.sources import fetch as F, injuries, nflverse          # noqa: E402

STATS = ("player_id,player_name,player_display_name,position,team,opponent_team,season,week,attempts,passing_yards,"
         "passing_tds,carries,rushing_yards,targets,receptions,receiving_yards\n"
         "00-1,J.Chase,Ja'Marr Chase,WR,CIN,BAL,2026,15,0,0,0,0,0,11,8,104\n"
         "00-1,J.Chase,Ja'Marr Chase,WR,CIN,CLE,2026,16,0,0,0,0,0,9,7,88\n")
GAMES = ("game_id,season,game_type,week,gameday,gametime,away_team,home_team,spread_line\n"
         "2026_17_BAL_CIN,2026,REG,17,2026-12-31,20:15,BAL,CIN,-3.5\n"
         "2026_17_WAS_JAX,2026,REG,17,2027-01-02,16:30,WAS,JAX,2.5\n")
ROSTER = ("season,team,position,status,full_name,football_name\n2026,CIN,WR,ACT,Ja'Marr Chase,Ja'Marr\n"
          "2026,CIN,WR,RES,Tee Higgins,Tee\n")
REPORT = "season,team,week,full_name,report_status\n2026,CIN,17,Tee Higgins,Out\n2026,CIN,17,Joe Burrow,Questionable\n"

#: the read, its copy's name, the good table, the columns it is nothing without
READS = [(lambda: nflverse.load_weekly_stats(2026), "player_stats_2026.csv", STATS,
          ("player_display_name", "team", "opponent_team", "position", "week", "attempts", "passing_yards", "passing_tds",
           "carries", "rushing_yards", "targets", "receptions", "receiving_yards")),
         (nflverse.load_schedules, "games.csv", GAMES,
          ("season", "week", "game_type", "gameday", "home_team", "away_team")),
         (lambda: nflverse.load_rosters(2026), "roster_2026.csv", ROSTER, ("full_name", "team", "status")),
         (lambda: injuries.load_injuries(2026), "injuries_2026.csv", REPORT,
          ("full_name", "team", "week", "report_status"))]


def _ask(read, text, name, had=None):
    """``read()`` with every address answering ``text``; ``had`` is yesterday's copy. ``(rows or error, copy now)``."""
    was = urllib.request.urlopen, F.CACHE_DIR, nflverse._SCHEDULE_REFETCHED[0]
    F.CACHE_DIR, nflverse._SCHEDULE_REFETCHED[0] = Path(tempfile.mkdtemp()), time.time()
    F._CSV_REFETCHED[name] = time.time()
    urllib.request.urlopen = lambda req, timeout=None: io.BytesIO(text.encode())
    path = F.CACHE_DIR / name
    try:
        if had is not None:
            path.write_text(had, encoding="utf-8")
            os.utime(path, (time.time() - 2 * 86400,) * 2)
        try:
            got = read()
        except F.DataUnavailable as exc:
            got = exc
        return got, (path.read_text(encoding="utf-8") if path.exists() else None)
    finally:
        urllib.request.urlopen, F.CACHE_DIR, nflverse._SCHEDULE_REFETCHED[0] = was


def _renamed(text, column):
    head, rest = text.split("\n", 1)
    names = ["new_" + c if c == column else c for c in head.split(",")]
    return ",".join(names) + "\n" + rest


def test_the_last_whole_table_answers_and_says_why():
    for read, name, good, columns in READS:
        whole, _kept = _ask(read, good, name)
        assert len(whole) == 2, (name, whole)
        for column in columns:
            got, kept = _ask(read, _renamed(good, column), name, good)
            assert got == whole and kept == good, (name, column, got)
            assert column in F.STALE_SERVED[name]["error"], (name, column, F.STALE_SERVED.get(name))


def test_with_no_copy_the_read_fails():
    for read, name, good, columns in READS:
        for column in columns:
            got, kept = _ask(read, _renamed(good, column), name)
            assert isinstance(got, F.DataUnavailable) and kept is None, (name, column, got)


def test_a_table_cut_on_its_way_does_not_replace_the_whole_one():
    for read, name, good, _columns in READS:
        for at in (good.rfind(","), good.rfind(",", 0, good.rfind(","))):
            got, kept = _ask(read, good[:at], name, good)
            assert len(got) == 2 and kept == good, (name, at, got)
            assert "cut short" in F.STALE_SERVED[name]["error"], F.STALE_SERVED[name]


def test_a_table_that_is_only_different_is_taken():
    old_name = STATS.replace(",team,", ",recent_team,", 1).replace(",attempts,", ",passing_attempts,", 1)
    more = STATS.replace("\n", ",1\n").replace("receiving_yards,1\n", "receiving_yards,new_number\n", 1)
    fewer = STATS.rsplit("\n", 2)[0] + "\n"
    for text in (old_name, more, fewer, STATS.rstrip("\n")):
        got, kept = _ask(READS[0][0], text, "player_stats_2026.csv", STATS)
        assert kept == text and got and got[0]["receiving_yards"] == "104", (text[:80], kept)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
