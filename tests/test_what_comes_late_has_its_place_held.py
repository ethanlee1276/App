#!/usr/bin/env python3
"""WHAT COMES LATE HAS ITS PLACE HELD (29 December 2026).

Seven product pages lead with a line from the record (js/prodline.js), which lands seconds after the picks on a slow
phone and pushed them down as it did: layout shift 0.12 on Report Picks, 0.06 on Parlays, 0.05 on the Pick of the Day,
0.03 on Over / Under. Report Picks moved 0.10 more when the last slate's rings came, and the Edge page 0.18 when its
four tiles did. Each now has its place from the page's first draw. Measured after, same phone and line: 0.06, 0.01, 0,
0.01, and the Edge page 0.22 to 0.04; Report Picks 0 with its door to the record held too, and 0.3 s deaf to a tap where
it was 1.6 s, its folded games' parlays drawn as each is opened.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text()
RP = (ROOT / "web" / "js" / "reportpicks.js").read_text()
CSS = (ROOT / "web" / "css" / "styles.css").read_text()


def _cut(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_records_line_has_its_place_before_the_record_is_asked_for():
    got = _node("""
const put = []; let line = null;
const head = { insertAdjacentHTML: (where, html) => { put.push([where, html]); line = {}; } };
const document = { getElementById: (id) => ({ querySelector: (q) => (q.includes("prodline") ? line : head) }) };
const asked = [], loadRoom = (js) => { asked.push([js, put.length]); return Promise.resolve(false); };
const window = {}, state = { view: "reportpicks" };
""" + _cut(APP, "function prodLine() {") + """
prodLine(); prodLine();            // a view switch and a redraw
state.view = "record"; prodLine();
console.log(JSON.stringify({ put, asked }));""")
    assert got["put"] == [["afterend", '<p class="board-legend prodline"></p>']], (got, "one place, under the head, once")
    assert got["asked"] == [["js/prodline.js", 1], ["js/prodline.js", 1]], (got, "held first, and the Record page has none")
    phone = CSS[CSS.index("  .likely-record { min-height: 4lh; }"):][:700]
    assert ".prodline:empty { min-height: 3lh; }" in phone, phone
    kept = CSS[CSS.index("/* Kept places on a phone"):][:500]
    assert "@media (max-width: 599px) {" in kept and "#stats:empty { min-height: 287px; }" in kept, kept


def _slate(seen, answer, width):
    return _node("""
const slot = { style: { minHeight: "" }, isConnected: true, innerHTML: "", querySelector: () => null }, log = [];
const host = { querySelector: () => slot }, state = { sport: "nfl" }, innerWidth = WIDTH;
const rpSlateSeen = (s, ls) => (ls === undefined ? SEEN : ls), rpSlateHTML = (ls) => (ls ? "RINGS" : "");
let land; const rpRecord = () => new Promise((r) => { land = r; });
""".replace("WIDTH", str(width)).replace("SEEN", json.dumps(seen)) + _cut(RP, "async function rpSlateFill(host, sport) {") + """
(async () => { const p = rpSlateFill(host, "nfl"); log.push([slot.style.minHeight, slot.innerHTML]);
  land(ANSWER); await p; log.push([slot.style.minHeight, slot.innerHTML]); console.log(JSON.stringify(log)); })();
""".replace("ANSWER", json.dumps(answer)))


def test_the_last_slates_rings_have_their_place_until_the_answer():
    assert _slate(None, {"last_slate": {"games": 3}}, 390) == [["172px", ""], ["", "RINGS"]]
    assert _slate(None, None, 390) == [["172px", ""], ["", ""]], "no answer leaves no hole"
    assert _slate({"games": 3}, None, 390) == [["", "RINGS"], ["", "RINGS"]], "a device that has one draws it, as before"
    assert _slate(None, None, 1280)[0] == ["", ""], "a wide screen's rings stand in one row: nothing is guessed there"


def test_a_folded_games_parlays_are_drawn_as_it_is_opened():
    got = _node("""
const node = (open) => { const on = {}; const add = (o) => (ev, fn) => { (on[o + ev] = on[o + ev] || []).push(fn); };
  return { open, on, addEventListener: add("game "), querySelector: () => ({ addEventListener: add("summary ") }) }; };
const out = {};
""" + _cut(RP, "function rpWhenOpen(el, draw) {") + """
for (const [name, game, how] of [["open", node(true)], ["bare", null], ["tap", node(false), "summary click"], ["jump", node(false), "game toggle"]]) {
  let n = 0; rpWhenOpen({ closest: () => game }, () => { n++; });
  const before = n; if (how) { game.on[how].forEach((f) => f()); game.on["game toggle"].forEach((f) => f()); game.on["summary click"].forEach((f) => f()); }
  out[name] = [before, n]; }
console.log(JSON.stringify(out));""")
    assert got == {"open": [1, 1], "bare": [1, 1], "tap": [0, 1], "jump": [0, 1]}, got
    page = _cut(RP, "async function renderReportPicks() {")
    assert "rpWhenOpen(el, () => { el.innerHTML = R.gameTickets(" in page, "every folded game's parlays are drawn with the page"


def test_a_game_the_reader_has_open_is_drawn_whole_when_the_page_is_drawn_again():
    """As the next game starts the page is drawn again and put back in its place (js/report.js redraw). The games the
    reader had opened were folded then, and their parlays came once the page had been put back."""
    page = _cut(RP, "async function renderReportPicks() {")
    then = page[page.index("  loadReport().then((R) => {"):page.rindex("}")]
    got = _node("""
const game = { open: false, addEventListener: () => {}, querySelector: () => ({ addEventListener: () => {} }) };
const slot = { dataset: { rpkTix: "A@B" }, innerHTML: "", closest: () => game };
const host = { querySelectorAll: (s) => (s === "[data-rpk-tix]" ? [slot] : []) };
const byGame = new Map([["A@B", { tix: {} }]]), sgpxSlots = [], sgpxPosted = [], locked = false, news = "", d = { games: [] };
const state = { sport: "nfl" }, revealChildren = () => {}, renderReportPicks = () => {}, rpNewsKey = () => "";
const loadReport = async () => ({ gameTickets: () => "PARLAYS" });
let memo = true; const foldsApply = (root) => { if (root === host && memo) game.open = true; };
""" + _cut(RP, "function rpWhenOpen(el, draw) {") + """
const go = async (m) => { memo = m; game.open = false; slot.innerHTML = "";
""" + then + """
  await loadReport(); await null; return slot.innerHTML; };      // where redraw() measures the page
go(true).then(async (a) => console.log(JSON.stringify([a, await go(false)])));""")
    assert got == ["PARLAYS", ""], (got, "an opened game's parlays wait for its own event, after the place was kept")


def test_the_door_to_the_record_has_its_place():
    css = (ROOT / "web" / "css" / "reportpicks.css").read_text()
    assert 'class="rpk-rec wait"' in RP and "button.rpk-rec.wait:empty { display: block; min-height: 73px; }" in css
    page = _cut(RP, "async function renderReportPicks() {")
    assert page.index('el.classList.remove("wait")') < page.index("if (el && line)"), "a record with nothing to say leaves a hole"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed.")
