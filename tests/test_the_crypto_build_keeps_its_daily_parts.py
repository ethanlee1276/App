"""The crypto build's daily work (crypto_build.py): the owner, 15 December 2026 — "rank them by market cap ... let
people filter through that ... any coin they want to, whether it's on the Ethereum network, Solana network, Bitcoin
... a report for each coin that can refresh every single day".

What is held here, offline, with CoinGecko's answers as fixtures:
  * each coin's networks and sectors come from CoinGecko's own categories — only ids its list carries are asked
    for, two a run, each kept a day, and a refusal keeps yesterday's members and asks again in half a day;
  * the search index is the list's own coins and then CoinGecko's next pages, one page a run, each kept a day,
    with no coin twice;
  * weeks run Monday to Sunday, and a coin with closes only keeps no invented open, high or low;
  * history that stopped at the old 900-day cap goes on back once the cap is raised;
  * a coin's board, long view, outlook and report are worked out once per new day and when backfilled history
    arrives, not every run, and each outlook is logged once per candle it read;
  * the altcoin season index is the list's own coins against Bitcoin over 90 clean days;
  * after midnight nothing reads a coin's 23:30 price as the day's close: the day's records stop at the day before
    yesterday, and the list's momentum moves to each coin's real close as its candles come in.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import crypto_build as B                              # noqa: E402
from engine import cryptomood as MD                   # noqa: E402
from engine.sources import coins as C                 # noqa: E402
from engine.sources.fetch import DataUnavailable      # noqa: E402

DAY = 86400
MONDAY = 1704067200                                   # Monday 1 January 2024


class _State:
    """Point the build's private store at a temporary folder for one test."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.saved = (B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH)
        B.STATE_DIR, B.DAILY_DIR = d / "state", d / "state" / "daily"
        B.STATE_PATH, B.RECORD_PATH = B.STATE_DIR / "state.json", B.STATE_DIR / "record.json"
        B.STATE_DIR.mkdir(parents=True)
        return d

    def __exit__(self, *exc):
        B.STATE_DIR, B.DAILY_DIR, B.STATE_PATH, B.RECORD_PATH = self.saved
        self.tmp.cleanup()


def _market(cid, rank, img=True):
    return {"id": cid, "symbol": cid[:4], "name": cid.title(), "current_price": 1.0 + rank,
            "market_cap": 1e9 / rank, "market_cap_rank": rank,
            "image": f"https://coin-images.coingecko.com/coins/images/{rank}/large/{cid}.png?1" if img else "",
            "price_change_percentage_24h_in_currency": 1.234, "price_change_percentage_7d_in_currency": -2.5}


def test_networks_and_sectors_come_from_coingeckos_own_categories():
    asked = []
    listing = [{"category_id": "ethereum-ecosystem", "name": "Ethereum Ecosystem"},
               {"category_id": "solana-ecosystem", "name": "Solana Ecosystem"},
               {"category_id": "bnb-chain-ecosystem", "name": "BNB Chain Ecosystem"},
               {"category_id": "meme-token", "name": "Meme"}]

    def fetch_cat(cat_id):
        asked.append(cat_id)
        if cat_id == "meme-token":
            raise DataUnavailable("429 too many requests")
        return [_market({"ethereum-ecosystem": "uniswap", "solana-ecosystem": "jupiter",
                         "bnb-chain-ecosystem": "pancakeswap"}[cat_id], 5)] + [_market("tether", 3)]
    with _State():
        state, errors = {}, {}
        now = 1_765_000_000
        got = {}
        for run in range(3):
            got = B.refresh_categories(state, errors, now + run * 300, lambda: listing, fetch_cat)
        # Only ids CoinGecko's list carries were asked for — BNB Chain by its second candidate id — two a run.
        assert asked == ["ethereum-ecosystem", "solana-ecosystem", "bnb-chain-ecosystem", "meme-token"], asked
        assert got["uniswap"] == ["Ethereum"] and got["jupiter"] == ["Solana"] and got["pancakeswap"] == ["BNB Chain"]
        assert got["tether"] == ["Ethereum", "Solana", "BNB Chain"]
        assert "Memes" in errors["categories"]
        # Kept a day: the next run asks for nothing; the refused one is asked again half a day on.
        asked.clear()
        B.refresh_categories(state, {}, now + 1200, lambda: listing, fetch_cat)
        assert asked == []
        B.refresh_categories(state, {}, now + 600 + B.CAT_EVERY_S / 2, lambda: listing, fetch_cat)
        assert asked == ["meme-token"]


def test_the_search_index_reaches_past_the_list_one_page_a_run():
    pages = {2: [_market("coin-a", 251), _market("coin-b", 252, img=False)], 3: [_market("coin-c", 501)]}
    asked = []

    def fetch_page(page):
        asked.append(page)
        if page not in pages:
            raise DataUnavailable("no page")
        return pages[page]
    listed = C.parse_markets([_market("bitcoin", 1), _market("ethereum", 2)])
    saved = B.INDEX_PAGES
    B.INDEX_PAGES = 3                                    # pages 2 and 3 past the list, for the fixture
    try:
        _index_runs(listed, pages, asked, fetch_page)
    finally:
        B.INDEX_PAGES = saved


def _index_runs(listed, pages, asked, fetch_page):
    with _State():
        now = 1_765_000_000
        idx = None
        for run in range(2):
            idx = B.refresh_index(listed, {}, now + run * 300, fetch_page)
        assert asked == [2, 3] and idx["fresh"]
        ids = [r[0] for r in idx["coins"]]
        assert ids == ["bitcoin", "ethereum", "coin-a", "coin-b", "coin-c"]
        a = dict(zip(idx["fields"], idx["coins"][2]))
        assert a["img"] == "251/large/coin-a.png?1" and idx["img_base"] + a["img"] == pages[2][0]["image"]
        assert dict(zip(idx["fields"], idx["coins"][3]))["img"] is None
        assert a["chg_24h"] == 1.23 and a["rank"] == 251
        # The same day: no page asked for again, and the document says nothing came in.
        again = B.refresh_index(listed, {}, now + 900, lambda p: (_ for _ in ()).throw(AssertionError(p)))
        assert again["fresh"] is False and [r[0] for r in again["coins"]] == [r[0] for r in idx["coins"]]
        # A day on, the oldest page first.
        asked.clear()
        B.refresh_index(listed, {}, now + B.INDEX_EVERY_S + 1, fetch_page)
        assert asked == [2]


def test_weeks_run_monday_to_sunday_and_closes_stay_closes():
    rows = [[MONDAY + k * DAY, 10.0 + k, 12.0 + k, 9.0 + k, 11.0 + k, 100.0] for k in range(10)]
    wk = B.weekly_rows(rows)
    assert [w[0] for w in wk] == [MONDAY, MONDAY + 7 * DAY]
    assert wk[0] == [MONDAY, 10.0, 18.0, 9.0, 17.0, 700.0] and wk[1][4] == 20.0
    bare = B.weekly_rows([[MONDAY + k * DAY, None, None, None, 5.0 + k, None] for k in range(9)])
    assert bare[0] == [MONDAY, None, None, None, 11.0, None]


def test_history_cut_at_the_old_cap_goes_on_back():
    with _State():
        state = {"candles": {"bitcoin": {"source": "coinbase", "full_page": True, "deep_done": True, "at": 0}},
                 "products": {}}
        B.refresh_candles([], state, {}, 1_765_000_000)
        assert "deep_done" not in state["candles"]["bitcoin"] and state["deep_v"] == B.DEEP_VERSION
        state["candles"]["bitcoin"]["deep_done"] = True
        B.refresh_candles([], state, {}, 1_765_000_300)
        assert state["candles"]["bitcoin"]["deep_done"] is True          # once only


