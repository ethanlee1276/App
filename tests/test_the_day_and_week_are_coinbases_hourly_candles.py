"""The coin chart's day and week in candles: Coinbase's hourly candles, fetched by the builder (crypto_build.py
refresh_hourly, engine/sources/coins.py fetch_cb_hourly) and shipped in each coin's file.

The owner, 16 December 2026, with pictures of the day and week charts beside the month's: "the week and day charts
should look how the month charts look with the nice candles and not just straight lines". The day and the week were
CoinGecko's seven-day line, a price an hour with no open, high or low; a candle cannot be drawn from it without
inventing them, which the page never does. What is held here, offline:
  * Coinbase's hourly answer is read hour by hour, and the daily reading is as it was;
  * only a coin whose daily candles come from Coinbase is asked, with the same market, stalest first, the larger coin
    first among equals, inside the run's budget, and not again inside HOURLY_EVERY_S;
  * a refusal is asked again in a quarter of an hour; an hour that disagrees with the list's price is kept out;
  * the store keeps three weeks, the newest answer winning an hour both hold; a market changed starts afresh, and so
    does a coin away longer than the answer reaches back, with no hole between its old hours and the new;
  * a store older than HOURLY_STALE_S, or another market's, ships nothing (the page then draws CoinGecko's line);
  * one build ships the hourly candles in a Coinbase coin's file and none in a CoinGecko coin's;
  * each hourly answer reaches the coin's file in the run that fetched it, and a store gone stale leaves the file in
    the run that finds it so, though the days have not moved and the file is not an hour old.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import coins as C                 # noqa: E402
from engine.sources import fetch as F                 # noqa: E402

HOUR = 3600
DAY = 86400
NOW = 1_797_400_000 - 1_797_400_000 % HOUR + 20 * 60          # twenty minutes into an hour


def _hours(n, end=NOW, start=100.0, step=0.5):
    """n hourly candles, the last the hour running at `end`, oldest first: [t, o, h, l, c, v]."""
    t_last = end - end % HOUR
    rows = []
    for i in range(n):
        c = start + step * i
        o = c - step / 2
        rows.append([t_last - (n - 1 - i) * HOUR, o, max(o, c) + 0.25, min(o, c) - 0.25, c, 10.0 + i])
    return rows


def _cb_answer(rows):
    """Engine rows → Coinbase's own shape: [time, low, high, open, close, volume], newest first."""
    return [[r[0], r[3], r[2], r[1], r[4], r[5]] for r in reversed(rows)]


def _coin(cid, sym, price, rank):
    return {"id": cid, "sym": sym, "name": cid.title(), "price": price, "rank": rank}


class _Dirs:
    """The builder's state and hourly folders, moved to a temporary folder for one test."""

    def __init__(self, B, d: Path):
        self.B, self.d = B, d

    def __enter__(self):
        B = self.B
        self.saved = (B.STATE_DIR, B.DAILY_DIR, B.HOURLY_DIR, B.STATE_PATH, B.RECORD_PATH)
        B.STATE_DIR = self.d / "state"
        B.DAILY_DIR, B.HOURLY_DIR = B.STATE_DIR / "daily", B.STATE_DIR / "hourly"
        B.STATE_PATH, B.RECORD_PATH = B.STATE_DIR / "state.json", B.STATE_DIR / "record.json"
        B.STATE_DIR.mkdir(parents=True)
        return B

    def __exit__(self, *exc):
        B = self.B
        B.STATE_DIR, B.DAILY_DIR, B.HOURLY_DIR, B.STATE_PATH, B.RECORD_PATH = self.saved
        return False


