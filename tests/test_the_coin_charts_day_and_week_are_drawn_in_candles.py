"""The coin chart's day and week are drawn in candles where the coin's file has Coinbase's hourly candles
(web/js/crypto.js cxHourCandles, cxSeries, cxChartModel; the builder's half is
tests/test_the_day_and_week_are_coinbases_hourly_candles.py).

The owner, 16 December 2026, with pictures of the day and week charts beside the month's: "the week and day charts
should look how the month charts look with the nice candles and not just straight lines". What is held here:
  * the hours sit on the reader's own clock, and the night the clocks go back the repeated hour is one candle, its
    open the first hour's and its close the second's, nothing lost and no time given twice to the library;
  * the day opens on the last 24 candles and the week on the last 168, with every candle held behind them to drag
    back to; the moving averages, Hull, Bollinger, volume, RSI and MACD are worked out over the hours and named so;
    the daily overlays (the 200-week average, the power law, the range ahead, the read's calls) stay off them;
  * the hours the builder ships (coin_file) draw the 200-hour average from the week's first candle;
  * a coin whose file has no hourly candles (Coinbase does not list it, or they are stale) keeps CoinGecko's line;
  * in a browser, 1D is TradingView's candles with the hours under them, the readout reads an hour's candle, and
    dragging back shows "Latest →".
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
_cx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cx)
_spec2 = importlib.util.spec_from_file_location("_cxtv", ROOT / "tests" / "test_the_coin_chart_is_tradingviews.py")
_tv = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(_tv)

HOUR = 3600
DAY = 86400
JS = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
END = 1797379200 + 15 * HOUR                       # 16 December 2026, 15:00 UTC: the hour running


def _hours(n=336, end=END, start=40000.0):
    rows = []
    for k in range(n):
        c = start + 25 * k + (300 if k % 7 == 0 else 0)
        rows.append([end - (n - 1 - k) * HOUR, c - 40, c + 90, c - 120, c, 5.0 + k % 11])
    return rows


def _model_run(calls: str) -> dict:
    """The page's script in node, with a document enough for the chart's model (its colours come from the theme)."""
    node = shutil.which("node")
    if not node:
        return {}
    page = _cx.STUBS.replace("const window = undefined, document = undefined;",
                             "const window = undefined, document = { documentElement: {} };\n"
                             "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    assert page != _cx.STUBS
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + JS + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def test_the_hours_sit_on_the_readers_clock_and_the_repeated_hour_is_one_candle():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    t0 = 1793502000                                   # 1 November 2026, 03:00 UTC: 11 PM in New York, still EDT
    rows = [[t0 + k * HOUR, 10.0 + k, 12.0 + k, 9.0 + k, 11.0 + k, 5.0 + k] for k in range(5)]
    rows[3] = [t0 + 3 * HOUR, 13.0, 16.0, 8.0, 12.5, 7.0]  # 06:00 UTC: 1 AM again, now EST
    rows.insert(1, [t0 + HOUR // 2, 0, 1, 1, 1, 1])        # a candle missing a price is left out
    summer = [[1782907200, 5.0, 6.0, 4.0, 5.5, None]]     # 1 July 2026, 12:00 UTC: 8 AM in New York
    got = _model_run(f"""process.env.TZ = "America/New_York";
process.stdout.write(JSON.stringify({{ fall: cxHourCandles({json.dumps(rows)}), summer: cxHourCandles({json.dumps(summer)}),
  none: [cxHourCandles(null), cxHourCandles([[1, null, 2, 1, 2, 3]])] }}));""")
    if not got:
        return
    fall = got["fall"]
    local = lambda h: 1793491200 + h * HOUR                # 1 November 2026 00:00, as the library will read it
    assert [r[0] for r in fall] == [local(-1), local(0), local(1), local(2)], [r[0] for r in fall]
    # 05:00 and 06:00 UTC both read 1 AM: one candle, the first hour's open and the second's close.
    assert fall[2] == [local(1), 12.0, 16.0, 8.0, 12.5, 14.0], fall[2]
    assert fall[3] == [local(2), 14.0, 16.0, 13.0, 15.0, 9.0], fall[3]
    assert got["summer"] == [[1782907200 - 4 * HOUR, 5.0, 6.0, 4.0, 5.5, None]], got["summer"]
    assert got["none"] == [[], []]


def test_the_day_and_week_open_on_their_candles_with_the_hours_indicators():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    rows = _hours()
    got = _model_run(f"""process.env.TZ = "UTC";