def test_a_history_cut_by_a_day_on_coingecko_comes_back_once_after_the_deploy():
    """Before 16 December 2026, a coin moved to CoinGecko for a day came back on Coinbase from a single page of 300
    days, its history marked done, and never asked for more. The box's state was written under DEEP_VERSION 2: the
    first run after the deploy has each Coinbase coin ask once for the candles behind its first, so a coin cut so
    has its history again, and a coin whose history is whole hears that there is none."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 10 * 3600
    truth = _rows(1800, 0.001, midnight + DAY)
    whole = _rows(500, 0.001, midnight + DAY, seed=5)
    asked = []

    def fetch_cb(product, start=None, end=None):
        rows = truth if product == "CUT-USD" else whole
        asked.append((product, start is not None))
        got = rows[-300:] if start is None else [r for r in rows if start <= r[0] <= end]
        return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(got)]

    coins = [{"id": "cut", "sym": "CUT", "name": "Cut", "price": truth[-1][4]},
             {"id": "whole", "sym": "WHOLE", "name": "Whole", "price": whole[-1][4]}]
    with _State():
        B._write(B._store_path("cut"), {"source": "coinbase", "product": "CUT-USD", "rows": truth[-300:], "at": now})
        B._write(B._store_path("whole"), {"source": "coinbase", "product": "WHOLE-USD", "rows": whole, "at": now})
        state = {"products": {"CUT": "CUT-USD", "WHOLE": "WHOLE-USD"}, "deep_v": 2, "candles": {
            cid: {"at": now, "source": "coinbase", "product": f"{cid.upper()}-USD", "full_page": True,
                  "deep_done": True} for cid in ("cut", "whole")}}
        for k in range(8):
            got = B.refresh_candles(coins, state, {}, now + 300 * k, fetch_cb=fetch_cb)
        assert got["cut"]["rows"] == truth, "its history is back"
        assert got["whole"]["rows"] == whole and asked.count(("WHOLE-USD", True)) == 1, "one ask, and none behind"
        assert state["candles"]["cut"]["deep_done"] and state["candles"]["whole"]["deep_done"]


def _rows(n, drift, t_end, vol=0.02, seed=1):
    import random
    rnd = random.Random(seed)
    p, out = 100.0, []
    for k in range(n):
        o = p
        p *= math.exp(drift + rnd.gauss(0, vol))
        out.append([t_end - (n - k) * DAY, o, max(o, p) * 1.01, min(o, p) * 0.99, p, 1000.0])
    return out


def test_the_daily_parts_are_worked_out_once_per_new_day_and_logged_once():
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(700, 0.001, today + DAY)}, "ethereum": {"rows": _rows(700, -0.001, today + DAY, seed=2)},
              "tether": {"rows": [[today - (400 - k) * DAY, 1.0, 1.0, 1.0, 1.0, 1.0] for k in range(400)]}}
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"},
             {"id": "tether", "sym": "USDT", "name": "Tether"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin", "tether": "stable"}
    with _State():
        reads = {}
        tables, rec = B.tables_for(stores, kinds, now)
        market = B.market_context(coins, stores, kinds, {"fng": [{"t": 1, "value": 40, "label": "Fear"}]}, now)
        assert market["fng"] == {"value": 40, "label": "Fear"} and "btc_up" in market
        parts = B.daily_parts(coins, stores, kinds, reads, tables, rec, market, now)
        assert parts["tether"] == {"day": today - DAY, "n": 400 // B.PARTS_STEP, "tech": None, "cycle": None,
                                   "risk": None, "mood": None, "outlook": None, "report": None}
        # Each coin's own Fear & Greed rides its part: the day's score out of 100, its band, the parts it was made
        # of, and its last 90 days.
        for cid in ("bitcoin", "ethereum"):
            mood = parts[cid]["mood"]
            assert mood["day"] == today - DAY and 0 <= mood["score"] <= 100 and len(mood["hist"]) == MD.HIST_DAYS
            assert mood["band"] == MD.band(mood["score"])[0] and {"mom", "rsi", "vol"} <= set(mood["parts"])
            assert parts[cid]["risk"]["vol_x"] == 1.0                   # a flat volume: the day is a usual day
        assert parts["bitcoin"]["tech"]["label"] and parts["bitcoin"]["outlook"]["h"]["7"]["p"] > 0
        # How each coin moves: Bitcoin is not measured against itself; Ethereum is, over the same days.
        assert parts["bitcoin"]["risk"]["btc_corr"] is None and parts["bitcoin"]["risk"]["vol_30"] > 0
        assert -1 <= parts["ethereum"]["risk"]["btc_corr"] <= 1 and parts["ethereum"]["risk"]["monthly"]["months"]
        assert parts["bitcoin"]["report"]["date"] == B.dt.datetime.utcfromtimestamp(today).strftime("%Y-%m-%d")
        state = {}
        live = B.log_and_grade(parts, stores, now, state)
        assert live["logged"] == 2 and state["logged_t"] == {"bitcoin": today - DAY, "ethereum": today - DAY}
        # The next run, the same day: nothing worked out again, nothing logged twice.
        stamp = (B.STATE_DIR / "parts.json").stat().st_mtime_ns
        parts2 = B.daily_parts(coins, stores, kinds, reads, tables, rec, market, now + 300)
        assert (B.STATE_DIR / "parts.json").stat().st_mtime_ns == stamp and parts2 == parts
        assert B.log_and_grade(parts2, stores, now + 300, state)["logged"] == 2
        log = (B.STATE_DIR / "outlook_log.jsonl").read_text().splitlines()
        assert len(log) == 2 and {json.loads(x)["c"] for x in log} == {"bitcoin", "ethereum"}
        # A part kept from before the coins' own Fear & Greed came in: worked out again once, the same day, then left.
        kept = json.loads((B.STATE_DIR / "parts.json").read_text())
        kept["bitcoin"].pop("mood")
        (B.STATE_DIR / "parts.json").write_text(json.dumps(kept))
        assert B.daily_parts(coins, stores, kinds, reads, tables, rec, market, now + 400) == parts
        stamp = (B.STATE_DIR / "parts.json").stat().st_mtime_ns
        assert B.daily_parts(coins, stores, kinds, reads, tables, rec, market, now + 500) == parts
        assert (B.STATE_DIR / "parts.json").stat().st_mtime_ns == stamp
        # A new day's candle: worked out again, and the report knows what it said yesterday.
        nxt = {cid: {"rows": s["rows"] + [[today, 1.0, 1.0, 1.0, s["rows"][-1][4] * 1.01, 1.0]]}
               for cid, s in stores.items()}
        parts3 = B.daily_parts(coins, nxt, kinds, reads, tables, rec, market, now + DAY)
        assert parts3["bitcoin"]["day"] == today and parts3["bitcoin"]["report"]["changed"]
        assert B.log_and_grade(parts3, nxt, now + DAY, state)["logged"] == 4
        # Older history backfilled the same day: worked out again (the long view needs it), and "since yesterday"
        # still speaks of yesterday's report, not of this morning's first pass.
        longer = dict(nxt, bitcoin={"rows": _rows(300, 0.0, nxt["bitcoin"]["rows"][0][0], seed=9) + nxt["bitcoin"]["rows"]})
        first_changed = parts3["bitcoin"]["report"]["changed"]
        parts4 = B.daily_parts(coins, longer, kinds, reads, tables, rec, market, now + DAY + 300)
        assert parts4["bitcoin"]["n"] == len(longer["bitcoin"]["rows"]) // B.PARTS_STEP != parts3["bitcoin"]["n"]
        assert parts4["bitcoin"]["cycle"]["days"] == parts3["bitcoin"]["cycle"]["days"] + 300
        assert parts4["bitcoin"]["report"]["changed"] == first_changed
        # A coin off the list leaves the parts with it.
        assert set(B.daily_parts(coins[:1], nxt, kinds, reads, tables, rec, market, now + DAY)) == {"bitcoin"}


def test_momentum_is_ranked_over_the_lists_own_coins_once_a_day():
    """The momentum rule (engine/cryptomomentum) over the list's real coins only, worked out once a UTC day and kept:
    the record over their complete days, and each coin's place now; a dollar coin, or a coin off the list, takes no
    place. The next day it is worked out again."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {f"c{i:02d}": {"rows": _rows(400, -0.004 + 0.0008 * i, today + DAY, vol=0.01, seed=i)} for i in range(12)}
    stores["usd"] = {"rows": [[today - (400 - k) * DAY, 1.0, 1.0, 1.0, 1.0, 1.0] for k in range(400)]}
    stores["gone"] = {"rows": _rows(400, 0.01, today + DAY, seed=99)}             # held, but off today's list
    kinds = dict({f"c{i:02d}": "coin" for i in range(12)}, usd="stable")
    with _State():
        got = B.momentum_for(stores, kinds, now)
        ranks, rec = got["ranks"], got["record"]
        assert set(ranks) == {f"c{i:02d}" for i in range(12)}                     # no dollar coin, no coin off the list
        assert rec["weeks"] > 40 and rec["coins"] == 12.0 and rec["built_at"] == int(now)
        # Ranked on the complete days: today's partial candle (the store's last row) is not read.
        c11 = [r for r in stores["c11"]["rows"] if r[0] < today]
        assert ranks["c11"]["r"] == round((c11[-1][4] / c11[-22][4] - 1) * 100, 2)
        stamp = (B.STATE_DIR / "momentum.json").stat().st_mtime_ns
        assert B.momentum_for(stores, kinds, now + 600) == got                     # the same day: kept, not redone
        assert (B.STATE_DIR / "momentum.json").stat().st_mtime_ns == stamp
        nxt = {cid: {"rows": s["rows"] + [[today + DAY, 1.0, 1.0, 1.0, s["rows"][-1][4] * 1.02, 1.0]]}
               for cid, s in stores.items()}
        again = B.momentum_for(nxt, kinds, now + DAY)
        assert again["record"]["built_at"] == int(now + DAY)                       # a new day: worked out again
        assert B.momentum_for({}, {}, now + 2 * DAY) == {"record": None, "ranks": {}}


def test_the_altcoin_season_index_is_the_lists_own_coins_against_bitcoin():
    now = 1_765_000_000
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(120, 0.0, today, vol=0.0)}}
    coins = [{"id": "bitcoin"}]
    kinds = {"bitcoin": "coin"}
    for k in range(30):
        cid = f"c{k}"
        stores[cid] = {"rows": _rows(120, 0.002 if k < 24 else -0.002, today, vol=0.0)}
        coins.append({"id": cid})
        kinds[cid] = "coin"
    stores["gappy"] = {"rows": _rows(120, 0.01, today, vol=0.0)[::2]}         # a gap: no clean 90-day move
    coins.append({"id": "gappy"})
    kinds["gappy"] = "coin"
    alt = B.market_context(coins, stores, kinds, {}, now)["altseason"]
    assert alt["of"] == 30 and alt["beat"] == 24 and alt["index"] == 80 and alt["label"] == "Altcoin season"



def test_a_day_counts_as_closed_once_its_candles_were_fetched_after_it_ended():
    """A store fetched at 23:30 holds that day's candle as it stood at 23:30. The first run after midnight used to
    take it as the close: most coins' day-D board, outlook and report — and the day's line in the live log — read a
    price from before the day ended, and were never worked out again that day (16 December 2026). Now a coin's day
    is closed for it only once its candles were fetched after the day ended, and a coin whose close lands before
    Bitcoin's waits for Bitcoin's, so its outlook still reads the market's trend that day."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    late = today + DAY - 1800                                # 23:30, the day still being made
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    full = {"bitcoin": _rows(701, 0.001, today + DAY), "ethereum": _rows(701, -0.001, today + DAY, seed=2)}
    # At 23:30: every day to yesterday closed, and today's candle 2% short of where it will close.
    at_2330 = {cid: [list(r) for r in rows] for cid, rows in full.items()}
    for rows in at_2330.values():
        rows[-1][4] = rows[-1][4] / 1.02
    stores = {cid: {"rows": rows, "at": late} for cid, rows in at_2330.items()}
    with _State():
        tables, rec = B.tables_for(stores, kinds, now)
        market = {"fng": {"value": 40, "label": "Fear"}}
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, market, late)
        assert parts["ethereum"]["day"] == today - DAY
        state = {}
        B.log_and_grade(parts, stores, late, state)
        # Ten past midnight, nothing fetched since 23:30: the coins stay on yesterday, nothing is logged for today.
        after = today + DAY + 600
        assert B.daily_parts(coins, stores, kinds, {}, tables, rec, market, after) == parts
        assert B.closed(stores["ethereum"], after)[-1][0] == today - DAY
        B.log_and_grade(parts, stores, after, state)
        assert state["logged_t"] == {"bitcoin": today - DAY, "ethereum": today - DAY}
        # Ethereum's candles come in at 00:20, Bitcoin's not yet: Ethereum waits for Bitcoin's close.
        stores["ethereum"] = {"rows": full["ethereum"], "at": today + DAY + 1200}
        parts2 = B.daily_parts(coins, stores, kinds, {}, tables, rec, market, today + DAY + 1200)
        assert parts2["ethereum"]["day"] == today - DAY
        # Bitcoin's come in at 00:25: both move to the day just ended, on its real close, with an outlook each.
        stores["bitcoin"] = {"rows": full["bitcoin"], "at": today + DAY + 1500}
        parts3 = B.daily_parts(coins, stores, kinds, {}, tables, rec, market, today + DAY + 1500)
        for cid in ("bitcoin", "ethereum"):
            assert parts3[cid]["day"] == today, cid
            assert parts3[cid]["outlook"]["price"] == full[cid][-1][4], cid
        B.log_and_grade(parts3, stores, today + DAY + 1500, state)
        log = [json.loads(x) for x in (B.STATE_DIR / "outlook_log.jsonl").read_text().splitlines()]
        today_lines = [ln for ln in log if ln["t"] == today]
        assert sorted(ln["c"] for ln in today_lines) == ["bitcoin", "ethereum"]
        assert {ln["c"]: ln["x"] for ln in today_lines} == {cid: full[cid][-1][4] for cid in full}
        # A store written before the stamp (no "at") is read by the clock, as it always was.
        assert B.closed({"rows": full["bitcoin"]}, today + DAY + 60)[-1][0] == today
        assert B.closed(None, now) == []


def test_an_outlook_is_logged_and_graded_once_however_the_run_ends():
    """The day's outlooks are appended before the state that says so is saved, at the end of the run. A run stopped
    in between (the launcher's 280-second limit, a feed that throws later on) or a second build alongside found the
    same outlooks fresh and appended them again, and the live record counted those days twice. An outlook already in
    the log is not appended again, and a log that already holds one twice is graded once."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(700, 0.001, today + DAY)},
              "ethereum": {"rows": _rows(700, -0.001, today + DAY, seed=2)}}
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    with _State():
        tables, rec = B.tables_for(stores, kinds, now)
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, now)
        assert B.log_and_grade(parts, stores, now, {})["logged"] == 2
        # The run was stopped before its state was saved: the next run starts from the state before the append.
        assert B.log_and_grade(parts, stores, now + 300, {})["logged"] == 2
        path = B.STATE_DIR / "outlook_log.jsonl"
        assert len(path.read_text().splitlines()) == 2
        # A log from before this fix, holding a day twice, and a week of closes to grade it on.
        path.write_text(path.read_text() * 2)
        later = {cid: {"rows": s["rows"] + [[today + k * DAY, 1.0, 1.0, 1.0, s["rows"][-1][4] * (1 + k / 100), 1.0]
                                            for k in range(0, 9)]} for cid, s in stores.items()}
        live = B.log_and_grade({}, later, now + 9 * DAY, {})
        assert live["logged"] == 2 and live["by_h"]["7"]["n"] == 2 and live["by_h"]["1"]["n"] == 2


