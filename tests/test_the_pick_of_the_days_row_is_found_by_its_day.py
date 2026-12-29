"""The day's locked pick is found by its day, not by reading the whole journal (engine/ledger).

Every board build, and the page, asks the journal "which pick did each league lock today". The answer is one row a
league, and the question read every row ever journaled for it: 11.8 and 4.2 seconds of the football build in the two
health files of 28 December. The Pick of the Day rows have an index of their own now, filed by their day. These hold:

  * all three questions (is this league's pick for the day taken, the locked picks, how they went) are answered
    through it, and so is a question asked on a connection that may only read;
  * the answers are the ones reading every row gives: the first of the day by the time it was written, the earlier row
    when two carry one time, a row with no game day under the day it was written, no other book's row;
  * a row whose day or book is changed, or that is deleted, is found where it now is;
  * a journal from before the index is given it when it is opened to write, and is read without it until then.
"""

import datetime as dt
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import ledger as L                               # noqa: E402

DAYS = [f"2026-12-{d:02d}" for d in range(10, 22)]
SPORTS = ("nfl", "nba", "nhl", "cbb", "mlb")
COLS = ("ts", "sport", "date", "player", "market", "side", "line", "book", "odds", "hit_prob", "edge", "status",
        "pnl_units", "category", "game_day", "grade")


def _journal(seed=3, rows=1500):
    """A made-up journal: every book's rows on every day, a pick of the day for most leagues on most days, some days
    with two, some two with one time, some rows with no game day."""
    path = str(Path(tempfile.mkdtemp()) / "journal.db")
    conn, rng = L.connect(path), random.Random(seed)

    def add(i, category, sport, day, clock, game_day):
        written = dt.date.fromisoformat(day) + dt.timedelta(days=rng.choice((0, 0, 1)) if game_day else 0)
        conn.execute(f"INSERT INTO bets ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})", (
            f"{written.isoformat()}T{clock}", sport, day, f"Player {i}", rng.choice(("rec_yds", "spread", "moneyline")),
            rng.choice(("OVER", "UNDER", "over")), rng.choice((None, 0.5, 44.5)), "FanDuel", rng.choice((-110, 120)),
            0.58, 0.05, rng.choice(("open", "won", "lost", "push", "void")), rng.choice((None, 0.0, 1.0, -1.0)),
            category, game_day, "Pick of the Day"))
    for i in range(rows):
        day = rng.choice(DAYS)
        add(i, rng.choice(("main", "likely", "board", "longshot", "potd_likely")), rng.choice(SPORTS), day,
            f"{rng.randrange(24):02d}:00:00", rng.choice((day, day, None, "")))
    i = rows
    for day in DAYS:
        for sport in SPORTS:
            for _ in range(rng.choice((0, 1, 1, 1, 2, 3))):
                add(i, "potd", sport, day, rng.choice(("09:00:00", "09:00:00", "17:30:00")),
                    rng.choice((day, day, day, None, "")))
                i += 1
    conn.commit()
    return path, conn


def _plans(conn, ask):
    """How the database goes about each question ``ask`` puts to it."""
    questions: list = []
    conn.set_trace_callback(questions.append)
    try:
        ask()
    finally:
        conn.set_trace_callback(None)
    assert questions, "nothing was asked"
    return [" ".join(r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + q)) for q in questions]


def _by_hand(conn, day):
    """The day's first Pick of the Day row a league, read off every row of the journal."""
    out: dict = {}
    rows = [dict(r) for r in conn.execute("SELECT * FROM bets NOT INDEXED ORDER BY id")]
    for r in sorted((r for r in rows if r["category"] == "potd"), key=lambda r: r["ts"]):
        if (r["game_day"] or r["ts"][:10]) == day:
            out.setdefault(r["sport"], r)
    return out


