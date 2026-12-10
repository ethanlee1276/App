"""Signing in shows in the top bar at once; signing out is immediate and says so.

The owner, 10 Dec: "when you create an account on the site and then it puts
you on the site after you create an account, it doesn't have you logged in
… when you try to log out of your account, it doesn't immediately log you
out … you have to back out of the page and then it logs you out. It should
log you out immediately and tell you that you've been logged out".

What was wrong: the top bar's account chip was drawn ONCE, at boot. A
sign-up or sign-in that did not reload the page (no change in the wall)
left "Sign in" in the bar over an account the server had signed in. And a
sign-out cleared the account in memory and redrew two pages; the bar, the
page on screen and every board the tab had fetched as the member stayed.

These hold:
  * every sign-in repaints the chip (app.js acctMeAgain -> acctChipPaint),
    and the chip draws BOTH states, so a sign-out cannot leave initials;
  * every way out (sign out, everywhere, password change, delete) goes
    through acctLeave: the account is cleared, the page reloads onto the
    account screen and a sentence is carried over the reload and said;
  * in a browser (QB_BROWSER_TESTS=1): sign in from the account screen with
    the wall off — the chip shows initials with no reload; sign out — the
    page reloads, the chip says "Sign in", the server was told, and "You've
    been signed out" is on the screen.

Run: `python3 tests/test_signing_in_and_out_shows_at_once.py`
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = ROOT.joinpath("web", "js", "app.js").read_text(encoding="utf-8")


def _fn(name):
    i = APP.index(f"function {name}(")
    if APP[max(0, i - 6):i] == "async ":
        i -= 6
    return APP[i:APP.index("\n}\n", i) + 2]


def test_every_sign_in_repaints_the_chip():
    assert "acctChipPaint();" in _fn("acctMeAgain")


def test_the_chip_draws_the_signed_out_state_too():
    body = _fn("acctChipPaint")
    out = body[:body.index("const m = acctMark(u);")]
    assert 'classList.add("nav-acct-out")' in out and "Sign in</span>" in out


def test_every_way_out_reloads_and_says_so():
    leave = _fn("acctLeave")
    for bit in ("signed_in: false", "sessionStorage.setItem(ACCT_OUT_KEY",
                'location.hash = "#account"', "location.reload()"):
        assert bit in leave, bit
    for name in ("window.acctSignOut = async function", "window.acctSignOutAll = async function",
                 "window.acctDelete = async function"):
        i = APP.index(name)
        assert "acctLeave(" in APP[i:APP.index("\n};", i)], name
    i = APP.index('fetch("/api/account/password"')
    assert "acctLeave(" in APP[i:i + 800]
    assert "acctLeftNote();" in APP
    said = _fn("acctLeftNote")
    assert "removeItem(ACCT_OUT_KEY)" in said and "tfToast(note)" in said


def test_in_a_browser_sign_in_and_sign_out_show_at_once():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    st = {"in": False, "logouts": 0}

    def account(route):
        url = route.request.url
        tail = url.split("/api/account/", 1)[1].split("?", 1)[0]
        if tail == "login":
            st["in"] = True
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps({"signed_in": True, "email": "fan@example.com"}))
        if tail == "logout":
            st["in"] = False
            st["logouts"] += 1
            return route.fulfill(status=200, content_type="application/json", body='{"signed_in":false}')
        if tail == "me":
            body = {"signed_in": True, "email": "fan@example.com"} if st["in"] else {"signed_in": False}
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        return route.fulfill(status=200, content_type="application/json", body="{}")

    try:
        with sync_playwright() as pw:
            kw = {}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
                page.route("**/api/account/**", account)
                # The wall off and stays off, so a sign-in does not reload.
                page.route("**/api/billing/status*", lambda r: r.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps({"paywall": False, "entitled": False})))
                page.add_init_script("try{localStorage.setItem('qb.tour','done')}catch(e){}")
                page.goto(base + "/index.html#account", wait_until="load")
                page.wait_for_selector('#nav-acct.nav-acct-out', timeout=15000)
                page.wait_for_selector('[data-act="acctAuth"][data-arg="login"]', timeout=15000)
                loads = page.evaluate("performance.getEntriesByType('navigation').length && (window.__n = 1)")
                card = page.locator('[data-act="acctAuth"][data-arg="login"]').locator("xpath=ancestor::*[contains(@class,'card')][1]")
                card.locator(".acct-email").fill("fan@example.com")
                card.locator(".acct-pw").fill("a long enough password")
                page.click('[data-act="acctAuth"][data-arg="login"]')
                page.wait_for_function(
                    "() => { const b = document.getElementById('nav-acct');"
                    " return b && !b.classList.contains('nav-acct-out') && /FA/.test(b.textContent); }",
                    timeout=15000)
                assert page.evaluate("window.__n") == 1, "the sign-in reloaded; this is to see it without one"
                print("      signed in: chip", repr(page.inner_text("#nav-acct").strip()), "with no reload")

                page.evaluate("acctSignOut()")
                page.wait_for_function("() => window.__n === undefined", timeout=15000)   # a fresh page
                page.wait_for_selector('#nav-acct.nav-acct-out', timeout=15000)
                assert st["logouts"] == 1, st
                page.wait_for_function(
                    "() => /You’ve been signed out/.test(document.body.innerText)", timeout=15000)
                assert page.evaluate("location.hash") == "#account"
                assert "Sign in" in page.inner_text("#nav-acct")
                print("      signed out: reloaded, chip", repr(page.inner_text("#nav-acct").strip()),
                      "and the sentence on screen")
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ✓ {fn.__name__}")
    print(f"{len(fns)} tests passed.")
