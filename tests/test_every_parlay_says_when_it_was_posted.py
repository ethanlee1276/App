"""Every card on the Parlays page says when it was posted, and "New" for its first hour (25 December 2026).

The owner: "add on the parlay page what time the parlay was posted and if it's new or older bc it's hard too tell if new
sgpx parlays are being posted".

    QB_BROWSER_TESTS=1 python3 tests/test_every_parlay_says_when_it_was_posted.py
"""
import datetime as dt
import functools
import http.server
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import gameparlays as GP                                # noqa: E402

UTC = dt.timezone.utc


def _board(**x):
    t = {"legs": [{"player": "A", "market": "points"}, {"player": "B", "market": "points"}], "joint": 0.5}
    g = dict({"away": "GB", "home": "CHI", "date": "2030-12-25", "kickoff": "2030-12-25T18:00Z", "twos": [t]}, **x)
    return {"games": [], "game_parlays": {"sport": "nba", "games": [g]}}, g


def test_a_games_parlays_carry_the_time_they_first_posted():
    b, g = _board()
    GP.post_late(b, now=dt.datetime(2030, 12, 25, 12, 0, tzinfo=UTC))
    assert g.get("post_at") and "posted_at" not in g, "a game still to post has no posted time"
    b, g = _board()
    GP.post_late(b, now=dt.datetime(2030, 12, 25, 17, 0, tzinfo=UTC))
    assert g["posted_at"] == "2030-12-25T17:00:00Z", g
    # …kept from build to build through the file the next one reads.
    f = Path(tempfile.mkdtemp()) / "kept.json"
    f.write_text(json.dumps({"games": {"GB@CHI|2030-12-25": {"parlays": g}}}), encoding="utf-8")
    b2, g2 = _board(legs_from=GP.LEGS_FROM_REPORT)
    b2[GP.POSTED_KEY] = GP.posted_from(f)
    GP.report_only(b2)
    GP.post_late(b2, now=dt.datetime(2030, 12, 25, 17, 30, tzinfo=UTC))
    assert g2["posted_at"] == "2030-12-25T17:00:00Z", g2.get("posted_at")
    # One posted before times were kept says none, never this build's.
    b3, g3 = _board(posted_before=True)
    GP.post_late(b3, now=dt.datetime(2030, 12, 25, 17, 30, tzinfo=UTC))
    assert "posted_at" not in g3, g3


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_the_cards_say_it():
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
            page = b.new_page(viewport={"width": 390, "height": 844})
            page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
            page.goto(f"http://127.0.0.1:{srv.server_port}/index.html")
            page.evaluate("""() => typeof bpSgpxCardHTML === 'function' ? null : new Promise((ok, no) => {
              const s = document.createElement('script'); s.src = 'js/bestparlays.js'; s.onload = ok; s.onerror = no;
              document.head.appendChild(s); })""")
            got = page.evaluate("""() => {
              const ago = (m) => new Date(Date.now() - m * 6e4).toISOString();
              const legs = [{ player: 'A', market: 'points' }, { player: 'B', market: 'points' }];
              const read = (html) => { const el = document.createElement('div'); el.innerHTML = html;
                const p = el.querySelectorAll('.bp-posted');
                return { n: p.length, isNew: !!el.querySelector('.bp-posted b'), text: p[0] ? p[0].textContent : '' }; };
              const sg = (t, e) => read(bpSgpxCardHTML({ e: { label: 'Friday', day: true, ...e }, k: 'props2', n: 1,
                t: { legs, joint: 0.5, ...t } }, 1));
              return { later: sg({ later: 'x', posted_at: ago(12) }, { posted_at: ago(200) }), first: sg({}, { posted_at: ago(200) }),
                game: read(bpCardHTML({ e: { game: 'GB@CHI', tier: 'top' }, t: { legs, joint: 0.5 }, g: null,
                  x: { posted_at: ago(75) } }, 1, 'twos', 'nfl')),
                none: read(bpCardHTML({ e: { game: 'GB@CHI', tier: 'top' }, t: { legs, joint: 0.5 }, g: null, x: {} }, 1, 'twos', 'nfl')) }; }""")
            b.close()
    finally:
        srv.shutdown()
    assert got["later"]["isNew"] and "12 min ago" in got["later"]["text"], ("a new one, by its own time", got)
    assert got["first"]["n"] == 1 and not got["first"]["isNew"] and "3 hr ago" in got["first"]["text"], got
    assert got["game"]["n"] == 1 and not got["game"]["isNew"] and "1 hr ago" in got["game"]["text"], got
    assert got["none"]["n"] == 0, got


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
