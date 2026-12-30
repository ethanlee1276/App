"""Every NFL week table is checked against the last week played.

Ethan, 2026-09-25: "is there any more scans or runs or anything you can
do too make sure we don't run into issue like that I have too find." Two
holes: `doctor.check_ingest_freshness` skipped the NFL outright (its
period is a week, not a date), and the unit ratings the matchup tape
ranks refreshed on Tuesdays only, with no retry. engine/freshness answers
both; the doctor, the nightly maintenance and the NFL build ask it.
"""
import datetime as dt
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import db, freshness                                  # noqa: E402

TODAY = dt.date(2026, 9, 25)          # a Friday: week 3 ended Monday the 21st


def _box(units_through=3, stats_through=3):
    c = db.connect(":memory:")
    games, logs = [], []
    for wk, day in ((1, "2026-09-07"), (2, "2026-09-14"), (3, "2026-09-21"), (4, "2026-09-27")):
        played = wk <= 3
        games.append({"sport": "nfl", "season": 2026, "period": f"{wk:03d}", "game_id": f"A@B{wk}",
                      "home": "B", "away": "A", "home_score": 20 if played else None,
                      "away_score": 17 if played else None, "date": day, "spread": 0.0,
                      "total": 44.0, "roof": "", "surface": "", "temp": None, "wind": None,
                      "extra": None})
        if wk <= stats_through:
            for mk, v in (("rec_yds", 50.0), ("snap_pct", 0.8)):
                logs.append({"sport": "nfl", "season": 2026, "period": f"{wk:03d}",
                             "game_id": f"A@B{wk}", "player": "P", "team": "A", "opponent": "B",
                             "position": "WR", "home": 0, "market": mk, "value": v})
    db.upsert_games(c, games)
    db.upsert_player_logs(c, logs)
    for wk in range(1, units_through + 1):
        c.execute("INSERT INTO team_units (sport, season, period, team, side, opp, plays, epa) "
                  "VALUES ('nfl', 2026, ?, 'A', 'off', 'B', 60, 1.0)", (str(wk),))
    return c


def test_a_current_box_is_current():
    r = freshness.football_weeks(_box(), "nfl", TODAY)
    assert r["played"] == 3 and r["behind"] == [], r
    assert freshness.line(r).endswith("All current.")


def test_unit_ratings_a_week_behind_are_named():
    r = freshness.football_weeks(_box(units_through=2), "nfl", TODAY)
    assert r["behind"] == ["unit ratings"], r
    assert "BEHIND: unit ratings" in freshness.line(r)


def test_a_week_inside_its_grace_is_not_due():
    """Week 3's Monday game two days ago is due; on Tuesday it is not."""
    r = freshness.football_weeks(_box(units_through=2, stats_through=2), "nfl", dt.date(2026, 9, 22))
    assert r["played"] == 2 and r["behind"] == [], r


def test_the_playoffs_never_wait_for_ratings_that_hold_none_of_them():
    """30 December 2026: the ratings stop at week 18 by design, so from the Wednesday after the wild card to the season's
    end every NFL page would have said "our data isn't all in yet ... This clears on its own when the data lands"."""
    from engine.sources.nflunits import Units
    u = Units()
    for kind, wk in (("REG", 18), ("POST", 19)):
        u.add({"season_type": kind, "week": str(wk), "posteam": "A", "defteam": "B", "rush": "1", "epa": "0.1",
               "success": "1", "yards_gained": "4"})
    assert {r["period"] for r in u.rows(2026)} == {"018"}, "the ratings count the playoffs now: freshness must too"

    def january(units_through, stats_through):
        c = _box()
        for wk, day in ((17, "2027-01-04"), (18, "2027-01-10"), (19, "2027-01-18")):
            c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, date) "
                      "VALUES ('nfl', 2026, ?, ?, 'B', 'A', 20, 17, ?)", (f"{wk:03d}", f"A@B{wk}", day))
            if wk <= stats_through:
                for mk in ("rec_yds", "snap_pct"):
                    c.execute("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, market, value) "
                              "VALUES ('nfl', 2026, ?, ?, 'P', 'A', ?, 1.0)", (f"{wk:03d}", f"A@B{wk}", mk))
            if wk <= units_through:
                c.execute("INSERT INTO team_units (sport, season, period, team, side, opp, plays, epa) "
                          "VALUES ('nfl', 2026, ?, 'A', 'off', 'B', 60, 1.0)", (f"{wk:03d}",))
        return freshness.football_weeks(c, "nfl", dt.date(2027, 1, 20))
    r = january(18, 19)
    assert r["played"] == 19 and r["behind"] == [], r
    assert january(17, 19)["behind"] == ["unit ratings"], "week 18's own plays are still waited for"
    assert january(18, 18)["behind"] == ["player stats", "snap counts"], "and the wild card's box scores"


def test_the_doctor_the_nightly_and_the_build_ask_it():
    doctor = open(os.path.join(ROOT, "doctor.py"), encoding="utf-8").read()
    assert "check_football_weeks, check_odds_budget" in doctor
    maint = open(os.path.join(ROOT, "engine", "maintenance.py"), encoding="utf-8").read()
    # The nightly's play-by-play read still asks the unit ratings first;
    # since 2026-10-13 it also runs while a finished game has no carry
    # chart (engine/carries.nfl_behind).
    assert 'if today.weekday() == 1 or _units_behind or _carries_behind or _weeks_behind:' in maint
    build = open(os.path.join(ROOT, "nfl_build.py"), encoding="utf-8").read()
    assert '_wk = _fresh.football_weeks(_fdb.connect(), "nfl")' in build
    assert 'print("  " + _fresh.line(_wk))' in build


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
