"""The crypto page draws what the engine wrote (web/js/crypto.js, run under node on the engine's own output): the
daily report, the indicator board, the long view, the outlook's record and the screener.

What is held here:
  * every piece renders from a real engine document — cryptoreport.report, cryptotech.summary, cryptocycle.cycle,
    cryptooutlook's walk-forward record — with no "undefined", "NaN" or "null" leaking into the page;
  * a coin's name from a feed is escaped wherever it is drawn (a name is other people's string);
  * a free reader sees the report's lock and the outlook's record, never the report;
  * the screener's filters and its members' columns sort and cut the rows the way their labels say;
  * a search past the list finds coins in the index and links them by id;
  * the On-chain tab draws DefiLlama's and mempool.space's numbers as the parsers left them, escapes a feed's names,
    and says plainly when the feeds have not answered yet;
  * a coin's "How it moves" card draws engine/cryptorisk's own summary — Bitcoin not against itself, a dollar coin
    not at all — with a row a year in the months' table and the month under way marked; a coin's own on-chain card
    appears only for a chain's token, a dollar coin the feed lists, or Bitcoin;
  * the Guide has an entry for every measure the pages name, one folding card a subject, curly apostrophes only;
  * the members' file is kept ten minutes, a sealed copy half a minute (a member's server error is answered with the
    sealed public copy), and a file that never came says so instead of "Loading…" for as long as the page is open.
"""

from __future__ import annotations

import json
import re
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptocycle as Y                   # noqa: E402
from engine import cryptooutlook as O                 # noqa: E402
from engine import cryptoread as R                    # noqa: E402
from engine import cryptoreport as P                  # noqa: E402
from engine import cryptorisk as K                    # noqa: E402
from engine import cryptotech as T                    # noqa: E402
from engine.sources import onchain as OC              # noqa: E402

DAY = 86400
JAN_2015 = 16436

# The page's globals crypto.js leans on (app.js's), as thin stand-ins: enough to draw, nothing to hide behind.
STUBS = r"""
const window = undefined, document = undefined;
const state = { view: "crypto", cryptoCoin: "" };
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const escapeAttr = escapeHtml;
const icon = (name) => `<i data-icon="${name}"></i>`;
const memberLockHTML = (title, body) => `<div class="member-lock"><b>${escapeHtml(title)}</b><p>${escapeHtml(body)}</p></div>`;
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const safeHref = (u) => u;
const boardFetch = async () => ({ ok: false, status: 503 });     // CoinGecko's search, busy: no network here
"""


def _walk(seed, n, start_day, vol=0.03, drift=0.0005):
    rnd = random.Random(seed)
    p, rows = 100.0, []
    for k in range(n):
        o = p
        p *= math.exp(drift + rnd.gauss(0, vol))
        rows.append([(start_day + k) * DAY, o, max(o, p) * 1.01, min(o, p) * 0.99, p, 1000.0])
    return rows


def _engine_docs():
    btc = _walk(1, 1800, JAN_2015)
    stores = {"bitcoin": btc, "c1": _walk(2, 1500, JAN_2015 + 300), "c2": _walk(3, 1500, JAN_2015 + 300, drift=-0.0005)}
    tables = O.build(stores, btc)
    record = tables.record()
    regime = O.regime_by_day(btc)
    coin = {"id": "c1", "sym": "EVL", "name": "Evil <script>alert(1)</script> Coin", "kind": "coin", "price": 1.0}
    read = R.read(stores["c1"][-1000:])
    tech = T.summary(stores["c1"][-1000:])
    cyc = Y.cycle(stores["c1"], "c1")
    outlook = tables.outlook(stores["c1"][-1000:], regime)
    rep = P.report(coin, read, tech, cyc, outlook, record,
                   market={"fng": {"value": 20, "label": "Fear"}, "btc_up": True})
    btc_cycle = Y.cycle(btc, "bitcoin")
    return coin, read, tech, cyc, outlook, rep, record, btc_cycle


def _run(js_calls: str) -> dict:
    node = shutil.which("node")
    if not node:
        return {}
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "h.js"
        p.write_text(STUBS + src + "\n;" + js_calls, encoding="utf-8")
        out = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, out.stderr[-2000:]
        return json.loads(out.stdout)


def _clean(html: str, where: str):
    for bad in ("undefined", "NaN", ">null<", " null ", "[object Object]"):
        assert bad not in html, (where, bad, html[max(0, html.find(bad) - 200):html.find(bad) + 100])
    assert "<script>" not in html, (where, "a feed's name was drawn as markup")


def test_the_report_the_board_and_the_long_view_draw_from_the_engines_own_output():
    if not shutil.which("node"):
        print("  (node not installed here — the page's render runs where it is)")
        return
    coin, read, tech, cyc, outlook, rep, record, btc_cycle = _engine_docs()
    deep = {"reads": {"c1": dict(read, outlook=outlook, report=rep)}}
    board = {"coins": [coin], "outlook_record": record, "live_record": {"since": "2026-12-16", "by_h": {
        "1": {"n": 40, "hit_rate": 0.55}}}, "reads": {"c1": {"lean": read["lean"]}}}
    calls = f"""
const d = {json.dumps(board)}, c = {json.dumps(coin)}, deep = {json.dumps(deep)};
CX.deep = {{ at: Date.now(), doc: deep }};
CX.index = null;
const btc = Object.assign({{}}, c, {{ id: "bitcoin", name: "Bitcoin" }});
process.stdout.write(JSON.stringify({{
  report: cxReportHTML(d, c, deep),
  tech: cxTechHTML({{ tech: {json.dumps(tech)} }}, c),
  cycle: cxCycleHTML({{ cycle: {json.dumps(cyc)} }}, c),
  btcCycle: cxCycleHTML({{ cycle: {json.dumps(btc_cycle)} }}, btc),
  read: cxReadHTML(d, c),
  record: cxOutlookRecordHTML(d),
}}));
"""
    got = _run(calls)
    for k, html in got.items():
        _clean(html, k)
    assert got["report"].count('class="cx-hz-t') == len(rep["horizons"]) >= 3
    assert "Evil &lt;script&gt;" in got["report"]
    assert "How this outlook has done" in got["report"] and "Live: days · right" in got["record"]
    assert "cx-dial" in got["tech"] and tech["label"] in got["tech"]
    assert "Mayer multiple" in got["cycle"] and "Halving clock" not in got["cycle"]
    assert "Halving clock" in got["btcCycle"] and "Power-law fair value" in got["btcCycle"]
    assert "Evil &lt;script&gt;" in got["read"] or read["label"] in got["read"]


def test_the_heading_counts_the_coins_on_the_list():
    """index.html's heading said "the top 100 coins" under a list of 250. The page writes the list's own count into it
    (30 December 2026), and nothing else in the sentence moves.
    CONTROL: without the call in renderCrypto, or with the count typed in, this fails."""
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    words = re.search(r'id="view-crypto">\s*<div class="section-title">Crypto\s*<span class="sub">([^<]+)</span>', page)
    assert words and re.search(r"top \d+ coins", words.group(1)), "the heading's sentence moved: read cxTopCount again"
    fn = re.search(r"^function cxTopCount\(n\) \{\n.*?^\}\n", src, re.S | re.M).group(0)
    room = src[src.index("async function renderCrypto(ask) {"):]
    room = room[:room.index("\n}\n")]
    call = re.search(r"^  cxTopCount\(.*\);$", room, re.M)
    assert call and room.index("No market data yet") < call.start() < room.index("host.innerHTML = cxNavHTML(\"markets\")"), \
        "counted once the list has come, before it is drawn"
    js = "const t = { nodeType: 3, nodeValue: %s };\n" % json.dumps(words.group(1)) \
        + "const document = { querySelector: (q) => q === '#view-crypto > .section-title .sub' ? { firstChild: t } : null };\n" \
        + fn + "const d = { coins: Array.from({ length: 243 }, () => ({})) };\n" + call.group(0) \
        + "\nprocess.stdout.write(t.nodeValue);"
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert got.returncode == 0, got.stderr[-600:]
    assert got.stdout == re.sub(r"top \d+ coins", "top 243 coins", words.group(1)), got.stdout


def test_a_free_reader_sees_the_lock_and_the_record_never_the_report():
    if not shutil.which("node"):
        return
    coin, read, tech, cyc, outlook, rep, record, _ = _engine_docs()
    board = {"coins": [coin], "outlook_record": record, "locked": {"reads": 3}, "reads": {}}
    sealed = {"locked": {"whole_board": 3}, "locked_reason": "subscription"}
    calls = f"""
const d = {json.dumps(board)}, c = {json.dumps(coin)};
CX.deep = {{ at: Date.now(), doc: {json.dumps(sealed)} }};
process.stdout.write(JSON.stringify({{ report: cxReportHTML(d, c, CX.deep.doc), read: cxReadHTML(d, c) }}));
"""
    got = _run(calls)
    _clean(got["report"], "report")
    assert "member-lock" in got["report"] and "How this outlook has done" in got["report"]
    assert "cx-hz-t" not in got["report"]                      # no horizon tile: the report itself is members'
    assert "member-lock" in got["read"]


def test_the_screener_cuts_and_sorts_the_way_its_labels_say():
    if not shutil.which("node"):
        return
    coins = [
        {"id": "a", "sym": "A", "name": "Alpha", "kind": "coin", "rank": 1, "price": 10, "mcap": 2e11, "cats": ["Ethereum", "Layer 1"], "tech": "Bullish", "tech_r": 0.3,
         "vol_30": 40.2, "btc_corr": 0.81, "btc_beta": 1.2, "fall_365": -30.5},
        {"id": "b", "sym": "B", "name": "Beta", "kind": "coin", "rank": 2, "price": 5, "mcap": 5e9, "cats": ["Solana", "Memes"], "tech": "Strongly bearish", "tech_r": -0.7,
         "vol_30": 95.0, "btc_corr": -0.12, "btc_beta": -0.2, "fall_365": -70.1},
        {"id": "c", "sym": "C", "name": "Gamma", "kind": "coin", "rank": 3, "price": 1, "mcap": 5e8, "cats": ["Ethereum", "Memes"], "tech": "Neutral", "tech_r": 0.0},
    ]
    reads = {"a": {"rsi": 71, "o": {"7": 0.56}, "o7": "up"}, "b": {"rsi": 22, "o": {"7": 0.44}, "o7": "down"},
             "c": {"rsi": 50, "o": {"7": 0.51}, "o7": "even"}}
    index = {"base": "https://coin-images.coingecko.com/coins/images/",
             "rows": [{"id": "far-coin", "sym": "FAR", "name": "Far <b>Coin</b>", "img": "9/large/far.png", "rank": 900,
                       "price": 0.2, "mcap": 3e7, "chg_24h": 4.2, "chg_7d": -1.0}]}
    calls = f"""
CX.board = {{ coins: {json.dumps(coins)}, reads: {json.dumps(reads)} }};
CX.index = {json.dumps(index)};
const ids = (rows) => rows.map((c) => c.id);
const out = {{}};
CX.net = "Ethereum"; out.eth = ids(cxScreen(CX.board.coins)); CX.net = "";
CX.sector = "Memes"; out.memes = ids(cxScreen(CX.board.coins)); CX.sector = "";
CX.cap = "mid"; out.mid = ids(cxScreen(CX.board.coins)); CX.cap = "";
CX.techf = "Strongly bearish"; out.bear = ids(cxScreen(CX.board.coins)); CX.techf = "";
CX.sig = "overbought"; out.hot = ids(cxScreen(CX.board.coins)); CX.sig = "oversold"; out.cold = ids(cxScreen(CX.board.coins));
CX.sig = "weekdown"; out.wkdown = ids(cxScreen(CX.board.coins)); CX.sig = "";
out.screen = cxScreenHTML(CX.board); out.freeScreen = cxScreenHTML({{ coins: CX.board.coins, reads: {{}} }});
CX.sort = {{ key: "rsi", dir: -1 }}; out.byRsi = ids(cxRows(CX.board));
CX.sort = {{ key: "o7", dir: -1 }}; out.byWeek = ids(cxRows(CX.board));
CX.sort = {{ key: "tech_r", dir: -1 }}; out.byTech = ids(cxRows(CX.board));
CX.view = "technicals"; CX.sort = {{ key: "rank", dir: 1 }};
out.table = cxTableHTML(CX.board);
CX.view = "risk"; out.risk = cxTableHTML(CX.board); CX.sort = {{ key: "vol_30", dir: -1 }}; out.byVol = ids(cxRows(CX.board));
CX.view = "technicals"; CX.sort = {{ key: "rank", dir: 1 }};
CX.q = "far"; out.more = cxMoreCoinsHTML([]);
process.stdout.write(JSON.stringify(out));
"""
    got = _run(calls)
    assert got["eth"] == ["a", "c"] and got["memes"] == ["b", "c"] and got["mid"] == ["b"] and got["bear"] == ["b"]
    # The members' signal filters read the compact reads; a free reader's list has no Signals filter at all.
    assert got["hot"] == ["a"] and got["cold"] == ["b"] and got["wkdown"] == ["b"]
    assert 'data-cx-sel="sig"' in got["screen"] and 'data-cx-sel="sig"' not in got["freeScreen"]
    assert got["byRsi"] == ["a", "c", "b"] and got["byWeek"] == ["a", "c", "b"] and got["byTech"] == ["a", "c", "b"]
    _clean(got["table"], "table")
    assert "Strongly bearish" in got["table"] and '<span class="cx-up">56%</span>' in got["table"]
    assert '<span class="">51%</span>' in got["table"]                # a number the record has not earned stays plain
    _clean(got["risk"], "risk")
    assert "Volatility 30d" in got["risk"] and "95%" in got["risk"] and "−0.12" in got["risk"] and "−0.20×" in got["risk"]
    assert got["byVol"][:2] == ["b", "a"]                          # a coin with no number sorts after the ones with
    _clean(got["more"], "more")
    assert 'href="#crypto/far-coin"' in got["more"] and "Far &lt;b&gt;Coin&lt;/b&gt;" in got["more"]


def test_the_onchain_tab_draws_the_feeds_numbers_and_escapes_their_names():
    if not shutil.which("node"):
        return
    chains = OC.parse_chains([{"name": "Ethereum", "tvl": 6.1e10, "tokenSymbol": "ETH", "gecko_id": "ethereum"},
                              {"name": "OP Mainnet", "tvl": 2.2e9}])
    chains[0].update(chg_1d=-1.25, chg_7d=3.5, chg_30d=-12.0)          # OP Mainnet's history not read yet
    stables = OC.parse_stablecoins({"peggedAssets": [
        {"name": "Tether", "symbol": "USDT", "pegType": "peggedUSD", "circulating": {"peggedUSD": 1.86e11},
         "circulatingPrevDay": {"peggedUSD": 1.85e11}, "circulatingPrevWeek": {"peggedUSD": 1.83e11},
         "circulatingPrevMonth": {"peggedUSD": 1.8e11}},
        {"name": "Sly <img src=x onerror=alert(1)> Dollar", "symbol": "sly", "pegType": "peggedUSD",
         "circulating": {"peggedUSD": 1e9}}]})
    dexs = OC.parse_dexs({"total24h": 1.9e10, "total7d": 1.2e11, "change_1d": -4.2,
                          "protocols": [{"displayName": "Uniswap V3", "total24h": 2.1e9, "change_1d": 3.3,
                                         "chains": ["Ethereum", "Base"]}]})
    btc = OC.parse_btc_network({"fastestFee": 4, "hourFee": 2, "minimumFee": 1},
                               {"difficultyChange": 2.37, "estimatedRetargetDate": 1766100000123, "remainingBlocks": 778},
                               {"currentHashrate": 1.31e21, "currentDifficulty": 1.49e14,
                                "hashrates": [{"avgHashrate": 1e21 + i * 1e19} for i in range(30)]})
    apps = [{"name": "Aave V3", "sym": "AAVE", "tvl": 3e10, "chg_1d": 1.0, "chg_7d": 10.0, "category": "Lending",
             "chains": ["Ethereum", "Base"]},
            {"name": "Sly <script>x</script> Swap", "sym": None, "tvl": 1e9, "chg_1d": None, "chg_7d": None,
             "category": "Dexs", "chains": []}]
    perps = [{"sym": "BTC", "funding_apr": 10.95, "oi_usd": 2.7e9, "vol_24h": 2e9},
             {"sym": "ETH", "funding_apr": -17.52, "oi_usd": 1.5e9, "vol_24h": None}]
    full = {"onchain": {"chains": chains, "stables": stables, "dexs": dexs, "btc": btc, "apps": apps, "perps": perps}}
    calls = f"""
process.stdout.write(JSON.stringify({{
  full: cxOnchainHTML({json.dumps(full)}),
  btcOnly: cxOnchainHTML({json.dumps({"onchain": {"chains": [], "stables": {}, "dexs": {}, "btc": btc}})}),
  none: cxOnchainHTML({{}}),
}}));
"""
    got = _run(calls)
    for k, html in got.items():
        _clean(html, k)
    full_html = got["full"]
    assert "Where the money sits" in full_html and "Ethereum" in full_html and "OP Mainnet" in full_html
    assert "Sly &lt;img" in full_html and "<img" not in full_html          # a feed's name is never markup
    assert "Bitcoin’s network" in full_html and "1,310" in full_html and "sat/vB" in full_html
    assert "Decentralised exchanges" in full_html and "Uniswap V3" in full_html
    assert "The largest apps" in full_html and "Aave V3" in full_html and "Lending · Ethereum, Base" in full_html
    assert "Sly &lt;script&gt;" in full_html
    assert "Leverage" in full_html and '<span class="cx-up">+10.9%</span>' in full_html     # 10.95 a year, to one place
    assert '<span class="cx-down">−17.5%</span>' in full_html and "hyperliquid.xyz" in full_html
    assert "defillama.com" in full_html and "mempool.space" in full_html
    assert "Where the money sits" not in got["btcOnly"] and "Bitcoin’s network" in got["btcOnly"]
    assert "have not answered yet" in got["none"]


