"""Prediction-market intelligence — informed-FLOW detection on Polymarket.

v1 scope, chosen deliberately from the spec:

* **Polymarket only.** The venues aren't symmetric: Polymarket wallets are
  public on-chain, which is what makes flow forensics possible at all;
  Kalshi publishes no trader identity, so its module would be a different,
  thinner product. Build the deep one first.
* **Record from day one.** Order flow cannot be backfilled — every scoring
  idea needs stored tape to validate against. Every build cycle appends the
  live trade feed and a market snapshot to our own DB before any analysis
  runs. A year of tape is the moat; the dashboard is not.
* **"Informed flow", never "insider tracker".** We score PUBLIC trade data
  for statistical anomalies that correlate with informed positioning. A
  flag is a probability, not a verdict, and the UI shows the receipts —
  which signals fired and their values.

Signals implemented now (from the spec's weight table, adapted to what our
own tape can support honestly):

* size tiers ($10K / $100K / $500K+) — the table stakes, weakest alone;
* order-book impact — position vs the market's 24h volume;
* niche market — real size into a thin market;
* fresh wallet — first appearance in OUR recorded tape within 24h of the
  trade. Bloomberg's review found 57% of top flagged wallets were created
  <24h before the trade; until the tape matures this proxy over-fires, and
  the caveat ships with the signal;
* multi-signal compounding — independent signals stacking outrank any one.

And the feature the spec calls the most valuable because everyone else is
weakest at it: **actionability**. Every flag answers "is this still
tradeable?" — entry price vs the market's price now — and is classified
Live / Chasing / Historical.

Free public endpoints, stdlib only:
  * Gamma API  (gamma-api.polymarket.com)  — market discovery + prices
  * Data API   (data-api.polymarket.com)   — the public trade tape
"""

from __future__ import annotations

import json
import sqlite3
import time

from .db import column_exists_or_raise
from .sources.fetch import fetch_text, DataUnavailable

GAMMA = "https://gamma-api.polymarket.com"
DATA_API = "https://data-api.polymarket.com"

FEED_FLOOR_USD = 5_000
TIERS = ((500_000, "$500K+ position", 40),
         (100_000, "$100K+ position", 30),
         (10_000, "$10K+ position", 15),
         (5_000, "$5K+ position", 8))

#: A STABLE KEY PER SIGNAL, because the label is prose and prose moves.
#: These are what `pm_flags.signals` records and what `engine.pmfit` fits
#: on, so renaming a card's wording must never silently split a signal's
#: history in two. The tier keys collapse the four size bands into one
#: name plus the band, for the same reason.
SIG_SIZE = "size"
SIG_IMPACT = "impact"
SIG_NICHE = "niche"
SIG_FRESH = "fresh_wallet"
#: The stack bonus is a MULTIPLIER, not a signal that fires — it is
#: recorded in its own `pm_flags.stack_mult` column and is deliberately
#: absent from SIGNAL_KEYS, which is the list of things a flag can be
#: said to carry and therefore the list `engine.pmfit` fits over.
SIG_STACK = "multi_signal"
SIGNAL_KEYS = (SIG_SIZE, SIG_IMPACT, SIG_NICHE, SIG_FRESH)
IMPACT_MIN = 0.05             # ≥5% of the market's 24h volume
NICHE_VOL = 100_000           # a "thin" market in 24h dollar volume
FRESH_HOURS = 24
SNAP_BUCKET_S = 600           # one market snapshot per 10 minutes
LIVE_CENTS = 0.03             # price within 3c of entry = still tradeable
HISTORICAL_HOURS = 24


# --- fetch ------------------------------------------------------------------
def fetch_markets(limit: int = 100, ttl: int = 120) -> list[dict]:
    url = (f"{GAMMA}/markets?closed=false&active=true"
           f"&order=volume24hr&ascending=false&limit={limit}")
    return json.loads(fetch_text(url, "pm_markets.json", ttl=ttl))


#: DATA API v2 (2026-11-14). Polymarket retired Data API v1 on 2 November
#: 2026: v1's /trades answers "410 Gone" ("Data API v1 has been retired"),
#: found by the money split's census (engine/moneysplit, step QN) twelve
#: days later. Every read here was v1's, and `fetch_text` hands back the
#: last cached copy when a read fails, so the flow feed has been reading
#: the tape as it stood on 2 November. v2 wraps its rows in `data`, spells
#: its fields in snake_case and takes snake_case parameters; `v2_rows`
#: gives the rows v1's names too, so every parser below reads either. Its
#: cache names are new, so a v1 copy is never served as v2's.
DATA_API_V2 = f"{DATA_API}/v2"


def _camel(key: str) -> str:
    head, *rest = str(key).split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


def v2_rows(got) -> list[dict]:
    """A Data API answer as rows, each carrying v1's camelCase names beside
    v2's own (``proxy_wallet`` is also ``proxyWallet``): v2's ``data``
    wrapper, or v1's bare list."""
    if isinstance(got, dict):
        got = got.get("data") if isinstance(got.get("data"), list) else got.get("trades")
    out = []
    for r in got if isinstance(got, list) else []:
        if isinstance(r, dict):
            out.append({**{_camel(k): v for k, v in r.items() if "_" in str(k)}, **r})
    return out


