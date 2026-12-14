"""A count switch that waits says why, where it can be read (14 December 2026).

The count curves (step AKN, engine/nba/prob.COUNT_SPREAD) were measured on 1 December. Each league's switch
(engine/nba/switches `count`, `count_cbb`) goes on only after that league's weekly refit has fitted its calibration
on the narrow curve, the day it finishes the league, clean (engine/deepfit `_refit_sport`). On 14 December both were
still off: the NBA's refit had last finished on the 11th and college's on the 10th, and the heartbeat could not say
which of the waits held them. The refit's log, the only place that said, is written over every night, and a refit
that was cut off, or not clean (a fitter failed, or was set aside as too long for a run), said nothing of the switch
at all. These hold:

  * every refit that leaves a count switch where it was keeps why beside it (`switches.note_wait`): cut off, not
    clean (and what was not), its calibration fitted earlier in the round, or not fitted on the narrow curve;
  * a clean refit throws it and clears the wait; a switch already where its verdict asks keeps no wait;
  * the heartbeat shows the wait, and what the box keeps that says which wait it was (`deepfit.count_store`: the
    league's last finished refit, its count markets' fit days, any not fitted on the narrow curve).

    python3 tests/test_a_count_switch_that_waits_says_why.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

from engine.nba import prob as P, switches as W              # noqa: E402


def _fresh():
    os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
    for k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
        os.environ.pop(k, None)
    from engine import calibrate
    Path(calibrate.DEFAULT_PATH).unlink(missing_ok=True)
    calibrate.reset_cache()


def _store_fitted_today(sport):
    """What calibrate.py leaves behind: each count market fitted today, stamped with the narrow curve's share."""
    import datetime as dt
    from engine import calibrate
    path = Path(calibrate.DEFAULT_PATH)
    stored = json.loads(path.read_text()) if path.is_file() else {}
    for m, k in P.COUNT_SPREAD[sport].items():
        stored[f"{sport}:{m}"] = {"temperature": 1.0, "intercept": 0.0, "samples": 5000, "market": m,
                                  "sport": sport, "fitted_at": dt.date.today().isoformat(), "basis": "history",
                                  "count_share": k}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stored))


class _Done:
    def __init__(self, code=0):
        self.returncode, self.stdout, self.stderr = code, "", ""


class _Clock:
    """time.monotonic for the refit: a fitter that "runs" moves it on by what the test says it took."""
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _refit(sport, outcome, skip=()):
    """Run the league's refit with each fitter's outcome given by ``outcome(script)``: 0 (ran), 1 (failed),
    "cut" (still running when its time ran out, a short time in) or "whole" (its whole time and not done)."""
    import subprocess
    import time
    from engine import deepfit as D
    keep_run, keep_clock = subprocess.run, time.monotonic
    clock = _Clock()

    def fake(cmd, **kw):
        got = outcome(cmd[1])
        if got == "cut":
            clock.now += 60
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout") or 1)
        if got == "whole":
            clock.now += D.TIMEOUT_S
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout") or 1)
        if cmd[1] == "calibrate.py" and got == 0:
            _store_fitted_today(sport)
        return _Done(got)
    subprocess.run, time.monotonic = fake, clock
    try:
        return D._refit_sport(sport, deadline=clock.now + 3200, skip=skip)
    finally:
        subprocess.run, time.monotonic = keep_run, keep_clock


def test_a_refit_that_was_not_clean_keeps_why():
    _fresh()
    lines, finished = _refit("nba", lambda s: 1 if s == "calibrate.py" else 0)
    e = W.entry("count")
    assert finished and not W.is_on("count"), lines
    assert "not a clean refit" in e.get("waits", "") and "temperatures failed" in e["waits"], e
    assert e.get("waited"), e
    assert any("count switch waits" in ln for ln in lines), lines


def test_a_fitter_set_aside_as_too_long_is_named():
    _fresh()
    lines, finished = _refit("nba", lambda s: "whole" if s == "playerfit.py" else 0)
    e = W.entry("count")
    assert finished and not W.is_on("count"), lines
    assert "player memory set aside as too long" in e.get("waits", ""), (e, lines)


def test_a_refit_cut_off_keeps_that_it_resumes():
    _fresh()
    lines, finished = _refit("cbb", lambda s: "cut" if s == "playerfit.py" else 0)
    e = W.entry("count_cbb")
    assert not finished and not W.is_on("count_cbb"), lines
    assert "cut off" in e.get("waits", "") and "resumes" in e["waits"], e


