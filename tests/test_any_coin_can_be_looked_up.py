"""Any coin, on demand (engine/cryptolookup.py and server.py /api/crypto/search, /api/crypto/coin): the owner, 15
December 2026 — "so users can go look up any coin they want to, whether it's on the Ethereum network, Solana network,
Bitcoin, like any coin possible".

What is held here, offline, with CoinGecko's answers as fixtures:
  * a coin's page is built from CoinGecko's own numbers: a year of closes drawn as a line (no invented open, high or
    low), the indicator board on closes, every network it lives on with its contract address;
  * other people's strings are cleaned: a description is plain text, a link is https or nothing, a search is words;
  * one budget for the whole box: past it a lookup answers from its last copy, or says busy — never a guess;
  * CoinGecko's own "no such coin" is a 404, not an outage, and is believed for an hour: asking again costs nothing;
  * a coin's `updated` is the time of the copy it was drawn from, not the time it was asked for;
  * the doors are members' only (entitlement first, so a stranger cannot spend the box's CoinGecko allowance), and
    each failure has its own answer: 400 bad input, 404 no such coin, 503 busy, 502 CoinGecko silent.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptolookup as L                  # noqa: E402
from engine.sources import fetch as F                 # noqa: E402

DAY = 86400


class _Cache:
    """Point the fetch layer's cache at a temporary folder, and start each test with a fresh budget."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = F.CACHE_DIR
        F.CACHE_DIR = Path(self.tmp.name)
        L._calls.clear()
        getattr(L, "_no_such", {}).clear()
        return self

    def __exit__(self, *exc):
        F.CACHE_DIR = self.saved
        L._calls.clear()
        getattr(L, "_no_such", {}).clear()
        self.tmp.cleanup()


def _coin_answer(cid="some-token"):
    return {
        "id": cid, "symbol": "stk", "name": "Some <b>Token</b>", "market_cap_rank": 3120,
        "image": {"large": "https://coin-images.coingecko.com/coins/images/1/large/x.png?1"},
        "categories": ["Solana Ecosystem", "Meme", ""],
        "detail_platforms": {"solana": {"contract_address": "So1aNaMint1111111111111111111111111111111111"},
                             "ethereum": {"contract_address": "0xabc0000000000000000000000000000000000001"},
                             "bad net!": {"contract_address": "x"}},
        "links": {"homepage": ["javascript:alert(1)", "https://token.example"], "blockchain_site": ["https://solscan.io/x"],
                  "repos_url": {"github": ["http://insecure.example"]}},
        "description": {"en": "Some <a href=\"https://x\">token</a> &amp; more. " + "Long words here. " * 80},
        "market_data": {"current_price": {"usd": 0.0123}, "market_cap": {"usd": 4.5e6}, "total_volume": {"usd": 1.2e5},
                        "price_change_percentage_24h": 5.5, "price_change_percentage_7d": -2.0,
                        "ath": {"usd": 0.5}, "ath_change_percentage": {"usd": -97.5},
                        "circulating_supply": 1e9, "total_supply": 1e9, "max_supply": None,
                        "sparkline_7d": {"price": [0.012, 0.0125, 0.0123]}},
    }


def _chart_answer(days=365):
    now = int(time.time()) - int(time.time()) % DAY
    return {"prices": [[(now - (days - k) * DAY) * 1000, 0.01 * math.exp(0.001 * k)] for k in range(days + 1)],
            "total_volumes": [[(now - (days - k) * DAY) * 1000, 1000.0 + k] for k in range(days + 1)]}


def _fetcher(answers, calls):
    def fetch(url):
        calls.append(url)
        for key, ans in answers.items():
            if key in url:
                if isinstance(ans, Exception):
                    raise ans
                return ans
        raise AssertionError(url)
    return fetch


