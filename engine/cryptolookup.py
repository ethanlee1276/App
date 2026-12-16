"""Any coin, on demand: a member's lookup of a coin past the crypto page's own list.

The owner, 15 December 2026: "so users can go look up any coin they want to, whether it's on the Ethereum network,
Solana network, Bitcoin, like any coin possible". The list carries the 250 largest coins with their history, and the
search index the 2,500 largest; this reaches every coin CoinGecko knows (some seventeen thousand):

  search(q)   CoinGecko's /search: the coins whose name or ticker match, with their rank and logo.
  coin(id)    CoinGecko's /coins/{id} — the market numbers, every network the coin lives on with its contract
              address there, its categories, its links and its own description — and /coins/{id}/market_chart for a
              year of daily closes; drawn as the list's coins are: the price line, the indicator board on closes
              (a close carries no high or low), and the long view as far as a year allows.

ONE BUDGET FOR THE WHOLE BOX. Every lookup that has to go to CoinGecko spends from UPSTREAM_PER_MIN calls a minute,
shared by every member, so lookups can never take the crypto build's own allowance from CoinGecko's free tier. A
lookup that finds the budget spent answers from its last copy if it has one, and otherwise says to try again in a
minute — never a made-up answer. Every answer is kept an hour (search) or half an hour (a coin), so the same coin
asked for twice costs CoinGecko once.

Other people's strings — names, tickers, descriptions, links — are trimmed and checked here (links https only,
descriptions as plain text) and escaped again where the page draws them. Standard library only.

TWO HOLES CLOSED (16 December 2026). An id CoinGecko does not know spent a call every time it was asked, because a
404 writes no copy: one member asking for the same made-up id eight times a minute held the whole box's budget, and
the CoinGecko allowance behind it, every minute. CoinGecko's "no such coin" is now believed for NO_SUCH_TTL seconds,
in memory, and asking again costs nothing. And a coin's `updated` said now even when the answer was a copy kept from
hours or days before (the budget spent, or CoinGecko not answering): it is now the time of the copy itself, which is
also where the page ends the coin's 7-day line.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import threading
import time
import urllib.parse

from . import cryptocycle as Y
from . import cryptoread as R
from . import cryptotech as T
from .sources import coins as C
from .sources.fetch import DataUnavailable, _cache_path, fetch_json

#: CoinGecko calls a minute that members' lookups may spend, all of them together.
UPSTREAM_PER_MIN = 8
SEARCH_TTL = 3600
COIN_TTL = 1800
#: How long CoinGecko's own "no such coin" is believed, and how many such ids are remembered at once.
NO_SUCH_TTL = 3600
NO_SUCH_MAX = 5000
#: A search: letters, digits, spaces, dots and hyphens, 2 to 40 of them.
Q_RE = re.compile(r"[a-z0-9 .\-]{2,40}")
#: A link a coin's page may carry: https, no spaces or quotes, a sane length.
LINK_RE = re.compile(r"https://[^\s\"'<>]{3,200}")
DESC_MAX = 700


class Busy(Exception):
    """The box's lookup budget is spent and there is no last copy: try again in a minute."""


class NoSuchCoin(Exception):
    """CoinGecko knows no coin by that id."""


_calls: list = []
_no_such: dict = {}
_lock = threading.Lock()


def _spend(now: float | None = None) -> bool:
    """Take one call from the shared minute's budget, or return False when it is spent."""
    now = time.time() if now is None else now
    with _lock:
        while _calls and now - _calls[0] >= 60:
            _calls.pop(0)
        if len(_calls) >= UPSTREAM_PER_MIN:
            return False
        _calls.append(now)
        return True


def _get(url: str, name: str, ttl: int, fetch=None):
    """A CoinGecko answer: the kept copy while it is fresh; the wire when the budget allows; the last copy, however
    old, when it does not; Busy when there is none."""
    path = _cache_path(name)
    fresh = path.exists() and time.time() - path.stat().st_mtime < ttl
    if fresh or _spend():
        if fetch is not None and not fresh:
            data = fetch(url)
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data), encoding="utf-8")
            except OSError:
                pass
            return data
        return fetch_json(url, name, ttl=ttl, headers=C.cg_headers(), timeout=C.TIMEOUT)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Busy("the lookup budget is spent for this minute") from None


