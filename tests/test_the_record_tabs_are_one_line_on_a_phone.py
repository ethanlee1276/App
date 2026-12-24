"""The Record page's tabs hold one line of a phone, every one of them in sight (24 December 2026).

They held 138px of an 844px screen under the bar: two lines and a sentence. Skips without a browser.

    QB_BROWSER_TESTS=1 python3 tests/test_the_record_tabs_are_one_line_on_a_phone.py
"""
import functools
import http.server
import os
import threading
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
TABS = ("Overview", "Game reports", "Parlays", "Picks", "Sim Games", "More")


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_six_tabs_one_line():
    if not os.environ.get("QB_BROWSER_TESTS"):
        return print("  SKIP needs QB_BROWSER_TESTS=1")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("  SKIP playwright not installed")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if os.path.exists(exe) else {}))
            for width in (360, 390, 430):
                page = b.new_page(viewport={"width": width, "height": 844})
                page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
                page.goto(f"http://127.0.0.1:{srv.server_port}/index.html#record")
                page.wait_for_function("[...document.styleSheets].some((s) => (s.href || '').includes('record.css'))")
                got = page.evaluate("""async (tabs) => {
                  document.getElementById('view-record').innerHTML = '<div class="rec-scopes"></div>'
                    + subtabbedHTML('tabs', tabs.map((t, i) => ['t' + i, t, 'What it holds', '<p>x</p>']));
                  await document.fonts.ready;
                  const wrap = document.querySelector('#view-record .subnav-wrap');
                  const at = [...wrap.querySelectorAll('.subnav-btn')].map((e) => e.getBoundingClientRect());
                  return { tops: new Set(at.map((r) => Math.round(r.top))).size, right: Math.max(...at.map((r) => r.right)),
                           short: Math.min(...at.map((r) => r.height)), held: wrap.getBoundingClientRect().height }; }""",
                                    list(TABS))
                page.close()
                assert got["tops"] == 1 and got["right"] <= width and got["held"] < 60, (width, got)
                assert got["short"] >= 36, (width, got)
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    test_six_tabs_one_line()
    print("1 tests passed.")