def fetch_trades(limit: int = 500, ttl: int = 60) -> list[dict]:
    url = f"{DATA_API_V2}/trades?limit={limit}&taker_only=true"
    return v2_rows(json.loads(fetch_text(url, "pm_trades_v2.json", ttl=ttl)))


def fetch_big_trades(min_cash: int = 5000, limit: int = 300,
                     ttl: int = 120) -> list[dict]:
    """The tape FILTERED to large cash trades. The general feed is almost
    all retail-sized fills, so a 500-row slice can easily contain zero
    whales — this dedicated pull is how the flow feed never misses them."""
    url = (f"{DATA_API_V2}/trades?limit={limit}&taker_only=true"
           f"&filter_type=CASH&filter_amount={min_cash}")
    return v2_rows(json.loads(fetch_text(url, "pm_big_trades_v2.json", ttl=ttl)))


LEADERBOARD = "https://lb-api.polymarket.com"
# Polymarket's leaderboard supports day / week / month / all-time only —
# there is no year window. All-time is the closest thing to long-term
# skill, so prefer it; fall through until a window answers.
LEADERBOARD_WINDOWS = (("all", "all time"), ("1m", "the past month"),
                       ("1w", "the past week"))


def fetch_leaderboard(window: str = "all", limit: int = 10,
                      ttl: int = 3600) -> list[dict]:
    """Polymarket's own P&L leaderboard (the one behind polymarket.com's
    leaderboard page). Public, keyless. Ranked by realized profit — skill
    by outcome, not by notional size."""
    url = f"{LEADERBOARD}/leaderboard?window={window}&rankType=pnl&limit={limit}"
    return json.loads(fetch_text(url, f"pm_leaderboard_{window}.json", ttl=ttl))


def fetch_wallet_trades(wallet: str, limit: int = 20, ttl: int = 900) -> list[dict]:
    url = f"{DATA_API_V2}/trades?user={wallet}&limit={limit}"
    return v2_rows(json.loads(fetch_text(url, f"pm_wtrades2_{wallet[:16]}.json", ttl=ttl)))


PNL_API = "https://user-pnl-api.polymarket.com"


def fetch_pnl_series(wallet: str, interval: str = "1m", fidelity: str = "1d",
                     ttl: int = 3600) -> list[dict]:
    """A wallet's cumulative P&L curve — the same series Polymarket's own
    profile page charts. Public, keyless."""
    url = (f"{PNL_API}/user-pnl?user_address={wallet}"
           f"&interval={interval}&fidelity={fidelity}")
    return json.loads(fetch_text(url, f"pm_pnl_{wallet[:16]}.json", ttl=ttl))


def parse_pnl_series(raw) -> list[list[float]]:
    """Normalize to ``[[ts, pnl], ...]`` sorted by time; junk rows dropped."""
    out = []
    for r in raw or []:
        try:
            out.append([int(r["t"]), round(float(r["p"]), 2)])
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    return out


# --- pure parsers -----------------------------------------------------------
def _jlist(v):
    """Gamma encodes list fields as JSON strings ('["Yes","No"]')."""
    if isinstance(v, str):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return []
    return v or []


def parse_markets(raw: list[dict]) -> list[dict]:
    """Normalize Gamma market rows to what the board and scorer need."""
    out = []
    for m in raw:
        outcomes = [str(o) for o in _jlist(m.get("outcomes"))]
        prices = []
        for p in _jlist(m.get("outcomePrices")):
            try:
                prices.append(float(p))
            except (TypeError, ValueError):
                prices.append(None)
        yes = None
        if outcomes and prices and len(outcomes) == len(prices):
            for o, p in zip(outcomes, prices):
                if o.lower() == "yes":
                    yes = p
                    break
            if yes is None:
                yes = prices[0]
        try:
            vol24 = float(m.get("volume24hr") or 0)
        except (TypeError, ValueError):
            vol24 = 0.0
        try:
            liq = float(m.get("liquidity") or 0)
        except (TypeError, ValueError):
            liq = 0.0
        slug = m.get("slug") or ""
        if not slug or yes is None:
            continue
        # THE VENUE'S OWN ART. Gamma ships `image` (the market card) and
        # `icon` (the small round one) and we were dropping both. Ethan,
        # 2026-08-19: "We should be following the thumbnails they use on
        # Polly and Kalshi." Polymarket rows can carry theirs; Kalshi
        # publishes no market art at all, which is why our sports rows
        # fall back to the two teams' logos instead.
        #
        # Kept as the URL the venue gave us — never rehosted, never
        # rewritten. A market's picture is the venue's, and an image proxy
        # is a thing to run and a thing to be wrong.
        art = str(m.get("icon") or m.get("image") or "")
        out.append({"slug": slug, "question": m.get("question") or slug,
                    "yes": round(yes, 4), "vol24": round(vol24, 2),
                    "liquidity": round(liq, 2),
                    "image": art if art.startswith("https://") else "",
                    "end_date": (m.get("endDate") or "")[:10]})
    return out


