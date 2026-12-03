"""A final without a box score voids no one (3 December 2026).

With ESPN refusing the box, the NBA's finals for 2 December came from BALLDONTLIE without player lines. Every game
of the day read final, and the no-show sweep (engine/ledger settle_from_history) voided the props it found no line
for, Keldon Johnson's rebounds and De'Aaron Fox's steals among them, as players who never played. What holds now:

  * a player is a no-show only when a box score is filed for his game (his own team's, in the NBA; any that day
    elsewhere, where the bets and the boxes may name a club differently);
  * a prop voided with no box score behind it (no reason noted) is reopened, to be graded when the box lands;
  * a no-show with his team's box filed is voided as before.

    python3 tests/test_a_final_without_a_box_score_voids_no_one.py
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db as hist_db, ledger  # noqa: E402

DAY = (dt.date.today() - dt.timedelta(days=1)).isoformat()


def _setup(box_teams=()):
    conn, h = ledger.connect(":memory:"), hist_db.connect(":memory:")
    for gid, home, away in (("bdl-1", "SAS", "TOR"), ("bdl-2", "MIA", "WAS")):
        h.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
                  "VALUES ('nba', 2026, ?, ?, ?, ?, 110, 104)", (DAY, gid, home, away))
    for team in box_teams:
        h.execute("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, market, value) "
                  "VALUES ('nba', 2026, ?, 'g', ?, ?, 'reb', 7)", (DAY, f"Someone {team}", team))
    h.commit()
    return conn, h


def _bet(conn, player, team, status="open"):
    conn.execute("INSERT INTO bets (sport, date, player, team, market, side, line, odds, stake_units, stake_dollars, "
                 "status, category) VALUES ('nba', ?, ?, ?, 'reb', 'OVER', 3.5, -110, 0.1, 1.0, ?, 'main')",
                 (DAY, player, team, status))
    conn.commit()


def _status(conn, player):
    return conn.execute("SELECT status FROM bets WHERE player=?", (player,)).fetchone()["status"]


def test_finals_with_no_box_void_no_one():
    conn, h = _setup()
    _bet(conn, "Keldon Johnson", "SAS")
    ledger.settle_from_history(conn, h)
    assert _status(conn, "Keldon Johnson") == "open"


def test_a_prop_voided_with_no_box_is_reopened():
    conn, h = _setup()
    _bet(conn, "De'Aaron Fox", "SAS", status="void")
    assert ledger.reopen_boxless_voids(conn, h) == 1
    assert _status(conn, "De'Aaron Fox") == "open"
    ledger.settle_from_history(conn, h)
    assert _status(conn, "De'Aaron Fox") == "open", "and the sweep leaves it open"


def test_a_no_show_with_his_teams_box_filed_is_voided_and_stays_void():
    conn, h = _setup(box_teams=("SAS",))
    _bet(conn, "Sat Out", "SAS")
    _bet(conn, "Other Side", "MIA")
    ledger.settle_from_history(conn, h)
    assert _status(conn, "Sat Out") == "void"
    assert _status(conn, "Other Side") == "open", "Miami's box is not filed yet"
    assert ledger.reopen_boxless_voids(conn, h) == 0
    assert ledger.BOX_BY_TEAM == ("nba",)


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
