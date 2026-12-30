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


def _sums(t):
    """Home and road records, added up number by number."""
    home, away = ([int(x) for x in (t[k] + "-0").split("-")[:3]] for k in ("home", "away"))
    return [a + b for a, b in zip(home, away)]


def test_a_tie_is_in_the_home_or_the_road_record_too():
    """30 December 2026, live: Pittsburgh 8-6-1 with 6-1 at home and 2-5 away, a game short; Ottawa 24-11-5 with 13-8
    and 11-8, five overtime losses among its losses there and nowhere else on the row."""
    stats = lambda **kw: [{"name": k, "value": v} for k, v in kw.items()]                              # noqa: E731
    feed = {"standings": {"entries": [{"team": {"abbreviation": "PIT"}, "stats": stats(wins=8, losses=6, ties=1) + [
        {"name": "Home", "type": "home", "displayValue": "6-1"}, {"name": "Road", "type": "road", "displayValue": "2-5-1"}]}]}}
    pit = _records(standings.from_feed("nfl", leaguestandings.parse_espn(feed), 2026))["PIT"]
    assert (pit["record"], pit["home"], pit["away"]) == ("8-6-1", "6-1", "2-5-1") and _sums(pit) == [8, 6, 1], pit
    ott = {"teamAbbrev": {"default": "OTT"}, "seasonId": "20262027", "wins": 24, "losses": 11, "otLosses": 5, "homeWins": 13,
           "homeLosses": 5, "homeOtLosses": 3, "roadWins": 11, "roadLosses": 6, "roadOtLosses": 2, "streakCode": "W",
           "streakCount": 1, "l10Wins": 8, "l10Losses": 2, "l10OtLosses": 0}
    ott = _records(standings.from_feed("nhl", leaguestandings.parse_nhl({"standings": [ott]}, 2026), 2026))["OTT"]
    assert (ott["record"], ott["home"], ott["away"]) == ("24-11-5", "13-5-3", "11-6-2") and _sums(ott) == [24, 11, 5], ott
    # Our own count keeps the same three numbers.
    ot = '{"ended_in": "OT"}'
    conn = _book([_game("nfl", 2026, "2026-09-13", "PIT", "BAL", 20, 20), _game("nfl", 2026, "2026-09-20", "CLE", "PIT", 10, 20),
                  _game("nhl", 2026, "2026-10-10", "TBL", "OTT", 2, 3), _game("nhl", 2026, "2026-10-12", "OTT", "TBL", 3, 2, ot),
                  _game("nhl", 2026, "2026-10-14", "TBL", "MTL", 3, 4, ot)])
    pit = _records(standings.compute(conn, "nfl", season=2026, today="2026-12-30"))["PIT"]
    assert (pit["record"], pit["home"], pit["away"], pit["streak_label"]) == ("1-0-1", "1-0", "0-0-1", "W1"), pit
    tbl = _records(standings.compute(conn, "nhl", season=2026, today="2026-12-30"))["TBL"]
    assert (tbl["record"], tbl["home"], tbl["away"]) == ("0-1-2", "0-0-1", "0-1-1"), tbl


def test_a_team_page_has_the_tables_record_for_the_season():
    """30 December 2026, live: Edmonton 28-9-4 at the top of its page and 28-13 under "Season by season"; Boston 24-8 and
    25-8. The season's table counts an overtime loss as the league does, and leaves out the NBA Cup's final."""
    from engine import nbacup, teamdex
    so = '{"ended_in": "SO"}'
    nhl = _book([_game("nhl", 2026, "2026-10-10", "CGY", "EDM", 2, 3), _game("nhl", 2026, "2026-10-12", "EDM", "CGY", 1, 2, so),
                 _game("nhl", 2026, "2026-10-14", "VAN", "EDM", 5, 1), _game("nhl", 2026, "2026-10-16", "EDM", "VAN", 4, 3, so)])
    nba = _book([_game("nba", 2026, "2026-12-01", "SAS", "BOS", 101, 111), _game("nba", 2026, "2026-12-03", "BOS", "SAS", 90, 99),
                 _game("nba", 2026, nbacup.FINALS[2026], "SAS", "BOS", 100, 110)])
    three = lambda r: (r + "-0").split("-")[:3]                                                        # noqa: E731
    for conn, sport, clubs in ((nhl, "nhl", ("EDM", "CGY", "VAN")), (nba, "nba", ("BOS", "SAS"))):
        table = _records(standings.compute(conn, sport, season=2026, today="2026-12-30"))
        for t in clubs:
            page = teamdex.profile(conn, sport, t)["seasons"][0]
            assert [three(page["record"]), page["pf_per_game"], page["games"]] == [
                three(table[t]["record"]), table[t]["pf_per_game"], table[t]["games"]], (t, page, table[t])
    assert teamdex.profile(nhl, "nhl", "EDM")["seasons"][0]["record"] == "2-1-1"
    assert teamdex.profile(nba, "nba", "BOS")["seasons"][0]["record"] == "1-1"
    # In the playoffs a game lost in overtime is a game lost.
    late = _book([_game("nhl", 2025, "2026-05-01", "EDM", "CGY", 1, 2, '{"ended_in": "OT", "type": 3}')])
    assert teamdex.profile(late, "nhl", "EDM")["seasons"][0]["record"] == "0-1"
    # The final was played: it is on the schedule and in the meetings.
    assert len(teamdex.season_schedule(nba, "nba", "BOS")["games"]) == 3
    assert teamdex.head_to_head(nba, "nba", "BOS", "SAS")["summary"]["record"] == "2-1"
    # Every season's record has its playoffs in it, and the page says so.
    more = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    assert "every game we hold, the playoffs too: record," in more


