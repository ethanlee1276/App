"""A screener view wider than its column scrolls sideways instead of being clipped (web/js/crypto.js cxTableRowsHTML,
web/css/crypto.css .cx-table-scroll; 16 December 2026).

The Technicals, Risk and Performance views carry eleven columns, and at a tablet's or a small laptop's width they are
wider than the list's box, which clips what overflows it (rounded corners): their right-hand columns, the members'
Week ahead among them, were cut off with no way to reach them. The table now sits in its own box that scrolls
sideways. What these hold:

  * the table is drawn inside that box (a check on the page's own source, no browser needed);
  * laid out in a browser with the site's own styles, in a box narrower than the view, each wide view is wider than
    its box (so this measures something), and scrolling its own box brings the last column into view.

The browser half is opt-in like the others: QB_BROWSER_TESTS=1 python3 tests/test_a_wide_screener_view_scrolls_instead_of_clipping.py
"""
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# What the page's own app.js gives crypto.js, as the page tests stub it (the browser has the real window).
STUBS = r"""
const state = { view: "crypto", cryptoCoin: "" };
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const escapeAttr = escapeHtml;
const icon = (name) => `<i data-icon="${name}"></i>`;
const memberLockHTML = (title, body) => `<div class="member-lock"><b>${escapeHtml(title)}</b><p>${escapeHtml(body)}</p></div>`;
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const safeHref = (u) => u;
const boardFetch = async () => ({ ok: false, status: 503 });
"""


def _src(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_the_table_is_drawn_in_its_own_sideways_box():
    js = _src("web/js/crypto.js")
    body = re.search(r"\nfunction cxTableRowsHTML\(d\) \{(.*?)\n\}", js, flags=re.S)
    assert body, "cxTableRowsHTML"
    assert '<div class="cx-table-scroll"><table class="cx-table' in body.group(1)
    assert "</tbody></table></div>" in body.group(1)
    css = _src("web/css/crypto.css")
    rule = re.search(r"\n\.cx-table-scroll \{([^}]*)\}", css)
    assert rule and "overflow-x: auto" in rule.group(1), "the box must scroll sideways"


def test_in_a_browser_each_wide_view_scrolls_to_its_last_column():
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
            f"<div class='cx-table-wrap' data-cx-table style='width:560px;margin:0 16px'></div></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 820, "height": 1180})        # an iPad Air, upright
            page.set_content(html)
            page.add_script_tag(content=STUBS + _src("web/js/crypto.js")
                                + "\n;window.cxTableHTML = cxTableHTML; window.CX = CX;")
            got = page.evaluate("""() => {
              const coins = [...Array(6)].map((_, i) => ({ id: 'c' + i, sym: 'C' + i, name: 'Coin number ' + i,
                kind: 'coin', rank: i + 1, price: 1234.5 / (i + 1), mcap: 1e9 * (6 - i), vol: 1e8, chg_1h: 0.2,
                chg_24h: 1.5, chg_7d: -2.5, chg_30d: 10.2, chg_1y: 55, ath_chg: -40, vol_30: 61, btc_corr: 0.81,
                btc_beta: 1.2, fall_365: -52, vol_x: 1.4 }));
              const out = {};
              const wrap = document.querySelector('[data-cx-table]');
              for (const view of ['technicals', 'risk', 'performance']) {
                CX.view = view; CX.tab = 'all';
                wrap.innerHTML = cxTableHTML({ coins });
                const sc = wrap.querySelector('.cx-table-scroll'), table = wrap.querySelector('.cx-table');
                const last = table.querySelector('thead th:last-child');
                const edge = () => wrap.getBoundingClientRect().right;
                const past = last.getBoundingClientRect().right > edge() + 1;
                if (sc) sc.scrollLeft = sc.scrollWidth;
                out[view] = { rows: table.querySelectorAll('tbody tr').length, wider: table.scrollWidth > wrap.clientWidth,
                              past, reached: last.getBoundingClientRect().right <= edge() + 1,
                              scroller: sc ? getComputedStyle(sc).overflowX : null };
              }
              return out;
            }""")
        finally:
            browser.close()
    for view, g in got.items():
        assert g["rows"] == 6, (view, g)
        assert g["wider"] and g["past"], (view, g)          # wider than its box, or this measures nothing
        assert g["scroller"] in ("auto", "scroll") and g["reached"], (view, g)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