def _epoch(v) -> int:
    """A trade's time as epoch seconds: v1's number (seconds, or
    milliseconds), or an ISO stamp; 0 when it cannot be read."""
    if v in (None, ""):
        return 0
    try:
        n = float(v)
        return int(n / 1000) if n > 1e11 else int(n)
    except (TypeError, ValueError):
        pass
    import datetime as _dt
    try:
        d = _dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return 0
    if d.tzinfo is None:
        d = d.replace(tzinfo=_dt.timezone.utc)
    return int(d.timestamp())


def parse_trades(raw: list[dict]) -> list[dict]:
    """Normalize Data-API tape rows. ``usd`` = shares × price."""
    out = []
    for t in raw:
        try:
            price = float(t.get("price") or 0)
            size = float(t.get("size") or 0)
            ts = _epoch(t.get("timestamp"))
        except (TypeError, ValueError):
            continue
        wallet = t.get("proxyWallet") or ""
        slug = t.get("slug") or ""
        if not wallet or not slug or ts <= 0 or price <= 0 or size <= 0:
            continue
        out.append({
            "venue": "polymarket",
            "tx": t.get("transactionHash") or f"{wallet}-{ts}",
            "ts": ts, "wallet": wallet, "slug": slug,
            "title": t.get("title") or slug,
            "outcome": t.get("outcome") or "",
            "side": (t.get("side") or "").upper(),
            "price": price, "size": size,
            "usd": round(price * size, 2),
            # The tape carries each trader's Polymarket display name — the
            # page shows people, not hex strings.
            "trader": t.get("name") or t.get("pseudonym") or "",
        })
    return out


def parse_leaderboard(raw: list[dict]) -> list[dict]:
    """Normalize leaderboard rows; field names vary, so probe defensively."""
    out = []
    for r in raw or []:
        wallet = r.get("proxyWallet") or r.get("wallet") or r.get("address") or ""
        if not wallet:
            continue
        try:
            pnl = float(r.get("amount") or r.get("pnl") or 0)
        except (TypeError, ValueError):
            pnl = 0.0
        out.append({"wallet": wallet,
                    "name": r.get("name") or r.get("userName")
                            or r.get("pseudonym") or "",
                    "pnl": round(pnl, 2)})
    return out


def build_top_traders(leaders: list[dict],
                      trades_by_wallet: dict[str, list[dict]],
                      pnl_by_wallet: dict[str, list] | None = None,
                      per_trader: int = 5) -> list[dict]:
    """The top-P&L wallets with their most recent trades attached — "what
    are the best traders doing right now", straight from public data.
    ``pnl_by_wallet`` optionally carries each wallet's one-month cumulative
    P&L curve for the row's equity sparkline."""
    out = []
    for rank, ld in enumerate(leaders, start=1):
        recent = sorted(trades_by_wallet.get(ld["wallet"], []),
                        key=lambda t: -t["ts"])[:per_trader]
        out.append({
            "rank": rank, "wallet": ld["wallet"], "name": ld["name"],
            "pnl": ld["pnl"],
            "pnl_series": (pnl_by_wallet or {}).get(ld["wallet"], []),
            "recent": [{"market": t["title"], "slug": t["slug"],
                        "outcome": t["outcome"], "side": t["side"],
                        "usd": t["usd"], "price": t["price"], "ts": t["ts"]}
                       for t in recent],
        })
    return out


