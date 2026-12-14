"""Over / Under: one page, and it is the new one.

Ethan, 8 December 2026, a screenshot of the menu with the old Over / Under page circled (every prop we price, both
sides side by side as cards or a list, from 23 September): "Also remove this over under page since we have the new one
now". That morning the old page's place in the menu had already gone to the new page (52c497ae: "we already have an
over/under page so we should be utizing that page obviously just make it better"), which carried the old board as a
tab; the board itself leaves now.

What this file holds:

  * THE OLD BOARD IS GONE: no market chips, no Cards | List switch, no two side cells, in the script
    (js/overunder.js), the site's styles (styles.css .ou-*), the menu's hint, the page's subtitle or the features page.
  * THE PAGE IS THE NEW ONE: Our picks | Every line | Pulled (the six reads' picks, our call on every player line
    game by game with each name a door to the player's page, the picks pulled before their games).
  * ONE PAGE IN ONE PLACE: no second section, sidebar entry or features entry; the old addresses open it; it sits
    after Best Parlays in the sidebar and in the phone's More sheet, and no longer under Odds.
  * Ask Qellys still reads the board's props (propsRows), which the page no longer lists.

    python3 tests/test_the_over_under_page_is_the_new_one.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text()
OU = (ROOT / "web" / "js" / "overunder.js").read_text()
OUCSS = (ROOT / "web" / "css" / "overunder.css").read_text()
HTML = (ROOT / "web" / "index.html").read_text()
CSS = (ROOT / "web" / "css" / "styles.css").read_text()
MORE = (ROOT / "web" / "js" / "more.js").read_text()
ASK = (ROOT / "web" / "js" / "ask.js").read_text()


def _fn(src, name):
    i = src.index(f"function {name}(")
    ends = [src.find(m, i + 10) for m in ("\nfunction ", "\nasync function ", "\nconst ", "\nlet ", "\n/* ", "\n//")]
    ends = [e for e in ends if e != -1] or [len(src)]
    return src[i:min(ends)]


def _sidebar_hint():
    b = HTML[HTML.rindex("<button", 0, HTML.index('data-view="props"')):]
    return b[:b.index(">")]


def test_the_side_by_side_board_is_gone():
    for gone in ("ouEveryHTML", "ouSides", "ouSideHTML", "ouCardHTML", "ouRowHTML", "ouCallHTML", "ouOrder", "ouPrice",
                 "ouHalfLine", "propsViewMode", "_propsView", "_propsMarket", "data-ouv", "data-ou-mk", "qb.propsView",
                 "ou-call", "Every prop"):
        assert gone not in OU, f"{gone}: the old board is still in js/overunder.js"
    js = "".join(p.read_text() for p in sorted((ROOT / "web" / "js").glob("*.js")))
    assert "qb.propsView" not in js and "data-ouv" not in js, "the Cards | List switch is gone everywhere"
    # its rules: the site's (styles.css) and the page's own (overunder.css) both
    assert not re.search(r"\.ou-[a-z]", CSS), "the side cells' rules left styles.css with the board"
    assert "Player Props: both sides" not in CSS
    assert ".ou-call" not in OUCSS and ".ou-row" not in OUCSS
    # nothing still promises two sides side by side
    said = (("the menu's hint", _sidebar_hint()),
            ("the page's subtitle", HTML[HTML.index('id="overunder-sub"'):][:120]),
            ("the features page", MORE[MORE.index('["Over / Under", '):][:900]))
    for where, text in said:
        for word in ("two sides", "side by side", "both sides", "as cards or a list"):
            assert word not in text, f"{where} still says {word!r}"


def test_the_page_is_the_new_one():
    render = _fn(OU, "renderProps")
    for tab in ('["picks", "Our picks", "Where our six reads agree"',
                '["lines", "Every line", "Our call on every player line, game by game", '
                'ovuLinesHTML(sport, lines, picks)]',
                '["pulled", "Pulled", "Picks taken down before their games, and why"'):
        assert tab in render, tab
    assert "propsRows(" not in render, "the page lists the six reads' calls, not the board's rows"
    assert "const sig = ovuSig(sport, picks, lines, pulled, locked);" in render
    assert "if (!lines.length && !picks.length && !pulled.length && !locked) {" in render
    assert "the book’s price on both sides" not in render
    lines = _fn(OU, "ovuLinesHTML")
    for k in ('<section class="ovu-game"><h3 class="ovu-game-h">${escapeHtml(ovuGameWords(sport, g))}</h3>',
              'data-player-page="${escapeAttr(slugify(x.player || ""))}"', "Side held by", "x.why_not",
              'x.status === "pick" && tier.get(x.id)', '<span class="ovu-row-call side-'):
        assert k in lines, k
    sig = _fn(OU, "ovuSig")
    assert "x.why_not" in sig and "x.fixed_by" in sig and "x.for, x.against" in sig, "a change a row shows redraws it"
    for k in (".ovu-game {", ".ovu-rows {", ".ovu-row {", ".ovu-row-call.side-over b { color: var(--good); }",
              ".ovu-row-call.side-under b { color: var(--brand); }", ".ovu-plr {"):
        assert k in OUCSS, k
    # a name's door says nothing of the player's sex: the WNBA's players are read here too
    assert "open his page" not in OU and OU.count(': open the player page`)}"') == 2


def test_its_rows_render():
    node = shutil.which("node")
    if not node:
        print("      (skipped: node not installed)")
        return
    prog = f"""
      const window = {{}};
      const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
      const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");
      const slugify = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-");
      const teamNameIn = (s, a) => ({{ BOS: "Boston", NYK: "New York" }})[a] || a;
      {OU}
      const lines = [
        {{ sport: "nba", game: "BOS@NYK", player: "Jalen Brunson", team: "NYK", market: "pts", market_label: "Points",
           line: 26.5, side: "over", p: 0.61, for: 5, against: 0, status: "pick", id: "a" }},
        {{ sport: "nba", game: "BOS@NYK", player: "Jayson Tatum", team: "BOS", market: "pts", market_label: "Points",
           line: 27.5, side: null, p: null, for: 2, against: 2, status: "split", id: "b", why_not: "reads split" }},
        {{ sport: "nba", game: "BOS@NYK", player: "Derrick White", team: "BOS", market: "fg3m", market_label: "Threes",
           line: 2.5, side: "under", p: 0.57, for: 3, against: 1, status: "lean", id: "c", why_not: "short of the bar",
           fixed_by: ["the game report"] }}];
      const html = ovuLinesHTML("nba", lines, [{{ id: "a", tier_label: "Strong" }}]);
      console.log(JSON.stringify({{ html, none: ovuLinesHTML("nba", [], []) }}));"""
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout)
    html = got["html"]
    assert got["none"] == "", "no lines, no tab"
    assert html.count('<section class="ovu-game">') == 1 and "Boston at New York" in html
    assert html.count('<li class="ovu-row ') == 3
    assert 'data-player-page="jalen-brunson"' in html and 'aria-label="Jalen Brunson: open the player page"' in html
    assert "Pick · Strong · 5–0" in html, "a pick says its tier, as its card does"
    assert '<span class="ovu-row-call side-none"><b>Split</b></span>' in html, \
        "a split lights no side and draws no chance"
    assert '<span class="ovu-row-call side-under"><b>Under</b> <span>57%</span></span>' in html
    assert '<span class="ovu-row-why">short of the bar</span>' in html and "Side held by the game report" in html
    assert '<span class="ovu-row-why">reads split</span>' in html


def test_one_page_in_one_place():
    """The first Over/Under page (7 December 2026) is this one: no second section, no second sidebar entry, no second
    features entry; its address and the Picks switch open this page, which carries the switch. It stands after Best
    Parlays in the sidebar and in the phone's More sheet, where the new page stood; the old page's place under Odds is
    gone."""
    assert 'id="view-overunder"' not in HTML and 'id="overunder-body"' not in HTML
    assert HTML.count('data-view="props"') == 1 and 'data-view="overunder"' not in HTML
    assert 'data-picks-go="overunder"' not in HTML and HTML.count('data-picks-go="props"') == 4
    sec = HTML[HTML.index('<section class="view" id="view-props">'):]
    sec = sec[:sec.index("</section>")]
    assert ('<button type="button" class="ps-btn active" data-picks-go="props" aria-current="page">Over/Under</button>'
            in sec)
    assert 'const MOVED_VIEWS = { parlays: "bestparlays", overunder: "props" };' in APP
    assert "renderOverUnder" not in APP and '"overunder-body"' not in APP
    assert '"overunder"]' not in MORE and MORE.count('"Over / Under", ') == 1
    # the sidebar: after Best Parlays, before the Odds fold
    i = HTML.index('data-view="props"')
    assert HTML.index('data-view="bestparlays"') < i < HTML.index('data-fold="research"')
    # the phone's More sheet: the same place, and not under Odds
    block = APP[APP.index("const MORE_GROUPS = ["):]
    block = block[:block.index("];")]
    # The parlays sit on the tab bar since 14 December 2026 (index.html PARLAYS ON THE BAR), so the sheet runs
    # Report Picks, then Over / Under.
    assert '"view:reportpicks", "view:props", "view:sim",' in block and '"view:bestparlays"' not in block
    odds = block[block.index('["Odds", ['):]
    odds = odds[:odds.index("]]")]
    assert '"view:props"' not in odds and odds.startswith('["Odds", ["view:edge", "subtab:gamebets",'), odds
    assert block.count('"view:props"') == 1


def test_the_page_is_a_real_destination():
    pages = APP[APP.index("const OFFSCREEN_PAGES = ["):]
    pages = pages[:pages.index("];")]
    assert '["props-body", () => renderProps(), true],' in pages, \
        "drawn when opened (a room since 2026-12-08: never fetched in the background)"
    assert 'function renderProps(...a) { return roomCall(renderProps, "renderProps", "js/overunder.js",' in APP
    assert '  if (name === "props") renderProps();' in APP, "drawn on every visit"
    assert '"live", "props", "edge"' in APP[APP.index("const VIEW_ORDER"):][:300]
    assert 'id="view-props"' in HTML and 'id="props-body"' in HTML
    sb = HTML[HTML.index('data-view="props"'):]
    assert sb[:sb.index("</button>")].rstrip().endswith("Over / Under"), 'not "Player Props"'
    assert '"Over / Under", "Our over and under picks on player lines, and our call on every one.' in MORE
    assert "The Every line tab gives our call on every player line, game by game" in MORE
    assert "window.renderProps = renderProps;" in OU


def test_ask_still_reads_the_props():
    assert "function propsRows(d) {" in ASK, "Ask Qellys reads the board's props from it (moved out of app.js)"
    assert "return propsRows(state.data).slice(0, 12).map((r) => ({" in ASK


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); ran += 1; print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1; print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1; print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
