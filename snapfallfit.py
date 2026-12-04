#!/usr/bin/env python3
"""A player's snap share moving, against the board's base — measured, and left to the teammate step (step AJL).

    python3 snapfallfit.py --dir /some/folder     # older seasons' player_stats_YYYY.csv and snap_counts_YYYY.csv

Ethan, 29 November 2026: "ok keep going and work harder and do more ideas like i was saying". A receiver's role
moves the way a back's does (roletrendfit.py, step AJD), and a game on fewer snaps might say more about the next one
than the form believes.

THE MOVE, engine/roletrend's: the share of the offense's snaps in the last game played, less the mean over the
three games played before it (nflverse snap counts), knowable the week of the game. Three rules are read (RULES): a
receiver's or tight end's fall of FALL or more against catches and receiving yards, and a back's fall past
CARRIES_READ["fall"] and rise past CARRIES_READ["rise"] against carries. A game after two or more of the club's games
missed (engine/firstback.MIN_MISSED, off the box scores and the schedule's played weeks) is engine/firstback's, and
is left out. So is a game the teammate step (engine/teammates) already moves: another player at the position who
mattered (MATE_SHARE of the snaps or more in one of the last four games) listed out or doubtful that week (the
weekly report), or, for a receiver, a teammate at receiver or tight end on half the snaps or more in the last game
who had missed one of the three before (the step's "teammate back").

WHAT IT FOUND (29 November 2026), and why nothing is priced: read first with every game in, the fall ran 0.93 of
the average game in catches and 0.92 in receiving yards, a back's rise 1.13 in carries, and each passed the held-out
rule. With the teammate step's games left out, as this script reads them now (the board already moves those), they
ran 0.98, 0.94 and 1.09 and the rule sized no cut in any season: most of what the move showed is a teammate out or back, which engine/teammates prices. A
back's fall failed 2025 either way. engine/roletrend's Most Likely hold (step AJD) stays as it is.

THE BASE is hurtfit.py's: form (engine/form) from the fourth game, pulled toward last season where engine/carry
pulls it, times the defence step (engine/defensevs) for the position, times the questionable-tag cut
(engine/playinghurt, step AJE) where the board takes it (firstbackfit.hurt_mult), so a player who left the last game
hurt and is listed this week is not cut twice for one thing.

WHAT THIS PRINTS, per rule, market and season: actual over the base in the flagged games and in every other game;
then the cut (base × (1 + c)) against the average game, as firstbackfit.py sizes it: each point's base scaled by what
all the games made of it in the seasons the cut is sized on (the board's calibration answers that level; a third of
a back's games move one way or the other, so the games left after one way are not ordinary), the house's
one-standard-error rule on three of 2022-2025, scored on the fourth, and on every other season at the size fitted on
all four. engine/snapfall.MULT and CARRIES are 1 + c. Reads data/cache and --dir; writes nothing.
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
from engine.form import compute_form                             # noqa: E402
from engine.models import GameLog                                # noqa: E402
from engine.sources.nflverse import stat_value                   # noqa: E402

HELD = HF.HELD
#: The positions and sizes read (none of them priced).
POSITIONS = frozenset({"WR", "TE"})
FALL = 0.15
BACKS = frozenset({"RB", "HB", "FB"})
CARRIES_READ = {"fall": 0.10, "rise": 0.15}
#: A teammate who mattered: this share of the offense's snaps or more in one of the player's last four games.
MATE_SHARE = 0.40
#: (title, positions, markets, the flag on a move, the sign of the cut).
RULES = (
    ("A RECEIVER'S OR TIGHT END'S FALL", POSITIONS, ("receptions", "rec_yds"), lambda m: m < -FALL, -1),
    ("A BACK'S FALL", BACKS, ("rush_att",), lambda m: m < -CARRIES_READ["fall"], -1),
    ("A BACK'S RISE", BACKS, ("rush_att",), lambda m: m > CARRIES_READ["rise"], +1),
)


def moves_at(snap_rows, before_week: int, positions) -> dict:
    """engine/roletrend.moves (the backs' move, step AJD) read for any positions: ``{(team, folded name): {"last",
    "before", "move"}}``, the share in the last game before ``before_week`` less the mean of the BEFORE before it."""
    seen: dict = defaultdict(dict)
    for r in snap_rows or []:
        if str(r.get("game_type") or "REG") != "REG" or str(r.get("position") or "").upper() not in positions:
            continue
        try:
            wk = int(float(r.get("week") or 0))
            pct = float(r.get("offense_pct") or 0)
        except (TypeError, ValueError):
            continue
        if wk < before_week:
            seen[(T._team(r.get("team")), T._name(r.get("player")))][wk] = pct
    out = {}
    for key, by_week in seen.items():
        weeks = sorted(by_week)
        if len(weeks) < T.BEFORE + 1 or not key[1]:
            continue
        last = by_week[weeks[-1]]
        before = sum(by_week[w] for w in weeks[-(T.BEFORE + 1):-1]) / T.BEFORE
        out[key] = {"last": round(last, 3), "before": round(before, 3), "move": round(last - before, 3)}
    return out


def listed_out(season: int, dirs: list, positions) -> dict:
    """``{(week, club): {folded names}}``: the players at ``positions`` each club's weekly report listed out or
    doubtful."""
    out: dict = {}
    for r in HF._read(f"injuries_{season}.csv", dirs):
        if str(r.get("game_type") or "REG") != "REG" or str(r.get("position") or "").upper() not in positions:
            continue
        if str(r.get("report_status") or "").strip().upper() not in ("OUT", "DOUBTFUL"):
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except (TypeError, ValueError):
            continue
        out.setdefault((wk, H._team(r.get("team"))), set()).add(H._name(r.get("full_name")))
    return out


def teammate_back(shares: dict, team: str, me: str, rows: list, i: int) -> bool:
    """A teammate at receiver or tight end on half the snaps or more in the player's last game who missed one of the
    three games the player played before it."""
    weeks = [int(float(x["week"])) for x in rows[max(0, i - 4):i]]
    if len(weeks) < 4:
        return False
    last, before = weeks[-1], weeks[:-1]
    for mate, pct in (shares.get((team, last)) or {}).items():
        if mate != me and pct >= 0.5 and any(mate not in (shares.get((team, w)) or {}) for w in before):
            return True
    return False


def points(season: int, dirs: list, weeks_of: dict, positions=POSITIONS, markets=("receptions", "rec_yds"),
           flag=lambda m: m < -FALL) -> list[dict]:
    """[{s, m, pos, base, y, move, q}] — every game at ``positions`` from the fourth game on with a move going in;
    ``q`` where ``flag`` says. A game after MIN_MISSED or more of the club's games missed is left out."""
    now = [r for r in HF._read(f"player_stats_{season}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    before = [r for r in HF._read(f"player_stats_{season - 1}.csv", dirs)
              if str(r.get("season_type") or "REG") == "REG"]
    snaps = HF._read(f"snap_counts_{season}.csv", dirs)
    filed = HF.tags(season, dirs)
    mates_out = listed_out(season, dirs, positions)
    # Who played each club's snaps at the position each week, and on what share (the "teammate back" read).
    shares: dict = defaultdict(dict)
    for x in snaps:
        if str(x.get("game_type") or "REG") == "REG" and str(x.get("position") or "").upper() in positions:
            try:
                shares[(H._team(x.get("team")), int(float(x.get("week") or 0)))][H._name(x.get("player"))] = \
                    float(x.get("offense_pct") or 0)
            except (TypeError, ValueError):
                pass
    if not now or not snaps:
        return []
    prior = D.ratings(before, 99)
    rated = {w: D.ratings(now, w, prior=prior, week_one_prior=True) for w in range(4, 23)}
    moved = {w: moves_at(snaps, w, positions) for w in range(4, 23)}
    prev, mine = defaultdict(list), defaultdict(list)
    for r in before:
        prev[r["player_display_name"]].append(r)
    for r in now:
        if str(r.get("position") or "").upper() in positions:
            mine[r["player_display_name"]].append(r)
    out = []
    for name, rows in mine.items():
        rows.sort(key=lambda r: int(float(r["week"])))
        for market in markets:
            last = [stat_value(r, market) for r in prev.get(name, ())]
            for i, r in enumerate(rows):
                wk = int(float(r["week"]))
                if wk < 4 or i < 3:
                    continue
                team = H._team(r.get("team"))
                w0 = int(float(rows[i - 1]["week"]))
                if len([w for w in weeks_of.get((season, team), ()) if w0 < w < wk]) >= FB.MIN_MISSED:
                    continue
                recent = [int(float(x["week"])) for x in rows[max(0, i - 4):i]]
                mattered = {m for w in recent for m, pct in (shares.get((team, w)) or {}).items() if pct >= MATE_SHARE}
                if ((mates_out.get((wk, team)) or set()) & mattered) - {H._name(name)}:
                    continue
                if positions == POSITIONS and teammate_back(shares, team, H._name(name), rows, i):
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
                base *= FBF.hurt_mult(filed, wk, team, name, pos, market)
                mv = T.move_of(moved.get(wk) or {}, r.get("team"), name)
                if mv is None or base <= 0:
                    continue
                out.append({"s": season, "m": market, "pos": pos, "base": base, "y": stat_value(r, market),
                            "move": mv, "q": bool(flag(mv))})
    return out


def one_se(pts, sign: int) -> float:
    """hurtfit.one_se's rule (the smallest cut within one standard error of the best), either way: ``sign`` -1 cuts
    down to -0.30, +1 lifts up to +0.30."""
    import math
    grid = [round(sign * i * 0.01, 2) for i in range(0, 31)]
    tot = {c: sum(HF._errs(pts, c)) for c in grid}
    best = min(grid, key=lambda c: tot[c])
    eb = HF._errs(pts, best)
    for c in grid:
        if abs(c) > abs(best):
            break
        d = [a - b for a, b in zip(HF._errs(pts, c), eb)]
        m = sum(d) / len(d)
        se = math.sqrt(sum((v - m) ** 2 for v in d) / len(d)) * math.sqrt(len(d))
        if tot[c] - tot[best] <= se:
            return c
    return best


def report(every: dict, title: str = RULES[0][0], sign: int = -1, shipped: dict | None = None) -> None:
    """Print each market's seasons, the pooled gap and the held-out cut (the module docstring)."""
    shipped = {} if shipped is None else shipped
    markets = sorted({p["m"] for v in every.values() for p in v})
    for market in markets:
        by = {s: [p for p in v if p["m"] == market] for s, v in every.items()}
        print(f"\n{title}, {market.upper()}: actual / base")
        for s, pts in sorted(by.items()):
            q = [p for p in pts if p["q"]]
            n = [p for p in pts if not p["q"]]
            if q and n:
                print(f"   {s}: flagged {FBF._ratio(q):.3f} ({len(q)})   other games {FBF._ratio(n):.3f} ({len(n)})")
        q = [p for pts in by.values() for p in pts if p["q"]]
        n = [p for pts in by.values() for p in pts if not p["q"]]
        if q and n:
            print(f"   pooled: {FBF._ratio(q):.3f} ({len(q)}) against {FBF._ratio(n):.3f} ({len(n)}), "
                  f"{FBF._ratio(q) / FBF._ratio(q + n):.3f} of the average game")
        held = [s for s in HELD if by.get(s)]
        if len(held) != len(HELD):
            continue
        print("   the cut against the average game, sized by the one-standard-error rule on three seasons and scored "
              "on the fourth:")
        for s in held:
            train = [p for t in held if t != s for p in by[t]]
            r = FBF._ratio(train)
            c = one_se(FBF._scaled(train, r), sign)
            print(f"      held out {s}: {c:+.2f}, squared error {FBF._gain(FBF._scaled(by[s], r), c):+.3f}%")
        four = [p for t in held for p in by[t]]
        r = FBF._ratio(four)
        c = one_se(FBF._scaled(four, r), sign)
        print(f"      on all four: {c:+.2f} (not priced); the other seasons: "
              + "  ".join(f"{s} {FBF._gain(FBF._scaled(by[s], r), c):+.3f}%" for s in sorted(by)
                          if s not in held and by[s]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding older seasons' files")
    ap.add_argument("--seasons", default="2017-2026")
    ap.add_argument("--backs", action="store_true", help="the backs' two rules only")
    ap.add_argument("--receivers", action="store_true", help="the receivers' rule only")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seasons.split("-"))
    weeks_of = FBF.club_weeks()
    for title, positions, markets, flag, sign in RULES:
        if (a.backs and positions != BACKS) or (a.receivers and positions != POSITIONS):
            continue
        every = {s: points(s, a.dir, weeks_of, positions, markets, flag) for s in range(lo, hi + 1)}
        every = {s: v for s, v in every.items() if v}
        if not every:
            print("no seasons: hand --dir a folder with snap_counts_YYYY.csv")
            return 1
        shipped = {}
        report(every, title, sign, shipped)
    return 0


if __name__ == "__main__":
    sys.exit(main())
