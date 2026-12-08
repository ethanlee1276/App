"""The pinned tab rows wear the page, not a black slab (8 December 2026).

Ethan, with the Picks switch (Most Likely, Report Picks, Best Parlays, Over/Under) and the Report Picks tabs (Today's
picks, Record, How our reports did) circled on two screenshots: "this black solid bar is really ugly so fix that as
well". The rows that hold under the top bar (styles.css "THE TABS HOLD STILL") stood on the bar's near-black wherever
they were, at rest too: a black band across a page lit by the club's colours, under a bar that wears them.

Now a row has no ground of its own where it stands in the page; pinned under the bar with the page moving beneath it
(app.js pinRows sets .pinned), it takes the bar's own ground: the bar's colour, or, under a club's wash, the same
picture the bar and the page wear, cut where the row stands, so the bar simply runs on. No blur (the top bar's rule).

Run directly: `python3 tests/test_the_pinned_rows_wear_the_page.py` (QB_BROWSER_TESTS=1 for the browser checks).
"""
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _block():
    i = CSS.index("/* THE PINNED ROWS WEAR THE PAGE (8 December 2026).")
    j = CSS.index("/* Drawn from the screen's left edge, so the picture is cut from there. */", i)
    end = CSS.find("\n\n", j)
    return CSS[i:end if end > 0 else len(CSS)]


def test_a_row_has_no_ground_at_rest_and_the_bars_own_once_pinned():
    head = CSS[CSS.index("/* THE TABS HOLD STILL (7 December 2026)."):]
    at = head.index(".picks-switch, .subnav-wrap {")
    rule = head[at:head.index("}", at)]
    assert "background" not in rule and "border-image" not in rule, "no ground where the row stands in the page"
    assert "--pin-l: 0px; --pin-r: 0px;" in rule, "the offsets the script writes, defined (tests/test_design_tells.py)"
    block = _block()
    # Pinned, one layer behind the tabs wearing what the bar wears: its colour, the Duo's glass, the iPhone app's
    # ground, or the club's picture cut where the row stands; to both edges of the screen where the bar reaches them.
    assert ".picks-switch.pinned::before, .subnav-wrap.pinned::before {\n  content: \"\"; position: absolute; " \
           "z-index: -1; inset: 0; pointer-events: none;\n  background: var(--topbar-bg);\n}" in block
    assert "left: calc(-1 * var(--pin-l, 0px)); right: calc(-1 * var(--pin-r, 0px));" in block
    duo_pane = ".picks-switch.pinned::before, .subnav-wrap.pinned::before { background: var(--glass-tint-strong); }"
    assert duo_pane in block
    assert "html.ios-home :is(.picks-switch, .subnav-wrap).pinned::before { background: var(--bg); }" in block
    assert "background: var(--tw-shade), var(--tw-wash), var(--bg);" in block
    assert "background-position: calc(-1 * var(--pin-l, 0px)) calc(-1 * var(--topbar-h));" in block
    assert "background-position: 0 calc(-1 * var(--topbar-h));" in block
    assert "border-image" not in block and "backdrop-filter" not in block.split("*/", 1)[1], "no blur, one layer"
    # The Duo's glass for the bar is the same media the pinned row's pane answers to.
    duo = CSS[CSS.index("/* The open Duo, by finger and shape: the whole set. */"):]
    assert duo.split("{", 1)[0].split("*/", 1)[1].strip() in block


def test_the_page_says_when_a_row_is_pinned_and_moves_nothing():
    i = APP.index("function pinRows() {")
    fn = APP[i:APP.index("\n}\n", i)]
    assert "const on = !!r && moved && r.top <= under + 1;" in fn
    assert "el.classList.toggle(\"pinned\", on)" in fn and "style.top" not in fn and "transform" not in fn
    init = APP[APP.index("function initPinRows() {"):]
    init = init[:init.index("\n}\n")]
    assert 'addEventListener("scroll", pinRowsSoon, { passive: true });' in init
    assert "new MutationObserver(pinRowsSoon).observe(main, { childList: true, subtree: true });" in init
    assert "initHeaderTuck();\ninitPinRows();" in APP


