"""How a coin moves: how much it swings (realised volatility), how closely and how far it follows Bitcoin
(correlation and beta), its worst fall in the last year, and each calendar month's return — the measures the chart
sites list beside a price, worked out from the daily closes the crypto build already holds.

The owner, 15 December 2026: "There's so many metrics and data we can access for our own site and use and put on the
site as well to help users kind of track where crypto could be going."

They describe the past and say so: the months' table is what each month did, not what a month will do. All pure —
daily rows [t, o, h, l, c, v] (t in seconds) in, plain numbers out. Each measure names its window, and a coin whose
history does not cover most of the window gets None rather than a number from a few days.
"""

from __future__ import annotations

import datetime as dt
import math

DAY = 86400
VOL_DAYS = 30
CORR_DAYS = 90
FALL_DAYS = 365
#: The share of a window's days that must be held — for the coin, and for Bitcoin on the same days.
MIN_SHARE = 0.8
#: A month counts when the closes it runs between fall in their months' last MONTH_END_SLACK days: a gap at a month's
#: end would otherwise move days from one month into the next.
MONTH_END_SLACK = 3
_EPOCH = dt.date(1970, 1, 1)


def closes_by_day(rows) -> dict:
    """{UTC day number: close} from daily rows; a missing, zero or broken close is skipped."""
    out = {}
    for r in rows or []:
        try:
            t, c = int(r[0]), float(r[4])
        except (TypeError, ValueError, IndexError):
            continue
        if c > 0 and math.isfinite(c):
            out[t // DAY] = c
    return out


def returns_by_day(closes: dict) -> dict:
    """{day: log return from the day before}, only where both days are held."""
    return {d: math.log(c / closes[d - 1]) for d, c in closes.items() if d - 1 in closes}


def _enough(n: int, days: int) -> bool:
    return n >= max(3, days * MIN_SHARE)


def volatility(rows, days: int = VOL_DAYS) -> float | None:
    """Annualised realised volatility in percent over the last `days` daily returns (crypto trades every day, so
    the year is 365 of them)."""
    r = returns_by_day(closes_by_day(rows))
    if not r:
        return None
    end = max(r)
    xs = [r[d] for d in range(end - days + 1, end + 1) if d in r]
    if not _enough(len(xs), days):
        return None
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return round(math.sqrt(var * 365) * 100, 1)


def versus(rows, base_rows, days: int = CORR_DAYS) -> dict | None:
    """How a coin's daily returns went with the base's (Bitcoin's) over the same `days`: {"corr" (−1 to 1), "beta"
    (the coin's average move for a 1% move of the base), "days" used}."""
    a = returns_by_day(closes_by_day(rows))
    b = returns_by_day(closes_by_day(base_rows))
    if not a or not b:
        return None
    end = min(max(a), max(b))
    both = [d for d in range(end - days + 1, end + 1) if d in a and d in b]
    if not _enough(len(both), days):
        return None
    xa, xb = [a[d] for d in both], [b[d] for d in both]
    ma, mb = sum(xa) / len(xa), sum(xb) / len(xb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(xa, xb))
    va = sum((x - ma) ** 2 for x in xa)
    vb = sum((y - mb) ** 2 for y in xb)
    if va <= 0 or vb <= 0:
        return None
    return {"corr": round(cov / math.sqrt(va * vb), 2), "beta": round(cov / vb, 2), "days": len(both)}


def worst_fall(rows, days: int = FALL_DAYS) -> dict | None:
    """The deepest fall from a close to a later, lower close within the last `days`: {"pct" (≤ 0), "from", "to"}
    (seconds, the high's day and the low's)."""
    c = closes_by_day(rows)
    if not c:
        return None
    end = max(c)
    pts = [(d, c[d]) for d in range(end - days + 1, end + 1) if d in c]
    if not _enough(len(pts), days):
        return None
    peak_d, peak = pts[0]
    worst = (0.0, peak_d, peak_d)
    for d, v in pts:
        if v > peak:
            peak_d, peak = d, v
        fall = v / peak - 1
        if fall < worst[0]:
            worst = (fall, peak_d, d)
    return {"pct": round(worst[0] * 100, 1), "from": worst[1] * DAY, "to": worst[2] * DAY}


def _month_end(year: int, month: int) -> dt.date:
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    return nxt - dt.timedelta(days=1)


def monthly_returns(rows) -> dict | None:
    """Each calendar month's return in percent, from the last close of the month before to its own last close:
    {"months": [[year, month, pct], …] oldest first, "to_date": [year, month, pct] for the month under way or
    None}. A month counts only when both closes fall in their months' last MONTH_END_SLACK days."""
    c = closes_by_day(rows)
    if len(c) < 40:
        return None
    last = {}
    for d in sorted(c):
        day = _EPOCH + dt.timedelta(days=d)
        last[(day.year, day.month)] = (day, c[d])
    newest = _EPOCH + dt.timedelta(days=max(c))
    months, to_date = [], None
    keys = sorted(last)
    for (py, pm), (y, m) in zip(keys, keys[1:]):
        if (y, m) != (py + (pm == 12), pm % 12 + 1):
            continue                                       # a whole month missing between them
        prev_day, prev_close = last[(py, pm)]
        if (_month_end(py, pm) - prev_day).days >= MONTH_END_SLACK:
            continue
        day, close = last[(y, m)]
        pct = round((close / prev_close - 1) * 100, 1)
        if (y, m) == (newest.year, newest.month) and newest < _month_end(y, m):
            to_date = [y, m, pct]
        elif (_month_end(y, m) - day).days < MONTH_END_SLACK:
            months.append([y, m, pct])
    return {"months": months, "to_date": to_date}


#: The window a day's volume is set against: the month before it.
SURGE_DAYS = 30


def volume_surge(rows, days: int = SURGE_DAYS) -> float | None:
    """The newest complete day's volume over the average of the `days` days before it, on the coin's own series (the
    candles' own source, Coinbase's or CoinGecko's, so the units always match): 3.0 is three times a usual day. None
    with no volume that day, or without most of the window held (MIN_SHARE), or a window of no volume at all."""
    vols = {}
    for r in rows or []:
        try:
            t, v = int(r[0]), float(r[5])
        except (TypeError, ValueError, IndexError):
            continue
        if v >= 0 and math.isfinite(v):
            vols[t // DAY] = v
    if not vols:
        return None
    end = max(vols)
    if not vols[end] > 0:
        return None
    window = [vols[d] for d in range(end - days, end) if d in vols]
    if not _enough(len(window), days) or not sum(window) > 0:
        return None
    return round(vols[end] / (sum(window) / len(window)), 2)


def summary(rows, btc_rows=None, is_btc: bool = False) -> dict:
    """The coin page's "How it moves" block, worked out once a day: volatility over 30 and 90 days, the correlation
    and beta to Bitcoin over 90 (not for Bitcoin itself), the worst fall within a year, the months' table, and the
    newest day's volume against the month before it."""
    vs = None if is_btc or not btc_rows else versus(rows, btc_rows)
    return {"vol_30": volatility(rows, 30), "vol_90": volatility(rows, 90),
            "btc_corr": vs["corr"] if vs else None, "btc_beta": vs["beta"] if vs else None,
            "fall_365": worst_fall(rows), "monthly": monthly_returns(rows), "vol_x": volume_surge(rows)}
