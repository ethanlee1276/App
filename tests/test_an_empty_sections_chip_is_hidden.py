"""A coin page's jump chip for a section with nothing in it is hidden (web/js/crypto.js cxSyncJump, web/css/crypto.css
.cx-jump .chip[hidden]; 16 December 2026).

cxSyncJump hides the chip of an empty section by setting `hidden`, but the site's `.chip { display: inline-block }`
outranks the browser's own `[hidden] { display: none }`, so every chip still showed: "Long view" on a coin with too
little history, and "Long view", "How it moves" and "Buy over time" while a coin's file loads or after it failed —
tapping them scrolled to a blank gap or did nothing. What these hold:

  * the style sheet hides a hidden jump chip (a check on the source, no browser needed);
  * laid out in a browser with the site's own styles, a hidden chip takes no room and a shown one keeps its place.

The browser half is opt-in like the others: QB_BROWSER_TESTS=1 python3 tests/test_an_empty_sections_chip_is_hidden.py
"""
import os
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _src(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_the_style_sheet_hides_a_hidden_jump_chip():
    css = _src("web/css/crypto.css")
    rule = re.search(r"\n\.cx-jump \.chip\[hidden\] \{([^}]*)\}", css)
    assert rule and "display: none" in rule.group(1), "a hidden jump chip must not be drawn"
    # What sets it: an empty section's, once the coin's own file has come (29 December 2026: while it is on its way
    # every chip stands, tests/test_a_page_holds_still_while_it_fills.py).
    assert "b.hidden = !coming && (!el || !el.innerHTML.trim());" in _src("web/js/crypto.js")


def test_in_a_browser_a_hidden_chip_takes_no_room():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    if not shutil.which("node") and not os.path.exists("/opt/pw-browsers/chromium"):
        print("      (skipped: no browser)")
        return
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{_src('web/css/styles.css')}</style><style>{_src('web/css/crypto.css')}</style></head><body>"
            f"<nav class='std-chips cx-jump'><button type='button' class='chip' data-jump='a'>Report</button>"
            f"<button type='button' class='chip' data-jump='b' hidden>Long view</button></nav></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_content(html)
            got = page.evaluate("""() => [...document.querySelectorAll('.cx-jump .chip')].map((b) =>
              ({ display: getComputedStyle(b).display, width: b.getBoundingClientRect().width }))""")
        finally:
            browser.close()
    shown, hidden = got
    assert shown["display"] != "none" and shown["width"] > 0, shown
    assert hidden["display"] == "none" and hidden["width"] == 0, hidden


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