def test_coinbases_hourly_answer_is_read_hour_by_hour():
    rows = _hours(5)
    got = C.parse_cb_candles(_cb_answer(rows), step=C.HOUR)
    assert got == rows, got
    # A time inside an hour is filed under the hour; the daily reading still files under the day.
    odd = [[NOW, 99.0, 101.0, 100.0, 100.5, 3.0]]
    assert C.parse_cb_candles(odd, step=C.HOUR)[0][0] == NOW - NOW % HOUR
    assert C.parse_cb_candles(odd)[0][0] == NOW - NOW % DAY
    # The fetch asks Coinbase for hours, never a stale copy, and only for a dollar market's name.
    seen = []
    real = C.fetch_json
    C.fetch_json = lambda url, name, **kw: seen.append((url, name, kw)) or []
    try:
        C.fetch_cb_hourly("BTC-USD")
        for bad in ("btc-usd", "BTC-EUR", "../x", ""):
            try:
                C.fetch_cb_hourly(bad)
            except F.DataUnavailable:
                continue
            raise AssertionError(f"asked Coinbase for {bad!r}")
    finally:
        C.fetch_json = real
    (url, name, kw), = seen
    assert url == "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600", url
    assert name == "cb_hourly_BTC-USD.json" and kw.get("ttl") == 0 and kw.get("stale_ok") is False


def test_only_coinbases_coins_are_asked_stalest_first_inside_the_budget():
    import crypto_build as B
    coins = [_coin("bitcoin", "BTC", 100.0 + 0.5 * 335, 1), _coin("ethereum", "ETH", 100.0 + 0.5 * 335, 2),
             _coin("solana", "SOL", 100.0 + 0.5 * 335, 3), _coin("canton", "CC", 5.0, 4),
             _coin("mismatched", "MIS", 100.0 + 0.5 * 335, 5)]
    state = {"candles": {"bitcoin": {"source": "coinbase", "product": "BTC-USD"},
                         "ethereum": {"source": "coinbase", "product": "ETH-USD"},
                         "solana": {"source": "coinbase", "product": "SOL-USD"},
                         "canton": {"source": "coingecko", "product": None},
                         # Coinbase's MIS is another coin's (refresh_candles cleared the product this run).
                         "mismatched": {"source": "coingecko", "product": None, "mismatch": "MIS-USD"}}}
    asked = []
    clock = {"end": NOW}

    def fetch(product):
        asked.append(product)
        return _cb_answer(_hours(300, end=clock["end"]))

    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        budget = B.HOURLY_BUDGET
        B.HOURLY_BUDGET = 2
        try:
            errors: dict = {}
            out = B.refresh_hourly(coins, state, errors, NOW, fetch)
            # Never asked, the three are equally stale: the larger coins first, two of them this run.
            assert asked == ["BTC-USD", "ETH-USD"], asked
            assert sorted(out) == ["bitcoin", "ethereum"] and errors == {}, (sorted(out), errors)
            # Five minutes on: Solana, the one left, is the stalest; the other two are not due again yet.
            asked.clear()
            out = B.refresh_hourly(coins, state, errors, NOW + 300, fetch)
            assert asked == ["SOL-USD"], asked
            assert sorted(out) == ["bitcoin", "ethereum", "solana"]
            # Half an hour after their last answer, Bitcoin and Ethereum are due again; Solana is not.
            asked.clear()
            B.refresh_hourly(coins, state, errors, NOW + B.HOURLY_EVERY_S, fetch)
            assert asked == ["BTC-USD", "ETH-USD"], asked
            held = json.loads((B.HOURLY_DIR / "bitcoin.json").read_text())
            assert held["product"] == "BTC-USD" and len(held["rows"]) == 300
            # Ten days on, the store holds three weeks of hours and no more, the newest last, every hour once.
            clock["end"] = NOW + 240 * HOUR
            B.refresh_hourly(coins, state, errors, NOW + 240 * HOUR, fetch)
            held = json.loads((B.HOURLY_DIR / "bitcoin.json").read_text())
            assert len(held["rows"]) == B.KEEP_HOURS == 504, len(held["rows"])
            assert held["rows"][-1][0] == clock["end"] - clock["end"] % HOUR
            assert all(b[0] - a[0] == HOUR for a, b in zip(held["rows"], held["rows"][1:]))
        finally:
            B.HOURLY_BUDGET = budget
    assert "CC-USD" not in asked and "MIS-USD" not in asked


