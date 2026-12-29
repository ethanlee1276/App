"""The page goes straight to its place (29 December 2026).

The sheet used to say `html { scroll-behavior: smooth }`, so every scroll of the site's own that did not say otherwise
glided, and most of them only put the page back where it was. Measured on a phone, 847 px down the board: closing the
More sheet or any pop-up showed the page's top and slid back down over 29 frames, half a second, every time. Opening a
coin from row 40 of the list slid up over 51 frames, and going back landed on row 1. What these hold:

  * the root carries no scroll-behavior of its own, on any sheet: a jump that should glide says `behavior: "smooth"`;
  * in a browser (QB_BROWSER_TESTS=1): a sheet or a pop-up closing half way down a page leaves it there from the next
    frame; a coin opens at its top; the way back lands on the row it was opened from, and both without asking the
    network again while the board in hand is fresh.

    QB_BROWSER_TESTS=1 python3 tests/test_the_page_goes_straight_to_its_place.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
CSS = ROOT / "web" / "css"

COINS = [{"id": f"coin-{k}", "sym": f"C{k}", "name": f"Coin {k}", "kind": "coin", "rank": k, "price": 100.0 / k,
          "mcap": 9e11 / k, "vol": 3e10, "chg_1h": .1, "chg_24h": -3.0, "chg_7d": 7.7, "chg_30d": -18.2, "chg_1y": -44.8,
          "chart": False, "cats": []} for k in range(1, 101)]

#: Does `go`, then notes every place the page stood in over the next 45 frames.
WALK = """async (go) => {
  const at = [Math.round(scrollY)];
  go();
  for (let i = 0; i < 45; i++) {
    await new Promise(requestAnimationFrame);
    const y = Math.round(scrollY);
    if (y !== at[at.length - 1]) at.push(y);
  }
  return at;
}"""


def _rules(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return re.findall(r"([^{}]+)\{([^{}]*)\}", css)


def test_the_root_never_glides_by_itself():
    seen = 0
    for sheet in sorted(CSS.glob("*.css")):
        for sel, body in _rules(sheet.read_text(encoding="utf-8")):
            if "scroll-behavior" not in body:
                continue
            seen += 1
            assert "smooth" not in body, f"{sheet.name}: {sel.strip()} glides every scroll that does not say otherwise"
    assert seen, "the reduced-motion rule is gone too: this reads nothing"


def _run(use, hash_="#crypto", width=390, height=844, touch=True):
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    board = json.dumps({"updated": 1798474553, "coins": COINS, "reads": {}, "news": [], "categories": []})
    asked = []

    def route(r):
        u = r.request.url
        if not u.startswith(base):
            return r.abort()
        if "crypto.json" in u:
            asked.append(u)
            return r.fulfill(status=200, content_type="application/json", body=board)
        if "/api/billing/status" in u:
            return r.fulfill(status=200, content_type="application/json", body='{"billing": false, "entitled": true}')
        return r.continue_()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            page = browser.new_context(viewport={"width": width, "height": height}, is_mobile=touch, has_touch=touch,
                                       service_workers="block").new_page()
            page.route("**/*", route)
            page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done')}catch(e){}")
            page.goto(base + hash_, wait_until="load")
            try:
                use(page, asked)
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_a_sheet_or_a_pop_up_closing_leaves_the_page_where_it_was():
    def use(page, _asked):
        for _ in range(100):
            if page.evaluate("document.documentElement.scrollHeight > innerHeight + 900"):
                break
            page.wait_for_timeout(100)
        for name, open_, shut in (("the More sheet", "moreSheetOpen(true)", "moreSheetOpen(false)"),
                                  ("a pop-up", "lockScroll(true)", "lockScroll(false)")):
            page.evaluate("window.scrollTo({ top: 700, behavior: 'instant' })")
            page.wait_for_timeout(150)
            was = page.evaluate("Math.round(scrollY)")
            assert was > 500, (name, "the page is too short to tell", was)
            page.evaluate(open_)
            page.wait_for_timeout(320)
            assert page.evaluate("Math.round(scrollY)") == 0, (name, "the page is not held")
            at = page.evaluate(f"async () => ({WALK})(() => {shut})")
            assert at == [0, was], (name, "it slid back", at)
    _run(use, "#features")


def _coin(row):
    def use(page, asked):
        for _ in range(120):
            if page.evaluate("(s) => !!document.querySelector(s)", row):
                break
            page.wait_for_timeout(100)
        page.wait_for_timeout(300)
        page.evaluate("(s) => document.querySelector(s).scrollIntoView({ block: 'center', behavior: 'instant' })", row)
        page.wait_for_timeout(150)
        was, n = page.evaluate("Math.round(scrollY)"), len(asked)
        assert was > 1500, ("the row is too near the top to tell", was)
        at = page.evaluate(f"async (s) => ({WALK})(() => document.querySelector(s).click())", row)
        assert at == [was, 0] and page.evaluate("location.hash") == "#crypto/coin-40", ("it slid to the coin's top", at)
        assert "Coin 40" in page.evaluate("document.querySelector('.view.active').innerText")
        at = page.evaluate(f"async () => ({WALK})(() => history.back())")
        assert page.evaluate("location.hash") == "#crypto" and at[-1] == was and len(at) <= 3, ("not back on the row", at, was)
        assert len(asked) == n, ("it waited for the network for a board it had", asked[n:])
        # The reader's own link back, from a coin opened half way down, lands on the same row.
        page.evaluate("(s) => document.querySelector(s).click()", row)
        page.wait_for_timeout(200)
        at = page.evaluate(f"async () => ({WALK})(() => document.querySelector('.view.active .cx-back').click())")
        assert at[-1] == was, ("the link back lost the row", at, was)
    return use


def test_a_coin_opens_at_its_top_and_the_way_back_is_its_row():
    _run(_coin('.view.active a.cx-prow[href="#crypto/coin-40"]'))
    _run(_coin('.view.active tr.cx-row[data-cx-go="coin-40"]'), width=1280, height=900, touch=False)


def test_a_board_that_is_not_the_readers_or_is_old_is_asked_for_again():
    def use(page, asked):
        for _ in range(120):
            if page.evaluate("typeof CX !== 'undefined' && !!CX.board"):
                break
            page.wait_for_timeout(100)
        n = len(asked)
        page.evaluate("renderCrypto()")
        assert len(asked) == n, "a fresh board was asked for again"
        for why, set_ in (("old", "CX.boardAt -= CX_POLL_MS"), ("another reader's", "CX.boardWho = 'someone|false'"),
                          ("the poll's own", "0")):
            page.evaluate(f"(async () => {{ {set_}; await renderCrypto({'true' if 'poll' in why else ''}); }})()")
            assert len(asked) == n + 1, (why, "was not asked for", asked[n:])
            n = len(asked)
    _run(use)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} tests passed.")
