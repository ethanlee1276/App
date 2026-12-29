"""College's own week off (engine/hoops.for_league, QB_CBB_WEEK_OFF): the NBA's cut for a long break is not college's.

A club that has not played for seven days is read by the NBA's rest table, 4% of a man's minutes gone; measured on five
college seasons he keeps them (the numbers are beside the constant). These hold:

  * off, which is the default, college reads as it did;
  * on, a man's minutes after such a week are his usual ones, the other nights are as they were;
  * the NBA and the WNBA never move.

Run directly: `python3 tests/test_college_after_a_week_off.py`
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nba_build as NB                                       # noqa: E402
from engine import hoops as H                                # noqa: E402
from engine.nba.minutes import context_norms, project_minutes  # noqa: E402


def _with(flag, fn):
    was = os.environ.pop("QB_CBB_WEEK_OFF", None)
    try:
        if flag:
            os.environ["QB_CBB_WEEK_OFF"] = flag
        return fn()
    finally:
        os.environ.pop("QB_CBB_WEEK_OFF", None)
        if was is not None:
            os.environ["QB_CBB_WEEK_OFF"] = was


def _night(league, rest, rests=("1day",) * 5):
    tune = H.for_league(league)
    _b, norm = context_norms([None] * 5, list(rests), range(5), True, tune)
    return project_minutes(30.0, 0.0, True, True, rest=rest, rest_norm=norm, tune=tune)


def test_a_week_without_a_game_is_the_category_it_mends():
    assert NB.schedule_density({}, "DUKE", "2027-01-20")["rest"] == "2plus"
    six = {"2027-01-14": [{"home": "DUKE", "away": "UNC"}]}
    assert NB.schedule_density(six, "DUKE", "2027-01-20")["rest"] == "1day"


def test_off_college_reads_as_it_did():
    assert _with(None, lambda: H.for_league("cbb")) is H.CBB
    assert _with(None, lambda: _night("cbb", "2plus")) == 28.8


def test_on_he_keeps_his_minutes_after_a_week_off():
    assert _with("on", lambda: _night("cbb", "2plus")) == 30.0
    # A base that holds such a night is no longer lifted for the cut it never took.
    held = ("2plus",) + ("1day",) * 4
    assert _with(None, lambda: _night("cbb", "1day", held)) > 30.0 == _with("on", lambda: _night("cbb", "1day", held))
    for rest in ("1day", "b2b_home", "3in4", "4in6_road"):
        assert _with("on", lambda: _night("cbb", rest)) == _with(None, lambda: _night("cbb", rest)), rest


def test_the_build_prices_off_the_switched_table():
    """The build takes its tuning from `hoops_fit.fitted_tuning`, which once began from the table itself: the switch then
    moved the replays and no pick."""
    from engine import db
    from engine.hoops_fit import fitted_tuning
    conn = db.connect(":memory:")
    was = dict(H.CBB.rest_mult)
    assert _with(None, lambda: fitted_tuning(conn, "cbb")[0]).rest_mult == was
    assert _with("on", lambda: fitted_tuning(conn, "cbb")[0]).rest_mult == {**was, "2plus": 1.0}
    assert _with("on", lambda: fitted_tuning(conn, "nba")[0]).rest_mult == H.NBA.rest_mult


def test_the_professionals_never_move():
    for lg in ("nba", "wnba"):
        assert _with("on", lambda: H.for_league(lg)) is H.LEAGUES[lg]
        assert _with("on", lambda: _night(lg, "2plus")) == _with(None, lambda: _night(lg, "2plus"))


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
