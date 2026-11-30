"""The minutes base is a smooth decay (step AKG, 30 November 2026).

The base read a player's twenty games in three nested windows (the last five's mean x0.60, games 6-10's x0.25, 11-20's
x0.15), so last night counted no more than the game five back. On five seasons of box scores in each league, each held
out, through the board's own base (an old early exit left out, the NBA's role-jump rule after it), each game weighing
``0.5 ** (i / half-life)`` read tonight's minutes closer in every season, and every stat through them: the NBA at a
half-life of 4, the WNBA and college at 3. The blowout and rest norms read his games on the same weights.

    python3 tests/test_the_minutes_base_is_a_smooth_decay.py
"""
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import hoops                      # noqa: E402
from engine.nba import minutes as M            # noqa: E402


def _decayed(vals, hl):
    ws = [0.5 ** (i / hl) for i in range(len(vals[:20]))]
    return sum(w * v for w, v in zip(ws, vals)) / sum(ws)


def test_each_league_reads_its_own_half_life():
    assert (hoops.NBA.base_half_life, hoops.WNBA.base_half_life, hoops.CBB.base_half_life) == (4.0, 3.0, 3.0)
    assert M.base_half_life(hoops.NBA) == 4.0
    assert M.base_half_life(replace(hoops.NBA, base_half_life=0.0)) == 0.0


def test_the_base_is_the_decayed_mean_of_his_role_minutes():
    mins = [36.0, 30.0, 30.0, 30.0, 30.0, 28.0, 28.0, 28.0, 28.0, 28.0] + [20.0] * 15
    for tune, hl in ((hoops.NBA, 4.0), (hoops.CBB, 3.0)):
        assert abs(M.base_minutes(mins, tune) - round(_decayed(mins, hl), 2)) < 1e-9, tune.key
    nested = M.base_minutes(mins, replace(hoops.NBA, base_half_life=0.0))
    assert M.base_minutes(mins, hoops.NBA) > nested, "last night's 36 counts for more than the game five back"
    assert M.base_minutes([30.0, 31.0], hoops.NBA) is None, "three games before a base, as before"


def test_the_norms_read_his_games_on_the_same_weights():
    margins = [20.0, 18.0, -2.0, 3.0, 1.0, 0.0, -4.0, 2.0]
    kept = list(range(len(margins)))
    b_norm, _r = M.context_norms(margins, None, kept, True, hoops.NBA)
    want = M.expected_blowout(_decayed(margins, 4.0), True, hoops.NBA)
    assert abs(b_norm - round(want, 4)) < 1e-9


def test_the_switch_turns_it_off():
    old = os.environ.get(M.DECAY_ENV)
    mins = [40.0] * 5 + [20.0] * 5 + [10.0] * 10
    try:
        os.environ[M.DECAY_ENV] = "off"
        assert M.base_half_life(hoops.NBA) == 0.0
        assert M.base_minutes(mins, hoops.NBA) == round(0.60 * 40 + 0.25 * 20 + 0.15 * 10, 2)
    finally:
        if old is None:
            os.environ.pop(M.DECAY_ENV, None)
        else:
            os.environ[M.DECAY_ENV] = old


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
