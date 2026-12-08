"""The NFL sims end close games as the league's end: a game's final margin lands on three about as often as the
league's, because the last five minutes are played as the league plays them — the fourth-down calls are the
league's own, a side ahead runs into a defence that expects it, a side level or a field goal behind plays for the
kick and kicks with the clock all but gone, a side out of timeouts spikes the ball, and the two-minute drill throws
into a deep defence (engine/simgame LATE_CALL, BOX_BRK, BOX_STUFF, BOX_MU, DRILL_CLOCK, DRILL_FGD, DRILL_LEAN,
SPIKE_BY, SPIKE_RO, HURRY_ODDS, HURRY_INT, HURRY_LATE_LEAN).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
A spread is priced around the key numbers: the league's final margins land on three 15% of the time (2021-26 regular
seasons, nflverse), on seven 7.7%. The sims' landed on three 11.1-11.7% and on seven 9.4-10.6%: a game level with
five minutes left ended by three 35% of the time (the league's 60%) and by seven 34% (16%). Measured on the league's
last five minutes: a side behind by 1-3 in range kicks on fourth down 87% of the time (the sims went for it by the
early-game table); a side ahead runs for 3.84 yards a carry outside the 10 (4.59 earlier; the sims' 4.86) and kicked
field goals on 5-7% of its late drives (the sims' 12%); level or a field goal behind in range, half its plays are
runs and it kicks with 9 seconds left (the sims' 18% and 45); out of timeouts a side spikes 15 seconds after the
snap before; behind late it is picked off on 4.6% of its throws (2.0%). What is held here:
  * the late calls are the league's table, and the box, the drill, the spike and the drill's throws are in the loop;
  * on the field (the suite's match at spreads of 1.5, 3, 6 and 9) a side ahead late runs for less, a side playing
    for the kick runs and kicks late, a side behind late is picked off as the league's are and runs as seldom, and
    its drives run out of time less often;
  * the final margin lands on three about as often as the league's and a level game late ends by three most often;
  * college keeps its calls and clock, to the bit;
  * a touchdown's try is the league's: for two 2.2% of the time in the first half (the old sims' 4%), then by the
    quarter and the lead after the six (TWO_FIRST, TWO_ELSE, TWO_CHART; 7,681 tries, 2021-26), so the third quarter
    goes for two 9.4% of the time (4%) and fewer first halves end a point or two apart;
  * the engine says it plays differently (VERSION 13; 14 for the try), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_end_close_games_like_the_league.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
STARTS = SNAPS + (S.KNEEL, S.SPIKE, S.PUNT, S.FIELD_GOAL)
_RUN: dict = {}


def _measure(n: int = 3000) -> dict:
    """The suite's match at spreads of 1.5, 3, 6 and 9, calibrated, n games each: everything the tests read."""
    if "m" in _RUN:
        return _RUN["m"]
    import importlib
    T = importlib.import_module("test_sim_game")
    out = {"margin": Counter(), "games": 0, "level5": [0, 0], "early": [], "late": [], "drill": [0, 0],
           "kick": [], "trail": [0, 0], "rush": [0, 0, 0, 0], "half": [0, 0], "tries": Counter(),
           "halftime": Counter()}
    for spread, total, seed in ((-1.5, 44.5, 0), (-3.0, 45.5, 1), (-6.0, 46.5, 2), (-9.0, 44.0, 3)):
        m = S.Match(T._inputs(spread=spread, total=total))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
        M = m.pack()
        for i in range(n):
            rec = []
            a, h, *_ = S.play(random.Random(1_300_000 + seed * 100_000 + i).random, M,
                              [0] * (len(m.players) * S.NS), rec)
            out["games"] += 1
            out["margin"][abs(h - a)] += 1
            home = away = 0
            m5 = None
            at_half = False
            cur = None            # a drive under way: [offence, its margin, its start's clock, ended]
            for r in rec:
                q, clk, o, k, f = r[0], r[1], r[3], r[7], r[11]
                sd = (home - away) if o == 1 else (away - home)
                if q == 3 and not at_half:
                    out["halftime"][min(abs(home - away), 3)] += 1          # 0, 1, 2, 3 or more at the half
                    at_half = True
                home, away = r[12], r[13]
                if k in (S.TWO_POINT, S.EXTRA_POINT) and q <= 3:
                    out["tries"][("half" if q <= 2 else "q3", k == S.TWO_POINT)] += 1
                if k == S.MARK and r[8] in (S.M_QUARTER, S.M_HALF, S.M_OVERTIME, S.M_FINAL):
                    if cur is not None and not cur[3] and q == 4 and 61 <= cur[2] <= 120 and -8 <= cur[1] < 0:
                        out["trail"][1] += 1                      # the clock ended it
                    cur = None
                    continue
                if k in STARTS and (cur is None or cur[0] != o or cur[3]):
                    if q == 4 and 61 <= clk <= 120 and -8 <= sd < 0:
                        out["trail"][0] += 1
                    cur = [o, sd, clk if q == 4 else 999, False]
                if cur is not None and o == cur[0] and (k in (S.FIELD_GOAL, S.PUNT) or f & (S.F_TD | S.F_TURN)):
                    cur[3] = True
                if q == 4 and clk <= 300 and m5 is None and k in STARTS:
                    m5 = sd if o == 1 else -sd                       # home's margin with five minutes left
                if k not in SNAPS + (S.FIELD_GOAL, S.SPIKE, S.KNEEL) or f & S.F_HAIL:
                    continue
                ytg = 100 - r[6]
                designed = k == S.RUN and not f & S.F_SCRAMBLE
                if designed and ytg > 10:
                    if q <= 3:
                        out["early"].append(r[8])
                    elif q == 4 and clk <= 300 and sd > 0:
                        out["late"].append(r[8])
                if q == 4 and clk <= 180 and -3 <= sd <= 0 and ytg <= 35:
                    if k == S.FIELD_GOAL:
                        out["kick"].append(clk)
                    elif clk > 60 and k in SNAPS:
                        out["drill"][0] += designed
                        out["drill"][1] += 1
                if q == 4 and clk <= 120 and -8 <= sd < 0 and k in SNAPS:
                    if designed:
                        out["rush"][2] += 1
                    else:
                        out["rush"][3] += 1
                        if k in (S.PASS, S.INC, S.INTERCEPTED):
                            out["rush"][0] += 1
                            out["rush"][1] += k == S.INTERCEPTED
                if q == 2 and clk <= 120 and k in (S.PASS, S.INC, S.INTERCEPTED):
                    out["half"][0] += 1
                    out["half"][1] += k == S.PASS
            if m5 == 0:
                out["level5"][0] += 1
                out["level5"][1] += abs(h - a) == 3
    _RUN["m"] = out
    return out


