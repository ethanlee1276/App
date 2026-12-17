"""The Crypto page opens on the reader's own coins (web/js/crypto.js cxHomeHTML, cxHomeCoins, cxHomeSeries,
cxDrawHome; 16 December 2026).

The owner, with a picture of Coinbase's home screen beside one of this page: the Markets tab should open the way that
app does — what the reader holds, what it is worth, how it moved, and a chart of it — and the charts should be
TradingView's, the kind that drag back through history with the dates along the bottom. What these hold:

  * the balance adds up the holdings typed into this browser and the wallets read from the chain, one line a coin (a
    wallet's Bitcoin and a typed-in Bitcoin are one line; a wallet's USDC is the list's USDC when its contract says so),
    the wallets' other tokens apart (priced by the explorer, never by a symbol), the stablecoins as the cash; a coin off the list or priced at nothing is left out;
  * the line is today's coins at each moment's prices: each coin's last close at or before the moment, carried two
    steps at most, from the first moment every coin has a price; it ends on the list's prices now (the balance over
    it), hourly for 24H and 1W, daily for 1M and 1Y, weekly (Mondays) for All; a coin with no closes leaves the line
    empty rather than draw someone else's holdings, and a dollar coin with none stays a dollar;
  * the top of the Markets tab is drawn first: nothing held, the balance at nothing and the form to add a coin; held,
    the balance, the move, the chart's box, its five spans, the crypto and the cash with their coins (names escaped);
  * the chart is TradingView's Lightweight Charts, with its logo and the notice its licence asks for in the page's foot,
    and a finger drawn up or down it still scrolls the page;
  * in a browser (opt-in: QB_BROWSER_TESTS=1), the chart draws at a phone's width, opens on the span's window, drags
    back through time, follows the crosshair with the balance, and switches span.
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

DAY = 86400
WEDNESDAY = 1797379200            # 16 December 2026, 00:00 UTC
MONDAY = WEDNESDAY - 2 * DAY      # that week's Monday, the weekly candles' key

COINS = [
    {"id": "bitcoin", "name": "Bitcoin", "sym": "BTC", "price": 40000.0, "chg_24h": -5.0, "kind": "coin", "rank": 1},
    {"id": "ethereum", "name": "Ethereum", "sym": "ETH", "price": 2000.0, "chg_24h": 10.0, "kind": "coin", "rank": 2},
    {"id": "usd-coin", "name": "USDC", "sym": "USDC", "price": 1.0, "chg_24h": 0.0, "kind": "stable", "rank": 3},
    {"id": "evil", "name": "Evil <script>alert(1)</script>", "sym": "E<i>", "price": 2.0, "chg_24h": None,
     "kind": "coin", "rank": 4},
    {"id": "zero", "name": "Zero", "sym": "ZZZ", "price": 0, "chg_24h": 1.0, "kind": "coin", "rank": 5},
    {"id": "wbtc", "name": "Wrapped Bitcoin", "sym": "WBTC", "price": 40000.0, "chg_24h": -5.0, "kind": "wrapped",
     "rank": 6},
]
HELD = {"bitcoin": {"amt": 0.1, "cost": 30000}, "usd-coin": {"amt": 50, "cost": None}, "evil": {"amt": 10},
        "gone": {"amt": 3, "cost": 1}, "zero": {"amt": 5}}
# A Bitcoin wallet and an Ethereum-style one: each chain's own coin; USDC on Base, known by its contract; a token the
# explorer prices (Chainlink); a token borrowing USDC's name and symbol that the explorer also prices, on a contract
# that is not USDC's; and a spam token nobody prices (borrowing a real name to look like money).
BTC_WALLET = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
EVM_WALLET = "0x" + "ab" * 20
READS = {
    BTC_WALLET: {"assets": [{"sym": "BTC", "name": "Bitcoin", "amount": 0.05, "native": True, "net": "bitcoin",
                             "usd": 39000}]},
    EVM_WALLET: {"assets": [{"sym": "ETH", "name": "Ether", "amount": 1, "native": True, "net": "ethereum", "usd": 1990},
                            {"sym": "USDC", "name": "USD Coin", "amount": 10, "native": False, "net": "base",
                             "contract": "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913", "usd": 1.0},
                            {"sym": "LINK", "name": "ChainLink Token", "amount": 0.5, "native": False,
                             "net": "ethereum", "contract": "0x514910771af9ca656af840dff83e8264ecf986ca", "usd": 20.0},
                            {"sym": "USDC", "name": "USD Coin", "amount": 1000, "native": False, "net": "base",
                             "contract": "0x" + "cd" * 20, "usd": 1.0},
                            {"sym": "USDC", "name": "Claim at scam.example", "amount": 1e9, "native": False,
                             "net": "base", "contract": "0xbad"}]},
}
STORE = r"""const mem = {};
Object.defineProperty(globalThis, "localStorage", { configurable: true, writable: true,
  value: { getItem: (k) => (k in mem ? mem[k] : null), setItem: (k, v) => { mem[k] = String(v); } } });
"""


def _node():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return False
    return True


def _daily(first_day, closes):
    return [[first_day + k * DAY, c, c, c, c, 1.0] for k, c in enumerate(closes)]


def test_the_coins_add_up_from_this_browser_and_the_wallets_once_a_coin():
    if not _node():
        return
    got = _cx._run(f"""const p = cxHomeCoins({json.dumps(HELD)}, {json.dumps(list(READS.values()))}, {json.dumps(COINS)});
