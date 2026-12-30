"""The sample report's link is for a stranger, not for somebody whose account is just made (30 December 2026).

js/sample-nfl.js puts "Read a free sample report." after the title of whatever the sign-up shows. That took in the steps
after the account is made: it stood between "Follow your teams and players" and the sentence that explains it, and between
"You're in." and its own, the largest button on the screen there and a way out of the middle of the sign-up.

    python3 tests/test_the_sample_link_leaves_a_new_account_alone.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_in_a_browser_it_shows_to_a_stranger_only():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body='{"paywall": true, "account_wall": true}'))
                page.goto(f"{base}/", wait_until="load")
                page.wait_for_selector(".wi-go", timeout=20000)
                page.wait_for_function("() => typeof followStep === 'function'", timeout=20000)
                look = """() => { const v = document.getElementById('view-signup'), l = v.querySelector('.sample-link'), h = v.querySelector('h1');
                  return { title: h.textContent.trim(), link: !!l && l.getClientRects().length > 0, next: h.nextElementSibling && h.nextElementSibling.textContent.trim().slice(0, 40) }; }"""
                page.wait_for_timeout(300)
                got["first"] = page.evaluate(look)
                page.click(".wi-skip")
                page.wait_for_selector("#view-signup .acct-email")
                page.wait_for_timeout(300)
                got["form"] = page.evaluate(look)
                page.evaluate("() => followStep(() => {})")
                page.wait_for_selector(".fol-team")
                page.wait_for_timeout(300)
                got["follow"] = page.evaluate(look)
                page.click('[data-fol="save"]')
                page.wait_for_selector(".ps-step")
                page.wait_for_timeout(300)
                got["in"] = page.evaluate(look)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["first"]["link"] and got["form"]["link"], ("a stranger has lost the sample", got)
    assert not got["follow"]["link"] and got["follow"]["next"].startswith("Their games come first"), got["follow"]
    assert not got["in"]["link"] and got["in"]["title"].startswith("You"), got["in"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
