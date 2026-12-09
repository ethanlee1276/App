"""The open Bet it sheet holds the keys; the page under it is out of reach (9 December 2026).

The audit's keyboard probe on a member's board (rendercheck sweep data, a desktop at 1280): with Bet it open, the
keys stayed on the Bet it button and Tab walked on through the page under the scrim (the next card's door, its views,
the next Bet it) and never reached a book. The sheet already said it was a modal dialog (aria-modal) and closed on
Escape; nothing held the keys to it. The More sheet had the same fault, fixed the same morning
(tests/test_the_more_sheet_holds_the_keys.py). betSheetShow now, while the sheet is open:
  * makes everything beside it inert, gathered once an opening, never touching an element that was inert already;
  * starts the keys on its close button (an Enter there sends nobody to a book);
  * and betItClose gives it all back, the keys returning to where they were.

    python3 tests/test_the_bet_it_sheet_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start)]


def test_the_sheet_takes_the_keys_and_gives_them_back():
    opening, closing = _fn("betSheetShow"), _fn("betItClose")
    assert "if (!_betInert) {" in opening, "gathered once an opening"
    assert "[...document.body.children].filter((el) => el !== host && !el.inert)" in opening
    assert "_betInert.forEach((el) => { el.inert = true; });" in opening
    assert 'host.querySelector("button").focus({ preventScroll: true });' in opening, "the keys start on its close"
    assert opening.index("el.inert = true") < opening.index('host.classList.add("on")')
    assert "_betInert.forEach((el) => { el.inert = false; });" in closing
    assert "if (back && _betFrom) _betFrom.focus({ preventScroll: true });" in closing
    assert closing.index("const back = host.contains(document.activeElement);") < closing.index("host.hidden = true;"), \
        "where the keys were is read before the sheet hides (a hidden sheet's focus is gone)"
    assert "let _betInert = null, _betFrom = null;" in APP
    # the first button in the sheet is its close: the scrim is a div, the panel opens on the close button
    assert '<div class="betit-scrim" data-betit-close></div>' in opening
    assert opening.index('class="betit-x"') < opening.index('class="betit-body"')


TILES = ('<p class="betit-h">On the bet slip</p><div class="betit-grid">'
         '<a class="bk-tile" href="#t1" data-book="fanduel">FanDuel</a>'
         '<a class="bk-tile" href="#t2" data-book="draftkings">DraftKings</a></div>')


def test_in_a_browser_the_keys_stay_in_the_open_sheet_and_come_back_when_it_closes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    inside = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof betSheetShow === 'function' && document.querySelector('.shell')",
                                       timeout=20000)
                page.wait_for_timeout(600)
                # A Bet it in the page, a reader's keys on it, then the sheet as betItOpen draws it.
                page.evaluate("""() => { const b = document.createElement('button'); b.id = 'opener'; b.textContent = 'Bet it';
                  document.querySelector('.shell').prepend(b); }""")
                for way in ("now", "old"):
                    page.focus("#opener")
                    page.evaluate("(html) => betSheetShow(html, 'Bet it')", TILES)
                    page.wait_for_timeout(300)
                    if way == "old":
                        # CONTROL, the old sheet: nothing inert, the keys left where they were
                        page.evaluate("""() => { [...document.body.children].forEach((el) => { el.inert = false; });
                          document.getElementById('opener').focus(); }""")
                    steps = []
                    for _ in range(8):
                        # in the sheet, on nothing of the page's (past the last control the keys go to the
                        # browser's own bar, then back), or on the page under the scrim
                        steps.append(page.evaluate("""() => { const a = document.activeElement;
                          return document.getElementById('betit-sheet').contains(a) ? 'sheet'
                            : !a || a === document.body ? 'none' : 'page:' + (a.id || a.className); }"""))
                        page.keyboard.press("Tab")
                    inside[way] = steps
                    if way == "now":
                        state = page.evaluate("""() => ({ first: null,
                          inert: [...document.body.children].filter((el) => el.inert).length,
                          shellInert: document.querySelector('.shell').inert,
                          sheetInert: document.getElementById('betit-sheet').inert })""")
                    page.keyboard.press("Escape")
                    page.wait_for_function("() => document.getElementById('betit-sheet').hidden", timeout=5000)
                    if way == "now":
                        after = page.evaluate("""() => ({ inert: [...document.body.children].filter((el) => el.inert).length,
                          back: document.activeElement && document.activeElement.id })""")
                # where the keys start on opening
                page.focus("#opener")
                page.evaluate("(html) => betSheetShow(html, 'Bet it')", TILES)
                first = page.evaluate("() => document.activeElement.className")
                page.keyboard.press("Escape")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert not [x for x in inside["now"] if x.startswith("page")], ("the keys reached the page under the sheet", inside["now"])
    assert inside["now"].count("sheet") >= 6, inside["now"]
    assert first == "betit-x", ("the keys start on the sheet's close", first)
    assert state["shellInert"] and not state["sheetInert"] and state["inert"] >= 2, state
    assert after == {"inert": 0, "back": "opener"}, after
    # the old sheet: the keys never went in, so the check above can fail
    assert [x for x in inside["old"] if x.startswith("page")], ("the old sheet let the keys walk the page", inside["old"])
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
