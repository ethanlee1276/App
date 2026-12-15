"""A folded note shows its two lines and no half of a third (web/css/styles.css, 15 December 2026).

The owner's screenshot of the Live tab, 14 December: under the "11 games followed (8 being played, 3 still to come;
102 picks, 66 parlays)" note's two folded lines and their "…", the top half of its third line. A note past 160
characters folds to two lines (`.note-folded`, a two-line clamp with overflow hidden), and a clamped box clips at its
padding edge, so padding under the text shows the next line through it: the Live tab's notes carry 12px of it inline.
What these hold:

  * a folded note has no padding under its text, whatever its own style says;
  * in a browser, the folded box is its two lines tall, and unfolded it has its padding back.

The browser half is opt-in like the others: QB_BROWSER_TESTS=1 python3 tests/test_a_folded_note_shows_no_half_line.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")

NOTE = ("11 games followed (8 being played, 3 still to come; 102 picks, 66 parlays) on today’s card. A report’s card "
        "pick is a Most Likely pick too, so it is in that panel as well: a pick the report posted is followed here "
        "from its posting to the final, leg by leg on its tickets.")


def test_a_folded_note_drops_its_bottom_padding():
    assert ".note-folded, .mb-safety.note-folded { padding-bottom: 0 !important; }" in CSS
    clamp = CSS.index(".note-folded, .mb-safety.note-folded { display: -webkit-box;")
    assert CSS.index(".note-folded, .mb-safety.note-folded { padding-bottom: 0 !important; }") > clamp


def test_in_a_browser_the_fold_is_two_lines_tall():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    html = (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            f"<div style='width:330px'><p id='n' class='list-note note-folded' style='padding:0 2px 12px;margin:0'>"
            f"{NOTE}</p></div></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_content(html)
            got = page.evaluate("""() => {
              const n = document.getElementById('n'), cs = getComputedStyle(n);
              const folded = {pad: cs.paddingBottom, h: n.getBoundingClientRect().height,
                              lh: parseFloat(cs.lineHeight), full: n.scrollHeight};
              n.classList.remove('note-folded');
              return {folded, open: getComputedStyle(n).paddingBottom};
            }""")
        finally:
            browser.close()
    f = got["folded"]
    assert f["pad"] == "0px", got
    assert abs(f["h"] - 2 * f["lh"]) <= 1.5, f"the fold is {f['h']}px for {f['lh']}px lines: {got}"
    assert f["full"] > f["h"] + f["lh"] / 2, "the note is longer than its two lines (it is folded)"
    assert got["open"] == "12px", "unfolded, its own padding is back"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
