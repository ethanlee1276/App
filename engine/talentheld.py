"""College football's recruiting prior, read held out (docs/DATA_CANDIDATES_2026-12.md, the owner's yes on 9 December
2026; H25 in docs/AUDIT_2026-12_PLAN.md, registered before any of its data was read).

THE CANDIDATE AS WRITTEN: "Recruiting and talent composites move the preseason and early-season team ratings toward
the results", tested by "held-out margin error in weeks 1 to 4 of 2022 to 2025, with and without them". The college
build already blends the prior in (cfb_build.attach_talent, engine/cfb/talent), so this reads whether it earns that.

ONE WALK, THREE ARMS. Before every date of a season's first four weeks the production ratings are rebuilt from games
strictly before it (engine/gamerank.measure_cfb's leak-free table: teamrates.adjusted_ratings_for_season, pooled with
the season before while the new one averages under four games a team), and each game's margin is projected three ways:

    without       the ratings alone, the home field added unless the site is neutral (the build's own margin);
    as built      the build's blend, talent.apply_prior on those ratings with the season's composite, blue-chip
                  ratio, returning production and portal. Its weight counts a rating's games, and a pooled rating's
                  games include last season's, so in September it sits at or near its 5% floor;
    as specified  talent.py's own schedule, "~25% of an early-season projection" decaying by THIS season's games:
                  talent.prior_weight from the first game on and, with none played, its quarter (a pooled rating has
                  last season behind it, which prior_weight's whole weight at no games was not written for);
                  returning production shades it the same way.

The talent-to-points slope is fitted as the build fits it, on the four seasons before (talent.fit_points_per_sd on
talent.team_seasons_from_db), and the home field as the build fits it (cfbratings.fit_from_history) on the seasons
before the one judged, the same in every arm: no season is judged on a number that saw it. A game is read only where
both sides carry a rating on at least four games (the walk's floor), so the arms are compared on the same games; a
game the table holds twice (a night game's Eastern and UTC days) is read once.

THE NUMBER is each arm's absolute error less "without"'s, game by game, its mean with a 95% interval clustered by date
(a date's games share their ratings). THE BAR, as registered: an arm earns its place when that mean is below zero with
the interval clear of zero pooled over the four seasons, and no season is worse with its own interval clear. The build
changes (the prior as specified in place of as built, or the prior off) only on the owner's word, next September.

Nothing a reader sees changes. Read-only on the results database (every query a SELECT); the CollegeFootballData calls
are the build's own (engine/sources/cfbd, on the box's key, from its disk cache where it holds them).
`python3 homecheck.py talent`. Standard library only.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3

REGISTERED = "2026-12-09"
SEASONS = (2022, 2023, 2024, 2025)
#: THE WEEKS READ, BY THE CALENDAR. The seasons judged came into the table off the mirror (engine/sources/cfbfastr),
#: whose rows keep no week number (ESPN's own rows keep one, and number the bowls from one again), so a season's first
#: four weeks are its dates: week one's Saturday is the first Saturday with at least half as many games as the season's
#: busiest one (a "week 0" Saturday has a handful), and the four weeks run from the season's first game (week 0 read
#: with week one, the prior's whole case) through the Monday after the fourth Saturday.
WEEKS = 4
OPENER_SHARE = 0.5
#: measure_cfb's floor: a side rated on fewer games is not projected.
MIN_TEAM_GAMES = 4
#: Seasons of composites the slope is fitted on, before the season judged (attach_talent's four).
FIT_YEARS = 4
#: The build's shrink on the adjusted solve (cfb_build).
SHRINK = 8.0
Z95 = 1.96
ARMS = ("without", "as_built", "as_specified")
WORDS = {"without": "without the prior", "as_built": "the prior as built",
         "as_specified": "the prior as specified"}
#: The inputs attach_talent fetches, in its order.
KINDS = ("talent", "blue", "returning", "portal")


def _extra(r) -> dict:
    try:
        raw = r["extra"]
    except (KeyError, IndexError):
        return {}
    try:
        got = json.loads(raw) if isinstance(raw, str) else (raw or {})
    except (TypeError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _day(r):
    try:
        return dt.date.fromisoformat(str(r["period"] or "")[:10])
    except ValueError:
        return None


def opening_window(rows):
    """(first day, last day) of a season's first four weeks, from its own rows' dates (WEEKS, OPENER_SHARE), or
    None where no Saturday carries games enough to be week one's."""
    counts: dict = {}
    for r in rows:
        d = _day(r)
        if d is not None:
            counts[d] = counts.get(d, 0) + 1
    sats = {d: n for d, n in counts.items() if d.weekday() == 5}
    if not sats:
        return None
    busiest = max(sats.values())
    week_one = min(d for d, n in sats.items() if n >= OPENER_SHARE * busiest)
    return min(counts), week_one + dt.timedelta(days=7 * (WEEKS - 1) + 2)


