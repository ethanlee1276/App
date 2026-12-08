"""The NFL sims throw near the goal as the league does: a throw into the end zone is caught far less often than one
short of it, a catch short of the goal is stopped short of it as often as the league's, and a throw with no route is
caught and scores near the goal as the league's do (engine/simgame EZ_ODDS, SHORT_ODDS, YAC_STOP, YAC_STOP_PLAIN,
ODDS_GOAL).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 regular seasons' throws near the goal (nflverse's air yards) the league catches a throw into the
end zone 47% of the time from 5 yards and in, 36% from 6-10 and 31-35% from 11-20, and one short of it 67-72%; the
sims' charted routes caught them 60%, 52% and 42-48%, the short ones 62-64%, and a catch short of the goal from 6-10
ran in 39% of the time where the league's do 31%. So a throw from 6-10 scored 36% of the time (the league's 28%), from
3-5 50% (42%). What is held here:
  * a charted route's throw into the end zone takes its own odds by its yards to the goal, a throw short of it its
    own, and a catch short of the goal from 6 to 20 out can be stopped short of it;
  * on the field, with the route chart's fixture, end-zone throws and short ones are caught about as often as the
    league's, and a throw scores about as often as the league's from each distance;
  * a throw with no route (college's, a receiver the chart does not know) is caught and scores near the goal about as
    often as the league's; the NFL's from 5 yards and in takes its own odds (ODDS_GOAL_LINE, 8 December: with first
    down run more often near the goal, FIRST_ZONE, its throws there came on the league's downs and scored 49% of the
    time where the league's score 45%);
  * a red-zone trip still ends in a touchdown about as often as the league's (58.5%, 3.2 trips a team-game);
  * the engine says it plays differently (VERSION 10), so every kept NFL and college game is played again.

Run directly: `python3 tests/test_the_nfl_sims_score_near_the_goal_like_the_league.py`
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
BANDS = ((1, 5), (6, 10), (11, 20))
_RUN: dict = {}


def _games(kind: str, n: int = 700):
    """The suite's match with the route chart's fixture ("routes") or without ("plain"), calibrated, played n times:
    [(records, throws' (route, air yards))]."""
    if kind not in _RUN:
        import importlib
        inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=45.5)
        if kind == "routes":
            inp["routes"] = importlib.import_module("test_sim_routes")._routes()
        m = S.Match(inp)
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
        M = m.pack()
        out = []
        for i in range(n):
            rec, rx = [], []
            S.play(random.Random(91_000 + i).random, M, [0] * (len(m.players) * S.NS), rec, rx)
            out.append((rec, rx))
        _RUN[kind] = out
    return _RUN[kind]


def _throws(games):
    """Every throw but a hail mary: (yards to the goal, air yards, route, caught, touchdown)."""
    out = []
    for rec, rx in games:
        thrown = [r for r in rec if r[7] in (S.PASS, S.INC, S.INTERCEPTED)]
        for r, (rt, air) in zip(thrown, rx):
            if not r[11] & S.F_HAIL:
                out.append((100 - r[6], air, rt, r[7] == S.PASS, r[7] == S.PASS and bool(r[11] & S.F_TD)))
    return out


def test_the_end_zone_and_the_short_throw_each_take_their_own_odds():
    assert len(S.EZ_ODDS) == len(S.SHORT_ODDS) == 5
    assert all(e > s for e, s in zip(S.EZ_ODDS, S.SHORT_ODDS)), "into the end zone is caught less often"
    assert 0.1 <= S.YAC_STOP <= 0.3 and 0.05 <= S.YAC_STOP_PLAIN <= 0.2
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "odd *= EZ_ODDS[k] if air >= ytg else SHORT_ODDS[k]" in src
    assert "if gained >= ytg and 6 <= ytg <= 20 and air < ytg:" in src
    assert S.ODDS_GOAL_LINE > S.ODDS_GOAL, "the NFL's plain throw from 5 and in is caught less often than from 6-10"
    assert "odd *= ODDS_GOAL_LINE if ytg <= 5 and not cfb else ODDS_GOAL" in src


def test_with_routes_end_zone_and_short_throws_are_caught_as_the_leagues():
    # every throw, a throwaway too (no route, no air yards: short of the end zone), as the league's attempts count
    # them; the league's (into the end zone, short of it) by band; the suite's receivers catch a little more than the
    # league's in the open field (0.67 against 0.665)
    throws = _throws(_games("routes"))
    for (lo, hi), into, short in zip(BANDS, (0.474, 0.355, 0.33), (0.668, 0.682, 0.71)):
        ez = [c for ytg, air, _rt, c, _td in throws if lo <= ytg <= hi and air >= ytg]
        sh = [c for ytg, air, _rt, c, _td in throws if lo <= ytg <= hi and air < ytg]
        assert len(ez) > 300 and len(sh) > 300, (lo, hi, len(ez), len(sh))
        got_ez, got_sh = sum(ez) / len(ez), sum(sh) / len(sh)
        assert abs(got_ez - into) < 0.07, (lo, hi, got_ez, into)      # the old odds: 0.60, 0.52, 0.42-0.48
        assert abs(got_sh - short) < 0.06, (lo, hi, got_sh, short)    # 0.62-0.64
    # a throw scores about as often as the league's from each distance
    for (lo, hi), want in zip(BANDS, (0.454, 0.279, 0.138)):
        xs = [td for ytg, _air, _rt, _c, td in throws if lo <= ytg <= hi]
        got = sum(xs) / len(xs)
        assert abs(got - want) < 0.06, (lo, hi, got, want)            # the old: 0.53, 0.36, 0.16


def test_a_throw_with_no_route_is_caught_and_scores_as_the_leagues():
    throws = _throws(_games("plain"))
    for (lo, hi), caught, want in zip(BANDS, (0.52, 0.529, 0.614), (0.454, 0.279, 0.138)):
        xs = [(c, td) for ytg, _air, _rt, c, td in throws if lo <= ytg <= hi]
        got_c = sum(c for c, _td in xs) / len(xs)
        got_td = sum(td for _c, td in xs) / len(xs)
        assert len(xs) > 800, (lo, hi, len(xs))
        assert abs(got_c - caught) < 0.06, (lo, hi, got_c, caught)
        assert abs(got_td - want) < 0.06, (lo, hi, got_td, want)


def test_a_red_zone_trip_still_scores_as_the_leagues():
    for kind in ("plain", "routes"):
        trips = tds = 0
        for rec, _rx in _games(kind):
            cur, near, scored = None, False, False
            for r in rec:
                if r[7] in SNAPS or r[7] in (S.FIELD_GOAL, S.PUNT):
                    if r[3] != cur:
                        trips += near
                        tds += near and scored
                        cur, near, scored = r[3], False, False
                    near = near or (r[7] in SNAPS and 100 - r[6] <= 20)
                    scored = scored or (r[7] in SNAPS and bool(r[11] & S.F_TD) and not r[11] & S.F_DEF)
            trips += near
            tds += near and scored
        n = 2 * len(_games(kind))
        assert 2.9 <= trips / n <= 3.6, (kind, trips / n)              # the league's 3.22
        assert 0.53 <= tds / trips <= 0.63, (kind, tds / trips)        # 0.585


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 10     # 10 for this; 11 since (tests/test_the_nfl_sims_tie_their_players_like_the_league)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
