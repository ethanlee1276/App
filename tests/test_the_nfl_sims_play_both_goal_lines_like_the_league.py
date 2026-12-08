"""The NFL sims play both goal lines as the league does: close in, a fourth and one or two is gone for as often as the
league goes (engine/simgame GO_GOAL); in its own end, an offence throws less, its passer is seldom sacked and a sacked
passer goes down short of his own goal line as the league's do (OWN_END).

8 December 2026 (Ethan: "keep workin on the sims and game reports"). Against the 2024-26 regular seasons, weighted to
the suite's four prices, the sims tried 0.53 field goals a team-game from 12 yards out or closer (the league's 0.39),
0.097 of them from 1-4 out outside each half's last two minutes (0.058), and scored 2.45 touchdowns (2.55): inside the
12 they went for it on fourth and one 87% of the time and on fourth and two or three 41% (the league's 95% and 51%).
GO_TABLE's last row read every fourth down under 30 yards out alike; GO_GOAL splits it at the 12, each cell fitted so
that with GO_SCORE's shift for each of the league's own fourth downs its goes come out as they were. And the sims gave
up 0.042 safeties a team-game (the league's 0.024): from the own 1-4 they threw 59% of their snaps (the league's 45%,
2021-26) and were sacked on 7.8% of their dropbacks (1.6%), from the own 5-10 60% and 6.1% (53%, 4.6%), and every sack
that ran past the line was a safety, 47% of the sacks from the 5-10 (the league's 17%). What is held here:
  * GO_GOAL's two rows fall with the distance, the row inside the 12 goes more on a yard or two than the row from 13
    to 29, and the engine reads them for the NFL only (college keeps GO_TABLE's row, its games to the bit);
  * on the field (the suite's match at spreads of 3 and 9, outside each half's last two minutes): inside the 12 a
    fourth and one is gone for about as often as the league's 95% and a fourth and two or three about its 51%;
  * from the own 10 or deeper an offence throws, is sacked and is sacked for a safety about as often as the league's,
    and its safeties a team-game come down to about the league's;
  * from 30 to 40 out the league kicks from the 31-35 and goes from the 36-40 (GO_MID, VERSION 29), and the sims' calls
    there are now about its own;
  * the engine says it plays differently (the NFL's VERSIONs 28 and 29), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_play_both_goal_lines_like_the_league.py`
"""
from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_RUN: dict = {}