def test_a_refusal_waits_a_quarter_hour_and_an_hour_off_the_list_price_is_kept_out():
    import crypto_build as B
    from engine.sources.fetch import DataUnavailable
    price = 100.0 + 0.5 * 299
    coins = [_coin("bitcoin", "BTC", price, 1), _coin("ethereum", "ETH", price * 2, 2)]
    state = {"candles": {"bitcoin": {"source": "coinbase", "product": "BTC-USD"},
                         "ethereum": {"source": "coinbase", "product": "ETH-USD"}}}
    calls = []

    def refuse(product):
        calls.append(product)
        if product == "BTC-USD":
            raise DataUnavailable("429 too many requests")
        return _cb_answer(_hours(300))          # its last close is half the list's price: another coin's market

    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        errors: dict = {}
        out = B.refresh_hourly(coins, state, errors, NOW, refuse)
        assert out == {} and set(errors["coinbase_hourly"]) == {"bitcoin", "ethereum"}, errors
        assert not (B.HOURLY_DIR / "ethereum.json").exists()
        calls.clear()
        B.refresh_hourly(coins, state, {}, NOW + 600, refuse)
        assert calls == [], calls                                  # ten minutes on: neither is asked
        B.refresh_hourly(coins, state, {}, NOW + B.HOURLY_EVERY_S / 2, refuse)
        assert calls == ["BTC-USD"], calls                         # the refusal, a quarter of an hour on
        calls.clear()
        B.refresh_hourly(coins, state, {}, NOW + B.HOURLY_EVERY_S, refuse)
        assert "ETH-USD" in calls                                  # the disagreement, at the usual time


def test_the_newest_answer_wins_a_market_changed_starts_afresh_and_a_stale_store_ships_nothing():
    import crypto_build as B
    first = _hours(300, end=NOW)
    later = _hours(300, end=NOW + 2 * HOUR, start=100.0 + 0.5 * 2)  # the same prices two hours on
    later[-3][4] = later[-3][4] + 0.1                                # the hour then running, finished differently
    answers = {"BTC-USD": [first, later]}
    coin = [_coin("bitcoin", "BTC", later[-1][4], 1)]
    state = {"candles": {"bitcoin": {"source": "coinbase", "product": "BTC-USD"}}}

    def fetch(product):
        return _cb_answer(answers[product].pop(0))

    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        B.refresh_hourly(coin, state, {}, NOW, fetch)
        out = B.refresh_hourly(coin, state, {}, NOW + 2 * HOUR, fetch)
        rows = out["bitcoin"]["rows"]
        assert len(rows) == 302 and rows[-1][0] == (NOW + 2 * HOUR) - (NOW + 2 * HOUR) % HOUR
        # The hour that was running at the first answer holds the later answer's candle.
        assert rows[-3] == later[-3], (rows[-3], later[-3])
        # Coinbase's market for the coin changes (the list's ticker now names another market): asked at once, and
        # the old market's hours are not carried into the new one's.
        state["candles"]["bitcoin"]["product"] = "XBT-USD"
        answers["XBT-USD"] = [_hours(10, end=NOW + 2 * HOUR, start=later[-1][4] - 4.5)]
        out = B.refresh_hourly(coin, state, {}, NOW + 2 * HOUR + 60, fetch)
        assert len(out["bitcoin"]["rows"]) == 10 and out["bitcoin"]["product"] == "XBT-USD"
        # No answer for longer than HOURLY_STALE_S (Coinbase refusing all afternoon): nothing ships.
        later_now = NOW + 2 * HOUR + 60 + B.HOURLY_STALE_S + 1
        answers["XBT-USD"] = []
        from engine.sources.fetch import DataUnavailable

        def down(product):
            raise DataUnavailable("502")
        assert B.refresh_hourly(coin, state, {}, later_now, down) == {}
        # The coin leaves Coinbase for CoinGecko: its hours are not shipped with CoinGecko's closes.
        state["candles"]["bitcoin"] = {"source": "coingecko", "product": None}
        assert B.refresh_hourly(coin, state, {}, NOW + 2 * HOUR + 120, down) == {}


