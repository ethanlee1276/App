"""A poll's redraw waits for a still page (8 December 2026).

Ethan, with a screen recording of the installed app: "look how glitchy it is to scroll and how everything moves
around". The 30-second poll redrew the page it was on the moment its answer landed, an unchanged board included:
mid-swipe, the cards were rebuilt under the thumb, a fling could stop dead, and placeKeep could pull the page back to
where the redraw began. A background redraw now waits (app.js whenStill) until nothing has touched, wheeled, keyed or
scrolled the page for STILL_MS, and STILL_MAX_MS at the most. A load the reader asked for draws at once.

Run directly: `python3 tests/test_a_poll_waits_for_a_still_page.py` (QB_BROWSER_TESTS=1 for the browser check).
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


APP = _read("web", "js", "app.js")


def _fn(name, kind="function", src=APP):
    i = src.index(f"{kind} {name}(")
    depth = 0
    for k in range(src.index("{", i), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError(f"{name} has unbalanced braces")


def _node(src):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
        path = fh.name
    try:
        out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_poll_draws_when_the_page_is_still_and_an_asked_load_draws_now():
    body = _fn("_loadNow", kind="async function")
    assert 'if (quiet) whenStill("board", draw); else draw();' in body
    draw = body[body.index("const draw = () => {"):body.index('if (quiet) whenStill("board", draw)')]
    # a waiting draw is still a quiet one (no entrance animation) and the pulses follow the render
    assert "state.quiet = quiet;" in draw and "state.quiet = was;" in draw
    assert draw.index("renderAll();") < draw.index("applyFreshPulses();")
    # still is no touch, wheel or key (the place memory's own listener) and no scroll anywhere, a chip row included
    assert '["touchstart", "wheel", "keydown"].forEach((ev) =>' in APP
    assert ('document.addEventListener("scroll", () => { _scrolledAt = Date.now(); }, '
            '{ passive: true, capture: true });') in APP
    assert "const STILL_MS = 900;" in APP and "const STILL_MAX_MS = 15000;" in APP
    # the Over / Under page's own poll waits the same way, and so does the Live tab's five-second clock
    ou = _read("web", "js", "overunder.js")
    assert 'if (typeof whenStill === "function") whenStill("overunder", draw); else draw();' in ou
    tick = _fn("liveTickArm")
    assert ('if (liveSig(now) !== _liveDrawnSig) whenStill("live", () => { if (state.view === "live") '
            'renderLiveBoard(); });') in tick


def _clock_harness(script):
    """whenStill on a fake clock: NOW is the time, advance(ms) runs the timers that fall due."""
    src = """
let NOW = 100000;
const _timers = [];
Date.now = () => NOW;
function setTimeout(fn, ms) { const t = { at: NOW + ms, fn }; _timers.push(t); return t; }
function clearTimeout(t) { const i = _timers.indexOf(t); if (i >= 0) _timers.splice(i, 1); }
function advance(ms) {
  const end = NOW + ms;
  for (;;) {
    _timers.sort((a, b) => a.at - b.at);
    const t = _timers[0];
    if (!t || t.at > end) break;
    _timers.shift();
    NOW = t.at;
    t.fn();
  }
  NOW = end;
}
var _touchedAt = 0;
""" + "\n".join([
        APP[APP.index("const STILL_MS = "):APP.index("\n", APP.index("const STILL_MS = "))],
        APP[APP.index("const STILL_MAX_MS = "):APP.index("\n", APP.index("const STILL_MAX_MS = "))],
        "var _scrolledAt = 0;", "const _stillJobs = new Map();", "let _stillTimer = null;",
        _fn("pageStillFor"), _fn("whenStill"), _fn("stillTick")]) + "\n" + script
    return _node(src)


def test_on_a_still_page_it_draws_at_once():
    got = _clock_harness("""
const ran = [];
_touchedAt = NOW - 5000; _scrolledAt = NOW - 5000;
whenStill("board", () => ran.push(NOW));
console.log(JSON.stringify({ ran: ran.length, at: ran[0] - NOW }));
""")
    assert got == {"ran": 1, "at": 0}, got


def test_mid_swipe_it_waits_and_draws_once_the_page_is_still():
    got = _clock_harness("""
