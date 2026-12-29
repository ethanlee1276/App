"""College basketball: two players with one name are two men, each with his own school and his own numbers
(29 December 2026).

The game logs name a man and carry no number for him. 36 names were on two schools' rosters on 28 December 2026, and
every reader that asked for "his games" by name got both men's, or took the second for the first one transferred. The
Sim Games did the second: whoever's school had played less recently was left out of his own school's sims (by the
logs of 28 December, 15 men at the 178 schools that played on the 19th: UCLA's Trent Perry and his 30 minutes a game
was out for a Trent Perry at Kansas).

The board did the first: with both schools playing the same night one history held both men's games. On the 19th that
Trent Perry read 34, 2, 8, 39, 23 and 3 minutes in his newest six, two men's by turns, where his own were 34, 39, 32,
16, 25 and 32; and his longer rates mixed the two on every night.

A college player plays for one school a season, so a name in two schools' games of the SAME season is two men (ESPN's
own ids say so for 116 of the 117 such pairs in the 2026-27 boxes; engine/collegenames). A name whose other school is
another season's has transferred. In the NBA and the WNBA a man does change clubs within a season, and theirs are
read as before.

What is held here:
  * each man is in his own school's sims, on his own games alone, also when both schools play that night, and also
    when they play each other;
  * a transfer plays for his new school only, a namesake elsewhere or not;
  * the board reads one man's games a name: the regular where both schools play that night, and where the clubs'
    rosters place the name, the man they place; his longer shooting and rates are his own too;
  * an NBA trade, and a trade back, read as they did.

Run directly: `python3 tests/test_two_college_men_with_one_name_are_two_men.py`
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simcourt as C  # noqa: E402
from engine import simcourtboard as CB  # noqa: E402


def _logs(*men, sport: str = "cbb"):
    """The game-log table with each man's games: (name, school, season, [days], minutes, points)."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
                 " team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL,"
                 " PRIMARY KEY (sport, season, period, game_id, player, market))")
    for name, team, season, days, mins, pts in men:
        for d in days:
            for mk, v in (("min", mins), ("pts", pts), ("fga", pts * 0.8), ("reb", 4.0), ("ast", 2.0)):
                conn.execute("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,'OPP','S',1,?,?)",
                             (sport, season, d, f"{team}-{d}", name, team, mk, v))
    return conn


#: Auburn's plays 31 minutes, Georgetown's 22 and Jacksonville's 9, some nights all three.
AUB = ["2026-11-05", "2026-11-12", "2026-12-05", "2026-12-12", "2026-12-22"]
GTWN = ["2026-11-05", "2026-11-13", "2026-12-05", "2026-12-13", "2026-12-23"]
JAX = ["2026-11-06", "2026-12-05", "2026-12-19"]
THREE = (("Caleb Williams", "AUB", 2027, AUB, 31.0, 14.0), ("Caleb Williams", "GTWN", 2027, GTWN, 22.0, 7.0),
         ("Caleb Williams", "JAX", 2027, JAX, 9.0, 2.0), ("Someone Else", "AUB", 2027, AUB, 30.0, 11.0))
SEASONS = (2026, 2027)


def _rates(conn, teams, league="cbb"):
    return CB.player_rates(conn, teams, SEASONS, shots=[], league=league)


def test_each_man_plays_in_his_own_schools_sims():
    conn = _logs(*THREE)
    # Georgetown's played last, and only Auburn's and Jacksonville's schools are on the slate
    got = _rates(conn, ["AUB", "JAX", "LSU"])
    assert sorted(got["AUB"]) == ["Caleb Williams", "Someone Else"] and sorted(got["JAX"]) == ["Caleb Williams"], got
    assert got["AUB"]["Caleb Williams"]["min"] == 31.0 and got["AUB"]["Caleb Williams"]["games"] == len(AUB)
    assert got["JAX"]["Caleb Williams"]["min"] == 9.0 and got["JAX"]["Caleb Williams"]["games"] == len(JAX)
    assert got["LSU"] == {}
    assert CB.RATES_VERSION >= 5, "the kept rates are read again for them"


