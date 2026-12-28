"""The owner's desk opens at once (28 December 2026).

The owner: "The owners desk is super slow too load". Its slowest answer took 6.1 seconds on the live site, and the page
waited for all of it. The sections that read the whole journal or the logs are now worked out beside the answer and the
last ones kept (engine/ownerdesk SLOW); the rest is read fresh every time.

    python3 tests/test_the_owner_desk_opens_at_once.py
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import accounts as A  # noqa: E402
from engine import ledger as L  # noqa: E402
from engine import ownerdesk as OD  # noqa: E402


class _Box:
    """Its own accounts and journal, and a clean slate of kept sections."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.was, L.DEFAULT_DB = L.DEFAULT_DB, d / "ledger.db"
        self.conn = A.connect(d / "accounts.db")
        self.health, self.usage = OD.health, OD.usage
        OD.health, OD.usage = (lambda t=None: {"ok": 1}), (lambda t=None: {"on": False})
        OD._SLOW.clear()
        return self

    def __exit__(self, *a):
        th = OD._SLOW.get("thread")
        if th is not None:
            th.join(10)
        OD.health, OD.usage = self.health, self.usage
        OD._SLOW.clear()
        self.conn.close()
        L.DEFAULT_DB = self.was
        self.tmp.cleanup()


def _until_kept():
    end = time.time() + 10
    while OD._SLOW.get("thread") is not None and time.time() < end:
        time.sleep(0.02)


def test_a_slow_section_never_holds_the_page():
    with _Box() as b:
        OD.health = lambda t=None: time.sleep(1.5) or {"ok": 1}
        began = time.perf_counter()
        d = OD.desk(b.conn)
        assert time.perf_counter() - began < 1.2, "the page waited for the slow section"
        assert d["again"] and d["picks"]["pending"] and d["health"]["backups"]["pending"] and d["needs"] == []
        assert d["accounts"]["total"] == 0 and "error" not in d["money"], "the quick sections are there already"
        _until_kept()
        d = OD.desk(b.conn)
        assert not d["again"] and d["health"] == {"ok": 1} and d["picks"]["books"] == []


def test_kept_sections_are_shown_while_newer_ones_are_worked_out():
    with _Box() as b:
        OD.desk(b.conn)
        _until_kept()
        OD._SLOW["at"] -= 3600
        OD.health = lambda t=None: time.sleep(1.0) or {"ok": 2}
        d = OD.desk(b.conn)
        assert d["health"] == {"ok": 1} and d["again"], "the last ones, and the page told to ask again"
        _until_kept()
        assert OD.desk(b.conn)["health"] == {"ok": 2}


def test_a_failed_round_says_so_and_the_next_one_runs():
    with _Box() as b:
        real, OD._slow_sections = OD._slow_sections, lambda *a: 1 / 0
        try:
            d = OD.desk(b.conn)
            _until_kept()
        finally:
            OD._slow_sections = real
        assert "ZeroDivisionError" in OD._SLOW["got"]["picks"]["error"] and d is not None
        OD._SLOW["at"] -= 60
        OD.desk(b.conn)
        _until_kept()
        assert OD.desk(b.conn)["health"] == {"ok": 1}


def test_the_journal_is_read_once_for_the_books_and_once_for_the_sports():
    with _Box():
        db = L.connect()
        day = OD._day()
        for i, (cat, st, u) in enumerate((("main", "won", 1.0), ("paper", "lost", -1.0), ("likely", "open", None),
                                          ("likely_live", "push", 0.0), ("sim", "won", 9.0))):
            db.execute("INSERT INTO bets (ts, date, game_day, sport, category, player, market, side, line, odds, status, "
                       "pnl_units, stake_units) VALUES (?, ?, ?, 'nba', ?, ?, 'points', 'over', 1.5, 100, ?, ?, 1)",
                       (f"{day}T1{i}:00", day, day, cat, f"Player {i}", st, u))
        db.commit()
        seen = []
        db.set_trace_callback(lambda q: seen.append(q) if "FROM bets" in q else None)
        p = OD.picks(db)
        assert len(seen) == 2, seen
        assert [(b["book"], b["n"], b["won"], b["lost"], b["push"], b["open"], b["units"]) for b in p["books"]] == [
            ("Edge", 2, 1, 1, 0, 0, 0.0), ("Most Likely", 2, 0, 0, 1, 1, 0.0)] and p["open"] == 1, p
        del seen[:]
        s = OD.sports(db)
        assert len(seen) == 1 and s[0]["last"] == f"{day}T14:00" and s[0]["books"][-1]["n30"] == 4, s
        db.close()


def test_the_page_asks_again_soon_and_says_what_is_coming():
    js = (ROOT / "web" / "js" / "owner.js").read_text(encoding="utf-8")
    assert "if (d.again) _odSoon = setTimeout(" in js and "sec.pending ?" in js


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
