"""A basketball season's games are counted off that season's rows (engine/nba/context, engine/nba/window).

The NBA's build counts how many games each man has played this season. The index of the history files a market's rows
by day, not by season, so a count that named only the season looked up every season's minutes to keep this one's, on
every build: the lap it is in took 13.7 and 6.5 seconds of the box's one processor in the two health files of 28
December, and 0.1 of college's, which counts nothing there. The day's measurement of the minutes window read every
season to keep two. These hold:

  * a second build asks for no rows and gets the same count, which is made again when a game of the season is added or
    corrected, when the day turns and when the code changes, and not for another season's game;
  * the count that is made asks between two days of its own season;
  * the measurement asks from the first day of the season before and scores the same games in all three leagues, the
    WNBA's too, whose season opens in May; no league files a game before the day its season is asked from;
  * a history that cannot be read is no count, as it was, and is not kept.
"""

import datetime
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import db, logcache                            # noqa: E402
from engine.nba import context as C                        # noqa: E402
from engine.nba import window as W                         # noqa: E402
from engine.seasons import SEASON_WINDOWS, season_of       # noqa: E402

TONIGHT = "2026-12-29"


def _row(sport, day, man, minutes, market="min"):
    return {"sport": sport, "season": season_of(sport, day), "period": day, "game_id": f"{sport}{day}", "player": man,
            "team": "BOS", "opponent": "NYK", "position": "S", "home": 1, "market": market, "value": minutes}


def _nights(first, n, every=2):
    start = datetime.date.fromisoformat(first)
    return [(start + datetime.timedelta(days=every * i)).isoformat() for i in range(n)]


class _Site:
    """Three leagues over three seasons, a man sitting out now and then, and the reads kept as the box keeps them."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was = (os.environ.get("QB_FEEDSTATE_DIR"), logcache.enabled_for, os.environ.pop(C.EARLY_ENV, None))
        os.environ["QB_FEEDSTATE_DIR"] = self.tmp.name
        logcache.enabled_for = lambda conn: True
        self.conn = db.connect(os.path.join(self.tmp.name, "history.db"))
        rows = []
        for sport, opening in (("nba", "10-20"), ("cbb", "11-03"), ("wnba", "05-15")):
            for season in (2024, 2025, 2026):
                for man in range(6):
                    for n, day in enumerate(_nights(f"{season}-{opening}", 34)):
                        if day <= TONIGHT:
                            rows.append(_row(sport, day, f"Man {man}", 0.0 if (n + man) % 9 == 0 else
                                             14.0 + 2.3 * man + (n * 5 + season) % 11 + (season - 2024) * man))
                            rows.append(_row(sport, day, f"Man {man}", 12.0, "pts"))
        db.upsert_player_logs(self.conn, rows)
        self.asked: list = []
        self.conn.set_trace_callback(self.asked.append)
        return self

    def __exit__(self, *exc):
        self.conn.close()
        logcache.enabled_for = self.was[1]
        for name, was in (("QB_FEEDSTATE_DIR", self.was[0]), (C.EARLY_ENV, self.was[2])):
            if was is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = was
        self.tmp.cleanup()

    def count(self, date=TONIGHT):
        """One build's count, and the questions of the logs it asked."""
        self.asked.clear()
        got = C.season_games(self.conn, "nba", date)
        return got, [q for q in self.asked if "FROM player_game_logs" in q]

    def held(self, reads, date=TONIGHT):
        """A count that asks ``reads`` times and says what the rows say."""
        got, asked = self.count(date)
        plain: dict = {}
        for man, day, minutes in self.conn.execute("SELECT player, period, value FROM player_game_logs WHERE "
                                                   "sport='nba' AND market='min' AND season=?", (season_of("nba", date),)):
            if day < date and minutes > 0:
                plain.setdefault(man, set()).add(day)
        assert got == {man: len(days) for man, days in plain.items()}, "not the rows' own count"
        assert len(asked) == reads, f"counted {len(asked)} times for {reads}"
        return got


