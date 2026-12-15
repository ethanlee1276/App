"""On-chain and DeFi data for the crypto page — the measures the chain-data sites chart, from the free public APIs
that publish them, each failing on its own.

The owner, 15 December 2026: "there's so many websites like Chart Inspect and like a bunch of different websites that
have so many metrics and data we can access for our own site and use and put on the site as well".

  DefiLlama (api.llama.fi, stablecoins.llama.fi): the value locked on every chain and how it moved over a day and a
    week; the value locked in every app (lending, exchanges, staking — a DeFi token's own fundamentals); every
    stablecoin's supply and how it moved over a day, a week and a month (new dollars arriving on-chain is the
    market's fuel); the decentralised exchanges' volume, in all and chain by chain. Open data, no key; the page
    credits DefiLlama.
  mempool.space: Bitcoin's own network — the fee to get into the next block, the hash rate, the next difficulty
    adjustment and the block height.
  Hyperliquid (api.hyperliquid.xyz): the largest on-chain perpetual-futures exchange — each market's funding rate
    (what the side with more bets pays the other, hourly) and its open interest. Leverage, in a word: the crowd's
    lean and how much rides on it. Its public info endpoint answers a POST, which the shared GET-only fetch layer
    does not carry, so `_post_json` below does it with the same discipline (parse first, cache second, the last
    copy when the host does not answer).

Every parser here is PURE and takes the decoded JSON, so the fixtures test them without a network; a field that is
missing stays None and the page shows a dash. The hosts are reached from the box only: the first run there is where
these parsers meet the real answers, and the board's `errors` says what any of them answered.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request

from .coins import _num, _pos, _text
from .fetch import CACHE_DIR, USER_AGENT, DataUnavailable, fetch_json

HYPERLIQUID = "https://api.hyperliquid.xyz/info"
LLAMA = "https://api.llama.fi"
LLAMA_STABLES = "https://stablecoins.llama.fi"
MEMPOOL = "https://mempool.space/api"
TIMEOUT = 20
#: A chain's name in DefiLlama's paths: letters, digits, spaces, dots and hyphens.
CHAIN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .\-]{0,40}")


# --- fetches (thin) ------------------------------------------------------------------------------------------------
def fetch_chains(ttl: int = 3600):
    return fetch_json(f"{LLAMA}/v2/chains", "llama_chains.json", ttl=ttl, timeout=TIMEOUT)


def fetch_chain_history(chain: str, ttl: int = 6 * 3600):
    if not CHAIN_RE.fullmatch(chain or ""):
        raise ValueError(f"not a chain: {chain!r}")
    name = re.sub(r"[^a-z0-9]+", "_", chain.lower())
    return fetch_json(f"{LLAMA}/v2/historicalChainTvl/{chain.replace(' ', '%20')}", f"llama_tvl_{name}.json",
                      ttl=ttl, timeout=TIMEOUT)


def fetch_stablecoins(ttl: int = 3600):
    return fetch_json(f"{LLAMA_STABLES}/stablecoins?includePrices=false", "llama_stables.json", ttl=ttl,
                      timeout=TIMEOUT)


def fetch_dexs(ttl: int = 3600):
    return fetch_json(f"{LLAMA}/overview/dexs?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true",
                      "llama_dexs.json", ttl=ttl, timeout=TIMEOUT)


def fetch_protocols(ttl: int = 6 * 3600):
    """Every app DefiLlama tracks, with its value locked (a few megabytes: asked four times a day)."""
    return fetch_json(f"{LLAMA}/protocols", "llama_protocols.json", ttl=ttl, timeout=TIMEOUT)


def _post_json(url: str, body: dict, cache_name: str, ttl: int, timeout: int = TIMEOUT):
    """POST `body` as JSON and return the decoded answer, cached `ttl` seconds under data/cache/`cache_name`; on a
    failure the last copy, else DataUnavailable. A cached copy that does not parse is dropped, not served."""
    path = CACHE_DIR / cache_name
    if path.exists() and time.time() - path.stat().st_mtime < ttl:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            path.unlink(missing_ok=True)
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        data = json.loads(text)
    except Exception as exc:                                       # noqa: BLE001 — the last copy beats no answer
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                path.unlink(missing_ok=True)
        raise DataUnavailable(f"{url}: {exc}", status=getattr(exc, "code", None)) from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return data


def fetch_perps(ttl: int = 900):
    """Every Hyperliquid perpetual market's context: funding, open interest, mark price, the day's volume."""
    return _post_json(HYPERLIQUID, {"type": "metaAndAssetCtxs"}, "hl_perps.json", ttl)


def fetch_btc_fees(ttl: int = 600):
    return fetch_json(f"{MEMPOOL}/v1/fees/recommended", "mempool_fees.json", ttl=ttl, timeout=TIMEOUT)


def fetch_btc_difficulty(ttl: int = 1800):
    return fetch_json(f"{MEMPOOL}/v1/difficulty-adjustment", "mempool_difficulty.json", ttl=ttl, timeout=TIMEOUT)


def fetch_btc_hashrate(ttl: int = 3600):
    return fetch_json(f"{MEMPOOL}/v1/mining/hashrate/1m", "mempool_hashrate.json", ttl=ttl, timeout=TIMEOUT)


# --- parsers (pure) ------------------------------------------------------------------------------------------------
def parse_chains(data, keep: int = 25) -> list:
    """DefiLlama /v2/chains → [{name, tvl, sym, gecko_id}] largest first."""
    out = []
    for c in data if isinstance(data, list) else []:
        if not isinstance(c, dict):
            continue
        name = _text(c.get("name"), 40)
        tvl = _pos(c.get("tvl"))
        if not name or tvl is None or not CHAIN_RE.fullmatch(name):
            continue
        gid = str(c.get("gecko_id") or "")
        out.append({"name": name, "tvl": tvl, "sym": _text(c.get("tokenSymbol"), 12) or None,
                    "gecko_id": gid if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", gid) else None})
    out.sort(key=lambda r: -r["tvl"])
    return out[:keep]


def chain_changes(history) -> dict:
    """DefiLlama /v2/historicalChainTvl/{chain} ([{date, tvl}] by day) → the value locked's move over a day, a week
    and a month, in percent, from its last point."""
    by_day = {}
    for p in history if isinstance(history, list) else []:
        t = _num(p.get("date")) if isinstance(p, dict) else None
        v = _pos(p.get("tvl")) if isinstance(p, dict) else None
        if t is not None and v is not None:
            by_day[int(t) // 86400] = v                  # by UTC day: the last point can be stamped mid-day
    if len(by_day) < 2:
        return {}
    last_day = max(by_day)
    last = by_day[last_day]
    out = {}
    for key, days in (("chg_1d", 1), ("chg_7d", 7), ("chg_30d", 30)):
        then = by_day.get(last_day - days)
        if then:
            out[key] = round((last / then - 1) * 100, 2)
    return out


def parse_stablecoins(data, keep: int = 8) -> dict:
    """DefiLlama /stablecoins → {total, chg_1d, chg_7d, chg_30d, coins: [{name, sym, supply, gecko_id, chg_7d,
    chg_30d}]}, the dollar-pegged ones only (their supply is in dollars); `gecko_id` ties a coin to its page."""
    assets = data.get("peggedAssets") if isinstance(data, dict) else None
    rows = []
    tot = {"now": 0.0, "day": 0.0, "week": 0.0, "month": 0.0}
    for a in assets if isinstance(assets, list) else []:
        if not isinstance(a, dict) or str(a.get("pegType") or "peggedUSD") != "peggedUSD":
            continue

        def usd(key):
            v = a.get(key)
            return _pos(v.get("peggedUSD")) if isinstance(v, dict) else None
        now, day, week, month = usd("circulating"), usd("circulatingPrevDay"), usd("circulatingPrevWeek"), \
            usd("circulatingPrevMonth")
        if now is None:
            continue
        tot["now"] += now
        tot["day"] += day or now
        tot["week"] += week or now
        tot["month"] += month or now
        gid = str(a.get("gecko_id") or "")
        rows.append({"name": _text(a.get("name"), 40), "sym": _text(a.get("symbol"), 12).upper(), "supply": now,
                     "gecko_id": gid if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", gid) else None,
                     "chg_7d": round((now / week - 1) * 100, 2) if week else None,
                     "chg_30d": round((now / month - 1) * 100, 2) if month else None})
    if not rows:
        return {}
    rows.sort(key=lambda r: -r["supply"])

    def pct(then):
        return round((tot["now"] / then - 1) * 100, 2) if then else None
    return {"total": tot["now"], "chg_1d": pct(tot["day"]), "chg_7d": pct(tot["week"]), "chg_30d": pct(tot["month"]),
            "coins": rows[:keep]}


#: DefiLlama lists exchanges' own wallets and whole chains among its "protocols"; the apps are the rest.
NOT_APPS = {"CEX", "Chain"}


def parse_protocols(data, keep: int = 400) -> list:
    """DefiLlama /protocols → the apps by value locked, largest first: [{name, sym, gecko_id, tvl, chg_1d, chg_7d,
    category, chains}] (exchanges' wallets and chains left out; `gecko_id` ties an app to its token's page)."""
    out = []
    for p in data if isinstance(data, list) else []:
        if not isinstance(p, dict) or str(p.get("category") or "") in NOT_APPS:
            continue
        tvl = _pos(p.get("tvl"))
        name = _text(p.get("name"), 40)
        if tvl is None or not name:
            continue
        gid = str(p.get("gecko_id") or "")
        sym = _text(p.get("symbol"), 12)
        out.append({"name": name, "sym": sym if sym and sym != "-" else None,
                    "gecko_id": gid if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", gid) else None, "tvl": tvl,
                    "chg_1d": _num(p.get("change_1d")), "chg_7d": _num(p.get("change_7d")),
                    "category": _text(p.get("category"), 30) or None,
                    "chains": [_text(c, 30) for c in (p.get("chains") or []) if isinstance(c, str)][:3]})
    out.sort(key=lambda r: -r["tvl"])
    return out[:keep]


def parse_perps(data, keep: int = 80) -> list:
    """Hyperliquid's metaAndAssetCtxs ([meta, contexts], one context a market in the meta's order) → the markets by
    open interest in dollars: [{sym, funding_apr, oi_usd, vol_24h}]. Funding is paid every hour, so a year is
    24 × 365 of it. A "k" market (kPEPE) is a thousand of the coin a contract: its symbol is the coin's."""
    if not (isinstance(data, list) and len(data) == 2 and isinstance(data[0], dict) and isinstance(data[1], list)):
        return []
    universe = data[0].get("universe")
    out = []
    for u, c in zip(universe if isinstance(universe, list) else [], data[1]):
        if not isinstance(u, dict) or not isinstance(c, dict) or u.get("isDelisted"):
            continue
        name = _text(u.get("name"), 20)
        mark, oi = _pos(c.get("markPx")), _pos(c.get("openInterest"))
        if not name or mark is None or oi is None or not re.fullmatch(r"k?[A-Z0-9]{1,15}", name):
            continue
        funding = _num(c.get("funding"))
        out.append({"sym": name[1:] if name.startswith("k") and len(name) > 1 else name,
                    "funding_apr": round(funding * 24 * 365 * 100, 2) if funding is not None else None,
                    "oi_usd": round(oi * mark), "vol_24h": _pos(c.get("dayNtlVlm"))})
    out.sort(key=lambda r: -r["oi_usd"])
    return out[:keep]