const none = cxHomeCoins({{}}, [], {json.dumps(COINS)});
process.stdout.write(JSON.stringify({{ p, none }}));""")
    p = got["p"]
    # Bitcoin: 0.1 typed in and 0.05 in the wallet, one line; Ethereum from the wallet; USDC the cash, 50 typed in and
    # 10 on Base (its contract is USDC's); the evil coin at its price with no day's move; "gone" (off the list) and
    # "zero" (priced at nothing) left out.
    assert [ln["id"] for ln in p["lines"]] == ["bitcoin", "ethereum", "usd-coin", "evil"], p["lines"]
    btc, eth, usdc, evil = p["lines"]
    assert abs(btc["amt"] - 0.15) < 1e-12 and abs(btc["value"] - 6000) < 1e-6
    assert abs(btc["day"] - (6000 - 6000 / 0.95)) < 1e-6
    assert abs(eth["value"] - 2000) < 1e-9 and abs(eth["day"] - (2000 - 2000 / 1.1)) < 1e-6
    assert usdc["cash"] is True and btc["cash"] is False and abs(usdc["value"] - 60) < 1e-9 and usdc["day"] == 0
    assert evil["day"] is None and evil["chg"] is None and abs(evil["value"] - 20) < 1e-9
    # How much of each the wallets hold (typed amounts are added to it, and the card says so).
    assert [ln["wal"] for ln in p["lines"]] == [0.05, 1, 10, 0]
    # The tokens the explorer prices: in the total, apart, and not the cash, even the one called USDC on a contract
    # that is not USDC's ($10 of Chainlink, $1,000 of it); the spam token nobody prices: nowhere.
    assert abs(p["other"] - 1010) < 1e-9 and p["otherN"] == 2
    assert abs(p["listed"] - 8080) < 1e-6 and abs(p["total"] - 9090) < 1e-6
    assert abs(p["cash"] - 60) < 1e-9 and abs(p["crypto"] - 9030) < 1e-6
    day = (6000 - 6000 / 0.95) + (2000 - 2000 / 1.1)
    assert abs(p["day"] - day) < 1e-6 and abs(p["dayPct"] - day / (9090 - day) * 100) < 1e-9
    n = got["none"]
    assert n["lines"] == [] and n["total"] == 0 and n["dayPct"] is None and n["other"] == 0

def test_a_wallets_dollar_coins_are_the_lists_by_their_contracts_and_count_as_cash():
    # Found by the review of 16 December: every token in a wallet but the chain's own coin was "a token the list does
    # not carry", so a member's USDC and USDT counted as Crypto and the card said "No stablecoins held". A token is the
    # list's coin when its network and contract (or mint) say so, never its symbol; only addresses checked against a
    # second source are named.
    if not _node():
        return
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    table = js[js.index("const CX_WALLET_TOKENS = {"):]
    table = table[:table.index("};")]
    pairs = re.findall(r'"([a-z]+):([0-9A-Za-z]+)": "([a-z-]+)"', table)
    assert len(pairs) == 14 and {c for _, _, c in pairs} == {"usd-coin", "tether", "dai"}, pairs
    # Solana's mints are the ones the server names (engine/cryptowallet.py SOL_MINTS), with the same coin.
    from engine import cryptowallet
    sym = {"usd-coin": "USDC", "tether": "USDT"}
    for net, ca, coin in pairs:
        if net == "solana":
            assert cryptowallet.SOL_MINTS[ca][0] == sym[coin], (ca, coin)
        else:
            assert net in {n[0] for n in cryptowallet.EVM_NETS} and ca == ca.lower() and len(ca) == 42, (net, ca)
    coins = [{"id": "usd-coin", "name": "USDC", "sym": "USDC", "price": 0.9998, "kind": "stable", "chg_24h": 0.01},
             {"id": "tether", "name": "Tether", "sym": "USDT", "price": 1.0002, "kind": "stable", "chg_24h": 0.0},
             {"id": "dai", "name": "Dai", "sym": "DAI", "price": 1.0, "kind": "stable", "chg_24h": 0.0}]
    assets = [{"sym": "X", "name": "X", "amount": 100, "native": False, "net": net,
               "contract": ca.upper().replace("0X", "0x") if net != "solana" else ca, "usd": 1.0} for net, ca, _ in pairs]
    # The same contract on another network is another token; so is USDC's name on an unknown contract.
    assets += [{"sym": "USDC", "name": "USD Coin", "amount": 7, "native": False, "net": "polygon",
                "contract": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", "usd": 1.0},
               {"sym": "USDC", "name": "USD Coin", "amount": 5, "native": False, "net": "solana",
                "contract": "epjfwdd5aufqssqem2qn1xzybapc8g4wegGkzwytdt1v", "usd": 1.0}]
    got = _cx._run(f"""const coins = {json.dumps(coins)};
const v = cxWalletValue({{ assets: {json.dumps(assets)} }}, coins);
const p = cxHomeCoins({{}}, [{{ assets: {json.dumps(assets)} }}], coins);
const q = cxHomeCoins({{}}, [{{ assets: {json.dumps(assets[-2:])} }}], coins);
process.stdout.write(JSON.stringify({{ coin: v.priced.map((r) => [r.net, r.coin, r.price]), p, q }}));""")
    want = [(net, coin) for net, _, coin in pairs] + [("polygon", ""), ("solana", "")]
    assert sorted((n, c) for n, c, _ in got["coin"]) == sorted(want), got["coin"]
    price = {c["id"]: c["price"] for c in coins}
    assert all(abs(pr - (price[c] if c else 1.0)) < 1e-12 for _, c, pr in got["coin"])   # the list's price, not the explorer's
    p = got["p"]
    assert {ln["id"]: ln["cash"] for ln in p["lines"]} == {"usd-coin": True, "tether": True, "dai": True}
    assert abs(p["cash"] - 100 * (6 * 0.9998 + 4 * 1.0002 + 4 * 1.0)) < 1e-6, p["cash"]   # six USDC, four USDT, four DAI
    assert abs(p["other"] - 12) < 1e-9 and p["otherN"] == 2                              # the two that are not
    q = got["q"]
    assert q["cash"] == 0 and abs(q["other"] - 12) < 1e-9
    # The card does not say "No stablecoins held" while tokens priced by the explorer could be some.
    js_card = _cx._run(STORE + f"""const coins = {json.dumps(coins)};
mem.qb_cx_holdings = "{{}}"; mem.qb_cx_wallets = JSON.stringify(["0x" + "ab".repeat(20)]);
CX.wal["0x" + "ab".repeat(20)] = {{ state: "ok", at: Date.now(), data: {{ assets: {json.dumps(assets[-2:])} }} }};
CX.board = {{ coins }};
process.stdout.write(JSON.stringify({{ html: cxHomeHTML({{ coins }}) }}));""")["html"]
    assert "None of the list’s dollar coins." in js_card and "No stablecoins held." not in js_card
    assert "2 tokens in your wallets, priced by the explorer</span><b>$12.00</b>" in js_card


def test_the_line_is_todays_coins_at_each_days_prices_from_the_day_all_have_one():
    if not _node():
        return
    d0 = WEDNESDAY - 9 * DAY
    btc = _daily(d0, [30000 + 1000 * k for k in range(10)])                         # D0..D9 (D9 is today)
    eth_rows = _daily(d0 + 3 * DAY, [1500 + 100 * k for k in range(7)])             # D3..D9
    eth_gap1 = [r for r in eth_rows if r[0] != d0 + 6 * DAY]                         # D6 missing: carried a day
    eth_gap3 = [r for r in eth_rows if r[0] not in (d0 + 6 * DAY, d0 + 7 * DAY, d0 + 8 * DAY)]   # three days missing
    lines = [{"id": "bitcoin", "amt": 0.15, "value": 6000.0, "cash": False},
             {"id": "ethereum", "amt": 1.0, "value": 2000.0, "cash": False}]
    got = _cx._run(f"""const lines = {json.dumps(lines)};
