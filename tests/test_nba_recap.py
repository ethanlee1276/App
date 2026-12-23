"""Public archive and anonymous counts against the real local handler."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import accounts, analytics

PAGE = "recap-nba-0041500407.html"


def test_source_and_boundaries():
    html = (ROOT / "web" / PAGE).read_text()
    for token in ("2016-06-19", "0041500407/box-score", "0041500407/play-by-play",
                  "Final", "Corrections", "Qellys Book · Analysis", "Verified"):
        assert token in html
    for token in ("#paywall", "#signup", "trial", "checkout", "pick of the day"):
        assert token not in html.lower()
    for event in ("report_view", "engaged_visit"):
        assert analytics.clean(event, "someone@example.org") is None
        for platform in ("instagram", "youtube", "tiktok", "threads", "x", "direct"):
            key = "nba_0041500407_" + platform
            src = "direct" if platform == "direct" else "campaign"
            assert analytics.clean(event, key, "garbage", "member") == (event, key, src, "visitor")


def test_public_archive():
    if os.getenv("QB_BROWSER_TESTS") != "1":
        return
    import server
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, QB_ANALYTICS="1", QB_PAYWALL="1"), \
            patch.object(accounts, "DB_PATH", Path(folder) / "accounts.db"), \
            patch.object(analytics, "DB_PATH", Path(folder) / "counts.db"), \
            ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd, sync_playwright() as pw:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{httpd.server_port}/{PAGE}"
        opts = {"args": ["--no-sandbox"]}
        if Path("/opt/pw-browsers/chromium").exists():
            opts["executable_path"] = "/opt/pw-browsers/chromium"
        try:
            browser = pw.chromium.launch(**opts)
            for width, channel in ((390, "instagram"), (1440, "youtube"), (390, "x"), (1440, "x")):
                game = "0022600421" if channel == "x" else "0041500407"
                target = url.replace("0041500407", game)
                page = browser.new_page(viewport={"width": width, "height": 844},
                                        is_mobile=width == 390, service_workers="block")
                page.clock.install()
                events = []
                page.on("request", lambda req: events.append(req) if req.url.endswith("/api/event") else None)
                tags = f"?utm_source={channel}&utm_medium=organic_social&utm_campaign=nba_{game}"
                with page.expect_response("**/api/event", timeout=5000):
                    assert page.goto(target + tags).status == 200
                page.evaluate("document.fonts.ready")
                assert page.locator("h1").is_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert len(events) == 1
                with page.expect_response("**/api/event", timeout=5000):
                    page.clock.fast_forward(16000)
                page.clock.fast_forward(30000)
                assert [req.post_data_json for req in events] == [
                    {"e": e, "page": f"nba_{game}_" + channel}
                    for e in ("report_view", "engaged_visit")]
                assert all("cookie" not in r.all_headers() and "referer" not in r.all_headers() for r in events)
                with patch.dict(os.environ, QB_ANALYTICS="0"):
                    page.goto(target, wait_until="networkidle")
                    page.clock.fast_forward(30000)
                    assert len(events) == 2
                with page.expect_response("**/api/event", timeout=5000):
                    page.goto(target + tags + "&utm_source=unknown")
                assert events[-1].post_data_json == {"e": "report_view", "page": f"nba_{game}_direct"}
                page.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{value:true})")
                page.goto(target + tags, wait_until="networkidle")
                page.clock.fast_forward(30000)
                assert len(events) == 3
                page.close()
            browser.close()
            with sqlite3.connect(analytics.DB_PATH) as db:
                assert db.execute("SELECT SUM(n) FROM counts").fetchone() == (12,)
        finally:
            httpd.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
