"""The crypto page's technical summary: the indicator board a charting site shows beside every chart, from a coin's
daily candles.

The owner, 15 December 2026: "I want it to feel like you're going on TradingView and being able to scour
everything". TradingView publishes how its "Technical Ratings" are put together — every moving average a vote by where
the price sits against it, every oscillator a vote by its own textbook rule — and this module follows that method
with the indicators' standard settings, in plain words rather than "buy" and "sell":

  MOVING AVERAGES (15): simple and exponential 10, 20, 30, 50, 100 and 200 days, the Hull average (9), the
    volume-weighted average (20) and Ichimoku's base line (26). Price above the average is a bullish vote, below a
    bearish one.
  OSCILLATORS (10): RSI 14, Stochastic 14-3-3, CCI 20, ADX 14 with its directional lines, Awesome Oscillator, Momentum
    10, MACD 12-26-9, Stochastic RSI 3-3-14-14, Williams %R 14 and the Ultimate Oscillator 7-14-28. Each votes only
    at its own extreme or on its own turn, so most read neutral most days — which is how the oscillators are meant
    to be read.

Each group's rating is (bullish − bearish) / the indicators that could be worked out; the summary is the two groups'
average; past ±0.5 it is "strongly", inside ±0.1 neutral. A coin whose candles carry no high or low (CoinGecko's
closes) is rated on the indicators a close alone can give. Pure functions, standard library only.
"""

from __future__ import annotations

import math

from .cryptoread import ema, macd, rsi, sma


# --- indicators (each a list as long as its input, None until it has the history) -----------------------------------
def wma(xs: list, n: int) -> list:
    """Linearly weighted moving average: the newest value weighs n, the oldest 1."""
    out = [None] * len(xs)
    if n <= 0:
        return out
    den = n * (n + 1) / 2
    for i in range(n - 1, len(xs)):
        window = xs[i - n + 1:i + 1]
        if any(v is None for v in window):
            continue
        out[i] = sum(v * (k + 1) for k, v in enumerate(window)) / den
    return out


