"""The NFL sims take the league's time between snaps, so a side fits the league's snaps and drives into its game
(engine/simgame RUN_S, RUN_S_SPREAD, SACK_S, SACK_S_SPREAD; 7 December 2026, the audit's 2b, and Ethan of the sims:
"fix that and any other issues with the sims").

Out of the late windows the league's next snap comes 37.4 seconds after an in-bounds run, as after a catch, and 39.8
after a sack (2024-26 regular seasons, nflverse). The sims' runs took a second less than their catches and their sacks
no longer (36.9, 37.5, 37.0), so a snap came 30.4 seconds after the one before it where the league's comes 31.1, and a
side fitted 61.8 snaps and 10.9 drives into its game (the league's 60.5 and 10.3), its offence calibrated to fewer
points a drive. What is held here:
  * an NFL run takes 4-8 seconds and a sack 7-10 (the runoff between snaps as it was); college keeps its clock to the
    bit;
  * on the suite's games the gap after a run, a catch and a sack is the league's, and a side runs fewer snaps and
    drives than before (61.2 and 10.8 on the four prices; 61.8 and 10.9 before);
  * every kept NFL game is played again (VERSION 24), college's as they were (22 then, 23 since 22 December).
The finals' key margins stay as they were (12,000 games of the suite's match at four prices, calibrated alike: margins
of three 13.5% against 13.3%, of seven 8.4% against 8.0%). What remains (docs/SIM_DATA_AUDIT.md 2b): a few more
incompletions and fouls than the league's (a snap 30.6 seconds after the one before, the league's 31.1), and drives a
little shorter (5.7 plays against 5.9), so a side has 10.8 drives to the league's 10.3.

Run directly: `python3 tests/test_the_nfl_sims_take_the_leagues_time_between_snaps.py`
"""
from __future__ import annotations

import importlib
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SN = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_RUN: dict = {}


def _measure(n: int = 500) -> dict:
    """The suite's NFL game at two prices, calibrated, read as the league's play-by-play was (scratch clock2): from
    each snap (a run, a throw, a foul, a kneel or a spike) to the same drive's next, out of the late windows (the
    half's last two minutes, the fourth quarter's last five behind), by what the first one was; and the snaps (runs
    and throws) and drives a side."""
    if "m" in _RUN:
        return _RUN["m"]
    T = importlib.import_module("test_sim_game")
    snap_kinds = SN + (S.PENALTY, S.KNEEL, S.SPIKE)
    gaps, snaps, drives, sides = defaultdict(list), 0, 0, 0
    for k, (spread, total) in enumerate(((-3.0, 45.5), (-7.0, 44.5))):
        m = S.Match(T._inputs(spread=spread, total=total))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
        M = m.pack()
        for i in range(n):
            rec = []
            S.play(random.Random(4_400_000 + k * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            sides += 2
            prev, last_o, ended = None, -1, True
            for r in rec:
                q, kind, fl = r[0], r[7], r[11]
                if q > 4:
                    break
                if kind in (S.MARK, S.TIMEOUT):
                    if kind == S.MARK and r[8] == S.M_HALF:
                        prev, ended = None, True
                    continue
                if kind not in snap_kinds:
                    prev, ended = None, True
                    continue
                if kind in SN:
                    snaps += 1
                    if last_o != r[3] or ended:
                        drives += 1
                    last_o = r[3]
                if prev is not None and prev[3] == r[3]:
                    lead = (prev[12] - prev[13]) if prev[3] == 1 else (prev[13] - prev[12])
                    late = (prev[0] in (2, 4) and prev[1] <= 120) or (prev[0] == 4 and prev[1] <= 300 and lead < 0)
                    if not late:
                        name = ({S.RUN: "run", S.PASS: "catch", S.SACKED: "sack"}.get(prev[7], "other")
                                if not prev[11] & S.F_OOB else "out of bounds")
                        gaps[name].append((4 - prev[0]) * 900 + prev[1] - ((4 - q) * 900 + r[1]))
                ended = bool(kind == S.INTERCEPTED or fl & (S.F_TURN | S.F_DOWNS | S.F_TD | S.F_SAFETY))
                prev = None if ended else r
    every = [g for v in gaps.values() for g in v]
    _RUN["m"] = {"gaps": {k: statistics.fmean(v) for k, v in gaps.items()}, "mean": statistics.fmean(every),
                 "snaps": snaps / sides, "drives": drives / sides}
    return _RUN["m"]


def test_a_run_and_a_sack_take_their_own_seconds_and_college_keeps_its_clock():
    assert (S.RUN_S, S.RUN_S_SPREAD, S.SACK_S, S.SACK_S_SPREAD, S.RUNOFF) == (4, 5, 7, 4, 27.0)
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert "clock -= (4 + int(4 * rand())) if cfb else (RUN_S + int(RUN_S_SPREAD * rand()))" in src
    assert "clock -= (5 + int(3 * rand())) if cfb else (SACK_S + int(SACK_S_SPREAD * rand()))" in src
    # college plays the same games whatever the NFL's run and sack take
    T = importlib.import_module("test_sim_game")
    inp = dict(T._inputs(spread=-3.0, total=55.5), league="cfb")
    keep = (S.RUN_S, S.RUN_S_SPREAD, S.SACK_S, S.SACK_S_SPREAD)
    out = []
    for moved in (False, True):
        if moved:
            S.RUN_S, S.RUN_S_SPREAD, S.SACK_S, S.SACK_S_SPREAD = 20, 9, 30, 9
        try:
            m = S.Match(inp)
            M = m.pack()
            games = []
            for i in range(6):
                rec = []
                S.play(random.Random(8_100 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                games.append(rec)
            out.append(games)
        finally:
            S.RUN_S, S.RUN_S_SPREAD, S.SACK_S, S.SACK_S_SPREAD = keep
    assert out[0] == out[1], "college keeps its clock to the bit"


def test_the_gaps_are_the_leagues_and_a_side_runs_its_snaps():
    r = _measure()
    g = r["gaps"]
    # on these two prices (the sims before: a run 36.9, a catch 37.5, a sack 36.9, a snap 30.4, 61.6 snaps and 10.9
    # drives a side)
    assert abs(g["run"] - 37.4) < 0.6, g                     # the league's 37.4
    assert abs(g["catch"] - 37.4) < 0.6, g                   # 37.4
    assert abs(g["run"] - g["catch"]) < 0.4, g               # a run takes as long as a catch, as the league's do
    assert abs(g["sack"] - 39.8) < 1.5, g                    # 39.8
    assert abs(r["mean"] - 31.1) < 0.6, r                    # a snap 31.1 seconds after the one before
    assert 59.5 <= r["snaps"] <= 61.4, r                     # the league's 60.5
    assert r["drives"] <= 10.86, r                           # the league's 10.3


def test_every_kept_nfl_game_is_played_again_and_colleges_are_not():
    assert S.VERSION >= 24 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 23
    import simgame_build as B
    assert B.engine_version("nfl") == S.VERSION and B.engine_version("cfb") == 23


if __name__ == "__main__":
    random.seed(0)
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
