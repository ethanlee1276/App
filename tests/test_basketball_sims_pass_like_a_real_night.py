"""The NBA sims pass like a real night: each man's share of his side's assists is drawn each game, and each side's
assisted share of its made shots (engine/simcourt NIGHT_AST, NIGHT_SIDE, Rules.night), so a passer's assists move from
night to night as the league's do; college basketball and the WNBA play as they did, and only the NBA's kept games are
played again (league_version).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2023-26 NBA regular seasons' box scores, each about its own over the 10 games either side and past a fixed
share's own coin flips, a 28-minute man's share of his side's assists moves 0.203 night to night (as much where the
club's whole rotation played) and a side's assisted share of its made shots 0.072; the sims' moved 0.174 and nothing,
so a passer's assists spread 1.06-1.08 times their mean where the league's spread 1.15-1.16. What is held here:
  * the draws are the NBA's alone and move only the assists (who gets them, and how many of the made shots are
    assisted; every shot, point and rebound as it was);
  * college's and the WNBA's games play to the bit as before them;
  * on the suite's NBA game, from the same seeds with the draws and without, a starter's share of his side's assists
    and a side's assisted share move as the league's do, a rotation man's assists spread wider, and his points and
    rebounds keep their spread;
  * only the NBA's kept games are played again (league_version: the NBA's 4, college's and the WNBA's 3).

Run directly: `python3 tests/test_basketball_sims_pass_like_a_real_night.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simcourt as C  # noqa: E402

_RUN: dict = {}


def _games(night: tuple, n: int = 2000) -> dict:
    """The suite's NBA game, calibrated once, played n times from the same seeds with the draws at ``night`` (a man's,
    his side's): each rotation man's minutes, assists, points and rebounds a game; the sides' assists and made
    shots."""
    if night not in _RUN:
        import importlib
        if "M" not in _RUN:
            m = C.Match(importlib.import_module("test_sim_basketball")._inputs())
            C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=2, trials=300)
            _RUN["m"], _RUN["M"] = m, m.pack()
        m, M = _RUN["m"], _RUN["M"]
        keep = (C.NIGHT_AST, C.NIGHT_SIDE)
        C.NIGHT_AST, C.NIGHT_SIDE = night
        rows = {p: [] for p in range(len(m.players))}
        sides = []
        try:
            for i in range(n):
                st = [0] * (len(m.players) * C.NS)
                C.play(random.Random(5_100_000 + i).random, M, st)
                for p in rows:
                    b = p * C.NS
                    rows[p].append((st[b + C.MIN] / 60.0, st[b + C.AST], st[b + C.PTS], st[b + C.REB]))
                sides.append(tuple((sum(st[p * C.NS + C.AST] for p in m.side_players[o]),
                                    sum(st[p * C.NS + C.FGM] for p in m.side_players[o])) for o in (0, 1)))
        finally:
            C.NIGHT_AST, C.NIGHT_SIDE = keep
        _RUN[night] = (rows, sides)
    return _RUN[night]


def _rotation(rows: dict, lo: float = 18) -> list:
    return [p for p, r in rows.items() if statistics.fmean(x[0] for x in r) >= lo]


def _past_coin(pairs) -> float:
    """A count against its whole at a fixed share, past the share's own coin flips: (count, whole) pairs; the share's
    spread (+ moves more than the coin, - less), as the league's was read."""
    p = sum(a for a, _w in pairs) / max(1, sum(w for _a, w in pairs))
    num = sum((a - p * w) ** 2 - w * p * (1 - p) for a, w in pairs)
    den = sum((p * w) ** 2 for _a, w in pairs)
    return (1 if num >= 0 else -1) * (abs(num) / den) ** 0.5


def _share(rows: dict, sides: list, m, p: int) -> float:
    """A man's share of his side's assists, past a fixed share's coin flips."""
    o = 0 if p in m.side_players[0] else 1
    return _past_coin([(x[1], s[o][0]) for x, s in zip(rows[p], sides)])


def _vm(xs):
    return statistics.pvariance(xs) / statistics.fmean(xs)