def hma(xs: list, n: int = 9) -> list:
    """Hull moving average: WMA(2·WMA(n/2) − WMA(n), √n) — quick to turn, slow to wobble."""
    half, root = max(1, n // 2), max(1, int(round(math.sqrt(n))))
    a, b = wma(xs, half), wma(xs, n)
    diff = [None if x is None or y is None else 2 * x - y for x, y in zip(a, b)]
    first = next((i for i, v in enumerate(diff) if v is not None), len(diff))
    tail = wma(diff[first:], root)
    return [None] * first + tail


def vwma(closes: list, vols: list, n: int = 20) -> list:
    """Volume-weighted moving average; None where a volume is missing."""
    out = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        c, v = closes[i - n + 1:i + 1], vols[i - n + 1:i + 1]
        if any(x is None for x in v) or sum(v) <= 0:
            continue
        out[i] = sum(a * b for a, b in zip(c, v)) / sum(v)
    return out


def _hh(xs: list, i: int, n: int):
    return max(xs[i - n + 1:i + 1])


def _ll(xs: list, i: int, n: int):
    return min(xs[i - n + 1:i + 1])


def donchian_mid(highs: list, lows: list, n: int) -> list:
    """The middle of the last n days' range: Ichimoku's lines are these (conversion 9, base 26)."""
    out = [None] * len(highs)
    for i in range(n - 1, len(highs)):
        out[i] = (_hh(highs, i, n) + _ll(lows, i, n)) / 2
    return out


def stochastic(highs: list, lows: list, closes: list, n: int = 14, k_smooth: int = 3, d_smooth: int = 3) -> tuple:
    """(%K, %D): where the close sits in the last n days' range, smoothed, and its own average."""
    raw = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        hh, ll = _hh(highs, i, n), _ll(lows, i, n)
        raw[i] = 50.0 if hh == ll else 100 * (closes[i] - ll) / (hh - ll)
    k = _sma_opt(raw, k_smooth)
    return k, _sma_opt(k, d_smooth)


def _sma_opt(xs: list, n: int) -> list:
    """A simple average over a series that starts with Nones."""
    out = [None] * len(xs)
    for i in range(len(xs)):
        window = xs[i - n + 1:i + 1] if i >= n - 1 else []
        if len(window) == n and all(v is not None for v in window):
            out[i] = sum(window) / n
    return out


def cci(highs: list, lows: list, closes: list, n: int = 20) -> list:
    """Commodity Channel Index: the typical price's distance from its average, in mean deviations / 0.015."""
    tp = [(h + lo + c) / 3 for h, lo, c in zip(highs, lows, closes)]
    out = [None] * len(tp)
    for i in range(n - 1, len(tp)):
        w = tp[i - n + 1:i + 1]
        m = sum(w) / n
        md = sum(abs(x - m) for x in w) / n
        out[i] = 0.0 if md == 0 else (tp[i] - m) / (0.015 * md)
    return out


def adx(highs: list, lows: list, closes: list, n: int = 14) -> tuple:
    """(ADX, +DI, −DI), Wilder's: how strong the trend is, and which way the days' extensions lean."""
    size = len(closes)
    adx_out, pdi_out, mdi_out = [None] * size, [None] * size, [None] * size
    if size <= 2 * n:
        return adx_out, pdi_out, mdi_out
    tr, pdm, mdm = [0.0] * size, [0.0] * size, [0.0] * size
    for i in range(1, size):
        up, down = highs[i] - highs[i - 1], lows[i - 1] - lows[i]
        pdm[i] = up if up > down and up > 0 else 0.0
        mdm[i] = down if down > up and down > 0 else 0.0
        tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
    str_, spdm, smdm = sum(tr[1:n + 1]), sum(pdm[1:n + 1]), sum(mdm[1:n + 1])
    dxs = []
    for i in range(n, size):
        if i > n:
            str_ = str_ - str_ / n + tr[i]
            spdm = spdm - spdm / n + pdm[i]
            smdm = smdm - smdm / n + mdm[i]
        pdi = 0.0 if str_ == 0 else 100 * spdm / str_
        mdi = 0.0 if str_ == 0 else 100 * smdm / str_
        pdi_out[i], mdi_out[i] = pdi, mdi
        dx = 0.0 if pdi + mdi == 0 else 100 * abs(pdi - mdi) / (pdi + mdi)
        dxs.append((i, dx))
        if len(dxs) == n:
            a = sum(d for _, d in dxs) / n
            adx_out[i] = a
        elif len(dxs) > n:
            a = (adx_out[i - 1] * (n - 1) + dx) / n
            adx_out[i] = a
    return adx_out, pdi_out, mdi_out


def williams_r(highs: list, lows: list, closes: list, n: int = 14) -> list:
    """Williams %R: −100 at the bottom of the last n days' range, 0 at its top."""
    out = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        hh, ll = _hh(highs, i, n), _ll(lows, i, n)
        out[i] = -50.0 if hh == ll else -100 * (hh - closes[i]) / (hh - ll)
    return out


def momentum(closes: list, n: int = 10) -> list:
    return [None if i < n else closes[i] - closes[i - n] for i in range(len(closes))]


def ultimate(highs: list, lows: list, closes: list, a: int = 7, b: int = 14, c: int = 28) -> list:
    """Ultimate Oscillator: buying pressure over true range on three spans, weighted 4-2-1."""
    size = len(closes)
    bp, tr = [None] * size, [None] * size
    for i in range(1, size):
        lo = min(lows[i], closes[i - 1])
        bp[i] = closes[i] - lo
        tr[i] = max(highs[i], closes[i - 1]) - lo
    out = [None] * size
    for i in range(c, size):
        def avg(n):
            t = sum(tr[i - n + 1:i + 1])
            return 0.0 if t == 0 else sum(bp[i - n + 1:i + 1]) / t
        out[i] = 100 * (4 * avg(a) + 2 * avg(b) + avg(c)) / 7
    return out


def awesome(highs: list, lows: list) -> list:
    """Awesome Oscillator: the 5-day average of the days' midpoints less the 34-day."""
    mid = [(h + lo) / 2 for h, lo in zip(highs, lows)]
    fast, slow = sma(mid, 5), sma(mid, 34)
    return [None if f is None or s is None else f - s for f, s in zip(fast, slow)]


def stoch_rsi(closes: list, k_smooth: int = 3, d_smooth: int = 3, rsi_n: int = 14, stoch_n: int = 14) -> tuple:
    """(K, D): the Stochastic of RSI itself, smoothed."""
    r = rsi(closes, rsi_n)
    raw = [None] * len(r)
    for i in range(len(r)):
        w = r[i - stoch_n + 1:i + 1] if i >= stoch_n - 1 else []
        if len(w) == stoch_n and all(v is not None for v in w):
            hh, ll = max(w), min(w)
            raw[i] = 0.0 if hh == ll else 100 * (r[i] - ll) / (hh - ll)
    k = _sma_opt(raw, k_smooth)
    return k, _sma_opt(k, d_smooth)


# --- the summary ---------------------------------------------------------------------------------------------------
BULL, BEAR, NEUTRAL = 1, -1, 0


def label_of(rating) -> str | None:
    """TradingView's bands: above 0.5 strongly, above 0.1 one way, −0.1 to 0.1 neutral, −0.5 and under strongly."""
    if rating is None:
        return None
    if rating > 0.5:
        return "Strongly bullish"
    if rating > 0.1:
        return "Bullish"
    if rating >= -0.1:
        return "Neutral"
    if rating >= -0.5:
        return "Bearish"
    return "Strongly bearish"


def _rising(seq: list, i: int) -> bool | None:
    if i < 1 or seq[i] is None or seq[i - 1] is None:
        return None
    return seq[i] > seq[i - 1]


def summary(rows: list) -> dict | None:
    """The indicator board on the last row: every indicator's value and vote, each group's rating and the summary.

    `rows` are [t, open, high, low, close, volume] oldest first. None with under 30 days of closes."""
    closes = [float(r[4]) for r in rows]
    if len(closes) < 30:
        return None
    i = len(closes) - 1
    c = closes[i]
    ohlc = all(r[2] is not None and r[3] is not None for r in rows)
    highs = [float(r[2]) for r in rows] if ohlc else None
    lows = [float(r[3]) for r in rows] if ohlc else None
    vols = [r[5] for r in rows]

    mas = []

    def ma(name, series):
        v = series[i] if series else None
        if v is None:
            return
        mas.append({"name": name, "value": v, "vote": BULL if c > v else BEAR if c < v else NEUTRAL})

    for n in (10, 20, 30, 50, 100, 200):
        ma(f"EMA {n}", ema(closes, n))
        ma(f"SMA {n}", sma(closes, n))
    ma("Hull MA 9", hma(closes, 9))
    if all(v is not None for v in vols[-20:]):
        ma("VWMA 20", vwma(closes, vols, 20))
    if ohlc:
        ma("Ichimoku base line 26", donchian_mid(highs, lows, 26))

    osc = []

    def add(name, value, vote):
        if value is None:
            return
        osc.append({"name": name, "value": value, "vote": vote})

    r = rsi(closes, 14)
    up = _rising(r, i)
    add("RSI 14", r[i], BULL if r[i] is not None and r[i] < 30 and up else
        BEAR if r[i] is not None and r[i] > 70 and up is False else NEUTRAL)
    line, sig, _hist = macd(closes)
    if line[i] is not None and sig[i] is not None:
        add("MACD 12-26-9", line[i], BULL if line[i] > sig[i] else BEAR if line[i] < sig[i] else NEUTRAL)
    mom = momentum(closes, 10)
    mup = _rising(mom, i)
    add("Momentum 10", mom[i], BULL if mup else BEAR if mup is False else NEUTRAL)
    sk, sd = stoch_rsi(closes)
    if sk[i] is not None and sd[i] is not None:
        add("Stochastic RSI 3-3-14-14", sk[i], BULL if sk[i] < 20 and sk[i] > sd[i] else
            BEAR if sk[i] > 80 and sk[i] < sd[i] else NEUTRAL)
    if ohlc:
        k, d = stochastic(highs, lows, closes)
        if k[i] is not None and d[i] is not None:
            add("Stochastic 14-3-3", k[i], BULL if k[i] < 20 and k[i] > d[i] else
                BEAR if k[i] > 80 and k[i] < d[i] else NEUTRAL)
        cc = cci(highs, lows, closes)
        cup = _rising(cc, i)
        add("CCI 20", cc[i], BULL if cc[i] is not None and cc[i] < -100 and cup else
            BEAR if cc[i] is not None and cc[i] > 100 and cup is False else NEUTRAL)
        a, pdi, mdi = adx(highs, lows, closes)
        if a[i] is not None:
            add("ADX 14", a[i], BULL if a[i] > 20 and pdi[i] > mdi[i] else
                BEAR if a[i] > 20 and pdi[i] < mdi[i] else NEUTRAL)
        ao = awesome(highs, lows)
        aup = _rising(ao, i)
        add("Awesome Oscillator", ao[i], BULL if ao[i] is not None and ao[i] > 0 and aup else
            BEAR if ao[i] is not None and ao[i] < 0 and aup is False else NEUTRAL)
        w = williams_r(highs, lows, closes)
        wup = _rising(w, i)
        add("Williams %R 14", w[i], BULL if w[i] is not None and w[i] < -80 and wup else
            BEAR if w[i] is not None and w[i] > -20 and wup is False else NEUTRAL)
        uo = ultimate(highs, lows, closes)
        add("Ultimate Oscillator 7-14-28", uo[i], BULL if uo[i] is not None and uo[i] > 70 else
            BEAR if uo[i] is not None and uo[i] < 30 else NEUTRAL)

    def rating(group):
        if not group:
            return None
        return (sum(1 for g in group if g["vote"] > 0) - sum(1 for g in group if g["vote"] < 0)) / len(group)

    ma_r, osc_r = rating(mas), rating(osc)
    parts = [x for x in (ma_r, osc_r) if x is not None]
    total = sum(parts) / len(parts) if parts else None

    def count(group):
        return {"bull": sum(1 for g in group if g["vote"] > 0), "bear": sum(1 for g in group if g["vote"] < 0),
                "neutral": sum(1 for g in group if g["vote"] == 0)}

    def rounded(group):
        return [{"name": g["name"], "value": _sig(g["value"]), "vote": g["vote"]} for g in group]

    return {
        "rating": None if total is None else round(total, 3), "label": label_of(total),
        "ma": {"rating": None if ma_r is None else round(ma_r, 3), "label": label_of(ma_r), **count(mas),
               "rows": rounded(mas)},
        "osc": {"rating": None if osc_r is None else round(osc_r, 3), "label": label_of(osc_r), **count(osc),
                "rows": rounded(osc)},
        "ohlc": ohlc, "as_of": rows[i][0],
    }


def _sig(v, digits: int = 6):
    if v is None or v == 0:
        return v
    return float(f"{v:.{digits}g}")