# --- storage (record from day one) ------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS pm_trades (
    venue TEXT, tx TEXT, ts INTEGER, wallet TEXT, slug TEXT, title TEXT,
    outcome TEXT, side TEXT, price REAL, size REAL, usd REAL,
    PRIMARY KEY (venue, tx, wallet, outcome, ts)
);
CREATE TABLE IF NOT EXISTS pm_snaps (
    venue TEXT, ts INTEGER, slug TEXT, question TEXT, yes REAL,
    vol24 REAL, liquidity REAL, end_date TEXT,
    PRIMARY KEY (venue, ts, slug)
);
CREATE INDEX IF NOT EXISTS idx_pm_trades_wallet ON pm_trades (wallet, ts);
CREATE TABLE IF NOT EXISTS pm_wallets (
    wallet TEXT PRIMARY KEY, name TEXT
);
-- Every flag the feed ever showed, graded when its market resolves. The
-- report card this builds is the difference between a score that MEANS
-- something and a decorative number.
CREATE TABLE IF NOT EXISTS pm_flags (
    venue TEXT, tx TEXT, ts INTEGER, wallet TEXT, slug TEXT, market TEXT,
    outcome TEXT, side TEXT, price REAL, usd REAL, score INTEGER,
    status TEXT DEFAULT 'open',
    won INTEGER, roi REAL, resolved_ts INTEGER,
    -- WHICH SIGNALS FIRED, comma-separated stable keys, plus the stack
    -- multiplier that was applied. Without these the score is a total
    -- with no parts and no fit can ever attribute it. Added 2026-08-27;
    -- rows written before then carry NULL and `engine.pmfit` skips them
    -- rather than guessing a breakdown backwards from the total.
    signals TEXT, stack_mult REAL,
    PRIMARY KEY (venue, tx, wallet, outcome, ts)
);
"""


#: Columns added to `pm_flags` after it shipped. SQLite has no
#: "ADD COLUMN IF NOT EXISTS", and a live droplet's table predates them.
_PM_FLAG_MIGRATIONS = (("signals", "TEXT"), ("stack_mult", "REAL"))


def ensure_tables(conn) -> None:
    conn.executescript(SCHEMA)
    # The read is a fast path, not a lock — `ensure_tables` runs per
    # request on a threaded server, so on the first pass after a deploy
    # two requests can both read pm_flags without the column and both
    # ALTER it. The loser swallows the duplicate rather than 500ing the
    # page (the same race hit the feed and billing, nightly 2026-10-27);
    # a lock still raises (audit 2026-09-30, F-10).
    have = {c[1] for c in conn.execute("PRAGMA table_info(pm_flags)")}
    for col, decl in _PM_FLAG_MIGRATIONS:
        if col not in have:
            try:
                conn.execute(f"ALTER TABLE pm_flags ADD COLUMN {col} {decl}")
            except sqlite3.OperationalError as exc:
                column_exists_or_raise(exc)
    conn.commit()


def store_trades(conn, trades: list[dict]) -> int:
    ensure_tables(conn)
    n = 0
    for t in trades:
        cur = conn.execute(
            "INSERT OR IGNORE INTO pm_trades (venue, tx, ts, wallet, slug, "
            "title, outcome, side, price, size, usd) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (t["venue"], t["tx"], t["ts"], t["wallet"], t["slug"], t["title"],
             t["outcome"], t["side"], t["price"], t["size"], t["usd"]))
        n += cur.rowcount
        if t.get("trader"):
            conn.execute("INSERT OR REPLACE INTO pm_wallets (wallet, name) "
                         "VALUES (?, ?)", (t["wallet"], t["trader"]))
    conn.commit()
    return n


def wallet_names(conn) -> dict[str, str]:
    """Display names harvested from the tape — people, not hex strings."""
    ensure_tables(conn)
    return {r["wallet"]: r["name"]
            for r in conn.execute("SELECT wallet, name FROM pm_wallets")}


class WalletNames:
    """`wallet_names`, looked up as the build asks: one read of the wallet's
    row each, remembered, instead of every name ever harvested read up
    front for the few dozen wallets a page names (2026-11-09). ``get`` as a
    dict's; a wallet with no name gives the default."""

    def __init__(self, conn):
        ensure_tables(conn)
        self._conn = conn
        self._got: dict = {}

    def get(self, wallet, default=""):
        if wallet not in self._got:
            row = self._conn.execute("SELECT name FROM pm_wallets WHERE wallet=?",
                                     (wallet,)).fetchone()
            self._got[wallet] = row[0] if row else None
        name = self._got[wallet]
        return default if name is None else name


