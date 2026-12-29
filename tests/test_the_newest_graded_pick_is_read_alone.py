"""The sign-up screen's newest graded pick is read alone (step AGZ, 25 November 2026).

Ethan: "Ok keep going and work more on these issues as they are not fixed". The sign-up screen (engine/firstlook)
shows the newest graded pick, and read it as the Record's whole first page (engine/ledger.settled_page): a count of
every settled bet and fifty rows, each graded for its process, to keep the first. On the live site that part ("last")
was 564 ms of the server's time, again whenever the record changed (step AGP keeps it between changes).
ledger.newest_settled reads that one row with the page's own WHERE (ledger._settled_where, which the page now builds
from too), so the two can never disagree about which pick is newest.

Offline. Run directly: `python3 tests/test_the_newest_graded_pick_is_read_alone.py`
"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import firstlook, ledger as L  # noqa: E402


class _Seen:
    def __init__(self, conn):
        self.conn, self.sql = conn, []

    def execute(self, sql, args=()):
        self.sql.append(sql)
        return self.conn.execute(sql, args)


def _ledger():
    conn = L.connect(":memory:")
    base = dt.date.fromisoformat(L.RECORD_EPOCH)
    rows = []
    for i, (sport, status, cat, market) in enumerate((
            ("nfl", "won", "main", "receptions"), ("nba", "lost", "main", "points"),
            ("nhl", "won", "likely", "sog"), ("nfl", "open", "main", "rec_yds"),        # open: not settled
            ("nba", "push", "main", "spread"), ("nfl", "won", "main", "rush_yds"))):
        day = (base + dt.timedelta(days=10 + i)).isoformat()
        rows.append((sport, day, day, f"P{i}", market, "OVER", 5.5, -110, "DraftKings", 0.6, 1.0, 10.0, status, cat,
                     0.9 if status == "won" else (-1.0 if status == "lost" else 0.0)))
    conn.executemany("INSERT INTO bets (sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,"
                     "stake_dollars,status,category,pnl_units) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return conn


def test_the_newest_is_the_pages_first_row_under_every_filter():
    conn = _ledger()
    for sport in (None, "nfl", "nba", "nhl", "mlb"):
        page = L.settled_page(conn, sport=sport)["rows"]
        one = L.newest_settled(conn, sport=sport)
        if not page:
            assert one is None, sport
            continue
        assert one is not None, sport
        for k in firstlook.LAST_FIELDS:
            assert one[k] == page[0][k], (sport, k, one[k], page[0][k])
    assert L.newest_settled(conn)["player"] == "P5", "the newest settled, past an open bet journalled after it"


def test_the_first_look_counts_nothing_and_reads_one_row():
    conn = _ledger()
    seen = _Seen(conn)
    got = firstlook.last_graded(seen)
    assert got == {k: L.newest_settled(conn)[k] for k in firstlook.LAST_FIELDS}
    assert not any("COUNT(" in s for s in seen.sql), "no count of every settled bet"
    assert any("LIMIT 1" in s for s in seen.sql), "one row"
    assert firstlook.last_graded(_Seen(L.connect(":memory:"))) is None, "an empty record has no newest pick"


def test_no_ask_reads_the_whole_table_or_sorts_it():
    """29 December 2026: over every league at once SQLite read all of `bets` and sorted it, 746 ms on the live site for
    one row. A league at a time, each ask starts at the end of that league's own rows."""
    conn = _ledger()
    seen = []

    class _Asked(_Seen):
        def execute(self, sql, args=()):
            seen.append((sql, args))
            return self.conn.execute(sql, args)

    assert L.newest_settled(_Asked(conn))["player"] == "P5"
    for sql, args in seen:
        for step in conn.execute("EXPLAIN QUERY PLAN " + sql, args).fetchall():
            said = step[3]
            assert not said.startswith("SCAN") or "INDEX" in said, said + " <- " + sql[:120]
            assert said != "USE TEMP B-TREE FOR ORDER BY", "the whole league sorted: " + sql[:120]
    # Two leagues on one day: the later row, as the page's own order has it.
    day = conn.execute("SELECT MAX(date) FROM bets").fetchone()[0]
    conn.execute("INSERT INTO bets (sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,"
                 "stake_dollars,status,category,pnl_units) VALUES ('cbb',?,?,'Late','points','OVER',5.5,-110,"
                 "'DraftKings',0.6,1.0,10.0,'won','main',0.9)", (day, day))
    assert L.newest_settled(conn)["player"] == "Late" == L.settled_page(conn)["rows"][0]["player"]
    # An older game journalled last, in another league: the date decides, then the row.
    conn.execute("INSERT INTO bets (sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,"
                 "stake_dollars,status,category,pnl_units) VALUES ('mlb',?,?,'Older','hits','OVER',0.5,-110,"
                 "'DraftKings',0.6,1.0,10.0,'won','main',0.9)", (L.RECORD_EPOCH, L.RECORD_EPOCH))
    assert L.newest_settled(conn)["player"] == "Late" == L.settled_page(conn)["rows"][0]["player"]


def test_the_first_look_opens_the_short_record_once_and_never_the_whole_one():
    import json
    from engine import widgetfeed
    web = Path(tempfile.mkdtemp())
    (web / "data").mkdir()
    pick = {"player": "A", "market": "ast", "side": "over", "line": 2.5, "odds": -120, "book": "DraftKings",
            "fair_prob": 0.6, "recommended": True}
    (web / "data" / "day_top_pick.json").write_text(json.dumps(
        {"date": "2026-12-29", "sport": "nba", "pick": pick, "bet": True}), encoding="utf-8")
    (web / "data" / "record_head.json").write_text(json.dumps(
        {"potd": {"settled": 3, "wins": 2, "losses": 1, "net_units": 0.4}, "report": {"wins": 5, "losses": 4}}),
        encoding="utf-8")
    (web / "data" / "record.json").write_text(json.dumps(
        {"potd": {"settled": 9, "wins": 9, "losses": 0, "net_units": 9}}), encoding="utf-8")
    opened, was = [], widgetfeed._load
    widgetfeed._load = lambda path: (opened.append(Path(path).name), was(path))[1]
    try:
        got = firstlook.build(web, dt.date(2026, 12, 29), conn=_ledger())
    finally:
        widgetfeed._load = was
    assert got["free_pick"]["record"] == {"w": 2, "l": 1, "p": 0, "units": 0.4}, got["free_pick"]
    assert got["reports"]["picks"] == {"w": 5, "l": 4, "units": 0.0}
    assert opened.count("record_head.json") == 1, opened
    assert "record.json" not in opened, opened
    (web / "data" / "record_head.json").unlink()                       # an old export: the whole record still answers
    assert firstlook.free_pick(web, dt.date(2026, 12, 29))["record"] == {"w": 9, "l": 0, "p": 0, "units": 9.0}


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