const ran = [];
const start = NOW;
_scrolledAt = NOW - 100;                   // a fling under way
whenStill("board", () => ran.push(NOW - start));
const before = ran.length;
advance(300); _scrolledAt = NOW;           // still moving 300 ms later
advance(600);
const moving = ran.length;
advance(2000);
console.log(JSON.stringify({ before, moving, ran }));
""")
    assert got["before"] == 0 and got["moving"] == 0, got
    assert got["ran"] == [300 + 900], "it draws 900 ms after the last scroll, once"


def test_redraws_of_one_kind_share_a_turn_and_kinds_do_not_wait_on_each_other():
    got = _clock_harness("""
const ran = [];
_touchedAt = NOW;                           // a finger just went down
whenStill("board", () => ran.push("board 1"));
advance(200);
whenStill("board", () => ran.push("board 2"));      // a second poll while the first waits: the newer draw wins
whenStill("overunder", () => ran.push("overunder"));
advance(5000);
console.log(JSON.stringify({ ran }));
""")
    assert got["ran"] == ["board 2", "overunder"], got


def test_a_reader_who_never_stops_still_gets_the_new_board():
    got = _clock_harness("""
const ran = [];
const start = NOW;
_scrolledAt = NOW;                                   // scrolling from the first moment, and never stopping
whenStill("board", () => ran.push(NOW - start));
for (let i = 0; i < 200 && !ran.length; i++) { _scrolledAt = NOW; advance(100); }
console.log(JSON.stringify({ ran }));
""")
    assert got["ran"] == [15000], "at the cap, on time"



def test_a_draw_that_throws_costs_the_others_nothing():
    got = _clock_harness("""
const ran = [];
_scrolledAt = NOW;
whenStill("a", () => { throw new Error("boom"); });
whenStill("b", () => ran.push("b"));
let thrown = 0;
try { advance(2000); } catch (e) { thrown++; }
console.log(JSON.stringify({ ran, thrown }));
""")
    assert got["ran"] == ["b"], got


def test_in_a_browser_a_poll_mid_swipe_waits_for_the_page_to_be_still():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    board = json.dumps({"sport": "nba", "generated_from": "live", "games": [], "recommendations": [],
                        "most_likely": [], "player_stats": {}, "report_bets": [], "game_parlays": {"games": []}})
    srv, port = rendercheck._serve()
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
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/nba/recommendations*", "**/data/nba.json*", "**/api/board/nba.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#recommended", wait_until="load")
                page.wait_for_function("() => typeof switchView === 'function' && typeof whenStill === 'function'",
                                       timeout=20000)
                page.wait_for_timeout(2000)
                got = page.evaluate("""async () => {
                  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
                  document.body.style.minHeight = '6000px';
                  let n = 0;
                  const orig = renderAll;
                  renderAll = function () { n++; return orig.apply(this, arguments); };
                  const scroller = setInterval(() => window.scrollBy(0, 4), 60);    // a swipe under way
                  await sleep(200);
                  const n0 = n;
                  await _loadNow(true);                                              // a poll lands mid-swipe
                  const atLanding = n - n0;
                  await sleep(1200);
                  const stillSwiping = n - n0;
                  clearInterval(scroller);
                  await sleep(2200);
                  const afterStill = n - n0;
                  const n1 = n;
                  const s2 = setInterval(() => window.scrollBy(0, 4), 60);
                  await sleep(200);
                  await _loadNow(false);                                             // a load the reader asked for
                  const asked = n - n1;
                  clearInterval(s2);
                  renderAll = orig;
                  return { atLanding, stillSwiping, afterStill, asked };
                }""")
                assert got["atLanding"] == 0 and got["stillSwiping"] == 0, got
                assert got["afterStill"] >= 1, got
                assert got["asked"] >= 1, "a load the reader asked for draws at once"
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
