"""A settle pass reads only the parlays of the days whose bets moved (29 December 2026).

The settle pass runs every five minutes in a new process. It read every parlay ever posted, open or settled, and asked
the singles journal about each of its legs: 31.7 and 22.9 seconds of a pass on the box in the two public health files of
28 December, 33,279 queries here on a journal of 9,333 parlays, to find that nothing had changed.

A parlay's verdict is made of nothing but the singles journal's rows of its own league and day, and that journal says
what moved: a new row has a higher id, and every change and every row taken away is a line in its log of changes, which
the database writes itself. So a pass now reads the parlays of the days that moved, the new ones, the days it wrote a
parlay of last time, and every parlay on the first pass of a day (parlayledger.only_what_moved). The same tickets grade,
on the same pass, to the same numbers:

  * a pass with nothing moved asks nothing about any leg;
  * a leg graded, graded again, opened again or taken away, a new row, a new parlay, a recorded quote, a new day and new
    code each bring back the parlays they touch, and a change on one day brings back that day's alone;
  * a parlay the pass wrote itself is read once more: one graded with a leg voided for want of a row gets that row next;
  * two journals given the same 160 random events, one read whole each pass and one read this way, hold the same rows
    after every pass;
  * a pass that fails part way, or cannot keep what it read, reads the same days again next time.

    python3 tests/test_a_settle_pass_reads_only_the_parlays_whose_day_moved.py
"""
from __future__ import annotations

import contextlib
import datetime as dt
import os
import random
import re
import sqlite3
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger, parlayledger as PL                                       # noqa: E402

LEG = PL.PARLAY_LEG_CATEGORY


class _Today(dt.date):
    """The box's calendar, set by the test."""
    NOW = dt.date(2026, 12, 29)

    @classmethod
    def today(cls):
        return cls.NOW


PL.datetime = types.SimpleNamespace(date=_Today, datetime=dt.datetime, timedelta=dt.timedelta)


def _ledger(name="t.db"):
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), name))
    ledger.configure_bankroll(conn, starting=1000, unit_pct=1.0)
    PL.ensure_schema(conn)
    return conn


def _bet(conn, sport, day, player, market="points", side="OVER", line=10.5, category=LEG, status="open", actual=None):
    return conn.execute(
        "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, stake_dollars, "
        "status, actual, category) VALUES (?,?,?,?,?,?,?,?,-115,0.1,0,?,?,?)",
        (day + "T12:00:00", sport, day, day, player, market, side, line, status, actual, category)).lastrowid


def _ticket(conn, sport, day, legs, source="game_three", take=4.0):
    """A posted parlay on ``legs`` ((player, market, side, line), ...), as the journal writes one."""
    pid = conn.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, qualified, naive_product_dec, "
        "assumed_dec, correlation_tax, notional_units, source, status) VALUES (?,?,?,?,'same_game',?,'BOS @ NYK',1,4.4,"
        "?,NULL,1.0,?,'open')", (day + "T12:00:00", sport, day, repr(sorted(map(str, legs))) + source, len(legs), take,
                                 source)).lastrowid
    for i, (player, market, side, line) in enumerate(legs, 1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, book, p_final, "
                     "status) VALUES (?,?,?,'BOS',?,?,?,-115,'fanduel',0.6,'open')", (pid, i, player, market, side, line))
    return pid


def _grade(conn, bid, status, actual=None):
    conn.execute("UPDATE bets SET status=?, actual=?, pnl_units=? WHERE id=?",
                 (status, actual, {"won": 0.09, "lost": -0.1}.get(status, 0.0), bid))
    conn.commit()


def _pass(conn, whole=False):
    """One settle pass over the parlays, as engine/maintenance runs it: what it found, and the queries about a leg."""
    asked = []
    conn.set_trace_callback(lambda q: asked.append(q) if re.search(r"FROM parlay_legs WHERE|FROM bets WHERE sport=", q)
                            else None)
    mine = contextlib.nullcontext if whole else getattr(PL, "only_what_moved", None)
    try:
        with (mine(conn) if mine and not whole else contextlib.nullcontext()):
            pr = PL.settle(conn)
            rp = PL.resettle(conn)
    finally:
        conn.set_trace_callback(None)
    return {"settled": [(t["id"], t["status"], t["pnl_units"]) for t in pr["tickets"]],
            "fixed": [(t["id"], t["was"], t["status"]) for t in rp["fixed"]], "reopened": rp["reopened"]}, asked


