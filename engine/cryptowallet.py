"""A WALLET'S COINS, READ FROM ITS PUBLIC ADDRESS (2026-12-15; the owner: "add a feature where users can connect
there crypto wallets so they can see there holdings and shit on the site").

Read-only by construction: an address in, the balances the public chains show for it out. Nothing here can sign or
send anything, and nothing asks for a key or a recovery phrase — a wallet's address is public, and the address is
all this module ever sees. The page gets the address by the reader pasting it, or by asking the reader's own browser
wallet for its accounts (which shares the address and nothing else).

  detect(address) -> "btc", "evm" or "sol"; ValueError for anything that is not exactly one of those shapes.
  read(address)   -> {"chain", "address", "assets": [...], "missing": [...], "as_of"}, each asset
                     {"net", "sym", "name", "amount", "usd", "native", "contract"}: `usd` the explorer's own price for
                     one unit where it has one (Blockscout's), else None (the page prices the coins on its own list).

WHERE IT READS (public explorers, by the server, so the page itself still talks to nothing but this site):
  Bitcoin   mempool.space's address summary: confirmed and pending, in satoshis.
  EVM       Blockscout's v2 API on Ethereum, Base, Arbitrum, Optimism and Polygon — the same address on each: the
            native coin and every ERC-20 balance (NFTs left out), with Blockscout's price where it has one. A token
            Blockscout cannot price is listed without a value (spam tokens are mostly those, named to look real).
  Solana    Solana's public RPC: SOL and the address's token accounts under both token programs; USDC, USDT and
            wrapped SOL are named by their mints, any other token by its mint, unpriced.

PRIVACY: the address is held in memory CACHE_S seconds (a refresh costs the explorers nothing) and never written
down; the server's error log names the chain, never the address. ONE BUDGET FOR EACH EXPLORER: UPSTREAM_PER_MIN calls
a minute to each explorer across every reader (an EVM address costs two on each network's), so a script walking
addresses cannot make the box hammer the explorers: past it, Busy. Other people's strings (token names and symbols)
are trimmed and stripped of control characters here, and escaped again where the page draws them. Standard library
only.

WHAT ONE READER CAN DO TO THE OTHERS (16 December 2026). The budget was one for the whole box, 60 calls a minute, and
an EVM read costs ten of them, so six EVM reads in a minute (half one member's rate limit, or one member's Watchlist
of six EVM wallets refreshing) left every other reader Busy, a one-call Bitcoin read included. Now each explorer has
its own minute (a Bitcoin read never waits on Blockscout), and one reader may hold at most 1/SHARE of any explorer's
minute. An answer is kept for the reader who asked, not for everybody: a shared answer told a second reader, by its
`as_of` and by how fast it came, that somebody else had read that address in the last two minutes. An answer is
dropped CACHE_S after it was read, asked for again or not (it used to stay until 400 more addresses came). And an
explorer's answer may run to MAX_BODY bytes and no more: an address sprayed with tens of thousands of airdropped
tokens would otherwise be held whole in memory, five networks at once, on the box that serves the whole site.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UPSTREAM_PER_MIN = 60          # calls a minute to any one explorer, every reader together
SHARE = 2                      # one reader may hold at most 1/SHARE of an explorer's minute
CACHE_S = 120                  # an answer is kept this long, in memory only, for the reader who asked
CACHE_MAX = 400                # answers kept at once
TIMEOUT = 10                   # seconds a call may take
MAX_BODY = 2_000_000           # bytes an explorer's answer may run to; a longer one is refused before it is parsed
TOKENS_MAX = 60                # tokens a network lists, the valued ones first
USER_AGENT = "qellys-book/0.1 (wallet read)"

#: Blockscout's v2 API on each EVM network: (net, host, native symbol, native name, native decimals).
EVM_NETS = (("ethereum", "eth.blockscout.com", "ETH", "Ether", 18),
            ("base", "base.blockscout.com", "ETH", "Ether on Base", 18),
            ("arbitrum", "arbitrum.blockscout.com", "ETH", "Ether on Arbitrum", 18),
            ("optimism", "optimism.blockscout.com", "ETH", "Ether on Optimism", 18),
            ("polygon", "polygon.blockscout.com", "POL", "Polygon", 18))
MEMPOOL = "https://mempool.space/api/address/"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
SOL_PROGRAMS = ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",      # the token program
                "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")      # token-2022
#: Mints named here only where certain: a wrong name would value one token as another.
SOL_MINTS = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": ("USDC", "USD Coin"),
             "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": ("USDT", "Tether USD"),
             "So11111111111111111111111111111111111111112": ("SOL", "Wrapped SOL")}

_BTC = re.compile(r"^(bc1[02-9ac-hj-np-z]{11,71}|[13][1-9A-HJ-NP-Za-km-z]{25,34})$")
_EVM = re.compile(r"^0x[0-9a-fA-F]{40}$")
_SOL = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


class Busy(Exception):
    """The box's explorer budget for this minute is spent."""


