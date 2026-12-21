"""Crypto market data for the crypto page — free feeds, each failing on its own.

  CoinGecko (api.coingecko.com/api/v3): the market list — top coins by market cap with price, 1h/24h/7d/30d/1y
    moves, market cap, volume, supply, all-time high and low, a seven-day price line and the coin's logo — plus the
    whole market's totals (/global) and what people are searching for (/search/trending). It works without a key;
    with QB_COINGECKO_KEY set (a free Demo key, or a paid one with QB_COINGECKO_PLAN=pro) it is sent as CoinGecko's
    own header. CoinGecko asks every page that shows its data to credit it, and the page does.
  Coinbase Exchange (api.exchange.coinbase.com): daily candles — open, high, low, close and volume — for every coin
    it lists against the dollar, up to 300 a request, no key. A coin Coinbase does not list takes CoinGecko's daily
    closes instead, and its chart is a line, not candles: we never invent an open, a high or a low. The same coins'
    hourly candles (the latest 350 hours, one request that names no range) draw the chart's day and week; a coin
    Coinbase does not list keeps CoinGecko's hourly line there.
  CoinPaprika (api.coinpaprika.com): the list again, for when CoinGecko turns the box away.
  Alternative.me: the Crypto Fear & Greed Index, 0-100, one value a day.

Every parser here is PURE and takes the decoded JSON, so the fixtures test them without a network. Names and
symbols are other people's strings: they are trimmed here and escaped where the page draws them, and a coin's id —
which names a file — must match `ID_RE` or the coin is dropped.
"""

from __future__ import annotations

import datetime as _dt
import math
import os
import re

from .fetch import DataUnavailable, fetch_json

CG_FREE = "https://api.coingecko.com/api/v3"
CG_PRO = "https://pro-api.coingecko.com/api/v3"
CB_BASE = "https://api.exchange.coinbase.com"
CP_BASE = "https://api.coinpaprika.com/v1"
#: A year and a bit of the index, daily: the page shows today's against a day, a week, a month and a year ago.
FNG_URL = "https://api.alternative.me/fng/?limit=400"

#: A coin id names a file under web/data/crypto/: CoinGecko's own ids are lower-case words and hyphens.
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
#: A Coinbase product against the dollar.
PRODUCT_RE = re.compile(r"[A-Z0-9]{1,15}-USD")
#: Logos are CoinGecko's own, from its own image hosts, over https.
IMAGE_RE = re.compile(r"https://(?:coin-images|assets)\.coingecko\.com/[A-Za-z0-9_./%-]{1,300}(?:\?[0-9]{1,15})?")
#: A CoinGecko category id names a cache file and goes in a query string: lower-case words and hyphens only.
CAT_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
#: The logo host every index row shares; the index keeps only what follows it, and the page puts it back.
IMG_PREFIX = "https://coin-images.coingecko.com/coins/images/"
#: Coinbase answers at most this many candles a request.
CB_MAX = 300
#: Seconds any one request may take. The build runs under the launcher's own time limit, and one host that hangs
#: for the fetch layer's default 45 seconds, a few times over, would cost the whole run and write nothing.
TIMEOUT = 20
DAY = 86400
HOUR = 3600


def key() -> str:
    return (os.environ.get("QB_COINGECKO_KEY") or "").strip()


def pro() -> bool:
    return bool(key()) and (os.environ.get("QB_COINGECKO_PLAN") or "").strip().lower() == "pro"


def cg_base() -> str:
    return CG_PRO if pro() else CG_FREE


def cg_headers() -> dict:
    k = key()
    if not k:
        return {"Accept": "application/json"}
    return {"Accept": "application/json", ("x-cg-pro-api-key" if pro() else "x-cg-demo-api-key"): k}


# --- fetches (thin) ------------------------------------------------------------------------------------------------
def fetch_markets(per_page: int = 100, page: int = 1, ttl: int = 300):
    url = (f"{cg_base()}/coins/markets?vs_currency=usd&order=market_cap_desc&per_page={int(per_page)}"
           f"&page={int(page)}&sparkline=true&price_change_percentage=1h,24h,7d,30d,1y")
    return fetch_json(url, f"cg_markets_{int(page)}.json", ttl=ttl, headers=cg_headers(), timeout=TIMEOUT)


def fetch_global(ttl: int = 900):
    return fetch_json(f"{cg_base()}/global", "cg_global.json", ttl=ttl, headers=cg_headers(), timeout=TIMEOUT)


