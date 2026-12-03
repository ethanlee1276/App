"""The basketball sims pass like a real night: each man's share of his side's assists is drawn each game, and in the
NBA each side's assisted share of its made shots (engine/simcourt NIGHT, each league's own), so a passer's assists move
from night to night as his league's do; the WNBA plays as it did, and only the NBA's and college's kept games are played
again (league_version).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2023-26 NBA regular seasons' box scores, each about its own over the 10 games either side and past a fixed
share's own coin flips, a 28-minute man's share of his side's assists moves 0.203 night to night (as much where the
club's whole rotation played) and a side's assisted share of its made shots 0.072; the sims' moved 0.174 and nothing,
so a passer's assists spread 1.06-1.08 times their mean where the league's spread 1.15-1.16. In college's 2023-26 box
scores a 26-minute man's share moves 0.249, the sims' 0.200; a college side's assisted share moves 0.160 past the coin,
but a home stat crew's own hand and the schedule's spread are in that number, so college draws no side's night. What
is held here:
  * each league's draws are its own (the NBA's a man's and his side's, college's a man's alone, the WNBA's none) and
    move only the assists (who gets them, and how many of the made shots are assisted; every shot, point and rebound as
    it was);
  * the WNBA's games play to the bit as before them, and a league's games with its draws at nothing play as before;
  * on the suite's NBA and college games, from the same seeds with the draws and without, a starter's share of his
    side's assists moves as his league's does (and the NBA side's assisted share), a rotation man's assists spread
    wider, and his points and rebounds keep their spread;
  * only the NBA's and college's kept games are played again (league_version: their 4, the WNBA's 3).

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

#: each league's suite game
FIXTURE = {"nba": "test_sim_basketball", "cbb": "test_sim_college_basketball", "wnba": "test_sim_wnba"}
_RUN: dict = {}


def _match(league: str, calibrated: bool = True):
    """The suite's game in ``league`` (calibrated once at the engine's own settings, or as the fixture gives it)."""
    key = ("m", league, calibrated)
    if key not in _RUN:
        import importlib
        m = C.Match(importlib.import_module(FIXTURE[league])._inputs())
        if calibrated:
            C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=2, trials=300)
        _RUN[key] = (m, m.pack())
    return _RUN[key]


def _with_night(table: dict):
    """Swap the engine's NIGHT table for ``table`` until the returned undo is called."""
    keep = dict(C.NIGHT)
    C.NIGHT.clear()
    C.NIGHT.update(table)

    def undo():
        C.NIGHT.clear()
        C.NIGHT.update(keep)
    return undo


def _games(league: str, night: tuple, n: int = 2000) -> tuple:
    """The suite's game in ``league``, calibrated once, played n times from the same seeds with its draws at ``night``
    (a man's, his side's): each man's minutes, assists, points and rebounds a game; the sides' assists and made
    shots."""
    key = (league, night, n)
    if key not in _RUN:
        m, M = _match(league)
        rows = {p: [] for p in range(len(m.players))}
        sides = []
        undo = _with_night({**C.NIGHT, league: night})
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
            undo()
        _RUN[key] = (rows, sides)
    return _RUN[key]


def _rotation(rows: dict, lo: float = 18) -> list:
    return [p for p, r in rows.items() if statistics.fmean(x[0] for x in r) >= lo]


def _past_coin(series) -> float:
    """Counts against their wholes, each series at its own fixed share, past the shares' own coin flips, pooled as the
    league's were read: sum((a - pw)^2 - w p (1-p)) over sum((pw)^2), its root, signed (+ moves more than the coin,
    - less). ``series``: lists of (count, whole) pairs, one a man (or a side)."""
    num = den = 0.0
    for pairs in series:
        p = sum(a for a, _w in pairs) / max(1, sum(w for _a, w in pairs))
        num += sum((a - p * w) ** 2 - w * p * (1 - p) for a, w in pairs)
        den += sum((p * w) ** 2 for _a, w in pairs)
    return (1 if num >= 0 else -1) * (abs(num) / den) ** 0.5


def _vm(xs):
    return statistics.pvariance(xs) / statistics.fmean(xs)


def _read(league: str, starters_min: float) -> dict:
    """The draws on and off in ``league``: the starters' share of their side's assists past the coin, the sides'
    assisted share of their made shots past the coin, a rotation man's assists' variance over their mean, and each
    side's assists a made shot."""
    on_rows, on_sides = _games(league, C.NIGHT[league])
    off_rows, off_sides = _games(league, (0.0, 0.0))
    m = _match(league)[0]
    starters = _rotation(on_rows, starters_min)
    rot = _rotation(on_rows)
    out = {"starters": len(starters)}
    for name, rows, sides in (("on", on_rows, on_sides), ("off", off_rows, off_sides)):
        mine = [[(x[1], s[0 if p in m.side_players[0] else 1][0]) for x, s in zip(rows[p], sides)] for p in starters]
        out[name] = {"share": _past_coin(mine), "side": _past_coin([[s[o] for s in sides] for o in (0, 1)]),
                     "vm": statistics.fmean(_vm([x[1] for x in rows[p]]) for p in rot),
                     "apm": [sum(s[o][0] for s in sides) / sum(s[o][1] for s in sides) for o in (0, 1)]}
    return out


