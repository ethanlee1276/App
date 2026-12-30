"""Fantasy's usage table shows whole names on the smallest phones (30 December 2026).

At 320 px, which is what an iPhone set to larger text gives a page, the two number columns left each name 30 px: the table
read "Sea…", "Bria…", "Jos…". The columns are narrower there now, and a long name takes a second line.

    python3 tests/test_usage_names_fit_a_small_phone.py                      # the widths, off the style sheet
    QB_BROWSER_TESTS=1 python3 tests/test_usage_names_fit_a_small_phone.py   # and the names, drawn
"""
import functools
import http.server
import os
import re
import threading
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
NAMES = ["Sean Tucker", "Brian Robinson", "Chris Rodriguez Jr.", "Jaxon Smith-Njigba", "Amon-Ra St. Brown", "Emari Demercado"]


def test_the_columns_leave_the_name_its_room():
    css = (WEB / "css" / "fantasy.css").read_text(encoding="utf-8")
    small = re.search(r"@media \(max-width: 359px\) \{\s*\.ff-table \.ff-row \{ grid-template-columns: minmax\(0, 1fr\) "
                      r"(\d+)px (\d+)px; gap: (\d+)px; padding-left: (\d+)px; padding-right: (\d+)px; \}", css)
    assert small, "no rule for the usage table under 360 px"
    share, trend, gap, left, right = map(int, small.groups())
    room = 320 - 2 * 10 - left - right - 2 * gap - share - trend - 36 - 10          # the page's own margins, then the face
    assert room >= 90, f"{room} px for a name at 320"
    assert ".ff-table .ff-who strong { white-space: normal;" in css, "a long name takes a second line"


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_no_name_is_cut_and_nothing_touches():
    if not os.environ.get("QB_BROWSER_TESTS"):
        return print("  SKIP needs QB_BROWSER_TESTS=1")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("  SKIP playwright not installed")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe, got = "/opt/pw-browsers/chromium", {}
    rows = "".join(
        f'<div class="ff-row"><span class="ff-who"><span style="width:36px;height:36px;flex:none"></span><span class="ff-name">'
        f'<strong>{n}</strong> <span class="ff-pos">RB Buccaneers</span></span></span><span class="ff-bar"></span>'
        '<span class="ff-n">24%</span><span class="ff-n dim">39%</span><span class="ff-n lead">100%</span>'
        '<span class="ff-n trend"><span class="chip good">▲ +55pt</span></span><span class="ff-n dim rz"></span>'
        '<span class="ff-n mute">9 ppg</span></div>' for n in NAMES)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if os.path.exists(exe) else {}))
            for width in (320, 390):
                page = b.new_page(viewport={"width": width, "height": 844})
                page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
                page.goto(f"http://127.0.0.1:{srv.server_port}/index.html#fantasy")
                page.wait_for_function("[...document.styleSheets].some((s) => (s.href || '').includes('fantasy.css'))")
                got[width] = page.evaluate("""(rows) => {
                  document.getElementById('view-fantasy').innerHTML = '<div class="card ff-table">' + rows + '</div>';
                  return [...document.querySelectorAll('.ff-table .ff-row')].map((r) => {
                    const at = (s) => r.querySelector(s).getBoundingClientRect(), name = r.querySelector('strong');
                    const t = document.createRange(); t.selectNodeContents(name);
                    return [name.textContent, Math.round(t.getBoundingClientRect().right - at('.ff-name').right),
                            Math.round(at('.chip').left - at('.lead').right), Math.round(r.getBoundingClientRect().right - at('.chip').right)];
                  }); }""", rows)
                page.close()
            b.close()
    finally:
        srv.shutdown()
    for width, seen in got.items():
        assert len(seen) == len(NAMES), (width, seen)
        assert not [s for s in seen if s[1] > 1], (f"a name is cut at {width}", seen)
        assert not [s for s in seen if s[2] < 0 or s[3] < 0], (f"the numbers touch, or leave the card, at {width}", seen)


if __name__ == "__main__":
    test_the_columns_leave_the_name_its_room()
    test_no_name_is_cut_and_nothing_touches()
    print("2 tests passed.")
