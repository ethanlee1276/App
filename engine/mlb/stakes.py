"""WHERE BASEBALL IS IN ITS SEASON, and what that has done to starters and bats (29 December 2026).

The owner: "knowing where we are in the seasons and who's going to be used and who's not and who's clinched and who's
not". The NFL's rule is engine/stakes, the NBA's engine/nba/stakes; this is baseball's.

WHERE A CLUB STANDS is proved from the wins alone, over every way the games left can go (`standing`). Level on wins counts
against the club both ways, so no tiebreaker is needed:

    out     enough clubs of its league are sure to finish ahead of it to fill the division's place and three wild cards
    first   nobody in its division can catch it
    in      it is sure of a place, its division still open
    open    anything else

MEASURED on the official play-by-play of 2018 to 2026 (2020 left out), each starter and bat against what his own last two
seasons, the club he met and the park said for that game (fitted on 2018 to 2023 alone). The share of starters through
five innings (15 outs) and through six (18), as it was and as it was due, in both parts of those years:

                                          starts   five innings          six innings
    clinched, the last seven games   18-23   249   .647, due .710        .289, due .440
                                     24-26   133   .579, due .693        .241, due .416
    out of it, the last seven        18-23   526   .591, due .668        .319, due .378
                                     24-26   266   .602, due .678        .286, due .378
    still open, the last seven       18-23   189   .661, due .728        .413, due .450
                                     24-26   188   .606, due .721        .335, due .432
    the playoffs                     18-22   292   .586, due .690        .315, due .412
                                     23-26   333   .477, due .681        .258, due .393
    every other game after the 15th      31,236    .733, due .730        .436, due .439

    bats in their club's first ten games, two or more total bases: 18-23 .358, due .375 (12,158); 24-26 .341, due .369
    (7,627). Home runs .112, due .125. Every other game .370, due .373.

    starters in their club's first ten games, through six innings (worked out apart, on the same files, by the check of
    this work): 18-23 .323, due .418 (1,470 starts); 24-26 .330, due .396 (874). Games 11 to 15: within two points. The
    same check put the clinched at .270 (due .435), those out of it at .293 (.352) and the playoffs from 2023 at .466
    (.708) through five innings.

FLAT OR TOO SMALL TO SAY: August after the trade deadline (within a point and a half on outs); a clinched club's bats
(-0.6 to -1.1 points of a hit); strikeouts in the last week for clubs not clinched. A club out of it before its last seven
games gives its starters 5 to 8 points less too, but only 193 such starts in 2024 to 2026 say so.

WORDS ONLY. The books know the date as well: our own starter overs on outs in the 2026 playoffs were priced to hit .575
and hit .585 (41), so no pick is moved or left out by this. The words are for the reader (engine/leaguereport.mlb_short).
Standard library only.
"""
from __future__ import annotations

GAMES = 162
WILD_CARDS = 3
#: The last seven games, tonight's counted; the first ten.
LAST, FIRST = 7, 10

#: The share of starters through five and through six innings in those games, and what was due (all the years together).
SHORT = {"clinched": (.27, .43), "out": (.31, .38)}
PLAYOFFS = (.48, .68)                # five innings, 2023 to 2026
COLD = (.35, .37)                    # two or more total bases, a club's first ten games
EARLY = (.33, .41)                   # six innings, a club's first ten games
#: A kept copy of the league's table older than this many seconds says nothing of tonight.
OLD_S = 20 * 3600


def standing(rows: list, group) -> dict:
    """``{club: {"state", "left", "played"}}`` before tonight. ``rows`` is the league's table ([{"team", "wins",
    "games"}], `standings.team_rows`), ``group(club)`` its (league, division)."""
    have = {r["team"]: int(r.get("wins") or 0) for r in rows if r.get("team")}
    played = {r["team"]: int(r.get("games") or 0) for r in rows if r.get("team")}
    left = {t: max(0, GAMES - n) for t, n in played.items()}
    out = {}
    for t in have:
        league, div = group(t)
        rivals = [x for x in have if x != t and group(x)[0] == league]
        ahead = [x for x in rivals if have[x] > have[t] + left[t]]          # sure to finish ahead of it
        may = [x for x in rivals if have[x] + left[x] >= have[t]]           # could finish level or ahead
        # Of the clubs ahead, one a division at most is a division winner; every other fills a wild card.
        wild = len(ahead) - len({group(x)[1] for x in ahead})
        state = ("out" if wild >= WILD_CARDS and any(group(x)[1] == div for x in ahead)
                 else "first" if not any(group(x)[1] == div for x in may)
                 else "in" if len(may) - len({group(x)[1] for x in may}) < WILD_CARDS else "open")
        out[t] = {"state": state, "left": left[t], "played": played[t]}
    return out


