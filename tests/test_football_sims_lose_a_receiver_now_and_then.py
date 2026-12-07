"""The football sims lose a receiver or a back now and then, as the leagues do (engine/simgame SKILL_EXIT): hurt or sat
at a time drawn evenly through the game, his teammates taking his part of the throws and the runs from then on.

In the 2022-25 regular seasons (the weekly stats, men with eight games or more) a receiver who averages four catches
ended at a fifth of his catches or fewer in 2.5% of his games and at a fifth of his targets in 1.5% (the sims' 1.8% and
0.8% before this), a back at twelve carries at a fifth of his carries in 1.2% (the sims' 0.3%), while their spreads
game to game (catches 1.10 times their mean, targets 1.20, carries 1.98) were the sims' already: so with the exits
each man swings a little less otherwise (SKILL_SWING). What is held here:
  * the NFL's chances, a receiver's and a back's, each man's by his position; a passer never leaves this way (QB_EXIT
    is his), nor a side's one listed runner or catcher; college's games, not measured here, play as they did;
  * with the chances at nothing a game plays as it did before them, to the bit;
  * on the suite's match a four-catch receiver ends at a fifth of his catches or fewer about as often as the league's,
    and a twelve-carry back at a fifth of his carries, their spreads still the league's;
  * the NFL's own swings sit beside its exits, narrower than the shared ones college keeps;
  * a man who has left takes nothing more: his teammates take his part (a back's runs go to the other backs, never
    the passer), so the side's throws and runs hold;
  * a table without a man keeps its whole, and a man it never held leaves it as it was;
  * the calibration hands a man back what his own exits cost him and takes from his teammates what theirs pay them
    (_exit_keep), the side's whole unchanged, so his mean stays the board's;
  * every kept NFL game is played again (VERSION 21), and college's (its 22: a back leaves 5% of his games, its
    receivers, whose short games its sims already give more often than the league's, never).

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


def test_the_nfls_chances_by_position_and_a_passer_is_not_one_of_them():
    rec, back = S.SKILL_EXIT["nfl"]
    assert 0.0 < rec < 0.1 and 0.0 < back < 0.1, (rec, back)
    c_rec, c_back = S.SKILL_EXIT["cfb"]
    assert c_rec == 0.0 and 0.0 < c_back < 0.1, "college: its backs leave, its receivers never"
    assert S.league_version("nfl") == S.VERSION >= 21 and S.league_version("cfb") == 22
    m = _match()
    xs = m.exits()
    assert len(xs) == 2
    for o in (0, 1):
        men = dict(xs[o])
        assert m.qb[o] not in men and m.qb2[o] not in men
        for p, h in men.items():
            assert h == (back if m.players[p][2] in S.BACKS else rec), (m.players[p], h)
        listed = {u[0] for u in m.rush[o]} | {r[0] for r in m.rec[o]}
        assert set(men) <= listed and len(men) >= 4
    c = _match("cfb")
    for o, men in enumerate(c.exits()):
        assert men and all(c.players[p][2] in S.BACKS and h == c_back for p, h in men), men
    assert "cfb" not in S.SKILL_SWING, "college keeps the shared swings"


def test_the_drop_keeps_the_whole_and_leaves_a_stranger_alone():
    c = (0.2, 0.5, 0.7, 1.0)                              # three listed men, then the throws to no one listed
    idx = (11, 12, 13)
    out = S._drop(c, idx, 12)
    assert abs(out[2] - 0.7) < 1e-12 and out[3] == 1.0
    assert abs(out[1] - out[0]) < 1e-12, "the man who left takes nothing"
    assert abs(out[0] / (out[2] - out[1]) - 0.2 / 0.2) < 1e-9, "the others keep their proportions"
    assert S._drop(c, idx, 99) == c and S._drop((1.0,), (5,), 5) == (1.0,)
    # the runs: a passer's part (21) stays his, the leaving back's (22) goes to the other back (23)
    u = (0.1, 0.7, 1.0)
    out = S._drop(u, (21, 22, 23), 22, keep=(21,))
    assert abs(out[0] - 0.1) < 1e-12 and abs(out[1] - 0.1) < 1e-12 and out[2] == 1.0
    # the last back stays in: no one but the passer is left to take his part
    assert S._drop((0.1, 1.0), (21, 22), 22, keep=(21,)) == (0.1, 1.0)


def test_with_no_chances_a_game_plays_as_before():
    keep = S.SKILL_EXIT
    m = _match()
    try:
        S.SKILL_EXIT = None
        M0 = m.pack()
        S.SKILL_EXIT = {"nfl": (0.0, 0.0)}
        M1 = m.pack()
    finally:
        S.SKILL_EXIT = keep
    assert M0[-2] == () and not any(M1[-2]), "a chance of nothing draws nothing"
    for seed in range(5):
        a, b = [0] * (len(m.players) * S.NS), [0] * (len(m.players) * S.NS)
        ra, rb = [], []
        assert S.play(random.Random(seed).random, M0, a, ra) == S.play(random.Random(seed).random, M1, b, rb)
        assert a == b and ra == rb
    # and college's games draw as they did with the NFL's switched on or off (its own exits held apart)
    c = _match("cfb")
    try:
        S.SKILL_EXIT = None
        C0 = c.pack()
        S.SKILL_EXIT = {"nfl": keep["nfl"]}
        C1 = c.pack()
    finally:
        S.SKILL_EXIT = keep
    for seed in range(3):
        a, b = [0] * (len(c.players) * S.NS), [0] * (len(c.players) * S.NS)
        assert S.play(random.Random(seed).random, C0, a) == S.play(random.Random(seed).random, C1, b) and a == b


def test_a_receivers_and_a_backs_short_games_as_the_leagues():
    m, rows = _games("nfl")
    rec = _tail(m, rows, lambda pos: pos in ("WR", "TE"), S.REC, 4.0)
    back = _tail(m, rows, lambda pos: pos == "RB", S.RA, 12.0)
    assert rec is not None and 0.015 <= rec <= 0.035, rec                 # the league's 2.5%, the sims' 1.8% before
    assert back is not None and 0.005 <= back <= 0.020, back
    # college: its twelve-carry back at a fifth of his carries 1.5% of his games (its sims' 0.3% before)
    c, crows = _games("cfb")
    cback = _tail(c, crows, lambda pos: pos == "RB", S.RA, 12.0)
    assert cback is not None and 0.007 <= cback <= 0.030, cback


def test_the_nfls_swings_sit_beside_its_exits():
    lo, hi, back = S.SKILL_SWING["nfl"]
    assert 0.0 <= lo < S.TGT_SD_LO and lo < hi < S.TGT_SD_HI and 0.0 < back < S.BACK_SD
    m, rows = _games("nfl")
    swing = m.pack()[15]
    assert all(x in (0.0, back) for side in swing for x in side), "the NFL's backs swing by its own"
    assert abs(S.target_swing(S.TGT_FULL, lo, hi) - lo) < 1e-12 and abs(S.target_swing(0.0, lo, hi) - hi) < 1e-12
    c = _match("cfb")
    assert all(x in (0.0, S.BACK_SD) for side in c.pack()[15] for x in side), "college keeps the shared swing"
    # their spreads stay the league's: a four-catch receiver's catches 1.10 times their mean, a back's carries 1.98
    vms = []
    for p, info in enumerate(m.players):
        xs = [r[p * S.NS + (S.REC if info[2] in ("WR", "TE") else S.RA)] for r in rows]
        mu = statistics.fmean(xs)
        if (info[2] in ("WR", "TE") and mu >= 4.0) or (info[2] == "RB" and mu >= 12.0):
            vms.append((info[2], statistics.pvariance(xs) / mu))
    assert vms and all((0.9 <= v <= 1.4) if pos != "RB" else (1.6 <= v <= 2.5) for pos, v in vms), vms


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


def test_the_calibration_hands_back_what_the_exits_move():
    m = _match()
    for o in (0, 1):
        k_rec, k_run = S._exit_keep(m, o)
        # the side's whole stays: the parts weighted by the shares sum to the shares
        for rows, k in ((m.rec[o], k_rec), ([u for u in m.rush[o] if u[0] not in (m.qb[o], m.qb2[o])], k_run)):
            have = sum(r[1] for r in rows)
            after = sum(r[1] * k[r[0]] for r in rows)
            assert abs(after - have) < 1e-9, (have, after)
        backs = sorted(((u[1], u[0]) for u in m.rush[o] if u[0] not in (m.qb[o], m.qb2[o])), reverse=True)
        lead, second = backs[0][1], backs[1][1]
        assert k_run[lead] < 1.0 < k_run[second], "the lead back's exits cost him; his backup gains by them"
        top = max(m.rec[o], key=lambda r: r[1])[0]
        assert k_rec[top] < 1.0
    keep = S.SKILL_EXIT
    try:
        S.SKILL_EXIT = None
        assert S._exit_keep(m, 0) == ({}, {})
    finally:
        S.SKILL_EXIT = keep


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