def opening(r, window) -> bool:
    """A game inside its season's first four weeks (`opening_window`)."""
    d = _day(r)
    return window is not None and d is not None and window[0] <= d <= window[1]


def neutral(r) -> bool:
    return bool(_extra(r).get("neutral"))


def once(rows) -> list:
    """The rows, a game the table holds twice (its pair and score again a day or less later) read once, the first."""
    kept: dict = {}
    out = []
    for r in rows:
        key = (r["season"], r["away"], r["home"], r["home_score"], r["away_score"])
        d = _day(r)
        days = kept.setdefault(key, [])
        if d is not None and any(abs((d - x).days) <= 1 for x in days):
            continue
        if d is not None:
            days.append(d)
        out.append(r)
    return out


def spec_weight(played: int, returning=None) -> float:
    """talent.py's schedule by this season's games: talent.prior_weight from the first game on; with none played its
    quarter (PRIOR_START), not prior_weight's whole weight, which is for a team with nothing behind its rating at all.
    Returning production shades it as prior_weight does (that function's own factor, read off it at one game)."""
    from .cfb import talent as T
    if played > 0:
        return T.prior_weight(played, returning)
    shade = (T.prior_weight(1, returning) / T.prior_weight(1)) if returning is not None else 1.0
    return round(min(1.0, T.PRIOR_START * shade), 4)


class CFBDSource:
    """attach_talent's inputs, fetched its way: CollegeFootballData's composite, blue-chip ratio, returning
    production and portal (engine/sources/cfbd, the box's key, its disk cache), school names resolved to the
    table's codes on the teams feed's lookup (cfbdata.team_lookup, cfbdata.resolve_team)."""

    def __init__(self) -> None:
        from .sources import cfbdata
        self._lookup = cfbdata.team_lookup(cfbdata.parse_teams(cfbdata.fetch_teams()))

    def get(self, kind: str, year: int) -> dict:
        from .sources import cfbd, cfbdata
        fn = {"talent": cfbd.fetch_talent, "blue": cfbd.blue_chip_ratio,
              "returning": cfbd.fetch_returning, "portal": cfbd.fetch_portal}[kind]
        return {a: v for a, v in ((cfbdata.resolve_team(s, self._lookup), v)
                                  for s, v in (fn(year) or {}).items()) if a}


def season_inputs(conn, source, year: int) -> dict:
    """The season's prior as attach_talent builds it: its four inputs, the slope fitted on the composites of the four
    seasons before against their own results, and talent.talent_prior. An input the feed cannot give is empty and
    named in ``missing``."""
    from .cfb import talent as T
    got, missing = {}, []
    for kind in KINDS:
        try:
            got[kind] = source.get(kind, year) or {}
        except Exception:                                    # noqa: BLE001 — DataUnavailable, or the feed's own
            got[kind] = {}
        if not got[kind]:
            missing.append(kind)
    by_year = {}
    for y in range(year - 1, year - 1 - FIT_YEARS, -1):
        try:
            t = source.get("talent", y) or {}
        except Exception:                                    # noqa: BLE001
            t = {}
        if t:
            by_year[y] = t
    fit = T.fit_points_per_sd(T.team_seasons_from_db(conn, by_year)) if by_year else T.PRIOR_FIT
    return {"prior": T.talent_prior(got["talent"], fit, got["blue"]), "returning": got["returning"],
            "portal": got["portal"], "fit": fit, "missing": missing, "fit_years": sorted(by_year)}


