"""The NFL sims run the ball as the league does: a run can be stuffed for a loss, a better back's extra yards come from
breaking long ones, third and short is met at the line as often as the league's, and near the goal a run is stopped
short as often as the league's (engine/simgame run_shape, RUN_K, RUN_SHIFT, STUFF_SHARE, STUFF_RATIO, BREAK_GAM,
BREAK_REF, LINE_STOP, GOAL_STOP, GOAL_REACH, STUFF_NEAR, RUN_FIELD).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 regular seasons' 34,995 designed runs (nflverse) the sims' runs lost yards on 0.4% of carries
where the league's lose them on 8.8% (3 or more to go, outside the 20), went for none on 17% (the league's 7.3%),
made third and one 84% of the time (76.5%), and scored from the 1, 2, 3 and 5 90%, 73%, 51% and 37% of the time
(55%, 42%, 31%, 25%), so a red-zone trip ended in a touchdown 63% of the time (58.5%) and a defender's box score had
almost no tackles for loss but his sacks. What is held here:
  * a back's break share grows with his yards a carry and is held to its range, and his ordinary run's mean is solved
    so the breaks, the stuffs and the rest average them;
  * in the open field a run loses yards and goes for none about as often as the league's, and the losses run one yard
    most, then two, three and more;
  * third (fourth) and one or two is made about as often as the league's, and a run near the goal scores about as
    often as the league's by its distance, so a red-zone trip ends in a touchdown as often and the field goals hold;
  * each rusher's carries still average his own yards a carry over the whole game (RUN_FIELD);
  * a defender's box score gets the league's run tackles for loss;
  * the engine says it plays differently (VERSION 9), so every kept NFL and college game is played again.

Run directly: `python3 tests/test_the_nfl_sims_run_like_the_league.py`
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

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_RUN: dict = {}


def _games(n: int = 2400):
    """The suite's match, calibrated once, played n times: (match, [records]). 2,400 games (8 December; 800 before): a
    back's yards a carry over 800 carried about 2% of chance either way, enough to cross the 7% band now and then on
    the draw alone (a second back's 0.915 on the NFL's VERSION 32, where two other blocks of 2,400 gave 0.968 and
    0.989 and VERSION 31's 0.972 and 0.986)."""
    if "games" not in _RUN:
        import importlib
        m = S.Match(importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=45.5))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=3, trials=400)
        M = m.pack()
        out = []
        for i in range(n):
            rec = []
            S.play(random.Random(90_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            out.append(rec)
        _RUN["games"] = (m, out)
    return _RUN["games"]


def _runs(games):
    """Every designed run: (yards to the goal, distance, yards, touchdown, rusher)."""
    return [(100 - r[6], r[5], r[8], bool(r[11] & S.F_TD), r[9]) for rec in games for r in rec
            if r[7] == S.RUN and not r[11] & S.F_SCRAMBLE]


def test_a_backs_break_share_grows_with_his_yards_and_his_runs_average_them():
    assert (S.RUN_K, S.RUN_SHIFT, S.STUFF_SHARE, S.STUFF_RATIO) == (3.5, 1.5, 0.085, 0.6)
    lo, mid, hi = (S.run_shape(x)[0] for x in (3.6, S.BREAK_REF, 6.0))
    assert lo < mid == S.BREAK_SHARE < hi, (lo, mid, hi)
    assert S.run_shape(2.0)[0] == S.run_shape(3.0)[0], "held at BREAK_LO"
    assert S.run_shape(9.0)[0] == S.run_shape(8.0)[0], "held at BREAK_HI"
    # the mixture averages his yards a carry: breaks from BREAK_FROM on, stuffs of one yard and a geometric more, the
    # rest the gamma's mean less the shift
    for ypr in (3.6, 4.4, 5.2):
        b, m = S.run_shape(ypr)
        stuffs = -S.STUFF_MEAN
        ordinary = (1.0 - S.STUFF_SHARE) * (m - S.RUN_SHIFT) + S.STUFF_SHARE * stuffs
        assert abs((1.0 - b) * ordinary + b * (S.BREAK_FROM + S.BREAK_MEAN) - ypr) < 1e-9, ypr
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "shapes = [run_shape(u[2] * e / RUN_FIELD) for u in us]" in src
    assert "floor(mu * gu[int(rand() * ng)] - RUN_SHIFT + 0.5)" in src, "the nearest yard, not toward zero"


def test_in_the_open_field_a_run_loses_yards_as_the_leagues_do():
    _m, games = _games()
    open_ = [y for ytg, d, y, _td, _a in _runs(games) if ytg > 20 and d >= 3]
    n = len(open_)
    assert n > 20_000
    loss = sum(1 for y in open_ if y < 0) / n
    zero = sum(1 for y in open_ if y == 0) / n
    short = sum(1 for y in open_ if 1 <= y <= 2) / n
    assert 0.07 <= loss <= 0.11, loss                   # the league's 8.8% (the old draw: 0.4%)
    assert 0.045 <= zero <= 0.095, zero                 # 7.3% (the old draw: 17%)
    assert 0.18 <= short <= 0.27, short                 # 22.1%
    # a stuff loses a yard most, then two, then three or more (the league's 43%, 25%, 32% of losses)
    lost = [y for y in open_ if y < 0]
    one, two = sum(1 for y in lost if y == -1) / len(lost), sum(1 for y in lost if y == -2) / len(lost)
    assert one > two > 0.15 and 0.35 <= one <= 0.6, (one, two)
    assert min(open_) >= -1 - S.STUFF_MOST


def test_short_yardage_and_the_goal_line_are_the_leagues():
    _m, games = _games()
    runs = _runs(games)
    for dist, want in ((1, 0.765), (2, 0.640)):
        xs = [y for ytg, d, y, _td, _a in runs if d == dist and ytg > 10]
        made = sum(1 for y in xs if y >= dist) / len(xs)
        assert len(xs) > 300 and abs(made - want) < 0.07, (dist, made, len(xs))
    # a run near the goal scores about as often as the league's (and far less than the old draw's)
    for lo, hi, want in ((1, 2, 0.514), (3, 5, 0.270), (6, 10, 0.116), (11, 20, 0.035)):
        xs = [td for ytg, _d, _y, td, _a in runs if lo <= ytg <= hi]
        got = sum(xs) / len(xs)
        assert len(xs) > 400 and abs(got - want) < max(0.07, 0.35 * want), (lo, hi, got, want)
    # a red-zone trip ends in a touchdown as often as the league's, and the field goals hold
    trips = tds = fga = 0
    for rec in games:
        cur, near, scored = None, False, False
        for r in rec:
            if r[7] in SNAPS or r[7] in (S.FIELD_GOAL, S.PUNT):
                if r[3] != cur:
                    trips += near
                    tds += near and scored
                    cur, near, scored = r[3], False, False
                near = near or (r[7] in SNAPS and 100 - r[6] <= 20)
                scored = scored or (r[7] in SNAPS and bool(r[11] & S.F_TD) and not r[11] & S.F_DEF)
                fga += r[7] == S.FIELD_GOAL
        trips += near
        tds += near and scored
    n = 2 * len(games)
    assert 2.8 <= trips / n <= 3.6, trips / n           # the league's 3.22 a team-game
    assert 0.54 <= tds / trips <= 0.64, tds / trips     # 0.585 (the old draw: 0.632)
    assert 1.75 <= fga / n <= 2.35, fga / n             # 2.04


def test_each_rusher_still_averages_his_own_yards_a_carry():
    m, games = _games()
    yds, car = defaultdict(int), defaultdict(int)
    for ytg, d, y, td, a in _runs(games):
        yds[a] += y
        car[a] += 1
    seen = 0
    for o in (0, 1):
        for u in m.rush[o]:
            # the backs: a passer's runs keep less of his open field's (his sneaks; RUN_FIELD's 0.80-0.84), and on 800
            # games his carries stayed under the 2,000 this asked; on 2,400 they pass it
            if car[u[0]] < 2_000 or u[0] in (m.qb[0], m.qb[1]):
                continue
            want = u[2] * m.eff[o]
            got = yds[u[0]] / car[u[0]]
            assert abs(got / want - 1.0) < 0.07, (m.players[u[0]][0], got, want)
            seen += 1
    assert seen >= 4


def test_a_defenders_box_gets_the_leagues_run_tackles_for_loss():
    m, games = _games()
    rng = random.Random(5).random
    m.seat_defense()                                     # after the games, as the run does
    assert m.defense[0] and m.defense[1]
    tfl = sacks = 0
    i_tfl, i_sacks = S.DEF_STATS.index("tfl"), S.DEF_STATS.index("sacks")
    for rec in games[:200]:
        plays = [list(r) for r in rec]
        box = S.credit_defense(m, plays, rng)
        for line in box.values():
            tfl += line[i_tfl]
            sacks += line[i_sacks]
    n = 2 * 200
    # a sack counts as one too; the league's designed runs lose yards 2.25 times a team-game (9.3% of 24.2)
    run_tfl = (tfl - sacks) / n
    assert 1.5 <= run_tfl <= 3.0, run_tfl


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 9      # 9 for this; 10 since (tests/test_the_nfl_sims_score_near_the_goal_like_the_league)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
