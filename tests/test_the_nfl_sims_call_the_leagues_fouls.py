"""The NFL sims call the league's fouls (engine/simgame PENALTY_RATE, PENALTY_CUM, PEN_KINDS, DPI_YARDS).

3 December, measured on nflverse's play-by-play (2024-2026 regular seasons, 722 games): the loop called 6.4 fouls a
game where the league's scrimmage plays drew 10.1 (9.1 wiping the play out or stopping it before the snap, 1.0 more
for 15 yards on a play that stood), 59% of them on the offence, and pass interference was a spot foul of about 18
yards away from the goal. A team's own flags did not carry from game to game (held out), so every team draws the
league's. What is held here:
  * an NFL game draws about ten fouls in the league's mix and still runs the league's plays, about 61 a team;
  * each foul moves the ball as the rule does: the offence's back and the defence's forward, never past the 1 or
    behind the offence's own 1, with a first down where the rule gives one;
  * a foul before the snap with the clock stopped leaves it stopped, one with it running lets it run;
  * college football plays as it did (its rate, mix and spot yards unchanged);
  * the viewer names every kind in the engine's order and reads the side off the yards.

Run directly: `python3 tests/test_the_nfl_sims_call_the_leagues_fouls.py`
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

SNAPS = (S.RUN, S.PASS, S.INC, S.SACKED, S.INTERCEPTED)
_GAMES: dict = {}


def _sim_tests():
    """The Sim Game's own test helpers (tests/test_sim_game.py), read when a test asks."""
    import importlib
    return importlib.import_module("test_sim_game")


def _games(league: str = "nfl", n: int = 500) -> list:
    """n games of the test teams, each game's records."""
    if league not in _GAMES:
        inp = _sim_tests()._inputs()
        if league == "cfb":
            inp["league"] = "cfb"
        m = S.Match(inp)
        M = m.pack()
        out = []
        for i in range(n):
            rec: list = []
            S.play(random.Random(4_000 + i).random, M, [0] * (len(m.players) * S.NS), rec)
            out.append(rec)
        _GAMES[league] = out
    return _GAMES[league]


def test_a_game_draws_about_ten_fouls_and_still_runs_the_league_s_plays():
    games = _games()
    fouls = sum(1 for g in games for r in g if r[7] == S.PENALTY) / len(games)
    plays = sum(1 for g in games for r in g if r[7] in SNAPS) / len(games) / 2
    assert 9.2 <= fouls <= 11.0, fouls          # the league's 10.1 (the loop had called 6.4)
    assert 59.0 <= plays <= 63.0, plays         # the league's 60.6-61.4 runs and passes a team
    assert S.rules("nfl")["pen"][0] == S.PENALTY_RATE == 0.077


def test_the_fouls_come_in_the_league_s_mix():
    games = _games()
    kinds = [r[10] for g in games for r in g if r[7] == S.PENALTY]
    n = len(kinds)
    cum = S.PENALTY_CUM
    assert len(cum) == len(S.PEN_KINDS) and cum[-1] == 1.0 and list(cum) == sorted(cum)
    for k in range(len(cum)):
        want = cum[k] - (cum[k - 1] if k else 0.0)
        got = kinds.count(k) / n
        assert abs(got - want) < 4 * (want * (1 - want) / n) ** 0.5 + 0.004, (S.PEN_NAMES[k], got, want)
    off = sum(1 for k in kinds if S.PEN_KINDS[k][1]) / n
    assert 0.55 < off < 0.63, off               # the league's 59% on the offence


def test_each_foul_moves_the_ball_as_the_rule_does():
    seen = set()
    for g in _games():
        for r in g:
            if r[7] != S.PENALTY:
                continue
            name, by_off, size, auto, _snapped = S.PEN_KINDS[r[10]]
            yl, pen, fl = r[6], r[8], r[11]
            assert (pen < 0) if by_off else (pen > 0), (name, pen)
            assert 1 <= yl + pen <= 99, (name, yl, pen)
            if size:                                # its yards, or half the distance to the goal behind it
                assert abs(pen) in (size, max(1, (yl if by_off else 100 - yl) // 2)), (name, yl, pen)
            if auto:
                assert fl & S.F_FIRST, name
            if by_off:
                assert not fl & S.F_FIRST, name
            seen.add(r[10])
    assert seen == set(range(len(S.PEN_KINDS))), seen


def test_pass_interference_is_a_spot_foul_cut_at_the_one():
    yards = [r[8] for g in _games() for r in g if r[7] == S.PENALTY and r[10] == 3]
    far = [r[8] for g in _games() for r in g if r[7] == S.PENALTY and r[10] == 3 and r[6] <= 50]
    assert yards and all(y >= 1 for y in yards)
    assert min(far) <= 5 and max(far) >= 37, (min(far), max(far))   # short ones and long ones, as the league's
    assert 15.0 < sum(far) / len(far) < 21.0, sum(far) / len(far)     # the league's 18.1 from 50 or more out
    assert len(S.DPI_YARDS) == 20 and list(S.DPI_YARDS) == sorted(S.DPI_YARDS)


def test_a_foul_before_the_snap_leaves_a_stopped_clock_stopped():
    stopped = running = 0
    for g in _games():
        for i in range(1, len(g) - 1):
            prev, r, nxt = g[i - 1], g[i], g[i + 1]
            if r[7] != S.PENALTY or S.PEN_KINDS[r[10]][4] or nxt[7] not in SNAPS + (S.PENALTY,):
                continue
            q, clock = r[0], r[1]
            if not (prev[0] == q == nxt[0]) or (q == 2 and clock <= 150) or q >= 4:
                continue
            if prev[7] == S.INC:                    # an incompletion stopped the clock: the snap starts it
                assert nxt[1] == clock == prev[2], (prev[:3], r[:3], nxt[:3])
                stopped += 1
            elif prev[7] == S.RUN and not prev[11] & (S.F_OOB | S.F_FIRST | S.F_TD | S.F_TURN):
                running += nxt[1] < clock           # a run kept in bounds: the clock restarts on the ready
    assert stopped >= 20 and running >= 20, (stopped, running)


def test_college_football_plays_as_it_did():
    rate, cum, dpi, keep = S.rules("cfb")["pen"]
    assert (rate, cum, dpi, keep) == (0.05, (0.30, 0.55, 0.72, 0.87, 1.0), tuple(range(10, 28)), False)
    # its five kinds are the loop's first five, played as before
    assert S.PEN_KINDS[:5] == (("False start", True, 5, False, False),
                               ("Offensive holding", True, 10, False, True),
                               ("Defensive offside", False, 5, False, False),
                               ("Pass interference", False, 0, True, True),
                               ("Defensive holding", False, 5, True, True))
    kinds = {r[10] for g in _games("cfb", 200) for r in g if r[7] == S.PENALTY}
    assert kinds <= {0, 1, 2, 3, 4} and len(kinds) == 5, kinds
    assert S.rules("cfb")["runoff"][0] == S.CFB_RUNOFF, "college's clock is its own, not the NFL's 28.5"


def test_the_viewer_names_every_kind_and_reads_the_side_off_the_yards():
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    m = re.search(r"const PEN_NAMES = \[(.*?)\];", js, re.S)
    assert m, "the viewer's names"
    names = re.findall(r'"([^"]+)"', m.group(1))
    assert tuple(names) == S.PEN_NAMES, names
    assert "r[B] <= 1" not in js, "a foul's side is its yards' sign, not its code"
    assert "const off = y < 0;" in js and "(y < 0 ? -3 : 3)" in js


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