def _until_quiet(conn, most=2, within=None):
    """Passes until one asks nothing: a pass that wrote a parlay is followed by one that reads its day (``within``)
    again."""
    for _ in range(most):
        asked = _pass(conn)[1]
        if not asked:
            return
        assert within is None or set(_tickets_read(asked)) <= within, "more than the day it wrote was read again"
    assert not _pass(conn)[1], f"still asking after {most} passes with nothing new"


def _tickets_read(asked):
    return sorted({int(m.group(1)) for q in asked for m in re.finditer(r"FROM parlay_legs WHERE parlay_id=(\d+)", q)})


def _two_days(conn, n=3):
    """``n`` settled and ``n`` open parlays on each of two days in two leagues; {(league, day): ([bets], [parlays])}."""
    out = {}
    for sport, day in (("nba", "2026-12-20"), ("nba", "2026-12-28"), ("nhl", "2026-12-28")):
        bets, tix = [], []
        for i in range(2 * n):
            names = [f"{sport} {day} {i} {k}" for k in "abc"]
            ids = [_bet(conn, sport, day, name) for name in names]
            tix.append(_ticket(conn, sport, day, [(name, "points", "OVER", 10.5) for name in names]))
            bets.append(ids)
        conn.commit()
        for ids in bets[:n]:
            for b in ids:
                _grade(conn, b, "won", 14)
        out[(sport, day)] = (bets, tix)
    return out


def test_a_pass_with_nothing_moved_asks_nothing_about_any_leg():
    conn = _ledger()
    days = _two_days(conn)
    found, asked = _pass(conn)
    assert len(found["settled"]) == 9 and len(_tickets_read(asked)) == 18, "the first pass reads them all"
    assert _pass(conn)[0] == {"settled": [], "fixed": [], "reopened": 0}, "the days it wrote are read once more"
    for _ in range(3):
        found, asked = _pass(conn)
        assert found == {"settled": [], "fixed": [], "reopened": 0}
        assert asked == [], f"a pass with nothing moved asked {len(asked)} questions about legs"
    # A leg graded that leaves its parlay waiting is read once, and then no more.
    _grade(conn, days[("nba", "2026-12-28")][0][4][0], "won", 14)
    assert _pass(conn)[1] and not _pass(conn)[1]