class _Spy:
    """Record what the build hands each of the records' engines: each coin's newest day."""

    def __init__(self):
        self.seen, self.saved = {}, []

    def __enter__(self):
        newest = lambda rows: int(rows[-1][0]) if rows else None
        spies = [
            (B.R, "samples", "read", lambda rows, *a, **k: {"one": newest(rows)}),
            (B.O, "build", "tables", lambda coins, btc, *a, **k: dict({c: newest(r) for c, r in coins.items()},
                                                                      _btc=newest(btc))),
            (B.MD, "record", "mood", lambda coins, *a, **k: {c: newest(r) for c, r in coins.items()}),
            (B.MM, "record", "momentum", lambda coins, *a, **k: {c: newest(r) for c, r in coins.items()}),
            (B.Y, "altseason", "market", lambda moves, btc_move, *a, **k: {"btc_move": btc_move,
                                                                            "moves": dict(moves)}),
        ]
        for mod, name, label, pick in spies:
            fn = getattr(mod, name)
            self.saved.append((mod, name, fn))

            def wrapped(*a, _fn=fn, _label=label, _pick=pick, **k):
                self.seen.setdefault(_label, []).append(_pick(*a, **k))
                return _fn(*a, **k)
            setattr(mod, name, wrapped)
        return self

    def __exit__(self, *exc):
        for mod, name, fn in self.saved:
            setattr(mod, name, fn)


