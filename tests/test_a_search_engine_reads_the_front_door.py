"""What a search engine may read is enough to draw the front page (30 December 2026, the newcomer audit).

robots.txt kept a search engine from every answer the pages are drawn from, so the front page it drew, and read, began "We
could not reach the data for this page. 17 boards failed to load", and the Record "Couldn't load the record". The public
answers those two are drawn from are let through now: who is asking, the prices and the switches, the day's free pick, the
Record. The boards and everything else stay out. And that line, which speaks of boards, no longer stands over the pages a
stranger may open, which show none (a stranger on a poor connection read it there too).

    python3 tests/test_a_search_engine_reads_the_front_door.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ROBOTS = (ROOT / "web" / "robots.txt").read_text(encoding="utf-8")
RULES = [(k.lower(), v) for k, v in re.findall(r"(?im)^(allow|disallow):\s*(\S+)\s*$", ROBOTS)]


def may_read(path: str) -> bool:
    """robots.txt as a search engine reads it (RFC 9309): the longest rule that fits decides, and an Allow wins a tie."""
    fits = [(len(v), k == "allow") for k, v in RULES if path.startswith(v)]
    return max(fits)[1] if fits else True


def test_the_front_doors_answers_are_open_and_the_rest_is_not():
    for path in ("/", "/record", "/js/app.js", "/css/styles.css", "/sample-nfl.html", "/api/billing/status?fresh=1",
                 "/api/account/me", "/api/firstlook", "/data/record_head.json", "/data/record.json"):
        assert may_read(path), path
    for path in ("/api/board/recommendations_picks.json", "/api/recommendations", "/api/account/export", "/api/social/me",
                 "/api/chat/room", "/data/nba.json", "/data/rosters_nfl.json", "/min/index.html"):
        assert not may_read(path), path


def test_in_a_browser_what_it_draws_is_the_sign_up():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    answers = {"/api/billing/status": {"paywall": True, "account_wall": True, "entitled": False, "signed_in": False, "plans": []},
               "/api/account/me": {"signed_in": False}, "/api/firstlook": {}, "/data/record_head.json": {}, "/data/record.json": {}}
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"

    def crawl(route):
        url = route.request.url
        path = url[len(base):] if url.startswith(base) else ""
        if not path or not may_read(path):
            return route.abort()
        told = answers.get(path.split("?")[0])
        if told is not None:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(told))
        return route.continue_()

    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 412, "height": 1700})
                page.route("**/*", crawl)
                page.goto(f"{base}/", wait_until="load")
                page.wait_for_function("() => { const v = document.querySelector('.view.active'); return v && v.id === 'view-signup' && v.innerText.length > 80; }",
                                       timeout=20000)
                page.wait_for_timeout(5000)                     # every board has been refused by now
                got = page.evaluate("() => ({ words: document.body.innerText, down: wireDown().length, h1: [...document.querySelectorAll('.view.active h1')].map((e) => e.textContent) })")
                over = {}
                for view in ("record", "features", "paywall"):
                    page.evaluate("(v) => { location.hash = '#' + v; }", view)
                    page.wait_for_function("(v) => { const e = document.querySelector('.view.active'); return e && e.id === 'view-' + v; }", arg=view, timeout=20000)
                    page.wait_for_timeout(2500)
                    over[view] = page.evaluate("() => { renderStaleBar(0, ''); const b = document.getElementById('stalebar'); return b.hidden ? '' : b.textContent.replace(/\\s+/g, ' ').trim(); }")
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["down"] > 3, ("nothing was refused, so this proves nothing", got["down"])
    assert got["h1"], got["words"][:300]
    for said in ("could not reach the data", "failed to load", "failed to\n"):
        assert said not in got["words"], ("a search engine reads an outage", got["words"][:300])
    assert not [v for v in over.values() if "could not reach" in v], ("over a page that shows no board", over)


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
