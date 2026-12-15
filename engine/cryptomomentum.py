"""WHICH COINS HAVE BEEN WINNING, AND WHETHER THAT HAS LASTED (2026-12-15; the owner: "our models for crypto should be
trying too see where the coins will be going ... Think of new ways and inventions for finding and using this data").

Momentum across coins: each week the list's coins are ranked by their return over the last three weeks, and each
fifth of them is followed through the week after. The rule is the published one, not fitted here: Liu, Tsyvinski and
Wu ("Common Risk Factors in Cryptocurrency", Journal of Finance, 2022) built crypto's momentum factor from the past
three weeks' returns, held for one. This module measures that rule on the site's own coins — walk-forward by its
construction, each week's ranking reading only the closes up to the Sunday it is made on — and ranks the coins now.

THE WEEK: ranked on each Sunday's close (the last complete UTC day before a Monday), on the return from the close
LOOKBACK days before; held to the close HOLD days after. A coin counts in a week only with all three closes held, on
those exact days (a gap leaves it out of that week, never stretched across). A week needs MIN_COINS coins, so each
fifth holds two at least; the fifths are the whole fifths of the ranked coins, from each end.

THE RECORD, over every week: the top fifth's average return the week after, the bottom fifth's, every ranked coin's,
and the gap between the top and the bottom — its mean, its middle, its standard error over the weeks, and the share
of weeks the top led — year by year and over the last RECENT_WEEKS weeks too. Crypto's weeks are wild (one coin
doubling moves a fifth's mean), so the share of weeks led and the middle gap sit beside the mean.

What it cannot say: the coins are today's list, so the coins that died or fell out of the list are missing from the
past, and the record leans toward coins that lasted. The weeks overlap in their coins and move together across the
market. A record of the past, never a forecast.

Pure functions over rows [t, open, high, low, close, volume] of complete UTC days; stdlib only.
"""
from __future__ import annotations

import datetime as dt
import math

DAY = 86400
LOOKBACK = 21          # days of past return each ranking reads: the published rule's three weeks
HOLD = 7               # days each ranking is followed for
MIN_COINS = 10         # coins a week needs, so each fifth holds two at least
FIFTHS = 5
RECENT_WEEKS = 26      # the record's recent stretch: about half a year
STALE_DAYS = 2         # a coin whose newest close is more than this behind the list's newest is left unranked now


def _closes(rows) -> dict:
    """{UTC day number: close} of the rows with a positive close."""
    out = {}
    for r in rows or []:
        try:
            c = float(r[4])
        except (TypeError, ValueError, IndexError):
            continue
        if c > 0:
            out[int(r[0]) // DAY] = c
    return out


def _is_sunday(day: int) -> bool:
    # Day 0 (1 January 1970) was a Thursday, so a Sunday is three days on: (day + 4) % 7 == 0.
    return (day + 4) % 7 == 0


def weeks(rows_by_coin: dict, lookback: int = LOOKBACK, hold: int = HOLD, min_coins: int = MIN_COINS) -> list:
    """Each Sunday with MIN_COINS coins ranked: (sunday_day, top_mean, bottom_mean, all_mean, coins), the means
    being the coins' returns over the `hold` days after (fractions), the fifths cut on the `lookback` days before."""
    closes = {cid: _closes(rows) for cid, rows in (rows_by_coin or {}).items()}
    days = [d for c in closes.values() for d in c]
    if not days:
        return []
    first, last = min(days), max(days)
    start = first + lookback
    while not _is_sunday(start):                     # the first Sunday with a lookback behind it
        start += 1
    out = []
    for s in range(start, last - hold + 1, 7):
        ranked = []
        for cid, c in closes.items():
            now, then, after = c.get(s), c.get(s - lookback), c.get(s + hold)
            if now is None or then is None or after is None:
                continue
            ranked.append((now / then - 1.0, after / now - 1.0, cid))
        if len(ranked) < min_coins:
            continue
        ranked.sort(key=lambda x: (x[0], x[2]))      # ties by id, so the same closes always cut the same way
        k = len(ranked) // FIFTHS
        mean = lambda xs: sum(x[1] for x in xs) / len(xs)
        out.append((s, mean(ranked[-k:]), mean(ranked[:k]), mean(ranked), len(ranked)))
    return out


def _stats(ws: list) -> dict:
    """The record over some weeks: the fifths' means and the gap's mean, middle, standard error and weeks led, in %."""
    n = len(ws)
    if not n:
        return {"weeks": 0}
    gaps = sorted(t - b for _, t, b, _, _ in ws)
    gap = sum(gaps) / n
    mid = gaps[n // 2] if n % 2 else (gaps[n // 2 - 1] + gaps[n // 2]) / 2
    se = math.sqrt(sum((g - gap) ** 2 for g in gaps) / (n - 1)) / math.sqrt(n) if n > 1 else None
    pct = lambda v: round(v * 100, 2)
    return {"weeks": n, "top": pct(sum(w[1] for w in ws) / n), "bottom": pct(sum(w[2] for w in ws) / n),
            "all": pct(sum(w[3] for w in ws) / n), "gap": pct(gap), "mid_gap": pct(mid),
            "se": pct(se) if se is not None else None, "led": round(sum(1 for g in gaps if g > 0) / n, 3),
            "coins": round(sum(w[4] for w in ws) / n, 1)}


def record(rows_by_coin: dict, lookback: int = LOOKBACK, hold: int = HOLD) -> dict | None:
    """The rule's walk-forward record over every week (`weeks`): all of them, each calendar year, and the last
    RECENT_WEEKS; with the rule's own numbers so the page can say what was measured. None with no week ranked."""
    ws = weeks(rows_by_coin, lookback, hold)
    if not ws:
        return None
    by_year: dict = {}
    for w in ws:
        by_year.setdefault(str(dt.datetime.fromtimestamp(w[0] * DAY, tz=dt.timezone.utc).year), []).append(w)
    return {"lookback": lookback, "hold": hold, "since": ws[0][0] * DAY, "through": ws[-1][0] * DAY,
            **_stats(ws), "recent": _stats(ws[-RECENT_WEEKS:]),
            "years": {y: _stats(v) for y, v in sorted(by_year.items())}}


def ranks_now(rows_by_coin: dict, lookback: int = LOOKBACK) -> dict:
    """Each coin's return over the `lookback` days to its newest close, and its place among the coins that have one:
    {coin: {"r": % return, "pct": 0-100 (100 the strongest), "fifth": 1-5 (5 the top)}}. A coin whose newest close
    is STALE_DAYS behind the list's newest, or with no close `lookback` days before it, is left out; under MIN_COINS
    ranked, none is."""
    closes = {cid: _closes(rows) for cid, rows in (rows_by_coin or {}).items()}
    newest = max((max(c) for c in closes.values() if c), default=None)
    if newest is None:
        return {}
    moves = {}
    for cid, c in closes.items():
        if not c:
            continue
        last = max(c)
        then = c.get(last - lookback)
        if newest - last > STALE_DAYS or then is None:
            continue
        moves[cid] = c[last] / then - 1.0
    if len(moves) < MIN_COINS:
        return {}
    order = sorted(moves, key=lambda cid: (moves[cid], cid))
    n = len(order)
    return {cid: {"r": round(moves[cid] * 100, 2), "pct": round(i / (n - 1) * 100),
                  "fifth": min(FIFTHS, i * FIFTHS // n + 1)} for i, cid in enumerate(order)}
