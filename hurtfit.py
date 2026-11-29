#!/usr/bin/env python3
"""A player who plays through a questionable tag, against the board's base — measured (step AJE).

    python3 hurtfit.py --dir /some/folder     # injuries_YYYY.csv (and older seasons' player_stats_YYYY.csv)

Ethan, 29 November 2026: "create new ideas that could help select better picks, better player prop picks". A man
listed questionable who plays is playing hurt. Since step ACA the board builds his props once his club's inactives
are posted and he is not on them (engine/sources/injuries.clear_the_active), and from then on it priced him as if he
were healthy: his own tag moved nothing (engine/injuries.evaluate_injuries kept it as a note).

THE TAG, as the club filed it for the game (nflverse's weekly injury report, `report_status`): Questionable, for a
man who then played. The board knows it the same way: the weekly report and ESPN's board, kept on the injury after
the inactives clear him (``cleared``).

THE BASE is qbscriptfit.py's and roletrendfit.py's: his form (engine/form) from his fourth game, pulled toward his
own last season where engine/carry pulls it, times the defence step (engine/defensevs) for his position.

WHAT THIS PRINTS, per market and season: actual over the base for men who played through a questionable tag and for
men on no report; then the cut (base × (1 + c)) sized by the house's one-standard-error rule on three of 2022-2025
and scored on the fourth, and on every other season at the size fitted on all four. engine/playinghurt.MULT is
1 + c. Reads data/cache and --dir; writes nothing.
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
from engine import playinghurt as H                              # noqa: E402
from engine.form import compute_form                             # noqa: E402
from engine.models import GameLog                                # noqa: E402
from engine.sources.nflverse import stat_value                   # noqa: E402

CACHE = ROOT / "data" / "cache"
HELD = (2022, 2023, 2024, 2025)
#: The markets measured, and the positions each is read for.
MARKETS = {"receptions": ("WR", "TE", "RB"), "rec_yds": ("WR", "TE", "RB"),
           "rush_att": ("RB",), "rush_yds": ("RB",)}
GRID = tuple(round(-i * 0.01, 2) for i in range(0, 31))


def _read(name: str, dirs: list) -> list[dict]:
    for d in list(dirs) + [CACHE]:
        p = Path(d) / name
        if p.exists():
            with open(p, newline="") as fh:
                return list(csv.DictReader(fh))
    return []


def tags(season: int, dirs: list) -> dict:
    """``{(week, team, folded name): report status}`` — the club's filed game status, regular season."""
    out = {}
    for r in _read(f"injuries_{season}.csv", dirs):
        if str(r.get("game_type") or "REG") != "REG":
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except (TypeError, ValueError):
            continue
        out[(wk, H._team(r.get("team")), H._name(r.get("full_name")))] = str(r.get("report_status") or "").strip().upper()
    return out


