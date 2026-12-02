"""What the line does when a team's usual quarterback sits (the Sim Game's if-he-sits version, 2 December 2026).

The Sim Game plays each team to the points its line implies (engine/simgame.implied_points). Its if-he-sits version
(engine/simgameboard.sits_inputs) plays the game with the backup, so it needs the line that version would carry. This
reads it off what the market did: nflverse's closing lines and starting quarterbacks (games.csv), the 2016-2025
regular seasons.

  * A team's implied points: the total over two, plus or minus half the spread (nflverse's spread_line is the home
    side's margin), less its opponent's defence (the points the market gave that opponent's opponents that season
    against the league's, the game itself left out) and the home field.
  * Its USUAL STARTER for a game: the passer who started most of its last four games that season (two at least).
  * A FIRST START: a game started by someone else the week after the usual starter started. The move is its implied
    points against the mean of the team's last (up to) four games with its usual starter. The CONTROL is the same
    difference where the usual starter started again (the method's own drift: schedule, regression).
  * The backup's TIER is the board's own (engine/qbfit.tier_of): "similar" when his yards an attempt, at 50 attempts
    or more this season before the game and last season, reach 90% of the starter's; "downgrade" otherwise.
  * Whether the move was the right size: the team's points against the game's own line.

Read on 2 December 2026: downgrade -3.03 +- 0.19 (250 first starts, between -1.9 and -3.8 in each of the ten
seasons; control +0.11 +- 0.03), the opponent's points +0.23 +- 0.16 (control -0.06), points against the line
-0.53 +- 0.56; similar +0.23 +- 0.25 (140). The Sim Game uses -3.0 and 0 (engine/simgameboard.SITS_POINTS).

Each season's player stats must be nflverse's weekly table (player_display_name, position, season_type, attempts,
passing_yards): a file without those columns tiers every backup a downgrade.

Usage: python3 tools/qb_sits_study.py games.csv player_stats_2015.csv ... player_stats_2025.csv
"""
from __future__ import annotations

import csv
import math
import re
import sys
from collections import defaultdict

SIMILAR_RATIO, MIN_ATTEMPTS = 0.90, 50
SEASONS = range(2016, 2026)
LOOK = 4


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def norm(name) -> str:
    return " ".join(re.sub(r"[.'\-]", " ", str(name or "").lower()).split())


def load_games(rows, seasons=SEASONS) -> list:
    """The regular-season games with a closing line and both starting quarterbacks."""
    out = []
    for r in rows:
        try:
            season = int(r["season"])
        except (KeyError, TypeError, ValueError):
            continue
        if r.get("game_type") != "REG" or season not in seasons:
            continue
        if _f(r.get("spread_line")) is None or _f(r.get("total_line")) is None:
            continue
        if not r.get("home_qb_name") or not r.get("away_qb_name"):
            continue
        out.append(r)
    return out


def load_passing(rows) -> dict:
    """{season: {week: {name: (attempts, yards)}}} for quarterbacks, off nflverse's player stats."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if r.get("position") != "QB" or r.get("season_type") not in ("REG", None, ""):
            continue
        try:
            season, week = int(r["season"]), int(r["week"])
        except (KeyError, TypeError, ValueError):
            continue
        out[season][week][norm(r.get("player_display_name"))] = (_f(r.get("attempts")) or 0.0,
                                                                 _f(r.get("passing_yards")) or 0.0)
    return out


def tier_of(passing: dict, season: int, week: int, starter: str, backup: str) -> str:
    """The board's tier (engine/qbfit.tier_of) on what each had thrown by the game: last season and this one."""
    tot: dict = defaultdict(lambda: [0.0, 0.0])
    for s, upto in ((season - 1, 99), (season, week)):
        for w, by in (passing.get(s) or {}).items():
            if w < upto:
                for n, (a, y) in by.items():
                    tot[n][0] += a
                    tot[n][1] += y
    sa, sy = tot.get(norm(starter), (0.0, 0.0))
    ra, ry = tot.get(norm(backup), (0.0, 0.0))
    s_ypa = sy / sa if sa else None
    r_ypa = ry / ra if ra >= MIN_ATTEMPTS else None
    return "similar" if s_ypa and r_ypa and r_ypa >= SIMILAR_RATIO * s_ypa else "downgrade"