def _same(conn, days=DAYS):
    seen = 0
    for day in days:
        want = _by_hand(conn, day)
        got = L.locked_potd_picks(conn, day, strict=True)
        assert {s: (p["player"], p["_key"][1], p["_key"][3]) for s, p in got.items()} == \
            {s: (r["player"], r["market"], r["line"]) for s, r in want.items()}, day
        went = {s: (r["status"], round(float(r["pnl_units"] or 0), 2)) for s, r in want.items()
                if r["status"] in ("won", "lost", "push")}
        assert {s: (r["status"], r["units"]) for s, r in L.potd_results(conn, day).items()} == went, day
        for sport in SPORTS:
            assert L.potd_day_taken(conn, sport, day) == (sport in want), (sport, day)
        seen += len(want)
    return seen


def test_the_days_lock_is_found_by_its_day_and_not_by_reading_the_journal():
    path, conn = _journal()
    for c in (conn, L.read_only(path)):
        for ask in (lambda: L.locked_potd_picks(c, DAYS[3], strict=True), lambda: L.potd_results(c, DAYS[3]),
                    lambda: L.potd_day_taken(c, "nfl", DAYS[3])):
            for plan in _plans(c, ask):
                assert "SEARCH bets USING INDEX bets_potd_day" in plan and "TEMP B-TREE" not in plan, plan
        c.close()


def test_the_answers_are_the_ones_reading_every_row_gives():
    for seed in range(6):
        _path, conn = _journal(seed, rows=300)
        assert _same(conn) >= 30
        assert L.locked_potd_picks(conn, "2026-11-01") == {} and L.potd_results(conn, "") == {}
        conn.close()


def test_a_row_that_moves_is_found_where_it_moved():
    _path, conn = _journal(5, rows=100)
    day, other = DAYS[2], "2026-12-28"
    was = _by_hand(conn, day)
    assert len(was) >= 3
    moved, benched, gone = [was[s]["id"] for s in sorted(was)[:3]]
    conn.execute("UPDATE bets SET game_day=? WHERE id=?", (other, moved))
    conn.execute("UPDATE bets SET category='bench' WHERE id=?", (benched,))
    conn.execute("DELETE FROM bets WHERE id=?", (gone,))
    # A pick of another book becomes the Pick of the Day: it is found from then on.
    plain = conn.execute("SELECT id FROM bets WHERE category='main' LIMIT 1").fetchone()[0]
    conn.execute("UPDATE bets SET category='potd', sport='ufc', game_day=? WHERE id=?", (other, plain))
    conn.commit()
    assert _same(conn, DAYS + [other]) >= 30
    assert set(L.locked_potd_picks(conn, other)) == {sorted(was)[0], "ufc"}


def test_a_journal_from_before_is_given_the_index_and_read_without_it_until_then():
    path, conn = _journal(8, rows=200)
    names = {r[1] for r in conn.execute("PRAGMA index_list(bets)")}
    before = {day: L.locked_potd_picks(conn, day) for day in DAYS}
    conn.execute("DROP INDEX IF EXISTS bets_potd_day")
    conn.commit()
    conn.close()
    reader = L.read_only(path)
    assert {day: L.locked_potd_picks(reader, day, strict=True) for day in DAYS} == before
    reader.close()
    again = L.connect(path)
    assert "bets_potd_day" in names and {r[1] for r in again.execute("PRAGMA index_list(bets)")} == names
    assert _same(again) >= 30
    again.close()
    # A journal older than the game-day column answers by the day each row was written, as it did.
    old = sqlite3.connect(":memory:")
    old.execute("CREATE TABLE bets (id INTEGER PRIMARY KEY, ts TEXT, sport TEXT, date TEXT, player TEXT, market TEXT, "
                "side TEXT, line REAL, book TEXT, odds INTEGER, projection REAL, hit_prob REAL, edge REAL, grade TEXT, "
                "status TEXT, pnl_units REAL, category TEXT)")
    old.execute("INSERT INTO bets (ts, sport, player, market, side, line, category) "
                "VALUES ('2026-09-20T12:00:00', 'nfl', 'A Man', 'spread', 'home', -3.0, 'potd')")
    assert L.locked_potd_picks(old, "2026-09-20", strict=True)["nfl"]["player"] == "A Man"
    assert L.locked_potd_picks(old, "2026-09-21", strict=True) == {}


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
