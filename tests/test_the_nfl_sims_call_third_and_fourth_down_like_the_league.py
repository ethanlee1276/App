"""The NFL sims call third and fourth down by the distance as the league does (engine/simgame LATE_LEAN; 7 December
2026, the audit's 2b, and Ethan of the sims: "fix that and any other issues with the sims").

In the league's 2024-26 regular seasons (nflverse, regulation) a side throws on third down 24% of the time at a yard
to go, 67% at two or three, 91% at four to six, 94% at seven to ten and 89% past ten; on fourth down 25%, 89%, 97%,
96% and 97%. The sims' lean grew a straight line with the distance (0.35 a yard past three), so they threw 43% of
their third-and-ones and ran a quarter of their third and fours-to-sixes. Play by play they converted as the league
does (a throw on third and four to six 48.6% against 48.2%, a run 38.2% against 37.3%) but called the wrong plays.
What is held here:
  * the lean is a table by the distance for each down (a yard, 2-3, 4-6, 7-10, 11 or more), college keeping its
    straight line;
  * on the suite's games each down's calls land near the league's, and third and one converts as the league's does;
  * every kept NFL game is played again (VERSION 23), college's as they were (22 then, 23 since 22 December).
What remains (docs/SIM_DATA_AUDIT.md 2b): the sims' fourth and long converts less than the league's (where a
passer throws at the sticks), and their drives run a little shorter and more often (10.9 a side, the league's 10.3).

Run directly: `python3 tests/test_the_nfl_sims_call_third_and_fourth_down_like_the_league.py`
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

#: The league's 2024-26 throw shares on third and fourth down by the distance (league3.py's read).
LEAGUE_PASS = {"3": (0.244, 0.670, 0.909, 0.940, 0.891), "4": (0.245, 0.894, 0.969, 0.962, 0.973)}
BANDS = ("1", "2-3", "4-6", "7-10", "11+")


def _band(t: int) -> int:
    return 0 if t <= 1 else 1 if t <= 3 else 2 if t <= 6 else 3 if t <= 10 else 4


def _late_downs(n: int = 700) -> dict:
    """The suite's NFL game at two prices, calibrated: each (down, band)'s plays, throws and conversions."""
    T = importlib.import_module("test_sim_game")
    out = defaultdict(lambda: [0, 0, 0])
    snap = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
    for k, (spread, total) in enumerate(((-3.0, 45.5), (-7.0, 44.5))):
        m = S.Match(T._inputs(spread=spread, total=total))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=300)
        M = m.pack()
        for i in range(n):
            rec = []
            S.play(random.Random(9_000_000 + k * 100_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            for r in rec:
                q, down, dist, kind, fl = r[0], r[4], r[5], r[7], r[11]
                if q > 4 or down not in (3, 4) or kind not in snap:
                    continue
                x = out[(str(down), _band(dist))]
                x[0] += 1
                x[1] += kind != S.RUN or bool(fl & S.F_SCRAMBLE)
                x[2] += bool(fl & (S.F_FIRST | S.F_TD)) and not fl & S.F_TURN
    return out


def test_the_lean_is_a_table_by_the_distance_and_college_keeps_its_line():
    assert len(S.LATE_LEAN) == 2 and all(len(row) == 5 for row in S.LATE_LEAN)
    third, fourth = S.LATE_LEAN
    # a yard to go leans to the run, two to six to the throw, fourth down's throw more than third's
    assert third[0] < -1.0 and fourth[0] < -1.0
    assert third[1] < fourth[1] and third[2] < fourth[2]
    assert third[4] < third[3], "past ten a third down is given up on as often as not"
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert ("            elif cfb:\n                x += 0.35 * (dist - 3)\n            else:\n"
            "                x += LATE_LEAN[down - 3]") in src


def test_the_calls_land_near_the_leagues_and_third_and_one_converts_as_its_does():
    got = _late_downs()
    for (down, b), (plays, throws, conv) in sorted(got.items()):
        if plays < 150:
            continue
        share = throws / plays
        want = LEAGUE_PASS[down][b]
        assert abs(share - want) < 0.08, (down, BANDS[b], share, want)
    plays, _throws, conv = got[("3", 0)]
    assert abs(conv / plays - 0.688) < 0.06, conv / plays
    plays, _throws, conv = got[("3", 2)]
    assert abs(conv / plays - 0.442) < 0.05, conv / plays


def test_every_kept_nfl_game_is_played_again_and_colleges_are_not():
    assert S.VERSION >= 23 and S.league_version("nfl") == S.VERSION and S.league_version("cfb") == 23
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
