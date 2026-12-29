"""One day's stat rows are asked for with the seasons named, and once a pass (engine/ledger._day_men).

No index of the history file starts with a sport and a day. Asked for a day without a season, a question walked every
row of the sport: the clubs of ten open baseball picks of a season gone by took 16.9 and 6.9 seconds of EVERY settle
pass on the box, and the no-show sweep's two questions a day most of its 23.0 and 23.5. What these hold:

  * neither the void of a game never played, nor the no-show sweep, nor the check of a man who sat out walks a sport;
  * the same picks are voided and the same are left open, whatever season a day's rows were filed under;
  * a pass asks for a day's men once, and the next pass asks again;
  * where one day has two men of one name, the club is the one the club index gave: the first by name.
"""

import datetime as dt
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import db, ledger                              # noqa: E402

YESTERDAY = (dt.date.today() - dt.timedelta(days=1)).isoformat()
THE_DAY_BEFORE = (dt.date.today() - dt.timedelta(days=2)).isoformat()
OLD = "2025-08-14"


def _row(sport, season, day, player, team, market="reb", value=7.0):
    return {"sport": sport, "season": season, "period": day, "game_id": f"{team}-{day}", "player": player,
            "team": team, "opponent": "ZZZ", "position": "F", "home": 1, "market": market, "value": value}