_lock = threading.Lock()
_calls: dict = {}                  # explorer host -> [(time, reader)], the last minute's calls
_cache: dict = {}


def detect(address: str) -> str:
    """The chain an address belongs to, by its shape alone: "evm" (0x and 40 hex), "btc" (bc1…, or a 1… or 3…
    address of Bitcoin's length), "sol" (base58 of Solana's length). Anything else is a ValueError, said plainly."""
    a = (address or "").strip()
    if _EVM.match(a):
        return "evm"
    if a.lower().startswith("bc1") and _BTC.match(a.lower()):
        return "btc"
    if a[:1] in ("1", "3") and len(a) <= 34 and _BTC.match(a):
        return "btc"
    if _SOL.match(a):
        return "sol"
    raise ValueError("That is not a Bitcoin, Ethereum-style or Solana address.")


def _norm(address: str, chain: str) -> str:
    a = address.strip()
    return a.lower() if chain == "evm" or a.lower().startswith("bc1") else a


def _cost(chain: str) -> dict:
    """The calls one read of `chain` makes, by the explorer that answers them."""
    if chain == "btc":
        return {urllib.parse.urlsplit(MEMPOOL).hostname: 1}
    if chain == "evm":
        return {host: 2 for _, host, *_ in EVM_NETS}
    return {urllib.parse.urlsplit(SOLANA_RPC).hostname: 1 + len(SOL_PROGRAMS)}


def _spend(cost: dict, now: float | None = None, reader=None) -> None:
    """Take each explorer's calls from that explorer's minute, all of them or none: Busy (taking none) when one will
    not fit, or when it would leave this reader holding more than 1/SHARE of an explorer's minute."""
    now = time.time() if now is None else now
    with _lock:
        for host in list(_calls):
            _calls[host] = [c for c in _calls[host] if now - c[0] < 60]
            if not _calls[host]:
                del _calls[host]
        for host, n in cost.items():
            held = _calls.get(host, ())
            if len(held) + n > UPSTREAM_PER_MIN:
                raise Busy("the explorers' budget is spent for this minute")
            if reader is not None and sum(1 for c in held if c[1] == reader) + n > UPSTREAM_PER_MIN // SHARE:
                raise Busy("this reader's share of the explorers' minute is spent")
        for host, n in cost.items():
            _calls.setdefault(host, []).extend([(now, reader)] * n)


def _capped(res, limit: int) -> bytes:
    """An answer's body read a piece at a time, and refused (OSError) as soon as it runs past `limit` bytes."""
    parts, size = [], 0
    while True:
        piece = res.read(min(65536, limit + 1 - size))
        if not piece:
            return b"".join(parts)
        parts.append(piece)
        size += len(piece)
        if size > limit:
            raise OSError("the explorer's answer is too large to read")


def _wire(method: str, url: str, body=None):
    """One call to an explorer: JSON in and out, a short timeout, a plain User-Agent, nothing cached on disk, and no
    answer longer than MAX_BODY bytes."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json",
                                          **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:       # noqa: S310 — fixed https hosts only
        raw = _capped(res, MAX_BODY)
    return json.loads(raw.decode("utf-8"))


def _clean(s, n: int = 40) -> str:
    """Another party's string made safe to keep: text, no control or direction characters, one line, `n` long."""
    t = _CTRL.sub("", str(s or ""))
    return " ".join(t.split())[:n]


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def _btc(address: str, fetch) -> tuple:
    d = fetch("GET", MEMPOOL + urllib.parse.quote(address), None)
    cs, ms = d.get("chain_stats") or {}, d.get("mempool_stats") or {}
    sat = lambda s: int(s.get("funded_txo_sum") or 0) - int(s.get("spent_txo_sum") or 0)
    amount = (sat(cs) + sat(ms)) / 1e8
    return [{"net": "bitcoin", "sym": "BTC", "name": "Bitcoin", "amount": round(amount, 8), "usd": None,
             "native": True, "contract": None, "pending": round(sat(ms) / 1e8, 8) or None}], []