def _diff(a, b):
    return max(abs(x - y) for x, y in zip(a[:3], b[:3]))


def test_in_a_browser_the_rows_wear_the_page_on_a_phone_and_a_wide_screen():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from PIL import Image
    from playwright.sync_api import sync_playwright
    import rendercheck
    from test_every_page_opens_clean import _board
    body = json.dumps(_board())
    wash = """() => { const r = document.documentElement; r.classList.add('team-wash');
      for (const [k, v] of [['--tw-1', '#0b2a5b'], ['--tw-2', '#6b5310'], ['--tw-1-paper', '#0b2a5b'],
                            ['--tw-2-paper', '#6b5310']]) r.style.setProperty(k, v); }"""
    probe = """() => { const t = document.querySelector('#view-likely .picks-switch');
      const bar = document.querySelector('.topbar');
      const r = t.getBoundingClientRect(), b = bar.getBoundingClientRect(), g = getComputedStyle(t, '::before');
      return {pinned: t.classList.contains('pinned'), top: r.top, left: r.left, barBottom: b.bottom,
              bg: getComputedStyle(t).backgroundColor, ground: g.content === 'none' ? '' : g.backgroundColor,
              barBg: getComputedStyle(bar).backgroundColor, border: getComputedStyle(t).borderImageSource}; }"""
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for size, vp in (("phone", {"width": 390, "height": 844}), ("wide", {"width": 900, "height": 1100})):
                    ctx = browser.new_context(viewport=vp, is_mobile=size == "phone", has_touch=True,
                                              service_workers="block")
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                         "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                        page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#likely", wait_until="load")
                    page.wait_for_function("() => typeof pinRows === 'function'", timeout=20000)
                    page.wait_for_timeout(1200)
                    page.evaluate(wash)
                    page.wait_for_timeout(300)

                    def shot():
                        return Image.open(io.BytesIO(page.screenshot())).convert("RGB")
                    rest = page.evaluate(probe)
                    img = shot()
                    x, y = int(rest["left"]) + 3, int(rest["top"]) + 2
                    rest["inside"], rest["above"] = img.getpixel((x, y)), img.getpixel((x, int(rest["top"]) - 6))
                    page.evaluate("window.scrollTo(0, 700)")
                    page.wait_for_timeout(400)
                    pinned = page.evaluate(probe)
                    img = shot()
                    under = int(pinned["barBottom"])
                    xs = [int(pinned["left"]) + 3] + ([3, vp["width"] - 4] if size == "phone" else [])
                    pinned["seam"] = [(img.getpixel((x, under - 3)), img.getpixel((x, under + 2))) for x in xs]
                    # Without a club's wash the pinned row wears the bar's own colour.
                    page.evaluate("() => document.documentElement.classList.remove('team-wash')")
                    page.wait_for_timeout(200)
                    plain = page.evaluate(probe)
                    got[size] = {"rest": rest, "pinned": pinned, "plain": plain, "errors": errors}
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for size, g in got.items():
        rest, pinned, plain = g["rest"], g["pinned"], g["plain"]
        assert not rest["pinned"] and rest["bg"] == "rgba(0, 0, 0, 0)" and rest["border"] == "none", (size, rest)
        assert _diff(rest["inside"], rest["above"]) <= 8, f"{size}: at rest the row is the page behind it: {rest}"
        assert pinned["pinned"] and abs(pinned["top"] - pinned["barBottom"]) <= 1, (size, pinned)
        for bar_px, row_px in pinned["seam"]:
            assert _diff(bar_px, row_px) <= 10, f"{size}: pinned, the bar runs on into the row: {pinned['seam']}"
        assert plain["pinned"] and plain["ground"] == plain["barBg"], f"{size}: the bar's own ground: {plain}"
        assert not rest["ground"], f"{size}: no layer at rest: {rest}"
        assert not g["errors"], g["errors"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