def test_how_it_moves_and_a_coins_own_onchain_card_draw_what_the_engine_wrote():
    if not shutil.which("node"):
        return
    btc = _walk(1, 800, JAN_2015 + 3000)
    eth = _walk(2, 800, JAN_2015 + 3000)
    risk_eth, risk_btc = K.summary(eth, btc), K.summary(btc, btc, is_btc=True)
    years = sorted({m[0] for m in risk_eth["monthly"]["months"]})
    onchain = {"chains": [{"name": "Ethereum", "tvl": 6.1e10, "sym": "ETH", "gecko_id": "ethereum", "chg_7d": 5.3, "chg_30d": -2.0}],
               "stables": {"total": 3e11, "coins": [{"name": "Tether", "sym": "USDT", "gecko_id": "tether", "supply": 1.86e11,
                                                      "chg_7d": 1.64, "chg_30d": 3.33}]},
               "btc": {"fee_fast": 4.0, "hashrate_eh": 1310.0},
               "app_by_coin": {"aave": {"tvl": 31e9, "apps": ["Aave V3", "Aave <b>V2</b>"], "more": 2, "rank": 1,
                                        "chg_1d": 0.9, "chg_7d": 6.1}},
               "perp_by_coin": {"bitcoin": {"funding_apr": 10.95, "oi_usd": 2.7e9, "vol_24h": 2e9},
                                "ethereum": {"funding_apr": -17.52, "oi_usd": 1.5e9, "vol_24h": None}}}
    coin = lambda cid, kind="coin": {"id": cid, "sym": cid[:3].upper(), "name": cid.title(), "kind": kind}
    calls = f"""
const d = {{ onchain: {json.dumps(onchain)} }};
process.stdout.write(JSON.stringify({{
  eth: cxMovesHTML({{ risk: {json.dumps(risk_eth)} }}, {json.dumps(coin("ethereum"))}),
  btc: cxMovesHTML({{ risk: {json.dumps(risk_btc)} }}, {json.dumps(coin("bitcoin"))}),
  stable: cxMovesHTML({{ risk: {json.dumps(risk_eth)} }}, {json.dumps(coin("tether", "stable"))}),
  none: cxMovesHTML(null, {json.dumps(coin("ethereum"))}),
  ocEth: cxCoinOnchainHTML(d, {json.dumps(coin("ethereum"))}),
  ocBtc: cxCoinOnchainHTML(d, {json.dumps(coin("bitcoin"))}),
  ocUsdt: cxCoinOnchainHTML(d, {json.dumps(coin("tether", "stable"))}),
  ocOther: cxCoinOnchainHTML(d, {json.dumps(coin("dogecoin"))}),
  ocAave: cxCoinOnchainHTML(d, {json.dumps(coin("aave"))}),
  corr: cxSigned(-0.42, 2),
}}));
"""
    got = _run(calls)
    for k, html in got.items():
        _clean(html, k)
    eth_html = got["eth"]
    assert "How it moves" in eth_html and "Moves with Bitcoin" in eth_html and "Beta to Bitcoin" in eth_html
    assert all(f'<th scope="row">{y}</th>' in eth_html for y in years) and "Rose" in eth_html
    assert risk_eth["monthly"]["to_date"]                          # the walk ends inside a month: it is under way
    assert eth_html.count('%<sup>*</sup></td>') == 1 and "So far this month" in eth_html
    assert "Moves with Bitcoin" not in got["btc"] and "Volatility, 30 days" in got["btc"]
    assert got["stable"] == "" and got["none"] == ""
    assert "Value locked on Ethereum" in got["ocEth"] and "#1 of the chains" in got["ocEth"]
    assert "Fee for the next block" in got["ocBtc"] and "mempool.space" in got["ocBtc"]
    assert "Funding, a year" in got["ocBtc"] and "the longs pay" in got["ocBtc"] and "Hyperliquid" in got["ocBtc"]
    assert "the shorts pay" in got["ocEth"] and "Open interest" in got["ocEth"]
    assert "Supply on-chain" in got["ocUsdt"] and got["ocOther"] == ""
    assert "Value locked in its apps" in got["ocAave"] and "#1 of the apps" in got["ocAave"]
    assert "Aave &lt;b&gt;V2&lt;/b&gt; and 2 more" in got["ocAave"]
    assert got["corr"] == "−0.42"


def test_the_guide_explains_every_measure_the_pages_show():
    if not shutil.which("node"):
        return
    got = _run("""process.stdout.write(JSON.stringify({ guide: cxGuideHTML(), sections: CX_GUIDE.map((s) => s[0]),
      terms: CX_GUIDE.flatMap((s) => s[1].map((t) => t[0])) }));""")
    _clean(got["guide"], "guide")
    terms = set(got["terms"])
    # Every measure a coin's page or the market page names has its entry.
    for t in ("Market cap", "Fully diluted value", "RSI (14)", "MACD (12-26-9)", "Bollinger bands", "Mayer multiple",
              "Pi cycle lines", "Power-law fair value", "Halving clock", "Altcoin season index", "Volatility",
              "Moves with Bitcoin", "Beta to Bitcoin", "Value locked", "Stablecoin supply", "The index",
              "When it leans", "How it is graded", "Not advice"):
        assert t in terms, t
    assert got["sections"][0] == "The list and the screener" and got["sections"][-1] == "What none of this is"
    assert got["guide"].count("<details") == len(got["sections"]) and got["guide"].count(" open>") == 1
    # The site's apostrophes are the curly ones.
    assert "'" not in got["guide"].replace("&#39;", ""), "a straight apostrophe in the guide"


def test_bitcoins_chart_can_draw_its_power_law_from_the_long_views_fit():
    if not shutil.which("node"):
        return
    btc = _walk(1, 1800, JAN_2015)
    pl = Y.cycle(btc, "bitcoin")["power_law"]
    a, b, sd = pl["fit"]
    ts = [btc[0][0], btc[900][0], btc[-1][0]]
    want = [10 ** (a + b * math.log10((t - pl["genesis"]) / DAY)) for t in ts]
    calls = f"""
const pl = {json.dumps(pl)};
process.stdout.write(JSON.stringify({{
  at: {json.dumps(ts)}.map((t) => cxPowerLaw(pl, t, 0)),
  up: cxPowerLaw(pl, {ts[-1]}, 1), down: cxPowerLaw(pl, {ts[-1]}, -1), early: cxPowerLaw(pl, pl.genesis, 0),
  btcBar: cxChartBarHTML({{ id: "bitcoin", name: "Bitcoin" }}),
  ethBar: cxChartBarHTML({{ id: "ethereum", name: "Ethereum" }}),
}}));
"""
    got = _run(calls)
    assert all(abs(g / w - 1) < 1e-9 for g, w in zip(got["at"], want)), (got["at"], want)
    assert abs(got["up"] / want[-1] - 10 ** sd) < 1e-6 and abs(want[-1] / got["down"] - 10 ** sd) < 1e-6
    assert got["early"] is None                                       # no line before the first block's day
    assert 'data-cx-ind="pl"' in got["btcBar"] and 'data-cx-ind="pl"' not in got["ethBar"]


def test_a_coins_categories_open_the_list_and_name_its_neighbours():
    if not shutil.which("node"):
        return
    coins = [{"id": "eth", "name": "Ethereum", "rank": 2, "cats": ["Ethereum", "Layer 1"]},
             {"id": "uni", "name": "Uni <i>swap</i>", "rank": 20, "cats": ["Ethereum", "DeFi"]},
             {"id": "sol", "name": "Solana", "rank": 5, "cats": ["Solana", "Layer 1"]},
             {"id": "ada", "name": "Cardano <b>ADA</b>", "rank": 9, "cats": ["Layer 1"]},
             {"id": "btc", "name": "Bitcoin", "rank": 1, "cats": ["Bitcoin", "Layer 1"]}]
    d = {"coins": coins, "categories": [["Ethereum", "network", 2], ["Solana", "network", 1], ["Bitcoin", "network", 1],
                                        ["Layer 1", "sector", 4], ["DeFi", "sector", 1]]}
    got = _run(f"""const d = {json.dumps(d)};
process.stdout.write(JSON.stringify({{ eth: cxCatsHTML(d, d.coins[0]), uni: cxCatsHTML(d, d.coins[1]), none: cxCatsHTML(d, {{ id: "x" }}) }}));""")
    _clean(got["eth"], "eth")
    # Ethereum's sector is Layer 1 (its network chip is not the neighbours' list); its neighbours come by rank.
    assert 'data-cx-cat="Ethereum" data-cx-cat-kind="net"' in got["eth"].replace("\n    ", " ")
    assert 'data-cx-cat-kind="sector"' in got["eth"] and "Also in Layer 1:" in got["eth"]
    order = [got["eth"].find(n) for n in ("Bitcoin", "Solana", "Cardano")]
    assert -1 not in order and order == sorted(order) and "Ethereum</a>" not in got["eth"]
    assert "Cardano &lt;b&gt;ADA&lt;/b&gt;" in got["eth"] and "<b>ADA" not in got["eth"]           # names are escaped
    assert "Uni" not in got["eth"] and "Also in DeFi" not in got["uni"]                              # alone in DeFi
    assert got["none"] == ""


