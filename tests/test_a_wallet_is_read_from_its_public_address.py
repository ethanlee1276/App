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
    # The network down at its first call is asked there once, then of its second explorer (which made no sense here).
    assert asked.count(W.EVM_BACK["arbitrum"]) == 1 and len(asked) == 2 * len(W.EVM_NETS)
    assert all(u.startswith("https://") and EVM.lower() in u for u in asked if u not in W.EVM_BACK.values())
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
        assert method == "POST" and url in (W.SOLANA_RPC, W.SOLANA_BACK)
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
    assert got["missing"] == ["solana tokens-2022"]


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


# --- 21 December 2026: "I'm able to connect not even my wallet address, it's still not working" ------------------------

def _http(code):
    import urllib.error
    return urllib.error.HTTPError("https://example.test", code, "no", {}, None)


def _read_err(address, fetch):
    _fresh()
    try:
        W.read(address, fetch=fetch, now=1000)
    except Exception as exc:                                          # noqa: BLE001 — its kind is what is asked
        return exc
    raise AssertionError("it read")


def test_a_copied_address_is_read_whatever_came_with_it():
    """A wallet's Share button and its QR code copy a link, and a message or a web page can copy a character nobody
    can see: each was "not an address"."""
    for given, chain, want in (("bitcoin:" + BTC + "?amount=0.01&label=me", "btc", BTC),
                               ("BITCOIN:" + BTC.upper(), "btc", BTC),
                               ("ethereum:" + EVM + "@8453?value=1", "evm", EVM.lower()),
                               ("ethereum:pay-" + EVM, "evm", EVM.lower()), ("eip155:1:" + EVM, "evm", EVM.lower()),
                               ("solana:" + SOL + "?amount=1", "sol", SOL),
                               ("\ufeff" + EVM + "\u200b", "evm", EVM.lower()), ("\u2068" + BTC + "\u2069\n", "btc", BTC),
                               (BTC[:20] + "\n" + BTC[20:], "btc", BTC)):
        assert W.detect(given) == chain and W._norm(given, chain) == want, given
    # A token transfer's link holds the TOKEN's address; other chains' addresses are Solana's length but not 32 bytes.
    for bad in ("ethereum:" + EVM + "/transfer?address=" + BTC, "http://" + EVM, EVM + "?x=1",
                "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t", "LM2WMpR1Rp6j3Sa59cMXMs1SPzj9eXpGc1",
                "DH5yaieqoZN36fDVciNyRueRGvGLR3mr7L", "rN7n7otQDd6FczFgLdSqtcsAUxDkw6fzRH"):
        try:
            W.detect(bad)
        except ValueError:
            continue
        raise AssertionError(f"took {bad!r}")


def test_a_second_explorer_answers_when_the_first_does_not():
    _fresh()

    def fetch(method, url, body):
        if url.startswith(W.MEMPOOL):
            raise _http(429)
        assert url == W.MEMPOOL_BACK + BTC
        return {"chain_stats": {"funded_txo_sum": 3 * 10 ** 8, "spent_txo_sum": 0}, "mempool_stats": {}}
    assert W.read(BTC, fetch=fetch, now=1000)["assets"][0]["amount"] == 3.0
    # The explorer saying "no such address" is the reader's typo: no second is asked, and it is not an outage.
    assert isinstance(_read_err(BTC, lambda m, u, b: (_ for _ in ()).throw(_http(400))), W.NotAnAddress)
    # An answer with no balance in it is an outage, never an empty wallet.
    assert isinstance(_read_err(BTC, lambda m, u, b: {}), OSError)

    def evm(method, url, body):
        if "blockscout" in url:
            raise _http(404 if "polygon" in url else 403)
        if url == W.EVM_BACK["base"]:
            return [{"id": 0, "result": hex(10 ** 18)}]                # half a batch: not an answer
        rows = [{"id": x["id"], "result": hex(0)} for x in body]
        if url == W.EVM_BACK["ethereum"]:
            assert body[0]["params"] == [EVM.lower(), "latest"] and body[1]["params"][0]["data"].endswith(EVM.lower()[2:])
            assert len(body[1]["params"][0]["data"]) == 10 + 64
            rows[0]["result"], rows[1]["result"] = hex(2 * 10 ** 18), hex(7_500_000)
        return rows[::-1]                                             # a batch may come back in any order
    _fresh()
    got = W.read(EVM, fetch=evm, now=1000)
    assert [(a["net"], a["sym"], a["amount"], a["native"]) for a in got["assets"]] == [
        ("ethereum", "ETH", 2.0, True), ("ethereum", "USDC", 7.5, False)]
    # What nobody read is named; Polygon, which never met the address (404) and holds nothing, is empty and not missing.
    assert got["missing"] == ["ethereum tokens", "base", "arbitrum tokens", "optimism tokens"]
    # The second explorer's calls come out of a budget too, and its full minute is an outage, not a crash.
    saved = W.UPSTREAM_PER_MIN
    try:
        W.UPSTREAM_PER_MIN = 2
        _fresh()
        W.read(EVM, fetch=evm, now=1000)
        assert all(len(W._calls[u.split("/")[2]]) == 1 for u in W.EVM_BACK.values())
        W._calls["blockstream.info"] = [(1000, "x")] * 2
        try:
            W.read(BTC, fetch=fetch, now=1000)
        except OSError:
            pass
        else:
            raise AssertionError("past the second explorer's minute and it was asked")
    finally:
        W.UPSTREAM_PER_MIN = saved


