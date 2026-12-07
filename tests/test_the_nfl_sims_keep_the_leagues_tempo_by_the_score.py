"""The NFL sims keep the league's tempo by the score: a side behind snaps sooner and a side ahead later all through the
second half, the hurry of the last minutes runs at the league's pace and waits on the timeouts a side holds, a side
behind by a score with a few minutes left huddles as the league's do, and a side still runs the league's snaps
(engine/simgame TEMPO_SHIFT, HURRY_RO, HURRY_SPREAD, HURRY_TO, MILK_RO, MILK_SPREAD, RUNOFF).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 regular seasons (nflverse: two snaps in a row by the same offence, the first a run or a completed
pass that stayed in bounds and kept the ball, nothing between them) a level side's snaps come 38.3 seconds apart; a
side behind by 17 or more snaps 1.7 seconds sooner in the third quarter and 6 sooner early in the fourth, one ahead
by 17 or more 1-4 later. The sims took the same 39 seconds at every score until the last minutes, then hurried every
snap in 16 where the league's hurry takes 19-23 (26 in the two minutes before the half), a side behind by a score
with two to five minutes left included (the league's huddle: 36). What is held here:
  * the tempo is a table by the window and the score, the hurry waits on two timeouts but in the game's last two
    minutes, a side ahead in the last five runs the clock down, and college keeps its own clock to the bit;
  * on the field, with the suite's match, each window's gap by the score sits near the league's against a level
    first half, the hurry runs at the league's pace by the timeouts held, and a side behind by a score with two to
    five minutes left is not hurried;
  * a side still runs the league's snaps, and they spread as the league's do;
  * the engine says it plays differently (VERSION 12), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_score.py`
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
# the league's gap from snap to snap (seconds) by the window and the offence's score (behind by 17 or more, 9-16,
# 1-8, level, ahead by 1-8, 9-16, 17 or more): the first half to its last two minutes, the third quarter, the fourth
# with more than ten minutes left, five to ten, two to five (2024-26 regular seasons, nflverse)
LEAGUE = {"H1": (37.5, 38.1, 38.2, 38.3, 38.8, 38.9, 39.8), "Q3": (36.6, 38.1, 38.5, 39.0, 38.6, 38.8, 39.5),
          "Q4a": (32.2, 36.8, 38.2, 39.2, 39.2, 39.8, 41.0), "Q4b": (31.7, 32.2, 38.2, 39.9, 40.1, 41.6, 42.7),
          "Q4c": (30.7, 26.0, 35.8, 40.1, 42.4, 43.8, 43.4)}
LEVEL = 38.3
_RUN: dict = {}


def _bin(sd: int) -> int:
    if sd < 0:
        return 0 if sd <= -17 else 1 if sd <= -9 else 2
    return 3 if sd == 0 else 4 if sd <= 8 else 5 if sd <= 16 else 6


def _window(q: int, clock: int):
    if q == 1 or (q == 2 and clock > 120):
        return "H1"
    if q == 2:
        return "half"
    if q == 3:
        return "Q3"
    if q == 4:
        return "Q4a" if clock > 600 else "Q4b" if clock > 300 else "Q4c" if clock > 120 else "end"
    return None


def _games(n: int = 1500):
    """The suite's match, calibrated, played n times: each side's snaps, and every snap-to-snap gap after a running
    clock by (window, score bin), the hurry's by the timeouts the offence held."""
    if "games" not in _RUN:
        import importlib
        m = S.Match(importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=45.5))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
        M = m.pack()
        gaps, snaps = {}, []
        for i in range(n):
            rec = []
            S.play(random.Random(200_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            per = [0, 0]
            held, q_at = [3, 3], 1
            for j, r in enumerate(rec):
                if r[0] != q_at:
                    held, q_at = ([3, 3] if r[0] == 3 else [2, 2] if r[0] == 5 else held), r[0]
                if r[7] == S.TIMEOUT:
                    held[r[3]] = r[8]
                if r[7] in SNAPS and not r[11] & S.F_HAIL:
                    per[r[3]] += 1
                p = rec[j - 1] if j else None
                if (p is None or r[7] not in SNAPS or p[7] not in (S.RUN, S.PASS) or p[3] != r[3] or p[0] != r[0]
                        or p[11] & (S.F_OOB | S.F_TD | S.F_TURN | S.F_HAIL | S.F_SAFETY)):
                    continue
                o = r[3]
                sd = (p[12] - p[13]) if o == 1 else (p[13] - p[12])
                w = _window(r[0], r[1])
                if w is None:
                    continue
                gaps.setdefault((w, _bin(sd)), []).append(p[1] - r[1])
                if w in ("half", "end") and (w == "half" or sd < 0):
                    gaps.setdefault((w, "held2" if held[o] >= 2 else "held01"), []).append(p[1] - r[1])
            snaps += per
        _RUN["games"] = (gaps, snaps)
    return _RUN["games"]


def test_the_tempo_is_a_table_and_the_hurry_waits_on_timeouts():
    assert len(S.TEMPO_SHIFT) == 5 and all(len(row) == 7 for row in S.TEMPO_SHIFT)
    for row in S.TEMPO_SHIFT[2:4]:
        assert row[0] < -5 and row[6] > 2, "in the fourth a side far behind hurries, one far ahead slows"
        assert list(row[2:]) == sorted(row[2:]), "slower the further ahead"
    assert S.TEMPO_SHIFT[3][1] < -5, "behind by 9-16 with five to ten minutes left: the league's 32 seconds"
    # the hurry's gap is its runoff and the play: the league's 21-22 seconds a snap with one timeout or none,
    # 27-28 with two or three
    mid = S.HURRY_RO + (S.HURRY_SPREAD - 1) / 2
    assert 14 <= mid <= 19 and 3 <= S.HURRY_TO <= 7 and 34 <= S.MILK_RO + (S.MILK_SPREAD - 1) / 2 <= 39
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "ro = hurry_ro + int(hurry_spread * rand()) + (hurry_to if to[o] >= 2 and (q == 2 or clock > 120)" in src
    assert "elif hurry and (q != 4 or clock <= 120 or diff <= -9):" in src
    assert "elif milk and q == 4 and clock <= 300:" in src
    # college keeps its clock: the same draws, so the same games to the bit
    assert "                    ro = 6 + int(8 * rand())\n" in src
    assert "                    ro = 33 + int(6 * rand())\n" in src


def test_college_football_keeps_its_clock_to_the_bit():
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5)
    keep = (S.TEMPO_SHIFT, S.HURRY_RO, S.HURRY_TO, S.MILK_RO, S.RUNOFF)
    out = {}
    for league in ("cfb", "nfl"):
        out[league] = []
        for moved in (False, True):
            if moved:
                S.TEMPO_SHIFT = tuple(tuple(x + 9.0 for x in row) for row in keep[0])
                S.HURRY_RO, S.HURRY_TO, S.MILK_RO, S.RUNOFF = 2, 0, 20, 33.0
            try:
                m = S.Match(dict(inp, league=league))
                M = m.pack()
                recs = []
                for i in range(6):
                    rec = []
                    S.play(random.Random(77 + i).random, M, [0] * (len(m.players) * S.NS), rec)
                    recs.append(rec)
                out[league].append(recs)
            finally:
                S.TEMPO_SHIFT, S.HURRY_RO, S.HURRY_TO, S.MILK_RO, S.RUNOFF = keep
    assert out["cfb"][0] == out["cfb"][1], "college plays the same games whatever the NFL's tempo"
    assert out["nfl"][0] != out["nfl"][1], "the NFL's games move with it"


def test_on_the_field_each_windows_gap_follows_the_score_as_the_leagues():
    gaps, _snaps = _games()
    level = statistics.fmean(gaps[("H1", 3)])
    assert 36.0 <= level <= 39.5, level                                      # the league's 38.3
    seen = 0
    for w, row in LEAGUE.items():
        for b, want in enumerate(row):
            xs = gaps.get((w, b), [])
            if len(xs) < 300 or (w == "Q4c" and b not in (2, 3)):       # behind by 9+ or ahead: the hurry, the milk
                continue
            got = statistics.fmean(xs) - level
            assert abs(got - (want - LEVEL)) < 1.6, (w, b, round(got, 1), round(want - LEVEL, 1), len(xs))
            seen += 1
    assert seen >= 25, seen
    fm = lambda k: statistics.fmean(gaps[k])                                  # noqa: E731
    assert fm(("Q4a", 3)) - fm(("Q4a", 0)) > 4.5, "far behind early in the fourth: the league's 7 seconds sooner"
    assert fm(("Q4b", 3)) - fm(("Q4b", 1)) > 5.0, "behind by 9-16 with five to ten left: 7.7 sooner"
    assert fm(("Q4c", 2)) > 32.0, "behind by a score with two to five minutes left: the league's 36 (the old sims 17)"
    assert min(fm(("Q4c", b)) for b in (4, 5, 6)) > 40.0, "ahead with five minutes left: 42-44"


def test_the_hurry_runs_at_the_leagues_pace():
    gaps, _snaps = _games()
    half = [x for b in range(7) for x in gaps.get(("half", b), [])]
    end = [x for b in (0, 1, 2) for x in gaps.get(("end", b), [])]
    assert len(half) > 1000 and 23.0 <= statistics.fmean(half) <= 30.0, statistics.fmean(half)    # 26.3 (old 15.6)
    assert len(end) > 600 and 20.0 <= statistics.fmean(end) <= 26.5, statistics.fmean(end)       # 19-23 (old 16)
    held = statistics.fmean(gaps[("half", "held2")])
    assert 25.0 <= held <= 30.5, held                                         # two timeouts or more: 27-28
    short = gaps.get(("end", "held01"), [])
    assert len(short) > 300 and 19.0 <= statistics.fmean(short) <= 25.0, statistics.fmean(short)  # one or none: 21-22


def test_a_side_still_runs_the_leagues_snaps():
    _gaps, snaps = _games()
    mean, sd = statistics.fmean(snaps), statistics.pstdev(snaps)
    # the league's 60.6-61.4; since VERSION 21 a side behind goes for it on fourth down where it punted
    # (GO_SCORE), about 0.2 snaps more a side (the sims' 61.9, then 62.1-62.2)
    assert 59.5 <= mean <= 62.4, mean
    assert 7.3 <= sd <= 9.2, sd                                                # 7.9-8.3


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 12     # 12 for this; 13 since (tests/test_the_nfl_sims_end_close_games_like_the_league)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