def _games(n: int = 1500) -> list:
    """The suite's match at spreads of 3 and 9, n games each: every game's play rows."""
    if n not in _RUN:
        T = importlib.import_module("test_sim_game")
        out = []
        for spread, total, seed in ((-3.0, 45.5, 0), (-9.0, 44.0, 1)):
            m = S.Match(T._inputs(spread=spread, total=total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
            M = m.pack()
            for i in range(n):
                rec = []
                S.play(random.Random(6_600_000 + seed * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                out.append(rec)
        _RUN[n] = out
    return _RUN[n]


def _late(r) -> bool:
    return (r[0] in (2, 4) and r[1] <= 120) or (r[0] == 4 and r[1] <= 300) or r[0] > 4


def test_the_goal_rows_fall_with_the_distance_and_are_the_nfls_alone():
    inside, near = S.GO_GOAL
    assert len(inside) == len(near) == 5
    assert all(a >= b for a, b in zip(inside, inside[1:])) and all(a >= b for a, b in zip(near, near[1:]))
    assert inside[0] > near[0] and inside[1] > near[1], "closer in, a yard or two is gone for more"
    assert 0.9 <= inside[0] <= 0.98 and 0.55 <= inside[1] <= 0.75, inside
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "if ytg < 30 and GO_GOAL and not cfb and q <= 4:" in src, "regulation only: overtime keeps the table"
    assert len(S.GO_TABLE) == 5 and S.GO_TABLE[4] == (0.90, 0.52, 0.23, 0.03, 0.01), "college's row as it was"


def test_close_in_a_fourth_and_one_or_two_is_gone_for_as_the_leagues():
    acc = {"1": [0, 0], "2-3": [0, 0]}
    for rec in _games():
        for r in rec:
            if r[4] != 4 or 100 - r[6] > 12 or _late(r) or r[7] not in SNAPS + (S.FIELD_GOAL, S.PUNT):
                continue
            b = "1" if r[5] <= 1 else "2-3" if r[5] <= 3 else None
            if b:
                acc[b][0] += 1
                acc[b][1] += r[7] in SNAPS
    (n1, g1), (n2, g2) = acc["1"], acc["2-3"]
    assert n1 >= 150 and n2 >= 200, acc
    # the league's 94.6% of 166 and 50.6% of 176 (2024-26, outside each half's last two minutes); VERSION 27's 87% and
    # 41% on 6,000 games of the suite's match
    assert g1 / n1 >= 0.885, (g1, n1)
    assert 0.42 <= g2 / n2 <= 0.62, (g2, n2)


def test_from_30_to_40_out_the_kick_and_the_go_are_the_leagues():
    """GO_MID (VERSION 29): the league kicks from the 31-35 and goes from the 36-40 far more on three to seven to go;
    the sims' one row for both kicked from the 36-40 56% of the time and went 28% (the league's 48% and 38%)."""
    near, far = S.GO_MID
    assert len(near) == len(far) == 5 and far[2] > near[2] and far[3] > near[3], "farther out, more goes on 3-7"
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "elif ytg <= 40 and GO_MID and not cfb and q <= 4:" in src
    acc = {"31-35": [0, 0, 0], "36-40": [0, 0, 0]}          # calls, kicks, goes
    for rec in _games():
        for r in rec:
            if r[4] != 4 or _late(r) or r[7] not in SNAPS + (S.FIELD_GOAL, S.PUNT):
                continue
            y = 100 - r[6]
            b = "31-35" if 31 <= y <= 35 else "36-40" if 36 <= y <= 40 else None
            if b:
                a = acc[b]
                a[0] += 1
                a[1] += r[7] == S.FIELD_GOAL
                a[2] += r[7] in SNAPS
    (n1, k1, g1), (n2, k2, g2) = acc["31-35"], acc["36-40"]
    assert n1 >= 300 and n2 >= 300, acc
    # the league's (2024-26, outside each half's last two minutes): from the 31-35 74% kicked and 26% gone for; from the
    # 36-40 48% and 38%. VERSION 28's 70% and 30%, 56% and 28%
    assert 0.66 <= k1 / n1 <= 0.82 and 0.18 <= g1 / n1 <= 0.33, acc
    assert 0.42 <= k2 / n2 <= 0.555 and 0.3 <= g2 / n2 <= 0.45, acc


def test_in_its_own_end_an_offence_throws_and_is_sacked_as_the_leagues():
    acc = {"1-4": [0, 0, 0, 0], "5-10": [0, 0, 0, 0]}          # snaps, dropbacks, sacks, sacks for a safety
    for rec in _games():
        for r in rec:
            if r[7] not in SNAPS or (r[0] in (2, 4) and r[1] <= 120):
                continue
            yl = r[6]
            b = "1-4" if yl <= 4 else "5-10" if yl <= 10 else None
            if b is None:
                continue
            a = acc[b]
            a[0] += 1
            if r[7] != S.RUN or r[11] & S.F_SCRAMBLE:
                a[1] += 1
                if r[7] == S.SACKED:
                    a[2] += 1
                    a[3] += bool(r[11] & S.F_SAFETY)
    s1, s2 = acc["1-4"], acc["5-10"]
    assert s1[0] >= 500 and s2[0] >= 2000, acc
    # the league's (2021-26): from the own 1-4 45% thrown, 1.6% of dropbacks sacked; from the 5-10 53%, 4.6%, and 17%
    # of those sacks a safety. VERSION 27's: 59% and 7.8%; 60%, 6.1% and 47%
    assert 0.38 <= s1[1] / s1[0] <= 0.52, s1
    assert 0.46 <= s2[1] / s2[0] <= 0.60, s2
    assert s1[2] / s1[1] <= 0.035, s1
    assert 0.035 <= s2[2] / s2[1] <= 0.058, s2
    assert s2[3] / max(1, s2[2]) <= 0.3, s2


def test_safeties_come_down_to_the_leagues():
    saf = sum(1 for rec in _games() for r in rec if r[11] & S.F_SAFETY)
    per = saf / (2 * len(_games()))
    # the league's 0.024 a team-game (2024-26, a sixth of them holding in the end zone, which the sims do not call);
    # VERSION 27's 0.042
    assert 0.010 <= per <= 0.03, per


def test_college_keeps_both_goal_lines_to_the_bit():
    T = importlib.import_module("test_sim_game")
    inp = dict(T._inputs(spread=-3.0, total=55.5), league="cfb")
    keep = S.GO_GOAL, S.OWN_END, S.GO_MID
    out = []
    try:
        for v in (keep, (None, None, None)):
            S.GO_GOAL, S.OWN_END, S.GO_MID = v
            m = S.Match(inp)
            M = m.pack()
            recs = []
            for i in range(40):
                rec = []
                S.play(random.Random(9_700 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                recs.append(rec)
            out.append(recs)
    finally:
        S.GO_GOAL, S.OWN_END, S.GO_MID = keep
    assert out[0] == out[1], "college plays the same games with or without the NFL's goal lines"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 29 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 22


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
