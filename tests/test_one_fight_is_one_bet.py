"""One fight is one bet in the UFC record (30 December 2026).

The Record and the UFC page read 20-29, +2.45 units, +20.4% over "49 total fights". They were 32 fights. The fight
card's date is the day of its first bout still ahead, so it moves with the clock, and the journal's key holds the date:
a pick up from Friday to Sunday was written down on each of those days and graded each time. With each fight once, at
the first price, the same record is 11-21, -0.23 units, -3.0%.

    python3 tests/test_one_fight_is_one_bet.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ufc_build  # noqa: E402
from engine import ledger  # noqa: E402

#: One Saturday card (12 December 2026) as the odds feed lists it: a prelim on Friday night of another show, two
#: bouts on Saturday evening, and the main event after midnight in London.
FEED = [("Early Bird", "Night Owl", "2026-12-11T23:00:00Z"), ("Ada Striker", "Dee Jabs", "2026-12-12T22:00:00Z"),
        ("Bo Grappler", "Al Chin", "2026-12-13T03:30:00Z")]


def _conn():
    return ledger.connect(os.path.join(tempfile.mkdtemp(), "led.db"))


def _card(now, odds):
    """The card as `ufc_build` writes it at this hour: its date from the builder's own rule, and two picks."""
    events = [{"home_team": a, "away_team": b, "commence_time": t} for a, b, t in FEED]
    day, bouts = ufc_build.select_card(events, dt.datetime.fromisoformat(now + "+00:00"))
    ahead = {b["home_team"]: b["commence_time"] for b in bouts}
    return {"status": "card", "event_date": day,
            "sim_bouts": [{"a": a, "b": b, "commence": t} for a, b, t in FEED if a in ahead],
            "picks": [{"pick": a, "odds": odds, "book": "DK", "p_final": 0.5, "edge": 0.05, "stake_units": 0.25}
                      for a in ("Ada Striker", "Bo Grappler") if a in ahead]}


def test_a_pick_up_all_weekend_is_one_bet():
    conn = _conn()
    labels = []
    for now, odds in (("2026-12-11T15:00:00", 136), ("2026-12-12T15:00:00", 130), ("2026-12-13T02:00:00", 125),
                      ("2026-12-13T12:00:00", 120)):
        card = _card(now, odds)
        labels.append(card["event_date"])
        ledger.log_ufc_picks(conn, card)
    assert labels == ["2026-12-11", "2026-12-12", "2026-12-12", "2026-12-13"], labels       # the card's date moved
    rows = [tuple(r) for r in conn.execute("SELECT player, date, odds FROM bets ORDER BY id")]
    # Friday's price for the one on Friday's card, Saturday's for the main event (it joins the card on Saturday).
    assert rows == [("Ada Striker", "2026-12-12", 136), ("Bo Grappler", "2026-12-12", 130)], rows


def test_a_pick_filed_under_the_cards_old_date_is_not_filed_again():
    """A card journaled before this rule, and one whose bout times the feed left out: the same man, a day on."""
    conn = _conn()
    old = {"status": "card", "event_date": "2026-12-11",
           "picks": [{"pick": "Ada Striker", "odds": 136, "book": "DK", "stake_units": 0.25}]}
    assert ledger.log_ufc_picks(conn, old) == 1
    assert ledger.log_ufc_picks(conn, dict(old, event_date="2026-12-12")) == 0
    assert ledger.log_ufc_picks(conn, _card("2026-12-12T15:00:00", 130)) == 1, "Bo Grappler's first"
    # His next fight, weeks on, is a bet of its own.
    assert ledger.log_ufc_picks(conn, dict(old, event_date="2027-01-16")) == 1
    assert conn.execute("SELECT COUNT(*) FROM bets WHERE player='Ada Striker'").fetchone()[0] == 2


def test_the_bet_is_graded_from_its_bouts_own_day():
    conn = _conn()
    ledger.log_ufc_picks(conn, _card("2026-12-11T15:00:00", 136))        # Friday's card: Saturday's bout is on it
    asked = []

    def fetch(name, since):
        asked.append((name, since.isoformat()))
        return {"won": True, "date": "2026-12-12"}

    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 11)) == 0 and not asked, "not on Friday"
    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 13)) == 1
    assert asked == [("Ada Striker", "2026-12-12")], asked
    rep = ledger.ufc_report(conn)
    assert (rep["settled"], rep["wins"], rep["net_units"]) == (1, 1, 0.34), rep["net_units"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
