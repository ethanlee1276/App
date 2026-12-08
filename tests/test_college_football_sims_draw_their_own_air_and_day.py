"""The college football sims draw their own scoring air and each offence's own day, as the NFL's do (engine/simgame
CFB_ENV_SD and CFB_DAY_SD), so a side's points, the total and the margin spread about the market as college's do; the
NFL plays as it did, and only college's kept games are played again (league_version).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
College's games drew none of the NFL's air and days (VERSION 17 kept college's game as it was). Without college's
closing lines, its spread about the market is read as the NFL's was found: each season's games fitted by least squares
(each side's attack and defence in points, a home edge, neutral sites none), the misses' spread taken past the fit's
own parameters. So fitted, the NFL's 2021-26 regular seasons miss by 12.20 (margin) and 13.08 (total) where their
closing lines miss by 12.54 and 13.08; college's 2022-25 games between two FBS sides (2,998) miss by 14.08 and 14.97,
so its market's are about 14.5 and 15.0: a side 10.4, the two sides together +0.03. The sims' college games spread a
side 10.14, the total 14.51 and the margin 14.16 (+0.02 together; the suite's match at six prices, 3,000 games each,
landed on the price), with the draws at 0.03 a side 10.32, the total 14.75 and the margin 14.44 (+0.02). What is held:
  * college draws its own air (once a game, both offences) and each offence's own day, both acting as its efficiency
    does, as the NFL's; the NFL's draws are its own;
  * the NFL's games play to the bit whatever college's draws, and college's whatever the NFL's; a league draws no
    number for an air or a day at nothing;
  * on the field (the suite's match as college at three prices, landed on the price, the same games with the draws
    and without) a side's points, the total and the margin spread wider, onto college's about the market, the two
    sides' tie kept;
  * only college's kept games are played again (league_version: college's 19, the NFL's 18).
A college passer's yards a throw do swing more from game to game than the sims' (0.25 of their average against 0.21,
a side throwing more than it runs; the NFL's 0.23 to its sims' 0.22), but a day of the passer's own large enough to
reach it (0.12) spread a side 11.2 and the margin 16.0, so none is drawn (docs/SIM_DATA_AUDIT.md).

Run directly: `python3 tests/test_college_football_sims_draw_their_own_air_and_day.py`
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
#: the suite's match as college: spread, total and seed
PRICES = ((-3.0, 55.5, 0), (-7.5, 52.5, 1), (-13.5, 58.5, 2))
TOTALS = {spread: total for spread, total, _seed in PRICES}


def _inputs(league: str, spread: float = -3.0, total: float = 55.5) -> dict:
    import importlib
    return dict(importlib.import_module("test_sim_game")._inputs(spread=spread, total=total), league=league)


def _with(**kw):
    """Set the engine's air and day constants until the returned undo is called."""
    keep = {k: getattr(S, k) for k in kw}
    for k, v in kw.items():
        setattr(S, k, v)

    def undo():
        for k, v in keep.items():
            setattr(S, k, v)
    return undo


def _recs(league: str, n: int = 10, seed: int = 9_400_000) -> list:
    m = S.Match(_inputs(league))
    M = m.pack()
    out = []
    for i in range(n):
        st, rec = [0] * (len(m.players) * S.NS), []
        out.append((S.play(random.Random(seed + i).random, M, st, rec), st, rec))
    return out