def test_an_rpc_that_says_no_is_not_an_empty_wallet():
    """Solana's RPC refuses inside a 200: {"error": …}. It read as a wallet holding nothing."""
    no = {"jsonrpc": "2.0", "error": {"code": 403, "message": "blocked"}, "id": 1}
    assert isinstance(_read_err(SOL, lambda m, u, b: no), OSError)
    _fresh()
    got = W.read(SOL, now=1000, fetch=lambda m, u, b: no if u == W.SOLANA_RPC else
                 {"result": {"value": 4 * 10 ** 9 if b["method"] == "getBalance" else []}})
    assert [(a["sym"], a["amount"]) for a in got["assets"]] == [("SOL", 4.0)] and got["missing"] == []
    _fresh()
    empty = W.read(SOL, now=1000, fetch=lambda m, u, b: {"result": {"value": 0 if b["method"] == "getBalance" else []}})
    assert empty["assets"] == [] and empty["missing"] == []           # a wallet that is empty still says so


def test_the_check_names_each_explorer_and_whether_it_answers():
    lines = []

    def fetch(method, url, body):
        if "blockscout" in url:
            raise _http(403)
        if isinstance(body, list):
            return [{"id": x["id"], "result": "0x0"} for x in body]
        return {"result": {"value": 1}} if body else {"chain_stats": {}}
    assert W.check(fetch=fetch, say=lines.append) == len(W.EVM_NETS)
    assert len(lines) == 2 * (len(W.EVM_NETS) + 2) + 1 and sum("NO: HTTPError" in x and "403" in x for x in lines) == 5


