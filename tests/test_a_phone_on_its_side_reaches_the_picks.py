"""A phone on its side reaches the picks (DESIGN_QUEUE, "A phone on its side gets to the picks in its first screen";
the owner's yes to the December audit's taste items, 9 December 2026: "I say yes to everything if you think
everything improves the site").

At 844 x 390 a member's Most Likely opened on the top bar, the league row, the venue band, the page's hero card, a
two-line legend, the chips and the board's bar and chips in wrapped rows: the first pick sat at 847 px, 2.2 screens
down (849 at 932 x 430; 515 at 667 x 375; 532 at 568 x 320). The board's phone layout, every row one line that
scrolls sideways, stopped at 760 px wide, and a phone on its side is wider. Now a short screen of any width (a height
query) wears it too, the art stands aside, and two lines that repeat what is beside them step aside: the legend
("How it's ranked" opens the same) and "Showing 16 picks" (the tier chips' counts). After: 370 at 844 x 390, the
foot of the first screen; 371 at 932 x 430, its first line showing; 383 at 667 x 375 and 568 x 320. What is held:
  * the short-landscape rule hides the art and the two repeated lines, and the board's two phone blocks name it;
  * in a browser (QB_BROWSER_TESTS=1): at 844 x 390 and 932 x 430 the first pick starts inside the first screen;
    held upright (CONTROL), a phone's Most Likely keeps its legend.

Run directly: `python3 tests/test_a_phone_on_its_side_reaches_the_picks.py` (QB_BROWSER_TESTS=1 for the browser)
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
SHORT = "(orientation: landscape) and (max-height: 500px)"

MEASURE = r"""() => {
  const v = document.querySelector('.view.active');
  const card = v && v.querySelector('.ob-card');
  const shown = (sel) => { const el = v && v.querySelector(sel); return !!el && getComputedStyle(el).display !== 'none'; };
  return {first: card ? card.getBoundingClientRect().top + scrollY : null, vh: innerHeight,
          legend: shown('.board-legend'), hero: shown('.ob-hero')};
}"""


def test_a_short_screen_wears_the_boards_phone_layout_and_the_art_stands_aside():
    rule = "@media " + SHORT + " {\n  .ob-hero, .venue-band, .board-legend, .ob-showing { display: none; }\n}"
    assert rule in CSS
    assert CSS.count("@media (max-width: 760px), " + SHORT + " {") == 2, "both of the board's phone blocks"


def _open(page, base, data, me):
    from engine import lightboard as LB
    import rendercheck as RC

    def payload(name):
        f = data / name
        if f.exists():
            return f.read_text()
        tail = LB.SUFFIX + ".json"
        full = data / (name[:-len(tail)] + ".json") if name.endswith(tail) else None
        if full is not None and full.exists():
            return json.dumps(LB.light(json.loads(full.read_text())))
        return None

    def api(route):
        path = route.request.url[len(base):].split("?")[0]
        if path.startswith("/api/billing/status"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(RC.SWEEP_MEMBER))
        if path.startswith("/api/account/me"):
            return route.fulfill(status=200, content_type="application/json", body=me)
        body = payload(path.rsplit("/", 1)[-1]) if path.startswith("/api/board/") else None
        lg = re.fullmatch(r"/api/(?:(\w+)/)?recommendations", path)
        if body is None and lg:                             # a member's board, as the app asks for it
            body = payload(RC.SWEEP_BOARDS.get(lg.group(1) or "nfl", ""))
        return route.fulfill(status=200, content_type="application/json", body=body if body is not None else "{}")

    def board(route):
        body = payload(route.request.url[len(base):].split("?")[0].rsplit("/", 1)[-1])
        if body is not None:
            return route.fulfill(status=200, content_type="application/json", body=body)
        return route.continue_()
    page.add_init_script(RC.SWEEP_INIT)
    page.route(base + "/api/**", api)
    page.route(base + "/data/**", board)
    page.goto(base + "/?sport=nba#likely")
    page.wait_for_selector(".view.active .ob-card", timeout=20000)
    page.wait_for_timeout(800)
    return page.evaluate(MEASURE)


def test_in_a_browser_the_first_pick_starts_in_the_first_screen_held_sideways():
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
                for w, h in ((844, 390), (932, 430), (390, 844)):
                    ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True,
                                        device_scale_factor=1, service_workers="block")
                    got[(w, h)] = _open(ctx.new_page(), base, data, me)
                    ctx.close()
                b.close()
        finally:
            srv.shutdown()
    for shape in ((844, 390), (932, 430)):
        g = got[shape]
        assert g["first"] is not None and g["first"] < g["vh"], (shape, g)
        assert not g["legend"] and not g["hero"], (shape, g)
    assert got[(390, 844)]["legend"], ("CONTROL: held upright a phone keeps its legend", got[(390, 844)])


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