def _copy_time(name: str, now: float) -> int:
    """When the copy behind an answer was taken: the kept file's own time (a read from CoinGecko writes it; a last
    copy keeps its age), never later than now; now when there is no file to ask."""
    try:
        return int(min(_cache_path(name).stat().st_mtime, now))
    except OSError:
        return int(now)


def search(q: str, fetch=None) -> dict:
    """{"q", "coins": [{id, sym, name, rank, img}]}: CoinGecko's matches, at most 25, ranked coins first."""
    q = re.sub(r"\s+", " ", str(q or "").strip().lower())
    if not Q_RE.fullmatch(q):
        raise ValueError("a search is 2 to 40 letters, digits, spaces, dots or hyphens")
    url = f"{C.cg_base()}/search?query={urllib.parse.quote(q)}"
    name = "cg_search_" + hashlib.sha1(q.encode()).hexdigest()[:16] + ".json"
    data = _get(url, name, SEARCH_TTL, fetch)
    out = []
    for c in (data.get("coins") if isinstance(data, dict) else None) or []:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "")
        if not C.ID_RE.fullmatch(cid):
            continue
        img = str(c.get("large") or c.get("thumb") or "")
        rank = c.get("market_cap_rank")
        out.append({"id": cid, "sym": C._text(c.get("symbol"), 15).upper(), "name": C._text(c.get("name")),
                    "rank": int(rank) if isinstance(rank, (int, float)) and rank > 0 else None,
                    "img": img if C.IMAGE_RE.fullmatch(img) else None})
    out.sort(key=lambda r: (r["rank"] is None, r["rank"] or 0))
    return {"q": q, "coins": out[:25]}


def _desc(text) -> str:
    """CoinGecko's description as plain text: tags dropped, entities read, cut at a sentence near DESC_MAX."""
    s = re.sub(r"<[^>]*>", " ", str(text or ""))
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    if len(s) <= DESC_MAX:
        return s
    cut = s[:DESC_MAX]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[:end + 1] if end > DESC_MAX // 2 else cut.rstrip() + "…")


def _links(links) -> dict:
    links = links if isinstance(links, dict) else {}
    out = {}
    home = [u for u in (links.get("homepage") or []) if isinstance(u, str) and LINK_RE.fullmatch(u)]
    if home:
        out["home"] = home[0]
    scan = [u for u in (links.get("blockchain_site") or []) if isinstance(u, str) and LINK_RE.fullmatch(u)]
    if scan:
        out["explorer"] = scan[0]
    repos = (links.get("repos_url") or {}).get("github") if isinstance(links.get("repos_url"), dict) else None
    code = [u for u in (repos or []) if isinstance(u, str) and LINK_RE.fullmatch(u)]
    if code:
        out["code"] = code[0]
    return out


def _networks(data) -> list:
    """[[network, contract address]] — where the coin lives as a token; a chain's own coin has none."""
    out = []
    plats = data.get("detail_platforms") if isinstance(data.get("detail_platforms"), dict) else {}
    if not plats and isinstance(data.get("platforms"), dict):
        plats = {k: {"contract_address": v} for k, v in data["platforms"].items()}
    for net, d in plats.items():
        addr = str((d or {}).get("contract_address") or "") if isinstance(d, dict) else ""
        if not net or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", str(net)):
            continue
        if addr and not re.fullmatch(r"[A-Za-z0-9_:.\-]{4,120}", addr):
            continue
        out.append([str(net), addr])
    return out[:20]


