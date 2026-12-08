"""The header holds still, and each page's tabs hold still under it (7 December 2026).

Ethan: "scrolling up and down on certain pages looks very glitchy. It'll kind of glitch up and down when you scroll.
And also, a lot of the tabs and menus will scroll with the page, and that is not correct either."

From 2026-08 the phone header followed the finger: offset by every pixel scrolled since the last change of direction,
clamped to its own height, written from the page's scroll events. On a phone those arrive behind the compositor's own
scroll (most of all in momentum), so the bar trailed the page, bobbed in and out on every small reversal and sat half
cut off wherever the finger stopped; and the page's own tab rows simply scrolled away. The bar was built that way for
a header four rows and a quarter of the screen tall; it is one 64px row now. What is held here:

  * the header stays where the stylesheet puts it (sticky at the top): its boot writes no offset and listens to no
    scroll, and only clears an inline offset an older page left (showHeader);
  * nothing animates the bar, and an open menu still beats any inline offset (the CSS backstop stays);
  * every page's tab row holds under the bar while the page scrolls: the Picks pages' switch and every sub-tab row
    (a game page's section chips stay in the page, as Ethan asked on 2026-09-23); sticky, on the bar's own ground,
    reaching the screen's edges on a phone;
  * in a browser (QB_BROWSER_TESTS=1), on a phone: scrolled down and back, the bar never moves and the Picks switch
    sits flush under it.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _tuck_fn():
    app = _read("web", "js", "app.js")
    start = app.index("function initHeaderTuck()")
    return app[start:app.index("\n}\n", start)]


def test_the_header_is_never_moved_by_the_scroll():
    fn = _tuck_fn()
    assert 'addEventListener("scroll"' not in fn, "the bar no longer follows the finger"
    assert "translateY(" not in fn and "style.transform = `" not in fn
    assert "showHeader();" in fn, "an offset an older page left is cleared"
    # nor is it measured: a boot that reads geometry lays out a page still being built
    for read in ("offsetHeight", "getBoundingClientRect", "scrollY"):
        assert read not in fn, read
    app = _read("web", "js", "app.js")
    assert "initHeaderTuck();" in app, "defined and called at boot"
    i = app.index("function showHeader()")
    assert 'if (bar) bar.style.transform = "";' in app[i:i + 200]


def test_the_bar_is_sticky_at_the_top():
    css = _read("web", "css", "styles.css")
    m = re.search(r"\n\.topbar \{([^}]*)\}", css)
    assert m and "position: sticky; top: 0;" in m.group(1), "the bar holds by the stylesheet alone"


def test_nothing_animates_the_bar():
    css = _read("web", "css", "styles.css")
    for m in re.finditer(r"\.topbar[^{]*\{([^}]*)\}", css):
        assert "transition" not in m.group(1), "the bar must not glide"


def test_an_open_menu_is_never_hidden():
    # The menu panel lives inside the header: the CSS backstop beats any inline offset an older page left, and the
    # toggle clears it before opening.
    css = _read("web", "css", "styles.css")
    assert re.search(r"body\.menu-open \.topbar \{[^}]*transform:\s*none\s*!important", css)
    app = _read("web", "js", "app.js")
    assert re.search(r"if \(open\) \{\s*showHeader\(\);", app)


def test_every_pages_tabs_hold_under_the_bar():
    css = _read("web", "css", "styles.css")
    i = css.index("/* THE TABS HOLD STILL (7 December 2026).")
    block = css[i:]
    assert ".picks-switch, .subnav-wrap {\n  position: sticky; top: var(--topbar-h); z-index: 30;\n" in block
    # a ground only once pinned under the bar, the bar's own (8 December 2026: the black slab at rest;
    # tests/test_the_pinned_rows_wear_the_page.py)
    assert ".picks-switch.pinned::before, .subnav-wrap.pinned::before {" in block
    # a game page's section chips stay in the page: pinned, they rode down over every card (Ethan, 2026-09-23)
    assert ".gp-jump" not in block.split("*/", 1)[1].split("@media")[0]
    # under the bar (40) and the phone's tab bar (56), over the page's own sticky headings (2)
    assert "z-index: 40" in css[css.index("\n.topbar {"):css.index("\n.topbar {") + 200]
    # on a phone the ground reaches the screen's edges without taking room (one layer drawn past both sides of the
    # row, out of the flow; a hand-mixed shadow is outside the design's tokens, tests/test_design_tells.py)
    assert "left: calc(-1 * var(--pin-l, 0px)); right: calc(-1 * var(--pin-r, 0px));" in block
    assert "100vmax var(--topbar-bg)" not in block
    # the rows themselves: the Picks switch, the sub-tab rows (the Sim Games' among them)
    assert '<nav class="picks-switch"' in _read("web", "index.html")
    assert 'class="subnav-wrap sgl-tabs"' in _read("web", "js", "simgame.js")


def test_in_a_browser_the_bar_and_the_tabs_hold_still_on_a_phone():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    from test_every_page_opens_clean import _board
    body = json.dumps(_board())
    srv, port = rendercheck._serve()
    seen = []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#likely", wait_until="load")
                page.wait_for_timeout(1500)
                for y in (200, 400, 600, 560, 520, 600):
                    page.evaluate(f"window.scrollTo(0, {y})")
                    page.wait_for_timeout(150)
                    seen.append(page.evaluate("""() => {
                      const bar = document.querySelector('.topbar'), tabs = document.querySelector('#view-likely .picks-switch');
                      const b = bar.getBoundingClientRect(), t = tabs.getBoundingClientRect();
                      return {y: scrollY, barTop: Math.round(b.top), barBottom: Math.round(b.bottom),
                              offset: bar.style.transform || '', tabsTop: Math.round(t.top)}; }"""))
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for s in seen:
        assert s["barTop"] == 0 and s["offset"] == "", s
    stuck = [s for s in seen if s["y"] >= 400]
    assert stuck and all(s["tabsTop"] == s["barBottom"] for s in stuck), seen


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
