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

from engine import cryptoread as R                                    # noqa: E402
from engine.sources import coins as C                                 # noqa: E402
from engine.sources import cryptonews as N                            # noqa: E402
from engine.sources.fetch import DataUnavailable                      # noqa: E402

STATE_DIR = ROOT / "data" / "crypto"
DAILY_DIR = STATE_DIR / "daily"
STATE_PATH = STATE_DIR / "state.json"
RECORD_PATH = STATE_DIR / "record.json"
COIN_DIR_NAME = "crypto"

#: Coins on the page, by market cap.
TOP = 100
#: Candles asked for per run: the stalest coins first. A run every five minutes refreshes every coin's last 300
#: days about once an hour.
CANDLE_BUDGET = 12
#: Older pages of history per run (once per coin, ever: old candles do not change).
DEEP_BUDGET = 6
#: CoinGecko's daily closes per run, for coins Coinbase does not list (CoinGecko's free tiers are the tight ones).
CG_DAILY_BUDGET = 2
#: How old a coin's candles may get before it is due again, from each source.
CANDLE_EVERY_S = 3600
CG_DAILY_EVERY_S = 12 * 3600
#: Days of history kept per coin, and shipped in its page file.
KEEP_DAYS = 900
SHIP_DAYS = 730
#: Seconds between two requests to the same host in one run.
PACE_S = 0.25
#: Seconds a run may spend asking for candles. The launcher stops the whole build at 280 seconds; candles that did
#: not fit wait for the next run, stalest first, and the list and the news are never kept waiting for them.
CANDLE_TIME_S = 100
#: Coinbase's price and CoinGecko's must agree this closely, or the Coinbase market is another coin of the same
#: ticker and is not used.
AGREE = 0.10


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
def _store_path(cid: str) -> Path:
    return DAILY_DIR / f"{cid}.json"


def _merge(old: list, new: list) -> list:
    by_t = {r[0]: r for r in old}
    for r in new:
        by_t[r[0]] = r
    rows = [by_t[t] for t in sorted(by_t)]
    return rows[-KEEP_DAYS:]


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
    """Ask for the candles that are due, stalest first, inside this run's budgets. Returns {id: rows} for every coin
    on the list that has a store (fresh or kept)."""
    fetch_cb = fetch_cb or C.fetch_cb_daily
    fetch_cg = fetch_cg or C.fetch_cg_daily
    prods = state.get("products") or {}
    meta = state.setdefault("candles", {})
    out: dict = {}
    due_cb, due_cg = [], []
    for c in coins:
        cid = c["id"]
        m = meta.setdefault(cid, {})
        product = prods.get(c["sym"])
        if product and m.get("mismatch") == product:
            product = None                           # Coinbase's market of this ticker is another coin
        m["product"] = product
        last = float(m.get("at") or 0)
        if product and now - last >= CANDLE_EVERY_S:
            due_cb.append((last, c))
        elif not product and now - last >= CG_DAILY_EVERY_S:
            due_cg.append((last, c))
    due_cb.sort(key=lambda x: x[0])
    due_cg.sort(key=lambda x: x[0])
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
        if rows and c.get("price") and abs(rows[-1][4] / c["price"] - 1) > AGREE:
            meta[cid]["mismatch"] = product                     # same ticker, different coin: use CoinGecko's
            meta[cid]["at"] = 0
            continue
        old = _load(_store_path(cid), {}).get("rows") or [] if meta[cid].get("source") == "coinbase" else []
        merged = _merge(old, rows)
        _write(_store_path(cid), {"source": "coinbase", "product": product, "rows": merged})
        meta[cid].update({"at": now, "source": "coinbase", "full_page": len(rows) >= C.CB_MAX - 1})
    # Older pages, once per coin: a coin whose first page was full may have more behind it.
    deep = 0
    for c in coins:
        if deep >= DEEP_BUDGET or time.time() > stop_at:
            break
        m = meta.get(c["id"]) or {}
        if m.get("source") != "coinbase" or not m.get("full_page") or m.get("deep_done"):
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
        if rows:
            _write(_store_path(cid), {"source": "coingecko", "product": None, "rows": rows[-KEEP_DAYS:]})
            meta[cid].update({"at": now, "source": "coingecko", "full_page": False})
    if cg_errors:
        errors["coingecko_daily"] = dict(list(cg_errors.items())[:8])
    for c in coins:
        store = _load(_store_path(c["id"]), None)
        if store and store.get("rows"):
            out[c["id"]] = store
    return out


def complete(rows: list, now: float) -> list:
    """The days that are over: today's candle is still being made, and the read and its record use closes only."""
    today = _today(now)
    return [r for r in rows if r[0] < today]


# --- the read's record, worked out once a day ----------------------------------------------------------------------
#: Weekly calls a coin's chart marks: half a year of them.
CALLS_SHOWN = 26


