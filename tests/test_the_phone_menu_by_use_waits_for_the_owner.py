"""The phone menu's other grouping is built, and off until the owner says yes (29 December 2026).

The phone's menu lists the Edge picks under Odds, where the computer's lists them with the picks, and Fantasy, Predict
and Crypto as the last rows under Research, where the computer's has them at its top. The groups are the owner's own
(the product audit, 23 September), so the regrouping waits behind MENU_BY_USE.

CONTROL: on the page before it every test fails (no such switch). Broken by hand, the switch left on, a page lost on the
way and the owner's list changed by the reading of it each fail the test that names them."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _groups():
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    a = APP.index("const MORE_GROUPS = [")
    f = APP.index("function moreGroups(")
    js = (APP[a:APP.index("\n];", a) + 3] + "\n" + APP[f:APP.index("\n}\n", f) + 3]
          + "\nconst was = JSON.stringify(MORE_GROUPS); const on = moreGroups(true);"
            "console.log(JSON.stringify([JSON.parse(was), on, moreGroups(false), JSON.stringify(MORE_GROUPS) === was]));")
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_it_is_off_and_off_is_the_owners_menu():
    assert re.search(r"^const MENU_BY_USE = false;$", APP, re.M), "on only by the owner's word"
    assert "moreGroups(MENU_BY_USE).forEach(([title, refs]) => {" in APP
    got = _groups()
    if got is not None:
        assert got[2] == got[0]


def test_on_every_page_is_still_there_once():
    got = _groups()
    if got is None:
        return
    was, on, _, same = got
    flat = lambda gs: sorted(r for _, refs in gs for r in refs)   # noqa: E731
    assert flat(on) == flat(was), set(flat(was)) ^ set(flat(on))
    assert same, "the owner's own list is untouched by it"


def test_on_edge_stands_with_the_picks_and_the_rooms_have_a_heading():
    got = _groups()
    if got is None:
        return
    on = dict(got[1])
    assert [t for t, _ in got[1]] == ["Picks", "Rooms", "Odds", "Research", "My Book", "Proof"], list(on)
    assert "view:edge" in on["Picks"] and "view:edge" not in on["Odds"]
    assert on["Rooms"] == ["sport:fantasy", "sport:intel", "sport:crypto"]
    assert not any(r.startswith("sport:") for r in on["Research"]), on["Research"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
