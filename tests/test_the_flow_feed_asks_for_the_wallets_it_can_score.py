"""The prediction-market build reads the history of the wallets its feed can score (pm_build, engine/predmarket).

The feed scores trades of $5,000 or more, a few dozen wallets a day, and the build read the whole recorded history of
every wallet on the day's tape first: 47 and 25 seconds a run on the box's one processor in the two health files of 28
December. These hold:

  * the build asks for the wallets with a trade at the feed's floor or above, a trade of exactly the floor included,
    and ships the same page as when it asked for everybody: the scores, the fresh wallets, each one's count of trades;
  * when the leaderboard cannot be reached the page still ranks every wallet of the day, small traders too.
"""

import contextlib
import io
import json
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pm_build                                             # noqa: E402
from engine import predmarket as pm                         # noqa: E402
from engine.db import connect                               # noqa: E402
from engine.sources.fetch import DataUnavailable            # noqa: E402

NOW = int(time.time())
MARKETS = [{"slug": f"m{i}", "question": f"Market {i}?", "outcomes": '["Yes", "No"]', "outcomePrices":
            f'["{0.2 + i / 10:.1f}", "{0.8 - i / 10:.1f}"]', "volume24hr": 10 ** (4 + i % 4), "liquidity": 500,
            "endDate": "2027-12-01"} for i in range(6)]


def _trades(seed=7):
    """A month of made-up trades: many small wallets, some that never traded today, a few large ones, one with a
    trade of exactly the floor, one who bought most in small pieces."""
    rng, out = random.Random(seed), []

    def add(wallet, usd, hours_ago):
        i = len(out)
        out.append({"venue": "polymarket", "tx": f"0x{i}", "ts": NOW - int(hours_ago * 3600) - i % 50, "wallet": wallet,
                    "slug": f"m{rng.randrange(6)}", "title": "A market", "outcome": rng.choice(["Yes", "No"]),
                    "side": rng.choice(["BUY", "SELL"]), "price": 0.5, "size": usd * 2, "usd": float(usd)})
    for i in range(400):
        for _ in range(rng.randrange(1, 7)):
            add(f"small{i}", rng.randrange(5, 4_900), rng.choice([2, 10, 20, 200, 600]))
    for i in range(12):
        for _ in range(rng.randrange(0, 9)):
            add(f"big{i}", rng.randrange(20, 4_000), rng.choice([30, 90, 400]))
        add(f"big{i}", rng.choice([6_000, 25_000, 130_000, 700_000]), rng.choice([1, 5, 15]))
    add("exactly", pm.FEED_FLOOR_USD, 3)
    add("just under", pm.FEED_FLOOR_USD - 0.01, 3)
    add("yesterday's whale", 900_000, 40)
    for _ in range(300):
        add("many pieces", 4_999, 6)
    return out


def _build(everyone=False, leaderboard=None):
    """One whole build offline: the page it kept, and the wallets it asked the tape about, one list a question."""
    tree = Path(tempfile.mkdtemp())
    (tree / "web" / "data").mkdir(parents=True)
    conn = connect(str(tree / "h.db"))
    pm.store_trades(conn, _trades())
    conn.close()
    asked: list = []
    real = {(m, k): getattr(m, k) for m, k in (
        (pm_build, "build_kalshi"), (pm_build, "connect"), (pm, "fetch_markets"), (pm, "fetch_trades"),
        (pm, "fetch_big_trades"), (pm, "fetch_leaderboard"), (pm, "fetch_wallet_trades"), (pm, "fetch_pnl_series"),
        (pm, "resolve_flags"), (pm, "wallet_history"))}

    def history(c, wallets=None):
        asked.append(sorted(set(wallets)))
        if everyone:
            wallets = [r[0] for r in c.execute("SELECT DISTINCT wallet FROM pm_trades")]
        return real[(pm, "wallet_history")](c, wallets=wallets)

    def unreachable(*_a, **_k):
        raise DataUnavailable("not here")
    argv, clock = sys.argv, time.time
    try:
        for (m, k), v in {(pm_build, "build_kalshi"): lambda *a, **k: None,
                          (pm_build, "connect"): lambda: connect(str(tree / "h.db")),
                          (pm, "fetch_markets"): lambda *a, **k: MARKETS, (pm, "fetch_trades"): lambda *a, **k: [],
                          (pm, "fetch_big_trades"): lambda *a, **k: [],
                          (pm, "fetch_leaderboard"): leaderboard or unreachable,
                          (pm, "fetch_wallet_trades"): unreachable, (pm, "fetch_pnl_series"): unreachable,
                          (pm, "resolve_flags"): lambda *a, **k: 0, (pm, "wallet_history"): history}.items():
            setattr(m, k, v)
        sys.argv = ["pm_build.py", "--out", str(tree / "web" / "data" / "predmarkets.json")]
        time.time = lambda: NOW + 1.0
        with contextlib.redirect_stdout(io.StringIO()):
            pm_build.main()
    finally:
        sys.argv, time.time = argv, clock
        for (m, k), v in real.items():
            setattr(m, k, v)
    page = json.loads((tree / "data" / "built" / "predmarkets.json").read_text())
    page.pop("generated_at", None)
    return page, asked


LEADERS = [{"rank": str(i + 1), "proxyWallet": f"big{i}", "userName": f"Big {i}", "pnl": 1000 - i, "vol": 5}
           for i in range(3)]


def test_the_build_asks_for_the_wallets_the_feed_can_score():
    page, asked = _build(leaderboard=lambda *a, **k: LEADERS)
    assert len(asked) == 1, f"asked {len(asked)} times"
    want = sorted({t["wallet"] for t in _trades() if t["usd"] >= 5_000 and t["ts"] >= NOW - 24 * 3600})
    assert asked[0] == want and len(want) == 13 and "exactly" in want, (len(asked[0]), len(want))
    # The page is the one asking for everybody makes.
    full, _asked = _build(everyone=True, leaderboard=lambda *a, **k: LEADERS)
    assert page == full
    flow = {f["wallet"]: f for f in page["flow"]}
    assert set(flow) == set(want) and "just under" not in flow
    trades = _trades()
    assert all(f["wallet_trades"] == sum(t["wallet"] == w for t in trades) for w, f in flow.items())
    assert {s["name"] for f in page["flow"] for s in f["signals"]} >= {"Fresh wallet", "Order-book impact"}
    assert [t["wallet"] for t in page["top_traders"]] == ["big0", "big1", "big2"]


def test_an_unreachable_leaderboard_still_ranks_every_wallet_of_the_day():
    page, _asked = _build()
    full, _asked = _build(everyone=True)
    trades = _trades()
    today = {t["wallet"] for t in trades if t["ts"] >= NOW - 24 * 3600}
    usd = {w: sum(t["usd"] for t in trades if t["wallet"] == w) for w in today}
    want = sorted(usd, key=lambda w: -usd[w])[:10]
    assert [t["wallet"] for t in page["top_traders"]] == want and "many pieces" in want[:4], want
    assert "yesterday's whale" not in want and "leaderboard unreachable" in page["traders_note"]
    assert page["flow"] == full["flow"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
