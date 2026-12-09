"""The Edge page's placeholders stand where its picks land (app.js showSkeleton, renderBestBets).

Found 9 December 2026, measuring the new chart on the Edge page: on a throttled desktop (4x CPU, 150 ms, 2 Mbps) the
page jumped 0.26 when its board landed, two loads in three. The six placeholder cards were drawn into the grid
(#cards), but the page's picks are drawn into the box above it (#best-bets, after the record), and the grid ends empty
on a board whose picks the box carries. So the box landing pushed 936 px of placeholders off the screen, and the grid
dropped them a moment later. Now the box holds the placeholders and the grid starts empty: 0.0008 to 0.0012 in three
loads of three on the same desktop, 0.0047 on a phone, 0 on a two-pick board. What is held here:
  * showSkeleton draws the placeholders into #best-bets and empties #cards;
  * in a browser (QB_BROWSER_TESTS=1): while the board is on its way, the box holds the six placeholders and the grid
    nothing; once it lands, the box holds the picks; and a throttled desktop load moves under 0.1.

Run directly: `python3 tests/test_the_edge_placeholders_stand_where_the_picks_land.py` (QB_BROWSER_TESTS=1 for the
browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

OBS = r"""
try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_welcome_v1', '1'); } catch (e) {}
window.__cls = 0;
new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; })
  .observe({type: 'layout-shift', buffered: true});
"""
STATE = r"""() => { const bb = document.querySelector('#view-edge #best-bets'), c = document.querySelector('#view-edge #cards');
  return {bbSkel: bb.querySelectorAll('.skeleton-card').length, bbText: (bb.textContent || '').trim().length,
          cards: c.children.length, cardsSkel: c.querySelectorAll('.skeleton-card').length}; }"""


def test_the_placeholders_go_in_the_box_and_the_grid_starts_empty():
    i = APP.index("function showSkeleton()")
    fn = APP[i:APP.index("\n}\n", i)]
    assert 'document.getElementById("best-bets")' in fn and "skeleton-card" in fn
    assert 'const host = document.getElementById("cards");\n  if (host) host.innerHTML = "";' in fn


def test_in_a_browser_the_box_holds_the_placeholders_and_the_board_lands_still():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    from test_the_first_screen_holds_still import _board
    b = _board()
    for i, r in enumerate(b["recommendations"]):
        r["logs"] = [{"week": 10 - k, "opponent": "NE", "home": k % 2 == 0, "value": 40 + 3 * ((k * 7 + i) % 9)}
                     for k in range(8)]
        r["recent_values"] = [g["value"] for g in r["logs"]]
        r.update(edge=0.06, ev_per_unit=0.08, has_market=True)
    body = json.dumps(b)
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            # 1. While the board is on its way: the box holds the placeholders, the grid nothing.
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
            page = ctx.new_page()
            page.add_init_script(OBS)
            held = []
            page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
            page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                page.route(pat, lambda r: held.append(r))
            page.goto(base + "/index.html?sport=nfl#edge", wait_until="load")
            page.wait_for_timeout(1500)
            before = page.evaluate(STATE)
            for r in held:
                r.fulfill(status=200, content_type="application/json", body=body)
            page.wait_for_selector("#view-edge #best-bets .section-title", timeout=15000)
            page.wait_for_timeout(800)
            after = page.evaluate(STATE)
            ctx.close()
            # 2. A throttled desktop load moves under 0.1 (0.26 two loads in three before).
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
            page = ctx.new_page()
            page.add_init_script(OBS)
            cdp = ctx.new_cdp_session(page)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            cdp.send("Network.enable")
            cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                                                          "downloadThroughput": 2e6, "uploadThroughput": 1e5})
            page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
            page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
            page.goto(base + "/index.html?sport=nfl#edge", wait_until="load")
            page.wait_for_timeout(9000)
            cls = page.evaluate("window.__cls")
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()
    assert before["bbSkel"] == 6 and before["cards"] == 0, before
    assert after["bbSkel"] == 0 and after["bbText"] > 0 and after["cardsSkel"] == 0, after
    assert cls < 0.1, cls


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