def fetch_trending(ttl: int = 1800):
    return fetch_json(f"{cg_base()}/search/trending", "cg_trending.json", ttl=ttl, headers=cg_headers(), timeout=TIMEOUT)


def fetch_cg_daily(coin_id: str, days: int = 365, ttl: int = 6 * 3600):
    if not ID_RE.fullmatch(coin_id or ""):
        raise DataUnavailable(f"not a coin id: {coin_id!r}")
    url = f"{cg_base()}/coins/{coin_id}/market_chart?vs_currency=usd&days={int(days)}&interval=daily"
    return fetch_json(url, f"cg_daily_{coin_id}.json", ttl=ttl, headers=cg_headers(), stale_ok=False, timeout=TIMEOUT)


def fetch_paprika(ttl: int = 300):
    return fetch_json(f"{CP_BASE}/tickers?quotes=USD", "cp_tickers.json", ttl=ttl, timeout=TIMEOUT)


def fetch_cb_products(ttl: int = 24 * 3600):
    return fetch_json(f"{CB_BASE}/products", "cb_products.json", ttl=ttl, timeout=TIMEOUT)


def fetch_cb_daily(product: str, start: int | None = None, end: int | None = None):
    """Coinbase's daily candles for one product: the latest 300 days, or the 300 days ending at `end`."""
    if not PRODUCT_RE.fullmatch(product or ""):
        raise DataUnavailable(f"not a Coinbase dollar product: {product!r}")
    url = f"{CB_BASE}/products/{product}/candles?granularity={DAY}"
    name = f"cb_daily_{product}"
    if start is not None and end is not None:
        url += f"&start={_iso(start)}&end={_iso(end)}"
        name += f"_{int(start) // DAY}"
    # ttl 0: the builder keeps its own store and decides when a coin is due; a refusal must say so (stale_ok
    # False) rather than hand back the last copy as if it were new.
    return fetch_json(url, name + ".json", ttl=0, stale_ok=False, timeout=TIMEOUT)


def fetch_cb_hourly(product: str):
    """Coinbase's hourly candles for one product: the latest 350 hours, the hour still running among them (the first
    answers on the box, 17 December 2026: 350 hours each; a range asked for is held to CB_MAX)."""
    if not PRODUCT_RE.fullmatch(product or ""):
        raise DataUnavailable(f"not a Coinbase dollar product: {product!r}")
    # ttl 0 and no stale copy, as the daily candles: the builder keeps its own store and decides when a coin is due.
    return fetch_json(f"{CB_BASE}/products/{product}/candles?granularity={HOUR}", f"cb_hourly_{product}.json", ttl=0,
                      stale_ok=False, timeout=TIMEOUT)


def fetch_fng(ttl: int = 3600):
    return fetch_json(FNG_URL, "fng.json", ttl=ttl, timeout=TIMEOUT)


def fetch_categories_list(ttl: int = 7 * 86400):
    """CoinGecko's category ids and names (networks and sectors), asked for once a week."""
    return fetch_json(f"{cg_base()}/coins/categories/list", "cg_categories.json", ttl=ttl, headers=cg_headers(),
                      timeout=TIMEOUT)


def fetch_category(cat_id: str, ttl: int = 86400):
    """The largest 250 coins in one CoinGecko category, by market cap: which coins are on a network or in a sector."""
    if not CAT_RE.fullmatch(cat_id or ""):
        raise DataUnavailable(f"not a category id: {cat_id!r}")
    url = (f"{cg_base()}/coins/markets?vs_currency=usd&category={cat_id}&order=market_cap_desc&per_page=250"
           f"&page=1&sparkline=false")
    return fetch_json(url, f"cg_cat_{cat_id}.json", ttl=ttl, headers=cg_headers(), timeout=TIMEOUT)


def fetch_index_page(page: int, ttl: int = 86400):
    """One page of 250 coins by market cap, without the seven-day line: the search index past the page's own list."""
    url = (f"{cg_base()}/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page={int(page)}"
           f"&sparkline=false&price_change_percentage=24h,7d")
    return fetch_json(url, f"cg_index_{int(page)}.json", ttl=ttl, headers=cg_headers(), timeout=TIMEOUT)


