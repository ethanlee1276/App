"""The long view: where a coin sits in its own cycle, by the measures the on-chain chart sites made famous.

The owner, 15 December 2026: "we can use, for example ... 200-week moving average, all that shit. Like there's so
many metrics ... ChartInspect and like a bunch of different websites". The measures that need nothing but a coin's
daily closes are here — the ones that need the blockchain itself (realised price, MVRV, holders' flows) need data
this site has no licence to republish, and are left out rather than faked:

  200-WEEK MOVING AVERAGE: the average of the last 200 weekly closes. Bitcoin's cycle lows have sat on or near it;
    the page shows the price as a multiple of it, and Bitcoin's own history of that multiple.
  MAYER MULTIPLE: price over the 200-day average. Over 2.4 has marked Bitcoin's overheated tops; under 0.8 its deep
    discounts.
  PI CYCLE TOP: the 111-day average crossing above twice the 350-day average has marked Bitcoin's cycle tops within
    days, three times. The page shows how far apart the two are.
  2-YEAR MA MULTIPLIER: the 730-day average and five times it, the band Bitcoin has spent most of its life inside.
  BULL-MARKET SUPPORT BAND: the 20-week simple and 21-week exponential averages; held in bull runs, lost in bears.
  ALTCOIN SEASON INDEX: how many of the 50 largest coins beat Bitcoin over 90 days (75%+ an altcoin season, 25% or
    less Bitcoin's) — worked out over the whole list, not one coin.
  GOLDEN RATIO MULTIPLIER: the 350-day average times 1.6, 2, 3 and 5: where past rallies stalled.
  BITCOIN'S POWER LAW: log price against log days since the genesis block, fitted to the history this site holds;
    the fair value the line puts on today, and the band one standard deviation of the fit's errors either side.
  THE HALVING CYCLE: days since the last halving and to the next, and where in that cycle Bitcoin's past peaks and
    troughs came.

Every number is a fact about the past. The page says so, and says how many cycles each claim rests on (three or four
for most of them). Pure functions, standard library only.
"""

from __future__ import annotations

import math

from .cryptoread import ema, sma

DAY = 86400
#: The Bitcoin genesis block, 3 January 2009 (the power law's day zero).
GENESIS = 1230940800
#: Halvings: 28 Nov 2012, 9 Jul 2016, 11 May 2020, 20 Apr 2024; the next is due about April 2028.
HALVINGS = (1354060800, 1468022400, 1589155200, 1713571200)
NEXT_HALVING_EST = 1838505600                         # ~2028-04-05, four years of blocks from the last


