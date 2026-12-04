#!/usr/bin/env python3
"""A back's snap share, moving, against the board's base for his carries — measured (step AJD).

    python3 roletrendfit.py                        # 2022-2026 from data/cache
    python3 roletrendfit.py --dir /some/folder     # older seasons' files (player_stats_YYYY.csv, snap_counts_YYYY.csv)

Ethan, 29 November 2026: "create new ideas that could help select better picks". A back's role does not drift, it
jumps: a new starter, a committee that tilts, a veteran phased out. The book moves his carries line the week it
happens; the board's base is his form (engine/form, his own last season where engine/carry applies, the defence step:
qbscriptfit.py's base), which takes weeks to believe a jump.

THE MOVE, engine/roletrend's own (`moves`): his share of the offensive snaps in the last game he played, less his
average over the three games he played before it (nflverse snap counts), knowable the week of the game.

WHAT THIS PRINTS, per season: actual carries over the base for backs whose share rose by roletrend.MOVE or more, held
about level, and fell by MOVE or more; then the slope (carries × (1 + slope × move), within ±15%) sized by the
house's one-standard-error rule on three of 2022-2025 and scored on the fourth, and on every other season at the
size fitted on all four. Reads data/cache (and --dir); writes nothing.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import carry as C                                    # noqa: E402
from engine import defensevs as D                                # noqa: E402
from engine import roletrend as T                                # noqa: E402
from engine.form import compute_form                             # noqa: E402
from engine.models import GameLog                                # noqa: E402
from engine.sources.nflverse import stat_value                   # noqa: E402

CACHE = ROOT / "data" / "cache"
HELD = (2022, 2023, 2024, 2025)
MARKET = "rush_att"


def _read(name: str, dirs: list) -> list[dict]:
    for d in list(dirs) + [CACHE]:
        p = Path(d) / name
        if p.exists():
            with open(p, newline="") as fh:
                return list(csv.DictReader(fh))
    return []


def points(season: int, dirs: list) -> list[dict]:
    """[{s, wk, base, y, move}] — every back's carries game from his team's fourth game on, the base as
    qbscriptfit.points computes it, and his snap move going in."""
    now = [r for r in _read(f"player_stats_{season}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    before = [r for r in _read(f"player_stats_{season - 1}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    snaps = _read(f"snap_counts_{season}.csv", dirs)
    if not now or not snaps:
        return []
    prior = D.ratings(before, 99)
    rated = {w: D.ratings(now, w, prior=prior, week_one_prior=True) for w in range(4, 23)}
    by_week = {w: T.moves(snaps, before_week=w) for w in range(4, 23)}
    prev, mine = defaultdict(list), defaultdict(list)
    for r in before:
        prev[r["player_display_name"]].append(r)
    for r in now:
        if str(r.get("position") or "").upper() == "RB":
            mine[r["player_display_name"]].append(r)
    out = []
    for name, rows in mine.items():
        rows.sort(key=lambda r: int(float(r["week"])))
        last = [stat_value(r, MARKET) for r in prev.get(name, ())]
        for i, r in enumerate(rows):
            wk = int(float(r["week"]))
            if wk < 4 or i < 3:
                continue
            vals = [stat_value(x, MARKET) for x in rows[:i]]
            logs = [GameLog(week=int(float(x["week"])), opponent="", value=v) for x, v in zip(rows[:i], vals)][::-1]
            career = sum(vals) / len(vals)
            plain = compute_form(logs, career, None).mean
            if plain < C.SEASON_PRIOR_FLOOR.get(MARKET, 0.0):
                continue
            base = plain
            if len(last) >= C.MIN_PRIOR_GAMES and MARKET in C.SEASON_PRIOR_GAMES:
                base = compute_form(logs, career, None, prior=sum(last) / len(last), prior_n=len(last),
                                    prior_games=C.SEASON_PRIOR_GAMES[MARKET]).mean
            opp = r.get("opponent_team") or ""
            base *= D.effect(opp, (rated.get(wk) or {}).get(opp) or {}, "RB", MARKET)[0]
            mv = T.move_of(by_week.get(wk) or {}, r.get("team"), name)
            if mv is None or base <= 0:
                continue
            out.append({"s": season, "wk": wk, "base": base, "y": stat_value(r, MARKET), "move": mv})
    return out


def _sse(pts, c):
    return sum((p["y"] - p["base"] * max(0.85, min(1.15, 1 + c * p["move"]))) ** 2 for p in pts)


GRID = tuple(round(i * 0.02, 2) for i in range(0, 51))


def one_se(pts) -> float:
    """The smallest slope whose squared error is within one standard error of the best (chemfit's rule)."""
    tot = {c: _sse(pts, c) for c in GRID}
    best = min(GRID, key=lambda c: tot[c])
    def errs(c):
        return [(p["y"] - p["base"] * max(0.85, min(1.15, 1 + c * p["move"]))) ** 2 for p in pts]
    eb = errs(best)
    for c in GRID:
        if c > best:
            break
        d = [a - b for a, b in zip(errs(c), eb)]
        m = sum(d) / len(d)
        se = math.sqrt(sum((v - m) ** 2 for v in d) / len(d)) * math.sqrt(len(d))
        if tot[c] - tot[best] <= se:
            return c
    return best


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding older seasons' files")
    ap.add_argument("--seasons", default="2017-2026")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seasons.split("-"))
    by = {s: points(s, a.dir) for s in range(lo, hi + 1)}
    by = {s: v for s, v in by.items() if v}
    print(f"A BACK'S CARRIES against the base, by his snap move ({T.MOVE:.2f} either way), actual / base")
    for s, pts in sorted(by.items()):
        def ratio(f):
            g = [p for p in pts if f(p["move"])]
            return (sum(p["y"] for p in g) / sum(p["base"] for p in g), len(g)) if g else (0.0, 0)
        (a1, n1), (a2, n2), (a3, n3) = (ratio(lambda m: m < -T.MOVE), ratio(lambda m: -T.MOVE <= m <= T.MOVE),
                                        ratio(lambda m: m > T.MOVE))
        print(f"   {s}: fell {a1:.3f} ({n1})  level {a2:.3f} ({n2})  rose {a3:.3f} ({n3})")
    held = [s for s in HELD if s in by]
    if len(held) == len(HELD):
        print("\nTHE SLOPE, sized by the one-standard-error rule on three seasons and scored on the fourth")
        for s in held:
            c = one_se([p for t in held if t != s for p in by[t]])
            cut = (1 - _sse(by[s], c) / _sse(by[s], 0.0)) * 100
            print(f"   held out {s}: slope {c:+.2f}, squared error {cut:+.3f}%")
        c = one_se([p for t in held for p in by[t]])
        print(f"   on all four: {c:+.2f}; the other seasons: " + "  ".join(
            f"{s} {(1 - _sse(by[s], c) / _sse(by[s], 0.0)) * 100:+.3f}%" for s in sorted(by) if s not in held))
    return 0


if __name__ == "__main__":
    sys.exit(main())