def test_the_waits_the_refit_already_said_are_kept_too():
    _fresh()
    _store_fitted_today("nba")
    lines, finished = _refit("nba", lambda s: 0, skip=("temperatures",))
    assert finished and not W.is_on("count"), lines
    assert W.entry("count").get("waits") == "its calibration was fitted earlier this round", W.entry("count")


def test_a_clean_refit_throws_it_and_clears_the_wait():
    _fresh()
    _refit("nba", lambda s: 1 if s == "calibrate.py" else 0)
    assert W.entry("count").get("waits")
    lines, finished = _refit("nba", lambda s: 0)
    e = W.entry("count")
    assert finished and W.is_on("count") and e.get("since"), (e, lines)
    assert "waits" not in e and "waited" not in e, e
    # thrown: a later refit that is not clean leaves it on and keeps no wait (there is nothing to wait for)
    _refit("nba", lambda s: 1 if s == "calibrate.py" else 0)
    assert W.is_on("count") and "waits" not in W.entry("count"), W.entry("count")


def test_a_switch_the_box_sets_keeps_no_wait():
    _fresh()
    os.environ["QB_NBA_COUNT_SPREAD"] = "0"
    try:
        _refit("nba", lambda s: 1 if s == "calibrate.py" else 0)
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)
    assert "waits" not in W.entry("count"), W.entry("count")


def test_the_store_says_which_wait_held_it():
    from engine import deepfit as D
    _fresh()
    d = Path(tempfile.mkdtemp())
    state = d / "deepfit_state.json"
    state.write_text(json.dumps({"round": "2026-12-09", "left": ["nba", "cbb"],
                                 "pieces": {"nba": {"done": "2026-12-11", "seconds": 2900}}}))
    cal = d / "calibration.json"
    k = P.COUNT_SPREAD["nba"]
    stored = {f"nba:{m}": {"temperature": 1.0, "fitted_at": "2026-12-10", "count_share": v} for m, v in k.items()}
    stored["nba:reb"] = {"temperature": 1.0, "fitted_at": "2026-12-10"}           # fitted on the wide curve
    del stored["nba:tov"]                                                          # never fitted
    cal.write_text(json.dumps(stored))
    got = D.count_store("nba", state_path=state, cal_path=cal)
    assert got["refit_done"] == "2026-12-11", got
    assert got["fitted"] == [None, "2026-12-10"], got
    assert sorted(got["off_curve"]) == ["reb", "tov"], got
    assert D.count_store("wnba", state_path=state, cal_path=cal) == {}
    none = D.count_store("cbb", state_path=d / "missing.json", cal_path=d / "missing.json")
    assert none["refit_done"] is None and none["fitted"] == [None] and len(none["off_curve"]) == len(P.COUNT_SPREAD["cbb"])
    # read again only when the file changes
    cal.write_text(json.dumps({f"nba:{m}": {"temperature": 1.0, "fitted_at": "2026-12-14", "count_share": v}
                               for m, v in k.items()}) + " ")
    again = D.count_store("nba", state_path=state, cal_path=cal)
    assert again["fitted"] == ["2026-12-14"] and again["off_curve"] == [], again


def test_the_heartbeat_shows_the_wait_and_the_store():
    import launch
    from engine import deepfit as D
    _fresh()
    _refit("nba", lambda s: 1 if s == "calibrate.py" else 0)
    d = Path(tempfile.mkdtemp())
    keep = D.STATE_PATH
    D.STATE_PATH = str(d / "deepfit_state.json")
    Path(D.STATE_PATH).write_text(json.dumps({"pieces": {"nba": {"done": "2026-12-11"}}}))
    try:
        pub = launch._nba_switches_public()
    finally:
        D.STATE_PATH = keep
    c = pub["count"]
    assert c["on"] is False and "not a clean refit" in c.get("waits", "") and c.get("waited"), c
    assert c["store"]["refit_done"] == "2026-12-11" and isinstance(c["store"]["off_curve"], list), c
    assert "store" in pub["count_cbb"] and "waits" not in pub["count_cbb"], pub["count_cbb"]
    assert "store" not in pub["spread"] and "waits" not in pub["rotation"], pub


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