def parse_dexs(data, keep: int = 10) -> dict:
    """DefiLlama /overview/dexs → {total_24h, total_7d, chg_1d, protocols: [{name, vol_24h, chg_1d, chains}]}."""
    if not isinstance(data, dict):
        return {}
    protos = []
    for p in data.get("protocols") or []:
        if not isinstance(p, dict):
            continue
        vol = _pos(p.get("total24h"))
        if vol is None:
            continue
        chains = [_text(c, 30) for c in (p.get("chains") or []) if isinstance(c, str)][:4]
        protos.append({"name": _text(p.get("displayName") or p.get("name"), 40), "vol_24h": vol,
                       "chg_1d": _num(p.get("change_1d")), "chains": chains})
    protos.sort(key=lambda r: -r["vol_24h"])
    out = {"total_24h": _pos(data.get("total24h")), "total_7d": _pos(data.get("total7d")),
           "chg_1d": _num(data.get("change_1d")), "protocols": protos[:keep]}
    return out if out["total_24h"] else {}


#: Bitcoin halves its block reward every 210,000 blocks (the protocol's own constant).
HALVING_BLOCKS = 210_000


def parse_btc_network(fees, difficulty, hashrate) -> dict:
    """mempool.space's fees, difficulty adjustment and hash rate → one block of Bitcoin's network numbers.

    The difficulty adjustment also gives the height of the next retarget and the blocks left to it, so the chain's
    height is their difference — and with it the next halving's block (the next multiple of 210,000 above it) and the
    blocks still to mine. Its date is estimated from the feed's own retarget date and recent time per block: the
    blocks from the retarget to the halving at that pace. No clock is read here, so the same answer parses the same."""
    out = {}
    if isinstance(fees, dict):
        out["fee_fast"] = _num(fees.get("fastestFee"))
        out["fee_hour"] = _num(fees.get("hourFee"))
        out["fee_min"] = _num(fees.get("minimumFee"))
    if isinstance(difficulty, dict):
        out["diff_change"] = _num(difficulty.get("difficultyChange"))
        out["diff_progress"] = _num(difficulty.get("progressPercent"))
        out["diff_blocks_left"] = _num(difficulty.get("remainingBlocks"))
        eta = _num(difficulty.get("estimatedRetargetDate"))
        out["diff_eta"] = int(eta / 1000) if eta and eta > 1e12 else (int(eta) if eta else None)
        nxt, left = _num(difficulty.get("nextRetargetHeight")), out.get("diff_blocks_left")
        if nxt and left is not None and nxt > left >= 0:
            height = int(nxt - left)
            halving = (height // HALVING_BLOCKS + 1) * HALVING_BLOCKS
            out["height"] = height
            out["halving_height"] = halving
            out["halving_blocks_left"] = halving - height
            per = _num(difficulty.get("timeAvg"))          # milliseconds a block, lately
            if out.get("diff_eta") and per and per > 60_000:
                out["halving_eta"] = int(out["diff_eta"] + (halving - nxt) * per / 1000)
    if isinstance(hashrate, dict):
        hr = _pos(hashrate.get("currentHashrate"))
        out["hashrate_eh"] = round(hr / 1e18, 1) if hr else None
        diff = _pos(hashrate.get("currentDifficulty"))
        out["difficulty_t"] = round(diff / 1e12, 2) if diff else None
        series = [_pos(p.get("avgHashrate")) for p in (hashrate.get("hashrates") or []) if isinstance(p, dict)]
        series = [v for v in series if v]
        if len(series) >= 8 and hr:
            out["hashrate_chg_30d"] = round((series[-1] / series[0] - 1) * 100, 1)
    return {k: v for k, v in out.items() if v is not None}
