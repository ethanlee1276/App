"""Hints that fit where they stand (28 December 2026).

At 390 px the Ask box's hint needed two lines of a one-line box and was cut; the team search's needed 404 px of 244 on
the Teams page; the four doors on Picks cut every hint at 820 px. And at the foot of a computer's Picks page the row
"Tonight's board | Watchlists" promised "the venues, the designated picks, and every prop" over nothing: the home deck
above holds them all, and the row's line says so now.
Standard library only."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_read = lambda *p: ROOT.joinpath("web", *p).read_text(encoding="utf-8")
APP, ASK, MORE = _read("js", "app.js"), _read("js", "ask.js"), _read("js", "more.js")
CSS = re.sub(r"/\*.*?\*/", "", _read("css", "styles.css"), flags=re.S)


def test_the_ask_hint_takes_one_line():
    hint = re.search(r'id="ask-input"[^>]*placeholder="([^"]+)"', ASK).group(1)
    assert len(hint) <= 24, (hint, len(hint), "202 px at 360")


def test_every_leagues_team_search_hint_fits_a_phone():
    block = MORE[MORE.index("const ROSTER_PLACEHOLDER"):MORE.index("const ROSTER_COPY")]
    hints = re.findall(r'\w+: "([^"]+)"', block)
    assert len(hints) == 6 and all(len(h) <= 26 for h in hints), hints
    assert all(" or " in h for h in hints), "a team's name and a player's: both can be typed"


def test_the_four_doors_drop_a_hint_they_would_cut():
    assert "@media (max-width: 1100px) { #quick-tools .qt-t .k { display: none; } }" in CSS


def test_an_adopted_rooms_line_says_where_it_is():
    fn = APP[APP.index("function subtabbedDOM("):]
    fn = fn[:fn.index("\n}\n") + 2]
    js = """
const mk = (id, deck) => ({ id, style: {}, children: [1], textContent: "x", closest: (s) => (deck && s === "#home-deck" ? {} : null) });
const line = (deck) => {
  const els = { a: mk("a", deck), b: mk("b", false) }, bar = {}, hint = {};
  const wrap = { querySelector: (s) => (s === ".subnav" ? bar : hint) };
  const host = { querySelector: () => wrap, querySelectorAll: () => [] };
  const env = { document: { getElementById: (id) => els[id] }, _subtab: {}, escapeAttr: String, escapeHtml: String, bindSubtabs() {} };
  new Function(...Object.keys(env), FN + "; return subtabbedDOM;")(...Object.values(env))("recommended", host,
    [["one", "One", "what it holds", ["a"], "it is above"], ["two", "Two", "the rest", ["b"]]]);
  return [hint.textContent, bar.innerHTML.includes('title="it is above"')];
};
console.log(JSON.stringify([line(true), line(false)]));
""".replace("FN", json.dumps(fn))
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out == [["it is above", True], ["what it holds", False]], out
    rooms = APP[APP.index("const REC_ROOMS = ["):APP.index("function groupRecommended(")]
    assert '"it is all above; Watchlists has rest, incentives, form and injuries"' in rooms


if __name__ == "__main__":
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(tests)} tests, {fails} failed" if fails else f"{len(tests)} tests passed.")
    sys.exit(1 if fails else 0)
