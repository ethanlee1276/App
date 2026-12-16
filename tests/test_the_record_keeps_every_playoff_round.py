"""The fantasy record keeps the playoff rounds, and still refuses a broken build.

engine/fantasyrecord.record keeps each week's projections until kickoff, and writes nothing for a file too thin to
be a real build, so a broken one cannot replace good rows. Until 2026-12-16 "too thin" was fewer than 100 skill
players on the whole file. A playoff round carries about 12 a club, so no round after the wild cards could reach
it: the review that day measured 46 to 54 on a conference round's file, 22 to 26 on a Super Bowl's, 92 to 97 on a
divisional round's. Three of the four rounds would have gone unrecorded every January. The floor is now 3 skill
players for each club on the file: 96 on a full 32-club week (the old floor was 100), 6 on a Super Bowl.
"""
import datetime as dt
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import fantasyrecord as R                         # noqa: E402

CLUBS = ["KC", "BUF", "PHI", "DET", "BAL", "SF", "LAR", "GB", "HOU", "PIT", "MIN", "TB", "WAS", "DEN", "LAC", "SEA",
         "CIN", "MIA", "DAL", "ATL", "NO", "IND", "JAX", "ARI", "CHI", "NYJ", "NYG", "LV", "NE", "CLE", "TEN", "CAR"]
POS = ("QB", "RB", "WR", "TE")


def _doc(week, clubs, each):
    """``each`` skill players and a defense for each club, every game on Sunday 24 January 2027."""
    players = [{"player": f"{c} Player {i}", "team": c, "position": POS[i % 4], "ppr": 10.0, "expected": 10.0}
               for c in clubs for i in range(each)]
    players += [{"player": f"{c} D/ST", "team": c, "position": "DEF", "ppr": 6.0, "expected": 6.0} for c in clubs]
    return {"season": 2026, "week": week, "built_at": "2027-01-23T12:00:00", "players": players,
            "teams": {c: {"date": "2027-01-24", "kickoff": "15:00", "opponent": "X"} for c in clubs}}


def _kept(doc):
    return R.record(sqlite3.connect(":memory:"), doc, now=dt.datetime(2027, 1, 23, 13, 0))


def test_every_playoff_round_is_kept():
    for week, clubs, each in ((19, 12, 12), (20, 8, 12), (21, 4, 12), (22, 2, 11)):
        got = _kept(_doc(week, CLUBS[:clubs], each))
        assert not got["skipped"] and got["written"] == clubs * (each + 1), (week, got)


def test_a_broken_build_is_still_refused():
    got = _kept(_doc(15, CLUBS, 2))
    assert got["written"] == 0 and got["skipped"].startswith("only 64 skill players on the file for 32 clubs"), got
    got = _kept(_doc(22, CLUBS[:2], 2))
    assert got["written"] == 0 and "only 4 skill players" in got["skipped"], got


def test_a_full_week_is_kept():
    got = _kept(_doc(15, CLUBS, 14))
    assert not got["skipped"] and got["written"] == 32 * 15, got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