def _iso(epoch: int) -> str:
    return _dt.datetime.fromtimestamp(int(epoch), _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- parsers (pure) ------------------------------------------------------------------------------------------------
def _num(v):
    """A finite float, or None. Strings of digits count (some feeds quote their numbers)."""
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _pos(v):
    f = _num(v)
    return f if f is not None and f > 0 else None


def _text(v, n: int = 60) -> str:
    s = re.sub(r"\s+", " ", str(v or "")).strip()
    return s[:n]


def _epoch(iso) -> int | None:
    if not iso:
        return None
    try:
        return int(_dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def _spark(prices, keep: int = 168) -> list:
    """CoinGecko's seven-day line (about one price an hour), finite and positive, at most `keep` points."""
    pts = [p for p in (_pos(x) for x in (prices or [])) if p is not None]
    if len(pts) > keep:
        step = len(pts) / keep
        pts = [pts[int(i * step)] for i in range(keep - 1)] + [pts[-1]]
    return [_sig(p) for p in pts]


def _sig(v, digits: int = 6):
    """A price to `digits` significant figures: enough for a chart, a third of the bytes."""
    if v is None or v == 0:
        return v
    return float(f"{v:.{digits}g}")


def parse_markets(data) -> list:
    """CoinGecko /coins/markets → rows the page reads. A row without an id we can name a file by, a price or a
    rank is dropped; everything else that is missing stays None and the page shows a dash."""
    out = []
    for c in data if isinstance(data, list) else []:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "")
        price = _pos(c.get("current_price"))
        rank = _pos(c.get("market_cap_rank"))
        if not ID_RE.fullmatch(cid) or price is None or rank is None:
            continue
        img = str(c.get("image") or "")
        spark = (c.get("sparkline_in_7d") or {}).get("price") if isinstance(c.get("sparkline_in_7d"), dict) else None
        out.append({
            "id": cid, "sym": _text(c.get("symbol"), 15).upper(), "name": _text(c.get("name")),
            "img": img if IMAGE_RE.fullmatch(img) else None,
            "rank": int(rank), "price": price,
            "mcap": _pos(c.get("market_cap")), "fdv": _pos(c.get("fully_diluted_valuation")),
            "vol": _pos(c.get("total_volume")),
            "high_24h": _pos(c.get("high_24h")), "low_24h": _pos(c.get("low_24h")),
            "chg_1h": _num(c.get("price_change_percentage_1h_in_currency")),
            "chg_24h": _num(c.get("price_change_percentage_24h_in_currency", c.get("price_change_percentage_24h"))),
            "chg_7d": _num(c.get("price_change_percentage_7d_in_currency")),
            "chg_30d": _num(c.get("price_change_percentage_30d_in_currency")),
            "chg_1y": _num(c.get("price_change_percentage_1y_in_currency")),
            "mcap_chg_24h": _num(c.get("market_cap_change_percentage_24h")),
            "circ": _pos(c.get("circulating_supply")), "total": _pos(c.get("total_supply")),
            "max": _pos(c.get("max_supply")),
            "ath": _pos(c.get("ath")), "ath_chg": _num(c.get("ath_change_percentage")),
            "ath_at": _epoch(c.get("ath_date")),
            "atl": _pos(c.get("atl")), "atl_chg": _num(c.get("atl_change_percentage")),
            "atl_at": _epoch(c.get("atl_date")),
            "updated": _epoch(c.get("last_updated")),
            "spark": _spark(spark),
        })
    out.sort(key=lambda r: r["rank"])
    return out


def parse_categories_list(data) -> dict:
    """CoinGecko /coins/categories/list → {category id: its name}."""
    out = {}
    for c in data if isinstance(data, list) else []:
        if isinstance(c, dict) and CAT_RE.fullmatch(str(c.get("category_id") or "")):
            out[str(c["category_id"])] = _text(c.get("name"), 80)
    return out


def parse_ids(data) -> list:
    """The coin ids in a /coins/markets answer, in its order (a category's members)."""
    return [str(c["id"]) for c in (data if isinstance(data, list) else [])
            if isinstance(c, dict) and ID_RE.fullmatch(str(c.get("id") or ""))]


def parse_index(data) -> list:
    """One /coins/markets page as the search index's compact rows: [id, symbol, name, logo (the part after
    IMG_PREFIX, or None), rank, price, market cap, 24h move %, 7d move %]."""
    out = []
    for c in data if isinstance(data, list) else []:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "")
        rank = _pos(c.get("market_cap_rank"))
        if not ID_RE.fullmatch(cid) or rank is None:
            continue
        img = str(c.get("image") or "")
        tail = img[len(IMG_PREFIX):] if img.startswith(IMG_PREFIX) and IMAGE_RE.fullmatch(img) else None
        chg24 = _num(c.get("price_change_percentage_24h_in_currency", c.get("price_change_percentage_24h")))
        chg7 = _num(c.get("price_change_percentage_7d_in_currency"))
        price = _pos(c.get("current_price"))
        out.append([cid, _text(c.get("symbol"), 15).upper(), _text(c.get("name")), tail, int(rank),
                    _sig(price) if price else None, _sig(_pos(c.get("market_cap")), 4) if _pos(c.get("market_cap")) else None,
                    None if chg24 is None else round(chg24, 2), None if chg7 is None else round(chg7, 2)])
    return out


