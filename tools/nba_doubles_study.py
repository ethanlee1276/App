"""Double-doubles and triple-doubles: which chance model reads them best (research only; the site does not run this).

The NBA's Long Shots grow a second market (engine/nbadoubles): a player to record a double-double or a triple-double,
taken only at +300 and longer. A pick there is our chance against the price, so the chance has to be honest in the
long-shot range — a 12% double-double read that lands 7% of the time is every pick a loser at +500. This measures
three ways of turning a player's projection into that chance, each fitted on the seasons before the last and scored
on the last, which the fit never saw:

  * INDEPENDENT: each stat's chance of 10 or more from its own count curve (negative binomial at the projection),
    the stats treated as unrelated;
  * MINUTES MIXTURE: the same curves drawn at each of his recent games' minutes (scaled to the projected minutes),
    so a big-minutes night lifts every stat at once — the correlation a box score shows;
  * GAME MIXTURE: each of his recent games' own stat line pulled toward the projection by a measured share (lambda)
    and the curve drawn around it, so a night when he rebounds and passes together is read as a kind of night he has.

The data: ESPN's player box scores (the public hoopR files, `player_box_<season>.csv`), regular season only, every
game he played. The projection is the board's shape: his per-minute rate over his earlier games this season (last
season at half weight), times his minutes. Constants are chosen on the training seasons and the score is the last
season, scored as log loss and Brier, with the calibration table across the long-shot range.

Usage: python3 -I tools/nba_doubles_study.py player_box_2022.csv player_box_2023.csv ... (oldest first)
"""
from __future__ import annotations

import csv
import math
import sys

import numpy as np

STATS = ("points", "rebounds", "assists", "steals", "blocks")
MIX = 3                  # the first three stats are mixed; steals and blocks stay independent (a 10 is rare)
THIS_N = 20              # his earlier games this season read
LAST_N = 20              # and last season's last games
LAST_W = 0.5             # last season at half weight
DECAY = 0.95             # each game back weighs this much of the one after it
MIN_GAMES = 5            # earlier games this season a player-game needs to be scored
THRESH = 10
#: The game mixture's shares tried (the training seasons choose).
LAMBDAS = (0.25, 0.5, 0.75, 0.85, 1.0)


def load(paths: list) -> dict:
    """{athlete: [(season, date, minutes, pts, reb, ast, stl, blk)]} in date order."""
    by: dict = {}
    for path in paths:
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                if row.get("season_type") != "2" or row.get("did_not_play") == "true":
                    continue
                try:
                    m = float(row.get("minutes") or 0.0)
                except ValueError:
                    continue
                if m <= 0:
                    continue
                try:
                    vals = tuple(float(row.get(k) or 0.0) for k in STATS)
                    season = int(row["season"])
                except (ValueError, KeyError):
                    continue
                by.setdefault(row["athlete_id"], []).append((season, row["game_date"], m) + vals)
    for games in by.values():
        games.sort(key=lambda g: g[1])
    return by


def build(by: dict) -> dict:
    """Per player-game: the history matrix (minutes and stats of earlier games), weights, and the outcome."""
    G = THIS_N + LAST_N
    rows_w, rows_m, rows_x, season_of, out_dd, out_td, act = [], [], [], [], [], [], []
    for games in by.values():
        by_season: dict = {}
        for g in games:
            by_season.setdefault(g[0], []).append(g)
        for season, cur in by_season.items():
            prev = by_season.get(season - 1) or []
            last = prev[-LAST_N:][::-1]
            for i in range(MIN_GAMES, len(cur)):
                this = cur[max(0, i - THIS_N):i][::-1]
                w = np.zeros(G)
                m = np.zeros(G)
                x = np.zeros((G, len(STATS)))
                for a, g in enumerate(this):
                    w[a] = DECAY ** a
                    m[a] = g[2]
                    x[a] = g[3:]
                for a, g in enumerate(last):
                    w[THIS_N + a] = LAST_W * DECAY ** (len(this) + a)
                    m[THIS_N + a] = g[2]
                    x[THIS_N + a] = g[3:]
                t = cur[i]
                tens = sum(1 for v in t[3:] if v >= THRESH)
                rows_w.append(w)
                rows_m.append(m)
                rows_x.append(x)
                season_of.append(season)
                out_dd.append(1.0 if tens >= 2 else 0.0)
                out_td.append(1.0 if tens >= 3 else 0.0)
                act.append(t[3:])
    return {"w": np.array(rows_w), "m": np.array(rows_m), "x": np.array(rows_x),
            "season": np.array(season_of), "dd": np.array(out_dd), "td": np.array(out_td),
            "act": np.array(act)}


