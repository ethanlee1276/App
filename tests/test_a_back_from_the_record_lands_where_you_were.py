"""A back from the Record, My Bets or Predict lands where the reader was (29 December 2026).

Every page remembers its place, and a back returns to it. The pages that stand outside the leagues (the Record, My Bets,
Predict, Fantasy, Crypto, Status and the rest) left by way of the home board: that landing used up the back, and the page
the reader came from opened at its top. Measured on a phone and a computer: Most Likely left at 4,691 px and 3,733 came
back at 0, Report Picks left at 5,892 and 4,062 at 0, both by the Record; Parlays by the Live tab came back right.
They come back to their own places now, and the home board is not drawn on the way.

CONTROL: on the page before it the first two tests fail (two switches, the first of them to the home board). Broken by
hand, the page asked for ignored and a second switch to the same page each fail."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _switches(start, hash_, mode="advanced"):
    """The pages the router opens, in order, for a step in the browser's history: its own words for "no address" and
    for a page's, run with a stand-in for the switch."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    at = APP.index("\nfunction exitStandaloneMode(") + 1
    leave = APP[at:APP.index("\n}\n", at) + 3]
    router = APP[APP.index('window.addEventListener("hashchange", () => {'):]
    empty = router[router.index("    if (!h) {\n"):router.index("    if (h === state.view) {\n")]
    last = router[router.index("    if (STANDALONE_MODES.includes(h)) { enterStandaloneMode(h); return; }"):]
    last = last[:last.index("\n  });")]
    modes = re.search(r"const STANDALONE_MODES = (\[[^\]]*\]);", APP).group(1)
    js = f"""
const STANDALONE_MODES = {modes}, went = [], state = {{ view: {json.dumps(start)}, sport: "nfl", data: null }};
const window = {{}}, document = {{ getElementById: () => null, querySelector: () => null, querySelectorAll: () => [] }};
const viewMode = () => {json.dumps(mode)}, setSelected = () => 0, markMoreMenu = () => 0;
const switchView = (v) => {{ went.push(v); state.view = v; }}, enterStandaloneMode = (v) => went.push("enter " + v);
{leave}
((h) => {{ {empty} {last} }})({json.dumps(hash_)});
console.log(JSON.stringify(went));"""
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_a_back_goes_straight_to_the_page_it_came_from():
    for start in ("record", "mybets", "intel", "status"):
        for page in ("likely", "reportpicks", "recommended"):
            got = _switches(start, page)
            assert got in (None, [page]), (start, page, got)


def test_a_back_to_the_first_screen_too():
    for mode, home in (("advanced", "recommended"), ("simple", "simple")):
        got = _switches("record", "", mode)
        assert got in (None, [home]), (mode, got)


def test_between_two_league_pages_nothing_changed():
    got = _switches("live", "bestparlays")
    assert got in (None, ["bestparlays"]), got
    got = _switches("likely", "record")
    assert got in (None, ["enter record"]), got


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
