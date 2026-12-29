"""The basketball boards' player history is read when a game is added, not on every build (nba_build.player_history).

Every NBA and college build read two seasons of tonight's clubs and built each man's history again: 19.0 and 6.0
seconds of the NBA's build on the box in the two health files of 28 December, 9.5 and 7.2 of college's. The history is
kept between builds now (engine/logcache), and these hold:

  * a second build asks for no rows and gets the same history word for word, down to the games its lists share, and
    the same names set aside; what a build adds to it afterwards is never in the next one's copy;
  * it is read again when a game of its seasons is added, when a man changes clubs on the rosters, when tonight has
    other clubs, when the overtime switch turns, when the code changes, and never for a season it does not read;
  * the two leagues' histories are their own, and one asked for with no seasons answers to every season.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import nba_build                                           # noqa: E402
from engine import db, logcache                            # noqa: E402

CLUBS = ("BOS", "NYK", "MIA", "LAL")
SEASONS = [2026, 2025]


def _day(season, n):
    return f"{season}-{11 + n // 28:02d}-{1 + n % 28:02d}"


def _box(sport, season, n, team, man, bump=0.0, name=None):
    i = CLUBS.index(team)
    line = {"min": 20.0 + (n * 3 + man) % 17, "pts": float((n * man + i) % 31), "reb": float((n + man) % 12),
            "ast": float((n * 2 + i) % 9), "fg3m": float((n + i) % 5), "stl": float(n % 3), "blk": float(man % 2),
            "tov": float((n + man) % 4)}
    return [{"sport": sport, "season": season, "period": _day(season, n), "game_id": f"{sport}{season}{n}{i // 2}",
             "player": name or f"{team} Man {man}", "team": team, "opponent": CLUBS[i ^ 1],
             "position": "S" if man < 5 else "B", "home": (n + i) % 2, "market": m, "value": v + bump}
            for m, v in line.items()]


class _Site:
    """Two leagues' history files over three seasons, and the reads kept as the box keeps them."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was = (os.environ.get("QB_FEEDSTATE_DIR"), logcache.enabled_for)
        os.environ["QB_FEEDSTATE_DIR"] = self.tmp.name
        logcache.enabled_for = lambda conn: True
        self.conn = db.connect(os.path.join(self.tmp.name, "history.db"))
        rows = []
        for sport in ("nba", "cbb"):
            for season in (2024, 2025, 2026):
                for n in range(15):
                    for team in CLUBS:
                        for man in range(7):
                            rows += _box(sport, season, n, team, man)
        db.upsert_player_logs(self.conn, rows)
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

    def build(self, teams=("BOS", "NYK"), sport="nba", seasons=SEASONS, roster=None, kept=True):
        """One build's (history, names set aside, reads of the logs)."""
        moved: set = set()
        logcache.enabled_for = lambda conn: kept
        self.asked.clear()
        try:
            hist = nba_build.player_history(self.conn, teams, sport=sport, seasons=seasons, roster=roster, moved=moved)
        finally:
            logcache.enabled_for = lambda conn: True
        return hist, moved, sum("FROM player_game_logs" in q for q in self.asked)

    def held(self, reads, **asked):
        """A build that reads the rows ``reads`` times and says what a build with nothing kept says."""
        got, plain = self.build(**asked), self.build(kept=False, **asked)
        assert plain[2] == 1 and repr(got[:1]) == repr(plain[:1]) and got[1] == plain[1], "not the rows' own answer"
        assert got[2] == reads, f"read {got[2]} times for {reads}: {asked}"
        return got


def test_a_second_build_reads_nothing_and_says_the_same():
    with _Site() as s:
        hist, moved, _n = s.held(1)
        assert len(hist) == 14 and moved == set() and hist["BOS Man 0"]["minutes_regulation"]
        # What this build adds to it (nba_build.history_context) stays this build's own.
        nba_build.history_context(s.conn, "nba", hist)
        assert "margins" in hist["BOS Man 0"]
        hist["BOS Man 0"]["games"][0]["pts"] = 99.0
        again, _moved, _n = s.held(0)
        man = again["BOS Man 0"]
        assert "margins" not in man and man["games"][0]["pts"] != 99.0
        assert all(g is man["by_week"][d] for g, d in zip(man["games"], man["dates"])), "the same games, shared"
        assert logcache.status()["hoops_history.nba"]["kept"] is True


