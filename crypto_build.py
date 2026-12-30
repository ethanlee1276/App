#!/usr/bin/env python3
"""The crypto page's build: the market list, each coin's daily candles, the read, the news → web/data/crypto.json
and web/data/crypto/<coin>.json.

    python3 crypto_build.py --out web/data/crypto.json

Run by the launcher on its own five-minute clock (launch.py `_live_crypto_refresher`). Every source fails on its
own and the page says which: the list from CoinGecko (CoinPaprika when CoinGecko turns the box away), the market's
totals and what is trending from CoinGecko, daily candles from Coinbase (CoinGecko's daily closes for a coin Coinbase
does not list), the Fear & Greed Index from Alternative.me, headlines from the crypto press's own feeds.

The candles are kept in data/crypto/daily/<coin>.json and only the days that can have changed are asked for again,
a few coins a run, so a run costs a handful of requests however many coins the page lists. The read
(engine/cryptoread) is members'; the list, the charts, the news and the read's own record are free — `reads` is the
only paid key in the file (engine/gate.PAID_KEYS_BY_FILE).

ONCE A DAY PER COIN (the owner, 15 December 2026: "a report for each coin that can refresh every single day"), when
a coin's newest complete day changes: the indicator board (engine/cryptotech) and the long view (engine/cryptocycle),
free, in the coin's own file; the outlook (engine/cryptooutlook) and the day's report (engine/cryptoreport),
members', in web/data/cryptoreads.json — a wholly paid board, loaded only when a member opens a coin. Each day's
outlooks are logged and graded when their horizons pass (the live record, free). The networks and sectors each coin
belongs to (CoinGecko's categories) and a search index of the top ~2,500 coins (web/data/crypto_index.json, free)
are asked for a page or two a run and kept a day.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import cryptocycle as Y                                   # noqa: E402
from engine import cryptomomentum as MM                               # noqa: E402
from engine import cryptomood as MD                                   # noqa: E402
from engine import cryptooutlook as O                                 # noqa: E402
from engine import cryptoread as R                                    # noqa: E402
from engine import cryptoreport as P                                  # noqa: E402
from engine import cryptorisk as RK                                   # noqa: E402
from engine import cryptotech as T                                    # noqa: E402
from engine.sources import coins as C                                 # noqa: E402
from engine.sources import cryptonews as N                            # noqa: E402
from engine.sources import onchain as OC                              # noqa: E402
from engine.sources.fetch import DataUnavailable                      # noqa: E402
from engine import wholefile

STATE_DIR = ROOT / "data" / "crypto"
DAILY_DIR = STATE_DIR / "daily"
HOURLY_DIR = STATE_DIR / "hourly"
STATE_PATH = STATE_DIR / "state.json"
RECORD_PATH = STATE_DIR / "record.json"
COIN_DIR_NAME = "crypto"

#: Coins on the page, by market cap (CoinGecko's largest page).
TOP = 250
#: Candles asked for per run: the stalest coins first. A run every five minutes refreshes every coin's last 300
#: days about once an hour.
CANDLE_BUDGET = 25
#: Older pages of history per run (once per coin, ever: old candles do not change).
DEEP_BUDGET = 10
#: A coin whose older page could not be fetched is asked again after this long, not at every run.
DEEP_RETRY_S = 86400
#: Bumped when KEEP_DAYS grows, so coins whose history stopped at the old cap carry on back; and to 3 on 16 December
#: 2026, once: a coin moved to CoinGecko for a day (its market missing from one day's list of markets, or set aside as
#: another coin's) came back on Coinbase from a single page, its history marked done. Each Coinbase coin asks once
#: for the candles behind its first, and a coin cut so has them again. A whole history answers with none.
DEEP_VERSION = 3
#: CoinGecko's daily closes per run, for coins Coinbase does not list (CoinGecko's free tiers are the tight ones).
CG_DAILY_BUDGET = 2
#: How old a coin's candles may get before it is due again, from each source.
CANDLE_EVERY_S = 3600
CG_DAILY_EVERY_S = 12 * 3600
#: Days of history kept per coin (Coinbase's Bitcoin goes back to July 2015: the 200-week average and the cycles
#: need all of it), and the daily candles shipped in its page file — its weekly candles ship whole.
KEEP_DAYS = 4400
SHIP_DAYS = 730
#: Days the read and the indicator board look back over: the 200-day average and EMA 200 settle well inside it.
READ_DAYS = 1000
#: Coins whose daily parts (board, long view, outlook, report) may be worked out in one run; the rest wait a run.
PARTS_BUDGET = 125
#: A coin's parts are worked out again when its history grows by this many days (a backfilled page is 300).
PARTS_STEP = 250
#: Category answers and search-index pages asked for per run, and how long each is kept.
CAT_BUDGET = 2
INDEX_BUDGET = 1
CAT_EVERY_S = 86400
INDEX_EVERY_S = 86400
#: Search-index pages of 250 past the list's own: the top 2,500 coins by market cap.
INDEX_PAGES = 10
#: Seconds a run may spend on the on-chain and DeFi feeds (each answer is kept an hour or more, so most runs spend
#: none), and the chains whose value-locked history is asked for, a few a run.
ONCHAIN_TIME_S = 40
ONCHAIN_HISTORY_CHAINS = 10
ONCHAIN_HISTORY_BUDGET = 3
#: An on-chain feed that fails, or takes longer than ONCHAIN_SLOW_S to answer, rests ONCHAIN_REST_S before it is asked
#: again: a host that hangs costs one run a wait, not every run every five minutes (its last copy stands meanwhile).
ONCHAIN_SLOW_S = 8
ONCHAIN_REST_S = 1800
#: How long a part's last good answer stands before it is asked again — each feed's own refresh: re-reading a cached
#: answer of a few megabytes every five minutes is work for nothing on a one-CPU box.
ONCHAIN_EVERY_S = {"chains": 3600, "stables": 3600, "dexs": 3600, "protocols": 6 * 3600, "btc": 600, "perps": 900}
#: Seconds between two requests to the same host in one run.
PACE_S = 0.25
#: Seconds a run may spend asking for candles. The launcher stops the whole build at 280 seconds; candles that did
#: not fit wait for the next run, stalest first, and the list and the news are never kept waiting for them.
CANDLE_TIME_S = 100
#: Coinbase's price and CoinGecko's must agree this closely, or the Coinbase market is another coin of the same
#: ticker and is not used.
AGREE = 0.10
#: A Coinbase market taken for another coin's (its close more than AGREE from the list's price) is asked again after
#: this long. It was taken for good on one disagreement: a list kept from before CoinGecko refused, or a fast move,
#: put a coin on CoinGecko for ever (16 December 2026). Another coin's market disagrees again, and stays set aside.
MISMATCH_RECHECK_S = 86400
#: THE DAY AND THE WEEK IN CANDLES (the owner, 16 December 2026: "the week and day charts should look how the month
#: charts look with the nice candles and not just straight lines"). CoinGecko's seven-day line is a price an hour, with
#: no open, high or low, so those spans were a line. Each coin Coinbase lists now has its hourly candles too, one
#: request for the latest 350 hours, asked again every HOURLY_EVERY_S: about 140 of the 250 coins (a sample of the live
#: files on 16 December: 10 of 18 drawn from Coinbase) is about 23 requests a run, under HOURLY_BUDGET, beside the
#: daily candles' 25. A store not refreshed for HOURLY_STALE_S ships nothing, and the page draws CoinGecko's hourly
#: line rather than a day that ended hours ago.
#: KEEP_HOURS is three weeks of time. The page's week is its last 168 hours, and the 200-hour average (on by default)
#: is an average of 200 candles: where every hour trades, the week's 168 candles need the 199 before them, 367 hours in
#: all, and two weeks (336) left the line off the week's first 31 hours (the review, 16 December 2026). Coinbase sends
#: no candle for an hour without a trade, so a thin market's three weeks hold fewer candles and its line can still
#: start inside the week (on the review's synthetic stores, once more than about 40% of its hours are untraded).
#: Coinbase answers 350 hours to a request that names no range (the first answers on the box, 17 December 2026:
#: Bitcoin's, Ethereum's and Solana's, 350 hours each; 300, CB_MAX, is its most for a range asked for) and the store
#: adds each new hour, so where every hour trades the average spans the week 17 hours after a coin's first answer, and
#: the store is full after six and a half days. Three weeks of Bitcoin's hours are 28 to 30 KB of its file (504
#: rounded rows measured; the live file was 83 KB without them).
HOURLY_EVERY_S = 1800
HOURLY_BUDGET = 30
HOURLY_TIME_S = 30
KEEP_HOURS = 504
HOURLY_STALE_S = 3 * 3600


def _now() -> float:
    return time.time()


def _today(now: float) -> int:
    t = int(now)
    return t - t % C.DAY


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path: Path, data, compact: bool = True) -> bool:
    """Write `data` as JSON beside, then swap it in. Returns False (and writes nothing) when the file already holds
    exactly these bytes, so an unchanged coin costs no disk write."""
    text = json.dumps(data, separators=(",", ":") if compact else None, sort_keys=False)
    try:
        if path.read_text(encoding="utf-8") == text:
            return False
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return True


# --- the list ------------------------------------------------------------------------------------------------------
def gather_list(state: dict, errors: dict) -> tuple:
    """(rows, source): CoinGecko's top coins, or CoinPaprika's mapped onto CoinGecko's ids."""
    ttl = 300 if (not C.key() or C.pro()) else 600
    try:
        rows = C.parse_markets(C.fetch_markets(TOP, 1, ttl=ttl))
        if rows:
            state["known"] = {f"{r['sym']}|{r['name'].lower()}": {"id": r["id"], "img": r.get("img")}
                              for r in rows}
            return rows, "CoinGecko"
        errors["coingecko"] = "the market list came back empty"
    except DataUnavailable as exc:
        errors["coingecko"] = str(exc)[:200]
    known = {tuple(k.split("|", 1)): v for k, v in (state.get("known") or {}).items()}
    try:
        rows = C.parse_paprika(C.fetch_paprika(), known=known, keep=TOP)
        if rows:
            return rows, "CoinPaprika"
        errors["coinpaprika"] = "no coin it listed matched one CoinGecko had listed"
    except DataUnavailable as exc:
        errors["coinpaprika"] = str(exc)[:200]
    return [], None


