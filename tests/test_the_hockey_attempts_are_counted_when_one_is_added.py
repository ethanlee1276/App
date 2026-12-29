"""The hockey board's attempts are counted when an attempt is added, not on every build (engine/nhlattempts).

Every NHL build read every skater's attempts, a night at a time, off every shot of every season: 26.5 and 19.1 seconds
of it on the box in the two health files of 28 December, though the attempts arrive with a game's play-by-play. The
count is kept between builds now (engine/logcache), and these hold:

  * a second build counts nothing and gives every skater the same attempts, the ones the rows themselves say;
  * the count is made again when a game's attempts are added, when a stored attempt is read again and changed, when an
    attempt is given to another man where it stands, when the window it reads moves, and when the code changes;
  * a count that fails is not kept as an empty one;
  * a count that is made reads the attempts of its window, not those of every season.

Each build here is a new process's: the module is loaded afresh, as the box's builds are.
"""

import importlib
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import db, logcache                            # noqa: E402

SKATERS = ("Ann Lee", "Bo Diaz", "Cy Roy", "Di Fox")
DAYS = [f"2026-{m:02d}-{d:02d}" for m in (10, 11) for d in range(1, 11)]


def _shot(gid, ev, date, shooter, kind="sog", season=2026):
    return {"game_id": gid, "event_id": ev, "date": date, "season": season, "team": "AAA", "opponent": "BBB",
            "shooter_id": shooter[:2], "shooter": shooter, "goalie_id": "", "goalie": "", "kind": kind, "x": 50.0,
            "y": 0.0, "dist": 30.0, "angle": 0.0, "shot_type": "wrist", "strength": "ev", "empty_net": 0,
            "rebound": 0, "rush": 0, "is_goal": int(kind == "goal"), "period": 1, "assist1": "", "assist2": "",
            "t": 100, "pulled": 0}


class _Site:
    """A history file with two seasons of attempts, and the reads kept as the box keeps them."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was = (os.environ.get("QB_FEEDSTATE_DIR"), logcache.enabled_for)
        os.environ["QB_FEEDSTATE_DIR"] = self.tmp.name
        logcache.enabled_for = lambda conn: True
        self.conn = db.connect(os.path.join(self.tmp.name, "history.db"))
        rows = []
        for n, day in enumerate([d.replace("2026-", "2025-") for d in DAYS] + DAYS):
            for i, who in enumerate(SKATERS):
                for k in range(1 + (n * 3 + i) % 6):
                    rows.append(_shot(2026000000 + n, 10 * i + k, day, who, ("sog", "miss", "goal", "block")[k % 4],
                                      int(day[:4])))
            rows.append(_shot(2026000000 + n, 99, day, "", "miss"))
        db.upsert_nhl_shots(self.conn, rows)
        self.asked: list = []
        self.conn.set_trace_callback(self.asked.append)
        return self

    def __exit__(self, *exc):
        self.conn.close()
        logcache.enabled_for = self.was[1]
        if self.was[0] is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = self.was[0]
        self.tmp.cleanup()

    def players(self, since=DAYS[0]):
        out = {who: {"position": "C", "games": [{"date": d} for d in DAYS if d >= since]} for who in SKATERS}
        out["Goalie"] = {"position": "G", "games": [{"date": DAYS[-1]}]}
        return out

    def build(self, since=DAYS[0]):
        """One board build's (players, games that took attempts, counts made)."""
        import engine
        sys.modules.pop("engine.nhlattempts", None)
        if hasattr(engine, "nhlattempts"):
            delattr(engine, "nhlattempts")
        self.asked.clear()
        players = self.players(since)
        n = importlib.import_module("engine.nhlattempts").attach(self.conn, players)
        return players, n, sum("FROM nhl_shots" in q and "GROUP BY" in q for q in self.asked)

    def said(self, since=DAYS[0]):
        """What the rows themselves say, the count as it was asked before it was kept."""
        got = {(r[0], r[1]): (float(r[2]), float(r[3])) for r in self.conn.execute(
            "SELECT shooter, date, COUNT(*), SUM(CASE WHEN kind IN ('goal', 'sog') THEN 1 ELSE 0 END) FROM nhl_shots "
            "WHERE shooter != '' AND date >= ? GROUP BY shooter, date", (since,))}
        players = self.players(since)
        n = 0
        for who, p in players.items():
            for g in p["games"]:
                if p["position"] != "G" and (who, g["date"]) in got:
                    g["att"], g["onnet"] = got[(who, g["date"])]
                    n += 1
        return players, n