def _evm_net(net: tuple, address: str, fetch) -> list:
    name, host, sym, label, dec = net
    base = f"https://{host}/api/v2/addresses/{urllib.parse.quote(address)}"
    out = []
    head = fetch("GET", base, None) or {}
    wei = _num(head.get("coin_balance"))
    if wei:
        out.append({"net": name, "sym": sym, "name": label, "amount": wei / 10 ** dec,
                    "usd": _num(head.get("exchange_rate")), "native": True, "contract": None})
    rows = fetch("GET", base + "/token-balances", None) or []
    tokens = []
    for r in rows if isinstance(rows, list) else []:
        t = (r or {}).get("token") or {}
        if str(t.get("type") or "").upper() != "ERC-20":
            continue                                   # NFTs and the like: not coins
        try:
            d = int(t.get("decimals"))
            raw = int(str(r.get("value") or "0"))
        except (TypeError, ValueError):
            continue
        if raw <= 0 or not 0 <= d <= 36:
            continue
        amount = raw / 10 ** d
        tokens.append({"net": name, "sym": _clean(t.get("symbol"), 16) or "?",
                       "name": _clean(t.get("name")) or "Unnamed token",
                       "amount": amount, "usd": _num(t.get("exchange_rate")), "native": False,
                       "contract": _clean(t.get("address_hash") or t.get("address"), 42).lower() or None})
    # The valued tokens first, most valuable first; the unpriced after, by amount.
    tokens.sort(key=lambda a: (a["usd"] is None, -(a["amount"] * (a["usd"] or 0)), -a["amount"]))
    return out + tokens[:TOKENS_MAX]


def _evm(address: str, fetch) -> tuple:
    assets, missing = [], []
    with ThreadPoolExecutor(max_workers=len(EVM_NETS)) as pool:
        futures = [(net[0], pool.submit(_evm_net, net, address, fetch)) for net in EVM_NETS]
        for name, f in futures:
            try:
                assets += f.result()
            except Exception:                          # noqa: BLE001 — one network down leaves the others
                missing.append(name)
    return assets, missing


def _sol(address: str, fetch) -> tuple:
    def rpc(method, params):
        return fetch("POST", SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    bal = (rpc("getBalance", [address]).get("result") or {}).get("value")
    assets = []
    if bal:
        assets.append({"net": "solana", "sym": "SOL", "name": "Solana", "amount": bal / 1e9, "usd": None,
                       "native": True, "contract": None})
    held: dict = {}
    missing = []
    for prog in SOL_PROGRAMS:
        try:
            res = rpc("getTokenAccountsByOwner", [address, {"programId": prog}, {"encoding": "jsonParsed"}])
        except Exception:                              # noqa: BLE001 — the coin's balance still stands
            missing.append("solana tokens")
            continue
        for acc in (res.get("result") or {}).get("value") or []:
            info = ((((acc or {}).get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
            mint = _clean(info.get("mint"), 44)
            amt = _num((info.get("tokenAmount") or {}).get("uiAmount"))
            if mint and amt:
                held[mint] = held.get(mint, 0.0) + amt
    for mint, amt in sorted(held.items(), key=lambda kv: -kv[1]):
        sym, name = SOL_MINTS.get(mint, (mint[:4] + "…", "Token " + mint[:4] + "…" + mint[-4:]))
        assets.append({"net": "solana", "sym": sym, "name": name, "amount": amt,
                       "usd": 1.0 if sym in ("USDC", "USDT") else None, "native": False, "contract": mint})
    return assets[:TOKENS_MAX + 1], missing


def read(address: str, fetch=None, now: float | None = None, reader=None) -> dict:
    """The balances the chain shows for a public address (see the module's note). An answer is kept CACHE_S seconds
    in memory for `reader` (the server passes the member's account id) and dropped after that; a fresh one spends the
    explorers' budgets first (Busy when it will not fit, or when it is past this reader's share). A chain that does
    not answer at all is an error for the server to report; a network of several that does not answer is `missing`."""
    chain = detect(address)
    address = _norm(address, chain)
    now = time.time() if now is None else now
    key = (reader, chain, address)
    with _lock:
        for k in [k for k, v in _cache.items() if now - v[0] >= CACHE_S]:
            del _cache[k]                          # gone CACHE_S after it was read, asked for again or not
        hit = _cache.get(key)
        if hit:
            return hit[1]
    _spend(_cost(chain), now, reader)
    fetch = fetch or _wire
    try:
        assets, missing = {"btc": _btc, "evm": _evm, "sol": _sol}[chain](address, fetch)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        # The address was checked above: anything that fails to read now is the explorer's answer, not the reader's.
        raise OSError(f"the explorer's answer did not read ({type(exc).__name__})") from None
    if chain == "evm" and len(missing) == len(EVM_NETS):
        raise OSError("no network answered")
    out = {"chain": chain, "address": address, "assets": assets, "missing": missing, "as_of": int(now)}
    with _lock:
        if len(_cache) >= CACHE_MAX:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[:CACHE_MAX // 4]:
                _cache.pop(k, None)
        _cache[key] = (now, out)
    return out
