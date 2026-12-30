"""What the sign-up, the log in and the checkout answer is said, not only shown (30 December 2026, the access audit).

Press "Create account" with something missing and the reason is written under the button. Somebody who only hears the page
heard nothing: the line was a plain box, on the sign-up, the log in, the password change and the checkout. It is a live line
now, and it stands on the page before it speaks (a line that was not there when it changed is often not said). The account
page's own note, the time of the last sync, stays quiet.

    python3 tests/test_a_form_says_its_answer_aloud.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WEB = ROOT / "web"


def test_every_note_a_press_writes_into_is_a_live_line():
    app = (WEB / "js" / "app.js").read_text(encoding="utf-8")
    assert '<p class="co-note" id="co-pay-note" role="status"></p>' in app, "the checkout's"
    js = "\n".join(p.read_text(encoding="utf-8") for p in sorted((WEB / "js").glob("*.js")))
    for name in ("bill-note", "code-note", "pk-note", "ph-note", "act-note", "inv-note", "pushask-note", "pd-alert-note", "ci-note"):
        for tag in re.findall(r"<(?:p|div|span|small)\b[^>]*class=\"[^\"]*\b" + name + r"\b[^>]*>", js):
            assert 'role="status"' in tag, (name, tag[:120])
    css = (WEB / "css" / "motion.css").read_text(encoding="utf-8")
    assert '.view .acct-note[role="status"]:empty { display: block; position: absolute; }' in css, "there before it speaks"


def test_in_a_browser_the_sign_up_and_the_log_in_answer_aloud():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    status = json.dumps({"paywall": True, "account_wall": True, "entitled": False, "signed_in": False, "plans": []})
    line = """() => { const n = document.querySelector('.view.active .acct-note'); if (!n) return null;
      return { role: n.getAttribute('role'), there: n.getClientRects().length > 0, room: n.offsetHeight, says: n.textContent }; }"""
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json", body=status))
                page.route("**/api/account/login", lambda r: r.fulfill(status=401, content_type="application/json",
                                                                       body='{"error": "That email and password do not match."}'))
                for name, at, press in (("sign-up", "signup", "Create account"), ("log in", "account", "Log in")):
                    page.goto(f"http://127.0.0.1:{port}/index.html?x={name[:3]}#{at}", wait_until="load")
                    page.wait_for_selector(".view.active .acct-note", state="attached", timeout=20000)
                    page.wait_for_function("() => typeof hearPage === 'function'", timeout=20000)
                    page.wait_for_timeout(900)
                    before = page.evaluate(line)
                    if name == "log in":
                        page.fill(".view.active .acct-email", "reader@example.com")
                        page.fill(".view.active .acct-pw", "a-long-enough-word")
                    page.click(f".view.active .acct-row button.btn.primary:has-text('{press}')")
                    page.wait_for_timeout(500)
                    got[name] = (before, page.evaluate(line))
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for name, (before, after) in got.items():
        assert before["role"] == "status" and before["there"] and before["says"] == "" and before["room"] == 0, (name, before)
        assert after["role"] == "status" and after["there"], (name, after)
    assert got["sign-up"][1]["says"] == "Email and password, both.", got["sign-up"]
    assert got["log in"][1]["says"] == "That email and password do not match.", got["log in"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
