"""The NFL sims tie a game's players together as the league's do: a side's run or pass call follows the league's by the
quarter and the score, the lead back gives way to his backups in a fourth-quarter blowout, and each back's part of his
side's runs moves from game to game (engine/simgame SCRIPT, REST_LEAD, `_rested`, BACK_SD, `_swing_backs`).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
The sims' builder prices a same-game parlay off how a game's numbers move together. Against the 2023-25 regular
seasons (nflverse; each player's yards about his own team-season's, the margin about the closing spread) the league's
passer and lead receiver move together +0.50, the lead back's rushing yards with the margin +0.28; the sims' back moved
with it +0.46. Three reasons: the hand-set script ran a side ahead by 17 in the third quarter on 73% of its snaps (the
league's 51%); the lead back kept his share all game, where the league's take 30% of the runs in a fourth-quarter
blowout and 57% before it; and his share of the runs never moved from game to game but by chance (0.107 a game, the
league's 0.17 about his own last four). What is held here:
  * the script is a table by quarter and score, and the suite's match calls the pass about as often as the league's in
    every cell it reaches;
  * in a fourth-quarter blowout the lead back keeps REST_LEAD of his share, the others take the rest, and each back's
    share is drawn each game, the whole kept and a passer's designed runs his own;
  * on the field his share of the runs swings more than chance moves it, and the game's ties sit near the league's;
  * the engine says it plays differently (VERSION 11), so every kept NFL and college game is played again.

Run directly: `python3 tests/test_the_nfl_sims_tie_their_players_like_the_league.py`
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

DROP = (S.PASS, S.INC, S.INTERCEPTED, S.SACKED)
# the league's dropback rate by quarter (1-2, 3, 4) and the score (behind by 17 or more, 9-16, 1-8, level, ahead by
# 1-8, 9-16, 17 or more), the last two minutes of each half left out (2024-26 regular seasons, nflverse)
LEAGUE = {"H1": (0.599, 0.590, 0.573, 0.564, 0.568, 0.569, 0.539),
          "Q3": (0.666, 0.615, 0.575, 0.564, 0.558, 0.533, 0.491),
          "Q4": (0.778, 0.819, 0.644, 0.595, 0.503, 0.393, 0.295)}
_RUN: dict = {}


def _bin(sd: int) -> int:
    if sd < 0:
        return 0 if sd <= -17 else 1 if sd <= -9 else 2
    return 3 if sd == 0 else 4 if sd <= 8 else 5 if sd <= 16 else 6


def _games(n: int = 1200):
    """The suite's match, calibrated, played n times: (match, [(records, box)])."""
    if "games" not in _RUN:
        import importlib
        m = S.Match(importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=45.5))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=4, trials=400)
        M = m.pack()
        out = []
        for i in range(n):
            rec = []
            st = [0] * (len(m.players) * S.NS)
            a, h, *_ = S.play(random.Random(190_000 + i).random, M, st, rec)
            out.append((rec, st, a, h))
        _RUN["games"] = (m, out)
    return _RUN["games"]


def _corr(xs, ys):
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)
    return cov / (statistics.pstdev(xs) * statistics.pstdev(ys))


def test_the_script_is_a_table_and_the_rest_and_the_swing_keep_the_whole():
    assert len(S.SCRIPT) == 3 and all(len(row) == 7 for row in S.SCRIPT)
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert "if diff <= -14:" not in src, "the hand-set second-half rule is gone"
    assert S.REST_LEAD[0] < S.REST_LEAD[1] < 1.0 and 0.1 <= S.BACK_SD <= 0.5
    players = [["A Back", 0, "RB"], ["A Second", 0, "RB"], ["A Passer", 0, "QB"]]
    us = [[0, 0.6, 4.4, 1.0], [1, 0.25, 4.1, 1.0], [2, 0.15, 5.2, 2.0]]
    cum, cumz = S._rested(us, players, 0.5)
    shares = [cum[0], cum[1] - cum[0], 1.0 - cum[1]]
    assert abs(shares[0] - 0.3) < 1e-9, "the lead back keeps half his share"
    assert abs(shares[1] / shares[2] - 0.25 / 0.15) < 1e-9, "the others take the rest in their own proportion"
    assert cum[-1] == cumz[-1] == 1.0
    # the swing keeps the whole and leaves a passer's share as it was
    rng = random.Random(3).random
    base = (0.6, 0.85, 1.0)
    for _ in range(50):
        (c,) = S._swing_backs([base], (S.BACK_SD, S.BACK_SD, 0.0), rng)
        assert c[-1] == 1.0 and abs((c[2] - c[1]) - 0.15) < 0.15
        assert all(x <= y + 1e-12 for x, y in zip(c, c[1:]))


