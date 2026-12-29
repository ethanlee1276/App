"""A final score tracker for every league's sims, and the NBA's nightly results while ESPN refuses the box.

3 December, Ethan (the NBA page read "Games through Wed, Dec 2 are played, but our data isn't all in yet"): "make sure
we are recording all data for the sims ... so once that game is over we know how accurate the sims was. Also I want too
specifically have a final score tracker for all sport so we can see if we ever get the final score right". What is held:
  * engine/simrecord.score_track counts each graded game's typical score against the real final: called exactly, both
    sides within the league's SCORE_CLOSE, the right winner, the average miss on a side; the record's summary carries it
    and the Sim Games page shows it ("Final score tracker");
  * the NBA's day ingest (engine/sources/nbaespn) takes a day ESPN's scoreboard refuses from BALLDONTLIE: its finals,
    and its players' lines where the plan answers, in the league's club codes, under ``bdl-`` game ids; a day ESPN
    answers again takes those rows off, so a night counts once.

Run directly: `python3 tests/test_sims_keep_a_final_score_tracker_and_nba_results_without_espn.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simrecord as R  # noqa: E402
from engine.sources import nbaespn as NE  # noqa: E402


def _row(fa, fh, ta, th):
    return {"final": {"away": fa, "home": fh}, "sim": {"median": {"away": ta, "home": th}}, "date": "2026-12-02",
            "away": "WAS", "home": "MIA", "winner": None, "brier": {}, "err": {}}


def test_the_tracker_counts_exact_close_and_winners_by_league():
    rows = [_row(111, 121, 111, 121), _row(100, 104, 104, 101), _row(90, 120, 105, 110)]
    t = R.score_track(rows, "nba")
    assert (t["n"], t["exact"], t["close"], t["winner"], t["within"]) == (3, 1, 2, 2, 5)
    assert t["exact_games"] == [["2026-12-02", "WAS", "MIA", 111, 121]]
    assert t["side_miss"] == round((0 + 0 + 4 + 3 + 15 + 10) / 6, 2)
    assert R.score_track([_row(2, 3, 2, 3)], "nhl")["within"] == 1 and R.SCORE_CLOSE["nfl"] == 3
    assert R.score_track([], "nfl") is None
    assert R.summary(rows, "nba")["score"]["exact"] == 1


def test_the_page_shows_the_tracker():
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert "function scoreTrackHTML(rec)" in js and "Final score tracker" in js
    assert "${scoreTrackHTML(rec)}${byStatHTML(s.props)}" in js
    assert '"summary": summary(got, league, version)' in (ROOT / "engine" / "simrecord.py").read_text()


def test_balldontlie_rows_are_stored_as_espns_would_be():
    games = [{"id": 7, "state": "final", "home": "MIA", "away": "WAS", "home_score": 121, "away_score": 111},
             {"id": 8, "state": "live", "home": "CHI", "away": "CLE", "home_score": 50, "away_score": 48}]
    stats = [{"min": "34:30", "pts": 25, "reb": 5, "ast": 4, "fg3m": 3, "turnover": 2, "stl": 1, "blk": 0,
              "player": {"first_name": "Tyler", "last_name": "Herro", "position": "G"},
              "team": {"abbreviation": "MIA"}, "game": {"id": 7}},
             {"min": "0", "pts": 0, "player": {"first_name": "Bench", "last_name": "Guy"},
              "team": {"abbreviation": "MIA"}, "game": {"id": 7}},
             {"min": "20", "pts": 9, "player": {"first_name": "Live", "last_name": "Game"},
              "team": {"abbreviation": "CHI"}, "game": {"id": 8}}]
    grows, prows = NE.bdl_rows("2026-12-02", games, stats)
    assert [(g["game_id"], g["away"], g["home"], g["away_score"], g["home_score"]) for g in grows] == \
        [("bdl-7", "WAS", "MIA", 111, 121)], "a final only"
    by = {r["market"]: r["value"] for r in prows}
    assert {r["player"] for r in prows} == {"Tyler Herro"}, "a man who played, in a final"
    assert by["min"] == 34.5 and by["pts"] == 25 and by["tov"] == 2 and prows[0]["opponent"] == "WAS"
    assert all(r["home"] == 1 and r["game_id"] == "bdl-7" for r in prows)


def _db():
    import sqlite3
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport, season, period, game_id, home, away, home_score, away_score)")
    c.execute("CREATE TABLE player_game_logs (sport, period, game_id, player, market, value)")
    return c


def _games(c, date):
    return sorted(c.execute("SELECT game_id, home_score FROM games WHERE sport='nba' AND period=?", (date,)))


def _bdl_files(c, date, res):
    c.execute("INSERT INTO games VALUES ('nba', 2026, ?, 'bdl-7', 'PHI', 'MEM', 110, 104)", (date,))
    c.execute("INSERT INTO player_game_logs VALUES ('nba', ?, 'bdl-7', 'Tyrese Maxey', 'pts', 31)", (date,))
    return dict(res, games=1, player_logs=1, source="balldontlie")


def test_a_day_espn_refuses_is_read_from_balldontlie_and_an_answered_day_clears_it():
    real_h, real_bdl = NE._h.ingest_day, NE._bdl_day
    try:
        c, day = _db(), "2026-12-02"
        NE._h.ingest_day = lambda conn, date, league, scores_only: {
            "games": 0, "player_logs": 0, "skipped": [f"nba scoreboard {date}: HTTP 403"]}
        NE._bdl_day = _bdl_files
        out = NE.ingest_day(c, day)
        assert out["source"] == "balldontlie" and out["games"] == 1 and not out["skipped"], out
        assert _games(c, day) == [("bdl-7", 110)]

        def espn(conn, date, league, scores_only):
            conn.execute("INSERT INTO games VALUES ('nba', 2026, ?, '401', 'PHI', 'MEM', 110, 104)", (date,))
            conn.commit()                                     # as espnhoops' upserts do
            return {"games": 1, "player_logs": 950, "skipped": []}
        NE._h.ingest_day = espn
        out = NE.ingest_day(c, day)
        assert out["games"] == 1 and _games(c, day) == [("401", 110)], _games(c, day)
        assert not c.execute("SELECT * FROM player_game_logs WHERE game_id LIKE 'bdl-%'").fetchall()
        # 4 December: the clearing delete commits; an open write here locked every board build
        assert not c.in_transaction
        NE.ingest_day(c, day)
        assert not c.in_transaction, "nothing to clear opens no write"
    finally:
        NE._h.ingest_day, NE._bdl_day = real_h, real_bdl


def test_a_stale_scoreboard_with_no_final_is_read_from_balldontlie():
    # 3 December (Ethan's screenshot: "final scores through Tue, Dec 1"): ESPN refused, the fetcher served its copy of
    # 2 December's scoreboard taken before tip-off, every game unplayed, so BALLDONTLIE was never asked.
    real_h, real_bdl = NE._h.ingest_day, NE._bdl_day
    try:
        c, day = _db(), "2026-12-02"

        def stale(conn, date, league, scores_only):
            conn.execute("INSERT INTO games VALUES ('nba', 2026, ?, '401', 'PHI', 'MEM', NULL, NULL)", (date,))
            conn.execute("INSERT INTO games VALUES ('nba', 2026, ?, '402', 'BOS', 'NYK', NULL, NULL)", (date,))
            return {"games": 2, "player_logs": 0, "skipped": []}
        NE._h.ingest_day, NE._bdl_day = stale, _bdl_files
        out = NE.ingest_day(c, day)
        assert out["source"] == "balldontlie" and out["espn"] == "ESPN filed no final for the day", out
        assert _games(c, day) == [("402", None), ("bdl-7", 110)], "the twin goes, a game BDL lacks stays"
        # a past day ESPN did file finals for is left to ESPN; today's unplayed games are never read twice
        assert NE._espn_finals(c, day) == 0
        c.execute("UPDATE games SET home_score=99 WHERE game_id='402'")
        NE._bdl_day = lambda *a: (_ for _ in ()).throw(AssertionError("BALLDONTLIE asked for a day ESPN filed"))
        NE.ingest_day(c, day)
        import datetime as dt
        NE.ingest_day(_db(), dt.date.today().isoformat())
    finally:
        NE._h.ingest_day, NE._bdl_day = real_h, real_bdl


def test_every_score_shown_is_tracked():
    # 3 December, Ethan: "we show like 6 different sims so we need too be tracking every score we reccomend and see
    # if we guess any of them": each game a page plays, against the real final. Its six likeliest finals are counted
    # nowhere (9 December, the owner: "get rid of 'our 6 likliest' and just keep the regular sim game scores").
    doc = {"replays": {"typical": {"away": 20, "home": 24}, "upset": {"away": 27, "home": 23},
                       "thriller": {"away": 23, "home": 24}, "bad": {"away": None}}}
    assert R.shown_finals(doc) == {"typical": [20, 24], "upset": [27, 23], "thriller": [23, 24]}
    rows = [{"date": "2026-11-30", "away": "LAR", "home": "KC", "final": {"away": 23, "home": 24},
             "sim": {"median": {"away": 21, "home": 24}},
             "shown": R.shown_finals(doc), "likely": [[20, 24], [23, 24], [17, 24]]},
            {"date": "2026-12-01", "away": "BUF", "home": "MIA", "final": {"away": 31, "home": 10},
             "sim": {"median": {"away": 24, "home": 20}}, "shown": {"typical": [24, 20], "blowout": [34, 13]},
             "likely": [[24, 20]]}]
    t = R.score_track(rows, "nfl")
    sh = t["shown"]
    assert "likely" not in t, "no likeliest count, though both games' rows keep their lists"
    assert sh["n"] == 2 and sh["any_exact"] == 1 and sh["any_close"] == 2, sh
    assert sh["kinds"]["thriller"] == {"n": 1, "exact": 1, "close": 1} and sh["kinds"]["typical"]["n"] == 2
    assert sh["hits"] == [["2026-11-30", "LAR", "KC", 23, 24, "thriller"]]
    pub = R.public_row(dict(rows[0], sim={"median": {}}))
    assert pub["shown_exact"] == ["thriller"] and "likely_hit" not in pub
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert "games where one of the sim games shown hit the final exactly" in js and "called it exactly" in js
    assert "games one of the sim games shown called exactly" in (ROOT / "web" / "js" / "record.js").read_text()
    src = (ROOT / "engine" / "simrecord.py").read_text()
    assert 'sim["shown"] = shown_finals(doc)' in src and "R.LIKELY_SHOWN" not in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
