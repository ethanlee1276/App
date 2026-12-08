"""The Sim Games' maps are measured: the weekly job takes each one in its turn, and a never-measured map is measured
alone on any other day (3 December: the hour ran out before the last two jobs, and basketball's defence by zone and
hockey's defence map still read "unmeasured" four days later)."""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import inventionfit as I                               # noqa: E402
from engine import maintenance as M                                # noqa: E402


def _fresh_runs():
    try:
        os.remove(I._runs_path())
    except OSError:
        pass


def test_a_job_the_hour_left_out_goes_first_next_time():
    _fresh_runs()
    clock = {"t": 0.0}

    def runner(cmd):
        clock["t"] += 20 * 60
        return "ok", []
    first = I.run(runner=runner, now=lambda: clock["t"], say=lambda s: None)
    left = [n for n, v in first.items() if v == "not started"]
    assert "zones" in left and "rinkmap" in left, first
    clock["t"] = 0.0
    second = I.run(runner=runner, now=lambda: clock["t"], say=lambda s: None)
    ran = [n for n, v in second.items() if v == "ok"]
    assert ran == left[:3], (ran, left)
    # every job has had its turn within as many runs as the hour's budget needs to go round them all
    had = set(n for n, v in first.items() if v == "ok") | set(ran)
    for _ in range(-(-len(I.JOBS) // 3) - 2):
        clock["t"] = 0.0
        had |= {n for n, v in I.run(runner=runner, now=lambda: clock["t"], say=lambda s: None).items() if v == "ok"}
    assert had == {n for n, _c in I.JOBS}, {n for n, _c in I.JOBS} - had


def test_never_run_first_then_failures_then_the_oldest():
    jobs = (("a", ("x",)), ("b", ("x",)), ("c", ("x",)), ("d", ("x",)))
    runs = {"a": {"at": "2026-12-03T00:40:00", "status": "ok"}, "b": {"at": "2026-12-03T00:50:00", "status": "ok"},
            "c": {"at": "2026-12-03T00:45:00", "status": "failed (code 1)"}}
    assert [n for n, _c in I.in_turn(jobs, runs)] == ["d", "c", "a", "b"]


def test_only_runs_the_named_jobs():
    _fresh_runs()
    ran = []
    keep = I._run_one
    try:
        I._run_one = lambda cmd: (ran.append(cmd), ("ok", []))[1]
        out = io.StringIO()
        with redirect_stdout(out):
            assert I.main(["--only", "zones,rinkmap"]) == 0
            assert I.main(["--only", "nothing"]) == 2
    finally:
        I._run_one = keep
    assert ran == [("-m", "engine.courtfit", "--save"), ("-m", "engine.rinkfit", "--save")]


def test_one_league_measured_alone_keeps_the_others_verdict():
    from engine import courtfit as CF
    CF.save({"nba": {"make": {"holds": False}}, "cbb": {"make": {"holds": True, "m": 300.0, "w": 1.0}}})
    keep = CF.measure_conn
    try:
        CF.measure_conn = lambda conn, lg: {"make": {"holds": False, "m": 1000.0}, "mix": {}}
        out = io.StringIO()
        with redirect_stdout(out):
            CF.main(["--league", "nba", "--save"])
    finally:
        CF.measure_conn = keep
    got = CF.load()
    assert got["cbb"]["make"]["holds"] is True and got["nba"]["make"]["m"] == 1000.0


def test_an_unmeasured_map_is_measured_alone_on_another_day():
    from engine import courtfit as CF, rinkfit as RF
    for p in (CF._path(CF.STORE), RF._path(RF.STORE)):
        try:
            os.remove(p)
        except OSError:
            pass
    assert M._sim_maps_unmeasured()
    CF.save({lg: {"make": {"holds": False}, "mix": {"holds": False}} for lg in ("nba", "cbb")})
    RF.save({"map": {"holds": False}})
    assert not M._sim_maps_unmeasured()
    assert M._run_sim_maps(print) == ["engine.inventionfit (the Sim Games maps): not started in the sandbox"]
    src = open(os.path.join(ROOT, "engine", "maintenance.py")).read()
    assert 'state.get("simmaps_attempted") == today.isoformat()' in src
    assert "today.weekday() == 3" in src and "or heavy_running()" in src
    assert '"--only", ",".join(SIM_MAP_JOBS)' in src and M.SIM_MAP_JOBS == ("zones", "rinkmap")
    assert set(M.SIM_MAP_JOBS) <= {n for n, _c in I.JOBS}


def test_a_map_the_chores_could_not_start_is_started_later_that_day():
    """8 December 2026: asked only inside the day's chores, a morning that met the updater waiting let the day go by;
    every cycle after the chores asks again, once a day, and never into a restart, beside a heavy job, on Thursday or
    for maps already measured."""
    import datetime as dt
    from engine import courtfit as CF, rinkfit as RF
    for p in (CF._path(CF.STORE), RF._path(RF.STORE)):
        try:
            os.remove(p)
        except OSError:
            pass
    path = os.path.join(tempfile.mkdtemp(), "maint_state.json")
    monday, thursday = dt.date(2026, 12, 7), dt.date(2026, 12, 10)
    keep = (M.updater_waiting, M.heavy_running, M._run_sim_maps)
    started = []
    try:
        M._run_sim_maps = lambda log: (started.append(1), ["started"])[1]
        M.updater_waiting, M.heavy_running = (lambda now=None: "abc123"), (lambda but="": "")
        state = {}
        assert M.maybe_sim_maps(state, path, monday, lambda s: None) is False and not started, "never into a restart"
        M.updater_waiting = lambda now=None: ""
        M.heavy_running = lambda but="": "engine.lab"
        assert M.maybe_sim_maps(state, path, monday, lambda s: None) is False and not started, "never beside a heavy job"
        M.heavy_running = lambda but="": ""
        assert M.maybe_sim_maps(state, path, thursday, lambda s: None) is False, "Thursday's weekly job takes them"
        assert M.maybe_sim_maps(state, path, monday, lambda s: None) is True and started == [1]
        assert state["simmaps_attempted"] == monday.isoformat()
        assert M.maybe_sim_maps(state, path, monday, lambda s: None) is False and started == [1], "once a day"
        assert M.maybe_sim_maps(state, path, monday + dt.timedelta(days=1), lambda s: None) is True
        CF.save({lg: {"make": {"holds": False}, "mix": {"holds": False}} for lg in ("nba", "cbb")})
        RF.save({"map": {"holds": False}})
        assert M.maybe_sim_maps({}, path, monday, lambda s: None) is False, "measured maps start nothing"
    finally:
        M.updater_waiting, M.heavy_running, M._run_sim_maps = keep
    src = open(os.path.join(ROOT, "engine", "maintenance.py")).read()
    done = src[src.index('if not force and state.get("last_done") == today.isoformat():'):]
    assert "maybe_sim_maps(state, state_path, today, log)" in done[:1200], "asked again once the chores are done"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