def store_snapshot(conn, markets: list[dict], now: float | None = None) -> int:
    """One snapshot per market per 10-minute bucket — enough history for
    price-at-flag analysis without unbounded growth at a 60s refresh."""
    ensure_tables(conn)
    bucket = int((now if now is not None else time.time()) // SNAP_BUCKET_S) * SNAP_BUCKET_S
    n = 0
    for m in markets:
        cur = conn.execute(
            "INSERT OR IGNORE INTO pm_snaps (venue, ts, slug, question, yes, "
            "vol24, liquidity, end_date) VALUES ('polymarket',?,?,?,?,?,?,?)",
            (bucket, m["slug"], m["question"], m["yes"], m["vol24"],
             m["liquidity"], m["end_date"]))
        n += cur.rowcount
    conn.commit()
    return n


def price_series(conn, slug: str, hours: int = 24,
                 now: float | None = None) -> list[dict]:
    """OUR recorded price tape for one Polymarket market, oldest first.

    Same contract as the Kalshi side: observed 10-minute buckets only, no
    interpolation, no backfill. `yes` is the venue's YES price as a
    probability; the NO side is its complement and is not stored twice.
    """
    ensure_tables(conn)
    since = (now if now is not None else time.time()) - hours * 3600
    rows = conn.execute(
        "SELECT ts, yes, vol24, liquidity FROM pm_snaps "
        "WHERE venue='polymarket' AND slug=? AND ts>=? ORDER BY ts",
        (slug, since)).fetchall()
    return [{"ts": int(r[0]), "prob": r[1], "vol": r[2], "liq": r[3]}
            for r in rows]


def price_series_many(conn, slugs, hours: int = 24,
                      now: float | None = None) -> dict:
    """`price_series` for many markets in one walk of the window (the
    snapshots' key leads with the bucket, so a market's own read walks
    every market's last day). ``{slug: points}``, each list exactly what
    `price_series` returns; a market with no points is absent."""
    ensure_tables(conn)
    since = (now if now is not None else time.time()) - hours * 3600
    want = sorted({s for s in slugs if s})
    out: dict = {}
    for i in range(0, len(want), 500):
        chunk = want[i:i + 500]
        rows = conn.execute(
            "SELECT slug, ts, yes, vol24, liquidity FROM pm_snaps "
            "WHERE venue='polymarket' AND ts>=? AND slug IN (%s) ORDER BY ts"
            % ",".join("?" * len(chunk)), [since, *chunk]).fetchall()
        for r in rows:
            out.setdefault(r[0], []).append({"ts": int(r[1]), "prob": r[2], "vol": r[3],
                                             "liq": r[4]})
    return out


def recent_tape(conn, hours: int = 24, now: float | None = None) -> list[dict]:
    """The last N hours of OUR recorded tape — what the flow feed scores.

    Scoring only the latest API pull (~500 trades) left the feed empty most
    cycles: $10K+ trades are a few per hour, and each pull is a thin slice.
    The recorded tape accumulates them across pulls, which is the point of
    recording in the first place."""
    ensure_tables(conn)
    cutoff = int((now if now is not None else time.time()) - hours * 3600)
    rows = conn.execute(
        "SELECT venue, tx, ts, wallet, slug, title, outcome, side, price, "
        "size, usd FROM pm_trades WHERE ts >= ? ORDER BY ts DESC", (cutoff,))
    return [dict(r) for r in rows]


def feed_wallets(trades: list[dict]) -> list[str]:
    """The wallets the flow feed can score: those with a trade of FEED_FLOOR_USD or more, as `score_trade` passes every
    smaller one by. The build asked `wallet_history` for every wallet on the day's tape to score a few (29 December
    2026: 45 of 5,069 on a tape of 1.2 million trades; the step took 47 and 25 seconds on the box)."""
    return sorted({t["wallet"] for t in trades if t["usd"] >= FEED_FLOOR_USD})


def wallet_history(conn, wallets=None) -> dict[str, dict]:
    """{wallet: {"first_ts": int, "n": int, "usd": float}} from OUR tape.

    ``wallets`` limits it to those wallets — the ones the flow feed is
    about to score. The whole-tape GROUP BY reads every trade ever
    recorded, row by row for its dollars, on every build; on the droplet
    (2026-09-23) pm_build printed its pull at 6.5 s and then nothing for
    five minutes. Per wallet it walks idx_pm_trades_wallet instead."""
    ensure_tables(conn)
    out = {}
    if wallets is None:
        rows = conn.execute(
            "SELECT wallet, MIN(ts) AS first_ts, COUNT(*) AS n, "
            "SUM(usd) AS usd FROM pm_trades GROUP BY wallet")
    else:
        ws = sorted({w for w in wallets if w})
        rows = []
        for i in range(0, len(ws), 500):
            chunk = ws[i:i + 500]
            rows += conn.execute(
                "SELECT wallet, MIN(ts) AS first_ts, COUNT(*) AS n, SUM(usd) AS usd "
                f"FROM pm_trades WHERE wallet IN ({','.join('?' * len(chunk))}) GROUP BY wallet",
                chunk).fetchall()
    for r in rows:
        out[r["wallet"]] = {"first_ts": int(r["first_ts"]), "n": int(r["n"]),
                            "usd": float(r["usd"] or 0)}
    return out


#: THE INDEXES THAT MAKE THE FLOW FEED FAST, built once by hand and never
#: inside a build. Ethan's droplet, 2026-09-23: 3.9 million trades from
#: 144,039 wallets, and `wallet_history` — even scoped to the last day's
#: wallets — took 207 of a 248-second build, because idx_pm_trades_wallet
#: carries no dollars and every trade was a table lookup. With `usd` in the
#: index the query never leaves it; `ts` gives the day's tape its own.
#: Not in `ensure_tables`: building them over millions of rows inside a
#: build with a 180-second kill would be rolled back and retried forever.
#:     sudo -u qellys python3 -c "from engine import predmarket as pm; pm.build_indexes()"
BUILD_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_pm_trades_wallet_usd ON pm_trades (wallet, ts, usd)",
    "CREATE INDEX IF NOT EXISTS idx_pm_trades_ts ON pm_trades (ts)",
)


def build_indexes(conn=None) -> list[str]:
    """Create BUILD_INDEXES (a minute or two on the droplet). Returns what ran."""
    import time as _t
    from .db import connect
    own = conn is None
    conn = conn or connect()
    done = []
    try:
        ensure_tables(conn)
        for sql in BUILD_INDEXES:
            t0 = _t.monotonic()
            conn.execute(sql)
            conn.commit()
            done.append(f"{sql.split(' ON ')[0].split()[-1]} {_t.monotonic() - t0:.1f}s")
            print("  " + done[-1], flush=True)
    finally:
        if own:
            conn.close()
    return done


