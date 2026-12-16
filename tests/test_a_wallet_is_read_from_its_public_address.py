"""A wallet's coins, read from its public address (engine/cryptowallet.py and server.py /api/crypto/wallet): the owner,
15 December 2026, "add a feature where users can connect there crypto wallets so they can see there holdings".

What is held here:
  * an address is taken only in one of three exact shapes (Bitcoin, EVM, Solana); anything else — a path, a query, a
    short or long string — is refused before any explorer is asked;
  * Bitcoin's balance is mempool.space's confirmed plus pending; an EVM address is read on every network, its native
    coin and its ERC-20 tokens (NFTs, empty and broken rows left out), valued where Blockscout has a price, the
    others listed without one, other people's names cleaned of control characters; a network that does not answer
    is named as missing, and none answering is an outage; Solana's SOL and token accounts, summed by mint, the
    certain mints named and the rest unpriced;
  * a budget for each explorer: a read that does not fit is Busy and asks nothing, and one reader may hold at most
    1/SHARE of any explorer's minute; an answer is kept two minutes, in memory, for the reader who asked, for the
    same address however it was typed, and dropped when the two minutes are up; an explorer's unreadable answer is
    an outage, not the reader's mistake, and one longer than MAX_BODY bytes is refused before it is read whole;
  * the door is members' only, its own rate bucket, says what went wrong, and logs the chain, never the address;
  * the address rides in a POST body and never in a URL: Caddy's access log and the server's journal both keep the
    request line, so no GET route reads one.
"""
from __future__ import annotations

import io
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptowallet as W         # noqa: E402

EVM = "0x52908400098527886E0F7030069857D2E4169EE7"
BTC = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
BTC_OLD = "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2"
SOL = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
USDC_SOL = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
ODD_MINT = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"


def _fresh():
    W._cache.clear()
    W._calls.clear()


def test_only_the_three_shapes_are_taken():
    assert W.detect(EVM) == "evm" and W.detect(EVM.lower()) == "evm" and W.detect("  " + EVM + " ") == "evm"
    assert W.detect(BTC) == "btc" and W.detect(BTC.upper()) == "btc" and W.detect(BTC_OLD) == "btc"
    assert W.detect("3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy") == "btc" and W.detect(SOL) == "sol"
    for bad in ("", "0x123", EVM + "0", EVM[:-1] + "g", "../../etc/passwd", EVM + "/token-balances",
                EVM + "?x=1", "bc1" + "q" * 90, "hello world", SOL + "0OIl", "0x" + "a" * 40 + "#"):
        try:
            W.detect(bad)
        except ValueError:
            continue
        raise AssertionError(f"took {bad!r}")


def test_bitcoin_is_confirmed_plus_pending():
    _fresh()
    asked = []

    def fetch(method, url, body):
        asked.append((method, url))
        return {"chain_stats": {"funded_txo_sum": 250_000_000, "spent_txo_sum": 50_000_000},
                "mempool_stats": {"funded_txo_sum": 10_000_000, "spent_txo_sum": 0}}
    got = W.read(BTC, fetch=fetch, now=1000)
    assert asked == [("GET", W.MEMPOOL + BTC)]
    (a,) = got["assets"]
    assert (a["net"], a["sym"], a["amount"], a["pending"], a["native"]) == ("bitcoin", "BTC", 2.1, 0.1, True)
    assert got["chain"] == "btc" and got["missing"] == [] and got["as_of"] == 1000


