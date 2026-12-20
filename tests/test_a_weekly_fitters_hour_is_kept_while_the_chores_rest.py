"""A weekly fitter is cut off at its hour even while the chores lane rests.

20 December 2026, the owner: "the site is running very slow right now". The
06:20Z heartbeat said why. The box sat at load 4.9 on its one processor, a
404 took fourteen seconds to answer, and the deep refit started at 04:09 was
still running at 06:20: 131 minutes on a fifty-minute budget under an hour's
ceiling (engine/maintenance.WEEKLY_JOB_TIMEOUT_S). The daily chores had
stopped at their own time limit and were resting (launch.CHORE_REST_S).

That is the whole bug. The ceiling is enforced by `reap_children`, which is
called from `run_if_due` — inside the daily lane. A lane killed at its limit
takes its process group with it, leaves the fitters "to their own ceiling",
and takes the in-memory `_CHILDREN` with it too; the pid files on disk are
all that is left, and nothing read them until the lane woke two hours later.

So the board loop reads them itself, every cycle, whatever the lane is doing:
`maintenance.reap_weekly` off `launch._reap_weekly`.

Run directly: `python3 tests/test_a_weekly_fitters_hour_is_kept_while_the_chores_rest.py`
"""
import inspect
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import launch                                         # noqa: E402
from engine import maintenance as M                   # noqa: E402

MODULE = "engine.deepfit"
OK = []


def check(name, cond):
    assert cond, name
    OK.append(name)


def _sleeper():
    """A child in its own session, as the weekly jobs are started, waited for
    until the kernel shows its command line: `maintenance._pid_runs` reads
    /proc to tell a live job from a reused pid, and a child that has not
    finished exec'ing yet shows none — which on a loaded box read as a job
    that had already finished."""
    proc = subprocess.Popen([sys.executable, "-c", f"import time; time.sleep(600)  # {MODULE}"],
                            start_new_session=True)
    for _ in range(200):
        if M._pid_runs(proc.pid, MODULE):
            return proc
        time.sleep(0.05)
    raise AssertionError("the sleeper never showed its command line")


def _pid_file(d: Path, pid: int, started: float) -> Path:
    p = d / f"weekly_{MODULE.rsplit('.', 1)[-1]}.pid"
    p.write_text(json.dumps({"pid": pid, "module": MODULE, "started": started}), encoding="utf-8")
    return p


def _alive(pid: int) -> bool:
    for _ in range(50):
        try:
            if os.waitpid(pid, os.WNOHANG) != (0, 0):
                return False
        except ChildProcessError:
            return False
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        time.sleep(0.05)
    return True


def _stop(proc):
    """Leave no sleeper behind, however this test ends (its own session)."""
    for kill in (lambda: os.killpg(proc.pid, signal.SIGKILL), proc.kill):
        try:
            kill()
            break
        except OSError:
            continue
    try:
        proc.wait(timeout=5)
    except Exception:                                          # noqa: BLE001
        pass


def _in_scratch(fn):
    """Run `fn(dir, sleeper)` with maintenance's child directory in a scratch
    folder, and the sleeper stopped whatever happens."""
    d = Path(tempfile.mkdtemp())
    was, proc = M._child_dir, _sleeper()
    M._child_dir = lambda: d
    try:
        return fn(d, proc)
    finally:
        M._child_dir = was
        _stop(proc)


# 1-3: a fitter past the hour is killed, recorded as cut off, and its pid file cleared.
def _past_the_hour(d, proc):
    _pid_file(d, proc.pid, time.time() - M.WEEKLY_JOB_TIMEOUT_S - 1)
    said = M.reap_weekly(log=lambda _l: None)
    check("a fitter past its hour is cut off", any("cut off" in s for s in said))
    check("and really killed", not _alive(proc.pid))
    jobs = json.loads((d / "weekly_jobs.json").read_text(encoding="utf-8"))
    check("the desk says it was cut off", jobs[MODULE]["cut_off"] is True
          and jobs[MODULE]["running"] is False)
    check("its pid file is cleared", not (d / "weekly_deepfit.pid").exists())


# 5-6: a fitter inside its hour is left alone.
def _inside_the_hour(d, proc):
    pf = _pid_file(d, proc.pid, time.time() - 60)
    said = M.reap_weekly(log=lambda _l: None)
    check("a fitter inside its hour is left alone", said == [] and pf.exists())
    check("and still running", _alive(proc.pid))


if __name__ == "__main__":                        # pragma: no cover
    _in_scratch(_past_the_hour)


    _in_scratch(_inside_the_hour)


    # 7: the board loop reads the ceiling every cycle, before it kicks the lanes.
    src = inspect.getsource(launch.refresh_forever) if hasattr(launch, "refresh_forever") else ""
    if "_kick_chores()" not in src:
        for _n, _f in vars(launch).items():
            if callable(_f) and getattr(_f, "__module__", "") == "launch":
                try:
                    s = inspect.getsource(_f)
                except (OSError, TypeError):
                    continue
                if "_kick_chores()" in s:
                    src = s
                    break
    check("the board loop reads the ceiling beside the lanes",
          "_reap_weekly()" in src and src.index("_reap_weekly()") < src.index("_kick_chores()"))

    # 8: and it is maintenance.reap_weekly it reads, not the lane's own reaper.
    check("off maintenance.reap_weekly", "reap_weekly" in inspect.getsource(launch._reap_weekly))

    # 9: a ceiling that cannot be read is not an outage.
    was = M.reap_weekly
    M.reap_weekly = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no cache dir"))
    try:
        launch._reap_weekly()
        check("a ceiling that will not read never raises", True)
    finally:
        M.reap_weekly = was

    print(f"{len(OK)} tests passed.")
