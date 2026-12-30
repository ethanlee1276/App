"""Five rows of the Features page had stopped being true (web/js/more.js FEATURES; 30 December 2026).

* Long Shots: "the +455 to +800 band tracked separately, because that is where the market charges double". Nothing
  tracks that band apart, and the engine measured no such toll (engine/longshots.py: 3,700 closes, "no band charging
  more than the rest").
* Edge Picks: "The only board we stake money on". The Most Likely list carried stakes from 19 September to
  14 December, and the reports' picks and parlays are counted in units too.
* Game Lines opened the Futures page, and Futures had no row of its own.
* Fast scoreboards: "a twelve-second loop". Twelve is the fight card's; the scores' has been five since 25 October.
* Crypto: "the top 100 coins". The list is 250 long.
* Weekly pick'em (a sixth, found the same day): "against the spread", NFL and college only. It is picking the winner,
  in every league (engine/pickem.py), as its own page says.

The figures are read from the code that sets them, so a change there that forgets the page fails.
CONTROL: the page before fails every test; so do a row with either old figure, Game Lines without its tab, and a tab
that is asked for but not in the menu."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")


def _rows():
    src = MORE[MORE.index("const FEATURES = ["):]
    src = src[:src.index("\n];")]
    return {t: (d, None if v == "null" else v.strip('"'))
            for t, d, v in re.findall(r'\["([^"]+)", "(.*?)", (null|"[a-z]+")\]', src)}


def _number(path, name):
    m = re.search(rf"^{name} = ([\d_]+)", (ROOT / path).read_text(encoding="utf-8"), re.M)
    assert m, f"{name} is not set in {path}"
    return int(m.group(1))


def test_the_figures_are_the_codes_own():
    rows = _rows()
    assert f"The top {_number('crypto_build.py', 'TOP')} coins" in rows["Crypto markets"][0], rows["Crypto markets"]
    fast = rows["Fast scoreboards"][0]
    assert _number("launch.py", "SCORES_FAST_S") < 10 and "every few seconds while a game is on" in fast, fast
    assert "twelve" not in fast, "twelve seconds is the fight card's loop"
    assert f"played {_number('engine/simgame.py', 'TRIALS'):,} times" in rows["Sim Games"][0]


def test_a_row_claims_only_what_the_site_does():
    rows = _rows()
    shots, edge = rows["Long Shots"][0], rows["Edge Picks"][0]
    assert "band" not in shots and "charges double" not in shots, shots
    assert "same small stake" in shots and "a record of their own" in shots, shots
    assert "only" not in edge, "other boards have carried stakes, and are counted in units"
    assert "what was held back and why" in edge, edge


def test_the_pickem_row_plays_the_game_its_page_does():
    from engine import pickem
    row = _rows()["Weekly pick’em"][0]
    own = (ROOT / "web" / "js" / "social.js").read_text(encoding="utf-8")
    assert "pick the winner of every game on the board" in own and "ick the winner of every game on the board" in row, row
    assert "spread" not in row, "nothing in the pick'em is graded against a line"
    assert len(pickem.SPORTS) > 2 and "in every league" in row, (pickem.SPORTS, row)


def test_game_lines_and_futures_each_open_their_own_page():
    rows = _rows()
    assert rows["Game Lines"][1] == "recommended" and rows["Futures"][1] == "futures", (rows["Game Lines"], rows.get("Futures"))
    tabs = json.loads(re.search(r"const FEATURE_TABS = (\{.*?\});", MORE).group(1))
    assert tabs == {"Game Lines": "gamebets"}
    for title, tab in tabs.items():
        assert title in rows, f"no row is called {title}"
        assert f'data-subtab="{tab}"' in HTML and "sb-subtab" in HTML, f"the menu has no item for {tab}"


def _tap(title, menu=True):
    """Draw the page in node and tap a row: what it opened."""
    fn = MORE[MORE.index("const FEATURE_TABS = "):]
    fn = fn[:fn.index("\n}\n", fn.index("function renderFeatures(")) + 3]
    js = """const opened = [];
const escapeHtml = String, escapeAttr = String, slugify = (s) => String(s).toLowerCase();
const storeApp = () => false, glossaryHTML = () => "", STORE_APP_ROWS = new Set();
const switchView = (v, push) => opened.push(["page", v, push]);
const rows = [];
const host = { innerHTML: "", querySelectorAll() {
  for (const m of host.innerHTML.matchAll(/<button class="ft-row door"([^>]*)>\\s*<div class="ft-row-main">\\s*<b>([^<]*)<\\/b>/g)) {
    const at = (k) => (new RegExp(`data-${k}="([^"]*)"`).exec(m[1]) || [])[1];
    rows.push({ title: m[2], dataset: { ftview: at("ftview"), fttab: at("fttab") }, addEventListener(_, f) { this.tap = f; } });
  }
  return rows; } };
const document = { getElementById: () => host,
  querySelector: (q) => (%s && q === '.sb-subtab[data-subtab="gamebets"]' ? { click: () => opened.push(["tab", "gamebets"]) } : null) };
%s
renderFeatures();
rows.find((r) => r.title === %s).tap();
process.stdout.write(JSON.stringify(opened));""" % ("true" if menu else "false", fn, json.dumps(title))
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_a_tap_opens_the_tab_or_else_the_page():
    assert _tap("Game Lines") == [["tab", "gamebets"]], "the menu's own item opens the tab"
    assert _tap("Game Lines", menu=False) == [["page", "recommended", True]], "without a menu, the page it is on"
    assert _tap("Futures") == [["page", "futures", True]]
    assert _tap("Edge Picks") == [["page", "edge", True]]


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
