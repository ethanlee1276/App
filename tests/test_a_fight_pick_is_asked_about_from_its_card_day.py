"""A fight pick is asked about from its card's day, never before (the settle pass's speed, 9 December 2026).

The settle pass asked ESPN's MMA lookup about every open fight pick every five minutes, next Saturday's card
included: about thirteen cached reads a fighter (17.5 s a pass on the box, `voids_ufc` in the heartbeat's
chores.settle.phases, once the grade itself had stopped waiting on nothing) and ESPN's requests every six hours.
The lookup reads a bout only on or after the pick's day and on or before today, and the unresolved void waits weeks
past the card, so a pick whose card is still ahead could neither grade nor void: it is left alone until its day.

    python3 tests/test_a_fight_pick_is_asked_about_from_its_card_day.py
"""
from __future__ import annotations

import datetime as dt
import inspect
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger  # noqa: E402


def _card(day, name, odds):
    return {"status": "card", "event_date": day,
            "picks": [{"pick": name, "odds": odds, "book": "DK", "p_final": 0.55, "edge": 0.05, "stake_units": 0.3}]}


def test_a_card_still_ahead_is_not_asked_and_one_whose_day_came_is():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "led.db"))
    assert ledger.log_ufc_picks(conn, _card("2026-12-06", "Ada Striker", 120)) == 1      # last Saturday's card
    assert ledger.log_ufc_picks(conn, _card("2026-12-13", "Bo Grappler", -140)) == 1     # next Saturday's
    asked = []

    def fetch(name, since):
        asked.append((name, since))
        return {"won": True, "date": since.isoformat()}

    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 9)) == 1
    assert asked == [("Ada Striker", dt.date(2026, 12, 6))], "next Saturday's pick is not asked about on Wednesday"
    status = dict(conn.execute("SELECT player, status FROM bets").fetchall())
    assert status == {"Ada Striker": "won", "Bo Grappler": "open"}, status
    asked.clear()
    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 13)) == 1
    assert asked == [("Bo Grappler", dt.date(2026, 12, 13))], "asked on the card's day"
    assert conn.execute("SELECT status FROM bets WHERE player='Bo Grappler'").fetchone()[0] == "won"


def test_nothing_a_card_ahead_could_have_become_is_lost():
    # The lookup never answers for a bout before the pick's day or after today, so a card ahead had no answer to give.
    from engine.sources import espnmma
    look = inspect.getsource(espnmma.latest_result)
    assert "if not d or d < since or d > today:" in look
    # And the void for a card that never happened waits past it.
    settle = inspect.getsource(ledger.settle_ufc)
    assert "(today - since).days > UFC_UNRESOLVED_DAYS" in settle and ledger.UFC_UNRESOLVED_DAYS > 0
    assert settle.index("if since > today:") < settle.index("fetch_result(b[\"player\"], since)")
    # A card a week past with no bout still voids, as it did.
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "led.db"))
    ledger.log_ufc_picks(conn, _card("2026-09-13", "Gone Missing", 110))
    assert ledger.settle_ufc(conn, fetch_result=lambda name, since: None, today=dt.date(2026, 12, 9)) == 1
    assert conn.execute("SELECT status FROM bets").fetchone()[0] == "void"


def test_the_settle_pass_asks_only_once_a_card_is_due():
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert "\"AND sport='ufc' AND date <= ? LIMIT 1\", (str(today),)).fetchone():" in src
    assert "ledger.settle_ufc(lconn)" in src


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