def test_the_lists_momentum_and_the_days_records_read_real_closes_after_midnight():
    """The first run after midnight works out the day's records (the read's record, the outlook's tables, the coins'
    own Fear & Greed record, momentum's record and the list's momentum ranking) and kept them all day, when most
    coins' candles had not been fetched since midnight: their newest row is the day's candle as it stood at 23:30.
    That price was read as the day's close all day, up to twelve hours early for a CoinGecko coin, and the market
    read took it until each coin's fetch (16 December 2026). The records now stop at the day before yesterday, which
    every coin has closed; the market read takes each coin's closed days; and the list's momentum is ranked every
    run on each coin's newest closed day, so it moves to the real close when the candles come in."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY                  # 00:00, the day after D
    d = midnight - DAY                                              # D, the day that just ended
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(11)]
    kinds = {cid: "coin" for cid in ids}
    coins = [{"id": cid} for cid in ids]
    full = {cid: _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1) for i, cid in enumerate(ids)}
    assert all(rows[-1][0] == d for rows in full.values())
    # Bitcoin's closes sit at 100 for 200 days, then 101 on D - 1 and 102 on D: above its 200-day average on either
    # close, below it on its 23:30 price (98.08).
    for r in full["bitcoin"][-201:]:
        r[1:5] = [100.0, 100.0, 100.0, 100.0]
    full["bitcoin"][-2][2:5] = [101.0, 100.0, 101.0]
    full["bitcoin"][-1][2:5] = [102.0, 100.0, 102.0]
    # At 23:30 on D, each coin's newest candle was 4% off where D closed, some above and some below.
    snap = {}
    for i, (cid, rows) in enumerate(full.items()):
        snap[cid] = [list(r) for r in rows]
        snap[cid][-1][4] *= 1.04 if i % 2 else 1 / 1.04
    stores = {cid: {"rows": rows, "at": midnight - 1800} for cid, rows in snap.items()}
    # One coin's candles came in at 00:02, with D's real close: its own reads take D, and the records still stop at
    # D - 1 with every other coin's.
    stores["c00"] = {"rows": full["c00"], "at": midnight + 120}
    newest = {cid: -1 if cid == "c00" else -2 for cid in ids}
    three_weeks = lambda rows, k: round((rows[k][4] / rows[k - 21][4] - 1) * 100, 2)
    ninety = lambda rows, k: rows[k][4] / rows[k - B.Y.ALT_DAYS][4] - 1
    with _State(), _Spy() as spy:
        now = midnight + 300                                        # 00:05: no candles fetched since 23:30
        B.record_for(stores, kinds, now)
        B.tables_for(stores, kinds, now)
        B.mood_record_for(stores, kinds, now)
        got = B.momentum_for(stores, kinds, now)
        market = B.market_context(coins, stores, kinds, {}, now)
        # The records: every coin's history stops at the day before yesterday, Bitcoin's too.
        assert spy.seen["read"] and all(x["one"] == d - DAY for x in spy.seen["read"])
        for label in ("tables", "mood", "momentum"):
            assert len(spy.seen[label]) == 1 and set(spy.seen[label][0].values()) == {d - DAY}, label
        assert spy.seen["tables"][0]["_btc"] == d - DAY
        # The list's momentum and the market: each coin's newest closed day, D - 1, not 23:30's price.
        assert {cid: r["r"] for cid, r in got["ranks"].items()} == {cid: three_weeks(full[cid], newest[cid])
                                                                    for cid in ids}
        assert market["btc_up"] is True
        assert spy.seen["market"][-1]["btc_move"] == ninety(full["bitcoin"], -2)
        assert spy.seen["market"][-1]["moves"] == {cid: ninety(full[cid], newest[cid]) for cid in ids[1:]}
        # 00:20: the candles come in with D's real close. The list's momentum moves to it at once; the records
        # are not worked out again that day.
        stamp = (B.STATE_DIR / "momentum.json").stat().st_mtime_ns
        fresh = {cid: {"rows": rows, "at": midnight + 1200} for cid, rows in full.items()}
        now = midnight + 1500
        again = B.momentum_for(fresh, kinds, now)
        assert {cid: r["r"] for cid, r in again["ranks"].items()} == {cid: three_weeks(full[cid], -1) for cid in ids}
        assert again["record"] == got["record"] and len(spy.seen["momentum"]) == 1
        assert (B.STATE_DIR / "momentum.json").stat().st_mtime_ns == stamp
        B.market_context(coins, fresh, kinds, {}, now)
        assert spy.seen["market"][-1]["btc_move"] == full["bitcoin"][-1][4] / full["bitcoin"][-1 - B.Y.ALT_DAYS][4] - 1


def test_the_days_records_kept_by_the_old_reading_are_worked_out_again_at_the_first_run_after_the_deploy():
    """The once-a-day records are kept under a key of the UTC day and the history held. The change to how they read
    the history (`settled`, 16 December 2026) left that key as it was, so a deploy during the day kept the records
    the old reading had worked out that morning until midnight, the outlook's tables with them. How the records read
    the history is part of the key now (RECORDS_READ): the first run after the deploy works them out again, and they
    are kept for the rest of the day as before."""
    import hashlib
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(11)]
    kinds = {cid: "coin" for cid in ids}
    stores = {cid: {"rows": _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
              for i, cid in enumerate(ids)}
    now = midnight + 9 * 3600
    with _State():
        B.record_for(stores, kinds, now)
        B.tables_for(stores, kinds, now)
        B.mood_record_for(stores, kinds, now)
        B.momentum_for(stores, kinds, now)
        # The files as the old reading left them that morning: its key, and its own records.
        before = hashlib.sha1(json.dumps([B._today(now), B._history_key(stores, kinds)]).encode()).hexdigest()
        names = ("record.json", "outlook.json", "moodrecord.json", "momentum.json")
        for name in names:
            path = B.STATE_DIR / name
            doc = json.loads(path.read_text())
            assert doc["record"] and doc["key"] != before, name
            doc["key"], doc["record"]["built_at"] = before, 1
            for field in ("day", "read", "at"):                   # written since; the old reading wrote none
                doc.pop(field, None)
            path.write_text(json.dumps(doc))
        deploy = now + 600
        built = [B.record_for(stores, kinds, deploy)[0], B.tables_for(stores, kinds, deploy)[1],
                 B.mood_record_for(stores, kinds, deploy), B.momentum_for(stores, kinds, deploy)["record"]]
        assert [r["built_at"] for r in built] == [int(deploy)] * 4
        # Kept for the rest of the day.
        later = deploy + 3600
        kept = [B.record_for(stores, kinds, later)[0], B.tables_for(stores, kinds, later)[1],
                B.mood_record_for(stores, kinds, later), B.momentum_for(stores, kinds, later)["record"]]
        assert [r["built_at"] for r in kept] == [int(deploy)] * 4


def test_the_days_records_are_worked_out_again_at_most_every_six_hours_when_the_history_moves():
    """The once-a-day records are kept under a key of the UTC day and the history held (the coins, their history in
    steps of 20,000 days), and worked out again whenever the key moves. On the live site on 16 December 2026 it moved
    at 7 of 8 runs between 09:42 and 10:29 UTC, and a run that worked the four records out took 60 to 141 seconds
    against 33 for the run that kept them. Within a UTC day they are now worked out again at most every six hours
    (RECORDS_EVERY_S); a new day, or a new way of reading the history (RECORDS_READ), is worked out at once."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(11)]
    kinds = {cid: "coin" for cid in ids}
    stores = {cid: {"rows": _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
              for i, cid in enumerate(ids)}

    def built(stores, kinds, now):
        return [B.record_for(stores, kinds, now)[0]["built_at"], B.tables_for(stores, kinds, now)[1]["built_at"],
                B.mood_record_for(stores, kinds, now)["built_at"],
                B.momentum_for(stores, kinds, now)["record"]["built_at"]]

    saved = B.RECORDS_READ
    with _State():
        try:
            first = midnight + 16 * 3600
            assert built(stores, kinds, first) == [first] * 4
            # A coin joins the list: the history held moves, and the key with it.
            moved = dict(stores, c99={"rows": _rows(400, 0.001, midnight, seed=99), "at": midnight + 600})
            kinds2 = dict(kinds, c99="coin")
            assert B._daily_key(moved, kinds2, first) != B._daily_key(stores, kinds, first)
            assert built(moved, kinds2, first + 600) == [first] * 4                   # kept within six hours
            assert built(moved, kinds2, first + B.RECORDS_EVERY_S - 60) == [first] * 4
            later = first + B.RECORDS_EVERY_S + 60
            assert built(moved, kinds2, later) == [later] * 4                         # then worked out again
            # The next UTC day's first run, two hours on: at once.
            day2 = midnight + DAY + 300
            assert day2 - later < B.RECORDS_EVERY_S
            assert built(moved, kinds2, day2) == [day2] * 4
            # A new reading of the history, deployed later that day: at once.
            B.RECORDS_READ = "a new reading"
            deploy = day2 + 3600
            assert built(moved, kinds2, deploy) == [deploy] * 4
            # And kept for the next run, the key unmoved.
            assert built(moved, kinds2, deploy + 300) == [deploy] * 4
        finally:
            B.RECORDS_READ = saved

def test_a_first_fill_is_worked_out_at_every_run_and_a_coin_new_to_the_kept_record_has_its_own_calls():
    """Held for six hours, the records a box's first run worked out over its first few coins stood while the rest
    came in, 25 a run, and every coin that came in had a read with no calls of its own (the build's test of one
    board, 16 December 2026). The records are worked out again at once while more than a tenth of the coins held
    (RECORDS_NEW_SHARE) are new to them; under that they are held, and a coin new to them has its own calls all the
    same, worked out over its own history once and kept with the record."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(29)] + ["c99", "c98", "c97", "c96"]
    every = {cid: {"rows": _rows(700, -0.003 + 0.0002 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
             for i, cid in enumerate(ids)}

    def held(n):
        return {cid: every[cid] for cid in ids[:n]}, {cid: "coin" for cid in ids[:n]}

    def built(n, now):
        stores, kinds = held(n)
        return [B.record_for(stores, kinds, now)[0]["built_at"], B.tables_for(stores, kinds, now)[1]["built_at"],
                B.mood_record_for(stores, kinds, now)["built_at"],
                B.momentum_for(stores, kinds, now)["record"]["built_at"]]

    first = midnight + 9 * 3600
    with _State():
        assert built(12, first) == [first] * 4
        assert built(24, first + 300) == [first + 300] * 4                # half of them new: at once
        assert built(30, first + 600) == [first + 600] * 4                # six of thirty: at once
        # One coin joins: one in thirty-one is new to the records, and they are held.
        assert built(31, first + 900) == [first + 600] * 4
        stores, kinds = held(31)
        calls = B.record_for(stores, kinds, first + 900)[1]
        assert "c99" in calls, "a coin new to the kept record has its own calls"
        assert calls["c99"] == B.coin_calls(B.R.samples(B.settled(every["c99"], first + 900)))
        assert calls["c99"]["n"] > 0 and set(calls) == set(ids[:31])
        # Worked out once: the next run reads the joining coin's calls from the kept record.
        seen = []
        real = B.R.samples
        B.R.samples = lambda rows: seen.append(1) or real(rows)
        try:
            assert B.record_for(stores, kinds, first + 1200)[1]["c99"] == calls["c99"]
        finally:
            B.R.samples = real
        assert seen == []
        # The records were not worked out over it: three more coins, four in thirty-four new to them, and at once.
        assert built(34, first + 1500) == [first + 1500] * 4


def test_no_momentum_record_is_held_once_the_history_moves():
    """Momentum's record needs ten coins with three weeks of closes on the same Sundays, and is None without them.
    A None held while the history moved (a coin joining, under a tenth of the coins: held) left the card ranking ten
    coins beside the line that its record waits for ten. None is held under its own key only: the history it was
    worked out over."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(10)]
    every = {cid: {"rows": _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
             for i, cid in enumerate(ids)}
    every["c08"] = {"rows": _rows(10, 0.001, midnight, seed=50), "at": midnight + 600}      # ten days: no three weeks
    first = midnight + 9 * 3600
    with _State():
        stores = {cid: every[cid] for cid in ids[:10]}                  # bitcoin, c00 to c07 and the young c08
        kinds = {cid: "coin" for cid in stores}
        assert B.momentum_for(stores, kinds, first)["record"] is None
        assert B.momentum_for(stores, kinds, first + 300)["record"] is None       # the same history: held
        stores = dict(stores, c09=every["c09"])                          # one in eleven new: under a tenth
        kinds = dict(kinds, c09="coin")
        assert B._still_good(json.loads((B.STATE_DIR / "momentum.json").read_text()),
                             B._daily_key(stores, kinds, first + 600), first + 600, list(stores))
        got = B.momentum_for(stores, kinds, first + 600)
        assert got["record"] is not None and got["record"]["built_at"] == first + 600
        assert sum(1 for r in got["ranks"].values() if r["r"] is not None) >= 10


def test_a_kept_record_the_build_did_not_write_so_is_worked_out_again_and_does_not_stop_the_build():
    """A kept record is judged by the day, reading, time and coins stored with it. One whose time is not a number,
    whose coins are not a list, or that is not a record at all, stopped the build at every run: the read's record is
    the one not guarded. It is worked out again, and written as the build writes it."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(11)]
    kinds = {cid: "coin" for cid in ids}
    stores = {cid: {"rows": _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
              for i, cid in enumerate(ids)}
    first = midnight + 9 * 3600
    names = ("record.json", "outlook.json", "moodrecord.json", "momentum.json")
    with _State():
        B.record_for(stores, kinds, first)
        B.tables_for(stores, kinds, first)
        B.mood_record_for(stores, kinds, first)
        B.momentum_for(stores, kinds, first)
        moved = dict(stores, c99={"rows": _rows(400, 0.001, midnight, seed=99), "at": midnight + 600})
        kinds2 = dict(kinds, c99="coin")
        for bad in ({"at": "noon"}, {"ids": 5}, None):
            for name in names:
                path = B.STATE_DIR / name
                doc = json.loads(path.read_text())
                doc["key"] = "an older key"                     # the history moved since: judged by day, time, coins
                path.write_text(json.dumps(["not a record"] if bad is None else dict(doc, **bad)))
            now = first + 600
            got = [B.record_for(moved, kinds2, now)[0], B.tables_for(moved, kinds2, now)[1],
                   B.mood_record_for(moved, kinds2, now), B.momentum_for(moved, kinds2, now)["record"]]
            assert [r["built_at"] for r in got] == [now] * 4, bad
            for name in names:
                doc = json.loads((B.STATE_DIR / name).read_text())
                assert doc["at"] == now and doc["ids"] == sorted(kinds2), (bad, name)
            first = now


def test_new_code_for_the_days_records_is_worked_out_at_the_first_run_after_the_deploy():
    """The records are kept for the day, and within it held for up to six hours as the history moves. A change to
    the code they are worked out by (this build, the crypto engines) waited for the next midnight unless the reading
    of the history (RECORDS_READ) was changed with it. The code's hash is part of how they are worked out now
    (`_records_version`): the first run after a deploy that changes it works them out again."""
    import shutil
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    ids = ["bitcoin"] + [f"c{i:02d}" for i in range(11)]
    kinds = {cid: "coin" for cid in ids}
    stores = {cid: {"rows": _rows(700, -0.003 + 0.0006 * i, midnight, vol=0.01, seed=i + 1), "at": midnight + 600}
              for i, cid in enumerate(ids)}

    def built(now):
        return [B.record_for(stores, kinds, now)[0]["built_at"], B.tables_for(stores, kinds, now)[1]["built_at"],
                B.mood_record_for(stores, kinds, now)["built_at"],
                B.momentum_for(stores, kinds, now)["record"]["built_at"]]

    first = midnight + 9 * 3600
    saved = B.RECORDS_CODE
    with _State() as d:
        try:
            assert built(first) == [first] * 4 and built(first + 300) == [first] * 4
            B.RECORDS_CODE = "the next deploy's"
            assert built(first + 600) == [first + 600] * 4
            assert built(first + 900) == [first + 600] * 4
        finally:
            B.RECORDS_CODE = saved
        # The hash reads the build and every crypto engine: a change to one, or a new one, changes it.
        root = d / "code"
        (root / "engine").mkdir(parents=True)
        shutil.copy(B.ROOT / "crypto_build.py", root)
        for path in (B.ROOT / "engine").glob("crypto*.py"):
            shutil.copy(path, root / "engine")
        assert B._code_hash(root) == B.RECORDS_CODE
        with open(root / "engine" / "cryptomood.py", "a") as f:
            f.write("\n# a change\n")
        changed = B._code_hash(root)
        (root / "engine" / "cryptonew.py").write_text("X = 1\n")
        added = B._code_hash(root)
        assert len({B.RECORDS_CODE, changed, added}) == 3
        (root / "engine" / "games.py").write_text("Y = 2\n")             # not a crypto engine: the same
        assert B._code_hash(root) == added


def test_a_coingecko_answer_keeps_the_days_the_coins_file_holds():
    """CoinGecko answers with a year of closes on the keyless plan, and each answer replaced the coin's file. A coin
    moved off Coinbase (its market missing from one day's list of markets, or its price taken for another coin's) lost
    its Coinbase history, years for an old coin, and a coin only CoinGecko carries never held more than a year (16
    December 2026). An answer now keeps the file's days it does not give: a Coinbase file's candles for the days that
    had closed when they were fetched, and a CoinGecko file's days before the answer's first. A CoinGecko file written
    before its days were filed by their close runs a day behind, and the next answer replaces it once."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 14 * 3600

    def answer(cid):
        # A year of points at midnight (each the close of the day before it) and the price now.
        pts = [[(midnight - (364 - i) * DAY) * 1000, 100.0 + i] for i in range(365)] + [[now * 1000, 999.0]]
        return {"prices": pts, "total_volumes": [[p[0], 1e6] for p in pts]}

    year = B.C.parse_cg_daily(answer("x"))
    assert len(year) == 366 and year[0][0] == midnight - 365 * DAY and year[-1] == [midnight, None, None, None,
                                                                                     999.0, 1e6]
    coins = [{"id": cid, "sym": cid.upper(), "name": cid} for cid in ("moved", "gecko", "older")]
    with _State():
        # A Coinbase coin, its candles last fetched yesterday at 20:00, its market gone from the day's list.
        candles = _rows(1800, 0.001, midnight + DAY)                        # its last row today's, still being made
        for r in candles:                                # its closes over the answer's year are the answer's: one coin
            if midnight - 365 * DAY <= r[0] < midnight:
                r[4] = 100.0 + (r[0] - (midnight - 365 * DAY)) // DAY
        cb_at = midnight - DAY + 20 * 3600
        B._write(B._store_path("moved"), {"source": "coinbase", "product": "MOVED-USD", "rows": candles, "at": cb_at})
        # A CoinGecko coin, filed by close, answered yesterday; one written before the filing, a day behind.
        held = [[t - DAY, None, None, None, c, v] for t, _o, _h, _l, c, v in year]
        B._write(B._store_path("gecko"), {"source": "coingecko", "product": None, "filing": B.CG_FILING,
                                          "rows": held, "at": now - DAY})
        B._write(B._store_path("older"), {"source": "coingecko", "product": None, "rows": held, "at": now - DAY})
        state = {"products": {}, "candles": {
            "moved": {"at": cb_at, "source": "coinbase", "product": "MOVED-USD", "full_page": True, "deep_done": True},
            "gecko": {"at": now - DAY, "source": "coingecko"}, "older": {"at": now - DAY + 60, "source": "coingecko"}}}
        saved = B.CG_DAILY_BUDGET
        B.CG_DAILY_BUDGET = 3
        try:
            got = B.refresh_candles(coins, state, {}, now, fetch_cg=answer)
        finally:
            B.CG_DAILY_BUDGET = saved
        yesterday = midnight - DAY
        moved = B._load(B._store_path("moved"), {})["rows"]          # the file: the build reads its candles' volumes
        assert [r[:5] for r in got["moved"]["rows"]] == [r[:5] for r in moved]    # as missing (_one_volume)
        assert moved[:-2] == [r for r in candles if r[0] < yesterday], "the candles closed when fetched are kept"
        assert moved[-2:] == year[-2:] and len(moved) == 1800, "yesterday and today from the answer"
        assert got["moved"]["source"] == "coingecko" and got["moved"]["filing"] == B.CG_FILING
        gecko = got["gecko"]["rows"]
        assert gecko == [held[0]] + year and len(gecko) == 367, "a year and a day: the day the answer dropped is kept"
        older = got["older"]["rows"]
        assert older == year and got["older"]["filing"] == B.CG_FILING, "a day behind: replaced, once"
        # The moved coin's next answer, a day on: its candles stay, and the answer's closes go after them.
        B.refresh_candles(coins, state, {}, now + DAY, fetch_cg=answer)
        again = B._load(B._store_path("moved"), {})["rows"]
        assert [r for r in again if r[1] is not None] == [r for r in candles if r[0] < yesterday]
        assert again[-2:] == year[-2:] and len(again) == 1800, "no candle under a close"


def test_a_coinbase_file_of_another_coins_candles_gives_way_to_the_coins_own_closes():
    """A CoinGecko answer keeps the candles of a coin's Coinbase file, for a coin moved off Coinbase. A file can hold
    another coin's candles: a market of the ticker taken at the coin's first ask, when the two prices happened to
    agree. Kept, they would stay under every answer after, the other coin's history in the coin's file for good (16
    December 2026, the review's run). Candles that do not price the coin the answer does give way to the answer, as
    every file did; the coin's own candles stay."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 14 * 3600
    answer = [[midnight - (365 - k) * DAY, None, None, None, 1.0 + 0.02 * math.sin(k), 1e6] for k in range(366)]
    at = midnight - DAY + 20 * 3600                                  # its candles last fetched yesterday at 20:00
    other = [[midnight - (1000 - k) * DAY, 3.0, 3.1, 1.0, 3.0 - 1.95 * k / 999, 50.0] for k in range(1000)]
    own = [[r[0], r[4], r[4] * 1.01, r[4] * 0.99, r[4] * 1.003, 70.0] for r in answer[:-1]]
    assert abs(other[-1][4] / answer[-2][4] - 1) < B.AGREE, "the two prices agree on the day"
    taken = {"source": "coinbase", "product": "TWIN-USD", "rows": other, "at": at}
    assert B._gecko_rows(taken, answer, now) == answer, "another coin's candles give way"
    held = {"source": "coinbase", "product": "OWN-USD", "rows": own, "at": at}
    assert B._gecko_rows(held, answer, now) == own[:-1] + answer[-2:], "the coin's own candles stay"


def test_a_coinbase_file_without_the_time_it_was_fetched_leaves_its_last_day_to_the_answer():
    """A Coinbase file from before stores carried the time their candles were fetched (16 December 2026) can end on a
    day as it stood when fetched, at 15:00, say. A CoinGecko answer keeps a Coinbase file's candles up to the day of
    that time; with no time, every candle was kept, the unfinished one as that day's close for good (the CoinGecko
    branch never puts a close over a candle). Its last day is now left to the answer."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 14 * 3600
    answer = [[midnight - (365 - k) * DAY, None, None, None, 1.0 + 0.02 * math.sin(k), 1e6] for k in range(366)]
    candles = [[r[0], r[4], r[4] * 1.01, r[4] * 0.99, r[4] * 1.003, 70.0] for r in answer[:-20]]
    candles[-1][4] = candles[-1][1] * 1.05                             # its last day as it stood at 15:00
    old = {"source": "coinbase", "product": "OLD-USD", "rows": candles}
    got = B._gecko_rows(old, answer, now)
    assert got == candles[:-1] + answer[-21:], "its last day the answer's, and the days after"
    assert B._gecko_rows(dict(old, at=candles[-1][0] + DAY + 3600), answer, now) == candles + answer[-20:]


def test_a_coin_back_on_coinbase_keeps_the_candles_it_held():
    """A coin whose Coinbase market was missing from one day's list of markets is drawn from CoinGecko until it is
    back, and its file keeps its candles through those days (a CoinGecko answer keeps them). Back on Coinbase, the
    file was dropped: an old coin started again from one page of 300 days, its history marked done, and never asked
    for more (16 December 2026). The page now goes in over the candles kept, and takes the days CoinGecko's closes
    held. A coin only CoinGecko carried until Coinbase listed it starts from the page: its closes are not candles."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 14 * 3600
    truth = _rows(1800, 0.001, midnight + DAY)                       # the coin's Coinbase candles, today's last
    cut = midnight - 3 * DAY
    closes = [[r[0], None, None, None, r[4] * 1.001, 1e6] for r in truth if r[0] >= cut]
    page = truth[-300:]

    asked = []

    def fetch_cb(product, start=None, end=None):
        asked.append((product, start is not None))
        if start is not None:
            return []                                           # nothing behind the page: Coinbase's first day
        return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(page)]

    coins = [{"id": "back", "sym": "BACK", "name": "Back", "price": page[-1][4]},
             {"id": "listed", "sym": "LIST", "name": "Listed", "price": page[-1][4]}]
    with _State():
        B._write(B._store_path("back"), {"source": "coingecko", "product": None, "filing": B.CG_FILING,
                                         "rows": [r for r in truth if r[0] < cut] + closes, "at": now - 13 * 3600})
        B._write(B._store_path("listed"), {"source": "coingecko", "product": None, "filing": B.CG_FILING,
                                           "rows": [[r[0], None, None, None, r[4], 1e6] for r in truth[-400:]],
                                           "at": now - 13 * 3600})
        state = {"products": {"BACK": "BACK-USD", "LIST": "LIST-USD"}, "deep_v": B.DEEP_VERSION, "candles": {
            "back": {"at": now - 13 * 3600, "source": "coingecko", "full_page": True, "deep_done": True},
            "listed": {"at": now - 13 * 3600, "source": "coingecko", "full_page": False}}}
        got = B.refresh_candles(coins, state, {}, now, fetch_cb=fetch_cb)
        back = got["back"]["rows"]
        assert len(back) == 1800 and all(r[1] is not None for r in back), "candles throughout, no day lost"
        assert [r[4] for r in back] == [r[4] for r in truth] and got["back"]["source"] == "coinbase"
        assert ("BACK-USD", True) not in asked, "its history is in the file: nothing behind the page is asked for"
        listed = got["listed"]["rows"]
        assert len(listed) == 300 and all(r[1] is not None for r in listed)


def test_a_coins_volume_is_read_from_the_source_of_its_newest_day():
    """A coin's file can hold Coinbase candles beside CoinGecko closes (a coin moved between the two keeps the days it
    held), and the two count volume differently: a Coinbase candle the coins traded on Coinbase, a CoinGecko close
    the dollars traded on every exchange. Read together, a day's volume came out at 2,283 times its month where the
    truth was 1.6 (16 December 2026, the review's run). The build reads the volumes of the source of the coin's
    newest day that is over: the other source's read as missing, and the file keeps them for a coin that moves back.
    A coin moved to CoinGecko this morning is read on its candles until its first CoinGecko close is in."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 14 * 3600
    candles = _rows(400, 0.001, midnight - DAY)                      # 1,000 coins a day, to two days ago
    closes = [[t, None, None, None, candles[-1][4], 1.5e8] for t in (midnight - DAY, midnight)]
    older = [[t, None, None, None, 90.0, 1.5e8] for t in range(candles[0][0] - 50 * DAY, candles[0][0], DAY)]
    today = _rows(400, 0.001, midnight + DAY)[:-1] + [[midnight, None, None, None, 100.0, 1.5e8]]
    files = {"moved": {"source": "coingecko", "product": None, "filing": B.CG_FILING, "rows": candles + closes},
             "today": {"source": "coingecko", "product": None, "filing": B.CG_FILING, "rows": today},
             "back": {"source": "coinbase", "product": "BACK-USD", "rows": older + candles},
             "plain": {"source": "coinbase", "product": "PLAIN-USD", "rows": candles}}
    coins = [{"id": cid, "sym": cid.upper(), "name": cid} for cid in files]
    with _State():
        for cid, f in files.items():
            B._write(B._store_path(cid), dict(f, at=now - 600))
        state = {"products": {}, "candles": {cid: {"at": now - 600, "source": f["source"]} for cid, f in files.items()}}
        got = B.refresh_candles(coins, state, {}, now)
        moved = got["moved"]["rows"]
        assert [r[:5] for r in moved] == [r[:5] for r in candles + closes], "prices as they are"
        assert [r[5] for r in moved] == [None] * 400 + [1.5e8] * 2, "CoinGecko's newest: its volumes only"
        assert B.RK.volume_surge(B.closed(got["moved"], now)) is None, "a day of its volume: no month to set it against"
        back = got["back"]["rows"]
        assert [r[5] for r in back] == [None] * 50 + [1000.0] * 400, "Coinbase's newest: its candles' volumes"
        assert B.RK.volume_surge(B.closed(got["back"], now)) == 1.0
        assert got["plain"] == dict(files["plain"], at=now - 600), "one source: read as it is"
        assert [r[5] for r in got["today"]["rows"]] == [1000.0] * 399 + [None], "moved this morning: its candles'"
        for cid, f in files.items():
            assert B._load(B._store_path(cid), {})["rows"] == f["rows"], "the file keeps every volume"
        # Read together, as before: the newest day's dollars against a month of coins.
        assert B.RK.volume_surge(B.closed(dict(files["moved"], at=now - 600), now)) == 150000.0


def test_a_coinbase_market_set_aside_as_another_coins_is_asked_again_after_a_day():
    """A Coinbase market whose close is more than AGREE from the list's price is taken for another coin of the same
    ticker, and the coin is drawn from CoinGecko. One disagreement set it aside for good (16 December 2026): a list
    kept from before CoinGecko refused, or a fast move, put a coin on CoinGecko for ever. It is asked again after
    MISMATCH_RECHECK_S: a coin whose prices agree again is back on Coinbase with its candles; another coin's market
    disagrees again and stays aside, and the coin keeps its turn at CoinGecko."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    t0 = midnight + 10 * 3600
    truth = _rows(1800, 0.001, midnight + 3 * DAY)                    # the coin's candles, two days past t0's

    def upto(t):
        return [r for r in truth if r[0] <= t - t % DAY]

    clock, asked = [t0], []

    def fetch_cb(product, start=None, end=None):
        asked.append(product)
        if product == "OTHER-USD":                                 # another coin's market: ten times the price
            return [[r[0], r[3] * 10, r[2] * 10, r[1] * 10, r[4] * 10, r[5]] for r in reversed(upto(clock[0])[-300:])]
        return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(upto(clock[0])[-300:])]

    def fetch_cg(cid):
        rows = upto(clock[0])[-366:]
        pts = [[(r[0] + DAY) * 1000, r[4]] for r in rows[:-1]] + [[clock[0] * 1000, rows[-1][4]]]
        return {"prices": pts, "total_volumes": [[p[0], 1e6] for p in pts]}

    def run(t, price_off=1.0):
        clock[0] = t
        coins = [{"id": "lag", "sym": "LAG", "name": "Lag", "price": upto(t)[-1][4] * price_off},
                 {"id": "twin", "sym": "TWIN", "name": "Twin", "price": upto(t)[-1][4]}]
        return B.refresh_candles(coins, state, {}, t, fetch_cb=fetch_cb, fetch_cg=fetch_cg)

    with _State():
        held = [r for r in truth if r[0] < midnight]
        B._write(B._store_path("lag"), {"source": "coinbase", "product": "LAG-USD", "rows": held, "at": t0 - 3600})
        state = {"products": {"LAG": "LAG-USD", "TWIN": "OTHER-USD"}, "deep_v": B.DEEP_VERSION, "candles": {
            "lag": {"at": t0 - 3600, "source": "coinbase", "product": "LAG-USD", "full_page": True, "deep_done": True}}}
        run(t0, price_off=1.2)                                     # the list's price a fifth off: set aside
        lag, twin = state["candles"]["lag"], state["candles"]["twin"]
        assert lag["mismatch"] == "LAG-USD" and twin["mismatch"] == "OTHER-USD"
        got = run(t0 + 300)                                        # drawn from CoinGecko, its candles kept
        assert got["lag"]["source"] == "coingecko" and got["twin"]["source"] == "coingecko"
        asked.clear()
        run(t0 + B.MISMATCH_RECHECK_S - 300)
        assert asked == [], "still set aside within the day"
        twin_turn = twin["at"]                                    # its last CoinGecko answer, just now
        later = t0 + B.MISMATCH_RECHECK_S + B.CANDLE_EVERY_S        # a day on, and an hour since that answer
        got = run(later)
        assert asked == ["LAG-USD", "OTHER-USD"], asked
        assert "mismatch" not in lag and got["lag"]["source"] == "coinbase"
        assert len(got["lag"]["rows"]) == len(upto(later)) and all(r[1] is not None for r in got["lag"]["rows"])
        assert twin["mismatch"] == "OTHER-USD" and twin["mismatch_at"] == later and twin["at"] == twin_turn
        assert got["twin"]["source"] == "coingecko"


def test_a_market_of_another_coin_is_not_taken_back_on_one_days_price():
    """A coin set aside from its ticker's Coinbase market (another coin's: its close more than AGREE from the list's
    price) is drawn from CoinGecko and its market asked again every day. One day's price decided: on the first day
    the other coin's came within AGREE of the list's, the coin's closes gave way to the other coin's candles and the
    history behind them, kept when the prices parted again (16 December 2026, the review's run). A coin drawn from
    CoinGecko is taken back only if the page agrees with the closes its file holds for the same days; its own
    market, back after a day away, does."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 10 * 3600
    days = [midnight - (365 - k) * DAY for k in range(366)]               # a year to today, still being made
    closes = [[t, None, None, None, 1.0 + 0.02 * math.sin(k), 1e6] for k, t in enumerate(days)]
    other = [[t, 3.0 - 1.95 * k / 299, 3.1, 1.0, 3.0 - 1.95 * (k + 1) / 299, 50.0] for k, t in enumerate(days[-300:])]
    own = [[r[0], r[4], r[4] * 1.01, r[4] * 0.99, r[4] * 1.003, 70.0] for r in closes[-300:]]
    pages = {"TWIN-USD": other, "OWN-USD": own}
    assert abs(other[-1][4] / closes[-1][4] - 1) < B.AGREE, "the other coin's price within AGREE today"

    def fetch_cb(product, start=None, end=None):
        if start is not None:
            return []
        return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(pages[product])]

    coins = [{"id": "twin", "sym": "TWIN", "name": "Twin", "price": closes[-1][4]},
             {"id": "own", "sym": "OWN", "name": "Own", "price": closes[-1][4]}]
    with _State():
        for cid in ("twin", "own"):
            B._write(B._store_path(cid), {"source": "coingecko", "product": None, "filing": B.CG_FILING,
                                          "rows": closes, "at": now - 7200})
        state = {"products": {"TWIN": "TWIN-USD", "OWN": "OWN-USD"}, "deep_v": B.DEEP_VERSION,
                 "candles": {cid: {"at": now - 7200, "source": "coingecko", "mismatch": f"{cid.upper()}-USD",
                                   "mismatch_at": now - B.MISMATCH_RECHECK_S - 60} for cid in ("twin", "own")}}
        got = B.refresh_candles(coins, state, {}, now, fetch_cb=fetch_cb)
        twin = state["candles"]["twin"]
        assert got["twin"]["source"] == "coingecko" and got["twin"]["rows"] == closes, "the coin's own closes stay"
        assert twin["mismatch"] == "TWIN-USD" and twin["mismatch_at"] == now and twin["at"] == now - 7200
        assert got["own"]["source"] == "coinbase" and got["own"]["rows"][-300:] == own
        assert "mismatch" not in state["candles"]["own"]


