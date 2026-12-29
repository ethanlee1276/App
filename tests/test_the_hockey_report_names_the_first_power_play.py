"""A hockey report names each side's first power play, and a goalie's absence gives no skater more ice (29 December 2026).

Reading 28 December's reports as a stranger: a section called The lines said who skates together and warned that a man
moved "off the first power-play unit loses ice time", and never said who is on it. The five now come off who scores and
shoots on the power play lately (engine/nhl/scan.pp_first), which names 77% of the real five (6,009 club-nights against the
league's shift charts); the note says so. The same section read "Built without ... Frederik Andersen: whoever takes their
shifts gets more ice time": he is a goalie.

    python3 tests/test_the_hockey_report_names_the_first_power_play.py
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import leaguereport as LR                         # noqa: E402
from engine.nhl import scan as S                               # noqa: E402

PP = {"games": 20, "pp_goals": 12, "pk_goals": 9, "players": {
    n: {"pp_points": pts, "pp_iff": iff} for n, pts, iff in
    (("One", 12, 10), ("Two", 9, 5), ("Shooter", 2, 40), ("Hurt Man", 8, 20), ("Four", 5, 9), ("Five", 4, 4), ("Six", 1, 6),
     ("Never", 0, 0))}}


def test_the_five_likeliest_of_those_who_dress():
    dressed = {"One", "Two", "Shooter", "Four", "Five", "Six", "Never"}
    assert S.pp_first(PP, dressed) == ["One", "Shooter", "Two", "Four", "Five"], "the hurt man is not one of them"
    assert "Hurt Man" in S.pp_first(PP) and S.pp_first(PP, {"One", "Two", "Never"}) == [] and S.pp_first(None) == []
    side = S.tape("AAA", "BBB", {"AAA": {}, "BBB": {}}, {}, pp={"AAA": PP}, dressed=dressed)["sides"]
    assert side["AAA"]["pp_first"][0] == "One" and "pp_first" not in side["BBB"]


def _lines(first, injuries):
    E = __import__("test_every_league_gets_a_game_report")    # the shared hockey board (a sibling test file)
    b = copy.deepcopy(E._nhl_board())
    b["games"][0]["nhl_tape"]["sides"]["TOR"].update(pp_first=first, injuries=injuries)
    b["lines"] = {"TOR": {"games": 2, "forwards": [{"players": ["A", "B", "C"], "together": .8}], "defence": []}}
    sec = LR.nhl_lines(LR.Ctx(b["games"][0], b, names=LR.team_names("nhl"), sport="nhl"))
    return [x for bl in sec["blocks"] for x in bl.get("items") or [bl.get("text")]]


def test_the_report_names_them_and_says_how_sure_that_is():
    said = _lines(["One", "Two", "Shooter", "Four", "Five"], [])
    assert "First power play: One, Two, Shooter, Four and Five." in said, said
    assert "about four of the five are right" in said[-1], said
    bare = _lines([], [])
    assert not [x for x in bare if "power play" in x], bare


def test_a_goalie_out_gives_no_skater_more_ice():
    out = [{"player": "A Goalie", "status": "Out", "goalie": True}, {"player": "A Winger", "status": "Out"}]
    said = [x for x in _lines([], out) if "Built without" in x]
    assert said == ["Built without A Winger (out): whoever takes their shifts gets more ice time."], said
    assert not [x for x in _lines([], out[:1]) if "Built without" in x]


def test_the_build_says_which_of_the_injured_are_goalies():
    import nhl_build
    B = __import__("test_nhl_board_builds")                   # its ten nights and its slate (a sibling test file)
    hurt = {"Dan Vladar": {"status": "Out", "team": "CGY"}, "Evan Bouchard": {"status": "Out", "team": "EDM"}}
    out, _s = nhl_build.build("2025-10-30", B.TONIGHT, B._history(), attach_odds=B._odds, injuries=hurt, starters={}, lines={})
    rows = {r["player"]: r.get("goalie") for s in out["games"][0]["nhl_tape"]["sides"].values() for r in s["injuries"]}
    assert rows == {"Dan Vladar": True, "Evan Bouchard": None}, rows


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