const f = (eth) => ({{ bitcoin: {{ daily: {json.dumps(btc)} }}, ethereum: {{ daily: eth }} }});
const now = {WEDNESDAY + 12 * 3600};
const a = cxHomeSeries(lines, f({json.dumps(eth_gap1)}), "1M", now);
const y = cxHomeSeries(lines, f({json.dumps(eth_rows)}), "1Y", now, 25);
const g = cxHomeSeries(lines, f({json.dumps(eth_gap3)}), "1M", now);
const next = cxHomeSeries(lines, f({json.dumps(eth_rows)}), "1M", {WEDNESDAY + DAY + 3600});
const move = cxHomeMove(a);
process.stdout.write(JSON.stringify({{ a, y, g, next, move }}));""")
    a = got["a"]
    days = [d0 + k * DAY for k in range(3, 10)]
    assert a["t"] == days, a["t"]                                       # from D3: the first day both have a close
    eth = {r[0]: r[4] for r in eth_gap1}
    for i, t in enumerate(days[:-1]):
        close = eth.get(t, eth.get(t - DAY))                           # D6 takes D5's close
        want = 0.15 * (30000 + 1000 * ((t - d0) // DAY)) + close
        assert abs(a["v"][i] - want) < 1e-6, (i, a["v"][i], want)
    assert abs(a["v"][-1] - 8000) < 1e-9                                # today's candle: the list's prices now
    assert a["cut"] is True and a["start"] == days[0] and a["from"] == 0 and a["missing"] == []
    assert a["step"] == DAY and abs(a["live"] - 8000) < 1e-9
    m = got["move"]
    assert abs(m["chg"] - (a["v"][-1] - a["v"][0])) < 1e-9 and abs(m["pct"] - m["chg"] / a["v"][0] * 100) < 1e-9
    # The flat part (wallet tokens with no history) is added at every day, the end included.
    y = got["y"]
    assert len(y["t"]) == 7 and abs(y["v"][-1] - 8025) < 1e-9 and abs(y["v"][0] - (0.15 * 33000 + 1500 + 25)) < 1e-6
    # A close carried more than two days is no close: D8 is left out (D6 and D7 carry D5's).
    assert got["g"]["t"] == [d0 + k * DAY for k in (3, 4, 5, 6, 7, 9)], got["g"]["t"]
    # The next day, before its candle: a new last day at the list's prices.
    nx = got["next"]
    assert nx["t"][-1] == WEDNESDAY + DAY and nx["t"][-2] == WEDNESDAY and abs(nx["v"][-1] - 8000) < 1e-9


def test_an_hours_line_lines_up_coins_read_minutes_apart_and_opens_on_the_last_day():
    if not _node():
        return
    end = WEDNESDAY + 15 * 3600                                         # on the hour
    btc = [40000 + i for i in range(169)]                               # 169 points: exactly an hour apart
    eth = [2000 + 2 * i for i in range(169)]
    lines = [{"id": "bitcoin", "amt": 0.15, "value": 6000.0, "cash": False},
             {"id": "ethereum", "amt": 1.0, "value": 2000.0, "cash": False}]
    got = _cx._run(f"""const lines = {json.dumps(lines)};
const files = {{ bitcoin: {{ spark7: {json.dumps(btc)}, spark_end: {end} }},
                 ethereum: {{ spark7: {json.dumps(eth)}, spark_end: {end + 1200} }} }};
const h = cxHomeSeries(lines, files, "24H", {end + 1500});
const w = cxHomeSeries(lines, files, "1W", {end + 1500});
const later = cxHomeSeries(lines, files, "24H", {end + 3 * 3600 + 60});
process.stdout.write(JSON.stringify({{ h, w, later }}));""")
    h = got["h"]
    hours = [end - (168 - i) * 3600 for i in range(169)]
    assert h["t"] == hours                                              # Ethereum's read 20 minutes later: same hours
    for i in (0, 1, 50, 167):
        assert abs(h["v"][i] - (0.15 * btc[i] + eth[i])) < 1e-6, i
    assert abs(h["v"][-1] - 8000) < 1e-9 and h["step"] == 3600 and h["cut"] is False
    assert h["from"] == 169 - 25 and h["t"][h["from"]] == end - 24 * 3600    # 24H opens on the last day
    assert got["w"]["t"] == hours and got["w"]["from"] == 0                    # 1W: the whole week
    later = got["later"]
    assert later["t"][-1] == end + 3 * 3600 and later["t"][-2] == end and abs(later["v"][-1] - 8000) < 1e-9

def test_an_hours_line_puts_each_price_in_its_own_hour_and_none_in_an_hour_to_come():
    # CoinGecko's seven-day line is a price an hour (the builder keeps at most 168). Found by the review of 16 December:
    # a coin listed three days ago (73 points) was stretched over the whole week, so its 24H move read low; and a line
    # read at 15:35 had its last point rounded up to 16:00, an hour still to come. The coin page reads the line the same
    # way; the board's 42 points (the week thinned out) still spread over the week.
    if not _node():
        return
    end = WEDNESDAY + 15 * 3600 + 35 * 60                                # the line read at 15:35
    fresh = [100.0 + i for i in range(73)]                               # 72 hours old, a dollar an hour
    lines = [{"id": "fresh", "amt": 1.0, "value": 172.0, "cash": False}]
    thin = [float(i) for i in range(42)]
    got = _cx._run(f"""const files = {{ fresh: {{ spark7: {json.dumps(fresh)}, spark_end: {end} }} }};
const s = cxHomeSeries({json.dumps(lines)}, files, "24H", {end + 300});
const coin = {{ id: "fresh", spark: {json.dumps(thin)}, updated: {end} }};
CX.quote = "USD";
const page = cxSeries(files.fresh, coin, "1D");
const board = cxSeries(null, coin, "1W");
process.stdout.write(JSON.stringify({{ s, move: cxHomeMove(s), page, board }}));""")
    s = got["s"]
    hour = WEDNESDAY + 15 * 3600
    assert s["t"] == [hour - (72 - i) * 3600 for i in range(73)], (s["t"][:2], s["t"][-2:])   # nothing at 16:00
    assert s["v"][:-1] == fresh[:-1] and s["v"][-1] == 172.0            # 15:00's hour carries the price now
    assert s["t"][s["from"]] == hour - 24 * 3600 and s["v"][s["from"]] == 148.0
    assert abs(got["move"]["chg"] - 24.0) < 1e-9                         # a day of a dollar an hour
    page = got["page"]
    assert page["t"] == [end - (24 - i) * 3600 for i in range(25)] and page["close"] == fresh[48:]
    board = got["board"]
    assert board["t"][0] == end - 7 * DAY and board["t"][-1] == end and len(board["t"]) == 42

def test_the_night_the_clocks_go_back_the_later_hour_stands():
    # The chart draws an hour's line on the reader's clock (the library labels times as UTC). The night the clocks
    # go back, two hours read the same; found by the review of 16 December: the earlier one was kept, so a 24H line
    # drawn that night in New York ended on the hour before the price now.
    if not _node():
        return
    t0 = 1793502000                                                     # 1 November 2026, 03:00 UTC (23:00 in New York)
    s = {"t": [t0 + k * 3600 for k in range(5)], "v": [1.0, 2.0, 3.0, 4.0, 5.0], "from": 1}
    got = _cx._run(f"""process.env.TZ = "America/New_York";
