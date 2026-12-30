"""One odd row costs that row, never the page.

A schedule, a scoreboard and an injury board are lists of rows, and every parser of one walks it. One game listed as
null, or with a side that is not a club yet, raised inside the walk: the NBA's, the NHL's and college football's builds
died on it (the last board stood, going old) and the live scores of every game stopped. Of 7,651 changes made to one row
at a time over fourteen parsers, 421 ended that way (30 December 2026).

Now the other rows are read, what was left out is printed, and a page of which nothing can be read is a failed read, so
that a page that changed its shape never passes for a day without a game. A box score is read whole or not at all: a man
left out of it would look like a man who did not play, so the game waits, and only that game.

    python3 tests/test_one_odd_row_costs_that_row_never_the_page.py
"""
from __future__ import annotations

import contextlib
import copy
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from engine import db
from engine.sources import cfbdata, espnhoops, espninjuries, fetch, livescores, nhldata, nhlstarters

WHEN = "2026-12-29T00:00Z"
BOS = {"id": "2", "abbreviation": "BOS", "displayName": "Boston Celtics", "location": "Boston", "name": "Celtics"}
MIA = {"id": "14", "abbreviation": "MIA", "displayName": "Miami Heat", "location": "Miami", "name": "Heat"}
DEN = {"id": "7", "abbreviation": "DEN", "displayName": "Denver Nuggets", "location": "Denver", "name": "Nuggets"}
UTA = {"id": "26", "abbreviation": "UTAH", "displayName": "Utah Jazz", "location": "Utah", "name": "Jazz"}


BRU = {"id": "1", "abbreviation": "BOS", "displayName": "Boston Bruins"}
CAN = {"id": "10", "abbreviation": "MTL", "displayName": "Montreal Canadiens"}
NYR = {"id": "13", "abbreviation": "NYR", "displayName": "New York Rangers"}
OIL = {"id": "6", "abbreviation": "EDM", "displayName": "Edmonton Oilers"}


def _event(i, home, away):
    def side(team, where, score):
        return {"id": team["id"], "homeAway": where, "team": team, "score": score,
                "probables": [{"name": "probableStartingGoalie", "athlete": {"displayName": f"Goalie {team['id']}"},
                               "status": {"name": "Confirmed", "type": "confirmed"}}]}
    status = {"period": 4, "displayClock": "0:00", "type": {"id": "3", "state": "post", "completed": True}}
    return {"id": str(i), "date": WHEN, "season": {"year": 2027, "type": 2}, "status": status,
            "competitions": [{"id": str(i), "date": WHEN, "status": status,
                              "competitors": [side(home, "home", "101"), side(away, "away", "99")]}]}


def _game(i, home, away):
    return {"id": i, "gameType": 2, "gameState": "OFF", "startTimeUTC": "2026-12-29T00:00:00Z",
            "homeTeam": {"abbrev": home, "score": 3, "name": {"default": home}},
            "awayTeam": {"abbrev": away, "score": 2, "name": {"default": away}}}


def _man(i, name):
    return {"id": str(i), "status": "Out", "date": WHEN, "athlete": {"id": str(i), "displayName": name}}


ESPN = {"events": [_event(1, BOS, MIA), _event(2, DEN, UTA)]}
ICE = {"events": [_event(1, BRU, CAN), _event(2, NYR, OIL)]}
NHL = {"games": [_game(1, "BOS", "MTL"), _game(2, "NYR", "NJD")]}
HURT = {"injuries": [{"displayName": "Boston Celtics", "injuries": [_man(1, "Jaylen Brown"), _man(2, "Al Horford")]},
                     {"displayName": "Miami Heat", "injuries": [_man(3, "Tyler Herro")]}]}

#: name, parser, page, where the odd row goes, how many rows are left
PAGES = [("NBA", lambda p: espnhoops.parse_scoreboard(p, "nba"), ESPN, ("events",), 1),
         ("college basketball", lambda p: espnhoops.parse_scoreboard(p, "cbb"), ESPN, ("events",), 1),
         ("college football", lambda p: cfbdata.parse_scoreboard(cfbdata.schools_only(p)), ESPN, ("events",), 1),
         ("live scores", lambda p: livescores.parse_espn_rows(p, "nba"), ESPN, ("events",), 1),
         ("starting goalies", nhlstarters.parse_probables, ICE, ("events",), 2),
         ("NHL", nhldata.parse_score_day, NHL, ("games",), 1)]


