"""Hockey's game reports say each club's rest and trip as basketball's do (8 December 2026).

Ethan, 8 December: "keep workin on the sims and game reports. There's still a lot to do u didn't finish". A
basketball report's Game facts have said for weeks which club is on the second night of a back-to-back or a third
game in four nights, how far it flew from its last game, the clocks it crossed and the altitude it meets
(engine/nba/schedspots, nba_build's schedule spots). A hockey report said the back-to-back alone, and only through
its goalie. Now the hockey build reads its clubs' week off the men who played it (schedspots.days_from_logs: the
NHL build reads no schedule of the week behind) and the same spots, the rinks' own table beside the arenas, and the
report says them in basketball's words. Context, as basketball's: the game model's own back-to-back is its own.

What is held here:
  * every one of the league's 32 clubs has its rink (shared buildings named as the NBA's table names them);
  * the week behind is read off the logs (home and away the right way round, the week only, a row that names no
    side left to its teammates), and the rest buckets are nba_build's;
  * a club's trip, clocks and altitude come off its last rink;
  * the report's Game facts say them, marked as basketball's are, and the goalie's back-to-back still reads where
    a board carries no spots;
  * the build hangs them on the board.

Run directly: `python3 tests/test_hockey_reports_say_rest_and_travel.py`
"""
import copy
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import leaguereport as L  # noqa: E402
from engine.nba import schedspots as SS  # noqa: E402

EL = __import__("test_every_league_gets_a_game_report")      # the shared hockey board (a sibling test file)
NHL_CLUBS = ("ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL "
             "TBL TOR UTA VAN VGK WPG WSH").split()


def test_every_club_has_its_rink():
    rinks = SS.ARENAS["nhl"]
    assert sorted(rinks) == sorted(NHL_CLUBS), sorted(set(rinks) ^ set(NHL_CLUBS))
    for code, (name, lat, lon, feet, utc) in rinks.items():
        assert name and 25 < lat < 54 and -124 < lon < -70 and 0 <= feet <= 5300 and -8 <= utc <= -5, code
    # a building two leagues share is named once
    nba = SS.ARENAS["nba"]
    for nhl, nba_club in (("BOS", "BOS"), ("CHI", "CHI"), ("COL", "DEN"), ("DAL", "DAL"), ("DET", "DET"),
                          ("LAK", "LAL"), ("NYR", "NYK"), ("PHI", "PHI"), ("TOR", "TOR"), ("UTA", "UTA"),
                          ("WSH", "WAS")):
        assert rinks[nhl] == nba[nba_club], (nhl, rinks[nhl], nba[nba_club])
    assert rinks["COL"][3] >= SS.HIGH_FT and rinks["UTA"][3] >= SS.HIGH_FT and rinks["CGY"][3] < SS.HIGH_FT


def _logs():
    """Two clubs' men, the week behind 2026-12-08: Vancouver home to Washington last night, at Seattle three nights
    ago; Tampa Bay home five nights ago and nothing since."""
    def row(day, team, opp, home):
        return {"date": day, "team": team, "opponent": opp, "home": home, "sog": 2.0}
    return {"Quinn Hughes": {"team": "VAN", "position": "D", "games": [
                row("2026-12-07", "VAN", "WSH", 1), row("2026-12-05", "VAN", "SEA", 0),
                row("2026-11-20", "VAN", "EDM", 1)]},
            "John Carlson": {"team": "WSH", "position": "D", "games": [row("2026-12-07", "WSH", "VAN", 0)]},
            "Nikita Kucherov": {"team": "TBL", "position": "RW", "games": [
                row("2026-12-03", "TBL", "FLA", 1), row("2026-12-08", "TBL", "VAN", 1)]},
            "No Side": {"team": "SEA", "position": "C", "games": [row("2026-12-06", "SEA", "CGY", None)]}}


def test_the_week_behind_is_read_off_the_logs_and_rested_as_basketball_rests():
    days = SS.days_from_logs(_logs(), "2026-12-08")
    assert days == {"2026-12-03": [{"home": "TBL", "away": "FLA"}],
                    "2026-12-05": [{"home": "SEA", "away": "VAN"}],
                    "2026-12-07": [{"home": "VAN", "away": "WSH"}]}, days
    assert SS.days_from_logs(_logs(), "not a day") == {}
    van, tbl, wsh = (SS.density(days, t, "2026-12-08") for t in ("VAN", "TBL", "WSH"))
    assert van == {"rest": "3in4", "games_in_4": 3, "games_in_6": 3, "rest_days": 1}, van
    assert wsh["rest"] == "b2b_home" and wsh["rest_days"] == 1, wsh
    assert tbl["rest"] == "1day" and tbl["rest_days"] == 5, tbl
    assert SS.density({}, "SEA", "2026-12-08")["rest"] == "2plus"
    # the spot carries the days since the club's last game, for the report's days off
    assert SS.team_spot("nhl", "TBL", "TBL", tbl, days, "2026-12-08")["rest_days"] == 5
    # the buckets are the build's own
    import nba_build
    for played in (set(), {1}, {1, 2}, {2}, {2, 4, 5}, {3, 5}):
        assert SS.rest_from(played) == nba_build.rest_from(played), played


