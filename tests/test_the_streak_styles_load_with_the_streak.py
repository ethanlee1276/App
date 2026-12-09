"""The Streak's styles load with the Streak, not with every first visit (9 December 2026).

Only js/account.js draws the Streak (its free pick-the-side game), and app.js's renderStreak loads that room with
css/account.css. Its 4.6 KB of rules sat in styles.css, which every first visit downloads; they moved to account.css,
freeing the first visit's budget (tests/test_the_first_paint_has_a_budget.py) for the sign-up decided before its first
paint. The order the cascade read them in is kept: the block, then the two radius lines and the name box's share of
the chips' fill that came after it in styles.css (that share now its own rule, after the block, so it still wins).

    python3 tests/test_the_streak_styles_load_with_the_streak.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STYLES = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
ACCOUNT = (ROOT / "web" / "css" / "account.css").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
JS = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "web" / "js").glob("*.js")}


def test_only_the_account_room_draws_the_streak_and_it_brings_its_styles():
    drawn = sorted(n for n, t in JS.items() if re.search(r"[\"'` ]stk-[a-z]", t))
    assert drawn == ["account.js"], drawn
    assert ('function renderStreak(...a) { return roomCall(renderStreak, "renderStreak", "js/account.js", '
            '"css/account.css", a); }') in APP


def test_styles_css_keeps_no_streak_rule_and_account_css_keeps_them_in_their_order():
    assert ".stk-" not in STYLES
    head = ACCOUNT.index("/* ---------------- The Streak (free game) ---------------- */")
    order = [".stk-head { display: flex;", ".stk-namebox button { padding: 7px 12px;",
             "@media (max-width: 480px) {\n  .stk-who { flex-basis: 100%; }",
             ".stk-head, .stk-card { border-radius: var(--radius-lg); }",
             ".stk-cta, .stk-side { border-radius: 999px; }",
             ".stk-namebox button { border-color: transparent; background-color: var(--fill-tone); }"]
    at = [ACCOUNT.index(s, head) for s in order]
    assert at == sorted(at), "the cascade's order changed"


def test_in_a_browser_the_streak_draws_as_before():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb_welcome_v1', '1'); "
                                     "localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html#streak", wait_until="load")
                page.wait_for_function("() => document.querySelector('.stk-head')", timeout=20000)
                got = page.evaluate("""() => {
                  const h = getComputedStyle(document.querySelector('.stk-head'));
                  const probe = document.createElement('div');
                  probe.style.borderTopLeftRadius = 'var(--radius-lg)';
                  document.body.appendChild(probe);
                  const want = getComputedStyle(probe).borderTopLeftRadius;
                  probe.remove();
                  return { display: h.display, radius: h.borderTopLeftRadius, want,
                           sheet: [...document.styleSheets].some((s) => (s.href || '').includes('css/account.css')) };
                }""")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["sheet"], "the Streak drew without the room's styles"
    assert got["display"] == "flex" and got["radius"] == got["want"], got
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