const ny = cxHomeData({json.dumps(s)}, true);
const day = cxHomeData({json.dumps(s)}, false);
process.stdout.write(JSON.stringify({{ ny, day }}));""")
    ny = got["ny"]
    # 03:00Z 23:00 EDT, 04:00Z 00:00, 05:00Z 01:00 EDT, 06:00Z 01:00 EST (the same on the clock), 07:00Z 02:00 EST.
    local = [t0 - 4 * 3600 + k * 3600 for k in range(3)] + [t0 - 5 * 3600 + 4 * 3600]
    assert [x["time"] for x in ny["data"]] == local, ny
    assert [x["value"] for x in ny["data"]] == [1.0, 2.0, 4.0, 5.0] and ny["from"] == 1
    assert [x["value"] for x in got["day"]["data"]] == s["v"] and got["day"]["from"] == 1   # days keep UTC

def test_a_line_that_starts_inside_the_span_says_since_when():
    # Found by the review of 16 December: a coin with 100 days of closes read "up 100% 1Y", the move measured over 99
    # days and named for the year, and with one coin the note did not say where the line starts.
    if not _node():
        return
    d0 = WEDNESDAY - 99 * DAY
    young = _daily(d0, [100.0 + k * (100.0 / 99) for k in range(100)])            # 100 closes, doubling
    old = _daily(WEDNESDAY - 729 * DAY, [50.0] * 730)
    one = [{"id": "young", "amt": 10.0, "value": 2000.0, "cash": False}]
    two = one + [{"id": "old", "amt": 1.0, "value": 50.0, "cash": False}]
    spark = [100.0 + i for i in range(11)]                                          # ten hours of a new coin
    got = _cx._run(f"""process.env.TZ = "UTC";
const files = {{ young: {{ daily: {json.dumps(young)}, spark7: {json.dumps(spark)}, spark_end: {WEDNESDAY + 15 * 3600} }},
                 old: {{ daily: {json.dumps(old)} }} }};
const now = {WEDNESDAY + 60};
const y = cxHomeSeries({json.dumps(one)}, files, "1Y", now);
const m = cxHomeSeries({json.dumps(one)}, files, "1M", now);
const a = cxHomeSeries({json.dumps(one)}, files, "ALL", now);
const both = cxHomeSeries({json.dumps(two)}, files, "1Y", now);
const fresh = cxHomeSeries({json.dumps(one)}, files, "24H", {WEDNESDAY + 15 * 3600 + 600});
const oldOnly = cxHomeSeries([{json.dumps(two[1])}], files, "1Y", now);
const p1 = {{ lines: {json.dumps(one)}, other: 0, otherN: 0 }}, p2 = {{ lines: {json.dumps(two)}, other: 0, otherN: 0 }};
process.stdout.write(JSON.stringify({{
  y: [y.late, y.from, cxHomeSpanLabel(y, "1Y"), cxHomeMove(y).chg, cxHomeNoteHTML(p1, y, "1Y")],
  m: [m.late, cxHomeSpanLabel(m, "1M")], a: [a.late, cxHomeSpanLabel(a, "ALL")],
  both: [both.late, cxHomeSpanLabel(both, "1Y"), cxHomeNoteHTML(p2, both, "1Y")],
  fresh: [fresh.late, cxHomeSpanLabel(fresh, "24H")], oldOnly: [oldOnly.late, cxHomeSpanLabel(oldOnly, "1Y")] }}));""")
    late, frm, label, chg, note = got["y"]
    assert late is True and frm == 0 and label == "since Sep 8, 2026", got["y"]                # the first close's day
    assert abs(chg - (2000.0 - 1000.0)) < 1e-6                                              # 10 coins, $100 to $200
    assert "It starts on Sep 8, 2026, when your coin’s prices begin." in " ".join(note.split())
    assert got["m"] == [False, "1M"] and got["a"] == [False, "All"]                         # 100 days cover a month
    late2, label2, note2 = got["both"]
    assert late2 is True and label2 == "since Sep 8, 2026"
    assert "It starts on Sep 8, 2026, when all your coins have a price." in " ".join(note2.split())
    assert got["fresh"] == [True, "since Dec 16, 5:00 AM"]                                  # an hour's line: the hour
    assert got["oldOnly"] == [False, "1Y"]

def test_a_coin_new_to_the_list_counts_at_todays_worth_and_the_line_still_draws():
    # Found by the review of 16 December: a listed coin with no coin file (the board's chart: false, as a coin new to
    # the list is until the builder writes its file, a run or more) emptied the line for every span with "Waiting for
    # the prices of" it, and each redraw asked for the file again. Now it is held at today's worth and named.
    if not _node():
        return
    d0 = WEDNESDAY - 4 * DAY
    btc = _daily(d0, [30000, 31000, 32000, 33000, 34000])
    coins = [dict(COINS[0], chart=True), {"id": "newcoin", "name": "New <b>Coin</b>", "sym": "NEW", "price": 5.0,
                                          "chg_24h": 2.0, "kind": "coin", "rank": 99, "chart": False}]
    got = _cx._run(f"""const p = cxHomeCoins({{ bitcoin: {{ amt: 1 }}, newcoin: {{ amt: 10 }} }}, [], {json.dumps(coins)});
