"""The site moves under your finger: the marker glides between tabs, and what a tap brings in fills to its number
(web/js/motion.js, web/css/motion.css; 29 December 2026).

The owner: "Better animations, better graphics, better ways the site moves and scrolls". What these hold:

  * the room is fetched after the first paint, by the colours' fade (js/washfade.js), so no first visit waits on it, and
    it is one of the app's files (the installed app's copy, the trimmed copies);
  * in a browser (QB_BROWSER_TESTS=1): a tap on another tab sends a copy of the chosen tab's fill from the old choice's
    place to the new one's, beneath the words, though the tap drew the strip afresh; it ends with nothing of itself
    left and the new tab wearing its own fill;
  * a tap on a picks page's switch sends it along the switch of the page it opens;
  * the rings a tap brings on to the screen fill once, and a live refresh, which nobody asked for, fills none;
  * a reader who asked for less motion gets no marker and no filling.

    QB_BROWSER_TESTS=1 python3 tests/test_the_marker_glides_and_what_a_tap_brings_in_fills.py
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
WEB = ROOT / "web"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

#: Taps a tab and reads the marker on the first frame it is there: where it starts, against where the old choice
#: stood; where it ends, against the new one; what it is painted; whether the words are over it. Then waits it out.
TAP = """async ([sel, strip]) => {
  const tab = document.querySelector(sel), row = tab.parentElement, box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
  const old = [...row.children].find((x) => x.classList.contains('active')), from = box(old), fill = getComputedStyle(old).backgroundColor;
  tab.click();
  let mark = null, first = null, path = [];
  for (let i = 0; i < 90; i++) {
    await new Promise(requestAnimationFrame);
    mark = document.querySelector('.mv-mark');
    if (mark && !first) first = { at: box(mark), z: getComputedStyle(mark).zIndex, color: getComputedStyle(mark).backgroundColor,
                                  hears: getComputedStyle(mark).pointerEvents, own: getComputedStyle(mark.parentElement.querySelector('.active')).backgroundColor };
    if (mark) path.push(box(mark)[0]);
    if (first && !mark) break;
  }
  await new Promise((r) => setTimeout(r, 60));
  const now = [...document.querySelectorAll(strip)].find((e) => e.getClientRects().length), on = now.querySelector('.active');
  return { from, fill, first, path, to: box(on), said: on.textContent.trim(), left: document.querySelectorAll('.mv-mark, .mv-row, .mv-held').length,
           style: on.getAttribute('style'), after: getComputedStyle(on).backgroundColor };
}"""
#: Taps a tab and, once the marker is on its way, draws the strip again as a page's second pass does: is the marker still
#: on its way in the new strip, from no further back; and is anything left when it is done?
AGAIN = r"""async (sel) => {
  const x = () => { const m = document.querySelector('.mv-mark'); return m ? Math.round(m.getBoundingClientRect().left) : null; }, frame = () => new Promise(requestAnimationFrame);
  document.querySelector(sel).click();
  for (let i = 0; i < 30 && x() == null; i++) await frame();
  await frame(); await frame();
  const before = x(), host = document.querySelector(sel).parentElement.parentElement;
  host.innerHTML = host.innerHTML.replace(/<i class="mv-mark"[^>]*><\/i>/, '').replace(/ mv-row| mv-held/g, '').replace(/ style="[^"]*important[^"]*"/g, '');
  const cut = x();
  await frame(); await frame();
  const after = x();
  await new Promise((r) => setTimeout(r, 400));
  return { before, cut, after, left: document.querySelectorAll('.mv-mark, .mv-row, .mv-held').length };
}"""
#: Two taps in quick succession: how many markers there ever were at once, and the second one's road.
TWICE = """async ([one, two]) => {
  const marks = () => [...document.querySelectorAll('.mv-mark')], frame = () => new Promise(requestAnimationFrame);
  document.querySelector(one).click();
  for (let i = 0; i < 30 && !marks().length; i++) await frame();
  if (!marks().length) return 'the first tap sent none';
  await frame();
  let most = 0, path = [], made = 0;
  new MutationObserver((l) => l.forEach((r) => r.addedNodes.forEach((n) => { if (n.className === 'mv-mark') made++; }))).observe(document.body, { childList: true, subtree: true });
  document.querySelector(two).click();
  for (let i = 0; i < 40; i++) { await frame(); const m = marks(); most = Math.max(most, m.length); if (m[0]) path.push(Math.round(m[0].getBoundingClientRect().left)); else if (path.length) break; }
  await new Promise((r) => setTimeout(r, 60));
  return { most, made, path, left: document.querySelectorAll('.mv-mark, .mv-row, .mv-held').length };
}"""
#: Taps a tab: the row its marker went along.
ROW = """async (sel) => {
  document.querySelector(sel).click();
  let row = null;
  for (let i = 0; i < 40; i++) { await new Promise(requestAnimationFrame); const m = document.querySelector('.mv-mark'); if (m && row == null) row = m.parentElement.id || m.parentElement.className; }
  await new Promise((r) => setTimeout(r, 60));
  return { row, left: document.querySelectorAll('.mv-mark, .mv-row, .mv-held').length };
}"""
#: The rings filling at this moment, by their place on the page.
RINGS = "() => [...document.querySelectorAll('.view.active .bp-ring > circle + circle')].flatMap((e, i) => e.getAnimations().length ? [i] : [])"


def test_it_comes_after_the_first_paint_and_is_one_of_the_apps_files():
    fade = (WEB / "js" / "washfade.js").read_text(encoding="utf-8")
    assert 'loadRoom("js/motion.js", "css/motion.css")' in fade
    for early in ("index.html", "js/boot.js"):
        assert "motion.js" not in (WEB / early).read_text(encoding="utf-8"), early
    assert '"/js/motion.js", "/css/motion.css"' in (WEB / "sw.js").read_text(encoding="utf-8")
    assert '"js/motion.js", "css/motion.css"' in (ROOT / "engine" / "shrink.py").read_text(encoding="utf-8")


def test_nothing_moves_by_layout():
    """What is animated is a transform, a ring's own stroke or the chart's edge: never a width, a height or a place."""
    js = (WEB / "js" / "motion.js").read_text(encoding="utf-8")
    moved = set(re.findall(r"\{ (\w+): (?:`|\"|getComputed)", "\n".join(re.findall(r"\.animate\((.*?)\);", js, re.S))))
    assert moved == {"transform", "strokeDasharray", "clipPath"}, moved
    assert "transition:" not in (WEB / "css" / "motion.css").read_text(encoding="utf-8")


def test_a_tap_asks_nothing_of_the_pages_it_is_not_for():
    """29 December 2026. Each tap marked every bar and ring on every page the visit had drawn: 68,000 elements by the
    tenth page. What a tap brought in is what was added since it; an old piece moved elsewhere is still old."""
    import subprocess
    js = (WEB / "js" / "motion.js").read_text(encoding="utf-8")
    cut = lambda a: js[js.index(a):js.index("\n}\n", js.index(a)) + 3]
    r = subprocess.run(["node", "-e", """
