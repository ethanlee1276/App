"""Back works for somebody who came in on a link with a question mark in it (web/js/app.js, 29 December 2026).

Every link on our posts has one (?utm_source=...), and so has a league's (?sport=nfl). The page's own steps start from "/"
(index.html's <base>), so from /?sport=nfl#standings a tap on Live goes to /#live. Back from there changes more than what
follows the #: the browser sends a popstate and no hashchange, and the router listens to hashchange. The address went
back and the page stayed where it was, on the first Back of everyone a post brought. The page's own "Back to ..." bar
already told the router (wayBack); the browser's Back and a phone's swipe do now.

CONTROL: on the code before, the first and the last test fail (nobody is told; Live stays on the screen). Told every time
(a link without a question mark is then told twice), told when only a sheet closed, and the page's own steps not noted
each fail one of these too.

    QB_BROWSER_TESTS=1 python3 tests/test_back_works_after_a_link_with_a_question_mark.py
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

OPEN = {"paywall": False, "account_wall": False, "entitled": True, "analytics": False}
SEEN = {"qb-seen-intro": "1", "qb_intro_v1": "1", "qb.tour": "done"}


def _steps(body):
    """What the router was told, by the page's own listeners on a stand-in browser: ``[[label, times told], ...]``."""
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    i = APP.index('  window.addEventListener("popstate", () => { _backNavAt = Date.now();')
    head = APP.rindex("\nif (typeof window", 0, i) + 1
    own = APP[head:APP.index("\n}\n", i) + 3]
    js = """
var _backNavAt = 0, _routerNavAt = 0, _touchedAt = 0, _hashSeenAt = 0, _hashWas = "#standings";   // as the page loaded on it
const told = [], ears = {}, location = { hash: "" };
const state = { sport: "nfl" }, leagueOfStep = () => false, withLeague = (st) => st;      // an entry's league: test_back_brings_the_league_back.py
const at = (u) => { const s = String(u == null ? "" : u); if (s.includes("#")) location.hash = s.slice(s.indexOf("#")); };
const history = { pushState(s, t, u) { at(u); }, replaceState(s, t, u) { at(u); } };
class HashChangeEvent { constructor(type) { this.type = type; } }
const window = { addEventListener: (k, fn) => (ears[k] = ears[k] || []).push(fn),
  dispatchEvent: (e) => { told.push(location.hash); (ears[e.type] || []).forEach((fn) => fn(e)); } };
""" + own + """
window.addEventListener("hashchange", () => { _hashSeenAt = Date.now(); });       // the router's own first line
const fire = (k) => (ears[k] || []).forEach((fn) => fn({ type: k }));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = [];
(async () => {
  location.hash = "#standings";                      // where a link with a question mark arrives
  history.replaceState({}, "", "#standings");
""" + body + """
  console.log(JSON.stringify(out));
})();
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_a_step_back_with_no_hashchange_is_told_to_the_router_once():
    got = _steps("""
  history.pushState({}, "", "#live"); await wait(5);
  location.hash = "#standings"; fire("popstate"); await wait(150);
  out.push(["back", told.length, told[0]]);
  location.hash = "#live"; fire("popstate"); await wait(150);
  out.push(["forward", told.length, told[1]]);
""")
    if got is not None:
        assert got == [["back", 1, "#standings"], ["forward", 2, "#live"]], got


def test_where_the_browser_says_it_itself_nobody_says_it_again():
    got = _steps("""
  history.pushState({}, "", "#live"); await wait(5);
  location.hash = "#standings"; fire("popstate"); fire("hashchange"); await wait(150);
  out.push(["back", told.length]);
""")
    if got is not None:
        assert got == [["back", 0]], got


def test_closing_a_sheet_is_not_a_step_to_another_page():
    """A sheet's own entry has the page's address: Back closes it, and the page under it is not drawn again."""
    got = _steps("""
  history.pushState({}, "", "#live"); history.pushState({ sheet: 1 }, ""); await wait(5);
  fire("popstate"); await wait(150);
  out.push(["sheet", told.length]);
""")
    if got is not None:
        assert got == [["sheet", 0]], got


def _until(page, js, tries=120):
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.wait_for_timeout(60)
    raise AssertionError(f"never: {js} (showing {page.evaluate('state.view')}, the address says {page.evaluate('location.hash')})")


def test_in_a_browser_back_shows_the_page_the_link_opened():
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
            for query in ("?sport=nfl#standings", "?utm_source=tiktok#standings", "#standings"):
                ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
                ctx.add_init_script(f"for (const [k, v] of Object.entries({json.dumps(SEEN)})) localStorage.setItem(k, v);")
                page = ctx.new_page()
                page.route(lambda u: not u.startswith(home), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.route("**/data/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(OPEN)))
                page.goto(home + query, wait_until="load")
                _until(page, "!!document.querySelector('#view-standings.active') && typeof mvStart === 'function'")
                page.wait_for_timeout(1700)                 # a page's first steps replace the entry it came in on (app.js openedByTap)
                page.evaluate("window.__heard = []; addEventListener('hashchange', () => window.__heard.push(location.hash))")
                page.evaluate("document.querySelector('.tabbar [data-view=\"live\"]').click()")
                _until(page, "!!document.querySelector('#view-live.active') && location.hash === '#live'")
                assert page.evaluate("location.search") == "", "the page's own steps start from \"/\": what this test is about"
                page.go_back()
                _until(page, "!!document.querySelector('#view-standings.active')")
                page.go_forward()
                _until(page, "!!document.querySelector('#view-live.active')")
                page.wait_for_timeout(200)
                assert page.evaluate("window.__heard") == ["#standings", "#live"], (query, page.evaluate("window.__heard"))
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


def test_back_from_fantasy_shows_the_page_it_was_opened_from():
    """Fantasy, UFC, Crypto and My Bets are tiles of the league bar, and a league's tile stays on its page: their step took the
    place of the page before it, and Back from Fantasy skipped that one. CONTROL: on the code before, both halves fail."""
    assert "{ enterStandaloneMode(b.dataset.sport, true); return; }" in APP and "\n  switchView(name, push);\n}" in APP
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
            for part in ("api", "data"):
                page.route(f"**/{part}/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(OPEN)))
            page.goto(home + "?sport=nfl#standings", wait_until="load")
            _until(page, "!!document.querySelector('#view-standings.active') && typeof mvStart === 'function'")
            page.wait_for_timeout(1700)
            for sel, view in (('.tabbar [data-view="live"]', "live"), ('[data-sport="fantasy"]', "fantasy"), ('[data-sport="crypto"]', "crypto")):
                page.evaluate("(s) => document.querySelector(s).click()", sel)
                _until(page, f"!!document.querySelector('#view-{view}.active') && location.hash === '#{view}'")
                page.wait_for_timeout(100)
            for view in ("fantasy", "live", "standings"):
                page.go_back()
                _until(page, f"!!document.querySelector('#view-{view}.active') && location.hash === '#{view}'")
                page.wait_for_timeout(150)
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