def mean_se(xs) -> tuple:
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n < 2:
        return (sum(xs) / n if n else float("nan")), float("nan"), n
    m = sum(xs) / n
    return m, math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) / math.sqrt(n), n


def measure(games: list, passing: dict) -> dict:
    """{"control": [...], "downgrade": [...], "similar": [...]}: each a list of {"move", "opp", "vs_line"}."""
    team_rows: dict = defaultdict(list)
    allowed: dict = defaultdict(list)        # (season, team): [(game, the points its opponent was given)]
    offence: dict = defaultdict(list)        # (season, team): [(game, its own implied points)]
    gap: dict = defaultdict(list)
    for r in games:
        s, w = int(r["season"]), int(r["week"])
        sp, tot = float(r["spread_line"]), float(r["total_line"])
        hi, ai = (tot + sp) / 2, (tot - sp) / 2
        gid = r.get("game_id") or f"{s}_{w}_{r['away_team']}_{r['home_team']}"
        team_rows[r["home_team"]].append((s, w, hi, r["away_team"], r["home_qb_name"], _f(r.get("home_score")), gid, 1))
        team_rows[r["away_team"]].append((s, w, ai, r["home_team"], r["away_qb_name"], _f(r.get("away_score")), gid, 0))
        allowed[(s, r["away_team"])].append((gid, hi))
        allowed[(s, r["home_team"])].append((gid, ai))
        offence[(s, r["home_team"])].append((gid, hi))
        offence[(s, r["away_team"])].append((gid, ai))
        gap[s].append(hi - ai)
    league: dict = {}
    for (s, _t), lst in allowed.items():
        league.setdefault(s, []).extend(v for _g, v in lst)
    league = {s: sum(v) / len(v) for s, v in league.items()}
    home = {s: sum(v) / len(v) / 2 for s, v in gap.items()}

    def others(lst, gid):
        vals = [v for g, v in lst if g != gid]
        return sum(vals) / len(vals) if vals else None

    def adjusted(row):
        s, _w, imp, opp, _qb, _pts, gid, at_home = row
        d = others(allowed[(s, opp)], gid)
        return imp - ((d - league[s]) if d is not None else 0.0) - (home[s] if at_home else -home[s])

    def opp_move(row, team):
        s, _w, _imp, opp, _qb, _pts, gid, _h = row
        got = next(v for g, v in allowed[(s, team)] if g == gid)
        o, d = others(offence[(s, opp)], gid), others(allowed[(s, team)], gid)
        return None if o is None or d is None else got - (o + d - league[s])

    out: dict = {"control": [], "downgrade": [], "similar": []}
    for team, rows in team_rows.items():
        rows.sort()
        for i, row in enumerate(rows):
            prev = [r for r in rows[:i] if r[0] == row[0]][-LOOK:]
            if len(prev) < 2:
                continue
            starts: dict = defaultdict(int)
            for r in prev:
                starts[norm(r[4])] += 1
            usual = max(starts.items(), key=lambda kv: (kv[1], kv[0] == norm(prev[-1][4])))[0]
            base = [adjusted(r) for r in prev if norm(r[4]) == usual]
            me, last = norm(row[4]), norm(prev[-1][4])
            if not base or last != usual:
                continue
            rec = {"move": adjusted(row) - sum(base) / len(base), "opp": opp_move(row, team),
                   "vs_line": (row[5] - row[2]) if row[5] is not None else None}
            if me == usual:
                out["control"].append(rec)
            else:
                starter = next(r[4] for r in reversed(prev) if norm(r[4]) == usual)
                out[tier_of(passing, row[0], row[1], starter, row[4])].append(rec)
    return out


def report(res: dict) -> list:
    lines = []
    for k in ("control", "downgrade", "similar"):
        m, o, v = (mean_se([r[f] for r in res[k]]) for f in ("move", "opp", "vs_line"))
        lines.append(f"{k:9s} n {m[2]:5d}: own points {m[0]:+.2f} ± {m[1]:.2f} | opponent's {o[0]:+.2f} ± {o[1]:.2f}"
                     f" | points against the line {v[0]:+.2f} ± {v[1]:.2f}")
    return lines


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    with open(argv[0], newline="") as fh:
        games = load_games(csv.DictReader(fh))
    stats = []
    for path in argv[1:]:
        with open(path, newline="") as fh:
            stats.extend(csv.DictReader(fh))
    for line in report(measure(games, load_passing(stats))):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