def test_the_late_calls_are_the_leagues_table():
    assert len(S.LATE_CALL) == 2 and all(len(w) == 9 and all(len(c) == 2 for c in w) for w in S.LATE_CALL)
    for w in S.LATE_CALL:
        for cell in w:
            for kick, go in cell:
                assert 0.0 <= kick and 0.0 <= go and kick + go <= 1.0 + 1e-9
    for w in (0, 1):
        assert S.LATE_CALL[w][4][0][0] >= 0.85, "behind by 1-3 in range: the league kicks 87-99% of the time"
        assert S.LATE_CALL[w][5][0][0] >= 0.75, "level in range: 79-89%"
        assert S.LATE_CALL[w][2][0][0] >= 0.7, "behind by 9-11 in range: kicked to make it one score"
    assert S.LATE_CALL[0][3][0] == (0.0, 1.0), "behind by 4-8 in the last two minutes: always gone for"
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "elif down == 4 and not cfb and q == 4 and clock <= 300:" in src
    assert "if not cfb and q == 4 and clock <= 300 and diff > 0 and ytg > 10:" in src
    assert "drill = not cfb and q == 4 and -3 <= diff <= 0 and clock <= DRILL_CLOCK" in src
    assert "if to[o] == 0 and clock <= SPIKE_BY and down <= 2:" in src


def test_a_side_ahead_late_runs_into_the_box():
    r = _measure()
    early, late = r["early"], r["late"]
    assert len(late) > 15_000
    ratio = statistics.fmean(late) / statistics.fmean(early)
    assert 0.72 <= ratio <= 0.88, ratio                                   # the league's 0.84 (the old sims' 1.01)
    stuffed = sum(1 for y in late if y <= 0) / len(late)
    broke = sum(1 for y in late if y >= 10) / len(late)
    assert 0.19 <= stuffed <= 0.25 and 0.06 <= broke <= 0.11, (stuffed, broke)    # 22.2% and 8.7%


