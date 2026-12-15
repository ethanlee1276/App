"""A coin's direction read wraps its lines on a phone (web/css/crypto.css, 15 December 2026).

The crypto page keeps a coin's moves on one line wherever it colours them (`.cx-up`, `.cx-down`, `.cx-flat` carry
`white-space: nowrap`, so "↗ 2.41%" never breaks after its arrow). The direction read colours each of its reasons
the same way, on the whole line — and so on a 390-pixel phone "Below its 200-day average ($3,251) for 2 days — the
long-term trend is down" ran on past the card's edge and was cut off there, four lines of six on every coin page
(measured on the fixture board: Ethereum and Bitcoin alike). What these hold:

  * the reasons' lines wrap, whatever colour they carry;
  * the read drawn by the page itself (crypto.js under node), laid out in a browser at a phone's width with the
    site's own styles, keeps every word of every reason inside its card — and a long reason takes more than a line.

The browser half is opt-in like the others: QB_BROWSER_TESTS=1 python3 tests/test_a_coins_direction_read_wraps_on_a_phone.py
"""
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
_cx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cx)

# The six reasons of the owner's own read of Ethereum on the fixture board, the longest first: as the page words them.
READ = {"lean": "down", "label": "Leaning down", "agree": 4, "of": 6, "as_of": 1765670400,
        "reasons": [{"up": False, "text": "Below its 200-day average ($3,251) for 2 days — the long-term trend is down"},
                    {"up": True, "text": "The 50-day average crossed above the 200-day 6 days ago (a golden cross)"},
                    {"up": False, "text": "Below its 20-day average ($3,531) — the last few weeks are down"},
                    {"up": False, "text": "MACD crossed below its signal line 6 days ago — momentum is fading"},
                    {"up": False, "text": "RSI 39 (under 50)"},
                    {"up": True, "text": "Up 1.5% over 30 days"}],
        "levels": {"high_30": 3720.5, "low_30": 2961.0}}


def _css(name):
    return (ROOT / "web" / "css" / name).read_text(encoding="utf-8")


def _read_html():
    """The direction read as crypto.js draws it, for a member (the read in hand)."""
    coin = {"id": "ethereum", "sym": "ETH", "name": "Ethereum", "kind": "coin", "price": 3150.0}
    got = _cx._run(f"""CX.deep = {{ at: Date.now(), doc: {{ reads: {{ ethereum: {json.dumps(READ)} }} }} }};
process.stdout.write(JSON.stringify({{ html: cxReadHTML({{ coins: [] }}, {json.dumps(coin)}) }}));""")
    return got.get("html", "")


def test_the_reasons_wrap_whatever_colour_they_carry():
    css = _css("crypto.css")
    # The colours keep a move on one line, and the reasons' rule (more specific) lets a reason's line wrap.
    assert re.search(r"\.cx-up, \.cx-down, \.cx-flat, \.cx-num \{ white-space: nowrap; \}", css)
    rule = re.search(r"\n\.cx-reasons li \{([^}]*)\}", css)
    assert rule, "the reasons' line rule"
    assert "white-space: normal" in rule.group(1), rule.group(1)


def test_the_page_draws_each_reason_on_a_coloured_line():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    html = _read_html()
    assert html.count('<li class="cx-down">') == 4 and html.count('<li class="cx-up">') == 2, html[:600]
    assert "long-term trend is down" in html


def test_in_a_browser_every_reason_stays_inside_its_card():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    card = _read_html()
    # The phone's column: 390 pixels less the page's 16-pixel gutters, the card in it as the coin page lays it.
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{_css('styles.css')}</style><style>{_css('crypto.css')}</style></head><body>"
            f"<div id='col' style='width:358px;margin:0 16px'>{card}</div></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_content(html)
            got = page.evaluate("""() => {
              const card = document.querySelector('.cx-read').getBoundingClientRect();
              return [...document.querySelectorAll('.cx-reasons li')].map((li) => {
                const text = li.children[1], r = document.createRange();
                r.selectNodeContents(text);
                const rect = r.getBoundingClientRect(), lh = parseFloat(getComputedStyle(text).lineHeight);
                return { text: text.textContent, right: rect.right, edge: card.right,
                         lines: Math.round(text.getBoundingClientRect().height / lh) };
              });
            }""")
        finally:
            browser.close()
    assert len(got) == 6, got
    for line in got:
        assert line["right"] <= line["edge"] + 0.5, f"runs past the card: {line}"
    longest = got[0]
    assert longest["lines"] >= 2, f"the longest reason took one line at a phone's width: {longest}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
