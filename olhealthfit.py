#!/usr/bin/env python3
"""A team short two or more of its five starting offensive linemen, against the closing lines — measured (step AJC).

    python3 olhealthfit.py                         # 2016-2025 fitted, 2026 apart; fetches what data/cache lacks
    python3 olhealthfit.py --dir /some/folder      # read the season files from these folders first

Ethan, 29 November 2026: "We need to go deeper into team balance and knowing the team health". The question: when a
team's starting line is short, do the books' closing numbers know it?

THE FIVE AND WHO IS OUT are engine/olhealth's own (`starting_five`, `OUT`), so this and the board count the same way:
the five linemen with the most snaps over the team's last three games, each a regular there; out, as the board knows
it once the inactives are in — on that week's roster as anything but active (reserve, inactive, suspended, cut), or
listed out or doubtful on the injury report, or listed questionable and then not on the field (the inactives,
90 minutes before kickoff). A team-game counts from its fourth game, when there are three before it.

AGAINST THE CLOSE: the cover at nflverse's closing spread, and the outright win against the closing moneyline with
its margin taken out. THE BAR: no fitted season (2016-2025) above half for the short team, and the season none of the
fit saw (2026) below half. It was written after the first look (step AJC's scratch runs counted who did not play,
not who was known out), so 2026 is the season that tests it. The size is reported, not used (engine/olhealth).

Reads nflverse's public files (snap counts, injury reports, weekly rosters, the schedule with its closing lines);
writes nothing.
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

from engine import olhealth as O                                # noqa: E402

CACHE = ROOT / "data" / "cache"
FIT = range(2016, 2026)
UNSEEN = 2026
ROSTER_URL = "https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_{s}.csv"


def _read(name: str, dirs: list) -> list[dict] | None:
    for d in dirs + [CACHE]:
        p = Path(d) / name
        if p.exists():
            with open(p, newline="") as fh:
                return list(csv.DictReader(fh))
    return None


def season_files(season: int, dirs: list) -> tuple:
    """(snap rows, injury rows, weekly roster rows), fetched into data/cache when no folder has them."""
    snaps = _read(f"snap_counts_{season}.csv", dirs)
    if snaps is None:
        from engine.sources.nflverse import load_snap_counts
        snaps = load_snap_counts(season)
    inj = _read(f"injuries_{season}.csv", dirs)
    if inj is None:
        from engine.sources.injuries import load_injuries
        load_injuries(season)
        inj = _read(f"injuries_{season}.csv", dirs) or []
    ros = _read(f"roster_weekly_{season}.csv", dirs)
    if ros is None:
        from engine.sources.fetch import fetch_csv
        ros = fetch_csv(ROSTER_URL.format(s=season), f"roster_weekly_{season}.csv")
    return snaps, inj, ros


def team_weeks(season: int, snaps, inj, ros) -> dict:
    """{(game_id, team): {"five": [...], "out": [...]}} from a team's fourth game on."""
    by_team = defaultdict(lambda: defaultdict(list))
    gid, played = {}, defaultdict(set)
    for r in snaps:
        if str(r.get("game_type") or "REG") != "REG":
            continue
        t, wk = O._team(r.get("team")), int(float(r.get("week") or 0))
        by_team[t][wk].append(r)
        gid[(t, wk)] = r.get("game_id")
        try:
            if float(r.get("offense_pct") or 0) > 0:
                played[(t, wk)].add(O._name(r.get("player")))
        except ValueError:
            pass
    status = {}
    for r in ros:
        if str(r.get("game_type") or "REG") != "REG":
            continue
        status[(O._team(r.get("team")), int(float(r.get("week") or 0)), O._name(r.get("full_name")))] = r.get("status")
    report = {}
    for r in inj:
        if str(r.get("game_type") or "REG") != "REG":
            continue
        report[(O._team(r.get("team")), int(float(r.get("week") or 0)), O._name(r.get("full_name")))] = \
            str(r.get("report_status") or "").strip().lower()
    out = {}
    for t, weeks in by_team.items():
        order = sorted(weeks)
        for j, wk in enumerate(order):
            if j < O.STARTER_GAMES:
                continue
            rows = [r for w in order[j - O.STARTER_GAMES:j] for r in weeks[w]]
            five = O.starting_five(rows).get(t) or []
            gone = []
            for who in five:
                k = O._name(who)
                st = status.get((t, wk, k))
                rep = report.get((t, wk, k), "")
                if (st and st != "ACT") or rep in ("out", "doubtful") or (rep == "questionable"
                                                                         and k not in played[(t, wk)]):
                    gone.append(who)
            out[(gid[(t, wk)], t)] = {"five": five, "out": gone}
    return out