def _table(season: int, day: str) -> list:
    """The league's own regular-season table ([{"team", "wins", "games"}]), or [] when what is on file is older than
    yesterday. NEVER our own count of the finals on file: they hold spring training too (about thirty games a club), so a
    club read "clinched, 7 games left" in the middle of August and its first ten games were over before opening day."""
    import time
    from ..sources import fetch as F, leaguestandings
    rows = leaguestandings.fetch("mlb", season)
    kept = F._cache_path(f"standings_mlb_{season}.json")
    if kept.exists() and time.time() - kept.stat().st_mtime > OLD_S:      # (the reader gives an old copy when no answer comes)
        return []
    return [{"team": r["team"], "wins": r["wins"], "games": r["wins"] + r["losses"]} for r in rows]


def report(day: str, games: list, table=None, dates=None) -> dict:
    """{"AWAY@HOME": {"stakes": {"playoffs": True} or {club: `standing`}}} for the game reports, the games with something
    to say alone. ``table(season, day)`` and ``dates(season)`` read the league's table and calendar."""
    from .. import divisions, playoffs
    from ..sources.fetch import DataUnavailable
    day, out = str(day)[:10], {}
    season = int(day[:4])
    try:
        if dates is None:
            from .sources.mlbstats import season_dates as dates
        when = dates(season) or {}
    except DataUnavailable:                                   # (the site's usual dates stand in, as on the Standings page)
        when = {}
    opens, october = when.get("regular_start"), when.get("post_start") or str(playoffs.post_start("mlb", season))
    after = day >= october
    rows = [] if after or (opens and day < opens) else (table or _table)(season, day)
    # A table that lacks a club, or a league's games, proves nothing: thirty clubs, each within a few games of the rest.
    whole = len(rows) == 30 and min(r["games"] for r in rows) >= max(r["games"] for r in rows) - 6
    stand = standing(rows, lambda t: divisions.group_of("mlb", t)) if whole else {}
    # A club yet to play is in its first ten games only once the season has opened.
    early = lambda s: s["played"] < FIRST and bool(opens or s["played"])      # noqa: E731
    for g in games or []:
        key = f"{g.get('away')}@{g.get('home')}"
        if after:
            out[key] = {"stakes": {"playoffs": True}}
            continue
        got = {t: stand[divisions.canonical("mlb", t)] for t in (g.get("away"), g.get("home"))
               if divisions.canonical("mlb", t) in stand}
        got = {t: s for t, s in got.items() if (0 < s["left"] <= LAST and s["state"] != "open") or early(s)}
        if got:
            out[key] = {"stakes": got}
    return out


def _pct(x: float) -> str:
    return f"{round(100 * x)}%"


def lines(said: dict | None, name, many) -> list:
    """What ``said`` (`report`, one game) means, in sentences. ``name(club)`` is the club in a sentence ("the Dodgers"),
    ``many(club)`` whether it takes "have"."""
    said = said or {}
    if said.get("playoffs"):
        return ["Starters come out early in the playoffs. From 2023 to 2026 they got through five innings "
                f"{_pct(PLAYOFFS[0])} of the time, where their own numbers said {_pct(PLAYOFFS[1])}."]
    out, cold, told = [], False, set()
    for t, s in said.items():
        if s["played"] < FIRST:
            cold = True
            continue
        who, has = name(t), "have" if many(t) else "has"
        when = "one game" if s["left"] == 1 else f"{s['left']} games"
        kind = "out" if s["state"] == "out" else "clinched"
        what = {"out": f"{who} can no longer make the playoffs", "first": f"{who} {has} won the division",
                "in": f"{who} {has} clinched a playoff place"}[s["state"]]
        got, due = SHORT[kind]
        out.append(f"{what[:1].upper()}{what[1:]}, with {when} left. " + (
            "The same goes for their starter." if kind in told else
            "Teams like that pull their starters early in the last week. "
            f"{_pct(got)} got through six innings, where their own numbers said {_pct(due)}."))
        told.add(kind)
    if cold:
        out.append("Starters are held back in a team's first ten games. "
                   f"{_pct(EARLY[0])} got through six innings, where their own numbers said {_pct(EARLY[1])}. "
                   f"Bats are a little cold too: {_pct(COLD[0])} of starting hitters had two or more total bases, where "
                   f"their own numbers said {_pct(COLD[1])}.")
    return out
