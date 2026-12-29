"""Each picks page ends with the way to the Live tab and to its own part of the Record (29 December 2026).

Most Likely, Report Picks, Parlays, Over/Under, Edge and Long Shots ended at their last card: a pick whose game had
begun was on the Live tab, a finished one on the Record, and the page only said so in places, as plain words with
nothing to tap. One line at the foot goes to both, and the Record opens on the tab that page's picks are kept in.

CONTROL: on the page before it the first two tests fail (no such line). Broken by hand, a tab the Record does not have
and a line drawn again at every redraw each fail the test that names them; the top line drawn over the foot's fails
the third."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "web" / "js" / "prodline.js").read_text(encoding="utf-8")
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
#: Where each page's finished bets are kept (record.js: the tabs of the Record page).
TAB = {"likely": "picks", "props": "picks", "reportpicks": "reports", "bestparlays": "parlays", "edge": "receipts", "longshots": "more"}
PAGES = ("likely", "props", "reportpicks", "bestparlays", "edge", "longshots")


def _run(tail):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = """const window = {}, _subtab = {}; const state = { sport: "nfl", view: "likely" }; const lgCode = String, escapeHtml = String;
let fills = 0; const loadRecordOnce = async () => { fills++; return { product_lines: { likely: { nfl:
  { settled: 200, win_rate: .6, net_units: 1 } } } }; };
const el = () => ({ className: "", innerHTML: "", dataset: {}, on: {}, addEventListener(k, f) { this.on[k] = f; }, remove() {
  sec.kids = sec.kids.filter((x) => x !== this); } });
const sec = { kids: [], get lastElementChild() { return this.kids[this.kids.length - 1]; },
  append(x) { this.kids = this.kids.filter((k) => k !== x).concat([x]); }, prepend(x) { this.kids.unshift(x); },
  querySelector(q) { const want = q.includes(".prodnext") && !q.includes(":not") ? "prodnext" : q.includes(".prodline") ? "prodline" : "";
    return this.kids.find((k) => want && k.className.split(" ").includes(want)
      && !(q.includes(":not(.prodnext)") && k.className.includes("prodnext"))) || null; } };
const document = { getElementById: () => sec, createElement: el };
""" + JS + "\n(async () => {" + tail + "})();"
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_every_picks_page_ends_on_live_and_its_own_tab_of_the_record():
    got = _run("console.log(JSON.stringify(%s.map((v) => window.QBProdLine.nextHTML(v))));" % json.dumps(PAGES + ("potd",)))
    if got is None:
        return
    tabs = re.findall(r'\n    \["(\w+)", "[^"]+",\n', REC[REC.index('return subtabbedHTML("record"'):])
    assert "receipts" in tabs and "picks" in tabs, tabs
    for page, line in zip(PAGES, got):
        assert '<a href="#live">the Live tab</a>' in line, (page, line)
        tab = re.search(r'<a href="#record" data-rec-tab="(\w+)">the Record</a>', line)
        assert tab and tab.group(1) in tabs, (page, line, "a tab the Record has")
        assert tab.group(1) == TAB[page], (page, tab.group(1), "and the one its own finished bets are on")
    assert "its parlays" in got[3] and "its picks" in got[0]
    assert got[-1] == "", "the Pick of the Day's own page has its record on it"


def test_one_line_at_the_foot_however_often_the_page_is_drawn():
    got = _run("""for (let i = 0; i < 3; i++) await window.prodLineFill("likely");
      sec.append(el()); await window.prodLineFill("likely");
      const f = sec.lastElementChild; f.on.click({ target: { closest: () => ({ dataset: { recTab: "picks" } }) } });
      console.log(JSON.stringify([sec.kids.map((k) => k.className), f.innerHTML.includes("#live"), _subtab.record]));""")
    if got is not None:
        assert [c for c in got[0] if "prodnext" in c] == ["board-legend prodline prodnext"], got
        assert got[1] and got[2] == "picks", got


def test_the_pages_own_record_line_stays_at_its_head():
    got = _run("""await window.prodLineFill("likely");
      console.log(JSON.stringify(sec.kids.map((k) => [k.className, k.innerHTML.slice(0, 20)])));""")
    if got is not None:
        assert got[0] == ["board-legend prodline", "<b>Most Likely, nfl:"], got


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
