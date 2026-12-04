"""The live scoreboards know when ESPN goes quiet, and the NBA, the NFL and hockey carry on from a second feed.

3 December, Ethan: "none of the nba games are showing they are live. Fix that and make sure it's not affecting any
other sport". ESPN stopped answering the box at about 17:40Z on 2 December; `fetch_text` handed back the copy it
kept, which parsed like an answer, so live_nba.json was rewritten every few seconds with a fresh stamp around eleven
games reading "7:00 PM EST" an hour after tip (hockey the same, college basketball's three "live" games stuck in a
lunchtime second half). What is held here:
  * a failed ask that falls back to a kept copy is noted with what went wrong until the next good ask, and a
    copy's age can be read;
  * the scoreboard reader says how old the copy it parsed is, and can read the copy alone without asking;
  * a copy older than ESPN_STALE_S marks the file quiet (`feed`, a note in the reader's words), asks no plays, and
    while quiet ESPN is asked once every ESPN_RETRY_S, the copy read in between;
  * hockey takes the NHL's own score feed and the NBA and NFL BALLDONTLIE's: state, score, period, clock and the
    final, laid on the copy's games on the merge key, today's games the copy never had added, a day gone dropped;
  * a copy fresh from ESPN changes nothing.

Run directly: `python3 tests/test_live_scores_carry_on_when_espn_goes_quiet.py`
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import livescore_build as B                                  # noqa: E402
from engine.sources import fetch as F                        # noqa: E402
from engine.sources import livescores as L                   # noqa: E402


def _espn(games) -> dict:
    """An ESPN scoreboard payload: (away, away name, home, home name, state, start, away pts, home pts)."""
    events = []
    for i, (aab, aname, hab, hname, state, start, ap, hp) in enumerate(games):
        events.append({"id": f"40{i}", "date": start, "status": {
            "type": {"state": state, "shortDetail": "12/2 - 7:00 PM EST" if state == "pre" else "Final"},
            "period": 0},
            "competitions": [{"competitors": [
                {"homeAway": "home", "score": str(hp), "team": {"abbreviation": hab, "id": f"{i}1",
                                                                  "displayName": hname}},
                {"homeAway": "away", "score": str(ap), "team": {"abbreviation": aab, "id": f"{i}2",
                                                                  "displayName": aname}}]}]})
    return {"events": events}


def _today_start(hour_utc: int = 0) -> str:
    """An ISO start on today's Eastern date (the evening's games are after midnight UTC)."""
    day = B._et_today() + dt.timedelta(days=1 if hour_utc < 5 else 0)
    return f"{day.isoformat()}T{hour_utc:02d}:00Z"


NBA_SLATE = [("MEM", "Memphis Grizzlies", "DET", "Detroit Pistons", "pre", _today_start(0), 0, 0),
             ("DEN", "Denver Nuggets", "PHI", "Philadelphia 76ers", "pre", _today_start(0), 0, 0)]


class _Cache:
    """A throwaway cache directory for the fetch layer."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = F.CACHE_DIR
        F.CACHE_DIR = Path(self.tmp.name)
        F.STALE_SERVED.clear()
        return Path(self.tmp.name)

    def __exit__(self, *exc):
        F.CACHE_DIR = self.saved
        F.STALE_SERVED.clear()
        self.tmp.cleanup()


def _old(path: Path, seconds: float) -> None:
    t = time.time() - seconds
    os.utime(path, (t, t))


def test_a_failed_ask_that_falls_back_to_a_copy_is_noted_until_the_next_good_one():
    with _Cache() as cache:
        (cache / "x.json").write_text('{"kept": 1}')
        _old(cache / "x.json", 3600)
        got = F.fetch_text("http://127.0.0.1:9/never", "x.json", ttl=4, timeout=3)
        assert got == '{"kept": 1}'
        note = F.STALE_SERVED["x.json"]
        assert note["error"] and note["at"] > time.time() - 60, note
        assert 3500 < F.copy_age("x.json") < 3700
        src = cache / "src.json"
        src.write_text('{"fresh": 2}')
        assert F.fetch_text(src.as_uri(), "x.json", ttl=4) == '{"fresh": 2}'
        assert "x.json" not in F.STALE_SERVED, "a good ask clears the note"
        assert F.copy_age("x.json") < 60
        assert F.copy_age("missing.json") is None