def parse_global(data) -> dict:
    """CoinGecko /global → the whole market's totals."""
    d = data.get("data") if isinstance(data, dict) else None
    if not isinstance(d, dict):
        return {}
    cap = d.get("total_market_cap") if isinstance(d.get("total_market_cap"), dict) else {}
    vol = d.get("total_volume") if isinstance(d.get("total_volume"), dict) else {}
    pct = d.get("market_cap_percentage") if isinstance(d.get("market_cap_percentage"), dict) else {}
    out = {
        "mcap": _pos(cap.get("usd")), "vol": _pos(vol.get("usd")),
        "mcap_chg_24h": _num(d.get("market_cap_change_percentage_24h_usd")),
        "btc_dom": _num(pct.get("btc")), "eth_dom": _num(pct.get("eth")),
        "coins": _pos(d.get("active_cryptocurrencies")), "markets": _pos(d.get("markets")),
        "updated": _pos(d.get("updated_at")),
    }
    return out if out["mcap"] else {}


def parse_trending(data, keep: int = 10) -> list:
    """CoinGecko /search/trending → the coins most searched for in the last day, in its order."""
    out = []
    coins = data.get("coins") if isinstance(data, dict) else None
    for wrap in coins if isinstance(coins, list) else []:
        item = wrap.get("item") if isinstance(wrap, dict) else None
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id") or "")
        if not ID_RE.fullmatch(cid):
            continue
        d = item.get("data") if isinstance(item.get("data"), dict) else {}
        chg = d.get("price_change_percentage_24h")
        thumb = str(item.get("small") or item.get("thumb") or "")
        out.append({"id": cid, "sym": _text(item.get("symbol"), 15).upper(), "name": _text(item.get("name")),
                    "rank": int(_pos(item.get("market_cap_rank")) or 0) or None,
                    "price": _pos(d.get("price")),
                    "chg_24h": _num(chg.get("usd")) if isinstance(chg, dict) else _num(chg),
                    "img": thumb if IMAGE_RE.fullmatch(thumb) else None})
        if len(out) >= keep:
            break
    return out


def parse_paprika(data, known: dict | None = None, keep: int = 100) -> list:
    """CoinPaprika /tickers → the same rows as `parse_markets`, for when CoinGecko is away.

    CoinPaprika names coins its own way ("btc-bitcoin"), so a row takes the CoinGecko id the last CoinGecko list
    gave the same symbol and name (`known`: {(SYM, name): row}); a coin CoinGecko never listed is dropped, because
    its chart and its page are keyed by that id. No seven-day line and no logo: the page draws without them."""
    known = known or {}
    out = []
    rows = data if isinstance(data, list) else []
    for c in sorted((r for r in rows if isinstance(r, dict)), key=lambda r: _pos(r.get("rank")) or 1e9):
        q = ((c.get("quotes") or {}).get("USD") or {}) if isinstance(c.get("quotes"), dict) else {}
        sym = _text(c.get("symbol"), 15).upper()
        name = _text(c.get("name"))
        prev = known.get((sym, name.lower()))
        price = _pos(q.get("price"))
        rank = _pos(c.get("rank"))
        if not prev or price is None or rank is None:
            continue
        out.append({
            "id": prev["id"], "sym": sym, "name": name, "img": prev.get("img"), "rank": int(rank), "price": price,
            "mcap": _pos(q.get("market_cap")), "fdv": None, "vol": _pos(q.get("volume_24h")),
            "high_24h": None, "low_24h": None,
            "chg_1h": _num(q.get("percent_change_1h")), "chg_24h": _num(q.get("percent_change_24h")),
            "chg_7d": _num(q.get("percent_change_7d")), "chg_30d": _num(q.get("percent_change_30d")),
            "chg_1y": _num(q.get("percent_change_1y")), "mcap_chg_24h": _num(q.get("market_cap_change_24h")),
            "circ": _pos(c.get("circulating_supply")), "total": _pos(c.get("total_supply")),
            "max": _pos(c.get("max_supply")),
            "ath": _pos(q.get("ath_price")), "ath_chg": _num(q.get("percent_from_price_ath")),
            "ath_at": _epoch(q.get("ath_date")), "atl": None, "atl_chg": None, "atl_at": None,
            "updated": _epoch(c.get("last_updated")), "spark": [],
        })
        if len(out) >= keep:
            break
    return out


