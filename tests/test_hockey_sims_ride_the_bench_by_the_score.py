"""The hockey sims ride the bench by the score: a coach leans on his top lines and pairs through a close third period
and rolls his fourth line once the game is decided (engine/simrink BENCH_CLOSE, BENCH_AHEAD, BENCH_BEHIND,
BENCH_LEADS), so a skater's ice time follows the score as the league's does.

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2023-26 regular seasons' box scores (each skater's ice time against his own over the 10 games either side,
by his line and his club's final margin in skaters' goals) the top line plays 1.02-1.10 of its own in games settled
by a goal or in a shootout and 0.93 in wins by three or more, the fourth line 0.95-0.96 and 1.06. The sims' top line
read 0.99-1.06 and 0.97, their fourth 0.99-1.01 and 1.01: only the extra attacker and overtime's units moved them, and
a skater's ice time moved half as much night to night as the league's. What is held here:
  * a close third period rides the top lines and pairs and sits the fourth; a rout rolls the fourth line, more for the
    side ahead; the bench's time is charged, not owed, so nothing is made up after the score moves on;
  * with the bench's every number at 1 the engine plays the games it played before, to the bit;
  * on the suite's match at three prices, from the same seeds with the bench and without, each line's ice time by the
    final margin takes the league's shape (each line's row less its own mean), the top line's close games against its
    routs and the fourth line's routs against its close games as the league's;
  * the games still win and go over as the market says;
  * the engine says it plays differently (VERSION 3), so every kept hockey game is played again.

Run directly: `python3 tests/test_hockey_sims_ride_the_bench_by_the_score.py`
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simrink as R  # noqa: E402

#: The league's ice time against the skater's own month by his club's final margin (three or more down, two, one,
#: level after a shootout, one up, two, three or more up), forward lines top to fourth, then defence pairs.
LEAGUE = {"F": ((0.983, 1.041, 1.046, 1.097, 1.018, 0.982, 0.933), (0.991, 1.026, 1.024, 1.067, 1.010, 0.987, 0.972),
                (1.009, 0.986, 0.995, 1.023, 0.994, 0.996, 1.022), (1.027, 0.940, 0.945, 0.957, 0.955, 0.972, 1.056)),
          "D": ((0.974, 1.007, 1.028, 1.091, 1.024, 1.002, 0.966), (0.982, 0.985, 1.007, 1.035, 1.022, 1.020, 1.015),
                (1.019, 0.948, 0.956, 0.977, 0.965, 0.985, 1.031))}
PRICES = ((0.52, 6.0), (0.58, 6.0), (0.66, 6.5))
_RUN: dict = {}


def _flat():
    return ((1.0,) * 4, (1.0,) * 3)


def _matches():
    """The suite's match at three prices, each calibrated once at the engine's own settings."""
    if "m" not in _RUN:
        import importlib
        T = importlib.import_module("test_sim_hockey")
        out = []
        for ph, total in PRICES:
            m = R.Match(T._inputs(p_home=ph, total=total))
            R.calibrate(m, R.base_seed("HOM", "AWY", "2026-12-06"), rounds=3, trials=400)
            out.append((m, m.pack()))
        _RUN["m"] = out
    return _RUN["m"]


def _table(bench: bool, n: int = 1500) -> dict:
    """n games at each price from the same seeds, the bench on or flat: each line's ice time against its own
    average by its side's final margin, as LEAGUE reads the league's; and the home wins and overs."""
    key = ("t", bench, n)
    if key not in _RUN:
        keep = (R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND)
        if not bench:
            R.BENCH_CLOSE = R.BENCH_AHEAD = R.BENCH_BEHIND = _flat()
        acc: dict = {}
        wins = overs = games_n = 0
        try:
            for k, (m, M) in enumerate(_matches()):
                sk = [(i, p) for i, p in enumerate(m.players) if p[2] != "G" and "Spare" not in p[0]
                      and ("Forward " in p[0] or "Defence " in p[0])]
                rows = []
                for i in range(n):
                    st = [0] * (len(m.players) * R.NS)
                    a, h, *_ = R.play(random.Random(4_200_000 + k * 100_000 + i).random, M, st)
                    g = [0, 0]
                    for p in range(len(m.players)):
                        g[m.players[p][1]] += st[p * R.NS + R.G]
                    rows.append((g, [st[p * R.NS + R.TOI] for p, _ in sk]))
                    wins += h > a
                    overs += a + h > PRICES[k][1]
                    games_n += 1
                for j, (_p, info) in enumerate(sk):
                    mu = sum(r[1][j] for r in rows) / n
                    pos = "D" if info[2] == "D" else "F"
                    ln = int(info[0].split()[-1][0]) - 1
                    for g, toi in rows:
                        mg = g[info[1]] - g[1 - info[1]]
                        col = 0 if mg <= -3 else 6 if mg >= 3 else mg + 3
                        c = acc.setdefault((pos, ln, col), [0.0, 0])
                        c[0] += toi[j] / mu
                        c[1] += 1
        finally:
            R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND = keep
        _RUN[key] = ({k_: v[0] / v[1] for k_, v in acc.items()}, wins / games_n, overs / games_n)
    return _RUN[key]


def _shape_miss(tab: dict) -> float:
    """The table's miss of the league's shape: each line's row less its own mean, root mean square."""
    sq = n = 0
    for pos, lines in (("F", 4), ("D", 3)):
        for ln in range(lines):
            sv = [tab[(pos, ln, c)] for c in range(7)]
            lv = LEAGUE[pos][ln]
            ms, ml = sum(sv) / 7, sum(lv) / 7
            sq += sum(((a - ms) - (b - ml)) ** 2 for a, b in zip(sv, lv))
            n += 7
    return (sq / n) ** 0.5


