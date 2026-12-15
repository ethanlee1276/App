"""A forward test's pass puts a benched market's legs back on the tickets (15 December 2026).

The owner, 14 December: "add more markets ... if we know they're going to win, like how our other shit is winning
... the game report parlays, the same game parlays ... that's where all the profit is coming from". The stakes bench
(engine/stakeplan.MARKET_BENCH) keeps the NBA's points off every ticket on its Edge singles' record (63-71, -10.2u,
from 18 November). The NBA's points-family unders stand their own forward test from 15 December
(engine/livebar SIDED "nba:points_unders"), and a pass admits them to the Most Likely board and the reports; but under
the bench alone a passed points under still rode no ticket. Now a leg whose market, or whose side, its own forward
test has passed is a leg again (engine/gameparlays.forward_admitted); every other benched leg stays off, and the Edge
stakes read the bench as before. Switch: QB_FORWARD_OVER_BENCH=off.

Corrected the same night: on the box the NBA's points bench is lifted (the record released it on 10 December, 61
graded since at +10.8%, and the legs read that since 5a8b513c, 14 December), so NBA points legs already ride. These
tests run with no stored plan, where the bench is in force, which is the case the rule is for.

Run directly: `python3 tests/test_a_forward_tests_pass_puts_a_benched_market_back_on_tickets.py`
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()

from engine import gameparlays as GP          # noqa: E402
from engine import livebar as LB              # noqa: E402
from engine import stakeplan as SPL           # noqa: E402


def _nba_row(player, market, side, line, p, odds=-220):
    return {"player": player, "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "position": "F",
            "market": market, "market_label": market, "side": side, "line": line, "odds": odds, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def _board():
    game = {"home": "BOS", "away": "NYK", "date": "2099-11-12", "kickoff": "19:30"}
    rows = [_nba_row("Scoring Guard", "pts", "Under", 24.5, 0.66), _nba_row("Volume Wing", "pts", "Over", 18.5, 0.66),
            _nba_row("Big Man", "pra", "Under", 30.5, 0.66), _nba_row("Glass Man", "reb", "Over", 8.5, 0.66)]
    return {"date": "2099-11-12", "games": [game], "most_likely": rows, "recommendations": []}


def _legs():
    return {(l["player"], l["market"], str(l["side"]).upper()) for l in GP.legs_for(_board(), "nba")}


def _verdict(state):
    LB.save({"nba:points_unders": {"state": state, "words": "test", "at": "2099-11-12"}} if state else {})


def test_the_bench_keeps_points_off_until_its_test_passes():
    _verdict(None)
    assert SPL.market_benched("nba", "pts", GP.stake_plan()), "the NBA's points are benched"
    legs = _legs()
    assert ("Scoring Guard", "pts", "UNDER") not in legs and ("Volume Wing", "pts", "OVER") not in legs, legs
    assert ("Big Man", "pra", "UNDER") in legs and ("Glass Man", "reb", "OVER") in legs, "no bench on these"


def test_a_pass_puts_the_passed_side_on_tickets_and_no_other():
    _verdict("pass")
    try:
        assert LB.admitted_sides("nba", "pts") == frozenset({"UNDER"})
        legs = _legs()
        assert ("Scoring Guard", "pts", "UNDER") in legs, legs
        assert ("Volume Wing", "pts", "OVER") not in legs, "the overs never stood the test: still benched"
        # The bench itself stands: the Edge stakes read it as before.
        assert SPL.market_benched("nba", "pts", GP.stake_plan())
    finally:
        _verdict(None)


def test_a_fail_or_no_verdict_changes_nothing():
    for state in ("fail", "open", None):
        _verdict(state)
        assert ("Scoring Guard", "pts", "UNDER") not in _legs(), state
    _verdict(None)


def test_the_switches():
    _verdict("pass")
    try:
        os.environ[GP.FORWARD_OVER_BENCH_ENV] = "off"
        assert ("Scoring Guard", "pts", "UNDER") not in _legs(), "this rule off: the bench alone"
        os.environ.pop(GP.FORWARD_OVER_BENCH_ENV, None)
        os.environ[LB.SWITCH] = "off"
        assert ("Scoring Guard", "pts", "UNDER") not in _legs(), "the forward test's switch off: nothing admitted"
    finally:
        os.environ.pop(GP.FORWARD_OVER_BENCH_ENV, None)
        os.environ.pop(LB.SWITCH, None)
        _verdict(None)


def test_what_counts_as_admitted():
    fa = GP.forward_admitted
    _verdict("pass")
    try:
        for side in ("Under", "UNDER", "u", "No"):
            assert fa("nba", {"market": "pts", "side": side}), side
        for leg in ({"market": "pts", "side": "Over"}, {"market": "reb", "side": "Under"}, {"market": "", "side": "Under"},
                    {}, None):
            assert not fa("nba", leg), leg
        assert not fa("nfl", {"market": "pts", "side": "Under"}), "another league's test is not this one"
        # The other benched markets have no forward test: still off.
        assert not fa("nfl", {"market": "pass_cmp", "side": "Over"})
    finally:
        _verdict(None)


def test_the_rule_reads_in_the_leg_filter():
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    assert "if market_benched(sport, leg.get(\"market\"), plan) and not forward_admitted(sport, leg):" in src


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
