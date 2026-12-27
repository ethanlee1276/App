"""A free-access code can be typed while making an account (27 December 2026).

The owner: "have it to where you can put the promo code in the settings and on the paywall page where you first start
to make an account". The field is on the sign-up form; the code is spent once the account exists (js/account.js
suCodeStep, the server's own /api/billing/redeem), and one that is refused says why and can be tried again.

    python3 tests/test_a_promo_code_goes_in_with_the_new_account.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ACCOUNT = (ROOT / "web" / "js" / "account.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = ACCOUNT.index(f"function {name}(")
    return ACCOUNT[start:ACCOUNT.index("\n}\n", start)]


def test_both_sign_up_forms_and_settings_take_a_code():
    assert "${suCodeFieldHTML()}" in _fn("signupHTML") and "${suCodeFieldHTML()}" in _fn("phoneCardHTML")
    assert 'data-act="redeemCode"' in _fn("codeBoxHTML"), "Settings keeps its own box"
    assert "if (_suCode) return suCodeStep(host, () => followStep(done));" in _fn("followStep")


def test_the_field_names_no_code():
    assert "placeholder" not in _fn("suCodeFieldHTML"), "an example would be a code on a public page"


def test_in_a_browser_the_code_is_spent_after_the_account_is_made():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    asked, made = [], {"in": False}

    def api(route):
        url, body = route.request.url, {}
        if "/account/signup" in url:
            asked.append(("signup", json.loads(route.request.post_data)))
            made["in"] = True
            body = {"email": "a@example.com"}
        elif "/account/me" in url:
            body = {"signed_in": made["in"], "email": "a@example.com" if made["in"] else None}
        elif "/billing/redeem" in url:
            code = json.loads(route.request.post_data)["code"]
            asked.append(("redeem", code))
            body = ({"ok": True, "months": 12, "granted_to": time.time() + 365 * 86400} if code == "GOODCODE"
                    else {"ok": False, "error": "That code is not valid."})
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", api)
                page.goto(f"http://127.0.0.1:{port}/index.html#signup", wait_until="load")
                form = page.locator("#su-form")
                form.locator("[data-su-code]").wait_for(timeout=15000)
                form.locator(".acct-handle").fill("newperson")
                form.locator(".acct-email").fill("a@example.com")
                form.locator(".acct-pw").fill("a long pass phrase")
                form.locator(".acct-pw2").fill("a long pass phrase")
                form.locator("[data-su-code]").fill("BADCODE")
                form.locator(".acct-age").check()
                shot = os.environ.get("QB_SHOTS")
                if shot:
                    form.screenshot(path=f"{shot}/form.png")
                assert not asked, "nothing is sent while typing"
                form.locator(".btn.primary").first.click()
                again = page.locator("[data-su-code-form] [data-su-code]")
                again.wait_for(timeout=15000)
                assert "That code is not valid." in page.locator("[data-su-code-form]").inner_text()
                if shot:
                    page.screenshot(path=f"{shot}/refused.png")
                again.fill("GOODCODE")
                page.locator("[data-su-code-form] [type=submit]").click()
                page.locator(".fol-grid").wait_for(timeout=15000)
                assert "Promo code added" in page.locator(".fol-head").inner_text()
                if shot:
                    page.screenshot(path=f"{shot}/added.png")
                assert [k for k, _ in asked] == ["signup", "redeem", "redeem"], asked
                assert [c for k, c in asked if k == "redeem"] == ["BADCODE", "GOODCODE"], asked
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