def test_everything_a_parlay_is_graded_on_brings_it_back_and_only_its_day():
    conn = _ledger()
    days = _two_days(conn)
    _until_quiet(conn)
    bets, tix = days[("nba", "2026-12-28")]
    mine = set(tix)

    def woke(what):
        found, asked = _pass(conn)
        read = _tickets_read(asked)
        assert read and set(read) <= mine, f"{what}: read {read}, the day's are {sorted(mine)}"
        _until_quiet(conn, within=mine)
        return found
    # The last leg grades: the parlay settles on that pass.
    for b in bets[4][:2]:
        _grade(conn, b, "won", 14)
    assert woke("two of three legs")["settled"] == []
    _grade(conn, bets[4][2], "won", 14)
    assert woke("its last leg")["settled"] == [(tix[4], "won", 3.0)]
    # A leg graded again: the settled parlay is graded again.
    _grade(conn, bets[4][2], "lost", 3)
    assert woke("a leg graded again")["fixed"] == [(tix[4], "won", "lost")]
    # A leg opened again: so is its parlay.
    _grade(conn, bets[4][2], "open")
    assert woke("a leg opened again")["reopened"] == 1
    _grade(conn, bets[4][2], "won", 12)
    assert woke("and settled once more")["settled"] == [(tix[4], "won", 3.0)]
    # The same player's bet in another book, settled, grades a leg whose own row still waits.
    for b in bets[5][:2]:
        _grade(conn, b, "won", 14)
    woke("the others of its legs")
    _bet(conn, "nba", "2026-12-28", "nba 2026-12-28 5 c", category="likely", status="won", actual=14)
    conn.commit()
    assert woke("a new row in another book")["settled"] == [(tix[5], "won", 3.0)]
    # A row taken away: the open parlay's leg gets its paper row again (journal_missing_legs), and waits for it.
    conn.execute("DELETE FROM bets WHERE player='nba 2026-12-28 3 a'")
    conn.commit()
    woke("a leg's row taken away")
    assert conn.execute("SELECT COUNT(*) FROM bets WHERE player='nba 2026-12-28 3 a'").fetchone()[0] == 1
    # A settled one is graded on its other legs first, and only then gets the row: two passes, with nothing new between.
    conn.execute("DELETE FROM bets WHERE player='nba 2026-12-28 0 a'")
    conn.commit()
    assert _pass(conn)[0] == {"settled": [], "fixed": [], "reopened": 0}
    assert tuple(conn.execute("SELECT status, legs_void FROM parlays WHERE id=?", (tix[0],)).fetchone()) == ("won", 1)
    assert _pass(conn)[0]["reopened"] == 1, "the pass after reads the day again, and the parlay waits for its leg"
    assert conn.execute("SELECT status FROM bets WHERE player='nba 2026-12-28 0 a'").fetchone()[0] == "open"
    _until_quiet(conn)
    # A settled bet filed under the wrong day, put on its own: it grades the leg that waited for it there.
    late = _bet(conn, "nba", "2026-12-27", "nba 2026-12-28 0 a", category="likely", status="won", actual=14)
    conn.commit()
    _until_quiet(conn, within=mine)
    conn.execute("UPDATE bets SET date='2026-12-28' WHERE id=?", (late,))
    conn.commit()
    assert woke("a bet put on its own day")["settled"] == [(tix[0], "won", 3.0)]
    # A new parlay, one of whose legs nobody journaled.
    new = _ticket(conn, "nba", "2026-12-28", [("nba 2026-12-28 0 a", "points", "OVER", 10.5),
                                              ("nba 2026-12-28 1 a", "points", "UNDER", 10.5),
                                              ("nobody", "points", "OVER", 3.5)])
    conn.commit()
    mine.add(new)
    woke("a new parlay with a leg nobody journaled")
    assert conn.execute("SELECT COUNT(*) FROM bets WHERE player='nobody' AND status='open'").fetchone()[0] == 1


def test_a_quote_a_new_day_and_new_code_read_them_again():
    conn = _ledger()
    days = _two_days(conn)
    _until_quiet(conn)
    tix = days[("nba", "2026-12-20")][1]
    # A price somebody was really quoted opens a settled parlay again, to be graded on it.
    PL.record_quote(conn, tix[0], "+450", book="fanduel")
    assert _pass(conn)[0]["settled"] == [(tix[0], "won", 4.5)], "graded on the quoted price"
    _until_quiet(conn)
    # So does anyone who settles or opens one outside the pass (the --settle command).
    conn.execute("UPDATE parlays SET status='open' WHERE id=?", (tix[1],))
    conn.commit()
    assert _pass(conn)[0]["settled"] == [(tix[1], "won", 3.0)]
    _until_quiet(conn)
    # The first pass of a day reads every parlay.
    try:
        _Today.NOW = dt.date(2026, 12, 30)
        assert len(_tickets_read(_pass(conn)[1])) == 18, "every parlay once a day"
        assert not _pass(conn)[1]
    finally:
        _Today.NOW = dt.date(2026, 12, 29)
    _pass(conn)
    # New code in any of the three files that grade them does too.
    from engine import logcache, odds
    was = logcache.code_hash
    for f in (PL.__file__, ledger.__file__, odds.__file__):
        assert not _pass(conn)[1]
        logcache.code_hash = lambda p, f=f: was(p) + ("new" if f in p else "")
        try:
            assert len(_tickets_read(_pass(conn)[1])) == 18, os.path.basename(f)
        finally:
            logcache.code_hash = was
        _pass(conn)
    # A journal that does not log its changes is read whole every time.
    conn.execute("DROP TRIGGER bets_audit_update")
    conn.commit()
    for _ in range(2):
        assert len(_tickets_read(_pass(conn)[1])) == 18


