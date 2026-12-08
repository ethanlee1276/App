"""The pinned tab rows wear the page, not a black slab (8 December 2026).

Ethan, with the Picks switch (Most Likely, Report Picks, Best Parlays, Over/Under) and the Report Picks tabs (Today's
picks, Record, How our reports did) circled on two screenshots: "this black solid bar is really ugly so fix that as
well". The rows that hold under the top bar (styles.css "THE TABS HOLD STILL") stood on the bar's near-black wherever
they were, at rest too: a black band across a page lit by the club's colours, under a bar that wears them.

Now a row has no ground of its own where it stands in the page; pinned under the bar with the page moving beneath it
(app.js pinRows sets .pinned), it takes the bar's own ground: the bar's colour, or, under a club's wash, the same
picture the bar and the page wear, cut where the row stands, so the bar simply runs on. No blur (the top bar's rule).

Beside a pick (body.two-pane, the open wide screen's list and detail) each list scrolls in its own pane, and a row
held there stood a bar's depth down inside the pane over the first cards: there it goes with its list. Most Likely's
shelf headings lose their black ground too: held at the top of the screen under the bar, they only ever showed it.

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
    # The offsets the script writes, defined (tests/test_design_tells.py), one to a line (tests/test_chroma.py reads a
    # declaration at the start of its line).
    assert "--pin-l: 0px;\n  --pin-r: 0px;" in rule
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
    # The club's picture is cut where the ground starts: the row's top, less what it reaches up under the bar.
    assert ("background-position: calc(-1 * var(--pin-l, 0px)) calc(var(--pin-up, 0px) - var(--pin-t, var(--topbar-h)));"
            in block)
    assert "background-position: 0 calc(var(--pin-up, 0px) - var(--pin-t, var(--topbar-h)));" in block
    assert ".picks-switch.pin-covered, .subnav-wrap.pin-covered { visibility: hidden; }" in block
    assert "border-image" not in block and "backdrop-filter" not in block.split("*/", 1)[1], "no blur, one layer"
    # The Duo's glass for the bar is the same media the pinned row's pane answers to.
    duo = CSS[CSS.index("/* The open Duo, by finger and shape: the whole set. */"):]
    assert duo.split("{", 1)[0].split("*/", 1)[1].strip() in block


def test_the_page_says_when_a_row_is_pinned_and_moves_nothing():
    i = APP.index("function pinRows() {")
    fn = APP[i:APP.index("\n}\n", i)]
    # held where its top has reached the bar's foot; on (the ground under it) once held, or while it covers one held
    assert "held: !!r && moved && r.top <= under + PIN_SLACK" in fn and "const on = held || near || over;" in fn
    # Held within a few pixels of the bar's foot, fewer than the ground reaches up under the bar (styles.css 12px).
    assert "const PIN_SLACK = 8;" in APP
    # The ground goes on while the row is still PIN_LEAD below the bar, so it arrives covered (8 December 2026).
    assert "near: !!r && moved && r.top <= under + PIN_LEAD" in fn and "const PIN_LEAD = 64;" in APP
    assert 'el.classList.toggle("pin-held", held)' in fn
    assert "el.classList.toggle(\"pinned\", on)" in fn and "style.top" not in fn and "transform" not in fn
    # Beside a pick the lists scroll in their panes and the window does not: nothing is pinned there.
    assert 'const moved = (window.scrollY || 0) > 0 && !document.body.classList.contains("two-pane");' in fn
    init = APP[APP.index("function initPinRows() {"):]
    init = init[:init.index("\n}\n")]
    assert 'addEventListener("scroll", pinRowsSoon, { passive: true });' in init
    assert "new MutationObserver(pinRowsSoon).observe(main, { childList: true, subtree: true });" in init
    # Opening a pick beside its board may draw nothing new where the row is: the body's class is read as well.
    assert 'observe(document.body, { attributes: true, attributeFilter: ["class"] });' in init
    assert "initHeaderTuck();\ninitPinRows();" in APP


def test_a_held_rows_ground_reaches_up_under_the_bar():
    """Ethan, 8 December 2026, the Over / Under page scrolled on his phone: "it still glitches and shows the text
    behind it", the strip between the bar and the held tabs circled. A held row's ground runs up under the bar's foot,
    which covers it, so a phone drawing the two a little apart shows no page between them."""
    i = CSS.index("/* THE GROUND REACHES UNDER THE BAR (8 December 2026).")
    rule = CSS[i:CSS.index("\n\n", i) if CSS.find("\n\n", i) > 0 else len(CSS)]
    assert ".picks-switch.pin-held, .subnav-wrap.pin-held {\n  --pin-up: 12px;\n}" in rule
    held_rule = CSS[CSS.index(".picks-switch, .subnav-wrap {\n  position: sticky;"):]
    assert "--pin-up: 0px;" in held_rule[:held_rule.index("}")], "none until held"
    assert ".picks-switch.pinned::before, .subnav-wrap.pinned::before { top: calc(-1 * var(--pin-up, 0px)); }" in rule
    # After the ground's own rule, so its top wins over the inset.
    assert CSS.index("inset: 0; pointer-events: none;\n  background: var(--topbar-bg);\n}") < i
    # The bar draws over the rows, so the reach is under it.
    bar = CSS[CSS.index("\n.topbar {"):]
    assert "z-index: 40;" in bar[:bar.index("}")]
    held = CSS[CSS.index(".picks-switch, .subnav-wrap {\n  position: sticky;"):]
    assert "z-index: 30;" in held[:held.index("}")]


def test_beside_a_pick_a_row_goes_with_its_list():
    tail = CSS[CSS.index("/* Beside a pick (body.two-pane: on an open wide screen held by a finger"):]
    assert tail.split("*/", 1)[1].lstrip().startswith(
        "body.two-pane .view :is(.picks-switch, .subnav-wrap) { position: static; }")
    # The panes are the views themselves, each scrolling on its own (styles.css "LIST BESIDE DETAIL").
    assert "body.two-pane .view.pane-list, body.two-pane .view.active { position: sticky; top: var(--topbar-h);" in CSS


def test_the_shelf_headings_stand_on_the_page():
    at = CSS.index("\n.shelf-head {")
    rule = CSS[at:CSS.index("}", at)]
    assert "position: sticky" not in rule and "background" not in rule, rule
    assert "html.team-wash .shelf-head" not in CSS, "no ground to dress"
    assert ".likely-top .shelf-head { padding-top: 0; }" in CSS
    assert "The heading is sticky so the" not in CSS and "do not stick" not in CSS


def _diff(a, b):
    return max(abs(x - y) for x, y in zip(a[:3], b[:3]))


def test_in_a_browser_the_rows_wear_the_page_on_a_phone_and_a_wide_screen():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from PIL import Image
        from playwright.sync_api import sync_playwright
    except ImportError:                     # a machine without Pillow or Playwright skips the pictures
        print("      (skipped: no Pillow or Playwright)")
        return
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


def test_in_a_browser_the_over_under_tabs_cover_the_strip_under_the_bar():
    """Ethan's screenshot (8 December 2026): the Over / Under page on the open Duo, scrolled, a card's words in the
    strip between the bar and Our picks. Held, the tabs' ground runs up under the bar; drawn 6px below the bar's foot
    (as his phone drew it) it is still the row under the bar and still covers the strip; and on its way up a row has
    its ground before it arrives, so the frame the script runs behind the finger never shows the cards through it."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import copy
    import rendercheck
    import test_the_over_under_page as OU
    doc = OU._page()
    doc["picks"] = doc["picks"] + [dict(copy.deepcopy(p), player=f"{p['player']} {i}")
                                   for i in range(12) for p in doc["picks"]]
    body = json.dumps(doc)
    board = json.dumps({"sport": "nba", "generated_from": "live", "date": OU.DAY, "games": OU.GAMES,
                        "recommendations": OU._rows(), "most_likely": [], "player_stats": {}, "report_bets": [],
                        "game_parlays": {"games": []}})
    probe = """() => { const t = document.querySelector('.ou-tabs .subnav-wrap');
      const bar = document.querySelector('.topbar').getBoundingClientRect(), r = t.getBoundingClientRect();
      const g = getComputedStyle(t, '::before');
      return {barBottom: bar.bottom, top: r.top, pinned: t.classList.contains('pinned'),
              held: t.classList.contains('pin-held'),
              groundTop: g.content === 'none' ? null : r.top + parseFloat(g.top)}; }"""
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                # The open Duo, upright: app.js UNFOLDED_MQ's second shape.
                ctx = browser.new_context(viewport={"width": 704, "height": 1000}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/board/nba.json*", "**/data/nba.json*", "**/api/nba/recommendations*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                for pat in ("**/data/over_under.json*", "**/api/board/over_under.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#overunder", wait_until="load")
                page.wait_for_function("() => typeof pinRows === 'function' && "
                                       "!!document.querySelector('.ou-tabs .subnav-wrap')", timeout=20000)
                page.wait_for_timeout(1500)
                rest = page.evaluate(probe)
                page.evaluate("window.scrollTo(0, 900)")
                page.wait_for_timeout(400)
                got["held"] = page.evaluate(probe)
                # As his phone drew it: the row a few pixels below the bar's foot.
                page.evaluate("document.querySelector('.ou-tabs .subnav-wrap').style.top = "
                              "'calc(var(--topbar-h) + 6px)'")
                page.evaluate("window.scrollTo(0, 920)")
                page.wait_for_timeout(400)
                got["low"] = page.evaluate(probe)
                page.evaluate("document.querySelector('.ou-tabs .subnav-wrap').style.top = ''")
                # On its way up: 30px below the bar's foot, not yet held.
                page.evaluate("window.scrollTo(0, 1)")
                page.wait_for_timeout(300)
                at = page.evaluate(probe)
                page.evaluate(f"window.scrollTo(0, {max(1, int(at['top'] - at['barBottom'] - 30 + 1))})")
                page.wait_for_timeout(400)
                got["coming"] = page.evaluate(probe)
                got["rest"], got["errors"] = rest, errors
                ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    rest, held, low, coming = got["rest"], got["held"], got["low"], got["coming"]
    assert not rest["pinned"] and not rest["held"], f"at the top of the page no row is pinned: {rest}"
    assert held["pinned"] and held["held"] and abs(held["top"] - held["barBottom"]) <= 1, held
    assert held["groundTop"] <= held["barBottom"] - 11, f"the ground runs up under the bar: {held}"
    assert low["held"] and 5 <= low["top"] - low["barBottom"] <= 7, low
    assert low["groundTop"] < low["barBottom"], f"drawn 6px low, the strip under the bar is covered: {low}"
    assert 20 <= coming["top"] - coming["barBottom"] <= 40, coming
    assert coming["pinned"] and not coming["held"], f"on its way up the row has its ground: {coming}"
    assert coming["groundTop"] == coming["top"], f"a row not yet at the bar reaches nothing: {coming}"
    assert not got["errors"], got["errors"]


def test_in_a_browser_beside_a_pick_the_board_s_row_never_covers_its_cards():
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
    probe = """() => { const pane = document.querySelector('.view.pane-list');
      const t = pane && pane.querySelector('.picks-switch');
      const p = pane ? pane.getBoundingClientRect() : null, r = t ? t.getBoundingClientRect() : null;
      return {two: document.body.classList.contains('two-pane'), pane: pane && pane.id,
              scroll: pane ? pane.scrollTop : 0, paneTop: p && p.top, rowTop: r && r.top, rowBottom: r && r.bottom,
              pos: t && getComputedStyle(t).position, pinned: !!t && t.classList.contains('pinned')}; }"""
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                # A wide screen held by a finger: app.js TWO_PANE_MQ.
                ctx = browser.new_context(viewport={"width": 1100, "height": 760}, has_touch=True,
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
                page.click("#view-likely .ob-card")
                page.wait_for_function("() => document.body.classList.contains('two-pane')", timeout=10000)
                page.wait_for_timeout(500)
                opened = page.evaluate(probe)
                page.evaluate("document.querySelector('.view.pane-list').scrollTop = 700")
                page.wait_for_timeout(400)
                scrolled = page.evaluate(probe)
                ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert opened["two"] and opened["pane"] == "view-likely", opened
    assert opened["pos"] == "static" and not opened["pinned"], opened
    assert scrolled["scroll"] >= 600, scrolled
    # Gone up with the list, out of the pane's sight: nothing of it left over the cards.
    assert scrolled["rowBottom"] <= scrolled["paneTop"] + 1 and not scrolled["pinned"], scrolled
    assert not errors, errors


def test_two_rows_in_one_page_hand_over_and_never_overlap():
    """The Picks switch and a page's own sub-tabs (Over / Under: Our picks, Every line, Pulled) both hold under the bar.
    The sub-tabs used to slide up over the held switch, the two rows of words drawn through each other until the script
    caught up (Ethan, 8 December 2026, a recording of Report Picks: "fix this visual bug where u can see this shit
    overlapping and make sure that doesn't happen anywhere else"). Now the switch holds only as far as the foot of its
    page's heading (index.html .picks-head), and the sub-tabs coming up behind push it up under the bar: the layout
    alone keeps them apart, so a script a frame behind the finger can never draw one row through the other."""
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    for view in ("likely", "reportpicks", "bestparlays", "props"):
        sec = html[html.index(f'<section class="view" id="view-{view}">'):]
        sec = sec[:sec.index("</section>")]
        head = sec[sec.index('<div class="picks-head">'):]
        assert head.index('<nav class="picks-switch"') < head.index('<div class="section-title"') \
            < head.index("</div>\n      </div>"), f"{view}: the switch and its heading in one head"
    assert ".picks-head { display: contents; }\n.view:has(.subnav-wrap) > .picks-head { display: block; }" in CSS
    # Most Likely's hero still hides the heading it stands in for, now that the heading sits in the head.
    assert ".view.ob-on > .section-title { display: none; }" in CSS
    assert ".view.ob-on > .picks-head > .section-title { display: none; }" in CSS
    # The script's own guard stays behind it (a row over a held row takes the ground; a covered row is hidden).
    i = APP.index("function pinRows() {")
    fn = APP[i:APP.index("\nfunction pinRowsSoon", i)]
    assert "rows.slice(0, i).some((o) => o.held && o.view === view && r.top < o.r.bottom - 1)" in fn
    assert "const covered = held && rows.slice(i + 1).some((o) => o.held && o.view === view);" in fn
    assert 'el.classList.toggle("pin-covered", covered)' in fn and 'el.style.setProperty("--pin-t", t)' in fn
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    from test_the_over_under_page import _browse, _page
    probe = """() => { const v = document.getElementById('view-props');
      const sw = v.querySelector('.picks-switch'), sub = v.querySelector('.subnav-wrap');
      const bar = document.querySelector('.topbar').getBoundingClientRect();
      const a = sw.getBoundingClientRect(), b = sub.getBoundingClientRect();
      return {barBottom: bar.bottom, y: scrollY, swTop: a.top, swBottom: a.bottom, subTop: b.top,
              head: getComputedStyle(v.querySelector('.picks-head')).display,
              swPinned: sw.classList.contains('pinned'), swCovered: sw.classList.contains('pin-covered'),
              swVis: getComputedStyle(sw).visibility, subPinned: sub.classList.contains('pinned'),
              subGround: getComputedStyle(sub, '::before').content !== 'none'}; }"""
    got = {"steps": []}

    def checks(page):
        page.evaluate("() => { const f = document.createElement('div'); f.style.height = '2400px';"
                      " document.querySelector('#view-props .subnav-wrap').parentElement.appendChild(f); }")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        at0 = got["top"] = page.evaluate(probe)
        end = int(at0["subTop"] + at0["y"] - at0["barBottom"] + 60)
        page.evaluate(f"window.scrollTo(0, {end})")
        page.wait_for_timeout(250)
        got["held"] = page.evaluate(probe)
        # Every step of the hand-over with the script that grounds a row stopped dead: what the layout does alone.
        page.evaluate("() => { pinRows = () => {}; }")
        for y in range(0, end + 1, 4):
            page.evaluate(f"window.scrollTo(0, {y})")
            got["steps"].append(page.evaluate(probe))
    _browse(_page(), checks)
    top, held = got["top"], got["held"]
    assert top["head"] == "block", "a page with its own sub-tabs holds the switch inside its head"
    assert not top["swPinned"] and not top["subPinned"] and top["swVis"] == "visible", top
    # the hand-over done: the sub-tabs held at the bar's foot wearing its ground, the switch pushed up under the bar
    assert held["subPinned"] and held["subGround"] and abs(held["subTop"] - held["barBottom"]) <= 1, held
    assert held["swBottom"] <= held["barBottom"] + 1, f"the switch went up under the bar: {held}"
    # and at no step on the way do the two rows share a pixel
    over = [s for s in got["steps"] if s["subTop"] < s["swBottom"] - 1 and s["swBottom"] > s["barBottom"] + 1]
    assert len(got["steps"]) > 20 and not over, over[:3]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
