"""The crypto page's chart indicators, its direction read, and the read's own record.

The owner, 15 December 2026: "indicators and shit on the charts automatically there, so users can go look and have
a general idea of where a coin might be heading and what direction". Three things are built here, all from a coin's
daily candles and nothing else:

  INDICATORS — the textbook ones, at their textbook settings (moving averages 20/50/200, RSI 14, MACD 12/26/9,
    Bollinger 20 x 2, ATR 14). web/js/crypto.js draws the same series from the same candles; the two are held to
    agreeing by tests/test_the_crypto_page_reads_the_charts_honestly.py, so a line on the chart and a sentence in the
    read can never disagree about where a coin stands.

  THE READ — six of those indicators, each voting up or down on the last daily close: price over its 200-day
    average, the 50-day over the 200-day, price over its 20-day, the MACD histogram, RSI over 50, and the month's
    return. It says how many agree and which way, and it says WHY in plain words. Nothing in it was fitted to the
    history it is measured on: the settings are the ones every charting site uses.

  THE READ'S RECORD — the same read taken on every past week of every coin's history, using only the candles up to
    that day, and checked against where the price was seven days later. It is compared with the best you could do
    without any read: always guessing whichever way the market went most often over the same weeks. Coins move
    together, so the uncertainty is worked out over weeks, not over coin-weeks, and the coins are today's top coins,
    which flatters "up" calls; the comparison absorbs most of that, and the page says so.

A 7-day range comes with the read: the band one standard deviation of the coin's own last 30 days of daily moves
would put around the price in a week, and the record measures how often it held. Standard library only; every
function here is pure.
"""

from __future__ import annotations

import math

#: The read's horizon in days, and how far apart the record's samples sit (one a week, so no two overlap).
HORIZON = 7
STEP = 7
#: Days of daily moves the 7-day range is measured over.
VOL_DAYS = 30
#: A read needs this many daily candles: the 200-day average plus a day to compare against.
FULL_HISTORY = 201
#: A read on less history than this is not taken at all.
MIN_HISTORY = 60

#: Coins that are built to sit at a dollar. Measured too (`is_pegged`), so a new one is caught by its behaviour.
STABLE_SYMBOLS = frozenset({
    "USDT", "USDC", "DAI", "USDE", "FDUSD", "TUSD", "USDD", "PYUSD", "USDS", "USD1", "RLUSD", "FRAX", "GUSD",
    "USDP", "LUSD", "USD0", "SUSDE", "BUIDL", "USDY", "USDTB", "USDX", "EURC", "EURS", "USDG", "USDF", "SUSDS",
    "BSC-USD", "USDB", "CRVUSD", "GHO", "DOLA", "MIM", "USTC", "USDL", "USDA", "AUSD", "USDO", "EUSD", "SRUSD",
})


# --- indicators: each returns a list as long as its input, None until it has enough history -----------------------
def sma(xs: list, n: int) -> list:
    """Simple moving average of the last `n` values."""
    out = [None] * len(xs)
    total = 0.0
    for i, x in enumerate(xs):
        total += x
        if i >= n:
            total -= xs[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def ema(xs: list, n: int, start: int = 0) -> list:
    """Exponential moving average, k = 2/(n+1), seeded with the simple average of its first `n` values.

    `start` skips leading values that are not there yet (the MACD line's first 25 days)."""
    out = [None] * len(xs)
    if len(xs) - start < n:
        return out
    k = 2.0 / (n + 1)
    seed = 0.0
    for x in xs[start:start + n]:
        seed += x
    e = seed / n
    out[start + n - 1] = e
    for i in range(start + n, len(xs)):
        e = (xs[i] - e) * k + e
        out[i] = e
    return out


def rsi(xs: list, n: int = 14) -> list:
    """Wilder's relative strength index: the average gain over the average gain plus loss, as 0-100."""
    out = [None] * len(xs)
    if len(xs) <= n:
        return out
    gain = loss = 0.0
    for i in range(1, n + 1):
        d = xs[i] - xs[i - 1]
        if d > 0:
            gain += d
        else:
            loss -= d
    gain /= n
    loss /= n
    out[n] = _rsi_of(gain, loss)
    for i in range(n + 1, len(xs)):
        d = xs[i] - xs[i - 1]
        gain = (gain * (n - 1) + (d if d > 0 else 0.0)) / n
        loss = (loss * (n - 1) + (-d if d < 0 else 0.0)) / n
        out[i] = _rsi_of(gain, loss)
    return out


def _rsi_of(gain: float, loss: float) -> float:
    if loss == 0:
        return 100.0 if gain > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + gain / loss)


