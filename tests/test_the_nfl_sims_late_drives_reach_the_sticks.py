"""The NFL sims' side behind late reaches the sticks and runs the two-minute drill as the league's do (the audit's 2c,
engine/simgame PREVENT_STICKS, DRILL_YDS and HURRY_ODDS; VERSION 25).

7 December, Ethan: "we need to work on the final scores for these games. Specifically nfl I've noticed they are weird
final scores that doesn't make sense ... We need too dial in the final scores better to make them more realistic".
In the fourth quarter's last five minutes (2021-26 regular seasons, nflverse) the league's side behind 1-8 is caught
short of the sticks on 15% of its third-down catches outside the red zone with ten yards or fewer to go from 5:00 to
2:01 and 18% in the last two minutes (23% in the first three quarters); in the last two minutes it completes 54-58%
of its throws for 11.6-11.7 yards a catch, and its drives from one to two minutes out run out of time 9% of the time.
The sims' were short 27% and 32% of the time, completed 63-65% for 10.3-11.0 yards, and ran out of time on 23% of
those drives: the same yards a dropback in more and shorter catches that kept the clock running. What is held here:
  * a third or fourth-down catch short of the sticks (outside the red zone, ten yards or fewer to go) by a side behind
    1-8 in the last five minutes runs to them PREVENT_STICKS of the time; the last two minutes' catches outside the
    red zone run on DRILL_YDS times, and the game's drill catches less often (HURRY_ODDS);
  * on the field (the suite's match at four prices, the same games with and without): those catches are short about
    as often as the league's, the first three quarters are the same games to the bit, the drill completes fewer and
    longer catches, as many late drives or more end in a touchdown, and the finals' key numbers hold;
  * college keeps its game, to the bit;
  * the engine says it plays differently (VERSION 25), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_late_drives_reach_the_sticks.py`
"""
from __future__ import annotations

import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
STARTS = SNAPS + (S.KNEEL, S.SPIKE, S.PUNT, S.FIELD_GOAL)
_RUN: dict = {}
_MATCHES: list = []
PRICES = ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3))


def _matches() -> list:
    """The suite's match at each price, calibrated once (with the late rules as they are), so the two runs play the
    same games until the late rules part them."""
    if not _MATCHES:
        import importlib
        T = importlib.import_module("test_sim_game")
        for spread, total, seed in PRICES:
            m = S.Match(T._inputs(spread=spread, total=total))
            S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
            _MATCHES.append((m, m.pack(), seed))
    return _MATCHES


def _late(on: bool, n: int = 2000) -> dict:
    """The suite's match at spreads of 1.5, 3, 6 and 9, n games each, with or without the late rules: third-down
    catches short of the sticks by window, the drill's throws, late drives behind 4-8 by how they end, the finals."""
    if on not in _RUN:
        matches = _matches()
        keep = S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS
        if not on:
            S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS = 0.0, 1.0, (keep[2][0], 1.0)
        short = defaultdict(lambda: [0, 0])          # window -> [third-down catches, short of the sticks]
        q13 = []                                     # every first-three-quarters snap, to the bit
        drill = [0, 0, 0]                            # last 2:00 behind 1-8: throws, catches, catch yards
        drives = []                                  # [result] of drives behind 4-8 started 61-300 s out
        margin = Counter()
        try:
            for m, M, seed in matches:
                for i in range(n):
                    rec = []
                    a, h, _ot, _f = S.play(random.Random(6_100_000 + seed * 100_000 + i).random, M,
                                           [0] * (len(m.players) * S.NS), rec)
                    margin[abs(h - a)] += 1
                    home = away = 0
                    cur = None
                    for r in rec:
                        q, clk, o, k, f = r[0], r[1], r[3], r[7], r[11]
                        if k in (S.MARK, S.TIMEOUT):
                            if k == S.MARK and r[8] in (S.M_HALF, S.M_OVERTIME, S.M_FINAL) and cur is not None:
                                if cur["res"] is None:
                                    cur["res"] = "clock"      # the half or the game ran out on the drive
                                cur = None
                            continue
                        sd = (home - away) if o == 1 else (away - home)
                        home, away = r[12], r[13]
                        if q <= 3:
                            q13.append(tuple(r[:12]))
                        if k in STARTS and (cur is None or cur["o"] != o or cur["res"] is not None):
                            if cur is not None and cur["res"] is None:
                                cur["res"] = "clock"
                            cur = None
                            if q == 4 and 61 <= clk <= 300 and -8 <= sd <= -4:
                                cur = {"o": o, "res": None}
                                drives.append(cur)
                        if cur is not None and cur["res"] is None and o == cur["o"]:
                            if f & S.F_TD and k in SNAPS:
                                cur["res"] = "turnover" if f & S.F_DEF else "TD"
                            elif k in (S.FIELD_GOAL, S.PUNT) or f & (S.F_TURN | S.F_SAFETY | S.F_DOWNS) \
                                    or k == S.INTERCEPTED:
                                cur["res"] = "other"
                        if k == S.PASS and r[4] == 3 and r[6] < 80 and r[5] <= 10 and (
                                q <= 3 or (q == 4 and clk <= 300 and -8 <= sd <= -1)):
                            w = short["Q1-3" if q <= 3 else "5:00-2:01" if clk > 120 else "last 2:00"]
                            w[0] += 1
                            w[1] += r[8] < r[5]
                        if q == 4 and clk <= 120 and -8 <= sd <= -1 and k in (S.PASS, S.INC, S.INTERCEPTED) \
                                and not f & S.F_HAIL:
                            drill[0] += 1
                            drill[1] += k == S.PASS
                            drill[2] += r[8] if k == S.PASS else 0
        finally:
            S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS = keep
        _RUN[on] = {"short": {w: v[1] / v[0] for w, v in short.items()}, "q13": q13, "drill": drill,
                    "drives": Counter(d["res"] for d in drives), "margin": margin, "games": sum(margin.values())}
    return _RUN[on]


