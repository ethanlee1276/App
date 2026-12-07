"""The basketball sims draw each side's night from deep and on the glass: a side's share of its tries from three and
its rebounding against the other side move from game to game as each league's do (engine/simcourt SIDE_NIGHT); the
WNBA plays as it did, and only the NBA's and college's kept games are played again (league_version).

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the box scores (the NBA's 2024-26 regular seasons, college's 2023-26), each side's night about its own
season and the opponent's: an NBA side's share of its tries from three moves 0.059 from game to game and its share of
the game's rebounds 0.051 (college 0.073 and 0.061; the season averages' own error is about 0.01 of college's), the
sims' 0.052 and 0.046 (college 0.064 and 0.056), so a side's threes tried spread 0.74 times their mean where the NBA's
spread 0.89 (college 0.82 and 0.98) and its rebounds 0.74 where the NBA's spread 0.88 (college 0.77 and 0.92). Each
side now draws its night from deep (a log spread on its share of tries from three, its two-point tries giving way in
proportion) and on the glass (the odds of each side's offensive rebound move by its own draw over the other's). What
is held here:
  * each league's draws are its own (the NBA's 0.06 and 0.095, college's 0.08 and 0.065, the WNBA's none), and move
    only where a side shoots from and who wins a miss;
  * the WNBA's games play to the bit as before, and a league's games with its draws at nothing play as before;
  * on the suite's NBA and college games (6,000 each), the same seeds with the draws and without: a side's three-point
    share and rebound share move as its league's, its threes tried and rebounds spread wider, and its points keep
    their mean;
  * only the NBA's and college's kept games are played again (league_version: their 6, the WNBA's 3).
What remains (docs/SIM_DATA_AUDIT.md, 2g): a side's rebounds still spread less than the league's (0.82 times their
mean against 0.88 in the NBA): its defensive rebounds follow the other side's misses, and the game's possessions move
less in the sims than in the league (college's most of all).

Run directly: `python3 tests/test_basketball_sims_draw_each_sides_night.py`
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

FIXTURE = {"nba": "test_sim_basketball", "cbb": "test_sim_college_basketball", "wnba": "test_sim_wnba"}
N = 6000
_RUN: dict = {}


def _match(league: str, calibrated: bool = True):
    key = ("m", league, calibrated)
    if key not in _RUN:
        import importlib
        m = C.Match(importlib.import_module(FIXTURE[league])._inputs())
        if calibrated:
            C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=2, trials=300)
        _RUN[key] = (m, m.pack())
    return _RUN[key]


def _with_table(table: dict):
    """The engine's SIDE_NIGHT set to ``table`` until the returned undo is called."""
    keep = dict(C.SIDE_NIGHT)
    C.SIDE_NIGHT.clear()
    C.SIDE_NIGHT.update(table)

    def undo():
        C.SIDE_NIGHT.clear()
        C.SIDE_NIGHT.update(keep)
    return undo


def _recs(league: str, table: dict, n: int = 60, seed: int = 5_400_000) -> list:
    m, M = _match(league, calibrated=False)
    undo = _with_table(table)
    try:
        out = []
        for i in range(n):
            st, rec = [0] * (len(m.players) * C.NS), []
            out.append((C.play(random.Random(seed + i).random, M, st, rec), st, rec))
        return out
    finally:
        undo()


def _sides(league: str, on: bool) -> list:
    """The suite's game in ``league``, calibrated once, played N times from the same seeds with the league's draws or
    without: each side's (threes tried, tries, rebounds, offensive rebounds, points) a game, both sides."""
    key = ("s", league, on)
    if key not in _RUN:
        m, M = _match(league)
        idx = (C.TPA, C.FGA, C.REB, C.OREB, C.PTS)
        undo = _with_table({**C.SIDE_NIGHT, league: C.SIDE_NIGHT[league] if on else (0.0, 0.0)})
        try:
            games = []
            for i in range(N):
                st = [0] * (len(m.players) * C.NS)
                C.play(random.Random(5_500_000 + i).random, M, st)
                games.append(tuple(tuple(sum(st[p * C.NS + k] for p in m.side_players[o]) for k in idx)
                                   for o in (0, 1)))
        finally:
            undo()
        _RUN[key] = games
    return _RUN[key]


