"""In the top bar our name never runs under a button.

30 December 2026: on an iPad held upright (768 and 810 px, the two most common) "QELLYS BOOK" ran under the "Ask Qellys"
button. The mark's box may shrink there, but the name does not wrap, so its words stood outside the box: 30 px of them
under the button for a member at 768, and the whole word BOOK for somebody signed out, who has "Get picks" on the bar
too, up to 900 px wide. Part of the button then opened the home page. Now the name is a size smaller from 761 to 900 px,
and for somebody signed out Ask goes to its mark alone, as it does from 1280 to 1599.
CONTROL: with the two rules taken out the browser half fails at 761, 768, 790 and 810 px for a member and at every
width asked for somebody signed out.

The same day, on an iPad that shares its screen (561 to 655 px): once the bar's chip says what it says on a real night
("Updated 59m · LIVE", which this test's empty page never drew), the name lay under the messages or the search button,
46 px of it at 600. The name goes away up to 660 px now, as it did up to 560. The owner's phone opened upright is 669.
With those words the upright iPad had it again: 26 px of the name under the Ask button at 761 and 21 at 768 beside "Get
picks", 8 and 2 for a member. There the update time gives way beside "Get picks", as it does on a phone, and the bar's
gaps are 7 px instead of 10.
CONTROL: with the old 560 the browser half fails at 561, 575, 600, 620, 640, 655 and 660 px; without the iPad's rule at
761, 768 and 790 px.

Run directly: `python3 tests/test_the_name_never_runs_under_a_button.py` (QB_BROWSER_TESTS=1 for the browser)
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")

#: Every word the name draws, and every control of the bar that is on the screen, by the words' own edges.
JS = """([up, chip]) => {
  document.getElementById("nav-up").hidden = !up;
  const el = document.getElementById("live-refresh");
  if (chip) { el.hidden = false; el._chipHTML = el.innerHTML = chip; }
  const r = document.createRange(); r.selectNodeContents(document.querySelector(".brand-words h1"));
  const name = r.getBoundingClientRect(), hits = [];
  const over = document.documentElement.scrollWidth - innerWidth;
  if (!name.width) return { name: 0, hits, over };
  for (const e of document.querySelectorAll(".topbar button, .topbar a, .topbar input")) {
    const b = e.getBoundingClientRect();
    const s = getComputedStyle(e);                         // "Skip to the page" is on the screen only while the keys stand on it
    if (e.id === "brand-home" || !b.width || !b.height || s.visibility === "hidden" || (s.opacity === "0" && s.pointerEvents === "none")) continue;
    if (b.left < name.right - .5 && b.right > name.left + .5 && b.top < name.bottom && b.bottom > name.top) hits.push(e.id || e.className);
  }
  return { name: Math.round(name.width), hits, over };
}"""

#: What the freshness chip says on a real night, at its longest (web/js/app.js, "Two widths of the same fact").
CHIPS = ['<span class="live-dot"></span><span class="lr-full">Updated %s ago</span><span class="lr-short">Updated %s'
         '<span class="lr-src"> · LIVE</span></span>' % (t, t) for t in ("3m", "59m")]
CHIPS.append('<span class="lr-full">Stale — built 14h ago</span><span class="lr-short">Stale 14h'
             '<span class="lr-src"> · LIVE</span></span>')
#: The widest screen that goes without the name.
AWAY_TO = 660


def test_the_name_is_a_size_smaller_on_a_tablet_held_upright():
    at = CSS.index(".brand-home { flex: 0 1 auto; min-width: 0; }")
    top = CSS.rindex("\n@media ", 0, at)
    assert CSS[top:].startswith("\n@media (max-width: 900px)") or "(max-width: 900px)" in CSS[top:top + 80], CSS[top:top + 80]
    rule = re.search(r"\.brand-words h1 \{([^}]*)\}", CSS[at:at + 600])
    assert rule and "font-size: var(--fs-md)" in rule.group(1) and "letter-spacing: .06em" in rule.group(1)


def test_the_name_goes_away_up_to_a_shared_tablet_screen():
    away = re.findall(r"@media \(max-width: (\d+)px\) \{\s*\.brand-words \{ display: none; \}", CSS)
    assert away == [str(AWAY_TO)], away
    assert AWAY_TO < 669, "the owner's phone, opened upright, keeps the name"


def test_on_an_upright_tablet_the_update_time_gives_way_beside_get_picks():
    i = CSS.index("@media (min-width: 761px) and (max-width: 834px) {\n  .slate-meta { gap: 7px; }")
    assert ".slate-meta:has(#nav-up:not([hidden])) .live-refresh { display: none; }" in CSS[i:i + 200]
    assert i > CSS.index("\n.slate-meta { display: flex;"), "it stands after the bar's own gap, or it changes nothing"


def test_in_a_browser_nothing_covers_the_name():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck as RC
    srv, port = RC._serve()
    bad = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 768, "height": 1024})
            page.goto(f"http://127.0.0.1:{port}/#about", wait_until="load")
            page.wait_for_timeout(600)
            for w in (560, 561, 575, 600, 620, 640, 655, 660, 661, 669, 678, 694, 700, 760, 761, 768, 790, 810, 834, 900, 901,
                      1024, 1180, 1280, 1440):
                page.set_viewport_size({"width": w, "height": 1024})
                page.wait_for_timeout(60)
                for up in (False, True):
                    for chip in [None] + CHIPS:
                        g = page.evaluate(JS, [up, chip])
                        if g["hits"] or bool(g["name"]) != (w > AWAY_TO):
                            bad.append((w, "signed out" if up else "a member", (chip or "")[-60:], g))
            b.close()
    finally:
        srv.shutdown()
    assert not bad, bad


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
