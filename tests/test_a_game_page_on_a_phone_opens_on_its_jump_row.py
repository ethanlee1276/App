"""A game page on a phone reaches its jump row in the first screen (DESIGN_QUEUE; the owner's yes to the December
audit's taste items, 9 December 2026: "I say yes to everything if you think everything improves the site").

On a 390 x 844 phone a member's NBA game drew the score and its lines, then the markets' two panels (win chance on
every market, 170 px; where the money is going, 315 px) inside the hero, so the jump row (Sim game, the scan, Edge
picks, long shots: the books' event-page segments, which they keep at the top) started 1.4 screens down, at 1,176 px
on the sweep's board with both panels on its first game (1,330 on the audit's boards). On a phone the row now comes
straight after the hero and the panels after it, in a card of their own: the row at 670 px, inside the first screen,
the hero 394 px tall instead of 900. A wider screen keeps the panels beside the lines (1440: unchanged). What is held:
  * on a phone (app.js isPhone) the game page draws the markets after its jump row, elsewhere inside the hero;
  * in a browser (QB_BROWSER_TESTS=1): at 390 x 844 the jump row starts in the first screen and before the markets'
    card, and no panel sits in the hero; at 1440 x 900 (CONTROL) the panels sit in the hero and no card is drawn.

Run directly: `python3 tests/test_a_game_page_on_a_phone_opens_on_its_jump_row.py` (QB_BROWSER_TESTS=1 for the browser)
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")

MEASURE = r"""() => {
  const v = document.querySelector('.view.active');
  const top = (sel) => { const el = v && v.querySelector(sel); return el ? el.getBoundingClientRect().top + scrollY : null; };
  return {vh: innerHeight, jump: top('.gp-jump'), card: top('.gp-markets'), money: top('.gp-money'),
          inHero: !!(v && v.querySelector('.gp-hero .gp-crowd, .gp-hero .gp-money'))};
}"""


def test_on_a_phone_the_markets_come_after_the_jump_row():
    assert "const marketsAfter = isPhone() && !!(gpCrowd || gpMoney);" in DETAIL
    assert '${marketsAfter ? "" : gpCrowd + gpMoney}' in DETAIL
    i = DETAIL.index("${gpJumpHTML([")
    after = DETAIL[i:DETAIL.index("${simOn ? simButtonHTML(g)", i)]
    assert '${marketsAfter ? `<div class="card gp-markets">${gpCrowd}${gpMoney}</div>` : ""}' in after


def test_in_a_browser_a_phone_opens_on_the_jump_row_and_a_desktop_keeps_the_markets_by_the_lines():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import _sweep_boards as SB
    import rendercheck as RC
    from engine import lightboard as LB
    got = {}
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)
        SB.write(data)
        board = json.loads((data / "nba.json").read_text())
        g = board["games"][0]
        g["crowd"] = {"kalshi": 0.56, "polymarket": 0.57, "books": 0.54, "gap_pts": 1.2,
                      "at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        g["money"] = {"ml": {"away": 0.38, "home": 0.62, "away_bets": 0.44, "home_bets": 0.56, "usd": 128400, "n": 3410},
                      "total": {"line": 228.5, "over": 0.58, "under": 0.42, "over_bets": 0.61, "under_bets": 0.39,
                                "usd": 40300, "n": 1215}, "venues": ["Kalshi", "Polymarket"]}
        (data / "nba.json").write_text(json.dumps(board))
        hsh = RC._fill("game/{game}", "sport=nba", str(data))

        def payload(name):
            f = data / name
            if f.exists():
                return f.read_text()
            tail = LB.SUFFIX + ".json"
            full = data / (name[:-len(tail)] + ".json") if name.endswith(tail) else None
            if full is not None and full.exists():
                return json.dumps(LB.light(json.loads(full.read_text())))
            return None
        srv, port = RC._serve()
        base = f"http://127.0.0.1:{port}"
        me = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"})

        def api(route):
            path = route.request.url[len(base):].split("?")[0]
            if path.startswith("/api/billing/status"):
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(RC.SWEEP_MEMBER))
            if path.startswith("/api/account/me"):
                return route.fulfill(status=200, content_type="application/json", body=me)
            body = payload(path.rsplit("/", 1)[-1]) if path.startswith("/api/board/") else None
            lg = re.fullmatch(r"/api/(?:(\w+)/)?recommendations", path)
            if body is None and lg:
                body = payload(RC.SWEEP_BOARDS.get(lg.group(1) or "nfl", ""))
            return route.fulfill(status=200, content_type="application/json", body=body if body is not None else "{}")

        def files(route):
            body = payload(route.request.url[len(base):].split("?")[0].rsplit("/", 1)[-1])
            if body is not None:
                return route.fulfill(status=200, content_type="application/json", body=body)
            return route.continue_()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                for w, h, phone in ((390, 844, True), (1440, 900, False)):
                    ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone,
                                        device_scale_factor=1, service_workers="block")
                    page = ctx.new_page()
                    page.add_init_script(RC.SWEEP_INIT)
                    page.route(base + "/api/**", api)
                    page.route(base + "/data/**", files)
                    page.goto(base + "/?sport=nba#" + hsh)
                    page.wait_for_selector(".view.active .gp-jump", timeout=20000)
                    page.wait_for_selector(".view.active .gp-money", state="attached", timeout=20000)
                    page.wait_for_timeout(600)
                    got[w] = page.evaluate(MEASURE)
                    ctx.close()
                b.close()
        finally:
            srv.shutdown()
    ph = got[390]
    assert ph["jump"] is not None and ph["jump"] < ph["vh"], ph
    assert ph["card"] is not None and ph["jump"] < ph["card"] and not ph["inHero"], ph
    dk = got[1440]
    assert dk["inHero"] and dk["card"] is None and dk["money"] < dk["jump"], ("CONTROL: a desktop keeps them by the lines", dk)


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
