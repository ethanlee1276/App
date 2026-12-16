"""The coin's chart and Compare are TradingView's (16 December 2026).

The owner, on the Crypto page: "all the charts should look like trading views charts. You should be able to go back
into the history of the coin and like should have the scroll wheel with the dates and shit at the bottom to where you
can scroll through the chart and it's not just one static view of the chart."

The coin's chart and Compare were ECharts' line and candle charts; they are drawn with TradingView Lightweight Charts
now (web/vendor, vendored with its licence and notice), as the top of the Markets tab already is. What is drawn is
worked out as plain data (cxChartModel, read by tests/test_the_crypto_page_draws_every_report.py); here: that the
drawing is TradingView's, with its logo and its credit; the band the range ahead fills; and, in a browser, that the
chart opens on the span, drags back through the whole history, comes back to the latest candle, keeps the reader's
window when an indicator is switched, and fits a log scale to the prices rather than to a bad wick.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DAY = 86400
JS = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")


def _body(start: str, end: str) -> str:
    return JS[JS.index(start):JS.index(end)]


def test_the_coin_chart_and_compare_are_drawn_with_tradingviews_library():
    draw = _body("async function cxDraw(", "/* The time axis's height in pixels")
    assert "loadLightweightCharts()" in draw and "cxDrawLwc(lwc, box, m," in draw and "loadECharts" not in draw
    assert "cxSvgChart(s)" in draw                                   # no library: a plain line, not an empty box
    lwc = _body("function cxDrawLwc(", "/* THE READOUT")
    assert "lwc.createChart(box," in lwc and "autoSize: true" in lwc and "attributionLogo: true" in lwc
    # Sideways moves the chart; up and down still scroll the page on a phone.
    assert "horzTouchDrag: true, vertTouchDrag: false" in lwc and "pressedMouseMove: true" in lwc
    assert "handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: true" in lwc
    assert "fixLeftEdge: true" in lwc and "minBarSpacing: 0.1" in lwc
    assert "subscribeCrosshairMove" in lwc and "subscribeVisibleLogicalRangeChange" in lwc and "scrollToRealTime()" in lwc
    for kind in ("CandlestickSeries", "LineSeries", "AreaSeries", "HistogramSeries", "addCustomSeries(cxBandView(lwc)",
                 "createSeriesMarkers", "PriceScaleMode.Logarithmic", "attachPrimitive(cxPaneName("):
        assert kind in lwc, kind
    cmp = _body("async function cxDrawCompare(", "/* The tabs that are a panel of their own")
    assert "loadLightweightCharts()" in cmp and "lwc.createChart(box," in cmp and "loadECharts" not in cmp
    assert "autoSize: true" in cmp and "attributionLogo: true" in cmp
    # ECharts draws only the heatmap on the Crypto page now.
    assert JS.count("ec.init(") == 1 and "CX.heat = ec.init(" in JS
    # Every page that draws with the library carries its notice: the market page and the coin page; the lite page
    # (a coin off the list, with no chart) does not.
    coin = _body("function cxCoinHTML(", "function cxJumpHTML(")
    assert "${cxFootHTML(d, true)}" in coin
    lite = _body("function cxLiteHTML(", "function cxLiteWaitHTML(")
    assert "cxFootHTML(CX.board || {})}" in lite
    css = (ROOT / "web" / "css" / "crypto.css").read_text(encoding="utf-8")
    assert ".cx-latest {" in css and ".cx-latest[hidden] { display: none; }" in css



def test_the_guide_describes_the_chart_the_reader_has():
    # The Guide's "Moving through the history" was written for ECharts' zoom bar under the chart. The bar went with
    # ECharts; on TradingView's chart the dates under it zoom, "Latest \u2192" comes back to the last candle, and the
    # line between two panes can be dragged.
    start = JS.index('["Moving through the history", "')
    entry = JS[start:JS.index('"],', start)]
    assert "the bar under it" not in entry
    lwc = _body("function cxDrawLwc(", "/* THE READOUT")
    assert 'go.textContent = "Latest \u2192";' in lwc and "\u201cLatest \u2192\u201d to come back" in entry
    assert "drag the dates under it" in entry and "axisPressedMouseMove: true" in lwc
    assert "drag the line between two panes" in entry and "enableResize: true" in lwc

def test_every_chart_lets_go_of_the_page_when_the_finger_lifts():
    # TradingView's library keeps a held finger's crosshair until the next tap (its default trackingMode), and until
    # then a swipe that starts on the chart does not scroll the page: found by the review of 16 December on a phone,
    # where the top of the Markets tab is the chart. Every chart on the Crypto page ends it when the finger lifts.
    for start, end in (("async function cxDrawHome(", "function cxHomeRedraw("),
                       ("async function cxDrawCompare(", "/* The tabs that are a panel of their own"),
                       ("function cxDrawLwc(", "/* THE READOUT")):
        body = _body(start, end)
        assert body.count("lwc.createChart(box,") == 1, start
        assert "trackingMode: { exitMode: lwc.TrackingModeExitMode.OnTouchEnd }" in body, start
    assert JS.count("lwc.createChart(") == 3

def test_the_range_aheads_band_fills_between_its_bounds_across_the_window():
    """TradingView's library draws lines, areas down to the axis and candles, not a band between two lines; the range
    ahead's band is a series of its own (cxBandView). It fills from the low bound forward and back along the high
    one, over the points on screen and one past each edge (so the fill reaches the edge), in the band's own colour;
    its prices are both bounds (the scale fits the whole cone) and a point missing a bound is empty."""
    node = shutil.which("node")
    if not node:
        return
    calls = r"""
