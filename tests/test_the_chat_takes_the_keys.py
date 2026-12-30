"""The game chat takes the keys when it opens on a phone, says what is written, and gives the keys back (30 December 2026).

On a phone the chat is the whole screen. It opened without a word: the keys, and a screen reader, stayed on the page under
it, with all of that page between them and the chat; Escape did nothing from there, and closing left them on nothing. The
page under it goes out of their reach now, as it is of a finger's; they start on Close, and go back to the door the chat was
opened by. On a computer the chat stands beside the page, and the page stays in reach. What the others write is said.

    python3 tests/test_the_chat_takes_the_keys.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CHAT = (ROOT / "web" / "js" / "chat.js").read_text(encoding="utf-8")


def test_every_way_the_room_goes_lets_the_page_go():
    for name in ("function chatReset() {", "function chatClose() {"):
        i = CHAT.index(name)
        body = CHAT[i:CHAT.index("\n}\n", i)]
        assert "if (_chatLet) _chatLet();" in body, (name, "the page under the chat would stay out of reach for good")
    assert CHAT.count("s.remove()") == 2, "another way to take the sheet away has to let the page go too"


def test_in_a_browser_the_keys_go_in_and_come_back():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    by = {"handle": "sam", "name": "", "color": 1, "team": "", "verified": False, "official": False, "founder": False, "following": False, "lv": 1}
    msgs = [{"id": 1, "at": time.time() - 60, "body": "Big stop there", "own": False, "reacts": {}, "mine": "", "by": by}]

    def room(r):
        q = r.request.url
        after = int(q.split("after=")[1].split("&")[0]) if "after=" in q else 0
        r.fulfill(status=200, content_type="application/json", body=json.dumps({
            "room": "nba_401", "t": time.time(), "older": False, "reacts": {}, "plays": {}, "threads": {}, "mine_plays": {},
            "votes": {"home": 0, "away": 0, "mine": "", "open": True}, "here": 2,
            "me": {"signed_in": True, "handle": "kai", "founder": False}, "messages": [m for m in msgs if m["id"] > after]}))

    at = """() => { const a = document.activeElement, s = document.getElementById('gch-sheet');
      return { on: a === document.body ? 'nothing' : s && s.contains(a) ? 'chat' : a.id || a.className, what: a.className, open: !!s,
        held: [...document.body.children].filter((e) => e.inert).length, said: (document.querySelector('.gch-said') || {}).textContent }; }"""
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for size, width in (("phone", 390), ("computer", 1440)):
                    del msgs[1:]
                    page = browser.new_page(viewport={"width": width, "height": 844})
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');"
                                         " localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.route("**/api/chat/room*", room)
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#live", wait_until="load")
                    page.wait_for_function("() => typeof loadRoom === 'function' && document.querySelector('.view.active')", timeout=20000)
                    page.wait_for_timeout(1500)
                    page.evaluate("""async () => { await loadRoom('js/chat.js', 'css/chat.css');
                      chatMount('nba', '401', { home: 'Knicks', away: 'Celtics', home_abbr: 'NYK', away_abbr: 'BOS', status: 'in' });
                      const b = document.createElement('button'); b.id = 'door'; b.textContent = 'Game chat';
                      b.onclick = () => chatOpen(); document.querySelector('.view.active').prepend(b); b.focus(); }""")
                    page.keyboard.press("Enter")
                    page.wait_for_selector("#gch-sheet .gch-msg[data-id='1']", timeout=10000)
                    opened = page.evaluate(at)
                    msgs.append({**msgs[0], "id": 2, "at": time.time(), "body": "What a catch"})
                    page.evaluate("() => chatSchedule(0)")
                    page.wait_for_selector("#gch-sheet .gch-msg[data-id='2']", timeout=10000)
                    later = page.evaluate(at)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(200)
                    closed = page.evaluate(at)
                    # Opened again, and the page is left with the chat still open: nothing stays out of reach.
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(300)
                    page.evaluate("() => { location.hash = '#record'; }")
                    page.wait_for_timeout(1200)
                    got[size] = {"opened": opened, "later": later, "closed": closed, "left": page.evaluate(at), "errors": errors}
                    page.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    ph, pc = got["phone"], got["computer"]
    assert ph["opened"]["on"] == "chat" and "gch-x" in ph["opened"]["what"] and ph["opened"]["held"] > 3, ph["opened"]
    assert pc["opened"]["on"] == "chat" and pc["opened"]["held"] == 0, ("beside the chat the page stays in reach", pc["opened"])
    for size, g in got.items():
        assert g["later"]["said"] == "sam: What a catch", (size, g["later"])
        assert g["closed"]["on"] == "door" and not g["closed"]["open"] and g["closed"]["held"] == 0, (size, g["closed"])
        assert g["left"]["held"] == 0 and not g["left"]["open"], (size, "the page was left, and stayed out of reach", g["left"])
        assert not g["errors"], (size, g["errors"])


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
