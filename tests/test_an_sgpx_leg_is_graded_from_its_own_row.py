"""An SGPX parlay's leg is graded from the paper row it was journaled on (28 December 2026).

A parlay's legs are journaled on paper first, and the settler is told which book holds them by the parlay's source.
The four game parlay sources were listed and none of the eight SGPX ones, so an SGPX leg was looked for among the
main picks, then in every other book but the paper one, and where only the paper row existed it read as missing and
was voided though the man had played: 39 tickets, seven shown as won that had lost, nine winners paid short. So:

  * every SGPX source names the paper book, whatever sources are added to it later;
  * a lost leg loses the ticket, the same way it does on a game parlay;
  * a ticket already graded with that leg void puts itself right on the next pass.

    python3 tests/test_an_sgpx_leg_is_graded_from_its_own_row.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger as L, parlayledger as P  # noqa: E402

LEGS = (("Back One", "won", 2.0), ("Back Two", "lost", 0.0), ("End Three", "won", 1.0))


def _conn():
    c = L.connect(":memory:")
    P.ensure_schema(c)
    for player, status, actual in LEGS:
        _bet(c, player, status, actual, P.PARLAY_LEG_CATEGORY)
        if status == "won":
            _bet(c, player, status, actual, "board")        # two of the three also sit in another book
    return c


def _bet(c, player, status, actual, cat):
    c.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, grade, "
              "stake_units, stake_dollars, status, actual, category, team) VALUES ('2026-12-27','2026-12-27T10:00:00',"
              "'nfl','2026-W16',?,'anytime_td','OVER',0.5,'FanDuel',130,.45,'x',.1,0,?,?,?,'T')",
              (player, status, actual, cat))


def _ticket(c, source, status="open", legs=()):
    k = c.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, qualified, was_play, "
        "naive_product_dec, assumed_dec, modeled_joint, implied_joint, independent_joint, stake_units, "
        "notional_units, source, status, legs_void) VALUES ('2026-12-27T10:00:00','nfl','2026-W16',?,'x',3,'g',1,0,"
        "12.0,13.0,.08,.08,.08,0,1,?,?,?)", (source, source, status, 1 if legs else None)).lastrowid
    for i, (player, _st, _a) in enumerate(LEGS, 1):
        c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, book, p_final, "
                  "status) VALUES (?,?,?,'T','anytime_td','OVER',0.5,130,'FanDuel',.43,?)",
                  (k, i, player, legs[i - 1] if legs else "open"))
    c.commit()
    return k


def _state(c, k):
    t = c.execute("SELECT status, legs_won, legs_lost, legs_void FROM parlays WHERE id=?", (k,)).fetchone()
    return t["status"], t["legs_won"], t["legs_lost"], t["legs_void"]


def test_every_sgpx_source_names_the_paper_book():
    assert P.SGPX_SOURCES, "the SGPX sources are the ones to cover"
    for source in P.SGPX_SOURCES:
        assert P.TWO_LEG_CATS.get(source) == (P.PARLAY_LEG_CATEGORY,), source
        assert source in P.NO_ROW_VOID_SOURCES, source


def test_a_lost_leg_loses_an_sgpx_ticket_as_it_does_a_game_parlay():
    c = _conn()
    ids = {s: _ticket(c, s) for s in ("game_td", *P.SGPX_SOURCES)}
    P.settle(c)
    for source, k in ids.items():
        assert _state(c, k) == ("lost", 2, 1, 0), (source, _state(c, k))


def test_a_ticket_already_graded_with_that_leg_void_puts_itself_right():
    c = _conn()
    k = _ticket(c, "sgpx_td", status="won", legs=("won", "void", "won"))
    got = P.resettle(c)
    assert _state(c, k) == ("lost", 2, 1, 0) and [f["was"] for f in got["fixed"]] == ["won"], (_state(c, k), got)
    assert P.resettle(c)["fixed"] == [], "and stays right"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