def test_a_clubs_trip_its_clocks_and_altitude_come_off_its_last_rink():
    days = SS.days_from_logs(_logs(), "2026-12-08")
    games = [{"home": "TBL", "away": "VAN"}, {"home": "COL", "away": "WSH"}]
    spots = SS.spots(games, days, "2026-12-08", "nhl", {t: SS.density(days, t, "2026-12-08")
                                                        for t in ("TBL", "VAN", "COL", "WSH")})
    tbl_game, col_game = spots
    assert tbl_game["arena"] == "Benchmark International Arena" and col_game["feet"] == 5280
    van = tbl_game["teams"]["away"]
    assert van["from"] == "VAN" and van["days_since"] == 1 and van["tz_shift"] == 3 and van["miles"] > 2400, van
    assert {"long_trip", "clock", "3in4"} <= set(van["flags"]), van
    assert tbl_game["teams"]["home"]["from"] == "TBL" and tbl_game["teams"]["home"]["miles"] == 0
    wsh = col_game["teams"]["away"]
    assert wsh["from"] == "VAN" and "altitude" in wsh["flags"] and wsh["tz_shift"] == 1, wsh


def _board_with_spots():
    board = EL._nhl_board()
    g = board["games"][0]                      # BOS at TOR, 21 October 2026
    days = {"2026-10-20": [{"home": "BOS", "away": "MTL"}], "2026-10-18": [{"home": "CHI", "away": "TOR"}]}
    board["schedule_spots"] = SS.spots([g], days, "2026-10-21", "nhl",
                                       {t: SS.density(days, t, "2026-10-21") for t in ("BOS", "TOR")})
    return board


def test_the_report_says_each_clubs_rest_and_trip_and_marks_them():
    board = _board_with_spots()
    L.attach(board, "nhl")
    rep = board["game_reports"][0]
    facts = next(s for s in rep["sections"] if s["key"] == "facts")
    block = facts["blocks"][0]
    items = block["items"]
    assert "Rink: Scotiabank Arena." in items, items
    bos = next(i for i in items if i.startswith("Bruins:"))
    assert bos == "Bruins: on the second night of a back-to-back; traveled 429 miles from BOS a day ago.", bos
    tor = next(i for i in items if i.startswith("Maple Leafs:"))
    # three nights since its last game is two days off, never the bucket's "one day off" (DAYS_OFF_WORDS)
    assert tor == ("Maple Leafs: on two days off; traveled 438 miles from CHI 3 days ago; 1 time zone east of its "
                   "last game."), tor
    assert block["marks"] == {"on the second night of a back-to-back": "down"}, block.get("marks")
    # said once: the goalie's own back-to-back is not said a second time in the facts
    assert sum("back-to-back" in i for i in items) == 1, items


def test_a_board_with_no_spots_still_says_the_goalies_back_to_back():
    board = EL._nhl_board()
    L.attach(board, "nhl")
    items = next(s for s in board["game_reports"][0]["sections"] if s["key"] == "facts")["blocks"][0]["items"]
    assert "Bruins: on the second night of a back-to-back." in items, items
    assert not any(i.startswith("Rink:") for i in items)


def test_basketball_says_its_facts_as_it_did():
    board, meta = EL._nba_board()
    L.attach(board, "nba", meta=meta)
    items = next(s for s in board["game_reports"][0]["sections"] if s["key"] == "facts")["blocks"][0]["items"]
    assert any(i.startswith("Heat: on the second night of a back-to-back; traveled 1,760 miles from DEN a day ago")
               for i in items), items


def test_the_build_hangs_them_on_the_board():
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    i = src.index("REST AND TRAVEL FOR EACH GAME'S REPORT")
    part = src[i:i + 1500]
    assert "_ss.days_from_logs(players, date)" in part, part
    assert 'out["schedule_spots"] = _ss.spots(games, _days, date, "nhl"' in part, part
    assert "_ss.density(_days, t, date)" in part, part
    # read after the injury report drops the ruled-out men, and before the game reports are written
    assert src.index("ruled_out = {n for n, i in injuries.items()") < i < src.index('("game reports", lambda:')

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("  ok ", t.__name__)
    print(f"\n{len(tests)} tests passed.")
