"""An uploaded slip with exactly a posted ticket's legs prices that ticket at the book's printed number.

9 December 2026, the December audit's section 5 (docs/PARLAY_AUDIT_2026-12.md, fix #5; the brief: "Harvest real SGP
and SGPX prices from slips users upload ... into quoted_dec"). Every parlay on the Record is graded at our own take
price, which is not money; the slips members upload to Ask carry the book's price for the whole ticket. What is
held here:
  * a slip matches the one ticket with exactly its legs (names compared as the odds feed compares them, a scorer's
    line as ours), journaled in the last few days, with no price logged yet, and prices it through
    `parlayledger.record_quote` with the basis "slip" (a settled ticket reopens to be graded at the book's price);
  * no price, one leg, a game leg, a leg more or less, an owner's price already there, a ticket too old, or a price
    far from the legs' own prices multiplied: nothing is recorded;
  * nothing about the member is kept, and the upload handler calls it; QB_SLIP_QUOTES=off turns it off.

Run directly: `python3 tests/test_an_uploaded_slip_prices_its_posted_ticket.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger, parlayledger  # noqa: E402
from engine import slipquote as SQ  # noqa: E402

NOW = dt.datetime(2026, 12, 9, 2, 0)


def _journal(d, status="won", ts="2026-12-08T22:00:00", quoted=None, naive=3.6):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    parlayledger.ensure_schema(conn)
    cur = conn.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, grade, modeled_joint, status, "
        "pnl_units, naive_product_dec, assumed_dec, quoted_dec, price_basis) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts, "nba", "2026-12-08", "k1", "sgp", 2, "game_two", "BOS@ATL", 0.41, status, 2.1 if status == "won" else
         None, naive, 3.1, quoted, "assumed"))
    pid = cur.lastrowid
    for i, (who, market, side, line) in enumerate((("Kristaps Porziņģis", "reb", "OVER", 7.5),
                                                    ("Jalen Johnson", "ast", "UNDER", 5.5))):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, status) "
                     "VALUES (?,?,?,?,?,?,?)", (pid, i + 1, who, market, side, line, "won"))
    conn.commit()
    return conn, pid


def _slip(total=+260, book="Draft Kings", legs=None):
    return {"is_bet_slip": True, "book": book, "total_odds": total, "stake": 10.0,
            "legs": legs if legs is not None else [
                {"sport": "nba", "player": "Jalen Johnson", "market": "ast", "side": "under", "line": 5.5},
                {"sport": "nba", "player": "Kristaps Porzingis", "market": "reb", "side": "over", "line": 7.5}]}


def test_a_slip_with_the_tickets_legs_prices_it_and_reopens_it():
    with tempfile.TemporaryDirectory() as d:
        conn, pid = _journal(d)
        got = SQ.harvest(conn, _slip(), NOW)
        assert got and got["ticket"] == pid and got["american"] == 260 and got["reopened"] is True
        row = conn.execute("SELECT quoted_dec, price_basis, book, status, pnl_units FROM parlays WHERE id=?",
                           (pid,)).fetchone()
        assert (row[0], row[1], row[2], row[3], row[4]) == (3.6, "slip", "DraftKings", "open", None), \
            "the book's price, its basis, the book's own name, reopened for the settle pass"
        # Once priced, a second slip of the same ticket does not move it.
        assert SQ.harvest(conn, _slip(total=+275), NOW) is None
        conn.close()


def test_nothing_is_recorded_for_a_slip_that_does_not_qualify():
    legs = _slip()["legs"]
    cases = {
        "no printed price": _slip(total=0),
        "not a book's price": _slip(total=50),
        "one leg": _slip(legs=legs[:1]),
        "a leg more": _slip(legs=legs + [{"player": "Trae Young", "market": "pts", "side": "over", "line": 24.5}]),
        "another line": _slip(legs=[dict(legs[0], line=6.5), legs[1]]),
        "another side": _slip(legs=[dict(legs[0], side="over"), legs[1]]),
        "a misread price, ten times over": _slip(total=+2600),  # 27.0 against the legs' own 3.6
        "far too short": _slip(total=-300),                     # 1.33 against 3.6, under the band's 40%
    }
    for why, slip in cases.items():
        with tempfile.TemporaryDirectory() as d:
            conn, pid = _journal(d)
            assert SQ.harvest(conn, slip, NOW) is None, why
            assert conn.execute("SELECT quoted_dec FROM parlays WHERE id=?", (pid,)).fetchone()[0] is None, why
            conn.close()
    with tempfile.TemporaryDirectory() as d:
        conn, pid = _journal(d)
        got = SQ.harvest(conn, _slip(total=+150), NOW)          # 2.5 against 3.6: a book's heavy cut, recorded
        assert got is not None and got["correlation_tax"] == round(1 - 2.5 / 3.6, 4)
        conn.close()
    with tempfile.TemporaryDirectory() as d:
        conn, pid = _journal(d, quoted=3.0)
        assert SQ.harvest(conn, _slip(), NOW) is None, "the owner's price stands"
        conn.close()
    with tempfile.TemporaryDirectory() as d:
        conn, pid = _journal(d, ts="2026-12-01T22:00:00")
        assert SQ.harvest(conn, _slip(), NOW) is None, "a ticket older than the lookback"
        conn.close()


def test_the_upload_calls_it_it_keeps_nothing_of_the_member_and_has_a_switch():
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    body = src[src.index("    def _ask_slip(self, body):"):src.index("    def _ask_track(self, body):")]
    assert "slipquote.harvest_upload(slip)" in body
    mod = (ROOT / "engine" / "slipquote.py").read_text(encoding="utf-8")
    for word in ("email", "account", "who", "user_id", "handle"):
        assert f"{word}=" not in mod and f'"{word}"' not in mod, word
    keep = os.environ.get(SQ.SWITCH)
    try:
        os.environ[SQ.SWITCH] = "off"
        assert SQ.on() is False and SQ.harvest_upload(_slip()) is None
        os.environ[SQ.SWITCH] = "on"
        assert SQ.on() is True
    finally:
        if keep is None:
            os.environ.pop(SQ.SWITCH, None)
        else:
            os.environ[SQ.SWITCH] = keep
    with tempfile.TemporaryDirectory() as d:
        conn, pid = _journal(d)
        try:
            parlayledger.record_quote(conn, pid, "+200", basis="guess")
            raise AssertionError("a basis other than the desk's or a slip's is refused")
        except ValueError:
            pass
        assert conn.execute("SELECT quoted_dec FROM parlays WHERE id=?", (pid,)).fetchone()[0] is None
        conn.close()
    assert SQ.book_name("DK") == "DraftKings" and SQ.book_name("fanduel") == "FanDuel"


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