def test_an_evm_address_is_read_on_every_network():
    _fresh()
    asked = []

    def fetch(method, url, body):
        asked.append(url)
        host = url.split("/")[2]
        if host == "arbitrum.blockscout.com":
            raise OSError("down")
        if url.endswith("/token-balances"):
            if host != "eth.blockscout.com":
                return []
            return [
                {"token": {"type": "ERC-20", "symbol": "USDC", "name": "USD Coin", "decimals": "6", "exchange_rate": "1.0",
                           "address_hash": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"}, "value": "2500000"},
                {"token": {"type": "ERC-20", "symbol": "FREE\u202e", "name": "Visit\u0000 <b>claim</b>\n now",
                           "decimals": "18", "exchange_rate": None, "address": "0xdead"}, "value": "5" + "0" * 20},
                {"token": {"type": "ERC-721", "symbol": "APE", "name": "Ape", "decimals": "0"}, "value": "1"},   # an NFT
                {"token": {"type": "ERC-20", "symbol": "ZERO", "name": "Zero", "decimals": "18"}, "value": "0"},
                {"token": {"type": "ERC-20", "symbol": "BAD", "name": "Bad", "decimals": "x"}, "value": "7"},
            ]
        return {"coin_balance": "1500000000000000000" if host == "eth.blockscout.com" else "0",
                "exchange_rate": "3000.5"}
    got = W.read(EVM, fetch=fetch, now=1000)
    assert got["address"] == EVM.lower() and got["missing"] == ["arbitrum"]
    assert len(asked) == 2 * len(W.EVM_NETS) - 1                      # the network down at its first call: asked once
    assert all(u.startswith("https://") and EVM.lower() in u for u in asked)
    eth = [a for a in got["assets"] if a["net"] == "ethereum"]
    assert [(a["sym"], a["native"]) for a in eth] == [("ETH", True), ("USDC", False), ("FREE", False)]
    assert eth[0]["amount"] == 1.5 and eth[0]["usd"] == 3000.5
    assert eth[1]["amount"] == 2.5 and eth[1]["usd"] == 1.0 and eth[1]["contract"] == "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
    spam = eth[2]
    assert spam["usd"] is None and spam["amount"] == 500.0 and spam["name"] == "Visit <b>claim</b> now"
    assert not any(a["net"] != "ethereum" for a in got["assets"])        # empty natives on the other networks: nothing
    every_down = lambda m, u, b: (_ for _ in ()).throw(OSError("down"))
    _fresh()
    try:
        W.read(EVM, fetch=every_down, now=2000)
    except OSError:
        pass
    else:
        raise AssertionError("no network answered and it did not say so")


def test_solana_sums_each_mint_and_names_only_the_certain_ones():
    _fresh()

    def fetch(method, url, body):
        assert method == "POST" and url == W.SOLANA_RPC
        if body["method"] == "getBalance":
            return {"result": {"value": 2_500_000_000}}
        if body["params"][1]["programId"] == W.SOL_PROGRAMS[1]:
            raise OSError("token-2022 down")
        acct = lambda mint, amt: {"account": {"data": {"parsed": {"info": {"mint": mint, "tokenAmount": {"uiAmount": amt}}}}}}
        return {"result": {"value": [acct(USDC_SOL, 10.0), acct(ODD_MINT, 3.0), acct(USDC_SOL, 5.5), acct(ODD_MINT, None)]}}
    got = W.read(SOL, fetch=fetch, now=1000)
    by = {a["sym"]: a for a in got["assets"]}
    assert by["SOL"]["amount"] == 2.5 and by["SOL"]["native"]
    assert by["USDC"]["amount"] == 15.5 and by["USDC"]["usd"] == 1.0
    odd = [a for a in got["assets"] if a["contract"] == ODD_MINT][0]
    assert odd["usd"] is None and odd["name"] == f"Token {ODD_MINT[:4]}…{ODD_MINT[-4:]}" and odd["amount"] == 3.0
    assert got["missing"] == ["solana tokens"]


def test_one_budget_one_cache_and_an_unreadable_answer_is_an_outage():
    _fresh()
    calls = []

    def fetch(method, url, body):
        calls.append(url)
        return {"chain_stats": {"funded_txo_sum": 100, "spent_txo_sum": 0}, "mempool_stats": {}}
    first = W.read(BTC, fetch=fetch, now=1000)
    assert W.read(BTC.upper(), fetch=fetch, now=1000 + W.CACHE_S - 1) == first and len(calls) == 1
    W.read(BTC, fetch=fetch, now=1000 + W.CACHE_S + 1)
    assert len(calls) == 2
    saved = W.UPSTREAM_PER_MIN
    try:
        _fresh()
        W.UPSTREAM_PER_MIN = 1                                         # two calls on each network will not fit
        try:
            W.read(EVM, fetch=fetch, now=5000)
        except W.Busy:
            pass
        else:
            raise AssertionError("over budget and it read anyway")
        assert len(calls) == 2 and not W._calls                        # nothing asked, nothing spent
    finally:
        W.UPSTREAM_PER_MIN = saved
    _fresh()
    broken = lambda m, u, b: {"chain_stats": {"funded_txo_sum": "lots"}}
    try:
        W.read(BTC, fetch=broken, now=9000)
    except OSError:
        pass
    else:
        raise AssertionError("an unreadable answer was not an outage")


def test_the_door_is_members_only_and_logs_no_address():
    import server
    sent, logged = [], []

    class H(server.Handler):
        def __init__(self, who, entitled):
            self.who, self.ent = who, entitled
            self.path = "/api/crypto/wallet"

        def _rate_limited(self, limit, bucket="read"):
            assert bucket == "wallet" and limit == server.RATE_WALLET_PER_MIN
            return False

        def _account(self, conn):
            return self.who

        def _entitled(self, conn, who):
            return self.ent

        def _client_ip(self):
            return "127.0.0.1"

        def _send(self, code, body, suffix, *a, **k):
            sent.append((code, json.loads(body)))

    reads = []
    saved = (W.read, server._acct, server._seclog)
    W.read = lambda address, fetch=None, now=None, reader=None: reads.append((address, reader)) or {"chain": "evm",
                                                                                                  "assets": []}
    server._acct = lambda: types.SimpleNamespace(connect=lambda: types.SimpleNamespace(close=lambda: None))
    server._seclog = lambda *a, **k: logged.append((a, k))
    try:
        H(None, False)._crypto_wallet({"address": EVM})
        H({"id": 1, "email": "member@example.test"}, False)._crypto_wallet({"address": EVM})
        assert [c for c, _ in sent] == [401, 402] and all(b["locked"] for _, b in sent) and reads == []
        sent.clear()
        H({"id": 1}, True)._crypto_wallet({"address": EVM})
        # The engine is told who is reading by the account's id (its copy and its share are that member's), never
        # by the email.
        assert sent == [(200, {"chain": "evm", "assets": []})] and reads == [(EVM, 1)]
        for exc, code in ((W.Busy("x"), 503), (ValueError("not an address"), 400), (OSError("down"), 502)):
            sent.clear()

            def boom(address, fetch=None, now=None, reader=None, exc=exc):
                raise exc
            W.read = boom
            H({"id": 1}, True)._crypto_wallet({"address": EVM})
            assert sent[0][0] == code, (exc, sent)
        assert logged and all(EVM not in json.dumps([list(a), k], default=str) for a, k in logged)
        assert logged[-1][1].get("chain") == "evm"
    finally:
        W.read, server._acct, server._seclog = saved


def test_the_address_rides_in_a_post_body_never_a_url():
    """The page POSTs {"address": ...}; the real dispatcher hands the body to the door. A URL is written down
    (Caddy's access log, the server's own journal), so the GET dispatcher has no wallet route at all."""
    import server
    got, sent = [], []

    class H(server.Handler):
        def __init__(self, raw: bytes):
            self.path = "/api/crypto/wallet"
            self.headers = {"Content-Length": str(len(raw)), "Content-Type": "application/json"}
            self.rfile = io.BytesIO(raw)

        def _rate_limited(self, limit, bucket="read"):
            return False

        def _crypto_wallet(self, body):
            got.append(body)

        def _send(self, code, body, suffix, *a, **k):
            sent.append(code)

    H(json.dumps({"address": EVM}).encode()).do_POST()
    assert got == [{"address": EVM}] and sent == []
    H(b"not json").do_POST()
    assert got == [{"address": EVM}] and sent == [400]        # a body that is not a JSON object never reaches it

    class G(H):
        def __init__(self):
            self.path = "/api/crypto/wallet?address=" + EVM
            self.headers = {}

        def _static(self, path):
            sent.append(("static", path))

    G().do_GET()                                               # an address in a URL is read by nothing
    assert got == [{"address": EVM}] and sent[-1] == ("static", "/api/crypto/wallet")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(tests)} tests passed.")


# --- 16 December 2026: what one reader can do to the others, and to the box ------------------------------------------

def _quiet_fetch(calls):
    def fetch(method, url, body):
        calls.append(url)
        if "mempool.space" in url:
            return {"chain_stats": {"funded_txo_sum": 5, "spent_txo_sum": 0}, "mempool_stats": {}}
        return [] if url.endswith("/token-balances") else {"coin_balance": "0"}
    return fetch


def test_each_explorer_has_its_own_minute_and_one_reader_holds_at_most_a_share():
    """One budget for the whole box let six EVM reads (ten calls each) leave every other reader Busy, a one-call
    Bitcoin read included. Each explorer now has its own minute, and one reader may hold at most 1/SHARE of any
    explorer's."""
    _fresh()
    calls = []
    fetch = _quiet_fetch(calls)
    share = W.UPSTREAM_PER_MIN // W.SHARE // 2                      # EVM reads one reader may make in a minute
    evm = ["0x" + format(k, "040x") for k in range(1, 2 * share + 3)]
    for a in evm[:share]:
        W.read(a, fetch=fetch, now=1000, reader="member-a")
    try:
        W.read(evm[share], fetch=fetch, now=1000, reader="member-a")
    except W.Busy:
        pass
    else:
        raise AssertionError("one reader took more than their share of an explorer's minute")
    # Another member still reads their own share, and a Bitcoin read never waits on Blockscout.
    for a in evm[share:2 * share]:
        W.read(a, fetch=fetch, now=1001, reader="member-b")
    assert W.read(BTC, fetch=fetch, now=1002, reader="member-c")["assets"][0]["amount"] > 0
    # Each Blockscout's minute is full now: a third member's EVM read is Busy, and nothing is asked for it.
    asked = len(calls)
    try:
        W.read(evm[-1], fetch=fetch, now=1003, reader="member-c")
    except W.Busy:
        pass
    else:
        raise AssertionError("past an explorer's minute and it read anyway")
    assert len(calls) == asked
    # A minute on, the first member reads again.
    W.read(evm[share], fetch=fetch, now=1061, reader="member-a")
    assert len(calls) == asked + 2 * len(W.EVM_NETS)


def test_an_answer_is_kept_for_its_reader_only_and_dropped_on_time():
    """A shared answer told a second reader, by its `as_of` and by how fast it came, that somebody else had read that
    address in the last two minutes; and an answer stayed in memory until 400 more addresses came, whatever the
    module said. Each reader now has their own copy, and a copy is gone CACHE_S after it was read."""
    _fresh()
    calls = []
    fetch = _quiet_fetch(calls)
    first = W.read(BTC, fetch=fetch, now=1000, reader=1)
    assert W.read(BTC, fetch=fetch, now=1030, reader=1) is first and len(calls) == 1
    other = W.read(BTC, fetch=fetch, now=1070, reader=2)
    assert len(calls) == 2 and other["as_of"] == 1070                # their own read, not a sight of reader 1's
    W.read(BTC_OLD, fetch=fetch, now=1000 + W.CACHE_S, reader=3)
    assert sorted(k[0] for k in W._cache) == [2, 3]                  # reader 1's copy is gone at two minutes


class _Res:
    """A stand-in for an explorer's HTTP answer: read(n) as http.client gives it."""

    def __init__(self, raw: bytes):
        self.f = io.BytesIO(raw)

    def read(self, n=-1):
        return self.f.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_an_explorers_answer_past_the_cap_is_refused_unread():
    """An address sprayed with tens of thousands of airdropped tokens: Blockscout lists every one in one answer, and
    the whole of it was read and parsed, five networks at once, on the box that serves the whole site. An answer
    past MAX_BODY bytes is now refused as it arrives, and that network is named as missing."""
    import urllib.request
    big = json.dumps([{"token": {"type": "ERC-20"}, "value": "1"}] * 2000).encode()      # valid JSON, ~70 KB
    small = json.dumps({"ok": True}).encode()

    def urlopen(req, timeout=None):
        u = req.full_url
        if u.endswith("/token-balances"):
            return _Res(big if "base.blockscout.com" in u else b"[]")
        if "example.test" in u:
            return _Res(big if u.endswith("/big") else small)
        return _Res(json.dumps({"coin_balance": str(10 ** 18)}).encode())
    saved = (urllib.request.urlopen, getattr(W, "MAX_BODY", None))
    urllib.request.urlopen = urlopen
    try:
        W.MAX_BODY = 10_000
        assert W._wire("GET", "https://example.test/small") == {"ok": True}
        try:
            W._wire("GET", "https://example.test/big")
        except OSError:
            pass
        else:
            raise AssertionError("an answer past the cap was read whole")
        W.MAX_BODY = len(small)                                       # exactly at the cap: read
        assert W._wire("GET", "https://example.test/small") == {"ok": True}
        W.MAX_BODY = len(small) - 1                                   # one byte past it: refused
        try:
            W._wire("GET", "https://example.test/small")
        except OSError:
            pass
        else:
            raise AssertionError("one byte past the cap was read")
        W.MAX_BODY = 10_000
        _fresh()
        got = W.read(EVM, now=2000)
        assert got["missing"] == ["base"], got["missing"]
        assert sorted(a["net"] for a in got["assets"] if a["native"]) == ["arbitrum", "ethereum", "optimism", "polygon"]
    finally:
        urllib.request.urlopen = saved[0]
        if saved[1] is not None:
            W.MAX_BODY = saved[1]
        _fresh()