def test_the_pass_call_follows_the_leagues_by_quarter_and_score():
    m, games = _games()
    agg: dict = {}
    for rec, _st, _a, _h in games:
        home = away = 0
        for r in rec:
            q, clk, o, kind, fl = r[0], r[1], r[3], r[7], r[11]
            sd = (home - away) if o == 1 else (away - home)
            home, away = r[12], r[13]
            if q > 4 or kind not in (S.RUN,) + DROP or fl & S.F_HAIL or (q in (2, 4) and clk <= 120):
                continue
            cell = agg.setdefault(("H1" if q <= 2 else f"Q{q}", _bin(sd)), [0, 0])
            cell[0] += 1
            cell[1] += bool(kind in DROP or fl & S.F_SCRAMBLE)
    seen = 0
    for (qn, b), (n, k) in agg.items():
        if n >= 600:
            seen += 1
            # 0.06, or three and a half of a small cell's own noise (600-800 calls: 0.018-0.02; since VERSION 21
            # the first half's side behind by 17 or more read 0.62-0.66 of 660-790 calls, the league's 0.60; at
            # VERSION 29 0.663 of 800 here and 0.618 of 4,796 on 6,000 games, so its cell was moved by the gap)
            se = (LEAGUE[qn][b] * (1.0 - LEAGUE[qn][b]) / n) ** 0.5
            assert abs(k / n - LEAGUE[qn][b]) < max(0.06, 3.5 * se), (qn, b, k / n, LEAGUE[qn][b], n)
    assert seen >= 12, seen
    # ahead by 17 in the third quarter a side still throws half the time (the hand-set script: 27%)
    n, k = agg.get(("Q3", 6), (0, 0))
    assert n >= 300 and k / n > 0.38, (n, k)


def test_the_lead_back_gives_way_late_in_a_blowout_and_his_share_swings():
    m, games = _games()
    idx = {p[0]: i for i, p in enumerate(m.players)}
    lead = {0: idx["AWY Back"], 1: idx["HOM Back"]}
    early, late = [0, 0], [0, 0]
    shares = {0: [], 1: []}
    for rec, st, _a, _h in games:
        home = away = 0
        for r in rec:
            q, o, kind, fl = r[0], r[3], r[7], r[11]
            sd = (home - away) if o == 1 else (away - home)
            home, away = r[12], r[13]
            if kind != S.RUN or fl & S.F_SCRAMBLE or r[9] < 0 or m.players[r[9]][2] == "QB" or q > 4:
                continue
            cell = late if q == 4 and abs(sd) >= 17 else early if q <= 2 else None
            if cell is not None:
                cell[0] += 1
                cell[1] += r[9] == lead[o]
        for side in (0, 1):
            backs = [i for i, p in enumerate(m.players) if p[1] == side and p[2] != "QB"]
            runs = sum(st[i * S.NS + S.RA] for i in backs)
            if runs >= 10:
                shares[side].append(st[lead[side] * S.NS + S.RA] / runs)
    ratio = (late[1] / late[0]) / (early[1] / early[0])
    assert late[0] >= 300 and 0.4 <= ratio <= 0.7, (late, early, ratio)    # the league's 0.30 of 0.575: 0.52
    for side in (0, 1):
        sd = statistics.pstdev(shares[side])
        assert sd > 0.115, (side, sd)                                       # chance alone: 0.107; the league's 0.17


def test_the_games_ties_sit_near_the_leagues():
    m, games = _games()
    idx = {p[0]: i for i, p in enumerate(m.players)}
    for code, side in (("AWY", 0), ("HOM", 1)):
        qb = [st[idx[f"{code} Quarterback"] * S.NS + S.PY] for _r, st, _a, _h in games]
        wr = [st[idx[f"{code} Receiver 1"] * S.NS + S.RECY] for _r, st, _a, _h in games]
        rb = [st[idx[f"{code} Back"] * S.NS + S.RY] for _r, st, _a, _h in games]
        mg = [(h - a) if side else (a - h) for _r, _st, a, h in games]
        pts = [h if side else a for _r, _st, a, h in games]
        assert 0.38 <= _corr(qb, wr) <= 0.66, (code, _corr(qb, wr))      # the league's +0.50
        assert 0.15 <= _corr(rb, mg) <= 0.47, (code, _corr(rb, mg))      # +0.28 (the sims had +0.46)
        assert 0.55 <= _corr(pts, mg) <= 0.78, (code, _corr(pts, mg))    # +0.65
        assert -0.3 <= _corr(qb, rb) <= 0.05, (code, _corr(qb, rb))      # -0.10


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 11     # 11 for this; 12 since (tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_score)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
