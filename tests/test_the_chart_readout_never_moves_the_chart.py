"""The readout over a coin's chart never moves the chart under the pointer (web/js/crypto.js cxReadoutShow, 15
December 2026).

The readout reads out the candle under the pointer or finger: its date, open, high, low and close, then each line's
value. Its length changes from day to day (a day with a read's call or the range ahead says more), so a readout
that took the height of whatever it last said grew and shrank as the pointer crossed the chart, and the chart below
it jumped: measured on the fixture board, a layout shift of 0.06 on an iPad and 0.10 on a phone, past the line where a
page counts as poor. What these hold:

  * the readout keeps the tallest height it has needed while a chart is drawn, so a shorter day leaves the chart
    where it was, and a longer one grows it once;
  * laid out in a browser at a phone's width with the site's own styles, a run of long and short readouts moves
    nothing below the readout after the first, and the browser records no layout shift.

The browser half is opt-in like the others: QB_BROWSER_TESTS=1 python3 tests/test_the_chart_readout_never_moves_the_chart.py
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
# A long day (a read's call, every line) and a quiet one, in the readout's own markup.
LONG = ('<span class="cx-ro-d">Nov 12, 2026</span> <span class="cx-ro-ohlc">O <b>82,983</b> H <b>91,609</b> L <b>82,836</b> '
        'C <b>89,485</b></span><span class="cx-up">+7.84%</span> <span class="cx-ro-i" style="--c:#e0b14a">MA 20 <b>84,563</b>'
        '</span> <span class="cx-ro-i" style="--c:#5aa9e6">MA 50 <b>76,932</b></span> <span class="cx-ro-i" '
        'style="--c:#c879e0">MA 200 <b>68,894</b></span> <span class="cx-ro-call">Read: up · the next week +13.9% · went '
        'its way</span> <span class="cx-ro-i">Volume <b>13.84M</b></span> <span class="cx-ro-i">RSI 14 <b>60.56</b></span>')
SHORT = '<span class="cx-ro-d">Nov 20, 2026</span> <span class="cx-ro-ohlc">O <b>101,950</b> C <b>101,005</b></span>'


def _src(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_the_readout_keeps_its_tallest_height():
    js = _src("web/js/crypto.js")
    body = re.search(r"\nfunction cxReadoutShow\(ro, html\) \{(.*?)\n\}", js, flags=re.S)
    assert body, "cxReadoutShow"
    # It only ever raises the height it keeps, and a new drawing starts it afresh.
    assert "if (h > kept)" in body.group(1) and "minHeight" in body.group(1)
    # Every chart's readout goes through it, the hourly line's too (b5794dcd gave the line a readout).
    assert 'ro.dataset.cxTall = "0";' in js and "show = (j) => cxReadoutShow(ro, cxReadoutHTML(m, s, j));" in js


def test_in_a_browser_nothing_below_the_readout_moves():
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
            f"<div style='width:358px;margin:0 16px'><div class='cx-readout' data-cx-readout></div>"
            f"<div id='below' style='height:300px'>the chart</div></div></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_content(html)
            page.add_script_tag(content=STUBS + _src("web/js/crypto.js") + "\n;window.cxReadoutShow = cxReadoutShow;")
            got = page.evaluate("""async ([long, short]) => {
              const ro = document.querySelector('[data-cx-readout]'), below = document.getElementById('below');
              ro.dataset.cxTall = '0';
              const first = cxReadoutShow(ro, long);                  // the first, long day: the height it keeps
              await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
              let shift = 0;
              new PerformanceObserver((l) => { for (const e of l.getEntries()) shift += e.value; })
                .observe({ type: 'layout-shift', buffered: false });
              const tops = [], heights = [];
              for (const html of [short, long, short, short, long, short]) {
                const kept = cxReadoutShow(ro, html);
                await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
                tops.push(below.getBoundingClientRect().top);
                heights.push([kept, ro.offsetHeight]);
              }
              await new Promise((r) => setTimeout(r, 200));
              return { first, tops, heights, shift, shortAlone: (() => { const d = document.createElement('div');
                d.className = 'cx-readout'; d.style.width = '358px'; d.innerHTML = short; document.body.appendChild(d);
                const h = d.offsetHeight; d.remove(); return h; })() };
            }""", [LONG, SHORT])
        finally:
            browser.close()
    # The long day needs more lines than the quiet one at a phone's width, or this measures nothing.
    assert got["first"] > got["shortAlone"], got
    assert len(set(got["tops"])) == 1, f"the chart moved under the pointer: {got}"
    assert all(kept == got["first"] and h == got["first"] for kept, h in got["heights"]), got
    assert got["shift"] == 0, got


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
