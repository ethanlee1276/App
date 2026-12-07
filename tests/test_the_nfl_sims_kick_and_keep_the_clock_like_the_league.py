"""The NFL sims kick and keep the clock as the league does: a field goal's chance by its length is the league's own
curve, a long kick is tried or punted as the league's are, the first half's last two minutes are timed as the league
times them, a play goes out of bounds as often as the league's, and the clock between snaps after a foul, an
incompletion or a play out of bounds is the league's (engine/simgame FG_A, FG_B, FG_C, KICK_RANGE, HALF_TO_OFF,
HALF_TO_DEF, HALF_TO_LAG, OOB_CATCH, OOB_RUN, PEN_RO, PEN_RO_SPREAD, OOB_RO_CUT, INC_S, RUNOFF).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
The league's field goals (2021-26 regular seasons, 6,101 tries) are made 94% of the time from 30-39 yards, 81% from
40-49, 73% from 50-54 and 63% from 55 or more, 85% in all; the sims' straight curve made 95%, 87%, 77% and 69%, 90%
in all, and the sims never tried one from past 55 out of the game's last seconds, where the league's kick from 56
two times in three and from 58 one in four (10% of its tries come from 55 or more; the sims' 4%). Before the half a
league snap takes 12.8 seconds: after an in-bounds play the side with the ball calls time by the clock and the
timeouts it holds, the other side now and then, a few seconds after the whistle; the sims' side called time after
every in-bounds play from 75 seconds on, the other side never, the clock stopping at the whistle, and their runs
went out of bounds 10-20% of the time (the league's 5-6%), so a snap took 9.4 seconds and the half's last minute held
twice the league's drives. Out of the late windows the league's next snap comes 37.9 seconds after an in-bounds play,
33.9 after one out of bounds, 5.0 after an incompletion and 47.2 across a foul; the sims' 36.9, 37.0, 6.0 and 67.2
(a foul's enforcement took a whole huddle's runoff on top of the one before it), so a side ran 60 snaps to the
league's 61.9 and its offence was calibrated to more yards a play. What is held here:
  * the curve is the league's, the long kick is a chance, the timeouts are a table, out of bounds the league's;
  * on the field each band's field goals are made about as often as the league's, a few come from 55 or more, a
    snap before the half takes about the league's seconds, a timeout comes a few seconds after the whistle, and the
    half's last minute holds about the league's drives; out of the late windows the gap after each kind of play is
    the league's and a side runs the league's snaps;
  * college keeps its kicks and clock, to the bit;
  * the engine says it plays differently (VERSION 16), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_kick_and_keep_the_clock_like_the_league.py`
"""
from __future__ import annotations

import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SN = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED, S.KNEEL, S.SPIKE)
BANDS = ((0, 29), (30, 39), (40, 49), (50, 54), (55, 99))
_RUN: dict = {}


def _p(d: int) -> float:
    return 1.0 / (1.0 + math.exp(-(S.FG_A - S.FG_B * d + S.FG_C * d * d)))