def test_the_reader_says_how_old_its_copy_is_and_can_read_it_without_asking():
    saved = dict(L.ESPN_SCOREBOARD)
    with _Cache() as cache:
        try:
            L.ESPN_SCOREBOARD["nba"] = "http://127.0.0.1:9/scoreboard"
            kept = cache / "espn_nba_scoreboard.json"
            kept.write_text(json.dumps(_espn(NBA_SLATE)))
            _old(kept, 8 * 3600)
            rows = L.fetch_rows("nba", ttl=4)
            assert [r["home"] for r in rows] == ["DET", "PHI"]
            read = L.LAST_READ["nba"]
            assert read["asked"] and read["age_s"] > 7 * 3600 and read["failed"]["error"], read
            asked = []
            real = L.fetch_text
            L.fetch_text = lambda *a, **k: asked.append(a) or ""
            try:
                rows = L.fetch_rows("nba", ttl=4, copy_only=True)
            finally:
                L.fetch_text = real
            assert not asked, "a copy-only read asks nothing"
            assert len(rows) == 2 and L.LAST_READ["nba"]["asked"] is False
        finally:
            L.ESPN_SCOREBOARD.clear()
            L.ESPN_SCOREBOARD.update(saved)


def _stub_rows(league: str, age_s: float, games=NBA_SLATE, calls=None):
    def fetch(lg, ttl=20, copy_only=False):
        if calls is not None:
            calls.append(copy_only)
        L.LAST_READ[lg] = {"asked": not copy_only, "age_s": age_s,
                           "failed": {"error": "HTTPError: HTTP Error 403: Forbidden", "status": 403}
                           if age_s > B.ESPN_STALE_S else None}
        return L.parse_espn_rows(_espn(games), lg)
    return fetch


def _with(fetch, second=None):
    real, saved = B.fetch_rows, dict(B.SECOND_FEEDS)
    B.fetch_rows = fetch
    if second is not None:
        B.SECOND_FEEDS.clear()
        B.SECOND_FEEDS.update(second)
    return real, saved


def _restore(real, saved):
    B.fetch_rows = real
    B.SECOND_FEEDS.clear()
    B.SECOND_FEEDS.update(saved)


def _bdl_games():
    return [{"id": 1, "state": "live", "status": "2nd Qtr", "period": 2, "clock": "5:32", "home": "DET", "away": "MEM",
             "home_score": 51, "away_score": 47, "home_name": "Detroit Pistons", "away_name": "Memphis Grizzlies"},
            {"id": 2, "state": "live", "status": "Halftime", "period": 2, "clock": "", "home": "PHI", "away": "DEN",
             "home_score": 60, "away_score": 58},
            {"id": 3, "state": "pre", "status": _today_start(1), "period": 0, "clock": "", "home": "BOS",
             "away": "CHA", "home_score": 0, "away_score": 0, "home_name": "Boston Celtics",
             "away_name": "Charlotte Hornets"}]


