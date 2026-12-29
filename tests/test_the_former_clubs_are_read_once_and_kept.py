"""Every player's games club by club are read once and kept until the logs change (engine/reunion, 29 December 2026).

Each game's report names the men back with a club they played for. Each report asked for the whole league's games club
by club, and each ask counted every row the league has (three million on the box) to learn that none was new; then
each build, a process of its own, grouped them all again. On a 16-game Sunday that was 16 counts and a grouping. What
these hold:

  * sixteen games' lines count the league's rows no times and group them once, and the next build's not at all;
  * a row added, changed or taken away, and new code, read them again; another league's rows do not;
  * the answer and the report's lines are the ones the league grouped afresh gives, every time;
  * and a history file whose changes cannot be counted is asked how many rows it holds, as before.

Run directly: `python3 tests/test_the_former_clubs_are_read_once_and_kept.py`
"""
import importlib
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, logcache                                    # noqa: E402

CLUBS = ("MIN", "DET", "CHI", "SF", "NYJ", "LV")
CLUB = lambda t: f"the {t}s"                                       # noqa: E731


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


def _row(player, team, season, n, market="receptions", value=4.0, pos="WR", sport="nfl"):
    return {"sport": sport, "season": season, "period": f"{season}-W{n:02d}", "game_id": f"{season}{team}{n}",
            "player": player, "team": team, "opponent": "OPP", "position": pos, "home": 1, "market": market,
            "value": float(value)}


def _league(seed=5):
    """Sixty men, five seasons, one club a season: most move about, some come back."""
    rnd = random.Random(seed)
    rows = []
    for i in range(60):
        pos = rnd.choice(("WR", "TE", "RB", "QB"))
        for season in range(2022, 2027):
            team = rnd.choice(CLUBS)
            for n in range(1, rnd.randint(2, 9)):
                rows.append(_row(f"Man {i}", team, season, n, "receptions", rnd.randint(1, 8), pos))
                rows.append(_row(f"Man {i}", team, season, n, "rush_att", rnd.randint(0, 9), pos))
                rows.append(_row(f"Man {i}", team, season, n, "rush_yds", rnd.randint(0, 60), pos))
    return rows


def _build():
    """engine.reunion as a new build has it: nothing it kept in memory from the last one."""
    import engine
    sys.modules.pop("engine.reunion", None)
    if hasattr(engine, "reunion"):
        delattr(engine, "reunion")
    return importlib.import_module("engine.reunion")


def _old_stints(conn, sport="nfl"):
    """The league grouped afresh, as it was read before anything was kept."""
    out = {}
    for player, team, season, games, pos in conn.execute(
            "SELECT player, team, season, COUNT(DISTINCT game_id), MAX(position) FROM player_game_logs "
            "WHERE sport=? AND team IS NOT NULL AND team != '' GROUP BY player, team, season", (sport,)):
        out.setdefault(player, {}).setdefault(int(season), {})[team] = (int(games), str(pos or ""))
    return out


def _games(R, conn):
    """Sixteen games' lines, as sixteen reports ask for them, and what they cost: (lines, rows counts, groupings)."""
    rnd = random.Random(9)
    now = {who: next(iter(clubs[2026])) for who, clubs in _old_stints(conn).items() if 2026 in clubs}
    seen = []
    conn.set_trace_callback(seen.append)
    try:
        lines = [R.lines_for(conn, [(w, now[w]) for w in rnd.sample(sorted(now), 14)], 2026, CLUB) for _ in range(16)]
    finally:
        conn.set_trace_callback(None)
    # The rowid count is the cache's own fallback for a file whose changes cannot be counted.
    counts = sum(1 for s in seen if "COUNT(*)" in s and "FROM player_game_logs" in s)
    return lines, counts, sum(1 for s in seen if "GROUP BY player, team, season" in s)


def test_sixteen_games_count_nothing_and_read_the_league_once():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _league())
        R = _build()
        first, counts, groups = _games(R, sb.conn)
        assert (counts, groups) == (0, 1), (counts, groups)
        assert any(first) and "is back with the" in str(first), "the fixture has men to name"
        assert R.stints(sb.conn) == _old_stints(sb.conn)
        # The next build is another process: the league is not grouped again, and says the same.
        R = _build()
        again, counts, groups = _games(R, sb.conn)
        assert (counts, groups) == (0, 0) and again == first, (counts, groups)
        got, old = R.stints(sb.conn), _old_stints(sb.conn)
        assert got == old and list(got) == list(old), "the same men in the same order"
        assert logcache.status()["reunion_stints.nfl"]["kept"] is True
        # What a file grouped afresh for every report would have said.
        R._STINTS.clear()
        with_none = logcache.enabled_for
        logcache.enabled_for = lambda conn: False
        try:
            assert _games(_build(), sb.conn)[0] == first
        finally:
            logcache.enabled_for = with_none


def test_each_thing_it_is_made_from_reads_it_again():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _league())
        R = _build()

        def read(R):
            _, counts, groups = _games(R, sb.conn)
            assert counts == 0 and R.stints(sb.conn) == _old_stints(sb.conn)
            return groups
        assert read(R) == 1 and read(R) == 0
        # A new week's rows, in the same process and in the next build.
        db.upsert_player_logs(sb.conn, [_row("New Man", "MIN", 2026, 12)])
        assert read(R) == 1 and "New Man" in R.stints(sb.conn) and read(_build()) == 0
        # A row corrected in place, and one taken away: the count of rows would not have told the first.
        sb.conn.execute("UPDATE player_game_logs SET team='DET' WHERE player='New Man'")
        sb.conn.commit()
        assert read(R) == 1 and list(R.stints(sb.conn)["New Man"][2026]) == ["DET"] and read(_build()) == 0
        sb.conn.execute("DELETE FROM player_game_logs WHERE player='New Man'")
        sb.conn.commit()
        assert read(R) == 1 and "New Man" not in R.stints(sb.conn)
        # Another league's rows are none of its business.
        db.upsert_player_logs(sb.conn, [_row("Hoops Man", "BOS", 2026, 3, sport="nba", market="pts")])
        assert read(R) == 0 and read(_build()) == 0
        # New code.
        real = logcache.code_hash
        logcache.code_hash = lambda path: "new code"
        try:
            assert read(_build()) == 1
        finally:
            logcache.code_hash = real


def test_a_file_whose_changes_cannot_be_counted_is_asked_how_many_rows_it_holds():
    with _Sandbox() as sb:
        db.upsert_player_logs(sb.conn, _league())
        sb.conn.execute("DROP TRIGGER log_generations_insert")
        sb.conn.commit()
        R = _build()
        lines, counts, groups = _games(R, sb.conn)
        assert groups == 1 and counts >= 16 and any(lines)
        st = R.stints(sb.conn)
        db.upsert_player_logs(sb.conn, [_row("New Man", "MIN", 2026, 12)])
        assert R.stints(sb.conn) is not st and "New Man" in R.stints(sb.conn)


def test_a_history_that_cannot_be_read_says_nothing_and_says_so():
    import contextlib
    import io

    class Broken:
        def execute(self, *a):
            raise RuntimeError("no history")
    R = _build()
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        assert R.stints(Broken()) == {} and R.lines_for(Broken(), [("Man 1", "MIN")], 2026, CLUB) == []
    assert "club by club not read (RuntimeError: no history)" in said.getvalue()
    assert R._STINTS == {}, "a failure is not kept"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
