"""The NFL sims play third down as the league does: sacked more often than on first or second down, caught less often,
and thrown to the sticks, so their third downs convert as the league's for the league's reasons.

8 December 2026 (Ethan: "go back and continue working on the sims and the game reports"). In the league's 2024-26
regular seasons (regulation outside each half's last two minutes, band-weighted to the suite's prices) a passer is
sacked on 4.6-4.9% of his first-down dropbacks, 5.3-5.7% of his second and 7.0-10.7% of his third, and a third down's
throw is caught 57-64% of the time against 68-69% on first and second down. The sims sacked him about 6% and caught
63-67% on every down, and their third downs converted as the league's only because their catch fell short of the
sticks as often as on any down (docs/SIM_DATA_AUDIT.md 2c). SACK_DOWN and CATCH_DOWN take the sack chance and the
catch's odds by the down (third and fourth by the distance), and STICKS3 of a third down's catch short of the sticks
is made at them, as the league's throw to the marker. What is held here:
  * the tables are the NFL's, first and second down below one and third above, college keeping its calls;
  * a passer's sacks over a game stay his own: SACK_DOWN averages one over the league's dropbacks by down;
  * on the field (the suite's match with the route chart's fixture), third down is sacked at least half again as often
    as first down (the league's twice; the sims' were level) and caught at least five points less often than first and
    second down (the league's nine; the sims' one), and third and 3-6 and 7-10 convert as the league's (46.9%, 32.0%);
  * the engine says it plays differently (the NFL's VERSION 32), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_play_third_down_like_the_league.py`
"""
from __future__ import annotations

import importlib
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

#: The league's dropbacks a game by down (third by the distance: 1-2, 3-6, 7-10, 11 or more), 2024-26 regular
#: seasons, regulation outside each half's last two minutes, band-weighted to the suite's prices.
LEAGUE_DROPS = ((21.62,), (21.08,), (1.73, 6.37, 5.69, 3.64))
_RUN: dict = {}


def _band(dist: float) -> int:
    return 0 if dist <= 2 else 1 if dist <= 6 else 2 if dist <= 10 else 3


def _downs(n: int = 1000) -> dict:
    """The suite's match with the route chart's fixture at spreads of 3 and 7, calibrated, outside each half's last two
    minutes: by (down, distance band) the dropbacks, sacks, throws, catches, and on third down every snap and its
    conversions (a first down or a touchdown, the ball kept)."""
    if n not in _RUN:
        T = importlib.import_module("test_sim_game")
        routes = importlib.import_module("test_sim_routes")._routes()
        c: dict = defaultdict(float)
        for k, (spread, total) in enumerate(((-3.0, 45.5), (-7.0, 44.5))):
            inp = T._inputs(spread=spread, total=total)
            inp["routes"] = routes
            m = S.Match(inp)
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
            M = m.pack()
            for i in range(n):
                rec = []
                S.play(random.Random(6_600_000 + k * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                for r in rec:
                    q, clk, down, dist, kind, fl = r[0], r[1], r[4], r[5], r[7], r[11]
                    if q > 4 or not 1 <= down <= 3 or (q in (2, 4) and clk <= 120) or fl & S.F_HAIL:
                        continue
                    if kind not in (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED):
                        continue
                    key = (down, _band(float(dist or 0)))
                    if kind != S.RUN or fl & S.F_SCRAMBLE:
                        c[key + ("drop",)] += 1
                        c[key + ("sack",)] += kind == S.SACKED
                        c[key + ("throw",)] += kind in (S.PASS, S.INC, S.INTERCEPTED)
                        c[key + ("catch",)] += kind == S.PASS
                    if down == 3:
                        c[key + ("snap",)] += 1
                        c[key + ("conv",)] += bool(fl & (S.F_FIRST | S.F_TD)) and not fl & S.F_TURN
        _RUN[n] = dict(c)
    return _RUN[n]


def _rate(c: dict, keys, num: str, den: str) -> float:
    return sum(c.get(k + (num,), 0) for k in keys) / sum(c.get(k + (den,), 0) for k in keys)


def test_the_tables_are_the_nfl_s_and_college_keeps_its_calls():
    assert len(S.SACK_DOWN) == len(S.CATCH_DOWN) == 3
    assert all(len(row) == 4 for row in S.SACK_DOWN + S.CATCH_DOWN)
    assert max(S.SACK_DOWN[0] + S.SACK_DOWN[1]) < 1 < min(S.SACK_DOWN[2])
    assert max(S.CATCH_DOWN[0] + S.CATCH_DOWN[1]) < 1 < min(S.CATCH_DOWN[2])
    assert 0 < S.STICKS3 < 0.3
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert "if SACK_DOWN and not cfb:" in src and "if CATCH_DOWN and not cfb:" in src
    assert "elif STICKS3 and not cfb and down >= 3 and 0 < gained < dist <= 15 and dist < ytg" in src


def test_a_passer_s_sacks_over_a_game_stay_his_own():
    drops = sum(n for row in LEAGUE_DROPS for n in row)
    sacks = (LEAGUE_DROPS[0][0] * S.SACK_DOWN[0][2] + LEAGUE_DROPS[1][0] * S.SACK_DOWN[1][2]
             + sum(n * f for n, f in zip(LEAGUE_DROPS[2], S.SACK_DOWN[2])))
    assert abs(sacks / drops - 1) < 0.04, sacks / drops                 # 1.01; unscaled, 1.06


def test_on_the_field_third_down_is_sacked_more_caught_less_and_converts_as_the_league_s():
    c = _downs()
    first = [(1, b) for b in range(4)]
    early = first + [(2, b) for b in range(4)]
    third = [(3, 1), (3, 2)]
    s1, s3 = _rate(c, first, "sack", "drop"), _rate(c, third, "sack", "drop")
    assert s3 > 1.5 * s1, (s1, s3)                                      # the league's twice; before, level
    k12, k3 = _rate(c, early, "catch", "throw"), _rate(c, third, "catch", "throw")
    assert k12 - k3 > 0.05, (k12, k3)                                   # the league's nine points; before, one
    for key, want in (((3, 1), 0.469), ((3, 2), 0.320)):
        got = _rate(c, [key], "conv", "snap")
        assert abs(got - want) < 0.04, (key, got, want)                 # before 0.494 and 0.344


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 32 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 22


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