def weekly_closes(rows: list) -> list:
    """[(week_start_t, close)] from daily rows: the close of each Monday-to-Sunday week (UTC), the current week
    included as it stands."""
    weeks: dict = {}
    for r in rows:
        t = int(r[0])
        monday = t - ((t // DAY + 3) % 7) * DAY          # 1 Jan 1970 was a Thursday
        weeks[monday] = float(r[4])
    return sorted(weeks.items())


def weekly_candles(rows: list) -> list:
    """Daily rows → Monday-to-Sunday weekly candles [week start, open, high, low, close, volume], this week as it
    stands. A coin with closes only (CoinGecko's) keeps its weeks' open, high and low None, as its days are."""
    out: list = []
    cur = None
    for r in rows:
        t = int(r[0])
        monday = t - ((t // DAY + 3) % 7) * DAY                    # 1 January 1970 was a Thursday
        if cur is None or cur[0] != monday:
            if cur is not None:
                out.append(cur)
            cur = [monday, r[1], r[2], r[3], r[4], r[5]]
            continue
        cur[2] = None if cur[2] is None or r[2] is None else max(cur[2], r[2])
        cur[3] = None if cur[3] is None or r[3] is None else min(cur[3], r[3])
        cur[4] = r[4]
        cur[5] = None if cur[5] is None or r[5] is None else cur[5] + r[5]
    if cur is not None:
        out.append(cur)
    return out


def wma200(rows: list):
    """(the 200-week moving average now, the weekly series [(t, value)] for the chart), or (None, []) without four
    years of weeks."""
    wk = weekly_closes(rows)
    if len(wk) < 200:
        return None, []
    closes = [c for _, c in wk]
    avg = sma(closes, 200)
    series = [(t, a) for (t, _), a in zip(wk, avg) if a is not None]
    return avg[-1], series


def bull_band(rows: list) -> dict | None:
    """The bull-market support band: the 20-week simple and 21-week exponential averages of weekly closes. Bitcoin
    has held above it through its bull runs and lost it in its bear markets; under it, it has tended to act as a
    ceiling. None without 21 weeks."""
    wk = [c for _, c in weekly_closes(rows)]
    if len(wk) < 21:
        return None
    s20, e21 = sma(wk, 20)[-1], ema(wk, 21)[-1]
    if s20 is None or e21 is None:
        return None
    c = wk[-1]
    lo, hi = min(s20, e21), max(s20, e21)
    return {"sma20w": _p(s20), "ema21w": _p(e21),
            "where": "above" if c > hi else "below" if c < lo else "inside"}


#: The altcoin season index's window and bar (the convention charting sites use: 75% of the top coins beating
#: Bitcoin over 90 days is an altcoin season, 25% or fewer is Bitcoin's).
ALT_DAYS = 90
ALT_TOP = 50


def altseason(moves: dict, btc_move) -> dict | None:
    """How many of the largest coins (Bitcoin, stablecoins and wrapped copies left out by the caller) beat Bitcoin
    over the last 90 days: `moves` is {coin: its 90-day move} in market-cap order. None with under 20 coins."""
    if btc_move is None:
        return None
    picked = [m for m in list(moves.values())[:ALT_TOP] if m is not None]
    if len(picked) < 20:
        return None
    beat = sum(1 for m in picked if m > btc_move)
    index = round(100 * beat / len(picked))
    label = ("Altcoin season" if index >= 75 else "Bitcoin season" if index <= 25 else
             "Leaning altcoins" if index > 50 else "Leaning Bitcoin" if index < 50 else "Even")
    return {"index": index, "beat": beat, "of": len(picked), "days": ALT_DAYS, "label": label}


def power_law_fit(rows: list):
    """Least squares of log10(price) on log10(days since genesis) over the closes given: (slope, intercept, sd)."""
    pts = [(math.log10((r[0] - GENESIS) / DAY), math.log10(r[4])) for r in rows if r[0] > GENESIS + DAY and r[4] > 0]
    if len(pts) < 365:
        return None
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    sxx = sum((x - mx) ** 2 for x, _ in pts)
    if sxx == 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in pts) / sxx
    a = my - b * mx
    sd = math.sqrt(sum((y - (a + b * x)) ** 2 for x, y in pts) / (n - 2))
    return b, a, sd


def cycle(rows: list, coin_id: str = "") -> dict:
    """The long-view measures on the last daily close. Each one is present only when the history holds it."""
    closes = [float(r[4]) for r in rows]
    if len(closes) < 200:
        return {"days": len(closes)}
    i = len(closes) - 1
    c = closes[i]
    t = int(rows[i][0])
    out: dict = {"days": len(closes), "as_of": t, "price": _p(c)}
    # No "from the all-time high" here: the history held may start after the high (CoinGecko's year of closes for a
    # coin Coinbase does not list), and the list already carries CoinGecko's own all-time high.
    d200 = sma(closes, 200)[i]
    if d200:
        out["mayer"] = round(c / d200, 3)
        mm = [closes[j] / v for j, v in enumerate(sma(closes, 200)) if v]
        out["mayer_pct"] = round(sum(1 for m in mm if m <= out["mayer"]) / len(mm), 3)
    w200, _series = wma200(rows)
    if w200:
        out["wma200"] = _p(w200)
        out["wma200_x"] = round(c / w200, 3)
    band = bull_band(rows)
    if band:
        out["bull_band"] = band
    if len(closes) >= 350:
        d111, d350 = sma(closes, 111)[i], sma(closes, 350)[i]
        out["pi_cycle"] = {"ma111": _p(d111), "ma350x2": _p(2 * d350), "gap": round(d111 / (2 * d350) - 1, 4),
                           "crossed": d111 >= 2 * d350}
        out["golden_ratio"] = {f"x{k}": _p(d350 * k) for k in (1.6, 2, 3, 5)}
    if len(closes) >= 730:
        d730 = sma(closes, 730)[i]
        out["ma2y"] = {"low": _p(d730), "high": _p(5 * d730), "x": round(c / d730, 3)}
    if coin_id == "bitcoin":
        fit = power_law_fit(rows)
        if fit:
            b, a, sd = fit
            x = math.log10((t - GENESIS) / DAY)
            fair = 10 ** (a + b * x)
            # The fit itself rides along (log10 price = a + b · log10 days since the genesis block, sd of the
            # residuals), so the chart can draw the line and its band over every day shown, not today's point only.
            out["power_law"] = {"fair": _p(fair), "low": _p(10 ** (a + b * x - sd)), "high": _p(10 ** (a + b * x + sd)),
                                "x": round(c / fair, 3), "slope": round(b, 3), "fit_days": len(closes),
                                "fit": [round(a, 6), round(b, 6), round(sd, 6)], "genesis": GENESIS}
        last = max(h for h in HALVINGS if h <= t)
        out["halving"] = {"since_days": (t - last) // DAY, "next_days": max(0, (NEXT_HALVING_EST - t) // DAY),
                          "last": last, "cycles": halving_highs(rows)}
    return out


def halving_highs(rows: list) -> list:
    """Where each halving cycle's highest close came, measured on the closes held (Coinbase's begin in 2015, so the
    2012 cycle is not among them): [{halving, days, price, done}], `done` False for the cycle still running."""
    out = []
    bounds = list(HALVINGS) + [None]
    for k, h in enumerate(HALVINGS):
        nxt = bounds[k + 1]
        span = [r for r in rows if r[0] >= h and (nxt is None or r[0] < nxt)]
        # A cycle counts only when the closes held start within a month of its halving.
        if not span or span[0][0] - h > 31 * DAY:
            continue
        top = max(span, key=lambda r: r[4])
        out.append({"halving": h, "days": int((top[0] - h) // DAY), "price": _p(float(top[4])),
                    "done": nxt is not None and span[-1][0] >= nxt - 2 * DAY})
    return out


def _p(v):
    if v is None:
        return None
    a = abs(v)
    return round(v, 2 if a >= 100 else 4 if a >= 1 else 8)
