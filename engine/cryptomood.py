"""A COIN'S OWN FEAR & GREED (2026-12-15; the owner: "There should be a fear and greed index for coins").

The market's Fear & Greed index (Alternative.me, on the page since the first crypto release) is one number for the
whole market. This is the same idea for one coin, worked out from that coin's own daily candles only — and each of
its parts is judged against the coin's own last year, so a coin that always swings hard is not "in fear" for
swinging hard, and a quiet coin's jump reads as the jump it is.

THE PARTS, each 0-100, higher greedier:
  momentum    the close against its 30-day average, against how far above or below that average the coin usually
              sits over its year;
  RSI         the 14-day relative strength index itself (already 0-100: 70 and up overbought, 30 and under oversold);
  volatility  the last 14 days' swings against its year's: wild swings are fear, calm is confidence;
  volume      the last week's volume against its month's, signed by the week's move: buying on rising volume is
              greed, selling on rising volume is fear;
  the high    how far the close sits below its 365-day high, against how far it usually does.
"Against its year" is a z-score over the trailing 365 days (today left out), mapped through the normal curve to
0-100; a part needs MIN_WINDOW days of its own history before it counts. The score is the parts' weighted mean, and
a part that cannot be worked out (a coin with no volume, say) leaves the others' weights to carry it.

THE BANDS are the market index's own: 0-24 extreme fear, 25-46 fear, 47-54 neutral, 55-75 greed, 76-100 extreme
greed.

ITS RECORD, pooled over every coin held and every day with a year behind it: what followed each band 7 and 30 days
later — how often the price was higher, and the middle move — beside the same over all days. The days overlap and
cluster (a market-wide fright lands on many coins at once), so the gaps between bands mean more than the decimals.
A summary of each coin's chart; never a forecast.

Pure functions over rows [t, open, high, low, close, volume] of complete UTC days; stdlib only.
"""
from __future__ import annotations

import math
from collections import deque

DAY = 86400
WINDOW = 365                 # the year each part is judged against
MIN_WINDOW = 120             # days of a part's own history before it is scored
MIN_PARTS = 3                # parts a day needs to be scored at all
WEIGHTS = {"mom": 0.25, "rsi": 0.20, "vol": 0.15, "volu": 0.15, "high": 0.25}
BANDS = ((24, "EF", "Extreme fear"), (46, "F", "Fear"), (54, "N", "Neutral"), (75, "G", "Greed"),
         (100, "EG", "Extreme greed"))
HIST_DAYS = 90               # the score's own history kept in a coin's file
HORIZONS = (7, 30)
MIN_DAYS_SHOWN = 30          # a band's record is shown from this many days


def band(score: float) -> tuple:
    """(code, label) of a 0-100 score, on the market index's own bands."""
    for top, code, label in BANDS:
        if score <= top:
            return code, label
    return BANDS[-1][1], BANDS[-1][2]


def _phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


class _Rolling:
    """Mean and standard deviation of the last `n` values pushed, by running sums (O(1) a step)."""

    def __init__(self, n: int):
        self.n, self.q, self.s, self.ss = n, deque(), 0.0, 0.0

    def z(self, x: float):
        """x against the values held (today's is pushed after it is judged); None until MIN_WINDOW are held."""
        k = len(self.q)
        if k < MIN_WINDOW:
            return None
        mean = self.s / k
        var = max(self.ss / k - mean * mean, 0.0)
        return None if var <= 1e-18 else (x - mean) / math.sqrt(var)

    def push(self, x: float) -> None:
        self.q.append(x)
        self.s += x
        self.ss += x * x
        if len(self.q) > self.n:
            old = self.q.popleft()
            self.s -= old
            self.ss -= old * old


def _rsi(closes: list, n: int = 14) -> list:
    """Wilder's RSI at every day (None before it has n moves)."""
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    gain = loss = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        gain += max(d, 0.0)
        loss += max(-d, 0.0)
    gain, loss = gain / n, loss / n
    out[n] = 100.0 if loss == 0 else 100.0 - 100.0 / (1.0 + gain / loss)
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        gain = (gain * (n - 1) + max(d, 0.0)) / n
        loss = (loss * (n - 1) + max(-d, 0.0)) / n
        out[i] = 100.0 if loss == 0 else 100.0 - 100.0 / (1.0 + gain / loss)
    return out


