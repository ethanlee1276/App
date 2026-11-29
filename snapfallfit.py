#!/usr/bin/env python3
"""A receiver's or tight end's snap share, fallen, against the board's base — measured (step AJL).

    python3 snapfallfit.py --dir /some/folder     # older seasons' player_stats_YYYY.csv and snap_counts_YYYY.csv

Ethan, 29 November 2026: "ok keep going and work harder and do more ideas like i was saying". A receiver's role
moves the way a back's does (roletrendfit.py, step AJD), and a game on fewer snaps says more about the next one than
the form believes.

THE FALL, engine/roletrend's move for receivers and tight ends (engine/snapfall.stamp reads it the same way): the
share of the offense's snaps in the last game played, less the mean over the three games played before it (nflverse
snap counts), knowable the week of the game. A fall is engine/snapfall.FALL or more. A game after two or more of the
club's games missed (engine/firstback.MIN_MISSED, off the box scores and the schedule's played weeks) is
engine/firstback's, and is left out.

THE BASE is hurtfit.py's: form (engine/form) from the fourth game, pulled toward last season where engine/carry
pulls it, times the defence step (engine/defensevs) for the position.

WHAT THIS PRINTS, per market and season: actual over the base after a fall and in every other game; then the cut
(base × (1 + c)) against an ordinary game, as firstbackfit.py sizes it: each point's base scaled by what the other
games made of it in the seasons the cut is sized on, the house's one-standard-error rule on three of 2022-2025, scored
on the fourth, and on every other season at the size fitted on all four. engine/snapfall.MULT is 1 + c. Reads
data/cache and --dir; writes nothing.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import firstbackfit as FBF                                       # noqa: E402
import hurtfit as HF                                             # noqa: E402
from engine import carry as C                                    # noqa: E402
from engine import defensevs as D                                # noqa: E402
from engine import firstback as FB                               # noqa: E402
from engine import playinghurt as H                              # noqa: E402
from engine import roletrend as T                                # noqa: E402
from engine import snapfall as SF                                # noqa: E402
from engine.form import compute_form                             # noqa: E402
from engine.models import GameLog                                # noqa: E402
from engine.sources.nflverse import stat_value                   # noqa: E402

HELD = HF.HELD
MARKETS = ("receptions", "rec_yds")


def points(season: int, dirs: list, weeks_of: dict) -> list[dict]:
    """[{s, m, pos, base, y, move, q}] — every receiver's and tight end's game from the fourth game on with a move
    going in; ``q`` on a fall. A game after MIN_MISSED or more of the club's games missed is left out."""
    now = [r for r in HF._read(f"player_stats_{season}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    before = [r for r in HF._read(f"player_stats_{season - 1}.csv", dirs)
              if str(r.get("season_type") or "REG") == "REG"]
    snaps = HF._read(f"snap_counts_{season}.csv", dirs)
    if not now or not snaps:
        return []
    prior = D.ratings(before, 99)
    rated = {w: D.ratings(now, w, prior=prior, week_one_prior=True) for w in range(4, 23)}
    moved = {w: T.moves(snaps, before_week=w, positions=SF.POSITIONS) for w in range(4, 23)}
    prev, mine = defaultdict(list), defaultdict(list)
    for r in before:
        prev[r["player_display_name"]].append(r)
    for r in now:
        if str(r.get("position") or "").upper() in SF.POSITIONS:
            mine[r["player_display_name"]].append(r)
    out = []
    for name, rows in mine.items():
        rows.sort(key=lambda r: int(float(r["week"])))
        for market in MARKETS:
            last = [stat_value(r, market) for r in prev.get(name, ())]
            for i, r in enumerate(rows):
                wk = int(float(r["week"]))
                if wk < 4 or i < 3:
                    continue
                team = H._team(r.get("team"))
                w0 = int(float(rows[i - 1]["week"]))
                if len([w for w in weeks_of.get((season, team), ()) if w0 < w < wk]) >= FB.MIN_MISSED:
                    continue
                vals = [stat_value(x, market) for x in rows[:i]]
                logs = [GameLog(week=int(float(x["week"])), opponent="", value=v) for x, v in zip(rows[:i], vals)][::-1]
                career = sum(vals) / len(vals)
                plain = compute_form(logs, career, None).mean
                if plain <= 0 or plain < C.SEASON_PRIOR_FLOOR.get(market, 0.0):
                    continue
                base = plain
                if len(last) >= C.MIN_PRIOR_GAMES and market in C.SEASON_PRIOR_GAMES:
                    base = compute_form(logs, career, None, prior=sum(last) / len(last), prior_n=len(last),
                                        prior_games=C.SEASON_PRIOR_GAMES[market]).mean
                pos = str(r.get("position") or "").upper()
                opp = r.get("opponent_team") or ""
                base *= D.effect(opp, (rated.get(wk) or {}).get(opp) or {}, pos, market)[0]
                mv = T.move_of(moved.get(wk) or {}, r.get("team"), name)
                if mv is None or base <= 0:
                    continue
                out.append({"s": season, "m": market, "pos": pos, "base": base, "y": stat_value(r, market),
                            "move": mv, "q": mv < -SF.FALL})
    return out


def report(every: dict) -> None:
    """Print each market's seasons, the pooled gap and the held-out cut (the module docstring)."""
    for market in MARKETS:
        by = {s: [p for p in v if p["m"] == market] for s, v in every.items()}
        print(f"\n{market.upper()} (WR, TE; a fall is {SF.FALL:.2f} or more of the snaps): actual / base")
        for s, pts in sorted(by.items()):
            q = [p for p in pts if p["q"]]
            n = [p for p in pts if not p["q"]]
            if q and n:
                print(f"   {s}: after a fall {FBF._ratio(q):.3f} ({len(q)})   other games {FBF._ratio(n):.3f} ({len(n)})")
        q = [p for pts in by.values() for p in pts if p["q"]]
        n = [p for pts in by.values() for p in pts if not p["q"]]
        if q and n:
            print(f"   pooled: {FBF._ratio(q):.3f} ({len(q)}) against {FBF._ratio(n):.3f} ({len(n)}), "
                  f"{FBF._ratio(q) / FBF._ratio(n):.3f} of an ordinary game; engine/snapfall.MEASURED "
                  f"{SF.MEASURED.get(market)}")
        held = [s for s in HELD if by.get(s)]
        if len(held) != len(HELD):
            continue
        print("   the cut against an ordinary game, sized by the one-standard-error rule on three seasons and scored "
              "on the fourth:")
        for s in held:
            train = [p for t in held if t != s for p in by[t]]
            r = FBF._ratio([p for p in train if not p["q"]])
            c = HF.one_se(FBF._scaled(train, r))
            print(f"      held out {s}: {c:+.2f}, squared error {FBF._gain(FBF._scaled(by[s], r), c):+.3f}%")
        four = [p for t in held for p in by[t]]
        r = FBF._ratio([p for p in four if not p["q"]])
        c = HF.one_se(FBF._scaled(four, r))
        print(f"      on all four: {c:+.2f} (engine/snapfall.MULT {SF.MULT.get(market, 1.0):.2f}); the other seasons: "
              + "  ".join(f"{s} {FBF._gain(FBF._scaled(by[s], r), c):+.3f}%" for s in sorted(by)
                          if s not in held and by[s]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding older seasons' files")
    ap.add_argument("--seasons", default="2017-2026")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seasons.split("-"))
    weeks_of = FBF.club_weeks()
    every = {s: points(s, a.dir, weeks_of) for s in range(lo, hi + 1)}
    every = {s: v for s, v in every.items() if v}
    if not every:
        print("no seasons: hand --dir a folder with snap_counts_YYYY.csv")
        return 1
    report(every)
    return 0


if __name__ == "__main__":
    sys.exit(main())