def walk(conn, source, seasons=SEASONS) -> dict:
    """``{"rows": [...], "seasons": {year: ...}, "home_field": h}``: each opening game read, with its actual margin
    and the three arms' projections."""
    from . import teamrates
    from .cfb import ratings as cfbratings
    from .cfb import talent as T
    from .gamerank import _cfb_prior_table
    cols = "sport, season, period, home, away, home_score, away_score, extra"
    rows = conn.execute(
        f"SELECT {cols}, date FROM games WHERE sport='cfb' AND home_score IS NOT NULL "
        f"AND away_score IS NOT NULL ORDER BY season, period").fetchall()
    if not rows:
        return {"rows": [], "seasons": {}, "note": "no finished college games in the results database"}
    # The FCS exclusion only where the team map loaded (cfb_build's rule, as measure_cfb reads it).
    espn = sum(1 for r in rows if str(r["home"]).startswith("espn:") or str(r["away"]).startswith("espn:"))
    exclude = "espn:" if espn / len(rows) < 0.5 else None
    mem = sqlite3.connect(":memory:")
    mem.row_factory = sqlite3.Row
    mem.execute(f"CREATE TABLE games ({cols})")
    out: list = []
    info: dict = {}
    try:
        for year in seasons:
            mine = once([r for r in rows if r["season"] == year])
            window = opening_window(mine)
            dates = sorted({r["period"] for r in mine if opening(r, window)})
            if not dates:
                info[year] = {"note": "no opening games in the table"}
                continue
            # The home field on the seasons before this one (an empty list would read every season).
            before = sorted({r["season"] for r in rows if r["season"] < year})
            fit = (cfbratings.fit_from_history(
                conn, teamrates.compute_team_ratings(conn, "cfb", seasons=before, shrink=SHRINK), seasons=before)
                   if before else cfbratings.PRIOR)
            inp = season_inputs(conn, source, year)
            info[year] = {"fit": inp["fit"], "missing": inp["missing"], "fit_years": inp["fit_years"],
                          "prior_teams": len(inp["prior"]), "home_field": fit.home_field,
                          "window": (window[0].isoformat(), window[1].isoformat())}
            if not inp["prior"]:
                info[year]["note"] = "no prior: the composite came back empty"
                continue
            for date in dates:
                _cfb_prior_table(mem, rows, date, (year - 1, year))
                ratings, _used = teamrates.adjusted_ratings_for_season(
                    mem, "cfb", year, shrink=SHRINK, exclude_prefix=exclude, home_field=fit.home_field)
                built, _rep = T.apply_prior(ratings, inp["prior"], inp["returning"], inp["portal"])
                played: dict = {}
                for r in mine:
                    if r["period"] < date:
                        for t in (r["home"], r["away"]):
                            played[t] = played.get(t, 0) + 1

                def specified(team, r):
                    p = inp["prior"].get(team)
                    if p is None:
                        return r.net
                    p += T.portal_shift(inp["portal"].get(team))
                    w = spec_weight(played.get(team, 0), (inp["returning"].get(team) or {}).get("overall"))
                    return w * p + (1.0 - w) * r.net

                for g in mine:
                    if g["period"] != date or not opening(g, window):
                        continue
                    hr, ar = ratings.get(g["home"]), ratings.get(g["away"])
                    if not hr or not ar or hr.games < MIN_TEAM_GAMES or ar.games < MIN_TEAM_GAMES:
                        continue
                    hf = 0.0 if neutral(g) else fit.home_field
                    out.append({
                        "season": year, "date": date, "home": g["home"], "away": g["away"],
                        "actual": float(g["home_score"]) - float(g["away_score"]),
                        "without": hr.net - ar.net + hf,
                        "as_built": built[g["home"]].net - built[g["away"]].net + hf,
                        "as_specified": specified(g["home"], hr) - specified(g["away"], ar) + hf,
                        "prior_sides": sum(1 for t in (g["home"], g["away"]) if t in inp["prior"]),
                    })
    finally:
        mem.close()
    return {"rows": out, "seasons": info}


def clustered(pairs: list) -> tuple:
    """(mean, half-width of its 95% interval, n) of ``[(cluster, value)]``, the interval clustered by ``cluster``."""
    n = len(pairs)
    if n == 0:
        return None, None, 0
    mean = sum(v for _c, v in pairs) / n
    sums: dict = {}
    for c, v in pairs:
        sums[c] = sums.get(c, 0.0) + (v - mean)
    g = len(sums)
    if g < 2:
        return mean, None, n
    var = (g / (g - 1)) * sum(s * s for s in sums.values()) / (n * n)
    return mean, Z95 * math.sqrt(var), n