def wallets_seen(conn) -> int:
    """How many wallets the tape has ever recorded (off the wallet index)."""
    ensure_tables(conn)
    return int(conn.execute("SELECT COUNT(DISTINCT wallet) FROM pm_trades").fetchone()[0])


#: THE TAPE'S TWO TOTALS, KEPT RUNNING (2026-11-09; engine/tapecount). The
#: page says how many trades the tape holds and from how many wallets, and
#: counting them walked every trade ever recorded, twice, on every build:
#: "tape counts" was 76 of pm_build's 122 seconds at 09:16 on 9 November,
#: every ten minutes. Nothing deletes from the tape, so the last count plus
#: what arrived since is the same number.
def tape_counts(conn, now: float | None = None) -> dict:
    """``{"trades", "wallets", "added", "how"}`` for the whole tape: what
    ``COUNT(*)`` and `wallets_seen` give, kept running between builds
    (``how`` is "kept", or "counted" when it counted in full)."""
    from . import tapecount
    ensure_tables(conn)
    got = tapecount.kept(conn, "pm_trades", now=now)
    return {"trades": got["rows"], "wallets": got["distinct"], "added": got["added"],
            "how": got["how"]}


# --- scoring (pure) ---------------------------------------------------------
def score_trade(trade: dict, market: dict | None, history: dict | None,
                now: float | None = None) -> dict | None:
    """Composite 0-100 informed-flow score with receipts, or ``None`` when
    the trade is below the feed floor. Never a verdict — a probability."""
    now = now if now is not None else time.time()
    usd = trade["usd"]
    if usd < FEED_FLOOR_USD:
        return None

    # MEASURED POINTS WHERE THERE ARE ANY. `engine.pmfit` fits each
    # signal's weight against the flags that actually resolved; until it
    # has enough of them every lookup returns None and the assigned
    # numbers below stand, which is what every score before today used.
    def _pts(key: str, assigned: int) -> int:
        try:
            from .pmfit import points_for
            fitted = points_for(key)
        except Exception:                                 # noqa: BLE001
            return assigned            # a fitter must never cost the feed
        return assigned if fitted is None else fitted

    signals: list[dict] = []
    for floor, label, pts in TIERS:
        if usd >= floor:
            # The size tiers share one fitted weight and keep their
            # relative shape: the fit says what "size fired" is worth,
            # the tier table says how much of it a $10K trade earns
            # against a $500K one.
            top = TIERS[0][2]
            scaled = _pts(SIG_SIZE, top) * pts / top
            signals.append({"key": SIG_SIZE, "band": floor, "name": label,
                            "value": f"${usd:,.0f}", "pts": round(scaled)})
            break

    vol24 = float((market or {}).get("vol24") or 0)
    if vol24 > 0:
        impact = usd / vol24
        if impact >= IMPACT_MIN:
            signals.append({"key": SIG_IMPACT, "name": "Order-book impact",
                            "value": f"{impact:.0%} of 24h volume",
                            "pts": _pts(SIG_IMPACT, 20)})
        if vol24 < NICHE_VOL:
            signals.append({"key": SIG_NICHE, "name": "Niche market",
                            "value": f"${vol24:,.0f} 24h volume",
                            "pts": _pts(SIG_NICHE, 15)})

    h = (history or {}).get(trade["wallet"])
    if h and 0 <= trade["ts"] - h["first_ts"] <= FRESH_HOURS * 3600 and h["n"] <= 5:
        signals.append({"key": SIG_FRESH, "name": "Fresh wallet",
                        "value": "first seen <24h before this trade "
                                 "(our tape only — matures as recording accrues)",
                        "pts": _pts(SIG_FRESH, 25)})

    base = sum(s["pts"] for s in signals)
    # Independent signals stacking is worth more than any one alone.
    stack = 1.3 if len(signals) >= 3 else (1.2 if len(signals) == 2 else 1.0)
    score = min(100, round(base * stack))

    # Actionability — the question every alert must answer.
    current = (market or {}).get("yes")
    entry = trade["price"]
    if current is not None and trade["outcome"].lower() == "no":
        current = round(1.0 - current, 4)
    age_h = (now - trade["ts"]) / 3600.0
    if age_h > HISTORICAL_HOURS:
        status = "Historical"
    elif current is None:
        status = "Live"
    else:
        moved = (current - entry) if trade["side"] != "SELL" else (entry - current)
        status = "Live" if moved < LIVE_CENTS else "Chasing"

    return {
        "wallet": trade["wallet"], "market": trade["title"],
        "slug": trade["slug"], "outcome": trade["outcome"],
        "tx": trade.get("tx", ""),
        "side": trade["side"], "usd": usd, "ts": trade["ts"],
        "entry_price": entry,
        "current_price": current,
        "score": score, "signals": signals, "status": status,
        "wallet_trades": (h or {}).get("n", 0),
        # THE BREAKDOWN, so the weights can one day be MEASURED.
        #
        # Every number above — 40/30/15/8 for the size tiers, 20 for
        # impact, 15 for niche, 25 for a fresh wallet, the 1.3 for three
        # signals stacking — is a professional estimate. `flag_report`
        # already grades the composite honestly against the entry price,
        # and could never grade a COMPONENT, because the only thing
        # `pm_flags` recorded was the total. A year of resolutions would
        # still not have said which signal earned it.
        #
        # This module's own first rule is that order flow cannot be
        # backfilled. Neither can this: a flag stored today without its
        # breakdown is a row `engine.pmfit` can never learn from, however
        # long the tape runs. So it is recorded from now on.
        "signal_keys": sorted({s["key"] for s in signals if s.get("key")}),
        "stack_mult": stack,
        "base_score": base,
    }


