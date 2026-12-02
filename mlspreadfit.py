#!/usr/bin/env python3
"""An NFL favourite's moneyline against its own spread, at the closing lines (2 December 2026, measured, not built).

    python3 mlspreadfit.py                          # reads data/cache/games.csv (nflverse's schedule with its closes)
    python3 mlspreadfit.py --csv /some/games.csv

Ethan, 2 December 2026, beside DET ML -245: "let's dive deeper on how we select mostly bets and money line bets. I feel
like our sims could help with those". The sims are played from the market: basketball's, hockey's and baseball's are
set to the market's own win chance, so their count of a side's wins is the market's number back. Football's are set
to the game's spread and total, so a football sim's count of a side's wins is the spread's own win chance, which can
differ from what the moneyline charges. That difference is the one thing the sims could add to a moneyline pick, and
this measures whether it pays, on the closing lines, with no sim needed: the spread's own win chance is fitted here.

THE SPREAD'S CHANCE: a logistic fit of the home side's outright win on the closing spread and the spread scaled by the
closing total (a high total spreads the margins wider), fitted on the seasons before each one it is read on (walk
forward from 2009). THE MONEYLINE'S CHANCE: the two closing prices with the margin taken out. A FAVOURITE'S MONEYLINE
(a Most Likely moneyline is the favourite) is settled at its closing price, a tie returned.

READ, 2009-2026 (4,794 games, each season read by a fit that never saw it):
  * which knows more: neither. Brier 0.20986 for the spread's chance, 0.20988 for the moneyline's own; the two blended
    0.20974; the spread's ahead in 11 seasons of 18.
  * the favourite's moneyline, by what the spread says of it (d, the moneyline's chance less the spread's):
      cheaper than its spread (d below -2 points)   1,048 bets   ROI +0.35%   up in 12 seasons of 18
      within 2 points                               2,936 bets   ROI -3.69%   up in 5 of 18
      dearer than its spread (d above +2 points)      810 bets   ROI -4.32%   up in 5 of 18
      every favourite                               4,794 bets   ROI -2.91%   up in 3 of 18
  * the gap (4.7 points of ROI, each side's standard error about 2.4) is 1.4 standard errors: suggestive, not proven.
    Taking the other side (the side the spread likes more than its moneyline does) wins nothing steady at any size
    (1 to 5 points).
  * favourites by price lose the book's margin at every price, the shortest least: -4.3% at -100 to -130, -3.8% to
    -170, -3.6% to -230, -1.2% to -320, -1.9% beyond.

WHAT IT MEANS FOR THE BOARD: nothing is changed. A football Most Likely moneyline priced dearer than its own spread (the
sims' count of its wins below what its price charges) is the measured weak spot, and our own record says the same of
price (Most Likely priced above our number -1.6%, within it +1.7%, 2 December). A rule from it changes which picks
post, so it is Ethan's to make; this is the evidence. Reads one file; writes nothing.
"""
from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path

FIRST_SEASON = 2006      # the schedule carries closing moneylines from here
FIRST_READ = 2009        # each read season's fit has three seasons or more before it
SPLIT = 0.02             # "cheaper" and "dearer" by more than two points of win chance, set before the first read


def decimal(odds: float) -> float:
    return 1 + (odds / 100 if odds > 0 else 100 / -odds)


def games(path: Path) -> list[dict]:
    out = []
    with path.open(newline="") as fh:
        for r in csv.DictReader(fh):
            try:
                season = int(r["season"])
                hm, am = float(r["home_moneyline"]), float(r["away_moneyline"])
                spread, total, res = float(r["spread_line"]), float(r["total_line"]), float(r["result"])
            except (KeyError, ValueError):
                continue
            if season < FIRST_SEASON or not hm or not am:
                continue
            ih, ia = 1 / decimal(hm), 1 / decimal(am)
            out.append({"season": season, "hm": hm, "am": am, "s": spread, "t": total, "res": res,
                        "p_ml": ih / (ih + ia), "hw": 1.0 if res > 0 else 0.5 if res == 0 else 0.0})
    return out


def features(g: dict) -> tuple[float, float, float]:
    return g["s"], g["s"] * (g["t"] - 44) / 10, 1.0


def fit(train: list[dict]) -> list[float]:
    """The home side's outright win on the spread and the spread by the total: Newton's method, three weights."""
    w = [0.15, 0.0, 0.0]
    for _ in range(25):
        grad = [0.0] * 3
        hess = [[0.0] * 3 for _ in range(3)]
        for g in train:
            f = features(g)
            p = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, f))))
            for i in range(3):
                grad[i] += (g["hw"] - p) * f[i]
                for j in range(3):
                    hess[i][j] += p * (1 - p) * f[i] * f[j]
        m = [hess[i][:] + [grad[i]] for i in range(3)]
        for i in range(3):
            piv = max(range(i, 3), key=lambda k: abs(m[k][i]))
            m[i], m[piv] = m[piv], m[i]
            for k in range(3):
                if k != i:
                    c = m[k][i] / m[i][i]
                    for j in range(i, 4):
                        m[k][j] -= c * m[i][j]
        w = [w[i] + m[i][3] / m[i][i] for i in range(3)]
    return w


def read(rows: list[dict]) -> list[dict]:
    """Every game from FIRST_READ on, with the spread's chance from a fit of the seasons before it."""
    out = []
    for season in sorted({g["season"] for g in rows}):
        if season < FIRST_READ:
            continue
        w = fit([g for g in rows if g["season"] < season])
        for g in rows:
            if g["season"] == season:
                g["p_sp"] = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, features(g)))))
                out.append(g)
    return out


def profit(g: dict, home: bool, odds: float) -> float:
    if g["res"] == 0:
        return 0.0
    return decimal(odds) - 1 if (g["res"] > 0) == home else -1.0


def brier(rows: list[dict], key: str) -> float:
    return sum((g[key] - g["hw"]) ** 2 for g in rows) / len(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", default=str(Path(__file__).resolve().parent / "data" / "cache" / "games.csv"))
    rows = read(games(Path(ap.parse_args().csv)))
    print(f"{len(rows):,} games read, {rows[0]['season']}-{rows[-1]['season']}")
    for g in rows:
        g["p_bl"] = (g["p_ml"] + g["p_sp"]) / 2
    print(f"Brier: spread's chance {brier(rows, 'p_sp'):.5f}, moneyline's own {brier(rows, 'p_ml'):.5f}, "
          f"the two blended {brier(rows, 'p_bl'):.5f}")
    groups: dict = defaultdict(list)
    for g in rows:
        fav_home = g["p_ml"] >= 0.5
        d = (g["p_ml"] - g["p_sp"]) * (1 if fav_home else -1)
        pnl = profit(g, fav_home, g["hm"] if fav_home else g["am"])
        name = "cheaper" if d < -SPLIT else "dearer" if d > SPLIT else "within"
        groups[name].append((g["season"], pnl))
        groups["every favourite"].append((g["season"], pnl))
    for name in ("cheaper", "within", "dearer", "every favourite"):
        v = groups[name]
        by: dict = defaultdict(float)
        for season, pnl in v:
            by[season] += pnl
        mean = sum(p for _, p in v) / len(v)
        sd = math.sqrt(sum((p - mean) ** 2 for _, p in v) / (len(v) - 1))
        print(f"  {name:16s} {len(v):5,d} bets  ROI {100 * mean:+.2f}% (se {100 * sd / math.sqrt(len(v)):.2f})"
              f"  up in {sum(1 for x in by.values() if x > 0)} seasons of {len(by)}")


if __name__ == "__main__":
    main()