def summarize(rows: list) -> dict:
    """Per arm: mean absolute error and root mean square error; per arm past "without": its paired difference in
    absolute error (clustered by date)."""
    out: dict = {"n": len(rows)}
    if not rows:
        return out
    for arm in ARMS:
        errs = [r[arm] - r["actual"] for r in rows]
        out[arm] = {"mae": sum(abs(e) for e in errs) / len(errs),
                    "rmse": math.sqrt(sum(e * e for e in errs) / len(errs))}
    for arm in ARMS[1:]:
        out[arm]["diff"] = clustered([(r["date"], abs(r[arm] - r["actual"]) - abs(r["without"] - r["actual"]))
                                      for r in rows])
    return out


def verdict(pooled: dict, by_season: dict, arm: str) -> str:
    """The registered bar: pooled difference below zero with its interval clear, and no season worse with its own
    interval clear."""
    d = (pooled.get(arm) or {}).get("diff")
    if not d or d[0] is None or d[1] is None:
        return "no read (too few games)"
    worse = [y for y, s in by_season.items()
             if (s.get(arm) or {}).get("diff") and s[arm]["diff"][1] is not None
             and s[arm]["diff"][0] - s[arm]["diff"][1] > 0]
    if d[0] + d[1] < 0 and not worse:
        return "EARNS ITS PLACE (error down, the interval clear of zero, no season worse)"
    if worse:
        return "does not: worse in " + ", ".join(str(y) for y in worse) + " with the interval clear"
    if d[0] - d[1] > 0:
        return "does not: error UP, the interval clear of zero"
    return "does not: the interval spans zero"


def _cell(s: dict, arm: str) -> str:
    x = s.get(arm) or {}
    if "mae" not in x:
        return "-"
    text = f"MAE {x['mae']:.2f}, RMSE {x['rmse']:.2f}"
    d = x.get("diff")
    if d and d[0] is not None:
        text += f", {d[0]:+.3f}" + (f" ±{d[1]:.3f}" if d[1] is not None else "") + " a game against without"
    return text


def report(conn, source=None, seasons=SEASONS) -> list:
    if source is None:
        try:
            source = CFBDSource()
        except Exception as exc:                             # noqa: BLE001
            return [f"  no team map from the teams feed ({type(exc).__name__}: {exc}); "
                    f"CollegeFootballData's school names cannot be joined to the table's codes"]
    got = walk(conn, source, seasons)
    if got.get("note"):
        return ["  " + got["note"]]
    rows = got["rows"]
    lines = [f"  H25, registered {REGISTERED}: weeks 1 to 4 of {seasons[0]} to {seasons[-1]}, each date's ratings "
             f"rebuilt from the games before it"]
    for year in seasons:
        s = got["seasons"].get(year) or {}
        fit = s.get("fit")
        head = f"  {year}:"
        if s.get("note"):
            lines.append(f"{head} {s['note']}")
            continue
        if s.get("window"):
            head += f" weeks 1 to 4 {s['window'][0]} to {s['window'][1]};"
        if s.get("home_field") is not None:
            head += f" home field {s['home_field']:+.2f};"
        if fit is not None:
            head += (f" slope {fit.points_per_sd:+.2f} a standard deviation of talent"
                     f" ({'fitted on ' + str(fit.samples) + ' team-seasons, r ' + format(fit.r, '.2f') if fit.fitted else 'the documented prior, not a fit'}"
                     f"; years {', '.join(str(y) for y in s.get('fit_years') or []) or 'none'}),"
                     f" {s.get('prior_teams', 0)} teams with a prior")
        if s.get("missing"):
            head += "; empty: " + ", ".join(s["missing"])
        lines.append(head)
    pooled = summarize(rows)
    by_season = {y: summarize([r for r in rows if r["season"] == y]) for y in seasons}
    lines.append(f"  games read: {pooled['n']} (both sides rated on {MIN_TEAM_GAMES}+ games)")
    if not rows:
        return lines + ["  no read: no opening game had both sides rated"]
    for arm in ARMS:
        lines.append(f"  {WORDS[arm]:24s} pooled: {_cell(pooled, arm)}")
        for y in seasons:
            if by_season[y].get("n"):
                lines.append(f"      {y} ({by_season[y]['n']} games): {_cell(by_season[y], arm)}")
    for arm in ARMS[1:]:
        lines.append(f"  VERDICT, {WORDS[arm]}: {verdict(pooled, by_season, arm)}")
    lines.append("  the build changes only on the owner's word, next September (as specified in place of as built, "
                 "or the prior off)")
    return lines
