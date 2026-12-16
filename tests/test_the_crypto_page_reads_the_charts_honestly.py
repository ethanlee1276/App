"""The crypto page (crypto_build.py, engine/cryptoread.py, engine/sources/coins.py): the owner, 15 December 2026 —
"something kind of like how Coinbase looks ... the top coins ... cap space ... crypto news ... indicators and shit on
the charts automatically there, so users can go look and have a general idea of where a coin might be heading".

What is held here, offline, with the feeds' answers as fixtures:
  * the indicators are the textbook ones, and the page's JavaScript draws the same numbers the read uses;
  * the read says which way and why, and gives no read where there is nothing to read (a dollar coin, a wrapped
    coin, three weeks of history);
  * the read's record is measured against the best fixed guess, and on coins that drift nowhere it does not claim
    to beat it;
  * a coin id from a feed can never name a file outside the coin folder, and a logo is only ever CoinGecko's own;
  * the read is members' (the public file carries none of it), the list, the charts, the news and the record free;
  * one build with every source answering writes the board and each coin's chart file.
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptomood as MD                   # noqa: E402
from engine import cryptoread as R                    # noqa: E402
from engine import gate                               # noqa: E402
from engine.sources import coins as C                 # noqa: E402
from engine.sources import cryptonews as N            # noqa: E402

DAY = 86400
T0 = 1_700_006_400 - 1_700_006_400 % DAY


def _walk(n, start=100.0, drift=0.0, vol=0.03, seed=1, t0=T0):
    rnd = random.Random(seed)
    rows, p = [], start
    for i in range(n):
        o = p
        p = p * math.exp(drift + rnd.gauss(0, vol))
        rows.append([t0 + i * DAY, o, max(o, p) * 1.01, min(o, p) * 0.99, p, 1e6])
    return rows


def _grow(n, start=100.0, rate=0.01, t0=T0):
    """A coin compounding `rate` a day: every trend indicator agrees with it."""
    rows, p = [], start
    for i in range(n):
        o = p
        p = p * (1 + rate)
        rows.append([t0 + i * DAY, o, max(o, p) * 1.002, min(o, p) * 0.998, p, 1e6])
    return rows


def _line(n, start=100.0, step=1.0, t0=T0):
    rows = []
    for i in range(n):
        c = start + step * i
        o = c - step / 2
        rows.append([t0 + i * DAY, o, max(o, c) + 1, min(o, c) - 1, c, 1e6])
    return rows


# --- indicators ----------------------------------------------------------------------------------------------------
def test_the_indicators_are_the_textbook_ones():
    xs = [float(x) for x in range(1, 31)]
    s = R.sma(xs, 5)
    assert s[:4] == [None] * 4 and s[4] == 3.0 and s[-1] == 28.0
    e = R.ema(xs, 10)
    assert e[8] is None and e[9] == 5.5                      # seeded with the simple average of the first ten
    assert abs(e[10] - (5.5 + (11 - 5.5) * 2 / 11)) < 1e-12
    up = R.rsi(xs, 14)
    assert up[13] is None and up[14] == 100.0 and up[-1] == 100.0   # nothing but gains
    flat = R.rsi([5.0] * 30, 14)
    assert flat[-1] == 50.0
    down = R.rsi(list(reversed(xs)), 14)
    assert down[-1] == 0.0
    line, sig, hist = R.macd([float(x) for x in range(1, 61)])
    assert line[24] is None and line[25] is not None and sig[32] is None and sig[33] is not None
    assert all(abs(h - (a - b)) < 1e-12 for a, b, h in zip(line, sig, hist) if h is not None)
    mid, upper, lower = R.bollinger([10.0] * 25)
    assert mid[-1] == 10.0 and upper[-1] == 10.0 and lower[-1] == 10.0   # no spread, no band
    a = R.atr([11.0] * 20, [9.0] * 20, [10.0] * 20)
    assert a[13] is None and a[14] == 2.0 and a[-1] == 2.0


def test_the_page_draws_the_same_numbers_the_read_uses():
    """web/js/crypto.js computes the chart's indicators in the browser; run under node on the same candles, every
    series agrees with engine/cryptoread to nine significant figures."""
    node = shutil.which("node")
    if not node:
        print("  (node not installed here — the cross-check runs where it is)")
        return
    rows = _walk(320, seed=11, drift=0.001)
    closes = [r[4] for r in rows]
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    harness = js + "\n;const C = " + json.dumps(closes) + ";\n" + \
        "const H = " + json.dumps([r[2] for r in rows]) + ", L = " + json.dumps([r[3] for r in rows]) + ";\n" + \
        "const m = cxMacd(C);\nconst b = cxBollinger(C);\n" + \
        "process.stdout.write(JSON.stringify({sma20: cxSma(C, 20), sma200: cxSma(C, 200), ema12: cxEma(C, 12), " + \
        "rsi: cxRsi(C, 14), macd: m.line, signal: m.signal, hist: m.hist, mid: b.mid, up: b.up, lo: b.lo, " + \
        "atr: cxAtr(H, L, C, 14), wma10: cxWma(C, 10), hma9: cxHma(C, 9), hma20: cxHma(C, 20)}));\n"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "h.js"
        p.write_text("const window = undefined, document = undefined;\n" + harness, encoding="utf-8")
        got = json.loads(subprocess.run([node, str(p)], capture_output=True, text=True, check=True).stdout)
    line, sig, hist = R.macd(closes)
    mid, up, lo = R.bollinger(closes)
    from engine import cryptotech as T
    want = {"sma20": R.sma(closes, 20), "sma200": R.sma(closes, 200), "ema12": R.ema(closes, 12),
            "rsi": R.rsi(closes, 14), "macd": line, "signal": sig, "hist": hist, "mid": mid, "up": up, "lo": lo,
            "atr": R.atr([r[2] for r in rows], [r[3] for r in rows], closes, 14),
            # The chart's Hull line is the indicator board's (engine/cryptotech), step for step.
            "wma10": T.wma(closes, 10), "hma9": T.hma(closes, 9), "hma20": T.hma(closes, 20)}
    for k, series in want.items():
        assert len(got[k]) == len(series), k
        for i, (a, b) in enumerate(zip(series, got[k])):
            if a is None:
                assert b is None, (k, i, b)
            else:
                assert b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(a)), (k, i, a, b)


# --- the read ------------------------------------------------------------------------------------------------------
def test_the_read_says_which_way_and_why():
    up = R.read(_grow(260))
    assert up["lean"] == "up" and up["label"] == "Trending up" and up["agree"] == 6 and up["of"] == 6, up
    assert all(r["up"] for r in up["reasons"]) and len(up["reasons"]) == 6
    # The screener's facts ride with the read: RSI, and how long the price and the 50-day have held their side of
    # the 200-day (1 = crossed today).
    assert up["rsi"] > 70 and up["above_200"] is True and up["golden"] is True
    assert up["days_200"] >= 1 and up["days_cross"] >= 1
    assert any("200-day average" in r["text"] for r in up["reasons"])
    last = _grow(260)[-1][4]
    assert up["band7"][0] <= up["band7"][1] and abs(up["band7"][0] / last - 1) < 1e-3   # a smooth climb: no spread
    assert up["levels"]["high_30"] >= up["levels"]["low_30"]
    wobbly = R.read(_walk(260, seed=3, drift=0.004))
    assert wobbly["band7"][0] < _walk(260, seed=3, drift=0.004)[-1][4] < wobbly["band7"][1]
    down = R.read(_grow(260, start=400.0, rate=-0.01))
    assert down["lean"] == "down" and down["label"] == "Trending down"
    assert down["caution"].startswith("RSI is oversold")
    # Nothing to read: three weeks of history, a dollar coin, a wrapped one.
    assert R.read(_line(30)) is None
    assert R.read(_line(260), kind="stable") is None and R.read(_line(260), kind="wrapped") is None
    short = R.read(_line(120))
    assert short and short["short_history"] and short["of"] == 4      # no 200-day vote without 200 days


def test_a_dollar_coin_and_a_wrapped_coin_are_known_by_what_they_do():
    pegged = [[T0 + i * DAY, None, None, None, 1.0 + (0.001 if i % 2 else -0.001), 1e9] for i in range(60)]
    assert R.kind_of("XYZUSD", "Some Dollar", 1.0, {}, pegged) == "stable"
    assert R.kind_of("USDT", "Tether", 1.0) == "stable"
    assert R.kind_of("WBTC", "Wrapped Bitcoin", 70000.0, {"BTC": 70100.0}) == "wrapped"
    assert R.kind_of("CBBTC", "Coinbase cbBTC", 70000.0, {"BTC": 70100.0}) == "wrapped"
    assert R.kind_of("WSTETH", "wstETH", 4200.0, {"ETH": 3500.0}) == "wrapped"
    assert R.kind_of("BTC", "Bitcoin", 70100.0, {"BTC": 70100.0}) == "coin"
    assert R.kind_of("SOLV", "Solv", 0.05, {"SOL": 180.0}) == "coin"     # a ticker ending in SOL, nothing like it
    assert R.wraps("WSTETH") == "ETH" and R.wraps("BTC") is None


def test_the_record_does_not_claim_what_the_history_does_not_show():
    # Coins that drift nowhere and move together: the read cannot beat the best fixed guess.
    verdicts = []
    for seed in range(6):
        rnd = random.Random(seed)
        common = [rnd.gauss(0, 0.03) for _ in range(700)]
        by = {}
        for k in range(30):
            rows, p = [], 100.0
            for i in range(700):
                o = p
                p *= math.exp(0.6 * common[i] + rnd.gauss(0, 0.03))
                rows.append([T0 + i * DAY, o, max(o, p), min(o, p), p, 1.0])
            by[k] = R.samples(rows)
        rec = R.record(by)
        verdicts.append(rec["verdict"])
        assert rec["calls"] > 1000 and rec["weeks"] >= 80 and rec["fixed_guess"] in ("up", "down")
        assert 0.55 <= rec["band_held"] <= 0.80        # the one-deviation band holds about two weeks in three
    assert verdicts.count("beats_fixed_guess") == 0, verdicts
    # Coins that keep going the way they were going: it does.
    by = {k: R.samples(_walk(700, drift=0.004 if k % 2 else -0.004, vol=0.02, seed=k)) for k in range(20)}
    rec = R.record(by)
    assert rec["verdict"] == "beats_fixed_guess" and rec["hit_rate"] > rec["fixed_rate"], rec
    # Samples sit on the same calendar days for every coin, a week apart, so no two overlap.
    days = [s[0] for s in R.samples(_walk(400))]
    assert all(b - a == 7 for a, b in zip(days, days[1:])) and all(d % 7 == 0 for d in days)
    assert R.record({}) == {"calls": 0}


# --- the feeds -----------------------------------------------------------------------------------------------------
def _cg_row(cid, sym, name, price, rank, **kw):
    row = {"id": cid, "symbol": sym, "name": name, "current_price": price, "market_cap_rank": rank,
           "market_cap": price * 1e6, "total_volume": price * 1e5, "fully_diluted_valuation": price * 2e6,
           "image": f"https://coin-images.coingecko.com/coins/images/{rank}/large/{cid}.png?1696501400",
           "high_24h": price * 1.02, "low_24h": price * 0.98, "circulating_supply": 1e6, "total_supply": 2e6,
           "max_supply": None, "ath": price * 1.5, "ath_change_percentage": -33.3,
           "ath_date": "2025-10-06T18:57:42.558Z", "atl": price / 100, "atl_change_percentage": 9900.0,
           "atl_date": "2015-10-20T00:00:00.000Z", "last_updated": "2026-12-15T15:00:00.000Z",
           "price_change_percentage_24h": 1.5, "price_change_percentage_1h_in_currency": 0.1,
           "price_change_percentage_24h_in_currency": 1.5, "price_change_percentage_7d_in_currency": -2.0,
           "price_change_percentage_30d_in_currency": 5.0, "price_change_percentage_1y_in_currency": 50.0,
           "sparkline_in_7d": {"price": [price * (1 + 0.001 * i) for i in range(168)]}}
    row.update(kw)
    return row


def test_a_feed_can_never_name_a_file_or_a_logo_of_its_own():
    rows = C.parse_markets([
        _cg_row("bitcoin", "btc", "Bitcoin", 70000.0, 1),
        _cg_row("../../etc/passwd", "x", "Evil", 1.0, 2),
        _cg_row("Ethereum", "eth", "Upper Case Id", 1.0, 3),
        _cg_row("ok-coin", "ok", "<img src=x onerror=alert(1)>" * 5, 2.0, 4, image="https://evil.example/x.png"),
        dict(_cg_row("no-price", "np", "No Price", 1.0, 5), current_price=None),
        {"id": "no-rank", "current_price": 1.0},
        "not a row",
    ])
    assert [r["id"] for r in rows] == ["bitcoin", "ok-coin"]
    btc, ok = rows
    assert btc["sym"] == "BTC" and btc["img"].startswith("https://coin-images.coingecko.com/")
    assert btc["chg_7d"] == -2.0 and btc["ath_at"] == 1759777062 and len(btc["spark"]) == 168
    assert ok["img"] is None and len(ok["name"]) <= 60                 # escaped where drawn; trimmed here
    assert C.parse_markets({"error": "rate limited"}) == []
    assert all(not C.ID_RE.fullmatch(bad) for bad in ("..", "../x", "a/b", "A", "", "x" * 81, "a.json"))


def test_a_coin_drawn_from_coingecko_lines_up_with_bitcoin_drawn_from_coinbase():
    """16 December 2026: CoinGecko's point at midnight (the close of the day just ended) was filed under the day that
    starts there, so a coin drawn from CoinGecko ran a day behind Bitcoin, which is drawn from Coinbase: its
    correlation and beta with Bitcoin paired each day's move with the next day's. A coin whose price is Bitcoin's,
    read at the same moments, must come out tied to it all the way (correlation 1, beta 1)."""
    import random
    from engine import cryptorisk as K
    rnd = random.Random(7)
    n = 130
    price = [30000.0]
    for _ in range(n):
        price.append(price[-1] * math.exp(rnd.gauss(0.0, 0.03)))
    # Coinbase: the candle that opens at midnight k closes at midnight k + 1, at price[k + 1].
    btc = [[T0 + k * DAY, price[k], max(price[k], price[k + 1]), min(price[k], price[k + 1]), price[k + 1], 1.0]
           for k in range(n)]
    # CoinGecko: the price at each midnight, then "now", an hour into the day still being made.
    cg = {"prices": [[(T0 + k * DAY) * 1000, price[k]] for k in range(n + 1)] + [[(T0 + n * DAY + 3600) * 1000, price[n]]]}
    coin = C.parse_cg_daily(cg)
    assert {r[0]: r[4] for r in coin}[T0 + 5 * DAY] == {r[0]: r[4] for r in btc}[T0 + 5 * DAY]   # the same close
    got = K.versus(coin, btc)
    assert got and got["corr"] == 1.0 and got["beta"] == 1.0, got

def test_each_feed_reads_its_own_answer():
    cb = C.parse_cb_candles([[T0 + DAY, 9.0, 11.0, 10.0, 10.5, 100.0], [T0, 8.0, 10.0, 9.0, 9.5, 90.0],
                             [T0 + 2 * DAY, 9.0, 8.0, 10.0, 10.5, 1.0],           # high under low: dropped
                             [T0 + 3 * DAY + 5, 10.0, 12.0, 11.0, 11.5, -3.0],    # off-midnight, bad volume
                             ["x"], None])
    assert [r[0] for r in cb] == [T0, T0 + DAY, T0 + 3 * DAY] and cb[0] == [T0, 9.0, 10.0, 8.0, 9.5, 90.0]
    assert cb[2][5] is None
    cg = C.parse_cg_daily({"prices": [[T0 * 1000, 5.0], [(T0 + DAY) * 1000, 6.0], [(T0 + DAY + 3600) * 1000, 6.5]],
                           "total_volumes": [[T0 * 1000, 10.0], [(T0 + DAY) * 1000, 11.0]]})
    # A point at midnight closes the day before (its own close kept, never overwritten by "now"); "now" is today's.
    assert cg == [[T0 - DAY, None, None, None, 5.0, 10.0], [T0, None, None, None, 6.0, 11.0],
                  [T0 + DAY, None, None, None, 6.5, None]]
    g = C.parse_global({"data": {"total_market_cap": {"usd": 3.1e12}, "total_volume": {"usd": 1.2e11},
                                 "market_cap_percentage": {"btc": 57.1, "eth": 11.9},
                                 "market_cap_change_percentage_24h_usd": -1.2, "active_cryptocurrencies": 17000,
                                 "markets": 1300, "updated_at": 1765800000}})
    assert g["mcap"] == 3.1e12 and g["btc_dom"] == 57.1 and g["mcap_chg_24h"] == -1.2
    assert C.parse_global({"status": {"error_code": 429}}) == {}
    tr = C.parse_trending({"coins": [{"item": {"id": "moo-deng", "symbol": "moodeng", "name": "Moo Deng",
                                               "market_cap_rank": 293, "small": "https://evil.example/a.png",
                                               "data": {"price": 0.19, "price_change_percentage_24h": {"usd": 4.3}}}},
                                     {"item": {"id": "../x", "name": "bad"}}]})
    assert tr == [{"id": "moo-deng", "sym": "MOODENG", "name": "Moo Deng", "rank": 293, "price": 0.19,
                   "chg_24h": 4.3, "img": None}]
    prods = C.parse_cb_products([
        {"id": "BTC-USD", "base_currency": "BTC", "quote_currency": "USD", "status": "online", "trading_disabled": False},
        {"id": "BTC-EUR", "base_currency": "BTC", "quote_currency": "EUR", "status": "online"},
        {"id": "OLD-USD", "base_currency": "OLD", "quote_currency": "USD", "status": "delisted"},
        {"id": "HALT-USD", "base_currency": "HALT", "quote_currency": "USD", "status": "online",
         "trading_disabled": True}])
    assert prods == {"BTC": "BTC-USD"}
    known = {("BTC", "bitcoin"): {"id": "bitcoin", "img": None}}
    pp = C.parse_paprika([{"id": "btc-bitcoin", "name": "Bitcoin", "symbol": "BTC", "rank": 1,
                           "quotes": {"USD": {"price": 70000.0, "percent_change_24h": 1.0, "market_cap": 1.4e12}}},
                          {"id": "zzz-unknown", "name": "Unknown", "symbol": "ZZZ", "rank": 2,
                           "quotes": {"USD": {"price": 1.0}}}], known=known)
    assert [r["id"] for r in pp] == ["bitcoin"] and pp[0]["chg_24h"] == 1.0 and pp[0]["spark"] == []
    fng = C.parse_fng({"data": [{"value": "72", "value_classification": "Greed", "timestamp": "1765756800"},
                                {"value": "140", "timestamp": "1"}, {"value": "40", "value_classification": "Fear",
                                                                     "timestamp": "1765670400"}]})
    assert [f["value"] for f in fng] == [40, 72] and fng[-1]["label"] == "Greed"


def test_the_headlines_are_news_and_name_their_coins():
    assert not N.is_crypto_news("This Presale Could Be the Next 100x Crypto")
    assert not N.is_crypto_news("Press Release: Token Launches on Mainnet")
    assert N.is_crypto_news("Bitcoin Falls Below $90K as ETF Outflows Mount")
    heads = [{"title": "Bitcoin Falls Below $90K as ETF Outflows Mount"},
             {"title": "Ether and Solana slide; XRP holds"},
             {"title": "Near-term outlook for markets"},
             {"title": "$DOGE whales move 1B coins"}]
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"},
             {"id": "solana", "sym": "SOL", "name": "Solana"}, {"id": "ripple", "sym": "XRP", "name": "XRP"},
             {"id": "near", "sym": "NEAR", "name": "NEAR Protocol"}, {"id": "dogecoin", "sym": "DOGE",
                                                                       "name": "Dogecoin"}]
    N.tag_coins(heads, coins)
    assert heads[0]["coins"] == ["bitcoin"]
    assert heads[1]["coins"] == ["ethereum", "solana", "ripple"]
    assert heads[2]["coins"] == []                     # "Near-term" is not NEAR Protocol
    assert heads[3]["coins"] == ["dogecoin"]


# --- the build and the gate ----------------------------------------------------------------------------------------
def _cb_answer(rows):
    """Engine rows → Coinbase's own shape: [time, low, high, open, close, volume], newest first."""
    return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(rows)]