def test_two_runs_of_closes_are_one_coin_when_the_middle_of_their_ratios_is_within_agree():
    """_same_coin sets a page of closes against a coin's own on the days both hold: the middle of the ratios within
    AGREE is one coin. Of an even count the middle is the mean of the two middle ratios; the upper of the two called
    half the days at half the price one coin and half the days at twice it another."""
    def pair(ratios):
        days = [1_700_000_000 - 1_700_000_000 % DAY + k * DAY for k in range(len(ratios))]
        return [[t, 1, 1, 1, 10.0 * x, 1] for t, x in zip(days, ratios)], [[t, None, None, None, 10.0, 1] for t in days]

    for ratios, same in (([], True), ([1.0], True), ([1.2], False), ([1.0, 1.15], True), ([1.0, 1.3], False),
                         ([0.5, 0.5, 1.0, 1.0], False), ([1.0, 1.0, 2.0, 2.0], False), ([1.0, 1.0, 1.0, 2.0], True),
                         ([0.95, 1.2, 2.0], False), ([0.95, 1.05, 3.0], True)):
        assert B._same_coin(*pair(ratios)) is same, (ratios, same)
    rows, other = pair([1.0, 1.0])
    assert B._same_coin(rows, other + [[rows[0][0] - DAY, None, None, None, 99.0, 1]]), "a day only one holds: not set"


