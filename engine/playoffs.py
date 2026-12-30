"""The postseason bracket, drawn from games that were actually played.

A bracket is the one page on this site where inventing something would be
most tempting and least forgivable. Seeds get projected, matchups get
predicted, and a chart that looks authoritative is believed. So this one
only ever draws what happened:

* a matchup exists because two teams played each other in the postseason
  window, not because a seeding rule says they should;
* a series score is the count of games each side won, so a 2-1 is a 2-1
  and an unfinished series says how many games are in the book; a round
  that is one game (`ONE_GAME`) carries that game's points as well;
* rounds are derived from the games themselves — a matchup sits in the
  round after every earlier matchup it shares a team with. That ordering
  falls out of who played whom, so it stays right through byes, reseeding
  and formats that change between leagues and years. Where a round is a week
  (the NFL) or a set of nights (the two college games), that names it.

Before the first postseason game, there is no bracket and the page says
so. `engine.standings.conference_seeds` is where a *projection* lives, and
it is labelled as one.
"""

from __future__ import annotations

import datetime as _dt

from . import divisions
from .seasons import season_of

# When each league's postseason begins. NFL is a week number because its
# periods are weeks; the rest are dates. `next_year` marks a league whose
# postseason lands in the calendar year after the season's label.
#            (kind,   value,        next_year)
POSTSEASON = {
    "nfl":  ("week", 19, False),          # 18-week regular season
    "mlb":  ("date", (9, 30), False),     # Wild Card round, end of September
    "nba":  ("date", (4, 15), True),      # play-in and first round
    "wnba": ("date", (9, 10), False),
    # THE SEASON'S OWN DECEMBER, NOT THE NEXT ONE. This read True until
    # 2026-09-05, which dated the 2025 bowls at 2026-12-15 — so no
    # college game was ever postseason: bowls and the playoff counted
    # in the regular-season table (a 13-0 champion read 15-0) and the
    # bracket page had no college rows to draw. The NBA's True is right
    # (the 2025 season's playoffs are in April 2026); college's season
    # label is the autumn it kicked off, and its bowls start that
    # December.
    "cfb":  ("date", (12, 15), False),    # bowls and the playoff
    # Men's college basketball: the NCAA tournament, from the First Four
    # (the Tuesday after Selection Sunday, in the March after the season's
    # label). The conference tournaments before it count in the regular
    # season, as every school's record does.
    "cbb":  ("date", (3, 17), True),
}

#: One game settles a round here: the page shows its final score, where "1 to 0" told a reader nothing (30 December 2026).
ONE_GAME = ("nfl", "cfb", "cbb")

ROUND_NAMES = {
    "nfl": ["Wild Card", "Divisional", "Conference Championship", "Super Bowl"],
    "mlb": ["Wild Card", "Division Series", "Championship Series",
            "World Series"],
    "nba": ["First Round", "Conference Semifinals", "Conference Finals",
            "NBA Finals"],
    "nhl": ["First Round", "Second Round", "Conference Finals", "Stanley Cup Final"],
    "wnba": ["First Round", "Semifinals", "WNBA Finals"],
    "cfb": ["First Round", "Quarterfinals", "Semifinals",
            "National Championship"],
    "cbb": ["First Four", "First Round", "Second Round", "Sweet 16",
            "Elite Eight", "Final Four", "National Championship"],
}
#: The college rounds' nights as the race page's file keeps them (engine/cfprace, engine/ncaarace), in ROUND_NAMES'
#: order, and what a postseason game between teams outside the playoff's field is.
NIGHTS = {"cfb": ("first_round", "quarterfinals", "semifinals", "final"),
          "cbb": ("first_four", "r64", "r32", "s16", "e8", "f4", "final")}
OUTSIDE = {"cfb": "Bowl games", "cbb": "Other tournaments"}
#: The NBA's play-in is the first four days of its postseason; a first-round series starts after it.
PLAY_IN_DAYS = 4


def _week_num(period: str) -> int | None:
    p = str(period or "").strip()
    if p.isdigit():
        return int(p)
    return None


#: THE LEAGUE'S OWN CALENDAR, when a build can ask for it. The dates in
#: POSTSEASON are one year's: MLB's (9, 30) was 2025's Wild Card opener, and
#: 2026's is September 29 (the regular season ended the 27th) — so under
#: the constant the first day of the 2026 postseason would have counted in
#: the regular-season table and been missing from the bracket. Ethan,
#: 2026-09-28: "mlb isn't showing any post season games or anything like
#: that." standings_build asks MLB's stats API for the season's dates
#: (engine/mlb/sources/mlbstats.season_dates) and sets the answer here;
#: the constant is the fallback for a season nobody asked about.
POST_START: dict[tuple[str, int], _dt.date] = {}


def set_post_start(sport: str, season: int, first_day) -> None:
    """Record when this season's postseason begins (ISO date or date)."""
    d = first_day if isinstance(first_day, _dt.date) else _dt.date.fromisoformat(str(first_day)[:10])
    POST_START[(sport, int(season))] = d


def post_start(sport: str, season: int) -> _dt.date | None:
    """The first postseason day of a date-bounded league's season."""
    got = POST_START.get((sport, int(season)))
    if got:
        return got
    from .seasonstage import POSTSEASON_FROM              # this season's own first day, where the date below is late
    if (sport, int(season)) in POSTSEASON_FROM:
        return _dt.date.fromisoformat(POSTSEASON_FROM[(sport, int(season))])
    spec = POSTSEASON.get(sport)
    if not spec or spec[0] != "date":
        return None
    _kind, (month, day), next_year = spec
    return _dt.date(int(season) + (1 if next_year else 0), month, day)