def test_two_of_them_on_one_slate_are_both_read_apart():
    got = _rates(_logs(*THREE), ["GTWN", "AUB"])
    for team, mins, days, pts in (("AUB", 31.0, AUB, 14.0), ("GTWN", 22.0, GTWN, 7.0)):
        man = got[team]["Caleb Williams"]
        assert man["min"] == mins and man["games"] == len(days) and man["missed"] == 0, (team, man)
        assert abs(man["pts"] - pts / mins) < 1e-3, "his points a minute, not the two men's together"
    # the two schools meet: each side has its own man, on his own minutes
    game = {"home": "AUB", "away": "GTWN", "spread": -4.5, "total": 150.0, "date": "2026-12-29", "tape": {}}
    teams = {t: CB.team_inputs(t, game, got, {}, set(), "cbb") for t in ("AUB", "GTWN")}
    m = C.Match({"home": "AUB", "away": "GTWN", "league": "cbb", "spread": -4.5, "total": 150.0, "teams": teams})
    assert sorted((p[0], p[1]) for p in m.players if p[0] == "Caleb Williams") == [("Caleb Williams", 0),
                                                                                  ("Caleb Williams", 1)], m.players


def test_a_transfer_plays_for_his_new_school_only():
    last = ["2025-11-08", "2025-12-01", "2026-02-20"]
    now = ["2026-11-09", "2026-12-10", "2026-12-20"]
    conn = _logs(("Moved On", "OLD", 2026, last, 28.0, 12.0), ("Moved On", "NEW", 2027, now, 30.0, 13.0),
                 # and with a namesake who has stayed at his own school through both seasons
                 ("Jay Smith", "OLD", 2026, last, 20.0, 8.0), ("Jay Smith", "NEW", 2027, now, 21.0, 9.0),
                 ("Jay Smith", "HOME", 2026, last, 15.0, 5.0), ("Jay Smith", "HOME", 2027, now[:2], 16.0, 6.0))
    got = _rates(conn, ["OLD", "NEW", "HOME"])
    assert got["OLD"] == {}, ("both of OLD's men left", got["OLD"])
    assert sorted(got["NEW"]) == ["Jay Smith", "Moved On"] and got["NEW"]["Moved On"]["games"] == 3
    assert got["NEW"]["Jay Smith"]["min"] == 21.0 and got["HOME"]["Jay Smith"]["games"] == 5, got
    # asked for one school at a time, as a pass with new teams asks (simgame_build.kept_rates), the answer is the same
    for t in ("OLD", "NEW", "HOME"):
        assert sorted(_rates(conn, [t])[t]) == sorted(got[t]), t


def test_the_pros_change_clubs_in_a_season_and_read_as_before():
    first, second, third = ["2026-10-25", "2026-10-28"], ["2026-11-20", "2026-11-22"], ["2026-12-26", "2026-12-28"]
    conn = _logs(("Traded Guard", "BOS", 2026, first, 30.0, 18.0), ("Traded Guard", "MIA", 2026, second, 33.0, 21.0),
                 ("Back Again", "BOS", 2026, first + third, 12.0, 4.0), ("Back Again", "MIA", 2026, second, 14.0, 5.0),
                 sport="nba")
    got = CB.player_games(conn, ["BOS", "MIA"], (2025, 2026), "nba")
    assert got["Traded Guard"]["team"] == "MIA" and len(got["Traded Guard"]["games"]) == 2
    assert got["Back Again"]["team"] == "BOS" and len(got["Back Again"]["games"]) == 4
    assert not any("others" in p for p in got.values()), got


# ---- the board -------------------------------------------------------------------------------------------------------

UCLA = ["2026-11-05", "2026-11-10", "2026-12-05", "2026-12-18"]
KU = ["2026-11-06", "2026-11-10", "2026-12-05", "2026-12-19"]          # his is the newest game of the name
PERRY = (("Trent Perry", "KU", 2027, KU, 5.0, 1.0), ("Trent Perry", "UCLA", 2027, UCLA, 30.0, 15.0),
         ("Kansas Guard", "KU", 2027, KU, 33.0, 17.0))


def _rows(conn):
    conn.row_factory = sqlite3.Row
    return conn