def gather_side(errors: dict) -> dict:
    """The market's totals, what is trending, Fear & Greed, the headlines: each on its own."""
    slow = bool(C.key()) and not C.pro()
    out = {"global": {}, "trending": [], "fng": [], "news": []}
    for key, fetch, parse in (("global", lambda: C.fetch_global(ttl=1800 if slow else 900), C.parse_global),
                              ("trending", lambda: C.fetch_trending(ttl=3600 if slow else 1800), C.parse_trending),
                              ("fng", C.fetch_fng, C.parse_fng)):
        try:
            out[key] = parse(fetch())
        except DataUnavailable as exc:
            errors[key] = str(exc)[:200]
        except Exception as exc:                                   # noqa: BLE001 — a bad answer is that source's
            errors[key] = f"{type(exc).__name__}: {exc}"[:200]
    news_errors: dict = {}
    try:
        out["news"] = N.fetch_all(news_errors)
    except Exception as exc:                                       # noqa: BLE001
        news_errors["all"] = f"{type(exc).__name__}: {exc}"[:200]
    if news_errors:
        errors["news"] = news_errors
    return out


# --- candles -------------------------------------------------------------------------------------------------------
def _hourly_path(cid: str) -> Path:
    return HOURLY_DIR / f"{cid}.json"


def _store_path(cid: str) -> Path:
    return DAILY_DIR / f"{cid}.json"


def _merge(old: list, new: list) -> list:
    by_t = {r[0]: r for r in old}
    for r in new:
        by_t[r[0]] = r
    rows = [by_t[t] for t in sorted(by_t)]
    return rows[-KEEP_DAYS:]