def macd(xs: list, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """(MACD line, signal line, histogram): the 12-day EMA less the 26-day, its own 9-day EMA, and the gap."""
    ef, es = ema(xs, fast), ema(xs, slow)
    line = [None if a is None or b is None else a - b for a, b in zip(ef, es)]
    first = next((i for i, v in enumerate(line) if v is not None), len(line))
    sig = ema([0.0 if v is None else v for v in line], signal, start=first)
    hist = [None if a is None or b is None else a - b for a, b in zip(line, sig)]
    return line, sig, hist


def bollinger(xs: list, n: int = 20, k: float = 2.0) -> tuple:
    """(middle, upper, lower): the 20-day average and two standard deviations (of those 20 days) either side."""
    mid = sma(xs, n)
    up = [None] * len(xs)
    lo = [None] * len(xs)
    for i in range(n - 1, len(xs)):
        m = mid[i]
        var = 0.0
        for x in xs[i - n + 1:i + 1]:
            var += (x - m) * (x - m)
        sd = math.sqrt(var / n)
        up[i] = m + k * sd
        lo[i] = m - k * sd
    return mid, up, lo


def atr(highs: list, lows: list, closes: list, n: int = 14) -> list:
    """Wilder's average true range: the typical day's full swing, gaps from the last close included."""
    out = [None] * len(closes)
    if len(closes) <= n or any(v is None for v in highs) or any(v is None for v in lows):
        return out
    trs = [None]
    for i in range(1, len(closes)):
        h, lo, pc = highs[i], lows[i], closes[i - 1]
        trs.append(max(h - lo, abs(h - pc), abs(lo - pc)))
    a = 0.0
    for t in trs[1:n + 1]:
        a += t
    a /= n
    out[n] = a
    for i in range(n + 1, len(closes)):
        a = (a * (n - 1) + trs[i]) / n
        out[i] = a
    return out


def daily_vol(closes: list, i: int, days: int = VOL_DAYS):
    """Standard deviation of the last `days` daily log moves up to day `i`, or None without the history."""
    if i < days or any(c is None or c <= 0 for c in closes[i - days:i + 1]):
        return None
    moves = [math.log(closes[j] / closes[j - 1]) for j in range(i - days + 1, i + 1)]
    mean = sum(moves) / len(moves)
    return math.sqrt(sum((m - mean) ** 2 for m in moves) / (len(moves) - 1))


# --- the read ------------------------------------------------------------------------------------------------------
class Series:
    """Every indicator the read uses, worked out once over a coin's whole history."""

    def __init__(self, rows: list):
        self.t = [r[0] for r in rows]
        self.close = [float(r[4]) for r in rows]
        self.high = [r[2] for r in rows]
        self.low = [r[3] for r in rows]
        c = self.close
        self.sma20, self.sma50, self.sma200 = sma(c, 20), sma(c, 50), sma(c, 200)
        self.rsi14 = rsi(c, 14)
        self.macd, self.signal, self.hist = macd(c)
        self.has_ohlc = all(v is not None for v in self.high) and all(v is not None for v in self.low)
        # How many days in a row each state has held, today included (1 = it changed today).
        self.run_200 = _runs([None if m is None else x > m for x, m in zip(c, self.sma200)])
        self.run_cross = _runs([None if a is None or b is None else a > b for a, b in zip(self.sma50, self.sma200)])
        self.run_macd = _runs([None if h is None else h > 0 for h in self.hist])

    def __len__(self):
        return len(self.close)


def _runs(flags: list) -> list:
    """For each day, how many days in a row `flags` has held that day's value (None where it has none)."""
    out = [None] * len(flags)
    for i, f in enumerate(flags):
        if f is None:
            continue
        out[i] = out[i - 1] + 1 if i and flags[i - 1] == f and out[i - 1] is not None else 1
    return out


def _days(n: int) -> str:
    return f"{n} day{'s' if n != 1 else ''}"


def _since(run: int, what: str, then: int = 30) -> str:
    """"crossed above X today", "crossed above X 4 days ago", or "has been above X for 45 days"."""
    if run == 1:
        return f"crossed {what} today"
    if run <= then:
        return f"crossed {what} {_days(run - 1)} ago"
    return f"has been {what} for {_days(run)}"


def votes_at(s: Series, i: int) -> list:
    """The read's six votes on day `i`: (key, +1/-1, plain words). A vote without the history to cast it is left out."""
    c = s.close[i]
    out = []
    if s.sma200[i] is not None:
        up = c > s.sma200[i]
        out.append(("price_200", 1 if up else -1,
                    f"{'Above' if up else 'Below'} its 200-day average ({_money(s.sma200[i])}) for "
                    f"{_days(s.run_200[i])} — the long-term trend is {'up' if up else 'down'}"))
    if s.sma200[i] is not None and s.sma50[i] is not None:
        up = s.sma50[i] > s.sma200[i]
        out.append(("cross", 1 if up else -1,
                    f"The 50-day average {_since(s.run_cross[i], 'above the 200-day' if up else 'below the 200-day', 60)}"
                    f" ({'a golden cross' if up else 'a death cross'})"))
    if s.sma20[i] is not None:
        up = c > s.sma20[i]
        out.append(("price_20", 1 if up else -1,
                    f"{'Above' if up else 'Below'} its 20-day average ({_money(s.sma20[i])}) — the last few weeks "
                    f"are {'up' if up else 'down'}"))
    if s.hist[i] is not None:
        up = s.hist[i] > 0
        out.append(("macd", 1 if up else -1,
                    f"MACD {_since(s.run_macd[i], 'above its signal line' if up else 'below its signal line', 10)} — "
                    f"momentum is {'building' if up else 'fading'}"))
    if s.rsi14[i] is not None:
        r = s.rsi14[i]
        up = r > 50
        note = (" — overbought: pullbacks are common from here" if r >= 70 else
                " — oversold: bounces are common from here" if r <= 30 else "")
        out.append(("rsi", 1 if up else -1, f"RSI {r:.0f} ({'over' if up else 'under'} 50){note}"))
    if i >= 30 and s.close[i - 30] > 0:
        m = c / s.close[i - 30] - 1
        out.append(("month", 1 if m > 0 else -1, f"{'Up' if m > 0 else 'Down'} {abs(m) * 100:.1f}% over 30 days"))
    return out


def score_at(s: Series, i: int) -> tuple:
    """The six votes as numbers only — (ups less downs, how many voted) — for the outlook model, which reads every
    day of every coin's history and has no use for the words `votes_at` writes."""
    c = s.close[i]
    n = net = 0
    if s.sma200[i] is not None:
        n += 1
        net += 1 if c > s.sma200[i] else -1
        if s.sma50[i] is not None:
            n += 1
            net += 1 if s.sma50[i] > s.sma200[i] else -1
    if s.sma20[i] is not None:
        n += 1
        net += 1 if c > s.sma20[i] else -1
    if s.hist[i] is not None:
        n += 1
        net += 1 if s.hist[i] > 0 else -1
    if s.rsi14[i] is not None:
        n += 1
        net += 1 if s.rsi14[i] > 50 else -1
    if i >= 30 and s.close[i - 30] > 0:
        n += 1
        net += 1 if c > s.close[i - 30] else -1
    return net, n


def lean_of(votes: list) -> dict:
    """The votes as a lean: which way, how many agree, and a label."""
    n = len(votes)
    ups = sum(1 for v in votes if v[1] > 0)
    downs = n - ups
    score = (ups - downs) / n if n else 0.0
    agree = max(ups, downs)
    if not n or ups == downs:
        lean, label = "mixed", "Mixed"
    elif abs(score) >= 2 / 3 - 1e-9:
        lean = "up" if ups > downs else "down"
        label = "Trending up" if lean == "up" else "Trending down"
    else:
        lean = "up" if ups > downs else "down"
        label = "Leaning up" if lean == "up" else "Leaning down"
    return {"lean": lean, "label": label, "score": round(score, 4), "agree": agree, "of": n,
            "strong": bool(n) and abs(score) >= 2 / 3 - 1e-9}


def band_at(s: Series, i: int, days: int = HORIZON):
    """The 7-day range one standard deviation of the last 30 days' moves puts around day `i`'s close, or None."""
    sd = daily_vol(s.close, i)
    if sd is None:
        return None
    w = sd * math.sqrt(days)
    c = s.close[i]
    return (c * math.exp(-w), c * math.exp(w))


def levels_at(s: Series, i: int) -> dict:
    """The highs and lows of the last 30 and 90 days: where the price last turned."""
    out = {}
    for days in (30, 90):
        lo_i = max(0, i - days + 1)
        highs = s.high[lo_i:i + 1] if s.has_ohlc else s.close[lo_i:i + 1]
        lows = s.low[lo_i:i + 1] if s.has_ohlc else s.close[lo_i:i + 1]
        if i + 1 - lo_i >= min(days, 20):
            out[f"high_{days}"] = max(highs)
            out[f"low_{days}"] = min(lows)
    return out


def read(rows: list, kind: str = "coin") -> dict | None:
    """The read on a coin's last daily close, or None when there is no read to give (a pegged coin, a wrapped one,
    or too little history: a read on three weeks of candles would be a guess dressed as a read)."""
    if kind != "coin" or len(rows) < MIN_HISTORY:
        return None
    s = Series(rows)
    i = len(s) - 1
    votes = votes_at(s, i)
    if len(votes) < 4:
        return None
    out = lean_of(votes)
    out["reasons"] = [{"key": k, "up": v > 0, "text": t} for k, v, t in votes]
    band = band_at(s, i)
    if band:
        out["band7"] = [_round_price(band[0]), _round_price(band[1])]
    out["levels"] = {k: _round_price(v) for k, v in levels_at(s, i).items()}
    out["as_of"] = s.t[i]
    out["short_history"] = len(s) < FULL_HISTORY
    # The screener's facts (the page's Signals tab): where RSI sits, and how long ago the price and the 50-day last
    # crossed the 200-day, so "a fresh golden cross" is a lookup and not a second read.
    out["rsi"] = None if s.rsi14[i] is None else round(s.rsi14[i], 1)
    if s.sma200[i] is not None:
        out["above_200"] = s.close[i] > s.sma200[i]
        out["days_200"] = s.run_200[i]
        if s.sma50[i] is not None:
            out["golden"] = s.sma50[i] > s.sma200[i]
            out["days_cross"] = s.run_cross[i]
    r = s.rsi14[i]
    if r is not None and (r >= 70 or r <= 30):
        out["caution"] = ("RSI is overbought" if r >= 70 else "RSI is oversold") + \
            " — a stretched move often pauses whichever way the trend points"
    return out


# --- the read's record ---------------------------------------------------------------------------------------------
def samples(rows: list, horizon: int = HORIZON, step: int = STEP) -> list:
    """Every weekly read on one coin's history that has the week after it: (day, lean, strong, move, in_band).

    The days are pinned to the calendar (Unix days divisible by `step`), so every coin is sampled on the same days
    and a week is one week across the whole market."""
    if len(rows) < MIN_HISTORY + horizon:
        return []
    s = Series(rows)
    out = []
    for i in range(MIN_HISTORY - 1, len(s) - horizon):
        day = int(s.t[i] // 86400)
        if day % step:
            continue
        if s.t[i + horizon] - s.t[i] != horizon * 86400:
            continue                                  # a gap in the candles: no clean week to judge it on
        votes = votes_at(s, i)
        if len(votes) < 4:
            continue
        ln = lean_of(votes)
        move = s.close[i + horizon] / s.close[i] - 1
        band = band_at(s, i, horizon)
        inside = None if band is None else band[0] <= s.close[i + horizon] <= band[1]
        out.append((day, ln["lean"], ln["strong"], move, inside))
    return out


def record(by_coin: dict, horizon: int = HORIZON) -> dict:
    """The read's record over every coin's weekly samples (`samples`).

    A call is right when the price moved its way over the next `horizon` days. The yardstick is the best fixed
    guess on the same weeks — "up" every time, or "down" every time, whichever the weeks favoured — so a read that
    only rode a rising market scores nothing over it. The margin is two standard errors of the weekly difference,
    computed across weeks because coins move together."""
    weeks: dict = {}
    total = right = strong_n = strong_right = ups_all = 0
    band_n = band_in = 0
    after_up: list = []
    after_down: list = []
    for rows in by_coin.values():
        for day, lean, strong, move, inside in rows:
            if inside is not None:
                band_n += 1
                band_in += bool(inside)
            if lean == "mixed" or move == 0:
                continue
            ok = (move > 0) == (lean == "up")
            total += 1
            right += ok
            ups_all += move > 0
            if strong:
                strong_n += 1
                strong_right += ok
            (after_up if lean == "up" else after_down).append(move)
            w = weeks.setdefault(day, [0, 0, 0])
            w[0] += 1
            w[1] += ok
            w[2] += move > 0
    if not total:
        return {"calls": 0}
    base_up = ups_all / total
    base = max(base_up, 1 - base_up)
    # Per week: the read's hit rate less the best fixed guess's on the WHOLE history (the yardstick is one guess,
    # chosen once), so a week the market went the read's way does not count twice.
    guess_up = base_up >= 0.5
    diffs = []
    for n, ok, ups in weeks.values():
        fixed = (ups if guess_up else n - ups) / n
        diffs.append(ok / n - fixed)
    mean = sum(diffs) / len(diffs)
    se = (math.sqrt(sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1) / len(diffs))
          if len(diffs) > 1 else None)
    out = {
        "calls": total, "right": right, "hit_rate": round(right / total, 4),
        "fixed_guess": "up" if guess_up else "down", "fixed_rate": round(base, 4),
        "over_fixed": round(right / total - base, 4),
        "weeks": len(weeks), "coins": sum(1 for v in by_coin.values() if v),
        "weekly_margin": None if se is None else round(2 * se, 4),
        "weekly_over_fixed": round(mean, 4),
        "strong_calls": strong_n, "strong_right": strong_right,
        "strong_rate": round(strong_right / strong_n, 4) if strong_n else None,
        "avg_move_after_up": round(sum(after_up) / len(after_up), 4) if after_up else None,
        "avg_move_after_down": round(sum(after_down) / len(after_down), 4) if after_down else None,
        "up_calls": len(after_up), "down_calls": len(after_down),
        "band_samples": band_n, "band_held": round(band_in / band_n, 4) if band_n else None,
        "horizon_days": horizon,
        "first_day": min(weeks) * 86400 if weeks else None, "last_day": max(weeks) * 86400 if weeks else None,
    }
    if se is None:
        out["verdict"] = "too_few_weeks"
    elif mean - 2 * se > 0:
        out["verdict"] = "beats_fixed_guess"
    elif mean + 2 * se < 0:
        out["verdict"] = "trails_fixed_guess"
    else:
        out["verdict"] = "within_noise"
    return out


# --- coin kinds ----------------------------------------------------------------------------------------------------
def is_pegged(rows: list, price=None) -> bool:
    """A coin that sits at a dollar: within 3 cents now and over the last 30 days, with a sleepy day-to-day."""
    closes = [float(r[4]) for r in rows[-31:] if r[4] is not None]
    if price is not None:
        closes.append(float(price))
    if len(closes) < 10:
        return price is not None and abs(float(price) - 1) < 0.01
    if any(abs(c - 1) > 0.03 for c in closes):
        return False
    sd = daily_vol([float(r[4]) for r in rows], len(rows) - 1, min(30, len(rows) - 1))
    return sd is None or sd < 0.005


_WRAPPED_WORDS = ("wrapped", "staked", "restaked", "bridged", "liquid staking", "tokenized")


def kind_of(sym: str, name: str, price=None, prices: dict | None = None, rows: list | None = None) -> str:
    """"stable", "wrapped" or "coin". A wrapped or staked coin follows the coin it wraps; a stable one sits at a
    dollar; neither gets a direction read of its own."""
    sym_u = str(sym or "").upper()
    low = str(name or "").lower()
    if sym_u in STABLE_SYMBOLS or (rows is not None and is_pegged(rows, price)):
        return "stable"
    if any(w in low for w in _WRAPPED_WORDS):
        return "wrapped"
    prices = prices or {}
    for base in ("BTC", "ETH", "SOL"):
        if sym_u != base and sym_u.endswith(base) and len(sym_u) > len(base) and price and prices.get(base):
            ratio = float(price) / float(prices[base])
            if 0.85 <= ratio <= 1.35:                 # a staked coin's accrued yield puts it a little above
                return "wrapped"
    return "coin"


def wraps(sym: str) -> str | None:
    """The coin a wrapped one follows, by its symbol's ending."""
    sym_u = str(sym or "").upper()
    for base in ("BTC", "ETH", "SOL"):
        if sym_u.endswith(base) and sym_u != base:
            return base
    return None


# --- formatting ----------------------------------------------------------------------------------------------------
def _round_price(v):
    if v is None:
        return None
    a = abs(v)
    digits = 2 if a >= 100 else 4 if a >= 1 else 6 if a >= 0.01 else 10
    return round(v, digits)


def _money(v) -> str:
    if v is None:
        return "—"
    a = abs(v)
    if a >= 1000:
        return f"${v:,.0f}"
    if a >= 1:
        return f"${v:,.2f}"
    if a >= 0.01:
        return f"${v:.4f}"
    return f"${v:.3g}"
