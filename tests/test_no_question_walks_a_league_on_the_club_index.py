"""A question about one week, one day or one season never walks a whole league on the club index (engine/db.TEAM_INDEX).

On 25 November the history file got an index that starts with the club, for the team pages. SQLite then answered every
question that lists or groups clubs off it, however narrow the question was: every row of the league, every season, to
name the 32 clubs of one week. The settle pass asked one of those for every waiting NFL pick (33.0 and 21.5 seconds of
a grading pass on the box, for 122 and 138 picks), the NFL board two for the red zone (8.5 and 6.4 seconds). What these
hold:

  * none of them walks a league: the waiting pick's week, the day a bet belongs to, the day a stat file is owed for,
    the red zone, a baseball season's clubs, a college day's files and a college game's club codes;
  * a pass reads a week's two files once, however many picks wait on it, and the next pass reads them again;
  * every answer is the one the same question gave before.
"""

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import boxsettle, db, ledger, maintenance, redzone, teamdex      # noqa: E402

CLUBS = ("BUF", "MIA", "KC", "LV", "DEN", "LAC", "NE", "NYJ")
DAY = "2026-12-20"


def _row(sport, season, period, gid, player, team, opp, market, value, position="WR"):
    return {"sport": sport, "season": season, "period": period, "game_id": gid, "player": player, "team": team,
            "opponent": opp, "position": position, "home": 1, "market": market, "value": float(value)}