def _quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        got = fn(*a, **k)
    return got, out.getvalue()


def test_the_other_games_are_read_past_one_that_cannot_be():
    for name, parse, page, (key,), left in PAGES:
        whole = parse(copy.deepcopy(page))
        assert len(whole) == left * 2, (name, whole)
        for odd in (None, "", {"id": "9", "competitions": [None], "homeTeam": "TBD"}):
            broken = {**copy.deepcopy(page), key: [odd] + copy.deepcopy(page[key])}
            got, _said = _quiet(parse, broken)
            assert got == whole, (name, odd, got)
            half = {**copy.deepcopy(page), key: [odd] + copy.deepcopy(page[key][1:])}
            assert len(_quiet(parse, half)[0]) == left, (name, odd)


def test_one_odd_man_costs_that_man_not_his_club():
    whole = espninjuries.parse_injuries(copy.deepcopy(HURT))
    assert [r["player"] for r in whole] == ["Jaylen Brown", "Al Horford", "Tyler Herro"]
    page = copy.deepcopy(HURT)
    page["injuries"][0]["injuries"][1]["athlete"] = "Al Horford"
    got, _said = _quiet(espninjuries.parse_injuries, page)
    assert [r["player"] for r in got] == ["Jaylen Brown", "Tyler Herro"], got


def test_a_page_with_nothing_to_read_in_it_is_a_failed_read_not_an_empty_day():
    for name, parse, page, (key,), _left in PAGES:
        if name == "starting goalies":
            continue            # nobody named is what it says then, and the guess stands
        for bad in ([None, None], [None], ["a", "b"]):
            try:
                got = _quiet(parse, {**page, key: bad})[0]
            except fetch.DataUnavailable:
                continue
            raise AssertionError((name, bad, got))
        assert not parse({key: []}), "a day without a game is still a day without a game"


def test_what_was_left_out_is_said_once():
    fetch._ODD_SAID.clear()
    page = {"games": [None] + NHL["games"]}
    first, second = _quiet(nhldata.parse_score_day, page)[1], _quiet(nhldata.parse_score_day, page)[1]
    assert "1 of 3 row(s) could not be read" in first and second == "", (first, second)


def _summary(name, odd=False):
    labels = ["MIN", "PTS", "REB", "AST"]
    men = [{"athlete": {"id": "1", "displayName": name, "position": {"abbreviation": "G"}},
            "stats": ["34", "25", "6", "7"]}]
    return {"boxscore": {"players": [{"team": BOS, "statistics": [
        {"names": labels, "keys": labels, "labels": labels, "athletes": men + ([None] if odd else [])}]}]}}


def test_a_box_that_cannot_be_read_costs_that_game_not_the_night():
    """The game waits as it does when its box will not load; the night's other games are stored."""
    was = espnhoops.fetch_scoreboard, espnhoops.fetch_summary
    espnhoops.fetch_scoreboard = lambda date, ttl=None, league="": copy.deepcopy(ESPN)
    espnhoops.fetch_summary = lambda i, league="", ttl=0: _summary(f"Man {i}", odd=str(i) == "1")
    try:
        conn = db.connect(":memory:")
        res, _said = _quiet(espnhoops.ingest_day, conn, "2026-12-28", league="nba")
        men = {r[0] for r in conn.execute("SELECT DISTINCT player FROM player_game_logs WHERE sport='nba'")}
        finals = conn.execute("SELECT COUNT(*) FROM games WHERE sport='nba'").fetchone()[0]
    finally:
        espnhoops.fetch_scoreboard, espnhoops.fetch_summary = was
    assert men == {"Man 2"} and finals == 2, (men, finals)
    assert any("box 1" in s for s in res["skipped"]), res["skipped"]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
