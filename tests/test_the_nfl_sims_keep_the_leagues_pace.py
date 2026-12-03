"""The NFL sims keep the league's pace: a game's tempo spreads as the league's does, and each side's game plan leans
to the pass or the run more some weeks than others (engine/simgame PACE_SD, PLAN_SD).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 play-by-play a sim game's pace ran too loose: a side's snaps moved 9.9 a game where the league's
move 8.3, the two sides' drives 3.7 where theirs move 3.1, so the two scores rose and fell together (+0.10, the
league's about +0.03) and the margin ran narrow. The loose pace was also all that moved a passer's throws as much as
the league's do (1.6 of his average, once the games he left early are set aside); each side's game plan now does.
What is held here:
  * the game's tempo is narrower and each side's lean to the pass swings by its own game plan;
  * on the suite's match, played from the same seeds with the new settings and the old (0.2, none), a side's snaps
    and the two sides' drives spread as the league's do and less than before, the two scores move together less,
    and a passer's throws and the lead back's carries still swing as the league's do;
  * the engine says it plays differently (VERSION 8), so every kept NFL and college game is played again.

Run directly: `python3 tests/test_the_nfl_sims_keep_the_leagues_pace.py`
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

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_RUN: dict = {}


def _games(pace: float, plan: float, n: int = 1200) -> dict:
    """The suite's match, calibrated once at the engine's settings, played n times from the same seeds at ``pace``
    and ``plan``: each side's snaps, the game's drives, the two scores, the passers' attempts, the lead backs'
    carries."""
    if "M" not in _RUN:
        import importlib
        m = S.Match(importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=45.5))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=500)
        _RUN["m"], _RUN["M"] = m, m.pack()
    key = (pace, plan)
    if key not in _RUN:
        m, M = _RUN["m"], _RUN["M"]
        qbs = [i for i, p in enumerate(m.players) if p[2] == "QB"]
        rbs = [i for i, p in enumerate(m.players) if p[0].endswith(" Back") and "Second" not in p[0]]
        keep = (S.PACE_SD, S.PLAN_SD)
        S.PACE_SD, S.PLAN_SD = pace, plan
        out = {"snaps": [], "drives": [], "scores": [], "att": {q: [] for q in qbs}, "car": {r: [] for r in rbs}}
        try:
            for i in range(n):
                rec = []
                st = [0] * (len(m.players) * S.NS)
                a, h, *_ = S.play(random.Random(50_000 + i).random, M, st, rec)
                cnt, snp, cur = [0, 0], [0, 0], None
                for r in rec:
                    if r[7] in SNAPS:
                        snp[r[3]] += 1
                        if r[3] != cur:
                            cnt[r[3]] += 1
                            cur = r[3]
                out["snaps"] += snp
                out["drives"].append(sum(cnt))
                out["scores"].append((a, h))
                for q in qbs:
                    out["att"][q].append(st[q * S.NS + S.PA])
                for b in rbs:
                    out["car"][b].append(st[b * S.NS + S.RA])
        finally:
            S.PACE_SD, S.PLAN_SD = keep
        _RUN[key] = out
    return _RUN[key]


def _corr(pairs):
    a = [x for x, _ in pairs]
    b = [y for _, y in pairs]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    cov = sum((x - ma) * (y - mb) for x, y in pairs) / len(pairs)
    return cov / (statistics.pstdev(a) * statistics.pstdev(b))


def _vm(xs):
    return statistics.pvariance(xs) / (sum(xs) / len(xs))


def test_the_tempo_is_narrower_and_each_plan_swings():
    assert S.PACE_SD == 0.1 and S.PLAN_SD == 0.25, "fitted on 2,000 games at 0.2/0, 0.1/0, 0.1/0.2, 0.1/0.25, 0.1/0.3"
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "x = x0 = logit[o] + plan[o]" in src, "each side's own plan moves its every call"


def test_a_games_pace_spreads_as_the_leagues_does():
    new = _games(S.PACE_SD, S.PLAN_SD)
    old = _games(0.2, 0.0)
    sd_new, sd_old = statistics.pstdev(new["snaps"]), statistics.pstdev(old["snaps"])
    dr_new, dr_old = statistics.pstdev(new["drives"]), statistics.pstdev(old["drives"])
    assert 7.5 <= sd_new <= 9.0 and sd_new < sd_old - 0.8, (sd_new, sd_old)      # the league's 8.3 (the old 9.9)
    assert 2.7 <= dr_new <= 3.45 and dr_new < dr_old - 0.3, (dr_new, dr_old)     # the league's 3.1 (the old 3.7)
    c_new, c_old = _corr(new["scores"]), _corr(old["scores"])
    assert c_new < c_old, (c_new, c_old)                                         # the league's +0.03 (the old +0.10)
    tot = statistics.pstdev([a + h for a, h in new["scores"]])
    mar = statistics.pstdev([h - a for a, h in new["scores"]])
    assert 12.2 <= tot <= 13.8 and mar >= 11.6, (tot, mar)                       # the league's 13.1 and 12.6


def test_a_passers_throws_and_a_backs_carries_swing_as_the_leagues_do():
    new = _games(S.PACE_SD, S.PLAN_SD)
    for q, xs in new["att"].items():
        assert 1.35 <= _vm(xs) <= 1.85, (q, _vm(xs))      # the league's 1.5-1.8 (the narrower pace alone: 1.4)
    for b, xs in new["car"].items():
        assert 1.5 <= _vm(xs) <= 2.15, (b, _vm(xs))       # the league's 1.7-1.9


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION == 8


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
