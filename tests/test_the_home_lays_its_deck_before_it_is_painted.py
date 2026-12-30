"""The home lays its deck in the same turn as the rest of the home, so nothing on it jumps (9 December 2026).

The visual audit read the NHL dashboard at 0.35 to 0.49 layout shift on a desktop, the largest on the site, and only
on a busy machine. Traced with every shift's sources: the home was painted with its zones (the quick tools, the
stadiums, the Most Likely shelves) in the board's rooms under the probation notice, and the home deck adopted them a
task later and stood above the notice, pushing it 1,100 px down. The deck was drawn from renderRecommended, the Edge
page's block (its host is #cards), and since the page on screen draws first (SU1, 1 November 2026) a load on Home
deferred that block to a later task, and the deck with it; the grouping's first pass (subtabbedDOM) was written for
the deck adopting "on the same render, just before this first pass". Measured on the same busy machine: 0.332 and
0.353 before, 0.004 and 0.004 after.

What holds it:
  * the deck is its own block, its host on Home, so it is drawn with Home's blocks, before the grouping;
  * renderRecommended (the Edge page's cards) no longer draws it, so a visit renders it once, not twice;
  * in a browser, with the Edge page's deferred blocks held back 400 ms (so a frame is always painted between),
    the deck has adopted its zones before they run, and the NHL home's layout does not shift.

    python3 tests/test_the_home_lays_its_deck_before_it_is_painted.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start)]


def test_the_deck_is_a_block_of_the_home_drawn_before_the_grouping():
    blocks = APP[APP.index("const BOARD_BLOCKS = ["):APP.index("let _boardQueue")]
    deck = blocks.index('["home-deck", () => { renderHomeDeck(); }],')
    group = blocks.index('["view-recommended", () => { groupRecommended(); }],')
    assert deck < group, "adopted before the grouping's first pass, which leaves an adopted zone in the deck"
    assert blocks.count("renderHomeDeck") == 1
    # Its host is on Home, so drawBoard draws it with Home's own blocks (blockShown), not after them.
    home = HTML[HTML.index('<section class="view active" id="view-recommended">'):]
    home = home[:home.index("</section>")]
    assert '<div id="home-deck" hidden></div>' in home
    # The Edge page's block draws the Edge page's things only; the deck is rendered once a visit.
    assert "renderHomeDeck" not in _fn("renderRecommended")
    calls = [m.start() for m in re.finditer(r"renderHomeDeck\(", APP)]
    assert len(calls) == 4, "its definition, its block and two still redraws: the live clock's and the scoreboard's first landing"
    assert "if (now !== _deckStamp) { renderHomeDeck({ still: true }); return; }" in APP
    assert "if (el && !el.closest(\"#home-deck\")) panel.appendChild(el);" in _fn("subtabbedDOM")


#: Today and tonight, by the page's own clock (a test browser runs on UTC). The board was dated the day this was written, and
#: from the next day on the page rightly said "this board's games are from Tue, Dec 8" in a strip above the home: 0.030 of the
#: 0.05 allowed below was that strip arriving, and on 29 December a busy machine's 0.054 failed the whole run.
TODAY = dt.datetime.now(dt.timezone.utc).date()
GAMES = [("VGK", "MTL"), ("BOS", "TOR"), ("NYR", "PIT"), ("COL", "DAL"), ("EDM", "CGY"), ("LAK", "SEA")]
BOARD = {
    "sport": "nhl", "generated_from": "live", "date": TODAY.isoformat(), "probation": True,
    "probation_reasons": ["The NHL's tuning has not been fitted to its own results yet."],
    "games": [{"home": h, "away": a, "date": TODAY.isoformat(), "live": None,
               "kickoff": f"{TODAY + dt.timedelta(days=1)}T0{i}:00:00Z",
               "spread": 1.5, "total": 6.5, "home_ml": -110, "away_ml": -110} for i, (a, h) in enumerate(GAMES)],
    "recommendations": [], "most_likely": [], "player_stats": {}, "report_bets": [], "game_parlays": {"games": []},
}


def test_in_a_browser_the_deck_is_laid_before_the_deferred_blocks_and_the_home_holds_still():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    board = json.dumps(BOARD)
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                # The Edge page's blocks follow Home's on a zero timer (boardNext); held back 400 ms here so a frame is
                # always painted between, as on a busy phone. The deck's own build is stamped when it happens.
                page.add_init_script("""
                  // a reader who has looked around (qb_welcome_v1): with the account wall up, a device that never
                  // did opens on the sign-up, decided before its first paint (test_the_sign_up_is_decided_before_...)
                  try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');
                        localStorage.setItem('qb.tour', 'done'); localStorage.setItem('qb_welcome_v1', '1'); } catch (e) {}
                  window.__cls = 0; window.__deferred = []; window.__deck = null;
                  try { new PerformanceObserver((l) => { for (const e of l.getEntries())
                          if (!e.hadRecentInput) window.__cls += e.value; })
                        .observe({type: 'layout-shift', buffered: true}); } catch (e) {}
                  const st = window.setTimeout;
                  window.setTimeout = function (f, ms, ...rest) {
                    if (typeof f === 'function' && !ms && /BOARD_SLICE_MS/.test(String(f))) {
                      const g = f;
                      f = function () { window.__deferred.push(performance.now()); return g.apply(this, arguments); };
                      ms = 400;
                    }
                    return st.call(this, f, ms, ...rest);
                  };
                  document.addEventListener('DOMContentLoaded', () => {
                    const deck = document.getElementById('home-deck');
                    if (deck) new MutationObserver(() => {
                      if (window.__deck === null && deck.dataset.built && deck.querySelector('#games-outer'))
                        window.__deck = performance.now();
                    }).observe(deck, {childList: true, subtree: true, attributes: true});
                  });""")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/nhl/recommendations*", "**/data/nhl*.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nhl#recommended", wait_until="load")
                page.wait_for_function("() => typeof switchView === 'function' && window.__deferred.length > 0"
                                       " && document.querySelector('#probation-note .card')", timeout=20000)
                page.wait_for_timeout(1500)
                got = page.evaluate("""() => ({
                  cls: window.__cls, deck: window.__deck, deferred: window.__deferred.slice(0, 3),
                  adopted: ['games-outer', 'quick-tools', 'potd-zone', 'likely-top']
                    .filter((id) => { const el = document.getElementById(id); return el && el.closest('#home-deck'); }),
                  probation: !!document.querySelector('#probation-note .card'),
                  cards: !document.querySelector('#cards .loading'),
                })""")
                assert got["probation"] and got["cards"], got
                assert len(got["adopted"]) == 4, got
                # The control: the Edge page's blocks did wait (a frame was painted before them).
                assert got["deferred"] and got["deck"] is not None, got
                assert got["deck"] < got["deferred"][0], f"the deck was laid after the deferred blocks: {got}"
                assert got["cls"] < 0.05, f"the home moved as it was drawn: {got}"
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