const view = cxBandView({ customSeriesDefaultOptions: { color: "#000" } });
const bars = [0, 1, 2, 3, 4, 5].map((i) => ({ x: 10 * i, time: i, originalData: { time: i, lo: 100 - i, hi: 110 + i } }));
view.update({ bars, visibleRange: { from: 2, to: 4 }, barSpacing: 10 }, { fill: "rgba(1, 2, 3, 0.5)" });
const ops = [];
const ctx = { beginPath: () => ops.push(["begin"]), moveTo: (x, y) => ops.push(["move", x, y]), lineTo: (x, y) => ops.push(["line", x, y]),
  closePath: () => ops.push(["close"]), fill: () => ops.push(["fill", ctx.fillStyle]) };
const target = { useBitmapCoordinateSpace: (fn) => fn({ context: ctx, horizontalPixelRatio: 2, verticalPixelRatio: 3 }) };
view.renderer().draw(target, (price) => 1000 - price);
process.stdout.write(JSON.stringify({ ops, built: view.priceValueBuilder({ lo: 5, hi: 9 }),
  empty: [view.isWhitespace({ time: 1 }), view.isWhitespace({ time: 1, lo: 1 }), view.isWhitespace({ time: 1, lo: 1, hi: 2 })],
  defaults: view.defaultOptions() }));
