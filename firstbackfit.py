#!/usr/bin/env python3
"""A player's first game back from an injury absence, against the board's base — measured (step AJK).

    python3 firstbackfit.py --dir /some/folder     # injuries_YYYY.csv (and older seasons' player_stats_YYYY.csv)

Ethan, 29 November 2026: "create new ideas that could help select better picks, better touchdown picks, better
player prop picks". A player back from missing games priced as if those games had never happened: the form reads the
games played, and those were played healthy.

THE GAME BACK: a player's game whose previous game this season, for the same club, came two or more of the club's
games earlier (MIN_MISSED; the schedule's played weeks, so a bye is not a game missed), with the player on the club's
weekly injury report (nflverse, any game status: out, doubtful, questionable) in at least one of the games missed.
The board knows it the same way (engine/firstback.stamp): this season's logs, the club's weeks, the weekly report.

THE BASE is hurtfit.py's: form (engine/form) from the player's fourth game, pulled toward last season where
engine/carry pulls it, times the defence step (engine/defensevs) for the position, times the questionable-tag cut
(engine/playinghurt, step AJE) where the board takes it, so a returning player still listed that week is not cut
twice for one thing. A STARTER is a player whose form,
before the defence step, is at least engine/firstback.FLOOR for the market, the board's test too. Touchdowns
(rushing plus receiving, for receivers, tight ends and backs) are read on the form alone: the touchdown model has
its own defence step.

WHAT THIS PRINTS, per market and season: actual over the base for a starter's first game back and for ordinary
games (a game back the report never listed, and the game after a game back, are left out of both); then the cut
(base × (1 + c)) sized by the house's one-standard-error rule on three of 2022-2025 and scored on the fourth, and on
every other season at the size fitted on all four. engine/firstback.MULT is 1 + c.

AGAINST THE AVERAGE GAME, not against the form itself: every point's base is first scaled by what all the games
made of it in the seasons the cut is sized on (the form runs high on touchdowns in every game, 0.73 of it scored;
the board's calibration, fitted on every game, and the touchdown model's own fit already answer that). So the cut is
what a first game back adds, and nothing every game already has. "Ordinary" below means the games that are not a
first game back. Reads data/cache and --dir; writes nothing.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import hurtfit as HF                                             # noqa: E402
from engine import carry as C                                    # noqa: E402
from engine import defensevs as D                                # noqa: E402
from engine import firstback as FB                               # noqa: E402
from engine import playinghurt as H                              # noqa: E402
from engine.form import compute_form                             # noqa: E402
from engine.models import GameLog                                # noqa: E402
from engine.sources.nflverse import stat_value as _stat_value    # noqa: E402

CACHE = ROOT / "data" / "cache"
HELD = HF.HELD
#: The markets measured, and the positions each is read for.
MARKETS = {"receptions": ("WR", "TE", "RB"), "rec_yds": ("WR", "TE", "RB"), "rush_att": ("RB",),
           "rush_yds": ("RB",), "pass_att": ("QB",), "pass_cmp": ("QB",), "pass_yds": ("QB",),
           "anytime_td": ("WR", "TE", "RB")}


def stat_value(row, market: str) -> float:
    """The box score's number for a market; a touchdown is a rushing or receiving one."""
    if market == "anytime_td":
        def f(k):
            try:
                return float(row.get(k) or 0)
            except (TypeError, ValueError):
                return 0.0
        return f("rushing_tds") + f("receiving_tds")
    return _stat_value(row, market)


