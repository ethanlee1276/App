"""The NFL sims go for it on fourth down by the score as the league does, and the side behind keeps the ball as the
league's does (engine/simgame GO_SCORE, GO_FLOOR, LEAD_BOX, LEAD_SHELL).

The sim audit's 2b (docs/SIM_DATA_AUDIT.md): the sims' winners held the ball too long, a side's snaps running with its
final margin +0.28 against the league's +0.10 (2024-26). Drive by drive (7 December 2026) the gap was the side behind:
in the second half the league's side behind by 9 or more runs 6.46 snaps a drive and scores a touchdown on 25.6% of
them, the sims' 5.82 and 20.5%, at the same yards a snap. The league's fourth-down calls lean on the score (behind by
17 or more it goes for it 2.7 times the table's chance in the third quarter and 4.4 in the fourth, ahead by 9 or more
0.73 and 0.54), the sims' barely (1.3-2.1 and 0.93-0.98). What is held here:
  * GO_SCORE shifts the table's log-odds by the time (the first half, the third quarter, the fourth before its last
    five minutes) and the offence's lead, never rising with the lead, behind far more and ahead less;
  * on the suite's match the sims' calls lean as the league's: behind by 9 or more in the second half well above the
    table's chance, ahead by 9 or more well below, level in the first half about the table's;
  * college keeps its own calls, to the bit;
  * the side behind keeps the ball: snaps and the final margin run together far less than the sims' old +0.28, and a
    side behind by 9 or more in the second half runs about six snaps a drive;
  * from the third quarter a side behind by 9 or more throws against the soft shell (LEAD_SHELL), the NFL's only;
    the box against a lead (LEAD_BOX) is measured and off (it narrowed the margins past the league's);
  * the engine says it plays differently (VERSION 21), so every kept NFL game is played again;
  * fourth and long in its own half (8 December 2026, VERSION 27): one shift for every cell of a time and a lead sent
    a side down 9 or more in the fourth for it on fourth and 8 or more inside its own 25 in a quarter of the sims'
    games, the league's 1 in 58; inside its own 25 such a call takes none of the shift (GO_LONG), from its own 26 to
    50 most of it, and the side behind goes for it in the other half as often as the league's.

Run directly: `python3 tests/test_the_nfl_sims_go_for_it_by_the_score.py`
"""
from __future__ import annotations

import importlib
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_RUN: dict = {}


def _cell(ytg: int, dist: int) -> float:
    g = S.GO_TABLE
    c = 0 if dist <= 1 else 1 if dist <= 2 else 2 if dist <= 4 else 3 if dist <= 7 else 4
    if ytg < 30 and S.GO_GOAL:
        return S.GO_GOAL[0 if ytg <= 12 else 1][c]          # the NFL's close in (VERSION 28)
    if ytg <= 40 and S.GO_MID:
        return S.GO_MID[0 if ytg <= 35 else 1][c]           # and from 30 to 40 out (VERSION 29)
    return g[0 if ytg >= 75 else 1 if ytg >= 50 else 2 if ytg >= 41 else 3 if ytg >= 30 else 4][c]