class _History:
    """Two seasons of three leagues, the club index on them, and every question asked of the game logs."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = db.connect(os.path.join(self.tmp.name, "history.db"))
        logs, games = [], []
        for season in (2025, 2026):
            for week in (14, 15):
                for i in range(0, len(CLUBS), 2):
                    home, away = CLUBS[i], CLUBS[i + 1]
                    # Week 15's last game is played on the Monday.
                    day = DAY if week == 15 and i < 6 else "2026-12-21" if week == 15 else "2026-12-13"
                    games.append({"sport": "nfl", "season": season, "period": f"{week:03d}",
                                  "game_id": f"{away}@{home}", "date": day.replace("2026", str(season)),
                                  "home": home, "away": away, "home_score": 20, "away_score": 17})
                    for team, opp in ((home, away), (away, home)):
                        for man in range(4):
                            name = f"{team} Man {man}"
                            for market, v in (("rec_yds", 10 + man), ("snap_pct", .2 * man), ("rz_tgt", man % 3),
                                              ("rz_car", (man + week) % 2)):
                                # The last man of each club is on the snap file alone.
                                if man == 3 and market != "snap_pct":
                                    continue
                                logs.append(_row("nfl", season, f"{week:03d}", f"{team}-{week}", name, team, opp,
                                                 market, v))
            for team, opp in (("NYY", "BOS"), ("BOS", "NYY")):
                for d in range(1, 6):
                    for man in range(3):
                        for market in ("hits", "runs"):
                            logs.append(_row("mlb", season, f"{season}-06-{d:02d}", f"{team} {man}-{season}-06-{d:02d}",
                                             f"{team} {man}", team, opp, market, (d * man) % 4, "OF"))
            for team, opp in (("TEX", "OU"), ("OU", "TEX")):
                for man in range(3):
                    for gid, market in (("401-box", "rec_yds"), ("401", "rec_yds"), ("401", "first_td")):
                        logs.append(_row("cfb", season, f"{season}-10-10", gid, f"{team} {man}", team, opp, market, man))
        db.upsert_games(self.conn, games)
        db.upsert_player_logs(self.conn, logs)
        self.conn.execute(db.TEAM_INDEX_SQL)
        self.conn.commit()
        self.asked: list = []
        self.conn.set_trace_callback(self.asked.append)
        return self

    def __exit__(self, *exc):
        self.conn.close()
        self.tmp.cleanup()

    def held(self, answer) -> list:
        """The questions the last answer asked of the game logs, none of them a walk of a league."""
        logs = [q for q in self.asked if "player_game_logs" in q and q.lstrip().upper().startswith("SELECT")]
        assert logs, "nothing was asked"
        self.conn.set_trace_callback(None)
        for q in logs:
            steps = [r[3] for r in self.conn.execute("EXPLAIN QUERY PLAN " + q)]
            walks = [s for s in steps if re.search(r"idx_logs_team \(sport=\?\)", s) or "SCAN player_game_logs" in s]
            assert not walks, f"{walks}: {q}"
        self.asked.clear()
        self.conn.set_trace_callback(self.asked.append)
        return logs


def _bet(player, week="2026-W15", day=DAY, market="receptions", sport="nfl"):
    return {"sport": sport, "date": week, "player": player, "market": market, "category": "main", "game_day": day,
            "team": None, "actual": None}


def test_the_picks_waiting_on_a_week_read_its_files_once_a_pass():
    with _History() as h:
        # On the snap file with no stat: he played. On it at zero snaps, or not on it: he did not.
        want = {"BUF Man 3": "zero", "MIA Man 0": "void", "Nobody At All": "void", "KC Man 3": "zero"}
        with ledger.name_index():
            got = {who: ledger._absent_player_verdict(h.conn, _bet(who)) for who in want}
        assert got == want, got
        asked = h.held(got)
        assert len(asked) == 2, f"four picks of one week asked its files {len(asked)} questions"
        # Outside a pass nothing is kept, and the answers are the same.
        assert {who: ledger._absent_player_verdict(h.conn, _bet(who)) for who in want} == want
        assert len(h.held(got)) == 8


def test_a_week_is_its_own_and_the_next_pass_reads_it_again():
    with _History() as h:
        # The week before is read beside it, never in its place; a season is its own.
        h.conn.execute("DELETE FROM player_game_logs WHERE sport='nfl' AND season=2026 AND period='015' AND team='MIA'")
        h.conn.commit()
        h.asked.clear()
        with ledger.name_index():
            def ask(week, day):
                return ledger._absent_player_verdict(h.conn, _bet("BUF Man 3", week, day))
            assert ask("2026-W15", DAY) is None, "a club that played is not on the file yet"
            assert ask("2026-W14", "2026-12-13") == "zero"
            assert ask("2025-W15", "2025-12-20") == "zero" and ask("2026-W15", DAY) is None
        assert len(h.held(None)) == 6
        # The stat file lands between two passes, then the snap file: the pass after both grades.
        for market, want in (("rec_yds", None), ("snap_pct", "zero")):
            db.upsert_player_logs(h.conn, [_row("nfl", 2026, "015", "MIA-15", "MIA Man 1", "MIA", "BUF", market, .8)])
            with ledger.name_index():
                assert ledger._absent_player_verdict(h.conn, _bet("BUF Man 3")) == want, market


def test_two_files_in_one_pass_are_read_apart():
    with _History() as h, _History() as other:
        other.conn.execute("DELETE FROM player_game_logs WHERE sport='nfl' AND market='snap_pct'")
        with ledger.name_index():
            assert ledger._absent_player_verdict(h.conn, _bet("BUF Man 3")) == "zero"
            assert ledger._absent_player_verdict(other.conn, _bet("BUF Man 3")) is None


def test_the_day_a_bet_belongs_to_is_found_by_the_man():
    with _History() as h:
        # A man with no row that week, whose club plays on one day of it.
        db.upsert_player_logs(h.conn, [_row("nfl", 2026, "014", "BUF-14", "Late Man", "BUF", "MIA", "rec_yds", 5),
                                       _row("nfl", 2026, "014", "NE-14", "Monday Man", "NE", "NYJ", "rec_yds", 5)])
        h.asked.clear()
        assert ledger._week_day_for(h.conn, _bet("Late Man", day=None), 2026, "015") == (
            DAY, "player's clubs all play that day", "")
        assert ledger._week_day_for(h.conn, _bet("Monday Man", day=None), 2026, "015")[0] == "2026-12-21"
        h.held(None)


def test_the_day_a_stat_file_is_owed_for():
    with _History() as h:
        assert maintenance._nfl_day_wanted(h.conn, DAY) is False, "every club that played is on it"
        h.held(None)
        h.conn.execute("DELETE FROM player_game_logs WHERE sport='nfl' AND season=2026 AND period='015' AND team='LV'")
        h.conn.commit()
        h.asked.clear()
        assert maintenance._nfl_day_wanted(h.conn, DAY) is True
        h.held(None)


def test_the_red_zone_and_a_baseball_season_say_the_same():
    with _History() as h:
        got = redzone._season_games(h.conn, 2026, None)
        h.held(None)
        plays = {(r[0], int(r[1])): r[2] for r in h.conn.execute(
            "SELECT team, period, SUM(value) FROM player_game_logs WHERE sport='nfl' AND season=2026 "
            "AND market IN ('rz_tgt','rz_car') GROUP BY team, period")}
        assert {(t, w): v for w, t, _o, v in got} == plays and len(got) == 2 * len(CLUBS), got
        assert [g for g in redzone._season_games(h.conn, 2026, 15) if g[0] != 14] == []
        h.asked.clear()
        kept = teamdex._kept_season(h.conn, "mlb", 2026)
        h.held(None)
        want: dict = {}
        for r in h.conn.execute(
                "SELECT team, player, position, market, COUNT(*), SUM(value), COUNT(DISTINCT game_id) FROM "
                "player_game_logs WHERE sport='mlb' AND season=2026 GROUP BY team, player, position, market"):
            want.setdefault(r[0], []).append(tuple(r)[1:])
        assert repr(kept) == repr(want) and set(kept) == {"NYY", "BOS"}, "the same clubs and rows in the same order"


def test_a_college_day_and_a_college_games_codes():
    with _History() as h:
        with ledger.name_index():
            files = ledger._cfb_day_files(h.conn, ("2026-10-10",))
        both = {"TEX", "OU"}
        assert files == (both, both, both), files
        h.held(None)
        # The play file spells one school another way than the schedule: the game comes back in the file's code.
        h.conn.execute("UPDATE player_game_logs SET team='TXS' WHERE sport='cfb' AND season=2026 AND team='TEX' "
                       "AND game_id='401'")
        h.conn.execute("UPDATE player_game_logs SET opponent='TXS' WHERE sport='cfb' AND season=2026 "
                       "AND opponent='TEX' AND game_id='401'")
        h.conn.commit()
        h.asked.clear()
        g = {"home": "TEX", "away": "OU", "period": "2026-10-10", "season": 2026, "game_id": "OU@TEX",
             "box_ids": ["401-box"]}
        got = boxsettle._official_codes(h.conn, "cfb", g)
        assert (got["home"], got["away"]) == ("TXS", "OU"), got
        h.held(None)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