def _plan(conn, asked):
    return [str(r[3]) for q in asked for r in conn.execute("EXPLAIN QUERY PLAN " + q) if "player_game_logs" in str(r[3])]


def test_a_second_build_counts_nothing_and_says_the_same():
    with _Site() as s:
        first = s.held(1)
        assert len(first) == 6 and s.held(0) == first
        # Another season's game moves nothing; this season's does, and so does a corrected box.
        db.upsert_player_logs(s.conn, [_row("nba", "2026-03-30", "Man 1", 30.0)])
        s.held(0)
        db.upsert_player_logs(s.conn, [_row("nba", "2026-12-27", "Man 1", 30.0)])
        assert s.held(1)["Man 1"] == first["Man 1"] + 1
        db.upsert_player_logs(s.conn, [_row("nba", "2026-12-27", "Man 1", 0.0)])
        assert s.held(1) == first
        # Tonight's own game, already filed, is not before tonight; tomorrow it is.
        db.upsert_player_logs(s.conn, [_row("nba", TONIGHT, "Man 2", 30.0)])
        assert s.held(1) == first and s.held(1, "2026-12-30")["Man 2"] == first["Man 2"] + 1
        s.held(0, "2026-12-30")
        real = logcache.code_hash
        for f in (C.__file__, W.__file__):
            s.count("2026-12-30")                          # kept on the code as it is
            s.held(0, "2026-12-30")
            logcache.code_hash = lambda p, f=f: real(p) + ("new" if p == f else "")
            try:
                s.held(1, "2026-12-30")
            finally:
                logcache.code_hash = real


def test_the_count_asks_between_two_days_of_its_own_season():
    with _Site() as s:
        plan = _plan(s.conn, s.count()[1])
        assert len(plan) == 1 and "sport=? AND market=? AND period>? AND period<?" in plan[0], plan


def test_the_measurement_asks_from_the_season_before_and_scores_the_same_games():
    with _Site() as s:
        real = getattr(W, "first_day", None)
        for sport, season in (("nba", 2026), ("cbb", 2026), ("wnba", 2026), ("wnba", 2025)):
            s.asked.clear()
            got = W.measure(s.conn, sport, season)
            plan = _plan(s.conn, [q for q in s.asked if "FROM player_game_logs" in q])
            W.first_day = lambda *_a: ""                   # every season, as it was read
            try:
                assert got == W.measure(s.conn, sport, season) and got["n"] > 100, (sport, got)
            finally:
                W.first_day = real
            assert len(plan) == 1 and "sport=? AND market=? AND period>?" in plan[0], (sport, plan)


def test_no_league_files_a_game_before_its_seasons_first_day():
    for sport in SEASON_WINDOWS:
        for n in range(3 * 366):
            day = (datetime.date(2024, 1, 1) + datetime.timedelta(days=n)).isoformat()
            assert day >= W.first_day(sport, season_of(sport, day)), (sport, day)
    assert W.first_day("nba", 2026) == "2026-07-01" and W.first_day("wnba", 2026) == "2026-01-01"


def test_a_history_that_cannot_be_read_is_no_count_and_is_not_kept():
    with _Site() as s:
        class _Locked:
            def __getattr__(self, name):
                return getattr(s.conn, name)

            def execute(self, q, *a):
                if "FROM player_game_logs" in q:
                    raise sqlite3.OperationalError("database is locked")
                return s.conn.execute(q, *a)

        assert C.season_games(_Locked(), "nba", TONIGHT) is None
        assert C.season_games(s.conn, "nba", "no day") is None
        s.held(1)
        assert C.season_games(s.conn, "cbb", TONIGHT) is None and C.season_games(s.conn, "wnba", TONIGHT) is None
        os.environ[C.EARLY_ENV] = "off"
        assert C.season_games(s.conn, "nba", TONIGHT) is None


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
