"""A player's Fantasy card takes the keyboard, and gives it back (30 December 2026, the access audit).

A name on the Fantasy page opens his card with Enter, but nothing moved into it: the keys stayed on the name, Tab walked
on through the page under the card and never reached it, and a screen reader said nothing had opened. It goes through
keysHold now, like Bet it, a player's peek and the More sheet: all beside it inert, the keys on its close button, also
after the full page of the player has been drawn over the first card (that takes the button away), and back on the name
when it closes.

    python3 tests/test_the_fantasy_card_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start)]


def test_the_card_takes_the_keys_and_gives_them_back():
    opening, closing = _fn("openFfDossier"), _fn("closeFfDossier")
    assert 'role="dialog" aria-modal="true"' in opening
    assert "if (!_ffdLet) _ffdLet = keysHold(ov);" in opening, "once an opening"
    assert opening.index("keysHold(ov)") > opening.index('ov.classList.add("open")'), "held once the card is up"
    full = opening.index("ffProfileHTML(p, info, bio)")
    assert opening.index("keys();", full) > full, "and put back in it after the full page is drawn"
    assert "if (_ffdLet) { _ffdLet(); _ffdLet = null; }" in closing
    assert closing.index("_ffdLet();") < closing.index('ov.classList.remove("open")'), "given back before it hides"


def test_in_a_browser_the_keys_go_into_the_card_and_come_back():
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
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#recommended", wait_until="load")
                page.wait_for_function("() => typeof openFfDossier === 'function' && document.querySelector('.shell')",
                                       timeout=20000)
                page.wait_for_timeout(600)
                # A name as the Fantasy page draws it, and the full page of him arriving half a second after the card.
                page.evaluate("""() => { const s = document.createElement('span'); s.id = 'who'; s.textContent = 'A. Player';
                  s.setAttribute('data-dossier', 'A. Player'); s.tabIndex = 0; s.setAttribute('role', 'button');
                  document.querySelector('.shell').prepend(s);
                  window.loadRosters = async () => ({});
                  window.ffFetchProfile = () => new Promise((ok) => setTimeout(() => ok({}), 500));
                  window.ffProfileHTML = () => '<button class="btn ghost ffd-close" id="second">x</button><a href="#a">more</a>'; }""")
                where = """() => { const a = document.activeElement, ov = document.getElementById('ffd-overlay');
                  return ov && ov.contains(a) ? 'card:' + (a.id || a.className) : !a || a === document.body ? 'none' : 'page'; }"""
                page.focus("#who")
                page.keyboard.press("Enter")
                page.wait_for_selector("#ffd-overlay.open", timeout=5000)
                first = page.evaluate(where)
                page.wait_for_selector("#second", timeout=5000)
                page.wait_for_timeout(50)
                drawn = page.evaluate(where)
                steps = []
                for _ in range(5):
                    page.keyboard.press("Tab")
                    steps.append(page.evaluate(where))
                inert = page.evaluate("() => document.querySelector('.shell').inert")
                page.keyboard.press("Escape")
                page.wait_for_function("() => !document.getElementById('ffd-overlay').classList.contains('open')", timeout=5000)
                after = page.evaluate("""() => [[...document.body.children].filter((el) => el.inert).length,
                  document.activeElement && document.activeElement.id]""")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert first.startswith("card:") and "ffd-close" in first, ("the keys stayed on the page", first)
    assert drawn == "card:second", ("the drawing took the button and left the keys on nothing", drawn)
    assert "page" not in steps and [s for s in steps if s.startswith("card:")], ("Tab walked the page under the card", steps)
    assert inert is True
    assert after == [0, "who"], ("the page and its keys were not given back", after)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
