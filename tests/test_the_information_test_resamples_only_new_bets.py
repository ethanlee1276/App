"""The record page's information test draws its resamples again only when one of its bets has changed
(engine/edgehistory.measure, _kept_intervals).

The test says how well our number ranks winners over losers, with an interval from 2,000 resamples of the settled Edge
picks. The seed is fixed, so the same bets give the same interval, and every export of the record worked it out again:
41.3 and 29.7 seconds of the export on the box in the two health files of 28 December, over 2,895 bets. These hold:

  * two exports with nothing new resample once, and so does the export of another process, with the same numbers;
  * a new result, a corrected one, a corrected chance or price, and new code for the resampling each work it out again,
    and the answer is always the plain one;
  * the page's window and the night's banked run are kept side by side, and the file never grows past a few sets;
  * what is stamped fresh stays fresh (the time and the code version), and a file that cannot be read or written costs
    the time, never the answer.
"""

import contextlib
import io
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import stakecheck as S                                       # noqa: E402
from engine import edgehistory as E, ledger as L, logcache   # noqa: E402

FIELDS = [k for a in ("model", "market", "edge") for k in (f"auc_{a}", f"auc_{a}_lo", f"auc_{a}_hi")] + \
    ["diff", "diff_lo", "diff_hi", "verdict", "n", "wins"]


