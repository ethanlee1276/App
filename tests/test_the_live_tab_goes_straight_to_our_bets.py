"""The Live tab has a button straight to our bets (29 December 2026).

Our bets start under every game on now: 893 px down a phone with two NFL games on, 3,411 with every league's ten. The
row that switches Games and Play feed has "Our bets" beside them, which scrolls there and changes nothing else. The
lines over those bets say it in plain words ("our likeliest picks", not "the likelihood board's rows").

CONTROL: on the page before it every test fails. With the button treated as the other two (no early return) the
second test fails: the tap would switch the view to Games and redraw the tab."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
LIVE = APP[APP.index("async function renderLiveBoard("):]
LIVE = LIVE[:LIVE.index("\n}\n")]


def _node(js):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_the_row_offers_our_bets_after_the_two_views():
    row = re.search(r'leagueChipsHTML\((\[\{ key: "games".*?\]),\s*\{ group: "pf-view"', LIVE, re.S)
    assert row, "the row that switches the Live tab's views"
    got = _node(f"console.log(JSON.stringify({row.group(1)}))")
    if got is not None:
        assert [x["key"] for x in got] == ["games", "feed", "bets"]
        assert got[2]["label"].startswith("Our bets")


def test_a_tap_scrolls_to_the_bets_and_switches_nothing():
    at = LIVE.index('host.querySelectorAll("[data-live-view]")')
    wire = LIVE[at:LIVE.index("}));", at) + 4]
    got = _node(f"""
let _liveView = "feed", draws = 0, went = [], saved = [];
const LIVE_VIEW_KEY = "k", state = {{ quiet: false }}, localStorage = {{ setItem: (k, v) => saved.push(v) }};
const renderLiveBoard = () => {{ draws += 1; }};
const document = {{ getElementById: (id) => ({{ scrollIntoView: () => went.push(id) }}) }};
const buttons = ["games", "feed", "bets"].map((v) => ({{ dataset: {{ liveView: v }}, addEventListener(e, f) {{ this.tap = f; }} }}));
const host = {{ querySelectorAll: () => buttons }};
{wire}
buttons[2].tap();
const after = {{ _liveView, draws, went: [...went], saved: [...saved] }};
buttons[0].tap();
console.log(JSON.stringify([after, {{ _liveView, draws }}]));""")
    if got is None:
        return
    assert got[0] == {"_liveView": "feed", "draws": 0, "went": ["live-report"], "saved": []}, got[0]
    assert got[1] == {"_liveView": "games", "draws": 1}, "the other two still switch the view"
    assert re.search(r"#live-report, [^{]*\{ scroll-margin-top: calc\(var\(--topbar-h\)", CSS), "it lands clear of the bar"


def test_the_lines_over_the_bets_are_plain():
    at = APP.index("function renderLivePicks()")
    body = APP[at:APP.index("\n}\n", at)]
    for old in ("likelihood board’s rows", "likelihood book", "ingested"):
        assert old not in body, old
    assert "our likeliest picks on today’s card" in body and "staked with real money on this league" in body


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
