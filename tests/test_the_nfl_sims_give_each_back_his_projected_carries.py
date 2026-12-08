"""The NFL sims give a back the carries the board projects for him, and start each side's calls where they settle.

8 December 2026 (Ethan: "go back and continue working on the sims and the game reports"). With first down run more
often near the goal (FIRST_ZONE) an NFL side's lean to the pass settles higher than before, and DROP_LEAN's start
(the side's dropback share's log-odds less 0.35) left it 0.39 short on average (0.22 before), the favourite most: a
side ahead late runs, so its lean settles higher by about 0.0255 a point of its expected margin. A calibration of three
or four rounds stopped short of it, and the back's share solved from its last round's games (which ran more than the
board's) came out short: a lead back projected for 19 of 26 carries got 16.6. And a back's share was solved as if his
games gave him his share of the runs; they give a lead back less (rested late in a blowout, REST_LEAD; each game's
swing between the backs, BACK_SD) and the backs behind him more: under production's calibration he got 18.2, and 16.6
with his second back at 5.25 against a projected 5 when both were projected. What is held here:
  * an NFL side's calls start where they settle (DROP_START, by its expected margin), the favourite's higher;
  * college keeps its start (DROP_LEAN) and its solve, its games to the bit;
  * a lead back projected for 19 carries gets them (18.96 under production's calibration), and when the board
    projects more carries for the backs than the side runs, each falls about as far short (RUN_GAP);
  * the engine says it plays differently (the NFL's VERSION 31), so every kept NFL game is played again.

Run directly: `python3 tests/test_the_nfl_sims_give_each_back_his_projected_carries.py`
"""
from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

T = importlib.import_module("test_sim_game")
_RUN: dict = {}


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def _carries(both: bool) -> dict:
    """The fixture's home side at -6.5 under production's calibration, its lead back projected for 19 carries (and its
    second back for 5 when ``both``): each carrier's carries a game."""
    if both not in _RUN:
        proj = {"HOM": {"HOM Back": {"rush_att": 19.0, "rush_yds": 84.0}}}
        if both:
            proj["HOM"]["HOM Second Back"] = {"rush_att": 5.0, "rush_yds": 20.0}
        out = S.run(T._inputs(proj=proj), trials=1500, date="2026-12-07")
        pl = {p["name"]: p for p in out["players"]}
        _RUN[both] = {n: pl[n]["lines"]["rush_att"]["mean"] for n in ("HOM Back", "HOM Second Back", "HOM Quarterback")}
    return _RUN[both]


def test_an_nfl_side_s_calls_start_where_they_settle():
    m = S.Match(T._inputs(spread=-6.0, total=46.5))
    start = list(m.lean)
    for o in (0, 1):
        margin = m.target[o] - m.target[1 - o]
        assert abs(start[o] - (_logit(m.drop_target[o]) - S.DROP_START[0] + S.DROP_START[1] * margin)) < 1e-9
    assert start[1] > start[0], "the favourite (home, -6) runs late with the lead: its calls start nearer the pass"
    seen = []
    for rnd in range(6):
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-07"), rounds=1, trials=400, first=rnd)
        seen.append(list(m.lean))
    for o in (0, 1):
        settled = sum(x[o] for x in seen[-3:]) / 3
        old = _logit(m.drop_target[o]) - S.DROP_LEAN
        assert abs(start[o] - settled) < 0.15, (o, start[o], settled)        # DROP_LEAN's start: 0.24-0.55 off
        # nearer than DROP_LEAN's start by a margin (measured: 0.23 and 0.55 nearer at this price)
        assert abs(start[o] - settled) + 0.1 < abs(old - settled), (o, start[o], old, settled)


def test_college_keeps_its_start_and_its_solve():
    inp = T._inputs(spread=-6.0, total=46.5)
    inp["league"] = "cfb"
    m = S.Match(inp)
    for o in (0, 1):
        assert abs(m.lean[o] - (_logit(m.drop_target[o]) - S.DROP_LEAN)) < 1e-9
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert 'if DROP_START and self.league != "cfb":' in src
    assert 'if RUN_GAP and n_att and match.league != "cfb":' in src
    assert "want /= _clamp(n_att / (u[1] * runs_called * keep_run.get(u[0], 1.0)), *RUN_GAP)" in src


def test_a_lead_back_gets_his_projected_carries():
    got = _carries(False)
    assert abs(got["HOM Back"] - 19.0) / 19.0 < 0.04, got                     # 18.2 before, 16.6 in three rounds
    assert 2.0 < got["HOM Second Back"] < 6.0 and 2.5 < got["HOM Quarterback"] < 4.5, got


def test_backs_projected_past_the_runs_each_fall_about_as_short():
    # 24 carries projected for the backs where the side's backs carry about 22.5: before, the lead back took it all
    # (16.6 against 19) and his second back ran past his (5.25 against 5)
    got = _carries(True)
    lead, second = got["HOM Back"] / 19.0 - 1, got["HOM Second Back"] / 5.0 - 1
    assert lead < 0 and second < 0.02, got
    assert abs(lead - second) < 0.06, (lead, second, got)


def test_every_kept_nfl_game_is_played_again():
    assert S.VERSION >= 31 and S.league_version("nfl") >= 31 and S.league_version("cfb") == 22


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
