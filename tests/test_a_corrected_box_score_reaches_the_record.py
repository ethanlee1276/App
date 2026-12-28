"""A box score the league corrected the day after reaches the record (28 December 2026).

The leagues move a rebound, an assist or a shot on the day after a game. A finished day's box scores were read
minutes after the last whistle, kept a month and never asked for again, so 31 parlay legs and 12 game report picks
since 14 November stood on a number the public box score no longer shows. So:

  * a copy taken before the end of the day after the game is asked for once more, and only once;
  * the newest copy answers, whichever of ESPN's doors it came through (the first one would put the old number back);
  * the night opens one day further back for the leagues that correct (basketball's and hockey's), and works back
    through this season's older days a few a night, each once;
  * the row that moved is what the audit pass re-grades from.

    python3 tests/test_a_corrected_box_score_reaches_the_record.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, ledger, maintenance as M  # noqa: E402
from engine.sources import espnhoops as H, fetch as F, nhldata as N  # noqa: E402

DAY = (dt.date.today() - dt.timedelta(days=4)).isoformat()
NIGHT_OF = dt.datetime.fromisoformat(DAY).timestamp() + 23 * 3600          # taken an hour before midnight that day


def _in_a_cache(fn):
    real = F.CACHE_DIR
    F.CACHE_DIR = Path(tempfile.mkdtemp())
    try:
        return fn()
    finally:
        F.CACHE_DIR = real


def _keep(name, payload, at):
    path = F.CACHE_DIR / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    os.utime(path, (at, at))


def _box(reb):
    return {"boxscore": {"players": [{"team": {"abbreviation": "POR", "id": "22"}, "statistics": [
        {"names": ["MIN", "REB"], "athletes": [{"athlete": {"displayName": "Big Man", "id": "7"},
                                                "stats": ["30", str(reb)]}]}]}]}}


GAME = {"game_id": "401", "home": "POR", "away": "UTA", "home_score": 101, "away_score": 99, "completed": True,
        "home_id": "22", "away_id": "26"}


def test_a_copy_is_early_until_the_day_after_is_over_and_only_then_asked_again():
    def run():
        end = dt.datetime.fromisoformat(DAY).timestamp() + F.CORRECTED_H * 3600
        assert F.CORRECTED_H == 48, "to the end of the day after the game"
        assert not F.copy_is_early("box.json", DAY), "no copy: the reader asks anyway"
        _keep("box.json", {}, NIGHT_OF)
        assert not F.copy_is_early("box.json", DAY, now=end - 60), "the day can still be corrected: wait"
        assert F.copy_is_early("box.json", DAY, now=end + 60), "now it cannot: ask once more"
        _keep("box_door1.json", {}, end + 3600)
        assert not F.copy_is_early(["box.json", "box_door1.json"], DAY), "a newer copy through another door will do"
        assert not F.copy_is_early("box.json", "not a day")
        return True
    assert _in_a_cache(run)


def test_the_newest_copy_answers_whichever_door_it_came_through():
    def run():
        _keep("espn_nba_box_401.json", _box(4), NIGHT_OF)
        _keep("espn_nba_box_401_door1.json", _box(5), time.time() - 3600)
        assert H.fetch_summary("401", league="nba") == _box(5)
        return True
    assert _in_a_cache(run)


def test_an_nba_correction_lands_once_and_turns_the_grade():
    asked = []

    def wire(url, name, ttl=0, user_agent=None, stale_ok=True, **kw):
        asked.append(name)
        if "site.api.espn.com" in url:                                     # the first door is refusing, as in December
            raise F.DataUnavailable("403", status=403)
        F._cache_path(name).write_text(json.dumps(_box(5)), encoding="utf-8")
        return _box(5)

    def run():
        _keep("espn_nba_box_401.json", _box(4), NIGHT_OF)
        real = H.fetch_json, H.load_day
        H.fetch_json, H.load_day = wire, lambda date, ttl=None, league="wnba": [dict(GAME)]
        try:
            h, c = db.connect(":memory:"), ledger.connect(":memory:")
            db.upsert_player_logs(h, [{"sport": "nba", "season": 2026, "period": DAY, "game_id": "401",
                                       "player": "Big Man", "team": "POR", "opponent": "UTA", "position": "B",
                                       "home": 1, "market": "reb", "value": 4.0}])
            c.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, "
                      "grade, stake_units, stake_dollars, status, actual, pnl_units, pnl_dollars, category, team) "
                      "VALUES (?,?,'nba',?,'Big Man','reb','OVER',4.5,'FanDuel',-150,.6,'x',.1,1.0,'lost',4.0,-.1,-1.0,"
                      "'report','POR')", (DAY, DAY + "T18:00:00", DAY))
            c.commit()
            H.ingest_day(h, DAY, league="nba")
            assert asked, "the night's copy was asked for again"
            first = len(asked)
            H.ingest_day(h, DAY, league="nba")
            assert len(asked) == first, "and only once"
            assert h.execute("SELECT value FROM player_game_logs WHERE market='reb'").fetchone()[0] == 5.0
            assert [(f["was"], f["now"]) for f in ledger.resettle_mismatches(c, h)] == [("lost", "won")]
        finally:
            H.fetch_json, H.load_day = real
        return True
    assert _in_a_cache(run)


def test_a_hockey_box_is_asked_for_once_more_the_same_way():
    asked = []

    def wire(url, name, ttl=0, **kw):
        if "boxscore" not in url:
            return {}
        path = F._cache_path(name)
        if path.exists() and time.time() - path.stat().st_mtime < ttl:
            return json.loads(path.read_text(encoding="utf-8"))
        asked.append(ttl)
        path.write_text("{}", encoding="utf-8")
        return {}

    def run():
        _keep("nhl_box_77.json", {}, NIGHT_OF)
        real = N.fetch_json, N.parse_score_day
        N.fetch_json = wire
        N.parse_score_day = lambda payload: [{"type": N.KEEP_TYPES and sorted(N.KEEP_TYPES)[0], "home": "BOS",
                                              "away": "NYR", "game_id": 77, "home_score": 3, "away_score": 2,
                                              "final": True, "ended_in": "REG", "home_sog": 30, "away_sog": 28,
                                              "start": ""}]
        try:
            h = db.connect(":memory:")
            N.ingest_day(h, DAY, fetch_pbp=lambda *_a, **_k: {})
            assert asked == [0], asked
            N.ingest_day(h, DAY, fetch_pbp=lambda *_a, **_k: {})
            assert asked == [0], "once, and the new copy answers after that"
        finally:
            N.fetch_json, N.parse_score_day = real
        return True
    assert _in_a_cache(run)


def _finals(*days, sport="nba"):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, period TEXT, home_score INT)")
    c.executemany("INSERT INTO games VALUES (?,?,100)", [(sport, d) for d in days])
    return c


def test_the_night_opens_one_day_further_back_where_the_league_corrects():
    yesterday = dt.date(2026, 12, 27)
    for sport, first in (("nba", "2026-12-26"), ("nhl", "2026-12-26"), ("cbb", "2026-12-27"), ("mlb", "2026-12-27")):
        got = M._catch_up_start(_finals("2026-12-27", sport=sport), sport, yesterday)
        assert got.isoformat() == first, (sport, got)
    assert M._catch_up_start(_finals("2026-12-20"), "nba", yesterday).isoformat() == "2026-12-20", "a gap is a gap"


def test_the_seasons_older_days_are_read_again_a_few_a_night_newest_first():
    days = [(dt.date(2026, 12, 1) + dt.timedelta(days=i)).isoformat() for i in range(12)]
    hist, state, read, said = _finals("2026-02-01", *days), {}, [], []
    before = dt.date(2026, 12, 13)

    def night(ingest=lambda d: read.append(d) or {"player_logs": 9}):
        return M.corrected_boxes(state, hist, "nba", before, ingest, said.append, per_night=5)
    assert night() == 5 and read == days[-1:-6:-1], read
    assert night() == 5 and night() == 2 and read == days[::-1], "back to the season's first day, last season's left"
    assert night() == 0 and len(read) == 12, "and then nothing"
    assert "read again for corrections, back to 2026-12-01" in said[-1]
    # a refusing source keeps the day for tomorrow; a day that breaks is passed over; a new season starts again
    state.clear()
    assert night(lambda d: {"skipped": [f"nba scoreboard {d}: 403"]}) == 0 and not state["box_corrections"].get("nba")

    def broken(d):
        raise RuntimeError("bad payload")
    assert night(broken) == 5 and state["box_corrections"]["nba"] == days[-5]
    state["box_corrections"]["nba"] = "2025-10-21"
    read.clear()
    assert night() == 5 and read[0] == days[-1]


def test_the_night_runs_it_for_both_leagues():
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert 'corrected_boxes(state, _hconn, "nba", nstart, lambda day: ingest_nba_date(nconn, day), log)' in src
    assert 'corrected_boxes(state, _hconn, "nhl", hstart, lambda day: _nhl.ingest_day(hconn2, day), log)' in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
