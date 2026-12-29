"""What a tap opens grows out of what was tapped (web/js/motion.js mvGrow; 29 December 2026).

The owner: "Better animations, better graphics, better ways the site moves and scrolls". On a phone and an iPad a card or
a row that opens its page sends one flat plate from its own place to the edges of the screen, thinning as it goes; a day of
the Record's calendar opens its picks the same way, in the day's colour. What these hold, in a browser
(QB_BROWSER_TESTS=1):

  * the plate sets off from the tapped row, reaches the screen's edges, and is gone in a third of a second or so;
  * the page it opened is there under it from the plate's first frame: nothing waits for it, and it takes no touch;
  * it is one flat colour under the top bar and the phone's tab bar (a phone cannot hold a picture of a page: app.js
    switchView), and moves by transform and opacity alone;
  * a tap that opens nothing, a small button and a computer (which has its own change of page) send none, nor does a
    reader who asked for less motion;
  * a day's plate goes from the day to the panel under the month, and outlives the panel being drawn again.

    QB_BROWSER_TESTS=1 python3 tests/test_a_card_grows_into_its_page.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
JS = (ROOT / "web" / "js" / "motion.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "motion.css").read_text(encoding="utf-8")
STYLES = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")

COINS = [{"id": i, "sym": s, "name": n, "kind": "coin", "rank": k, "price": p, "mcap": 9e11 / k, "vol": 3e10, "chg_1h": .1,
          "chg_24h": -3.0, "chg_7d": 7.7, "chg_30d": -18.2, "chg_1y": -44.8, "chart": False, "cats": []}
         for k, (i, s, n, p) in enumerate((("bitcoin", "BTC", "Bitcoin", 48490.0), ("ethereum", "ETH", "Ethereum", 1890.0),
                                           ("solana", "SOL", "Solana", 88.0), ("ripple", "XRP", "XRP", .52)), 1)]

#: Taps the thing `sel` finds and follows the plate frame by frame.
TAP = """async (sel) => {
  const el = document.querySelector(sel), box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
  if (!el) return null;
  el.scrollIntoView({ block: 'center', behavior: 'instant' });
  const from = box(el), was = location.hash, t0 = performance.now();
  el.click();                                                        // (its page is drawn by the router, on the next task)
  let first = null, path = [], gone = null;
  for (let i = 0; i < 90; i++) {
    await new Promise(requestAnimationFrame);
    const p = document.querySelector('.mv-plate');
    if (p) {
      const cs = getComputedStyle(p);
      if (!first) first = { at: box(p), hears: cs.pointerEvents, z: Number(cs.zIndex), image: cs.backgroundImage, color: cs.backgroundColor,
                            page: (document.querySelector('.view.active') || {}).id, hash: location.hash,
                            told: [...document.querySelectorAll('.view.active h1, .view.active h2, .view.active h3, .view.active .cx-name')].map((e) => e.textContent.trim()).join('|').slice(0, 200) };
      path.push([...box(p), Number(cs.opacity)]);
    } else if (first && gone == null) { gone = performance.now() - t0; break; }
  }
  return { from, was, now: location.hash, first, path, gone, left: document.querySelectorAll('.mv-plate').length, screen: [innerWidth, innerHeight] };
}"""


def _run(use, width=390, height=844, touch=True, motion="no-preference"):
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    board = json.dumps({"updated": 1798474553, "coins": COINS, "reads": {}, "news": [], "categories": []})

    def route(r):
        u = r.request.url
        if not u.startswith(base):
            return r.abort()
        if "crypto.json" in u:
            return r.fulfill(status=200, content_type="application/json", body=board)
        if "/api/billing/status" in u:
            return r.fulfill(status=200, content_type="application/json", body='{"billing": false, "entitled": true}')
        return r.continue_()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            page = browser.new_context(viewport={"width": width, "height": height}, is_mobile=touch, has_touch=touch,
                                       reduced_motion=motion, service_workers="block").new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            page.route("**/*", route)
            page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done')}catch(e){}")
            page.goto(f"{base}#crypto", wait_until="load")
            for _ in range(120):
                if page.evaluate("typeof mvStart === 'function' && !!document.querySelector('.view.active .cx-prow')"):
                    break
                page.wait_for_timeout(100)
            page.wait_for_timeout(300)
            try:
                use(page)
                assert not page.errors, page.errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


ROW = '.view.active a.cx-prow[href="#crypto/ethereum"]'                 # a coin of the list, as a phone draws it
WIDE_ROW = '.view.active tr.cx-row[data-cx-go="ethereum"]'               # and a computer


def test_a_row_grows_into_the_page_it_opens():
    def use(page):
        got = page.evaluate(TAP, ROW)
        first, path = got["first"], got["path"]
        assert got["now"] == "#crypto/ethereum" and first, ("no plate set off", got)
        assert all(abs(a - b) <= 90 for a, b in zip(first["at"], got["from"])) and first["at"][3] < 200, ("not from the row", got)
        w, h = got["screen"]
        last = path[-1]
        assert last[2] >= .97 * w and last[3] >= .97 * h and last[4] < .1, ("it did not reach the edges and thin out", last, got["screen"])
        assert len(path) >= 5 and [p[4] for p in path] == sorted((p[4] for p in path), reverse=True), ("its light came back", path)
        assert got["gone"] < 600 and got["left"] == 0, ("it stayed", got["gone"], got["left"])
        assert first["hears"] == "none" and first["image"] == "none", ("it takes a touch, or holds a picture", first)
        bars = page.evaluate("[...document.querySelectorAll('.topbar, .tabbar')].map((e) => Number(getComputedStyle(e).zIndex))")
        assert len(bars) == 2 and first["z"] < min(bars), ("over the bars", first["z"], bars)
    _run(use)


def test_the_page_is_there_under_it_from_the_start():
    def use(page):
        got = page.evaluate("""async (sel) => {
          document.querySelector(sel).click();
          let seen = 0;
          for (let i = 0; i < 60; i++) {
            await new Promise(requestAnimationFrame);
            if (!document.querySelector('.mv-plate')) continue;
            if (++seen === 3) return { op: getComputedStyle(document.querySelector('.mv-plate')).opacity, h: document.querySelector('.view.active').innerText.slice(0, 400) };
          }
          return null;
        }""", ROW)
        assert got and "Ethereum" in got["h"] and "Bitcoin" not in got["h"], got
    _run(use)


def test_what_sends_none():
    small = """async () => { const v = document.querySelector('.view.active'), b = document.createElement('button');
      b.id = 'zz-small'; b.textContent = 'Go'; b.onclick = () => { location.hash = '#crypto/solana'; }; v.prepend(b);
      const d = document.createElement('div'); d.id = 'zz-shut'; d.style.cssText = 'height:80px;background:#333'; v.prepend(d); }"""

    def use(page):
        page.evaluate(small)
        got = page.evaluate(TAP, "#zz-shut")
        assert got["first"] is None and got["now"] == got["was"], ("a tap that opens nothing sent one", got)
        got = page.evaluate(TAP, "#zz-small")
        assert got["now"] == "#crypto/solana" and got["first"] is None, ("a small button sent one", got)
    _run(use)

    def none(row):
        def use(page):
            got = page.evaluate(TAP, row)
            assert got["from"][2] > 200 and got["now"] == "#crypto/ethereum" and got["first"] is None, got
        return use
    _run(none(WIDE_ROW), width=1280, height=800, touch=False)
    _run(none(ROW), motion="reduce")


def test_a_day_opens_into_its_panel():
    page_of_days = """() => { const v = document.querySelector('.view.active');
      v.innerHTML = `<div style="position:relative"><button data-mv-from="zz-day" style="width:48px;height:58px;margin-left:120px;border:0;background:rgb(12, 160, 90)">5</button><div id="zz-day"></div></div>`;
      const day = v.querySelector('button'), room = document.getElementById('zz-day');
      day.onclick = () => { room.innerHTML = '<p style="height:120px;margin:0">loading</p>';
        setTimeout(() => { room.innerHTML = '<p style="height:300px;margin:0">rows</p>'; }, 60); }; }"""

    def use(page):
        page.evaluate(page_of_days)
        got = page.evaluate(TAP, "[data-mv-from]")
        first, last = got["first"], got["path"][-1]
        assert first and first["color"] == "rgb(12, 160, 90)" and first["image"] == "none", ("not in the day's colour", got)
        assert abs(first["at"][2] - 48) <= 120 and first["at"][0] >= 30, ("not from the day", got)
        room = page.evaluate("(() => { const r = document.getElementById('zz-day').getBoundingClientRect(); return [r.left, r.top, r.width]; })()")
        assert all(abs(a - b) <= 12 for a, b in zip(last[:3], room)), ("not to the panel", last, room)
        assert len(got["path"]) >= 5 and got["gone"] > 200 and got["left"] == 0, ("lost when the rows came, or left behind", got["gone"], got["left"])
    _run(use)
    _run(use, width=1280, height=800, touch=False)
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    assert 'data-date="${date}" data-mv-from="rc-day"' in rec and '<div id="rc-day"></div>' in rec


def test_it_moves_by_transform_and_opacity_alone():
    grow = JS[JS.index("function mvGrow(box, into) {"):JS.index("//: After a tap on such a box:")]
    keys = set(re.findall(r"[{,] (\w+): (?:`|\"none\"|\.9|0 )", grow[grow.index("plate.animate("):]))
    assert keys == {"transform", "opacity"}, keys
    rule = CSS[CSS.index(".mv-plate {"):]
    rule = rule[:rule.index("}")]
    assert "position: fixed; inset: 0; z-index: 35; pointer-events: none;" in rule and "background: var(--panel-3)" in rule
    assert "filter" not in rule and "gradient" not in rule


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} tests passed.")
