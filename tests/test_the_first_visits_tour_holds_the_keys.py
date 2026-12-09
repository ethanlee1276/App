"""The first visit's tour holds the keys; the page under it is out of reach (9 December 2026).

The tour (js/app.js tourOpen) calls itself a modal dialog and starts the keys on each step's own button, but nothing
put the page under it out of reach, so Tab past "Never show again" walked into the page beneath, and closing left the
keys nowhere. The last sheet on the site without it (docs/VISUAL_AUDIT_2026-12.md, Open): it now goes through
keysHold like the More sheet, Bet it, a player's peek, his log and charts and the level-up card, held once when the
tour opens and given back when it goes. 22 bytes on the first visit (12 left).

    python3 tests/test_the_first_visits_tour_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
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


def test_the_tour_takes_the_keys_once_and_gives_them_back():
    opening, hiding = _fn("tourOpen"), _fn("tourHide")
    made = opening[opening.index("if (!ov) {"):opening.index("const s = steps[i];")]
    assert "ov._let = keysHold(ov);" in made, "held once, when the tour's overlay is made"
    assert "if (ov._let) ov._let();" in hiding
    assert hiding.index("ov._let()") < hiding.index("ov.remove();"), "given back before the tour leaves the page"


def test_in_a_browser_the_keys_stay_in_the_tour_and_come_back_when_it_goes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    runs = {}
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
                # The tour waits for its own call here (the visit has had it), so the test opens it.
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof tourOpen === 'function' && document.querySelector('.shell')",
                                       timeout=20000)
                page.wait_for_timeout(600)
                page.evaluate("""() => { const b = document.createElement('button'); b.id = 'opener'; b.textContent = 'Tour';
                  document.querySelector('.shell').prepend(b); }""")
                for way in ("now", "old"):
                    page.focus("#opener")
                    page.evaluate("() => tourOpen(0)")
                    page.wait_for_selector("#tour-overlay .tour-card", timeout=5000)
                    page.wait_for_timeout(200)
                    if way == "old":
                        # CONTROL, the old tour: nothing inert (each step starts the keys on its button all the same)
                        page.evaluate("() => [...document.body.children].forEach((el) => { el.inert = false; })")
                    steps = []
                    for _ in range(8):
                        page.keyboard.press("Tab")
                        steps.append(page.evaluate("""() => { const a = document.activeElement, t = document.getElementById('tour-overlay');
                          return t && t.contains(a) ? 'tour' : !a || a === document.body ? 'none' : 'page:' + (a.id || a.className); }"""))
                    page.keyboard.press("Escape")
                    page.wait_for_function("() => !document.getElementById('tour-overlay')", timeout=5000)
                    after = page.evaluate("""() => ({ inert: [...document.body.children].filter((el) => el.inert).length,
                      back: document.activeElement && document.activeElement.id })""")
                    runs[way] = {"steps": steps, "after": after}
            finally:
                browser.close()
    finally:
        srv.shutdown()
    now, old = runs["now"], runs["old"]
    assert not [x for x in now["steps"] if x.startswith("page")], ("the keys reached the page under the tour", now)
    assert "tour" in now["steps"], now
    assert now["after"] == {"inert": 0, "back": "opener"}, now
    assert [x for x in old["steps"] if x.startswith("page")], ("the old tour let the keys walk the page", old)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
