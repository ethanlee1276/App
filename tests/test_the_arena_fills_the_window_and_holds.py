"""The arena's full screen fills the window and holds through every redraw (9 December 2026).

The brief's taste pass asks how a Sim Game reads on a phone held sideways. Measured on a Sim Game (sweep data with a
sim the engine played off its own test fixture): at 844 x 390 the court stood 301 px tall under a 64 px top bar with
the score 220 px above it; at 667 x 375 the top bar and the tab bar left 245 px for a court 257 px tall, so it was
never seen whole. The arena's Full screen button is the reader's way to watch it big, and it did not work:

  * the arena is drawn again at every play on a Sim Game (js/simcourt.js paint) and at every poll on the live page
    (detail.js renderPbpPage), and an element that leaves the page takes the browser's full screen with it. On a
    Sim Game in Chromium full screen came at 3.84 s and went at 3.96 s;
  * an iPhone has no full screen for a page's element at all (only video), so there the button did nothing.

What holds (js/hoopscast.js and js/rinkcast.js `BIG`, css/hoopscast.css and css/rinkcast.css):
  * the press marks the arena's host, which is never drawn again, and the arena fills the window over the page: the
    whole floor or rink, as large as the window lets it stand above its views, the way out always on screen;
  * where the browser has full screen it is the whole document's, never drawn again either;
  * the same button, Escape, the browser's own way out or another page closes it, and the page scrolls again.

    python3 tests/test_the_arena_fills_the_window_and_holds.py        (the browser half with QB_BROWSER_TESTS=1)
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
READ = lambda *p: open(os.path.join(ROOT, "web", *p), encoding="utf-8").read()
HOOPS, RINK = READ("js", "hoopscast.js"), READ("js", "rinkcast.js")
HOOPS_CSS, RINK_CSS = READ("css", "hoopscast.css"), READ("css", "rinkcast.css")
KINDS = (("hc", HOOPS, HOOPS_CSS), ("rc", RINK, RINK_CSS))


def _press(src: str, k: str) -> str:
    i = src.index(f'if (t.hasAttribute("data-{k}-full"))')
    return src[i:src.index("return;\n      }", i)]


def test_the_press_marks_the_host_not_the_arena_it_draws_again():
    for k, src, _ in KINDS:
        press = _press(src, k)
        assert f'host.classList.add("{k}-big")' in press, (k, press)
        assert f'document.documentElement.classList.add("{k}-big-page")' in press, (k, press)
        assert "document.documentElement" in press and ".requestFullscreen()" in press, (k, press)
        # the arena is drawn again at every play and poll: its own full screen left with it
        assert not re.search(r"\bst\.requestFullscreen\b", press), (k, "the redrawn arena is not what goes full screen")
        assert f'querySelector(".{k}-stage")' not in press, k


def test_every_way_out_closes_it():
    for k, src, _ in KINDS:
        i = src.index("function bigOff()")
        off = src[i:src.index("\n  }\n", i)]
        assert f'classList.remove("{k}-big")' in off and f'classList.remove("{k}-big-page")' in off, (k, off)
        assert "exitFullscreen" in off, (k, off)
        tail = src[i:i + 1600]
        assert '"fullscreenchange"' in tail and '"Escape"' in tail and '"hashchange"' in tail, k


def test_the_button_says_whether_it_is_on():
    for k, src, _ in KINDS:
        assert f'data-{k}-full aria-label="Full screen" aria-pressed="${{BIG}}"' in src, k


def test_the_arena_fills_the_window_over_the_page():
    for k, _, css in KINDS:
        rule = re.search(rf"\.{k}-big \.{k}-stage \{{([^}}]*)\}}", css)
        assert rule, k
        body = rule.group(1)
        for want in ("position: fixed", "inset: 0", "max-width: none", "overflow: auto", "transform: none"):
            assert want in body, (k, want)
        assert f".{k}-big-page {{ overflow: hidden; }}" in css, k
        # the old rules waited on an element the page draws again
        assert f".{k}-stage:fullscreen" not in css, k


def _answer(body: dict):
    """A route that answers with ``body`` (a handler of one argument: Playwright hands a second one the request)."""
    text = json.dumps(body)
    return lambda route: route.fulfill(status=200, content_type="application/json", body=text)


def _launch(pw):
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    return pw.chromium.launch(**kw)


READ_JS = """(k) => { const st = document.querySelector('.' + k + '-stage');
  const r = st.getBoundingClientRect(), art = st.querySelector('.' + k + '-art').getBoundingClientRect();
  const b = st.querySelector('.' + k + '-full'), br = b.getBoundingClientRect();
  const top = document.elementFromPoint(br.left + br.width / 2, br.top + br.height / 2);
  return { big: !!document.querySelector('.' + k + '-big'), pressed: b.getAttribute('aria-pressed'),
    stage: [r.left, r.top, r.width, r.height].map(Math.round), vw: innerWidth, vh: innerHeight,
    fixed: getComputedStyle(st).position === 'fixed',
    art: [art.left, art.top, art.right, art.bottom].map(Math.round), artH: Math.round(art.height),
    btnIn: br.top >= 0 && br.bottom <= innerHeight && br.left >= 0 && br.right <= innerWidth, btnOnTop: b.contains(top),
    fs: document.fullscreenElement ? document.fullscreenElement.tagName : null,
    scroll: getComputedStyle(document.documentElement).overflowY }; }"""


def test_in_a_browser_the_arena_fills_the_window_and_holds_through_a_redraw():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    import test_the_nba_live_page as TB
    import test_the_nhl_live_page as TH
    games = (("nba", "401810010", "hc", TB._deep()), ("nhl", "401802123", "rc", TH._deep()))
    # a phone on its side as an iPhone has it (no full screen for a page's element), and a desktop that has one
    shapes = ((844, 390, True), (667, 375, True), (1280, 800, False))
    srv, port = rendercheck._serve()
    got, control = [], []
    try:
        with sync_playwright() as pw:
            browser = _launch(pw)
            try:
                for league, ev, k, doc in games:
                    for w, h, phone in shapes:
                        ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone,
                                                  service_workers="block")
                        page = ctx.new_page()
                        errors = []
                        page.on("pageerror", lambda e: errors.append(str(e)))
                        page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}"
                                             + ("delete Element.prototype.requestFullscreen;" if phone else ""))
                        page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                        strip = {"games": [{"event_id": ev, "home": doc["home"], "away": doc["away"], "live": doc["live"]}]}
                        page.route(f"**/data/pbp/{league}_{ev}.json*", _answer(doc))
                        page.route(f"**/data/live_{league}.json*", _answer(strip))
                        page.goto(f"http://127.0.0.1:{port}/index.html#pbp/{league}/{ev}", wait_until="load")
                        page.wait_for_selector(f".{k}-stage .{k}-full", state="visible", timeout=15000)
                        page.wait_for_timeout(400)
                        before = page.evaluate(READ_JS, k)
                        page.click(f".{k}-stage .{k}-full")
                        page.wait_for_timeout(300)
                        on = page.evaluate(READ_JS, k)
                        page.evaluate("renderPbpPage()")           # the live poll's redraw: a new arena
                        page.wait_for_timeout(300)
                        redrawn = page.evaluate(READ_JS, k)
                        page.click(f".{k}-stage .{k}-full")
                        page.wait_for_timeout(300)
                        off = page.evaluate(READ_JS, k)
                        page.click(f".{k}-stage .{k}-full")
                        page.wait_for_timeout(200)
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(300)
                        esc = page.evaluate(READ_JS, k)
                        got.append({"league": league, "k": k, "w": w, "h": h, "phone": phone, "before": before, "on": on,
                                    "redrawn": redrawn, "off": off, "esc": esc, "errors": errors})
                        if not phone:
                            # CONTROL, the old way: the arena itself full screen, then the poll's redraw
                            page.evaluate("""(k) => { const b = document.createElement('button'); b.id = 'old-way';
                              b.textContent = 'old'; b.style.cssText = 'position:fixed;left:0;top:0;z-index:99;width:60px;height:40px';
                              b.onclick = () => document.querySelector('.' + k + '-stage').requestFullscreen().catch(() => {});
                              document.body.appendChild(b); }""", k)
                            page.click("#old-way")
                            page.wait_for_timeout(300)
                            held = page.evaluate("() => document.fullscreenElement ? document.fullscreenElement.className : null")
                            page.evaluate("renderPbpPage()")
                            page.wait_for_timeout(300)
                            after = page.evaluate("() => document.fullscreenElement ? document.fullscreenElement.className : null")
                            control.append({"league": league, "held": held, "after": after})
                        ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert len(got) == 6, got
    for g in got:
        on, redrawn, off, esc, before = g["on"], g["redrawn"], g["off"], g["esc"], g["before"]
        where = (g["league"], g["w"], g["h"])
        assert not before["big"] and not before["fixed"] and before["pressed"] == "false", (where, before)
        for state in (on, redrawn):
            assert state["big"] and state["fixed"] and state["pressed"] == "true", (where, state)
            assert state["stage"] == [0, 0, g["w"], g["h"]], ("the arena fills the window", where, state)
            a = state["art"]
            assert a[0] >= 0 and a[1] >= 0 and a[2] <= g["w"] and a[3] <= g["h"], ("the whole picture on screen", where, state)
            # as large as the window lets it stand above its views: the window's width, or its height less the views
            room = g["h"] - {"hc": 64, "rc": 72}[g["k"]]
            assert abs((a[2] - a[0]) - g["w"]) <= 2 or abs(state["artH"] - room) <= 2, ("as large as the window allows", where, state)
            assert state["btnIn"] and state["btnOnTop"], ("the way out is on screen and on top", where, state)
            assert state["scroll"] == "hidden", where
            assert state["fs"] == (None if g["phone"] else "HTML"), ("the document's full screen, where there is one", where, state)
        for state in (off, esc):
            assert not state["big"] and not state["fixed"] and state["pressed"] == "false", (where, state)
            assert state["scroll"] == before["scroll"] and state["fs"] is None, (where, state)
        assert not g["errors"], (where, g["errors"])
    # the old way held full screen until the redraw and lost it there: what this file fixes
    assert len(control) == 2, control
    for c in control:
        assert c["held"] and c["held"].split()[-1] != "" and c["after"] is None, c


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