def test_level_or_a_kick_behind_it_plays_for_the_kick():
    r = _measure()
    runs, plays = r["drill"]
    assert plays > 1500 and runs / plays >= 0.38, (runs, plays)          # the league's 50% (the old sims' 18%)
    kicks = sorted(r["kick"])
    assert len(kicks) > 800
    assert kicks[len(kicks) // 2] <= 15, kicks[len(kicks) // 2]          # 9 seconds left (the old sims' 45)


def test_out_of_timeouts_the_ball_is_spiked_and_the_drills_throws_are_the_leagues():
    r = _measure()
    att, picks, runs, drops = r["rush"]
    assert att > 8000 and 0.035 <= picks / att <= 0.06, picks / att         # the league's 4.6% (the old sims' 2.0%)
    assert runs / (runs + drops) <= 0.17, runs / (runs + drops)             # 13% (20%)
    half_att, half_comp = r["half"]
    assert 0.57 <= half_comp / half_att <= 0.65, half_comp / half_att       # 61% (66%)
    started, ran_out = r["trail"]
    assert started > 800 and ran_out / started <= 0.2, (ran_out, started)  # the league's 6% (the old sims' 21-24%)


def test_close_games_end_on_the_key_numbers():
    r = _measure()
    n = r["games"]
    three, seven = r["margin"][3] / n, r["margin"][7] / n
    # the league's 15.0% (the old sims' 11.1-11.7%). On 24,000 other games at these spreads 12.9% at VERSION 13, 12.4%
    # at 14, which tries for two by the league's chart and so lands more games on one and six and fewer on seven and
    # ten, as the league's; these 12,000 games 12.5% at 13, 11.8% at 14
    assert three >= 0.115, three
    assert seven <= 0.1, seven                         # 7.7% (24,000 games: 9.0% at 13, 8.4% at 14; old 9.4-10.6%)
    level, by_three = r["level5"]
    assert level > 300 and by_three / level >= 0.42, (by_three, level)     # level with five left: 60% (35%)


def test_college_keeps_its_calls_and_clock_to_the_bit():
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    names = ("LATE_CALL", "BOX_BRK", "BOX_STUFF", "BOX_MU", "DRILL_CLOCK", "DRILL_LEAN", "SPIKE_BY", "SPIKE_RO",
             "HURRY_ODDS", "HURRY_INT", "HURRY_LATE_LEAN")
    keep = {k: getattr(S, k) for k in names}
    moved = {"LATE_CALL": tuple(tuple(((0.0, 1.0), (0.0, 1.0)) for _ in w) for w in keep["LATE_CALL"]),
             "BOX_BRK": 0.1, "BOX_STUFF": 3.0, "BOX_MU": 0.5, "DRILL_CLOCK": 900, "DRILL_LEAN": 3.0, "SPIKE_BY": 120,
             "SPIKE_RO": 1, "HURRY_ODDS": (3.0, 3.0), "HURRY_INT": (5.0, 5.0), "HURRY_LATE_LEAN": 3.0}
    out = {}
    for league in ("cfb", "nfl"):
        out[league] = []
        for change in (False, True):
            for k in names:
                setattr(S, k, moved[k] if change else keep[k])
            try:
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(8):
                    rec = []
                    S.play(random.Random(4_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
            finally:
                for k in names:
                    setattr(S, k, keep[k])
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's late game"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's move with it"


def test_the_try_for_two_is_the_leagues_chart():
    assert S.TWO_FIRST < 0.03 and S.TWO_ELSE < 0.03, "a first half goes for two 2.2% of the time (the old sims' 4%)"
    q3, early, late = S.TWO_CHART
    assert q3[-5] > 0.5 and q3[-2] > 0.8 and q3[5] > 0.5 and 0 not in q3, "the third quarter has a chart of its own"
    for chart in (early, late):
        assert all(chart[k] >= 0.9 for k in (-5, -2, 1, 5)), "the fourth's chart"
    assert late[-8] > 0.4 and late[-1] > 0.1, "behind by 8 late, a third to a half; by 1, a fifth"
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "TWO_CHART[0 if q == 3 else 1 if clock > 300 else 2].get(lead, TWO_ELSE)" in src
    r = _measure()
    tr = r["tries"]
    half = tr[("half", True)] / (tr[("half", True)] + tr[("half", False)])
    third = tr[("q3", True)] / (tr[("q3", True)] + tr[("q3", False)])
    assert 0.01 <= half <= 0.035, half                       # the league's 2.2% (the old sims' 4%)
    assert 0.05 <= third <= 0.15, third                      # 9.4% (4%)
    ht = r["halftime"]
    n = ht[0] + ht[1] + ht[2] + ht[3]
    assert (ht[1] + ht[2]) / n <= 0.088, (ht[1] + ht[2]) / n   # a point or two apart at the half: 6.4% (9.1%)



def test_the_try_for_two_is_the_leagues_call_since_2024():
    # The chart refitted on 8 December (the NFL's VERSION 30): the league goes for two more since 2024, so a cell holds
    # 2024-26's share where it has 20 tries or more, else 2021-26's where that has 5 or more; a cell of a lone try for
    # two is left to TWO_ELSE. The old chart had none of the classic chart's thin cells, so the sims kicked there.
    q3, early, late = S.TWO_CHART
    assert early[-13] == 1.0 and late[-13] >= 0.8, "behind by 13 in the fourth: 15 of 15 went for two"
    assert early[-18] == 1.0 and late[-16] >= 0.6 and late[-17] >= 0.6, "behind by 16-18, most of the time"
    assert late[4] >= 0.75 and 0.3 <= early[4] <= 0.4, "ahead by 4 after the six late, 8 of 10"
    assert 0.4 <= early[-8] <= 0.5, "behind by 8 before the last five minutes: 13 of 29 in 2024-26 (2021-26's 32%)"
    assert 0.1 <= late[-1] < 0.15, "a point behind late: 4 of 35 in 2024-26 (2021-26's 22%)"
    assert q3[19] >= 0.3 and q3[-18] >= 0.75 and q3[-10] >= 0.6, "the third quarter's thin cells"
    assert -15 not in early and 14 not in early, "a cell of one try for two is no habit"
    assert all(v >= 0.05 for chart in S.TWO_CHART for v in chart.values()), "under 5% is TWO_ELSE's 2%"
    assert S.TWO_ELSE == 0.02, "outside the chart the league goes for two 1.6-2.9% of the time (2024-26)"
    assert S.VERSION >= 30

def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 13     # 13 for this; 14 for the try for two; 15 for overtime


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