def parse_cb_products(data) -> dict:
    """Coinbase /products → {SYMBOL: "SYMBOL-USD"} for every dollar market that is trading."""
    out = {}
    for p in data if isinstance(data, list) else []:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        if (not PRODUCT_RE.fullmatch(pid) or p.get("quote_currency") != "USD"
                or str(p.get("status") or "online") != "online" or p.get("trading_disabled")
                or p.get("cancel_only")):
            continue
        out[str(p.get("base_currency") or pid[:-4]).upper()] = pid
    return out


def parse_cb_candles(data, step: int = DAY) -> list:
    """Coinbase candles ([time, low, high, open, close, volume], newest first) → [[t, o, h, l, c, v]] oldest first,
    one per day (one per hour with `step` HOUR), a malformed one dropped rather than drawn."""
    by_t = {}
    for row in data if isinstance(data, list) else []:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        t, lo, hi, op, cl, vol = (_num(x) for x in row[:6])
        if None in (t, lo, hi, op, cl) or min(lo, hi, op, cl) <= 0:
            continue
        if hi < max(op, cl, lo) or lo > min(op, cl, hi):
            continue
        t = int(t) - int(t) % step
        by_t[t] = [t, op, hi, lo, cl, vol if vol is not None and vol >= 0 else None]
    return [by_t[t] for t in sorted(by_t)]


def parse_cg_daily(data) -> list:
    """CoinGecko market_chart (interval=daily) → [[t, None, None, None, close, volume]] oldest first, one per day.

    CoinGecko gives a close and a volume a day, nothing else — so the open, high and low stay None, and the page
    draws a line. Its last point is "now", not a midnight: it becomes today's row, the day still being made.

    A POINT AT MIDNIGHT CLOSES THE DAY BEFORE (16 December 2026). CoinGecko's point at 00:00 UTC is the price at that
    moment, the close of the day that has just ended, and its volume is that day's. It was filed under the day that
    starts there, so every coin drawn from CoinGecko ran a day behind the coins drawn from Coinbase (a Coinbase candle
    at t closes at t plus a day): a finished day's own close was overwritten by today's price, and the correlation
    and beta with Bitcoin, which is drawn from Coinbase, paired each day's move with the next day's, near nothing for
    a coin that moves with it. A point at midnight is now filed under the day it closes; "now" stays today's row."""
    if not isinstance(data, dict):
        return []

    def day_of(t: int) -> int:
        return t - DAY if t % DAY == 0 else t - t % DAY

    vols = {}
    for p in data.get("total_volumes") or []:
        if isinstance(p, (list, tuple)) and len(p) >= 2 and _num(p[0]) is not None:
            vols[day_of(int(_num(p[0]) // 1000))] = _num(p[1])
    by_t = {}
    for p in data.get("prices") or []:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            continue
        ms, price = _num(p[0]), _pos(p[1])
        if ms is None or price is None:
            continue
        t = day_of(int(ms // 1000))
        by_t[t] = [t, None, None, None, price, vols.get(t)]
    return [by_t[t] for t in sorted(by_t)]


def parse_fng(data) -> list:
    """Alternative.me's Fear & Greed → [{t, value, label}] oldest first."""
    rows = data.get("data") if isinstance(data, dict) else None
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        v, t = _num(r.get("value")), _num(r.get("timestamp"))
        if v is None or t is None or not 0 <= v <= 100:
            continue
        out.append({"t": int(t), "value": int(round(v)), "label": _text(r.get("value_classification"), 20)})
    out.sort(key=lambda r: r["t"])
    return out