def record_for(stores: dict, kinds: dict, now: float) -> tuple:
    """(the read's record over every coin, {coin: its own calls}), worked out once a day and kept between runs."""
    key_src = sorted((cid, (s.get("rows") or [[0]])[-1][0], len(s.get("rows") or []))
                     for cid, s in stores.items() if kinds.get(cid) == "coin")
    key = hashlib.sha1(json.dumps([_today(now), key_src]).encode()).hexdigest()
    old = _load(RECORD_PATH, {})
    if old.get("key") == key and old.get("record") and isinstance(old.get("calls"), dict):
        return old["record"], old["calls"]
    by_coin = {cid: R.samples(complete(s["rows"], now)) for cid, s in stores.items() if kinds.get(cid) == "coin"}
    rec = R.record(by_coin)
    rec["built_at"] = int(now)
    calls = {cid: coin_calls(samples) for cid, samples in by_coin.items()}
    _write(RECORD_PATH, {"key": key, "record": rec, "calls": calls})
    return rec, calls


def coin_calls(samples: list) -> dict:
    """One coin's own record: every weekly call with a direction, how many went its way, and the last half-year of
    them to mark on its chart — [day, "up"/"down", the week's move in percent, right]."""
    made = [(day, lean, move) for day, lean, _strong, move, _inside in samples if lean != "mixed" and move != 0]
    right = sum(1 for _day, lean, move in made if (move > 0) == (lean == "up"))
    shown = [[day * C.DAY, lean, round(move * 100, 2), (move > 0) == (lean == "up")]
             for day, lean, move in made[-CALLS_SHOWN:]]
    return {"n": len(made), "right": right, "calls": shown}


# --- the files -----------------------------------------------------------------------------------------------------
def _round_row(r: list) -> list:
    t, o, h, lo, c, v = r[:6]
    return [t, R._round_price(o), R._round_price(h), R._round_price(lo), R._round_price(c),
            None if v is None else round(v, 2)]


def coin_file(c: dict, store: dict | None, now: float) -> dict:
    """One coin's page file: its daily candles (the last two years), its seven-day line, where they came from."""
    rows = (store or {}).get("rows") or []
    ohlc = bool(rows) and all(r[1] is not None for r in rows[-30:])
    return {
        "id": c["id"], "sym": c["sym"], "name": c["name"],
        "source": {"coinbase": "Coinbase", "coingecko": "CoinGecko"}.get((store or {}).get("source"), None),
        "product": (store or {}).get("product"), "ohlc": ohlc,
        "daily": [_round_row(r) for r in rows[-SHIP_DAYS:]],
        "spark7": c.get("spark") or [], "spark_end": c.get("updated") or int(now),
        "updated": int(now),
    }


def _list_row(c: dict, kind: str, has_chart: bool) -> dict:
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
    if kind == "wrapped":
        row["wraps"] = R.wraps(c.get("sym"))
    return row


def build(now: float | None = None, list_rows=None, side=None, fetch_cb=None, fetch_cg=None,
          web_dir: Path | None = None) -> dict:
    """One run: gather, refresh what is due, read, and return the board (the files are written by `main`)."""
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
    prices = {c["sym"]: c["price"] for c in coins if c.get("price")}
    kinds, reads = {}, {}
    for c in coins:
        rows = (stores.get(c["id"]) or {}).get("rows") or []
        kinds[c["id"]] = R.kind_of(c["sym"], c["name"], c.get("price"), prices, complete(rows, now) or None)
        if kinds[c["id"]] == "coin" and rows:
            r = R.read(complete(rows, now))
            if r:
                reads[c["id"]] = r
    record, calls = record_for(stores, kinds, now) if stores else ({"calls": 0}, {})
    for cid, r in reads.items():
        if (calls.get(cid) or {}).get("n"):
            r["history"] = calls[cid]
    N.tag_coins(side.get("news") or [], coins)
    _write(STATE_PATH, state, compact=False)
    g = side.get("global") or {}
    board = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "updated": int(now),
        "list_source": source,
        "attribution": {
            "market": "CoinGecko" if source == "CoinGecko" else source,
            "candles": sorted({{"coinbase": "Coinbase", "coingecko": "CoinGecko"}[s.get("source")]
                               for s in stores.values() if s.get("source") in ("coinbase", "coingecko")}),
            "fng": "Alternative.me" if side.get("fng") else None,
        },
        "global": g,
        "fng": side.get("fng") or [],
        "coins": [_list_row(c, kinds.get(c["id"], "coin"), c["id"] in stores) for c in coins],
        "trending": side.get("trending") or [],
        "news": side.get("news") or [],
        "read_record": record,
        "reads": reads,
        "errors": errors,
    }
    board["_files"] = {c["id"]: coin_file(c, stores.get(c["id"]), now) for c in coins if c["id"] in stores}
    return board


def write_files(board: dict, out: Path) -> dict:
    """Each coin's page file (only when it changed), the coins that left the list removed after three days, then
    the board itself through the gate (its `reads` members' only)."""
    from engine import gate
    files = board.pop("_files", {})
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
        if same_days and int(doc["updated"]) - int(prev.get("updated") or 0) < 3600:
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
    summary = (f"crypto: {len(board['coins'])} coins from {board['list_source'] or 'nowhere'}, "
               f"{len(files)} with candles, {len(board['reads'])} reads, {len(board['news'])} headlines, "
               f"record {board['read_record'].get('calls', 0)} calls, {time.time() - t0:.1f}s")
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