def nb_coef(r: float, top: int = THRESH) -> np.ndarray:
    """C(x+r-1, x) for x = 0..top-1."""
    return np.array([math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) for k in range(top)])


def tail(mu: np.ndarray, r: float | None) -> np.ndarray:
    """P(X >= THRESH) for X negative binomial with mean ``mu`` and size ``r`` (None: Poisson)."""
    mu = np.maximum(mu, 1e-9)
    if r is None:
        term = np.exp(-mu)
        cdf = term.copy()
        for k in range(1, THRESH):
            term = term * mu / k
            cdf = cdf + term
        return np.clip(1.0 - cdf, 0.0, 1.0)
    c = nb_coef(r)
    p = r / (r + mu)
    q = 1.0 - p
    base = p ** r
    cdf = np.zeros_like(mu)
    qk = np.ones_like(mu)
    for k in range(THRESH):
        cdf = cdf + c[k] * base * qk
        qk = qk * q
    return np.clip(1.0 - cdf, 0.0, 1.0)


def at_least(ps: list, k: int) -> np.ndarray:
    """P(at least k of independent events), each event's chance an array of one shape."""
    dist = [np.ones_like(ps[0])] + [np.zeros_like(ps[0]) for _ in ps]
    for p in ps:
        for j in range(len(ps), 0, -1):
            dist[j] = dist[j] * (1 - p) + dist[j - 1] * p
        dist[0] = dist[0] * (1 - p)
    return sum(dist[k:])


def projection(d: dict) -> tuple:
    """(projected minutes, per-stat projection, his weighted mean line) — the board's shape."""
    w, m, x = d["w"], d["m"], d["x"]
    sw = w.sum(1)
    mbar = (w * m).sum(1) / sw
    rate = (w[:, :, None] * x).sum(1) / np.maximum((w * m).sum(1), 1e-9)[:, None]
    mu = rate * mbar[:, None]
    xbar = (w[:, :, None] * x).sum(1) / sw[:, None]
    return mbar, mu, xbar


def p_independent(d: dict, r: tuple) -> tuple:
    _mbar, mu, _xbar = projection(d)
    ps = [tail(mu[:, k], r[k]) for k in range(len(STATS))]
    return at_least(ps, 2), at_least(ps, 3)


def p_mixture(d: dict, r: tuple, lam: float | None) -> tuple:
    """lam None: the minutes mixture; a number: the game mixture at that share."""
    w, m, x = d["w"], d["m"], d["x"]
    mbar, mu, xbar = projection(d)
    sw = w.sum(1)
    if lam is None:
        s = m / np.maximum(mbar, 1e-9)[:, None]
        mus = [mu[:, k][:, None] * s for k in range(MIX)]
    else:
        mus = [np.maximum(mu[:, k][:, None] + lam * (x[:, :, k] * (mu[:, k] / np.maximum(xbar[:, k], 1e-9))[:, None]
                                                     - mu[:, k][:, None]), 0.0) for k in range(MIX)]
    ps = [tail(mus[k], r[k]) for k in range(MIX)]
    rest = [np.broadcast_to(tail(mu[:, k], r[k])[:, None], ps[0].shape) for k in range(MIX, len(STATS))]
    dd = (at_least(ps + rest, 2) * w).sum(1) / sw
    td = (at_least(ps + rest, 3) * w).sum(1) / sw
    return dd, td


def score(p: np.ndarray, y: np.ndarray) -> tuple:
    q = np.clip(p, 1e-4, 1 - 1e-4)
    ll = -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))
    return ll, np.mean((p - y) ** 2)


def calib(p: np.ndarray, y: np.ndarray, edges=(0, .02, .05, .10, .15, .20, .25, .35, .5, 1.0)) -> list:
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (p >= lo) & (p < hi)
        n = int(sel.sum())
        if n:
            out.append((f"{lo:.0%}-{hi:.0%}", n, float(p[sel].mean()), float(y[sel].mean())))
    return out


def sub(d: dict, sel: np.ndarray) -> dict:
    return {k: v[sel] for k, v in d.items()}