def test_each_leagues_draws_are_its_own_and_move_only_the_assists():
    assert C.NIGHT == {"nba": (0.15, 0.07), "cbb": (0.26, 0.0)}, "the WNBA's are not measured and it draws none"
    src = (ROOT / "engine" / "simcourt.py").read_text()
    assert "n_ast, n_side = NIGHT.get(RU.league, (0.0, 0.0))" in src
    assert "pws[p] = (w[0], w[1], w[2] * math.exp(n_ast" in src, "only a man's assists' weight moves"
    assert "rand() < AZ[z] * afac[o]:" in src, "and his side's assisted share"


def test_the_wnba_plays_as_it_did():
    # the other leagues' draws, at the engine's and far past them, and none at all: the WNBA's games to the bit
    m, M = _match("wnba", calibrated=False)
    out = []
    for table in (dict(C.NIGHT), {"nba": (0.5, 0.5), "cbb": (0.5, 0.5)}, {}):
        undo = _with_night(table)
        try:
            recs = []
            for i in range(60):
                st, rec = [0] * (len(m.players) * C.NS), []
                recs.append((C.play(random.Random(5_200_000 + i).random, M, st, rec), st, rec))
        finally:
            undo()
        out.append(recs)
    assert out[0] == out[1] == out[2]


def test_a_leagues_draws_at_nothing_play_as_before():
    # a league with its draws at nothing draws no number for them: its games are the games before them, to the bit
    for league in ("nba", "cbb"):
        m, M = _match(league, calibrated=False)
        out = []
        for table in ({**C.NIGHT, league: (0.0, 0.0)}, {k: v for k, v in C.NIGHT.items() if k != league}):
            undo = _with_night(table)
            try:
                recs = []
                for i in range(60):
                    st, rec = [0] * (len(m.players) * C.NS), []
                    recs.append((C.play(random.Random(5_300_000 + i).random, M, st, rec), st, rec))
            finally:
                undo()
            out.append(recs)
        assert out[0] == out[1], league


def test_an_nba_passers_assists_move_as_the_leagues_do():
    r = _read("nba", 28)
    on, off = r["on"], r["off"]
    assert r["starters"] >= 6
    # the league's 0.203 (here 0.208 against 0.161 without the draws; 0.20 and 0.17 on 12,500 games a setting)
    assert 0.18 <= on["share"] <= 0.235 and on["share"] > off["share"] + 0.025, (on["share"], off["share"])
    assert 0.04 <= on["side"] <= 0.11 and off["side"] < 0.04, (on["side"], off["side"])  # the league's 0.072 (sims' 0)
    assert on["vm"] > off["vm"] + 0.03 and on["vm"] <= 1.3, (on["vm"], off["vm"])         # the league's 1.15-1.25
    # the sides' assists a made shot keep their mean: the draws move how many are assisted night to night, not on
    # average
    for o in (0, 1):
        assert abs(on["apm"][o] - off["apm"][o]) < 0.02, (o, on["apm"], off["apm"])


def test_a_college_passers_assists_move_as_the_leagues_do():
    r = _read("cbb", 26)
    on, off = r["on"], r["off"]
    assert r["starters"] >= 6
    # the league's 0.249 (here 0.255 against 0.151 without the draw; 0.25-0.26 and 0.15-0.19 on other seeds)
    assert 0.225 <= on["share"] <= 0.285 and on["share"] > off["share"] + 0.04, (on["share"], off["share"])
    # no side's night in college: a side's assisted share moves no more than the coin and the shots' mix move it
    assert on["side"] < 0.05 and off["side"] < 0.05, (on["side"], off["side"])
    assert on["vm"] > off["vm"] + 0.03 and on["vm"] <= 1.35, (on["vm"], off["vm"])
    for o in (0, 1):
        assert abs(on["apm"][o] - off["apm"][o]) < 0.01, (o, on["apm"], off["apm"])


def test_points_and_rebounds_keep_their_spread():
    for league in ("nba", "cbb"):
        on_rows, _s = _games(league, C.NIGHT[league])
        off_rows, _s2 = _games(league, (0.0, 0.0))
        for p in _rotation(on_rows):
            for k in (2, 3):
                on = [x[k] for x in on_rows[p]]
                off = [x[k] for x in off_rows[p]]
                assert abs(statistics.fmean(on) - statistics.fmean(off)) < 0.08 * statistics.fmean(off) + 0.3, \
                    (league, p, k)
                assert abs(_vm(on) - _vm(off)) < 0.25 * _vm(off), (league, p, k, _vm(on), _vm(off))


def test_only_the_nbas_and_colleges_kept_games_are_played_again():
    # 4 for this; 5 since (tests/test_basketball_sims_foul_late_like_the_league)
    assert C.league_version("nba") >= 4 and C.league_version("cbb") >= 4
    assert C.league_version("wnba") == C.VERSION == 3
    import simgame_build as B
    assert B.engine_version("nba") == C.league_version("nba") and B.engine_version("cbb") == C.league_version("cbb")
    assert B.engine_version("wnba") == 3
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