def test_a_hockey_clubs_form_reads_the_same_on_both_pages():
    """The race page (our count) had Tampa Bay's streak as a dash after an overtime loss, where Standings (the league's)
    had L1, and ten clubs' last ten as "8-2" where Standings had "8-2-0"."""
    ot = '{"ended_in": "SO"}'
    games = [_game("nhl", 2026, f"2026-11-{d:02d}", "MTL", "TBL", 1, 2) for d in range(1, 9)]             # eight won
    games += [_game("nhl", 2026, "2026-11-10", "MTL", "TBL", 4, 1), _game("nhl", 2026, "2026-11-12", "TBL", "MTL", 1, 4)]
    before = _records(standings.compute(_book(games), "nhl", season=2026, today="2026-12-30"))["TBL"]
    assert (before["last10_label"], before["streak_label"]) == ("8-2-0", "L2"), before
    after = _records(standings.compute(_book(games + [_game("nhl", 2026, "2026-11-14", "MTL", "TBL", 3, 2, ot)]), "nhl",
                                       season=2026, today="2026-12-30"))["TBL"]
    assert (after["last10_label"], after["streak_label"], after["points"]) == ("7-2-1", "L1", 17), after
    # A tie in football is still no run of anything.
    nfl = _book([_game("nfl", 2026, "2026-09-13", "PIT", "BAL", 20, 10), _game("nfl", 2026, "2026-09-20", "PIT", "CLE", 20, 20)])
    assert _records(standings.compute(nfl, "nfl", season=2026, today="2026-12-30"))["PIT"]["streak_label"] == "—"


def test_a_college_team_has_one_record_on_the_race_page():
    """The twelve had Georgia 12-1 and the SEC's table under it 11-1: the title game was in one and not the other."""
    from engine import cfprace
    T = __import__("test_the_playoff_race")
    games, ratings, ranks = T._league()
    for g in games:
        if not g["completed"]:
            g.update(completed=True, state="final", home_score=28, away_score=21)
    day = cfprace.ccg_start(2026).isoformat()
    title = {"home": "SE0", "away": "SE1", "home_conference": "SEC", "away_conference": "SEC", "date": day, "season": 2026,
             "season_type": 2, "conference_game": False, "neutral_site": True, "completed": True, "state": "final",
             "home_score": 20, "away_score": 24}
    before = cfprace.build(games, ratings, 2.71, 16.5, "2026-12-10", ranks=ranks, sims=100, seed=7)
    after = cfprace.build(games + [title], ratings, 2.71, 16.5, "2026-12-10", ranks=ranks, sims=100, seed=7)
    row = lambda out, t: next(x for x in out["standings"]["SEC"] if x["team"] == t)                    # noqa: E731
    (w, l), (w1, l1) = ([int(x) for x in row(before, t)["all"].split("-")] for t in ("SE0", "SE1"))
    assert row(after, "SE0")["all"] == f"{w}-{l + 1}" and row(after, "SE1")["all"] == f"{w1 + 1}-{l1}", (before, after)
    assert row(after, "SE0")["conf"] == row(before, "SE0")["conf"], "a title game is in no conference record"
    won, lost = cfprace._records(games + [title], 2026)                 # what The twelve prints
    printed = [x for x in after["today"]["seeds"] + after["teams"]] + [
        {"team": x["team"], "record": x["all"]} for c in after["standings"].values() for x in c]
    assert len(printed) > 30 and all(x["record"] == f"{won[x['team']]}-{lost[x['team']]}" for x in printed)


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