const rows = {json.dumps(rows)};
const doc = {{ hourly: rows, hourly_at: {END + 20 * 60}, source: "Coinbase", spark7: [1, 2, 3, 4], spark_end: {END} }};
const c = {{ id: "bitcoin", sym: "BTC", chart: true, spark: [1, 2, 3] }};
CX.quote = "USD"; CX.interval = "D"; CX.log = false; CX.win = null;
CX.ind = {{ ma: true, hma: true, bb: true, vol: true, rsi: true, macd: true, w200: true, pl: true, ahead: true, calls: true }};
const day = cxSeries(doc, c, "1D"), week = cxSeries(doc, c, "1W");
day.calls = [[rows[300][0], "up", 2.0, true]];           // a daily call: never drawn on an hour's candle
day.pl = {{ fit: true }};
const m = cxChartModel(day, 500), mw = cxChartModel(week, 500);
const line = cxSeries({{ spark7: [1, 2, 3, 4], spark_end: {END} }}, c, "1D");
const one = cxSeries({{ hourly: [rows[0]], spark7: [1, 2, 3, 4], spark_end: {END} }}, c, "1W");
const ml = cxChartModel(line, 500);
const ma200 = m.series.find((x) => x.name === "MA 200H").data;
process.stdout.write(JSON.stringify({{
  day: {{ candles: day.candles, hourly: day.hourly, n: day.t.length, from: day.from, at: day.at, last: day.close[day.close.length - 1] }},
  week: {{ from: week.from }},
  m: {{ hourly: m.hourly, fit: !!m.fit, key: m.key, open: m.open, shut: m.shut, panes: m.panes.map((p) => p.id),
        first: [m.series[0].kind, m.series[0].main, m.series[0].data[335]], names: m.series.map((x) => x.name),
        ma200: [ma200[198], ma200[199]] }},
  mw: {{ open: mw.open, shut: mw.shut }},
  line: {{ candles: !!line.candles, hourly: line.hourly, fit: !!ml.fit, kind: ml.series[0].kind }},
  one: {{ candles: !!one.candles }},
  ro: cxReadoutHTML(m, day, null),
}}));""")
    if not got:
        return
    assert got["day"] == {"candles": True, "hourly": True, "n": 336, "from": 312, "at": END + 20 * 60,
                          "last": rows[-1][4]}, got["day"]
    assert got["week"]["from"] == 168
    m = got["m"]
    # The candles' own path: the day's last 24 candles open the window, the rest held behind it.
    assert m["hourly"] is True and m["fit"] is False and m["key"].startswith("H|USD|"), m
    assert (m["open"], m["shut"]) == (312, 335) and (got["mw"]["open"], got["mw"]["shut"]) == (168, 335)
    assert m["panes"] == ["price", "vol", "rsi", "macd"], m["panes"]
    assert m["first"] == ["candle", True, rows[-1][1:5]], m["first"]
    for name in ("MA 20H", "MA 50H", "MA 200H", "Hull 9H", "Bollinger upper", "Volume", "RSI 14", "MACD", "Signal"):
        assert name in m["names"], (name, m["names"])
    for name in ("200-week MA", "Power law", "Range ahead", "Range ahead 90%", "Read’s calls", "MA 20", "MA 20W"):
        assert name not in m["names"], (name, m["names"])
    closes = [r[4] for r in rows]
    assert m["ma200"][0] is None and abs(m["ma200"][1] - sum(closes[:200]) / 200) < 1e-6, m["ma200"]
    # No hourly candles in the file, or one alone: CoinGecko's line, fitted to the box, as before.
    assert got["line"] == {"candles": False, "hourly": True, "fit": True, "kind": "area"}, got["line"]
    assert got["one"] == {"candles": False}
    # At rest the readout reads the hour running: its hour, then its open, high, low and close.
    ro = got["ro"]
    assert ro.startswith('<span class="cx-ro-d">Dec 16, 3:00 PM</span>'), ro[:120]
    assert f"C <b>{rows[-1][4]:,.0f}</b>" in ro, ro


def test_the_hours_kept_draw_the_200_hour_average_across_the_whole_week():
    """The week opens on its last 168 candles, and the 200-hour average needs the 199 hours before them. The builder
    kept two weeks (336), so with the averages on, as they are by default, the line began 31 hours into the week (the
    review, 16 December 2026). A full store, as coin_file ships it, draws it from the week's first candle."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    import crypto_build as B
    # The hours as the builder ships them: a store holding a day more than it keeps, through coin_file.
    shipped = B.coin_file({"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, None, END,
                          hourly={"rows": _hours(B.KEEP_HOURS + 24), "at": END})["hourly"]
    assert len(shipped) == B.KEEP_HOURS and shipped[-1][0] == END, (len(shipped), shipped[-1][0] - END)
    got = _model_run(f"""process.env.TZ = "UTC";
const doc = {{ hourly: {json.dumps(shipped)}, hourly_at: {END + 20 * 60}, source: "Coinbase" }};
const c = {{ id: "bitcoin", sym: "BTC", chart: true, spark: [1, 2, 3] }};
CX.quote = "USD"; CX.interval = "D"; CX.log = false; CX.win = null;
const week = cxSeries(doc, c, "1W"), m = cxChartModel(week, 500);
const ma200 = (m.series.find((x) => x.name === "MA 200H") || {{ data: [] }}).data;
process.stdout.write(JSON.stringify({{ on: CX.ind.ma === true, n: week.t.length, from: week.from, drawn: ma200.length,
  missing: ma200.slice(week.from).filter((v) => v == null).length }}));""")
    if not got:
        return
    assert got["on"], "the moving averages are on by default"
    assert got["n"] == got["drawn"] == B.KEEP_HOURS and got["n"] - got["from"] == 168, got
    assert got["missing"] == 0, got


def test_the_hours_follow_the_zone_picked_in_settings():
    """Every other time on the site is printed in the zone picked in Settings (tzTime; tests/test_settings.py holds the
    site to one zone). The hourly charts moved their hours by the device's own offset, and the candles' "fetched at"
    and the top's "since" printed the device's clock, so a reader in New York who picked Tokyo would have read the
    games in Tokyo's time and the charts in New York's (found when the full gate on 430a46a3 failed test_settings on
    the "fetched at"). The candles, the hourly line, the top's line and those two times follow the zone picked now,
    hour by hour; with no zone picked, or one the browser does not know, the device's own, as before."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    t0 = 1793502000                                   # 1 November 2026, 03:00 UTC: 11 PM in New York, noon in Tokyo
    rows = [[t0 + k * HOUR, 10.0 + k, 12.0 + k, 9.0 + k, 11.0 + k, 5.0] for k in range(5)]
    got = _model_run(f"""process.env.TZ = "America/New_York";
let ZONE = "Asia/Tokyo";
const settings = () => ({{ tz: ZONE }});
const tzTime = (d, o) => new Date(d).toLocaleString("en-US",
  Object.assign(ZONE ? {{ timeZone: ZONE }} : {{}}, o || {{ hour: "numeric", minute: "2-digit" }}));
const rows = {json.dumps(rows)};
const run = (printed = true) => {{
  CX.quote = "USD"; CX.interval = "D"; CX.log = false; CX.win = null; CX.ind = {{}};
  const candles = cxHourCandles(rows).map((r) => r[0]);
  const line = cxChartModel({{ hourly: true, t: rows.map((r) => r[0]), close: rows.map((r) => r[4]) }}, 400).axis;
  const top = cxHomeData({{ t: rows.map((r) => r[0]), v: rows.map((r) => r[4]), from: 0 }}, true).data.map((x) => x.time);
  const since = printed ? cxHomeSpanLabel({{ late: true, t: rows.map((r) => r[0]), from: 1, step: 3600 }}, "1W") : "";
  return {{ candles, line, top, since }};
}};
const tokyo = run();
ZONE = ""; const home = run();
ZONE = "Not/AZone"; const bad = run(false);       // (Settings offers only zones that exist; the charts cope all the same)
process.stdout.write(JSON.stringify({{ tokyo, home, bad }}));""")
    if not got:
        return
    tokyo = [t0 + 9 * HOUR + k * HOUR for k in range(5)]                 # Tokyo is 9 hours ahead, all year
    assert got["tokyo"]["candles"] == tokyo and got["tokyo"]["line"] == tokyo and got["tokyo"]["top"] == tokyo, got["tokyo"]
    assert got["tokyo"]["since"] == "since Nov 1, 1:00 PM", got["tokyo"]["since"]
    # No zone picked: New York's own, the repeated 1 AM merged (11 PM, midnight, 1 AM, 2 AM).
    local = lambda h: 1793491200 + h * HOUR                              # noqa: E731
    assert got["home"]["candles"] == [local(-1), local(0), local(1), local(2)], got["home"]["candles"]
    assert got["home"]["line"] == got["home"]["candles"] and got["home"]["since"] == "since Nov 1, 12:00 AM", got["home"]
    assert got["bad"]["candles"] == got["home"]["candles"], got["bad"]   # a zone the browser does not know
    draw = _tv._body("async function cxDraw(", "/* The time axis's height in pixels")
    assert 'const asOf = s.at && typeof tzTime === "function" ? tzTime(s.at * 1000) : "";' in draw
    assert "getTimezoneOffset" not in JS.replace("return -new Date(t * 1000).getTimezoneOffset() * 60;", ""), \
        "an hour is moved by the device's offset outside cxClockShift"


# TradingView's library as far as the chart's drawing needs it in node: every series records what it is handed.
DRAW_STUB = r"""
const drawn = [], noop = () => {};
const stubSeries = (kind) => ({ setData: (d) => drawn.push({ kind, d }), createPriceLine: noop, applyOptions: noop });
const stubTs = { fitContent: noop, setVisibleLogicalRange: noop, subscribeVisibleLogicalRangeChange: noop,
  scrollToRealTime: noop, subscribeSizeChange: noop, getVisibleLogicalRange: () => null };
const stubChart = { addSeries: (k) => stubSeries(k), addCustomSeries: () => stubSeries("Custom"), panes: () => [],
  priceScale: () => ({ applyOptions: noop, width: () => 60 }), timeScale: () => stubTs, subscribeCrosshairMove: noop,
  remove: noop };
const stubLwc = { createChart: () => stubChart, AreaSeries: "Area", LineSeries: "Line", CandlestickSeries: "Candlestick",
  HistogramSeries: "Histogram", LineStyle: { Solid: 0, Dashed: 2 }, CrosshairMode: { Normal: 0, Magnet: 1 },
  TrackingModeExitMode: { OnTouchEnd: 0 }, PriceScaleMode: { Logarithmic: 1 } };
"""


def test_the_night_the_clocks_go_back_the_days_line_ends_on_the_price_now():
    """Found by the review of 16 December: on CoinGecko's hourly line (a coin Coinbase does not list) the two hours
    that read the same the night the clocks go back kept the earlier, so a day drawn in the hour after the change
    ended on the price an hour before. The later one stands now, as on the top of the Markets tab (cxHomeData)."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    end = 1793491200 + 6 * HOUR + 35 * 60            # 1 November 2026, 06:35 UTC: 1:35 AM in New York, now EST
    got = _model_run(DRAW_STUB + f"""process.env.TZ = "America/New_York";
const doc = {{ spark7: Array.from({{ length: 168 }}, (_, i) => 70000 + 10 * i), spark_end: {end} }};
const c = {{ id: "kaspa", sym: "KAS", chart: true, spark: [1, 2, 3] }};
CX.quote = "USD"; CX.interval = "D"; CX.log = false; CX.win = null; CX.ind = {{}};
const s = cxSeries(doc, c, "1D");
cxDrawLwc(stubLwc, {{}}, cxChartModel(s, 400));
const area = drawn.find((x) => x.kind === "Area").d;
process.stdout.write(JSON.stringify({{ n: area.length, last: area[area.length - 1], tail: area.slice(-3).map((p) => p.time),
  rising: area.every((p, i) => i === 0 || p.time > area[i - 1].time) }}));""")
    if not got:
        return
    local = lambda h, mins=35: 1793491200 + h * HOUR + mins * 60   # noqa: E731  (1 November, as the library reads it)
    # 25 hours back from the end, two of them 1:35 AM: 24 points, the last the price now at 1:35 AM.
    assert got["n"] == 24 and got["rising"] is True, got
    assert got["last"] == {"time": local(1), "value": 71670}, got["last"]
    assert got["tail"] == [local(-1), local(0), local(1)], got["tail"]


def test_the_days_line_reads_the_hour_and_its_price_under_the_crosshair():
    """Found by the review of 16 December: on CoinGecko's hourly line (a coin Coinbase does not list) nothing read the
    price at an hour. The readout was left empty, the drawing returned before it heard the crosshair, and the
    crosshair's own label is the price at the pointer's height. The line has the readout now: the hour, on the
    reader's clock, its price and the move from the hour before; at rest, the last hour."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    got = _model_run(DRAW_STUB + f"""process.env.TZ = "America/New_York";
const doc = {{ spark7: Array.from({{ length: 168 }}, (_, i) => 44000 + 10 * i), spark_end: {END + 35 * 60} }};
const c = {{ id: "kaspa", sym: "KAS", chart: true, spark: [1, 2, 3] }};
CX.quote = "USD"; CX.interval = "D"; CX.log = false; CX.win = null; CX.ind = {{}};
const s = cxSeries(doc, c, "1D"), m = cxChartModel(s, 400);
const heard = [];
stubChart.subscribeCrosshairMove = (fn) => heard.push(fn);
const shown = [];
cxDrawLwc(stubLwc, {{}}, m, {{ show: (j) => shown.push(j) }});
heard.forEach((fn) => fn({{ point: {{ x: 5, y: 5 }}, logical: 3 }}));
heard.forEach((fn) => fn({{}}));
process.stdout.write(JSON.stringify({{ heard: heard.length, shown, rest: cxReadoutHTML(m, s, null), at3: cxReadoutHTML(m, s, 3),
  first: m.axis[0] }}));""")
    if not got:
        return
    assert got["heard"] == 1 and got["shown"] == [3, None], got
    # 15:35 UTC is 10:35 AM in New York: the last of 168 hours, 44,000 + 10 * 167, up from 45,660 the hour before. The
    # day is the last 25 hours, so its fourth place is 15:35 + 3 hours the day before, 45,460.
    rest = got["rest"]
    assert rest.startswith('<span class="cx-ro-d">Dec 16, 10:35 AM</span>'), rest[:120]
    assert "Price\n        <b>45,670</b>" in rest and '<span class="cx-up">+0.02%</span>' in rest, rest
    assert got["at3"].startswith('<span class="cx-ro-d">Dec 15, 1:35 PM</span>') and "<b>45,460</b>" in got["at3"], got["at3"]


def test_the_note_says_whose_candles_and_the_draw_gives_them_their_panes():
    draw = _tv._body("async function cxDraw(", "/* The time axis's height in pixels")
    assert "s.candles\n    ? `Candles: ${cxEsc((doc && doc.source) || \"Coinbase\")}, an hour each, in your own time" in draw
    assert "a line, since they carry no open, high or low" in draw
    assert "1 + (s.hourly && !s.candles ? 0 :" in draw
    assert "cxReadoutShow(ro, cxReadoutHTML(m, s, j))" in draw
    lwc = _tv._body("function cxDrawLwc(", "/* THE READOUT")
    assert "if (m.fit) {\n    ts.fitContent();" in lwc and "if (m.hourly) {\n    ts.fitContent();" not in lwc


def test_the_guide_says_the_day_and_week_are_an_hours_candles():
    # The Guide's "Moving through the history" said only days and weeks; it reads the hours too now, and whose they are.
    start = JS.index('["Moving through the history", "')
    entry = JS[start:JS.index('"],', start)]
    assert "1D and 1W are candles an hour each, up to three weeks of them, where Coinbase lists the coin" in entry, entry
    assert "CoinGecko’s hourly line where it does not" in entry and "the move from the candle before" in entry


def test_in_a_browser_the_day_is_candles_with_the_hours_under_them():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    end = 1797379200
    closes = [20000 + 40 * k for k in range(730)]
    daily = [[end - (729 - k) * DAY, c - 50, c + 300, c - 300, c, 1000 + k] for k, c in enumerate(closes)]
    hours = _hours(end=end + 15 * HOUR, start=closes[-1] - 25 * 335)
    coin = {"id": "bitcoin", "sym": "BTC", "name": "Bitcoin", "kind": "coin", "price": hours[-1][4], "chart": True,
            "rank": 1, "chg_24h": 1.0, "chg_7d": 2.0, "spark": [1, 2, 3]}
    doc = {"daily": daily, "weekly": [], "ohlc": True, "source": "Coinbase", "hourly": hours,
           "hourly_at": end + 15 * HOUR + 1200, "spark7": [closes[-1] + (i % 5) * 10 for i in range(169)],
           "spark_end": end + 15 * HOUR}
    board = {"coins": [coin], "updated": end + 15 * HOUR, "categories": [], "news": []}
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{css('styles.css')}</style><style>{css('crypto.css')}</style>"
            f"<style>html {{ scroll-behavior: auto !important; }}</style></head><body>"
            f"<div style='margin:0 16px'><div id='crypto-body'></div></div></body></html>")
    state = """() => { const CX = window.__cx.CX, ch = CX.chart, r = ch.timeScale().getVisibleLogicalRange();
      const ps = ch.panes(), first = ps[0].getSeries()[0];
      return { kind: first.seriesType(), panes: ps.length, from: r.from, to: r.to,
               ro: document.querySelector('[data-cx-readout]').textContent.replace(/\\s+/g, ' ').trim(),
               note: document.querySelector('[data-cx-chart-note]') ? document.querySelector('[data-cx-chart-note]').textContent : '',
               latest: document.querySelector('.cx-latest') ? document.querySelector('.cx-latest').hidden : null,
               timeVisible: ch.options().timeScale.timeVisible }; }"""
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, timezone_id="UTC")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_content(html)
            page.add_script_tag(content=(ROOT / "web/vendor/lightweight-charts.standalone.production.js").read_text(encoding="utf-8"))
            page.add_script_tag(content=_tv.BROWSER_STUBS + JS + "\n;window.__cx = { CX, cxCoinHTML, cxWireCoin, cxLoadCoin };")
            page.evaluate("""async ([board, doc]) => {
              const { CX, cxCoinHTML, cxWireCoin, cxLoadCoin } = window.__cx;
              CX.board = board;
              CX.file.bitcoin = { at: Date.now(), doc };
              const c = board.coins[0];
              state.cryptoCoin = c.id;
              CX.ind = { ma: true, vol: true, rsi: true, macd: false, bb: false };
              CX.range = "1D"; CX.interval = "D"; CX.quote = "USD"; CX.log = false; CX.win = null;
              const host = document.getElementById("crypto-body");
              host.innerHTML = cxCoinHTML(board, c);
              cxWireCoin(host, board, c);
              await cxLoadCoin(host, c);
              await new Promise((r) => setTimeout(r, 600));
            }""", [board, doc])
            day = page.evaluate(state)
            assert day["kind"] == "Candlestick" and day["panes"] == 3 and day["timeVisible"] is True, day
            assert abs(day["from"] - 311.5) < 0.01 and abs(day["to"] - 335.5) < 0.01, day
            assert day["ro"].startswith("Dec 16, 3:00 PM O"), day["ro"]
            assert "an hour each, in your own time" in day["note"], day["note"]
            assert day["latest"] is True, day
            # Dragged right: back through the hours, and the way back to the latest candle shows.
            chart = page.locator("[data-cx-chart]")
            chart.scroll_into_view_if_needed()
            bb = chart.bounding_box()
            page.mouse.move(bb["x"] + bb["width"] * 0.3, bb["y"] + 60)
            page.mouse.down()
            for k in range(1, 15):
                page.mouse.move(bb["x"] + bb["width"] * (0.3 + 0.04 * k), bb["y"] + 60)
                page.wait_for_timeout(15)
            page.mouse.up()
            page.wait_for_timeout(300)
            back = page.evaluate(state)
            assert back["to"] < day["to"] - 3 and back["latest"] is False, back
            # The week: the last 168 candles.
            page.click('[data-cx-range="1W"]')
            page.wait_for_timeout(600)
            week = page.evaluate(state)
            assert week["kind"] == "Candlestick" and abs(week["from"] - 167.5) < 0.01 and abs(week["to"] - 335.5) < 0.01, week
        finally:
            browser.close()
    assert not errors, errors


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
