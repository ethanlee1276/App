"""On a phone the bar's "Get picks" is whole, and the update time is one line.

28 December 2026: a free account's top bar carried the menu, the mark, "Get picks", messages, the update time, the
mode switch and the account button. There was no room for all of them, so the row ran back over the mark and
the gold button, which is the way to pay, showed 52 of its 98 px at 390 px, 82 at 360 and 88 at 430. A member's update
time ("Updated 3s · LIVE") broke onto two lines there. Now the update time gives way to the button (when a board is
late the page's own line at the top says so in full), and a member's is one line without the word LIVE.
CONTROL: against the code before it all three tests fail; in the browser the button shows 52 of 98 px at 390."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

JS = """(mine) => {
  const up = document.getElementById("nav-up"), lr = document.getElementById("live-refresh");
  up.hidden = !mine; lr.style.visibility = "visible";
  lr.innerHTML = '<span class="lr-full">Updated 48m ago</span><span class="lr-short">Updated 48m<span class="lr-src"> · LIVE</span></span>';
  const seen = (e) => { const r = e.getBoundingClientRect(); let n = 0;
    for (let x = Math.ceil(r.left); x < r.right; x++) { const t = document.elementFromPoint(x, r.top + r.height / 2); if (t && (t === e || e.contains(t))) n++; }
    return [Math.round(r.width), n, Math.round(r.height)]; };
  return { up: mine ? seen(up) : null, chip: lr.getClientRects().length ? seen(lr) : null, msg: document.getElementById("nav-msg").getClientRects().length ? seen(document.getElementById("nav-msg")) : null };
}"""


def test_the_rules_are_in_the_sheet():
    assert re.search(r"@media \(max-width: 760px\) \{ \.slate-meta:has\(#nav-up:not\(\[hidden\]\)\) \.live-refresh \{ display: none; \} \}", CSS)
    assert re.search(r"@media \(max-width: 380px\) \{ \.slate-meta:has\(#nav-up:not\(\[hidden\]\)\) #nav-msg \{ display: none; \} \}", CSS)
    base = re.search(r"\n\.live-refresh \{([^}]*)\}", CSS).group(1)
    assert "white-space: nowrap" in base, "the update time is one line"


def test_a_demo_board_always_says_so():
    """The source word may leave the narrow chip only when it is LIVE."""
    chip = APP[APP.index('<span class="lr-short">'):][:260]
    assert '<span class="lr-src"> · LIVE</span>' in chip and '" · DEMO"' in chip, chip
    assert "@media (max-width: 430px) { .lr-src { display: none; } }" in CSS


def test_in_a_browser_the_button_and_the_update_time_are_whole():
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
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for w in (320, 360, 390, 430, 600, 703):
                ctx = b.new_context(viewport={"width": w, "height": 844}, is_mobile=True, has_touch=True,
                                    device_scale_factor=1, service_workers="block")
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{port}/#about", wait_until="load")
                page.wait_for_timeout(600)
                g = page.evaluate(JS, True)
                assert g["up"][1] >= g["up"][0] - 1, (w, "the way to pay is cut", g)
                m = page.evaluate(JS, False)
                assert not m["chip"] or (m["chip"][1] >= m["chip"][0] - 1 and m["chip"][2] <= 32), (w, "the update time wraps or is cut", m)
                assert m["msg"][1] >= m["msg"][0] - 1, (w, "messages are cut", m)
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except AssertionError as e:
                fails += 1
                print("FAIL", name, e)
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
