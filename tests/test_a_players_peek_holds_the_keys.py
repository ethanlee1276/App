"""A player's peek holds the keys; the page under it is out of reach (9 December 2026).

A name on a board opens the player's peek (`data-peek`, a button to the keys: tabindex 0, Enter). The peek calls
itself a modal dialog, but nothing held the keys to it: they stayed on the name and Tab walked on through the page
under its scrim, the fault the More sheet and Bet it had the same morning. All three now go through one helper,
keysHold (js/app.js): everything beside the sheet inert, the keys started in it, and given back on closing to where
they were, also when a redraw of the sheet had left them on nothing (the peek draws itself again once its player
loads).

    python3 tests/test_a_players_peek_holds_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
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


def test_the_peek_takes_the_keys_and_gives_them_back():
    opening, closing = _fn("openPeek"), _fn("closePeek")
    assert 'if (!_pkLet) _pkLet = keysHold(ov, ov.querySelector(".pk-close"));' in opening, "once an opening"
    assert opening.index("keysHold(") > opening.index('ov.classList.add("open")'), "held once the peek is up"
    assert "if (_pkLet) { _pkLet(); _pkLet = null; }" in closing
    assert closing.index("_pkLet();") < closing.index('ov.classList.remove("open")'), "given back before it hides"
    assert "let _pkLet = null;" in APP
    # the five sheets share the one helper (the first visit's tour, 9 December 2026, is the fourth; a player's Fantasy
    # card, 30 December, the fifth: tests/test_the_fantasy_card_holds_the_keys.py)
    assert APP.count("keysHold(") == 6, "the helper and its five sheets"


def test_in_a_browser_the_keys_stay_in_the_peek_and_come_back_when_it_closes():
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
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof openPeek === 'function' && document.querySelector('.shell')",
                                       timeout=20000)
                page.wait_for_timeout(600)
                # A name as a board draws it (app.js peekAttrs), with the reader's keys on it.
                page.evaluate("""() => { const s = document.createElement('span'); s.id = 'who'; s.textContent = 'A. Player';
                  s.setAttribute('data-peek', 'A. Player'); s.tabIndex = 0; s.setAttribute('role', 'button');
                  document.querySelector('.shell').prepend(s); }""")
                for way in ("now", "old"):
                    page.focus("#who")
                    page.keyboard.press("Enter")
                    page.wait_for_selector("#pk-overlay.open", timeout=5000)
                    page.wait_for_timeout(700)                  # the peek draws itself again once its player loads
                    if way == "old":
                        # CONTROL, the old peek: nothing inert, the keys left on the name
                        page.evaluate("""() => { [...document.body.children].forEach((el) => { el.inert = false; });
                          document.getElementById('who').focus(); }""")
                    steps = []
                    for _ in range(6):
                        page.keyboard.press("Tab")
                        steps.append(page.evaluate("""() => { const a = document.activeElement;
                          return document.getElementById('pk-overlay').contains(a) ? 'peek'
                            : !a || a === document.body ? 'none' : 'page:' + (a.id || a.className); }"""))
                    state = page.evaluate("""() => ({ shellInert: document.querySelector('.shell').inert,
                      peekInert: document.getElementById('pk-overlay').inert })""")
                    page.keyboard.press("Escape")
                    page.wait_for_function("() => !document.getElementById('pk-overlay').classList.contains('open')",
                                           timeout=5000)
                    after = page.evaluate("""() => ({ inert: [...document.body.children].filter((el) => el.inert).length,
                      back: document.activeElement && document.activeElement.id })""")
                    runs[way] = {"steps": steps, "state": state, "after": after}
            finally:
                browser.close()
    finally:
        srv.shutdown()
    now, old = runs["now"], runs["old"]
    assert not [x for x in now["steps"] if x.startswith("page")], ("the keys reached the page under the peek", now)
    assert "peek" in now["steps"], now
    assert now["state"] == {"shellInert": True, "peekInert": False}, now
    assert now["after"] == {"inert": 0, "back": "who"}, now
    # the old peek: the keys walked the page under it, so the check above can fail
    assert [x for x in old["steps"] if x.startswith("page")], ("the old peek let the keys walk the page", old)
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
