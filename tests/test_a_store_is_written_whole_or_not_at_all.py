"""A full disk, or a restart in the middle of a write, leaves every store as it was.

30 December 2026, the audit of what happens when something breaks. ``open(path, "w")`` empties the file before the first
word goes in; on a full disk (the box, 1 and 4 October 2026) nothing goes in after it. More than sixty writes in engine/
were made that way: the fits every board's numbers stand on, the odds feed's budget, the pre-registered tests, the
fights' weigh-ins. Their readers answer an empty file with "nothing here", and most of them hold every league in one
file and are written by reading them first, so the next league's fit then saved itself alone.

The disk is made full for real: the process may not write a byte more to any file (RLIMIT_FSIZE).

    python3 tests/test_a_store_is_written_whole_or_not_at_all.py
"""
from __future__ import annotations

import ast
import json
import os
import resource
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(ROOT))
_MODELS = tempfile.mkdtemp()
os.environ["QB_MODELS_DIR"] = _MODELS

from engine import (altcurve, conformal, courtfit, hypotheses, losspatterns, modelstate, oddsbudget, playsim,    # noqa: E402
                    prereg, propcal, rinkfit, rolechange, rookies, shelfstop)
from engine.cfb import status                                      # noqa: E402
from engine.nhl import endgame                                     # noqa: E402
from engine.ufc import camp, environment, weighin                  # noqa: E402

NEW = {"new": 1, "pad": "n" * 300}


class _FullDisk:
    """No file may grow by a byte: a write empties it or makes it, and fails, as on a disk with nothing left."""

    def __enter__(self):
        self.was = resource.getrlimit(resource.RLIMIT_FSIZE)
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, self.was[1]))

    def __exit__(self, *a):
        resource.setrlimit(resource.RLIMIT_FSIZE, self.was)


def _stores():
    """``(name, its file, save)`` for stores of every kind: the fits, the budget, what was written down by hand."""
    d = Path(tempfile.mkdtemp())
    byhand = {"prereg": lambda p: prereg.save(NEW, p), "hypotheses": lambda p: hypotheses.save(NEW, p),
              "losspatterns": lambda p: losspatterns.save(NEW, p), "shelfstop": lambda p: shelfstop.save(NEW, p),
              "oddsbudget": lambda p: oddsbudget.save(oddsbudget.BudgetState(), p),
              "propcal": lambda p: propcal.save_pairs({"pts": [(.5, 1)] * 50}, 2026, p),
              "cfb status": lambda p: status.record("Texas", "2026-12-31", path=p),
              "camp": lambda p: camp.record_gym("A Fighter", "A Gym", path=p),
              "weigh-in": lambda p: weighin.record("A Fighter", 170.0, "welterweight", path=p),
              "card": lambda p: environment.record_card("2026-12-31", "Arena", "City", path=p)}
    out = [(n, d / (n.replace(" ", "_") + ".json"), f) for n, f in byhand.items()]
    for mod in (conformal, courtfit, rinkfit, rolechange, rookies, playsim, endgame):
        out.append((mod.__name__, Path(modelstate.path(mod.STORE)), lambda p, m=mod: m.save(NEW)))
    return out


def test_a_full_disk_leaves_every_store_as_it_was():
    emptied = []
    for name, path, save in _stores():
        old = json.dumps({"the last good one": name, "pad": "o" * 300})
        path.write_text(old, encoding="utf-8")
        failed = False
        with _FullDisk():
            try:
                save(path)
            except OSError:
                failed = True
        assert failed, f"{name}: the disk was full and the save said nothing"
        if path.read_text(encoding="utf-8") != old:
            emptied.append(name)
        assert [p.name for p in path.parent.iterdir() if ".tmp" in p.name] == [], f"{name} left its half-written copy"
        save(path)                                         # and with room again it is the new one
        assert path.read_text(encoding="utf-8") != old, name
    assert not emptied, f"the last good file is gone: {emptied}"


def test_one_leagues_failed_save_does_not_cost_the_others_theirs():
    fit = {"settled": 1, "excess": 2, "logscore": 3, "holds": True}
    altcurve.save_verdict(dict(fit, sport="nfl"))
    with _FullDisk():
        try:
            altcurve.save_verdict(dict(fit, sport="nhl"))
        except OSError:
            pass
    p = altcurve.save_verdict(dict(fit, sport="nba"))
    assert sorted(json.loads(Path(p).read_text())) == ["nba", "nfl"]


#: Written in place on purpose: the function and why. Everything else in engine/ is written beside the file and swapped.
IN_PLACE = {("engine/booklogos.py", "fetch_all"): "a command run by hand",
            ("engine/kalshitrade.py", "main"): "the stop file: that it is there is all it says",
            ("engine/ledger.py", "mark_record_dirty"): "a mark: that it is there is all it says",
            ("engine/maintenance.py", "_spawn_module"): "a child's own log and its process number",
            ("engine/proplivefit.py", "main"): "a report asked for by hand",
            ("engine/scanfit.py", ""): "a report asked for by hand",
            ("engine/slipreadfit.py", "main"): "a report asked for by hand",
            ("engine/sources/solrpc.py", "_note_429"): "a mark read by its age"}


def _in_place(src: str) -> list:
    """The function around every plain write of a file (``open(.., "w")``, ``write_text``) that is neither to a name with
    ``tmp`` in it nor in a function that swaps."""
    tree, out = ast.parse(src), []

    def walk(node, fn):
        for c in ast.iter_child_nodes(node):
            f = c if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            if isinstance(c, ast.Call):
                name = c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", "")
                target = c.func.value if name in ("write_text", "write_bytes") else (c.args[0] if c.args else None)
                mode = [a.value for a in c.args[1:2] if isinstance(a, ast.Constant)]
                if (name in ("write_text", "write_bytes") or (name == "open" and mode and str(mode[0])[:1] == "w")) \
                        and "tmp" not in (ast.get_source_segment(src, target) or "").lower() \
                        and "os.replace(" not in (ast.get_source_segment(src, f) if f else ""):
                    out.append(f.name if f else "")
            walk(c, f)
    walk(tree, None)
    return out


def test_no_other_file_in_the_engine_is_written_in_place():
    found = {(str(p.relative_to(ROOT)), fn) for p in sorted((ROOT / "engine").rglob("*.py"))
             for fn in _in_place(p.read_text(encoding="utf-8"))}
    assert found - set(IN_PLACE) == set(), f"use engine/wholefile.put: {sorted(found - set(IN_PLACE))}"
    assert set(IN_PLACE) - found == set(), f"no longer written in place: {sorted(set(IN_PLACE) - found)}"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