def test_a_second_build_counts_nothing_and_says_the_same():
    with _Site() as site:
        first = site.build()
        assert first == (*site.said(), 1) and first[1] == len(SKATERS) * len(DAYS)
        assert site.build() == (*site.said(), 0), "the second build counted every attempt again"
        assert logcache.status()["nhl_attempts.nhl"]["kept"] is True


def test_a_new_game_a_changed_attempt_and_another_man_are_each_counted():
    with _Site() as site:
        ann = lambda built: built[0]["Ann Lee"]["games"][-1]                             # noqa: E731
        was = ann(site.build())
        # A game's attempts are added.
        db.upsert_nhl_shots(site.conn, [_shot(2026000900, k, DAYS[-1], "Ann Lee") for k in range(3)])
        built = site.build()
        assert built == (*site.said(), 1) and ann(built)["att"] == was["att"] + 3
        assert site.build() == (*site.said(), 0)
        # A stored attempt is read again: a miss was a goal.
        db.upsert_nhl_shots(site.conn, [_shot(2026000900, 0, DAYS[-1], "Ann Lee", "miss")])
        built = site.build()
        assert built == (*site.said(), 1) and ann(built)["onnet"] == was["onnet"] + 2
        assert site.build() == (*site.said(), 0)
        # An attempt is another man's, named where it stands: its row is the same row.
        site.conn.execute("UPDATE nhl_shots SET shooter='Ann Lee (D)' WHERE game_id=2026000900 AND event_id=1")
        site.conn.commit()
        built = site.build()
        assert built == (*site.said(), 1) and ann(built)["att"] == was["att"] + 2
        assert site.build() == (*site.said(), 0)


def test_a_window_that_moves_and_new_code_are_counted_again():
    with _Site() as site:
        site.build()
        assert site.build(DAYS[8]) == (*site.said(DAYS[8]), 1) and site.build(DAYS[8])[2] == 0
        was = logcache.code_hash
        logcache.code_hash = lambda p: was(p) + "new"
        try:
            assert site.build(DAYS[8]) == (*site.said(DAYS[8]), 1), "new code served the old code's count"
        finally:
            logcache.code_hash = was


def test_a_count_that_fails_is_not_kept():
    class Locked:
        """The connection, but the count itself cannot be read."""
        def __init__(self, conn):
            self.conn = conn

        def execute(self, q, *a):
            if "GROUP BY" in q:
                raise RuntimeError("database is locked")
            return self.conn.execute(q, *a)

    with _Site() as site:
        from engine import nhlattempts
        try:
            nhlattempts.attach(Locked(site.conn), site.players())
            raise AssertionError("a failed count was passed over")
        except RuntimeError:
            pass
        assert site.build() == (*site.said(), 1)


def test_a_count_reads_the_attempts_of_its_window():
    with _Site() as site:
        site.build()
        q = next(q for q in site.asked if "FROM nhl_shots" in q and "GROUP BY" in q)
        plan = [r[3] for r in site.conn.execute("EXPLAIN QUERY PLAN " + q)]
        assert any("nhl_shots_date (date>" in step for step in plan), plan
        # The highest row and the names are seeks, never a walk of the table.
        for q in [q for q in site.asked if "FROM nhl_shots" in q and "GROUP BY" not in q]:
            for step in (r[3] for r in site.conn.execute("EXPLAIN QUERY PLAN " + q)):
                assert not step.startswith("SCAN nhl_shots"), (q, step)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