def test_a_close_third_rides_the_top_lines_and_a_rout_rolls_the_fourth():
    (cf, cd), (af, ad), (bf, bd) = R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND
    assert cf[0] > cf[1] > 1.0 > cf[2] > cf[3] and cd[0] > 1.0 > cd[2], "close: the top lines up, the fourth down"
    assert af[3] > af[2] > 1.0 > af[1] > af[0] and ad[2] > 1.0 > ad[0], "a rout ahead rolls the fourth line"
    assert bf[3] > 1.0 and bf[0] < 1.0 and bd[2] > 1.0 > bd[0], "a rout behind rolls it too"
    assert af[3] > bf[3] and af[0] < bf[0], "the side ahead rests its top line more than the side chasing"
    assert R.BENCH_LEADS == (-1, 2, 3)
    src = (ROOT / "engine" / "simrink.py").read_text()
    assert "def charge(o, now, f=True, d=True):" in src
    assert src.count("charge(o, now)") == 2 and "charge(o, now, d=False)" in src and "charge(o, now, f=False)" in src
    assert "usedF[o][cf[o]] += now - sF[o]" not in src, "every shift's time goes through the bench"


def test_a_flat_bench_plays_the_games_it_played_before():
    # the bench at 1 everywhere and the bench never entered (no lead makes a state) play the same games to the bit
    m, M = _matches()[1]
    keep = (R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND, R.BENCH_LEADS)
    recs = []
    try:
        for flat in (True, False):
            if flat:
                R.BENCH_CLOSE = R.BENCH_AHEAD = R.BENCH_BEHIND = _flat()
            else:
                R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND = keep[:3]
                R.BENCH_LEADS = (99, -99, 99)
            out = []
            for i in range(120):
                st, rec = [0] * (len(m.players) * R.NS), []
                out.append((R.play(random.Random(4_900_000 + i).random, M, st, rec), st, rec))
            recs.append(out)
    finally:
        R.BENCH_CLOSE, R.BENCH_AHEAD, R.BENCH_BEHIND, R.BENCH_LEADS = keep
    assert recs[0] == recs[1]


def test_ice_time_follows_the_score_as_the_leagues_does():
    on, _w, _o = _table(True)
    off, _w2, _o2 = _table(False)
    miss_on, miss_off = _shape_miss(on), _shape_miss(off)
    # 0.0079 against 0.0219 on 12,000 games a setting (3 December); these 4,500 a setting carry about 0.002 of noise
    assert miss_on <= 0.0125 and miss_off >= 0.016 and miss_on < miss_off - 0.006, (miss_on, miss_off)

    def close(t, pos, ln):
        return (t[(pos, ln, 2)] + t[(pos, ln, 3)] + t[(pos, ln, 4)]) / 3

    top_on, top_off = close(on, "F", 0) - on[("F", 0, 6)], close(off, "F", 0) - off[("F", 0, 6)]
    assert top_on >= 0.08 and top_off <= 0.07, (top_on, top_off)       # the league's 0.12 (1.054 against 0.933)
    four_on, four_off = on[("F", 3, 6)] - close(on, "F", 3), off[("F", 3, 6)] - close(off, "F", 3)
    assert four_on >= 0.06 and four_off <= 0.03, (four_on, four_off)   # the league's 0.10 (1.056 against 0.952)
    pair_on = close(on, "D", 0) - on[("D", 0, 6)]
    assert pair_on >= 0.04, pair_on                                     # the league's 0.08


def test_the_games_still_win_and_go_over_as_the_market_says():
    _t, wins, overs = _table(True)
    # the three prices' home sides win 52, 58 and 66% (58.7% between them); overs of 6, 6 and 6.5 near half
    assert abs(wins - sum(p for p, _ in PRICES) / 3) < 0.04, wins
    assert 0.40 <= overs <= 0.60, overs


def test_every_kept_hockey_game_is_played_again():
    assert R.VERSION == 3


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