def club_weeks() -> dict:
    """``{(season, club): {weeks the club played}}``, regular season, off the schedule's scored games."""
    out: dict = defaultdict(set)
    p = CACHE / "games.csv"
    if not p.exists():
        return out
    with open(p, newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("game_type") != "REG" or r.get("home_score") in (None, ""):
                continue
            for t in (r.get("home_team"), r.get("away_team")):
                out[(int(r["season"]), H._team(t))].add(int(r["week"]))
    return out


def hurt_mult(filed: dict, wk: int, team: str, name: str, pos: str, market: str) -> float:
    """engine/playinghurt's cut (step AJE) for a player who played through a questionable tag that week, as the
    board takes it; 1.0 otherwise."""
    if filed.get((wk, team, H._name(name)), "") not in H.TAGS or market not in H.MULT:
        return 1.0
    return H.MULT[market] if pos in H.POSITIONS[market] else 1.0


def points(season: int, dirs: list, weeks_of: dict) -> list[dict]:
    """[{s, m, pos, base, y, q}] — every starter's measured game from the fourth game on; ``q`` on a first game back
    the report listed. A game back the report never listed, and the game after a game back, are left out."""
    now = [r for r in HF._read(f"player_stats_{season}.csv", dirs) if str(r.get("season_type") or "REG") == "REG"]
    before = [r for r in HF._read(f"player_stats_{season - 1}.csv", dirs)
              if str(r.get("season_type") or "REG") == "REG"]
    filed = HF.tags(season, dirs)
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
        back = {}
        for i in range(1, len(rows)):
            team = H._team(rows[i].get("team"))
            if H._team(rows[i - 1].get("team")) != team:
                continue
            w0, w1 = int(float(rows[i - 1]["week"])), int(float(rows[i]["week"]))
            missed = [w for w in weeks_of.get((season, team), ()) if w0 < w < w1]
            if len(missed) >= FB.MIN_MISSED:
                listed = any(filed.get((w, team, H._name(name)), "") for w in missed)
                back[i] = "first" if listed else "unlisted"
                if i + 1 < len(rows):
                    back.setdefault(i + 1, "second")
        for market, positions in MARKETS.items():
            last = [stat_value(r, market) for r in prev.get(name, ())]
            for i, r in enumerate(rows):
                pos = str(r.get("position") or "").upper()
                wk = int(float(r["week"]))
                if pos not in positions or wk < 4 or i < 3 or back.get(i) in ("unlisted", "second"):
                    continue
                vals = [stat_value(x, market) for x in rows[:i]]
                logs = [GameLog(week=int(float(x["week"])), opponent="", value=v) for x, v in zip(rows[:i], vals)][::-1]
                career = sum(vals) / len(vals)
                plain = compute_form(logs, career, None).mean
                if plain <= 0 or plain < C.SEASON_PRIOR_FLOOR.get(market, 0.0):
                    continue
                form = plain
                if len(last) >= C.MIN_PRIOR_GAMES and market in C.SEASON_PRIOR_GAMES:
                    form = compute_form(logs, career, None, prior=sum(last) / len(last), prior_n=len(last),
                                        prior_games=C.SEASON_PRIOR_GAMES[market]).mean
                if form < FB.FLOOR.get(market, float("inf")):
                    continue
                base = form
                if market != "anytime_td":
                    opp = r.get("opponent_team") or ""
                    base *= D.effect(opp, (rated.get(wk) or {}).get(opp) or {}, pos, market)[0]
                base *= hurt_mult(filed, wk, team, name, pos, market)
                if base <= 0:
                    continue
                out.append({"s": season, "m": market, "pos": pos, "base": base, "y": stat_value(r, market),
                            "q": back.get(i) == "first"})
    return out


def _ratio(pts) -> float:
    b = sum(p["base"] for p in pts)
    return sum(p["y"] for p in pts) / b if b else float("nan")


def _scaled(pts, r: float) -> list[dict]:
    """The points with each base scaled by ``r``, what all the games made of the base."""
    return [{**p, "base": p["base"] * r} for p in pts]


def _gain(pts, c: float) -> float:
    """Squared error removed by the cut ``c`` (percent; negative is worse)."""
    return (1 - sum(HF._errs(pts, c)) / sum(HF._errs(pts, 0.0))) * 100


def report(every: dict) -> None:
    """Print each market's seasons, the pooled gap and the held-out cut (the module docstring)."""
    for market in MARKETS:
        by = {s: [p for p in v if p["m"] == market] for s, v in every.items()}
        print(f"\n{market.upper()} ({', '.join(MARKETS[market])}; a starter is form ≥ {FB.FLOOR.get(market)}): "
              f"actual / base")
        for s, pts in sorted(by.items()):
            q = [p for p in pts if p["q"]]
            n = [p for p in pts if not p["q"]]
            if q and n:
                print(f"   {s}: first game back {_ratio(q):.3f} ({len(q)})   ordinary {_ratio(n):.3f} ({len(n)})")
        q = [p for pts in by.values() for p in pts if p["q"]]
        n = [p for pts in by.values() for p in pts if not p["q"]]
        if q and n:
            print(f"   pooled: {_ratio(q):.3f} ({len(q)}) against {_ratio(n):.3f} ({len(n)}), "
                  f"{_ratio(q) / _ratio(n):.3f} of an ordinary game; engine/firstback.MEASURED "
                  f"{FB.MEASURED.get(market)}")
        held = [s for s in HELD if by.get(s)]
        if len(held) != len(HELD):
            continue
        print("   the cut against the average game, sized by the one-standard-error rule on three seasons and scored "
              "on the fourth:")
        for s in held:
            train = [p for t in held if t != s for p in by[t]]
            r = _ratio(train)
            c = HF.one_se(_scaled(train, r))
            print(f"      held out {s}: {c:+.2f}, squared error {_gain(_scaled(by[s], r), c):+.3f}%")
        four = [p for t in held for p in by[t]]
        r = _ratio(four)
        c = HF.one_se(_scaled(four, r))
        print(f"      on all four: {c:+.2f} (engine/firstback.MULT {FB.MULT.get(market, 1.0):.2f}); the other seasons: "
              + "  ".join(f"{s} {_gain(_scaled(by[s], r), c):+.3f}%" for s in sorted(by) if s not in held and by[s]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", action="append", default=[], help="a folder holding injury reports and older seasons")
    ap.add_argument("--seasons", default="2017-2026")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seasons.split("-"))
    weeks_of = club_weeks()
    every = {s: points(s, a.dir, weeks_of) for s in range(lo, hi + 1)}
    every = {s: v for s, v in every.items() if v}
    if not every:
        print("no seasons: hand --dir a folder with injuries_YYYY.csv")
        return 1
    report(every)
    return 0


if __name__ == "__main__":
    sys.exit(main())