def is_postseason(sport: str, season: int, period: str) -> bool:
    """Does this game belong to the postseason of that season?"""
    spec = POSTSEASON.get(sport)
    if not spec:
        return False
    kind, value, _next_year = spec
    if kind == "week":
        wk = _week_num(period)
        return wk is not None and wk >= value
    try:
        d = _dt.date.fromisoformat(str(period))
    except (TypeError, ValueError):
        return False
    start = post_start(sport, season)
    return start is not None and d >= start


def _matchups(sport: str, rows) -> list[dict]:
    """One entry per pair of teams that met, with the series score."""
    by_pair: dict[tuple, dict] = {}
    for r in rows:
        home = divisions.canonical(sport, r["home"])
        away = divisions.canonical(sport, r["away"])
        key = tuple(sorted((home, away)))
        m = by_pair.setdefault(key, {
            "teams": list(key), "wins": {key[0]: 0, key[1]: 0},
            "games": 0, "first": str(r["period"]), "last": str(r["period"]),
        })
        hs, as_ = float(r["home_score"]), float(r["away_score"])
        m["points"] = {home: int(hs), away: int(as_)}
        if hs > as_:
            m["wins"][home] += 1
        elif as_ > hs:
            m["wins"][away] += 1
        m["games"] += 1
        m["first"] = min(m["first"], str(r["period"]))
        m["last"] = max(m["last"], str(r["period"]))
    return sorted(by_pair.values(), key=lambda m: (m["first"], m["teams"]))


def _rounds(sport: str, season: int, matchups: list[dict], field: dict | None = None) -> None:
    """Give each matchup its round: ``name``, and ``order``, its place on the page.

    THE ROUND IS WHAT THE GAME WAS, NOT HOW FAR THE BRACKET HAS GOT (30 December 2026). The names were counted back from
    the end of the league's list, right only once the last game was in: on 30 December the live college page had 28 bowls
    under "Semifinals", and the first wild card games of January would have stood under "Super Bowl". The NFL's round is
    its week. A college game's is the night it was played, when both teams are in the playoff (``field``, off the race
    page's file); every other bowl is a bowl game. A league that plays series: one round after every earlier matchup it
    shares a team with, counted from the first, so byes and reseeding come out right; the NBA's play-in stands before."""
    names = ROUND_NAMES.get(sport, [])
    seen: list[dict] = []
    teams, nights = set((field or {}).get("teams") or ()), (field or {}).get("nights") or {}
    start = post_start(sport, season)
    for m in matchups:
        n = 0
        if sport == "nfl":
            n = (_week_num(m["first"]) or 0) - POSTSEASON["nfl"][1] + 1
        elif sport in NIGHTS:
            if teams >= set(m["teams"]):
                n = sum(1 for k in NIGHTS[sport] if nights.get(k) and str(nights[k][0]) <= m["first"])
            m["name"], m["order"] = (names[n - 1], n) if n else (OUTSIDE[sport] if teams else "Postseason games", 99)
            continue
        elif sport == "nba" and start and m["first"] < (start + _dt.timedelta(days=PLAY_IN_DAYS)).isoformat():
            m["name"], m["order"] = "Play-In", 0
            continue
        else:
            n = 1 + max([p["order"] for p in seen if set(p["teams"]) & set(m["teams"])], default=0)
            seen.append(m)
        m["name"], m["order"] = names[n - 1] if 0 < n <= len(names) else f"Round {n}", n


def bracket(conn, sport: str, season: int | None = None,
            today: str | None = None, field: dict | None = None) -> dict:
    """The postseason so far, or an honest empty answer. ``field``: {"teams", "nights"} of a college playoff, once its
    teams are picked (standings_build reads it off the race page's file)."""
    day = today or _dt.date.today().isoformat()
    season = season if season is not None else season_of(sport, day)
    if sport not in ROUND_NAMES:
        return {"sport": sport, "season": season, "started": False,
                "rounds": [], "note": f"No postseason defined for {sport}."}

    from .standings import NHL_PLAYOFF_TYPE, _finished, _hockey       # the table's own reading: a game filed twice is one
    rows = [r for r in _finished(conn, sport, [season])
            if (_hockey(r)[0] == NHL_PLAYOFF_TYPE if sport == "nhl" else is_postseason(sport, season, r["period"]))]

    if not rows:
        return {"sport": sport, "season": season, "started": False,
                "rounds": [],
                "note": ("No playoff game is on file yet. The bracket is drawn "
                         "here from the games, once they are played.")}

    ms = _matchups(sport, rows)
    _rounds(sport, season, ms, field)
    by_round: dict[tuple, list] = {}
    for m in ms:
        a, b = m["teams"]
        wa, wb = m["wins"][a], m["wins"][b]
        lead = a if wa > wb else b if wb > wa else ""
        by_round.setdefault((m["order"], m["name"]), []).append({
            "teams": m["teams"], "score": [wa, wb], "games": m["games"],
            "leader": lead, "first": m["first"], "last": m["last"],
            "label": f"{a} {wa}–{wb} {b}",
            **({"points": [m["points"][a], m["points"][b]]}
               if m["games"] == 1 and (sport in ONE_GAME or m["name"] == "Play-In") else {}),
        })
    rounds = [{"round": i, "name": key[1], "matchups": by_round[key]} for i, key in enumerate(sorted(by_round), 1)]

    return {"sport": sport, "season": season, "started": True,
            "rounds": rounds, "games_counted": len(rows), "note": ""}
