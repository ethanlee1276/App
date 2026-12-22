"""An NFL passer's designed runs are his own: the runs the projected backs leave go to the backs (14 December 2026).

The owner: "there's been multiple Lions sim games where it's had Jared Goff at like 6 rush attempts with like 30 rushing
yards. But if you look at any of his games, he's not running like that." When the board projects fewer carries for a
side's backs than the side runs, the calibration handed the room they left to every man the board does not price, the
passer's designed runs among them, with no ceiling (engine/simgame `_fill` at a total of one). These hold
(engine/simgame RUN_FILL_GROW, `_fill_runs`):

  * a pocket passer (2.0 carries a game at 1.8 yards) whose backs the board projects short of the side's runs (12.5
    and 6.5 carries) carries about what he does, as he does when they are projected in full; under the old fill he
    carried well over four times a game, six or more in about a third of the games;
  * the projected backs take what is left: the lead back carries more than his 12.5;
  * a back the board does not price takes at most RUN_FILL_GROW times his own share of the runs;
  * college keeps its fill (its passers run far more; measured on its own first) and its VERSION, 22; the NFL's
    kept games are played again at 33.

Run directly: `python3 tests/test_the_nfl_sims_keep_a_passers_designed_runs_his_own.py`
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

T = importlib.import_module("test_sim_game")
QB, RB1, RB2, WR1 = "Pocket Passer", "Lead Back", "Second Back", "Slot Receiver"
_RUN: dict = {}


def _inputs(backs=(12.5, 6.5), league: str = "nfl") -> dict:
    t = dict(T._team("DET"), qb=QB, pass_att=33.0, rush_att=27.0)
    t["rushers"] = {RB1: {"share": 0.52, "ypr": 5.6}, RB2: {"share": 0.36, "ypr": 4.3}, QB: {"share": 0.075, "ypr": 1.8},
                    WR1: {"share": 0.02, "ypr": 7.0}}
    t["receivers"] = {WR1: {"share": 0.27, "catch": 0.72, "ypc": 11.5}, "DET Receiver 2": {"share": 0.18, "catch": 0.66,
                                                                                            "ypc": 13.0},
                      "DET Tight End": {"share": 0.17, "catch": 0.72, "ypc": 10.5},
                      RB1: {"share": 0.12, "catch": 0.8, "ypc": 8.0}, "DET Receiver 3": {"share": 0.1, "catch": 0.62,
                                                                                          "ypc": 12.0}}
    t["positions"] = {QB: "QB", RB1: "RB", RB2: "RB", WR1: "WR", "DET Receiver 2": "WR", "DET Receiver 3": "WR",
                      "DET Tight End": "TE"}
    proj = {RB1: {"rush_att": backs[0], "rush_yds": backs[0] * 5.3}, RB2: {"rush_att": backs[1], "rush_yds": backs[1] * 4.2},
            QB: {"pass_att": 33.0, "pass_yds": 250.0}}
    inp = T._inputs(spread=-6.5, total=49.5)
    inp.update(home="DET", teams={"DET": t, "AWY": T._team("AWY")}, proj={"DET": proj})
    if league != "nfl":
        inp["league"] = league
    return inp


def _play(backs=(12.5, 6.5), grow="as shipped") -> dict:
    key = (backs, grow)
    if key not in _RUN:
        was = S.RUN_FILL_GROW
        if grow != "as shipped":
            S.RUN_FILL_GROW = grow
        try:
            m = S.Match(_inputs(backs))
            base = S.base_seed("AWY", "DET", "2026-12-13")
            for rnd in range(4):
                S.calibrate(m, base, rounds=1, trials=300, first=rnd)
            runs = S.simulate(m, 1000, base)
        finally:
            S.RUN_FILL_GROW = was

        def carries(name):
            a = list(runs.lines.get((m.index[(1, name)], S.RA)))
            return a
        qb = carries(QB)
        own = m.rush_own[1]
        shares = {m.players[u[0]][0]: (u[1], own.get(u[0])) for u in m.rush[1]}
        _RUN[key] = {"qb": sum(qb) / len(qb), "qb6": sum(1 for a in qb if a >= 6) / len(qb),
                     "rb1": sum(carries(RB1)) / len(qb), "shares": shares}
    return _RUN[key]


def test_a_pocket_passer_carries_what_he_does_when_his_backs_are_projected_short():
    full, short = _play((15.5, 9.5)), _play((12.5, 6.5))
    assert full["qb"] < 3.0 and short["qb"] < 3.2, (full, short)
    assert abs(short["qb"] - full["qb"]) < 0.6, "the backs' shortfall is not his"
    assert short["qb6"] < 0.12, short
    old = _play((12.5, 6.5), grow=None)
    assert old["qb"] > 4.0 and old["qb6"] > 0.2, old            # the fill this replaced: measured 4.68 and 34.7%


def test_the_projected_backs_take_what_is_left_and_an_unpriced_back_has_a_ceiling():
    short = _play((12.5, 6.5))
    assert short["rb1"] > 12.5 + 1.0, short["rb1"]
    share, own = short["shares"][WR1]
    assert share <= S.RUN_FILL_GROW * own + 1e-9, (share, own)


def test_college_keeps_its_fill_and_its_version():
    assert S.RUN_FILL_GROW == 2.0
    assert S.VERSION == 33 and S.league_version("nfl") == 33 and S.league_version("cfb") == 23
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert 'if RUN_FILL_GROW is None or match.league == "cfb":' in src
    assert "    _fill_runs(match, o, fixed)\n    match._normalise(o)" in src
    m = S.Match(_inputs(league="cfb"))
    assert m.league == "cfb" and m.rush_own[1], "college reads its own shares too, and fills as before"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
