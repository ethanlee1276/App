"""One club, one record, on every page (30 December 2026).

The Standings page prints the league's own table and the race page ours, counted off the finals on file. Held against
each other that day, club by club: the NBA's differed for two of thirty, because the NBA Cup's final was counted in our
table and is in nobody's record at the league (Boston 25-8 on the race page, 24-8 on Standings; San Antonio 29-7 and
29-6), and the season simulation started from ours.

    python3 tests/test_one_club_has_one_record.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, standings                                     # noqa: E402
from engine.sources import leaguestandings                           # noqa: E402


def _game(sport, season, day, away, home, a, h, extra=None):
    return {"sport": sport, "season": season, "period": day, "game_id": f"{day}:{away}@{home}", "date": day,
            "home": home, "away": away, "home_score": h, "away_score": a, "extra": extra}


def _book(rows):
    conn = db.connect(":memory:")
    db.upsert_games(conn, rows)
    conn.commit()
    return conn


def _records(table):
    return {t["team"]: t for t in standings.team_rows(table)}


def test_the_nba_cup_final_is_in_nobodys_record():
    from engine import nbacup
    final = nbacup.FINALS[2026]
    conn = _book([_game("nba", 2026, "2026-12-01", "SAS", "BOS", 101, 111),        # one of the 82
                  _game("nba", 2026, final, "SAS", "BOS", 100, 110),               # the final: an 83rd
                  _game("nba", 2026, "2026-12-13", "BOS", "BKN", 120, 100)])
    got = _records(standings.compute(conn, "nba", season=2026, today="2026-12-30"))
    assert (got["BOS"]["record"], got["SAS"]["record"]) == ("2-0", "0-1"), got
    assert got["BOS"]["points_for"] == 231 and got["BOS"]["streak_label"] == "W2"
    # The race's own games are the same set, so its head-to-heads and its count of games are too.
    assert len(standings.season_games(conn, "nba", 2026)) == 2
    # What the season is simulated from.
    from engine import futuresdata
    assert futuresdata.records(conn, "nba", 2026)["BOS"] == (2, 0)
    # Another league's game that night is a game, and every season with a Cup has its night.
    assert len(standings.season_games(_book([_game("nhl", 2026, final, "NYR", "BOS", 2, 3)]), "nhl", 2026)) == 1
    assert sorted(nbacup.FINALS) == list(range(2023, nbacup.SEASON + 1)), "a new season's Cup needs its final here"


def _pair(ours, league, made=("2026-12-30T01:47:49", "2026-12-30T02:58:17")):
    race = {"season": 2026, "generated_at": made[0],
            "standings": {"East": [{"team": t, "record": r} for t, r in ours.items()]}}
    table = {"season": 2026, "generated_at": made[1],
             "groups": [{"teams": [{"team": t, "record": r} for t, r in league.items()]}]}
    return table, race


def test_the_nightly_check_holds_the_two_tables_together():
    from engine import recordcheck as RC
    league = {"BOS": "24-8", "SAS": "29-6", "LAL": "25-8", "OTT": "24-11-5"}
    # The live pair of 30 December.
    found = RC.one_record("nba", *_pair({**league, "BOS": "25-8", "SAS": "29-7"}, league))
    assert [p["level"] for p in found] == [RC.BAD] and "BOS 25-8 and 24-8, SAS 29-7 and 29-6" in found[0]["what"], found
    assert RC.one_record("nba", *_pair(league, league)) == []
    # The same games and another record; a tie or an overtime loss is part of it.
    assert "two records over the same games" in RC.one_record("nhl", *_pair({"OTT": "24-12-4"}, {"OTT": "24-11-5"}))[0]["what"]
    # Not a fault: one club alone ahead (a feed a day behind), a race page behind last night's finals, a Standings page
    # older than the race page, another season's table.
    assert RC.one_record("cbb", *_pair({"LSU": "14-0", "DUKE": "11-2"}, {"LSU": "13-0", "DUKE": "11-2"})) == []
    assert RC.one_record("nba", *_pair(league, {**league, "BOS": "25-8", "LAL": "25-9"})) == []
    assert RC.one_record("nba", *_pair({**league, "BOS": "25-8", "SAS": "29-7"}, league,
                                       made=("2026-12-30T04:00:00", "2026-12-30T02:58:17"))) == []
    table, race = _pair({"BOS": "61-21", "SAS": "34-48"}, league)
    assert RC.one_record("nba", table, {**race, "season": 2025}) == []


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
