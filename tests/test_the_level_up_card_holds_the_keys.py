"""The level-up card holds the keys while it is up and hands them back when it goes (9 December 2026).

The card (js/karma.js krLevelUp) calls itself a modal dialog and started the keys on its Nice button, but nothing put
the page under it out of reach, so Tab past Share walked into the page; and both ways it goes (Nice, Escape) removed
it without handing the keys back. It now goes through app.js keysHold, the helper every sheet on the site shares, and
krUpGone hands the page and the keys back before the card leaves.

    python3 tests/test_the_level_up_card_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

KARMA = (ROOT / "web" / "js" / "karma.js").read_text(encoding="utf-8")


def test_the_card_holds_the_keys_and_both_ways_out_hand_them_back():
    i = KARMA.index("function krLevelUp(")
    up = KARMA[i:KARMA.index("\n}\n", i)]
    assert 'if (typeof keysHold === "function") host._let = keysHold(host, nice);' in up
    assert "else nice.focus({ preventScroll: true });" in up, "a page without the helper starts them on Nice"
    j = KARMA.index("function krUpGone(")
    gone = KARMA[j:KARMA.index("\n}\n", j)]
    assert gone.index("up._let()") < gone.index("up.remove()"), "handed back before the card leaves the page"
    assert 'if (act === "up-close") { krUpGone(b.closest(".kr-up")); return; }' in KARMA
    assert 'krUpGone(document.querySelector(".kr-up"));' in KARMA, "Escape"
    assert ".kr-up\").remove()" not in KARMA and "if (up) up.remove();" not in KARMA, "no way out skips the hand-back"


def test_in_a_browser_the_keys_stay_on_the_card_and_come_back_when_it_goes():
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
                page = browser.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof keysHold === 'function' && typeof loadRoom === 'function'"
                                       " && document.querySelector('.shell')", timeout=20000)
                page.evaluate("() => loadRoom('js/karma.js', 'css/karma.css')")
                page.wait_for_function("() => typeof krLevelUp === 'function'", timeout=15000)
                page.wait_for_timeout(300)
                page.evaluate("""() => { const b = document.createElement('button'); b.id = 'opener'; b.textContent = 'Chat';
                  document.querySelector('.shell').prepend(b); }""")
                for level, (way, out) in enumerate((("now", "Escape"), ("now", "Nice"), ("old", "Escape")), start=2):
                    page.focus("#opener")
                    page.evaluate("(n) => krLevelUp(n)", level)
                    page.wait_for_selector(".kr-up .kr-up-card", timeout=5000)
                    first = page.evaluate("() => document.activeElement.textContent.trim()")
                    if way == "old":
                        # CONTROL, the old card: nothing inert (the keys start on Nice all the same)
                        page.evaluate("() => [...document.body.children].forEach((el) => { el.inert = false; })")
                    steps = []
                    for _ in range(5):
                        page.keyboard.press("Tab")
                        steps.append(page.evaluate("""() => { const a = document.activeElement, c = document.querySelector('.kr-up');
                          return c && c.contains(a) ? 'card' : !a || a === document.body ? 'none' : 'page:' + (a.id || a.className); }"""))
                    if out == "Escape":
                        page.keyboard.press("Escape")
                    else:
                        page.click(".kr-up [data-kr='up-close']")
                    page.wait_for_function("() => !document.querySelector('.kr-up')", timeout=5000)
                    after = page.evaluate("""() => ({ inert: [...document.body.children].filter((el) => el.inert).length,
                      back: document.activeElement && document.activeElement.id })""")
                    runs[(way, out)] = {"first": first, "steps": steps, "after": after}
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for out in ("Escape", "Nice"):
        now = runs[("now", out)]
        assert now["first"] == "Nice", now
        assert not [x for x in now["steps"] if x.startswith("page")], (out, "the keys reached the page", now)
        assert now["after"]["inert"] == 0, (out, now)
    # Escape hands the keys back to what had them (a click on Nice moves them to the click's own target first)
    assert runs[("now", "Escape")]["after"]["back"] == "opener", runs[("now", "Escape")]
    old = runs[("old", "Escape")]
    assert [x for x in old["steps"] if x.startswith("page")], ("the old card let the keys walk the page", old)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