def coin(cid: str, fetch=None) -> dict:
    """A coin past the list, as the list's coins are drawn: market numbers, networks, links, a year of closes, the
    indicator board on closes, and the long view as far as a year allows."""
    if not C.ID_RE.fullmatch(str(cid or "")):
        raise ValueError("not a coin id")
    now = time.time()
    with _lock:
        for k in [k for k, t in _no_such.items() if now - t >= NO_SUCH_TTL]:
            del _no_such[k]
        if cid in _no_such:
            raise NoSuchCoin(cid)                  # CoinGecko said so within the hour: asking again costs nothing
    base = C.cg_base()
    try:
        info = _get(f"{base}/coins/{cid}?localization=false&tickers=false&market_data=true&community_data=false"
                    f"&developer_data=false&sparkline=true", f"cg_coin_{cid}.json", COIN_TTL, fetch)
    except DataUnavailable as exc:
        if getattr(exc, "status", None) == 404:
            with _lock:
                if len(_no_such) < NO_SUCH_MAX:
                    _no_such[cid] = now
            raise NoSuchCoin(cid) from None        # CoinGecko's own "no such coin", not an outage
        raise
    if not isinstance(info, dict) or info.get("id") != cid:
        raise NoSuchCoin(cid)
    chart = _get(f"{base}/coins/{cid}/market_chart?vs_currency=usd&days=365&interval=daily",
                 f"cg_daily_{cid}.json", COIN_TTL, fetch)
    md = info.get("market_data") if isinstance(info.get("market_data"), dict) else {}

    def usd(key):
        v = md.get(key)
        return C._num(v.get("usd")) if isinstance(v, dict) else C._num(v)

    img = (info.get("image") or {}).get("large") if isinstance(info.get("image"), dict) else None
    rows = C.parse_cg_daily(chart)
    rows = [r for r in rows if r[0] < now - now % 86400]           # the days that are over
    price = usd("current_price")
    doc = {
        "id": cid, "sym": C._text(info.get("symbol"), 15).upper(), "name": C._text(info.get("name")),
        "img": img if isinstance(img, str) and C.IMAGE_RE.fullmatch(img) else None,
        "rank": info.get("market_cap_rank") if isinstance(info.get("market_cap_rank"), int) else None,
        "price": price, "mcap": usd("market_cap"), "fdv": usd("fully_diluted_valuation"), "vol": usd("total_volume"),
        "high_24h": usd("high_24h"), "low_24h": usd("low_24h"),
        "chg_24h": C._num(md.get("price_change_percentage_24h")), "chg_7d": C._num(md.get("price_change_percentage_7d")),
        "chg_30d": C._num(md.get("price_change_percentage_30d")), "chg_1y": C._num(md.get("price_change_percentage_1y")),
        "ath": usd("ath"), "ath_chg": usd("ath_change_percentage"),
        "circ": C._num(md.get("circulating_supply")), "total": C._num(md.get("total_supply")),
        "max": C._num(md.get("max_supply")),
        "cats": [C._text(x, 60) for x in (info.get("categories") or []) if isinstance(x, str) and x.strip()][:12],
        "networks": _networks(info), "links": _links(info.get("links")),
        "desc": _desc((info.get("description") or {}).get("en") if isinstance(info.get("description"), dict) else ""),
        "daily": [[r[0], None, None, None, R._round_price(r[4]), None if r[5] is None else round(r[5], 2)] for r in rows],
        "spark7": C._spark(((md.get("sparkline_7d") or {}).get("price")) if isinstance(md.get("sparkline_7d"), dict) else []),
        "updated": _copy_time(f"cg_coin_{cid}.json", now),
    }
    doc["weekly"] = [[w[0], None, None, None, R._round_price(w[4]), None if w[5] is None else round(w[5], 2)]
                     for w in Y.weekly_candles(rows)]
    kind = R.kind_of(doc["sym"], doc["name"], price, None, rows or None)
    doc["kind"] = kind
    doc["tech"] = T.summary(rows) if kind == "coin" else None
    doc["cycle"] = Y.cycle(rows, cid) if kind == "coin" and len(rows) >= 200 else None
    return doc
