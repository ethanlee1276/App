"""The Edge page's picks come before its long notes (web/js/app.js renderBestBets; 30 December 2026).

Two notes stood over the first pick inside its box: how the journal has done, and that our chances are already lowered. On
a 390 px phone the first pick began 914 px down, under the first screen. Both are read under the title's "Why?" now, and it
begins at 703. The box keeps the two lines a reader needs before betting: how many picks there are, with any still riding
from an earlier price, and which odds pull the prices are from.

CONTROL: the page before fails both tests; so do a note left over the picks, a note lost altogether, and one that stands
open. With QB_BROWSER_TESTS=1 the last test looks at the first screen of a phone and opens "Why?"."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _best():
    i = APP.index("async function renderBestBets(")
    return APP[i:APP.index("\nfunction ", i)]


def test_nothing_but_the_count_and_the_prices_stands_over_the_first_pick():
    fn = _best()
    i = fn.index("const picksBlock = picks.length ? `")
    over = fn[i:fn.index("${picks.map(pickRow)", i)]
    assert "journalNote" not in over and "haircut" not in over and "howRead" not in over, over
    assert "tonight — this is the whole list." in over and "ridden.length" in over and "odds pull" in over
    sub = fn[fn.index('<div class="section-title">Qellys’ edge picks'):]
    assert "${howRead}</span></div>" in sub[:300], "they are under the title's Why?, with the rest of what the box is"


def test_on_a_phone_the_first_pick_is_on_the_first_screen_and_why_holds_the_notes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return print("      (skipped: set QB_BROWSER_TESTS=1)")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("      (skipped: no Playwright)")
    import _sweep_boards as SB
    import rendercheck as RC
    from test_a_league_is_told_the_correction_its_picks_carry import BLOB, page as filed
    board = SB.nba()
    for r in board["recommendations"][:4]:
        r.update(quality=84, tier="Core", volatility="steady", stake_units=0.8, stake_basis="quarter Kelly", net_edge=0.012)
    board["odds_status"] = {"at": "6:40 PM ET"}
    rec = json.dumps({"overall": {"settled": 7295, "wins": 4289, "losses": 3006, "roi": 0.032}, "selection_haircut": filed(BLOB)})
    srv, port = RC._serve()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=["--no-sandbox"])
            for w, h, first in ((390, 844, 780), (1280, 860, 560)):
                ctx = br.new_context(viewport={"width": w, "height": h}, is_mobile=w < 900, has_touch=w < 900, service_workers="block")
                g = ctx.new_page()
                g.add_init_script(RC.SWEEP_INIT)

                def route(r):
                    p = r.request.url.split("?")[0].split("/", 3)[-1]
                    if not r.request.url.startswith(f"http://127.0.0.1:{port}/"):
                        return r.abort()
                    if p.startswith("api/billing/status"):
                        return r.fulfill(status=200, content_type="application/json", body=json.dumps(RC.SWEEP_MEMBER))
                    if p.startswith("data/record"):
                        return r.fulfill(status=200, content_type="application/json", body=rec)
                    if p in ("api/nba/recommendations", "data/nba.json"):
                        return r.fulfill(status=200, content_type="application/json", body=json.dumps(board))
                    return r.fulfill(status=200, content_type="application/json", body="{}") if p.startswith(("api/", "data/")) else r.continue_()
                g.route("**/*", route)
                g.goto(f"http://127.0.0.1:{port}/?sport=nba#edge", wait_until="load")
                g.wait_for_selector("#view-edge .hd-pick", timeout=20000)
                g.wait_for_timeout(1200)
                look = """() => { const p = document.querySelector('#view-edge .hd-pick'), s = document.querySelector('#best-bets .section-title .sub');
                  const t = (e) => (e ? e.innerText : '').replace(/\\s+/g, ' ');
                  return {top: Math.round(p.getBoundingClientRect().top + scrollY), sub: s.getClientRects().length ? t(s) : '',
                          over: t(p.parentElement.querySelector('p')),
                          why: t(document.querySelector('#best-bets .why-toggle'))}; }"""
                shut = g.evaluate(look)
                print(f"      {w}: the first pick at {shut['top']} px")
                assert shut["top"] < first, (w, shut)
                assert shut["sub"] == "" and shut["why"].lower() == "why?", (w, shut)
                assert "picks tonight — this is the whole list." in shut["over"] and "6:40 PM ET odds pull" in shut["over"], shut
                g.evaluate("document.querySelector('#best-bets .why-toggle').click()")
                g.wait_for_timeout(200)
                sub = g.evaluate(look)["sub"]
                for words in ("The journal so far: 4289-3006 (+3.2% ROI)", "These chances are already lowered.", "a 55% call is shown as 52.2%"):
                    assert words in sub, (w, words, sub)
                ctx.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
