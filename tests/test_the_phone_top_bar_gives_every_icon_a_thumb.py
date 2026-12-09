"""The phone top bar gives every icon a thumb's box (DESIGN_QUEUE, "The phone top bar's icons get a 44 px box each";
the owner's yes to the December audit's taste items, 9 December 2026: "I say yes to everything if you think
everything improves the site").

Under 381 px six controls and the mark shared 320 px: each icon was drawn at 30 and reached 36, and the freshness
stamp ("Updated 2s · LIVE", which says what the Record's own "updated" line says) took the room. Measured with the
sweep's own finger (four probes 21 px out from a control's middle must all land on it), as a member on the NBA board:
at 320 and 375 the way home, the inbox and the account button missed before; after, every control owns all four.
The same measure found a second fault on the wider phones: the icon row clips its overflow, and where the stamp sits
on one line (414 and 760 px) the row is 34 tall, so every icon's reach was cut to 34 up and down; the row now holds
5 px above and below its icons. What is held here:
  * under 381 px a fresh stamp gives way and the icon row's gap is 10, so neighbours' reach meets and never covers;
  * a stale or failing stamp is a warning and stays, and the controls shrink around it as they did (CONTROL);
  * in a browser (QB_BROWSER_TESTS=1): at 320, 360 and 375 every top bar control owns its four probes, with nothing
    past the screen; stale at 320 the stamp shows and nothing runs off; at 414 and 760 every icon owns its probes
    up and down.

Run directly: `python3 tests/test_the_phone_top_bar_gives_every_icon_a_thumb.py` (QB_BROWSER_TESTS=1 for the browser)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")

PROBE = r"""(stale) => {
  if (stale) { const lr = document.getElementById('live-refresh'); lr.classList.add('stale'); lr.style.visibility = 'visible'; }
  const out = [];
  for (const el of document.querySelectorAll('.topbar :is(.menu-toggle, .brand-home, .meta-ico, .mode-pill, .theme-toggle, #live-refresh)')) {
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    if (s.display === 'none' || s.visibility === 'hidden' || r.width < 1) continue;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const own = [[-21, 0], [21, 0], [0, -21], [0, 21]].map(([dx, dy]) => {
      const t = document.elementFromPoint(cx + dx, cy + dy); return !!t && (t === el || el.contains(t)); });
    out.push({id: el.id || String(el.className), own, right: r.right});
  }
  return {sw: document.documentElement.scrollWidth, vw: innerWidth, out};
}"""


def test_a_fresh_stamp_gives_way_under_381_and_a_stale_one_stays():
    i = CSS.index("THE FRESHNESS STAMP GIVES WAY FIRST")
    block = CSS[i:CSS.index("@media (max-width: 380px) {", i) + 600]
    assert ".live-refresh:not(.stale, .failing) { display: none; }" in block
    assert ".slate-meta { gap: 10px; }" in block, "neighbours' reach meets in a 10 px gap and never covers"
    assert ".topbar:has(.live-refresh:is(.stale, .failing)) :is(.meta-ico, .logo) { width: 30px; height: 30px; }" in block
    assert re.search(r"@media \(pointer: coarse\) and \(max-width: 760px\) \{\s*\.topbar \.slate-meta \{ padding: 5px; "
                     r"margin: -5px; \}", CSS), "the icon row holds 5 px above and below its icons"


def test_in_a_browser_every_control_on_the_phone_bar_owns_a_thumbs_box():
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
    got = {}
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)
        SB.write(data)
        srv, port = RC._serve()
        base = f"http://127.0.0.1:{port}"
        me = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"})
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                for w, stale in ((320, False), (360, False), (375, False), (414, False), (760, False), (320, True)):
                    ctx = b.new_context(viewport={"width": w, "height": 700}, is_mobile=True, has_touch=True,
                                        device_scale_factor=1, service_workers="block")
                    page = ctx.new_page()
                    page.add_init_script(RC.SWEEP_INIT)

                    def api(route):
                        path = route.request.url[len(base):].split("?")[0]
                        if path.startswith("/api/billing/status"):
                            return route.fulfill(status=200, content_type="application/json",
                                                 body=json.dumps(RC.SWEEP_MEMBER))
                        if path.startswith("/api/account/me"):
                            return route.fulfill(status=200, content_type="application/json", body=me)
                        f = data / path.rsplit("/", 1)[-1]
                        return route.fulfill(status=200, content_type="application/json",
                                             body=f.read_text() if f.exists() else "{}")

                    def board(route):
                        f = data / route.request.url[len(base):].split("?")[0].rsplit("/", 1)[-1]
                        if f.exists():
                            return route.fulfill(status=200, content_type="application/json", body=f.read_text())
                        return route.continue_()
                    page.route(base + "/api/**", api)
                    page.route(base + "/data/**", board)
                    page.goto(base + "/?sport=nba#recommended")
                    page.wait_for_selector(".topbar #nav-acct", state="visible", timeout=15000)
                    page.wait_for_timeout(1200)
                    got[(w, stale)] = page.evaluate(PROBE, stale)
                    ctx.close()
                b.close()
        finally:
            srv.shutdown()
    for w in (320, 360, 375):
        g = got[(w, False)]
        assert g["sw"] <= g["vw"], (w, g["sw"])
        ids = [c["id"] for c in g["out"]]
        assert "live-refresh" not in ids and {"menu-toggle", "brand-home", "nav-msg", "mode-switch", "nav-acct"} <= set(ids), (w, ids)
        assert all(all(c["own"]) for c in g["out"]), (w, [(c["id"], c["own"]) for c in g["out"] if not all(c["own"])])
    # CONTROL: stale at 320 the warning stays on the bar and nothing runs off the screen.
    g = got[(320, True)]
    assert "live-refresh" in [c["id"] for c in g["out"]] and g["sw"] <= g["vw"] and max(c["right"] for c in g["out"]) <= 320
    for w in (414, 760):
        icons = [c for c in got[(w, False)]["out"] if c["id"].startswith("nav-") or c["id"] == "mode-switch"]
        assert icons and all(c["own"][2] and c["own"][3] for c in icons), (w, [(c["id"], c["own"]) for c in icons])


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
