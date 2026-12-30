"""Following a team keeps your place in the list (30 December 2026, the access audit).

The first thing a new account does is pick its teams, from a list longer than the phone. Every tap drew the page anew, so
the list went back to its top and the row of leagues to its first: tap the Buccaneers and they were gone from the screen,
the tick with them, and the next team had to be scrolled to again. js/account.js followDraw keeps both where they were; a
new league's own list still starts at its top.

    python3 tests/test_following_a_team_keeps_your_place.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ACCOUNT = (ROOT / "web" / "js" / "account.js").read_text(encoding="utf-8")


def test_only_the_first_drawing_is_plain():
    bind = ACCOUNT[ACCOUNT.index("function followBind(host) {"):]
    bind = bind[:bind.index("\n}\n")]
    assert "innerHTML" not in bind and bind.count("followDraw(host") == 2, "a tap or a search draws the list from its top"


def test_in_a_browser_the_list_stays_under_the_thumb():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True).new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body='{"paywall": true, "account_wall": true}'))
                page.goto(f"{base}/#signup", wait_until="load")
                page.wait_for_function("() => typeof followStep === 'function' && state.view === 'signup'", timeout=20000)
                page.wait_for_timeout(1500)
                page.evaluate("() => { window.landed = false; followStep(() => { window.landed = true; }); }")
                page.wait_for_selector(".fol-team")
                at = """(q) => { const e = q ? document.querySelector(q) : document.querySelector('.fol-team:last-of-type'), g = document.querySelector('.fol-grid');
                  const r = e.getBoundingClientRect(), b = g.getBoundingClientRect();
                  return { top: Math.round(r.top), left: Math.round(r.left), seen: r.top >= b.top - 1 && r.bottom <= b.bottom + 1,
                    on: e.getAttribute('aria-pressed') || e.getAttribute('aria-selected'), grid: Math.round(g.scrollTop),
                    tabs: Math.round(document.querySelector('.fol-tabs').scrollLeft), n: document.querySelector('.fol-n').textContent }; }"""
                last = page.locator(".fol-team").last
                last.scroll_into_view_if_needed()
                before = page.evaluate(at, None)
                last.tap()
                after = page.evaluate(at, None)
                tab = '.fol-tab[data-lg="cbb"]'
                page.locator(tab).scroll_into_view_if_needed()
                tab_before = page.evaluate(at, tab)
                page.locator(tab).tap()
                tab_after = page.evaluate(at, tab)
                page.locator('.fol-tab[data-lg="nfl"]').tap()
                page.locator(".fol-team").last.scroll_into_view_if_needed()
                far = page.evaluate(at, None)["grid"]
                page.locator('.fol-tab[data-lg="nba"]').tap()
                fresh = page.evaluate(at, None)["grid"]
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert before["grid"] > 100 and before["seen"], ("the list fits the screen, so this proves nothing", before)
    assert after["on"] == "true" and after["n"].startswith("1 followed"), after
    assert after["seen"] and abs(after["top"] - before["top"]) <= 1, ("the team went from under the thumb", before, after)
    assert tab_before["tabs"] > 20, ("the leagues fit the screen, so this proves nothing", tab_before)
    assert tab_after["on"] == "true" and abs(tab_after["left"] - tab_before["left"]) <= 1, ("the league went from under the thumb", tab_before, tab_after)
    assert far > 100 and fresh == 0, ("a new league's list starts in its middle", far, fresh)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