const s = cxHomeSeries(p.lines, {{ bitcoin: {{ daily: {json.dumps(btc)} }} }}, "1M", {WEDNESDAY + 60});
const wait = cxHomeSeries(p.lines.map((l) => Object.assign({{}}, l, {{ chart: true }})), {{ bitcoin: {{ daily: {json.dumps(btc)} }} }}, "1M", {WEDNESDAY + 60});
process.stdout.write(JSON.stringify({{ charts: p.lines.map((l) => [l.id, l.chart]), s, note: cxHomeNoteHTML(p, s, "1M"),
  wait: [wait.t.length, wait.missing] }}));""")
    assert got["charts"] == [["bitcoin", True], ["newcoin", False]]
    s = got["s"]
    assert s["flat"] == ["newcoin"] and s["missing"] == [] and len(s["t"]) == 5
    assert [round(v, 6) for v in s["v"][:-1]] == [30050.0, 31050.0, 32050.0, 33050.0]      # Bitcoin's close + $50
    assert abs(s["v"][-1] - (40000 + 50)) < 1e-9
    note = " ".join(got["note"].split())
    assert "New &lt;b&gt;Coin&lt;/b&gt; has no price history here yet and counts at today’s worth throughout." in note
    assert "Waiting" not in note
    assert got["wait"] == [0, ["newcoin"]]                    # a coin whose file should come: still waited for
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    draw = js[js.index("async function cxDrawHome("):js.index("function cxHomeRedraw(")]
    assert "p.lines.filter((l) => l.chart !== false).map((l) => cxEnsureFile(l.id))" in draw


def test_the_whole_history_is_weekly_and_ends_on_this_weeks_monday():
    if not _node():
        return
    weeks = [[MONDAY - (9 - k) * 7 * DAY, 0, 0, 0, 20000 + 1000 * k, 1] for k in range(10)]
    lines = [{"id": "bitcoin", "amt": 0.5, "value": 20000.0, "cash": False}]
    got = _cx._run(f"""const s = cxHomeSeries({json.dumps(lines)}, {{ bitcoin: {{ weekly: {json.dumps(weeks)} }} }}, "ALL", {WEDNESDAY + 5 * 3600});
process.stdout.write(JSON.stringify(s));""")
    assert got["t"] == [w[0] for w in weeks] and got["step"] == 7 * DAY and got["from"] == 0
    assert abs(got["v"][0] - 10000) < 1e-9 and abs(got["v"][-1] - 20000) < 1e-9   # this week's: the list's price


def test_a_coin_without_closes_leaves_the_line_empty_and_a_dollar_coin_stays_a_dollar():
    if not _node():
        return
    d0 = WEDNESDAY - 4 * DAY
    btc = _daily(d0, [30000, 31000, 32000, 33000, 34000])
    btc_line = {"id": "bitcoin", "amt": 1.0, "value": 40000.0, "cash": False}
    got = _cx._run(f"""const btc = {{ daily: {json.dumps(btc)} }};
const noEth = cxHomeSeries([{json.dumps(btc_line)}, {{ id: "ethereum", amt: 1, value: 2000, cash: false }}], {{ bitcoin: btc, ethereum: null }}, "1M", {WEDNESDAY + 60});
const usdc = cxHomeSeries([{json.dumps(btc_line)}, {{ id: "usd-coin", amt: 50, value: 49.9, cash: true }}], {{ bitcoin: btc }}, "1M", {WEDNESDAY + 60});
const onlyCash = cxHomeSeries([{{ id: "usd-coin", amt: 50, value: 50, cash: true }}], {{}}, "1M", {WEDNESDAY + 60});
// A stablecoin with a short history (the list's dollar coins carry a year, Bitcoin ten): its first close stands
// before it, so it never cuts the line's start, and a gap in it is carried however long.
const shortCash = cxHomeSeries([{json.dumps(btc_line)}, {{ id: "usd-coin", amt: 50, value: 50, cash: true }}],
  {{ bitcoin: btc, "usd-coin": {{ daily: [[{d0 + 3 * DAY}, 1, 1, 1, 0.98, 1]] }} }}, "1M", {WEDNESDAY + 60});
const nothing = cxHomeSeries([], {{}}, "1M", {WEDNESDAY + 60});
process.stdout.write(JSON.stringify({{ noEth, usdc, onlyCash, nothing, shortCash }}));""")
    assert got["noEth"]["t"] == [] and got["noEth"]["missing"] == ["ethereum"]
    u = got["usdc"]
    assert [round(v, 6) for v in u["v"][:-1]] == [30049.9, 31049.9, 32049.9, 33049.9] and abs(u["v"][-1] - 40049.9) < 1e-9
    assert got["onlyCash"]["t"] == [] and got["onlyCash"]["missing"] == []      # nothing that moves: no line
    assert got["nothing"]["t"] == []
    sc = got["shortCash"]
    assert sc["t"] == [d0 + k * DAY for k in range(5)] and sc["cut"] is False, sc
    assert [round(v, 6) for v in sc["v"][:-1]] == [30049.0, 31049.0, 32049.0, 33049.0] and abs(sc["v"][-1] - 40050) < 1e-9

def test_a_wallet_read_again_keeps_its_last_answer_and_the_top_is_drawn_once_a_round():
    # Found by the review of 16 December: a wallet being read again had its answer thrown away, so the balance at the
    # top of the Markets tab dipped on every poll; a failed or turned-away read left it out until the reader found Try
    # again on the Watchlist; and every poll (five minutes, against the server's two) re-read every wallet and drew the
    # top again after each, against a site limit of a dozen reads a minute.
    if not _node():
        return
    got = _cx._run(STORE + f"""const a = {json.dumps(BTC_WALLET)}, b = {json.dumps(EVM_WALLET)};
mem.qb_cx_wallets = JSON.stringify([a, b]);
const reads = {json.dumps(READS)}, coins = {json.dumps(COINS)};
let gate = null, answer = (addr) => ({{ ok: true, status: 200, json: async () => reads[addr] }});
const asked = [];
globalThis.fetch = async (url, opts) => {{ const addr = JSON.parse(opts.body).address; asked.push(addr);
  if (gate) await gate; return answer(addr); }};
