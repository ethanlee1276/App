"""What is only drawn is said, and what is small has a thumb's room (30 December 2026, the access audit).

Read as a screen reader reads it, a live game's card on the Live tab said "TEN TEN 10 13 LV LV", every parlay card and every
row of Report Picks said "image" with nothing after it (the chance's ring, 33 of them on two pages), and the switch that
shows "Simple" was called something else, so asking for it by its word did nothing. A table wider than the phone could
not be moved with the keys where nothing in it can be stood on. And two controls were too small for an unsteady thumb: the
"Why?" under a pick (33 by 17) and the "i" beside a chart (18 by 18).

    python3 tests/test_what_is_drawn_is_said.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WEB = ROOT / "web"


def _read(path: str) -> str:
    return (WEB / path).read_text(encoding="utf-8")


def test_the_chances_ring_is_not_a_picture_with_no_name():
    vis = _read("js/visuals.js")
    ring = vis[vis.index("const chanceRing = "):]
    assert 'aria-hidden="true"' in ring[:ring.index("<circle")], "33 nameless pictures on two pages"


def test_a_switch_is_called_by_the_word_on_it():
    app = _read("js/app.js")
    fn = app[app.index("function applyViewMode("):]
    fn = fn[:fn.index("\n}\n")]
    assert 'b.setAttribute("aria-label", `${b.textContent}: ${words}`);' in fn


def test_the_coins_row_of_numbers_can_be_stood_on():
    assert '<div class="cx-stats" tabindex="0" role="group" aria-label="The market in numbers">' in _read("js/crypto.js")


def test_in_a_browser_the_score_is_a_sentence_and_the_small_things_have_room():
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
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#recommended", wait_until="load")
                page.wait_for_function("() => typeof liveCardHTML === 'function' && typeof mvStart === 'function'", timeout=20000)
                page.add_style_tag(url="css/carrychart.css")
                page.wait_for_timeout(500)
                got = page.evaluate("""() => {
                  const g = (live) => ({ away: 'TEN', home: 'LV', away_name: 'Tennessee Titans', home_name: 'Las Vegas Raiders', event_id: '1',
                    plays: [], live: Object.assign({ state: 'live', period: 'Q3', clock: '7:12' }, live) });
                  const card = (live) => { const d = document.createElement('div'); d.innerHTML = liveCardHTML({ sport: 'nfl', g: g(live), bets: [] });
                    const s = d.querySelector('.lb-score'); return [s.getAttribute('role'), s.getAttribute('aria-label')]; };
                  const v = document.querySelector('.view.active'), box = document.createElement('div');
                  box.style.cssText = 'padding:60px';
                  box.innerHTML = '<details class="td-why"><summary style="width:33px">Why?</summary><ul><li>x</li></ul></details>'
                    + '<p style="margin:60px 0"><button type="button" class="cc-info">i</button></p>'
                    + '<div class="rank-scroll wide1" style="width:200px;overflow-x:auto"><table><tr><td style="min-width:600px">a</td></tr></table></div>'
                    + '<div class="rank-scroll wide2" style="width:200px;overflow-x:auto"><table><tr><td style="min-width:600px"><a href="#x">a</a></td></tr></table></div>'
                    + '<div class="rank-scroll fits" style="width:200px;overflow-x:auto"><table><tr><td>a</td></tr></table></div>';
                  v.prepend(box); scrollTo(0, 0);
                  const reach = (el) => { const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
                    const on = (dx, dy) => { const t = document.elementFromPoint(x + dx, y + dy); return t === el; };
                    return [[0, 20], [0, -20], [20, 0], [-20, 0]].every(([a, b]) => on(a, b)); };
                  return { scored: card({ away_score: 10, home_score: 13 }), before: card({}), why: reach(box.querySelector('summary')),
                    info: reach(box.querySelector('.cc-info')) };
                }""")
                page.wait_for_timeout(1200)
                got["wide"] = page.evaluate("""() => ['wide1', 'wide2', 'fits'].map((c) => document.querySelector('.' + c).tabIndex)""")
                got["switch"] = page.evaluate("() => { const b = document.getElementById('mode-switch'); "
                                              "return [b.textContent.trim(), b.getAttribute('aria-label')]; }")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["scored"] == ["img", "Titans 10, Raiders 13"], got["scored"]
    assert got["before"] == [None, None], ("a score that is not there is not said", got["before"])
    assert got["why"] is True and got["info"] is True, ("a thumb beside the word misses it", got["why"], got["info"])
    assert got["wide"] == [0, -1, -1], ("only the wide table with nothing to stand on", got["wide"])
    assert got["switch"][0] and got["switch"][1].startswith(got["switch"][0]), got["switch"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
