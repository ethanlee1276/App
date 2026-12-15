"""No weekly child starts from a test (15 December 2026).

The daily chores and the settle pass start the box's weekly jobs as detached
children (engine/maintenance `_spawn_module`): the Lab, the bug scan, the
deep refit's fitters, the Sim Games maps, board learning and the
quarterbacks' re-read. A test that runs the chores reached that for real in
a fresh checkout. The quarterbacks' re-read starts whenever
data/cache/qb_lean.json is missing or of an older shape, so it also starts
under the suite's sandbox (QB_MODELS_DIR, which run_tests.py sets). A test
file run directly has no sandbox, so the Lab, the bug scan, the maps and
board learning started too. The Lab is due whenever web/data/backtest.json
is missing. It replayed every sport into the checkout's backtest.json, and
its pid file in data/cache held the Wednesday deep refit behind it
(`heavy_running`) in whatever test came next.

`no_children(mp)` notes each start in SPAWNED and makes none. It also gives
the test a folder of its own for the pid files, the updater's notes and the
jobs' outcomes. `watch_popen(mp)` lets a test assert that nothing it ran
reached `subprocess.Popen` for an engine module.
"""
import tempfile
from pathlib import Path

#: The weekly children asked for since the last `no_children`; none of them is started.
SPAWNED: list = []


def no_children(mp) -> list:
    """Stub the weekly children's launcher and the folder their notes live in (see the module's words)."""
    from engine import maintenance
    SPAWNED.clear()
    mp.setattr(maintenance, "_spawn_module",
               lambda module, log, args=(): SPAWNED.append(module) or [f"{module}: not started in a test"])
    child = Path(tempfile.mkdtemp(prefix="qb-children-"))
    mp.setattr(maintenance, "_child_dir", lambda: child)
    return SPAWNED


def watch_popen(mp) -> list:
    """`subprocess.Popen`, watched: an engine module started as a process is noted in the list returned and
    refused; anything else starts as before."""
    import subprocess
    started = []
    real = subprocess.Popen

    def popen(args, *a, **kw):
        argv = [str(x) for x in (args if isinstance(args, (list, tuple)) else [args])]
        if "-m" in argv and any(x.startswith("engine.") for x in argv):
            started.append(argv[argv.index("-m") + 1])
            raise OSError("no weekly child may start in a test")
        return real(args, *a, **kw)

    mp.setattr(subprocess, "Popen", popen)
    return started