let soon = 0;
cxHomeSoon = () => {{ soon += 1; }};
const age = (ms) => {{ for (const x of [a, b]) CX.wal[x].at -= ms; }};
(async () => {{
  const out = {{}};
  await cxWalletsLoad(null);
  out.first = [soon, cxHomeReads().length, asked.length];
  age(121000); soon = 0;
  let open; gate = new Promise((r) => {{ open = r; }});
  const round = cxWalletsLoad(null);
  await new Promise((r) => setTimeout(r, 5));
  out.during = [CX.wal[a].state, cxHomeReads().length];
  open(); gate = null; await round;
  out.same = [soon, CX.wal[a].state, CX.wal[b].state];
  age(121000);
  answer = (addr) => ({{ ok: false, status: addr === b ? 502 : 429, json: async () => ({{}}) }});
  await cxWalletsLoad(null);
  out.failed = [CX.wal[a].state, CX.wal[b].state, cxHomeReads().length, soon];
  out.list = cxWalletHTML(b, CX.wal[b], coins);
  let n = asked.length;
  await cxWalletsLoad(null);
  out.held = asked.length - n;
  age(121000); n = asked.length;
  answer = (addr) => ({{ ok: true, status: 200, json: async () => reads[addr] }});
  await cxWalletsLoad(null);
  out.back = [asked.length - n, CX.wal[a].state, CX.wal[b].state];
  age(121000); n = asked.length;
  await cxWalletsLoad(null, CX_WALLET_HOME_MS);
  out.home = asked.length - n;
  age(901000);
  answer = () => ({{ ok: false, status: 401, json: async () => ({{}}) }});
  await cxWalletsLoad(null, CX_WALLET_HOME_MS);
  out.locked = [cxHomeReads().length, CX.wal[a].state];
  const p = cxHomeCoins({{}}, [], coins), s = cxHomeSeries([], {{}}, "1M", {WEDNESDAY});
  out.note1 = cxHomeNoteHTML(p, s, "1M", 1);
  out.note2 = cxHomeNoteHTML(p, s, "1M", 2);
  out.note0 = cxHomeNoteHTML(p, s, "1M");
  process.stdout.write(JSON.stringify(out));
}})();""")
    assert got["first"] == [2, 2, 2]                        # each first answer drawn as it comes
    assert got["during"] == ["reading", 2]                 # being read again: still counted
    assert got["same"] == [0, "ok", "ok"]                  # the same answers again: the top is not drawn again
    assert got["failed"] == ["busy", "failed", 2, 0]       # turned away (429) and failed (502): their answers stand
    assert "Not read again just now: this is its" in got["list"] and "data-cx-wal-again" in got["list"]
    assert "<b>Ether</b>" in got["list"]                   # its last answer, still listed
    assert got["held"] == 0                                # not asked again within the server's two minutes...
    assert got["back"] == [2, "ok", "ok"]                  # ...and asked again after them
    assert got["home"] == 0                                # the top of the Markets tab waits a quarter of an hour
    assert got["locked"] == [0, "locked"]                  # a lapsed sign-in takes the answers away
    flat = lambda t: " ".join(t.split())                   # noqa: E731
    assert "One of your wallets could not be read just now and is not counted (the Watchlist says why)." in flat(got["note1"])
    assert "2 of your wallets could not be read just now and are not counted" in flat(got["note2"])
    assert "wallets" not in got["note0"]
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    wire = js[js.index("function cxWireMarket("):js.index("function cxWireMarket(") + 3000]
    assert "cxWalletsLoad(table, CX_WALLET_HOME_MS);" in wire
    again = js[js.index('const walAgain = ev.target.closest("[data-cx-wal-again]");'):][:500]
    assert "Object.assign({}, st, { at: 0 })" in again       # Try again keeps the answer while it is read

def test_the_note_under_the_chart_comes_with_the_page_not_after_it():
    # Found by the review of 16 December: the note was drawn empty and filled once the coin files came. On a poll
    # whose files had to be fetched again, everything under it moved 52 pixels up after the poll had put the scroll
    # back, and down again a moment later. The top is drawn with the last note it showed.
    if not _node():
        return
    got = _cx._run(STORE + f"""mem.qb_cx_holdings = {json.dumps(json.dumps({"bitcoin": {"amt": 0.1}}))};
const board = {{ coins: {json.dumps(COINS[:3])} }};
CX.board = board;
const first = cxHomeHTML(board);
CX.homeNote = cxHomeNoteHTML(cxHomeCoins(cxHoldings(), [], board.coins), {{ missing: [], cut: false, late: false }}, "24H");
const again = cxHomeHTML(board);
process.stdout.write(JSON.stringify({{ first, again, note: CX.homeNote }}));""")
    assert '<p class="cx-note cx-home-note" data-cx-home-note></p>' in got["first"]     # the first visit: nothing yet
    assert got["note"].startswith("Your coins as they are now")
    assert f'<p class="cx-note cx-home-note" data-cx-home-note>{got["note"]}</p>' in got["again"]
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    draw = js[js.index("async function cxDrawHome("):js.index("function cxHomeRedraw(")]
    assert "note.innerHTML = CX.homeNote = cxHomeNoteHTML(" in draw

def test_a_box_the_reader_emptied_stays_empty_through_a_redraw():
    # Found by the review of 16 December: the form's draft used "" for "nothing typed", so a cost the reader had
    # cleared was filled in again from the saved holding on the next redraw (a wallet read, the poll), and Save kept
    # it. null is "nothing typed" now; an emptied box is "".
    if not _node():
        return
    got = _cx._run(STORE + f"""mem.qb_cx_holdings = {json.dumps(json.dumps({"bitcoin": {"amt": 0.1, "cost": 30000}}))};
const d = {{ coins: {json.dumps(COINS[:3])} }};
const box = (h, name) => (new RegExp(`name="${{name}}" value="([^"]*)"`).exec(h) || [])[1];
const out = [];
for (const f of [{{ amt: null, cost: null }}, {{ amt: null, cost: "" }}, {{ amt: "", cost: null }}, {{ amt: "0.25", cost: "" }}]) {{
  CX.homeForm = Object.assign({{ open: true, coin: "bitcoin" }}, f);
  const h = cxHomeFormHTML(d, true);
  out.push([box(h, "amt"), box(h, "cost")]);
}}
CX.homeForm = {{ open: true, coin: "ethereum", amt: null, cost: null }};
const eth = cxHomeFormHTML(d, true);
out.push([box(eth, "amt"), box(eth, "cost")]);
process.stdout.write(JSON.stringify(out));""")
    assert got == [["0.1", "30000"], ["0.1", ""], ["", "30000"], ["0.25", ""], ["", ""]], got


def _home(js_setup: str, board: dict):
    return _cx._run(STORE + js_setup + f"""