let SWEPT = 0, DROPPED = 0;
const MV_OPEN_MS = 1000, setTimeout = () => 0, clearTimeout = () => {}, mvHush = () => {};
const main = { querySelectorAll: () => { SWEPT++; return []; } }, document = { body: main, querySelector: () => main, querySelectorAll: () => { SWEPT++; return []; } };
class MutationObserver { constructor(f) { this.f = f; } observe() {} takeRecords() { DROPPED++; return []; } }
let _mvOpen = 0, _mvSeen = new Map(), _mvWatch = null, _mvShut = 0, _mvNew = new WeakSet(); const mvFill = () => {};
""" + js[js.index("const mvIsNew"):js.index("function mvBrought")] + cut("function mvBrought") + cut("function mvAsk") + """
const el = (parentElement) => ({ nodeType: 1, parentElement }), page = el(null), old = el(page), oldBar = el(old), rec = (added, removed) => ({ addedNodes: added || [], removedNodes: removed || [] });
mvAsk();
const card = el(page), bar = el(el(card)), late = el(page), lateBar = el(late);
mvBrought([rec([card]), rec([], [old]), rec([old]), rec([late]), rec([], [late]), rec([late])]);
const first = [bar, oldBar, lateBar].map(mvIsNew);
mvAsk();
console.log(JSON.stringify([first, mvIsNew(bar), SWEPT, DROPPED]));"""], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    assert json.loads(r.stdout) == [[True, False, True], False, 0, 1], r.stdout
    # The filling itself: a bar in what the tap brought in fills, the bar that stood there does not.
    r = subprocess.run(["node", "-e", """