def _same_coin(rows: list, other: list) -> bool:
    """Whether two runs of rows price the same coin: on the days both hold, the middle of the ratios of their closes
    is within AGREE. Callers pass days that are over: a day still being made is a price at the time it was fetched,
    not a close. Another coin of the same ticker can come within AGREE of a coin's price on a day; over enough days in
    common it does not, but with a day or two in common it can pass. One coin's closes from the two sources sit well
    inside AGREE: 0.957 to 1.047 over 721 coin-days of the live board's 103 Coinbase coins (the review of 16 December
    2026). With no day in common, nothing sets them apart."""
    theirs = {r[0]: r[4] for r in other if r[4]}
    ratios = sorted(r[4] / theirs[r[0]] for r in rows if r[4] and r[0] in theirs)
    if not ratios:
        return True
    # The middle of an even count is the mean of the two middle ratios: the upper of the two passed half the days a
    # tenth too low and failed them a tenth too high (the review's table, 16 December 2026).
    mid = (ratios[(len(ratios) - 1) // 2] + ratios[len(ratios) // 2]) / 2
    return abs(mid - 1) <= AGREE


#: How a CoinGecko file's days are filed: 2 since a point at midnight is filed under the day it closes (16 December
#: 2026, engine/sources/coins.parse_cg_daily), as a Coinbase candle is. A file written before then runs a day behind:
#: the next answer replaces it rather than being kept with it.
CG_FILING = 2


def _gecko_rows(held: dict, rows: list, now: float) -> list:
    """A CoinGecko answer (a year of closes on the keyless plan) into a coin's file, with the days the file holds that
    the answer does not replace: a Coinbase file's candles for the days that had closed when they were fetched (the
    answer gives the days after them, so a coin back on Coinbase has candles again under its next page); a CoinGecko
    file's days before the answer's first. Each answer used to replace the file: a coin moved to CoinGecko lost its
    Coinbase history (years, for an old coin) and a CoinGecko coin never held more than a year (16 December 2026).
    A Coinbase file whose candles do not price the coin the answer does (_same_coin: another coin's market of the
    ticker, taken at the coin's first ask when the two prices happened to agree) is replaced, as every file was."""
    old = (held.get("rows") if isinstance(held, dict) else None) or []
    if not old or not rows:
        return rows[-KEEP_DAYS:]
    if held.get("source") == "coinbase":
        # A file from before stores carried the time their candles were fetched (a6b90110, 16 December 2026) can end
        # on a day as it stood then: its last day is left to the answer, not kept as that day's close for good.
        cut = _today(min(now, float(held["at"]))) if held.get("at") else old[-1][0]
        kept = [r for r in old if r[0] < cut]
        if not _same_coin(kept, rows):
            return rows[-KEEP_DAYS:]
        return _merge(kept, [r for r in rows if r[0] >= cut])
    if held.get("source") == "coingecko" and held.get("filing") == CG_FILING:
        # The candles a file kept from Coinbase stay through every answer after: closes are not put over them.
        candles = {r[0] for r in old if r[1] is not None}
        return _merge([r for r in old if r[0] < rows[0][0] or r[0] in candles],
                      [r for r in rows if r[0] not in candles])
    return rows[-KEEP_DAYS:]


def _one_volume(store: dict, now: float) -> dict:
    """A coin's store as the build reads it: the volumes of one source only, that of its newest day that is over
    (`closed`). A file can hold one source's candles beside the other's closes (a coin moved between Coinbase and
    CoinGecko keeps the days it held), and the two count volume differently: a Coinbase candle the coins traded on
    Coinbase, a CoinGecko close the dollars traded on every exchange. Read together, a day's volume came out at 2,283
    times its month where the truth was 1.6 (16 December 2026, the review's run). The other source's volumes read as
    missing; the file keeps them for a coin that moves back. The newest day that is over, not today's row: a coin
    moved to CoinGecko this morning has candles for every day that is over, and is read on them until its first
    CoinGecko close is in."""
    rows = store.get("rows") or []
    done = closed(store, now) or rows
    close = bool(done) and done[-1][1] is None
    if all((r[1] is None) == close for r in rows):
        return store
    return dict(store, rows=[r if (r[1] is None) == close else list(r[:5]) + [None] for r in rows])


def products(state: dict, errors: dict, now: float) -> dict:
    """{SYMBOL: product} for Coinbase's dollar markets, asked once a day."""
    try:
        got = C.parse_cb_products(C.fetch_cb_products())
        if got:
            state["products"] = got
            state["products_at"] = now
    except DataUnavailable as exc:
        errors["coinbase_products"] = str(exc)[:200]
    return state.get("products") or {}


def refresh_candles(coins: list, state: dict, errors: dict, now: float, fetch_cb=None, fetch_cg=None) -> dict:
    """Ask for the candles that are due, stalest first, inside this run's budgets. Returns {id: store} for every coin
    on the list that has one (fresh or kept), its volumes read from one source (`_one_volume`)."""
    fetch_cb = fetch_cb or C.fetch_cb_daily
    # ttl 0, as Coinbase's: the builder keeps its own store and decides when a coin is due. A copy kept under the same
    # name (a member's lookup keeps one six hours) can be from before midnight, and a store stamped now would take its
    # last point as the day's close (closed()).
    fetch_cg = fetch_cg or (lambda cid: C.fetch_cg_daily(cid, ttl=0))
    prods = state.get("products") or {}
    meta = state.setdefault("candles", {})
    if state.get("deep_v") != DEEP_VERSION:
        # History used to stop at 900 days; coins marked done at that cap go on back to their first candle.
        for m in meta.values():
            if isinstance(m, dict):
                m.pop("deep_done", None)
        state["deep_v"] = DEEP_VERSION
    out: dict = {}
    due_cb, due_cg = [], []
    for c in coins:
        cid = c["id"]
        m = meta.setdefault(cid, {})
        product = prods.get(c["sym"])
        if product and m.get("mismatch") == product:
            if now - float(m.get("mismatch_at") or 0) < MISMATCH_RECHECK_S:
                product = None                       # Coinbase's market of this ticker is another coin
            else:
                m.pop("mismatch", None)              # asked again (MISMATCH_RECHECK_S)
        m["product"] = product
        last = float(m.get("at") or 0)
        if product and now - last >= CANDLE_EVERY_S:
            due_cb.append((last, c))
        elif not product and now - last >= CG_DAILY_EVERY_S:
            due_cg.append((last, c))
    due_cb.sort(key=lambda x: x[0])
    due_cg.sort(key=lambda x: x[0])
    # A coin never asked (time 0) sorts first, and while a backlog of them drained no coin already held was asked: the
    # list grown from 100 coins to 250 (16 December 2026) took more than four hours, every CoinGecko coin's twice a day
    # waiting behind it. One of the run's asks goes to the stalest held coin that is due.
    held_due = [x for x in due_cg if x[0] > 0][:1]
    due_cg = held_due + [x for x in due_cg if not (held_due and x is held_due[0])]
    cb_errors: dict = {}
    stop_at = time.time() + CANDLE_TIME_S
    for _, c in due_cb[:CANDLE_BUDGET]:
        if time.time() > stop_at:
            break
        cid, product = c["id"], meta[c["id"]]["product"]
        try:
            rows = C.parse_cb_candles(fetch_cb(product))
        except DataUnavailable as exc:
            cb_errors[cid] = str(exc)[:160]
            meta[cid]["at"] = now - CANDLE_EVERY_S / 2           # try again in half an hour, not next run
            continue
        finally:
            time.sleep(PACE_S if fetch_cb is C.fetch_cb_daily else 0)
        if not rows:
            # An answer with no candles in it: the store keeps its rows and the time they were fetched. Stamped now,
            # its newest candle (a day as it stood before midnight) would count as that day's close (closed()).
            cb_errors[cid] = "no candles in the answer"
            meta[cid]["at"] = now - CANDLE_EVERY_S / 2           # as after a refusal
            continue
        held = _load(_store_path(cid), {})
        if not isinstance(held, dict):
            held = {}
        old = held.get("rows") or []
        moved = bool(old) and held.get("source") != "coinbase"
        # Same ticker, different coin: use CoinGecko's. A coin drawn from CoinGecko is taken back only if the page
        # agrees with the closes the file holds for the same days (_same_coin). Asked again every day
        # (MISMATCH_RECHECK_S), another coin's market was taken on the first day its price came within AGREE of the
        # list's, its history backfilled behind it and kept when the prices parted (the review's run, 16 December 2026).
        # Days that are over only: today's candle is the price now, and the file's today the price at its last answer,
        # up to CG_DAILY_EVERY_S before; a fast day would set the coin's own market aside.
        if (c.get("price") and abs(rows[-1][4] / c["price"] - 1) > AGREE) or \
                (moved and not _same_coin(complete(rows, now), [r for r in closed(held, now) if r[1] is None])):
            meta[cid]["mismatch"] = product
            meta[cid]["mismatch_at"] = now
            if held.get("source") != "coingecko":
                meta[cid]["at"] = 0                 # due from CoinGecko now; a coin drawn from it keeps its turn
            continue
        if moved:
            # Back on Coinbase: the candles the file kept through its CoinGecko days go on (a CoinGecko answer keeps
            # them), and the page's candles take the days CoinGecko's closes held, so a chart is candles or closes.
            # The file was dropped, and an old coin started again from one page, its history marked done. The page is
            # the last CB_MAX days: a coin on CoinGecko longer than that has a hole between its kept candles and the
            # page, and a coin new to Coinbase loses its closes before the page (not yet fixed: docs/NEXT.md).
            old = [r for r in old if r[1] is not None]
        merged = _merge(old, rows)
        _write(_store_path(cid), {"source": "coinbase", "product": product, "rows": merged, "at": now})
        meta[cid].update({"at": now, "source": "coinbase", "full_page": len(rows) >= C.CB_MAX - 1})
    # Older pages, once per coin: a coin whose first page was full may have more behind it.
    deep = 0
    for c in coins:
        if deep >= DEEP_BUDGET or time.time() > stop_at:
            break
        m = meta.get(c["id"]) or {}
        if m.get("source") != "coinbase" or not m.get("full_page") or m.get("deep_done"):
            continue
        # A coin whose market has left Coinbase's list has no product to ask with, and a coin whose ask failed waits
        # DEEP_RETRY_S: either took one of the run's asks at every run (the review of 16 December 2026: a coin off the
        # list took one for 10.7 hours, about 94 runs, until its first CoinGecko answer).
        if not m.get("product") or now - float(m.get("deep_failed_at") or 0) < DEEP_RETRY_S:
            continue
        store = _load(_store_path(c["id"]), {})
        rows = store.get("rows") or []
        if not rows or len(rows) >= KEEP_DAYS:
            m["deep_done"] = True
            continue
        end = rows[0][0] - C.DAY
        start = end - (C.CB_MAX - 1) * C.DAY
        deep += 1
        try:
            older = C.parse_cb_candles(fetch_cb(m["product"], start, end))
        except DataUnavailable as exc:
            cb_errors[c["id"] + " (history)"] = str(exc)[:160]
            m["deep_failed_at"] = now
            continue
        finally:
            time.sleep(PACE_S if fetch_cb is C.fetch_cb_daily else 0)
        if len(older) < C.CB_MAX - 30:
            m["deep_done"] = True                             # the coin's whole history is in
        if older:
            store["rows"] = _merge(older, rows)
            _write(_store_path(c["id"]), store)
    if cb_errors:
        errors["coinbase"] = dict(list(cb_errors.items())[:8])
    cg_errors: dict = {}
    for _, c in due_cg[:CG_DAILY_BUDGET]:
        if time.time() > stop_at:
            break
        cid = c["id"]
        try:
            rows = C.parse_cg_daily(fetch_cg(cid))
        except DataUnavailable as exc:
            cg_errors[cid] = str(exc)[:160]
            meta[cid]["at"] = now - CG_DAILY_EVERY_S / 2
            continue
        if not rows:
            # An answer with no prices in it, as Coinbase's with no candles: the store stays as it was, and the coin is
            # asked again in six hours. Left stale, it was the stalest coin due at every run after, and took one of
            # the run's two asks every five minutes.
            cg_errors[cid] = "no prices in the answer"
            meta[cid]["at"] = now - CG_DAILY_EVERY_S / 2
            continue
        _write(_store_path(cid), {"source": "coingecko", "product": None, "filing": CG_FILING,
                                  "rows": _gecko_rows(_load(_store_path(cid), {}), rows, now), "at": now})
        meta[cid].update({"at": now, "source": "coingecko", "full_page": False})
    if cg_errors:
        errors["coingecko_daily"] = dict(list(cg_errors.items())[:8])
    for c in coins:
        store = _load(_store_path(c["id"]), None)
        if store and store.get("rows"):
            out[c["id"]] = _one_volume(store, now)
    return out


def refresh_hourly(coins: list, state: dict, errors: dict, now: float, fetch=None) -> dict:
    """Ask Coinbase for the hourly candles that are due, stalest first (the larger coin first among equals), inside
    HOURLY_BUDGET and HOURLY_TIME_S. Only a coin whose daily candles come from Coinbase this run is asked, with the
    market the daily candles use (refresh_candles sets a market another coin's aside). Returns {id: store} for every
    coin whose hourly candles are its market's and fresh (HOURLY_STALE_S)."""
    fetch = fetch or C.fetch_cb_hourly
    daily = state.get("candles") or {}
    meta = state.setdefault("hourly", {})
    due = []
    for c in coins:
        d = daily.get(c["id"]) or {}
        product = d.get("product") if d.get("source") == "coinbase" else None
        if not product:
            continue
        m = meta.setdefault(c["id"], {})
        last = float(m.get("at") or 0) if m.get("product") == product else 0.0
        if now - last >= HOURLY_EVERY_S:
            due.append((last, c.get("rank") or 10 ** 9, c, product))
    due.sort(key=lambda x: (x[0], x[1]))
    bad: dict = {}
    stop_at = time.time() + HOURLY_TIME_S
    for _, _, c, product in due[:HOURLY_BUDGET]:
        if time.time() > stop_at:
            break
        cid = c["id"]
        try:
            rows = C.parse_cb_candles(fetch(product), step=C.HOUR)
        except DataUnavailable as exc:
            bad[cid] = str(exc)[:160]
            meta[cid].update({"product": product, "at": now - HOURLY_EVERY_S / 2})     # again in a quarter of an hour
            continue
        finally:
            time.sleep(PACE_S if fetch is C.fetch_cb_hourly else 0)
        if not rows:
            bad[cid] = "no candles in the answer"
            meta[cid].update({"product": product, "at": now - HOURLY_EVERY_S / 2})
            continue
        if c.get("price") and abs(rows[-1][4] / c["price"] - 1) > AGREE:
            # The daily candles agreed and the hour does not: kept out, and asked again at the usual time.
            bad[cid] = "the last hour's close is not the list's price"
            meta[cid].update({"product": product, "at": now})
            continue
        held = _load(_hourly_path(cid), {})
        old = (held.get("rows") or []) if isinstance(held, dict) and held.get("product") == product else []
        # A store that ends before the answer begins would keep a hole the page cannot see: the chart draws the
        # candles either side of it next to each other, and the averages reach across it. A coin away (off the list,
        # set aside to CoinGecko, refused all that time) for longer than the answer reaches back, 350 hours (KEEP_HOURS
        # above), starts afresh. Away 360 hours with an answer of 300, the store came back with 443 rows and a 61-hour
        # hole (the review, 17 December 2026). A coin asked on time holds hours newer than the answer's first, a thin
        # market's included, and merges as before.
        if old and old[-1][0] < rows[0][0] - C.HOUR:
            old = []
        by_t = {r[0]: r for r in old}
        for r in rows:
            by_t[r[0]] = r
        start = rows[-1][0] - (KEEP_HOURS - 1) * C.HOUR
        merged = [by_t[t] for t in sorted(by_t) if t >= start]
        HOURLY_DIR.mkdir(parents=True, exist_ok=True)
        _write(_hourly_path(cid), {"product": product, "rows": merged, "at": now})
        meta[cid].update({"product": product, "at": now})
    if bad:
        errors["coinbase_hourly"] = dict(list(bad.items())[:8])
    out: dict = {}
    for c in coins:
        d = daily.get(c["id"]) or {}
        product = d.get("product") if d.get("source") == "coinbase" else None
        if not product:
            continue
        store = _load(_hourly_path(c["id"]), None)
        if isinstance(store, dict) and store.get("product") == product and store.get("rows") \
                and now - float(store.get("at") or 0) <= HOURLY_STALE_S:
            out[c["id"]] = store
    return out


def complete(rows: list, now: float) -> list:
    """The days that are over: today's candle is still being made, and the read and its record use closes only."""
    today = _today(now)
    return [r for r in rows if r[0] < today]


def closed(store: dict | None, now: float) -> list:
    """A coin's days that are over AS ITS CANDLES KNOW THEM: a day counts once the candles were fetched after it
    ended (the store's "at", stamped by refresh_candles). A store fetched at 23:30 holds that day's candle as it stood
    at 23:30, and the clock passing midnight does not make it the close. Until the coin's first fetch after midnight
    its report stays on the day before, then reads the real close — within the hour for a Coinbase coin, within
    CG_DAILY_EVERY_S for a CoinGecko one. A store from before the stamp (no "at") is read by the clock, as it was."""
    store = store or {}
    return complete(store.get("rows") or [], min(now, float(store.get("at") or now)))


def settled(store: dict | None, now: float) -> list:
    """A coin's days as the once-a-day records read them (the read's record, the outlook's tables, the coins' own Fear
    & Greed record, momentum's record): the days its candles have closed (`closed`), up to the day before yesterday.
    The records are worked out at the first run of each UTC day and kept all day, when most coins' candles have not
    been fetched since midnight yet. Read by the clock (`complete`), they took the price at each coin's last fetch
    before midnight as the day's close and kept it all day (16 December 2026); read through `closed` alone, each
    coin's history would stop at whichever day its last fetch had closed. Every coin has closed the day before
    yesterday by then (a Coinbase coin is fetched hourly, a CoinGecko one twice a day), so every history stops at
    the same day, on real closes."""
    return closed(store, now - C.DAY)


# --- the read's record, worked out once a day ----------------------------------------------------------------------
#: Weekly calls a coin's chart marks: half a year of them.
CALLS_SHOWN = 26


def _history_key(stores: dict, kinds: dict) -> list:
    """What the daily records are worked out over: the coins, and their history in steps of 20,000 days. The records
    are worked out at the first run of each UTC day and again when that moves (`_still_good`) — not every time a store
    grows by a day or a page: while a new coin's history backfills, a page of old candles lands every run, and the
    records are a day's work, not five minutes'."""
    ids = sorted(cid for cid in stores if kinds.get(cid) == "coin")
    days = sum(len(stores[cid].get("rows") or []) for cid in ids)
    return [ids, days // 20000]


#: How the once-a-day records read the coins' history; part of the key they are kept under, so a change to it is
#: worked out at the first run after the deploy rather than at the next midnight. "settled": the days every coin's
#: candles have closed (`settled`, 16 December 2026), where the clock's days were read before.
RECORDS_READ = "settled"


def _code_hash(root: Path = ROOT) -> str:
    """A hash of the code the records are worked out by: this file and the crypto engines (engine/crypto*.py)."""
    h = hashlib.sha1()
    for path in [root / "crypto_build.py"] + sorted((root / "engine").glob("crypto*.py")):
        h.update(path.name.encode() + b"\0")
        try:
            h.update(path.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:12]


#: The code the records were worked out by, as this run found it (`_code_hash`).
RECORDS_CODE = _code_hash()


def _records_version() -> str:
    """How the records are worked out: the reading of the history (RECORDS_READ) and the code (RECORDS_CODE). Part of
    the key they are kept under and stored with them, so a deploy that changes either is worked out at its first run.
    A change to a record's code showed at the next midnight unless RECORDS_READ was changed with it."""
    return f"{RECORDS_READ}:{RECORDS_CODE}"


def _daily_key(stores: dict, kinds: dict, now: float) -> str:
    """The key a once-a-day record is kept under: how it is worked out, the UTC day, the history held."""
    return hashlib.sha1(json.dumps([_records_version(), _today(now), _history_key(stores, kinds)]).encode()).hexdigest()


#: Within a UTC day, the records are worked out again when the history held moves on, at most this often. On the live
#: site on 16 December 2026 they were worked out again at 7 of 8 runs between 09:42 and 10:29 UTC, and a run that
#: worked the four out took 60 to 141 seconds against 33 for one that kept them. What moved the key was the coins
#: held, not the days: the list had grown from 100 coins to 250 that morning, and the coins only CoinGecko carries
#: took their first candles two a run (CG_DAILY_BUDGET), each one a coin more in the key; and a coin crossing the
#: list's last places (about 250th) moves it too. A new UTC day, a new way of reading the history (RECORDS_READ),
#: or new code for them (`_records_version`), is worked out at once.
RECORDS_EVERY_S = 6 * 3600

#: ... and at once when more than this share of the coins held are new to the kept record. Two a run from the
#: CoinGecko backlog and one now and then from the list's tail, against about 185 coins held, stay under it for
#: several runs; a box's first fill, up to CANDLE_BUDGET + CG_DAILY_BUDGET coins a run, crosses it at every run
#: until the coins are nearly all in. Held for six hours, the first run's few coins would have stood for all of them.
RECORDS_NEW_SHARE = 0.1


def _still_good(old: dict, key: str, now: float, ids) -> bool:
    """Whether a kept record stands this run: kept under this run's key; or worked out this UTC day, by this reading
    of the history, within RECORDS_EVERY_S, over all but RECORDS_NEW_SHARE of the coins held now (`ids`). A file
    kept before its day and time were stored is judged by its key. A file the build did not write so (a time that is
    not a number, a list) is not: the record is worked out again and the file written as it should be, where the
    build stopped at it every run, the read's record being the one not guarded."""
    if not isinstance(old, dict):
        return False
    if old.get("key") == key:
        return True
    if old.get("day") != _today(now) or old.get("read") != _records_version():
        return False
    try:
        new = set(ids) - set(old.get("ids") or ())
        return now - float(old.get("at") or 0) < RECORDS_EVERY_S and len(new) <= RECORDS_NEW_SHARE * len(set(ids))
    except (TypeError, ValueError):
        return False


def _kept(key: str, now: float, ids, **parts) -> dict:
    """A record's file: its key, the UTC day, the reading, the time it was worked out and the coins it was worked
    out over (`_still_good`), its parts."""
    return dict({"key": key, "day": _today(now), "read": _records_version(), "at": int(now), "ids": sorted(ids)},
                **parts)


def record_for(stores: dict, kinds: dict, now: float) -> tuple:
    """(the read's record over every coin, {coin: its own calls}), worked out at the first run of each UTC day and
    when the history held moves (`_still_good`), and kept between runs. A coin new to the kept record has its own
    calls all the same: they read its own history only, and its chart and its read's line wait for nothing."""
    key = _daily_key(stores, kinds, now)
    ids = _history_key(stores, kinds)[0]
    old = _load(RECORD_PATH, {})
    if _still_good(old, key, now, ids) and old.get("record") and isinstance(old.get("calls"), dict):
        calls = old["calls"]
        new = [cid for cid in ids if cid not in calls]
        if new:
            calls = dict(calls, **{cid: coin_calls(R.samples(settled(stores[cid], now))) for cid in new})
            _write(RECORD_PATH, dict(old, calls=calls))
        return old["record"], calls
    by_coin = {cid: R.samples(settled(s, now)) for cid, s in stores.items() if kinds.get(cid) == "coin"}
    rec = R.record(by_coin)
    rec["built_at"] = int(now)
    calls = {cid: coin_calls(samples) for cid, samples in by_coin.items()}
    _write(RECORD_PATH, _kept(key, now, ids, record=rec, calls=calls))
    return rec, calls


def coin_calls(samples: list) -> dict:
    """One coin's own record: every weekly call with a direction, how many went its way, and the last half-year of
    them to mark on its chart — [day, "up"/"down", the week's move in percent, right]."""
    made = [(day, lean, move) for day, lean, _strong, move, _inside in samples if lean != "mixed" and move != 0]
    right = sum(1 for _day, lean, move in made if (move > 0) == (lean == "up"))
    shown = [[day * C.DAY, lean, round(move * 100, 2), (move > 0) == (lean == "up")]
             for day, lean, move in made[-CALLS_SHOWN:]]
    return {"n": len(made), "right": right, "calls": shown}


# --- the daily parts: the board, the long view, the outlook and the report, once a coin's day turns -----------------
def weekly_rows(rows: list) -> list:
    """Daily rows → Monday-to-Sunday weekly candles (engine/cryptocycle.weekly_candles: the members' lookups of
    coins past the list draw the same weeks)."""
    return Y.weekly_candles(rows)


def tables_for(stores: dict, kinds: dict, now: float) -> tuple:
    """(the outlook's tables, their walk-forward record), worked out over every coin's settled history (`settled`)
    at the first run of each UTC day and when the history held moves (`_still_good`), and kept between runs. (None,
    {}) without Bitcoin's 201 days: the market's trend is part of every setup the tables count."""
    path = STATE_DIR / "outlook.json"
    key = _daily_key(stores, kinds, now)
    ids = _history_key(stores, kinds)[0]
    old = _load(path, {})
    if _still_good(old, key, now, ids) and old.get("tables"):
        return O.from_json(old["tables"]), old.get("record") or {}
    btc = settled(stores.get("bitcoin"), now)
    if len(btc) < R.FULL_HISTORY:
        return None, {}
    coins = {cid: settled(s, now) for cid, s in stores.items() if kinds.get(cid) == "coin"}
    tables = O.build(coins, btc)
    rec = tables.record()
    rec["built_at"] = int(now)
    _write(path, _kept(key, now, ids, tables=O.to_json(tables), record=rec))
    return tables, rec


def mood_record_for(stores: dict, kinds: dict, now: float) -> dict:
    """What followed each band of the coins' own Fear & Greed, 7 and 30 days on, pooled over every coin's complete
    history (engine/cryptomood.record) — worked out at the first run of each UTC day and when the history held moves
    (`_still_good`), and kept."""
    path = STATE_DIR / "moodrecord.json"
    key = _daily_key(stores, kinds, now)
    ids = _history_key(stores, kinds)[0]
    old = _load(path, {})
    if _still_good(old, key, now, ids) and old.get("record"):
        return old["record"]
    coins = {cid: settled(s, now) for cid, s in stores.items() if kinds.get(cid) == "coin"}
    rec = MD.record(coins)
    rec["built_at"] = int(now)
    _write(path, _kept(key, now, ids, record=rec))
    return rec


def momentum_for(stores: dict, kinds: dict, now: float) -> dict:
    """Momentum across the list's coins (engine/cryptomomentum): the published three-week rule's walk-forward record
    over every coin's settled history (`settled`), worked out at the first run of each UTC day and when the history
    held moves (`_still_good`), and kept; and each coin's place now, ranked every run on its own newest closed day,
    so its three weeks move to the day's real close as its candles come in after midnight. Kept with the record, as
    it was until 16 December 2026, the ranking read each coin's last price before midnight as the day's close all
    day: up to twelve hours early for a CoinGecko coin. {"record": ..., "ranks": {coin: {"r", "pct", "fifth"}}}."""
    path = STATE_DIR / "momentum.json"
    key = _daily_key(stores, kinds, now)
    old = _load(path, {})
    ids = [cid for cid in stores if kinds.get(cid) == "coin"]
    # No record (None: fewer than ten coins with three weeks on the same Sundays) stands for the history it was
    # worked out over only. Held while a coin joined, the card ranked ten coins and said the record waited for ten.
    if "record" in old and (old["record"] is not None or old.get("key") == key) and _still_good(old, key, now, ids):
        rec = old["record"]
    else:
        rec = MM.record({cid: settled(stores[cid], now) for cid in ids})
        if rec is not None:
            rec["built_at"] = int(now)
        _write(path, _kept(key, now, ids, record=rec))
    # Each coin's three weeks to its newest close: its last LOOKBACK + 1 rows hold the close LOOKBACK days before it,
    # if it has one (a gap in between only shortens the stretch), so the ranking reads no more than that.
    recent = {cid: closed(stores[cid], now)[-(MM.LOOKBACK + 1):] for cid in ids}
    return {"record": rec, "ranks": MM.ranks_now(recent)}


def market_context(coins: list, stores: dict, kinds: dict, side: dict, now: float) -> dict:
    """The market around every coin, for the reports and the page's header: today's Fear & Greed, Bitcoin above or
    below its 200-day average, and the altcoin season index over the list's own coins — on each coin's closed days
    (`closed`), not on the price its last fetch before midnight held."""
    out: dict = {}
    fng = side.get("fng") or []
    if fng:
        out["fng"] = {"value": fng[-1].get("value"), "label": fng[-1].get("label")}
    btc = closed(stores.get("bitcoin"), now)
    if len(btc) >= 200:
        out["btc_up"] = btc[-1][4] > sum(r[4] for r in btc[-200:]) / 200
    moves: dict = {}
    btc_move = None
    for c in coins:
        if kinds.get(c["id"]) != "coin":
            continue
        rows = closed(stores.get(c["id"]), now)
        k = len(rows) - 1 - Y.ALT_DAYS
        if k < 0 or rows[-1][0] - rows[k][0] != Y.ALT_DAYS * C.DAY or not rows[k][4]:
            continue                                     # under 90 days, or a gap: no clean 90-day move
        move = rows[-1][4] / rows[k][4] - 1
        if c["id"] == "bitcoin":
            btc_move = move
        else:
            moves[c["id"]] = move
    alt = Y.altseason(moves, btc_move)
    if alt:
        out["altseason"] = alt
    return out


def daily_parts(coins: list, stores: dict, kinds: dict, reads: dict, tables, record: dict, market: dict,
                now: float) -> dict:
    """{coin: {"day", "tech", "cycle", "risk", "mood", "outlook", "report"}}, worked out when a coin's newest complete
    day changes — PARTS_BUDGET coins a run, those longest without first — and kept in data/crypto/parts.json between
    runs. The report remembers yesterday's when the days follow on, so it can say what moved."""
    path = STATE_DIR / "parts.json"
    parts = _load(path, {})
    btc = closed(stores.get("bitcoin"), now)
    regime = O.regime_by_day(btc) if tables is not None else {}
    due = []
    for c in coins:
        rows = closed(stores.get(c["id"]), now)
        # A coin whose close landed before Bitcoin's waits for it, a run or a few: its outlook reads the market's
        # trend that day, and a day worked out without it would keep no outlook until the next day. Only a day
        # behind: a Bitcoin store stuck for days does not hold every coin back with it.
        if btc and rows and rows[-1][0] - btc[-1][0] == C.DAY:
            rows = rows[:-1]
        held = parts.get(c["id"]) or {}
        # Due on a new day, and when older history has come in since (a backfilled page): the 200-week average and
        # the cycles need the whole history, and a coin's first day would otherwise wait a day for them. Due again
        # once Bitcoin's close comes in for a day worked out without it (Bitcoin's store stuck past the day's wait):
        # that day's outlook could not be made then, and was not made at all until 16 December 2026.
        # Due again, too, when the newest day changes source: a coin back on Coinbase the day its newest day was a
        # CoinGecko close has that day as a candle, and its volumes are the candles' again (_one_volume). Kept, its
        # parts would read the close, with no volume figures, until the next day.
        if rows and (held.get("day") != rows[-1][0] or held.get("n") != len(rows) // PARTS_STEP
                     or "mood" not in held or bool(held.get("close")) != (rows[-1][1] is None)
                     or (held.get("btc_behind") and int(rows[-1][0] // C.DAY) in regime)):
            due.append((held.get("day") or 0, c, rows))
    due.sort(key=lambda x: x[0])
    changed = False
    for _, c, rows in due[:PARTS_BUDGET]:
        cid = c["id"]
        prev = parts.get(cid) or {}
        recent = rows[-READ_DAYS:]
        if kinds.get(cid) != "coin":
            # A dollar coin or a wrapped copy: no board, no outlook, no report — its chart is the whole story.
            parts[cid] = {"day": rows[-1][0], "n": len(rows) // PARTS_STEP, "tech": None, "cycle": None,
                          "risk": None, "mood": None, "outlook": None, "report": None}
            if rows[-1][1] is None:
                parts[cid]["close"] = True              # its newest day a CoinGecko close, not a Coinbase candle
            changed = True
            continue
        tech = T.summary(recent)
        cyc = Y.cycle(rows, cid)
        outlook = tables.outlook(recent, regime) if tables is not None else None
        # Yesterday's report, when the days follow on — or today's own, when this is the same day reworked on a
        # longer history (its "since yesterday" stays yesterday's).
        if prev.get("day") == rows[-1][0] - C.DAY:
            yesterday = (prev.get("report") or {}).get("snap")
        elif prev.get("day") == rows[-1][0]:
            yesterday = (prev.get("report") or {}).get("yesterday")
        else:
            yesterday = None
        rep = P.report(c, reads.get(cid), tech, cyc, outlook, record, market, yesterday)
        if rep is not None:
            rep["yesterday"] = yesterday
        risk = RK.summary(rows, btc, is_btc=cid == "bitcoin")
        # The coin's own Fear & Greed (engine/cryptomood): its parts judged against its own last year.
        mood = MD.summary(rows)
        parts[cid] = {"day": rows[-1][0], "n": len(rows) // PARTS_STEP, "tech": tech, "cycle": cyc, "risk": risk,
                      "mood": mood, "outlook": outlook, "report": rep}
        if rows[-1][1] is None:
            parts[cid]["close"] = True
        if tables is not None and int(rows[-1][0] // C.DAY) not in regime:
            parts[cid]["btc_behind"] = True                 # worked out before Bitcoin's close for its day was in
        changed = True
    listed = {c["id"] for c in coins}
    for cid in [k for k in parts if k not in listed]:
        parts.pop(cid)
        changed = True
    if changed:
        _write(path, parts)
    return parts


#: Grading the outlook log reads every line of it: once at the first run of each UTC day, then at most once an hour
#: while lines are being added. The coins' closes come in one fetch at a time over the morning, and grading on each
#: (about 70 runs a day) cost a second a run on a year of log (16 December 2026, measured: reading it 0.62 s,
#: grading 0.47 s).
LIVE_EVERY_S = 3600
#: What is read of the log's end before appending: the lines a stopped run or a second build may have appended
#: already are the last ones. A day's lines are about 65 KB (250 coins), so this holds the last two weeks.
LOG_TAIL = 1 << 20


def _read_tail(path: Path, size: int = LOG_TAIL) -> list:
    """The lines within the log's last `size` bytes. One byte more is read, and what comes before its first newline
    left out: a line cut by the stretch, or nothing when the stretch starts on a line."""
    try:
        with open(path, "rb") as fh:
            end = fh.seek(0, os.SEEK_END)
            start = max(0, end - size - 1)
            fh.seek(start)
            raw = fh.read()
    except OSError:
        return []
    out = []
    for b in raw.split(b"\n")[1 if start else 0:]:
        try:
            out.append(json.loads(b))
        except ValueError:
            continue                                     # a line cut short by a crash, or the empty end
    return out


def _read_log(path: Path) -> list:
    log = []
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                try:
                    log.append(json.loads(raw))
                except ValueError:
                    continue                             # a line cut short by a crash: the rest still count
    except OSError:
        pass
    return log


def log_and_grade(parts: dict, stores: dict, now: float, state: dict) -> dict:
    """Log each coin's outlook once per candle it read (data/crypto/outlook_log.jsonl, append-only), and grade the
    whole log against the closes held (when: the last paragraph): the outlook's live record, from the day the log
    began.

    ONCE PER COIN AND CANDLE, WHATEVER STOPS A RUN (16 December 2026): `logged_t` reaches state.json only at the end
    of the run, after the append. A run stopped in between (the launcher's 280-second limit, a feed that throws
    later in the run) or a second build alongside (`launch.py --crypto`) found the same outlooks fresh and logged
    them again, and the live record counted those days twice. An outlook already in the log is not appended again,
    and the grading reads one line per coin and candle — the first, what was said first.

    Graded at the first run of each UTC day, and then at most once an hour (LIVE_EVERY_S) while lines are being
    added; a line appended in between is counted at once. A line appended today cannot be graded today anyway: its
    horizons end a day on at the soonest."""
    path = STATE_DIR / "outlook_log.jsonl"
    logged = state.setdefault("logged_t", {})
    fresh = {}
    for cid, part in parts.items():
        o = part.get("outlook")
        if o and int(o["as_of"]) > int(logged.get(cid) or 0):
            fresh[cid] = (o, (part.get("report") or {}).get("horizons") or [])
    today = _today(now)
    lines = []
    if fresh:
        held = {(ln.get("c"), ln.get("t")) for ln in _read_tail(path)}
        for cid, (o, tiles) in fresh.items():
            day = dt.datetime.fromtimestamp(int(o["as_of"]) + C.DAY, dt.timezone.utc).strftime("%Y-%m-%d")
            lines += [ln for ln in O.log_lines(day, {cid: (o, tiles)}) if (ln["c"], ln["t"]) not in held]
            logged[cid] = int(o["as_of"])
        if lines:
            path.parent.mkdir(parents=True, exist_ok=True)
            cut = False
            try:
                with open(path, "rb") as fh:
                    fh.seek(-1, os.SEEK_END)
                    cut = fh.read(1) != b"\n"
            except OSError:
                pass                                     # no log yet, or an empty one
            with open(path, "a", encoding="utf-8") as fh:
                if cut:
                    # A line cut short by a crash: end it, so it stays a line of its own that the reading skips. Run
                    # on after it, the first line appended here would be lost with it, and logged as written.
                    fh.write("\n")
                for ln in lines:
                    fh.write(json.dumps(ln, separators=(",", ":")) + "\n")
    kept = state.get("live_record")
    if isinstance(kept, dict) and state.get("live_day") == today:
        if fresh:
            # Graded within the hour: a line appended now, or one a run stopped before saving its state had
            # appended (found in the log, so not appended or counted again here).
            state["live_dirty"] = True
        if lines:
            kept["logged"] = int(kept.get("logged") or 0) + len(lines)
        if not state.get("live_dirty") or now - float(state.get("live_at") or 0) < LIVE_EVERY_S:
            return kept                                 # nothing new to grade, or graded within the hour
    log = _read_log(path)
    once, seen = [], set()
    for ln in log:
        key = (ln.get("c"), ln.get("t"))
        if key not in seen:
            seen.add(key)
            once.append(ln)
    closes = {cid: {int(r[0]) // C.DAY: r[4] for r in closed(s, now)} for cid, s in stores.items()}
    live = O.live_record(once, closes)
    live["logged"] = len(once)
    state["live_day"], state["live_at"], state["live_record"] = today, now, live
    state.pop("live_dirty", None)
    return live


# --- the market's mood ---------------------------------------------------------------------------------------------
FNG_CODES = {"Extreme Fear": "EF", "Fear": "F", "Neutral": "N", "Greed": "G", "Extreme Greed": "EG"}


def fng_year(fng: list) -> list:
    """The Fear & Greed index's last 366 days, compact for the list page: [[UTC day, value, the feed's own label as a
    code (EF, F, N, G, EG)]], oldest first; one reading a day (the latest of the day)."""
    by_day = {}
    for r in fng:
        try:
            by_day[int(r["t"]) // C.DAY] = [int(r["value"]), FNG_CODES.get(r.get("label") or "", "")]
        except (KeyError, TypeError, ValueError):
            continue
    days = sorted(by_day)[-366:]
    return [[d] + by_day[d] for d in days]


# --- on-chain and DeFi ---------------------------------------------------------------------------------------------
def gather_onchain(state: dict, errors: dict, fetchers: dict | None = None) -> dict:
    """DefiLlama's chains, apps, stablecoins and DEX volume, and mempool.space's Bitcoin network, each on its own and
    inside ONCHAIN_TIME_S: {"chains", "stables", "dexs", "btc", "protocols"}. A chain's day, week and month come from its value-locked
    history, asked for a few chains a run (each kept six hours); the last good answer of each part is kept in the
    state, so a feed that fails one run leaves the page as it was rather than empty."""
    f = dict(chains=OC.fetch_chains, history=OC.fetch_chain_history, stables=OC.fetch_stablecoins,
             dexs=OC.fetch_dexs, protocols=OC.fetch_protocols, fees=OC.fetch_btc_fees,
             difficulty=OC.fetch_btc_difficulty, hashrate=OC.fetch_btc_hashrate, perps=OC.fetch_perps)
    f.update(fetchers or {})
    kept = state.setdefault("onchain", {})
    rest, why = kept.setdefault("rest_until", {}), kept.setdefault("why_resting", {})
    stop_at = time.time() + ONCHAIN_TIME_S
    errs: dict = {}

    def ask(key, fn):
        """fn() for one feed, or None when the run is out of time or the feed is resting; a failure or a slow answer
        rests it, and the board's errors say so every run it rests (the first run's error is not the only trace)."""
        t0 = time.time()
        if t0 > stop_at:
            return None
        if t0 < float(rest.get(key) or 0):
            mins = int((float(rest[key]) - t0 + 59) // 60)
            errs.setdefault(key, f"resting {mins} min more: {why.get(key, '')}"[:160])
            return None
        try:
            return fn()
        except Exception as exc:                                   # noqa: BLE001 — that feed's, not the page's
            errs[key] = f"{type(exc).__name__}: {exc}"[:160]
            return None
        finally:
            took = time.time() - t0
            if key in errs or took > ONCHAIN_SLOW_S:
                rest[key] = time.time() + ONCHAIN_REST_S
                why[key] = errs.get(key) or f"answered in {took:.0f} s"

    asked_at = kept.setdefault("asked_at", {})

    def fresh(key):
        return bool(kept.get(key)) and time.time() - float(asked_at.get(key) or 0) < ONCHAIN_EVERY_S.get(key, 0)

    def part(key, fn):
        if fresh(key):
            return
        got = ask(key, fn)
        if got:
            kept[key] = got
            asked_at[key] = time.time()

    part("chains", lambda: OC.parse_chains(f["chains"]()))
    changes = kept.setdefault("chain_changes", {})
    asked = 0
    for c in (kept.get("chains") or [])[:ONCHAIN_HISTORY_CHAINS]:
        held = changes.get(c["name"]) or {}
        if time.time() - float(held.get("at") or 0) < 6 * 3600:
            continue
        if asked >= ONCHAIN_HISTORY_BUDGET:
            break
        asked += 1
        got = ask("history", lambda name=c["name"]: OC.chain_changes(f["history"](name)))
        if got is None:
            break                                                  # out of time, resting, or it just failed
        changes[c["name"]] = dict(got, at=time.time())
    part("stables", lambda: OC.parse_stablecoins(f["stables"]()))
    part("dexs", lambda: OC.parse_dexs(f["dexs"]()))
    part("protocols", lambda: OC.parse_protocols(f["protocols"]()))
    part("perps", lambda: OC.parse_perps(f["perps"]()))
    if not fresh("btc"):
        raw = {key: ask(key, f[key]) for key in ("fees", "difficulty", "hashrate")}
        # A sub-feed that is resting keeps its last numbers for two hours; past that its fields drop off the page.
        prev = (kept.get("btc") or {}) if time.time() - float(asked_at.get("btc") or 0) < 7200 else {}
        part("btc", lambda: {**prev, **OC.parse_btc_network(raw["fees"], raw["difficulty"], raw["hashrate"])})
    if errs:
        errors["onchain"] = dict(list(errs.items())[:8])
    chains = [dict(c, **{k: v for k, v in (changes.get(c["name"]) or {}).items() if k != "at"})
              for c in kept.get("chains") or []]
    return {"chains": chains, "stables": kept.get("stables") or {}, "dexs": kept.get("dexs") or {},
            "btc": kept.get("btc") or {}, "protocols": kept.get("protocols") or [], "perps": kept.get("perps") or []}


#: The leverage card's markets, and how far down the list a coin is matched to a market by its symbol alone (a
#: small coin sharing a large one's ticker is not the same coin).
PERPS_SHOWN = 15
PERPS_MATCH_RANK = 150


def onchain_board(oc: dict, coin_ids: list, apps_shown: int = 12, coins: list | None = None) -> dict:
    """The on-chain block as the list page carries it: the largest apps for the On-chain tab, and for each listed coin
    that is an app's token, the value locked in its apps — every version of it summed (Aave V3 and V2 share AAVE),
    with the day's and week's moves worked back from each app's own."""
    apps = oc.get("protocols") or []
    out = {k: v for k, v in oc.items() if k not in ("protocols", "perps")}
    perps = oc.get("perps") or []
    out["perps"] = perps[:PERPS_SHOWN]
    # A listed coin's own market, matched by symbol among the larger coins only, the larger coin first.
    by_sym = {p["sym"]: p for p in perps}
    out["perp_by_coin"] = {}
    for c in sorted(coins or [], key=lambda c: c.get("rank") or 10 ** 9):
        sym = str(c.get("sym") or "").upper()
        if (c.get("rank") or 10 ** 9) <= PERPS_MATCH_RANK and sym in by_sym and sym not in out["perp_by_coin"].values():
            out["perp_by_coin"][c["id"]] = sym
    out["perp_by_coin"] = {cid: {k: by_sym[sym][k] for k in ("funding_apr", "oi_usd", "vol_24h")}
                           for cid, sym in out["perp_by_coin"].items()}
    out["apps"] = [{k: a.get(k) for k in ("name", "sym", "tvl", "chg_1d", "chg_7d", "category", "chains")}
                   for a in apps[:apps_shown]]
    listed = set(coin_ids)
    by_coin: dict = {}
    for rank, a in enumerate(apps, 1):
        gid = a.get("gecko_id")
        if gid not in listed:
            continue
        acc = by_coin.setdefault(gid, {"tvl": 0.0, "names": [], "rank": rank, "then_1d": 0.0, "then_7d": 0.0})
        tvl = a["tvl"]
        acc["tvl"] += tvl
        acc["names"].append(a["name"])
        for key, chg in (("then_1d", a.get("chg_1d")), ("then_7d", a.get("chg_7d"))):
            acc[key] += tvl / (1 + chg / 100) if chg is not None and chg > -100 else tvl
    out["app_by_coin"] = {gid: {"tvl": round(acc["tvl"]), "apps": acc["names"][:3], "more": max(0, len(acc["names"]) - 3),
                                "rank": acc["rank"],
                                "chg_1d": round((acc["tvl"] / acc["then_1d"] - 1) * 100, 2) if acc["then_1d"] else None,
                                "chg_7d": round((acc["tvl"] / acc["then_7d"] - 1) * 100, 2) if acc["then_7d"] else None}
                          for gid, acc in by_coin.items()}
    return out


# --- networks and sectors, and the search index -------------------------------------------------------------------
#: What the screener filters by: (label, "network" or "sector", CoinGecko category ids to try, in order). An id
#: CoinGecko's own list does not carry is never asked for.
CATEGORIES = (
    ("Bitcoin", "network", ("bitcoin-ecosystem",)),
    ("Ethereum", "network", ("ethereum-ecosystem",)),
    ("Solana", "network", ("solana-ecosystem",)),
    ("BNB Chain", "network", ("binance-smart-chain", "bnb-chain-ecosystem")),
    ("Base", "network", ("base-ecosystem",)),
    ("Arbitrum", "network", ("arbitrum-ecosystem",)),
    ("Polygon", "network", ("polygon-ecosystem",)),
    ("Avalanche", "network", ("avalanche-ecosystem",)),
    ("Tron", "network", ("tron-ecosystem",)),
    ("Sui", "network", ("sui-ecosystem",)),
    ("TON", "network", ("ton-ecosystem", "the-open-network-ecosystem")),
    ("Cosmos", "network", ("cosmos-ecosystem",)),
    ("Optimism", "network", ("optimism-ecosystem",)),
    ("Layer 1", "sector", ("layer-1",)),
    ("Layer 2", "sector", ("layer-2",)),
    ("Memes", "sector", ("meme-token",)),
    ("DeFi", "sector", ("decentralized-finance-defi",)),
    ("AI", "sector", ("artificial-intelligence",)),
    ("Real-world assets", "sector", ("real-world-assets-rwa",)),
    ("Gaming", "sector", ("gaming",)),
    ("Exchange tokens", "sector", ("exchange-based-tokens",)),
    ("Privacy", "sector", ("privacy-coins",)),
    ("DePIN", "sector", ("depin",)),
    ("Stablecoins", "sector", ("stablecoins",)),
)


def refresh_categories(state: dict, errors: dict, now: float, fetch_list=None, fetch_cat=None) -> dict:
    """{coin: [labels]}: each category's largest 250 coins, CAT_BUDGET categories asked for a run, each kept a day.
    CoinGecko's list of category ids is asked for once a week; until it has answered once, only each label's first
    id is tried."""
    fetch_list = fetch_list or C.fetch_categories_list
    fetch_cat = fetch_cat or C.fetch_category
    cats = state.setdefault("cats", {})
    known = state.get("cat_ids") or {}
    if not known or now - float(state.get("cat_ids_at") or 0) >= 7 * 86400:
        try:
            got = C.parse_categories_list(fetch_list())
            if got:
                state["cat_ids"], state["cat_ids_at"] = got, now
                known = got
        except DataUnavailable as exc:
            errors["categories_list"] = str(exc)[:200]
    asked = 0
    cat_errors: dict = {}
    for label, _kind, ids in CATEGORIES:
        cat_id = next((i for i in ids if i in known), None) if known else ids[0]
        if cat_id is None:
            continue
        rec = cats.get(label) or {}
        if rec.get("id") == cat_id and now - float(rec.get("at") or 0) < CAT_EVERY_S:
            continue
        if asked >= CAT_BUDGET:
            break
        asked += 1
        try:
            cats[label] = {"id": cat_id, "at": now, "coins": C.parse_ids(fetch_cat(cat_id))}
        except DataUnavailable as exc:
            cat_errors[label] = str(exc)[:160]
            cats[label] = dict(rec, id=cat_id, at=now - CAT_EVERY_S / 2)    # again in half a day
    if cat_errors:
        errors["categories"] = cat_errors
    out: dict = {}
    for label, _kind, _ids in CATEGORIES:
        for coin in (cats.get(label) or {}).get("coins") or []:
            out.setdefault(coin, []).append(label)
    return out


def refresh_index(coins: list, errors: dict, now: float, fetch_page=None) -> dict:
    """The search index: the list's own coins, then CoinGecko's next pages of 250 by market cap, INDEX_BUDGET
    pages asked for a run and each kept a day (data/crypto/index_pages.json). Returns the index document, `fresh`
    when a page came in this run (`write_files` rewrites the file then, or when it is an hour old)."""
    fetch_page = fetch_page or C.fetch_index_page
    path = STATE_DIR / "index_pages.json"
    pages = _load(path, {})
    asked = 0
    page_errors: dict = {}
    for page in range(2, INDEX_PAGES + 1):
        rec = pages.get(str(page)) or {}
        if now - float(rec.get("at") or 0) < INDEX_EVERY_S:
            continue
        if asked >= INDEX_BUDGET:
            break
        asked += 1
        try:
            pages[str(page)] = {"at": now, "rows": C.parse_index(fetch_page(page))}
        except DataUnavailable as exc:
            page_errors[str(page)] = str(exc)[:160]
            pages[str(page)] = dict(rec, at=now - INDEX_EVERY_S / 2)
    if page_errors:
        errors["index"] = page_errors
    if asked:
        _write(path, pages)
    seen = set()
    rows = []
    for c in coins:
        img = c.get("img") or ""
        rows.append([c["id"], c["sym"], c["name"], img[len(C.IMG_PREFIX):] if img.startswith(C.IMG_PREFIX) else None,
                     c["rank"], c.get("price"), c.get("mcap"), c.get("chg_24h"), c.get("chg_7d")])
        seen.add(c["id"])
    for page in range(2, INDEX_PAGES + 1):
        for r in (pages.get(str(page)) or {}).get("rows") or []:
            if r[0] not in seen:
                seen.add(r[0])
                rows.append(r)
    rows.sort(key=lambda r: r[4] or 10 ** 9)
    return {"updated": int(now), "img_base": C.IMG_PREFIX, "listed": len(coins), "fresh": bool(asked),
            "fields": ["id", "sym", "name", "img", "rank", "price", "mcap", "chg_24h", "chg_7d"], "coins": rows}


# --- the files -----------------------------------------------------------------------------------------------------
def _round_row(r: list) -> list:
    t, o, h, lo, c, v = r[:6]
    return [t, R._round_price(o), R._round_price(h), R._round_price(lo), R._round_price(c),
            None if v is None else round(v, 2)]


def coin_file(c: dict, store: dict | None, now: float, part: dict | None = None, hourly: dict | None = None) -> dict:
    """One coin's page file: its daily candles (the last two years) and weekly candles (all of them, for the
    200-week average and the cycles), its hourly candles (up to three weeks, where Coinbase lists it: the day and
    the week),
    its seven-day line, where they came from — and, worked out once a day from those prices, the indicator board and
    the long view. Market data and arithmetic on it: the read, the outlook and the report are members' and live in
    cryptoreads.json."""
    rows = (store or {}).get("rows") or []
    ohlc = bool(rows) and all(r[1] is not None for r in rows[-30:])
    return {
        "id": c["id"], "sym": c["sym"], "name": c["name"],
        "source": {"coinbase": "Coinbase", "coingecko": "CoinGecko"}.get((store or {}).get("source"), None),
        "product": (store or {}).get("product"), "ohlc": ohlc,
        "daily": [_round_row(r) for r in rows[-SHIP_DAYS:]],
        "weekly": [_round_row(r) for r in weekly_rows(rows)],
        "spark7": c.get("spark") or [], "spark_end": c.get("updated") or int(now),
        # Coinbase's hourly candles and when they were fetched (refresh_hourly): none where it does not list the coin,
        # or where they were last fetched more than HOURLY_STALE_S ago.
        "hourly": [_round_row(r) for r in ((hourly or {}).get("rows") or [])[-KEEP_HOURS:]],
        "hourly_at": int((hourly or {}).get("at") or 0) or None,
        "tech": (part or {}).get("tech"), "cycle": (part or {}).get("cycle"), "risk": (part or {}).get("risk"),
        "mood": (part or {}).get("mood"),
        # When the candles were fetched: a day counts for the board once they were fetched after it ended (closed()),
        # so the page knows whether a part is a run away or waits for the coin's next fetch.
        "fetched": int(min(now, float((store or {}).get("at") or now))),
        "updated": int(now),
    }


def _list_row(c: dict, kind: str, has_chart: bool, cats: list | None = None) -> dict:
    row = {k: c.get(k) for k in ("id", "sym", "name", "img", "rank", "price", "mcap", "fdv", "vol", "high_24h",
                                 "low_24h", "chg_1h", "chg_24h", "chg_7d", "chg_30d", "chg_1y", "mcap_chg_24h",
                                 "circ", "total", "max", "ath", "ath_chg", "ath_at", "atl", "atl_chg", "atl_at",
                                 "updated")}
    spark = c.get("spark") or []
    if len(spark) > 42:
        step = (len(spark) - 1) / 41
        spark = [spark[round(i * step)] for i in range(42)]
    row["spark"] = spark
    row["kind"] = kind
    row["chart"] = has_chart
    row["cats"] = cats or []
    if kind == "wrapped":
        row["wraps"] = R.wraps(c.get("sym"))
    return row


def _guarded(errors: dict, key: str, fn, default):
    """Run one of the daily parts; a failure is that part's, written into the board's `errors`, never the run's."""
    try:
        return fn()
    except Exception as exc:                                       # noqa: BLE001 — the list and charts still ship
        errors[key] = f"{type(exc).__name__}: {exc}"[:200]
        return default


def _screen_read(r: dict, part: dict | None) -> dict:
    """The members' read cut to what the screener filters and sorts on, for every coin in the one file the list
    page loads; the whole read, the outlook and the report wait in cryptoreads.json for a coin's own page."""
    out = {k: r[k] for k in ("lean", "label", "strong", "score", "agree", "of", "rsi", "above_200", "days_200",
                             "golden", "days_cross") if k in r}
    o = (part or {}).get("outlook") or {}
    if o.get("h"):
        out["o"] = {h: v.get("p") for h, v in o["h"].items()}
    tiles = {t["h"]: t for t in ((part or {}).get("report") or {}).get("horizons") or []}
    if "7" in tiles:
        out["o7"] = tiles["7"]["lean"]                   # the week's lean as the report words it (earned or "even")
    return out


def build(now: float | None = None, list_rows=None, side=None, fetch_cb=None, fetch_cg=None,
          web_dir: Path | None = None, fetch_cats=None, fetch_index=None, fetch_onchain=None, fetch_cbh=None) -> dict:
    """One run: gather, refresh what is due, read, and return the board (the files are written by `main`).

    `fetch_cats` ((list fetch, category fetch)) and `fetch_index` stand in for CoinGecko in tests; a run handed its
    list (`list_rows`) and neither asks for no categories and no index pages. `fetch_cbh` stands in for Coinbase's
    hourly candles; a run handed its own daily fetch (`fetch_cb`) and not this one asks for no hourly candles."""
    now = _now() if now is None else now
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state = _load(STATE_PATH, {})
    errors: dict = {}
    if list_rows is None:
        coins, source = gather_list(state, errors)
    else:
        coins, source = list_rows, "CoinGecko"
    side = gather_side(errors) if side is None else side
    if fetch_cb is None and now - float(state.get("products_at") or 0) >= 86400:
        products(state, errors, now)
    stores = refresh_candles(coins, state, errors, now, fetch_cb=fetch_cb, fetch_cg=fetch_cg) if coins else {}
    if fetch_cbh is None and fetch_cb is None:
        fetch_cbh = C.fetch_cb_hourly
    hourly = _guarded(errors, "hourly", lambda: refresh_hourly(coins, state, errors, now, fetch_cbh), {}) \
        if coins and fetch_cbh else {}
    prices = {c["sym"]: c["price"] for c in coins if c.get("price")}
    kinds, reads = {}, {}
    for c in coins:
        rows = closed(stores.get(c["id"]), now)
        kinds[c["id"]] = R.kind_of(c["sym"], c["name"], c.get("price"), prices, rows[-READ_DAYS:] or None)
        if kinds[c["id"]] == "coin" and rows:
            r = R.read(rows[-READ_DAYS:])
            if r:
                reads[c["id"]] = r
    record, calls = record_for(stores, kinds, now) if stores else ({"calls": 0}, {})
    for cid, r in reads.items():
        if (calls.get(cid) or {}).get("n"):
            r["history"] = calls[cid]
    tables, outlook_record = _guarded(errors, "outlook", lambda: tables_for(stores, kinds, now), (None, {})) \
        if stores else (None, {})
    market = _guarded(errors, "market", lambda: market_context(coins, stores, kinds, side, now), {})
    mood_record = _guarded(errors, "mood_record", lambda: mood_record_for(stores, kinds, now), {}) if stores else {}
    momentum = _guarded(errors, "momentum", lambda: momentum_for(stores, kinds, now), {}) if stores else {}
    parts = _guarded(errors, "daily_parts", lambda: daily_parts(coins, stores, kinds, reads, tables, outlook_record,
                                                                 market, now), {})
    live = _guarded(errors, "live_record", lambda: log_and_grade(parts, stores, now, state), {})
    cats: dict = {}
    index = None
    if list_rows is None or fetch_cats is not None:
        fl, fc = fetch_cats or (None, None)
        cats = _guarded(errors, "categories", lambda: refresh_categories(state, errors, now, fl, fc), {})
    if list_rows is None or fetch_index is not None:
        index = _guarded(errors, "index", lambda: refresh_index(coins, errors, now, fetch_index), None)
    onchain = {}
    if list_rows is None or fetch_onchain is not None:
        onchain = _guarded(errors, "onchain_all", lambda: gather_onchain(state, errors, fetch_onchain), {})
        onchain = onchain_board(onchain, [c["id"] for c in coins], coins=coins)
    N.tag_coins(side.get("news") or [], coins)
    _write(STATE_PATH, state, compact=False)
    g = side.get("global") or {}
    rows_out = []
    for c in coins:
        row = _list_row(c, kinds.get(c["id"], "coin"), c["id"] in stores, cats.get(c["id"]))
        tech = (parts.get(c["id"]) or {}).get("tech") or {}
        row["tech"], row["tech_r"] = tech.get("label"), tech.get("rating")
        risk = (parts.get(c["id"]) or {}).get("risk") or {}
        # The screener's Risk columns: the day's numbers only, not the months' table (that is the coin file's).
        for key in ("vol_30", "btc_corr", "btc_beta", "vol_x"):
            row[key] = risk.get(key)
        row["fall_365"] = (risk.get("fall_365") or {}).get("pct")
        # The coin's own Fear & Greed on the list: its score and band, for the screener and the page's lists.
        mood = (parts.get(c["id"]) or {}).get("mood") or {}
        row["mood"], row["mood_b"] = mood.get("score"), mood.get("band")
        # Its three weeks' return and its place among the list's coins on it (the momentum rule's ranking).
        mom = (momentum.get("ranks") or {}).get(c["id"]) or {}
        row["mom3"], row["mom_p"], row["mom_f"] = mom.get("r"), mom.get("pct"), mom.get("fifth")
        rows_out.append(row)
    counts: dict = {}
    for c in coins:
        for label in cats.get(c["id"]) or []:
            counts[label] = counts.get(label, 0) + 1
    board = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "updated": int(now),
        "list_source": source,
        "attribution": {
            "market": "CoinGecko" if source == "CoinGecko" else source,
            "candles": sorted({{"coinbase": "Coinbase", "coingecko": "CoinGecko"}[s.get("source")]
                               for s in stores.values() if s.get("source") in ("coinbase", "coingecko")}),
            "fng": "Alternative.me" if side.get("fng") else None,
            "onchain": [n for n, on in (("DefiLlama", onchain.get("chains") or onchain.get("stables")
                                         or onchain.get("dexs") or onchain.get("apps")),
                                        ("mempool.space", onchain.get("btc")), ("Hyperliquid", onchain.get("perps")))
                         if on],
        },
        "global": g,
        "market": market,
        "onchain": onchain,
        "fng": (side.get("fng") or [])[-31:],
        "fng_year": fng_year(side.get("fng") or []),
        "coins": rows_out,
        "categories": [[label, kind, counts[label]] for label, kind, _ids in CATEGORIES if counts.get(label)],
        "trending": side.get("trending") or [],
        "news": side.get("news") or [],
        "read_record": record,
        "outlook_record": outlook_record,
        "mood_record": mood_record,
        "momentum_record": momentum.get("record"),
        "live_record": live,
        "reads": {cid: _screen_read(r, parts.get(cid)) for cid, r in reads.items()},
        "errors": errors,
    }
    full = {}
    for c in coins:
        part = parts.get(c["id"]) or {}
        r = reads.get(c["id"])
        if r or part.get("report"):
            full[c["id"]] = dict(r or {}, outlook=part.get("outlook"), report=part.get("report"))
    board["_reads_full"] = {"updated": int(now), "reads": full}
    board["_index"] = index
    board["_files"] = {c["id"]: coin_file(c, stores.get(c["id"]), now, parts.get(c["id"]), hourly.get(c["id"]))
                       for c in coins if c["id"] in stores}
    return board


def write_files(board: dict, out: Path) -> dict:
    """Each coin's page file (only when it changed), the coins that left the list removed after three days, the
    members' reads and reports (cryptoreads.json, paid whole, only when they changed), the search index (when a
    page came in or it is an hour old), then the board itself through the gate (its `reads` members' only)."""
    from engine import gate
    files = board.pop("_files", {})
    reads_full = board.pop("_reads_full", None)
    index = board.pop("_index", None)
    if reads_full is not None:
        # The reports change once a day per coin; the file is published when its content moved, not every run.
        body = json.dumps(reads_full.get("reads") or {}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha1(body.encode()).hexdigest()
        mark = STATE_DIR / "reads_digest.txt"
        try:
            last = mark.read_text(encoding="utf-8").strip()
        except OSError:
            last = ""
        target = out.parent / "cryptoreads.json"
        if digest != last or not target.exists():
            gate.publish(reads_full, target, target.name)
            mark.parent.mkdir(parents=True, exist_ok=True)
            wholefile.put(mark, digest)
    if index is not None:
        target = out.parent / "crypto_index.json"
        fresh = index.pop("fresh", False)
        stale = not target.exists() or time.time() - target.stat().st_mtime > 3600
        if fresh or stale:
            gate.publish(index, target, target.name)
    coin_dir = out.parent / COIN_DIR_NAME
    wrote = 0
    for cid, doc in files.items():
        if not C.ID_RE.fullmatch(cid):
            continue
        prev = _load(coin_dir / f"{cid}.json", {})
        # The seven-day line moves every run; the file is rewritten when its candles were asked for again (the
        # store's newest day or length moved) or the line is more than an hour old — not every five minutes.
        same_days = (prev.get("daily") or [[None]])[-1] == (doc["daily"] or [[None]])[-1] and \
            len(prev.get("daily") or []) == len(doc["daily"])
        # The hourly candles are asked for every HOURLY_EVERY_S, twice as often as the days: a fetch goes out in the
        # run that made it, and a store gone stale (refresh_hourly ships none after HOURLY_STALE_S) leaves the file
        # in the run that found it so. Waiting for the days, half the fetches never reached the page and the day's
        # candles read up to 95 minutes old; a stale store's stayed up to four hours (the review, 16 December 2026).
        same_hours = prev.get("hourly_at") == doc.get("hourly_at") and \
            len(prev.get("hourly") or []) == len(doc.get("hourly") or [])
        if same_days and same_hours and int(doc["updated"]) - int(prev.get("updated") or 0) < 3600:
            continue
        wrote += _write(coin_dir / f"{cid}.json", doc)
    keep = set(files)
    removed = 0
    if coin_dir.is_dir():
        for p in coin_dir.glob("*.json"):
            if p.stem not in keep and time.time() - p.stat().st_mtime > 3 * 86400:
                p.unlink(missing_ok=True)
                removed += 1
    gate.publish(board, out, out.name)
    return {"coin_files_written": wrote, "coin_files_removed": removed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--out", default=str(ROOT / "web" / "data" / "crypto.json"))
    ap.add_argument("--check", action="store_true",
                    help="gather and read, print what came back, write nothing to the site")
    args = ap.parse_args(argv)
    t0 = time.time()
    board = build()
    files = board.get("_files") or {}
    deep = (board.get("_reads_full") or {}).get("reads") or {}
    index = board.get("_index") or {}
    summary = (f"crypto: {len(board['coins'])} coins from {board['list_source'] or 'nowhere'}, "
               f"{len(files)} with candles, {len(board['reads'])} reads, "
               f"{sum(1 for r in deep.values() if r.get('report'))} reports, {len(board['news'])} headlines, "
               f"record {board['read_record'].get('calls', 0)} calls, "
               f"outlook tested on {len((board.get('outlook_record') or {}).get('by_h') or {})} horizons, "
               f"{(board.get('live_record') or {}).get('logged', 0)} outlooks logged, "
               f"{len(board.get('categories') or [])} categories, {len(index.get('coins') or [])} coins indexed, "
               f"{time.time() - t0:.1f}s")
    if args.check:
        print(summary)
        print("errors:", json.dumps(board["errors"], indent=1)[:3000])
        return 0 if board["coins"] else 1
    if not board["coins"]:
        print(summary + " — nothing written")
        print("errors:", json.dumps(board["errors"])[:1500])
        return 1
    took = write_files(board, Path(args.out))
    print(summary + f", {took['coin_files_written']} coin files written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
