"""The basketball defence reads are kept until their rows change (engine/hoopsdvp, 14 December 2026).

"Matchup ratings" was 41.4 of the college build's seconds at 4:36 PM ET on 14 December, and 4.4 of the
NBA's: every build read the whole season's box scores again for tonight's defence ratings and, in college,
the points and threes allowed against the offenses faced. The arena read beside them was already kept
(0.18 s). What these hold:

  * each read comes back the same through the cache as off the table, is served while its rows hold, and
    is read again when they move, when the day it stops before moves, or when the threes switch does;
  * the ratings read only the markets they rate, in the order the key gives them, so nothing a board sees
    changes; and both reads stay on the season's range of the key, not the market index that walked every
    season's rows of a market (measured: 2.6 s against 2.0, and 0.68 against 0.45 for the faced read).

Run directly: `python3 tests/test_the_defence_reads_are_kept_until_their_rows_change.py`
"""
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, hoopsdvp as H, logcache                    # noqa: E402

MK = ("min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fgm", "fga", "fg3a", "ftm", "fta", "oreb")


class _Sandbox:
    """A history file and a feedstate directory of the test's own, with the cache switched on for that file."""

    def __enter__(self):
        self.dir = tempfile.mkdtemp()
        self.keep = os.environ.get("QB_FEEDSTATE_DIR")
        os.environ["QB_FEEDSTATE_DIR"] = os.path.join(self.dir, "feedstate")
        self.conn = db.connect(os.path.join(self.dir, "history.db"))
        self.enabled = logcache.enabled_for
        logcache.enabled_for = lambda conn: True
        return self

    def __exit__(self, *exc):
        logcache.enabled_for = self.enabled
        self.conn.close()
        if self.keep is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = self.keep
        shutil.rmtree(self.dir, ignore_errors=True)


def _season(sport="cbb", season=2026, start=1, days=24, seed=3):
    """Eight clubs meeting in pairs most days, ten players a side, every box-score market."""
    rnd = random.Random(seed)
    clubs = [f"C{i}" for i in range(8)]
    rows = []
    for day in range(start, start + days):
        date = f"2026-{11 + (day - 1) // 30:02d}-{(day - 1) % 30 + 1:02d}"
        pool = clubs[:]
        rnd.shuffle(pool)
        for j in range(0, 8, 2):
            h, a = pool[j], pool[j + 1]
            for team, opp, home in ((h, a, 1), (a, h, 0)):
                for p in range(10):
                    for m in MK:
                        rows.append({"sport": sport, "season": season, "period": date, "game_id": f"{date}-{h}",
                                     "player": f"{team}-{p}", "team": team, "opponent": opp, "position": "G",
                                     "home": home, "market": m, "value": float(rnd.randint(0, 9))})
    return rows


def _note(name, sport):
    return logcache.status().get(f"{name}.{sport}") or {}


def test_the_ratings_are_kept_while_their_rows_hold_and_read_again_when_they_move():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _season())
        season = 2026
        fresh = H.ratings(H.load(sb.conn, "cbb", season), before="2026-11-20",
                          threes_from_tries=H.tries_on("cbb"))
        got = H.board_ratings(sb.conn, "cbb", "2026-11-20")
        assert got == (fresh, False), "through the cache, the same ratings as off the table"
        assert _note("dvp_board", "cbb").get("kept") is False
        again = H.board_ratings(sb.conn, "cbb", "2026-11-20")
        assert again == got and _note("dvp_board", "cbb").get("kept") is True, _note("dvp_board", "cbb")
        # The next day: a game more counts, so it is read again.
        nxt = H.board_ratings(sb.conn, "cbb", "2026-11-21")
        assert _note("dvp_board", "cbb").get("kept") is False and nxt[0] != got[0]
        # A new box score moves the rows: read again, and it counts.
        db.upsert_player_logs(sb.conn, [{"sport": "cbb", "season": season, "period": "2026-11-19",
                                         "game_id": "late", "player": "X", "team": "C0", "opponent": "C1",
                                         "position": "G", "home": 1, "market": "pts", "value": 60.0}])
        moved = H.board_ratings(sb.conn, "cbb", "2026-11-20")
        assert _note("dvp_board", "cbb").get("kept") is False
        assert moved[0]["C1"]["pts"]["pg"] > got[0]["C1"]["pts"]["pg"], "the new rows are read"
        # The threes switch is part of what is kept: off, the threes read what fell.
        keep = os.environ.get(H.TRIES_ENV)
        os.environ[H.TRIES_ENV] = "off"
        try:
            off = H.board_ratings(sb.conn, "cbb", "2026-11-20")
            assert _note("dvp_board", "cbb").get("kept") is False
            assert "tries_pg" not in off[0]["C1"]["fg3m"] and "tries_pg" in moved[0]["C1"]["fg3m"]
        finally:
            if keep is None:
                os.environ.pop(H.TRIES_ENV, None)
            else:
                os.environ[H.TRIES_ENV] = keep


def test_the_faced_read_is_kept_the_same_way():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _season())
        rows = [r for r in H.load(sb.conn, "cbb", 2026) if r[3] in ("pts", "fg3a")]
        fresh = H._faced_keyed(H.ratings_faced(rows, ("pts", "fg3a"), before="2026-11-20"), ("pts", "fg3m"))
        got = H.board_faced(sb.conn, "cbb", "2026-11-20", False)
        assert got == fresh and got, "through the cache, the same read as off the table"
        assert _note("dvp_faced", "cbb").get("kept") is False
        assert H.board_faced(sb.conn, "cbb", "2026-11-20", False) == got
        assert _note("dvp_faced", "cbb").get("kept") is True
        H.board_faced(sb.conn, "cbb", "2026-11-22", False)
        assert _note("dvp_faced", "cbb").get("kept") is False, "another day is another read"
        assert H.board_faced(sb.conn, "nba", "2026-11-20", False) == {}, "the NBA does not read it"


def test_the_ratings_read_only_their_markets_in_the_keys_order_on_the_seasons_range():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _season() + _season(season=2025, seed=4))
        want = set(H.MARKETS) | set(H.ALSO)
        every = H.load(sb.conn, "cbb", 2026)
        rated = H.load_rated(sb.conn, "cbb", 2026)
        assert rated == [r for r in every if r[3] in want], "the same rows, in the same order, less the unread"
        assert len(rated) < len(every) and {r[3] for r in rated} == want
        assert H.ratings(rated, before="2026-11-20", threes_from_tries=True) == H.ratings(
            every, before="2026-11-20", threes_from_tries=True)
        plans = []
        for sql in ("SELECT period, team, opponent, market, value FROM player_game_logs WHERE sport=? AND season=? "
                    "AND +market IN ('pts', 'reb')",):
            plans.append(" ".join(str(r[-1]) for r in sb.conn.execute("EXPLAIN QUERY PLAN " + sql, ("cbb", 2026))))
        assert all("season=?" in p and "market=?" not in p for p in plans), plans
        src = (ROOT / "engine" / "hoopsdvp.py").read_text()
        assert src.count("AND +market IN (") == 2, "both reads keep the market off the index"


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for _name, fn in tests:
        fn()
    print(f"{len(tests)} tests passed.")