const ran = [], window = { innerHeight: 800 }, mvStill = () => false, MV_FILLS = [["i.b", "x"]], MV_FILL_MS = 400, MV_LINE_MS = 400, MV_EASE = "ease";
const bar = (name, parentElement) => ({ nodeType: 1, parentElement, getBoundingClientRect: () => ({ top: 10, bottom: 20, width: 9 }), animate: () => { ran.push(name); return {}; } });
const card = { nodeType: 1, parentElement: null }, old = bar("old", null), fresh = bar("new", card);
const page = { querySelectorAll: () => [old, fresh] }, document = { body: page, querySelector: () => page };
let _mvOpen = performance.now() + 1000, _mvSeen = new Map(), _mvNew = new WeakSet();
""" + js[js.index("const mvIsNew"):js.index("function mvBrought")] + cut("function mvBrought") + cut("function mvFill") + """
mvFill([{ addedNodes: [card], removedNodes: [] }]); mvFill([]);
console.log(JSON.stringify(ran));"""], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    assert json.loads(r.stdout) == ["new"], r.stdout


def _page(pw, motion="no-preference", width=390):
    import rendercheck
    C = __import__("test_a_parlay_card_shows_its_players_and_its_chance")
    L = __import__("test_a_started_parlay_shows_its_legs_live")
    now = dt.datetime.now(dt.timezone.utc)
    board = C._board(now)
    live = json.dumps(L._doc(board, now, {"In Already": {"current": 6, "result": "won"}, "Missed Already": {"current": 2, "result": "lost"}}))
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"

    def route(r):
        u = r.request.url
        if not u.startswith(base):
            return r.fulfill(status=200, content_type="image/png", body=PNG) if "here" in u or "teamlogos" in u else r.abort()
        if "report_live" in u:
            return r.fulfill(status=200, content_type="application/json", body=live)
        if "recommendations" in u and (".json" in u or "/api/recommendations" in u):
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(board))
        return r.continue_()

    browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
    page = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion=motion, service_workers="block").new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.route("**/*", route)
    page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
    page.wait_for_selector("#bestparlays-body .bp-card", timeout=20000)
    for _ in range(100):                                             # the room comes about a second after the page
        if page.evaluate("typeof mvStart === 'function'"):
            break
        page.wait_for_timeout(100)
    page.wait_for_timeout(300)
    return srv, browser, page


def _browser():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return None
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return None
    return sync_playwright


def test_the_marker_glides_from_the_old_choice_to_the_new():
    play = _browser()
    if play is None:
        return
    with play() as pw:
        srv, browser, page = _page(pw)
        try:
            for sel, strip in (('#bestparlays-body [data-subtab="sgpx"]', "#bestparlays-body .subnav"),
                               ('#bestparlays-body [data-subtab="props"]', "#bestparlays-body .subnav"),
                               ("#view-bestparlays .ps-btn:not(.active)", ".view.active .picks-switch")):
                got = page.evaluate(TAP, [sel, strip])
                first = got["first"]
                assert first, ("no marker set off", sel, got)
                assert abs(first["at"][0] - got["from"][0]) <= 60 and abs(first["at"][2] - got["from"][2]) <= 60, ("not from the old choice", got)
                assert first["color"] == got["fill"] == got["after"], ("not the chosen tab's fill", got)
                assert first["own"] == "rgba(0, 0, 0, 0)" and first["z"] == "-1" and first["hears"] == "none", ("two fills, or over the words", got)
                far, near = abs(got["path"][0] - got["to"][0]), abs(got["path"][-1] - got["to"][0])
                assert far - near >= 20 and len(got["path"]) >= 3, ("it did not travel", got)
                assert got["left"] == 0 and got["style"] is None, ("something of it stayed", got)
            page.evaluate("location.hash = '#bestparlays'")
            page.wait_for_timeout(400)
            # Tapped again before it landed: one marker, and it goes one way.
            got = page.evaluate(TWICE, ['#bestparlays-body [data-subtab="sgpx"]', '#bestparlays-body [data-subtab="games"]'])
            steps = [b - a for a, b in zip(got["path"], got["path"][1:])]
            assert got["most"] == 1 and got["left"] == 0 and len(steps) >= 2, got
            assert got["made"] <= 2, ("the first tap's marker keeps coming back", got)
            assert all(x <= 2 for x in steps) or all(x >= -2 for x in steps), ("two markers pulled at each other", got)
            got = page.evaluate(AGAIN, '#bestparlays-body [data-subtab="sgpx"]')
            assert got["before"] is not None and got["cut"] is None, got
            assert got["after"] is not None and got["after"] >= got["before"], ("the strip was drawn again and the marker did not carry on", got)
            assert got["left"] == 0, got
            # A league tapped on Players presses the league bar at the top as well: the marker is the tapped row's.
            page.evaluate("location.hash = '#players'")
            page.wait_for_function("() => document.querySelectorAll('.view.active .scope-chip').length > 1", timeout=9000)
            page.wait_for_timeout(300)
            got = page.evaluate(ROW, '.view.active .scope-chip[data-scope="cfb"]')
            assert got == {"row": "search-scope", "left": 0}, got
            assert not page.errors, page.errors
        finally:
            browser.close()
            srv.shutdown()


def test_rings_fill_on_a_tap_and_never_on_a_live_refresh():
    play = _browser()
    if play is None:
        return
    with play() as pw:
        srv, browser, page = _page(pw)
        try:
            page.evaluate("document.querySelector('#bestparlays-body').scrollIntoView({ behavior: 'instant' })")
            page.wait_for_timeout(200)
            assert page.evaluate(RINGS) == []
            redraw = "() => { const b = document.querySelector('#bestparlays-body'), h = b.innerHTML; b.innerHTML = ''; b.innerHTML = h; return new Promise((r) => setTimeout(r, 0)); }"
            page.evaluate(redraw)
            assert page.evaluate(RINGS) == [], "a refresh nobody asked for filled its rings"
            page.evaluate("document.querySelector('.view.active .ps-btn.active').click()")        # a tap, and then what it brings in,
            page.evaluate("scrollTo({ top: 0, behavior: 'instant' })")                                    # with the page put back at its top as the app does
            page.wait_for_timeout(120)
            page.evaluate("document.querySelector('#bestparlays-body').scrollIntoView({ behavior: 'instant' })")
            page.evaluate(redraw)
            filled = page.evaluate(RINGS)
            onscreen = page.evaluate("() => [...document.querySelectorAll('.view.active .bp-ring')].filter((e) => { const r = e.getBoundingClientRect(); return r.width && r.top < innerHeight && r.bottom > 0; }).length")
            assert 0 < len(filled) <= onscreen, (filled, onscreen)
            page.wait_for_timeout(800)
            page.evaluate(redraw)
            assert not set(page.evaluate(RINGS)) & set(filled), "drawn again after it had filled, a ring filled again"
            page.wait_for_timeout(2000)                                        # the tap is over; the page's own refresh, further down it
            page.evaluate("[...document.querySelectorAll('.view.active .bp-card')].filter((e) => e.getClientRects().length).pop().scrollIntoView({ behavior: 'instant' })")
            page.evaluate(redraw)
            assert page.evaluate(RINGS) == [], "a refresh long after the tap filled its rings"
            page.evaluate("document.querySelector('.view.active .ps-btn.active').click()")
            page.mouse.move(200, 500)
            page.mouse.wheel(0, 40)                                            # the reader scrolls: nothing starts under the finger
            page.wait_for_timeout(120)
            page.evaluate(redraw)
            assert page.evaluate(RINGS) == [], "a ring filled while the reader was scrolling"
            assert not page.errors, page.errors
        finally:
            browser.close()
            srv.shutdown()


def test_less_motion_gets_none():
    play = _browser()
    if play is None:
        return
    with play() as pw:
        srv, browser, page = _page(pw, motion="reduce")
        try:
            got = page.evaluate(TAP, ['#bestparlays-body [data-subtab="sgpx"]', "#bestparlays-body .subnav"])
            assert got["first"] is None and got["left"] == 0 and "SGPX" in got["said"], got
            assert page.evaluate(RINGS) == []
        finally:
            browser.close()
            srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} tests passed.")