def _games(n: int = 4000) -> dict:
    """{spread: (with the draws, without)}: the suite's match as college at three prices, calibrated with the draws,
    its means landed on the price, then the same n seeds played with college's draws and without; each game's
    (away points, home points)."""
    if "g" not in _RUN:
        out = {}
        for spread, total, seed in PRICES:
            m = S.Match(_inputs("cfb", spread, total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
            for land in (1, 2):
                M = m.pack()
                rows = [S.play(random.Random(land * 1_000_000 + 6_000_000 + seed * 100_000 + i).random, M,
                               [0] * (len(m.players) * S.NS))[:2] for i in range(1500)]
                for o in (0, 1):
                    m.eff[o] *= (m.target[o] / statistics.fmean(r[o] for r in rows)) ** (1 / 2.6)
            M = m.pack()
            pair = []
            for on in (True, False):
                undo = _with(CFB_ENV_SD=S.CFB_ENV_SD if on else 0.0, CFB_DAY_SD=S.CFB_DAY_SD if on else 0.0)
                try:
                    pair.append([S.play(random.Random(6_500_000 + seed * 100_000 + i).random, M,
                                        [0] * (len(m.players) * S.NS))[:2] for i in range(n)])
                finally:
                    undo()
            out[spread] = tuple(pair)
        _RUN["g"] = out
    return _RUN["g"]


def _corr(xs, ys) -> float:
    """Pearson's r. statistics.correlation is 3.10's, and the suite runs on 3.9 too (.github/workflows/tests.yml):
    from 3 December every 3.9 run failed here, and the tick stayed red for a reason that had nothing to do with the
    sims."""
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / (sxx * syy) ** 0.5 if sxx and syy else 0.0


def _read(rows) -> dict:
    A, H = [r[0] for r in rows], [r[1] for r in rows]
    return {"side": (statistics.pstdev(A) + statistics.pstdev(H)) / 2,
            "tie": _corr(A, H),
            "tot": statistics.pstdev([a + h for a, h in zip(A, H)]),
            "mar": statistics.pstdev([h - a for a, h in zip(A, H)]),
            "mean_tot": statistics.fmean(A) + statistics.fmean(H)}


def test_colleges_air_and_day_are_its_own_and_act_as_efficiency_does():
    assert 0.02 <= S.CFB_ENV_SD <= 0.04 and 0.02 <= S.CFB_DAY_SD <= 0.04
    assert (S.ENV_SD, S.DAY_SD) == (0.025, 0.04), "the NFL's own, as measured (VERSION 17; its day 28)"
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "env_sd, day_sd = (CFB_ENV_SD, CFB_DAY_SD) if cfb else (ENV_SD, DAY_SD)" in src
    assert "env = exp(env_sd * (rand() + rand() + rand() - 1.5) * 2.0) if env_sd else 1.0" in src
    assert "env = ((env * exp(day_sd * (rand() + rand() + rand() - 1.5) * 2.0),\n" in src
    assert "if day_sd else (env, env))" in src, "a day at nothing draws no number"
    # both act as the team's efficiency does, the NFL's way (tests/test_the_nfl_sims_share_the_games_scoring_air)
    for part in ("sk = sack[o] / env_s[o]", "intr[o] / env_c[o]", "rypc[o][ix] * env[o]"):
        assert part in src, part
    assert "CFB_PASS_SD" not in src, "a passer's own day is measured and not drawn"


def test_the_nfl_plays_as_it_did_whatever_colleges_draws():
    out = []
    for v in ((S.CFB_ENV_SD, S.CFB_DAY_SD), (0.0, 0.0), (0.3, 0.3)):
        undo = _with(CFB_ENV_SD=v[0], CFB_DAY_SD=v[1])
        try:
            out.append(_recs("nfl"))
        finally:
            undo()
    assert out[0] == out[1] == out[2]


def test_college_plays_whatever_the_nfls_draws_and_moves_with_its_own():
    out = []
    for v in ((S.ENV_SD, S.DAY_SD), (0.0, 0.0), (0.2, 0.2)):
        undo = _with(ENV_SD=v[0], DAY_SD=v[1])
        try:
            out.append(_recs("cfb"))
        finally:
            undo()
    assert out[0] == out[1] == out[2], "college plays the same games whatever the NFL's air and days"
    undo = _with(CFB_ENV_SD=0.0, CFB_DAY_SD=0.0)
    try:
        off = _recs("cfb")
    finally:
        undo()
    assert off != out[0], "college's games move with its own air and day"


def test_a_side_the_total_and_the_margin_spread_onto_colleges():
    g = _games()
    on = [_read(pair[0]) for pair in g.values()]
    off = [_read(pair[1]) for pair in g.values()]
    f = statistics.fmean

    def mean(rs, k):
        return f(r[k] for r in rs)
    for spread, r in zip(g, on):
        assert abs(r["mean_tot"] - TOTALS[spread]) <= 0.8, (spread, r["mean_tot"])     # landed on the price
    # these 12,000 games (3 December): with the draws a side 10.38, +0.025 together, the total 14.87 and the margin
    # 14.49; without 10.16, +0.028, 14.57 and 14.17 (college's about the market: 10.4, +0.03, 15.0 and 14.5)
    assert 10.2 <= mean(on, "side") <= 10.6, mean(on, "side")
    assert 14.6 <= mean(on, "tot") <= 15.3, mean(on, "tot")
    assert 14.2 <= mean(on, "mar") <= 14.9, mean(on, "mar")
    assert -0.02 <= mean(on, "tie") <= 0.08, mean(on, "tie")
    assert mean(on, "side") > mean(off, "side") * 1.01, (mean(on, "side"), mean(off, "side"))
    assert mean(on, "mar") > mean(off, "mar") and mean(on, "tot") > mean(off, "tot")
    assert abs(mean(on, "tie") - mean(off, "tie")) < 0.04, "the two sides' tie kept"


def test_only_colleges_kept_games_are_played_again():
    # 19 for this, the NFL's 18; since, a starter's early exit: college's 20, the NFL's 19
    # (tests/test_football_sims_lose_a_starter_now_and_then)
    assert S.league_version("cfb") >= 19 and S.league_version("cfb") != S.VERSION
    import simgame_build as B
    assert B.engine_version("cfb") == S.league_version("cfb") and B.engine_version("nfl") == S.VERSION
    src = (ROOT / "simgame_build.py").read_text()
    assert "return SB.inputs_key(inputs, S.league_version(league), trials)" in src
    assert "        return M.league_version(league)\n    return M.VERSION" in src
    assert '"version": league_version(match.league)' in (ROOT / "engine" / "simgame.py").read_text()
    for league, ver in (("cfb", S.league_version("cfb")), ("nfl", S.VERSION)):
        out = S.run(_inputs(league), trials=60, date="2099-01-01", cal_rounds=1, cal_trials=60)
        assert out["version"] == ver, (league, out["version"])


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