def test_a_coin_back_on_coinbase_on_a_fast_day_is_taken_back():
    """A market is taken back from CoinGecko only if its page agrees with the closes the coin's file holds for the
    same days (_same_coin). Today's rows are not closes: the page's is the price now, the file's the price at its last
    answer, up to twelve hours before. On a fast day those two are more than AGREE apart, and a coin back after a day
    away was set aside again, a day at a time. Only days that are over are compared."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 21 * 3600
    answered = midnight + 9 * 3600                                   # its last CoinGecko answer, at 09:00
    truth = _rows(800, 0.001, midnight + DAY)                         # to today's candle
    p0 = truth[-1][1]
    truth[-1] = [midnight, p0, p0 * 1.35, p0 * 0.99, p0 * 1.3, 1000.0]   # 30% up since 09:00
    held = [r for r in truth if r[0] < midnight - DAY] + [[midnight - DAY, None, None, None, truth[-2][4] * 1.001, 1e6],
                                                          [midnight, None, None, None, p0, 1e6]]

    def fetch_cb(product, start=None, end=None):
        return [] if start is not None else [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(truth[-300:])]

    coins = [{"id": "fast", "sym": "FAST", "name": "Fast", "price": p0 * 1.3}]
    with _State():
        B._write(B._store_path("fast"), {"source": "coingecko", "product": None, "filing": B.CG_FILING,
                                         "rows": held, "at": answered})
        state = {"products": {"FAST": "FAST-USD"}, "deep_v": B.DEEP_VERSION,
                 "candles": {"fast": {"at": answered, "source": "coingecko"}}}
        got = B.refresh_candles(coins, state, {}, now, fetch_cb=fetch_cb)
        assert "mismatch" not in state["candles"]["fast"], "its own market, taken back"
        assert got["fast"]["source"] == "coinbase" and got["fast"]["rows"] == truth


def test_a_coin_whose_history_cannot_be_asked_for_does_not_hold_the_runs_asks():
    """A run asks for DEEP_BUDGET older pages, coins in the list's order. A coin whose market had left Coinbase's list
    of markets has no product, and its ask failed before any request; a coin whose ask failed was asked again first
    at the next run. Either took one of the run's asks at every run, a coin off the list for 10.7 hours (the review of
    16 December 2026), and ten of them would hold every ask. Neither is asked now until it can be: a coin with no
    market waits for one, and a failed ask waits DEEP_RETRY_S."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 10 * 3600
    page = _rows(300, 0.001, midnight + DAY)
    names = ("gone", "failing", "ok1", "ok2")
    asked = []                                                      # the older pages asked for

    def fetch_cb(product, start=None, end=None):
        if start is not None:
            asked.append(product)
        if product is None or product == "FAILING-USD":
            raise DataUnavailable("no candles")
        return [] if start is not None else [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(page)]

    def fetch_cg(cid):
        raise DataUnavailable("offline")

    coins = [{"id": cid, "sym": cid.upper(), "name": cid, "price": page[-1][4]} for cid in names]
    with _State():
        for cid in names:
            B._write(B._store_path(cid), {"source": "coinbase", "product": f"{cid.upper()}-USD", "rows": page,
                                          "at": now - 600})
        state = {"products": {cid.upper(): f"{cid.upper()}-USD" for cid in names[1:]}, "deep_v": B.DEEP_VERSION,
                 "candles": {cid: {"at": now - 600, "source": "coinbase", "product": f"{cid.upper()}-USD",
                                   "full_page": True} for cid in names}}
        saved = B.DEEP_BUDGET
        B.DEEP_BUDGET = 2
        try:
            B.refresh_candles(coins, state, {}, now, fetch_cb=fetch_cb, fetch_cg=fetch_cg)
            assert asked == ["FAILING-USD", "OK1-USD"], asked
            asked.clear()
            B.refresh_candles(coins, state, {}, now + 300, fetch_cb=fetch_cb, fetch_cg=fetch_cg)
            assert asked == ["OK2-USD"], "the failed ask waits; the coins behind it have theirs"
            asked.clear()
            B.refresh_candles(coins, state, {}, now + B.DEEP_RETRY_S, fetch_cb=fetch_cb, fetch_cg=fetch_cg)
            assert asked == ["FAILING-USD"], "asked again a day on; the coin with no market is not"
        finally:
            B.DEEP_BUDGET = saved


