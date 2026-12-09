"""H3 (docs/AUDIT_2026-12_PLAN.md; the audit's 4.4) for the NFL's counts: does a negative binomial price the half-point
lines of receptions, carries, pass attempts, completions and tackles better than the normal the board prices them on,
held out by season?

The board (engine/betting.prop_p_over) prices receptions, a kicker's points and tackles plus assists on a normal tail
at the half-point (`statmath.prob_over_discrete` is a note on the same normal), carries, attempts and completions on
the plain normal, and touchdowns, interceptions and field goals already on a Poisson. A catch count is whole numbers,
and a normal fitted to one is a different shape in the tails and at the half-points the books hang.

THE TEST, registered 9 December 2026 before the run: nflverse's weekly player stats, regular season. Each player's
game after his third of the season; his projection the mean of his games before it that season (the last LOOKBACK);
his spread the variance the earlier seasons show at that projection (var = a x mean + b x mean^2, fitted by moments
on the earlier seasons only); the same mean and the same spread in both shapes: the normal the board uses, and the
negative binomial with that mean and variance (a Poisson where the variance is not above the mean). Scored at the
three half-point lines around his projection by the log loss of the over, each season judged by the seasons before
it; the paired difference (the normal's less the negative binomial's, a game's lines averaged first) with its 95%
interval. It holds for a market when the negative binomial is better with the interval clear of zero in every judged
season; then that market's pricing moves to it in shadow first, its calibration refit beside it. Only the shape is
tested: the board's own projection and width are not on this file, so this is not the board's own log loss.

Read-only; `python3 homecheck.py shapes` (the cached weekly stats, data/cache/player_stats_<season>.csv). Standard
library only.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

REGISTERED = "2026-12-09"
LOOKBACK = 8
MIN_GAMES = 3
Z95 = 1.96
#: market: (the stat's columns summed, the projection a player needs to be priced, as a book would hang him)
MARKETS = {
    "receptions": (("receptions",), 1.5),
    "rush_att": (("carries",), 5.0),
    "pass_att": (("attempts",), 15.0),
    "pass_cmp": (("completions",), 10.0),
    "tackles_ast": (("def_tackles_solo", "def_tackle_assists"), 3.0),
}


def _f(x) -> float:
    try:
        return float(x or 0.0)
    except (TypeError, ValueError):
        return 0.0


def load(dirs) -> dict:
    """``{season: [row]}`` from every ``player_stats_<season>.csv`` in ``dirs`` (the first copy of a season wins),
    regular season only, each row ``{pid, season, week, <stat columns>}``."""
    cols = sorted({c for cs, _ in MARKETS.values() for c in cs})
    out: dict = {}
    for d in dirs:
        for p in sorted(Path(d).glob("player_stats_*.csv")):
            try:
                season = int(p.stem.rsplit("_", 1)[1])
            except ValueError:
                continue
            if season in out:
                continue
            rows = []
            with p.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if (r.get("season_type") or "REG") != "REG":
                        continue
                    try:
                        week = int(r.get("week") or 0)
                    except ValueError:
                        continue
                    rows.append({"pid": r.get("player_id") or r.get("player_name"), "week": week,
                                 **{c: _f(r.get(c)) for c in cols}})
            out[season] = rows
    return out


def games(rows: list, market: str) -> list:
    """``(projection, actual)`` for every game after a player's MIN_GAMES-th of the season, the projection the mean
    of his last LOOKBACK games before it, kept where it is at least the market's floor."""
    cols, floor = MARKETS[market]
    by: dict = {}
    for r in rows:
        by.setdefault(r["pid"], []).append(r)
    out = []
    for rs in by.values():
        rs.sort(key=lambda r: r["week"])
        vals = [sum(r[c] for c in cols) for r in rs]
        for i in range(MIN_GAMES, len(vals)):
            past = vals[max(0, i - LOOKBACK):i]
            mu = sum(past) / len(past)
            if mu >= floor:
                out.append((mu, vals[i]))
    return out


def fit_var(pairs: list) -> tuple:
    """var = a x mean + b x mean^2 by least squares on the squared misses (no intercept); never below the mean x 0.5."""
    s11 = sum(m * m for m, _ in pairs)
    s12 = sum(m ** 3 for m, _ in pairs)
    s22 = sum(m ** 4 for m, _ in pairs)
    t1 = sum(m * (x - m) ** 2 for m, x in pairs)
    t2 = sum(m * m * (x - m) ** 2 for m, x in pairs)
    det = s11 * s22 - s12 * s12
    if not det:
        return 1.0, 0.0
    return (t1 * s22 - t2 * s12) / det, (s11 * t2 - s12 * t1) / det


