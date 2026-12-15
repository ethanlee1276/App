"""The crypto page's on-chain numbers (engine/sources/onchain.py, crypto_build.gather_onchain): the owner, 15 December
2026 — "there's so many websites like Chart Inspect and like a bunch of different websites that have so many metrics
and data we can access for our own site and use and put on the site as well".

What is held here, offline, with DefiLlama's and mempool.space's answers in their own shapes as fixtures:
  * the chains come largest first, and a name that could not go into DefiLlama's path is dropped;
  * a chain's day, week and month are read by UTC day, so a last point stamped mid-day still finds yesterday;
  * the stablecoin supply counts dollar-pegged coins only, and a coin with no earlier supply adds nothing to a move;
  * the DEX volume and Bitcoin's network are read field by field, a missing one left out rather than invented;
  * a feed that fails keeps its last good copy on the page, a failing or slow feed rests half an hour (and the board's
    errors say so every run it rests), the value-locked histories are asked a few a run, and the whole gather stops
    at its time cap.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import crypto_build as B                              # noqa: E402
from engine.sources import onchain as OC              # noqa: E402
from engine.sources.fetch import DataUnavailable      # noqa: E402

DAY = 86400
MIDNIGHT = 1765584000                                 # 13 December 2025, 00:00 UTC

CHAINS = [{"gecko_id": "ethereum", "tvl": 6.1e10, "tokenSymbol": "ETH", "cmcId": "1027", "name": "Ethereum",
           "chainId": 1},
          {"gecko_id": "solana", "tvl": 9.5e9, "tokenSymbol": "SOL", "cmcId": "5426", "name": "Solana"},
          {"gecko_id": None, "tvl": 2.2e9, "tokenSymbol": None, "name": "OP Mainnet", "chainId": 10},
          {"gecko_id": "binancecoin", "tvl": 6.0e9, "tokenSymbol": "BNB", "name": "BSC", "chainId": 56},
          {"gecko_id": "x", "tvl": 5e8, "name": "Bad/Name"},            # cannot go into the path
          {"gecko_id": "y", "tvl": 0, "name": "Empty"},                  # nothing locked
          {"gecko_id": "Not An Id!", "tvl": 1e8, "tokenSymbol": "T", "name": "Tiny"}]


def _history(days, last_offset=0, start=1e9, step=1e7):
    pts = [{"date": MIDNIGHT - (days - 1 - i) * DAY, "tvl": start + i * step} for i in range(days)]
    if last_offset:
        pts[-1]["date"] += last_offset
    return pts


STABLES = {"peggedAssets": [
    {"id": "1", "name": "Tether", "symbol": "USDT", "gecko_id": "tether", "pegType": "peggedUSD",
     "circulating": {"peggedUSD": 1.86e11}, "circulatingPrevDay": {"peggedUSD": 1.85e11},
     "circulatingPrevWeek": {"peggedUSD": 1.83e11}, "circulatingPrevMonth": {"peggedUSD": 1.80e11},
     "chainCirculating": {"Ethereum": {"current": {"peggedUSD": 9e10}}}},
    {"id": "2", "name": "USD Coin", "symbol": "usdc", "pegType": "peggedUSD",
     "circulating": {"peggedUSD": 7.6e10}, "circulatingPrevDay": {"peggedUSD": 7.6e10},
     "circulatingPrevWeek": {"peggedUSD": 7.7e10}, "circulatingPrevMonth": {"peggedUSD": 7.5e10}},
    {"id": "3", "name": "New Dollar", "symbol": "NUSD", "pegType": "peggedUSD",
     "circulating": {"peggedUSD": 1e9}},                              # launched this week: no earlier supply
    {"id": "4", "name": "Euro Coin", "symbol": "EURC", "pegType": "peggedEUR",
     "circulating": {"peggedEUR": 2e8}}]}

DEXS = {"totalDataChart": [], "totalDataChartBreakdown": [], "total24h": 1.9e10, "total7d": 1.2e11,
        "change_1d": -4.2, "allChains": ["Ethereum", "Solana"],
        "protocols": [{"name": "uniswap-v3", "displayName": "Uniswap V3", "total24h": 2.1e9, "change_1d": 3.3,
                       "chains": ["Ethereum", "Arbitrum", "Base", "Polygon", "BSC", "Optimism"]},
                      {"name": "pancakeswap-amm-v3", "displayName": "PancakeSwap AMM V3", "total24h": 4.4e9,
                       "change_1d": -1.0, "chains": ["BSC"]},
                      {"name": "dead-dex", "displayName": "Dead DEX", "total24h": None, "chains": ["Ethereum"]}]}

PROTOCOLS = [
    {"id": "2269", "name": "Binance CEX", "symbol": "-", "category": "CEX", "tvl": 1.5e11, "gecko_id": None},
    {"id": "1599", "name": "Aave V3", "symbol": "AAVE", "category": "Lending", "tvl": 3.0e10, "gecko_id": "aave",
     "change_1d": 1.0, "change_7d": 10.0, "chains": ["Ethereum", "Arbitrum", "Base", "Polygon"], "slug": "aave-v3"},
    {"id": "1", "name": "Lido", "symbol": "LDO", "category": "Liquid Staking", "tvl": 2.5e10, "gecko_id": "lido-dao",
     "change_1d": -0.5, "change_7d": 2.0, "chains": ["Ethereum"]},
    {"id": "111", "name": "Aave V2", "symbol": "AAVE", "category": "Lending", "tvl": 1.0e9, "gecko_id": "aave",
     "change_1d": None, "change_7d": -50.0, "chains": ["Ethereum"]},
    {"id": "9", "name": "Ethereum", "category": "Chain", "tvl": 6e10},
    {"id": "77", "name": "Odd <b>App</b>", "symbol": "ODD", "category": "Dexs", "tvl": 5e8, "gecko_id": "NOT VALID"},
    {"id": "78", "name": "Empty", "category": "Dexs", "tvl": 0}]

PERPS = [{"universe": [{"name": "ETH", "szDecimals": 4, "maxLeverage": 25}, {"name": "BTC", "szDecimals": 5},
                        {"name": "kPEPE", "szDecimals": 0}, {"name": "OLD", "isDelisted": True},
                        {"name": "bad name"}, {"name": "NOPX"}]},
         [{"funding": "-0.00002", "openInterest": "500000", "markPx": "3000", "dayNtlVlm": "1500000000"},
          {"funding": "0.0000125", "openInterest": "30000", "markPx": "90000", "dayNtlVlm": "2000000000"},
          {"funding": "0.00005", "openInterest": "40000000000", "markPx": "0.01", "dayNtlVlm": "90000000"},
          {"funding": "0.001", "openInterest": "1", "markPx": "1"},
          {"funding": "0", "openInterest": "1", "markPx": "1"},
          {"funding": "0", "openInterest": "10", "markPx": None}]]

FEES = {"fastestFee": 4, "halfHourFee": 3, "hourFee": 2, "economyFee": 1, "minimumFee": 1}
DIFFICULTY = {"progressPercent": 61.4, "difficultyChange": 2.37, "estimatedRetargetDate": 1766100000123,
              "remainingBlocks": 778, "remainingTime": 466800000, "previousRetarget": -1.2, "nextRetargetHeight": 927360,
              "timeAvg": 598000}
HASHRATE = {"hashrates": [{"timestamp": MIDNIGHT - (29 - i) * DAY, "avgHashrate": 1.0e21 + i * 1e19}
                          for i in range(30)],
            "difficulty": [], "currentHashrate": 1.31e21, "currentDifficulty": 1.49e14}


def test_chains_come_largest_first_and_only_names_the_path_can_carry():
    got = OC.parse_chains(CHAINS)
    assert [c["name"] for c in got] == ["Ethereum", "Solana", "BSC", "OP Mainnet", "Tiny"], got
    assert got[0] == {"name": "Ethereum", "tvl": 6.1e10, "sym": "ETH", "gecko_id": "ethereum"}
    assert got[3]["sym"] is None and got[3]["gecko_id"] is None
    assert got[4]["gecko_id"] is None                  # an id CoinGecko could never have is not passed on
    assert len(OC.parse_chains(CHAINS, keep=2)) == 2
    assert OC.parse_chains({"error": "rate limited"}) == [] and OC.parse_chains(None) == []
    try:
        OC.fetch_chain_history("../v2/protocols")
    except ValueError:
        pass
    else:
        raise AssertionError("a path in place of a chain's name was asked for")


def test_a_chains_day_week_and_month_are_read_by_utc_day():
    hist = _history(40)
    got = OC.chain_changes(hist)
    last = hist[-1]["tvl"]
    assert got == {"chg_1d": round((last / hist[-2]["tvl"] - 1) * 100, 2),
                   "chg_7d": round((last / hist[-8]["tvl"] - 1) * 100, 2),
                   "chg_30d": round((last / hist[-31]["tvl"] - 1) * 100, 2)}, got
    # DefiLlama can stamp the newest point at the hour it was taken: yesterday is still yesterday.
    assert OC.chain_changes(_history(40, last_offset=14 * 3600)) == got
    short = _history(5)
    assert OC.chain_changes(short) == {"chg_1d": round((short[-1]["tvl"] / short[-2]["tvl"] - 1) * 100, 2)}
    assert OC.chain_changes(_history(1)) == {} and OC.chain_changes("nope") == {}
    assert OC.chain_changes([{"date": "x", "tvl": 1}, {"date": MIDNIGHT, "tvl": None}]) == {}


def test_the_stablecoin_supply_is_dollars_only_and_new_coins_add_no_move():
    got = OC.parse_stablecoins(STABLES)
    assert [c["sym"] for c in got["coins"]] == ["USDT", "USDC", "NUSD"], got["coins"]
    assert got["total"] == 1.86e11 + 7.6e10 + 1e9
    # The new coin's supply counts in the total but not as a week's growth: its earlier supply stands in as now.
    week = 1.83e11 + 7.7e10 + 1e9
    assert got["chg_7d"] == round(((1.86e11 + 7.6e10 + 1e9) / week - 1) * 100, 2)
    assert got["coins"][0]["chg_30d"] == round((1.86e11 / 1.80e11 - 1) * 100, 2)
    assert got["coins"][2]["chg_7d"] is None and got["coins"][2]["chg_30d"] is None
    # CoinGecko's id ties a dollar coin to its own page; a coin the feed gives none for has none.
    assert got["coins"][0]["gecko_id"] == "tether" and got["coins"][1]["gecko_id"] is None
    assert OC.parse_stablecoins({"peggedAssets": []}) == {} and OC.parse_stablecoins([]) == {}


def test_dex_volume_and_bitcoins_network_are_read_field_by_field():
    dx = OC.parse_dexs(DEXS)
    assert dx["total_24h"] == 1.9e10 and dx["total_7d"] == 1.2e11 and dx["chg_1d"] == -4.2
    assert [p["name"] for p in dx["protocols"]] == ["PancakeSwap AMM V3", "Uniswap V3"]
    assert dx["protocols"][1]["chains"] == ["Ethereum", "Arbitrum", "Base", "Polygon"]
    assert OC.parse_dexs({"protocols": DEXS["protocols"]}) == {}      # no total: nothing to say
    btc = OC.parse_btc_network(FEES, DIFFICULTY, HASHRATE)
    assert btc == {"fee_fast": 4.0, "fee_hour": 2.0, "fee_min": 1.0, "diff_change": 2.37, "diff_progress": 61.4,
                   "diff_blocks_left": 778.0, "diff_eta": 1766100000, "hashrate_eh": 1310.0, "difficulty_t": 149.0,
                   "hashrate_chg_30d": round((1.29e21 / 1.0e21 - 1) * 100, 1),
                   "height": 926582, "halving_height": 1050000, "halving_blocks_left": 123418,
                   "halving_eta": 1766100000 + (1050000 - 927360) * 598}, btc
    # A feed that did not answer leaves its fields out; nothing is filled in.
    part = OC.parse_btc_network(None, {"difficultyChange": -3.1, "estimatedRetargetDate": 1766100000}, None)
    assert part == {"diff_change": -3.1, "diff_eta": 1766100000}, part


def test_the_next_halving_is_counted_from_the_chains_own_height():
    """The height is the next retarget's less the blocks left to it; the next halving is the next multiple of 210,000
    ABOVE it (on a halving's own block, that halving is done); its date is the retarget's date plus the blocks from
    there at the feed's recent time a block. Without those fields nothing is guessed."""
    def net(**kw):
        return OC.parse_btc_network(None, dict({"difficultyChange": 1.0, "estimatedRetargetDate": 1766100000,
                                                "remainingBlocks": 100, "nextRetargetHeight": 840100, "timeAvg": 600000},
                                               **kw), None)
    on = net()                                                     # height 840,000: the 2024 halving's own block
    assert on["height"] == 840000 and on["halving_height"] == 1050000 and on["halving_blocks_left"] == 210000
    assert on["halving_eta"] == 1766100000 + (1050000 - 840100) * 600
    just = net(nextRetargetHeight=1050099)                         # one block short of 1,050,000
    assert just["height"] == 1049999 and just["halving_height"] == 1050000 and just["halving_blocks_left"] == 1
    assert "halving_eta" not in net(timeAvg=None) and net(timeAvg=None)["halving_height"] == 1050000
    assert "halving_eta" not in net(timeAvg=5000)                  # five seconds a block is not a pace to trust
    bare = net(nextRetargetHeight=None)
    assert "height" not in bare and "halving_height" not in bare and bare["diff_blocks_left"] == 100.0
    assert "height" not in net(remainingBlocks=900000)             # more blocks left than the height: nonsense


#: How long a slow feed takes in these tests: just over what the build calls slow.
SLOW_TAKES = B.ONCHAIN_SLOW_S + 1
#: A time cap the first two slow feeds use up.
CAP = 2 * SLOW_TAKES - 1


def test_the_apps_are_the_apps_and_a_tokens_versions_add_up():
    apps = OC.parse_protocols(PROTOCOLS)
    # An exchange's own wallets and a whole chain are not apps; an app with nothing locked is not listed.
    assert [a["name"] for a in apps] == ["Aave V3", "Lido", "Aave V2", "Odd <b>App</b>"], apps
    assert apps[0]["sym"] == "AAVE" and apps[0]["chains"] == ["Ethereum", "Arbitrum", "Base"]
    assert apps[3]["gecko_id"] is None                               # an id CoinGecko could never have
    assert OC.parse_protocols({"error": 1}) == []
    board = B.onchain_board({"chains": [], "protocols": apps}, ["aave", "lido-dao", "bitcoin"], apps_shown=2)
    assert [a["name"] for a in board["apps"]] == ["Aave V3", "Lido"] and "protocols" not in board
    aave = board["app_by_coin"]["aave"]
    # Aave V3 and V2 share the AAVE token: summed, and the week's move worked back from each version's own.
    then_7d = 3.0e10 / 1.10 + 1.0e9 / 0.50
    assert aave["tvl"] == 31_000_000_000 and aave["apps"] == ["Aave V3", "Aave V2"] and aave["rank"] == 1
    assert aave["chg_7d"] == round((3.1e10 / then_7d - 1) * 100, 2)
    assert aave["chg_1d"] == round((3.1e10 / (3.0e10 / 1.01 + 1.0e9) - 1) * 100, 2)   # V2 had no day's move
    assert board["app_by_coin"]["lido-dao"]["rank"] == 2 and "bitcoin" not in board["app_by_coin"]


def test_leverage_is_read_market_by_market_and_matched_to_the_larger_coin():
    perps = OC.parse_perps(PERPS)
    # By open interest in dollars: BTC 30,000 × $90,000, ETH 500,000 × $3,000, a thousand-PEPE market as PEPE.
    assert [p["sym"] for p in perps] == ["BTC", "ETH", "PEPE"], perps
    assert perps[0] == {"sym": "BTC", "funding_apr": 10.95, "oi_usd": 2_700_000_000, "vol_24h": 2e9}
    assert perps[1]["funding_apr"] == -17.52 and perps[2]["oi_usd"] == 400_000_000
    assert OC.parse_perps({"universe": []}) == [] and OC.parse_perps([{}, "x"]) == []
    coins = [{"id": "fake-btc", "sym": "btc", "rank": 900}, {"id": "bitcoin", "sym": "btc", "rank": 1},
             {"id": "pepe", "sym": "pepe", "rank": 40}, {"id": "small-eth", "sym": "eth", "rank": 300}]
    board = B.onchain_board({"perps": perps}, [c["id"] for c in coins], coins=coins)
    # The larger coin owns its ticker; a coin past the top 150 is never matched by symbol alone.
    assert set(board["perp_by_coin"]) == {"bitcoin", "pepe"}, board["perp_by_coin"]
    assert board["perp_by_coin"]["bitcoin"] == {"funding_apr": 10.95, "oi_usd": 2_700_000_000, "vol_24h": 2e9}
    assert [p["sym"] for p in board["perps"]] == ["BTC", "ETH", "PEPE"]


def test_a_post_is_cached_and_a_dead_host_answers_with_the_last_copy():
    import urllib.error
    calls = []

    class _Resp:
        def __init__(self, text):
            self.text = text

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self.text.encode()

    def opener(answer):
        def urlopen(req, timeout=None):
            calls.append((req.full_url, req.data))
            if isinstance(answer, Exception):
                raise answer
            return _Resp(answer)
        return urlopen

    saved = (OC.CACHE_DIR, OC.urllib.request.urlopen)
    with tempfile.TemporaryDirectory() as d:
        OC.CACHE_DIR = Path(d)
        try:
            OC.urllib.request.urlopen = opener('[{"universe": []}, []]')
            assert OC.fetch_perps() == [{"universe": []}, []] and calls[0][1] == b'{"type": "metaAndAssetCtxs"}'
            assert OC.fetch_perps() == [{"universe": []}, []] and len(calls) == 1          # fresh: no second call
            OC.urllib.request.urlopen = opener(urllib.error.URLError("refused"))
            assert OC.fetch_perps(ttl=0) == [{"universe": []}, []] and len(calls) == 2     # dead host: last copy
            (Path(d) / "hl_perps.json").unlink()
            try:
                OC.fetch_perps(ttl=0)
            except DataUnavailable:
                pass
            else:
                raise AssertionError("no copy and no answer, yet no error")
            OC.urllib.request.urlopen = opener("<html>busy</html>")
            try:
                OC.fetch_perps(ttl=0)
            except DataUnavailable:
                pass
            else:
                raise AssertionError("a page that is not JSON was taken as the answer")
            assert not (Path(d) / "hl_perps.json").exists()                               # and never cached
        finally:
            OC.CACHE_DIR, OC.urllib.request.urlopen = saved


class _Clock:
    """A clock the gather reads, so resting and the time cap are tested without waiting."""

    def __init__(self, t):
        self.t = t

    def time(self):
        return self.t


def _fetchers(asked, fail=(), slow=(), clock=None):
    answers = {"chains": CHAINS, "stables": STABLES, "dexs": DEXS, "fees": FEES, "difficulty": DIFFICULTY,
               "hashrate": HASHRATE, "protocols": PROTOCOLS, "perps": PERPS}

    def make(key):
        def fetch(*args):
            asked.append(key if not args else f"{key} {args[0]}")
            if clock is not None and key in slow:
                clock.t += SLOW_TAKES
            if key in fail:
                raise DataUnavailable(f"{key}: 503")
            return _history(40) if key == "history" else answers[key]
        return fetch
    return {k: make(k) for k in ("chains", "history", "stables", "dexs", "fees", "difficulty", "hashrate", "protocols",
                                 "perps")}


def test_each_feed_keeps_its_last_good_copy_and_a_failing_one_rests():
    clock = _Clock(1_766_000_000.0)
    real = B.time
    B.time = clock
    try:
        state, asked = {}, []
        errors = {}
        got = B.gather_onchain(state, errors, _fetchers(asked))
        assert errors == {}, errors
        assert [c["name"] for c in got["chains"]][:3] == ["Ethereum", "Solana", "BSC"]
        assert got["chains"][0]["chg_7d"] is not None                 # the history read joined its chain
        assert sum(a.startswith("history ") for a in asked) == B.ONCHAIN_HISTORY_BUDGET
        assert got["stables"]["total"] > 0 and got["dexs"]["total_24h"] == 1.9e10 and got["btc"]["fee_fast"] == 4.0

        # Five minutes on, every answer is still fresh: nothing is asked again but the histories still due.
        clock.t += 300
        asked.clear()
        B.gather_onchain(state, {}, _fetchers(asked))
        assert all(a.startswith("history ") for a in asked), asked

        # An hour on, DefiLlama's stablecoins fail: the page keeps the last copy, the error is on the board, the feed
        # rests, and the remaining chains' histories are asked (the first three are kept six hours).
        clock.t += 3600
        asked.clear()
        errors = {}
        got = B.gather_onchain(state, errors, _fetchers(asked, fail=("stables",)))
        assert got["stables"].get("total") == 1.86e11 + 7.6e10 + 1e9, got["stables"]
        assert "503" in errors.get("onchain", {}).get("stables", ""), errors
        assert not any(a.startswith("history ") for a in asked), asked     # all five read an hour ago

        # Five minutes on, it is resting: not asked, and the board still says why.
        clock.t += 300
        asked.clear()
        errors = {}
        B.gather_onchain(state, errors, _fetchers(asked))
        assert "stables" not in asked, asked
        assert errors.get("onchain", {}).get("stables", "").startswith("resting 25 min more: DataUnavailable"), errors
        assert not any(a.startswith("history ") for a in asked)       # every chain read within six hours

        # Half an hour after the failure it is asked again.
        clock.t += B.ONCHAIN_REST_S
        asked.clear()
        errors = {}
        B.gather_onchain(state, errors, _fetchers(asked))
        assert "stables" in asked and errors == {}, (asked, errors)
    finally:
        B.time = real


def test_a_slow_feed_rests_and_the_gather_stops_at_its_time_cap():
    clock = _Clock(1_766_000_000.0)
    real = B.time
    B.time = clock
    try:
        state, asked, errors = {}, [], {}
        B.gather_onchain(state, errors, _fetchers(asked, slow=("fees",), clock=clock))
        assert "fees" in asked and errors == {}
        # Bitcoin's block is due again after ten minutes; mempool.space's fees answered slowly and rest half an
        # hour: not asked, the board says why, and the last fee stays on the page beside the fresh numbers.
        clock.t += 700
        asked.clear()
        errors = {}
        B.gather_onchain(state, errors, _fetchers(asked, clock=clock))
        assert "fees" not in asked and "difficulty" in asked, asked
        assert "answered in 9 s" in errors.get("onchain", {}).get("fees", ""), errors
        assert state["onchain"]["btc"].get("fee_fast") == 4.0 and state["onchain"]["btc"]["hashrate_eh"] == 1310.0
        # Past two hours without a fee, the fee drops off rather than standing as if fresh.
        clock.t += 7200
        B.gather_onchain(state, {}, {**_fetchers([], clock=clock), "fees": lambda: (_ for _ in ()).throw(OSError("down"))})
        assert "fee_fast" not in state["onchain"]["btc"] and state["onchain"]["btc"]["hashrate_eh"] == 1310.0

        # A run whose first feeds take the whole cap asks nothing after them.
        state, asked, errors = {}, [], {}
        saved = B.ONCHAIN_TIME_S
        B.ONCHAIN_TIME_S = CAP
        try:
            got = B.gather_onchain(state, errors, _fetchers(asked, slow=("chains", "history"), clock=clock))
        finally:
            B.ONCHAIN_TIME_S = saved
        assert asked == ["chains", "history Ethereum"], asked
        assert got["stables"] == {} and got["btc"] == {}
    finally:
        B.time = real


def test_the_board_carries_the_onchain_block_and_credits_its_sources():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        saved = (B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH)
        B.STATE_DIR, B.DAILY_DIR = d / "state", d / "state" / "daily"
        B.STATE_PATH, B.RECORD_PATH = B.STATE_DIR / "state.json", B.STATE_DIR / "record.json"
        B.STATE_DIR.mkdir(parents=True)
        try:
            board = B.build(now=time.time(), list_rows=[], side={"global": {}, "trending": [], "fng": [], "news": []},
                            fetch_cb=lambda *a, **k: [], fetch_cg=lambda *a, **k: {}, fetch_onchain=_fetchers([]))
        finally:
            B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH = saved
    oc = board["onchain"]
    assert oc["chains"][0]["name"] == "Ethereum" and oc["btc"]["hashrate_eh"] == 1310.0
    assert oc["apps"][0]["name"] == "Aave V3" and "protocols" not in oc and oc["app_by_coin"] == {}   # no coins listed
    assert oc["perps"][0]["sym"] == "BTC" and oc["perp_by_coin"] == {}
    assert board["attribution"]["onchain"] == ["DefiLlama", "mempool.space", "Hyperliquid"], board["attribution"]
    assert "onchain" not in board["errors"], board["errors"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