def _measure(n: int = 3000) -> dict:
    """The suite's match at spreads of 1.5, 3, 6 and 9, calibrated, n games each: field goals by length, the half's
    last two minutes' snaps and drives, and out of bounds."""
    if "m" in _RUN:
        return _RUN["m"]
    import importlib
    T = importlib.import_module("test_sim_game")
    out = {"tries": Counter(), "made": Counter(), "gaps": [], "inb": [0, 0], "to_gap": [], "late_drives": 0,
           "sides": 0, "oob": Counter(), "ordinary": {}, "snaps": 0}
    for spread, total, seed in ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3)):
        m = S.Match(T._inputs(spread=spread, total=total))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
        M = m.pack()
        for i in range(n):
            rec = []
            S.play(random.Random(1_300_000 + seed * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            out["sides"] += 2
            prev, timeout, side = None, False, None
            last, between = None, ""
            for r in rec:
                k, f = r[7], r[11]
                # out of the late windows: the gap from a snap to the same side's next by what came between
                if k == S.PENALTY:
                    between = between or "foul"
                elif k == S.TIMEOUT:
                    between = "timeout"
                elif k in SN[:5]:
                    out["snaps"] += 1
                    q, c = r[0], r[1]
                    if last is not None and last[3] == r[3] and last[0] == q and not last[11] & (S.F_TD | S.F_TURN) \
                            and not ((q == 2 and last[1] <= 120) or (q == 4 and last[1] <= 300) or q >= 5):
                        kind = between or ("incomplete" if last[7] == S.INC else "out of bounds" if last[11] & S.F_OOB
                                           else "in bounds")
                        out["ordinary"].setdefault(kind, []).append(last[1] - c)
                    last, between = r, ""
                elif k not in (S.MARK,):
                    last, between = None, ""
                if k == S.FIELD_GOAL:
                    b = next(j for j, (lo, hi) in enumerate(BANDS) if lo <= r[8] <= hi)
                    out["tries"][b] += 1
                    out["made"][b] += bool(f & S.F_GOOD)
                if k in (S.PASS, S.RUN) and not f & (S.F_TD | S.F_TURN | S.F_SCRAMBLE):
                    hurry = (r[0] == 2 and r[1] <= 120) or (r[0] == 4 and r[1] <= 120 and (
                        (r[12] - r[13]) if r[3] == 1 else (r[13] - r[12])) <= 0)
                    key = ("catch" if k == S.PASS else "run", hurry)
                    out["oob"][key + ("n",)] += 1
                    out["oob"][key + ("oob",)] += bool(f & S.F_OOB)
                if r[0] != 2:
                    prev, side = None, None
                    continue
                if k == S.TIMEOUT:
                    timeout = True
                    continue
                if k not in SN:
                    prev = None
                    if k in (S.PUNT, S.FIELD_GOAL):
                        side = None
                    continue
                if r[1] <= 60 and r[3] != side:
                    out["late_drives"] += 1                    # a drive begun in the half's last minute
                side = r[3]
                if prev is not None and prev[3] == r[3] and prev[1] <= 120 and not prev[11] & (S.F_TD | S.F_TURN):
                    gap = prev[1] - r[1]
                    out["gaps"].append(gap)
                    if prev[7] in (S.RUN, S.PASS) and not prev[11] & S.F_OOB:
                        out["inb"][0] += 1
                        out["inb"][1] += timeout
                        if timeout:
                            out["to_gap"].append(gap)
                prev, timeout = r, False
    _RUN["m"] = out
    return out


def test_the_curve_the_long_kick_the_timeouts_and_the_sideline_are_the_leagues():
    assert abs(_p(30) - 0.963) < 0.01 and abs(_p(40) - 0.88) < 0.01 and abs(_p(45) - 0.812) < 0.01
    assert abs(_p(50) - 0.733) < 0.01 and abs(_p(55) - 0.653) < 0.01, "the league's 2021-26 curve"
    assert list(S.KICK_RANGE) == sorted(S.KICK_RANGE, reverse=True) and S.KICK_RANGE[2] > 0.5 > S.KICK_RANGE[3]
    for row in S.HALF_TO_OFF:
        assert row[0] >= row[1] >= row[2] - 0.05, "the other side out of timeouts, the side with the ball calls more"
    assert [r[1] for r in S.HALF_TO_OFF] == sorted(r[1] for r in S.HALF_TO_OFF), "more as the clock runs down"
    assert S.HALF_TO_OFF[0][1] < 0.1 and S.HALF_TO_OFF[3][1] > 0.75 and max(S.HALF_TO_DEF) < 0.35
    assert S.OOB_RUN[0] < 0.07 and S.OOB_RUN[1] < 0.07 and 0.18 < S.OOB_CATCH[0] < S.OOB_CATCH[1] < 0.32
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "fg_a - fg_b * fgd + fg_c * fgd * fgd + ksh[o] + kwind * fgd" in src
    assert "in_range = rand() < KICK_RANGE[fgd - fg_max + 1]" in src
    assert "if not cfb and q == 2 and clock <= 120:" in src


def test_field_goals_by_length_are_the_leagues():
    r = _measure()
    tries, made = r["tries"], r["made"]
    n = sum(tries.values())
    rate = [made[b] / tries[b] for b in range(5)]
    # the league's 97.8-98.3, 93-94, 79-81, 73-74 and 58-63% (the suite's kickers make 86%, the league's 84.5)
    assert rate[1] < 0.955 and 0.79 <= rate[2] <= 0.86 and 0.68 <= rate[3] <= 0.78 and 0.55 <= rate[4] <= 0.72, rate
    assert sum(made.values()) / n <= 0.885, sum(made.values()) / n           # 85% (the old sims' 90%)
    assert tries[4] / n >= 0.05, tries[4] / n                                # 10% from 55 or more (4%)


def test_the_half_s_last_two_minutes_keep_the_league_s_clock():
    r = _measure()
    mean = statistics.fmean(r["gaps"])
    assert 11.5 <= mean <= 13.8, mean                                        # the league's 12.8 (the old sims' 9.4)
    inb, with_to = r["inb"]
    assert 0.38 <= with_to / inb <= 0.6, with_to / inb                       # 47% (67%)
    assert 7.5 <= statistics.fmean(r["to_gap"]) <= 10.5, statistics.fmean(r["to_gap"])    # 8.9 s (6.1)
    assert r["late_drives"] / r["sides"] <= 0.62, r["late_drives"] / r["sides"]          # 0.47 (0.77)


def test_plays_go_out_of_bounds_as_the_leagues_do():
    o = _measure()["oob"]
    share = {k: o[k + ("oob",)] / o[k + ("n",)] for k in (("catch", False), ("catch", True), ("run", False),
                                                          ("run", True))}
    assert 0.18 <= share[("catch", False)] <= 0.25 and 0.23 <= share[("catch", True)] <= 0.33, share
    assert share[("run", False)] <= 0.08 and share[("run", True)] <= 0.08, share         # 5.6% and 4.6% (10, 20%)


def test_out_of_the_late_windows_each_gap_is_the_league_s():
    r = _measure()
    gap = {k: statistics.fmean(v) for k, v in r["ordinary"].items() if len(v) > 300}
    assert abs(gap["in bounds"] - 37.9) < 1.0, gap                           # the league's 37.9 (the old sims' 36.9)
    assert abs(gap["out of bounds"] - 33.9) < 1.5, gap                       # 33.9 (37.0)
    assert abs(gap["incomplete"] - 5.0) < 0.5, gap                           # 5.0 (6.0)
    assert abs(gap["foul"] - 47.2) < 4.0, gap                                # 47.2 (67.2)
    snaps = r["snaps"] / r["sides"]
    # the league's 61.9 as read on 3 December (60.0 then); 60.5 in 2024-26's regulation, which a run's and a sack's
    # own seconds meet (RUN_S, SACK_S: tests/test_the_nfl_sims_take_the_leagues_time_between_snaps)
    assert 59.8 <= snaps <= 63.0, snaps


def test_college_keeps_its_kicks_and_clock_to_the_bit():
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    names = ("FG_A", "FG_B", "FG_C", "KICK_RANGE", "HALF_TO_OFF", "HALF_TO_DEF", "HALF_TO_LAG", "OOB_CATCH", "OOB_RUN",
             "PEN_RO", "PEN_RO_SPREAD", "OOB_RO_CUT", "INC_S", "RUNOFF")
    keep = {k: getattr(S, k) for k in names}
    moved = {"FG_A": 5.0, "FG_B": 0.05, "FG_C": 0.0, "KICK_RANGE": (1.0,) * 6, "HALF_TO_OFF": ((1.0,) * 3,) * 4,
             "HALF_TO_DEF": (1.0,) * 4, "HALF_TO_LAG": (40, 40), "OOB_CATCH": (0.9, 0.9), "OOB_RUN": (0.9, 0.9),
             "PEN_RO": 30, "PEN_RO_SPREAD": 30, "OOB_RO_CUT": 15, "INC_S": 1, "RUNOFF": 20.0}
    out = {}
    for league in ("cfb", "nfl"):
        out[league] = []
        for change in (False, True):
            for k in names:
                setattr(S, k, moved[k] if change else keep[k])
            try:
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(8):
                    rec = []
                    S.play(random.Random(6_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
            finally:
                for k in names:
                    setattr(S, k, keep[k])
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's kicks and clock"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's move with them"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 16


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
