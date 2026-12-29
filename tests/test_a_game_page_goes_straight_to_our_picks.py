"""A game's page has a button that goes straight to our picks for it (29 December 2026).

The row of sections under a game's card named the simulated game, the report, the team shapes and the boards, and not
the thing most people open a game for: "Our picks for this game" stands inside the report, 1,855 px down a phone where
the row itself is at 926. It is the row's first button now, and only when the report carries that section.

CONTROL: on the page before it, the first test fails (no such button); with the check for the section taken out, the
second fails."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
REPORT = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")


def _row(report):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    at = DETAIL.index("${gpJumpHTML([") + 2
    call = DETAIL[at:DETAIL.index("\n    ])}", at) + 7]
    fn = DETAIL[DETAIL.index("function gpJumpHTML("):]
    fn = fn[:fn.index("\n}") + 2]
    js = f"""const escapeAttr = String, escapeHtml = String, g = {{}}, state = {{}};
const simOn = true, linesCard = "", notesCard = "", planHTML = "", report = true, simCard = "", shapeCard = "", offHere = 0,
  likelies = [], gpScripts = "", betsShown = [], shown = [], shots = [];
const matchupPickCount = () => 0, oneBoardOn = () => true;
const reportHTML = {json.dumps(report)};
{fn}
console.log(JSON.stringify({call}));"""
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return re.findall(r'data-jump="([^"]+)">([^<]+)<', json.loads(out.stdout))


def test_our_picks_is_the_first_button():
    got = _row('<div><section class="gr-sec" id="gr-card"><h3>Our picks for this game</h3></section></div>')
    if got is not None:
        assert got[0] == ("gr-card", "Our picks"), got
        assert ("gp-sec-report", "Game report") in got


def test_a_report_with_no_picks_section_offers_no_such_button():
    for report in ("", '<section class="gr-sec" id="gr-flow"></section>'):
        got = _row(report)
        if got is not None:
            assert not [x for x in got if x[0] == "gr-card"], got


def test_the_report_names_its_sections_the_way_the_button_looks_for_them():
    assert '` id="gr-${escapeAttr(s.key)}"`' in REPORT
    gr = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert '_section("card", "Our picks for this game"' in gr


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