class _Count:
    """A folder of its own for what is kept, and a count of how often the resamples were drawn."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old, os.environ["QB_FEEDSTATE_DIR"] = os.environ.get("QB_FEEDSTATE_DIR"), os.path.join(self.tmp.name, "fs")
        self.n, self.real = 0, S._boot_info

        def counted(*a, **k):
            self.n += 1
            return self.real(*a, **{**k, "reps": 60})
        S._boot_info = counted
        return self

    def __exit__(self, *exc):
        S._boot_info = self.real
        if self.old is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = self.old
        self.tmp.cleanup()

    def drawn(self, ask):
        """(what ``ask`` gives, how often it resampled)."""
        was = self.n
        return ask(), self.n - was

    def file(self):
        return os.path.join(os.environ["QB_FEEDSTATE_DIR"], "edge_intervals.json")

    def plain(self, rows):
        """The test worked out with nothing kept."""
        keep, was = getattr(E, "_kept_intervals", None), self.n
        E._kept_intervals = lambda _bets, compute: compute()
        try:
            return {k: v for k, v in E.measure(rows).items() if k in FIELDS}
        finally:
            E._kept_intervals, self.n = keep, was


def _journal(n=90, seed=2):
    rng, conn = random.Random(seed), L.connect(":memory:")
    for i in range(n):
        _bet(conn, i, rng.choice(("won", "lost")), round(rng.uniform(0.35, 0.75), 3), rng.choice((-150, -110, 100, 140)))
    for i in range(12):                                      # not the test's: another book, a push, an open pick
        _bet(conn, 900 + i, "won", 0.6, -110, category="likely")
        _bet(conn, 950 + i, ("push", "open")[i % 2], 0.6, -110)
    conn.commit()
    return conn


def _bet(conn, i, status, prob, odds, category="main"):
    conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, hit_prob, stake_units, "
                 "stake_dollars, pnl_units, status, category, game_day) VALUES ('2026-12-01T12:00:00', 'nba', "
                 "'2026-12-01', ?, 'pts', 'OVER', 20.5, 'FanDuel', ?, ?, 1.0, 10.0, ?, ?, ?, '2026-12-01')",
                 (f"Player {i}", odds, prob, {"won": 0.9, "lost": -1.0}.get(status, 0.0), status, category))


def _now(conn):
    return L._edge_snapshot(conn, since=L.RECORD_EPOCH)


def _same(got, want):
    return {k: got[k] for k in FIELDS} == want


def test_two_exports_with_nothing_new_resample_once():
    conn = _journal()
    with _Count() as c:
        out = os.path.join(c.tmp.name, "record.json")

        def export():
            with contextlib.redirect_stdout(io.StringIO()):
                L.export_json(conn, out)
            return json.loads(Path(out).read_text(encoding="utf-8"))["edge_now"]
        first, drawn = c.drawn(export)
        assert drawn == 1 and first["n"] == 90, (drawn, first)
        time.sleep(0.002)
        again, drawn = c.drawn(export)
        assert drawn == 0, f"the second export resampled {drawn} times with nothing new"
        assert again.pop("ts") > first.pop("ts"), "the time it was measured is this export's"
        assert again == first and _same(first, c.plain(L._edge_rows(conn, since=L.RECORD_EPOCH)))
        assert first["code"] == E.code_version()
        # Another league's or another book's result is no reason to resample either.
        _bet(conn, 1001, "won", 0.7, -110, category="likely")
        _bet(conn, 1002, "push", 0.7, -110)
        conn.commit()
        assert c.drawn(export)[1] == 0


def test_every_change_to_one_of_its_bets_is_worked_out():
    conn = _journal()
    with _Count() as c:
        c.drawn(lambda: _now(conn))
        for sql in ("UPDATE bets SET status='lost', pnl_units=-1 WHERE id=(SELECT MIN(id) FROM bets WHERE status='won' "
                    "AND category='main')",
                    "UPDATE bets SET hit_prob=hit_prob+0.04 WHERE id=5", "UPDATE bets SET odds=-200 WHERE id=9",
                    "UPDATE bets SET category='bench' WHERE id=12", "DELETE FROM bets WHERE id=20",
                    "UPDATE bets SET stake_units=0 WHERE id=30", "UPDATE bets SET hit_prob=NULL WHERE id=31"):
            conn.execute(sql)
            conn.commit()
            got, drawn = c.drawn(lambda: _now(conn))
            assert drawn == 1, (drawn, sql)
            assert _same(got, c.plain(L._edge_rows(conn, since=L.RECORD_EPOCH))), sql
            assert c.drawn(lambda: _now(conn))[1] == 0, sql
        _bet(conn, 2000, "won", 0.58, -120)
        conn.commit()
        got, drawn = c.drawn(lambda: _now(conn))
        assert drawn == 1 and _same(got, c.plain(L._edge_rows(conn, since=L.RECORD_EPOCH)))
        # The resamples are drawn by position, so the same bets in another order are other resamples.
        rows = L._edge_rows(conn, since=L.RECORD_EPOCH)
        other, drawn = c.drawn(lambda: E.measure(rows[::-1]))
        assert drawn == 1 and _same(other, c.plain(rows[::-1]))


def test_new_resampling_code_is_worked_out_again():
    conn, real = _journal(), logcache.code_hash
    now = lambda: _now(conn)                                 # noqa: E731
    with _Count() as c:
        assert c.drawn(now)[1] == 1 and c.drawn(now)[1] == 0
        for changed in (S.__file__, E.__file__):
            logcache.code_hash = lambda p, f=changed: real(p) + ("new" if p == f else "")
            try:
                assert c.drawn(now)[1] == 1, f"{Path(changed).name} changed, and the old intervals were given"
                assert c.drawn(now)[1] == 0
            finally:
                logcache.code_hash = real
        assert c.drawn(now)[1] == 0


def test_the_page_and_the_nights_run_are_kept_side_by_side():
    conn = _journal()
    old = {"ts": "2026-01-02T00:00:00", "date": "2026-01-02"}
    with _Count() as c:
        conn.execute("UPDATE bets SET ts=:ts, date=:date, game_day=:date WHERE id<=10", old)   # before the record's start
        conn.commit()
        page, night = (lambda: _now(conn)), (lambda: L.record_edge_run(conn))
        assert c.drawn(page)[1] == 1 and c.drawn(night)[1] == 1
        for _ in range(3):
            assert c.drawn(page)[1] == 0 and c.drawn(night)[1] == 0, "one put the other out"
        assert page()["n"] == 80 and night()["n"] == 90
        for i in range(9):                                   # nine new results: the file holds the last few sets
            _bet(conn, 3000 + i, "won", 0.6, -110)
            conn.commit()
            assert c.drawn(page)[1] == 1
        kept = json.loads(Path(c.file()).read_text(encoding="utf-8"))
        assert len(kept) == E.INTERVALS_KEPT and os.path.getsize(c.file()) < 4_000
        assert c.drawn(page)[1] == 0


def test_a_file_that_cannot_be_read_or_written_costs_only_the_time():
    conn = _journal()
    with _Count() as c:
        want = c.plain(L._edge_rows(conn, since=L.RECORD_EPOCH))
        c.drawn(lambda: _now(conn))
        for bad in ("{half a file", "[]", "null", ""):
            Path(c.file()).write_text(bad, encoding="utf-8")
            got, drawn = c.drawn(lambda: _now(conn))
            assert drawn == 1 and _same(got, want), bad
            assert c.drawn(lambda: _now(conn))[1] == 0, f"not kept again after {bad!r}"
        os.remove(c.file())
        os.makedirs(c.file())                                # a folder where the file goes: nothing can be kept
        for _ in range(2):
            got, drawn = c.drawn(lambda: _now(conn))
            assert drawn == 1 and _same(got, want)
        assert os.listdir(os.path.dirname(c.file())) == ["edge_intervals.json"], "a half-written file was left behind"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