class _Site:
    """A journal beside a history of three seasons, and every question asked of the game logs."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hist = db.connect(os.path.join(self.tmp.name, "history.db"))
        self.conn = ledger.connect(os.path.join(self.tmp.name, "ledger.db"))
        rows = []
        for season in (2024, 2025, 2026):
            for d in range(1, 6):
                for team in ("CIN", "CLE", "NYY"):
                    rows += [_row("mlb", season, f"{season}-06-{d:02d}", f"{team} {i}", team, "hits") for i in range(4)]
        db.upsert_player_logs(self.hist, rows)
        self.hist.execute(db.TEAM_INDEX_SQL)
        self.hist.commit()
        self.asked: list = []
        self.hist.set_trace_callback(self.asked.append)
        return self

    def __exit__(self, *exc):
        self.conn.close()
        self.hist.close()
        self.tmp.cleanup()

    def games(self, sport, season, day, *games):
        db.upsert_games(self.hist, [
            {"sport": sport, "season": season, "period": day, "game_id": f"{away}@{home}", "home": home, "away": away,
             "date": day, "home_score": h, "away_score": a} for home, away, h, a in games])

    def logs(self, *rows):
        db.upsert_player_logs(self.hist, list(rows))

    def bet(self, sport, day, player, team=None, status="open", market="reb", actual=None, note=None):
        self.conn.execute(
            "INSERT INTO bets (ts, sport, date, player, team, market, side, line, odds, stake_units, stake_dollars, "
            "status, actual, why_note, category) VALUES (?,?,?,?,?,?,'OVER',3.5,-110,1,1,?,?,?,'main')",
            (day, sport, day, player, team, market, status, actual, note))
        self.conn.commit()

    def status(self):
        return {r[0]: r[1] for r in self.conn.execute("SELECT player, status FROM bets")}

    def held(self) -> list:
        """Every question asked of the logs since the last look, none of them a walk of a sport."""
        logs = [q for q in self.asked if "FROM player_game_logs" in q and q.lstrip().upper().startswith("SELECT")]
        self.hist.set_trace_callback(None)
        for q in logs:
            for step in (r[3] for r in self.hist.execute("EXPLAIN QUERY PLAN " + q)):
                assert not re.search(r"player_game_logs USING .*\(sport=\?\)", step) and "SCAN player" not in step, \
                    f"{step}: {q}"
        self.asked.clear()
        self.hist.set_trace_callback(self.asked.append)
        return logs

    def days(self) -> list:
        """The questions for a whole day's men, or clubs, among them (a pick's own line names its market)."""
        return [q for q in self.held() if "period=" in q.replace(" ", "") and "market" not in q]


def test_the_picks_of_a_game_never_played_are_voided_and_no_other():
    with _Site() as s:
        s.games("mlb", 2025, OLD, ("CIN", "CLE", None, None), ("NYY", "BOS", 3, 2))
        s.logs(_row("mlb", 2025, "2025-08-13", "Elly De La Cruz", "CIN", "hits"),
               _row("mlb", 2025, "2025-08-15", "Jos\u00e9 Ram\u00edrez", "CLE", "hits"),
               _row("mlb", 2025, OLD, "Aaron Judge", "NYY", "hits"))
        for man in ("Elly De La Cruz", "Jose Ramirez", "Aaron Judge", "Nobody Known"):
            s.bet("mlb", OLD, man, market="hits")
        s.asked.clear()
        voided = ledger.auto_void_unplayed(s.conn, s.hist, "2026-06-01")
        assert sorted((r["player"], r["team"]) for r in voided) == [("Elly De La Cruz", "CIN"), ("Jose Ramirez", "CLE")]
        assert s.status() == {"Elly De La Cruz": "void", "Jose Ramirez": "void", "Aaron Judge": "open",
                              "Nobody Known": "open"}
        days = s.days()
        assert len(days) == 3, f"three days around one, asked {len(days)} times"


def test_a_no_show_is_voided_and_a_day_is_asked_for_once_a_pass():
    with _Site() as s:
        # The season a league files the day under is the year before's for one, the year after's for the other.
        year = int(YESTERDAY[:4])
        for sport, season in (("nba", year - 1), ("cbb", year + 1)):
            s.games(sport, season, YESTERDAY, ("SAS", "TOR", 110, 104))
            s.logs(*[_row(sport, season, YESTERDAY, f"{sport} {team} {i}", team) for team in ("SAS", "TOR")
                     for i in range(6)])
        # The night before is a day of its own: this man played on it, and not yesterday.
        s.games("nba", year - 1, THE_DAY_BEFORE, ("SAS", "TOR", 101, 99))
        s.logs(*[_row("nba", year - 1, THE_DAY_BEFORE, f"Night Before {i}", "SAS") for i in range(6)])
        s.bet("nba", THE_DAY_BEFORE, "Night Before 2", "SAS", market="ast")
        # Its box is not filed: a final, and no man's line.
        s.games("nhl", year, YESTERDAY, ("BUF", "MTL", 3, 2))
        s.bet("nba", YESTERDAY, "Sat Out", "SAS")
        s.bet("cbb", YESTERDAY, "Sat Out Too", "SAS")
        s.bet("nba", YESTERDAY, "nba TOR 3", "TOR", market="ast")
        s.bet("nhl", YESTERDAY, "No Box Yet", "BUF", market="sog")
        s.bet("nba", YESTERDAY, "Voided Rightly", "TOR", status="void")
        s.bet("nhl", YESTERDAY, "Voided Early", "BUF", status="void")
        s.asked.clear()
        with ledger.name_index():
            ledger.settle_from_history(s.conn, s.hist)
        want = {"Sat Out": "void", "Sat Out Too": "void", "nba TOR 3": "open", "No Box Yet": "open",
                "Voided Rightly": "void", "Voided Early": "open", "Night Before 2": "open"}
        assert s.status() == want, s.status()
        days = s.days()
        assert len(days) == 3, f"three days of two leagues were asked for {len(days)} times: {days}"
        # The box lands: the next pass reads the day again.
        s.logs(*[_row("nhl", year, YESTERDAY, f"nhl {team} {i}", team) for team in ("BUF", "MTL") for i in range(6)])
        s.asked.clear()
        with ledger.name_index():
            ledger.settle_from_history(s.conn, s.hist)
        assert s.status() == {**want, "No Box Yet": "void", "Voided Early": "void"}, s.status()
        assert len(s.days()) == 4


def test_a_man_who_sat_out_and_was_graded_on_the_night_before():
    with _Site() as s:
        year = int(YESTERDAY[:4])
        for day in (THE_DAY_BEFORE, YESTERDAY):
            s.games("nba", year, day, ("SAS", "TOR", 110, 104))
            s.logs(*[_row("nba", year, day, f"SAS {i}", "SAS") for i in range(6)])
        s.logs(_row("nba", year, THE_DAY_BEFORE, "Kris Murray", "SAS", value=3.0),
               _row("nba", year, THE_DAY_BEFORE, "Bo Short", "TOR", value=4.0),
               _row("nba", year, YESTERDAY, "TOR 0", "TOR"))
        for man, actual in (("Kris Murray", 3.0), ("SAS 1", 7.0), ("Bo Short", 4.0)):
            s.bet("nba", YESTERDAY, man, "SAS", status="won", actual=actual)
        bets = {b["player"]: b for b in s.conn.execute("SELECT * FROM bets")}
        s.asked.clear()
        got = {man: ledger._sat_out_and_graded(s.hist, b, *ledger._hist_where(b)) for man, b in bets.items()}
        # One man on his club's box is no box to call him absent from, whatever the other club filed.
        assert got == {"Kris Murray": True, "SAS 1": False, "Bo Short": False}, got
        s.held()


def test_two_men_of_one_name_and_a_row_with_no_season():
    with _Site() as s:
        s.logs(_row("mlb", 2025, OLD, "Will Smith", "LAD", "hits"), _row("mlb", 2025, OLD, "Will Smith", "ATL", "runs"),
               _row("mlb", 2025, OLD, "No Club", "", "hits"))
        bet = lambda who: {"sport": "mlb", "date": OLD, "player": who}                   # noqa: E731
        s.asked.clear()
        for cache in (None, {}):
            assert ledger._bet_team(s.hist, bet("Will Smith"), cache) == "ATL"
            assert ledger._bet_team(s.hist, bet("No Club"), cache) is None
        s.held()
        s.logs(_row("mlb", None, OLD, "Filed Without One", "SEA", "hits"))
        assert ledger._bet_team(s.hist, bet("Filed Without One")) == "SEA"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
