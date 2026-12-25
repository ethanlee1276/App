"""The live football page keeps its field when the feed has no spot for the ball (25 December 2026).

The owner, just after a field goal: "the live page isn't showing the field". After a score, on a kickoff and through a hold
the scoreboard has no ball spot, and the whole field went with it. It stays now, with no ball on it. Skips without a browser.

    QB_BROWSER_TESTS=1 python3 tests/test_the_field_stays_between_plays.py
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


def test_the_field_stays_with_no_ball_until_there_is_a_spot():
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
            page.goto(f"http://127.0.0.1:{srv.server_port}/index.html")
            page.evaluate("""() => typeof gpFieldHTML === 'function' ? null : new Promise((ok, no) => {
              const s = document.createElement('script'); s.src = 'js/detail.js'; s.onload = ok; s.onerror = no;
              document.head.appendChild(s); })""")
            got = page.evaluate("""() => {
              const d = { home: 'CHI', away: 'GB', drive: null }, live = { state: 'live', possession: 'GB' };
              const read = (lv) => { const el = document.createElement('div'); el.innerHTML = gpFieldHTML(d, 'nfl', lv);
                const n = (q) => el.querySelectorAll(q).length;
                return { field: n('svg.gp3'), ends: n('.gp3-ez'), ball: n('.gp3-ball'), los: n('.gp3-los'),
                         gain: n('.gp3-gain'), bad: /NaN|undefined/.test(el.innerHTML),
                         words: (el.querySelector('.gp-fd-words') || {}).textContent || '' }; };
              return { score: read(live), nobody: read({ state: 'live' }), half: read({ state: 'live', hold: 'Halftime' }),
                       snap: read({ ...live, yard_line: 30, detail: '2nd & 5 at CHI 30' }),
                       final: read({ state: 'final' }), pre: read({ state: 'pre' }) }; }""")
            b.close()
    finally:
        srv.shutdown()
    for k in ("score", "nobody", "half"):
        g = got[k]
        assert g["field"] == 1 and g["ends"] == 2 and not g["bad"], (k, "the field is gone or broken", g)
        assert g["ball"] == g["los"] == g["gain"] == 0, (k, "a spot nobody gave", g)
    assert got["score"]["words"] == "Waiting for the next snap" and got["half"]["words"] == "Halftime", got
    s = got["snap"]
    assert s["field"] == s["ball"] == s["los"] == s["gain"] == 1 and "2nd & 5" in s["words"], s
    assert got["final"]["field"] == 0 and got["pre"]["field"] == 0, got


if __name__ == "__main__":
    test_the_field_stays_with_no_ball_until_there_is_a_spot()
    print("1 tests passed.")
