"""The Fantasy page's section tiles scroll away with the page; a one-line tab row still holds (24 December 2026).

The owner: "All the big menus at the top, when you go to scroll, they just stay there, and it takes up about 75% of the
real estate on the screen". Drawn by the page's own subtabbedHTML in a phone-sized browser. Skips without one.

    QB_BROWSER_TESTS=1 python3 tests/test_the_fantasy_tiles_scroll_away.py
"""
import functools
import http.server
import os
import threading
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_the_tiles_leave_and_a_tab_row_stays():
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
            page = b.new_page(viewport={"width": 390, "height": 844})
            page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
            page.goto(f"http://127.0.0.1:{srv.server_port}/index.html#fantasy")
            page.wait_for_function("[...document.styleSheets].some((s) => (s.href || '').includes('fantasy.css'))")
            got = page.evaluate("""async () => {
              const groups = Array.from({ length: 10 }, (_, i) => ['r' + i, 'Room ' + i, 'What it holds',
                '<div style="height:3000px"></div>']);
              const out = [];
              for (const index of [true, false]) {
                document.getElementById('view-fantasy').innerHTML = subtabbedHTML('tiles' + index, index ? groups : groups.slice(0, 3), { index });
                scrollTo({ top: 1200, behavior: 'instant' });
                await new Promise((done) => setTimeout(done, 400));
                const el = document.querySelector('#view-fantasy .subnav-wrap'), r = el.getBoundingClientRect();
                out.push([scrollY, r.bottom, r.height]);
                scrollTo({ top: 0, behavior: 'instant' });
              }
              return out; }""")
            b.close()
    finally:
        srv.shutdown()
    tiles, row = got
    assert tiles[0] > 1000 and tiles[2] > 150, ("the page did not scroll, or drew no tiles", got)
    assert tiles[1] < 0, ("the tiles are still on the screen", got)
    assert row[1] > 0 and row[2] < 130, ("a one-line row still holds under the bar", got)


if __name__ == "__main__":
    test_the_tiles_leave_and_a_tab_row_stays()
    print("1 tests passed.")