def _read(games) -> dict:
    """A side's three-point share and rebound share about their means (sd), its threes tried and rebounds' variance
    over their means, and its points' mean, each side's own."""
    out = {"three": [], "glass": [], "tpa": [], "reb": [], "pts": []}
    for o in (0, 1):
        three = [g[o][0] / g[o][1] for g in games]
        glass = [g[o][2] / max(1, g[o][2] + g[1 - o][2]) for g in games]
        out["three"].append(statistics.pstdev(three))
        out["glass"].append(statistics.pstdev(glass))
        for k, name in ((0, "tpa"), (2, "reb")):
            xs = [g[o][k] for g in games]
            out[name].append(statistics.pvariance(xs) / statistics.fmean(xs))
        out["pts"].append(statistics.fmean(g[o][4] for g in games))
    return {k: statistics.fmean(v) if k != "pts" else v for k, v in out.items()}


def test_each_leagues_nights_are_its_own():
    assert C.SIDE_NIGHT == {"nba": (0.06, 0.095), "cbb": (0.08, 0.065)}, "the WNBA's are not measured and it draws none"
    src = (ROOT / "engine" / "simcourt.py").read_text()
    assert "n_deep, n_glass = SIDE_NIGHT.get(RU.league, (0.0, 0.0))" in src
    assert "                zc = zcs[p]\n" in src, "a man's shot's zone reads his side's night"
    assert "            off = rand() < poreb[o]\n" in src, "and who wins a miss, the free throws' too"
    assert src.count("poreb, in_bonus == 1, RU.oreb)") == 2 and src.count("poreb, False, RU.oreb)") == 2


def test_the_wnba_plays_as_it_did():
    out = [_recs("wnba", table) for table in (dict(C.SIDE_NIGHT), {"nba": (0.5, 0.5), "cbb": (0.5, 0.5)}, {})]
    assert out[0] == out[1] == out[2]


def test_a_leagues_nights_at_nothing_play_as_before():
    # a league with its draws at nothing draws no number for them: its games are the games before them, to the bit
    for league in ("nba", "cbb"):
        out = [_recs(league, table) for table in ({**C.SIDE_NIGHT, league: (0.0, 0.0)},
                                                  {k: v for k, v in C.SIDE_NIGHT.items() if k != league})]
        assert out[0] == out[1], league
        assert out[0] != _recs(league, dict(C.SIDE_NIGHT)), (league, "its games move with its own nights")


def test_an_nba_sides_threes_and_rebounds_move_as_the_leagues():
    on, off = _read(_sides("nba", True)), _read(_sides("nba", False))
    # these 6,000 games: the three-point share 0.058 (0.053 without) and the rebound share 0.049 (0.045); the league's
    # 0.059 and 0.050-0.051
    assert 0.055 <= on["three"] <= 0.063 and on["three"] > off["three"] + 0.004, (on["three"], off["three"])
    assert 0.047 <= on["glass"] <= 0.054 and on["glass"] > off["glass"] + 0.002, (on["glass"], off["glass"])
    assert on["tpa"] > off["tpa"] + 0.08 and on["tpa"] <= 1.0, (on["tpa"], off["tpa"])      # the league's 0.89
    assert on["reb"] > off["reb"] + 0.03 and on["reb"] <= 0.92, (on["reb"], off["reb"])     # 0.88
    for o in (0, 1):
        assert abs(on["pts"][o] - off["pts"][o]) < 0.6, (o, on["pts"], off["pts"])


def test_a_college_sides_threes_and_rebounds_move_as_the_leagues():
    on, off = _read(_sides("cbb", True)), _read(_sides("cbb", False))
    # these 6,000 games: 0.071 (0.065 without) and 0.058 (0.057); the league's 0.073 and 0.061, about 0.071 and 0.059
    # past the season averages' own error (college's sides already rebounded nearer the league's than the NBA's)
    assert 0.066 <= on["three"] <= 0.075 and on["three"] > off["three"] + 0.004, (on["three"], off["three"])
    assert 0.056 <= on["glass"] <= 0.063 and on["glass"] > off["glass"] + 0.001, (on["glass"], off["glass"])
    assert on["tpa"] > off["tpa"] + 0.07 and on["tpa"] <= 1.05, (on["tpa"], off["tpa"])     # the league's 0.98
    assert on["reb"] > off["reb"] + 0.01 and on["reb"] <= 0.95, (on["reb"], off["reb"])     # 0.92
    for o in (0, 1):
        assert abs(on["pts"][o] - off["pts"][o]) < 0.6, (o, on["pts"], off["pts"])


def test_only_the_nbas_and_colleges_kept_games_are_played_again():
    assert C.league_version("nba") >= 6 and C.league_version("cbb") >= 6
    assert C.league_version("wnba") == C.VERSION == 3
    import simgame_build as B
    assert B.engine_version("nba") == C.league_version("nba") and B.engine_version("cbb") == C.league_version("cbb")
    assert B.engine_version("wnba") == 3


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