def test_the_board_reads_one_mans_games():
    import nba_build as B
    conn = _rows(_logs(*PERRY))
    h = B.player_history(conn, {"KU", "UCLA"}, sport="cbb", seasons=[2027, 2026])
    p = h["Trent Perry"]
    assert p["team"] == "UCLA" and p["minutes"] == [30.0] * 4 and p["pts"] == [15.0] * 4, (p["team"], p["minutes"])
    assert p["dates"] == sorted(UCLA, reverse=True) and h["Kansas Guard"]["minutes"] == [33.0] * 4
    # with one of the schools off tonight, the other's man is himself
    assert B.player_history(conn, {"KU"}, sport="cbb", seasons=[2027])["Trent Perry"]["minutes"] == [5.0] * 4
    # and where the rosters place the name (one school's lists it), the man they place
    k = B.player_history(conn, {"KU", "UCLA"}, sport="cbb", seasons=[2027], roster={"trent perry": "KU"})
    assert k["Trent Perry"]["team"] == "KU" and k["Trent Perry"]["minutes"] == [5.0] * 4, k["Trent Perry"]
    # last season's pair, one of them gone since: the man who plays now, his old school's games with him
    conn = _rows(_logs(("Jay Smith", "STAR", 2026, ["2026-01-10", "2026-02-20"], 36.0, 22.0),
                       ("Jay Smith", "OLD", 2026, ["2026-01-12", "2026-02-21"], 12.0, 4.0),
                       ("Jay Smith", "OLD", 2027, ["2026-11-09"], 14.0, 5.0),
                       ("Lee Jones", "WAS", 2026, ["2026-01-11"], 20.0, 8.0),
                       ("Lee Jones", "NOW", 2027, ["2026-11-10"], 25.0, 9.0),
                       ("Lee Jones", "ELSE", 2027, ["2026-11-11"], 3.0, 1.0)))
    h = B.player_history(conn, {"STAR", "OLD", "WAS", "NOW", "ELSE"}, sport="cbb", seasons=[2027, 2026])
    assert h["Jay Smith"]["team"] == "OLD" and h["Jay Smith"]["minutes"] == [14.0, 12.0, 12.0], h["Jay Smith"]
    assert h["Lee Jones"]["team"] == "NOW" and h["Lee Jones"]["minutes"] == [25.0, 20.0], h["Lee Jones"]


def test_a_transfer_and_a_pro_read_on_the_board_as_before():
    import nba_build as B
    conn = _rows(_logs(("Moved On", "OLD", 2026, ["2026-01-10", "2026-02-20"], 28.0, 12.0),
                       ("Moved On", "NEW", 2027, ["2026-11-09", "2026-12-10"], 30.0, 13.0)))
    h = B.player_history(conn, {"OLD", "NEW"}, sport="cbb", seasons=[2027, 2026])["Moved On"]
    assert h["team"] == "NEW" and h["minutes"] == [30.0, 30.0, 28.0, 28.0], h["minutes"]
    nba = _rows(_logs(("Traded Guard", "BOS", 2026, ["2026-10-25", "2026-10-28"], 30.0, 18.0),
                      ("Traded Guard", "MIA", 2026, ["2026-11-20", "2026-11-22"], 33.0, 21.0), sport="nba"))
    h = B.player_history(nba, {"BOS", "MIA"}, sport="nba", seasons=[2026])["Traded Guard"]
    assert h["team"] == "MIA" and h["minutes"] == [33.0, 33.0, 30.0, 30.0], h["minutes"]


def test_his_longer_rates_and_shooting_are_his_own():
    from engine import logcache
    from engine.nba import rates as RT, shooting as SH
    conn = _logs(*PERRY, ("Trent Perry", "FRESNO", 2026, ["2026-01-05"], 25.0, 10.0))   # UCLA's, before he moved
    for mk, v in (("fgm", 5.0), ("fta", 2.0), ("ftm", 1.0), ("fg3a", 4.0), ("fg3m", 1.0)):
        conn.execute("INSERT INTO player_game_logs SELECT DISTINCT sport, season, period, game_id, player, team,"
                     " opponent, position, home, ?, ? FROM player_game_logs", (mk, v))
    mins = {"UCLA": [30.0] * 4 + [25.0], "KU": [5.0] * 4 + [25.0]}
    for team, want in mins.items():
        got = [g["min"] for _d, g in RT._longrun(conn, "cbb", {"Trent Perry": team})["Trent Perry"]]
        assert got == want, (team, got)
        shot = [g["min"] for g in SH._longrun(conn, "cbb", {"Trent Perry": team})["Trent Perry"]]
        assert shot == want, (team, shot)
    # two schools' answers are kept apart, and a pro's names ask what they always asked
    real, seen = logcache.memo, []
    logcache.memo = lambda c, name, sport, seasons, fn, code=None, extra=None: seen.append(extra["names"]) or fn()
    try:
        for mod in (RT, SH):
            for ask in ({"Trent Perry": "UCLA"}, {"Trent Perry": "KU"}):
                mod.longrun(conn, "cbb", ask)
            for ask in ({"A Guard": "BOS"}, ["A Guard"]):
                mod.longrun(conn, "nba", ask)
    finally:
        logcache.memo = real
    assert len(set(seen[:2])) == 2 and seen[2] == seen[3] and seen[4:] == seen[:4], seen
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert src.count("{pp.player: pp.team for pp in slate.props if pp.player in hist}") == 2, "both reads are told"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