# --- flag validation: grade ourselves against resolutions -------------------
# A market trading outside this band is effectively decided, and flow in
# it carries no information either way. Measured on the first 131 stored
# flags: 40 of them (31%, $753K) sat at 0.95+, scoring 71-73 on average —
# a buy at 96c has four cents of upside, and a sell at 0.999 is somebody
# closing a position, not entering one. Every one of those would grade as
# "correct" when its market resolved and make the report card look
# brilliant while measuring nothing. The healthy signal was the 0.35-0.65
# band: 62 buys, $863K, the highest average score of any band.
FLAG_MIN_PRICE = 0.05
FLAG_MAX_PRICE = 0.95


def is_actionable_price(price) -> bool:
    """False when the market has already made up its mind."""
    try:
        p = float(price)
    except (TypeError, ValueError):
        return False
    return FLAG_MIN_PRICE <= p <= FLAG_MAX_PRICE


def store_flags(conn, feed: list[dict]) -> int:
    """Persist every flag the feed shows — a flag that isn't recorded can
    never be graded, and an ungraded flag is just decoration.

    Trades in near-settled markets are skipped: see FLAG_MIN_PRICE."""
    ensure_tables(conn)
    n = 0
    for f in feed:
        if not is_actionable_price(f.get("entry_price")):
            continue
        cur = conn.execute(
            "INSERT OR IGNORE INTO pm_flags (venue, tx, ts, wallet, slug, "
            "market, outcome, side, price, usd, score, signals, stack_mult) "
            "VALUES ('polymarket',?,?,?,?,?,?,?,?,?,?,?,?)",
            (f.get("tx", ""), f["ts"], f["wallet"], f["slug"], f["market"],
             f["outcome"], f["side"], f["entry_price"], f["usd"], f["score"],
             ",".join(f.get("signal_keys")
                      or sorted({s["key"] for s in f.get("signals") or []
                                 if s.get("key")})) or None,
             f.get("stack_mult")))
        n += cur.rowcount
    conn.commit()
    return n


def fetch_market_by_slug(slug: str, ttl: int = 21600) -> list[dict]:
    import re as _re
    safe = _re.sub(r"[^A-Za-z0-9_-]+", "_", slug)[:60]
    return json.loads(fetch_text(f"{GAMMA}/markets?slug={slug}",
                                 f"pm_mkt_{safe}.json", ttl=ttl))


def fetch_event_by_slug(slug: str, ttl: int = 21600) -> list[dict]:
    import re as _re
    safe = _re.sub(r"[^A-Za-z0-9_-]+", "_", slug)[:60]
    return json.loads(fetch_text(f"{GAMMA}/events?slug={slug}",
                                 f"pm_evt_{safe}.json", ttl=ttl))


def _market_for_slug(slug: str, fetch=None, fetch_event=None) -> dict | None:
    """The market object behind a tape slug, whichever Gamma dialect it
    speaks.

    Classic markets answer on ``/markets?slug=``. Sports markets — the
    bulk of what actually RESOLVES day to day — return nothing there: the
    tape's slug names a sub-market nested under ``/events?slug=``.
    Measured live: 100 open flagged markets, three days of decided tennis
    and soccer among them, and every one invisible to the plain-markets
    lookup — the report card sat at 0 graded while the answers existed
    one endpoint over."""
    fetch = fetch or fetch_market_by_slug
    fetch_event = fetch_event or fetch_event_by_slug
    try:
        raw = fetch(slug)
    except DataUnavailable:
        return None
    if isinstance(raw, list) and raw:
        return raw[0]
    try:
        evs = fetch_event(slug)
    except DataUnavailable:
        return None
    for ev in evs or []:
        for sub in ev.get("markets") or []:
            if sub.get("slug") == slug:
                return sub
    return None


def market_resolution(market: dict | None) -> str | None:
    """The winning outcome name of a CLOSED market, or ``None``. Resolved
    Polymarket prices pin to ~1/0; anything ambiguous stays unresolved."""
    if not market or not market.get("closed"):
        return None
    outcomes = [str(o) for o in _jlist(market.get("outcomes"))]
    prices = []
    for p in _jlist(market.get("outcomePrices")):
        try:
            prices.append(float(p))
        except (TypeError, ValueError):
            return None
    if len(outcomes) != len(prices) or not outcomes:
        return None
    for o, p in zip(outcomes, prices):
        if p >= 0.95:
            return o
    return None