def test_a_coin_away_longer_than_the_answer_reaches_starts_afresh_with_no_hole():
    """The store kept its hours through an absence longer than the answer reaches back (the coin off the list, set
    aside to CoinGecko, or refused that long), so the new answer sat beside hours from before it: away 360 hours with
    an answer of 300, 443 rows with a 61-hour hole, which the chart drew side by side and the 200-hour average reached
    across (the review, 17 December 2026). Such a store starts afresh; an absence the answer covers leaves no hole to
    begin with, and merges. The answer here is 300 hours; Coinbase's own is 350 (the next test), and the rule is the
    answer's own first hour, whatever its length."""
    import crypto_build as B
    coin = [_coin("bitcoin", "BTC", 100.0 + 0.5 * 299, 1)]
    state = {"candles": {"bitcoin": {"source": "coinbase", "product": "BTC-USD"}}}
    clock = {"end": NOW}

    def fetch(product):
        return _cb_answer(_hours(300, end=clock["end"]))

    def ask(hours_on):
        clock["end"] = NOW + hours_on * HOUR
        return B.refresh_hourly(coin, state, {}, clock["end"], fetch)["bitcoin"]["rows"]

    def widest(rows):
        return max(b[0] - a[0] for a, b in zip(rows, rows[1:])) // HOUR
    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        ask(0)
        full = ask(204)                                   # 300 hours, then 204 more: three weeks, every hour once
        assert len(full) == B.KEEP_HOURS and widest(full) == 1, (len(full), widest(full))
        # Away 360 hours, longer than the answer's 300: the new answer alone.
        back = ask(204 + 360)
        assert len(back) == 300 and widest(back) == 1, (len(back), widest(back))
        assert back[0][0] == clock["end"] - clock["end"] % HOUR - 299 * HOUR
        # Away 250 hours, inside the answer's reach: the hours before the absence are kept, and none is missing.
        again = ask(204 + 360 + 250)
        assert len(again) == B.KEEP_HOURS and widest(again) == 1, (len(again), widest(again))


