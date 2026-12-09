"""A player's game log and his charts hold the keys while open and hand them back on closing (9 December 2026).

Both open from a button (js/gamelog.js glOpen, js/carrychart.js open) into a sheet that calls itself a modal dialog.
Each started the keys on its close button, but nothing put the page under it out of reach, so Tab past the sheet's
last control walked into the page beneath; and closing emptied the sheet without handing the keys back, leaving a
keyboard reader at the top of the page. Both now go through app.js keysHold, the More sheet's, Bet it's and the
peek's helper: everything beside the sheet inert while it is open, the keys back on the button that opened it.

    python3 tests/test_a_players_log_and_charts_hold_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

JS = ROOT / "web" / "js"
LOG, CHARTS = (JS / "gamelog.js").read_text(encoding="utf-8"), (JS / "carrychart.js").read_text(encoding="utf-8")


def _between(src: str, start: str, end: str) -> str:
    i = src.index(start)
    return src[i:src.index(end, i)]


def test_both_sheets_hold_the_keys_and_give_them_back():
    for name, src, opening, closing in (
            ("log", LOG, _between(LOG, "async function glOpen(", "const d = await glFetch(sport, player);"),
             _between(LOG, "function glClose()", "\n}\n")),
            ("charts", CHARTS, _between(CHARTS, 'ov.innerHTML = `<div class="cc" role="dialog"', "if (auto) probe("),
             _between(CHARTS, "  function close() {", "\n  }\n"))):
        assert 'if (!ov._let && typeof keysHold === "function") ov._let = keysHold(ov, x);' in opening, name
        assert "else if (x) x.focus({ preventScroll: true });" in opening, (name, "a page without the helper")
        assert "if (ov._let) { ov._let(); ov._let = null; }" in closing, name
        assert closing.index("ov._let()") < closing.index('ov.innerHTML = ""'), (name, "handed back before it empties")


def test_in_a_browser_the_keys_stay_in_each_sheet_and_come_back_to_its_button():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    runs = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#recommended", wait_until="load")
                page.wait_for_function("() => typeof keysHold === 'function' && document.querySelector('.shell')",
                                       timeout=20000)
                page.wait_for_timeout(600)
                # The two doors as a player's row draws them (app.js ccDoor and the Game log button).
                page.evaluate("""() => { const s = document.querySelector('.shell');
                  s.insertAdjacentHTML('afterbegin', '<button class="btn gl-open" id="log" type="button" data-gl="A. Player" data-lg="nfl">Game log</button>'
                    + '<button class="btn cc-open" id="charts" type="button" data-carry="A. Player" data-lg="nfl" data-kind="carries">Charts</button>'); }""")
                for door, ov in (("log", "gl-overlay"), ("charts", "cc-overlay")):
                    for way in ("now", "old"):
                        page.focus(f"#{door}")
                        page.keyboard.press("Enter")
                        page.wait_for_selector(f"#{ov}.open", timeout=15000)
                        page.wait_for_timeout(700)
                        if way == "old":
                            # CONTROL, the old sheet: nothing inert (the keys start on its close all the same)
                            page.evaluate("() => [...document.body.children].forEach((el) => { el.inert = false; })")
                        steps = []
                        for _ in range(8):
                            page.keyboard.press("Tab")
                            steps.append(page.evaluate("""(id) => { const a = document.activeElement;
                              return document.getElementById(id).contains(a) ? 'sheet'
                                : !a || a === document.body ? 'none' : 'page:' + (a.id || a.className); }""", ov))
                        page.keyboard.press("Escape")
                        page.wait_for_function(f"() => !document.getElementById('{ov}').classList.contains('open')",
                                               timeout=5000)
                        after = page.evaluate("""() => ({ inert: [...document.body.children].filter((el) => el.inert).length,
                          back: document.activeElement && document.activeElement.id })""")
                        runs[(door, way)] = {"steps": steps, "after": after}
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for door in ("log", "charts"):
        now, old = runs[(door, "now")], runs[(door, "old")]
        assert not [x for x in now["steps"] if x.startswith("page")], (door, "the keys reached the page", now)
        assert "sheet" in now["steps"], (door, now)
        assert now["after"] == {"inert": 0, "back": door}, (door, now)
        # the old sheet: past its last control the keys walked the page under it
        assert [x for x in old["steps"] if x.startswith("page")], (door, "the old sheet let the keys walk the page", old)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
