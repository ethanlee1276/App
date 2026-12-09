"""H16's first half: the teammates' lines timed against injury news (9 December 2026).

Method 6 of docs/METHODS_2026-12.md. engine/injurylag times a player's own line against his filing; when a starter is
ruled out the money is in his teammates' lines. engine/newslag times those. What is held here:
  * only OUT and DOUBTFUL filings with a stamp of ours are read (a questionable man moves nobody's number yet);
  * the filed man's team and season come from his own latest log before the news, his teammates from that team's
    logs that season, never the other side's players, and never the man himself;
  * each teammate market is read on one book, the one quoted most around the news, and classified as injurylag
    classifies a line: a move of half a point after we saw the news is timed from our stamp, and a move before it
    reads negative (the market first);
  * the report gives each league's filings, how many were matched to a log and to a quoted teammate, and per market
    the share moved, the median minutes and how often the market moved first; it is read-only, its own homecheck
    command (not part of `all`), and in the runbooks.

Run directly: `python3 tests/test_the_teammates_lines_are_timed_against_the_news.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, newslag  # noqa: E402

SRC = (ROOT / "engine" / "newslag.py").read_text(encoding="utf-8")


def _hist():
    conn = db.connect(":memory:")
    conn.executemany("INSERT INTO injury_events (sport, player, team, status, posted_at, first_seen) "
                     "VALUES (?,?,?,?,?,?)",
                     [("nba", "Star Guy", "Boston Celtics", "Out", "2026-12-01T17:50:00Z", "2026-12-01T18:00:00Z"),
                      ("nba", "Maybe Man", "Boston Celtics", "Questionable", "2026-12-01T17:00:00Z",
                       "2026-12-01T17:05:00Z"),
                      ("nba", "No Logs", "Boston Celtics", "Doubtful", "2026-12-01T16:00:00Z",
                       "2026-12-01T16:05:00Z")])
    logs = [("Star Guy", "BOS"), ("Mate One", "BOS"), ("Mate Two", "BOS"), ("Other Guy", "NYK")]
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES ('nba', 2026, '2026-11-30', 'g1', ?, ?, 'X', 'G', 1, 'pts', 10)",
                     logs)
    q = [("mate one", "pts", "FanDuel", "2026-12-01T12:00:00Z", 18.5),
         ("mate one", "pts", "FanDuel", "2026-12-01T17:00:00Z", 18.5),
         ("mate one", "pts", "FanDuel", "2026-12-01T18:30:00Z", 20.5),       # moved 30 minutes after we saw it
         ("mate one", "pts", "DraftKings", "2026-12-01T17:30:00Z", 19.5),    # the book quoted less
         ("mate one", "pts", "DraftKings", "2026-12-01T19:00:00Z", 19.5),
         ("mate two", "reb", "FanDuel", "2026-12-01T12:00:00Z", 6.5),
         ("mate two", "reb", "FanDuel", "2026-12-01T17:30:00Z", 7.5),        # the market first: 30 minutes before
         ("mate two", "reb", "FanDuel", "2026-12-01T19:00:00Z", 8.5),
         ("other guy", "pts", "FanDuel", "2026-12-01T12:00:00Z", 22.5),      # the other side: never read
         ("other guy", "pts", "FanDuel", "2026-12-01T19:00:00Z", 25.5),
         ("star guy", "pts", "FanDuel", "2026-12-01T12:00:00Z", 27.5)]       # the man himself: injurylag's
    conn.executemany("INSERT INTO odds_history (sport, taken_at, event_id, home, away, player, market, book, line) "
                     "VALUES ('nba', ?, 'e1', 'Boston Celtics', 'New York Knicks', ?, ?, ?, ?)",
                     [(t, p, m, b, ln) for p, m, b, t, ln in q])
    conn.commit()
    return conn


def test_only_out_and_doubtful_filings_with_our_stamp_are_read():
    got = newslag.filings(_hist())
    assert [(f["player"], f["status"]) for f in got] == [("Star Guy", "out"), ("No Logs", "doubtful")], got


def test_the_teammates_lines_are_timed_from_our_stamp():
    got = newslag.measure(_hist())["nba"]
    assert (got["filings"], got["with_team"], got["with_quotes"]) == (2, 1, 1), got
    assert set(got["markets"]) == {"pts", "reb"}, "the teammates' markets, never the other side's or the man's own"
    pts, = got["markets"]["pts"]
    assert pts["moved"] and pts["lead_minutes"] == 30.0 and pts["move"] == 2.0, "FanDuel's line, the book quoted most"
    reb, = got["markets"]["reb"]
    assert reb["moved"] and reb["lead_minutes"] == -30.0, "the market moved before we saw it"
    s = newslag.summarize(got["markets"]["pts"] + got["markets"]["reb"])
    assert (s["n"], s["moved"], s["median_lead"], s["market_first"]) == (2, 2, 0.0, 1)


def test_the_report_says_it_per_league_and_market():
    keep = newslag.MIN_N
    newslag.MIN_N = 1
    try:
        out = "\n".join(newslag.report(_hist()))
    finally:
        newslag.MIN_N = keep
    assert "== nba: 2 filings · 1 with the man's own log · 1 with a teammate quoted either side" in out, out
    assert "  pts: 1 teammate lines · moved 1 (100%) · median +30 min · the market first on 0" in out, out
    assert "  reb: 1 teammate lines · moved 1 (100%) · median -30 min · the market first on 1" in out, out
    short = "\n".join(newslag.report(_hist()))
    assert "no market with 20 classified teammate lines yet" in short


def test_it_reads_and_never_writes_and_the_runbooks_carry_it():
    low = SRC.lower()
    for verb in ("insert ", "update ", "delete ", "create ", "drop "):
        assert verb not in low, verb
    import homecheck
    fn, words, in_all = homecheck.CHECKS["newslag"]
    assert fn is homecheck.newslag and not in_all and words.startswith("NEWS LAG: H16's first half")
    assert "homecheck.py newslag > /tmp/newslag.txt" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "`python3 homecheck.py newslag`" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text(encoding="utf-8")
    assert "`homecheck.py newslag` (engine/newslag)" in (ROOT / "docs" / "AUDIT_2026-12_PLAN.md").read_text(
        encoding="utf-8")



def test_each_read_is_an_index_search():
    """One indexed read a filing and a teammate: the man's own log (sport, player), his team's men (the team index the
    box builds once, engine/db.TEAM_INDEX) and a teammate's quotes (sport, player, taken_at), never a table scan."""
    conn = db.connect(":memory:")
    conn.execute(db.TEAM_INDEX_SQL)

    def search(sql, args):
        plan = [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, args)]
        return " ".join(p for p in plan if p.startswith("SEARCH "))
    assert "player=?" in search(newslag.TEAM_SQL, ("nba", "Star Guy", "2026-12-01"))
    assert "team=?" in search(newslag.MATES_SQL, ("nba", "BOS", 2026))
    q = search(newslag.QUOTE_SQL, ("nba", "mate one", "2026-11-30", "2026-12-03"))
    assert "player=?" in q and "taken_at>?" in q, q

if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