def _rows(conn):
    """Everything the journal holds but the minute a parlay was graded."""
    return {t: [tuple(r) for r in conn.execute(q)] for t, q in (
        ("parlays", "SELECT id, sport, date, status, quoted_dec, price_basis, pnl_units, legs_won, legs_lost, legs_void, "
                    "singles_pnl_units, loss_code, loss_codes, at_start, settled_ts IS NULL FROM parlays ORDER BY id"),
        ("legs", "SELECT id, parlay_id, status, actual, closing_line, clv FROM parlay_legs ORDER BY id"),
        ("bets", "SELECT id, sport, date, game_day, player, market, side, line, status, actual, category FROM bets "
                 "ORDER BY id"))}


def _event(rnd, conns, days):
    """One thing that happens to a journal, the same one in each of ``conns``."""
    lead = conns[0]
    ids = [r[0] for r in lead.execute("SELECT id FROM bets ORDER BY id")]
    tix = [r[0] for r in lead.execute("SELECT id FROM parlays ORDER BY id")]
    kind = rnd.choice(["grade"] * 8 + ["again", "again", "open", "close", "gone", "book", "book", "line", "ticket",
                                       "ticket", "quote", "start", "day", "refiled", "refiled"])
    b, t = rnd.choice(ids), rnd.choice(tix)
    sport, day = rnd.choice(days)
    actual = rnd.choice([3, 8, 10.5, 14, 20])
    status = rnd.choice(["won", "won", "lost", "push", "void"])
    names = [f"{sport} {day} {rnd.randrange(8)} {rnd.choice('abc')}" for _ in range(3)]
    if rnd.random() < 0.2:
        names[0] = f"nobody {rnd.randrange(99)}"
    line, side, src = rnd.choice([8.5, 10.5]), rnd.choice(["OVER", "UNDER"]), rnd.choice(["game_three", "game_two",
                                                                                         "two_likely", "sgpx_props"])
    for c in conns:
        if kind in ("grade", "again"):
            now = "open" if kind == "grade" else "won"
            row = c.execute("SELECT id FROM bets WHERE status=? AND id>=? ORDER BY id LIMIT 1", (now, b)).fetchone()
            if row:
                _grade(c, row[0], status, actual)
        elif kind == "open":
            _grade(c, b, "open")
        elif kind == "close":
            c.execute("UPDATE bets SET closing_line=? WHERE id=?", (line, b))
        elif kind == "gone":
            c.execute("DELETE FROM bets WHERE id=?", (b,))
        elif kind == "refiled":
            c.execute("UPDATE OR IGNORE bets SET date=? WHERE id=?", (day, b))
        elif kind == "book":
            with contextlib.suppress(sqlite3.IntegrityError):
                _bet(c, sport, day, names[1], side=side, line=line, category="likely", status=status, actual=actual)
        elif kind == "line":
            with contextlib.suppress(sqlite3.IntegrityError):
                _bet(c, sport, day, "BOS", market="moneyline", line=0.5, category="main", status=status, actual=actual)
        elif kind == "ticket":
            legs = [(n, "points", side, line) for n in dict.fromkeys(names)]
            if day == days[0][1]:
                legs[-1] = ("BOS ML", "moneyline", "OVER", 0.5)
            with contextlib.suppress(sqlite3.IntegrityError):
                _ticket(c, sport, day, legs, src)
        elif kind == "quote":
            PL.record_quote(c, t, "+350")
        elif kind == "start":
            c.execute("UPDATE parlays SET at_start=1 WHERE id=?", (t,))
        c.commit()
    return kind


def test_read_this_way_the_journal_is_the_one_read_whole_leaves(seed=29):
    rnd = random.Random(seed)
    whole, moved = _ledger("whole.db"), _ledger("moved.db")
    days = [("nba", "2026-12-20"), ("nba", "2026-12-28"), ("nhl", "2026-12-28"), ("nfl", "2026-W16")]
    for c in (whole, moved):
        _two_days(c)
        for i in range(4):
            names = [f"nfl 2026-W16 {i} {k}" for k in "abc"]
            for n in names:
                _bet(c, "nfl", "2026-W16", n)
            _ticket(c, "nfl", "2026-W16", [(n, "points", "OVER", 10.5) for n in names])
        c.commit()
    seen, quiet, graded, asked_whole, asked_moved = {}, 0, 0, 0, 0
    try:
        for i in range(160):
            for _ in range(rnd.randrange(0, 4)):
                kind = _event(rnd, (whole, moved), days)
                seen[kind] = seen.get(kind, 0) + 1
                if kind == "day":
                    _Today.NOW += dt.timedelta(days=1)
            a, qa = _pass(whole, whole=True)
            b, qb = _pass(moved)
            assert a == b, f"pass {i}: read whole {a}, read by what moved {b}"
            ra, rb = _rows(whole), _rows(moved)
            for t in ra:
                assert ra[t] == rb[t], f"pass {i}, {t}: " + str([x for x in zip(ra[t], rb[t]) if x[0] != x[1]][:2])
            quiet += not qb
            graded += len(a["settled"]) + len(a["fixed"]) + a["reopened"]
            asked_whole, asked_moved = asked_whole + len(qa), asked_moved + len(qb)
    finally:
        _Today.NOW = dt.date(2026, 12, 29)
    assert len(seen) == 12 and graded > 50 and quiet > 20, (seen, graded, quiet)
    assert asked_moved < asked_whole / 2, (asked_moved, asked_whole)


