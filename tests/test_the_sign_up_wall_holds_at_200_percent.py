"""The sign-up wall at 200% text: no sideways pan, and the slid-away dock out of the keys (9 December 2026).

The visual sweep's 200% pass (docs/VISUAL_AUDIT_2026-12.md, Open) found two on the paywall's own page, both the
owner's to approve, both approved on 9 December ("yes to everything if you think it improves the site"):
  * the members' table turned off the sideways scroller its `rank-scroll` class gives every other table
    (`.fl-twrap { overflow: visible }`): at 200% text the 452 px table was cut by the page's own clip (the Member
    column out of reach) and its cells' screen-reader words (`.sr-only`, absolute, with no positioned ancestor) were
    placed past the page's edge, beyond any clip, and panned the whole wall 16 px. Its box scrolls sideways now and
    holds those words (`overflow-x: auto; position: relative`), with no height cap and no reserved gutter as before;
  * the "what you get" tiles' tags ("Free account") wrap inside their tile instead of running off the screen;
  * the dock's "Create your free account" slid away while the form it repeats was in view but stayed in the tab
    order; it is inert whenever it is away.

    python3 tests/test_the_sign_up_wall_holds_at_200_percent.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CSS = (ROOT / "web" / "css" / "account.css").read_text(encoding="utf-8")
JS = (ROOT / "web" / "js" / "account.js").read_text(encoding="utf-8")


def test_the_members_table_scrolls_in_its_own_box_and_the_dock_leaves_the_keys_as_it_hides():
    assert ".fl-twrap { overflow-x: auto; position: relative; max-height: none; margin-top: 0; scrollbar-gutter: auto; }" in CSS
    assert ".wf-tile { display: grid; gap: 4px; align-content: start; min-width: 0;" in CSS
    assert ".wf-tile-top { display: flex; flex-wrap: wrap;" in CSS
    assert ".fl-twrap { overflow: visible" not in CSS
    assert '<div class="fsu-dock away" inert role="region"' in JS, "away, and inert, from the moment it is drawn"
    assert 'dock.inert = dock.classList.toggle("away", seen.some((e) => e.isIntersecting));' in JS


def _wall(old_css: bool):
    """A fresh phone on the sign-up wall at 200% text: (the page's pan, the table's own scroll, the dock as drawn
    and after the form is scrolled away and back)."""
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    status = json.dumps({"paywall": True, "account_wall": True, "entitled": False, "plans": []})

    def billing(route):
        route.fulfill(status=200, content_type="application/json", body=status)

    def api(route):
        route.fulfill(status=200, content_type="application/json", body="{}")
    srv, port = rendercheck._serve()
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
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); "
                                     "localStorage.setItem('qb_intro_v1', '1'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", api)
                page.route("**/api/billing/status*", billing)
                page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load")
                page.wait_for_function("() => document.querySelector('.fl-twrap') && document.querySelector('.fsu-dock')",
                                       timeout=20000)
                page.wait_for_timeout(500)
                if old_css:
                    page.add_style_tag(content=".fl-twrap { overflow: visible !important; position: static !important; }")
                page.evaluate(rendercheck.SWEEP_TEXT_ZOOM, 2)
                page.wait_for_timeout(300)
                got = page.evaluate("""() => {
                  const w = document.querySelector('.fl-twrap');
                  const cut = [...document.querySelectorAll('.wf-tile-tag')].filter((t) =>
                    t.getBoundingClientRect().right > t.closest('.wf-tile').getBoundingClientRect().right + 0.5).length;
                  return { hash: location.hash, pan: document.documentElement.scrollWidth - innerWidth,
                           tableScrolls: w.scrollWidth > w.clientWidth, tagsPastTheirTile: cut };
                }""")
                dock = "() => { const d = document.querySelector('.fsu-dock'); return [d.classList.contains('away'), d.inert]; }"
                got["dock_form_seen"] = page.evaluate(dock)
                page.evaluate("() => document.querySelector('.fl-members').scrollIntoView()")
                page.wait_for_function("() => !document.querySelector('.fsu-dock').classList.contains('away')", timeout=5000)
                got["dock_form_gone"] = page.evaluate(dock)
                page.evaluate("() => document.getElementById('su-form').scrollIntoView()")
                page.wait_for_function("() => document.querySelector('.fsu-dock').classList.contains('away')", timeout=5000)
                got["dock_form_back"] = page.evaluate(dock)
                got["errors"] = errors
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got


def test_in_a_browser_a_phone_at_200_percent_text_never_pans_and_the_away_dock_is_inert():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    now = _wall(old_css=False)
    assert now["hash"] == "#signup", now
    assert now["pan"] <= 0, f"the wall pans {now['pan']} px at 200% text"
    assert now["tableScrolls"], "the members' table is wider than its box at 200% text, so it must scroll in it"
    assert now["tagsPastTheirTile"] == 0, now
    # inert exactly while away, whatever 200% text did to where the form sits, both ways round
    assert now["dock_form_seen"][0] == now["dock_form_seen"][1], now
    assert now["dock_form_gone"] == [False, False], now
    assert now["dock_form_back"] == [True, True], now
    assert not now["errors"], now["errors"]
    # the control: the old rule puts the pan back
    was = _wall(old_css=True)
    assert was["pan"] > 0, f"the control did not pan ({was['pan']}): the test no longer reads what it fixed"


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
