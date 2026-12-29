"""A football playoff game's report knows it is one, and the Super Bowl is at its own stadium, not abroad.

29 December 2026: a wild card board and a Super Bowl board were built on made-up brackets, before there is one. The
schedule the reports read kept the regular season alone, so from the wild card round on a report had no coaches, no
rest and no travel, and nothing said the loser goes home. The Super Bowl, the one game at a neutral site in January or
February, was called "an international trip, with a long flight", and shown at the listed home team's own stadium,
with its roof: an open-air roof there hangs a wind on a game in a dome.

    python3 tests/test_the_playoffs_are_read_as_playoffs.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import fatigue as FT                                 # noqa: E402
from engine import gamereport as GR                              # noqa: E402
from engine import nflwx as WX                                   # noqa: E402
from engine import pipeline as P                                 # noqa: E402
from engine import spots as SP                                   # noqa: E402
from engine.sources import nflverse as NV                        # noqa: E402


def _row(week, away, home, day, kind="REG", **kw):
    return dict({"season": "2026", "week": str(week), "game_type": kind, "gameday": day, "gametime": "16:30",
                 "home_team": home, "away_team": away, "location": "Home", "stadium": "", "roof": "outdoors",
                 "surface": "grass", "home_rest": "7", "away_rest": "7", "div_game": "0", "home_coach": "Coach Home",
                 "away_coach": "Coach Away", "home_score": "", "away_score": ""}, **kw)


SB = _row(22, "BUF", "SF", "2027-02-14", "SB", location="Neutral", stadium="SoFi Stadium")
WC = _row(19, "PIT", "CIN", "2027-01-16", "WC", div_game="1")
REG = [_row(3, "PIT", "CIN", "2026-09-27", div_game="1"), _row(12, "CIN", "PIT", "2026-11-29", div_game="1")]


def _sched():
    raw = [*REG, WC, SB]
    return SP.Schedule([SP.parse_row(r) for r in raw], [SP.parse_row(r, playoffs=True) for r in raw])


def test_the_schedule_finds_a_playoff_game_and_counts_none():
    s = _sched()
    assert len(s.rows) == 2 and s.game(home="CIN", away="PIT", day="2027-01-16") is None, "what is measured is as it was"
    g = s.playoff_game("CIN", "PIT", "2027-01-16")
    assert g["round"] == "WC" and g["coach"]["CIN"] == "Coach Home"
    assert SP.game_spots(s, g, "PIT")["div_rematch"] == "third meeting with CIN this season"
    assert s.playoff_game("CIN", "PIT", "2027-01-17") is None
    assert s.playoff_game("SF", "SEA", "2027-01-16") is None, "another game of the same day"


def _ctx(row, home, away, sport="nfl", **g):
    s = _sched()
    return NS(sport=sport, g=dict({"date": row["gameday"], "kickoff": row["gametime"], "home": home, "away": away}, **g),
              result={}, meta={}, home=home, away=away, teams=[away, home], sched=s, staff=None, units={}, name=lambda t: t,
              sched_row=GR.Ctx._sched_row(NS(sched=s, home=home, away=away, g={"date": row["gameday"]})))


def _facts(c):
    return " | ".join(str(x) for b in GR.sec_facts(c)["blocks"] for x in b.get("items") or [])


def test_the_report_says_which_round_it_is():
    said = _facts(_ctx(WC, "CIN", "PIT"))
    assert "Playoffs, wild card round: the loser's season is over" in said and "Coach Home" in said, said
    assert "The Super Bowl: the winner is the champion" in _facts(_ctx(SB, "SF", "BUF", neutral_site=True))
    assert "season is over" not in _facts(_ctx(REG[0], "CIN", "PIT")), "nothing on a regular-season game"


def _game(row, neutral=True):
    return NS(home=row["home_team"], away=row["away_team"], date=row["gameday"], kickoff=row["gametime"],
              neutral_site=neutral, venue=row["stadium"], roof=NV.schedule_roof(row), surface=row["surface"],
              home_rest=14, away_rest=14, weather=None)


def test_the_super_bowl_is_no_trip_abroad():
    notes = " ".join(FT.state_for(_game(SB), "SF")["notes"])
    assert "international" not in notes, notes
    london = dict(SB, gameday="2026-10-11", stadium="Wembley Stadium")
    assert "international trip" in " ".join(FT.state_for(_game(london), "SF")["notes"]), "London still is"
    g = _sched().playoff_game("SF", "BUF", "2027-02-14")
    assert "long_trip" not in SP.game_spots(_sched(), g, "BUF")


def test_a_playoff_game_moved_for_a_fire_is_no_trip_abroad():
    assert not WX.abroad("2027-01-18") and not WX.abroad("2027-02-14") and WX.abroad("2026-10-11") and WX.abroad("")


def test_the_super_bowl_is_at_its_own_stadium():
    assert WX.host_of("SoFi Stadium") in ("LA", "LAC") and WX.host_of("Mercedes-Benz Superdome") == "NO"
    assert WX.host_of("Wembley Stadium") == "" == WX.host_of("")
    assert NV.schedule_roof(SB) == "dome", "not the listed home team's open air"
    assert NV.schedule_roof(dict(SB, stadium="Mercedes-Benz Stadium")) == "closed"
    assert NV.schedule_roof(dict(SB, stadium="Raymond James Stadium", roof="dome")) == "outdoors"
    assert NV.schedule_roof(dict(REG[0], roof="open")) == "open", "every other game keeps the schedule's"
    st = P.venue_to_dict(_game(SB))
    assert st["name"] == "SoFi Stadium" and st["roof"] == "dome" and st["team"] != "SF", st
    assert P.venue_to_dict(_game(REG[0], neutral=False))["team"] == "CIN"


def test_an_open_super_bowl_gets_its_own_citys_forecast():
    asked = []
    g = _game(dict(SB, stadium="Raymond James Stadium"))
    WX.attach([g], forecast=lambda la, lo, day, when: asked.append((round(la), round(lo))) or {"temp_f": 65, "wind_mph": 9})
    assert asked == [(28, -83)] or asked == [(28, -82)], asked
    assert g.weather.wind_mph == 9


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in tests:
        f()
    print(f"{len(tests)} tests passed.")
