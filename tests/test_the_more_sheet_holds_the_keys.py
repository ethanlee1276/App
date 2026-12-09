"""The open More sheet holds the keys and a screen reader; the page under it is out of reach (9 December 2026).

The visual audit's keyboard walk, run for the first time at a desktop zoomed to 200% (rendercheck.py --sweep,
desk-zoom-1280 and -1440, where the phone's menu opens the More sheet), found focus landing on the game cards and
picks behind the sheet's scrim: the scrim took every tap, but Tab walked on into the covered page, and a screen
reader's swipe (VoiceOver, TalkBack) did the same. moreSheetOpen now, while the sheet is open and drawn:
  * makes everything beside the sheet and its scrim inert, gathered once an opening, never touching an element that
    was inert already;
  * marks the sheet a modal dialog (aria-modal) and starts the keys on its first button;
  * gives it all back on closing, and the keys return to where they were.

    python3 tests/test_the_more_sheet_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start)]


def test_the_sheet_puts_the_page_out_of_reach_while_it_is_open_and_gives_it_back():
    fn = _fn("moreSheetOpen")
    opening, closing = fn[:fn.index("    return;\n  }")], fn[fn.index("    return;\n  }"):]
    assert "if (!_moreLet && sheet.getClientRects().length) {" in opening, "once an opening, and only when drawn"
    assert '_moreLet = keysHold([sheet, scrim], sheet.querySelector("button"));' in opening
    assert 'sheet.setAttribute("aria-modal", "true");' in opening
    assert "_moreLet();" in closing and 'sheet.removeAttribute("aria-modal");' in closing
    # the helper (shared with Bet it and the peek): inert beside the sheet, never what was inert already; the keys
    # start on its first button and come back to where they were
    hold = _fn("keysHold")
    assert "[...document.body.children].filter((el) => !own.includes(el) && !el.inert)" in hold
    assert "off.forEach((el) => { el.inert = true; });" in hold and "off.forEach((el) => { el.inert = false; });" in hold
    assert "if (first) first.focus({ preventScroll: true });" in hold
    assert "if (back && from) from.focus({ preventScroll: true });" in hold
    assert closing.index("_moreLet();") < closing.index('document.body.classList.remove("more-open")'), \
        "given back first, so whatever the sheet's pill opens next can take the keys"
    # The sheet and its scrim are the body's own children, so the rest of the body is everything they cover.
    body = HTML[HTML.index("<body>"):]
    assert '\n  <div class="more-scrim" id="more-scrim" hidden></div>' in body
    assert '\n  <div class="more-sheet" id="more-sheet" role="dialog"' in body


def test_in_a_browser_the_keys_stay_in_the_open_sheet_and_come_back_when_it_closes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                # A desktop at 200%: the phone's menu, a keyboard.
                page = browser.new_page(viewport={"width": 720, "height": 450}, device_scale_factor=2)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof moreSheetOpen === 'function'"
                                       " && document.getElementById('menu-toggle')", timeout=20000)
                page.wait_for_timeout(600)
                page.focus("#menu-toggle")
                page.keyboard.press("Enter")
                page.wait_for_function("() => document.body.classList.contains('more-open')", timeout=5000)
                page.wait_for_timeout(400)
                inside = []
                for _ in range(16):
                    inside.append(page.evaluate("() => document.getElementById('more-sheet')"
                                                ".contains(document.activeElement)"))
                    page.keyboard.press("Tab")
                state = page.evaluate("""() => ({
                  modal: document.getElementById('more-sheet').getAttribute('aria-modal'),
                  inert: [...document.body.children].filter((el) => el.inert).map((el) => el.id || el.className),
                  shellInert: document.querySelector('.shell').inert })""")
                page.keyboard.press("Escape")
                page.wait_for_function("() => !document.body.classList.contains('more-open')", timeout=5000)
                after = page.evaluate("""() => ({
                  inert: [...document.body.children].filter((el) => el.inert).length,
                  modal: document.getElementById('more-sheet').getAttribute('aria-modal'),
                  back: document.activeElement && document.activeElement.id })""")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert all(inside), f"the keys left the open sheet at Tab {inside.index(False)}: {inside}"
    assert state["modal"] == "true" and state["shellInert"] and len(state["inert"]) >= 3, state
    assert after == {"inert": 0, "modal": None, "back": "menu-toggle"}, after
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