def test_a_pass_that_failed_reads_the_same_days_again():
    conn = _ledger()
    days = _two_days(conn)
    _until_quiet(conn)
    bets, tix = days[("nba", "2026-12-28")]
    _grade(conn, bets[0][0], "lost", 2)
    was, PL.resettle = PL.resettle, lambda c: (_ for _ in ()).throw(RuntimeError("stopped part way"))
    try:
        _pass(conn)
        raise AssertionError("the failure was swallowed")
    except RuntimeError:
        pass
    finally:
        PL.resettle = was
    assert _pass(conn)[0]["fixed"] == [(tix[0], "won", "lost")], "what the failed pass left is found by the next"
    _until_quiet(conn)
    # The write of what it read refused (another program holds the journal): graded all the same, and read again.
    _grade(conn, bets[1][0], "lost", 2)
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    conn.execute("PRAGMA busy_timeout=20")
    other = sqlite3.connect(path, isolation_level=None)

    def _held(c):
        out = was(c)
        other.execute("BEGIN IMMEDIATE")
        return out
    PL.resettle = _held
    try:
        found, _ = _pass(conn)
    finally:
        PL.resettle = was
        other.execute("ROLLBACK")
        other.close()
    assert found["fixed"] == [(tix[1], "won", "lost")], "said, though the look was not kept"
    assert not conn.in_transaction, "and the journal is not left held"
    assert _tickets_read(_pass(conn)[1]) == sorted(tix), "the day read again"
    _until_quiet(conn)


def test_a_leg_graded_while_a_pass_runs_is_found_by_the_next_one():
    conn = _ledger()
    days = _two_days(conn)
    _until_quiet(conn)
    bets, tix = days[("nhl", "2026-12-28")]
    other = sqlite3.connect(conn.execute("PRAGMA database_list").fetchone()[2])
    was = PL.resettle

    def _meanwhile(c):
        out = was(c)
        _grade(other, bets[1][0], "lost", 2)
        return out
    PL.resettle = _meanwhile
    try:
        assert _pass(conn)[0]["fixed"] == []
    finally:
        PL.resettle = was
        other.close()
    assert _pass(conn)[0]["fixed"] == [(tix[1], "won", "lost")]


def test_the_settle_pass_reads_them_this_way_and_the_command_reads_every_one():
    m = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    body = m[m.index("def settle_open("):]
    body = body[:body.index("\ndef ", 1)]
    i = body.index("with parlayledger.only_what_moved(lconn):")
    assert i < body.index("pr = parlayledger.settle(lconn)", i) < body.index("rp = parlayledger.resettle(lconn)", i) \
        < body.index('lap("parlays")', i)
    # Outside of it nothing is left unread: a change nobody logged is still found.
    conn = _ledger()
    days = _two_days(conn)
    _until_quiet(conn)
    conn.execute("DROP TRIGGER bets_audit_update")
    _grade(conn, days[("nhl", "2026-12-28")][0][0][0], "lost", 1)
    assert PL.settle(conn)["settled"] == 0
    assert [f["id"] for f in PL.resettle(conn)["fixed"]] == [days[("nhl", "2026-12-28")][1][0]]


if __name__ == "__main__":
    n = 0
    for k, v in sorted(list(globals().items())):
        if k.startswith("test_") and callable(v):
            v()
            n += 1
    print(f"{n} tests passed.")