def test_the_page_reads_an_address_the_way_the_server_does_and_says_what_was_pasted():
    from tests import test_the_crypto_page_draws_every_report as cx
    given = ["bitcoin:" + BTC + "?amount=1", "ethereum:" + EVM + "@1", "eip155:1:" + EVM, "solana:" + SOL, "\u200b" + EVM + "\ufeff",
             BTC, BTC_OLD, EVM, SOL, "ethereum:" + EVM + "/transfer?address=1", "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
             "LM2WMpR1Rp6j3Sa59cMXMs1SPzj9eXpGc1", "rN7n7otQDd6FczFgLdSqtcsAUxDkw6fzRH", "1" * 32, EVM + "0", "", "hello"]

    def server(a):
        try:
            chain = W.detect(a)
        except ValueError:
            return ["", ""]
        return [chain, W._norm(a, chain)]
    phrase = "abandon " * 11 + "about"
    pasted = {"phrase": phrase, "key": "0x" + "ab" * 32, "wif": "5" + "K" * 50, "ens": "someone.eth", "xpub": "xpub6CUGRUo",
              "short": EVM[:-1], "tron": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t", "none": "  ", "other": "hello"}
    out = cx._run(f"""
const out = {{}};
out.read = {json.dumps(given)}.map((a) => [cxWalletShape(a), cxWalletShape(a) ? cxWalletKey(a) : ""]);
out.why = Object.fromEntries(Object.entries({json.dumps(pasted)}).map(([k, a]) => [k, cxWalletWhy(a)]));
out.added = [cxAddWallet("bitcoin:{BTC}?amount=1"), cxAddWallet("{BTC}"), cxWallets()];
out.empty = cxWalletHTML("{BTC}", {{ state: "ok", data: {{ assets: [], missing: [] }} }}, []);
out.part = cxWalletHTML("{EVM}", {{ state: "ok", data: {{ assets: [], missing: ["base tokens"] }} }}, []);
console.log(JSON.stringify(out));
""")
    if not out:
        print("  (node not installed here — the page's half runs where it is)")
        return
    assert out["read"] == [server(a) for a in given]
    why = out["why"]
    assert [k for k in pasted if why[k].get("secret")] == ["phrase", "key", "wif"]
    assert "recovery phrase" in why["phrase"]["say"] and "Never paste" in why["phrase"]["say"]
    assert "a name" in why["ens"]["say"] and "public key" in why["xpub"]["say"] and "has 39" in why["short"]["say"]
    assert "does not read" in why["tron"]["say"] and "first" in why["none"]["say"]
    assert why["other"]["say"] == "That is not a Bitcoin, Ethereum-style or Solana address."
    assert not any(v in x["say"] for x in why.values() for v in (phrase, "ab" * 32))      # never said back
    assert out["added"] == ["", "That wallet is already on your list.", [BTC]]
    assert "Coinbase" in out["empty"] and "reads as zero" in out["empty"]
    assert "Base’s other tokens did not answer" in out["part"] and "reads as zero" not in out["part"]


# --- the review of 22 December 2026 -----------------------------------------------------------------------------------

def test_an_answer_with_no_balance_in_it_is_never_an_empty_network():
    """Blockscout refusing inside a 200, or answering null for a balance it has not looked up, read as holding
    nothing."""
    def plain(body):
        return [{"id": x["id"], "result": hex(10 ** 18) if x["id"] == 0 else "0x0"} for x in body]
    for head, rows, tokens_missing in (({"message": "rate limited"}, {"message": "rate limited"}, True),
                                       ({"coin_balance": None}, [], False), ({"coin_balance": "5"}, {"message": "no"}, True)):
        _fresh()
        got = W.read(EVM, now=1000, fetch=lambda m, u, b: plain(b) if m == "POST" else
                     rows if u.endswith("/token-balances") else head)
        assert [a["amount"] for a in got["assets"]] == [1.0] * len(W.EVM_NETS), head
        assert got["missing"] == ([n[0] + " tokens" for n in W.EVM_NETS] if tokens_missing else []), head


def test_a_wallets_dollars_are_not_pushed_off_by_airdrops():
    _fresh()
    acct = lambda mint, amt: {"account": {"data": {"parsed": {"info": {"mint": mint, "tokenAmount": {"uiAmount": amt}}}}}}
    spam = [acct(ODD_MINT[:-2] + a + b, 1e6) for a in "ABCDEFGH" for b in "abcdefgh"]
    got = W.read(SOL, now=1000, fetch=lambda m, u, b: {"result": {"value": 10 ** 9 if b["method"] == "getBalance" else
                 spam + [acct(USDC_SOL, 5000.0)] if b["params"][1]["programId"] == W.SOL_PROGRAMS[0] else []}})
    assert len(got["assets"]) == W.TOKENS_MAX + 1 and [a["sym"] for a in got["assets"][:2]] == ["SOL", "USDC"]


def test_a_broken_wire_goes_to_the_second_and_a_read_does_not_wait_forever():
    import http.client
    import urllib.request
    seen = []

    def urlopen(req, timeout=None):
        seen.append((req.full_url, timeout))
        if req.full_url.startswith(W.MEMPOOL):
            raise http.client.IncompleteRead(b"")
        return _Res(json.dumps({"chain_stats": {"funded_txo_sum": 10 ** 8}}).encode())
    saved = (urllib.request.urlopen, W.READ_S)
    urllib.request.urlopen = urlopen
    try:
        _fresh()
        assert W.read(BTC, now=1000)["assets"][0]["amount"] == 1.0 and len(seen) == 2
        W.READ_S = 3
        _fresh()
        W.read(BTC, now=1000)
        assert all(t <= 3 for _, t in seen[2:])                       # no call may outlast what is left of the read
        W.READ_S = 0
        _fresh()
        n = len(seen)
        try:
            W.read(BTC, now=1000)
        except OSError:
            pass
        else:
            raise AssertionError("out of time and it read anyway")
        assert len(seen) == n
    finally:
        urllib.request.urlopen, W.READ_S = saved
    # Solana's first RPC, once it has failed, is not waited on again in the same read.
    asked = []

    def sol(m, u, b):
        asked.append(u)
        if u == W.SOLANA_RPC:
            raise OSError("timed out")
        return {"result": {"value": 1 if b["method"] == "getBalance" else []}}
    _fresh()
    W.read(SOL, fetch=sol, now=1000)
    assert asked.count(W.SOLANA_RPC) == 1 and asked.count(W.SOLANA_BACK) == 3
    # The second explorer's "no such address" is the reader's typo as well.
    assert isinstance(_read_err(BTC, lambda m, u, b: (_ for _ in ()).throw(_http(400 if "blockstream" in u else 429))),
                      W.NotAnAddress)


def test_the_check_asks_for_solanas_tokens_and_takes_a_long_list_for_an_answer():
    lines = []

    def fetch(method, url, body):
        if url.endswith("/token-balances"):
            raise W.TooLong("long")
        if isinstance(body, list):
            return [{"id": x["id"], "result": "0x0"} for x in body]
        if body:
            return {"result": {"value": 1}} if body["method"] == "getBalance" else {"error": {"code": 403}}
        return {"coin_balance": "1", "chain_stats": {}}
    assert W.check(fetch=fetch, say=lines.append) == 2
    assert sum("NO:" in x and "getTokenAccountsByOwner" in x for x in lines) == 2


def test_the_page_keeps_what_a_partial_answer_left_out_and_knows_a_secret_however_it_is_written():
    from tests import test_the_crypto_page_draws_every_report as cx
    words = ("dignity pass list indicate nasty swamp pool script soccer toe leaf photo multiply desk host tomato cradle "
             "drill spread actor shine dismiss champion exotic").split()
    secrets = [" ".join(words), " ".join(words)[:120], ", ".join(words[:12]),
               " ".join(f"{i}. {w}" for i, w in enumerate(words[:12], 1)), "\n".join(f"{i}) {w}" for i, w in enumerate(words, 1)),
               "xprv9s21ZrQH143K3QTDL4LXw2F7HEK3wJUD2nW2nRk4stbPy6cq3jPPqjiChkVvvNKmPGJxWUtg6LnF5kejMRNNU3TGtRBeJgk33yuGBxrMPHi",
               json.dumps(list(range(64))), "ab" * 32,
               " ".join(f"#{i} {w}" for i, w in enumerate(words[:12], 1)), " | ".join(words[:12]), "-".join(words[:12]),
               " ".join(words[:12]) + " Tr0ub4dor", "Private key: 0x" + "ab" * 32, "Private key: 5" + "K" * 50,
               '"0x' + "ab" * 32 + '"']
    link = "0x514910771af9ca656af840dff83e8264ecf986ca"
    usdc = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
    tron = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
    full = {"assets": [{"net": "ethereum", "sym": "ETH", "name": "Ether", "amount": 1, "usd": 3000, "native": True, "contract": None},
                       {"net": "ethereum", "sym": "LINK", "name": "Chainlink", "amount": 500, "usd": 20, "contract": link},
                       {"net": "ethereum", "sym": "USDC", "name": "USD Coin", "amount": 9, "usd": 1, "contract": usdc},
                       {"net": "base", "sym": "ETH", "name": "Ether on Base", "amount": 2, "usd": 3000, "native": True, "contract": None}],
            "missing": []}
    # The second explorer answered for Ethereum (its ETH sold down, its USDC gone), nobody for Base.
    part = {"assets": [dict(full["assets"][0], amount=0.5, usd=3000)], "missing": ["ethereum tokens", "base"]}
    out = cx._run(f"""
const out = {{}};
out.secret = {json.dumps(secrets)}.map((a) => cxWalletWhy(a).secret === true);
out.plain = {json.dumps([EVM, BTC, SOL, "hello there my friend", "0X" + EVM[2:]])}.map((a) => !!cxWalletWhy(a).secret);
out.upper = [cxWalletShape("0X{EVM[2:]}"), cxWalletKey("0X{EVM[2:]}")];
out.letterO = cxWalletWhy("{EVM[:-1]}O").say;
const got = cxWalletCarry({json.dumps(part)}, {json.dumps(full)});
out.got = got.assets.map((a) => [a.net, a.sym, a.amount]);
out.kept = got.kept;
out.total = cxWalletValue(got, []).total;
out.again = cxWalletCarry({json.dumps(full)}, got).kept === undefined;
out.html = cxWalletHTML("{EVM}", {{ state: "ok", data: got }}, []);
out.note = [cxHomeNoteHTML({{ lines: [], other: 0 }}, {{ missing: [] }}, "1M", 0, 1), cxHomeNoteHTML({{ lines: [], other: 0 }}, {{ missing: [] }}, "1M", 0, 0)];
CX.walList = ["{tron}", "{EVM.lower()}"];
out.live = cxWallets();
out.list = cxWalletListHTML({{ coins: [] }});
cxAddWallet("{BTC}");
out.after = [cxWallets().length, cxWalletsOff()];
cxRemoveWallet("{tron}");
out.gone = [cxWallets().length, cxWalletsOff()];
console.log(JSON.stringify(out));
""")
    if not out:
        print("  (node not installed here — the page's half runs where it is)")
        return
    assert out["secret"] == [True] * len(secrets), out["secret"]
    assert out["plain"] == [False] * 5
    assert out["upper"] == ["evm", EVM.lower()] and W._norm("0X" + EVM[2:], W.detect("0X" + EVM[2:])) == EVM.lower()
    assert "One character" in out["letterO"]
    assert out["got"] == [["ethereum", "ETH", 0.5], ["ethereum", "LINK", 500], ["base", "ETH", 2]]
    assert out["kept"] == ["ethereum tokens", "base"] and out["total"] == 0.5 * 3000 + 500 * 20 + 2 * 3000 and out["again"]
    assert "from the last answer" in out["html"] and "not counted" not in out["html"]
    assert "Part of one of your wallets" in out["note"][0] and "Part of" not in out["note"][1]
    # An address saved as Solana by its length alone: never read, but not gone without a word.
    assert out["live"] == [EVM.lower()] and "does not read" in out["list"] and f'data-cx-wal-rm="{tron}"' in out["list"]
    assert out["after"] == [2, [tron]] and out["gone"] == [2, []]


def test_the_form_drops_a_secret_before_it_is_kept():
    js = (ROOT / "web" / "js" / "crypto.js").read_text(encoding="utf-8")
    wire = js[js.index("function cxWireMarket("):]
    assert 'CX.walDraft = cxWalletWhy(typed).secret ? "" : typed.slice(0, 120);' in wire
    assert "if (!why || (input && cxWalletWhy(input.value).secret)) {" in wire
    form = js[js.index("data-cx-wal-form novalidate"):]
    assert 'maxlength="1000"' in form[:400]                        # at 120 a 24-word phrase was cut and not known for one


def test_each_missing_part_is_named_so_only_that_part_is_kept():
    """Found by the second review: a null balance with the plain RPC down lost the tokens Blockscout did list, and a
    Solana dollar coin that was sold stayed in the balance while the other token program did not answer."""
    row = {"token": {"type": "ERC-20", "symbol": "LINK", "name": "Chainlink", "decimals": "18", "address_hash": "0x" + "5" * 40,
                     "exchange_rate": "20"}, "value": str(10 ** 18)}

    def evm(method, url, body):
        if method == "POST":
            raise OSError("down")
        return ([row] if "eth." in url else []) if url.endswith("/token-balances") else {
            "coin_balance": None if "eth." in url else "0"}
    _fresh()
    got = W.read(EVM, fetch=evm, now=1000)
    assert [a["sym"] for a in got["assets"]] == ["LINK"] and got["missing"] == ["ethereum coin"]
    acct = {"account": {"data": {"parsed": {"info": {"mint": ODD_MINT, "tokenAmount": {"uiAmount": 2}}}}}}
    _fresh()
    sol = W.read(SOL, now=1000, fetch=lambda m, u, b: {"result": {"value": 1 if b["method"] == "getBalance" else
                 [acct] if b["params"][1]["programId"] == W.SOL_PROGRAMS[1] else []}})
    assert sol["assets"][1]["newer"] is True
    from tests import test_the_crypto_page_draws_every_report as cx
    before = {"assets": [{"net": "solana", "sym": "SOL", "amount": 1, "native": True, "contract": None},
                         {"net": "solana", "sym": "USDC", "amount": 5000, "usd": 1, "contract": USDC_SOL},
                         {"net": "solana", "sym": "NEW", "amount": 7, "usd": None, "contract": ODD_MINT, "newer": True},
                         {"net": "ethereum", "sym": "ETH", "amount": 3, "native": True, "contract": None},
                         {"net": "ethereum", "sym": "LINK", "amount": 4, "usd": 20, "contract": "0x" + "5" * 40}]}
    out = cx._run(f"""
const f = (missing) => cxWalletCarry({{ assets: [], missing }}, {json.dumps(before)}).assets.map((a) => a.sym);
console.log(JSON.stringify({{ newer: f(["solana tokens-2022"]), older: f(["solana tokens"]), coin: f(["ethereum coin"]),
  said: cxWalletHTML("{EVM}", {{ state: "ok", data: {{ assets: [], missing: ["ethereum coin"] }} }}, []) }}));
""")
    if out:
        assert out["newer"] == ["NEW"] and out["older"] == ["USDC"] and out["coin"] == ["ETH"], out
        assert "Ethereum’s own coin did not answer just now;\n      it is not counted." in out["said"]


def test_an_answer_that_trickles_in_is_given_up_on():
    import socket
    import threading
    import time
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def serve():
        c, _ = srv.accept()
        try:
            c.recv(4096)
            c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n")
            for _ in range(60):
                c.sendall(b" ")
                time.sleep(0.1)
        except OSError:
            pass
        finally:
            c.close()
    threading.Thread(target=serve, daemon=True).start()
    t = time.monotonic()
    try:
        W._wire("GET", f"http://127.0.0.1:{srv.getsockname()[1]}/", timeout=0.5)
    except OSError:
        pass
    else:
        raise AssertionError("it read")
    finally:
        srv.close()
    assert time.monotonic() - t < 3                                   # six seconds when only the socket is timed


def test_the_privacy_policy_says_where_a_wallets_address_goes():
    """The owner's words, approved 22 December 2026. Every explorer the engine asks is one the policy names."""
    policy = " ".join((ROOT / "web" / "privacy.html").read_text(encoding="utf-8").split())
    said = ("If you add a crypto wallet, its public address is sent to our server, held in memory for about two minutes and "
            "not written down. We send the address to public blockchain explorers to read its balance: mempool.space, "
            "Blockstream, Blockscout, Solana's public RPC and PublicNode. Your list of wallets stays in your browser.")
    what = policy[policy.index("<h2>2. What we collect"):policy.index("<h2>3. What we do NOT collect")]
    assert said in what
    urls = [W.MEMPOOL, W.MEMPOOL_BACK, W.SOLANA_RPC, W.SOLANA_BACK, *W.EVM_BACK.values(), *("https://" + n[1] for n in W.EVM_NETS)]
    named = {"mempool.space": "mempool.space", "blockstream.info": "Blockstream", "blockscout.com": "Blockscout",
             "solana.com": "Solana's public RPC", "publicnode.com": "PublicNode"}
    for u in urls:
        site = ".".join(u.split("/")[2].split(".")[-2:])
        assert named[site] in said, u
    assert W.CACHE_S == 120                                           # "about two minutes"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(tests)} tests passed.")
