"""A live game opened beside its list (8 December 2026).

On an open wide screen held by a finger (app.js TWO_PANE_MQ), a game opened from the Live tab or a board opens in a
pane beside it, the list staying on the left (styles.css "LIST BESIDE DETAIL", app.js paneSplit). Measured at
1100 x 760, the live game page went wrong there three ways:

* A pane that holds under the bar (sticky) is a layer of its own, so the game's wash, fixed to the screen from inside
  the pane, painted over the list and the league row: the left half of the screen was blank.
* The page kept its two columns for the screen's width (wider than 980px) inside a pane of 660: the score had a
  quarter of it, the clubs' names broken a letter a line.
* The bar of the score held a bar's depth plus the pane's own padding down the pane, with plays running past above it.

Now the page's own layer behind everything (.ambient) wears the wash and the pane's copy is hidden, the page folds to
its one column, and the bar holds at the pane's top, its picture measured there (detail.js gpPin, gpPaneTop).

Run directly: `python3 tests/test_a_game_beside_its_list.py` (QB_BROWSER_TESTS=1 for the browser check).
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = (ROOT / "web" / "css" / "detail.css").read_text(encoding="utf-8")
STYLES = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
JS = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i)]


def _block():
    i = CSS.index("/* BESIDE ITS LIST (8 December 2026).")
    return CSS[i:CSS.index("\n\n", i) if "\n\n" in CSS[i:] else len(CSS)]


def test_beside_its_list_the_wash_is_drawn_behind_both_panes():
    block = _block()
    assert "body.two-pane #view-pbp.gp-on > .gp-wash { display: none; }" in block
    amb = block[block.index("body.two-pane.gp-on .ambient {"):]
    amb = amb[:amb.index("}")]
    # The same screen-sized picture at the corner the bar and the strip under the clock wear (ONE PICTURE ACROSS THE
    # TOP), so the bar, the league row, the list and the page run on as one.
    assert "display: block; background: var(--gp-shade), var(--gp-wash) #0C0B0A;" in amb
    assert "background-size: 100vw 100vh; background-repeat: no-repeat; background-position: 0 0;" in amb
    # It outranks the rule that puts the page's layer away while a game is open.
    assert "body.gp-on .ambient { display: none; }" in STYLES
    # The list beside it is in the page's night in either theme, as the page is: its tokens, and the ink its words take
    # from it (inherited from the body, the light theme's ink would stay near-black on the clubs' colours; the
    # wordmark on the bar did, on every game page in the light theme).
    assert "#view-pbp.gp-on, body.gp-on .topbar, body.gp-on .sportbar, body.two-pane.gp-on .view.pane-list {" in CSS
    assert "body.gp-on .topbar, body.two-pane.gp-on .view.pane-list { color: var(--text); }" in CSS


def test_beside_its_list_the_page_folds_to_one_column():
    block = _block()
    # The same three rules the page takes under 980px wide.
    assert "body.two-pane .pbp-layout { grid-template-columns: minmax(0, 1fr); }" in block
    assert "@media (max-width: 980px) { .pbp-layout { grid-template-columns: minmax(0, 1fr); } }" in CSS
    assert "body.two-pane .pbp-has-tabs .pbp-railcard { display: none; }" in block
    assert "@media (max-width: 980px) { .pbp-has-tabs .pbp-railcard { display: none; } }" in CSS
    assert "body.two-pane .pbp-rail { position: static; max-height: none; overflow: visible; }" in block
    fold = CSS[CSS.index("@media (max-width: 980px) {\n"):]
    assert ".pbp-rail { position: static; max-height: none; overflow: visible; }" in fold


def test_beside_its_list_the_bar_of_the_score_holds_at_the_pane_s_top():
    block = _block()
    # A pane counts a sticky top from inside its padding: .view's 22px, given back.
    assert "body.two-pane .gp-stick { top: -22px; }" in block
    assert ".view { display: none; padding: 22px 26px 60px; }" in STYLES
    pane = _fn(JS, "gpPaneTop")
    assert 'if (!document.body.classList.contains("two-pane")) return 0;' in pane
    assert "view.getBoundingClientRect().top + (parseFloat(getComputedStyle(view).paddingTop) || 0)" in pane
    pin = _fn(JS, "gpPin")
    assert "at(bar, (parseFloat(getComputedStyle(stick).top) || 0) + gpPaneTop(view));" in pin
    # The pane rides up under the bar as the window scrolls past the league row: measured again then.
    assert 'window.addEventListener("scroll", () => { if (document.body.classList.contains("two-pane")) ' \
           "gpPinSoon(); }," in pin
    assert "requestAnimationFrame(() => { _gpPinRaf = 0; gpPin(); })" in _fn(JS, "gpPinSoon")
    # A tab chosen from the bar scrolls the pane there, which scrolls where the window does not.
    wire = _fn(JS, "gpWire")
    assert 'const pane = document.body.classList.contains("two-pane") ? host.closest(".view") : null;' in wire
    assert "pane.scrollTo(0, Math.max(0, to));" in wire
    assert "else if (tabs) window.scrollTo(0, Math.max(0, tabs.getBoundingClientRect().top + window.scrollY - lift));" \
        in wire


def test_in_a_browser_a_live_game_beside_the_live_list():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    from test_every_sport_is_drawn_on_the_one_game_page import _games
    league, doc = [g for g in _games() if g[0] == "nfl"][0]
    ev = doc["event_id"]

    def serve(body):
        return lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    probe = """() => { const a = document.querySelector('.view.active'), l = document.querySelector('.view.pane-list');
      const c = document.querySelector('#view-pbp .gp-compact'), w = document.querySelector('#view-pbp .gp-wash');
      const amb = getComputedStyle(document.querySelector('.ambient'));
      const lr = l ? l.getBoundingClientRect() : null;
      const sb = document.querySelector('.sportbar .sport-btn');
      const at = (x, y) => { const e = document.elementFromPoint(x, y);
        if (!e) return null;
        return (e.closest('.view, .sportbar') || {}).id || (e.closest('.sportbar') ? 'sportbar' : e.className); };
      const sr = sb ? sb.getBoundingClientRect() : null;
      return {two: document.body.classList.contains('two-pane'), active: a && a.id, list: l && l.id,
              paneTop: a && a.getBoundingClientRect().top, paneW: a && a.clientWidth, scroll: a && a.scrollTop,
              cols: getComputedStyle(document.querySelector('#view-pbp .pbp-layout')).gridTemplateColumns,
              on: !!c && c.classList.contains('on'), barTop: c && c.getBoundingClientRect().top,
              gpY: c && c.style.getPropertyValue('--gp-y'), wash: w ? getComputedStyle(w).display : 'none',
              amb: amb.display, ambImg: amb.backgroundImage.slice(0, 15),
              listHit: lr && at(lr.left + 40, lr.top + 40),
              rowHit: sr && at(sr.left + sr.width / 2, sr.top + sr.height / 2)}; }"""
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 1100, "height": 760}, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route(f"**/data/pbp/{league}_{ev}.json*", serve(doc))
                page.route(f"**/data/live_{league}.json*", serve({"games": [
                    {"event_id": ev, "home": doc["home"], "away": doc["away"], "live": doc["live"]}]}))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#live", wait_until="load")
                page.wait_for_timeout(1200)
                page.evaluate(f"location.hash = '#pbp/{league}/{ev}'")
                page.wait_for_selector("#view-pbp .gp-compact", timeout=30000)
                page.wait_for_timeout(1200)
                page.evaluate("document.querySelectorAll('#tour-overlay, .tour-pop').forEach((n) => n.remove())")
                opened = page.evaluate(probe)
                # The light theme: the list's words and the bar's wordmark take the night's ink.
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
                page.wait_for_timeout(200)
                light = page.evaluate("""() => {
                  const list = document.querySelector('.view.pane-list');
                  const brand = document.querySelector('.topbar h1') || document.querySelector('.topbar');
                  return {list: getComputedStyle(list).color, brand: getComputedStyle(brand).color}; }""")
                page.evaluate("document.documentElement.removeAttribute('data-theme')")
                page.evaluate("document.querySelector('.view.active').scrollTop = 1400")
                page.wait_for_function("() => document.querySelector('#view-pbp .gp-compact.on')", timeout=5000)
                page.wait_for_timeout(500)
                scrolled = page.evaluate(probe)
                ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert opened["two"] and opened["active"] == "view-pbp" and opened["list"] == "view-live", opened
    # The list and the league row are drawn, not covered by the wash.
    assert opened["listHit"] == "view-live", opened
    assert opened["rowHit"] in ("sportbar",) or "sport" in str(opened["rowHit"]), opened
    assert opened["wash"] == "none" and opened["amb"] == "block", opened
    assert opened["ambImg"].startswith("linear-gradient"), opened
    # One column the pane's width.
    cols = re.findall(r"[\d.]+px", opened["cols"])
    assert len(cols) == 1 and float(cols[0][:-2]) > opened["paneW"] - 60, opened
    # The bar of the score at the pane's top, its picture cut there.
    assert scrolled["on"] and abs(scrolled["barTop"] - scrolled["paneTop"]) <= 1, scrolled
    assert scrolled["gpY"] == f"{-round(scrolled['paneTop'])}px", scrolled
    assert light == {"list": "rgb(246, 244, 241)", "brand": "rgb(246, 244, 241)"}, light
    assert not errors, errors


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