def test_the_rules_are_read_where_the_league_plays_them():
    assert 0.3 <= S.PREVENT_STICKS <= 0.6 and 1.03 <= S.DRILL_YDS <= 1.15 and 1.1 <= S.HURRY_ODDS[1] <= 1.6
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert ("if PREVENT_STICKS and not cfb and q == 4 and clk <= 300 and -8 <= diff <= -1 and ytg > 20 \\\n"
            "                                and down >= 3 and 0 < gained < dist <= 10 and rand() < PREVENT_STICKS:\n"
            "                            gained = dist") in src
    assert ("elif DRILL_YDS != 1.0 and not cfb and q == 4 and clk <= 120 and -8 <= diff <= -1 and ytg > 20 \\\n"
            "                                and gained > 0:") in src


def test_a_late_catch_reaches_the_sticks_as_often_as_the_leagues():
    on, off = _late(True), _late(False)
    # these 8,000 games: 5:00-2:01 short 14% and the last two minutes 17% (without, 27% and 31%); the league's 15.4%
    # and 18.3%, its first three quarters' 22.9% (the sims' 23% since the NFL's VERSION 32's STICKS3, 31% before; the
    # same games either way)
    assert on["short"]["5:00-2:01"] <= 0.21 and off["short"]["5:00-2:01"] >= 0.23, (on["short"], off["short"])
    assert on["short"]["last 2:00"] <= 0.23 and off["short"]["last 2:00"] >= 0.26, (on["short"], off["short"])
    assert on["short"]["Q1-3"] == off["short"]["Q1-3"]
    assert on["q13"] == off["q13"], "the first three quarters are the same games to the bit"


def test_the_drill_completes_fewer_and_longer_catches():
    on, off = _late(True), _late(False)
    (att, comp, yds), (att0, comp0, yds0) = on["drill"], off["drill"]
    # the league's 54-58% for 11.6-11.7 yards a catch; these games 60% for 11.0 (without, 64% for 10.3)
    assert comp / att <= 0.62 and comp0 / att0 >= comp / att + 0.025, (comp / att, comp0 / att0)
    assert yds / comp >= 10.8 and yds / comp >= yds0 / comp0 + 0.4, (yds / comp, yds0 / comp0)


def test_late_drives_behind_by_more_than_a_kick_score_no_less():
    on, off = _late(True), _late(False)
    td = on["drives"]["TD"] / sum(on["drives"].values())
    td0 = off["drives"]["TD"] / sum(off["drives"].values())
    # from one to five minutes out, behind 4-8: the league's 36% touchdowns (2021-26); these 8,000 games 31.9% (31.3%
    # without), 20,000 of them 31.9% (30.5%), 32,000 others 32.5% (29.9%)
    assert td >= td0 - 0.005 and td >= 0.28, (td, td0)


def test_the_finals_key_numbers_hold():
    on, off = _late(True), _late(False)
    n = on["games"]
    three, seven = on["margin"][3] / n, on["margin"][7] / n
    # the league's 15.2% and 7.9% (2022-26, overtime in); these 8,000 games 12.3% and 8.3% (12.3% and 8.8% without);
    # on 84,000 others 12.9-13.6% and 7.7-8.0% (12.7-13.5% and 8.0-8.4% without)
    assert three >= 0.12 and seven <= 0.09, (three, seven)
    assert seven <= off["margin"][7] / n + 0.006, (seven, off["margin"][7] / n)


def test_college_keeps_its_game_to_the_bit():
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    keep = S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS
    out = {}
    try:
        for league in ("cfb", "nfl"):
            out[league] = []
            for v in ((0.0, 1.0, (keep[2][0], 1.0)), (1.0, 1.5, (keep[2][0], 3.0))):
                S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS = v
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(40):
                    rec = []
                    S.play(random.Random(9_500 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
    finally:
        S.PREVENT_STICKS, S.DRILL_YDS, S.HURRY_ODDS = keep
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's late rules"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's move with them"


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 25 and S.league_version("cfb") == 22


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
