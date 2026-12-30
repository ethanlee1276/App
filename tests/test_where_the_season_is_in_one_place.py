"""Where each league's season is, in one file (engine/seasonstage): its dates agree with every other table that keeps one.

On 29 December 2026 three tables had this season's college playoff on wrong nights, and two counted a day or two of the
postseason as the regular season. These hold:

  * every playoff, bowl and tournament date here is one the season tables, the college bracket and the NCAA page know;
  * the NBA's play-in and college's First Four count as the postseason from their first night, this season's, and other
    seasons read as they did;
  * a day answers what is on and what comes next, and a club asks its league's own file;
  * the game reports speak of the NBA's deadline in its last three days, and of a second day running in college's
    conference tournaments alone.

Run directly: `python3 tests/test_where_the_season_is_in_one_place.py`
"""
import datetime as dt
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cfprace, ncaarace, oddsplan, playoffs, seasons, seasonstage as S  # noqa: E402


def _row(league, words):
    return next(r for r in S.DATES[league] if words in r[2])


def test_the_dates_agree_with_the_other_tables():
    for lg, rows in S.DATES.items():
        for a, b, what, _means in rows:
            assert a <= b, what
            start, end = seasons.window(lg, seasons.season_of(lg, a))
            assert lg == "mlb" or start <= a <= b <= end, (lg, what)
    nights = cfprace.PLAYOFF_NIGHTS
    assert _row("cfb", "quarterfinals")[:2] == nights["quarterfinals"]
    assert _row("cfb", "semifinals")[:2] == nights["semifinals"] and _row("cfb", "title")[0] == nights["final"][0]
    ncaa = ncaarace.NIGHTS[2026]
    assert _row("cbb", "Selection")[0] == ncaa["selection"]
    assert _row("cbb", "NCAA")[:2] == (ncaa["first_four"][0], ncaa["final"][0])
    for lg, what in (("nfl", "Super Bowl"), ("nfl", "wild card"), ("nba", "play-in"), ("cbb", "conference"),
                     ("cbb", "NCAA"), ("cfb", "title")):
        day = dt.date.fromisoformat(_row(lg, what)[1])
        assert oddsplan.season_phase(lg, day) not in (None, "regular"), (lg, what)


def test_the_odds_plans_table_turns_on_the_same_days():
    """30 December 2026: the plan's table kept the NHL's regular season to 16 April, six days into the playoffs, and opened
    baseball's on 25 March, so Opening Night would have been played under a grey "Season over" button."""
    day = lambda lg, what, i: dt.date.fromisoformat(_row(lg, what)[i])                  # noqa: E731
    for lg, what in (("nhl", "last week"), ("nba", "last ten days"), ("nfl", "Week 18")):
        last = day(lg, what, 1)
        assert oddsplan.season_phase(lg, last) == "regular", (lg, last)
        assert oddsplan.season_phase(lg, last + dt.timedelta(days=2)) == "playoffs", (lg, last)
    opens = day("mlb", "Opening Day", 0)
    assert oddsplan.season_phase("mlb", opens) == "regular" and oddsplan.season_phase("mlb", opens - dt.timedelta(days=1)) is None


def test_the_postseason_starts_the_night_it_starts():
    for lg, first in (("nba", "2027-04-13"), ("cbb", "2027-03-16")):
        before = (dt.date.fromisoformat(first) - dt.timedelta(days=1)).isoformat()
        assert playoffs.is_postseason(lg, 2026, first) and not playoffs.is_postseason(lg, 2026, before), lg
    assert playoffs.post_start("nba", 2025) == dt.date(2026, 4, 15) and playoffs.post_start("cbb", 2025) == dt.date(2026, 3, 17)


def test_a_day_says_what_is_on_and_what_comes_next():
    w = S.where("nba", "2027-02-20")
    assert w["phase"] == "regular" and [r["what"] for r in w["on"]] == ["the All-Star break"]
    assert [r["what"] for r in w["next"]] == ["the last ten days of the regular season", "the play-in"]
    assert S.where("cfb", "2026-12-29")["next"][0]["in_days"] == 1
    assert S.where("mlb", "2026-12-29")["phase"] == "off season" and S.where("ufc", "2026-12-29")["next"] == []


def test_a_club_asks_its_leagues_own_file():
    from engine import standings
    from engine.nba import stakes
    real = standings.compute, standings.team_rows, stakes.standing
    try:
        standings.compute = lambda *a, **k: {}
        standings.team_rows = lambda t: [{"team": "BOS", "wins": 60, "games": 80}]
        stakes.standing = lambda rows, group: {"BOS": {"state": "locked", "left": 2}}
        got = S.clubs(sqlite3.connect(":memory:"), "nba", "2027-04-09")
    finally:
        standings.compute, standings.team_rows, stakes.standing = real
    assert got == {"BOS": {"left": 2, "state": "locked", "says": "cannot move from its seed"}}
    assert S.clubs(None, "cbb", "2027-03-01") == {}


def test_the_reports_speak_on_the_days_that_matter():
    assert S.lines("nba", "2027-02-07") == [] and S.lines("nba", "2027-02-12") == []
    assert "The trade deadline is Thursday." in S.lines("nba", "2027-02-09")[0]
    assert "is today" in S.lines("nba", "2027-02-11")[0] and "82%" in S.lines("nba", "2027-02-11")[0]
    assert S.lines("cbb", "2027-02-20", ["Duke"]) == [] and S.lines("cbb", "2027-03-11") == []
    assert S.lines("cbb", "2027-03-11", ["the Blue Devils"])[0].startswith("The Blue Devils played yesterday too.")
    from engine import gamereport as GR, leaguereport as L
    g = {"home": "DUKE", "away": "UNC", "date": "2027-03-12"}
    spots = [{"home": "DUKE", "away": "UNC", "teams": {"home": {"rest": "b2b_home", "rest_days": 1}, "away": {"rest_days": 2}}}]
    c = GR.Ctx(g, {"date": "2027-03-12", "games": [g], "schedule_spots": spots}, sport="cbb",
               names={"DUKE": "Blue Devils", "UNC": "Tar Heels"}, meta={})
    said = L.nba_who(c)
    assert len(said) == 1 and "Blue Devils" in said[0] and "second day" in said[0], said
    spots[0]["teams"] = {"home": {}, "away": {"days_since": 1}}          # the other field that holds it
    assert "Tar Heels" in L.nba_who(c)[0], "his club's last game was yesterday"


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, f in tests:
        try:
            f()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
