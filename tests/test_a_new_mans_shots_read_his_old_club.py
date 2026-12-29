"""A man new to his club: the shots he took for the last one count too (engine/nba/shooting, QB_HOOPS_NEW_CLUB).

His points and threes are rebuilt from his shots a minute over his games for this club alone, so a traded man or a
college transfer is read off three or four nights. Measured on 8,610 NBA and 60,709 college games (the numbers are
beside the constant): his old club's last twenty games at a tenth of their weight read closer in every season. These
hold:

  * off, nothing moves: the read is the one it was, to the last digit;
  * on, the shots a minute are the two clubs' together at that weight, and his make rates stay as they were;
  * a man with twenty games for his club is not touched, nor one with no other games;
  * only the twenty games before the move count, however long his record is;
  * the pick says so.

Run directly: `python3 tests/test_a_new_mans_shots_read_his_old_club.py`
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import shooting as SH                        # noqa: E402

LG = {"p3": 0.36, "p2": 0.55, "pf": 0.78}


def _game(mins=30.0, fga=10, fg3a=4, fta=2, fgm=5, fg3m=1, ftm=2):
    return {"min": mins, "fga": fga, "fg3a": fg3a, "fta": fta, "fgm": fgm, "fg3m": fg3m, "ftm": ftm,
            "pts": 2 * (fgm - fg3m) + 3 * fg3m + ftm}


NEW = [_game(fga=20, fg3a=10, fgm=8, fg3m=4) for _ in range(4)]
OLD = [_game() for _ in range(30)]


def _with(flag, fn):
    was = os.environ.pop(SH.NEW_CLUB_ENV, None)
    try:
        if flag:
            os.environ[SH.NEW_CLUB_ENV] = flag
        return fn()
    finally:
        os.environ.pop(SH.NEW_CLUB_ENV, None)
        if was is not None:
            os.environ[SH.NEW_CLUB_ENV] = was


def test_off_it_is_the_read_it_was():
    read = _with(None, lambda: SH.bundle(NEW, NEW + OLD, LG))
    assert "old_club" not in read
    assert abs(SH.structural(read)["fg3m"] - 10 / 30 * SH.shrunk(4 * 4 + 30, 4 * 10 + 30 * 4, SH.K3, 0.36)) < 1e-12


def test_on_the_two_clubs_shots_are_read_together():
    read = _with("on", lambda: SH.bundle(NEW, NEW + OLD, LG))
    s, off = SH.structural(read), SH.structural({k: v for k, v in read.items() if k != "old_club"})
    w = SH.NEW_CLUB_W
    assert w == 0.1
    three_a_minute = (40 + w * 80) / (120 + w * 600)          # four games here, twenty of the thirty there
    assert abs(s["fg3m"] - three_a_minute * s["p3"]) < 1e-12
    assert (s["p3"], s["p2"], s["pf"]) == (off["p3"], off["p2"], off["pf"]), "his make rates read any club already"
    assert s["pts"] < off["pts"] and s["fg3m"] < off["fg3m"], "he shot half as often before the move"
    assert s["pts_raw"] == off["pts_raw"], "the rate it is swapped against is still this club's games"


def test_a_settled_man_is_not_touched():
    long_here = [_game() for _ in range(20)]
    assert "old_club" not in _with("on", lambda: SH.bundle(long_here, long_here + OLD, LG))
    assert "old_club" not in _with("on", lambda: SH.bundle(NEW, NEW, LG)), "a first-year man has no old club"
    assert "old_club" not in _with("on", lambda: SH.bundle(NEW, None, LG))


def test_the_pick_says_so_and_the_number_moves():
    rate = 4 / 30
    off_m, off_note = _with(None, lambda: SH.projection_mult("fg3m", rate, SH.bundle(NEW, NEW + OLD, LG)))
    on_m, on_note = _with("on", lambda: SH.projection_mult("fg3m", rate, SH.bundle(NEW, NEW + OLD, LG)))
    assert on_m < off_m
    assert "4 recent games for this team" in on_note and "this team" not in off_note
    # a man back from a whole season out has older games for this same club: "his last team" would be false of him
    assert "taken before those" in on_note and "last one" not in on_note
    # the number is the read's own: the raw rate times the step is the threes a minute it rebuilt
    s = SH.structural(_with("on", lambda: SH.bundle(NEW, NEW + OLD, LG)))
    assert abs(rate * on_m - s["fg3m"]) < 1e-4


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, f in tests:
        try:
            f()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
