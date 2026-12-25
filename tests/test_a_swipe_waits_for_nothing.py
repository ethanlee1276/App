"""A swipe waits for no script, and nothing repaints itself under it (25 December 2026).

The owner: "scrolling on any page on the site is glitchy and the top tab glitches when u scroll and it's laggy". A
touchmove listener that can cancel (passive: false) stood on the document all day, so an iPhone held every swipe for the
page's script; it was only ever for the page behind an open drawer. And lights that never end repainted the bar and Home
on every frame.

    QB_BROWSER_TESTS=1 python3 tests/test_a_swipe_waits_for_nothing.py
"""
import functools
import http.server
import os
import re
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web/js/app.js").read_text(encoding="utf-8")
PHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
         "Version/19.0 Mobile/15E148 Safari/604.1")
#: Every listener that asks to hold a swipe (on the page itself a browser takes silence for passive), the site's own
#: scripts' and not the browser driver's, counted as it is put on and taken off.
COUNT = """(() => { window.__blocks = 0; const T = EventTarget.prototype, add = T.addEventListener, off = T.removeEventListener;
  const page = (t) => t === window || t === document || t === document.body || t === document.documentElement;
  const kind = (k) => ['touchstart', 'touchmove', 'wheel'].includes(k);
  const on = new Set();
  T.addEventListener = function (k, f, o) { if (page(this) && kind(k) && o && o.passive === false && /\\/js\\//.test(new Error().stack)) { if (!on.has(f)) window.__blocks += 1; on.add(f); }
    return add.call(this, k, f, o); };
  T.removeEventListener = function (k, f, o) { if (on.delete(f)) window.__blocks -= 1; return off.call(this, k, f, o); }; })()"""
#: The animations of a page at rest that never end and paint: anything but a transform or an opacity.
PAINTS = """() => document.getAnimations().filter((a) => a.playState === 'running'
    && a.effect.getComputedTiming().iterations === Infinity
    && a.effect.getKeyframes().some((k) => Object.keys(k).some((p) => !['offset', 'computedOffset', 'easing', 'composite',
      'transform', 'opacity'].includes(p)))).map((a) => a.animationName)"""


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_only_an_open_drawer_can_hold_a_swipe():
    put = [m.start() for m in re.finditer(r"passive: *false", APP)]
    assert len(put) == 1 and "function drawerHold(" in APP[put[0] - 200:put[0]], put


def test_in_a_browser():
    if not os.environ.get("QB_BROWSER_TESTS"):
        return print("  SKIP needs QB_BROWSER_TESTS=1")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("  SKIP playwright not installed")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(ROOT / "web")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if os.path.exists(exe) else {}))
            for w, h in ((390, 844), (1000, 740), (820, 1180)):
                c = b.new_context(viewport={"width": w, "height": h}, has_touch=True, is_mobile=True, user_agent=PHONE)
                page = c.new_page()
                page.add_init_script(COUNT)
                page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done')}catch(e){}")
                page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
                page.goto(f"http://127.0.0.1:{srv.server_port}/index.html")
                page.wait_for_function("() => typeof closeMobileMenu === 'function'")
                page.wait_for_timeout(900)
                assert page.evaluate("__blocks") == 0, (w, "a swipe on the page waits for a script")
                # The wind on a tile and the shine on the name, wherever this board has none of its own.
                page.evaluate("""() => { const d = document.createElement('div'); d.innerHTML =
                  '<div class="qt-row"><span class="qt-brand-t"><b>Qellys</b></span></div>' +
                  '<svg class="wind"><path class="stream" d="M0 0h9"/></svg>'; document.querySelector('main').append(d); }""")
                assert page.evaluate(PAINTS) == [], (w, page.evaluate(PAINTS))
                assert page.evaluate("getComputedStyle(document.querySelector('.topbar')).animationName") == "none", w
                if w == 820:                     # (the drawer is the tablet's; a phone's menu is a sheet)
                    page.evaluate("document.querySelector('.menu-toggle').click()")
                    assert page.evaluate("__blocks") == 1, "the page behind the open drawer is held"
                    page.evaluate("closeMobileMenu('test')")
                    assert page.evaluate("__blocks") == 0, "and let go as it closes"
                c.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