def fit_r(d: dict, k: int, lam, grid=(None, 40.0, 20.0, 12.0, 8.0, 5.0, 3.5, 2.5)) -> float | None:
    """The size whose curve (in the chosen mixture) best reads the stat itself on the training games."""
    w, m, x = d["w"], d["m"], d["x"]
    mbar, mu, xbar = projection(d)
    sw = w.sum(1)
    y = d["act"][:, k]
    if lam is None:
        mus = mu[:, k][:, None] * (m / np.maximum(mbar, 1e-9)[:, None]) if k < MIX else mu[:, k][:, None]
    elif lam == "flat":
        mus = mu[:, k][:, None]
    else:
        mus = (np.maximum(mu[:, k][:, None] + lam * (x[:, :, k] * (mu[:, k] / np.maximum(xbar[:, k], 1e-9))[:, None]
                                                     - mu[:, k][:, None]), 0.0) if k < MIX else mu[:, k][:, None])
    best, best_ll = None, None
    for r in grid:
        mu_ = np.maximum(mus, 1e-6)
        if r is None:
            lp = y[:, None] * np.log(mu_) - mu_ - np.array([math.lgamma(v + 1) for v in y])[:, None]
        else:
            lg = np.frompyfunc(lambda v: math.lgamma(v + r) - math.lgamma(r) - math.lgamma(v + 1), 1, 1)
            coef = lg(y).astype(float)
            lp = coef[:, None] + r * np.log(r / (r + mu_)) + y[:, None] * np.log(mu_ / (r + mu_))
        if mus.shape[1] == 1:
            ll = -np.mean(lp[:, 0])
        else:
            mx = lp.max(1, keepdims=True)
            ll = -np.mean(mx[:, 0] + np.log((np.exp(lp - mx) * w).sum(1) / sw))
        if best_ll is None or ll < best_ll:
            best, best_ll = r, ll
    return best


def main(paths: list) -> None:
    by = load(paths)
    d = build(by)
    seasons = sorted(set(d["season"].tolist()))
    test_season = seasons[-1]
    train = sub(d, d["season"] != test_season)
    test = sub(d, d["season"] == test_season)
    print(f"player-games: train {len(train['dd'])} ({seasons[:-1]}), test {len(test['dd'])} ({test_season})")
    print(f"base rates (test): double-double {test['dd'].mean():.4f}, triple-double {test['td'].mean():.4f}")
    results = []
    # Independent, each stat's size fitted on its own curve.
    r_ind = tuple(fit_r(train, k, "flat") for k in range(len(STATS)))
    print("independent sizes:", r_ind)
    results.append(("independent", r_ind, None))
    r_min = tuple(fit_r(train, k, None) if k < MIX else r_ind[k] for k in range(len(STATS)))
    print("minutes-mixture sizes:", r_min)
    results.append(("minutes mixture", r_min, None))
    for lam in LAMBDAS:
        r_g = tuple(fit_r(train, k, lam) if k < MIX else r_ind[k] for k in range(len(STATS)))
        print(f"game mixture {lam} sizes:", r_g)
        results.append((f"game mixture {lam}", r_g, lam))
    for name, r, lam in results:
        for label, part in (("train", train), ("test", test)):
            if name == "independent":
                dd, td = p_independent(part, r)
            elif name == "minutes mixture":
                dd, td = p_mixture(part, r, None)
            else:
                dd, td = p_mixture(part, r, lam)
            ll_dd, br_dd = score(dd, part["dd"])
            ll_td, br_td = score(td, part["td"])
            print(f"{name:18s} {label:5s} DD ll {ll_dd:.5f} brier {br_dd:.5f} | TD ll {ll_td:.5f} brier {br_td:.6f}")
            if label == "test":
                print("   DD calibration (bin, n, said, scored):",
                      [(b, n, round(s, 4), round(o, 4)) for b, n, s, o in calib(dd, part["dd"])])
                print("   TD calibration (bin, n, said, scored):",
                      [(b, n, round(s, 4), round(o, 4)) for b, n, s, o in calib(td, part["td"])])
    # The two best readers blended: the minutes mixture and the game mixture at 0.75, half each.
    named = {name: (r, lam) for name, r, lam in results}
    for label, part in (("train", train), ("test", test)):
        dm, tm = p_mixture(part, named["minutes mixture"][0], None)
        dg, tg = p_mixture(part, named["game mixture 0.75"][0], 0.75)
        dd, td = (dm + dg) / 2, (tm + tg) / 2
        ll_dd, br_dd = score(dd, part["dd"])
        ll_td, br_td = score(td, part["td"])
        print(f"{'blend':18s} {label:5s} DD ll {ll_dd:.5f} brier {br_dd:.5f} | TD ll {ll_td:.5f} brier {br_td:.6f}")
        if label == "test":
            print("   DD calibration (bin, n, said, scored):",
                  [(b, n, round(s, 4), round(o, 4)) for b, n, s, o in calib(dd, part["dd"])])
            print("   TD calibration (bin, n, said, scored):",
                  [(b, n, round(s, 4), round(o, 4)) for b, n, s, o in calib(td, part["td"])])


if __name__ == "__main__":
    main(sys.argv[1:])
