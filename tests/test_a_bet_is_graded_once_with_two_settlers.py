"""Two passes that grade the same bets at the same time count each bet once.

The settle lane grades every league every five minutes and a build leaves it to the lane while the lane is alive. After
a restart it is not yet: the build settles on its own, and the lane's first pass starts beside it. Both had read the
same open bets. Each bet came out right, and its dollars went into the bankroll twice, which sets the dollar stake of
every bet after it (30 December 2026: two real passes over 300 bets, wrong in 5 runs of 5).

    python3 tests/test_a_bet_is_graded_once_with_two_settlers.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import ledger as L          # noqa: E402

BETS = [("Won Over", 19.5, 25.0, 9.09), ("Lost Over", 19.5, 12.0, -10.0), ("Won Again", 10.5, 11.0, 9.09)]


def _journal():
    conn = L.connect(Path(tempfile.mkdtemp()) / "ledger.db")
    for man, line, _actual, _won in BETS:
        conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
                     "stake_units, stake_dollars, status, category) VALUES ('2026-12-27T12:00:00', 'nba', '2026-12-27', "
                     "'2026-12-27', ?, 'pts', 'OVER', ?, 'draftkings', -110, .55, 1.0, 10.0, 'open', 'main')",
                     (man, line))
    conn.commit()
    return conn


def _open(conn):
    return conn.execute("SELECT * FROM bets WHERE status='open' ORDER BY id").fetchall()


def test_the_second_pass_over_the_same_bets_moves_nothing():
    conn = _journal()
    start = L.bankroll(conn)
    first, second = _open(conn), _open(conn)            # both passes read the open bets before either grades one
    for rows in (first, second):
        for b, (_man, _line, actual, _won) in zip(rows, BETS):
            L._settle_one(conn, b, actual, None)
    assert L.bankroll(conn) == round(start + 9.09 - 10.0 + 9.09, 2), L.bankroll(conn)
    assert L.bankroll(conn) == L.recompute_bankroll(conn)
    assert [r["status"] for r in conn.execute("SELECT status FROM bets ORDER BY id")] == ["won", "lost", "won"]


def test_a_late_pass_does_not_write_over_a_grade_that_stands():
    conn = _journal()
    late = _open(conn)[0]
    L._settle_one(conn, late, 25.0, 20.5)
    L._settle_one(conn, late, 12.0, None)               # an older pass, with an older box score and no close
    row = conn.execute("SELECT status, actual, closing_line FROM bets WHERE id=?", (late["id"],)).fetchone()
    assert tuple(row) == ("won", 25.0, 20.5), tuple(row)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
