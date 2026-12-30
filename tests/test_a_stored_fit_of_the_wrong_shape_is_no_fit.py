"""A stored fit that is not the table its reader expects is no fit, and the board goes on without it (30 December 2026).

A half-written or empty file was already read as nothing on file. A whole one that holds something else (a list, null, a
number, last week's names) went through to the board and stopped it: with every stored file so, hockey's build died in 6
of 8 tries, the NFL's in 6 of 8, basketball's in 1 of 8, and the league kept its last board until the file was made
again. All 32 tries in four leagues build now, on the same picks as with nothing on file."""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
D = Path(tempfile.mkdtemp())
os.environ["QB_MODELS_DIR"] = str(D)

from engine import bandcap, kickphysics, modelstate, posspread, rankfit, selectionfit, tdscale   # noqa: E402
from engine.nba import vacancy                                                                   # noqa: E402
from engine.nhl import endgame, xg                                                               # noqa: E402

WRONG = {"a list": "[]", "a list of rows": '[{"a": 1}]', "a word": '"x"', "null": "null", "a number": "7",
         "names that moved": '{"nfl": 3, "nba": 3, "sports": [1], "v": 1}'}


def _file(module) -> Path:
    return Path(modelstate.path(module.STORE))


READERS = {"hockey's shot table": lambda p: xg.load(p), "the reach of a position": lambda p: posspread.load(p),
           "the near-even cap": lambda p: bandcap.verdict(p), "the order of a market": lambda p: rankfit.load(p),
           "touchdowns from the total": lambda p: tdscale.load(p), "the haircut": lambda p: selectionfit.load(p)}
#: These read the file under its own name in the models folder.
NAMED = {"hockey's last minutes": (endgame, lambda: endgame.load().get("verdict")),
         "kicks in the wind": (kickphysics, lambda: kickphysics.load("nfl")), "an absent man's minutes": (vacancy, lambda: vacancy.k_for("nba"))}


def _all(text) -> dict:
    """{what: what its reader makes of a file that holds ``text`` (None: no file)}"""
    out, p = {}, D / "one.json"
    for file in [p] + [_file(m) for m, _ in NAMED.values()]:
        file.unlink(missing_ok=True)
        if text is not None:
            file.write_text(text, encoding="utf-8")
    endgame._CACHE.clear()
    selectionfit.reset_cache()
    for what, read in {**{k: (lambda f=f: f(p)) for k, f in READERS.items()}, **{k: f for k, (_, f) in NAMED.items()}}.items():
        try:
            out[what] = read()
        except (AttributeError, TypeError, KeyError) as exc:
            out[what] = f"DIED {type(exc).__name__}: {exc}"
    return out


def test_a_wrong_shape_reads_as_nothing_on_file():
    none, off = _all(None), []
    assert not any(str(v).startswith("DIED") for v in none.values()), none
    for name, text in WRONG.items():
        got = _all(text)
        off += [f"{what} <- {name}: {got[what]}" for what in none if got[what] != none[what]
                and not (name == "names that moved" and isinstance(got[what], dict))]     # a table with other names in it is a table
    assert not off, (len(off), off)


def test_a_right_file_is_still_read():
    p = D / "right.json"
    for what, read, doc in (("shots", xg.load, {"cells": {"a": 1}}), ("reach", posspread.load, {"widths": {}}),
                            ("cap", bandcap.verdict, {"holds": True}), ("order", rankfit.load, {"nfl:rush_yds": {"auc": .6}}),
                            ("haircut", selectionfit.load, {"sports": {"nfl": {"applied": True, "shift": -.1}}}),
                            ("touchdowns", tdscale.load, {"version": tdscale.store_version("nfl"), "g": {}})):
        p.unlink(missing_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")
        selectionfit.reset_cache()
        assert read(p) == doc, what
    _file(kickphysics).write_text(json.dumps({"nfl": {"holds": True}}), encoding="utf-8")
    assert kickphysics.load("nfl") == {"holds": True} and kickphysics.load("cfb") == {}


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