def test_a_new_game_is_read_and_another_season_is_not():
    with _Site() as s:
        s.held(1)
        db.upsert_player_logs(s.conn, _box("nba", 2024, 20, "BOS", 1))
        s.held(0)
        db.upsert_player_logs(s.conn, _box("nba", 2026, 20, "BOS", 1))
        hist, _moved, _n = s.held(1)
        assert hist["BOS Man 1"]["dates"][0] == _day(2026, 20)
        # A box read again and corrected counts too.
        db.upsert_player_logs(s.conn, _box("nba", 2026, 20, "BOS", 1, bump=2.0))
        assert s.held(1)[0]["BOS Man 1"]["games"][0]["stl"] == 4.0 and s.held(0)
        # Asked for with no seasons, it is every season's, however none is said.
        s.held(1, seasons=None)
        s.held(0, seasons=[])
        for none in (None, []):
            db.upsert_player_logs(s.conn, _box("nba", 2024, 21 if none is None else 22, "BOS", 1))
            s.held(1, seasons=none)


def test_a_man_who_moves_is_set_aside_on_the_kept_copy_too():
    with _Site() as s:
        rosters = {"bos man 1": "BOS", "nyk man 2": "NYK"}
        assert s.held(1, roster=rosters)[1] == set()
        s.held(0, roster=dict(reversed(list(rosters.items()))))
        traded = {**rosters, "nyk man 2": "BOS"}
        for reads in (1, 0):
            hist, moved, _n = s.held(reads, roster=traded)
            assert moved == {"NYK Man 2"} and "NYK Man 2" not in hist
        # Six games for his new club: they are his history, and the ones before are still set aside.
        for n in range(20, 26):
            db.upsert_player_logs(s.conn, _box("nba", 2026, n, "BOS", 2, name="NYK Man 2"))
        for reads in (1, 0):
            hist, moved, _n = s.held(reads, roster=traded)
            assert moved == {"NYK Man 2"} and hist["NYK Man 2"]["team"] == "BOS" and len(hist["NYK Man 2"]["pts"]) == 6


def test_other_clubs_the_switch_new_code_and_the_other_league():
    with _Site() as s:
        s.held(1)
        assert set(s.held(1, teams=("MIA", "LAL"))[0]) == {f"{c} Man {i}" for c in ("MIA", "LAL") for i in range(7)}
        s.held(0, teams=("LAL", "MIA"))
        # College is its own copy: its history is read once beside the NBA's, and moves neither.
        s.held(1, teams=("LAL", "MIA"), sport="cbb")
        s.held(0, teams=("LAL", "MIA"))
        s.held(0, teams=("LAL", "MIA"), sport="cbb")
        was = os.environ.get(nba_build.OVERTIME_ENV)
        os.environ[nba_build.OVERTIME_ENV] = "off"
        try:
            assert "minutes_regulation" not in s.held(1, teams=("LAL", "MIA"))[0]["LAL Man 0"]
        finally:
            os.environ.pop(nba_build.OVERTIME_ENV) if was is None else os.environ.update({nba_build.OVERTIME_ENV: was})
        assert "minutes_regulation" in s.held(1, teams=("LAL", "MIA"))[0]["LAL Man 0"]
        # Each file the history is built with is part of what it is kept on.
        from engine import divisions, hoops, seasons
        from engine.sources import oddsapi
        real = logcache.code_hash
        for f in (nba_build.__file__, divisions.__file__, hoops.__file__, seasons.__file__, oddsapi.__file__):
            s.build(teams=("LAL", "MIA"))                   # kept on the code as it is
            s.held(0, teams=("LAL", "MIA"))
            logcache.code_hash = lambda p, f=f: real(p) + ("new" if p == f else "")
            try:
                s.held(1, teams=("LAL", "MIA"))
                s.held(0, teams=("LAL", "MIA"))
            finally:
                logcache.code_hash = real


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
