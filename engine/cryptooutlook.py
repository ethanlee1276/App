"""The crypto outlook: the chance a coin is higher in a day, a week, a month and a year, and the range it is likely to
trade in — every number a frequency the coins' own history measured, and every one tested on years it never saw.

The owner, 15 December 2026: "we can do a quote-unquote game report or report for each coin that can refresh every
single day with a new report. Or just like to have like a daily outlook where we think a coin's going, using all the
metrics together to figure out where we think the price could be headed that day, that week, that month, that year".

THE MODEL is the sports model's discipline applied to price history, not a forecast dressed up:

  * Each day of each coin's history is described by two things the outlook can know that morning: the six chart
    signals of engine/cryptoread (how many point up, net of those pointing down: −6 to +6) and the market's own
    trend (Bitcoin above or below its 200-day average — coins move together, and a coin's setup means one thing in
    a rising market and another in a falling one).
  * For each horizon, the outlook is how often days described the same way were followed by a higher price, pooled
    over every coin, shrunk toward the plain base rate (how often any day was) by SHRINK days' worth of weight, so a
    thin cell says little.
  * The ranges: a day's move divided by the coin's own recent volatility (30 days of daily moves) is close to the
    same shape for every coin; its 5th, 25th, 75th and 95th percentiles, scaled back by today's volatility and the
    horizon, are the 50% and 90% ranges.
  * THE RECORD is walk-forward: each calendar year is predicted from the tables of the years before it only, and
    scored with the Brier score against the base rate's (skill = 1 − ours/base's), with a hit rate on the days the
    outlook leaned a way, a calibration table, and how often the ranges held. Consecutive days' windows overlap, so
    the counts are days, not independent calls, and the page says so.
  * The year is told apart: a year's windows overlap so heavily that a decade of Bitcoin is about ten independent
    looks, so the year outlook carries the number of distinct years it rests on, and the page calls it thin.

Streaming and aggregated (counts per year and cell, histograms of the scaled moves), so a decade of a few hundred
coins costs seconds and megabytes, not minutes and gigabytes. Standard library only.
"""

from __future__ import annotations

import datetime as _dt
import math

from . import cryptoread as R

DAY = 86400
HORIZONS = (1, 7, 30, 365)
#: Horizons that get a range (a year's range scaled from a month's volatility means nothing).
RANGED = (1, 7, 30)
#: Days of weight the base rate carries against a cell's own count.
SHRINK = 200
#: The scaled-move histogram: bins of BIN_W from −Z_MAX to +Z_MAX, the tails clamped into the end bins.
Z_MAX = 8.0
BIN_W = 0.05
NBINS = int(2 * Z_MAX / BIN_W)
#: Calibration buckets for the record: predicted chances grouped five points wide.
CAL_W = 0.05


def _year(t: int) -> int:
    return _dt.datetime.utcfromtimestamp(int(t)).year


def _bin(z: float) -> int:
    return min(NBINS - 1, max(0, int((z + Z_MAX) / BIN_W)))


