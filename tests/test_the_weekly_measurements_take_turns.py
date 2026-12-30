"""The small weekly measurements take turns behind the deep refit (30 December 2026).

On Wednesday the chores start the deep refit and eight measurements with it. The box has one processor, and all nine
started within six seconds: on 23 December the eight ran 1 to 29 minutes beside the refit, inside the fifty it stops itself
after, and six days later that round still owed college football, the NBA and the NFL's props. On the 30th the load read 12.
Now each waits until neither the refit, the Lab nor another of them runs (engine/maintenance.SCOUTS, `launch_waiting`).
The ranks (engine/rankfit), which were a step inside the web server until that day, are the ninth, and last.

CONTROL: with the launcher as it was, all nine start at once and the first test fails.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import maintenance as M  # noqa: E402


class _Proc:
    """A child that runs until the test ends it."""
    pid = 2 ** 30                       # no process has it

    def __init__(self, module):
        self.module, self.code = module, None

    def poll(self):
        return self.code

    def wait(self):
        return self.code


class _Box:
    """The launcher with its processes made up: what started, in order, and what runs."""
    def __enter__(self):
        self.dir, self.started, self.said = Path(tempfile.mkdtemp(prefix="qb-turns-")), [], []
        self.kept = (M._child_dir, M._child_log_path, subprocess.Popen, dict(M._CHILDREN), M.updater_waiting, M.ROOT)
        M._CHILDREN.clear()
        M._child_dir = lambda: self.dir
        M._child_log_path = lambda module: self.dir / f"weekly_{module.rsplit('.', 1)[-1]}.log"
        M.ROOT = self.dir

        def popen(cmd, **kw):
            p = _Proc(cmd[cmd.index("-m") + 1])
            self.started.append(p)
            return p
        subprocess.Popen = popen
        return self

    def __exit__(self, *a):
        M._child_dir, M._child_log_path, subprocess.Popen, kids, M.updater_waiting, M.ROOT = self.kept
        for c in M._CHILDREN.values():
            c["fh"].close()
        M._CHILDREN.clear()
        M._CHILDREN.update(kids)

    def log(self, line):
        self.said.append(line)

    def names(self):
        return [p.module for p in self.started]

    def end(self, module):
        next(p for p in self.started if p.module == module and p.code is None).code = 0
        M.reap_children(self.log)

    def line(self):
        p = self.dir / M.WAITING_NAME
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def test_on_wednesday_only_the_refit_starts():
    with _Box() as b:
        out = M._run_deep_refit(b.log)
        assert b.names() == ["engine.deepfit"], b.names()
        assert b.line() == list(M.SCOUTS), "and the others stand in line, in the order they were asked for"
        assert sum("waits its turn behind engine.deepfit" in x for x in out) == len(M.SCOUTS) == 9, out
        M._run_deep_refit(b.log)
        assert b.names() == ["engine.deepfit"] and b.line() == list(M.SCOUTS), "asked twice, one place each"


def test_they_start_one_after_another_once_the_refit_is_over():
    with _Box() as b:
        M._run_deep_refit(b.log)
        assert M.launch_waiting(b.log) == [] and len(b.started) == 1, "none beside the refit"
        b.end("engine.deepfit")
        for i, m in enumerate(M.SCOUTS):
            M.launch_waiting(b.log)
            assert b.names() == ["engine.deepfit"] + list(M.SCOUTS[:i + 1]), b.names()
            M.launch_waiting(b.log)
            assert len(b.started) == i + 2, f"another started beside {m}"
            b.end(m)
        assert b.line() == [] and M.launch_waiting(b.log) == [] and len(b.started) == 1 + len(M.SCOUTS), "each once"


def test_none_starts_into_a_restart_and_the_lab_goes_first():
    with _Box() as b:
        M._keep_waiting(["engine.qblean"])
        M.updater_waiting = lambda now=None: "abc1234"
        assert M.launch_waiting(b.log) == [] and b.names() == [] and b.line() == ["engine.qblean"]
        M.updater_waiting = lambda now=None: ""
        M._spawn_module("engine.lab", b.log)
        assert M.launch_waiting(b.log) == [] and b.names() == ["engine.lab"]
        b.end("engine.lab")
        M.launch_waiting(b.log)
        assert b.names() == ["engine.lab", "engine.qblean"] and b.line() == []


def test_a_job_that_is_not_one_of_them_starts_as_it_did_and_one_alone_starts_at_once():
    with _Box() as b:
        M._spawn_module("engine.deepfit", b.log)
        M._spawn_module("engine.boardlearn", b.log, args=("--auto",))
        assert b.names() == ["engine.deepfit", "engine.boardlearn"]
        b.end("engine.deepfit")
        M._spawn_module("engine.qblean", b.log)
        assert b.names()[-1] == "engine.qblean" and b.line() == [], "nothing in front of it: no waiting for the next cycle"


def test_one_that_cannot_start_keeps_its_place_and_a_broken_line_is_an_empty_one():
    with _Box() as b:
        M._keep_waiting(["engine.basefit", "engine.qblean"])
        real, subprocess.Popen = subprocess.Popen, lambda *a, **k: (_ for _ in ()).throw(OSError("no memory"))
        assert "could not start" in M.launch_waiting(b.log)[0] and b.line() == ["engine.basefit", "engine.qblean"]
        subprocess.Popen = real
        for bad in ("{", '{"a": 1}', '["engine.nothing"]'):
            (b.dir / M.WAITING_NAME).write_text(bad, encoding="utf-8")
            assert M._waiting() == [] and M.launch_waiting(b.log) == []


def test_every_cycle_looks_at_the_line():
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    body = src[src.index("def run_if_due("):src.index("def _chore_lock(")]
    assert body.index("launch_waiting(log)") < body.index('state.get("last_done") == today.isoformat()'), \
        "before the once-a-day gate: the line is looked at on the cycles after the day's chores"
    ran = src[src.index("def _run_deep_refit("):src.index("def _continue_deep_refit(")]
    assert all(f'_spawn_module("{m}", log)' in ran for m in M.SCOUTS), "every one the refit starts takes turns"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