def test_the_markets_mood_reads_the_feeds_own_labels_a_day_a_week_a_month_and_a_year_back():
    if not shutil.which("node"):
        return
    import crypto_build as B
    labels = ["Extreme Fear", "Fear", "Neutral", "Greed", "Extreme Greed"]
    day0 = 20000
    feed = [{"t": (day0 + k) * DAY + 3600, "value": (k * 7) % 101, "label": labels[((k * 7) % 101) // 21]}
            for k in range(400) if k != 399 - 7]          # the feed skipped the day a week back
    feed.append({"t": (day0 + 399) * DAY + 7200, "value": 12, "label": "Extreme Fear"})   # a later reading that day
    year = B.fng_year(feed)
    # 399 days held (one skipped); the last 366 of them run from day 33; the day's later reading is the one kept.
    assert len(year) == 366 and year[0][0] == day0 + 33 and year[-1] == [day0 + 399, 12, "EF"], (year[0], year[-1])
    calls = f"""
const d = {{ fng_year: {json.dumps(year)} }};
process.stdout.write(JSON.stringify({{ mood: cxMoodHTML(d), none: cxMoodHTML({{}}),
  locked: cxSignalsHTML({{ fng_year: d.fng_year, reads: {{}}, locked: {{ reads: 3 }} }}) }}));
"""
    got = _run(calls)
    _clean(got["mood"], "mood")
    by = {r[0]: r for r in year}
    week_back = by.get(day0 + 399 - 8)                  # the skipped day's neighbour before it stands in
    assert ">12</b>" in got["mood"] and "Extreme fear" in got["mood"]
    assert f">{by[day0 + 398][1]}</b>" in got["mood"] and f">{week_back[1]}</b>" in got["mood"]
    assert f">{by[day0 + 399 - 30][1]}</b>" in got["mood"] and f">{by[day0 + 399 - 365][1]}</b>" in got["mood"]
    assert got["none"] == "" and "member-lock" in got["locked"] and "The market’s mood" in got["locked"]


def test_compare_rebases_each_coin_and_pairs_the_same_days():
    if not shutil.which("node"):
        return
    a = _walk(4, 500, 20000)
    b = [r for k, r in enumerate(_walk(5, 500, 20000)) if k != 480]      # b is missing a day near the end
    b[-1] = list(b[-1]); b[-1][0] -= 0                                     # (same last day as a)
    days = 90
    end = min(a[-1][0], b[-1][0]) // DAY
    start = end - days

    def cut(rows):
        return {r[0] // DAY: r[4] for r in rows if start <= r[0] // DAY <= end}

    def moves(by):
        return {d: math.log(by[d] / by[d - 1]) for d in by if d - 1 in by}

    def vol(by):
        xs = list(moves(by).values())
        m = sum(xs) / len(xs)
        return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) * math.sqrt(365) * 100

    def fall(by):
        peak, worst = None, 0.0
        for d in sorted(by):
            peak = by[d] if peak is None or by[d] > peak else peak
            worst = min(worst, by[d] / peak - 1)
        return worst * 100

    ca, cb = cut(a), cut(b)
    ma, mb = moves(ca), moves(cb)
    both = [d for d in ma if d in mb]
    xa, xb = [ma[d] for d in both], [mb[d] for d in both]
    mxa, mxb = sum(xa) / len(xa), sum(xb) / len(xb)
    cov = sum((x - mxa) * (y - mxb) for x, y in zip(xa, xb))
    want_corr = cov / math.sqrt(sum((x - mxa) ** 2 for x in xa) * sum((y - mxb) ** 2 for y in xb))
    first_a = ca[min(ca)]
    calls = f"""
const res = cxCompareStats([{{ id: "a", name: "Alpha", rows: {json.dumps(a)} }}, {{ id: "b", name: "Beta <i>B</i>", rows: {json.dumps(b)} }},
  {{ id: "c", name: "Empty", rows: [] }}], {days});
CX.cmp = ["a", "b"];
process.stdout.write(JSON.stringify({{ res, html: cxCompareStatsHTML(res),
  panel: cxCompareHTML({{ coins: [1, 2, 3, 4, 5].map((k) => ({{ id: "c" + k, name: "Coin " + k, sym: "C" + k, kind: "coin", chart: k !== 2 }})) }}),
  firstPick: (() => {{ CX.cmp = null; cxCompareHTML({{ coins: [{{ id: "x", name: "X", sym: "X", kind: "coin", chart: true }}, {{ id: "y", name: "Y", sym: "Y", kind: "stable", chart: true }}] }}); return CX.cmp; }})() }}));
"""
    got = _run(calls)
    res = got["res"]
    sa, sb = res["stats"]
    assert [s["id"] for s in res["stats"]] == ["a", "b"] and len(res["lines"]) == 2       # the empty coin is left out
    assert abs(sa["ret"] - (ca[max(ca)] / first_a - 1) * 100) < 1e-9
    assert abs(sa["vol"] - vol(ca)) < 1e-9 and abs(sb["vol"] - vol(cb)) < 1e-9
    assert abs(sa["fall"] - fall(ca)) < 1e-9
    assert abs(res["corr"][0][2] - want_corr) < 1e-9 and res["corr"][0][:2] == [0, 1]
    assert res["lines"][0]["pts"][0][1] == 100 and abs(res["lines"][0]["pts"][-1][1] - ca[max(ca)] / first_a * 100) < 1e-9
    _clean(got["html"], "compare stats")
    assert "Beta &lt;i&gt;B&lt;/i&gt;" in got["html"] and "<i>B" not in got["html"]
    assert got["panel"].count("data-cx-cmp=") == 4 and 'value="c2"' not in got["panel"]      # no chart, no pick
    assert got["firstPick"] == ["x"]                                                          # coins only, largest first


def test_the_log_scale_fits_the_prices_and_not_a_bad_wick():
    """The chart is TradingView's (16 December 2026), whose price scale fits the prices on screen by itself. On a log
    scale nothing pulls it under a third of the lowest close held: measured on Bitcoin's weekly candles, Coinbase's
    week of 10 April 2017 has a low of $0.06 and the Bollinger lower line runs below zero after the 2017 run-up, and
    either squeezed nine years of candles into the top fifth. A line's points at zero or under are left out on a log
    scale (kept on a plain one); RSI keeps 0 to 100 with its 70 and 30; the axis reads whole dollars from $1,000, and
    under that the decimals of the chart's own step (cents from $1); a small coin's price moves by four figures, not to
    zero, and its axis reads them."""
    node = shutil.which("node")
    if not node:
        return
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = undefined, document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    closes = [100.0] * 40 + [3000.0] * 5 + [100.0] * 15               # a run-up the 20-week band cannot hold
    rows = [[1700000000 + k * 604800, c, c * 1.01, c * 0.99, c, 10.0] for k, c in enumerate(closes)]
    rows[30][3] = 0.06                                                 # a flash crash's wick
    calls = f"""
const rows = {json.dumps(rows)};
const s = {{ hourly: false, weekly: true, daily: rows, t: rows.map((r) => r[0]), close: rows.map((r) => r[4]), from: 0, ohlc: true }};
CX.ind = {{ rsi: true, bb: true }}; CX.range = "ALL"; CX.win = null;
CX.log = true; const logged = cxChartModel(s, 500);
CX.log = false; const plain = cxChartModel(s, 500);
const rsi = logged.series.find((x) => x.name === "RSI 14");
const low = (m) => m.series.find((x) => x.name === "Bollinger lower").data;
process.stdout.write(JSON.stringify({{
  log: logged.log, floor: logged.floor, plainLog: plain.log, plainFloor: plain.floor,
  rsi: [rsi.fixed, rsi.levels, rsi.pane, logged.panes.map((p) => p.id)],
  lowLogged: low(logged), lowPlain: low(plain), wick: logged.series[0].data[30],
  ticks: [[116851.44, 0.01], [2.456, 0.01], [0.000012345, cxMinMove([0.00001234, 1])]].map(([v, step]) => cxTick(v, step)),
  minMove: [cxMinMove([42879, 50000]), cxMinMove([0.00001234, 1]), cxMinMove([])],
}}));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    assert got["log"] is True and abs(got["floor"] - 100 / 3) < 1e-9, got["floor"]
    assert got["plainLog"] is False and got["plainFloor"] is None
    assert got["rsi"] == [[0, 100], [70, 30], 1, ["price", "rsi"]], got["rsi"]
    # The band's lower line: under zero after the run-up on a plain scale; left out on a log one, every point kept > 0.
    assert any(v is not None and v <= 0 for v in got["lowPlain"])
    assert all(v is None or v > 0 for v in got["lowLogged"])
    kept = [a for a, b in zip(got["lowLogged"], got["lowPlain"]) if b is not None and b > 0]
    assert kept and all(a is not None for a in kept)                  # the positive points stay
    assert got["wick"][2] == 0.06                                     # the wick is still drawn: only the scale ignores it
    assert got["ticks"] == ["116,851", "2.46", "0.00001234"], got["ticks"]
    assert got["minMove"] == [0.01, 1e-08, 0.01], got["minMove"]


def test_the_range_ahead_draws_the_outlooks_own_ranges_forward():
    """The range ahead (members): the daily outlook's own ranges a day, a week and a month on (engine/cryptooutlook),
    drawn forward from the close it read — every bound at that close on day 0, each horizon's bounds exactly the
    outlook's, straight in log price between them; the days past the last candle join the axis, so every pane stays
    lined up under the cone; the bands fill between their bounds and stay out of the readout, whose middle line says
    the ranges in dollars; off, no cone and no extra days; on daily candles in dollars only, and its toggle only where
    the member's outlook carries ranges."""
    node = shutil.which("node")
    if not node:
        return
    outlook = _engine_docs()[4]
    assert outlook and all(outlook["h"][h].get("lo90") for h in ("1", "7", "30")), outlook
    day0 = int(outlook["as_of"])
    rows = [[day0 + k * DAY, 100.0, 101.0, 99.0, 100.0 + k / 10, 5.0] for k in range(-38, 2)]    # to the day after
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = undefined, document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    calls = f"""
const o = {json.dumps(outlook)}, rows = {json.dumps(rows)};
const c = {{ id: "c1", sym: "EVL", name: "Evil", kind: "coin", price: 1, chart: true }};
CX.deep = {{ doc: {{ reads: {{ c1: {{ outlook: o }} }} }} }};
CX.ind = {{ vol: true, rsi: false, macd: false, ahead: true }}; CX.range = "1M"; CX.log = false; CX.interval = "D"; CX.quote = "USD";
CX.win = null;
const doc = {{ daily: rows, weekly: [], ohlc: true }};
const s = cxSeries(doc, c, "1M");
const m = cxChartModel(s, 500);
const names = m.series.map((x) => x.name);
const bands = m.series.filter((x) => x.kind === "band").map((x) => ({{ name: x.name, quiet: !!x.quiet, pane: x.pane,
  last: x.data[x.data.length - 1], first: x.data.findIndex((v) => v != null) }}));
const mid = m.series.find((x) => x.name === "Range ahead");
const lastRo = cxReadoutHTML(m, s, m.axis.length - 1);
CX.ind.ahead = false; const off = cxChartModel(s, 500);
const bar = cxChartBarHTML(c);
CX.interval = "W"; const weeklyBar = cxChartBarHTML(c); CX.interval = "D";
CX.deep = {{ doc: {{ reads: {{ c1: {{ outlook: {{ as_of: o.as_of, price: o.price, h: {{ "365": {{ p: 0.5 }} }} }} }} }} }} }};
const bareBar = cxChartBarHTML(c), bareSeries = cxSeries(doc, c, "1M").ahead;
process.stdout.write(JSON.stringify({{ cone: s.ahead, axis: m.axis.length, offAxis: off.axis.length,
  win: [m.open, m.shut], offWin: [off.open, off.shut], vol: m.series.find((x) => x.name === "Volume").data.length,
  names, offNames: off.series.map((x) => x.name), bands, mid: mid.data.filter((v) => v != null), lastRo, bar, weeklyBar,
  bareBar, bareSeries, none: cxAhead(null) }}));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    cone = got["cone"]
    assert len(cone) == 31 and cone[0] == [day0] + [outlook["price"]] * 5
    for h in (1, 7, 30):
        r = outlook["h"][str(h)]
        want = [r["lo90"], r["lo50"], r["mid"], r["hi50"], r["hi90"]]
        assert cone[h][0] == day0 + h * DAY and all(abs(a / b - 1) < 1e-9 for a, b in zip(cone[h][1:], want)), (h, cone[h])
    b1, b7 = cone[1], cone[7]
    for k in range(1, 6):                                           # day 4: halfway from day 1 to day 7, in log price
        assert abs(math.log(cone[4][k]) - (math.log(b1[k]) + 0.5 * (math.log(b7[k]) - math.log(b1[k])))) < 1e-9
    # The axis: every day held (40), then the 29 cone days past the last candle (the day after the close read); the
    # window opens on the month and runs to the cone's end. Off, the days alone, the month open.
    assert got["axis"] == 69 and got["offAxis"] == 40 and got["vol"] == 40
    assert got["win"] == [10, 68] and got["offWin"] == [10, 39]
    assert not [n for n in got["offNames"] if n.startswith("Range ahead")]
    bands = {b["name"]: b for b in got["bands"]}
    r30 = outlook["h"]["30"]
    assert set(bands) == {"Range ahead 90%", "Range ahead 50%"} and all(b["quiet"] and b["pane"] == 0 for b in bands.values())
    assert bands["Range ahead 90%"]["first"] == 38                   # day 0 is the 39th day held
    lo, hi = bands["Range ahead 90%"]["last"]
    assert abs(lo - r30["lo90"]) < 1e-6 and abs(hi - r30["hi90"]) < 1e-6
    lo, hi = bands["Range ahead 50%"]["last"]
    assert abs(lo - r30["lo50"]) < 1e-6 and abs(hi - r30["hi50"]) < 1e-6
    assert len(got["mid"]) == 31 and abs(got["mid"][-1]["value"] - r30["mid"]) < 1e-6
    ro = got["lastRo"]
    assert "Range ahead\n        <b>middle $" in ro and "nine in ten" in ro, ro
    assert "Range ahead 90%" not in ro and "Range ahead 50%" not in ro
    assert 'data-cx-ind="ahead"' in got["bar"] and 'data-cx-ind="ahead"' not in got["weeklyBar"]
    assert 'data-cx-ind="ahead"' not in got["bareBar"] and got["bareSeries"] is None and got["none"] is None


def test_the_chart_holds_the_whole_history_and_opens_on_the_span():
    """The chart (the owner: "you should be able to see the history"): every candle held is on the axis and the span
    picked only opens the window on it, so the reader drags back through all of it; a window the reader dragged to is
    kept for the same coin, candles and quote and dropped for any other; days gain 2Y, and ALL on days opens the
    weekly candles where they reach further back. The date under the crosshair is the day in full (an hour's, on the
    reader's clock); the panes share the height, the price pane taking what the short panes and the dates leave."""
    node = shutil.which("node")
    if not node:
        return
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = undefined, document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    start = 1700006400                                                # 15 November 2023, midnight UTC
    days = [[start + k * DAY, 100.0 + k, 102.0 + k, 99.0 + k, 101.0 + k, 7.0] for k in range(800)]
    weeks = [[start - 400 * 7 * DAY + k * 7 * DAY, 50.0, 52.0, 49.0, 51.0 + k / 10, 9.0] for k in range(514)]
    calls = f"""
const days = {json.dumps(days)}, weeks = {json.dumps(weeks)};
const c = {{ id: "c1", sym: "EVL", name: "Evil", kind: "coin", price: 1, chart: true }};
const doc = {{ daily: days, weekly: weeks, ohlc: true }};
CX.ind = {{ ma: true, vol: true, rsi: false, macd: false }}; CX.log = false; CX.quote = "USD"; CX.interval = "D"; CX.win = null;
const s = cxSeries(doc, c, "3M"), m = cxChartModel(s, 500);
const out = {{ axis: m.axis.length, win: [m.open, m.shut], candles: m.series.find((x) => x.kind === "candle").data.length,
  ma200: m.series.find((x) => x.name === "MA 200").data.length, panes: m.panes.map((p) => [p.id, p.h, p.title]),
  full: cxChartWhen(days[799][0], false), hour: cxChartWhen(days[799][0] + 15 * 3600, true), key: m.key }};
CX.win = {{ key: m.key, a: days[100][0], b: days[500][0] }};
const kept = cxChartModel(cxSeries(doc, c, "3M"), 500);
out.kept = [kept.open, kept.shut];
CX.win = {{ key: "W|USD|1", a: days[100][0], b: days[300][0] }};
out.other = cxChartModel(cxSeries(doc, c, "3M"), 500).open;
CX.win = null; CX.interval = "W";
const w = cxChartModel(cxSeries(doc, c, "ALL"), 500);
out.weekly = [w.axis.length, w.open, w.shut, w.key.slice(0, 6)];
CX.interval = "D";
out.pick = [cxIntervalFor("ALL", "D", "USD", doc), cxIntervalFor("2Y", "D", "USD", doc), cxIntervalFor("ALL", "D", "BTC", doc),
  cxIntervalFor("ALL", "D", "USD", {{ daily: days, weekly: weeks.slice(-114) }}), cxIntervalFor("ALL", "D", "USD", null)];
out.bar = cxChartBarHTML(c);
out.two = cxSeries(doc, c, "2Y").from;
process.stdout.write(JSON.stringify(out));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    # Every candle on the axis, every line over all of them; the window on the last 90.
    assert got["axis"] == 800 and got["candles"] == 800 and got["ma200"] == 800
    assert got["win"] == [710, 799], got["win"]
    assert got["full"] == "Jan 22, 2026" and got["hour"].replace(" ", " ") == "Jan 22, 3:00 PM", got
    assert got["key"] == f"D|USD|{start}"
    assert got["kept"] == [100, 500] and got["other"] == 710
    assert got["weekly"] == [514, 0, 513, "W|USD|"]
    assert got["pick"] == ["W", "D", "D", "D", "D"]                   # 114 weeks start inside the daily candles
    assert 'data-cx-range="2Y"' in got["bar"] and got["two"] == 70
    # The price pane takes what the volume pane and the dates leave, in pixels (shares of the height).
    assert got["panes"] == [["price", 500 - 28 - 70, ""], ["vol", 70, "Volume"]], got["panes"]


def test_the_readout_reads_the_candle_under_the_crosshair():
    """The readout over the chart (TradingView's legend), in place of a box over the candles: the candle pointed at —
    or the last, at rest — as its date, open, high, low and close and the move from the close before, then each line's
    value with its colour, volume in short form, a read's call on its own day, the range ahead's ranges on its days,
    never the bands. The short panes are named; RSI is held to 0–100 and marked at 30 and 70; the last price sits on
    its axis in the day's colour; the hourly line is one filled line, with no readout of candles."""
    node = shutil.which("node")
    if not node:
        return
    outlook = _engine_docs()[4]
    day0 = int(outlook["as_of"])
    rows = [[day0 + k * DAY, 100.5 + k, 103.0 + k, 98.0 + k, 101.0 + k, 2.5e6 + k] for k in range(-59, 1)]
    rows[-1][4] = rows[-2][4] - 3.0                                         # the last day closed down
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = undefined, document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    calls = f"""
const o = {json.dumps(outlook)}, rows = {json.dumps(rows)};
const c = {{ id: "c1", sym: "EVL", name: "Evil", kind: "coin", price: 1, chart: true }};
CX.deep = {{ doc: {{ reads: {{ c1: {{ outlook: o }} }} }} }};
CX.ind = {{ ma: true, vol: true, rsi: true, macd: false, ahead: true, calls: true }}; CX.range = "1M"; CX.log = false;
CX.interval = "D"; CX.quote = "USD"; CX.win = null;
const s = cxSeries({{ daily: rows, weekly: [], ohlc: true }}, c, "1M");
s.calls = [[rows[50][0], "up", 4.2, true]];
const m = cxChartModel(s, 500);
const hourly = cxChartModel({{ hourly: true, t: [1, 2, 3], close: [1, 2, 3] }}, 300);
const rsi = m.series.find((x) => x.name === "RSI 14");
process.stdout.write(JSON.stringify({{
  rest: cxReadoutHTML(m, s, null), mid: cxReadoutHTML(m, s, 50), first: cxReadoutHTML(m, s, 0),
  cone: cxReadoutHTML(m, s, 70), wild: cxReadoutHTML(m, s, 9999),
  hourly: [hourly.hourly, hourly.series.map((x) => x.kind), hourly.panes.length, hourly.last],
  titles: m.panes.map((p) => p.title).filter(Boolean), rsi: [rsi.fixed, rsi.levels, rsi.pane],
  marks: m.series.find((x) => x.kind === "marks").data, last: m.last,
  down: (getComputedStyle().getPropertyValue("--bad") || "").trim() || "#f6465d",
}}));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    for k in ("rest", "mid", "first", "cone"):
        _clean(got[k], k)
    mid = got["mid"]
    # Day 50: open 91.5, high 94, low 89, close 92; the move is from the close before (91), +1.10%, not the open's.
    assert '<span class="cx-ro-ohlc">O <b>91.5</b> H <b>94</b> L <b>89</b> C <b>92</b></span><span class="cx-up">+1.10%</span>' in mid, mid
    assert "Read: up · the next week +4.2% · went its way" in mid and ">Volume\n        <b>2.50M</b>" in mid
    assert 'style="--c:#e0b14a">MA 20' in mid and "RSI 14" in mid and "Range ahead 90%" not in mid
    rest = got["rest"]
    # At rest, the last candle: it closed 3 under the day before (97 against 100).
    last_close, before = rows[-1][4], rows[-2][4]
    assert f"C <b>{last_close:g}</b></span><span class=\"cx-down\">−{abs(last_close / before - 1) * 100:.2f}%</span>" in rest, rest
    assert "Range ahead\n        <b>middle $" in rest and "Read:" not in rest and "Range ahead 90%" not in rest
    assert "cx-up" not in got["first"].split("</span>")[1]                # the first day has no close before it
    cone = got["cone"]
    assert "Range ahead\n        <b>middle $" in cone and "nine in ten" in cone and "cx-ro-ohlc" not in cone
    assert "Range ahead 50%" not in cone and "Range ahead 90%" not in cone             # the bands themselves
    assert got["wild"] == got["cone"] or "Range ahead" in got["wild"]      # past the end: the axis's last day
    assert got["hourly"] == [True, ["area"], 1, None], got["hourly"]
    assert got["titles"] == ["Volume", "RSI 14"]
    assert got["rsi"] == [[0, 100], [70, 30], 2], got["rsi"]
    assert got["marks"] == [{"at": 50, "lean": "up", "right": True, "color": "#2ebd85",
                             "cxTip": "Read: up · the next week +4.2% · went its way"}], got["marks"]
    assert got["last"] == {"value": last_close, "color": got["down"]}, got["last"]


def test_the_cards_lines_fill_draw_once_and_say_their_span():
    """The cards at the top (the owner: "better graphics, better animations"): each line gets a soft fill under it with
    its own gradient, draws in when the page first opens and not on every five-minute refresh, and takes the colour of
    the seven-day move printed beside it; the day's move is labelled 24h. The list's hundred lines get neither. A
    refresh flashes the prices that moved, and only those."""
    if not shutil.which("node"):
        return
    coins = [{"id": "a", "name": "Alpha <b>", "sym": "AAA", "price": 2.0, "chg_24h": 2.5, "chg_7d": 4.0, "kind": "coin",
              "spark": [10, 9, 8, 7, 6]},                       # a line that ends lower, beside a week that rose
             {"id": "b", "name": "Beta", "sym": "BBB", "price": 3.0, "chg_24h": -1.0, "chg_7d": -2.0, "kind": "coin",
              "spark": [1, 2, 3]}]
    got = _run(f"""const coins = {json.dumps(coins)};
CX.stripDrawn = false;
const first = cxStripHTML("Today’s most traded", coins);
CX.stripDrawn = true;
const later = cxStripHTML("Today’s most traded", coins);
const plain = cxSpark([1, 2, 3]), own = cxSpark([3, 2, 1], 120, 36, {{ area: true }}), forced = cxSpark([3, 2, 1], 120, 36, {{ up: true }});
const moves = cxMoves(new Map([["a", 2.0], ["b", 3.5], ["c", 1.0], ["d", 0]]), [{{ id: "a", price: 2.0 }}, {{ id: "b", price: 3.0 }},
  {{ id: "c", price: 1.25 }}, {{ id: "d", price: 5 }}, {{ id: "e", price: 1 }}]);
CX.tab = "all"; CX.view = "overview"; CX.q = ""; CX.sort = {{ key: "rank", dir: 1 }};
const rowsHTML = cxTableRowsHTML({{ coins }}), phone = cxPhoneListHTML(coins);
process.stdout.write(JSON.stringify({{ first, later, plain, own, forced, moves, rowsHTML, phone }}));""")
    first, later = got["first"], got["later"]
    _clean(first, "cards")
    ids = re.findall(r'<linearGradient id="([^"]+)"', first)
    assert len(ids) == 2 and len(set(ids)) == 2 and all(f'fill="url(#{i})"' in first for i in ids)
    assert first.count("cx-spark-draw") == 2 and first.count('pathLength="1"') == 2
    assert "cx-spark-draw" not in later and "pathLength" not in later and "linearGradient" in later
    # Alpha's line ends lower, but its week rose: the card's line is green, as the 7d figure beside it.
    a_card = first.split('href="#crypto/b"')[0]
    assert "cx-spark-up" in a_card and "cx-spark-down" not in a_card and "7d <span class=\"cx-up\">" in a_card
    assert '<span class="cx-tcard-k">24h</span><span class="cx-up">' in a_card and 'style="--i:0"' in a_card
    assert "Alpha &lt;b&gt;" in first and "<b>Alpha" not in first
    assert "linearGradient" not in got["plain"] and "cx-spark-draw" not in got["plain"] and "cx-spark-up" in got["plain"]
    assert "cx-spark-down" in got["own"] and "cx-spark-up" in got["forced"]
    assert got["moves"] == {"b": "down", "c": "up"}           # unchanged, unpriced before and new coins: no flash
    # The flash finds each coin's row on the table and on a phone's list alike (the list's HTML carries both; each
    # screen shows one).
    assert got["rowsHTML"].count('data-cx-tick="') == 4 and got["phone"].count('data-cx-tick="') == 2


def test_compare_reaches_back_through_each_coins_weekly_closes():
    """Compare past two years (the owner: "see the history with all coins"): 4Y and ALL read each coin's weekly closes,
    which reach back to its start; ALL starts every line in the first week all the coins picked hold, at 100; the
    volatility is a year's of weeks (365/7 of them, as the daily one is 365 days), the pairs' tie is over weekly moves
    and says so; the daily spans are unchanged."""
    if not shutil.which("node"):
        return
    monday = 1437350400                                              # 20 July 2015, a Monday
    wk = 7 * DAY
    a = [[monday + k * wk, 1, 1, 1, 100.0 * math.exp(0.02 * (1 if k % 2 else -1) + 0.004 * k), 1] for k in range(300)]
    b = [[monday + k * wk, 1, 1, 1, 50.0 * math.exp(0.01 * (k % 3)), 1] for k in range(100, 300)]
    got = _run(f"""const a = {json.dumps(a)}, b = {json.dumps(b)};
const list = [{{ id: "a", name: "Alpha", rows: a }}, {{ id: "b", name: "Beta <i>", rows: b }}];
const all = cxCompareStats(list, 0, 7), four = cxCompareStats(list, 1461, 7), daily = cxCompareStats(list, 365);
CX.cmp = ["a", "b"]; CX.cmpRange = "ALL";
process.stdout.write(JSON.stringify({{ all, four: four.lines.map((l) => [l.id, l.pts[0][0], l.pts.length]),
  html: cxCompareStatsHTML(all), dailyHTML: cxCompareStatsHTML(daily), bar: cxCompareHTML({{ coins: [] }}) }}));""")
    res = got["all"]
    first_b = b[0][0]
    # ALL: both lines start in Beta's first week, at 100, and run to the last week both hold.
    assert [ln["pts"][0] for ln in res["lines"]] == [[first_b, 100], [first_b, 100]], [ln["pts"][0] for ln in res["lines"]]
    assert [len(ln["pts"]) for ln in res["lines"]] == [200, 200] and res["step"] == 7 and res["from"] == first_b
    # Alpha's weekly log moves alternate ±0.04 around 0.004: a year of weeks' volatility, not a 365-day one.
    import statistics
    closes = [r[4] for r in a[100:]]
    moves = [math.log(y / x) for x, y in zip(closes, closes[1:])]
    want = statistics.stdev(moves) * math.sqrt(365 / 7) * 100
    alpha = next(x for x in res["stats"] if x["id"] == "a")
    assert abs(alpha["vol"] - want) < 1e-6, (alpha["vol"], want)
    assert abs(alpha["ret"] - (closes[-1] / closes[0] - 1) * 100) < 1e-9
    assert res["corr"] and res["corr"][0][2] is not None
    # 4Y: 1,461 days back is 209 weeks, both ends counted as the daily spans count theirs — Alpha from week 90 (210
    # closes), Beta from its own first week.
    assert got["four"] == [["a", a[90][0], 210], ["b", first_b, 200]], got["four"]
    _clean(got["html"], "compare weekly")
    assert "How closely their weekly moves went together" in got["html"] and "Beta &lt;i&gt;" in got["html"]
    assert "How closely their daily moves" in got["dailyHTML"] or "weekly" not in got["dailyHTML"]
    assert 'data-cx-cmp-range="4Y"' in got["bar"] and 'data-cx-cmp-range="ALL"' in got["bar"] and "data-cx-cmp-note" in got["bar"]


def test_bitcoins_halving_cycles_line_up_from_each_halving_week():
    """Bitcoin's halving cycles side by side (the long view): each cycle's weekly closes from the week its halving fell
    in, as a multiple of that week's close, against the days since; a cycle ends where the next one's week begins; a
    cycle whose halving week is not held is left out, not started late; the cycle under way is marked and dotted;
    the note says the highs have shrunk only where they have."""
    if not shutil.which("node"):
        return
    halvings = [1468022400, 1589155200, 1713571200]                 # 9 Jul 2016, 11 May 2020, 20 Apr 2024
    monday = 1437350400                                              # 20 Jul 2015, a Monday
    # The 2016 cycle climbs four times as steeply as the rest, so its high is the higher: the note's shrinking highs.
    weeks = [[monday + k * 7 * DAY, 1.0, 1.0, 1.0,
              100.0 * math.exp((0.012 * k if k < 251 else 3.012 + 0.003 * (k - 251)) + 0.3 * math.sin(k / 20)), 1.0]
             for k in range(595)]
    cycles = [{"halving": h, "done": i < 2} for i, h in enumerate(halvings)]
    rising = [[r[0], 1.0, 1.0, 1.0, 100.0 * math.exp(0.01 * k), 1.0] for k, r in enumerate(weeks)]
    got = _run(f"""const weeks = {json.dumps(weeks)}, cycles = {json.dumps(cycles)}, rising = {json.dumps(rising)};
const paths = cxHalvingPaths(weeks, cycles);
const late = cxHalvingPaths(weeks.filter((r) => r[0] >= 1546300800), cycles);       // from January 2019 only
const doc = {{ weekly: weeks, cycle: {{ as_of: weeks[weeks.length - 1][0], mayer: 1.2, mayer_pct: 0.5,
  halving: {{ since_days: 900, next_days: 500, last: cycles[2].halving, cycles }} }} }};
process.stdout.write(JSON.stringify({{ paths, late: late.map((p) => p.year), html: cxHalvingChartHTML(paths),
  one: cxHalvingChartHTML(paths.slice(0, 1)), up: cxHalvingChartHTML(cxHalvingPaths(rising, cycles)),
  card: cxCycleHTML(doc, {{ id: "bitcoin", kind: "coin", name: "Bitcoin" }}),
  other: cxCycleHTML(doc, {{ id: "litecoin", kind: "coin", name: "Litecoin" }}) }}));""")
    paths = got["paths"]
    assert [p["year"] for p in paths] == [2016, 2020, 2024] and [p["done"] for p in paths] == [True, True, False]
    by_t = {r[0]: r[4] for r in weeks}
    for p, h in zip(paths, halvings):
        wk = max(t for t in by_t if t <= h)                         # the week the halving fell in
        assert p["pts"][0] == [round((wk + 6 * DAY - h) / DAY), 1.0], (p["year"], p["pts"][0])
        nxt = next((x for x in halvings if x > h), None)
        held = [t for t in sorted(by_t) if t >= wk and (nxt is None or t < nxt)]
        assert len(p["pts"]) == len(held)                           # to the week before the next one's own week
        assert all(abs(m - by_t[t] / by_t[wk]) < 1e-9 for (d, m), t in zip(p["pts"], held))
        assert p["top"][1] == max(m for _, m in p["pts"]) and p["last"] == p["pts"][-1]
    assert got["late"] == [2020, 2024]                              # 2016's halving week not held: left out
    html = got["html"]
    _clean(html, "halving cycles")
    assert html.count("<polyline") == 3 and 'class="cx-hc-l0"' in html and 'class="cx-hc-l1"' in html and 'class="cx-hc-lnow"' in html
    assert html.count('class="cx-hc-dot"') == 1 and ">×1<" in html and "2024 halving: <b>now ×" in html
    tops = [p["top"][1] for p in paths[:2]]
    assert tops[1] < tops[0] and "lower than the one before" in html
    assert "lower than the one before" not in got["up"] and got["one"] == ""
    assert "Halving cycles, side by side" in got["card"] and "Halving cycles" not in got["other"]


def test_volume_surges_list_the_coins_trading_twice_their_usual_day():
    """Volume surges (free): the coins whose newest day traded twice their month's average day or more, most first,
    eight at most, beside the day's move; a quiet day says so; under ten coins with a number, no card. The Risk
    columns sort on it and mark a surge; a coin's How it moves card says its own; the Guide explains it."""
    if not shutil.which("node"):
        return
    xs = [0.6, 0.9, 1.0, 1.1, 1.4, 1.9, 2.0, 2.4, 3.1, 4.8, 7.2, 12.5, 2.2, 2.9, 2.6]          # nine surges: eight shown
    coins = [{"id": f"v{i:02d}", "sym": f"V{i}", "name": f"Vol <b>{i}</b>", "kind": "coin", "rank": i + 1, "price": 1.0,
              "mcap": 1e9, "chg_24h": 1.5, "vol_x": x} for i, x in enumerate(xs)]
    coins.append({"id": "usd", "sym": "USD", "name": "Dollar", "kind": "stable", "rank": 99, "price": 1.0, "mcap": 1e9, "vol_x": 9.0})
    got = _run(f"""const d = {{ coins: {json.dumps(coins)} }};
const out = {{ card: cxVolSurgeHTML(d), calm: cxVolSurgeHTML({{ coins: d.coins.map((c) => Object.assign({{}}, c, {{ vol_x: 1.2 }})) }}),
  few: cxVolSurgeHTML({{ coins: d.coins.slice(0, 9) }}), moves: cxMovesHTML({{ risk: {{ vol_x: 2.5 }} }}, d.coins[0]),
  guide: cxGuideHTML() }};
CX.board = d; CX.view = "risk"; CX.tab = "all"; CX.sort = {{ key: "vol_x", dir: -1 }};
out.order = cxRows(d).map((c) => c.id); out.table = cxTableHTML(d);
process.stdout.write(JSON.stringify(out));""")
    for k in ("card", "calm", "moves", "table"):
        _clean(got[k], k)
    import re as _re
    listed = _re.findall(r'href="#crypto/([^"]+)"', got["card"])
    want = [c["id"] for c in sorted(coins[:-1], key=lambda c: -c["vol_x"]) if c["vol_x"] >= 2][:8]
    assert listed == want and len(want) == 8 and "usd" not in listed               # a dollar coin is no surge
    assert sum(1 for x in xs if x >= 2) == 9 and "v06" not in listed              # the ninth, 2.0×, left off
    assert '<span class="cx-surge">13×</span> a usual day' in got["card"] and "Vol &lt;b&gt;" in got["card"]
    assert "No coin on the list traded twice" in got["calm"] and got["few"] == ""
    assert got["order"][:3] == ["v11", "usd", "v10"]                               # the Risk columns sort on it
    assert 'data-cx-sort="vol_x">Volume vs month</button>' in got["table"]
    assert '<span class="cx-surge">4.8×</span>' in got["table"] and '<span class="">1.4×</span>' in got["table"]
    assert "Volume, newest day" in got["moves"] and '<span class="cx-surge">2.5×</span>' in got["moves"]
    assert "Volume against its month" in got["guide"]


def test_holdings_add_up_at_todays_prices_and_stay_in_this_browser():
    """The Watchlist's holdings: each line at today's price, the day's move in dollars from the 24-hour change, the
    gain or loss only where a price paid was given, coins off the list (or priced at nothing) left out; the names
    escaped; the coin page's form; and the store in this browser that a bad copy cannot break."""
    if not shutil.which("node"):
        return
    coins = [{"id": "a", "name": "Alpha", "sym": "AAA", "price": 2.0, "chg_24h": 10.0, "rank": 1, "kind": "coin"},
             {"id": "b", "name": "Evil <script>alert(1)</script>", "sym": "B<i>", "price": 50.0, "chg_24h": -20.0,
              "rank": 2, "kind": "coin"},
             {"id": "e", "name": "Echo", "sym": "EEE", "price": 10.0, "chg_24h": None, "rank": 3, "kind": "coin"},
             {"id": "z", "name": "Zero", "sym": "ZZZ", "price": 0, "chg_24h": 1.0, "rank": 4, "kind": "coin"},
             {"id": "w", "name": "Watched", "sym": "WWW", "price": 1.0, "chg_24h": 0.0, "rank": 5, "kind": "coin"},
             {"id": "n", "name": "Neither", "sym": "NNN", "price": 1.0, "chg_24h": 0.0, "rank": 6, "kind": "coin"}]
    held = {"a": {"amt": 100, "cost": 1.5}, "b": {"amt": 1, "cost": None}, "e": {"amt": 6, "cost": 12},
            "gone": {"amt": 3, "cost": 1}, "z": {"amt": 5, "cost": 1}}
    got = _run(f"""const mem = {{}};
Object.defineProperty(globalThis, "localStorage", {{ configurable: true, writable: true,
  value: {{ getItem: (k) => (k in mem ? mem[k] : null), setItem: (k, v) => {{ mem[k] = String(v); }} }} }});
const d = {{ coins: {json.dumps(coins)} }};
const held = {json.dumps(held)};
const p = cxPortfolio(held, d.coins);
const none = cxPortfolio({{ a: {{ amt: 1 }} }}, d.coins);
const empty = cxPortfolio({{}}, d.coins);
const blank = cxPortfolioHTML(d);
mem.qb_cx_holdings = JSON.stringify(held);
mem.qb_crypto_watch = JSON.stringify(["w"]);
const card = cxPortfolioHTML(d);
CX.tab = "watch";
const watchIds = cxRows(d).map((c) => c.id);
const watchHTML = cxTableHTML(d);
const formA = cxHoldingHTML(d.coins[0]), formN = cxHoldingHTML(d.coins[5]), formZ = cxHoldingHTML(d.coins[3]);
cxSetHolding("n", 4, NaN);
const setN = JSON.parse(mem.qb_cx_holdings).n;
cxSetHolding("a", 0, 0);
cxSetHolding("e", NaN, 5);
const after = Object.keys(JSON.parse(mem.qb_cx_holdings)).sort();
mem.qb_cx_holdings = "not json";
const corrupt = cxHoldings();
mem.qb_cx_holdings = "[1,2]";
const arr = cxHoldings();
process.stdout.write(JSON.stringify({{ p, none, empty, blank, card, watchIds, watchHTML, formA, formN, formZ, setN, after,
  corrupt, arr }}));""")
    p = got["p"]
    # Alpha 100 × $2 = $200, up 10% on the day: yesterday's $200 / 1.1, so the day made $18.18 (not 10% of today's).
    # Echo 6 × $10 = $60 with no 24-hour change (no day), paid $12 → −$12; the evil coin 1 × $50, down 20%: −$12.50.
    assert [ln["id"] for ln in p["lines"]] == ["a", "e", "b"], p["lines"]            # by worth; gone and z left out
    a, e, b = p["lines"]
    assert abs(a["value"] - 200) < 1e-9 and abs(a["day"] - (200 - 200 / 1.1)) < 1e-9
    assert abs(a["cost"] - 150) < 1e-9 and abs(a["pl"] - 50) < 1e-9
    assert e["day"] is None and abs(e["cost"] - 72) < 1e-9 and abs(e["pl"] + 12) < 1e-9
    assert abs(b["day"] + 12.5) < 1e-9 and b["cost"] is None and b["pl"] is None
    assert abs(p["total"] - 310) < 1e-9 and abs(sum(ln["share"] for ln in p["lines"]) - 1) < 1e-12
    assert abs(a["share"] - 200 / 310) < 1e-12
    day = (200 - 200 / 1.1) - 12.5
    assert abs(p["day"] - day) < 1e-9 and abs(p["dayPct"] - day / (310 - day) * 100) < 1e-9
    assert abs(p["cost"] - 222) < 1e-9 and abs(p["pl"] - 38) < 1e-9 and abs(p["plPct"] - 38 / 222 * 100) < 1e-9
    # No price paid anywhere: no gain or loss claimed; nothing held: nothing to add up, and no card drawn.
    assert got["none"]["cost"] is None and got["none"]["pl"] is None and got["none"]["plPct"] is None
    assert got["empty"]["lines"] == [] and got["empty"]["total"] == 0 and got["empty"]["dayPct"] is None
    assert got["blank"] == ""
    card = got["card"]
    _clean(card, "holdings card")
    assert "kept on this device only" in card and "$310.00" in card
    assert "counts only the coins given a price paid" in card                    # the evil coin was saved without one
    assert "+$5.68" in card and "+$38.00" in card and "−$12.00" in card and "−$12.50" in card
    assert "Evil &lt;script&gt;" in card and "B&lt;i&gt;" in card
    assert card.find('href="#crypto/a"') < card.find('href="#crypto/e"') < card.find('href="#crypto/b"')
    # The Watchlist keeps the starred coin and every held one on the list (by rank), with the holdings above it.
    assert got["watchIds"] == ["a", "b", "e", "z", "w"], got["watchIds"]
    assert got["watchHTML"].startswith(card) and 'data-cx-go="w"' in got["watchHTML"]
    assert 'data-cx-go="n"' not in got["watchHTML"]
    # The coin page's form: filled from the store, with what it is worth and the gain on the price paid.
    fa, fn = got["formA"], got["formN"]
    _clean(fa, "form a")
    _clean(fn, "form n")
    assert 'name="amt" value="100"' in fa and 'name="cost" value="1.5"' in fa and "data-cx-hold-clear" in fa
    assert "Worth $200.00 now; up $50.00 on what you paid." in fa
    assert 'name="amt" value=""' in fn and "data-cx-hold-clear" not in fn and "Worth" not in fn
    assert got["formZ"] == ""                                                             # no price, no form
    # Saved: an amount with no price paid keeps none; a zero or unreadable amount removes the coin.
    assert got["setN"] == {"amt": 4, "cost": None}
    assert got["after"] == ["b", "gone", "n", "z"], got["after"]
    assert got["corrupt"] == {} and got["arr"] == {}


def test_a_coin_priced_in_bitcoin_pairs_the_same_days():
    """The chart's In BTC switch: each close over Bitcoin's close on the same UTC day (or week), paired by the day so a
    day either coin lacks is left out rather than slid against the next; a line, with no power law; the hourly spans
    stay in dollars; Bitcoin itself, dollar coins, wrapped coins and coins without candles get no switch."""
    if not shutil.which("node"):
        return
    base = 20000 * DAY
    coin_days = [[base + k * DAY, 9.0, 99.0, 1.0, 10.0 + k, 100.0 + k] for k in range(6)]
    # Bitcoin from day 1 to day 6: day 2 has no price (0), and day 3's row is stamped an hour into the day.
    btc_closes = {1: 100.0, 2: 0.0, 3: 120.0, 4: 130.0, 5: 140.0, 6: 150.0}
    btc_days = [[base + k * DAY + (3600 if k == 3 else 0), 1.0, 1.0, 1.0, v, 5.0] for k, v in btc_closes.items()]
    coin_weeks = [[base + k * 7 * DAY, 1.0, 1.0, 1.0, 20.0 * (k + 1), 7.0] for k in range(3)]
    btc_weeks = [[base + k * 7 * DAY, 1.0, 1.0, 1.0, 200.0, 7.0] for k in range(1, 4)]
    eth = {"id": "eth", "sym": "ETH", "name": "Ether", "kind": "coin", "chart": True}
    doc = {"daily": coin_days, "weekly": coin_weeks, "ohlc": True, "spark7": [1, 2, 3], "spark_end": base,
           "cycle": {"power_law": {"fit": [1, 2, 0.1], "genesis": 0}}}
    btc_doc = {"daily": btc_days, "weekly": btc_weeks, "ohlc": True}
    others = {"btc": {"id": "bitcoin", "kind": "coin", "chart": True}, "usdt": {"id": "tether", "kind": "stable", "chart": True},
              "wbtc": {"id": "wbtc", "kind": "wrapped", "chart": True}, "bare": {"id": "new", "kind": "coin", "chart": False}}
    got = _run(f"""const eth = {json.dumps(eth)}, doc = {json.dumps(doc)}, others = {json.dumps(others)};
const pairs = cxInBtc(doc.daily, {json.dumps(btc_days)});
CX.file.bitcoin = {{ at: Date.now(), doc: {json.dumps(btc_doc)} }};
CX.quote = "BTC"; CX.interval = "D";
const day = cxSeries(doc, eth, "ALL"), hourly = cxSeries(doc, eth, "1D"), own = cxSeries(CX.file.bitcoin.doc, others.btc, "ALL");
CX.interval = "W";
const week = cxSeries(doc, eth, "ALL");
CX.interval = "D";
const barBtc = cxChartBarHTML(eth);
const barsOthers = Object.fromEntries(Object.entries(others).map(([k, c]) => [k, cxChartBarHTML(c).includes("data-cx-quote")]));
CX.quote = "USD";
const barUsd = cxChartBarHTML(eth), usd = cxSeries(doc, eth, "ALL");
CX.quote = "BTC"; CX.file = {{}};
const missing = cxSeries(doc, eth, "ALL");
process.stdout.write(JSON.stringify({{ pairs, day, hourly, own, week, barBtc, barsOthers, barUsd, usd, missing }}));""")
    # Paired by the day: day 0 (no Bitcoin) and day 2 (Bitcoin at 0) are left out; day 3 pairs despite its hour.
    assert [r[0] for r in got["pairs"]] == [base + k * DAY for k in (1, 3, 4, 5)], got["pairs"]
    want = [11 / 100, 13 / 120, 14 / 130, 15 / 140]
    assert all(abs(r[4] - w) < 1e-12 and r[1] == r[2] == r[3] == r[4] for r, w in zip(got["pairs"], want))
    assert [r[5] for r in got["pairs"]] == [101.0, 103.0, 104.0, 105.0]                      # the coin's own volume
    day = got["day"]
    assert day["inBtc"] and not day["ohlc"] and day["pl"] is None, day                         # a line, no power law
    assert all(abs(a - w) < 1e-12 for a, w in zip(day["close"], want)) and len(day["close"]) == 4
    assert [r[4] for r in day["weeks"]] == [0.2, 0.3], day["weeks"]                            # weeks 1 and 2 paired
    assert got["week"]["weekly"] and got["week"]["inBtc"] and got["week"]["close"] == [0.2, 0.3]
    assert got["hourly"]["hourly"] and got["hourly"]["inBtc"] is False                         # hourly: dollars
    assert not got["own"]["inBtc"] and got["own"]["ohlc"]                                      # Bitcoin in itself
    assert not got["usd"]["inBtc"] and got["usd"]["ohlc"] and got["usd"]["close"][0] == 10.0
    assert not got["missing"]["inBtc"] and got["missing"]["ohlc"]                              # no file: dollars
    # The switch: on a coin with candles; pressed in Bitcoin, where the hourly spans are not offered.
    assert 'data-cx-quote="BTC" aria-pressed="true"' in got["barBtc"].replace("\n", " ")
    assert 'data-cx-range="1D"' not in got["barBtc"] and 'data-cx-range="1W"' not in got["barBtc"]
    assert 'data-cx-range="1M"' in got["barBtc"]
    assert 'data-cx-quote="BTC" aria-pressed="false"' in got["barUsd"] and 'data-cx-range="1D"' in got["barUsd"]
    assert got["barsOthers"] == {"btc": False, "usdt": False, "wbtc": False, "bare": False}, got["barsOthers"]


def test_sectors_move_with_their_total_market_cap():
    """Sectors and networks under the heatmap: a group's move is its total market cap's (today's total over what the
    same coins were worth then), real coins only, three of them at least; networks apart from sectors; sorted by
    the column chosen; the feed's group names escaped."""
    if not shutil.which("node"):
        return
    def coin(i, mcap, d1, d7, d30, cats, kind="coin", name=None):
        return {"id": i, "sym": i.upper(), "name": name or i, "kind": kind, "mcap": mcap, "chg_24h": d1, "chg_7d": d7,
                "chg_30d": d30, "cats": cats}
    coins = [coin("a", 100, 10, -10, None, ["Memes", "Solana"]), coin("b", 300, -20, 5, 2, ["Memes"]),
             coin("c", 50, 0, None, 1, ["Memes", "Solana"]), coin("usd", 1000, 0.01, 0, 0, ["Memes"], kind="stable"),
             coin("d", 10, 50, 1, 1, ["Solana"]), coin("e", 20, 5, 1, 1, ["DeFi", "Ethereum"]),
             coin("z", 0, 99, 99, 99, ["Memes"]),
             coin("g1", 10, 1, None, None, ["A&B <i>"]), coin("g2", 10, 2, None, None, ["A&B <i>"]),
             coin("g3", 10, 3, None, None, ["A&B <i>"])]
    cats = [["Memes", "sector", 5], ["Solana", "network", 3], ["DeFi", "sector", 1], ["Ethereum", "network", 1],
            ["A&B <i>", "sector", 3]]
    got = _run(f"""const d = {{ coins: {json.dumps(coins)}, categories: {json.dumps(cats)} }};
const day = cxSectors(d), html = cxSectorsHTML(d);
CX.secSort = "mcap"; const cap = cxSectors(d);
CX.secSort = "chg_7d"; const week = cxSectors(d);
CX.secSort = "chg_24h";
const none = cxSectorsHTML({{ coins: d.coins.slice(0, 2), categories: d.categories }});
process.stdout.write(JSON.stringify({{ day, html, cap, week, none }}));""")
    day = got["day"]
    assert [r["name"] for r in day["sector"]] == ["A&B <i>", "Memes"], day["sector"]   # DeFi has one coin: not shown
    assert [r["name"] for r in day["net"]] == ["Solana"], day["net"]                   # Ethereum: one coin
    memes = day["sector"][1]
    # Memes: a 100 (+10%), b 300 (−20%), c 50 (0%); the dollar coin and the coin worth nothing left out.
    assert memes["n"] == 3 and memes["mcap"] == 450
    then = 100 / 1.1 + 300 / 0.8 + 50
    assert abs(memes["chg_24h"] - (450 / then - 1) * 100) < 1e-9                       # −12.8%, not −3.3% or −11.1%
    assert abs(memes["chg_7d"] - (400 / (100 / 0.9 + 300 / 1.05) - 1) * 100) < 1e-9     # c has no week: left out
    assert abs(memes["chg_30d"] - (350 / (300 / 1.02 + 50 / 1.01) - 1) * 100) < 1e-9
    assert (memes["up"], memes["of"]) == (1, 3) and memes["best"]["id"] == "a" and memes["worst"]["id"] == "b"
    sol = day["net"][0]
    assert abs(sol["chg_24h"] - (160 / (100 / 1.1 + 50 + 10 / 1.5) - 1) * 100) < 1e-9 and sol["kind"] == "net"
    assert (sol["up"], sol["best"]["id"], sol["worst"]["id"]) == (2, "d", "c")
    # Sorted by the column chosen; a group with no week's move sorts last on the week.
    assert [r["name"] for r in got["cap"]["sector"]] == ["Memes", "A&B <i>"]
    assert [r["name"] for r in got["week"]["sector"]] == ["Memes", "A&B <i>"] and got["week"]["sector"][1]["chg_7d"] is None
    html = got["html"]
    _clean(html, "sectors")
    assert "A&amp;B &lt;i&gt;" in html and "<i>" not in html.replace('<i class="cx-arrow"', "")
    assert 'data-cx-cat="Solana"\n      data-cx-cat-kind="net"' in html or 'data-cx-cat-kind="net"' in html
    assert 'aria-sort="descending"><button type="button"\n    class="cx-sort on" data-cx-sec-sort="chg_24h"' in html
    assert "1 of 3" in html and "usd" not in html.lower().replace("cx-up", "")
    assert got["none"] == ""                                                           # no group of three: no card


def test_the_next_halving_reads_the_chains_count_of_blocks():
    """Bitcoin's network rows name the next halving's block, the blocks to go and its month at the recent pace; the
    long view's halving clock counts its days from that same estimate when the network feed has one, and from its
    own four-year estimate when not."""
    if not shutil.which("node"):
        return
    net = {"halving_height": 1050000, "halving_blocks_left": 123418, "halving_eta": 1839438720}
    btc = {"id": "bitcoin", "kind": "coin", "name": "Bitcoin", "sym": "BTC"}
    doc = {"cycle": {"mayer": 1.1, "mayer_pct": 0.5, "as_of": 1765670400,
                     "halving": {"since_days": 600, "next_days": 999, "cycles": []}}}
    got = _run(f"""const kv = (k, v) => `<div class="cx-kv"><span>${{k}}</span><b>${{v}}</b></div>`;
const rows = cxBtcNetRows({json.dumps(net)}, kv), bare = cxBtcNetRows({{ fee_fast: 4 }}, kv);
const doc = {json.dumps(doc)}, btc = {json.dumps(btc)};
const own = cxCycleHTML(doc, btc);
CX.board = {{ onchain: {{ btc: {{ halving_eta: Math.floor(Date.now() / 1000) + 100 * 86400 + 3600 }} }} }};
const chain = cxCycleHTML(doc, btc);
CX.board = {{ onchain: {{ btc: {{ halving_eta: Math.floor(Date.now() / 1000) - 86400 }} }} }};
const past = cxCycleHTML(doc, btc);
process.stdout.write(JSON.stringify({{ rows, bare, own, chain, past }}));""")
    _clean(got["rows"], "halving row")
    assert "Next halving" in got["rows"] and "block 1,050,000" in got["rows"]
    assert "123,418 blocks to go" in got["rows"] and "about Apr 2028 at the recent pace" in got["rows"]
    assert "Next halving" not in got["bare"]                                     # no height from the feed: no row
    assert "next in about 999 days" in got["own"]                                # no network feed: the long view's
    assert "next in about 100 days" in got["chain"], got["chain"][-600:]         # the chain's count, in days
    assert "next in about 999 days" in got["past"]                               # an estimate already past: not used


def test_a_coin_page_jumps_to_each_of_its_sections():
    """A coin page's jump row, the game page's: a chip for each section the page drew, in the page's order, each
    pointing at an anchor that is on the page exactly once; the long view and the moves for real coins only, the
    on-chain card and the headlines only when drawn, the holding form only for a coin with a price."""
    if not shutil.which("node"):
        return
    eth = {"id": "eth", "sym": "ETH", "name": "Ether", "kind": "coin", "price": 3000.0, "rank": 2, "mcap": 3e11, "chg_24h": 1.0}
    usdt = {"id": "usdt", "sym": "USDT", "name": "Tether", "kind": "stable", "price": 1.0, "rank": 3, "mcap": 1e11}
    bare = {"id": "new", "sym": "NEW", "name": "New", "kind": "coin", "price": None, "rank": 900}
    d = {"coins": [eth, usdt, bare], "categories": [],
         "news": [{"title": "Ether rises", "link": "https://example.com/a", "source": "Desk", "coins": ["eth"]}],
         "onchain": {"chains": [{"name": "Ethereum", "gecko_id": "eth", "tvl": 5e10}]}}
    got = _run(f"""const d = {json.dumps(d)};
process.stdout.write(JSON.stringify(Object.fromEntries(d.coins.map((c) => [c.id, cxCoinHTML(d, c)]))));""")
    import re as _re
    def jumps(html):
        row = _re.search(r'<nav class="std-chips cx-jump"[^>]*>(.*?)</nav>', html, _re.S)
        assert row, html[:400]
        return _re.findall(r'data-jump="([^"]+)">([^<]+)</button>', row.group(1))
    for cid, html in got.items():
        _clean(html, cid)
        for target, label in jumps(html):
            assert html.count(f'id="{target}"') == 1, (cid, target)           # each chip lands on one anchor
    order = [t for t, _ in jumps(got["eth"])]
    assert order == ["cx-sec-report", "cx-sec-chart", "cx-sec-tech", "cx-sec-mood", "cx-sec-market", "cx-sec-hold",
                     "cx-sec-read", "cx-sec-cycle", "cx-sec-onchain", "cx-sec-moves", "cx-sec-dca", "cx-sec-news"], order
    for cid, html in got.items():                                              # the row follows each page down
        pos = [html.find(f'id="{t}"') for t, _ in jumps(html)]
        assert pos == sorted(pos), (cid, pos)
    stable = [t for t, _ in jumps(got["usdt"])]
    assert "cx-sec-cycle" not in stable and "cx-sec-moves" not in stable       # a dollar coin has no long view
    assert "cx-sec-mood" not in stable                                         # nor a mood of its own
    assert "cx-sec-onchain" not in stable and "cx-sec-news" not in stable      # nothing drawn: no chip
    assert "cx-sec-hold" not in [t for t, _ in jumps(got["new"])]              # no price: no holding form


def _js_round(x):
    return math.floor(x + 0.5)                       # Math.round: halves go up, as on the page


def test_a_coins_own_fear_and_greed_draws_the_engines_reading():
    """A coin's own Fear & Greed, drawn from engine/cryptomood's own output: on its page the score and its band's
    words, the needle at the score, each part as a bar in its own band's colour (a part the coin cannot give, a dash),
    the last 90 days placed by day, and what followed the coin's band beside any day. Before the coin's file comes,
    the list's score alone; a dollar coin has none; a coin too young says so. The screener sorts and filters by it;
    the Signals tab spreads the list's coins over the bands (each band a button that opens the list), names the
    middle coin and the two ends (no coin at both), and gives the record band by band."""
    if not shutil.which("node"):
        return
    from engine import cryptomood as MD
    rows = _walk(7, 700, JAN_2015)                      # a flat volume: the volume part cannot be worked out
    mood = MD.summary(rows)
    rec = MD.record({"a": rows, "b": _walk(8, 700, JAN_2015, drift=-0.001), "c": _walk(9, 700, JAN_2015, vol=0.06)})
    score, band = mood["score"], mood["band"]
    coin = {"id": "c1", "sym": "EVL", "name": "Evil <script>alert(1)</script> Coin", "kind": "coin", "price": 1.0,
            "mood": score, "mood_b": band}
    spread = [("e1", 10.0), ("f1", 30.0), ("f2", 40.0), ("n1", 50.0), ("g1", 60.0), ("x1", 80.0), ("x2", 90.0)]
    coins = [{"id": i, "sym": i.upper(), "name": f"Coin {i}", "kind": "coin", "rank": k + 1, "price": 1.0, "mcap": 1e9,
              "chg_7d": 1.0, "mood": v, "mood_b": MD.band(v)[0]} for k, (i, v) in enumerate(spread)]
    coins.append({"id": "usd", "sym": "USD", "name": "Dollar", "kind": "stable", "rank": 9, "price": 1.0, "mcap": 1e9})
    got = _run(f"""const coin = {json.dumps(coin)}, mood = {json.dumps(mood)};
const d = {{ coins: {json.dumps(coins)}, mood_record: {json.dumps(rec)} }};
const ids = (rows) => rows.map((c) => c.id);
const out = {{}};
out.card = cxCoinMoodHTML({{ mood }}, coin, d);
out.early = cxCoinMoodHTML(null, Object.assign({{}}, coin, {{ chart: true }}), d);
out.loading = cxCoinMoodHTML(null, Object.assign({{}}, coin, {{ chart: true, mood: null }}), d);
out.young = cxCoinMoodHTML({{}}, Object.assign({{}}, coin, {{ mood: null, mood_b: null }}), d);
out.stable = cxCoinMoodHTML({{ mood }}, Object.assign({{}}, coin, {{ kind: "stable" }}), d);
out.still = cxCoinMoodHTML({{ mood }}, coin, d, true);
out.board = cxMoodBoardHTML(d);
out.few = cxMoodBoardHTML({{ coins: d.coins.slice(0, 4) }});
CX.board = d; CX.view = "technicals";
CX.sort = {{ key: "mood", dir: -1 }}; out.byMood = ids(cxRows(d));
CX.moodf = "EG"; out.eg = ids(cxScreen(d.coins)); CX.moodf = "F"; out.f = ids(cxScreen(d.coins)); CX.moodf = "";
CX.sort = {{ key: "rank", dir: 1 }};
out.table = cxTableHTML(d); out.screen = cxScreenHTML(d); out.bare = cxScreenHTML({{ coins: [coin].map((c) => Object.assign({{}}, c, {{ mood: null }})) }});
out.guide = cxGuideHTML();
process.stdout.write(JSON.stringify(out));""")
    card = got["card"]
    for k in ("card", "early", "loading", "young", "still", "board", "table", "screen"):
        _clean(got[k], k)
    assert f"<b>{_js_round(score)}</b><span>{MD.band(score)[1]}</span>" in card and f"cx-cmood-read cx-m-{band}" in card
    assert f'style="--a:{(max(0, min(100, score)) - 50) * 1.8:.1f}deg"' in card            # the needle at the score
    assert "Evil &lt;script&gt;" in card                                                    # the feed's name escaped
    for key, value in mood["parts"].items():                                                # each part: its bar, its band
        assert f'<i class="cx-m-{MD.band(value)[0]}" style="width:{max(3, min(100, value)):.0f}%"></i></span><span class="cx-mp-v">{_js_round(value)}</span>' in card, key
    assert "volu" not in mood["parts"] and '<span class="cx-mp-k">Volume</span><span class="cx-mp-bar"></span><span class="cx-mp-v cx-flat">—</span>' in card
    week = mood["week_ago"]
    delta = _js_round(score) - _js_round(week)
    assert f"{abs(delta)} from a week ago ({_js_round(week)})" in card and ("▲" if delta > 0 else "▼" if delta < 0 else "•") in card
    import re as _re
    pts = _re.search(r'<polyline points="([^"]+)"', card).group(1).split(" ")
    assert len(pts) == len(mood["hist"]) == MD.HIST_DAYS and pts[0].startswith("0.0,") and pts[-1].startswith("600.0,")
    assert pts[-1] == f"600.0,{80 - mood['hist'][-1][1] / 100 * 80:.1f}"
    # What followed the coin's own band, beside any day: the counts and the moves as the record has them.
    lit = _re.search(r'<tr class="on cx-m-' + band + r'">(.*?)</tr>', card, _re.S).group(1)
    for h in ("7", "30"):
        r = rec[h][band]
        assert (f"{_js_round(r['up'] * 100)}%<small>middle " in lit) if "up" in r else ("too few days" in lit), (h, r)
    assert f"<td>{rec['7'][band]['n']:,}</td>" in lit and "Any day" in card and f"{rec['coins']} coins" in card
    assert card.count("<tr class=") == 2 and "cx-cmood-still" not in card and "cx-cmood-still" in got["still"]
    # Before the file: the list's score on the dial, no parts, no strip. No score yet: loading, or too young.
    assert "cx-mg" in got["early"] and f"<b>{_js_round(score)}</b>" in got["early"] and "cx-mp" not in got["early"]
    assert "cx-ms" not in got["early"] and "Loading" in got["loading"] and "about five months" in got["young"]
    assert got["stable"] == ""
    # The screener: sorted by mood, the coin with none last; a band filter keeps its own coins only.
    assert got["byMood"] == ["x2", "x1", "g1", "n1", "f2", "f1", "e1", "usd"], got["byMood"]
    assert got["eg"] == ["x1", "x2"] and got["f"] == ["f1", "f2"]
    assert 'data-cx-sort="mood">Mood</button>' in got["table"] and '<span class="cx-mchip cx-m-EF" title="Extreme fear"><b>10</b></span>' in got["table"]
    assert 'data-cx-sel="moodf"' in got["screen"] and '<option value="EG">Extreme greed</option>' in got["screen"]
    assert 'data-cx-sel="moodf"' not in got["bare"]                     # no coin has a score yet: no filter
    # The Signals tab: the coins over the bands, each band a button; the middle coin; three at each end, none twice.
    board = got["board"]
    for b, n in (("EF", 1), ("F", 2), ("N", 1), ("G", 1), ("EG", 2)):
        assert f'style="flex-grow:{n}" data-cx-mood-band="{b}"' in board, b
        assert f"{MD.band({'EF': 10, 'F': 30, 'N': 50, 'G': 60, 'EG': 90}[b])[1]} <b>{n}</b>" in board, b
    assert "The middle coin reads <span class=\"cx-mchip cx-m-N\" title=\"Neutral\"><b>50</b> Neutral</span>" in board
    fearful, greedy = board.split("Most fearful")[1].split("Greediest")
    order = lambda html: _re.findall(r'href="#crypto/([^"]+)"', html)
    assert order(fearful) == ["e1", "f1", "f2"] and order(greedy) == ["x2", "x1", "g1"]
    assert board.count("<tr class=") == 6 and "Dollar" not in board and "7 coins" in board
    assert got["few"] == ""                                                  # under five scored coins: no card
    guide = got["guide"]
    assert "A coin’s own index" in guide and "What followed" in guide and "'" not in guide.replace("&#39;", "")


def test_momentum_ranks_the_lists_coins_and_says_what_its_record_shows():
    """Momentum across coins, drawn from engine/cryptomomentum's own output: the leaders and laggards on their three
    weeks (no coin at both ends of a short list), the record in a sentence — the fifths' week after, the weeks led,
    the gap and its standard error — whose verdict calls a gap inside two standard errors no reliable edge, which
    ever way it leans; year by year; the Performance columns' three weeks with the top and bottom fifths marked; a
    coin's own line under How it moves; the Guide's entry."""
    if not shutil.which("node"):
        return
    from engine import cryptomomentum as MM
    def world(kind, n=12, days=500, seed=1):
        rnd = random.Random(seed)
        out = {}
        for i in range(n):
            p, rows = 100.0, []
            for k in range(days):
                day = 19000 + k
                if kind == "trend":
                    p *= math.exp(-0.006 + 0.012 * i / (n - 1) + rnd.gauss(0, 0.003))
                elif kind == "turn" and (day + 3) % 7 == 0:          # Mondays: up and down weeks out of step
                    p *= 1.08 if ((day // 7) + i % 2) % 2 == 0 else 1 / 1.08
                elif kind == "noise":
                    p *= math.exp(rnd.gauss(0, 0.04))
                rows.append([day * DAY, p, p, p, p, 1.0])
            out[f"m{i:02d}"] = rows
        return out
    trend, turn, noise = world("trend"), world("turn"), world("noise", n=30, seed=4)
    recs = {k: MM.record(w) for k, w in (("trend", trend), ("turn", turn), ("noise", noise))}
    ranks = MM.ranks_now(trend)
    coins = [dict({"id": cid, "sym": cid.upper(), "name": f"Coin <i>{cid}</i>", "kind": "coin", "rank": k + 1,
                   "price": 1.0, "mcap": 1e9, "chg_24h": 1.0}, mom3=r["r"], mom_p=r["pct"], mom_f=r["fifth"])
             for k, (cid, r) in enumerate(sorted(ranks.items()))]
    coins.append({"id": "usd", "sym": "USD", "name": "Dollar", "kind": "stable", "rank": 99, "price": 1.0, "mcap": 1e9})
    top = max(coins[:-1], key=lambda c: c["mom3"])
    got = _run(f"""const recs = {json.dumps(recs)};
const d = {{ coins: {json.dumps(coins)}, momentum_record: recs.trend }};
const out = {{ card: cxMomentumHTML(d), none: cxMomentumHTML({{ coins: [] }}),
  bare: cxMomentumHTML({{ coins: [], momentum_record: recs.noise }}),
  verdicts: Object.fromEntries(Object.entries(recs).map(([k, r]) => [k, cxMomVerdict(r)])),
  moves: cxMovesHTML({{ risk: {{ vol_30: 50 }} }}, d.coins.find((c) => c.id === {json.dumps(top["id"])})),
  guide: cxGuideHTML() }};
CX.board = d; CX.view = "performance"; CX.tab = "all"; CX.sort = {{ key: "mom3", dir: -1 }};
out.order = cxRows(d).map((c) => c.id); out.table = cxTableHTML(d);
process.stdout.write(JSON.stringify(out));""")
    for k in ("card", "bare", "moves", "table"):
        _clean(got[k], k)
    import re as _re
    # Each world's verdict, from its own record: the trend keeps winning, the turn gives back, the noise is noise.
    assert recs["trend"]["gap"] > 2 * recs["trend"]["se"] and recs["turn"]["gap"] < -2 * recs["turn"]["se"]
    assert abs(recs["noise"]["gap"]) < 2 * recs["noise"]["se"]
    assert "keep winning" in got["verdicts"]["trend"] and "give some back" in got["verdicts"]["turn"]
    assert got["verdicts"]["noise"].startswith("inside the noise")
    card = got["card"]
    rec = recs["trend"]
    pt = lambda v: f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.2f}%"
    assert f"Over {rec['weeks']:,} weeks since" in card and f"<b>{pt(rec['top'])}</b>" in card and f"<b>{pt(rec['bottom'])}</b>" in card
    assert f"led in {round(rec['led'] * 100)}% of the weeks, by {pt(rec['gap'])} a week" in card and f"(± {rec['se']:.2f}" in card
    assert card.count('<tr><th scope="row">') == len(rec["years"]) >= 2
    leaders, laggards = card.split(">Leaders<")[1].split(">Laggards<")
    by = sorted(coins[:-1], key=lambda c: -c["mom3"])
    assert _re.findall(r'href="#crypto/([^"]+)"', leaders) == [c["id"] for c in by[:6]]
    assert _re.findall(r'href="#crypto/([^"]+)"', laggards.split("</ul>")[0]) == [c["id"] for c in by[::-1][:6]]
    assert "Coin &lt;i&gt;" in card and "Dollar" not in card
    assert got["none"] == "" and ">Leaders<" not in got["bare"] and "Over " in got["bare"]   # a record, no list yet
    # The Performance columns: sorted on the three weeks, the dollar coin last, the fifths' marks.
    assert got["order"] == [c["id"] for c in by] + ["usd"]
    assert 'data-cx-sort="mom3">3 weeks</button>' in got["table"]
    assert got["table"].count("cx-mom-top") == sum(1 for c in coins if c.get("mom_f") == 5) == 2
    assert got["table"].count("cx-mom-bot") == sum(1 for c in coins if c.get("mom_f") == 1) == 3
    assert "Momentum, 3 weeks" in got["moves"] and "beat 100% of the list’s other coins · top fifth" in got["moves"]
    assert "Momentum (three weeks)" in got["guide"]


def test_buying_a_little_at_a_time_sums_the_coins_each_close_bought():
    """The buy-over-time calculator: the same dollars every few days at each day's close from the span's start (or
    the first close held), a buy on a missing day landing on the next day held; the coins' worth at the latest close,
    their average price (dollars over coins, not the average of the prices), and the same total spent at once."""
    if not shutil.which("node"):
        return
    base = 20000 * DAY
    px = [10, 20, 40, 20, 10, 10, 20, 40, 80, 100]
    rows = [[base + k * DAY, 1, 1, 1, v, 5] for k, v in enumerate(px)]
    gap = [r for r in rows if r[0] != base + 3 * DAY]
    zero = rows[:2] + [[base + 2 * DAY, 1, 1, 1, 0, 5]] + rows[3:]
    eth = {"id": "eth", "sym": "ETH", "name": "Ether", "kind": "coin"}
    got = _run(f"""const rows = {json.dumps(rows)}, gap = {json.dumps(gap)}, zero = {json.dumps(zero)};
const all = cxDca(rows, 100, 3, 9), late = cxDca(rows, 100, 3, 6), holes = cxDca(gap, 100, 3, 9), long = cxDca(rows, 50, 7, 36500);
const z = cxDca(zero, 100, 1, 9), none = [cxDca(rows, 0, 7, 365), cxDca(rows, 100, 0, 365), cxDca(rows.slice(0, 1), 100, 7, 365)];
const weeks = Array.from({{ length: 20 }}, (_, k) => [{base} - (19 - k) * 7 * 86400, 1, 1, 1, 10 + k, 5]);
const pickLong = cxDcaRows({{ daily: rows.slice(-3), weekly: weeks }}, 36500, 7), pickDaily = cxDcaRows({{ daily: rows.slice(-3), weekly: weeks }}, 36500, 1);
const pickShort = cxDcaRows({{ daily: rows, weekly: weeks }}, 9, 7);
const monthly = cxDca(weeks, 100, 30, 36500);
CX.dca = {{ amt: 100, every: 3, span: 9 }};
const card = cxDcaHTML({{ daily: rows }}, {json.dumps(eth)}), stable = cxDcaHTML({{ daily: rows }}, {{ kind: "stable", name: "T" }});
process.stdout.write(JSON.stringify({{ all, late, holes, long, z, none, card, stable, pickLong: pickLong.weekly, pickDaily: pickDaily.weekly,
  pickShort: pickShort.weekly, monthly }}));""")
    a = got["all"]
    # Days 0, 3, 6 and 9 at 10, 20, 20 and 100: 10 + 5 + 5 + 1 = 21 coins for $400, worth 21 × 100 now.
    assert (a["buys"], a["spent"], a["coins"]) == (4, 400, 21) and a["worth"] == 2100 and a["gain"] == 1700
    assert abs(a["avg"] - 400 / 21) < 1e-9                        # $19.05, not the prices' mean ($37.50)
    assert a["lump"] == 400 / 10 * 100 and abs(a["lumpPct"] - 900) < 1e-9 and a["short"] is False
    assert a["from"] == base and a["to"] == base + 9 * DAY
    late = got["late"]                                              # six days back: days 3, 6, 9
    assert (late["buys"], late["coins"], late["from"]) == (3, 11, base + 3 * DAY)
    holes = got["holes"]                                            # day 3 missing: day 4 buys for it; 6 and 9 kept
    assert (holes["buys"], holes["coins"]) == (4, 10 + 10 + 5 + 1), holes
    lg = got["long"]                                                # longer than the history: from day 0, said so
    assert lg["short"] is True and lg["from"] == base and lg["buys"] == 2
    assert got["z"]["buys"] == 9                                    # a close of 0 is no price: that day is skipped
    assert got["none"] == [None, None, None]
    card = got["card"]
    _clean(card, "dca")
    assert "Buying a little at a time" in card and "data-cx-dca-form" in card
    assert "$400.00" in card and "4 buys" in card and "$2,100" in card and "+$1,700" in card and "$4,000" in card
    assert '<option value="3"' not in card and '<option value="9"' not in card   # odd values: no false selection
    assert got["stable"] == ""
    # Past the daily closes with weekly buys: the weekly closes; daily buys, or a span the daily closes cover: daily.
    assert got["pickLong"] is True and got["pickDaily"] is False and got["pickShort"] is False
    # Monthly on weekly closes keeps the calendar: 19 weeks hold dates 0, 30, …, 120 — five buys, not one every
    # fifth week drifting later.
    assert got["monthly"]["buys"] == 5, got["monthly"]


def test_a_wallet_is_valued_from_the_list_and_the_explorer_never_by_a_symbol():
    """Your wallets (members'): a chain's own coin at the list's price (the explorer's where the list has none), a
    token at the explorer's price or none — never by its symbol, since spam borrows real ones — the unpriced folded
    and escaped, a network that did not answer named; the address POSTed, never put in a URL; a wallet that failed
    is asked again after the server's two minutes, not on every key (16 December: it waited for Try again before, and
    stayed out of the balance at the top of the Markets tab); the saved list in this browser, folded by case, eight at most; a free reader sees the
    lock."""
    if not shutil.which("node"):
        return
    evm = "0x52908400098527886E0F7030069857D2E4169EE7"
    btc, sol = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq", "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin", "kind": "coin", "rank": 1, "price": 50000.0},
             {"id": "ethereum", "sym": "ETH", "name": "Ethereum", "kind": "coin", "rank": 2, "price": 3000.0},
             {"id": "solana", "sym": "SOL", "name": "Solana", "kind": "coin", "rank": 5, "price": 100.0},
             {"id": "usd-coin", "sym": "USDC", "name": "USDC", "kind": "stable", "rank": 6, "price": 1.0}]
    a = lambda net, sym, name, amount, usd, native=False, contract=None, **k: dict(
        net=net, sym=sym, name=name, amount=amount, usd=usd, native=native, contract=contract, **k)
    reads = {
        evm.lower(): {"chain": "evm", "missing": ["arbitrum"], "assets": [
            a("ethereum", "ETH", "Ether", 2, 2900.0, True), a("base", "ETH", "Ether on Base", 0.5, None, True),
            a("polygon", "POL", "Polygon", 100, 0.5, True),
            a("ethereum", "USDC", "USD Coin", 250, 1.0, contract="0xa0b8"),
            a("ethereum", "USDC", "Visit <b>claim</b> now", 1e12, None, contract="0xbad"),
            a("ethereum", "ZERO", "Empty", 0, 5.0, contract="0x0")]},
        btc: {"chain": "btc", "missing": [], "assets": [a("bitcoin", "BTC", "Bitcoin", 0.5, None, True, pending=0.1)]},
        sol: {"chain": "sol", "missing": [], "assets": [
            a("solana", "SOL", "Solana", 3, None, True),
            a("solana", "SOL", "Wrapped SOL", 1, None, contract="So11111111111111111111111111111111111111112"),
            a("solana", "USDC", "USD Coin", 10, 1.0, contract="EPjF"),
            a("solana", "7xKX…", "Token 7xKX…gAsU", 4, None, contract="7xKXtg2C")]},
    }
    got = _run(f"""const mem = {{}};
Object.defineProperty(globalThis, "localStorage", {{ configurable: true, writable: true,
  value: {{ getItem: (k) => (k in mem ? mem[k] : null), setItem: (k, v) => {{ mem[k] = String(v); }} }} }});
const d = {{ coins: {json.dumps(coins)} }}, reads = {json.dumps(reads)};
const asked = [];
let answer = (addr) => ({{ ok: true, status: 200, json: async () => reads[addr] }});
globalThis.fetch = async (url, opts) => {{ asked.push({{ url, method: opts.method, body: opts.body }});
  return answer(JSON.parse(opts.body).address); }};
(async () => {{
  const out = {{}};
  out.value = cxWalletValue(reads[{json.dumps(evm.lower())}], d.coins);
  out.bad = cxAddWallet("0x123");
  out.add1 = cxAddWallet({json.dumps(evm)});
  out.dupe = cxAddWallet({json.dumps(evm.lower())});
  out.add2 = cxAddWallet("  " + {json.dumps(btc.upper())} + " ");
  out.add3 = cxAddWallet({json.dumps(sol)});
  out.saved = JSON.parse(mem.qb_cx_wallets);
  out.empty = cxWalletListHTML(d);
  out.pending = cxWalletHTML({json.dumps(evm.lower())}, {{ state: "reading" }}, d.coins);
  for (const addr of out.saved) await cxReadWallet(addr);
  out.states = out.saved.map((x) => CX.wal[x].state);
  out.list = cxWalletListHTML(d);
  out.card = cxWalletsHTML(d);
  CX.tab = "watch";
  out.watch = cxTableHTML(d);
  out.locked = cxWalletsHTML({{ coins: d.coins, locked: {{ reads: true }} }});
  for (const [code, want] of [[503, "busy"], [402, "locked"], [401, "locked"], [400, "bad"], [500, "failed"]]) {{
    answer = () => ({{ ok: false, status: code, json: async () => ({{}}) }});
    await cxReadWallet({json.dumps(sol)});
    out["s" + code] = CX.wal[{json.dumps(sol)}].state === want;
  }}
  answer = () => {{ throw new Error("offline"); }};
  await cxReadWallet({json.dumps(sol)});
  out.thrown = CX.wal[{json.dumps(sol)}].state;
  out.busyHTML = cxWalletHTML({json.dumps(sol)}, {{ state: "busy" }}, d.coins);
  out.due = [cxWalletDue(undefined), cxWalletDue({{ state: "busy", at: 0 }}), cxWalletDue({{ state: "failed", at: 0 }}),
    cxWalletDue({{ state: "ok", at: Date.now() }}), cxWalletDue({{ state: "ok", at: Date.now() - 121000 }}),
    cxWalletDue({{ state: "failed", at: Date.now() - 60000 }}), cxWalletDue({{ state: "busy", at: Date.now() - 60000 }}),
    cxWalletDue({{ state: "bad", at: 0 }}), cxWalletDue({{ state: "locked", at: 0 }}), cxWalletDue({{ state: "reading", at: 0 }}),
    cxWalletDue({{ state: "ok", at: Date.now() - 121000 }}, CX_WALLET_HOME_MS),
    cxWalletDue({{ state: "ok", at: Date.now() - 901000 }}, CX_WALLET_HOME_MS)];
  out.asked = asked;
  cxRemoveWallet({json.dumps(sol)});
  out.afterRm = JSON.parse(mem.qb_cx_wallets);
  out.gone = {json.dumps(sol)} in CX.wal;
  for (let i = 0; i < 6; i++) cxAddWallet("0x" + String(i + 1).repeat(40));
  out.full = cxAddWallet("0x" + "a".repeat(40));
  out.count = JSON.parse(mem.qb_cx_wallets).length;
  mem.qb_cx_wallets = JSON.stringify(["junk", {json.dumps(btc)}, 5]);
  out.filtered = cxWallets();
  CX.walList = undefined;
  mem.qb_cx_wallets = "not json";
  out.corrupt = cxWallets();
  out.guide = cxGuideHTML();
  process.stdout.write(JSON.stringify(out));
}})();""")
    v = got["value"]
    # The list's ETH price ($3,000) over the explorer's ($2,900); Base's ETH the same coin; POL off the list, so the
    # explorer's $0.50; the real USDC at its explorer price; the spam "USDC" and the empty row never priced.
    assert [(r["net"], r["sym"], r["worth"]) for r in v["priced"]] == [
        ("ethereum", "ETH", 6000), ("base", "ETH", 1500), ("ethereum", "USDC", 250), ("polygon", "POL", 50)], v
    assert v["total"] == 7800 and [r["name"] for r in v["unpriced"]] == ["Visit <b>claim</b> now"]
    assert v["missing"] == ["arbitrum"] and abs(sum(r["share"] for r in v["priced"]) - 1) < 1e-9
    assert got["bad"].startswith("An Ethereum-style address is 0x and 40 characters")
    assert got["add1"] == "" and got["dupe"] == "That wallet is already on your list." and got["add2"] == ""
    assert got["saved"] == [evm.lower(), btc, sol]                               # folded by case, trimmed
    assert "Add a Bitcoin, Ethereum-style or Solana address" not in got["empty"]  # three saved: no empty word
    assert "Reading the chain…" in got["pending"] and "data-cx-wal-again" not in got["pending"]
    assert got["states"] == ["ok", "ok", "ok"]
    for k in ("list", "card", "watch", "busyHTML", "locked"):
        _clean(got[k], k)
    lst = got["list"]
    # 7,800 + 0.5 BTC at the list's 50,000 + Solana's 3 SOL, 1 wrapped SOL at the list's 100 and 10 USDC = 33,210.
    assert "All 3 wallets" in lst and "<b>$33,210</b>" in lst and "<b class=\"cx-wal-worth\">$410.00</b>" in lst
    assert "Visit &lt;b&gt;claim&lt;/b&gt; now" in lst and "<b>claim</b>" not in lst and "1T" in lst
    assert "2 tokens without a price" not in lst and "1 token\n      without a price" in lst
    assert "Arbitrum did not answer just now;\n      its coins are not counted." in lst
    assert "incl. 0.1 pending" in lst and 'href="#crypto/ethereum"' in lst and 'href="#crypto/usd-coin"' not in lst
    assert lst.count('data-cx-wal-rm="') == 3 and "0x5290…9ee7" in lst
    card = got["card"]
    assert "data-cx-wal-form" in card and "never a signature, a transaction or your recovery" in card
    assert "data-cx-wal-from" not in card                                          # no browser wallet here
    assert "data-cx-wal-form" in got["watch"] and "member-lock" in got["locked"] and "data-cx-wal-form" not in got["locked"]
    assert all(got["s" + str(c)] for c in (503, 402, 401, 400, 500)) and got["thrown"] == "failed"
    assert "data-cx-wal-again" in got["busyHTML"]
    # A failure is asked again after the server's two minutes, not on every key; the top of the Markets tab asks a
    # wallet with an answer every quarter of an hour.
    assert got["due"] == [True, True, True, False, True, False, False, False, False, False, False, True]
    assert got["asked"] and all(q["url"] == "/api/crypto/wallet" and q["method"] == "POST" for q in got["asked"])
    assert all(json.loads(q["body"])["address"] in reads for q in got["asked"][:3])
    assert got["afterRm"] == [evm.lower(), btc] and got["gone"] is False
    assert got["full"] == "Up to 8 wallets; remove one to add another." and got["count"] == 8
    assert got["filtered"] == [btc] and got["corrupt"] == []
    assert "Your wallets (members)" in got["guide"]


def test_a_sealed_copy_is_kept_briefly_and_a_failed_read_says_so():
    """16 December 2026: paidFetch answers a member with the sealed public copy when the server errs, and the page kept
    whatever came for ten minutes, so a paying member saw locks for ten minutes; and a members' file that never came
    left "Loading today's report…" up for as long as the page was open."""
    if not shutil.which("node"):
        print("  (node not installed here — the page's render runs where it is)")
        return
    got = _run("""
(async () => {
  const out = {};
  globalThis.fetchJSON = async () => ({ data: { locked: { whole_board: true } }, failed: false, status: 200 });
  await cxLoadDeep();
  out.sealedKeep = CX.deep.keep;
  CX.deep = null;
  globalThis.fetchJSON = async () => ({ data: { reads: {} }, failed: false, status: 200 });
  await cxLoadDeep();
  out.fullKeep = CX.deep.keep;
  CX.deep = null; CX.deepFailed = 0;
  globalThis.fetchJSON = async () => ({ data: null, failed: true, status: 0 });
  out.failedDoc = await cxLoadDeep();
  out.failedFlag = CX.deepFailed > 0;
  out.html = cxReportHTML({}, { kind: "coin", id: "c1", name: "C1" }, null);
  CX.deepFailed = 0;
  out.waiting = cxReportHTML({}, { kind: "coin", id: "c1", name: "C1" }, null);
  console.log(JSON.stringify(out));
})();
""")
    if not got:
        return
    assert got["sealedKeep"] == 30000 and got["fullKeep"] == 600000, got
    assert got["failedDoc"] is None and got["failedFlag"] is True
    assert "did not load" in got["html"] and "Loading" not in got["html"], got["html"]
    assert "Loading today’s report" in got["waiting"]



def test_a_searchs_late_answer_leaves_a_panel_tab_alone():
    """16 December 2026: a search typed on the list and a panel tab opened before its answer came (the index's first
    load, or CoinGecko's lookup) had the answer redraw the list into the panel's box: a blank heatmap, or Compare
    stuck on "Loading the coins…", until the next tap. The list tabs still redraw with the answer."""
    node = shutil.which("node")
    if not node:
        print("  (node not installed here — the page's render runs where it is)")
        return
    fake = """const window = undefined;
const box = { html: "PANEL" };
const document = { querySelector: (sel) => sel === "#crypto-body [data-cx-table]"
  ? { set innerHTML(v) { box.html = v; }, get innerHTML() { return box.html; } } : null };"""
    harness = STUBS.replace("const window = undefined, document = undefined;", fake)
    assert harness != STUBS
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    calls = """
CX.board = { coins: [{ id: "c1", sym: "ONE", name: "One", kind: "coin", rank: 1, price: 2.0, mcap: 1e9 }] };
const out = {};
for (const tab of ["heatmap", "compare", "all"]) {
  box.html = "PANEL"; CX.tab = tab;
  cxRedrawList();
  out[tab] = box.html;
}
console.log(JSON.stringify(out));"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "h.js"
        p.write_text(harness + src + "\n;" + calls, encoding="utf-8")
        run = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr[-2000:]
    got = json.loads(run.stdout)
    assert got["heatmap"] == "PANEL" and got["compare"] == "PANEL", got
    assert got["all"] != "PANEL" and "One" in got["all"], got["all"][:300]


def test_volume_in_bitcoin_is_coloured_by_the_close_against_the_day_before():
    """16 December 2026: a coin priced in Bitcoin carries its ratio as open, high, low and close alike, and the volume
    bars were coloured by close against open — every bar green, the pane no longer saying which days the coin lost
    ground to Bitcoin. A ratio's bar is coloured by its close against the day before, as close-only coins are."""
    node = shutil.which("node")
    if not node:
        return
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = undefined, document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    closes = [0.050, 0.052, 0.049, 0.049, 0.051, 0.047]
    ratio = [[1700000000 + k * 86400, v, v, v, v, 1000.0 + k] for k, v in enumerate(closes)]
    candles = [[1700000000 + k * 86400, 10.0, 11.0, 9.0, 10.5 if k % 2 else 9.5, 50.0] for k in range(6)]
    calls = f"""
const mk = (rows, inBtc) => ({{ hourly: false, weekly: false, daily: rows, t: rows.map((r) => r[0]),
  close: rows.map((r) => r[4]), from: 0, ohlc: !inBtc, inBtc }});
CX.ind = {{ vol: true }}; CX.range = "3M"; CX.log = false; CX.win = null;
const colours = (s) => cxChartModel(s).series.find((x) => x.name === "Volume").data.map((b) => [b.hex, b.color]);
process.stdout.write(JSON.stringify({{ btc: colours(mk({json.dumps(ratio)}, true)), usd: colours(mk({json.dumps(candles)}, false)) }}));
"""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout)
    up, down = ["#2ebd85", "rgba(46, 189, 133, 0.6)"], ["#f6465d", "rgba(246, 70, 93, 0.6)"]
    # The first day has none before it; then up (0.052 > 0.050), down, level (counts as up), up, down.
    assert got["btc"] == [up, up, down, up, up, down], got["btc"]
    # Dollar candles keep their own open and close: down on even days, up on odd ones.
    assert got["usd"] == [down, up, down, up, down, up], got["usd"]


def test_the_charts_span_fits_the_candles_and_the_price_it_is_drawn_in():
    """16 December 2026: In BTC is sticky across coins, and the span buttons followed the switch rather than the
    price the chart is drawn in. After In BTC on any altcoin, ALL on Bitcoin's own page (which has no switch) kept the
    two years of daily candles instead of the whole weekly history; In BTC turned on at 2Y on weekly candles unlit
    every span; Days after Weeks at 2Y in Bitcoin lit none; a 1D picked on Bitcoin's page carried onto the next coin
    in BTC lit none over an hourly dollar line. One rule now names the spans offered, and every switch fits to it."""
    if not shutil.which("node"):
        return
    base = 20000 * DAY
    days = [[base + k * DAY, 1.0, 1.0, 1.0, 100.0 + k, 1.0] for k in range(730)]
    weeks = [[base - 400 * 7 * DAY + k * 7 * DAY, 1.0, 1.0, 1.0, 50.0 + k, 7.0] for k in range(500)]
    young_days = [[base + k * DAY, 1.0, 1.0, 1.0, 5.0 + k, 1.0] for k in range(40)]
    young_weeks = [[base + k * 7 * DAY, 1.0, 1.0, 1.0, 5.0 + k, 7.0] for k in range(6)]
    got = _run(f"""
cxDraw = async () => {{}};                     // the chart itself is TradingView's; what is held here is the state it reads
let handler = null;
const bar = {{ innerHTML: "", addEventListener: (ev, fn) => {{ handler = fn; }} }};
const host = {{ querySelector: (sel) => (sel === "[data-cx-chart-bar]" ? bar : null), querySelectorAll: () => [] }};
const tap = (dataset) => handler({{ target: {{ closest: () => ({{ dataset }}) }} }});
const btc = {{ id: "bitcoin", sym: "BTC", name: "Bitcoin", kind: "coin", chart: true, price: 1 }};
const eth = {{ id: "eth", sym: "ETH", name: "Ether", kind: "coin", chart: true, price: 1 }};
CX.file.bitcoin = {{ at: Date.now(), doc: {{ daily: {json.dumps(days)}, weekly: {json.dumps(weeks)}, ohlc: true }} }};
CX.file.eth = CX.file.bitcoin;
const out = {{}};
CX.quote = "BTC"; CX.interval = "D"; CX.range = "3M";      // In BTC was on, on an altcoin
cxWireCoin(host, {{}}, btc);
tap({{ cxRange: "ALL" }});
out.allOnBitcoin = [CX.interval, CX.range];
CX.quote = "USD"; CX.interval = "W"; CX.range = "2Y";
cxWireCoin(host, {{}}, eth);
tap({{ cxQuote: "BTC" }});
out.weeklyInBtc = [CX.interval, CX.range, bar.innerHTML.includes('data-cx-range="2Y" aria-pressed="true"')];
tap({{ cxInterval: "D" }});
out.daysInBtc = [CX.interval, CX.range, bar.innerHTML.includes('data-cx-range="3M" aria-pressed="true"')];
CX.quote = "BTC"; CX.interval = "D"; CX.range = "1D";      // picked on Bitcoin's page, In BTC still on
cxCoinHTML({{ coins: [eth], categories: [], news: [] }}, eth);
out.carried = [CX.range, cxChartBarHTML(eth).includes('aria-pressed="true">3M')];
CX.range = "1D";
cxCoinHTML({{ coins: [btc], categories: [], news: [] }}, btc);
out.onBitcoin = CX.range;                                 // Bitcoin's own page offers 1D: kept
(async () => {{
  // ALL tapped on Ether in BTC stays on days; Bitcoin's page, opened next, asks again once its file is in.
  const page = {{ querySelector: () => ({{ innerHTML: "" }}), querySelectorAll: () => [] }};
  CX.board = {{ locked: {{ reads: 1 }} }};
  CX.quote = "BTC"; CX.interval = "D"; CX.range = "3M"; CX.daysAtAll = false;
  cxWireCoin(host, {{}}, eth);
  tap({{ cxRange: "ALL" }});
  out.allInBtc = [CX.interval, CX.range];
  state.cryptoCoin = "bitcoin";
  cxCoinHTML({{ coins: [btc], categories: [], news: [] }}, btc);
  await cxLoadCoin(page, btc);
  out.allCarried = [CX.interval, CX.range];
  // In BTC switched off at ALL on days: the dollar chart's ALL is the weekly history.
  CX.quote = "BTC"; CX.interval = "D"; CX.range = "ALL";
  cxWireCoin(host, {{}}, eth);
  tap({{ cxQuote: "BTC" }});
  out.inBtcOff = [CX.quote, CX.interval, CX.range];
  // Days picked at ALL by the reader: kept on the next coin.
  tap({{ cxInterval: "D" }});
  state.cryptoCoin = "bitcoin";
  await cxLoadCoin(page, btc);
  out.daysKept = [CX.interval, CX.range, CX.daysAtAll];
  // Weeks that ALL chose, not the reader, are asked again from days. In BTC switched off and on again at ALL...
  CX.quote = "BTC"; CX.interval = "D"; CX.range = "ALL"; CX.daysAtAll = false; CX.allWeeks = false;
  state.cryptoCoin = "eth";
  cxWireCoin(host, {{}}, eth);
  tap({{ cxQuote: "BTC" }});
  tap({{ cxQuote: "BTC" }});
  out.offAndOn = [CX.quote, CX.interval, CX.range];
  // ...Bitcoin's page (weeks) between two coins in BTC...
  state.cryptoCoin = "bitcoin";
  await cxLoadCoin(page, btc);
  out.detour = CX.interval;
  state.cryptoCoin = "eth";
  await cxLoadCoin(page, eth);
  out.backInBtc = [CX.quote, CX.interval, CX.range];
  // ...and, in dollars after Bitcoin's page, a coin whose weeks reach no further back than its days.
  CX.quote = "USD";
  state.cryptoCoin = "bitcoin";
  await cxLoadCoin(page, btc);
  out.detourUsd = CX.interval;
  const young = {{ id: "young", sym: "YNG", name: "Young", kind: "coin", chart: true, price: 1 }};
  CX.file.young = {{ at: Date.now(), doc: {{ daily: {json.dumps(young_days)}, weekly: {json.dumps(young_weeks)}, ohlc: true }} }};
  state.cryptoCoin = "young";
  await cxLoadCoin(page, young);
  out.young = [CX.quote, CX.interval, CX.range];
  process.stdout.write(JSON.stringify(out));
}})();""")
    if not got:
        return
    assert got["allOnBitcoin"] == ["W", "ALL"], got
    assert got["weeklyInBtc"] == ["W", "2Y", True], got
    assert got["daysInBtc"] == ["D", "3M", True], got
    assert got["carried"] == ["3M", True], got
    assert got["onBitcoin"] == "1D", got
    assert got["allInBtc"] == ["D", "ALL"], got                # ALL in Bitcoin stays on days, as before
    assert got["allCarried"] == ["W", "ALL"], got              # Bitcoin's page: the whole weekly history
    assert got["inBtcOff"] == ["USD", "W", "ALL"], got
    assert got["daysKept"] == ["D", "ALL", True], got
    assert got["offAndOn"] == ["BTC", "D", "ALL"], got           # off showed the weeks; on again, back to days
    assert got["detour"] == "W" and got["detourUsd"] == "W", got
    assert got["backInBtc"] == ["BTC", "D", "ALL"], got
    assert got["young"] == ["USD", "D", "ALL"], got


def _run_with_a_window(js_calls: str) -> dict:
    """_run with a window and a document enough for a chart to be set up (no layout: the chart library is stood in
    for)."""
    node = shutil.which("node")
    if not node:
        return {}
    page = STUBS.replace("const window = undefined, document = undefined;",
                         "const window = { innerWidth: 1200, addEventListener: (ev, fn) => { (globalThis.__on = globalThis.__on || {})[ev] = fn; } };\n"
                         "const document = { documentElement: {} };\n"
                         "const getComputedStyle = () => ({ getPropertyValue: () => \"\" });")
    assert page != STUBS
    src = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.js"
        f.write_text(page + src + "\n;" + js_calls, encoding="utf-8")
        out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


_FAKE_CHARTS = """
const made = [];
globalThis.loadLightweightCharts = async () => ({
  CrosshairMode: { Normal: 0 }, PriceScaleMode: { Normal: 0, Logarithmic: 1 }, LineSeries: "Line",
  TrackingModeExitMode: { OnTouchEnd: 0, OnNextTap: 1 },
  createChart: (box, opts) => {
    const ch = { box, opts, series: [], removed: 0, moves: [],
      addSeries(type, o) { const se = { type, o, data: null, setData(d) { this.data = d; } }; this.series.push(se); return se; },
      timeScale() { return { fitContent() { ch.fitted = true; } }; },
      subscribeCrosshairMove(fn) { ch.moves.push(fn); }, remove() { this.removed += 1; } };
    made.push(ch);
    return ch;
  } });
const slot = (sel) => ({ innerHTML: "", textContent: "", style: {}, isConnected: true, sel });
const boxes = { "[data-cx-cmp-box]": slot("box"), "[data-cx-cmp-stats]": slot("stats"), "[data-cx-cmp-note]": slot("note"),
  "[data-cx-cmp-ro]": slot("ro") };
const table = { querySelector: (sel) => boxes[sel] || null };
const rows = (k) => [...Array(400)].map((_, i) => [(20000 + i) * 86400, 1, 1, 1, 100 * Math.exp(0.001 * k * i), 1]);
for (const [k, id] of ["a", "c", "d"].entries()) CX.file[id] = { at: Date.now(), doc: { daily: rows(k + 1), weekly: [] } };
const d = { coins: ["a", "c", "d"].map((id) => ({ id, name: id.toUpperCase(), kind: "coin", chart: true })) };
"""


def test_compare_draws_each_line_in_its_slots_colour():
    """16 December 2026: Compare coloured its lines by their place among the coins picked, the pickers' dots and the
    table by slot: with a slot set to None, every later line took the colour of the slot before it, and the dots
    pointed at the wrong lines. Each line is drawn in its slot's colour, on TradingView's chart, and the readout over
    it names each line in that colour with its value (the last day's, until the crosshair points at another)."""
    got = _run_with_a_window(_FAKE_CHARTS + """
CX.cmp = ["a", "", "c", "d"]; CX.cmpRange = "1Y";
cxDrawCompare(table, d).then(() => {
  const ch = made[made.length - 1];
  const ro0 = boxes["[data-cx-cmp-ro]"].innerHTML;
  const se = ch.series[1], pt = se.data[100];
  ch.moves[0]({ point: { x: 1, y: 1 }, time: pt.time, seriesData: new Map([[se, { value: pt.value }]]) });
  process.stdout.write(JSON.stringify({ colours: ch.series.map((x) => x.o.color), types: ch.series.map((x) => x.type),
    points: ch.series.map((x) => x.data.length), first: ch.series[0].data[0], ro0, ro1: boxes["[data-cx-cmp-ro]"].innerHTML,
    want: Number(pt.value).toFixed(1), palette: CX_CMP_COLORS, log: ch.opts.rightPriceScale.mode, fitted: !!ch.fitted }));
});""")
    if not got:
        return
    pal = got["palette"]
    assert got["colours"] == [pal[0], pal[2], pal[3]], got
    assert got["types"] == ["Line"] * 3 and got["points"] == [366, 366, 366] and got["fitted"], got
    assert got["first"]["value"] == 100 and got["log"] == 0                    # rebased to 100; a year is not log
    for name, colour in (("A", pal[0]), ("C", pal[2]), ("D", pal[3])):
        assert f'style="--c:{colour}">{name} <b>' in got["ro0"], (name, got["ro0"])
    # Pointed at a day: that day's value for the line the crosshair carries, the others left out.
    assert f'--c:{pal[2]}">C <b>{got["want"]}</b>' in got["ro1"] and '">A <b>' not in got["ro1"], got["ro1"]


def test_compare_sizes_itself_to_its_box():
    """16 December 2026: the page's one resize listener resized the coin's chart and the heatmap, not Compare's; turning
    a phone on Compare left its chart clipped or narrow until a control was tapped. Compare is TradingView's now and
    sizes itself to its box (autoSize), as the coin's chart does; the window's resize listener is left to the
    heatmap, the one chart still drawn with ECharts. A year is drawn on a plain scale; four years and more, which
    read weekly closes, on a log one."""
    got = _run_with_a_window(_FAKE_CHARTS + """
CX.cmp = ["a", "c", "", ""]; CX.cmpRange = "1Y";
cxDrawCompare(table, d).then(async () => {
  const year = made[made.length - 1];
  for (const id of ["a", "c"]) CX.file[id].doc.weekly = rows(2).filter((r, i) => i % 7 === 0);
  CX.cmpRange = "ALL";
  await cxDrawCompare(table, d);
  const all = made[made.length - 1];
  const on = globalThis.__on || {};
  process.stdout.write(JSON.stringify({ auto: [year.opts.autoSize, all.opts.autoSize], modes: [year.opts.rightPriceScale.mode,
    all.opts.rightPriceScale.mode], removed: year.removed, listening: !!on.resize, logo: year.opts.layout.attributionLogo,
    touch: [year.opts.handleScroll.horzTouchDrag, year.opts.handleScroll.vertTouchDrag] }));
});""")
    if not got:
        return
    assert got["auto"] == [True, True] and got["modes"] == [0, 1] and got["removed"] == 1, got
    assert got["listening"] is False and got["logo"] is True and got["touch"] == [True, False], got


def test_a_search_coingecko_cannot_take_is_cleaned_or_not_promised():
    """16 December 2026: a member's search with a "$" cashtag, brackets ("pepe (sol)"), an apostrophe, an accent or a
    name in another script, with fewer than eight matches in the index, showed "Searching CoinGecko…" for good: the
    lookup quietly declined to ask for anything outside letters, digits, spaces, dots and dashes. What it can take is
    asked for ("$pepe" asks for "pepe"), and what leaves nothing to ask promises no search."""
    got = _run("""
(async () => {
  const asked = [];
  const realRemote = cxRemoteSearch;
  cxRemoteSearch = (q) => { asked.push(q); };
  CX.board = { coins: [] }; CX.tab = "all";
  CX.index = { base: "", rows: [{ id: "bitcoin", sym: "BTC", name: "Bitcoin", rank: 1, price: 1, chg_24h: 0 }] };
  const out = {};
  for (const typed of ["$pepe", "pepe (sol)", "日本の猫"]) {
    CX.q = typed; CX.remote = null;
    out[typed] = cxMoreCoinsHTML([]);
  }
  out.asked = asked.slice();
  CX.q = "$pepe";
  CX.remote = { q: "pepe", got: { data: { coins: [{ id: "pepe", sym: "PEPE", name: "Pepe", rank: 30 }] } } };
  out.answered = cxMoreCoinsHTML([]);
  // The answer for the cleaned words redraws the list the "$pepe" search is on.
  cxRemoteSearch = realRemote;
  let redrawn = 0;
  cxRedrawList = () => { redrawn += 1; };
  cxLookup = async () => ({ data: { coins: [] } });
  const realTimeout = setTimeout;
  globalThis.setTimeout = (fn) => { fn(); return 0; };
  cxRemoteSearch("pepe");
  await new Promise((r) => realTimeout(r, 0));
  out.redrawn = redrawn;
  out.remoteQ = CX.remote && CX.remote.q;
  console.log(JSON.stringify(out));
})();""")
    if not got:
        return
    assert got["asked"] == ["pepe", "pepe sol"], got["asked"]
    assert "Searching CoinGecko" in got["$pepe"] and "Searching CoinGecko" in got["pepe (sol)"]
    assert "Searching CoinGecko" not in got["日本の猫"], got["日本の猫"]
    assert "Pepe" in got["answered"] and "Searching CoinGecko" not in got["answered"], got["answered"]
    assert got["redrawn"] == 1 and got["remoteQ"] == "pepe", got
    listed = _run("""
CX.tab = "all"; CX.q = "$pepe";
const d = { coins: [{ id: "bitcoin", sym: "BTC", name: "Bitcoin", kind: "coin", rank: 1, price: 1, mcap: 2 },
                    { id: "pepe", sym: "PEPE", name: "Pepe", kind: "coin", rank: 30, price: 1, mcap: 1 }] };
const rows = cxRows(d).map((c) => c.id);
CX.q = "Pokémon";
const folded = cxRows({ coins: [{ id: "pk", sym: "PKMN", name: "Pokemon Token", kind: "coin", rank: 99, price: 1, mcap: 1 }] }).map((c) => c.id);
// A name typed the way it is listed finds it, in any script; a letter with no accent to take off reads as its plain
// one rather than leaving a fragment that every "Kong" answers; a lone accent mark finds nothing rather than all.
const coin = (id, name, sym) => ({ id, sym, name, kind: "coin", rank: 50, price: 1, mcap: 1 });
const find = (typed, coins) => { CX.q = typed; return cxRows({ coins }).map((c) => c.id); };
const typed = {
  hangul: find("페페", [coin("pepe-kr", "페페", "PEPEKR"), coin("bitcoin", "Bitcoin", "BTC")]),
  kana: find("ぺぺ", [coin("pepe-jp", "ぺぺ", "PEPEJP"), coin("bitcoin", "Bitcoin", "BTC")]),
  exact: find("Pokémon (SOL)", [coin("pks", "Pokémon (SOL)", "PKS"), coin("pk", "Pokemon Token", "PKMN")]),
  dong: find("Đồng", [coin("dong", "Đồng", "DONG"), coin("kong", "Kong", "KONG"), coin("long", "Long", "LONG"),
                      coin("sponge", "Sponge", "SPONGE"), coin("mongol", "Mongol", "MGL")]),
  mark: find("\\u0301", [coin("bitcoin", "Bitcoin", "BTC"), coin("eth", "Ether", "ETH")]),
};
console.log(JSON.stringify({ rows, folded, typed,
  asks: ["Pokémon", "café", "dogecoin’s", "$BTC", "Đồng", "Øre", "페페", "Pepe 페페", "\\u0301"].map(cxAskable) }));""")
    if listed:
        assert listed["rows"] == ["pepe"], listed                     # the cashtag finds the coin on the list
        assert listed["folded"] == ["pk"], listed
        assert listed["asks"] == ["pokemon", "cafe", "dogecoins", "btc", "dong", "ore", "", "", ""], listed
        assert listed["typed"] == {"hangul": ["pepe-kr"], "kana": ["pepe-jp"], "exact": ["pks"], "dong": ["dong"],
                                   "mark": []}, listed["typed"]


def test_a_holding_and_a_star_are_kept_for_the_visit_when_the_browser_refuses_to_save_them():
    """16 December 2026: where the browser refuses the page its storage (cookies off, or full), Save emptied the holding
    form at once with no word (an edit went back to the old figure) and the Watchlist's total left the holding out;
    a star lit and went dark again at the next redraw. What was last saved is held for the visit instead, and once the
    browser takes a write again, storage is read as before."""
    got = _run("""
const store = {}; let refuse = true;
globalThis.localStorage = { getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => { if (refuse) throw new Error("QuotaExceededError"); store[k] = String(v); } };
const out = {};
cxSetHolding("eth", 2, 1500);
out.held = cxHoldings();
out.starred = cxToggleWatch("eth");
out.watch = [...cxWatch()];
cxSetHolding("sol", 10, null);
out.both = Object.keys(cxHoldings()).sort();
refuse = false;
cxSetHolding("btc", 0.1, 60000);
out.saved = JSON.parse(store.qb_cx_holdings);
out.after = Object.keys(cxHoldings()).sort();
console.log(JSON.stringify(out));""")
    if not got:
        return
    assert got["held"] == {"eth": {"amt": 2, "cost": 1500}}, got
    assert got["starred"] is True and got["watch"] == ["eth"], got
    assert got["both"] == ["eth", "sol"], got
    assert sorted(got["saved"]) == ["btc", "eth", "sol"] and got["after"] == ["btc", "eth", "sol"], got


def test_a_file_written_before_a_new_part_says_it_comes_with_the_next_run():
    """16 December 2026: after a deploy that adds a part to the coins' files, a file written before it has no board and
    no index of the coin's own yet, and Bitcoin's page said its indicator board "waits for 30 days" of candles it has
    had for years. A file that already holds the days says the part comes with the site's next run; a young coin
    still says what it waits for."""
    rows = lambda n: [[(20000 + k) * DAY, 1.0, 1.0, 1.0, 1.0, 1.0] for k in range(n)]
    got = _run(f"""
const c = {{ id: "bitcoin", sym: "BTC", name: "Bitcoin", kind: "coin", chart: true, mood: null }};
process.stdout.write(JSON.stringify({{
  techOld: cxTechHTML({{ daily: {json.dumps(rows(400))} }}, c), techYoung: cxTechHTML({{ daily: {json.dumps(rows(12))} }}, c),
  moodOld: cxCoinMoodHTML({{ daily: {json.dumps(rows(400))} }}, c, {{}}), moodYoung: cxCoinMoodHTML({{ daily: {json.dumps(rows(60))} }}, c, {{}}),
}}));""")
    if not got:
        return
    assert "next run" in got["techOld"] and "waits for 30 days" not in got["techOld"], got["techOld"]
    assert "waits for 30 days" in got["techYoung"], got["techYoung"]
    assert "next run" in got["moodOld"] and "five months" not in got["moodOld"], got["moodOld"]
    assert "about five months" in got["moodYoung"], got["moodYoung"]
    for html in got.values():
        _clean(html, "waiting")
    more = _run("""
const today = Math.floor(Date.now() / 86400000) * 86400;
const upTo = (n) => [...Array(n)].map((_, k) => [today - (n - 1 - k) * 86400, 1, 1, 1, 1, 1]);
const c = { id: "young", sym: "YNG", name: "Young", kind: "coin", chart: true, mood: null };
const far = { id: "far", sym: "FAR", name: "Far", kind: "coin", chart: true, offList: true };
process.stdout.write(JSON.stringify({
  thirtyRows: cxTechHTML({ daily: upTo(30) }, c),           // 29 days over, today's still being made
  thirtyOne: cxTechHTML({ daily: upTo(31) }, c),
  // 30 days over by the clock, but the candles were last fetched before midnight (a coin drawn from CoinGecko is
  // fetched twice a day): the board reads 29 of them until the next fetch, so it is not a run away.
  fetchedBefore: cxTechHTML({ daily: upTo(31), fetched: today - 1200 }, c),
  fetchedAfter: cxTechHTML({ daily: upTo(31), fetched: today + 60 }, c),
  offList: cxCoinMoodHTML({ daily: upTo(366) }, far, { coins: [1, 2, 3] }),
}));""")
    if more:
        assert "waits for 30 days" in more["thirtyRows"], more["thirtyRows"]
        assert "next run" in more["thirtyOne"], more["thirtyOne"]
        assert "waits for 30 days" in more["fetchedBefore"], more["fetchedBefore"]
        assert "next run" in more["fetchedAfter"], more["fetchedAfter"]
        assert "next run" not in more["offList"] and "looked up past them" in more["offList"], more["offList"]
        # Dollar coins and wrapped copies on the list get no index of their own: no count that takes them in.
        assert "3 coins" not in more["offList"] and "not dollar coins or wrapped copies" in more["offList"]


def test_the_ranges_are_described_as_what_they_are():
    """16 December 2026: the outlook's ranges come from one shape of every past day's move, across every coin and any
    setup, sized by the coin's own recent swings (engine/cryptooutlook keeps no shape per setup), so a coin at a 41%
    week chance gets the same band, centred the same way, as one at 59%. The page said they were where past days set
    up like today ended, and called the dashed line the middle. Nowhere on the page is a range said to be the setup's
    own, and the middle is the typical move, not a lean."""
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    one_shape = "self.hist = {h: {} for h in RANGED}              # h -> year -> [bin counts]"
    assert one_shape in (ROOT / "engine" / "cryptooutlook.py").read_text(encoding="utf-8"), \
        "the ranges became the setup's own: say so on the page, and change this test"
    for said in ("half the past days set up like today ended", "the ranges are where those moves landed",
                 "Half of the past days like today ended", "the dashed line is the middle"):
        assert said not in js, said
    flat = re.sub(r"\s+", " ", js)                     # the page's own line breaks fall inside sentences
    assert flat.count("all past days’ moves") >= 4 and flat.count("not a lean") >= 2

if __name__ == "__main__":
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for name, fn in fns:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                             # noqa: BLE001
            failed += 1
            import traceback
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    if failed:
        print(f"\n{failed} failed")
        raise SystemExit(1)
    print(f"\n{len(fns)} tests passed.")