def resolve_flags(conn, max_slugs: int = 25, fetch=None,
                  fetch_event=None) -> int:
    """Settle open flags whose markets have resolved. A BUY of the winning
    outcome at price p returns 1/p per dollar; a SELL is a bet on the other
    side at (1-p). Bounded slug fetches per run; results cache anyway."""
    ensure_tables(conn)
    # RANDOM, not oldest-first. Oldest-first starved the loop: the oldest
    # open flags are exactly the long-horizon markets ("…by end of 2026")
    # that won't resolve for months, and they held every slot forever
    # while last night's sports markets — the ones that DO resolve — were
    # never checked. A random rotation reaches every open slug within a
    # few cycles, and the per-slug fetch cache keeps the cost identical.
    slugs = [r["slug"] for r in conn.execute(
        "SELECT DISTINCT slug FROM pm_flags WHERE status='open' "
        "ORDER BY RANDOM() LIMIT ?", (max_slugs,))]
    settled = 0
    now = int(time.time())
    for slug in slugs:
        winner = market_resolution(
            _market_for_slug(slug, fetch=fetch, fetch_event=fetch_event))
        if winner is None:
            continue
        for f in conn.execute("SELECT rowid, * FROM pm_flags WHERE slug=? "
                              "AND status='open'", (slug,)).fetchall():
            if f["side"] == "SELL":
                won = f["outcome"] != winner
                stake_price = max(1e-6, 1.0 - f["price"])
            else:
                won = f["outcome"] == winner
                stake_price = max(1e-6, f["price"])
            roi = (1.0 / stake_price - 1.0) if won else -1.0
            conn.execute(
                "UPDATE pm_flags SET status='settled', won=?, roi=?, "
                "resolved_ts=? WHERE rowid=?",
                (1 if won else 0, round(roi, 4), now, f["rowid"]))
            settled += 1
    conn.commit()
    return settled


def flag_report(conn, min_wallet_flags: int = 3) -> dict:
    """The honest report card: hit rate vs the entry prices' implied rate,
    flat-stake ROI, a calibration z-score (above 0 = flagged flow beat its
    price; chance says ~0), split by score band — plus the wallets whose
    graded record looks least like luck."""
    import math
    ensure_tables(conn)
    rows = conn.execute("SELECT * FROM pm_flags WHERE status='settled'").fetchall()
    if not rows:
        return {"graded": 0}

    def implied(f) -> float:
        p = f["price"] if f["side"] != "SELL" else 1.0 - f["price"]
        return min(0.999, max(0.001, p))

    def agg(sub):
        n = len(sub)
        wins = sum(f["won"] for f in sub)
        exp = sum(implied(f) for f in sub)
        var = sum(implied(f) * (1 - implied(f)) for f in sub)
        return {"n": n, "wins": wins,
                "hit_rate": round(wins / n, 4),
                "avg_implied": round(exp / n, 4),
                "roi": round(sum(f["roi"] for f in sub) / n, 4),
                "z": round((wins - exp) / math.sqrt(var), 2) if var > 0 else 0.0}

    report = {"graded": len(rows), **agg(rows), "by_score": [], "wallets": []}
    for label, lo, hi in (("70+", 70, 101), ("40–69", 40, 70), ("<40", 0, 40)):
        sub = [f for f in rows if lo <= f["score"] < hi]
        if sub:
            report["by_score"].append({"band": label, **agg(sub)})
    by_wallet: dict[str, list] = {}
    for f in rows:
        by_wallet.setdefault(f["wallet"], []).append(f)
    skilled = [{"wallet": w, **agg(fs)} for w, fs in by_wallet.items()
               if len(fs) >= min_wallet_flags]
    skilled.sort(key=lambda s: -s["z"])
    report["wallets"] = skilled[:5]
    # The receipts: the most recently graded flags, newest first, so the
    # Record page can show WHAT resolved, not just the aggregates.
    latest = sorted(rows, key=lambda f: f["resolved_ts"] or 0, reverse=True)
    report["recent"] = [{
        "market": f["market"], "slug": f["slug"],
        "side": f["side"], "outcome": f["outcome"],
        "price": f["price"], "score": f["score"], "wallet": f["wallet"],
        "won": bool(f["won"]), "roi": f["roi"],
        "resolved": (time.strftime("%Y-%m-%d", time.localtime(f["resolved_ts"]))
                     if f["resolved_ts"] else ""),
    } for f in latest[:12]]
    report["open"] = conn.execute(
        "SELECT COUNT(*) FROM pm_flags WHERE status='open'").fetchone()[0]
    return report


def build_flow_feed(trades: list[dict], markets: list[dict],
                    history: dict, now: float | None = None,
                    limit: int = 40) -> list[dict]:
    by_slug = {m["slug"]: m for m in markets}
    feed = []
    for t in trades:
        scored = score_trade(t, by_slug.get(t["slug"]), history, now=now)
        if scored:
            feed.append(scored)
    feed.sort(key=lambda f: (-f["score"], -f["usd"]))
    return feed[:limit]