const d = {json.dumps(board)};
process.stdout.write(JSON.stringify({{ html: cxHomeHTML(d), market: cxMarketHTML(d), foot: cxFootHTML(d),
  footTv: cxFootHTML(d, true) }}));""")


def test_the_top_of_the_markets_tab_is_the_readers_own_coins():
    if not _node():
        return
    coins = [dict(c, spark=[1, 2, 3], img="") for c in COINS]
    member = {"coins": coins, "global": {}, "market": {}, "updated": WEDNESDAY}
    free = dict(member, locked={"reads": True})
    empty = _home("", member)
    html = empty["html"]
    _cx._clean(html, "empty top")
    assert 'class="card cx-home cx-home-empty" data-cx-home' in html and "$0.00" in html
    assert "Add the coins you hold, or a wallet’s public address," in html
    assert "data-cx-home-form novalidate>" in html                      # the form open: nothing to show without it
    assert "data-cx-home-chart" not in html and "data-cx-home-range" not in html and "data-cx-home-add" not in html
    # The Markets tab is drawn from the top: the reader's coins first, the market under them.
    m = empty["market"].lstrip()
    assert m.startswith('<section class="card cx-home') and m.index("data-cx-home") < m.index('class="cx-hero"')
    freeHtml = _home("", free)["html"]
    assert "Add the coins you hold to see" in freeHtml and "Add a wallet" in freeHtml
    # Held: two wallets read and the holdings typed in.
    setup = (f"mem.qb_cx_holdings = {json.dumps(json.dumps(HELD))};\n"
             f"mem.qb_cx_wallets = {json.dumps(json.dumps([BTC_WALLET, EVM_WALLET]))};\n"
             f"CX.wal[{json.dumps(BTC_WALLET)}] = {{ state: \"ok\", at: Date.now(), data: {json.dumps(READS[BTC_WALLET])} }};\n"
             f"CX.wal[{json.dumps(EVM_WALLET)}] = {{ state: \"ok\", at: Date.now(), data: {json.dumps(READS[EVM_WALLET])} }};\n"
             "CX.homeForm = { open: false, coin: \"bitcoin\", amt: null, cost: null };\n")
    full = _home(setup, member)
    h = full["html"]
    _cx._clean(h, "held top")
    assert 'class="card cx-home" data-cx-home' in h and "$9,090.00" in h
    # The move is written beside the balance once the line is in (from the line itself): not before.
    assert '<div class="cx-home-chg" data-cx-home-chg></div>' in h
    assert "data-cx-home-chart" in h and "data-cx-home-note" in h
    spans = re.findall(r'data-cx-home-range="([^"]+)"\s+aria-pressed="(true|false)"', h)
    assert spans == [("24H", "true"), ("1W", "false"), ("1M", "false"), ("1Y", "false"), ("ALL", "false")], spans
    assert re.search(r"<summary><span>Crypto</span><b>\$9,030\.00</b></summary>", h)
    assert re.search(r"<summary><span>Cash <small>stablecoins</small></span><b>\$60\.00</b></summary>", h)
    assert h.index('href="#crypto/bitcoin"') < h.index('href="#crypto/ethereum"') < h.index('href="#crypto/usd-coin"')
    assert "0.15 BTC · 0.05 in your wallets</small>" in h and "1 ETH</small>" in h               # all of it in one
    assert "60 USDC · 10 in your wallets</small>" in h
    assert "Evil &lt;script&gt;" in h and "E&lt;i&gt;" in h
    assert "2 tokens in your wallets, priced by the explorer</span><b>$1,010.00</b>" in h
    assert "Claim at scam.example" not in h
    assert "Your wallets (2)" in h and 'data-cx-home-add aria-expanded="false"' in h
    # The form, folded: the list's coins by rank, wrapped ones left out, the held ones marked, Bitcoin filled in.
    form = h[h.index("<form"):h.index("</form>")]
    assert " hidden>" in form.split("\n")[0]
    assert 'value="wbtc"' not in form and 'value="zero"' not in form
    assert form.index('value="bitcoin"') < form.index('value="ethereum"') < form.index('value="evil"')
    # A coin the wallets hold says so, and the picked one says what typing adds to (found by the review of 16
    # December: a coin typed in and held in a wallet was counted twice, and nothing said so).
    assert "Bitcoin (BTC) · held · in your wallets</option>" in form and "Ethereum (ETH) · in your wallets</option>" in form
    assert "USDC (USDC) · held · in your wallets</option>" in form and "Evil &lt;script&gt;alert(1)&lt;/script&gt; (E&lt;i&gt;) · held</option>" in form
    flat = " ".join(form.split())
    assert "Your wallets hold 0.05 BTC, counted already: an amount typed here is added to it" in flat
    assert 'name="amt" value="0.1"' in form and 'name="cost" value="30000"' in form and "Remove BTC" in form
    # The foot credits TradingView on the page whose chart it draws, and only there.
    tv = full["footTv"]
    assert "TradingView Lightweight Charts™" in tv and "Copyright © 2025 TradingView, Inc." in tv
    assert 'href="https://www.tradingview.com/"' in tv and "TradingView" not in full["foot"]
    assert full["market"].count("TradingView Lightweight Charts™") == 1


def test_the_chart_is_tradingviews_and_a_finger_up_or_down_still_scrolls_the_page():
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    body = js[js.index("async function cxDrawHome("):js.index("function cxHomeRedraw(")]
    assert "loadLightweightCharts()" in body and "lwc.createChart(box," in body and "lwc.AreaSeries" in body
    assert "attributionLogo: true" in body                           # the TradingView logo, linked, in the corner
    assert "horzTouchDrag: true, vertTouchDrag: false" in body        # sideways moves the chart; up and down, the page
    assert "fixLeftEdge: true" in body and "handleScale: { mouseWheel: true, pinch: true" in body
    assert "subscribeCrosshairMove" in body and "subscribeVisibleLogicalRangeChange" in body
    # The notice the foot carries is the library's own NOTICE, vendored beside it.
    notice = (ROOT / "web" / "vendor" / "lightweight-charts.NOTICE.txt").read_text(encoding="utf-8")
    assert "TradingView Lightweight Charts™" in notice and "2025 TradingView, Inc." in notice
    assert "https://www.tradingview.com/" in notice
    # Drawn on the Markets tab, after the page draws the tab; read again where a wallet's answer comes in.
    wire = js[js.index("function cxWireMarket("):js.index("function cxWireMarket(") + 2500]
    assert "cxWireHome(home); cxDrawHome(home);" in wire
    assert "cxHomeSoon();" in js[js.index("async function cxWalletsLoad("):js.index("function cxWalletsPaint(")]


BROWSER_STUBS = r"""
const state = { view: "crypto", cryptoCoin: "", quiet: true };
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const escapeAttr = escapeHtml;
const icon = (name) => `<i data-icon="${name}"></i>`;
const memberLockHTML = (title, body) => `<div class="member-lock"><b>${escapeHtml(title)}</b><p>${escapeHtml(body)}</p></div>`;
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const safeHref = (u) => u;
const boardFetch = async () => ({ ok: false, status: 503 });
const loadLightweightCharts = async () => window.LightweightCharts || null;
"""


def test_in_a_browser_the_chart_draws_drags_back_through_time_and_switches_span():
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
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    src = lambda n: (ROOT / n).read_text(encoding="utf-8")                  # noqa: E731
    end = WEDNESDAY + 15 * 3600
    files = {
        "bitcoin": {"spark7": [40000 + 30 * ((i * 7) % 23) for i in range(169)], "spark_end": end,
                    "daily": _daily(WEDNESDAY - 729 * DAY, [20000 + 30 * k for k in range(730)]),
                    "weekly": [[MONDAY - (99 - k) * 7 * DAY, 0, 0, 0, 10000 + 300 * k, 1] for k in range(100)]},
        "ethereum": {"spark7": [2000 + ((i * 5) % 17) for i in range(169)], "spark_end": end,
                     "daily": _daily(WEDNESDAY - 729 * DAY, [1000 + k for k in range(730)]),
                     "weekly": [[MONDAY - (99 - k) * 7 * DAY, 0, 0, 0, 500 + 15 * k, 1] for k in range(100)]},
    }
    board = {"coins": COINS[:3], "updated": end + 600}
    held = {"bitcoin": {"amt": 0.1, "cost": None}, "ethereum": {"amt": 1.5, "cost": None}}
    html = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<style>{css('styles.css')}</style><style>{css('crypto.css')}</style></head><body>"
            f"<div style='width:358px;margin:0 16px'><div id='crypto-body'></div></div></body></html>")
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
            page.add_script_tag(content=src("web/vendor/lightweight-charts.standalone.production.js"))
            page.add_script_tag(content=BROWSER_STUBS + src("web/js/crypto.js") + """