def points(season: int, dirs: list) -> list[dict]:
    """[{s, m, pos, base, y, q, none}] — every measured market's game from the player's fourth game on: ``q`` when he
    played through a questionable tag (engine/playinghurt.TAGS), ``none`` when he was on no report."""
    now = [r for r in _read(f"player_stats_{season}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    before = [r for r in _read(f"player_stats_{season - 1}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    filed = tags(season, dirs)
    if not now or not filed:
        return []
    prior = D.ratings(before, 99)
    rated = {w: D.ratings(now, w, prior=prior, week_one_prior=True) for w in range(4, 23)}
    prev, mine = defaultdict(list), defaultdict(list)
    for r in before:
        prev[r["player_display_name"]].append(r)
    for r in now:
        mine[r["player_display_name"]].append(r)
    out = []
    for name, rows in mine.items():
        rows.sort(key=lambda r: int(float(r["week"])))
        for market, positions in MARKETS.items():
            last = [stat_value(r, market) for r in prev.get(name, ())]
            for i, r in enumerate(rows):
                pos = str(r.get("position") or "").upper()
                wk = int(float(r["week"]))
                if pos not in positions or wk < 4 or i < 3:
                    continue
                vals = [stat_value(x, market) for x in rows[:i]]
                logs = [GameLog(week=int(float(x["week"])), opponent="", value=v) for x, v in zip(rows[:i], vals)][::-1]
                career = sum(vals) / len(vals)
                plain = compute_form(logs, career, None).mean
                if plain < C.SEASON_PRIOR_FLOOR.get(market, 0.0):
                    continue
                base = plain
                if len(last) >= C.MIN_PRIOR_GAMES and market in C.SEASON_PRIOR_GAMES:
                    base = compute_form(logs, career, None, prior=sum(last) / len(last), prior_n=len(last),
                                        prior_games=C.SEASON_PRIOR_GAMES[market]).mean
                opp = r.get("opponent_team") or ""
                base *= D.effect(opp, (rated.get(wk) or {}).get(opp) or {}, pos, market)[0]
                if base <= 0:
                    continue
                tag = filed.get((wk, H._team(r.get("team")), H._name(name)), "")
                out.append({"s": season, "m": market, "pos": pos, "base": base, "y": stat_value(r, market),
                            "q": tag in H.TAGS, "none": tag == ""})
    return out


def _errs(pts, c):
    return [(p["y"] - p["base"] * (1 + c * p["q"])) ** 2 for p in pts]


def one_se(pts) -> float:
    """The smallest cut whose squared error is within one standard error of the best (chemfit's rule)."""
    tot = {c: sum(_errs(pts, c)) for c in GRID}
    best = min(GRID, key=lambda c: tot[c])
    eb = _errs(pts, best)
    for c in GRID:
        if c < best:
            break
        d = [a - b for a, b in zip(_errs(pts, c), eb)]
        m = sum(d) / len(d)
        se = math.sqrt(sum((v - m) ** 2 for v in d) / len(d)) * math.sqrt(len(d))
        if tot[c] - tot[best] <= se:
            return c
    return best


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding injury reports and older seasons")
    ap.add_argument("--seasons", default="2017-2026")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seasons.split("-"))
    every = {s: points(s, a.dir) for s in range(lo, hi + 1)}
    every = {s: v for s, v in every.items() if v}
    if not every:
        print("no seasons: hand --dir a folder with injuries_YYYY.csv")
        return 1
    for market in MARKETS:
        by = {s: [p for p in v if p["m"] == market] for s, v in every.items()}
        print(f"\n{market.upper()} ({', '.join(MARKETS[market])}): actual / base")
        for s, pts in sorted(by.items()):
            q = [p for p in pts if p["q"]]
            n = [p for p in pts if p["none"]]
            if q and n:
                print(f"   {s}: played through a questionable tag {sum(p['y'] for p in q) / sum(p['base'] for p in q):.3f} "
                      f"({len(q)})   on no report {sum(p['y'] for p in n) / sum(p['base'] for p in n):.3f} ({len(n)})")
        q = [p for pts in by.values() for p in pts if p["q"]]
        n = [p for pts in by.values() for p in pts if p["none"]]
        if q and n:
            print(f"   pooled: {sum(p['y'] for p in q) / sum(p['base'] for p in q):.3f} ({len(q)}) against "
                  f"{sum(p['y'] for p in n) / sum(p['base'] for p in n):.3f} ({len(n)}); engine/playinghurt.MEASURED "
                  f"{H.MEASURED.get(market)}")
        held = [s for s in HELD if by.get(s)]
        if len(held) != len(HELD):
            continue
        print("   the cut, sized by the one-standard-error rule on three seasons and scored on the fourth:")
        for s in held:
            c = one_se([p for t in held if t != s for p in by[t]])
            cut = (1 - sum(_errs(by[s], c)) / sum(_errs(by[s], 0.0))) * 100
            print(f"      held out {s}: {c:+.2f}, squared error {cut:+.3f}%")
        c = one_se([p for t in held for p in by[t]])
        print(f"      on all four: {c:+.2f} (engine/playinghurt.MULT {H.MULT.get(market, 1.0):.2f}); the other seasons: "
              + "  ".join(f"{s} {(1 - sum(_errs(by[s], c)) / sum(_errs(by[s], 0.0))) * 100:+.3f}%"
                          for s in sorted(by) if s not in held and by[s]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
