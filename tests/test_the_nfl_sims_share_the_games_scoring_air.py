"""The NFL sims' offences each have a day of their own and share the game's scoring air as the league's do, so a
side's points, the total and the margin spread about the market as the league's spread about the close
(engine/simgame ENV_SD and DAY_SD).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
The league's games land 13.08 points (standard deviation) from their closing total and 12.54 from their closing
spread (2021-26 regular seasons, nflverse, 1,538 games): a side's points spread 9.06 about the market and the two
sides' run together +0.04 (their yards a play +0.13 against their own seasons). The sims' sides spread 8.8 and ran
together +0.02 (yards a play +0.09), so the total spread 12.6 and the margin 12.3: each game had its pace and each
side its plan, but no offence had a day of its own and nothing was both offences' alike (the officials, the field,
the forecast's misses, both defences' form). What is held here:
  * the air is drawn once a game for both offences and each offence's day for it alone, and both act as its
    efficiency does (the catch's odds and yards, the run's, the sack and the pick), college's game untouched (it
    draws its own since: tests/test_college_football_sims_draw_their_own_air_and_day);
  * on the field (the suite's match at spreads of 1.5, 3, 6 and 9, its means landed on the price) a side's points,
    the two sides' tie, their yards a play's, the total and the margin are the league's about the close (the air
    alone, at 0.045, tied the sides +0.09 and spread the total 13.4);
  * a calibration of several rounds in one call (the tests' own) reads its slope only off a step it can measure, the
    run's own rounds untouched;
  * college keeps its own game, to the bit;
  * the engine says it plays differently (VERSION 17), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_share_the_games_scoring_air.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

_RUN: dict = {}
#: the suite's match: spread, total and seed
PRICES = ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3))
TOTALS = {spread: total for spread, total, _seed in PRICES}


def _games(n: int = 5000) -> dict:
    """{spread: [(away points, home points, away yards a play, home yards a play)]}: the suite's match at four prices,
    calibrated, then its means landed on the price (the calibration's 400-game rounds miss by a point or so either
    way, and a side's spread moves with its mean), n games each; yards a play over regulation's snaps."""
    if "g" not in _RUN:
        import importlib
        T = importlib.import_module("test_sim_game")
        snaps, gains = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED), (S.RUN, S.PASS, S.SACKED)
        out = {}
        for spread, total, seed in PRICES:
            m = S.Match(T._inputs(spread=spread, total=total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
            for land in (1, 2, 0):
                M = m.pack()
                rows = []
                for i in range(1500 if land else n):
                    rec = []
                    a, h, *_ = S.play(random.Random(land * 1_000_000 + 5_000_000 + seed * 100_000 + i).random,
                                      M, [0] * (len(m.players) * S.NS), rec)
                    yd, sn = [0, 0], [0, 0]
                    for r in rec:
                        if r[7] in snaps and r[0] <= 4:
                            sn[r[3]] += 1
                            if r[7] in gains:
                                yd[r[3]] += r[8]
                    rows.append((a, h, yd[0] / max(1, sn[0]), yd[1] / max(1, sn[1])))
                if land:
                    for o in (0, 1):
                        m.eff[o] *= (m.target[o] / statistics.fmean(r[o] for r in rows)) ** (1 / 2.6)
            out[spread] = rows
        _RUN["g"] = out
    return _RUN["g"]


def _tie(xs, ys) -> float:
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sx, sy = statistics.pstdev(xs), statistics.pstdev(ys)
    return statistics.fmean((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def test_the_air_is_shared_each_day_its_own_and_both_act_as_efficiency_does():
    assert 0.015 <= S.ENV_SD <= 0.035 and 0.025 <= S.DAY_SD <= 0.045
    src = (ROOT / "engine" / "simgame.py").read_text()
    # the NFL's own (college draws its own since: tests/test_college_football_sims_draw_their_own_air_and_day)
    assert "env_sd, day_sd = (CFB_ENV_SD, CFB_DAY_SD) if cfb else (ENV_SD, DAY_SD)" in src
    assert "env = exp(env_sd * (rand() + rand() + rand() - 1.5) * 2.0) if env_sd else 1.0" in src
    assert "env = ((env * exp(day_sd * (rand() + rand() + rand() - 1.5) * 2.0),\n" in src
    for part in ("sk = sack[o] / env_s[o]", "intr[o] / env_c[o]", "rte[4] * rte[8] ** zq) / env_c[o]",
                 "rypc[o][ix] * env[o]", "rte[2] * env[o] + rte[3] * zq", "rte[5] * env[o] * (al - 1.0)",
                 "ubrk[o][ix] * env_b[o], uypr[o][ix] * env[o]"):
        assert part in src, part


def test_a_side_the_total_and_the_margin_spread_as_the_leagues_about_the_close():
    g = _games()
    side, tie, ypp, tot, mar, miss = [], [], [], [], [], []
    for spread, rows in g.items():
        A, H = [r[0] for r in rows], [r[1] for r in rows]
        side.append((statistics.pstdev(A) + statistics.pstdev(H)) / 2)
        tie.append(_tie(A, H))
        ypp.append(_tie([r[2] for r in rows], [r[3] for r in rows]))
        tot.append(statistics.pstdev([a + h for a, h in zip(A, H)]))
        mar.append(statistics.pstdev([h - a for a, h in zip(A, H)]))
        miss.append(statistics.fmean(A) + statistics.fmean(H) - TOTALS[spread])
    f = statistics.fmean
    assert abs(f(miss)) <= 0.5, miss                  # landed on the price
    # these 20,000 games: 9.04, +0.025, +0.125, 12.94 and 12.62 (with neither 8.78, +0.017, +0.095, 12.52 and 12.32;
    # with the air alone at 0.045 9.05, +0.098, +0.224, 13.41 and 12.16); the audit's 24,000: 9.07, +0.035, +0.121,
    # 13.06 and 12.61. A two sides' tie on 5,000 games is +-0.02, so it is held only from the air alone's
    assert 8.9 <= f(side) <= 9.3, side                # the league's 9.06
    assert -0.01 <= f(tie) <= 0.07, tie               # +0.04
    assert 0.10 <= f(ypp) <= 0.17, ypp                # +0.13
    assert 12.7 <= f(tot) <= 13.3, tot                # 13.08
    # the margin on these 20,000 games is +-0.06: at VERSION 30 (the try for two's chart) 12.39 here, and on 72,000
    # games on two seed blocks 12.43 and 12.52 (12.50 and 12.49 before it)
    assert 12.3 <= f(mar) <= 12.9, mar                # 12.54


def test_a_calibration_reads_its_slope_only_off_a_step_it_can_measure():
    # off a small step the slope is the rounds' noise (-49 to 87 on 1,500 games a round, 3 December), and clamped to
    # 1.2 or 6.0 the last step overshot: a test's three rounds of 300 landed its total 1.9 points short
    assert 0.01 <= S.CAL_SECANT_STEP <= 0.05 and S.CAL_SECANT_RANGE == (1.6, 4.0)
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "if prev[o] is not None and abs(le - prev[o][0]) >= CAL_SECANT_STEP:" in src
    assert "slope = _clamp((lg - prev[o][1]) / (le - prev[o][0]), *CAL_SECANT_RANGE)" in src
    # the run plays each round as its own call, so its rounds take the fixed slope as before
    assert "notes += calibrate(match, base, rounds=1, trials=max(100, int(cal_trials * part)), first=rnd)" in src


def test_college_keeps_its_game_to_the_bit():
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    keep = S.ENV_SD, S.DAY_SD
    out = {}
    try:
        for league in ("cfb", "nfl"):
            out[league] = []
            for v in ((0.0, 0.0), (0.2, 0.2)):
                S.ENV_SD, S.DAY_SD = v
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(8):
                    rec = []
                    S.play(random.Random(8_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
    finally:
        S.ENV_SD, S.DAY_SD = keep
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's air and days"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's move with them"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 17


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
