"""A stat a league's game logs never carry is left ungraded, not graded as a real nought
(engine/simrecord.NO_LOG, 15 December 2026).

College box scores name no targets — engine/cfb/lineup says so outright ("with NFL targets and snap counts, and
college logs neither") — which is why the board's own college inputs take a receiver's targets from the route
chart's table, or from his catches over the league's catch rate (engine/simgameboard._cfb_rows, CFB_CATCH). The
record graded the sims' target lines against those logs all the same, and `float(got.get("targets") or 0.0)` turned
every absent line into a real nought. On the live site of 15 December the check read the CFB sims "leaning off" on
RB, TE and WR targets over 151 lines — sims 1.08, 1.64 and 3.39 against a real 0.00 that no receiver has ever had.
Three of the nine position stats the heartbeat flagged were that bug, and the noise sat on top of the finding under
it: the same league's passing volume running at about half the real.

    python3 tests/test_a_stat_the_logs_do_not_carry_is_not_a_real_nought.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import simrecord as R                                      # noqa: E402


def _sim(league):
    """One receiver with a targets line and a catches line, in a league given."""
    return {"league": league, "players": [
        {"name": "Dee Receiver", "side": 0, "pos": "WR",
         "lines": {"targets": {"p10": 1.0, "p50": 3.0, "p90": 6.0, "mean": 3.39},
                   "receptions": {"p10": 0.0, "p50": 2.0, "p90": 4.0, "mean": 2.03}}}]}


#: His real night as college logs keep it: catches and yards, never a target.
LINES = {R.name_key("Dee Receiver"): {"receptions": 3.0, "rec_yds": 41.0}}


def test_college_targets_are_not_graded_against_logs_that_hold_none():
    rows, _tds = R.grade_players(_sim("cfb"), LINES)
    stats = sorted(r["stat"] for r in rows)
    assert stats == ["receptions"], f"college targets graded off a log that holds none: {stats}"
    assert [r["actual"] for r in rows if r["stat"] == "receptions"] == [3.0], rows


def test_the_pros_targets_are_still_graded_and_a_real_nought_still_counts():
    """The NFL's logs do carry targets, so a receiver who drew none keeps his nought."""
    rows, _tds = R.grade_players(_sim("nfl"), LINES)
    by = {r["stat"]: r["actual"] for r in rows}
    assert by == {"targets": 0.0, "receptions": 3.0}, by


def test_the_run_off_readings_no_longer_see_a_college_nought():
    """`lean_by_role` and `players_off` are what the live check reads; neither may carry the made-up nought."""
    rows = []
    for i in range(R.ROLE_MIN_N + 5):
        got, _ = R.grade_players(_sim("cfb"), LINES)
        for r in got:
            rows.append(dict(r, name=f"Dee Receiver {i}"))
    assert "targets" not in R.lean_by_role(rows), R.lean_by_role(rows)
    games = [{"date": f"2026-11-{d:02d}", "players": [dict(r, name="Dee Receiver") for r in
                                                      R.grade_players(_sim("cfb"), LINES)[0]]}
             for d in range(1, 1 + R.OFF_MIN_GAMES + 1)]
    assert not [o for o in R._players_off_all(games) if o["stat"] == "targets"], R._players_off_all(games)
    # The control: the same receiver, the same nights, in the league whose logs do carry targets.
    pro = [{"date": g["date"], "players": [dict(r, name="Dee Receiver") for r in
                                           R.grade_players(_sim("nfl"), LINES)[0]]} for g in games]
    assert [o["stat"] for o in R._players_off_all(pro) if o["stat"] == "targets"], \
        "the pros' own nought is still a reading"


def test_only_a_stat_named_is_dropped():
    assert R.NO_LOG == {"cfb": ("targets",)}, R.NO_LOG
    rows, _tds = R.grade_players(_sim("cbb"), LINES)
    assert sorted(r["stat"] for r in rows) == ["receptions", "targets"], "no league but college drops targets"


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
