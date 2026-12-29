"""The sign-up wall is decided before the first paint, so a signed-out page never jumps (9 December 2026).

The last layout shift on the site (docs/VISUAL_AUDIT_2026-12.md, Open): about 0.75 s in, the wall's swap hid the
64 px top bar and the whole page moved up, CLS 0.146 on every signed-out desktop page. The owner approved the fix on
9 December ("yes to everything if you think it improves the site").

Keeping the bar on the wall was the other way, and it would have undone a choice made on purpose: the wall draws its
own masthead and legal line, and the site's beside them stacked two wordmarks and printed the gambling notice twice
(styles.css, THE SITE MASTHEAD AND FOOTER GO TOO). So the wall is decided first instead. A device that has never
signed in here (qb_acct_v1) nor chosen to look around first (qb_welcome_v1) lands on the sign-up unless its link
names a page open without an account (account, record, a friend's invite) or it is coming back from paying (?paid):
js/boot.js puts the wall's two classes on <html> before the first paint, the wall's rules read them on either element
(`.walled.on-wall`, no longer `body.`), and app.js takes them off <html> as its boot's paywallCheck answers, in the
task that puts the server's own answer on <body>.

    python3 tests/test_the_sign_up_is_decided_before_the_first_paint.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BOOT = (ROOT / "web" / "js" / "boot.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
STYLES = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
ACCOUNT = (ROOT / "web" / "css" / "account.css").read_text(encoding="utf-8")
GUESS = 'document.documentElement.classList.add("walled", "on-wall");'


def test_boot_guesses_the_wall_only_for_a_device_that_will_land_on_it():
    i = BOOT.index(GUESS)
    cond = BOOT[BOOT.rindex("try {", 0, i):i]
    for part in ('!localStorage.getItem("qb_acct_v1")', '!localStorage.getItem("qb_welcome_v1")',
                 '!localStorage.getItem("qb_nowall")',
                 r"!/[?&]paid\b/.test(location.search)", r"!/^#(account|record|features|friend)\b/.test(location.hash)"):
        assert part in cond, part
    # before the first paint: boot.js is the blocking script in <head>
    assert BOOT.index(GUESS) < BOOT.index("THE STORE APP")


def test_the_server_answer_takes_the_guess_off_in_the_same_task():
    start = APP.index("  paidReturnWait().then((paid) => paywallCheckBoot().then((walled) => {\n")
    code = [ln.strip() for ln in APP[start:start + 600].splitlines()[1:6] if not ln.strip().startswith("//")]
    assert code[0] == 'document.documentElement.classList.remove("walled", "on-wall");', code
    # and it learns whether this site walls at all, so a site with the wall off stops the guess (qb_nowall)
    assert code[1] == ('if (_pwStatus) try { localStorage[_pwStatus.account_wall ? "removeItem" : "setItem"]'
                       '("qb_nowall", "1"); } catch (e) {}'), code
    # the ACCOUNT_OPEN pages boot.js leaves alone are the ones the boot keeps open (with "friend")
    assert 'const ACCOUNT_OPEN = ["signup", "account", "reset", "paywall", "checkout", "record", "features"];' in APP


def test_the_walls_rules_read_the_classes_on_either_element():
    for css in (STYLES, ACCOUNT):
        assert "body.walled.on-wall" not in css
    assert ".walled.on-wall .topbar, .walled.on-wall .footer { display: none !important; }" in STYLES
    assert ".walled.on-wall .shell { grid-template-columns: minmax(0, 1fr); }" in STYLES


CLS = """(() => { window.__cls = 0; window.__first = null;
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; })
    .observe({type: 'layout-shift', buffered: true});
  document.addEventListener('DOMContentLoaded', () => {
    const t = document.querySelector('.topbar'); window.__first = t ? getComputedStyle(t).display : null; });
})();"""


def _visit(status: dict, store: dict, hash_: str = "", control: bool = False) -> dict:
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    stripped = BOOT.replace(GUESS, "0;")
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try {" + "".join(f"localStorage.setItem({k!r}, {v!r});" for k, v in store.items())
                                     + "} catch (e) {}")
                page.add_init_script(CLS)
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.route("**/api/billing/status*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                          body=json.dumps(status)))
                if control:
                    page.route("**/js/boot.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                                    body=stripped))
                page.goto(f"http://127.0.0.1:{port}/index.html{hash_}", wait_until="load")
                page.wait_for_timeout(4000)
                got = page.evaluate("""() => ({ cls: window.__cls, first: window.__first, hash: location.hash,
                  htmlWall: document.documentElement.classList.contains('on-wall'),
                  bodyWall: document.body.classList.contains('on-wall'),
                  learned: localStorage.getItem('qb_nowall'),
                  now: getComputedStyle(document.querySelector('.topbar')).display })""")
                got["errors"] = errors
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got


SIGNED_OUT = {"paywall": True, "account_wall": True, "entitled": False}
MEMBER = {"paywall": True, "account_wall": True, "entitled": True, "email": "member@example.com"}
SEEN = {"qb-seen-intro": "1", "qb_intro_v1": "1", "qb.tour": "done"}


def test_in_a_browser_a_signed_out_desktop_never_jumps_and_nobody_else_is_walled():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    fresh = _visit(SIGNED_OUT, SEEN)
    assert fresh["hash"] == "#signup" and fresh["bodyWall"] and not fresh["htmlWall"], fresh
    assert fresh["first"] == "none" and fresh["now"] == "none", "the bar showed before the wall"
    assert fresh["cls"] < 0.01, f"a signed-out desktop still shifts {fresh['cls']:.3f}"
    assert fresh["learned"] is None, "a walled site is never remembered as unwalled"
    assert not fresh["errors"], fresh["errors"]
    member = _visit(MEMBER, {**SEEN, "qb_acct_v1": json.dumps({"name": "member", "pin": "1"})})
    assert member["first"] == "flex" and member["now"] == "flex" and not member["bodyWall"], member
    record = _visit(SIGNED_OUT, SEEN, hash_="#record")
    assert record["hash"] == "#record" and record["first"] == "flex" and record["now"] == "flex", record
    assert record["cls"] < 0.05, record
    inside = _visit(SIGNED_OUT, SEEN, hash_="#features")
    assert inside["hash"] == "#features" and inside["first"] == "flex" and inside["now"] == "flex", inside
    # a site with the wall off: the first visit's guess is remembered as wrong, and the next visit draws the bar
    first = _visit({"paywall": False}, SEEN)
    assert first["learned"] == "1" and not first["htmlWall"], first
    nowall = _visit({"paywall": False}, {**SEEN, "qb_nowall": "1"})
    assert nowall["first"] == "flex" and not nowall["htmlWall"] and nowall["cls"] < 0.05, nowall
    # the control: without the guess the bar shows first and the page jumps as it did
    was = _visit(SIGNED_OUT, SEEN, control=True)
    assert was["first"] == "flex" and was["cls"] > 0.1, f"the control did not jump ({was['cls']:.3f})"


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