def test_a_coingecko_coin_already_held_is_asked_while_new_coins_wait_their_turn():
    """A coin never asked for its closes sorts first in CoinGecko's queue, and while a backlog of them drained, no
    coin already held was asked: the list grown from 100 coins to 250 on 16 December 2026 took more than four hours, and
    every CoinGecko coin's twice a day waited behind it. One of each run's asks goes to the stalest held coin that
    is due, the other to the backlog."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 10 * 3600

    def chart(cid):
        pts = [[(midnight - (40 - i) * DAY) * 1000, 10.0 + i] for i in range(40)]
        return {"prices": pts, "total_volumes": [[p[0], 1e6] for p in pts]}

    names = ("held", "new1", "new2", "new3")
    coins = [{"id": cid, "sym": cid.upper(), "name": cid} for cid in names]
    with _State():
        state = {"products": {}, "candles": {"held": {"at": now - B.CG_DAILY_EVERY_S - 60, "source": "coingecko"}}}
        asked = []
        fetch = lambda cid: (asked.append(cid), chart(cid))[1]       # noqa: E731
        B.refresh_candles(coins, state, {}, now, fetch_cg=fetch)
        assert asked == ["held", "new1"], asked
        B.refresh_candles(coins, state, {}, now + 300, fetch_cg=fetch)
        assert asked == ["held", "new1", "new2", "new3"], "none held is due: the backlog takes both"


def test_a_candle_store_carries_the_time_its_candles_were_taken():
    """A store's "at" is when its candles were fetched, and a day counts as closed once they were fetched after it
    ended (closed()). Two answers stamped a store after midnight with candles from before it (16 December 2026):
    Coinbase answering with no candles (the store kept its 23:30 rows and took the new time), and CoinGecko's copy
    kept six hours under a name a member's lookup also writes (the builder took a copy from before midnight as new).
    An empty answer now leaves the store as it was and is asked again in half an hour, and the builder asks CoinGecko
    itself."""
    import os
    import time
    import urllib.request
    from engine.sources import fetch as F
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    d = midnight - DAY
    with _State() as tmp:
        # Coinbase: Ethereum's store as fetched at 23:30 on D; at 01:30 Coinbase answers with no candles.
        snap = _rows(400, 0.001, midnight)
        B._write(B._store_path("ethereum"), {"source": "coinbase", "product": "ETH-USD", "rows": snap,
                                             "at": midnight - 1800})
        state = {"products": {"ETH": "ETH-USD"}, "products_at": midnight,
                 "candles": {"ethereum": {"at": midnight - 1800, "source": "coinbase", "full_page": True}}}
        errors = {}
        now = midnight + 5400
        coins = [{"id": "ethereum", "sym": "ETH", "name": "Ethereum", "price": snap[-1][4]}]
        store = B.refresh_candles(coins, state, errors, now, fetch_cb=lambda *a, **k: [])["ethereum"]
        assert store["at"] == midnight - 1800 and store["rows"] == snap
        assert B.closed(store, now)[-1][0] == d - DAY               # D is not closed on its 23:30 candle
        meta = state["candles"]["ethereum"]
        assert meta["at"] == now - B.CANDLE_EVERY_S / 2 and meta["full_page"] is True
        assert errors["coinbase"] == {"ethereum": "no candles in the answer"}
        # CoinGecko: a copy of a coin's chart kept 50 minutes ago, by a member's lookup, under the builder's name.
        def chart(last):
            t0 = midnight - 40 * DAY
            pts = [[(t0 + i * DAY) * 1000, 10.0 + i] for i in range(40)] + [[(midnight - 1800) * 1000, last]]
            return {"prices": pts, "total_volumes": [[p[0], 1e6] for p in pts]}
        saved = F.CACHE_DIR, urllib.request.urlopen
        asked = []

        class _Answer:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return self.body

        def wire(req, timeout=None):
            asked.append(req.full_url)
            return _Answer(json.dumps(chart(77.0)).encode())
        try:
            F.CACHE_DIR = tmp / "cache"
            F.CACHE_DIR.mkdir()
            kept = F.CACHE_DIR / "cg_daily_xcoin.json"
            kept.write_text(json.dumps(chart(55.0)))
            then = time.time() - 3000
            os.utime(kept, (then, then))
            urllib.request.urlopen = wire
            state = {"products": {}, "candles": {}}
            got = B.refresh_candles([{"id": "xcoin", "sym": "XC", "name": "X Coin"}], state, {}, now)
        finally:
            F.CACHE_DIR, urllib.request.urlopen = saved
        assert len(asked) == 1 and "/coins/xcoin/market_chart" in asked[0]
        assert got["xcoin"]["rows"][-1][4] == 77.0 and got["xcoin"]["at"] == now


def test_a_log_line_cut_short_by_a_crash_does_not_take_the_next_one_with_it():
    """A run killed while appending (the launcher's 280-second limit) leaves the log's last line cut short, with no
    newline, and never saves that it logged it. The next run appends that coin's line again, and the reading skips
    an unreadable line. Run on straight after the cut, the appended line joined it and was skipped too, while the
    state said the coin was logged: its outlook for that day was never graded (16 December 2026). A cut line is
    ended first."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(700, 0.001, today + DAY)},
              "ethereum": {"rows": _rows(700, -0.001, today + DAY, seed=2)}}
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    with _State():
        tables, rec = B.tables_for(stores, kinds, now)
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, now)
        assert B.log_and_grade(parts, stores, now, {})["logged"] == 2
        path = B.STATE_DIR / "outlook_log.jsonl"
        text = path.read_text()
        last = text.splitlines()[-1]
        assert json.loads(last)["c"] == "ethereum"
        path.write_text(text[:len(text) - len(last) // 2 - 1])         # killed halfway through Ethereum's line
        state = {}                                                      # and the run's state never saved
        assert B.log_and_grade(parts, stores, now + 300, state)["logged"] == 2
        assert state["logged_t"] == {"bitcoin": today - DAY, "ethereum": today - DAY}
        read = B._read_log(path)
        assert sorted(ln["c"] for ln in read) == ["bitcoin", "ethereum"] and len(path.read_text().splitlines()) == 3
        # A log that ends cleanly gets no blank line.
        parts2 = B.daily_parts(coins, {cid: {"rows": s["rows"] + [[today + DAY, 1.0, 1.0, 1.0, s["rows"][-1][4],
                                                                   1.0]]} for cid, s in stores.items()},
                               kinds, {}, tables, rec, {}, now + DAY)
        B.log_and_grade(parts2, stores, now + DAY, state)
        assert "" not in path.read_text().splitlines()[3:] and len(B._read_log(path)) == 4


def test_a_coin_that_moved_on_without_bitcoins_close_gets_its_outlook_when_bitcoin_catches_up():
    """A coin waits a day at most for Bitcoin's close, so a Bitcoin store stuck for days does not hold every coin
    back. Past that day, the coin's day was worked out without Bitcoin's trend for it, kept no outlook, and was not
    worked out again when Bitcoin's candles came back: that day's outlook was never made or logged (16 December
    2026). The day is worked out again once Bitcoin's close for it is in, and only then."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY                  # 00:00, the day after D
    full = {"bitcoin": _rows(702, 0.001, midnight + 2 * DAY), "ethereum": _rows(702, -0.001, midnight + 2 * DAY, seed=2)}
    assert full["ethereum"][-2][0] == midnight                     # D + 1's candle; the last is D + 2's, unfinished
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    # Bitcoin's candles were last fetched at 23:30 on D; Ethereum's at 00:10 two days on.
    stores = {"bitcoin": {"rows": full["bitcoin"][:-2], "at": midnight - 1800},
              "ethereum": {"rows": full["ethereum"], "at": midnight + DAY + 600}}
    with _State():
        tables, rec = B.tables_for(stores, kinds, midnight + DAY + 900)
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, midnight + DAY + 900)
        assert parts["ethereum"]["day"] == midnight and parts["ethereum"]["outlook"] is None
        assert parts["bitcoin"]["day"] == midnight - 2 * DAY
        # 02:15: Bitcoin's candles come back. Ethereum's D + 1 is worked out again, with its outlook, and logged.
        stores["bitcoin"] = {"rows": full["bitcoin"], "at": midnight + DAY + 8100}
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, midnight + DAY + 8400)
        for cid in ("bitcoin", "ethereum"):
            assert parts[cid]["day"] == midnight and parts[cid]["outlook"]["as_of"] == midnight, cid
            assert parts[cid]["outlook"]["price"] == full[cid][-2][4] and "btc_behind" not in parts[cid], cid
        B.log_and_grade(parts, stores, midnight + DAY + 8400, {})
        log = B._read_log(B.STATE_DIR / "outlook_log.jsonl")
        assert sorted(ln["c"] for ln in log if ln["t"] == midnight) == ["bitcoin", "ethereum"]
        # Then left alone: not worked out again every run.
        stamp = (B.STATE_DIR / "parts.json").stat().st_mtime_ns
        assert B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, midnight + DAY + 8700) == parts
        assert (B.STATE_DIR / "parts.json").stat().st_mtime_ns == stamp


def test_a_coins_parts_are_worked_out_again_when_its_newest_day_changes_source():
    """A coin's parts are kept through the day they were worked out for. A coin drawn from CoinGecko for a day has
    that day as a close, read with CoinGecko's volumes only (_one_volume): no month of them, no volume figures. Back
    on Coinbase the same day, the day is a candle and the volumes are the candles' again, but the parts kept the
    close's day until the next. They are worked out again when the newest day changes source, and only then."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 15 * 3600
    btc = _rows(500, 0.001, midnight + DAY)                          # to today's, still being made
    candles = [r[:5] + [1000.0 * (1 + 0.3 * math.sin(k))]
               for k, r in enumerate(_rows(500, 0.0005, midnight + DAY, seed=3))]
    drawn = candles[:-2] + [[r[0], None, None, None, r[4] * 1.002, 2e8] for r in candles[-2:]]
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "moved", "sym": "MOVED", "name": "Moved"}]
    kinds = {"bitcoin": "coin", "moved": "coin"}
    with _State():
        def parts_at(t, rows):
            stores = {"bitcoin": {"rows": btc, "at": t}, "moved": B._one_volume({"rows": rows, "at": t}, t)}
            tables, rec = B.tables_for(stores, kinds, t)
            return B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, t)

        first = parts_at(now, drawn)["moved"]
        assert first["day"] == midnight - DAY and first["close"] is True and first["risk"]["vol_x"] is None
        assert "volu" not in first["mood"]["parts"]
        stamp = (B.STATE_DIR / "parts.json").stat().st_mtime_ns
        assert parts_at(now + 300, drawn)["moved"] == first, "the same day, the same source: kept"
        assert (B.STATE_DIR / "parts.json").stat().st_mtime_ns == stamp
        back = parts_at(now + 600, candles)["moved"]                 # back on Coinbase, the same day
        surge = B.RK.volume_surge(B.closed({"rows": candles, "at": now}, now))
        assert back["day"] == midnight - DAY and "close" not in back and back["risk"]["vol_x"] == surge is not None
        assert "volu" in back["mood"]["parts"] and back["n"] == first["n"]
        stamp = (B.STATE_DIR / "parts.json").stat().st_mtime_ns
        assert parts_at(now + 900, candles)["moved"] == back
        assert (B.STATE_DIR / "parts.json").stat().st_mtime_ns == stamp, "a candle coin's parts with no mark: kept"