def test_a_quiet_espn_hands_the_nba_to_balldontlie_and_says_so():
    with tempfile.TemporaryDirectory() as d:
        second = {"nba": (lambda lg: B.bdl_second(lg, ask=lambda _lg, _dates: _bdl_games(), cache_dir=Path(d)),
                          "balldontlie")}
        real, saved = _with(_stub_rows("nba", 8 * 3600), second)
        try:
            got = B.build("nba")
        finally:
            _restore(real, saved)
    by = {(g["away"], g["home"]): g for g in got["games"]}
    mem = by[("MEM", "DET")]["live"]
    assert (mem["state"], mem["period"], mem["clock"], mem["away_score"], mem["home_score"]) == \
        ("live", "Q2", "5:32", 47, 51), mem
    den = by[("DEN", "PHI")]["live"]
    assert den["state"] == "live" and den["hold"] == "Halftime" and den["clock"] == "", den
    added = by[("CHA", "BOS")]
    assert added["live"]["state"] == "scheduled" and added["event_id"] == "balldontlie-3", added
    assert by[("MEM", "DET")]["scores_from"] == "balldontlie"
    feed = got["feed"]
    assert feed["espn"] == "quiet" and feed["scores_from"] == "balldontlie" and feed["second_games"] == 3, feed
    assert "403" in feed["espn_error"] and feed["espn_copy_s"] > 7 * 3600
    assert got["note"].startswith("ESPN's NBA scoreboard has not answered since ") and "BALLDONTLIE" in got["note"]
    assert all(g["plays_state"] in ("unreachable", "idle") for g in got["games"])
    assert by[("MEM", "DET")]["plays_state"] == "unreachable"
    assert got["plays_note"] == "ESPN not answering — no plays asked"


def test_while_quiet_espn_is_asked_once_a_minute_and_the_copy_read_between():
    calls = []
    real, saved = _with(_stub_rows("nba", 8 * 3600, calls=calls), {"nba": (lambda lg: {}, "balldontlie")})
    try:
        first = B.build("nba")
        assert calls == [False] and first["feed"]["espn"] == "quiet"
        second = B.build("nba", prev=first)
        assert calls == [False, True], "asked under a minute ago: the copy alone"
        assert second["feed"]["espn_asked_at"] == first["feed"]["espn_asked_at"]
        assert "403" in second["feed"]["espn_error"], "the last ask's failure is carried"
        aged = dict(first, feed=dict(first["feed"], espn_asked_at=time.time() - B.ESPN_RETRY_S - 1))
        B.build("nba", prev=aged)
        assert calls == [False, True, False], "a minute on: ESPN is asked again"
        assert "scores here are from then" in first["note"], "no second feed answered: the note says so"
    finally:
        _restore(real, saved)


def test_a_fresh_copy_changes_nothing():
    asked = []
    real, saved = _with(_stub_rows("nba", 2), {"nba": (lambda lg: asked.append(lg) or {}, "balldontlie")})
    try:
        got = B.build("nba")
    finally:
        _restore(real, saved)
    assert not asked, "a second feed is read only while ESPN is quiet"
    assert got["feed"]["espn"] == "ok" and "note" not in got and "espn_error" not in got["feed"]
    assert [g["live"]["state"] for g in got["games"]] == ["scheduled", "scheduled"]
    assert got["plays_note"].startswith("no games in progress")


def test_hockey_reads_the_nhls_own_score_feed():
    assert B.nhl_live({"live": True, "clock": "P2 12:34", "live_home_score": 2, "live_away_score": 1}) == \
        {"state": "live", "home_score": 2, "away_score": 1, "period": "P2", "clock": "12:34", "hold": "",
         "detail": ""}
    inter = B.nhl_live({"live": True, "clock": "P2 INT", "live_home_score": 2, "live_away_score": 1})
    assert inter["hold"] == "Intermission" and inter["clock"] == "" and inter["period"] == "P2"
    assert B.nhl_live({"live": True, "clock": "OT 3:10"})["period"] == "P4"
    fin = B.nhl_live({"final": True, "ended_in": "OT", "home_score": 3.0, "away_score": 4.0})
    assert (fin["state"], fin["period"], fin["home_score"], fin["away_score"]) == ("final", "Final/OT", 3, 4)
    assert B.nhl_live({"state": "FUT"}) is None
    day = {"games": [{"id": 2025020412, "gameState": "LIVE", "startTimeUTC": _today_start(0),
                      "homeTeam": {"abbrev": "MTL", "score": 1, "name": {"default": "Canadiens"}},
                      "awayTeam": {"abbrev": "TBL", "score": 2, "name": {"default": "Lightning"}},
                      "periodDescriptor": {"number": 2, "periodType": "REG"},
                      "clock": {"timeRemaining": "08:41", "inIntermission": False}}]}
    got = B.nhl_second("nhl", fetch_day=lambda d: day)
    lv = got[("TBL", "MTL")]["live"]
    assert (lv["state"], lv["period"], lv["clock"], lv["away_score"], lv["home_score"]) == \
        ("live", "P2", "08:41", 2, 1), lv
    assert B.SECOND_FEEDS["nhl"][1] == "nhl" and B.SECOND_FEEDS["nfl"][1] == "balldontlie"
    assert "cbb" not in B.SECOND_FEEDS and "cfb" not in B.SECOND_FEEDS, "no second feed is claimed for college"