def test_a_coins_page_is_coingeckos_numbers_drawn_as_the_list_draws_them():
    with _Cache():
        calls = []
        doc = L.coin("some-token", fetch=_fetcher({"/coins/some-token?": _coin_answer(), "market_chart": _chart_answer()}, calls))
    assert doc["name"] == "Some <b>Token</b>" and doc["sym"] == "STK" and doc["rank"] == 3120
    assert doc["price"] == 0.0123 and doc["mcap"] == 4.5e6 and doc["chg_24h"] == 5.5 and doc["ath_chg"] == -97.5
    # A year of closes, a line: no open, high or low invented; the day still being made left off.
    assert 360 <= len(doc["daily"]) <= 366 and all(r[1] is None and r[2] is None and r[3] is None for r in doc["daily"])
    assert doc["daily"][-1][0] < time.time() - time.time() % DAY
    assert doc["weekly"] and all((w[0] // DAY + 3) % 7 == 0 for w in doc["weekly"])
    assert doc["tech"]["ohlc"] is False and doc["tech"]["label"] and doc["cycle"]["mayer"] > 0
    assert doc["networks"] == [["solana", "So1aNaMint1111111111111111111111111111111111"],
                               ["ethereum", "0xabc0000000000000000000000000000000000001"]]
    assert doc["cats"] == ["Solana Ecosystem", "Meme"]
    # Links https only; the first good homepage, never javascript:, never plain http.
    assert doc["links"] == {"home": "https://token.example", "explorer": "https://solscan.io/x"}
    # The description: plain text, entities read, cut at a sentence.
    assert "<" not in doc["desc"] and "token & more." in doc["desc"] and len(doc["desc"]) <= L.DESC_MAX + 1
    assert len(calls) == 2


def test_a_search_is_words_and_its_hits_are_cleaned():
    with _Cache():
        calls = []
        ans = {"coins": [{"id": "bonk", "symbol": "bonk", "name": "Bonk", "market_cap_rank": 90,
                          "large": "https://coin-images.coingecko.com/coins/images/2/large/b.png"},
                         {"id": "../../etc", "symbol": "x", "name": "Bad"},
                         {"id": "bonk-2", "symbol": "bonk2", "name": "Bonk 2", "market_cap_rank": None,
                          "thumb": "https://evil.example/x.png"}]}
        got = L.search("  BONK ", fetch=_fetcher({"/search?query=bonk": ans}, calls))
        assert [c["id"] for c in got["coins"]] == ["bonk", "bonk-2"] and got["q"] == "bonk"
        assert got["coins"][1]["img"] is None and got["coins"][0]["img"].startswith("https://coin-images")
        for bad in ("", "a", "x" * 41, "<script>", "drop;table"):
            try:
                L.search(bad, fetch=_fetcher({}, calls))
                raise AssertionError(bad)
            except ValueError:
                pass
        try:
            L.coin("../etc/passwd", fetch=_fetcher({}, calls))
            raise AssertionError("an id that is a path")
        except ValueError:
            pass
        assert len(calls) == 1


def test_one_budget_for_the_box_and_the_last_copy_past_it():
    with _Cache():
        calls = []
        f = _fetcher({"/search?query=": {"coins": [{"id": "a-coin", "symbol": "a", "name": "A"}]}}, calls)
        L.search("first", fetch=f)
        for k in range(L.UPSTREAM_PER_MIN - 1):
            L.search(f"word {k}", fetch=f)
        assert len(calls) == L.UPSTREAM_PER_MIN
        # The same search again within the hour costs nothing; a new one past the budget is busy.
        L.search("first", fetch=f)
        assert len(calls) == L.UPSTREAM_PER_MIN
        try:
            L.search("brand new", fetch=f)
            raise AssertionError("past the budget")
        except L.Busy:
            pass
        # A kept copy past its hour answers when the budget is spent, rather than busy — and costs no call.
        import os
        old = F.CACHE_DIR / ("cg_search_" + L.hashlib.sha1(b"first").hexdigest()[:16] + ".json")
        stamp = time.time() - L.SEARCH_TTL - 10
        os.utime(old, (stamp, stamp))
        assert L.search("first", fetch=f)["coins"][0]["id"] == "a-coin"
        assert len(calls) == L.UPSTREAM_PER_MIN
        # A minute on, the budget is back.
        L._calls[:] = [t - 61 for t in L._calls]
        L.search("brand new", fetch=f)
        assert len(calls) == L.UPSTREAM_PER_MIN + 1


def test_coingeckos_own_no_such_coin_is_not_an_outage():
    with _Cache():
        gone = F.DataUnavailable("404", status=404)
        try:
            L.coin("no-such-coin", fetch=_fetcher({"/coins/no-such-coin?": gone}, []))
            raise AssertionError("a 404 is no such coin")
        except L.NoSuchCoin:
            pass
        down = F.DataUnavailable("timed out", status=None)
        try:
            L.coin("some-coin", fetch=_fetcher({"/coins/some-coin?": down}, []))
            raise AssertionError("an outage is not no such coin")
        except F.DataUnavailable:
            pass
        try:
            L.coin("other-coin", fetch=_fetcher({"/coins/other-coin?": {"id": "someone-else"}}, []))
            raise AssertionError("an answer about another coin")
        except L.NoSuchCoin:
            pass


def test_no_such_coin_is_believed_for_the_hour_and_costs_nothing_again():
    """16 December 2026: a 404 writes no copy, so the same made-up id spent a call every time it was asked, and one
    member asking eight times a minute held the whole box's CoinGecko budget every minute."""
    with _Cache():
        calls = []
        f = _fetcher({"/coins/made-up-coin?": F.DataUnavailable("404", status=404)}, calls)
        for _ in range(L.UPSTREAM_PER_MIN + 2):
            try:
                L.coin("made-up-coin", fetch=f)
                raise AssertionError("a 404 is no such coin")
            except L.NoSuchCoin:
                pass
        assert len(calls) == 1 and len(L._calls) == 1                 # one call, however often it is asked
        # An hour on, CoinGecko is asked again (the id may have been listed since).
        L._no_such["made-up-coin"] -= L.NO_SUCH_TTL
        try:
            L.coin("made-up-coin", fetch=f)
        except L.NoSuchCoin:
            pass
        assert len(calls) == 2


def test_a_last_copy_keeps_its_own_time():
    """A coin's `updated` said now even when the page was drawn from a copy kept days before (the budget spent, or
    CoinGecko silent), and the page ends the coin's 7-day line at `updated`. It is the copy's own time now."""
    import os
    with _Cache():
        calls = []
        f = _fetcher({"/coins/some-token?": _coin_answer(), "market_chart": _chart_answer()}, calls)
        fresh = L.coin("some-token", fetch=f)
        assert abs(fresh["updated"] - time.time()) < 5 and len(calls) == 2
        stamp = int(time.time()) - 3 * DAY
        for name in ("cg_coin_some-token.json", "cg_daily_some-token.json"):
            os.utime(F.CACHE_DIR / name, (stamp, stamp))
        L._calls[:] = [time.time()] * L.UPSTREAM_PER_MIN                 # the minute's budget is spent
        old = L.coin("some-token", fetch=f)
        assert len(calls) == 2 and old["price"] == fresh["price"]       # the last copy, and no call
        assert old["updated"] == stamp, (old["updated"], stamp)

def test_the_doors_are_members_only_and_say_what_went_wrong():
    import server
    sent = []

    class H(server.Handler):
        def __init__(self, who, entitled):
            self.who, self.ent = who, entitled
            self.path = "/api/crypto/coin"

        def _rate_limited(self, limit, bucket="read"):
            assert bucket == "crypto" and limit == server.RATE_CRYPTO_PER_MIN
            return False

        def _account(self, conn):
            return self.who

        def _entitled(self, conn, who):
            return self.ent

        def _client_ip(self):
            return "127.0.0.1"

        def _send(self, code, body, suffix, *a, **k):
            sent.append((code, json.loads(body)))

    calls = []
    saved = (L.coin, L.search, server._acct)
    L.coin = lambda cid, fetch=None: calls.append(cid) or {"id": cid}
    # No accounts database: the handler's own account and entitlement answers are the stand-ins above.
    import types
    server._acct = lambda: types.SimpleNamespace(connect=lambda: types.SimpleNamespace(close=lambda: None))
    try:
        H(None, False)._crypto_lookup("coin", {"id": ["bitcoin"]})
        H({"id": 1}, False)._crypto_lookup("coin", {"id": ["bitcoin"]})
        assert [c for c, _ in sent] == [401, 402] and all(b["locked"] for _, b in sent) and calls == []
        sent.clear()
        H({"id": 1}, True)._crypto_lookup("coin", {"id": ["bitcoin"]})
        assert sent == [(200, {"id": "bitcoin"})] and calls == ["bitcoin"]
        for exc, code in ((L.Busy("x"), 503), (ValueError("bad"), 400), (L.NoSuchCoin("x"), 404),
                          (F.DataUnavailable("down"), 502)):
            sent.clear()

            def boom(cid, fetch=None, exc=exc):
                raise exc
            L.coin = boom
            H({"id": 1}, True)._crypto_lookup("coin", {"id": ["x"]})
            assert sent[0][0] == code, (exc, sent)
    finally:
        L.coin, L.search, server._acct = saved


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