def raw_parts(rows: list) -> list:
    """The five raw measures at every day ({part: value or None}), before they are judged against the coin's year."""
    closes = [float(r[4]) for r in rows]
    # A day with no volume is missing, not a day of none traded: a month holding one has no volume part. Read as 0 (to
    # 16 December 2026), a month with a single week of volume in it put that week at 4.3 times its month (30 / 7).
    vols = [None if r[5] is None else float(r[5]) for r in rows]
    rsi = _rsi(closes)
    out = []
    s30 = 0.0
    v7 = v30 = 0.0
    gaps = 0                                       # days with no volume in the last 30 (the week is inside them)
    peak = deque()                                 # indices of a falling run of closes: the 365-day high in front
    for i, c in enumerate(closes):
        s30 += c
        if i >= 30:
            s30 -= closes[i - 30]
        if vols[i] is None:
            gaps += 1
        else:
            v7 += vols[i]
            v30 += vols[i]
        if i >= 7 and vols[i - 7] is not None:
            v7 -= vols[i - 7]
        if i >= 30:
            if vols[i - 30] is None:
                gaps -= 1
            else:
                v30 -= vols[i - 30]
        while peak and closes[peak[-1]] <= c:
            peak.pop()
        peak.append(i)
        if peak[0] <= i - WINDOW:
            peak.popleft()
        p = {"mom": None, "rsi": rsi[i], "vol": None, "volu": None, "high": None}
        if i >= 29 and s30 > 0 and c > 0:
            p["mom"] = c / (s30 / 30) - 1
        if i >= 14 and all(closes[k] > 0 for k in range(i - 14, i + 1)):
            rets = [math.log(closes[k] / closes[k - 1]) for k in range(i - 13, i + 1)]
            m = sum(rets) / 14
            p["vol"] = math.sqrt(sum((x - m) ** 2 for x in rets) / 14)
        if i >= 29 and not gaps and v7 > 0 and v30 > 0 and closes[i - 7] > 0:
            move = c / closes[i - 7] - 1
            sign = 1 if move > 0 else -1 if move < 0 else 0
            p["volu"] = ((v7 / 7) / (v30 / 30) - 1) * sign
        top = closes[peak[0]]
        if top > 0:
            p["high"] = c / top - 1
        out.append(p)
    return out


def scores(rows: list) -> list:
    """[t, score, {part: 0-100}] for every day that has MIN_PARTS parts scored; parts judged against the trailing
    WINDOW days of their own values (today's left out of its own yardstick)."""
    raw = raw_parts(rows)
    roll = {k: _Rolling(WINDOW) for k in ("mom", "vol", "volu", "high")}
    out = []
    for i, p in enumerate(raw):
        parts = {}
        for k, r in roll.items():
            x = p[k]
            if x is None:
                continue
            z = r.z(x)
            r.push(x)
            if z is None:
                continue
            v = _phi(z) * 100.0
            parts[k] = 100.0 - v if k == "vol" else v
        if p["rsi"] is not None and any(k in parts for k in ("mom", "high")):
            parts["rsi"] = p["rsi"]
        if len(parts) < MIN_PARTS:
            continue
        w = sum(WEIGHTS[k] for k in parts)
        score = sum(WEIGHTS[k] * v for k, v in parts.items()) / w
        out.append([rows[i][0], round(score, 1), {k: int(round(v)) for k, v in parts.items()}])
    return out


def summary(rows: list):
    """A coin's mood today — score, band, parts — its score a week ago, and its last HIST_DAYS days of scores."""
    s = scores(rows)
    if not s:
        return None
    t, score, parts = s[-1]
    code, label = band(score)
    week = next((sc for tt, sc, _ in reversed(s) if tt <= t - 7 * DAY), None)
    return {"day": t, "score": score, "band": code, "label": label, "parts": parts,
            "week_ago": week, "hist": [[tt, sc] for tt, sc, _ in s[-HIST_DAYS:]]}


def _stats(moves: list):
    if len(moves) < MIN_DAYS_SHOWN:
        return {"n": len(moves)}
    ordered = sorted(moves)
    k = len(ordered)
    mid = ordered[k // 2] if k % 2 else (ordered[k // 2 - 1] + ordered[k // 2]) / 2
    return {"n": k, "up": round(sum(1 for m in moves if m > 0) / k, 3), "mid": round(mid * 100, 2)}


def record(rows_by_coin: dict, horizons: tuple = HORIZONS) -> dict:
    """Pooled over every coin and scored day: for each horizon, each band's {n, up (share higher), mid (middle move,
    %)} and the same over all days ("all"); a band under MIN_DAYS_SHOWN days carries its count only. A move needs
    its end day exactly `h` days on (a gap in the closes leaves that day out)."""
    acc = {h: {code: [] for _, code, _ in BANDS} for h in horizons}
    every = {h: [] for h in horizons}
    coins = 0
    for rows in rows_by_coin.values():
        s = scores(rows)
        if not s:
            continue
        coins += 1
        at = {r[0]: i for i, r in enumerate(rows)}
        for t, score, _ in s:
            i = at[t]
            code = band(score)[0]
            for h in horizons:
                j = i + h
                if j >= len(rows) or rows[j][0] - t != h * DAY or not rows[i][4]:
                    continue
                m = rows[j][4] / rows[i][4] - 1
                acc[h][code].append(m)
                every[h].append(m)
    out = {"coins": coins}
    for h in horizons:
        out[str(h)] = {code: _stats(ms) for code, ms in acc[h].items()}
        out[str(h)]["all"] = _stats(every[h])
    return out
