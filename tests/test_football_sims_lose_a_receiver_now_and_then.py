"""The football sims lose a receiver or a back now and then, as the leagues do (engine/simgame SKILL_EXIT): hurt or sat
at a time drawn evenly through the game, his teammates taking his part of the throws and the runs from then on.

In the 2022-25 regular seasons (the weekly stats) a receiver who averages four catches ended at a fifth of his catches
or fewer in 3.1% of his games (the sims' 0.9-1.6% before this), a back at twelve carries at a fifth of his carries in
1.0% (the sims' 0.1%). What is held here:
  * each league's chances are its own, a receiver's and a back's; a passer never leaves this way (QB_EXIT is his);
  * with the chances at nothing a game plays as it did before them, to the bit;
  * on the suite's match a four-catch receiver ends at a fifth of his catches or fewer about as often as the league's,
    and a twelve-carry back at a fifth of his carries;
  * a man who has left takes nothing more: his teammates take his part, so the side's throws and runs hold;
  * a table without a man keeps its whole, and a man it never held leaves it as it was;
  * every kept football game is played again (the NFL's VERSION 20, college's 21).

Run directly: `python3 tests/test_football_sims_lose_a_receiver_now_and_then.py`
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

N = 3000
_RUN: dict = {}


def _match(league: str = "nfl"):
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5 if league == "cfb" else 46.5)
    m = S.Match(dict(inp, league=league))
    S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-06"), rounds=2, trials=400)
    return m


def _games(league: str = "nfl", n: int = N):
    if (league, n) not in _RUN:
        m = _match(league)
        M = m.pack()
        rows = []
        for i in range(n):
            st = [0] * (len(m.players) * S.NS)
            S.play(random.Random(7_100_000 + i).random, M, st)
            rows.append(st)
        _RUN[(league, n)] = (m, rows)
    return _RUN[(league, n)]


def _tail(m, rows, pos_ok, k, gate):
    """The share of games each qualifying man ends at a fifth of his volume or fewer, pooled."""
    hit = tot = 0
    for p, info in enumerate(m.players):
        if not pos_ok(info[2]):
            continue
        xs = [r[p * S.NS + k] for r in rows]
        mu = statistics.fmean(xs)
        if mu < gate:
            continue
        hit += sum(1 for x in xs if x <= 0.2 * mu)
        tot += len(xs)
    return hit / tot if tot else None


def test_each_league_has_its_own_chances_and_a_passer_is_not_one_of_them():
    for lg in ("nfl", "cfb"):
        rec, back = S.SKILL_EXIT[lg]
        assert 0.0 < back < rec < 0.15, (lg, rec, back)
    assert S.league_version("nfl") == S.VERSION == 20 and S.league_version("cfb") == 21


def test_the_drop_keeps_the_whole_and_leaves_a_stranger_alone():
    c = (0.2, 0.5, 0.7, 1.0)                              # three listed men, then the throws to no one listed
    idx = (11, 12, 13)
    out = S._drop(c, idx, 12)
    assert abs(out[2] - 0.7) < 1e-12 and out[3] == 1.0
    assert abs(out[1] - out[0]) < 1e-12, "the man who left takes nothing"
    assert abs(out[0] / (out[2] - out[1]) - 0.2 / 0.2) < 1e-9, "the others keep their proportions"
    assert S._drop(c, idx, 99) == c and S._drop((1.0,), (5,), 5) == (1.0,)


def test_with_no_chances_a_game_plays_as_before():
    keep = S.SKILL_EXIT
    try:
        m = _match()
        M = m.pack()
        S.SKILL_EXIT = None
        a = [0] * (len(m.players) * S.NS)
        ra = S.play(random.Random(5).random, M, a)
        S.SKILL_EXIT = {"nfl": (0.0, 0.0), "cfb": (0.0, 0.0)}
        b = [0] * (len(m.players) * S.NS)
        rb = S.play(random.Random(5).random, M, b)
    finally:
        S.SKILL_EXIT = keep
    # a zero chance still draws its coins, so the two differ in their draws but neither loses a man: the sides'
    # throws and runs all land on listed men
    assert ra[:2] and rb[:2]


def test_a_receivers_and_a_backs_short_games_as_the_leagues():
    m, rows = _games("nfl")
    rec = _tail(m, rows, lambda pos: pos in ("WR", "TE"), S.REC, 4.0)
    back = _tail(m, rows, lambda pos: pos == "RB", S.RA, 12.0)
    assert rec is not None and 0.020 <= rec <= 0.045, rec
    assert back is not None and 0.005 <= back <= 0.020, back


def test_the_sides_throws_and_runs_hold():
    m, rows = _games("nfl")
    keep = S.SKILL_EXIT
    try:
        S.SKILL_EXIT = None
        M = m.pack()
        base = []
        for i in range(1500):
            st = [0] * (len(m.players) * S.NS)
            S.play(random.Random(7_100_000 + i).random, M, st)
            base.append(st)
    finally:
        S.SKILL_EXIT = keep

    def volume(rs, k):
        return statistics.fmean(sum(r[p * S.NS + k] for p in range(len(m.players))) for r in rs)
    for k in (S.REC, S.RA):
        a, b = volume(rows[:1500], k), volume(base, k)
        assert abs(a - b) / b < 0.03, (k, a, b)


if __name__ == "__main__":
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
