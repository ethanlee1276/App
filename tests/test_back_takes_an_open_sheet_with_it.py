"""Back with a sheet open takes the sheet along (web/js/app.js sheetsDown, 29 December 2026).

Bet it, a player's card, his fantasy card, his log and his charts are sheets over the page they were opened on. A phone's
Back (the swipe, Android's button) went to the page before and left the sheet standing over it: a Bet it for a pick that
was no longer there, and under a player's card a page held still that no thumb could scroll. The More sheet already went.
They all go now, and before the page is left, so its place is kept at its own height and not a held page's zero.

CONTROL: on the code before, both tests fail.

    QB_BROWSER_TESTS=1 python3 tests/test_back_takes_an_open_sheet_with_it.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
OPEN = {"paywall": False, "account_wall": False, "entitled": True, "analytics": False}
SEEN = {"qb-seen-intro": "1", "qb_intro_v1": "1", "qb.tour": "done"}


def test_the_sheets_go_before_the_page_does_and_only_when_it_does():
    body = APP[APP.index('  window.addEventListener("popstate", () => { _backNavAt'):]
    body = body[:body.index("\n  });")]
    down = body.index('if (moved && typeof sheetsDown === "function") sheetsDown();')
    assert body.index("moved = location.hash !== _hashWas") < down < body.index("_hashWas = location.hash;")
    fn = APP[APP.index("function sheetsDown() {"):]
    fn = fn[:fn.index("\n}\n")]
    for close in ("betItClose()", "closePeek()", "closeFfDossier()", "#gl-overlay.open .gl-x", "#cc-overlay.open .cc-x"):
        assert close in fn, close
    assert '"gl-x"' in (ROOT / "web/js/gamelog.js").read_text(encoding="utf-8")
    charts = (ROOT / "web/js/carrychart.js").read_text(encoding="utf-8")
    assert "cc-overlay" in charts and "cc-x" in charts


OPENERS = {
    "bet": "betSheetShow('<p>books</p>', 'Bet it')",
    "card": "openPeek('Some Body')",
    "fantasy": "openFfDossier('Some Body')",
    "log": "glOpen('Some Body', 'nfl')",
}
UP = "[...document.querySelectorAll('#betit-sheet, #pk-overlay.open, #ffd-overlay.open, #gl-overlay.open, #cc-overlay.open')]" \
     ".filter((e) => !e.hidden).map((e) => e.id)"


def test_in_a_browser_no_sheet_stands_over_the_page_before():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    srv, port = rendercheck._serve()
    home = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
            ctx.add_init_script(f"for (const [k, v] of Object.entries({json.dumps(SEEN)})) localStorage.setItem(k, v);")
            page = ctx.new_page()
            page.route(lambda u: not u.startswith(home), lambda r: r.abort())
            page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            page.route("**/data/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(OPEN)))
            page.goto(home + "#why", wait_until="load")
            page.wait_for_selector("#view-why.active", timeout=20000)
            page.wait_for_timeout(1700)
            for name, opener in OPENERS.items():
                page.evaluate("document.querySelector('.tabbar [data-view=\"live\"]').click()")
                page.wait_for_selector("#view-live.active", timeout=20000)
                page.evaluate(f"void ({opener})")
                for _ in range(120):
                    if len(page.evaluate(UP)) == 1:
                        break
                    page.wait_for_timeout(60)
                assert len(page.evaluate(UP)) == 1, (name, "never opened", page.evaluate(UP))
                page.go_back()
                page.wait_for_selector("#view-why.active", timeout=20000)
                page.wait_for_timeout(250)
                assert page.evaluate(UP) == [], (name, page.evaluate(UP))
                assert not page.evaluate("document.body.classList.contains('scroll-locked')"), name
                assert page.evaluate("![...document.body.children].some((e) => e.inert && e.id !== 'more-sheet')"), name
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
