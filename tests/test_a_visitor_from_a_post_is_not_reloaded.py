"""A visitor from a post taps a link and stays on the page (29 December 2026).

The links on our posts carry a mark (?utm_source=tiktok) and index.html says every link starts from "/", so "#record" was
another document to the browser: on the live site a visitor's first tap on "Record" loaded the whole site again, and the
mark was gone, so what they did next was counted as coming from nowhere. js/motion.js now answers such a tap itself.

"See everything we built" had a second fault: without an account it led straight back to the sign-up it stands on, because
Features was not one of the pages open to a visitor (app.js ACCOUNT_OPEN).

    QB_BROWSER_TESTS=1 python3 tests/test_a_visitor_from_a_post_is_not_reloaded.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WALLED = {"paywall": True, "account_wall": True, "entitled": False, "analytics": False}
SEEN = {"qb-seen-intro": "1", "qb_intro_v1": "1", "qb.tour": "done"}


def _visit(query, checks):
    """``checks(page, docs)`` on the site as a signed-out visitor on a phone; ``docs``: every document it loaded."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    home, docs = f"http://127.0.0.1:{port}/", []
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                ctx.add_init_script(f"for (const [k, v] of Object.entries({json.dumps(SEEN)})) localStorage.setItem(k, v);")
                page = ctx.new_page()
                page.on("request", lambda r: docs.append(r.url) if r.is_navigation_request() else None)
                page.route(lambda u: not u.startswith(home), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                          body=json.dumps(WALLED)))
                page.goto(home + query, wait_until="load")
                _until(page, "typeof mvStart === 'function' && !!document.querySelector('#view-signup.active a[href=\"#features\"]')")
                checks(page, docs)
            finally:
                browser.close()
    finally:
        srv.shutdown()


def _until(page, js, tries=100):
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.wait_for_timeout(60)
    raise AssertionError(f"never: {js}")


TAP = """(how) => { window.__same = 1; const a = document.querySelector('.view.active a[href="#features"]');
  if (how === 'own') a.addEventListener('click', (e) => e.preventDefault());
  a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window, ctrlKey: how === 'ctrl' })); }"""


def test_the_first_tap_opens_the_page_without_loading_the_site_again():
    def checks(page, docs):
        page.evaluate(TAP, "")
        _until(page, "!!document.querySelector('#view-features.active')")
        assert page.evaluate("window.__same") == 1 and len(docs) == 1, ("the site was loaded again", docs)
        assert page.evaluate("anSource()") == "tiktok", "which post brought them is still known"
        page.go_back()
        _until(page, "!!document.querySelector('#view-signup.active')")
        assert page.evaluate("window.__same") == 1, "and back is a page of ours too"
    _visit("?utm_source=tiktok", checks)


def test_the_sign_ups_list_of_whats_inside_opens_for_a_visitor():
    """A members' page on it opens the plans; one that is free with an account opens the sign-up, which keeps it."""
    def checks(page, docs):
        page.evaluate(TAP, "")
        _until(page, "document.querySelectorAll('#view-features.active .ft-row').length > 20")
        assert page.evaluate("getComputedStyle(document.querySelector('.topbar')).display") != "none"
        page.evaluate("document.querySelector('#view-features [data-ftview=\"likely\"]').click()")
        _until(page, "!!document.querySelector('#view-paywall.active')")
        page.evaluate("location.hash = '#features'")
        _until(page, "!!document.querySelector('#view-features.active')")
        page.evaluate("document.querySelector('#view-features [data-ftview=\"live\"]').click()")
        _until(page, "!!document.querySelector('#view-signup.active')")
        assert page.evaluate("sessionStorage.getItem('qb_wall_back')") == "#live"
    _visit("", checks)


def test_a_tap_somebody_else_answers_or_that_asks_for_a_new_tab_is_left_alone():
    def checks(page, docs):
        page.evaluate(TAP, "own")
        page.wait_for_timeout(250)
        assert page.evaluate("location.hash") != "#features" and len(docs) == 1, "its own handler had answered it"
    _visit("?utm_source=tiktok", checks)

    def new_tab(page, docs):
        page.evaluate("""() => { window.__took = null; window.addEventListener('click', (e) => { window.__took = e.defaultPrevented; e.preventDefault(); }); }""")
        page.evaluate(TAP, "ctrl")
        assert page.evaluate("window.__took") is False, "the browser opens the new tab, not us"
    _visit("?utm_source=tiktok", new_tab)


def test_without_a_mark_nothing_changes():
    def checks(page, docs):
        page.evaluate("""() => { window.__took = null; window.addEventListener('click', (e) => { window.__took = e.defaultPrevented; }); }""")
        page.evaluate(TAP, "")
        _until(page, "!!document.querySelector('#view-features.active')")
        assert page.evaluate("[window.__took, window.__same]") == [False, 1] and len(docs) == 1, docs
    _visit("", checks)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); n += 1
    print(f"{n} tests passed.")