def test_the_draws_are_the_nbas_and_move_only_the_assists():
    assert (C.NIGHT_AST, C.NIGHT_SIDE) == (0.15, 0.07)
    assert getattr(C.NBA, "night", False) is True
    assert not getattr(C.NCAA, "night", False) and not getattr(C.WNBA, "night", False)
    src = (ROOT / "engine" / "simcourt.py").read_text()
    assert "pws[p] = (w[0], w[1], w[2] * math.exp(NIGHT_AST" in src, "only a man's assists' weight moves"
    assert "rand() < AZ[z] * afac[o]:" in src, "and his side's assisted share"


def test_college_and_the_wnba_play_as_they_did():
    import importlib
    for mod in ("test_sim_college_basketball", "test_sim_wnba"):
        m = C.Match(importlib.import_module(mod)._inputs())
        M = m.pack()
        keep = (C.NIGHT_AST, C.NIGHT_SIDE)
        out = []
        try:
            for night in ((0.0, 0.0), (0.5, 0.5)):
                C.NIGHT_AST, C.NIGHT_SIDE = night
                recs = []
                for i in range(60):
                    st, rec = [0] * (len(m.players) * C.NS), []
                    recs.append((C.play(random.Random(5_200_000 + i).random, M, st, rec), st, rec))
                out.append(recs)
        finally:
            C.NIGHT_AST, C.NIGHT_SIDE = keep
        assert out[0] == out[1], mod


def test_a_passers_assists_move_as_the_leagues_do():
    on_rows, on_sides = _games((C.NIGHT_AST, C.NIGHT_SIDE))
    off_rows, off_sides = _games((0.0, 0.0))
    m = _RUN["m"]
    starters = _rotation(on_rows, 28)
    assert len(starters) >= 6
    sh_on = statistics.fmean(_share(on_rows, on_sides, m, p) for p in starters)
    sh_off = statistics.fmean(_share(off_rows, off_sides, m, p) for p in starters)
    # the league's 0.203 (0.20 on 12,500 games a setting, 3 December; 0.17 without the draws)
    assert 0.18 <= sh_on <= 0.235 and sh_on > sh_off + 0.015, (sh_on, sh_off)
    side_on = statistics.fmean(_past_coin([s[o] for s in on_sides]) for o in (0, 1))
    side_off = statistics.fmean(_past_coin([s[o] for s in off_sides]) for o in (0, 1))
    assert 0.04 <= side_on <= 0.11 and side_off < 0.04, (side_on, side_off)       # the league's 0.072 (the sims' 0.0)
    rot = _rotation(on_rows)
    vm_on = statistics.fmean(_vm([x[1] for x in on_rows[p]]) for p in rot)
    vm_off = statistics.fmean(_vm([x[1] for x in off_rows[p]]) for p in rot)
    assert vm_on > vm_off + 0.03 and vm_on <= 1.3, (vm_on, vm_off)              # toward the league's 1.15-1.25
    # the sides' assists a made shot keep their mean: the draws move how many are assisted night to night, not on
    # average
    for o in (0, 1):
        a_on = sum(s[o][0] for s in on_sides) / sum(s[o][1] for s in on_sides)
        a_off = sum(s[o][0] for s in off_sides) / sum(s[o][1] for s in off_sides)
        assert abs(a_on - a_off) < 0.02, (o, a_on, a_off)


def test_points_and_rebounds_keep_their_spread():
    on_rows, _s = _games((C.NIGHT_AST, C.NIGHT_SIDE))
    off_rows, _s2 = _games((0.0, 0.0))
    for p in _rotation(on_rows):
        for k in (2, 3):
            on = [x[k] for x in on_rows[p]]
            off = [x[k] for x in off_rows[p]]
            assert abs(statistics.fmean(on) - statistics.fmean(off)) < 0.08 * statistics.fmean(off) + 0.3, (p, k)
            assert abs(_vm(on) - _vm(off)) < 0.25 * _vm(off), (p, k, _vm(on), _vm(off))


def test_only_the_nbas_kept_games_are_played_again():
    assert C.league_version("nba") == 4 and C.league_version("cbb") == C.league_version("wnba") == C.VERSION == 3
    import simgame_build as B
    assert B.engine_version("nba") == 4 and B.engine_version("cbb") == 3 and B.engine_version("wnba") == 3
    src = (ROOT / "simgame_build.py").read_text()
    assert "return CB.inputs_key(inputs, C.league_version(league), trials)" in src
    assert "why = need(have, key, bases[fname], inputs, picks_of[fname], ver, trials, played_from)" in src
    assert '"version": league_version(match.league)' in (ROOT / "engine" / "simcourt.py").read_text()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
