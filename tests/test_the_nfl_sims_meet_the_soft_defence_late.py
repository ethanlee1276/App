"""The NFL sims' side behind by a score late meets the league's soft defence: from five minutes to two in the fourth a
catch outside the red zone runs on as the league's do (engine/simgame PREVENT_YDS).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
From five minutes to two in the fourth (2021-26 regular seasons, nflverse) the league's side behind 4-8 gains 12.0
yards a catch and 6.83 a dropback (10.9 and 6.31 in the first three quarters) and converts 41.5% of its third downs;
behind 1-3 11.8, 6.58 and 42.4%: the side ahead by a score plays soft, and the drives that start 3-5 minutes out end
in a touchdown 42.7% of the time. The sims' side behind met the first quarters' defence (10.3 yards, 5.80 and 37%;
10.6 and 6.16), and those drives scored 29% of the time. What is held here:
  * a catch outside the red zone by a side behind 1-8, from 5:00 to 2:01 of the fourth, runs on PREVENT_YDS times
    (behind 1-3, behind 4-8), college's game untouched;
  * on the field (the suite's match at four prices) the side behind gains the league's yards a catch and a dropback
    there, and more than without the soft defence; the last two minutes keep their own drill;
  * college keeps its own game, to the bit, and its own pass-call table (the NFL's refit, VERSION 17, had reached it);
  * the engine says it plays differently (VERSION 18), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_meet_the_soft_defence_late.py`
"""
from __future__ import annotations

import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

_RUN: dict = {}
SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)


def _late(soft: bool, n: int = 2000) -> dict:
    """{(window, band): {comp, att, compyds, drop, dropyds}} for a side behind 1-8 in the fourth's last 5:00, the
    suite's match at spreads of 1.5, 3, 6 and 9, n games each, with or without the soft defence."""
    if soft not in _RUN:
        import importlib
        T = importlib.import_module("test_sim_game")
        keep = S.PREVENT_YDS
        S.PREVENT_YDS = keep if soft else ()
        acc: dict = defaultdict(lambda: defaultdict(float))
        try:
            for spread, total, seed in ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3)):
                m = S.Match(T._inputs(spread=spread, total=total))
                S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
                M = m.pack()
                for i in range(n):
                    rec = []
                    S.play(random.Random(3_100_000 + seed * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    home = away = 0
                    for r in rec:
                        q, clk, o, k, f = r[0], r[1], r[3], r[7], r[11]
                        sd = (home - away) if o == 1 else (away - home)
                        home, away = r[12], r[13]
                        if q != 4 or clk > 300 or not -8 <= sd <= -1 or k not in SNAPS or f & S.F_HAIL:
                            continue
                        if k == S.RUN and not f & S.F_SCRAMBLE:
                            continue
                        a = acc[("5:00-2:01" if clk > 120 else "last 2:00", "4-8" if sd <= -4 else "1-3")]
                        a["drop"] += 1
                        a["dropyds"] += r[8] if k in (S.PASS, S.SACKED) or f & S.F_SCRAMBLE else 0
                        if k in (S.PASS, S.INC, S.INTERCEPTED):
                            a["att"] += 1
                            a["comp"] += k == S.PASS
                            a["compyds"] += r[8] if k == S.PASS else 0
        finally:
            S.PREVENT_YDS = keep
        _RUN[soft] = acc
    return _RUN[soft]


def test_the_soft_defence_is_read_where_the_league_plays_it():
    assert len(S.PREVENT_YDS) == 2 and 1.05 <= S.PREVENT_YDS[0] <= S.PREVENT_YDS[1] <= 1.25
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "if PREVENT_YDS and not cfb and q == 4 and 120 < clk <= 300 and -8 <= diff <= -1 and ytg > 20" in src
    assert "gained = int(gained * PREVENT_YDS[0 if diff >= -3 else 1] + 0.5)" in src


def test_a_side_behind_late_gains_as_the_leagues_does():
    soft, hard = _late(True), _late(False)
    ypc = {k: a["compyds"] / a["comp"] for k, a in soft.items()}
    ypd = {k: a["dropyds"] / a["drop"] for k, a in soft.items()}
    # these 8,000 games: behind 4-8 11.6 yards a catch and 6.7 a dropback, behind 1-3 11.6 and 6.7 (without it 10.3
    # and 5.8, 10.6 and 6.2); the league's 12.0 and 6.83, 11.8 and 6.58
    assert 11.0 <= ypc[("5:00-2:01", "4-8")] <= 12.6, ypc
    assert 6.2 <= ypd[("5:00-2:01", "4-8")] <= 7.3, ypd
    assert 10.9 <= ypc[("5:00-2:01", "1-3")] <= 12.5, ypc
    assert 6.1 <= ypd[("5:00-2:01", "1-3")] <= 7.2, ypd
    for band in ("4-8", "1-3"):
        a, b = soft[("5:00-2:01", band)], hard[("5:00-2:01", band)]
        assert a["compyds"] / a["comp"] >= b["compyds"] / b["comp"] + 0.6, band
    # the last two minutes keep their own drill (the league's 5.63 and 6.03 yards a dropback)
    for band in ("4-8", "1-3"):
        assert ypd[("last 2:00", band)] <= 6.6, ypd


def test_college_keeps_its_game_to_the_bit():
    # and its own pass-call table: the NFL's was fitted again with each offence's day (VERSION 17), college's is the
    # table it had (no college game has measured one)
    assert S.SCRIPT_CFB == ((0.22, 0.16, 0.05, -0.05, -0.04, -0.07, 0.01), (0.61, 0.29, 0.05, 0.0, -0.06, -0.21, 0.52),
                            (0.45, 0.76, -0.09, 0.19, 0.24, -0.34, -0.51))
    assert "script = SCRIPT_CFB if cfb else SCRIPT" in (ROOT / "engine" / "simgame.py").read_text()
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    keep = S.PREVENT_YDS, S.SCRIPT
    out = {}
    try:
        for league in ("cfb", "nfl"):
            out[league] = []
            for v, sc in (((), S.SCRIPT), ((1.5, 1.5), tuple(tuple(x + 0.5 for x in row) for row in S.SCRIPT))):
                S.PREVENT_YDS, S.SCRIPT = v, sc
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(40):
                    rec = []
                    S.play(random.Random(9_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
    finally:
        S.PREVENT_YDS, S.SCRIPT = keep
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's soft defence and table"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's move with it"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 18


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
