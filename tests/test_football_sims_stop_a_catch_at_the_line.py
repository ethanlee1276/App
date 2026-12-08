"""A plain catch (no charted route: every college catch, an NFL receiver off the chart) is stopped at or behind the
line as often as the league's are, and runs as far as the league's otherwise (engine/simgame PLAIN_STOP,
PLAIN_STOP_YDS, PLAIN_K; NFL VERSION 26; the body past the line, PLAIN_SHIFT, VERSION 27; college keeps its own
catches until its own fit).

7 December, Ethan: "we need to work on the final scores for these games ... We need too dial in the final scores
better to make them more realistic". The sims ran more drives than the league's (10.7 a side against 10.34) with
fewer touchdowns a drive (21.8% against 23.6%); three-and-outs, first downs a snap, the runs and how a dropback ends
were all the league's, and a catch's yards were not: the plain draw (his yards a catch times a gamma of shape 1.6)
stopped 1.1% of catches at or behind the line and left 18.0% at one to three yards, where the league's 2024-26
catches (nflverse, receivers with 30 or more in a season) were stopped 4.6% of the time and 11.2% went one to three
yards: a back's screens and flats stopped at the line (10.9% of a back's catches), not a check-down for two that a
real one runs for six. What is held here:
  * the chance to be stopped falls with the receiver's yards a catch, as the league's does, and a stopped catch
    loses what the league's do;
  * on the field (the suite's match at four prices, plain catches only): about the league's share stopped and at one
    to three yards, where the old draw was far from both; each receiver's yards a catch kept;
  * a charted route's catch is untouched: the routed games are the same games to the bit; college keeps its games;
  * the engine says it plays differently (NFL VERSION 26), so every kept NFL game is played again.

Run directly: `python3 tests/test_football_sims_stop_a_catch_at_the_line.py`
"""
from __future__ import annotations

import importlib
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

PRICES = ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3))
_RUN: dict = {}


def _catches(on: bool, n: int = 400) -> dict:
    """The suite's match (no route chart: every catch the plain draw) at four prices, n games each, the first three
    quarters' catches by yards: {"stopped", "short", "mean", "n"}."""
    if on not in _RUN:
        T = importlib.import_module("test_sim_game")
        keep = S.PLAIN_STOP
        if not on:
            S.PLAIN_STOP = None
        ys = []
        try:
            for spread, total, seed in PRICES:
                m = S.Match(T._inputs(spread=spread, total=total))
                S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
                M = m.pack()
                for i in range(n):
                    rec = []
                    S.play(random.Random(9_100_000 + seed * 100_000 + i).random, M, [0] * (len(m.players) * S.NS),
                           rec)
                    ys += [r[8] for r in rec if r[7] == S.PASS and r[0] <= 3]
        finally:
            S.PLAIN_STOP = keep
        c = Counter("stopped" if y <= 0 else "short" if y <= 3 else "mid" if y <= 9 else "ten" if y <= 19 else "on"
                    for y in ys)
        _RUN[on] = {"stopped": c["stopped"] / len(ys), "short": c["short"] / len(ys), "mid": c["mid"] / len(ys),
                    "ten": c["ten"] / len(ys), "mean": sum(ys) / len(ys), "n": len(ys)}
    return _RUN[on]


def _catches_as(key: str) -> dict:
    """_catches(True) under the constants set now, kept under ``key``."""
    if key not in _RUN:
        hold = _RUN.pop(True, None)
        try:
            _RUN[key] = _catches(True)
        finally:
            _RUN.pop(True, None)
            if hold is not None:
                _RUN[True] = hold
    return _RUN[key]