"""
    stubs = BROWSER_STUBS.replace("const loadLightweightCharts = async () => window.LightweightCharts || null;", "")
    stubs = "const window = undefined, document = undefined;\n" + stubs
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(stubs + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    ops = got["ops"]
    # Points 1 to 4: the window (2, 3) and one past each edge. Forward along the high bound, back along the low one.
    want = ([["begin"], ["move", 20, (1000 - 111) * 3]] + [["line", 20 * i, (1000 - (110 + i)) * 3] for i in (2, 3, 4)]
            + [["line", 20 * i, (1000 - (100 - i)) * 3] for i in (4, 3, 2, 1)] + [["close"], ["fill", "rgba(1, 2, 3, 0.5)"]])
    assert ops == want, ops
    assert got["built"] == [5, 9, 9] and got["empty"] == [True, True, False]
    assert got["defaults"]["color"] == "#000" and got["defaults"]["fill"].startswith("rgba(")


def test_the_bands_edge_points_are_placed_from_the_bars_on_screen():
    """Found by the review of 16 December: TradingView's library places a custom series' bars only inside the window,
    and the band's two points past its edges kept no x, or the one from the last frame they were on screen, so after a
    drag the fill folded back short of the edge. Those two are placed from the nearest bar on screen now, a bar's width
    for each place along the time axis (each bar's `time` is its place there)."""
    node = shutil.which("node")
    if not node:
        return
    calls = r"""
const view = cxBandView({ customSeriesDefaultOptions: {} });
// The cone's bars at places 700 to 705 on the axis; 701's place is empty (no x), 704's left from an earlier frame.
const at = [700, 701, 702, 703, 705, 706];
const bars = at.map((t, i) => ({ time: t, x: i === 1 ? NaN : i === 4 ? 999 : 50 + 7 * (t - 702),
  originalData: { lo: 10, hi: 20 } }));
view.update({ bars, visibleRange: { from: 2, to: 4 }, barSpacing: 7 }, { fill: "#000" });
const xs = (r) => { const ops = [];
  const ctx = { beginPath() {}, moveTo: (x) => ops.push(x), lineTo: (x) => ops.push(x), closePath() {}, fill() {} };
  view.renderer().draw({ useBitmapCoordinateSpace: (fn) => fn({ context: ctx, horizontalPixelRatio: 1, verticalPixelRatio: 1 }) },
    (p) => p);
  return ops; };
const shown = xs();
view.update({ bars, visibleRange: { from: 3, to: 3 }, barSpacing: 7 }, { fill: "#000" });
process.stdout.write(JSON.stringify({ shown, none: xs() }));
"""
    stubs = BROWSER_STUBS.replace("const loadLightweightCharts = async () => window.LightweightCharts || null;", "")
    stubs = "const window = undefined, document = undefined;\n" + stubs
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(stubs + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    # Forward along the high bound (places 701, 702, 703, 705), back along the low one. On screen: 702 at x 50, 703 at
    # 57; past the left edge, one place back from 702: 43; past the right, two places on from 703 (704 holds no bar): 71.
    assert got["shown"] == [43, 50, 57, 71, 71, 57, 50, 43], got["shown"]
    assert got["none"] == [], got["none"]                              # no bar on screen: nothing to place from


BROWSER_STUBS = r"""
const state = { view: "crypto", cryptoCoin: "", quiet: true };
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const escapeAttr = escapeHtml;
const icon = (name) => `<i data-icon="${name}"></i>`;
const memberLockHTML = (title, body) => `<div class="member-lock"><b>${escapeHtml(title)}</b><p>${escapeHtml(body)}</p></div>`;
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const safeHref = (u) => u;
const boardFetch = async () => ({ ok: false, status: 503 });
const paidFetch = boardFetch;
const fetchJSON = async () => ({ data: null });                   // the members' file, not served here
const loadLightweightCharts = async () => window.LightweightCharts || null;
"""


def test_a_window_at_the_last_candle_stays_at_the_last_candle():
    """Found by the review of 16 December: the window the chart opens on was kept as if the reader had dragged to it,
    so a redraw after a new candle (or the range ahead switched off and on) opened with the newest places past the
    right edge and "Latest \u2192" showing. A window that reached the last place now reaches it again; one the reader
    dragged back stays where it was."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
    cx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cx)
    page = cx.STUBS.replace("const window = undefined, document = undefined;",
                            "const window = undefined, document = { documentElement: {} };\n"
                            "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    rows = [[1790000000 + k * DAY, 100 + k, 102 + k, 99 + k, 101 + k, 10] for k in range(101)]
    calls = f"""
const rows = {json.dumps(rows)};
const series = (n) => {{ const d = rows.slice(0, n); return {{ hourly: false, daily: d, t: d.map((r) => r[0]),
  close: d.map((r) => r[4]), from: Math.max(0, n - 30), ohlc: true }}; }};
CX.ind = {{}}; CX.log = false; CX.win = null;
const first = cxChartModel(series(100), 500);
CX.win = {{ key: first.key, a: first.axis[first.open], b: first.axis[first.shut], end: true }};
const grown = cxChartModel(series(101), 500);
CX.win = {{ key: first.key, a: first.axis[40], b: first.axis[60], end: false }};
const back = cxChartModel(series(101), 500);
process.stdout.write(JSON.stringify({{ first: [first.open, first.shut], grown: [grown.open, grown.shut, grown.axis.length],
  back: [back.open, back.shut] }}));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([shutil.which("node"), str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    assert got["first"] == [70, 99], got
    assert got["grown"] == [70, 100, 101], got                         # the new candle is on screen
    assert got["back"] == [40, 60], got                                # a window dragged back stays where it was
    draw = _body("async function cxDraw(", "/* The time axis's height in pixels")
    assert "keep: (a, b, end) => { CX.win = { key: m.key, a: m.axis[a], b: m.axis[b], end: !!end }; }" in draw
    lwc = _body("function cxDrawLwc(", "/* THE READOUT")
    assert "hooks.keep(a, b, r.to >= n - 1.5)" in lwc


def test_a_dollar_coins_axis_reads_its_cents_of_a_cent():
    """Found by the review of 16 December: the price axis, the last-price tag and the crosshair's label printed a price
    under a dollar to three figures, so USD Coin's day (0.999505 to 0.999676) read "1" on every label. They print as
    many decimals as the chart's smallest step has now; whole dollars from $1,000 up, cents for a coin over a dollar."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
    cx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cx)
    calls = """
const usdc = cxMinMove([0.999505, 0.999676, 0.999569]), tiny = cxMinMove([0.0000123, 0.0000131]), xrp = cxMinMove([2.1, 2.4]);
process.stdout.write(JSON.stringify({ steps: [usdc, tiny, xrp],
  usdc: [0.9995, 0.999569, 0.9996, 0.9997, 1].map((v) => cxTick(v, usdc)),
  tiny: [0.0000123, 0.0000125].map((v) => cxTick(v, tiny)),
  xrp: [2.1, 2.345].map((v) => cxTick(v, xrp)),
  btc: [116851.44, 99999.6].map((v) => cxTick(v, 0.01)),
  plain: cxTick(5.678) }));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(cx.STUBS + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([shutil.which("node"), str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    assert all(abs(a - b) <= b * 1e-9 for a, b in zip(got["steps"], [1e-4, 1e-8, 0.01])), got["steps"]
    assert got["usdc"] == ["0.9995", "0.9996", "0.9996", "0.9997", "1.0000"], got["usdc"]
    assert got["tiny"] == ["0.00001230", "0.00001250"], got["tiny"]
    assert got["xrp"] == ["2.10", "2.35"] and got["btc"] == ["116,851", "100,000"] and got["plain"] == "5.68", got
    # The chart hands its own step to the label, for every price series it draws.
    lwc = _body("function cxDrawLwc(", "/* THE READOUT")
    assert '{ type: "custom", formatter: (v) => cxTick(v, m.minMove), minMove: m.minMove }' in lwc


def test_in_a_browser_the_coin_chart_drags_back_comes_back_and_keeps_its_window():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    end = 1797379200                                                  # 16 December 2026, a Wednesday
    monday = end - 2 * DAY
    closes = [20000 + 40 * k + (900 if k % 9 == 0 else 0) for k in range(730)]
    daily = [[end - (729 - k) * DAY, c - 50, c + 300, c - 300, c, 1000 + k] for k, c in enumerate(closes)]
    weekly = [[monday - (299 - k) * 7 * DAY, 0, 0, 0, 0, 7000] for k in range(300)]
    for k, w in enumerate(weekly):
        c = 300 * (1.02 ** k)
        w[1:5] = [c * 0.98, c * 1.05, c * 0.95, c]
    weekly[40][3] = 0.06                                              # a flash crash's wick, as Coinbase's April 2017
    coin = {"id": "bitcoin", "sym": "BTC", "name": "Bitcoin", "kind": "coin", "price": closes[-1], "chart": True,
            "rank": 1, "chg_24h": 1.0, "chg_7d": 2.0, "spark": [1, 2, 3]}
    doc = {"daily": daily, "weekly": weekly, "ohlc": True, "source": "Coinbase",
           "spark7": [closes[-1] + (i % 5) * 10 for i in range(169)], "spark_end": end + 15 * 3600}
    board = {"coins": [coin], "updated": end + 15 * 3600, "categories": [], "news": []}
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{css('styles.css')}</style><style>{css('crypto.css')}</style>"
            f"<style>html {{ scroll-behavior: auto !important; }}</style></head><body>"
            f"<div style='margin:0 16px'><div id='crypto-body'></div></div></body></html>")
    ranges = "() => { const r = window.__cx.CX.chart.timeScale().getVisibleLogicalRange(); return [r.from, r.to]; }"
    readout = "() => document.querySelector('[data-cx-readout]').textContent.replace(/\\s+/g, ' ').trim()"
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_content(html)
            page.add_script_tag(content=(ROOT / "web/vendor/lightweight-charts.standalone.production.js").read_text(encoding="utf-8"))
            page.add_script_tag(content=BROWSER_STUBS + JS + "\n;window.__cx = { CX, cxCoinHTML, cxWireCoin, cxLoadCoin };")
            got = page.evaluate("""async ([board, doc]) => {
              const { CX, cxCoinHTML, cxWireCoin, cxLoadCoin } = window.__cx;
              CX.board = board;
              CX.file.bitcoin = { at: Date.now(), doc };
              const c = board.coins[0];
              state.cryptoCoin = c.id;
              CX.ind = { ma: true, vol: true, rsi: true, macd: false, bb: true };
              CX.range = "3M"; CX.interval = "D"; CX.quote = "USD"; CX.log = false; CX.win = null;
              const host = document.getElementById("crypto-body");
              host.innerHTML = cxCoinHTML(board, c);
              cxWireCoin(host, board, c);
              await cxLoadCoin(host, c);
              await new Promise((r) => setTimeout(r, 500));
              const logo = host.querySelector("[data-cx-chart] #tv-attr-logo");
              return { canvases: host.querySelectorAll("[data-cx-chart] canvas").length, panes: CX.chart.panes().length,
                       logo: logo ? logo.href : "", foot: host.querySelector(".cx-foot").textContent,
                       latest: host.querySelector(".cx-latest").hidden, win: CX.win };
            }""", [board, doc])
            assert got["canvases"] >= 3 and got["panes"] == 3, got
            assert got["logo"].startswith("https://www.tradingview.com/"), got["logo"]
            assert "Charts by TradingView Lightweight Charts™" in got["foot"]
            assert got["latest"] is True and got["win"]["a"] == daily[640][0] and got["win"]["b"] == daily[729][0], got
            first = page.evaluate(ranges)
            assert abs(first[0] - 639.5) < 0.01 and abs(first[1] - 729.5) < 0.01, first    # three months, to the end
            rest = page.evaluate(readout)
            assert rest.startswith("Dec 16, 2026 O"), rest
            chart = page.locator("[data-cx-chart]")
            chart.scroll_into_view_if_needed()
            bb = chart.bounding_box()
            # The crosshair: the readout reads the candle under it.
            page.mouse.move(bb["x"] + bb["width"] * 0.3, bb["y"] + 60)
            page.wait_for_timeout(200)
            hover = page.evaluate(readout)
            assert hover != rest and not hover.startswith("Dec 16, 2026"), hover
            # Dragged to the right: back in time, and the way back to the latest candle shows.
            bb = chart.bounding_box()
            page.mouse.down()
            for k in range(1, 15):
                page.mouse.move(bb["x"] + bb["width"] * (0.3 + 0.04 * k), bb["y"] + 60)
                page.wait_for_timeout(15)
            page.mouse.up()
            page.wait_for_timeout(300)
            back = page.evaluate(ranges)
            win = page.evaluate("() => window.__cx.CX.win")
            assert back[1] < first[1] - 10 and win["b"] < daily[729][0], (back, win)
            assert page.evaluate("() => document.querySelector('.cx-latest').hidden") is False
            # An indicator switched on redraws the same stretch.
            page.click('[data-cx-ind="hma"]')
            page.wait_for_timeout(500)
            assert page.evaluate("() => window.__cx.CX.win") == win
            again = page.evaluate(ranges)
            assert abs(again[0] - back[0]) < 1.01 and abs(again[1] - back[1]) < 1.01, (again, back)
            # Back to the latest candle.
            page.click(".cx-latest")
            page.wait_for_timeout(1300)
            now = page.evaluate(ranges)
            assert now[1] >= 729 and page.evaluate("() => document.querySelector('.cx-latest').hidden") is True, now
            # Log, then ALL: the weekly history, every week on screen at once on a phone; the scale fits the closes,
            # not the $0.06 wick (nothing under a third of the lowest close).
            page.click('[data-cx-log="1"]')
            page.wait_for_timeout(400)
            page.click('[data-cx-range="ALL"]')
            page.wait_for_timeout(700)
            weekly_on = page.evaluate("""() => { const CX = window.__cx.CX, r = CX.chart.timeScale().getVisibleLogicalRange();
              const ps = CX.chart.priceScale("right", 0), shown = ps.getVisibleRange();
              return { interval: CX.interval, from: r.from, to: r.to, mode: ps.options().mode, low: shown.from,
                       high: shown.to }; }""")
            assert weekly_on["interval"] == "W" and weekly_on["mode"] == 1, weekly_on
            assert weekly_on["from"] <= 0 and weekly_on["to"] >= 299, weekly_on
            # The lowest close is $300, so nothing pulls the scale under $100; the margin under it is a few dollars,
            # and the wick runs off the foot of the pane instead of taking the scale down to cents.
            assert 50 < weekly_on["low"] < 300 and weekly_on["high"] > 100000, weekly_on
            # 1D: the hourly line (no hourly candles in this file), on the reader's clock; the readout reads its last
            # hour at rest and the hour under the crosshair, with its price.
            page.click('[data-cx-interval="D"]')
            page.wait_for_timeout(400)
            page.click('[data-cx-range="1D"]')
            page.wait_for_timeout(600)
            hourly = page.evaluate("""() => ({ panes: window.__cx.CX.chart.panes().length,
              ro: document.querySelector('[data-cx-readout]').textContent.replace(/\\s+/g, ' ').trim() })""")
            assert hourly["panes"] == 1 and hourly["ro"].startswith("Dec 16, 3:00 PM Price "), hourly
            bb = chart.bounding_box()
            page.mouse.move(bb["x"] + bb["width"] * 0.25, bb["y"] + 40)
            page.wait_for_timeout(200)
            under = page.evaluate(readout)
            assert under != hourly["ro"] and " Price " in under and under.startswith("Dec 1"), under
        finally:
            browser.close()
    assert not errors, errors


def test_in_a_browser_a_finger_held_on_the_chart_lets_go_of_the_page():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import time
    end = 1797379200
    closes = [20000 + 40 * k for k in range(730)]
    daily = [[end - (729 - k) * DAY, c - 50, c + 300, c - 300, c, 1000 + k] for k, c in enumerate(closes)]
    coin = {"id": "bitcoin", "sym": "BTC", "name": "Bitcoin", "kind": "coin", "price": closes[-1], "chart": True,
            "rank": 1, "chg_24h": 1.0, "chg_7d": 2.0, "spark": [1, 2, 3]}
    doc = {"daily": daily, "weekly": [], "ohlc": True, "source": "Coinbase", "spark7": [], "spark_end": end}
    board = {"coins": [coin], "updated": end + 15 * 3600, "categories": [], "news": []}
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{css('styles.css')}</style><style>{css('crypto.css')}</style>"
            f"<style>html {{ scroll-behavior: auto !important; }} body {{ padding-bottom: 3000px; }}</style></head>"
            f"<body><div style='margin:0 16px'><div id='crypto-body'></div></div></body></html>")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            ctx = browser.new_context(viewport={"width": 390, "height": 700}, has_touch=True, is_mobile=True)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_content(html)
            page.add_script_tag(content=(ROOT / "web/vendor/lightweight-charts.standalone.production.js").read_text(encoding="utf-8"))
            page.add_script_tag(content=BROWSER_STUBS + JS + "\n;window.__cx = { CX, cxCoinHTML, cxWireCoin, cxLoadCoin };")
            page.evaluate("""async ([board, doc]) => {
              const { CX, cxCoinHTML, cxWireCoin, cxLoadCoin } = window.__cx;
              CX.board = board;
              CX.file.bitcoin = { at: Date.now(), doc };
              state.cryptoCoin = "bitcoin";
              CX.ind = { ma: false, vol: false, rsi: false, macd: false, bb: false };
              CX.range = "3M"; CX.interval = "D"; CX.quote = "USD"; CX.log = false; CX.win = null;
              const host = document.getElementById("crypto-body");
              host.innerHTML = cxCoinHTML(board, board.coins[0]);
              cxWireCoin(host, board, board.coins[0]);
              await cxLoadCoin(host, board.coins[0]);
              await new Promise((r) => setTimeout(r, 400));
            }""", [board, doc])
            cdp = ctx.new_cdp_session(page)

            def touch(kind, x=None, y=None):
                pts = [] if x is None else [{"x": x, "y": y}]
                cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": pts})

            def swipe_up(x, y):
                touch("touchStart", x, y)
                for k in range(1, 11):
                    touch("touchMove", x, y - 12 * k)
                    time.sleep(0.016)
                touch("touchEnd")
                time.sleep(0.4)

            def spot():                                              # the chart's top 100 pixels down the screen
                page.evaluate("""() => { const b = document.querySelector("[data-cx-chart]").getBoundingClientRect();
                  window.scrollTo(0, scrollY + b.top - 100); }""")
                time.sleep(0.2)
                r = page.evaluate("""() => { const b = document.querySelector("[data-cx-chart]").getBoundingClientRect();
                  return [b.left + b.width * 0.5, b.top + b.height * 0.6, scrollY]; }""")
                assert 100 < r[1] < 600, r
                return r[0], r[1], r[2]

            readout = "() => document.querySelector('[data-cx-readout]').textContent.replace(/\\s+/g, ' ').trim()"
            rest = page.evaluate(readout)
            moved = lambda y0: page.evaluate("() => scrollY") - y0   # noqa: E731
            x, y, top = spot()
            swipe_up(x, y)
            assert moved(top) > 40, moved(top)                         # a swipe on the chart scrolls the page
            x, y, top = spot()
            touch("touchStart", x, y)                                  # a finger held still reads the chart...
            time.sleep(0.5)
            held = page.evaluate(readout)
            touch("touchEnd")
            time.sleep(0.3)
            assert held != rest, (held, rest)
            assert page.evaluate(readout) == rest                      # ...and, lifted, lets go of it
            swipe_up(x, y)
            assert moved(top) > 40, moved(top)                         # the next swipe scrolls the page again
        finally:
            browser.close()
    assert not errors, errors


def test_a_move_that_rounds_to_nothing_reads_flat():
    """Seen on USD Coin's day, 16 December: an hour that fell by a thousandth of a percent read "\u22120.00%" in the
    falling colour. A move that rounds to nothing reads 0.00%, neither up nor down; one that rounds to a hundredth
    keeps its sign and colour."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
    cx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cx)
    page = cx.STUBS.replace("const window = undefined, document = undefined;",
                            "const window = undefined, document = { documentElement: {} };\n"
                            "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    calls = """
CX.ind = {}; CX.log = false; CX.win = null;
const s = { hourly: true, t: [1797300000, 1797303600, 1797307200, 1797310800], close: [0.99961, 0.99960, 0.99950, 0.99961] };
const m = cxChartModel(s, 400);
process.stdout.write(JSON.stringify([1, 2, 3].map((j) => cxReadoutHTML(m, s, j).split("</b></span>")[1])));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([shutil.which("node"), str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    assert got == ['<span class="cx-flat">0.00%</span>', '<span class="cx-down">\u22120.01%</span>',
                   '<span class="cx-up">+0.01%</span>'], got


def test_a_dollar_coins_readout_reads_its_price_as_the_axis_does():
    """Seen on USD Coin's three months, drawn from the live file of 16 December: the readout said "Price 1" for a close of
    1.00002 beside an axis reading 1.0000 and 0.9999. On a chart that moves by less than a cent the readout's prices
    (the close, the candle, the lines on the price) read to the chart's own step, as the axis does; a coin over a
    dollar keeps its cents, and the RSI its own figures."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
    cx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cx)
    page = cx.STUBS.replace("const window = undefined, document = undefined;",
                            "const window = undefined, document = { documentElement: {} };\n"
                            "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    calls = """
CX.log = false; CX.win = null;
const t = Array.from({ length: 30 }, (_, k) => 1790000000 + k * 86400);
const usd = t.map((_, k) => (k % 3 === 0 ? 0.9998 : k % 3 === 1 ? 1.00002 : 1.0001));
CX.ind = { ma: true, rsi: true };
const s = { hourly: false, daily: t.map((tt, k) => [tt, null, null, null, usd[k], 1]), t, close: usd, from: 0, ohlc: false };
const m = cxChartModel(s, 500);
const big = t.map((_, k) => 91.5 + (k % 4));
const sb = { hourly: false, daily: t.map((tt, k) => [tt, big[k] - 0.5, big[k] + 2, big[k] - 2.5, big[k], 1]), t, close: big,
  from: 0, ohlc: true };
const mb = cxChartModel(sb, 500);
process.stdout.write(JSON.stringify({ step: m.minMove, usd: cxReadoutHTML(m, s, 28), big: cxReadoutHTML(mb, sb, 28) }));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([shutil.which("node"), str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    usd = got["usd"]
    assert abs(got["step"] - 1e-4) < 1e-12, got["step"]
    assert ">Price\n        <b>1.0000</b>" in usd and ">MA 20\n        <b>1.0000</b>" in usd, usd
    rsi = usd.split(">RSI 14\n        <b>")[1].split("</b>")[0]
    assert len(rsi.split(".")[-1]) <= 2, rsi                           # the RSI keeps its own figures
    # A coin over a dollar reads as before: day 28 opened at 91, reached 93.5 and 89, and closed at 91.5.
    assert "O <b>91</b> H <b>93.5</b> L <b>89</b> C <b>91.5</b>" in got["big"], got["big"]


def _dragged_back_tiny_coin(pw, viewport):
    """A phone's chart of a coin priced around $0.0000123 (its price scale is wide: 80 to 88 pixels), three months,
    dragged back in time so "Latest \u2192" shows. Returns the page and its errors."""
    end = 1797379200
    closes = [0.0000123 * (1 + 0.3 * ((k % 40) / 40)) for k in range(730)]
    daily = [[end - (729 - k) * DAY, c * 0.99, c * 1.02, c * 0.97, c, 1000 + k] for k, c in enumerate(closes)]
    coin = {"id": "tiny", "sym": "TINY", "name": "Tiny", "kind": "coin", "price": closes[-1], "chart": True,
            "rank": 90, "chg_24h": 1.0, "chg_7d": 2.0, "spark": [1, 2, 3]}
    doc = {"daily": daily, "weekly": [], "ohlc": True, "source": "Coinbase", "spark7": [], "spark_end": end}
    board = {"coins": [coin], "updated": end + 15 * 3600, "categories": [], "news": []}
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{css('styles.css')}</style><style>{css('crypto.css')}</style>"
            f"<style>html {{ scroll-behavior: auto !important; }}</style></head><body>"
            f"<div style='margin:0 16px'><div id='crypto-body'></div></div></body></html>")
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    browser = pw.chromium.launch(**kw)
    page = browser.new_page(viewport=viewport)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_content(html)
    page.add_script_tag(content=(ROOT / "web/vendor/lightweight-charts.standalone.production.js").read_text(encoding="utf-8"))
    page.add_script_tag(content=BROWSER_STUBS + JS + "\n;window.__cx = { CX, cxCoinHTML, cxWireCoin, cxLoadCoin };")
    page.evaluate("""async ([board, doc]) => {
      const { CX, cxCoinHTML, cxWireCoin, cxLoadCoin } = window.__cx;
      CX.board = board;
      CX.file.tiny = { at: Date.now(), doc };
      state.cryptoCoin = "tiny";
      CX.ind = { ma: false, vol: false, rsi: false, macd: false, bb: false };
      CX.range = "3M"; CX.interval = "D"; CX.quote = "USD"; CX.log = false; CX.win = null;
      const host = document.getElementById("crypto-body");
      host.innerHTML = cxCoinHTML(board, board.coins[0]);
      cxWireCoin(host, board, board.coins[0]);
      await cxLoadCoin(host, board.coins[0]);
      await new Promise((r) => setTimeout(r, 500));
    }""", [board, doc])
    chart = page.locator("[data-cx-chart]")
    chart.scroll_into_view_if_needed()
    bb = chart.bounding_box()
    page.mouse.move(bb["x"] + bb["width"] * 0.2, bb["y"] + 60)
    page.mouse.down()
    for k in range(1, 15):
        page.mouse.move(bb["x"] + bb["width"] * (0.2 + 0.04 * k), bb["y"] + 60)
        page.wait_for_timeout(15)
    page.mouse.up()
    page.wait_for_timeout(400)
    return browser, page, errors


def test_in_a_browser_latest_sits_left_of_a_wide_price_scale():
    """Found by the review of 16 December: "Latest \u2192" sat a fixed 64 pixels from the chart's right edge, but the
    price scale is as wide as its labels, 80 to 88 pixels for a coin at $0.0000123, so on a phone the button covered
    the first digits of a price. It sits 8 pixels left of the scale's own width now."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    with sync_playwright() as pw:
        browser, page, errors = _dragged_back_tiny_coin(pw, {"width": 360, "height": 740})
        try:
            got = page.evaluate("""() => { const box = document.querySelector("[data-cx-chart]"), go = box.querySelector(".cx-latest");
              const b = box.getBoundingClientRect(), g = go.getBoundingClientRect();
              return { hidden: go.hidden, scale: window.__cx.CX.chart.priceScale("right", 0).width(), boxRight: b.right,
                       goRight: g.right, goLeft: g.left }; }""")
        finally:
            browser.close()
    assert got["hidden"] is False and got["scale"] >= 70, got
    assert got["goRight"] <= got["boxRight"] - got["scale"] - 7.5 and got["goLeft"] > 0, got
    assert not errors, errors


def test_in_a_browser_latest_pressed_from_the_keyboard_leaves_the_focus_on_the_chart():
    """Found by the review of 16 December: pressed from the keyboard, "Latest \u2192" hid itself once the chart was
    back at the latest candle and the focus fell to the page's body (no focus ring, nothing for a screen reader to
    say). It goes to the chart the button moved now: the chart's box takes focus, though it is not in the tab order."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    with sync_playwright() as pw:
        browser, page, errors = _dragged_back_tiny_coin(pw, {"width": 1280, "height": 900})
        try:
            page.focus(".cx-latest")
            page.keyboard.press("Enter")
            page.wait_for_timeout(1500)
            got = page.evaluate("""() => { const a = document.activeElement, box = document.querySelector("[data-cx-chart]");
              const r = window.__cx.CX.chart.timeScale().getVisibleLogicalRange();
              return { hidden: document.querySelector(".cx-latest").hidden, onChart: a === box, tag: a.tagName,
                       tabindex: box.getAttribute("tabindex"), role: box.getAttribute("role"), label: box.getAttribute("aria-label"),
                       to: r.to }; }""")
        finally:
            browser.close()
    assert got["hidden"] is True and got["to"] >= 729, got
    assert got["onChart"] is True and got["tabindex"] == "-1", got
    assert got["role"] == "group" and got["label"] == "Tiny chart", got
    assert not errors, errors


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