def regime_by_day(btc_rows: list) -> dict:
    """{unix day: True when Bitcoin closed above its 200-day average that day}."""
    if not btc_rows:
        return {}
    s = R.Series(btc_rows)
    return {int(s.t[i] // DAY): s.close[i] > s.sma200[i] for i in range(len(s)) if s.sma200[i] is not None}


def _cell(score: int, regime) -> str:
    return f"{score}|{'u' if regime else 'd'}"


class Tables:
    """Counts per horizon, year and cell; scaled-move histograms per horizon and year."""

    def __init__(self):
        self.cells = {h: {} for h in HORIZONS}          # h -> year -> cell -> [n, ups]
        self.hist = {h: {} for h in RANGED}              # h -> year -> [bin counts]
        # The same, for the windows that close in the year after the one they start in (the record's seam, below).
        self.spill = {h: {} for h in HORIZONS}          # h -> start year -> cell -> [n, ups]
        self.hspill = {h: {} for h in RANGED}            # h -> start year -> [bin counts]
        self.coins = set()

    def add_coin(self, cid: str, rows: list, regime: dict) -> None:
        if len(rows) < R.FULL_HISTORY + 1:
            return
        s = R.Series(rows)
        closes = s.close
        n = len(s)
        used = False
        for i in range(R.FULL_HISTORY - 1, n - 1):
            net, votes = R.score_at(s, i)
            if votes < 6:
                continue
            day = int(s.t[i] // DAY)
            reg = regime.get(day)
            if reg is None:
                continue
            cell = _cell(net, reg)
            yr = _year(s.t[i])
            sd = None
            for h in HORIZONS:
                j = i + h
                if j >= n or s.t[j] - s.t[i] != h * DAY:
                    continue
                move = closes[j] / closes[i] - 1
                if move == 0:
                    continue
                c = self.cells[h].setdefault(yr, {}).setdefault(cell, [0, 0])
                c[0] += 1
                c[1] += move > 0
                late = _year(s.t[j]) > yr                    # closes in the next year: not known on its 1 January
                if late:
                    c = self.spill[h].setdefault(yr, {}).setdefault(cell, [0, 0])
                    c[0] += 1
                    c[1] += move > 0
                used = True
                if h in RANGED:
                    if sd is None:
                        sd = R.daily_vol(closes, i) or 0.0
                    if sd > 0:
                        z = math.log(closes[j] / closes[i]) / (sd * math.sqrt(h))
                        hy = self.hist[h].setdefault(yr, [0] * NBINS)
                        hy[_bin(z)] += 1
                        if late:
                            self.hspill[h].setdefault(yr, [0] * NBINS)[_bin(z)] += 1
        if used:
            self.coins.add(cid)

    # -- reading the tables ----------------------------------------------------------------------------------------
    def _pool(self, h: int, before: int | None = None) -> tuple:
        """({cell: [n, ups]}, base [n, ups]) over every year, or every year before `before`."""
        cells: dict = {}
        base = [0, 0]
        for yr, by_cell in self.cells[h].items():
            if before is not None and yr >= before:
                continue
            for cell, (n, u) in by_cell.items():
                c = cells.setdefault(cell, [0, 0])
                c[0] += n
                c[1] += u
                base[0] += n
                base[1] += u
        return cells, base

    def _hist(self, h: int, before: int | None = None) -> list:
        out = [0] * NBINS
        for yr, counts in self.hist[h].items():
            if before is not None and yr >= before:
                continue
            for k, v in enumerate(counts):
                out[k] += v
        return out

    def _known(self, h: int, yr: int) -> tuple:
        """_pool as it stood on 1 January of `yr`: the windows that had closed by then. Those that started before it
        less the last h days of the year before, whose close falls inside `yr`.

        THE WALK-FORWARD'S SEAM (16 December 2026): the record predicted each year from every window that STARTED
        before it, whenever it closed. For the year ahead that is the whole of the year before, every one of its
        windows closing inside the year being scored; for the month, its last 30 days. On synthetic data the year
        row's "right" read 58% where the strict count read 43%. The page says each year was predicted from the years
        before it only, and now it is."""
        cells, base = self._pool(h, before=yr)
        for cell, (n, u) in (self.spill[h].get(yr - 1) or {}).items():
            c = cells.setdefault(cell, [0, 0])
            c[0] -= n
            c[1] -= u
            base[0] -= n
            base[1] -= u
        return cells, base

    def _known_hist(self, h: int, yr: int) -> list:
        out = self._hist(h, before=yr)
        for k, v in enumerate(self.hspill[h].get(yr - 1) or []):
            out[k] -= v
        return out

    @staticmethod
    def chance(cell_counts, base) -> float | None:
        if not base[0]:
            return None
        p0 = base[1] / base[0]
        n, u = cell_counts or (0, 0)
        return (u + SHRINK * p0) / (n + SHRINK)

    @staticmethod
    def quantiles(hist: list, qs=(0.05, 0.25, 0.5, 0.75, 0.95)) -> list | None:
        total = sum(hist)
        if total < 100:
            return None
        out, run, k = [], 0, 0
        for q in qs:
            target = q * total
            while k < NBINS and run + hist[k] < target:
                run += hist[k]
                k += 1
            # inside bin k: interpolate
            within = (target - run) / hist[k] if k < NBINS and hist[k] else 0.0
            out.append(-Z_MAX + (k + within) * BIN_W)
        return out

    # -- the outlook for one coin today --------------------------------------------------------------------------
    def outlook(self, rows: list, regime: dict) -> dict | None:
        """Today's outlook for a coin whose candles (complete days) are `rows`, or None without the history."""
        if len(rows) < R.FULL_HISTORY:
            return None
        s = R.Series(rows)
        i = len(s) - 1
        net, votes = R.score_at(s, i)
        reg = regime.get(int(s.t[i] // DAY))
        if votes < 6 or reg is None:
            return None
        cell = _cell(net, reg)
        price = s.close[i]
        sd = R.daily_vol(s.close, i)
        out = {"as_of": s.t[i], "price": price, "score": net, "btc_up": bool(reg), "h": {}}
        for h in HORIZONS:
            cells, base = self._pool(h)
            p = self.chance(cells.get(cell), base)
            if p is None:
                continue
            n = (cells.get(cell) or [0, 0])[0]
            row = {"p": round(p, 4), "n": n, "base": round(base[1] / base[0], 4)}
            if h == 365:
                row["years"] = len([yr for yr, by in self.cells[h].items() if cell in by])
            if h in RANGED and sd:
                q = self.quantiles(self._hist(h))
                if q:
                    w = sd * math.sqrt(h)
                    q05, q25, q50, q75, q95 = (price * math.exp(z * w) for z in q)
                    row.update({"lo90": _px(q05), "lo50": _px(q25), "mid": _px(q50), "hi50": _px(q75), "hi90": _px(q95)})
            out["h"][str(h)] = row
        return out

    # -- the record: every year predicted from the years before it --------------------------------------------------
    def record(self) -> dict:
        out = {"coins": len(self.coins), "by_h": {}}
        for h in HORIZONS:
            years = sorted(self.cells[h])
            if len(years) < 2:
                continue
            brier = brier0 = 0.0
            n_all = hits = calls = fixed_hits = 0
            ups = [0, 0]                                   # [days the outlook leaned higher, of them higher]
            downs = [0, 0]                                 # [days it leaned lower, of them lower]
            cal: dict = {}
            tested = []
            for yr in years[1:]:
                prior, base = self._known(h, yr)
                if not base[0]:
                    continue
                p0 = base[1] / base[0]
                tested.append(yr)
                for cell, (n, u) in self.cells[h][yr].items():
                    p = self.chance(prior.get(cell), base)
                    brier += u * (p - 1) ** 2 + (n - u) * p ** 2
                    brier0 += u * (p0 - 1) ** 2 + (n - u) * p0 ** 2
                    n_all += n
                    # The yardstick: the fixed guess the years before favoured ("higher" every day, or "lower").
                    fixed_hits += u if p0 >= 0.5 else n - u
                    if p > 0.5:
                        calls += n
                        hits += u
                        ups[0] += n
                        ups[1] += u
                    elif p < 0.5:
                        calls += n
                        hits += n - u
                        downs[0] += n
                        downs[1] += n - u
                    b = round(math.floor(p / CAL_W) * CAL_W + CAL_W / 2, 3)
                    c = cal.setdefault(b, [0, 0])
                    c[0] += n
                    c[1] += u
            if not n_all:
                continue
            row = {"days": n_all, "years": [tested[0], tested[-1]], "brier": round(brier / n_all, 5),
                   "brier_base": round(brier0 / n_all, 5),
                   "skill": round(1 - brier / brier0, 4) if brier0 else None,
                   "calls": calls, "hit_rate": round(hits / calls, 4) if calls else None,
                   "fixed_rate": round(fixed_hits / n_all, 4),
                   "up_calls": ups[0], "up_right": round(ups[1] / ups[0], 4) if ups[0] else None,
                   "down_calls": downs[0], "down_right": round(downs[1] / downs[0], 4) if downs[0] else None,
                   "calibration": [[b, n, round(u / n, 4)] for b, (n, u) in sorted(cal.items()) if n >= 50]}
            if h in RANGED:
                inside50 = inside90 = total = 0
                for yr in years[1:]:
                    q = self.quantiles(self._known_hist(h, yr))
                    cur = self.hist[h].get(yr)
                    if not q or not cur:
                        continue
                    lo90, lo50, _mid, hi50, hi90 = (_bin(z) for z in q)
                    total += sum(cur)
                    inside50 += sum(cur[lo50:hi50 + 1])
                    inside90 += sum(cur[lo90:hi90 + 1])
                if total:
                    row["held50"] = round(inside50 / total, 4)
                    row["held90"] = round(inside90 / total, 4)
            if h == 365:
                row["thin"] = True
            out["by_h"][str(h)] = row
        return out


def _px(v):
    a = abs(v)
    return round(v, 2 if a >= 100 else 4 if a >= 1 else 8)


def build(stores: dict, btc_rows: list) -> Tables:
    """The tables over every coin's complete daily rows ({coin: rows})."""
    regime = regime_by_day(btc_rows)
    t = Tables()
    for cid, rows in stores.items():
        t.add_coin(cid, rows, regime)
    return t


def to_json(t: Tables) -> dict:
    return {"cells": {str(h): {str(y): c for y, c in by.items()} for h, by in t.cells.items()},
            "hist": {str(h): {str(y): c for y, c in by.items()} for h, by in t.hist.items()},
            "spill": {str(h): {str(y): c for y, c in by.items()} for h, by in t.spill.items()},
            "hspill": {str(h): {str(y): c for y, c in by.items()} for h, by in t.hspill.items()},
            "coins": sorted(t.coins)}


def from_json(doc: dict) -> Tables:
    t = Tables()
    for h, by in (doc.get("cells") or {}).items():
        if int(h) in t.cells:
            t.cells[int(h)] = {int(y): c for y, c in by.items()}
    for h, by in (doc.get("hist") or {}).items():
        if int(h) in t.hist:
            t.hist[int(h)] = {int(y): c for y, c in by.items()}
    for key, into in (("spill", t.spill), ("hspill", t.hspill)):        # absent in a copy cached before them
        for h, by in (doc.get(key) or {}).items():
            if int(h) in into:
                into[int(h)] = {int(y): c for y, c in by.items()}
    t.coins = set(doc.get("coins") or [])
    return t


# --- the live record: every day's outlooks kept, and graded when their horizon has passed ------------------------
def log_lines(date: str, views: dict) -> list:
    """The day's outlooks as log lines, one a coin: {"d": date, "c": coin, "t": the candle day it read, "x": its
    close, "h": {horizon: [chance, base rate, the report's lean, lo90, lo50, hi50, hi90]}}. `views` is {coin:
    (outlook, the report's horizon tiles)}."""
    out = []
    for cid, (o, tiles) in sorted(views.items()):
        if not o:
            continue
        leans = {t["h"]: t.get("lean") for t in tiles or []}
        h = {}
        for key, row in (o.get("h") or {}).items():
            h[key] = [row.get("p"), row.get("base"), leans.get(key), row.get("lo90"), row.get("lo50"),
                      row.get("hi50"), row.get("hi90")]
        out.append({"d": date, "c": cid, "t": int(o["as_of"]), "x": o["price"], "h": h})
    return out


def live_record(lines: list, closes: dict) -> dict:
    """Grade every logged outlook whose horizon has passed: `closes` is {coin: {unix day: close}}. A day's outlook
    at horizon h is graded on the close h days after the candle it read. Only what was logged is graded — nothing
    is back-filled — so the live record starts the day the log did."""
    by_h: dict = {}
    first = None
    for ln in lines:
        cc = closes.get(ln.get("c")) or {}
        day0 = int(ln["t"]) // DAY
        for key, row in (ln.get("h") or {}).items():
            p, base, lean, lo90, lo50, hi50, hi90 = (list(row) + [None] * 7)[:7]
            end = cc.get(day0 + int(key))
            if end is None or p is None or not ln.get("x"):
                continue
            up = end > ln["x"]
            if end == ln["x"]:
                continue
            first = ln["d"] if first is None or ln["d"] < first else first
            g = by_h.setdefault(key, {"n": 0, "brier": 0.0, "brier_base": 0.0, "right": 0, "called": 0,
                                      "leans": 0, "lean_right": 0, "r50": 0, "in50": 0, "r90": 0, "in90": 0})
            g["n"] += 1
            g["brier"] += (p - up) ** 2
            g["brier_base"] += ((base if base is not None else 0.5) - up) ** 2
            if p != 0.5:
                g["called"] += 1
                g["right"] += (p > 0.5) == up
            if lean in ("up", "down"):
                g["leans"] += 1
                g["lean_right"] += (lean == "up") == up
            if lo50 is not None and hi50 is not None:
                g["r50"] += 1
                g["in50"] += lo50 <= end <= hi50
            if lo90 is not None and hi90 is not None:
                g["r90"] += 1
                g["in90"] += lo90 <= end <= hi90
    out = {"since": first, "by_h": {}}
    for key, g in by_h.items():
        out["by_h"][key] = {
            "n": g["n"], "brier": round(g["brier"] / g["n"], 5), "brier_base": round(g["brier_base"] / g["n"], 5),
            "skill": round(1 - g["brier"] / g["brier_base"], 4) if g["brier_base"] else None,
            "hit_rate": round(g["right"] / g["called"], 4) if g["called"] else None,
            "leans": g["leans"], "lean_right": round(g["lean_right"] / g["leans"], 4) if g["leans"] else None,
            "held50": round(g["in50"] / g["r50"], 4) if g["r50"] else None,
            "held90": round(g["in90"] / g["r90"], 4) if g["r90"] else None,
        }
    return out
