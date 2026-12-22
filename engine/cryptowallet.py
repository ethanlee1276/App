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

A SECOND EXPLORER BEHIND EACH (21 December 2026; the owner: "I'm able to connect not even my wallet address, it's
still not working"). Each chain hung on one explorer, so one that turned this box away was the whole feature down.
When the first does not answer, Bitcoin is asked of blockstream.info (the same Esplora API), Solana of PublicNode's
RPC, and each EVM network of PublicNode's RPC for its native coin and the dollar coins in EVM_DOLLARS; any other
token there is named as not read ("ethereum tokens" in `missing`). `python3 -m engine.cryptowallet --check`, run on
the box, says which of them answer it.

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

import http.client
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UPSTREAM_PER_MIN = 60          # calls a minute to any one explorer, every reader together
SHARE = 2                      # one reader may hold at most 1/SHARE of an explorer's minute
CACHE_S = 120                  # an answer is kept this long, in memory only, for the reader who asked
CACHE_MAX = 400                # answers kept at once
TIMEOUT = 10                   # seconds a call may take
READ_S = 25                    # seconds a whole read may take, both explorers together: a read holds a server thread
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
#: The second explorers, asked only when the first did not answer.
MEMPOOL_BACK = "https://blockstream.info/api/address/"
SOLANA_BACK = "https://solana-rpc.publicnode.com"
EVM_BACK = {"ethereum": "https://ethereum-rpc.publicnode.com", "base": "https://base-rpc.publicnode.com",
            "arbitrum": "https://arbitrum-one-rpc.publicnode.com", "optimism": "https://optimism-rpc.publicnode.com",
            "polygon": "https://polygon-bor-rpc.publicnode.com"}
#: The dollar coins a plain RPC is asked for, (contract, symbol, name, decimals): the page's own checked list
#: (web/js/crypto.js CX_WALLET_TOKENS), whose contracts it knows and prices.
EVM_DOLLARS = {
    "ethereum": (("0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", "USDC", "USD Coin", 6),
                 ("0xdac17f958d2ee523a2206206994597c13d831ec7", "USDT", "Tether USD", 6),
                 ("0x6b175474e89094c44da98b954eedeac495271d0f", "DAI", "Dai", 18)),
    "base": (("0x833589fcd6edb6e08f4c7c32d4f71b54bda02913", "USDC", "USD Coin", 6),),
    "arbitrum": (("0xaf88d065e77c8cc2239327c5edb3a432268e5831", "USDC", "USD Coin", 6),
                 ("0xda10009cbd5d07dd0cecc66161fc93d7c9000da1", "DAI", "Dai", 18)),
    "optimism": (("0x0b2c639c533813f4aa9d7837caf62653d097ff85", "USDC", "USD Coin", 6),
                 ("0x94b008aa00579c1307b0ef2c499ad98a8ce58e58", "USDT", "Tether USD", 6),
                 ("0xda10009cbd5d07dd0cecc66161fc93d7c9000da1", "DAI", "Dai", 18)),
    "polygon": (("0x3c499c542cef5e3811e1192ce70d8cc03d5c3359", "USDC", "USD Coin", 6),
                ("0xc2132d05d31c914a87c6611c10748aeb04b58e8f", "USDT", "Tether USD", 6),
                ("0x8f3cf7ad23cd3cadbd9735aff958023239c6a063", "DAI", "Dai", 18)),
}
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


#: What a copied address can carry around it: characters nobody can see (a zero-width space, a direction mark, a
#: byte-order mark), and the link a wallet's Share button or QR code makes (bitcoin:bc1…?amount=1, ethereum:0x…@1).
_UNSEEN = re.compile(r"[\s\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
_LINK = re.compile(r"^(?:bitcoin:|solana:|ethereum:(?:pay-)?|eip155:\d+:)([0-9A-Za-z]+)(?:@\d+)?(?:\?.*)?$", re.I)
_B58 = {c: i for i, c in enumerate("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")}


class Busy(Exception):
    """The box's explorer budget for this minute is spent."""


class TooLong(OSError):
    """An explorer answered, with more than MAX_BODY bytes."""


class NotAnAddress(ValueError):
    """The explorer itself says this is no address (a mistyped letter): the reader's to fix, not an outage."""


_lock = threading.Lock()
_calls: dict = {}                  # explorer host -> [(time, reader)], the last minute's calls
_cache: dict = {}


def bare(address: str) -> str:
    """The address alone, out of what a copy brings with it: unseen characters go, and a wallet link gives up its
    address. A link that names a token transfer (ethereum:0x…/transfer?…) is left whole, and so is refused: the
    address in it is the token's contract, not the reader's."""
    a = _UNSEEN.sub("", str(address or ""))
    link = _LINK.match(a)
    a = link.group(1) if link else a
    return "0x" + a[2:] if a[:2] == "0X" else a


def _b58_len(a: str) -> int:
    """How many bytes a base58 string stands for."""
    n = 0
    for c in a:
        n = n * 58 + _B58[c]
    return (n.bit_length() + 7) // 8 + len(a) - len(a.lstrip("1"))


def detect(address: str) -> str:
    """The chain an address belongs to, by its shape alone: "evm" (0x and 40 hex), "btc" (bc1…, or a 1… or 3…
    address of Bitcoin's length), "sol" (base58 of exactly 32 bytes: by length alone a Tron, Litecoin, Dogecoin or
    XRP address passed for one, and read as an empty wallet). Anything else is a ValueError, said plainly."""
    a = bare(address)
    if _EVM.match(a):
        return "evm"
    if a.lower().startswith("bc1") and _BTC.match(a.lower()):
        return "btc"
    if a[:1] in ("1", "3") and len(a) <= 34 and _BTC.match(a):
        return "btc"
    if _SOL.match(a) and _b58_len(a) == 32:
        return "sol"
    raise ValueError("That is not a Bitcoin, Ethereum-style or Solana address.")


def _norm(address: str, chain: str) -> str:
    a = bare(address)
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


def _capped(res, limit: int, until: float | None = None) -> bytes:
    """An answer's body read a piece at a time, and refused (OSError) as soon as it runs past `limit` bytes or past
    `until` (time.monotonic): a socket's timeout starts again at every byte, so an answer that trickles in never
    meets it. read1 hands over what has arrived; read would wait for the whole piece."""
    parts, size = [], 0
    take = getattr(res, "read1", None) or res.read
    while True:
        if until is not None and time.monotonic() > until:
            raise OSError("the explorer's answer is too slow to read")
        piece = take(min(65536, limit + 1 - size))
        if not piece:
            return b"".join(parts)
        parts.append(piece)
        size += len(piece)
        if size > limit:
            raise TooLong("the explorer's answer is too large to read")


def _wire(method: str, url: str, body=None, timeout: float = TIMEOUT):
    """One call to an explorer: JSON in and out, a short timeout, a plain User-Agent, nothing cached on disk, and no
    answer longer than MAX_BODY bytes. An answer cut off on the way (http.client's own errors, which are neither an
    OSError nor a ValueError) is the explorer not answering, like any other failure of the wire."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json",
                                          **({"Content-Type": "application/json"} if data else {})})
    until = time.monotonic() + timeout
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:   # noqa: S310 — fixed https hosts only
            raw = _capped(res, MAX_BODY, until)
    except http.client.HTTPException as exc:
        raise OSError(f"the answer broke off ({type(exc).__name__})") from None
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


def _second(fetch, spend):
    """`fetch` for the second explorers: each call is taken from that explorer's own minute first, and a full minute
    is that explorer not answering (the first one's failure is what the reader is told)."""
    def ask(method, url, body=None):
        try:
            spend({urllib.parse.urlsplit(url).hostname: 1})
        except Busy:
            raise OSError("the second explorer's minute is spent") from None
        return fetch(method, url, body)
    return ask


def _btc(address: str, fetch, ask) -> tuple:
    where = urllib.parse.quote(address)

    def one(call, base):
        try:
            d = call("GET", base + where, None)
        except urllib.error.HTTPError as exc:
            if exc.code == 400:
                raise NotAnAddress("No Bitcoin address reads like that: check it against your wallet.") from None
            raise
        if not isinstance(d, dict) or not isinstance(d.get("chain_stats"), dict):
            raise OSError("no balance in the answer")
        return d
    try:
        d = one(fetch, MEMPOOL)
    except NotAnAddress:
        raise
    except (OSError, ValueError):
        d = one(ask, MEMPOOL_BACK)
    cs, ms = d.get("chain_stats") or {}, d.get("mempool_stats") or {}
    sat = lambda s: int(s.get("funded_txo_sum") or 0) - int(s.get("spent_txo_sum") or 0)
    amount = (sat(cs) + sat(ms)) / 1e8
    return [{"net": "bitcoin", "sym": "BTC", "name": "Bitcoin", "amount": round(amount, 8), "usd": None,
             "native": True, "contract": None, "pending": round(sat(ms) / 1e8, 8) or None}], []


def _evm_net(net: tuple, address: str, fetch, ask) -> tuple:
    """One network by its Blockscout. An answer with no balance field, or no list of tokens, is a refusal in a 200
    ({"message": …}) and not an empty wallet; a balance of null is one Blockscout has not looked up yet, so the plain
    RPC is asked for it ("ethereum coin" in `missing` when that does not answer either: the tokens still stand)."""
    name, host, sym, label, dec = net
    base = f"https://{host}/api/v2/addresses/{urllib.parse.quote(address)}"
    out, missing = [], []
    head = fetch("GET", base, None)
    if not isinstance(head, dict) or "coin_balance" not in head:
        raise OSError("no balance in the answer")
    wei = _num(head["coin_balance"])
    if wei is None:
        try:
            out += [a for a in _evm_plain(net, address, ask) if a["native"]]
        except Exception:                              # noqa: BLE001 — the tokens are still to be had
            missing.append(name + " coin")
    if wei:
        out.append({"net": name, "sym": sym, "name": label, "amount": wei / 10 ** dec,
                    "usd": _num(head.get("exchange_rate")), "native": True, "contract": None})
    rows = fetch("GET", base + "/token-balances", None)
    if not isinstance(rows, list):
        raise OSError("no list of tokens in the answer")
    tokens = []
    for r in rows:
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
    return out + tokens[:TOKENS_MAX], missing


def _evm_plain(net: tuple, address: str, ask) -> list:
    """The network's native coin and its known dollar coins, from a plain RPC in one batched call. Every answer of the
    batch must be there: one left out would show as a coin the wallet does not hold."""
    name, _, sym, label, dec = net
    coins = EVM_DOLLARS[name]
    data = "0x70a08231" + "0" * 24 + address[2:].lower()                 # balanceOf(address)
    batch = [{"jsonrpc": "2.0", "id": 0, "method": "eth_getBalance", "params": [address, "latest"]}]
    batch += [{"jsonrpc": "2.0", "id": i, "method": "eth_call", "params": [{"to": c[0], "data": data}, "latest"]}
              for i, c in enumerate(coins, 1)]
    rows = ask("POST", EVM_BACK[name], batch)
    by = {x.get("id"): x.get("result") for x in rows if isinstance(x, dict)} if isinstance(rows, list) else {}
    got = [int(by[i], 16) for i in range(len(batch))]                     # KeyError, TypeError: not all answered
    out = [{"net": name, "sym": sym, "name": label, "amount": got[0] / 10 ** dec, "usd": None, "native": True,
            "contract": None}] if got[0] else []
    return out + [{"net": name, "sym": c[1], "name": c[2], "amount": n / 10 ** c[3], "usd": 1.0, "native": False,
                   "contract": c[0]} for c, n in zip(coins, got[1:]) if n]


def _evm_one(net: tuple, address: str, fetch, ask) -> tuple:
    """One network: Blockscout, else its plain RPC with the tokens nobody read named as missing. A 404 where the RPC
    sees nothing either is an address that network has never met: empty, not missing."""
    try:
        return _evm_net(net, address, fetch, ask)
    except Exception as exc:                           # noqa: BLE001 — whatever went wrong, the second is asked
        assets = _evm_plain(net, address, ask)
        unmet = isinstance(exc, urllib.error.HTTPError) and exc.code == 404 and not assets
        return assets, [] if unmet else [net[0] + " tokens"]


def _evm(address: str, fetch, ask) -> tuple:
    assets, missing = [], []
    with ThreadPoolExecutor(max_workers=len(EVM_NETS)) as pool:
        futures = [(net[0], pool.submit(_evm_one, net, address, fetch, ask)) for net in EVM_NETS]
        for name, f in futures:
            try:
                got, gone = f.result()
                assets += got
                missing += gone
            except Exception:                          # noqa: BLE001 — one network down leaves the others
                missing.append(name)
    return assets, missing


def _sol(address: str, fetch, ask) -> tuple:
    def rpc(method, params, first=True):
        """The answer's `value`. An RPC says no inside a 200 ({"error": …}), which read as an empty wallet."""
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        res = (fetch("POST", SOLANA_RPC, body) if first else ask("POST", SOLANA_BACK, body)).get("result")
        if not isinstance(res, dict) or res.get("value") is None:
            raise OSError("the RPC gave no balance")
        return res["value"]
    up = [True]                                        # the first RPC, until it fails once: a read does not wait on
                                                       # it again for each of its three calls

    def either(method, params):
        if up[0]:
            try:
                return rpc(method, params)
            except (OSError, ValueError, TypeError, AttributeError):
                up[0] = False
        return rpc(method, params, first=False)
    bal = either("getBalance", [address])
    assets = []
    if bal:
        assets.append({"net": "solana", "sym": "SOL", "name": "Solana", "amount": bal / 1e9, "usd": None,
                       "native": True, "contract": None})
    held: dict = {}
    newer = set()                                      # the mints of token-2022
    missing = []
    for prog in SOL_PROGRAMS:
        try:
            accounts = either("getTokenAccountsByOwner", [address, {"programId": prog}, {"encoding": "jsonParsed"}])
        except Exception:                              # noqa: BLE001 — the coin's balance still stands
            # Named apart: the page keeps the last answer for the one that did not answer, and must not for the other.
            missing.append("solana tokens-2022" if prog == SOL_PROGRAMS[1] else "solana tokens")
            continue
        for acc in accounts:
            info = ((((acc or {}).get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
            mint = _clean(info.get("mint"), 44)
            amt = _num((info.get("tokenAmount") or {}).get("uiAmount"))
            if mint and amt:
                if prog == SOL_PROGRAMS[1]:
                    newer.add(mint)
                held[mint] = held.get(mint, 0.0) + amt
    # The mints known here first: sorted by amount alone, sixty airdrops of a million each pushed a wallet's USDC off.
    for mint, amt in sorted(held.items(), key=lambda kv: (kv[0] not in SOL_MINTS, -kv[1])):
        sym, name = SOL_MINTS.get(mint, (mint[:4] + "…", "Token " + mint[:4] + "…" + mint[-4:]))
        assets.append({"net": "solana", "sym": sym, "name": name, "amount": amt,
                       "usd": 1.0 if sym in ("USDC", "USDT") else None, "native": False, "contract": mint, **({"newer": True} if mint in newer else {})})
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
    until = time.monotonic() + READ_S

    def timed(method, url, body=None):
        left = until - time.monotonic()
        if left <= 0:
            raise OSError("the read ran out of time")
        return _wire(method, url, body, timeout=min(TIMEOUT, left))
    fetch = fetch or timed
    ask = _second(fetch, lambda cost: _spend(cost, now, reader))
    try:
        assets, missing = {"btc": _btc, "evm": _evm, "sol": _sol}[chain](address, fetch, ask)
    except NotAnAddress:
        raise
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        # The address was checked above: anything that fails to read now is the explorer's answer, not the reader's.
        raise OSError(f"the explorer's answer did not read ({type(exc).__name__})") from None
    if chain == "evm" and all(net[0] in missing for net in EVM_NETS):
        raise OSError("no network answered")
    out = {"chain": chain, "address": address, "assets": assets, "missing": missing, "as_of": int(now)}
    with _lock:
        if len(_cache) >= CACHE_MAX:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[:CACHE_MAX // 4]:
                _cache.pop(k, None)
        _cache[key] = (now, out)
    return out


# --- run by hand on the box: which explorers answer it ----------------------------------------------------------------

#: Addresses everybody knows, nobody's wallet: Bitcoin's first block, the EVM burn address, Solana's USDC mint.
CHECK = {"btc": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "evm": "0x000000000000000000000000000000000000dead",
         "sol": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}


def check(fetch=None, say=print) -> int:
    """Each explorer asked once, first and second, and a line for each: answered, or what it said instead. Reads only
    and writes nothing. Returns how many did not answer."""
    fetch = fetch or _wire

    def sol(url):
        for method, more in (("getBalance", []),
                             ("getTokenAccountsByOwner", [{"programId": SOL_PROGRAMS[0]}, {"encoding": "jsonParsed"}])):
            d = fetch("POST", url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": [CHECK["sol"]] + more})
            if not isinstance(d.get("result"), dict):
                raise OSError(f"{method}: {json.dumps(d.get('error'))}")
    asks = [("mempool.space", lambda: fetch("GET", MEMPOOL + CHECK["btc"], None)["chain_stats"]),
            ("blockstream.info (second)", lambda: fetch("GET", MEMPOOL_BACK + CHECK["btc"], None)["chain_stats"])]
    for net in EVM_NETS:
        asks.append((net[1], lambda net=net: _evm_net(net, CHECK["evm"], fetch, fetch)))
        asks.append((urllib.parse.urlsplit(EVM_BACK[net[0]]).hostname + " (second)",
                     lambda net=net: _evm_plain(net, CHECK["evm"], fetch)))
    asks += [("api.mainnet-beta.solana.com", lambda: sol(SOLANA_RPC)),
             ("solana-rpc.publicnode.com (second)", lambda: sol(SOLANA_BACK))]
    down = 0
    for name, ask in asks:
        t = time.time()
        try:
            ask()
            said = "answered"
        except TooLong:
            said = "answered (this address's list is too long to read; an ordinary wallet's is not)"
        except Exception as exc:                       # noqa: BLE001 — the line is the point
            down += 1
            said = f"NO: {type(exc).__name__} {_clean(exc, 120)}"
        say(f"{name:42} {time.time() - t:5.1f}s  {said}")
    say(f"{len(asks) - down} of {len(asks)} explorers answer this box.")
    return down


if __name__ == "__main__":
    if "--check" not in sys.argv[1:]:
        sys.exit("usage: python3 -m engine.cryptowallet --check")
    sys.exit(1 if check() else 0)