def test_the_chance_to_be_stopped_falls_with_his_yards_a_catch():
    knots = S.PLAIN_STOP
    assert [x for x, _ in knots] == sorted(x for x, _ in knots)
    assert all(a[1] > b[1] for a, b in zip(knots, knots[1:])), "the deeper his catches, the less often stopped"
    assert S.plain_stop(5.0) == knots[0][1] and S.plain_stop(20.0) == knots[-1][1]
    assert abs(S.plain_stop(knots[1][0]) - knots[1][1]) < 1e-12
    mid = (knots[1][0] + knots[2][0]) / 2
    assert abs(S.plain_stop(mid) - (knots[1][1] + knots[2][1]) / 2) < 1e-12
    # a back's (yards a catch under 8) 10.9% of the league's catches, 13 or more 1.9%
    assert 0.09 <= S.plain_stop(6.7) <= 0.12 and 0.015 <= S.plain_stop(15.0) <= 0.025
    ys = S.PLAIN_STOP_YDS
    assert all(y <= 0 for y in ys) and abs(S.PLAIN_STOP_MEAN - sum(ys) / len(ys)) < 1e-12
    # the league's stopped catches: a third at the line, a quarter a yard back, the mean 1.8 behind it
    assert 0.28 <= ys.count(0) / len(ys) <= 0.36 and -2.1 <= S.PLAIN_STOP_MEAN <= -1.6
    # the body (VERSION 27): a gamma of shape 1.6 starting a yard and a half past the line
    assert 1.4 <= S.PLAIN_K <= 1.8 and 1.0 <= S.PLAIN_SHIFT <= 2.0


def test_the_body_starts_past_the_line():
    """The league's own receivers' catches went four to nine yards 40.3% of the time and ten to nineteen 31.0%; the
    gamma of shape 2.2 from the line put 36.0% and 34.2% there (scratch plainmix.py). Past the line: the suite's
    plain catches (its receivers' mix, not the league's) move toward four to nine and away from ten to nineteen."""
    on = _catches(True)
    keep = (S.PLAIN_K, S.PLAIN_SHIFT)
    try:
        S.PLAIN_K, S.PLAIN_SHIFT = 2.2, 0.0
        _RUN.pop("v26", None)
        old = dict(_catches_as("v26"))
    finally:
        S.PLAIN_K, S.PLAIN_SHIFT = keep
    assert on["mid"] >= old["mid"] + 0.015, (on, old)
    assert on["ten"] <= old["ten"] - 0.01, (on, old)
    assert abs(on["mean"] / old["mean"] - 1.0) <= 0.03, (on["mean"], old["mean"])


def test_a_plain_catch_is_stopped_and_runs_as_the_leagues_do():
    on, off = _catches(True), _catches(False)
    # the league's 4.6% stopped and 11.2% at one to three yards; the old draw's 1.1% and 18.0%
    assert 0.03 <= on["stopped"] <= 0.065, on
    assert 0.09 <= on["short"] <= 0.145, on
    assert off["stopped"] <= 0.02 and off["short"] >= 0.15, off
    # each receiver's yards a catch kept: the stopped catches' yards go back to the rest
    assert abs(on["mean"] / off["mean"] - 1.0) <= 0.04, (on["mean"], off["mean"])


def test_a_charted_routes_catch_is_untouched():
    T = importlib.import_module("test_sim_game")
    RT = importlib.import_module("test_sim_routes")
    keep = S.PLAIN_STOP
    out = []
    try:
        for v in (keep, None):
            S.PLAIN_STOP = v
            inp = T._inputs(spread=-3.0, total=45.0)
            inp["routes"] = RT._routes()
            m = S.Match(inp)
            M = m.pack()
            recs = []
            for i in range(30):
                rec, rx = [], []
                S.play(random.Random(4_400 + i).random, M, [0] * (len(m.players) * S.NS), rec, rx)
                recs.append((rec, [rt for rt, _a in rx]))
            out.append(recs)
    finally:
        S.PLAIN_STOP = keep
    if any(rt < 0 for recs in out for _rec, rts in recs for rt in rts):
        return                                    # a receiver off the chart threw a plain catch in: nothing to hold
    assert out[0] == out[1], "every catch on a charted route plays the same with or without the plain stop"


def test_college_keeps_its_game_to_the_bit():
    T = importlib.import_module("test_sim_game")
    inp = dict(T._inputs(spread=-3.0, total=55.5), league="cfb")
    keep = S.PLAIN_STOP
    out = []
    try:
        for v in (keep, None):
            S.PLAIN_STOP = v
            m = S.Match(inp)
            M = m.pack()
            recs = []
            for i in range(40):
                rec = []
                S.play(random.Random(9_600 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                recs.append(rec)
            out.append(recs)
    finally:
        S.PLAIN_STOP = keep
    assert out[0] == out[1], "college plays the same games with or without the NFL's plain stop"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 26 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 22


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