def test_balldontlie_is_asked_once_a_ttl_and_a_refused_ask_keeps_the_last_answer():
    asks = []

    def ask(lg, dates):
        asks.append(dates)
        return _bdl_games()
    with tempfile.TemporaryDirectory() as d:
        first = B.bdl_second("nba", ask=ask, cache_dir=Path(d))
        again = B.bdl_second("nba", ask=ask, cache_dir=Path(d))
        assert len(asks) == 1 and first == again, "inside BALLDONTLIE_TTL the kept answer stands"
        assert len(asks[0]) == 2, "yesterday's and today's dates in one ask (a late game runs past midnight)"
        _old(Path(d) / "bdl_nba_live.json", B.BALLDONTLIE_TTL + 5)

        def refused(lg, dates):
            raise RuntimeError("429")
        kept = B.bdl_second("nba", ask=refused, cache_dir=Path(d))
        assert kept == first, "a refused ask leaves the last answer standing"
        _old(Path(d) / "bdl_nba_live.json", B.BALLDONTLIE_KEEP_S + 5)
        assert B.bdl_second("nba", ask=refused, cache_dir=Path(d)) == {}
    assert B.bdl_second("cbb", ask=ask) == {}, "BALLDONTLIE has no college basketball"
    assert B.bdl_code("nfl", "WSH") == "WAS" and B.bdl_code("nfl", "LAR") == "LA"
    assert B.bdl_live({"state": "final", "period": 5, "home_score": 110, "away_score": 108})["period"] == "Final/OT"
    assert B.bdl_live({"state": "pre"}) is None


def test_the_copy_s_football_spot_goes_and_a_day_gone_is_dropped():
    games = [{"event_id": "1", "home": "KC", "away": "BUF", "home_name": "", "away_name": "",
              "live": {"state": "live", "home_score": 7, "away_score": 3, "period": "Q1", "clock": "2:00",
                       "detail": "2nd & 7 at KC 45", "start_time": _today_start(0), "yard_line": 55,
                       "possession": "BUF", "timeouts": {"home": 3, "away": 3}}},
             {"event_id": "2", "home": "DAL", "away": "NYG", "home_name": "", "away_name": "",
              "live": {"state": "scheduled", "home_score": None, "away_score": None, "period": "", "clock": "",
                       "detail": "", "start_time": "2020-01-01T18:00Z"}}]
    second = {("BUF", "KC"): {"live": {"state": "live", "home_score": 14, "away_score": 10, "period": "Q3",
                                       "clock": "9:12", "hold": "", "detail": ""}}}
    n = B.overlay_second(games, second, "nfl", "balldontlie")
    assert n == 1 and [g["event_id"] for g in games] == ["1"], "the copy's game from a day gone is dropped"
    lv = games[0]["live"]
    assert (lv["period"], lv["clock"], lv["home_score"]) == ("Q3", "9:12", 14)
    assert not any(k in lv for k in ("yard_line", "possession", "timeouts")), lv
    assert lv["detail"] == ""


def test_the_launcher_reads_the_live_state_the_overlay_writes():
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    i = src.index("def _live_scores_refresher")
    body = src[i:src.index("\ndef ", i + 10)]
    assert '(g.get("live") or {}).get("state") == "live"' in body, "a second feed's live game keeps the fast clock"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