;window.__cx = { CX, cxHomeHTML, cxWireHome, cxDrawHome, cxHomeCoins, cxHomeSeries, cxHomeMove, cxHomeChgHTML };""")
            got = page.evaluate("""async ([board, files, held]) => {
              const { CX, cxHomeHTML, cxWireHome, cxDrawHome } = window.__cx;
              // A page set from a string has no storage of its own: the holdings as the page keeps them for a visit
              // when the browser refuses to save them.
              CX.mem.hold = held;
              CX.board = board;
              for (const [id, doc] of Object.entries(files)) CX.file[id] = { at: Date.now(), doc };
              const host = document.getElementById("crypto-body");
              host.innerHTML = cxHomeHTML(board);
              const el = host.querySelector("[data-cx-home]");
              cxWireHome(el);
              await cxDrawHome(el);
              await new Promise((r) => setTimeout(r, 400));
              const box = el.querySelector("[data-cx-home-chart]").getBoundingClientRect();
              const card = el.getBoundingClientRect();
              const logo = el.querySelector("#tv-attr-logo");
              const r = CX.homeChart.timeScale().getVisibleLogicalRange();
              const { cxHomeCoins, cxHomeSeries, cxHomeMove, cxHomeChgHTML } = window.__cx;
              const p = cxHomeCoins(held, [], board.coins), docs = {};
              for (const l of p.lines) docs[l.id] = files[l.id];
              const mv = cxHomeMove(cxHomeSeries(p.lines, docs, "24H", board.updated));
              const want = document.createElement("div");
              want.innerHTML = cxHomeChgHTML(mv.chg, mv.pct, "24H");
              return { canvases: el.querySelectorAll("[data-cx-home-chart] canvas").length, want: want.textContent,
                       logo: logo ? logo.href : "", boxW: box.width, cardR: card.right, boxR: box.right,
                       box: [box.left, box.top, box.width, box.height],
                       total: el.querySelector("[data-cx-home-total]").textContent,
                       chg: el.querySelector("[data-cx-home-chg]").textContent,
                       note: el.querySelector("[data-cx-home-note]").textContent, from: r.from, to: r.to,
                       win: CX.homeWin };
            }""", [board, files, held])
            assert got["canvases"] >= 1, got
            assert got["logo"].startswith("https://www.tradingview.com/"), got["logo"]
            assert got["boxR"] <= got["cardR"] + 0.5, got                      # the chart stays inside its card
            assert got["total"] == "$7,000.00", got["total"]                   # 0.1 × $40,000 + 1.5 × $2,000
            assert got["chg"] == got["want"] and got["chg"].endswith("24H"), (got["chg"], got["want"])
            assert "Your coins as they are now, at each hour’s prices" in got["note"]
            # 24H opens on the last day of the hourly week: 25 hours on screen, the line's end at the right.
            assert abs((got["to"] - got["from"]) - 24) < 1.01 and got["win"]["atEnd"] is True, got
            x, y, w, hgt = got["box"]
            # The crosshair: the balance follows it, with the move from that moment to now.
            page.mouse.move(x + w * 0.35, y + hgt * 0.5)
            page.wait_for_timeout(150)
            hover = page.evaluate("""() => ({ total: document.querySelector("[data-cx-home-total]").textContent,
                                              chg: document.querySelector("[data-cx-home-chg]").textContent })""")
            assert hover["total"] != "$7,000.00" and "since" in hover["chg"], hover
            # Dragged to the right: the chart goes back in time.
            page.mouse.down()
            page.mouse.move(x + w * 0.85, y + hgt * 0.5, steps=8)
            page.mouse.up()
            page.wait_for_timeout(300)
            dragged = page.evaluate("() => window.__cx.CX.homeWin")
            assert dragged["to"] < got["to"] - 2 and dragged["atEnd"] is False, (got["to"], dragged)
            page.mouse.move(5, 5)
            page.wait_for_timeout(100)
            # 1Y: the daily closes, the last 365 days on screen, the move over the year.
            page.click('[data-cx-home-range="1Y"]')
            page.wait_for_timeout(500)
            year = page.evaluate("""() => { const CX = window.__cx.CX, r = CX.homeChart.timeScale().getVisibleLogicalRange();
              return { range: CX.homeRange, width: r.to - r.from,
                       chg: document.querySelector("[data-cx-home-chg]").textContent,
                       pressed: document.querySelector('[data-cx-home-range="1Y"]').getAttribute("aria-pressed") }; }""")
            assert year["range"] == "1Y" and year["pressed"] == "true" and abs(year["width"] - 365) < 1.01, year
            assert "1Y" in year["chg"], year
        finally:
            browser.close()
    assert not errors, errors


def test_in_a_browser_the_moves_line_keeps_its_height_whatever_it_says():
    # Found by the review of 16 December: on All, the crosshair's "since the week of Apr 14, 2025" wrapped at 360 to
    # 414 pixels, so the line under the balance grew while a finger scrubbed the chart and moved the chart down and
    # back. On a phone the span's words take a line of their own whatever they say; wider, all of it fits on one.
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    css = lambda n: (ROOT / "web" / "css" / n).read_text(encoding="utf-8")   # noqa: E731
    got = _cx._run(f"""process.env.TZ = "UTC";
process.stdout.write(JSON.stringify([
  cxHomeChgHTML(123.45, 1.37, "24H"), cxHomeChgHTML(4620, 194.12, "since the week of Apr 14, 2025"),
  cxHomeChgHTML(123456.78, 1234.56, "since the week of Apr 14, 2025"), cxHomeChgHTML(-12345.67, -12.34, "since Dec 16, 11:00 PM"),
  cxHomeChgHTML(null, null, "24H"), ""]));""")
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            for width in (360, 390, 414, 540, 560, 1000):
                page = browser.new_page(viewport={"width": width, "height": 800})
                rows = "".join(f'<div class="cx-home-chg">{h}</div>' for h in got)
                page.set_content(f"<!doctype html><html><head><style>{css('styles.css')}</style><style>{css('crypto.css')}</style>"
                                 f"</head><body><div style='margin:0 16px'><section class='card cx-home'>{rows}</section></div></body></html>")
                hs = page.evaluate("() => [...document.querySelectorAll('.cx-home-chg')].map((e) => e.getBoundingClientRect().height)")
                assert max(hs) - min(hs) < 0.5, (width, hs)
                page.close()
        finally:
            browser.close()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