def var_at(ab: tuple, mu: float) -> float:
    return max(0.5 * mu, ab[0] * mu + ab[1] * mu * mu, 1e-6)


def p_over_normal(line: float, mu: float, var: float) -> float:
    return 0.5 * (1.0 - math.erf((line - mu) / math.sqrt(2.0 * var)))


def p_over_count(line: float, mu: float, var: float) -> float:
    """P(X > line) for the negative binomial with this mean and variance; a Poisson where var <= mean."""
    k_max = int(math.floor(line))
    if var > mu:
        r = mu * mu / (var - mu)
        p = r / (r + mu)
        pk = math.exp(r * math.log(p))
        cdf = pk
        for k in range(k_max):
            pk *= (k + r) / (k + 1) * (1.0 - p)
            cdf += pk
    else:
        pk = math.exp(-mu)
        cdf = pk
        for k in range(k_max):
            pk *= mu / (k + 1)
            cdf += pk
    return max(0.0, 1.0 - cdf)


def _ll(p: float, y: int) -> float:
    p = min(max(p, 1e-6), 1.0 - 1e-6)
    return -math.log(p if y else 1.0 - p)


def score(pairs: list, ab: tuple) -> dict:
    """The paired log loss at the three half-point lines around each projection: the normal's less the count's."""
    diffs, ll_n, ll_c, lines = [], 0.0, 0.0, 0
    for mu, x in pairs:
        var = var_at(ab, mu)
        base = math.floor(mu) + 0.5
        d = 0.0
        k = 0
        for line in (base - 1.0, base, base + 1.0):
            if line <= 0:
                continue
            y = 1 if x > line else 0
            a = _ll(p_over_normal(line, mu, var), y)
            b = _ll(p_over_count(line, mu, var), y)
            ll_n += a
            ll_c += b
            d += a - b
            k += 1
        if k:
            diffs.append(d / k)
            lines += k
    n = len(diffs)
    if n < 2:
        return {"n": n}
    mean = sum(diffs) / n
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1))
    se = sd / math.sqrt(n)
    return {"n": n, "lines": lines, "normal": ll_n / lines, "count": ll_c / lines, "gain": mean,
            "ci": (mean - Z95 * se, mean + Z95 * se)}


def judge(seasons: dict, market: str) -> list:
    """Each season after the first, judged with the variance fitted on the seasons before it."""
    by = {s: games(rows, market) for s, rows in seasons.items()}
    out = []
    for s in sorted(by):
        earlier = [p for t in by if t < s for p in by[t]]
        if not earlier or not by[s]:
            continue
        ab = fit_var(earlier)
        out.append({"season": s, "ab": ab, **score(by[s], ab)})
    return out


def verdict(js: list) -> str:
    scored = [j for j in js if j.get("n", 0) >= 2]
    if not scored:
        return "not proven yet: no season judged"
    if all(j["ci"][0] > 0 for j in scored):
        return ("holds: the negative binomial prices these half-point lines better in every judged season; move the "
                "market's pricing to it in shadow first, its calibration refit beside it")
    if all(j["ci"][1] < 0 for j in scored):
        return "no: the normal prices them better in every judged season; it stays"
    return "no: not better in every judged season; the normal stays"


def report(dirs=None) -> list:
    if dirs is None:
        dirs = [Path(__file__).resolve().parent.parent / "data" / "cache"]
    seasons = load(dirs)
    out = [f"SHAPES (H3, the NFL's counts, registered {REGISTERED}): the board's normal against a negative binomial of "
           "the same mean and spread, at the three half-point lines around each player's projection (the mean of his "
           "games before it that season), the spread fitted on the seasons before each judged one; the normal's log "
           f"loss less the count's, x1000 (above zero, the count is better). Seasons on file: {sorted(seasons)}. "
           "Nothing on the site changes."]
    if len(seasons) < 2:
        return out + ["  fewer than two seasons of weekly stats on file: nothing to judge"]
    for market in MARKETS:
        js = judge(seasons, market)
        for j in js:
            if j.get("n", 0) < 2:
                continue
            out.append(f"  {market} {j['season']}: games {j['n']:,} · lines {j['lines']:,} · normal {j['normal']:.4f} · "
                       f"count {j['count']:.4f} · gain {1000 * j['gain']:+.2f} ({1000 * j['ci'][0]:+.2f} to "
                       f"{1000 * j['ci'][1]:+.2f}) · var {j['ab'][0]:.2f} x mean + {j['ab'][1]:.3f} x mean^2")
        out.append(f"  {market} THE TEST: {verdict(js)}")
    return out