def test_the_live_record_is_graded_once_a_day_and_at_most_hourly_as_lines_come_in():
    """The live record is graded over the whole outlook log. The coins' closes come in one fetch at a time over the
    morning, and every run that logged a line read and graded the whole log again: about 70 runs a day, a second a
    run on a year of log (16 December 2026). It is graded at the first run of each UTC day, then at most once an
    hour while lines come in; a line appended in between is counted at once, and appending reads only the log's
    end."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(700, 0.001, today + DAY)},
              "ethereum": {"rows": _rows(700, -0.001, today + DAY, seed=2)}}
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    graded, read = [], []
    with _State():
        tables, rec = B.tables_for(stores, kinds, now)
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, now)
        saved = B.O.live_record, B._read_log
        B.O.live_record = lambda *a, **k: (graded.append(1), saved[0](*a, **k))[1]
        B._read_log = lambda *a, **k: (read.append(1), saved[1](*a, **k))[1]
        try:
            state = {}
            first = B.log_and_grade({"bitcoin": parts["bitcoin"]}, stores, now, state)      # 15:00
            assert first["logged"] == 1 and (len(graded), len(read)) == (1, 1)
            # 15:20: Ethereum's line is appended and counted; the log is not read whole or graded again.
            second = B.log_and_grade(parts, stores, now + 1200, state)
            assert second["logged"] == 2 and (len(graded), len(read)) == (1, 1)
            assert len((B.STATE_DIR / "outlook_log.jsonl").read_text().splitlines()) == 2
            # 15:40: nothing new, and graded within the hour: left as it is.
            assert B.log_and_grade(parts, stores, now + 2400, state) is second and len(graded) == 1
            # 16:05, an hour after the last grading: graded again, as a grading from nothing would grade it.
            third = B.log_and_grade(parts, stores, now + 3900, state)
            assert (len(graded), len(read)) == (2, 2)
            # 16:30: nothing new since: left as it is. The next day's first run grades again.
            assert B.log_and_grade(parts, stores, now + 5400, state) is third and len(graded) == 2
            B.log_and_grade(parts, stores, now + DAY, state)
            assert len(graded) == 3
            assert third == B.log_and_grade(parts, stores, now + 3900, {}) and third["logged"] == 2
        finally:
            B.O.live_record, B._read_log = saved
        # The end read: the lines inside the last `size` bytes, a line the stretch cuts left out.
        path = B.STATE_DIR / "outlook_log.jsonl"
        text = path.read_text()
        last = json.loads(text.splitlines()[-1])
        n = len(text.splitlines()[-1].encode()) + 1                     # the last line and its newline
        assert B._read_tail(path, n) == [last] and B._read_tail(path, n + 4) == [last]
        assert B._read_tail(path, len(text.encode())) == B._read_log(path) != []
        assert B._read_tail(B.STATE_DIR / "none.jsonl") == []


def test_a_line_a_stopped_run_appended_is_counted_within_the_hour():
    """A run stopped after appending its lines and before saving its state (the launcher's 280-second limit) leaves
    the lines in the log and the state as it was. The next run finds the same outlooks fresh and their lines already
    in the log, and appends nothing: it counted nothing either, and the live record's count of logged outlooks stayed
    short until the next day's grading (16 December 2026). Fresh outlooks mark the record for a grading within the
    hour, whether or not their lines were appended by this run."""
    now = 1_765_000_000 - 1_765_000_000 % DAY + 15 * 3600
    today = now - now % DAY
    stores = {"bitcoin": {"rows": _rows(700, 0.001, today + DAY)},
              "ethereum": {"rows": _rows(700, -0.001, today + DAY, seed=2)}}
    coins = [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, {"id": "ethereum", "sym": "ETH", "name": "Ethereum"}]
    kinds = {"bitcoin": "coin", "ethereum": "coin"}
    with _State():
        tables, rec = B.tables_for(stores, kinds, now)
        parts = B.daily_parts(coins, stores, kinds, {}, tables, rec, {}, now)
        state = {}
        assert B.log_and_grade({"bitcoin": parts["bitcoin"]}, stores, now, state)["logged"] == 1     # 15:00
        saved = json.loads(json.dumps(state))                         # state.json as the 15:00 run left it
        B.log_and_grade(parts, stores, now + 1200, state)              # 15:20: Ethereum's line, and the run stops
        assert len((B.STATE_DIR / "outlook_log.jsonl").read_text().splitlines()) == 2
        state = saved
        again = B.log_and_grade(parts, stores, now + 1500, state)      # 15:25: nothing appended twice
        assert len((B.STATE_DIR / "outlook_log.jsonl").read_text().splitlines()) == 2
        assert again["logged"] == 1 and state.get("live_dirty") is True
        later = B.log_and_grade(parts, stores, now + 3900, state)      # 16:05, an hour after the last grading
        assert later["logged"] == 2 and not state.get("live_dirty")


def test_an_answer_from_coingecko_with_no_prices_waits_six_hours_and_leaves_the_others_their_turn():
    """A coin drawn from CoinGecko is asked for every twelve hours, two coins a run, the stalest first. An answer
    with no prices in it left the coin's stamp as it was (16 December 2026): the coin stayed the stalest due and was
    asked again at every run, every five minutes, taking one of the run's two asks. It is handled as Coinbase's empty
    answer is: the store stays as it was, and the coin is asked again in six hours."""
    midnight = 1_765_000_000 - 1_765_000_000 % DAY
    now = midnight + 10 * 3600

    def chart(cid):
        if cid == "empty":
            return {"prices": [], "total_volumes": []}
        pts = [[(midnight - (40 - i) * DAY) * 1000, 10.0 + i] for i in range(40)]
        return {"prices": pts, "total_volumes": [[p[0], 1e6] for p in pts]}

    with _State():
        kept = _rows(60, 0.001, midnight - 2 * DAY)
        B._write(B._store_path("empty"), {"source": "coingecko", "product": None, "rows": kept, "at": now - 2 * DAY})
        coins = [{"id": cid, "sym": cid.upper(), "name": cid} for cid in ("empty", "one", "two", "three")]
        state = {"products": {}, "candles": {"empty": {"at": now - 2 * DAY, "source": "coingecko"},
                                             "one": {"at": now - DAY}, "two": {"at": now - DAY + 60},
                                             "three": {"at": now - DAY + 120}}}
        asked, errors = [], {}
        fetch = lambda cid: (asked.append(cid), chart(cid))[1]       # noqa: E731
        got = B.refresh_candles(coins, state, errors, now, fetch_cg=fetch)
        assert asked == ["empty", "one"], asked
        assert got["empty"]["rows"] == kept and got["empty"]["at"] == now - 2 * DAY
        assert state["candles"]["empty"]["at"] == now - B.CG_DAILY_EVERY_S / 2
        assert errors["coingecko_daily"] == {"empty": "no prices in the answer"}
        # The next runs ask for the others; the empty coin waits its six hours.
        B.refresh_candles(coins, state, {}, now + 300, fetch_cg=fetch)
        assert asked == ["empty", "one", "two", "three"], asked
        B.refresh_candles(coins, state, {}, now + B.CG_DAILY_EVERY_S / 2 + 60, fetch_cg=fetch)
        assert asked == ["empty", "one", "two", "three", "empty"], asked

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