def _games(n: int = 900):
    """The suite's match at spreads of 3 and 9, n games each: (every game's play rows, its margins a side)."""
    if n not in _RUN:
        T = importlib.import_module("test_sim_game")
        out = []
        for spread, total, seed in ((-3.0, 45.5, 0), (-9.0, 44.0, 1)):
            m = S.Match(T._inputs(spread=spread, total=total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
            M = m.pack()
            for i in range(n):
                rec = []
                a, h, *_ = S.play(random.Random(4_400_000 + seed * 100_000 + i).random, M,
                                  [0] * (len(m.players) * S.NS), rec)
                out.append((rec, (a - h, h - a)))
        _RUN[n] = out
    return _RUN[n]


def _lead(r) -> int:
    return (r[12] - r[13]) if r[3] == 1 else (r[13] - r[12])


def test_the_calls_shift_by_time_and_score():
    g = S.GO_SCORE
    assert len(g) == 3 and all(len(row) == 7 for row in g)
    for row in g:
        assert all(a >= b for a, b in zip(row, row[1:])), ("never rising with the lead", row)
        assert row[0] > 0.0 > row[-1], row
    assert g[2][0] > g[1][0] > g[0][0] and g[2][0] >= 3.0, "the further behind late, the more it goes"
    assert g[2][-1] < g[0][-1] < 0.0, "ahead late, less than ahead early"
    assert 0.0 < S.GO_FLOOR < 0.01
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "if cfb or q >= 5 or not GO_SCORE:" in src, "college and overtime keep their calls"
    assert "pg = pg / (pg + (1.0 - pg) * exp(-sh)) if pg < 1.0 else pg" in src


def test_the_sims_calls_lean_as_the_leagues():
    acc = defaultdict(lambda: [0.0, 0.0])                    # goes, the table's chance summed
    for rec, _mg in _games():
        for r in rec:
            if r[4] != 4 or r[7] not in SNAPS + (S.PUNT, S.FIELD_GOAL) or r[0] > 4 or (r[0] == 4 and r[1] <= 300):
                continue
            lead = _lead(r)
            half = 1 if r[0] <= 2 else 2
            band = "behind 9+" if lead <= -9 else "ahead 9+" if lead >= 9 else "level" if lead == 0 else None
            if band is None:
                continue
            x = acc[(half, band)]
            x[0] += r[7] in SNAPS
            x[1] += _cell(100 - r[6], r[5])
    ratio = {k: v[0] / v[1] for k, v in acc.items() if v[1] >= 15}
    # the league's: behind by 9 or more 1.5-4.4 in the second half, ahead by 9 or more 0.54-0.73, level early 0.94
    assert ratio[(2, "behind 9+")] >= 1.8, ratio
    assert ratio[(2, "ahead 9+")] <= 0.85, ratio
    assert 0.75 <= ratio[(1, "level")] <= 1.25, ratio
    assert ratio[(2, "behind 9+")] > 2.0 * ratio[(2, "ahead 9+")], ratio



def test_fourth_and_long_in_its_own_half_takes_its_share_of_the_shift():
    assert S.GO_LONG == (0.79, 0.0)
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert ("if sh > 0.0 and dist >= 8 and ytg >= 50:\n                        sh *= GO_LONG[1 if ytg >= 75 else 0]"
            in src), "a positive shift only, fourth and 8 or more, the side's own half"
    assert S.VERSION >= 27 and S.league_version("cfb") == 22, "the NFL's games played again, college's kept"

    def chance(ytg, dist, q, diff):
        pg = _cell(ytg, dist)
        sh = S.GO_SCORE[0 if q <= 2 else 1 if q == 3 else 2][
            0 if diff <= -17 else 1 if diff <= -9 else 2 if diff <= -4 else 3 if diff < 0 else
            4 if diff == 0 else 5 if diff <= 8 else 6]
        if sh > 0.0 and dist >= 8 and ytg >= 50:
            sh *= S.GO_LONG[1 if ytg >= 75 else 0]
        pg = max(pg, S.GO_FLOOR)
        return pg / (pg + (1.0 - pg) * math.exp(-sh))
    # inside its own 25 the table's own chance, however far behind (the league's 3 of 304)
    assert chance(80, 10, 4, -20) <= 0.011 and chance(80, 10, 3, -10) <= 0.011
    # from its own 26 to 50, down 17 or more in the fourth, often (the league's own half 12 of 65 down 17 or more)
    assert 0.2 < chance(60, 10, 4, -20) < 0.45
    # ahead, the shift is the table's own (no share taken off a negative shift)
    assert chance(60, 10, 4, 10) < _cell(60, 10)


def test_the_sims_punt_fourth_and_long_from_their_own_end():
    own, plus = [0, 0], [0, 0]
    for rec, _mg in _games():
        for r in rec:
            if r[4] != 4 or r[7] not in SNAPS + (S.PUNT, S.FIELD_GOAL) or r[0] not in (3, 4):
                continue
            if r[0] == 4 and r[1] <= 300 or _lead(r) > -9:
                continue
            ytg, dist = 100 - r[6], r[5]
            if ytg >= 75 and dist >= 8:
                own[0] += r[7] in SNAPS
                own[1] += 1
            elif ytg < 50 and 2 <= dist <= 7:
                plus[0] += r[7] in SNAPS
                plus[1] += 1
    # the league's (2024-26, the second half before the last five minutes, down 9 or more): inside its own 25 on
    # fourth and 8 or more 2 of 132 (the sims' old 69 of 469); in the other half on fourth and 2 to 7 about 7 in 10
    assert own[1] >= 40 and own[0] / own[1] <= 0.05, own
    assert plus[1] >= 60 and plus[0] / plus[1] >= 0.5, plus

def test_college_calls_as_before():
    T = importlib.import_module("test_sim_game")
    m = S.Match(dict(T._inputs(spread=-3.0, total=55.5), league="cfb"))
    S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=1, trials=200)
    M = m.pack()
    keep = S.GO_SCORE
    try:
        rows = []
        for setting in (keep, ()):
            S.GO_SCORE = setting
            got = []
            for seed in range(4):
                st = [0] * (len(m.players) * S.NS)
                got.append((S.play(random.Random(seed).random, M, st), st))
            rows.append(got)
    finally:
        S.GO_SCORE = keep
    assert rows[0] == rows[1]


def test_the_side_behind_keeps_the_ball():
    snaps, margins = [], []
    behind = [0, 0]                                         # drives, snaps: a side behind by 9+ at its drive's start
    for rec, mg in _games():
        n = [0, 0]
        cur = None
        for r in rec:
            if r[7] not in SNAPS:
                continue
            o = r[3]
            n[o] += 1
            if cur is None or cur[0] != o:
                cur = [o, r[0] >= 3 and _lead(r) <= -9]
                behind[0] += cur[1]
            behind[1] += cur[1]
        for o in (0, 1):
            snaps.append(n[o])
            margins.append(mg[o])
    mx, my = statistics.fmean(snaps), statistics.fmean(margins)
    cov = sum((a - mx) * (b - my) for a, b in zip(snaps, margins)) / len(snaps)
    corr = cov / (statistics.pstdev(snaps) * statistics.pstdev(margins))
    # the league's +0.10; the sims' +0.28 before (+0.26-0.29 at these spreads); 3,600 sides, a noise of 0.02
    assert corr < 0.21, corr
    per = behind[1] / max(1, behind[0])
    assert per >= 5.95, ("the league's 6.46 snaps a drive, the sims' 5.82 before", per)
    assert not math.isnan(corr)


def test_the_second_halfs_shell_and_the_box_kept_off():
    assert S.LEAD_BOX is None, "measured and off: it narrowed the margins past the league's"
    assert S.LEAD_SHELL and S.LEAD_SHELL[0] == 9 and 0.85 <= S.LEAD_SHELL[1] < 1.0
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "elif LEAD_BOX and not cfb and q >= 3 and diff >= LEAD_BOX[0]:" in src
    assert "if LEAD_SHELL and not cfb and q >= 3 and diff <= -LEAD_SHELL[0] and ytg > 20:" in src


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 21 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 22


if __name__ == "__main__":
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
