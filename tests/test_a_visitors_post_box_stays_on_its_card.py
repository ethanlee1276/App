"""The feed's post box for a visitor stays on its card on a phone (29 December 2026).

Seen at 390 px: the box ("Share your parlay, pick or take with the community") was 399 px wide, off the card and off the
screen, and the gold button lay over Poll and Link. The box is a link there, and the row's rule for its links (made for the
face beside it) said never shrink; the tools row was allowed to shrink under the button.

    python3 tests/test_a_visitors_post_box_stays_on_its_card.py              the rules
    QB_BROWSER_TESTS=1 python3 tests/test_a_visitors_post_box_stays_on_its_card.py --browser     and the real boxes
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "web" / "css" / "social.css").read_text(encoding="utf-8")
JS = (ROOT / "web" / "js" / "social.js").read_text(encoding="utf-8")


def _rule(sel):
    m = re.search(r"(?m)^\s*(?:@media[^{]*\{\s*)?" + re.escape(sel) + r" \{([^}]*)\}", CSS)
    assert m, f"no rule for {sel}"
    return m.group(1)


def test_the_box_takes_the_width_that_is_left():
    assert "flex: none" in _rule(".fd-comp-row > a"), "the face keeps its size"
    assert "flex: 1" in _rule(".fd-comp-row > .fd-comp-fake"), "the box shrinks to what the face leaves"
    assert '<a class="fd-comp-fake"' in JS


def test_the_button_never_covers_the_tools():
    assert "flex: 1 0 auto" in _rule(".fd-comp.locked-out .fd-tools"), "the tools keep their width, so the button wraps"
    assert re.search(r"@media \(max-width: 480px\) \{ \.fd-comp\.locked-out \.fd-send \{[^}]*flex: 1 0 100%", CSS), "a full row on a phone"


def test_the_boxes_in_a_browser():
    if not (os.environ.get("QB_BROWSER_TESTS") and "--browser" in sys.argv):
        return
    from playwright.sync_api import sync_playwright
    base = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    html = ('<!doctype html><html data-theme="dark"><head><style>%s\n%s</style></head><body><div style="width:%dpx">'
            '<section class="fd-card fd-comp locked-out"><div class="fd-comp-row"><a href="#">ME</a><a class="fd-comp-fake" href="#">'
            'Share your parlay, pick or take with the community</a></div><div class="fd-comp-bar"><div class="fd-tools">'
            '<a class="fd-tool">Parlay</a><a class="fd-tool">Poll</a><a class="fd-tool">Link</a></div>'
            '<a class="fd-send" href="#">Sign in (free) to post</a></div></section></div></body></html>')
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=os.environ.get("QB_CHROMIUM") or None)
        for w in (300, 336, 366, 640):
            page = br.new_page(viewport={"width": max(w, 320) + 24, "height": 500})
            page.set_content(html % (base, CSS, w))
            card, box, send, tool = [page.locator(s).last.bounding_box() for s in (".fd-comp", ".fd-comp-fake", ".fd-send", ".fd-tool")]
            assert box["x"] + box["width"] <= card["x"] + card["width"], (w, box, card)
            over = min(tool["x"] + tool["width"], send["x"] + send["width"]) - max(tool["x"], send["x"])
            down = min(tool["y"] + tool["height"], send["y"] + send["height"]) - max(tool["y"], send["y"])
            assert over <= 0 or down <= 0, (w, tool, send)
            page.close()
        br.close()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
