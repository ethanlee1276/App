"""Every football Sim Game shown ends on a final games end on (7 December 2026).

Ethan: "we need to work on the final scores for these games. Specifically nfl I've noticed they are weird final scores
that doesn't make sense or would take a lot of random stuff to happen." The typical game already ended on a common
final (engine/simgame.TYPICAL_COMMON); the upset, the shootout, the low-scoring game, the blowout and the thriller were
each still the one game nearest their kind's middle, whatever it ended on: seven prices of the suite's match showed
11-20, 12-41, 20-41, 14-13 and 32-33 among them, finals the league's 2,575 regular-season games of 2017-2026 ended on
once or never. Now:

  * every kind's game is drawn as the typical game's is (engine/simgame.KIND_COMMON, `typical_final`): of the finals
    its games end on at least that share as often as their commonest, the one nearest the kind's own middle;
  * a tail kind's finals are counted over its games nearest its aimed score (`aim_pool`), so the score shown stays
    where the kind's games go, and every game shown is still one of its kind's (the cut the page states holds);
  * football's kept files and their if-he-sits versions are played once more from the same seeds (simgame_build
    KINDS_KEY); the other leagues' engines pick as before and their files are not played again.

    python3 tests/test_every_sim_kind_ends_on_a_common_final.py
"""
import importlib
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import simgame as S                                    # noqa: E402


def test_a_tail_kind_counts_its_finals_over_the_games_nearest_its_aim():
    finals = [(10, 31)] * 9 + [(13, 35)] * 2 + [(17, 38)] * 4 + [(14, 38)] * 1 + [(10, 34)] * 4
    runs = SimpleNamespace(away=[a for a, _ in finals], home=[h for _, h in finals])
    members = list(range(len(finals)))
    near = [i for i in members if runs.home[i] + runs.away[i] >= 48]          # the games nearest a 55-point aim
    # counted over every member, 10-31 (nine games) sets the bar and 17-38 (four) is under half of it
    got = S.typical_final(runs, members, 0.5, (21.0, 55.0, 4.0, 8.0))
    assert {(runs.away[i], runs.home[i]) for i in got} == {(10, 31)}, got
    # counted over the games nearest the aim, 17-38 is their commonest; the games returned are every member on it
    got = S.typical_final(runs, members, 0.5, (21.0, 55.0, 4.0, 8.0), among=near)
    assert {(runs.away[i], runs.home[i]) for i in got} == {(17, 38)} and len(got) == 4, got


def test_every_kind_shown_ends_on_one_of_its_commoner_finals():
    T = importlib.import_module("test_sim_game")
    for spread, total in ((-3.0, 45.5), (-9.0, 44.0)):
        m = S.Match(T._inputs(spread=spread, total=total))
        base = S.base_seed(m.home, m.away, "2026-12-07")
        S.calibrate(m, base, rounds=1, trials=150)
        runs = S.simulate(m, 1500, base)
        marg = [runs.home[i] - runs.away[i] for i in range(len(runs))]
        med = S._quantile(sorted(marg), 0.5)
        fav = 1 if med > 0 else 0
        keys = S._key_players(m, runs)
        for kind, (members, share, aim) in S.kinds(runs, fav).items():
            if kind != "typical" and (share < 0.02 or len(members) < 40):
                continue
            i = S.pick_game(runs, keys, members, around=list(range(len(runs))) if kind == "typical" else None,
                            aim=aim, common=S.TYPICAL_COMMON if kind == "typical" else S.KIND_COMMON)
            assert i in members, (kind, i)
            pool = S.aim_pool(runs, members, aim) if aim else members
            n_of = Counter((runs.away[j], runs.home[j]) for j in pool)
            got = n_of[(runs.away[i], runs.home[i])]
            assert got >= S.KIND_COMMON * max(n_of.values()) - 1e-9, (kind, runs.away[i], runs.home[i], got,
                                                                       n_of.most_common(3))


def test_the_rule_is_footballs_and_its_files_are_played_once_more():
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert 'common=TYPICAL_COMMON if kind_name == "typical" else KIND_COMMON' in src
    assert "members = typical_final(runs, members, common, (mm, mt, sm, stt), among=pool if aim else None)" in src
    assert S.KIND_COMMON == S.TYPICAL_COMMON == 0.5
    import simgame_build as B
    assert B.KINDS_KEY == {"nfl": "-kinds1", "cfb": "-kinds1"}, B.KINDS_KEY
    bsrc = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert "+ LEGS_KEY + SHOWN_KEY + KINDS_KEY.get(league, \"\")" in bsrc
    assert "+ SITS_KEY\n                        + KINDS_KEY.get(league, \"\"))" in bsrc
    # the other leagues' engines pick their own games, untouched
    for f in ("simcourt.py", "simrink.py", "simdiamond.py"):
        assert "KIND_COMMON" not in (ROOT / "engine" / f).read_text(encoding="utf-8"), f


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
