"""A tap on a parlay's card on the Parlays page opens why it was picked: each leg's reasons, then why the legs go together
(web/js/bestparlays.js bpWhyHTML; 28 December 2026).

The owner: "you should be able to click on these parlays and when you do it will give you a more in depth reasoning on why
the legs themselves work along side why the legs work with each other". What these hold, in a browser (QB_BROWSER_TESTS=1):

  * every card, a game's own ticket and an SGPX one, carries it closed, and a tap on the card opens and closes it;
  * it has every reason each leg came with, what the legs do for each other, and the ticket's own risks;
  * the card's Bet it and its other buttons do their own job and never open it; one left open is open after a redraw.

    python3 tests/test_a_tap_on_a_parlay_says_why.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def test_the_tickets_carry_what_the_page_says():
    import test_sgpx_leaves_the_parlay_pages_at_its_first_start as T
    now = dt.datetime.now(dt.timezone.utc)
    b = T._board(now, now + dt.timedelta(hours=1))
    ts = [t for g in b["game_parlays"]["games"] for k in ("twos", "threes") for t in g.get(k) or []]
    assert ts and all({"links", "independent", "joint", "script", "caveats"} <= set(t) for t in ts)
    assert any(l.get("why") for t in ts for l in t["legs"])


def test_in_a_browser_a_tap_opens_the_reasons():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    import test_sgpx_leaves_the_parlay_pages_at_its_first_start as T
    now = dt.datetime.now(dt.timezone.utc)
    b = T._board(now, now + dt.timedelta(hours=2))
    t = b["sgpx"]["slots"][0]["props2"][3]
    t.update(independent=t["joint"], links=[], caveats=["Later P0 is listed questionable"])
    t["legs"][0]["why"] = ["A first reason", "A second reason"]
    for g in b["game_parlays"]["games"]:
        for k in ("twos", "threes"):
            for x in g.get(k) or []:
                x["links"], x["joint"], x["independent"] = ["one passing game feeds both"], 0.5, 0.44
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block",
                                           device_scale_factor=2).new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                base = f"http://127.0.0.1:{port}/"
                page.route("**/*", T._routes(base, json.dumps(b)))
                page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="load")
                page.wait_for_selector("#bestparlays-body .bp-card .bp-more-why", state="attached", timeout=15000)
                assert page.evaluate("[...document.querySelectorAll('#bestparlays-body .bp-card')].every((c) => "
                                     "c.querySelectorAll('.bp-more-why:not([open])').length === 1)")
                box = '#bestparlays-body [data-subgroup="all"] '
                own, sgpx = page.locator(box + ".bp-card.tier-top, " + box + ".bp-card.tier-strong, " + box
                                         + ".bp-card.tier-rest, " + box + "[class*='bp-card tier-']").first, \
                    page.locator(box + ".bp-card", has_text="Later P0").first
                own.locator(".bp-head").click()
                said = own.locator(".bp-more-why[open]").inner_text(timeout=3000)
                assert "Why each leg" in said and "Why they go together" in said, said
                assert "one passing game feeds both" in said and "They help each other" in said and "44%" in said, said
                if os.environ.get("QB_SHOT"):
                    own.screenshot(path=os.environ["QB_SHOT"])
                own.locator(".bp-head").click()
                assert own.locator(".bp-more-why[open]").count() == 0, "a second tap closes it"
                sgpx.locator(".bp-legs li").first.click()
                said = sgpx.locator(".bp-more-why[open]").inner_text(timeout=3000)
                for w in ("A first reason", "A second reason", "Our numbers alone picked this one", "from a different game",
                          "What could go wrong", "Later P0 is listed questionable"):
                    assert w in said, (w, said)
                page.evaluate("renderBestParlays()")
                # Waited for, not slept on: the redraw reads the board again, which a busy box can take a while over.
                sgpx.locator(".bp-more-why[open]").wait_for(state="attached", timeout=8000)
                own.locator(".betit, .bp-bet button, .bp-acts summary").first.click()
                page.wait_for_timeout(200)
                assert own.locator(".bp-more-why[open]").count() == 0, "Bet it is its own button"
                # A redraw in the same breath as the tap (28 December 2026: the browser says "toggle" a moment later, so a
                # redraw landing between the two shut the card again).
                kept = page.evaluate("""() => { const card = document.querySelector('#bestparlays-body .bp-card');
                  const key = card.querySelector('.bp-more-why').dataset.bpWhy; _bpWhyOpen.delete(key);
                  card.querySelector('.bp-more-why').open = false; card.querySelector('.bp-head').click();
                  return _bpWhyOpen.has(key); }""")
                assert kept, "remembered at the tap, not a moment after it"
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