def test_coinbases_whole_answer_of_350_hours_is_kept_and_shipped():
    """Coinbase answers 350 hours to the request that names no range, not 300: the first answers on the box, 17
    December 2026, Bitcoin's, Ethereum's and Solana's, 350 hours each (300, CB_MAX, is its most for a range asked for).
    The store keeps the whole answer and the coin's file ships it, so a first answer holds the week's 168 candles and
    182 of the 199 before them: the 200-hour average spans the week 17 hours later. Then each new hour is added."""
    import crypto_build as B
    coin = [_coin("bitcoin", "BTC", 100.0 + 0.5 * 349, 1)]
    state = {"candles": {"bitcoin": {"source": "coinbase", "product": "BTC-USD"}}}
    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        first = B.refresh_hourly(coin, state, {}, NOW, lambda product: _cb_answer(_hours(350)))["bitcoin"]
        assert len(first["rows"]) == 350, len(first["rows"])
        assert first["rows"][0][0] == NOW - NOW % HOUR - 349 * HOUR
        shipped = B.coin_file({"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}, None, NOW, hourly=first)["hourly"]
        assert len(shipped) == 350 and shipped[0][0] == first["rows"][0][0], len(shipped)
        # An hour on, the next answer (350 again, an hour later) adds its hour to the store: 351.
        later = NOW + B.HOURLY_EVERY_S * 2
        coin[0]["price"] = 100.0 + 0.5 * 350
        nxt = B.refresh_hourly(coin, state, {}, later,
                               lambda product: _cb_answer(_hours(351, end=later)[1:]))["bitcoin"]
        assert len(nxt["rows"]) == 351 and nxt["rows"][0][0] == first["rows"][0][0], len(nxt["rows"])


def test_one_build_ships_a_coinbase_coins_hours_and_none_for_a_coingecko_coin():
    import crypto_build as B
    now = NOW
    days = 400
    t0 = now - now % DAY - days * DAY

    def line(n, start, step):
        rows = []
        for i in range(n + 1):
            c = start + step * i
            o = c - step / 2
            rows.append([t0 + i * DAY, o, max(o, c) + 1, min(o, c) - 1, c, 1e6])
        return rows
    btc_days = line(days, 30000.0, 10.0)
    btc_price = btc_days[-1][4]
    btc_hours = _hours(300, end=now, start=btc_price - 0.5 * 299)

    def fetch_cb(product, start=None, end=None):
        rows = btc_days
        if start is not None:
            rows = [r for r in rows if start <= r[0] <= end]
        else:
            rows = rows[-300:]
        return _cb_answer(rows)

    def fetch_cg(cid):
        return {"prices": [[(t0 + i * DAY) * 1000, 600.0 + i] for i in range(days + 1)],
                "total_volumes": [[(t0 + i * DAY) * 1000, 1e9] for i in range(days + 1)]}

    hourly_asked = []

    def fetch_cbh(product):
        hourly_asked.append(product)
        return _cb_answer(btc_hours)

    def cg(cid, sym, name, price, rank):
        return {"id": cid, "symbol": sym, "name": name, "current_price": price, "market_cap_rank": rank,
                "market_cap": price * 1e6, "total_volume": price * 1e5,
                "image": f"https://coin-images.coingecko.com/coins/images/{rank}/large/{cid}.png?1696501400",
                "last_updated": "2026-12-15T15:00:00.000Z",
                "sparkline_in_7d": {"price": [price * (1 + 0.001 * i) for i in range(168)]}}
    coins = C.parse_markets([cg("bitcoin", "btc", "Bitcoin", btc_price, 1), cg("binancecoin", "bnb", "BNB", 1000.0, 2)])
    side = {"global": {}, "trending": [], "fng": [], "news": []}
    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        B.STATE_PATH.write_text(json.dumps({"products": {"BTC": "BTC-USD"}, "products_at": now}))
        out = Path(d) / "web" / "data" / "crypto.json"
        board = B.build(now=now, list_rows=coins, side=side, fetch_cb=fetch_cb, fetch_cg=fetch_cg, fetch_cbh=fetch_cbh)
        B.write_files(board, out)
        btc = json.loads((out.parent / "crypto" / "bitcoin.json").read_text())
        bnb = json.loads((out.parent / "crypto" / "binancecoin.json").read_text())
        # A run handed its own daily fetch and no hourly one asks Coinbase for no hours (the other tests' builds).
        quiet = B.build(now=now + 60, list_rows=coins, side=side, fetch_cb=fetch_cb, fetch_cg=fetch_cg)
    assert hourly_asked == ["BTC-USD"], hourly_asked
    assert len(btc["hourly"]) == 300 and btc["hourly_at"] == now
    assert btc["hourly"][-1][0] == now - now % HOUR and btc["hourly"][-1][4] == round(btc_hours[-1][4], 2)
    assert all(len(r) == 6 and None not in r[:5] for r in btc["hourly"])
    assert bnb["hourly"] == [] and bnb["hourly_at"] is None
    assert quiet["_files"]["bitcoin"]["hourly"] == [] and "coinbase_hourly" not in board["errors"], board["errors"]


def test_each_hourly_answer_reaches_the_file_in_its_own_run_and_a_stale_store_leaves_it_in_its_own():
    """A coin's file was rewritten only when its days moved or it was an hour old. The hours are asked for twice as
    often as the days, so an answer that came between two daily fetches waited for the next one (the day's candles up
    to 95 minutes old, half the answers never shown), and a store gone stale stayed on the page up to four hours (the
    review, 16 December 2026). The days here never move, so only the hours can have a file written inside the hour."""
    import crypto_build as B
    from engine.sources.fetch import DataUnavailable
    days = 400
    t0 = NOW - NOW % DAY - days * DAY
    btc_days = []
    for i in range(days + 1):
        c = 30000.0 + 10.0 * i
        btc_days.append([t0 + i * DAY, c - 5.0, c + 1.0, c - 6.0, c, 1e6])
    btc_price = btc_days[-1][4]

    def fetch_cb(product, start=None, end=None):
        rows = [r for r in btc_days if start <= r[0] <= end] if start is not None else btc_days[-300:]
        return _cb_answer(rows)

    answers = []                                  # Coinbase's hourly answers, in turn; none left, it refuses

    def fetch_cbh(product):
        if not answers:
            raise DataUnavailable("502")
        return _cb_answer(answers.pop(0))

    coins = C.parse_markets([{
        "id": "bitcoin", "symbol": "btc", "name": "Bitcoin", "current_price": btc_price, "market_cap_rank": 1,
        "market_cap": btc_price * 1e6, "total_volume": btc_price * 1e5,
        "image": "https://coin-images.coingecko.com/coins/images/1/large/bitcoin.png?1696501400",
        "last_updated": "2026-12-15T15:00:00.000Z",
        "sparkline_in_7d": {"price": [btc_price * (1 + 0.001 * i) for i in range(168)]}}])
    side = {"global": {}, "trending": [], "fng": [], "news": []}
    first = _hours(300, end=NOW, start=btc_price - 0.5 * 299)
    again = [r[:] for r in first]
    again[-1][4] += 0.5                           # the hour running, half an hour further on
    again[-1][2] = max(again[-1][2], again[-1][4])
    answers[:] = [first, again]
    with tempfile.TemporaryDirectory() as d, _Dirs(B, Path(d)):
        B.STATE_PATH.write_text(json.dumps({"products": {"BTC": "BTC-USD"}, "products_at": NOW}))
        out = Path(d) / "web" / "data" / "crypto.json"

        def run(at):
            board = B.build(now=at, list_rows=coins, side=side, fetch_cb=fetch_cb, fetch_cg=lambda cid: {},
                            fetch_cbh=fetch_cbh)
            wrote = B.write_files(board, out)["coin_files_written"]
            return wrote, json.loads((out.parent / "crypto" / "bitcoin.json").read_text())

        wrote, f = run(NOW)
        assert wrote == 1 and f["hourly_at"] == NOW and len(f["hourly"]) == 300, (wrote, f["hourly_at"])
        # Half an hour on the hours are asked again and the days are not: the answer is in the file at once.
        wrote, f = run(NOW + B.HOURLY_EVERY_S)
        assert wrote == 1 and f["hourly_at"] == NOW + B.HOURLY_EVERY_S, (wrote, f["hourly_at"] - NOW)
        assert f["hourly"][-1][4] == round(again[-1][4], 2), (f["hourly"][-1], again[-1])
        # Five minutes later nothing came in: the file is left alone, as it was before the hours.
        wrote, _ = run(NOW + B.HOURLY_EVERY_S + 300)
        assert wrote == 0
        # Coinbase refuses from here on. Five minutes short of three hours after the last answer, its hours ship ...
        last = NOW + B.HOURLY_EVERY_S
        wrote, f = run(last + B.HOURLY_STALE_S - 300)
        assert f["hourly_at"] == last and len(f["hourly"]) == 300, (f["hourly_at"] - NOW, len(f["hourly"]))
        # ... and the first run past three hours takes them out of the file (the page draws CoinGecko's line).
        wrote, f = run(last + B.HOURLY_STALE_S + 60)
        assert wrote == 1 and f["hourly"] == [] and f["hourly_at"] is None, (wrote, len(f["hourly"]), f["hourly_at"])


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