def games() -> list[dict]:
    with open(CACHE / "games.csv", newline="") as fh:
        return [g for g in csv.DictReader(fh) if g.get("game_type") == "REG" and g.get("result") not in ("", None)]


def _imp(ml) -> float:
    ml = float(ml)
    return 100 / (ml + 100) if ml > 0 else -ml / (-ml + 100)


def sides(feat: dict, want=lambda n: n >= O.SHORT_AT) -> list[dict]:
    """One row per team-game whose count of its five out passes ``want`` (two or more by default), saying whether
    the other side's line is short too."""
    out = []
    for g in games():
        h, a = O._team(g["home_team"]), O._team(g["away_team"])
        fh_, fa_ = feat.get((g["game_id"], h)), feat.get((g["game_id"], a))
        if not fh_ or not fa_:
            continue
        nh, na = len(fh_["out"]), len(fa_["out"])
        res = float(g["result"])
        sl = float(g["spread_line"]) if g.get("spread_line") else None
        fair_h = None
        if g.get("home_moneyline") and g.get("away_moneyline"):
            ph, pa = _imp(g["home_moneyline"]), _imp(g["away_moneyline"])
            fair_h = ph / (ph + pa)
        for team, n, other, home in ((h, nh, na, True), (a, na, nh, False)):
            if not want(n):
                continue
            past = None if sl is None else ((res - sl) if home else (sl - res))
            out.append({"season": int(g["season"]), "team": team, "both": other >= O.SHORT_AT,
                        "past": past, "margin": res if home else -res,
                        "fair": None if fair_h is None else (fair_h if home else 1 - fair_h)})
    return out


def record(rows: list[dict]) -> dict:
    c = sum(1 for r in rows if r["past"] is not None and r["past"] > 0)
    f = sum(1 for r in rows if r["past"] is not None and r["past"] < 0)
    ml = [r for r in rows if r["fair"] is not None and r["margin"] != 0]
    fav = [r for r in ml if r["fair"] >= 0.55]

    def won(rs):
        return (sum(r["margin"] > 0 for r in rs) / len(rs), sum(r["fair"] for r in rs) / len(rs)) if rs else (0, 0)
    return {"covered": c, "failed": f, "ml": won(ml), "ml_n": len(ml), "fav": won(fav), "fav_n": len(fav)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding the season files")
    a = ap.parse_args(argv)
    every, one_out = [], []
    for s in list(FIT) + [UNSEEN]:
        snaps, inj, ros = season_files(s, a.dir)
        feat = team_weeks(s, snaps, inj, ros)
        every += sides(feat)
        one_out += sides(feat, lambda n: n == 1)
        print(f"  {s}: {len(feat)} team-games read", flush=True)
    lean = [r for r in every if not r["both"]]
    print("\nA TEAM SHORT TWO OR MORE OF ITS FIVE STARTING LINEMEN, ITS OPPONENT'S LINE NOT ALSO SHORT")
    above = 0
    for s in list(FIT) + [UNSEEN]:
        rec = record([r for r in lean if r["season"] == s])
        tag = "   <- never in the fit" if s == UNSEEN else ""
        if s != UNSEEN and rec["covered"] > rec["failed"]:
            above += 1
        print(f"   {s}: covered {rec['covered']}-{rec['failed']}{tag}")
    fit = record([r for r in lean if r["season"] in FIT])
    n = fit["covered"] + fit["failed"]
    z = (fit["covered"] / n - 0.5) / math.sqrt(0.25 / n) if n else 0.0
    print(f"   {FIT[0]}-{FIT[-1]}: {fit['covered']}-{fit['failed']} ({fit['covered'] / max(n, 1):.3f}, z {z:+.1f}),"
          f" seasons above half {above} of {len(FIT)}")
    print(f"   outright: won {fit['ml'][0]:.3f} where the moneyline said {fit['ml'][1]:.3f} ({fit['ml_n']} games);"
          f" as the favorite {fit['fav'][0]:.3f} against {fit['fav'][1]:.3f} ({fit['fav_n']})")
    both = record([r for r in every if r["both"] and r["season"] in FIT])
    print(f"   both lines short (each game's two sides): {both['covered']}-{both['failed']}")
    one = record([r for r in one_out if r["season"] in FIT])
    m = one["covered"] + one["failed"]
    print(f"   one of the five out, for comparison: {one['covered']}-{one['failed']} ({one['covered'] / max(m, 1):.3f})")
    unseen = record([r for r in lean if r["season"] == UNSEEN])
    ok = above == 0 and unseen["covered"] < unseen["failed"]
    print(f"\n{'HOLDS' if ok else 'DOES NOT HOLD'}: " + ("no fitted season above half, and the unseen season below"
                                                    if ok else "a fitted season above half, or the unseen one not below"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
