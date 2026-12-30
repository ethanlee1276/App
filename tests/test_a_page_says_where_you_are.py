"""A page says where you are (30 December 2026, the access audit).

For somebody who hears the site or walks it with the keys, a link in the menu changed the page without a word: the keys
stayed in the menu (up to forty presses from what had just opened), after a Back they stood on nothing, every page was
called "Qellys Book · multi-sport betting model", and Home, Parlays, Live and Fantasy had no heading at all. js/motion.js
hearPage makes the titles headings, names the page in its tab, takes the keys to its title, back to the link that was left
when the way back is taken, and to the same button again when a live refresh drew it anew; the first Tab skips the menu.
Somebody typing keeps the keys. Nothing is drawn differently.
The search drew what it found without a word, and from the bar's box it was some forty presses of Tab away: the first thing
found is said once the typing stops, and Enter goes to it.

    python3 tests/test_a_page_says_where_you_are.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WEB = ROOT / "web"
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")
MOTION = (WEB / "js" / "motion.js").read_text(encoding="utf-8")
DETAIL = (WEB / "js" / "detail.js").read_text(encoding="utf-8")


def test_every_page_drawn_is_named_after_its_title_is_marked():
    body = APP[APP.index("function markPageTitles("):]
    body = body[:body.index("\n}\n")]
    hook = 'if (typeof hearPage === "function") hearPage(view);'
    assert hook in body, "no page is given its headings or its name"
    assert body.index(hook) > body.index('first.classList.add("page-title")'), "named before its title is known"
    assert "function hearPage(view) {" in MOTION and MOTION.rstrip().endswith("whStart();")


def test_a_game_is_named_by_its_two_teams():
    head = DETAIL[DETAIL.index('<div class="gp-teams"'):]
    head = head[:head.index(">")]
    assert 'role="heading" aria-level="1"' in head and "data-page-name=" in head, "a report's page is called after its report"
    board = DETAIL[DETAIL.index("function pbpBoardHTML("):]
    board = board[:board.index("\n}\n")]
    assert '<h1 class="gp-sr">${escapeHtml(`${named("away")} at ${named("home")}`)}</h1>' in board, "the live page has no name"


def test_in_a_browser_the_keys_go_with_the_page():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    got = {}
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
                page.wait_for_function("() => typeof mvStart === 'function' && typeof markPageTitles === 'function'", timeout=20000)
                page.wait_for_timeout(700)
                at = """() => { const a = document.activeElement, v = document.querySelector('.view.active');
                  return { on: !a || a === document.body ? 'nothing' : v.contains(a) ? 'page' : 'menu', id: a && a.id,
                    head: a && (/^H1$|^H2$/.test(a.tagName) || a.getAttribute('role') === 'heading'),
                    words: a && a.textContent.trim().slice(0, 12), view: v.id, title: document.title,
                    level1: v.querySelectorAll('h1, [role="heading"][aria-level="1"]').length,
                    ring: a && getComputedStyle(a).outlineStyle, y: Math.round(scrollY) }; }"""

                def when(ready, secs=12):              # what the page says once it is so, or what it says after `secs`
                    for _ in range(secs * 10):
                        now = page.evaluate(at)
                        if ready(now):
                            break
                        page.wait_for_timeout(100)
                    return now
                got["front"] = page.evaluate(at)
                # The first Tab, and what it does.
                page.keyboard.press("Tab")
                got["tab1"] = page.evaluate(at)
                got["tab1"]["seen"] = page.evaluate("() => getComputedStyle(document.activeElement).opacity")
                page.keyboard.press("Enter")
                got["skipped"] = page.evaluate(at)
                # A page chosen in the menu, by the keys.
                go = "(v) => { [...document.querySelectorAll(`.sidebar [data-view=\"${v}\"]`)].find((e) => e.getClientRects().length).focus(); }"
                page.evaluate(go, "bestparlays")
                page.keyboard.press("Enter")
                got["parlays"] = when(lambda r: r["view"] == "view-bestparlays" and r["on"] == "page" and r["title"].startswith("Parlays"))
                # A link on the page, and the way back.
                page.evaluate("""() => { const v = document.getElementById('view-bestparlays'), a = document.createElement('a');
                  a.href = '#potd'; a.id = 'mine'; a.textContent = 'the pick'; v.append(a); a.focus(); }""")
                page.keyboard.press("Enter")
                got["potd"] = when(lambda r: r["view"] == "view-potd" and r["on"] == "page" and r["title"].startswith("Pick"))
                page.go_back()
                got["back"] = when(lambda r: r["view"] == "view-bestparlays" and r["id"] == "mine" and r["title"].startswith("Parlays"))
                # A refresh draws what the keys stand on anew.
                page.evaluate("""() => { const v = document.getElementById('view-bestparlays'), d = document.createElement('div');
                  d.id = 'live'; d.innerHTML = '<button class="zz">one</button><button class="zz">two</button>'; v.append(d);
                  d.children[1].focus(); window.zzWas = d.children[1]; }""")
                page.keyboard.press("Shift")
                page.evaluate("() => { const d = document.getElementById('live'); d.innerHTML = d.innerHTML; }")
                got["redrawn"] = when(lambda r: r["words"] == "two")
                got["redrawn"]["new"] = page.evaluate("() => document.activeElement !== window.zzWas")
                # The search: what it finds is said, and Enter goes to it.
                page.evaluate("() => { document.activeElement.blur(); }")
                page.keyboard.press("/")
                page.keyboard.type("rams", delay=30)
                said = "() => { const e = document.querySelector('body > .hp-said'); return [e.textContent, e.getAttribute('role'), e.offsetWidth]; }"
                page.wait_for_function("() => document.querySelector('body > .hp-said').textContent.includes('Rams')", timeout=20000)
                got["search"] = {**page.evaluate(at), "said": page.evaluate(said)}
                page.keyboard.press("Enter")
                got["hit"] = page.evaluate(at)
                # Somebody typing keeps the keys.
                page.evaluate("""() => { const i = document.createElement('input'); i.id = 'typing';
                  document.querySelector('.shell').prepend(i); i.focus(); location.hash = '#potd'; }""")
                page.wait_for_timeout(2200)
                got["typing"] = page.evaluate(at)
                # A box drawn again takes the keys back on a computer. On a phone that raised the keyboard over the answer
                # just asked for (30 December 2026: Ask, and the sign-up's search for a player).
                for name, kw in (("computer", {}), ("phone", {"is_mobile": True, "has_touch": True})):
                    page = browser.new_context(viewport={"width": 390, "height": 780}, **kw).new_page()
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                         "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#bestparlays", wait_until="load")
                    page.wait_for_function("() => typeof markPageTitles === 'function'", timeout=20000)
                    box, button = '<textarea class="zz"></textarea>', '<button class="zz">one</button>'

                    def again(thing, waits):
                        page.evaluate("""(h) => { const v = document.getElementById('view-bestparlays'), d = document.createElement('div');
                          (document.getElementById('live') || d).remove(); d.id = 'live'; d.innerHTML = h; v.append(d); d.firstChild.focus(); }""", thing)
                        page.keyboard.press("Shift")
                        page.evaluate("() => { const d = document.getElementById('live'); d.innerHTML = d.innerHTML; }")
                        for _ in range(waits):                        # until the keys are back, or as long as they may take
                            page.wait_for_timeout(100)
                            if page.evaluate("() => document.activeElement !== document.body"):
                                break
                        return page.evaluate("() => document.activeElement.tagName")
                    # The button first, until it is found again: on a busy machine the page is still arriving (a full run, 10:29Z).
                    seen = [next((t for t in (again(button, 10) for _ in range(12)) if t == "BUTTON"), "never")]
                    seen += [again(box, 40 if name == "computer" else 15), again(button, 40)]
                    got[name] = seen
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["front"]["on"] == "nothing" and got["front"]["title"].startswith("Qellys Book"), ("the first page is read from its top", got["front"])
    assert got["front"]["level1"] == 1, ("the front page has no name of its own", got["front"])
    assert got["tab1"]["words"].startswith("Skip to") and got["tab1"]["seen"] == "1", ("the first Tab does not skip the menu", got["tab1"])
    assert got["skipped"]["on"] == "page" and got["skipped"]["head"], got["skipped"]
    r = got["parlays"]
    assert r["view"] == "view-bestparlays" and r["on"] == "page" and r["head"], ("the keys stayed in the menu", r)
    assert r["title"] == "Parlays · Qellys Book" and r["level1"] == 1 and r["ring"] == "none", r
    assert got["potd"]["title"].startswith("Pick of the Day") and got["potd"]["on"] == "page", got["potd"]
    assert got["back"]["id"] == "mine" and got["back"]["title"].startswith("Parlays"), ("back, and on nothing", got["back"])
    assert got["redrawn"]["words"] == "two" and got["redrawn"]["new"], ("a refresh threw the keys off the page", got["redrawn"])
    assert got["search"]["id"] == "nav-search-input" and got["search"]["view"] == "view-players", got["search"]
    words, role, wide = got["search"]["said"]
    assert words.startswith("First found: ") and "Rams" in words and role == "status" and wide <= 1, ("the search is silent", got["search"])
    assert got["hit"]["on"] == "page" and got["hit"]["id"] != "player-search", ("Enter in the search goes nowhere", got["hit"])
    assert got["typing"]["id"] == "typing" and got["typing"]["view"] == "view-potd", ("taken from somebody typing", got["typing"])
    assert got["computer"] == ["BUTTON", "TEXTAREA", "BUTTON"] and got["phone"] == ["BUTTON", "BODY", "BUTTON"], (got["computer"], got["phone"])
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
