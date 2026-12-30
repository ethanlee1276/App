"""The sign-up's steps, for somebody who hears them or walks them with the keys (30 December 2026, the access audit).

A stranger meets four first screens, the form, then "Follow your teams" and "You're in", all drawn in place of one another
in one view. Continue changed the screen without a word; and once a step had other buttons, the keys were put on whatever
now stood where the last button had: "Create your free account" left them on Log in, "Create account" on Skip for now, and
Done on "Continue with the free account", one more Enter from choosing it unread. js/motion.js now says each first screen,
and gives a new step the keys at its title (each title is a page of its own there: whKey).

    python3 tests/test_the_sign_ups_steps_are_said.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MOTION = (ROOT / "web" / "js" / "motion.js").read_text(encoding="utf-8")


def test_the_words_have_a_place_the_sign_up_shows():
    """Behind the wall the top bar is gone (body.walled), and with it anything said from inside it."""
    assert "document.body.append(_whSaid);" in MOTION
    assert MOTION.index("  whStep(view);") < MOTION.index("  whArrive(view);")


def test_in_a_browser_each_step_is_said_and_takes_the_keys():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    joined = {"in": False}

    def answer(route):
        path = route.request.url[len(base):].split("?")[0]
        if path == "/api/account/signup":
            joined["in"] = True
        told = {"/api/billing/status": {"paywall": True, "account_wall": True, "entitled": False, "signed_in": joined["in"], "plans": []},
                "/api/account/me": {"signed_in": joined["in"], "email": "new@example.com" if joined["in"] else None},
                "/api/account/signup": {"ok": True, "email": "new@example.com"}}.get(path, {})
        route.fulfill(status=200, content_type="application/json", body=json.dumps(told))

    walk = []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
                page.route("**/api/**", answer)
                page.goto(f"{base}/", wait_until="load")
                page.wait_for_selector(".wi-go", timeout=20000)
                page.wait_for_function("() => typeof hearPage === 'function' && document.querySelector('.hp-said')", timeout=20000)
                page.wait_for_timeout(700)
                at = """() => { const a = document.activeElement, said = document.querySelector('.hp-said');
                  return { on: !a || a === document.body ? 'nothing' : a.tagName, words: a ? a.textContent.replace(/\\s+/g, ' ').trim().slice(0, 40) : '',
                    said: said.textContent, heard: said.getClientRects().length > 0 && !said.closest('[inert], [hidden]'),
                    title: document.querySelector('.view.active h1').textContent.trim() }; }"""

                def press(what):
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(900)
                    walk.append((what, page.evaluate(at)))

                page.focus(".wi-go")
                for what in ("second", "third", "fourth", "form"):
                    press(what)
                page.fill("#view-signup .acct-email", "new@example.com")
                page.fill("#view-signup .acct-pw", "a-long-enough-word")
                page.fill("#view-signup .acct-pw2", "a-long-enough-word")
                page.fill("#view-signup .acct-handle", "newbie77")
                page.check("#view-signup .acct-age")
                page.focus('#view-signup [data-act="acctAuth"][data-arg="signup"]')
                page.keyboard.press("Enter")
                page.wait_for_selector(".fol-team", timeout=10000)
                page.wait_for_timeout(900)
                walk.append(("follow", page.evaluate(at)))
                page.focus(".fol-team >> nth=3")
                press("a team")
                page.focus('[data-fol="save"]')
                page.keyboard.press("Enter")
                page.wait_for_selector(".ps-step", timeout=10000)
                page.wait_for_timeout(900)
                walk.append(("in", page.evaluate(at)))
            finally:
                browser.close()
    finally:
        srv.shutdown()
    got = dict(walk)
    for what, lead in (("second", "Every play has its own thread. "), ("third", "Every game has a room. "), ("fourth", "Every pick, graded in public. ")):
        s = got[what]
        assert s["said"].startswith(lead) and len(s["said"]) > len(lead) + 20 and s["heard"], ("a first screen came without a word", what, s)
        assert s["on"] == "BUTTON" and s["words"] in ("Continue", "Create your free account"), ("the keys left the way on", what, s)
    for what in ("form", "follow", "in"):
        s = got[what]
        assert s["on"] == "H1" and s["title"].startswith(s["words"][:30]), ("a new step, and the keys on whatever stood there", what, s)
    assert len({got[w]["title"] for w in ("fourth", "form", "follow", "in")}) == 4, "four steps, four titles"
    assert got["a team"]["on"] == "BUTTON" and got["a team"]["title"] == got["follow"]["title"], ("choosing a team threw the keys off it", got["a team"])
    assert not errors, errors


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