def test_one_build_writes_the_board_and_each_coin_and_keeps_the_read_for_members():
    import crypto_build as B
    now = T0 + 400 * DAY + 3600 * 15
    days = 400
    hist = {"BTC-USD": _line(days + 1, start=30000.0, step=100.0),
            "ETH-USD": _line(days + 1, start=4000.0, step=-5.0),
            "USDT-USD": [[T0 + i * DAY, 1.0, 1.001, 0.999, 1.0, 1e9] for i in range(days + 1)],
            "FAKE-USD": _line(days + 1, start=5.0, step=0.0)}          # Coinbase's FAKE is another coin
    calls = []

    def fetch_cb(product, start=None, end=None):
        calls.append((product, start))
        rows = hist[product]
        if start is not None:
            rows = [r for r in rows if start <= r[0] <= end]
        else:
            rows = rows[-300:]
        return _cb_answer(rows)

    def fetch_cg(cid):
        assert cid in ("binancecoin", "fake-token")
        return {"prices": [[(T0 + i * DAY) * 1000, 600.0 + i] for i in range(days + 1)],
                "total_volumes": [[(T0 + i * DAY) * 1000, 1e9] for i in range(days + 1)]}

    btc_price, eth_price = hist["BTC-USD"][-1][4], hist["ETH-USD"][-1][4]
    coins = C.parse_markets([_cg_row("bitcoin", "btc", "Bitcoin", btc_price, 1),
                             _cg_row("ethereum", "eth", "Ethereum", eth_price, 2),
                             _cg_row("tether", "usdt", "Tether", 1.0, 3),
                             _cg_row("binancecoin", "bnb", "BNB", 1000.0, 4),
                             _cg_row("fake-token", "fake", "Fake Token", 50.0, 5)])
    side = {"global": {"mcap": 3e12}, "trending": [], "fng": [{"t": now, "value": 60, "label": "Greed"}],
            "news": [{"title": "Bitcoin climbs", "link": "https://x.example/a", "source": "CoinDesk", "epoch": 1}]}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        saved = (B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH)
        B.STATE_DIR, B.DAILY_DIR = d / "state", d / "state" / "daily"
        B.STATE_PATH, B.RECORD_PATH = B.STATE_DIR / "state.json", B.STATE_DIR / "record.json"
        state = {"products": {"BTC": "BTC-USD", "ETH": "ETH-USD", "USDT": "USDT-USD", "FAKE": "FAKE-USD"},
                 "products_at": now}
        B.STATE_DIR.mkdir(parents=True)
        B.STATE_PATH.write_text(json.dumps(state))
        was = os.environ.get("QB_PAYWALL")
        os.environ["QB_PAYWALL"] = "1"                   # as on the box
        try:
            board = None
            for k in range(6):                     # budgets spread the first fill over a few runs
                board = B.build(now=now + k * 3700, list_rows=coins, side=side, fetch_cb=fetch_cb, fetch_cg=fetch_cg)
                out = d / "web" / "data" / "crypto.json"
                B.write_files(board, out)
            public = json.loads(out.read_text())
            full = json.loads((d / "data" / "built" / "crypto.json").read_text())
            members = json.loads((d / "data" / "built" / "cryptoreads.json").read_text())
            sealed = json.loads((out.parent / "cryptoreads.json").read_text())
            files = sorted(p.name for p in (out.parent / "crypto").glob("*.json"))
            btc_file = json.loads((out.parent / "crypto" / "bitcoin.json").read_text())
            st = json.loads(B.STATE_PATH.read_text())
        finally:
            B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH = saved
            if was is None:
                os.environ.pop("QB_PAYWALL", None)
            else:
                os.environ["QB_PAYWALL"] = was
    kinds = {c["id"]: c["kind"] for c in public["coins"]}
    assert kinds == {"bitcoin": "coin", "ethereum": "coin", "tether": "stable", "binancecoin": "coin",
                     "fake-token": "coin"}, kinds
    # The members' copy reads every coin with a direction; the public copy reads none and says how many it holds.
    # In the list's own file the read is cut to what the screener sorts on; the whole of it — the reasons, the
    # calls on the chart, the outlook and the day's report — is in cryptoreads.json, paid whole.
    assert set(full["reads"]) == {"bitcoin", "ethereum", "binancecoin", "fake-token"}, sorted(full["reads"])
    assert full["reads"]["bitcoin"]["lean"] == "up" and full["reads"]["ethereum"]["lean"] == "down"
    assert "reasons" not in full["reads"]["bitcoin"] and "history" not in full["reads"]["bitcoin"]
    assert set(full["reads"]["bitcoin"]["o"]) == {"1", "7", "30"}          # 400 days: no year ahead to count
    deep_read = members["reads"]["bitcoin"]
    hist = deep_read["history"]
    assert hist["n"] >= 30 and 0 <= hist["right"] <= hist["n"] and len(hist["calls"]) == B.CALLS_SHOWN
    assert all(c[0] % (7 * DAY) == 0 and c[1] in ("up", "down") for c in hist["calls"])
    assert deep_read["reasons"] and set(deep_read["outlook"]["h"]) == {"1", "7", "30"}
    assert deep_read["report"]["headline"].startswith("Bitcoin: ") and len(deep_read["report"]["horizons"]) == 3
    assert "tether" not in members["reads"]                   # a dollar coin gets no read and no report
    assert sealed.get("locked", {}).get("whole_board") and "reads" not in sealed
    assert public["reads"] == {} and public["locked"]["reads"] == 4 and public["locked_reason"] == "subscription"
    assert gate.leaks(public, "crypto.json") == [] and gate.unsealed(d / "web" / "data") == []
    # Free: the market around the coins, the outlook's two records, each coin's indicator board label.
    assert public["market"]["fng"]["value"] == 60 and public["market"]["btc_up"] is True
    # One calendar year of setups (the fixture's days 200-400 fall in 2024): no year before it to test it on, so
    # the walk-forward record is empty rather than scored on the days it was built from.
    assert public["outlook_record"]["coins"] == 4 and public["outlook_record"]["by_h"] == {}
    assert public["live_record"]["logged"] == 4
    assert {c["id"]: c["tech"] for c in public["coins"]}["bitcoin"] in ("Bullish", "Strongly bullish")
    assert {c["id"]: c["tech"] for c in public["coins"]}["tether"] is None
    # A coin's own file: every week of its history, the indicator board and the long view; no read, no outlook.
    assert btc_file["weekly"] and all((w[0] // DAY + 3) % 7 == 0 for w in btc_file["weekly"])
    assert btc_file["tech"]["label"] and btc_file["cycle"]["mayer"] > 0
    assert not {"reasons", "outlook", "report", "lean"} & set(btc_file)
    # Each coin's own Fear & Greed, free like its indicator board: the list carries the day's score and band, the
    # coin's file its parts and last 90 days, and the board what followed each band over every coin's history.
    moods = {c["id"]: (c["mood"], c["mood_b"]) for c in public["coins"]}
    assert moods["tether"] == (None, None) and moods["bitcoin"][1] == MD.band(moods["bitcoin"][0])[0]
    assert btc_file["mood"]["score"] == moods["bitcoin"][0] and len(btc_file["mood"]["hist"]) == MD.HIST_DAYS
    scored = sum(1 for m, _ in moods.values() if m is not None)
    assert public["mood_record"]["coins"] == scored >= 2 and {"7", "30"} <= set(public["mood_record"])
    # Momentum needs ten coins a week: four real coins rank none, and say so with nothing rather than a guess.
    assert public["momentum_record"] is None and all(c["mom3"] is None and c["mom_f"] is None for c in public["coins"])
    # The day's volume against its month, on each coin's list row (the fixture's volume is flat: a usual day).
    assert {c["id"]: c["vol_x"] for c in public["coins"]}["bitcoin"] == 1.0
    # Free: the list, the news, the record. The record is measured, and says against what.
    assert public["read_record"]["calls"] > 0 and public["read_record"]["fixed_guess"] in ("up", "down")
    assert public["news"][0]["coins"] == ["bitcoin"] and public["fng"][0]["value"] == 60
    assert len(public["coins"][0]["spark"]) == 42 and public["coins"][0]["chart"] is True
    # Each coin's chart file: Coinbase's candles where it lists the coin, CoinGecko's closes where it does not, and
    # CoinGecko's for the coin whose Coinbase ticker turned out to be another coin's.
    assert files == ["binancecoin.json", "bitcoin.json", "ethereum.json", "fake-token.json", "tether.json"]
    assert gate.is_free("crypto/bitcoin.json") and not gate.is_free("bitcoin.json")
    assert st["candles"]["fake-token"]["mismatch"] == "FAKE-USD"
    assert st["candles"]["binancecoin"]["source"] == "coingecko" and st["candles"]["fake-token"]["source"] == "coingecko"
    # History behind the first page was asked for once, and only where the first page was full.
    deep = [c for c in calls if c[1] is not None]
    assert deep and {c[0] for c in deep} <= {"BTC-USD", "ETH-USD", "USDT-USD"}


def test_each_coin_carries_its_own_calls_for_the_chart():
    """A coin's read carries its own weekly record — how many calls went its way — and the last half-year of calls
    for the chart to mark: the day, the way it pointed, the week's move and whether it went that way. Mixed weeks
    and flat weeks are not calls."""
    import crypto_build as B
    samples = [(20000, "up", True, 0.05, True), (20007, "down", False, 0.02, True), (20014, "mixed", False, 0.03, None),
               (20021, "down", True, -0.04, False), (20028, "up", False, 0.0, True)]
    got = B.coin_calls(samples)
    assert got["n"] == 3 and got["right"] == 2
    assert got["calls"] == [[20000 * DAY, "up", 5.0, True], [20007 * DAY, "down", 2.0, False],
                            [20021 * DAY, "down", -4.0, True]]
    many = [(20000 + 7 * k, "up", False, 0.01, True) for k in range(40)]
    assert len(B.coin_calls(many)["calls"]) == B.CALLS_SHOWN and B.coin_calls(many)["n"] == 40


def test_a_coin_file_holds_market_data_and_nothing_of_ours():
    import crypto_build as B
    c = C.parse_markets([_cg_row("bitcoin", "btc", "Bitcoin", 70000.0, 1)])[0]
    doc = B.coin_file(c, {"source": "coinbase", "product": "BTC-USD", "rows": _line(800, start=1000.0)}, T0)
    assert set(doc) == {"id", "sym", "name", "source", "product", "ohlc", "daily", "weekly", "spark7", "spark_end",
                        "hourly", "hourly_at", "tech", "cycle", "risk", "mood", "fetched", "updated"}
    assert doc["hourly"] == [] and doc["hourly_at"] is None          # no hourly candles handed in: none shipped
    # When its candles were fetched: the store's own time, never later than the run (a store from before it: the run).
    assert doc["fetched"] == T0
    fetched = B.coin_file(c, {"source": "coinbase", "product": "BTC-USD", "rows": _line(800, start=1000.0),
                              "at": T0 - 600}, T0)["fetched"]
    assert fetched == T0 - 600
    assert doc["source"] == "Coinbase" and doc["ohlc"] and len(doc["daily"]) == B.SHIP_DAYS
    # Every week of the 800 days (the first and last partial), Monday to Sunday, each the week's own high and low.
    weeks = doc["weekly"]
    assert 114 <= len(weeks) <= 116 and all((w[0] // DAY + 3) % 7 == 0 for w in weeks)
    days = _line(800, start=1000.0)
    wk = [r for r in days if weeks[3][0] <= r[0] < weeks[3][0] + 7 * DAY]
    assert len(wk) == 7 and weeks[3][2] == R._round_price(max(r[2] for r in wk))
    assert weeks[3][4] == R._round_price(wk[-1][4]) and weeks[3][1] == R._round_price(wk[0][1])
    assert doc["tech"] is None and doc["cycle"] is None and doc["mood"] is None   # no day's parts: none invented
    gecko = B.coin_file(c, {"source": "coingecko", "rows": [[T0, None, None, None, 5.0, 1.0]] * 40}, T0)
    assert gecko["source"] == "CoinGecko" and gecko["ohlc"] is False


if __name__ == "__main__":
    import inspect
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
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
