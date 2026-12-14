"""The board's best bet hears a bench the record has lifted (14 December 2026).

On a day the Pick of the Day sits out, the card names the board's strongest staked bet still to play
(potd.board_best), and a bet in a benched market (stakeplan.MARKET_BENCH) is tracked, not staked, so it is never
that bet. The bench lifts by itself once MARKET_RELEASE_N of its picks graded since make money, and only the record's
stored stake plan says so: the NBA's points were released on 10 December (61 graded since, +10.8% at flat stakes)
and the record stakes them again, but board_best read the bench without the plan and kept them out for good, as the
tickets did (tests/test_a_released_bench_puts_its_market_back_on_the_tickets.py). These hold:

  * with the stored plan releasing the NBA's points, a staked NBA points bet can be the board's best;
  * with no stored plan, or a bench still in force (the NFL's quarterback completions), it cannot;
  * the plan is read once (gameparlays.stake_plan), not per bet.

Run directly: `python3 tests/test_the_boards_best_bet_hears_a_lifted_bench.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slate_clock import kickoff as _kickoff                 # noqa: E402  (path set above)

from engine import ledger as L                # noqa: E402
from engine import potd                       # noqa: E402

SRC = (ROOT / "engine" / "potd.py").read_text(encoding="utf-8")
RELEASED = {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": "2026-12-10"}}},
            "nfl": {"benched_markets": {"pass_cmp": {"since": "2026-11-18", "released": None}}}}


def _row(**kw):
    d, k = _kickoff(180)
    r = {"player": "Scoring Wing", "team": "BOS", "market": "pts", "market_label": "Points", "side": "Over",
         "line": 21.5, "odds": -115, "book": "FanDuel", "recommended": True, "stake_units": 1.0,
         "ev_per_unit": 0.05, "has_market": True, "headline": "Scoring Wing Over 21.5 Points",
         "game_date": d, "kickoff": k}
    r.update(kw)
    return r


def _with(plan, fn):
    was, calls = L.stake_plan, []

    def stored(conn=None):
        calls.append(1)
        return plan
    L.stake_plan = stored
    try:
        return fn(), len(calls)
    finally:
        L.stake_plan = was


def test_a_lifted_bench_lets_its_bet_be_the_boards_best():
    board = {"sport": "nba", "recommendations": [_row(), _row(player="Second Wing", stake_units=0.5)]}
    (best, n), reads = _with(RELEASED, lambda: potd.board_best(board))
    assert best and best["player"] == "Scoring Wing" and n == 2, (best, n)
    assert reads == 1, f"the plan was read {reads} times for one board"


def test_a_bench_in_force_still_keeps_its_bet_out():
    board = {"sport": "nba", "recommendations": [_row()]}
    for plan in ({}, {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": None}}}}):
        (best, n), _ = _with(plan, lambda: potd.board_best(board))
        assert (best, n) == (None, 0), (plan, best, n)
    nfl = {"sport": "nfl", "recommendations": [_row(player="Field General", market="pass_cmp", line=21.5)]}
    (best, n), _ = _with(RELEASED, lambda: potd.board_best(nfl))
    assert (best, n) == (None, 0), "the NFL's completions are still benched"


def test_the_bench_read_carries_the_plan():
    assert 'market_benched(result.get("sport") or "nfl", r.get("market"), plan)' in SRC
    assert 'market_benched(result.get("sport") or "nfl", r.get("market")))' not in SRC
    body = SRC[SRC.index("def board_best("):SRC.index("def attach(")]
    assert body.index("plan = stake_plan()") < body.index('for key in ("recommendations", "game_bets"):')


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
