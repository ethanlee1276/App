"""WHERE EACH LEAGUE'S SEASON IS, ON ANY DAY, IN ONE PLACE (29 December 2026).

    python3 -m engine.seasonstage                 # every league today: what is on, what comes next (reads only)
    python3 -m engine.seasonstage --league nba    # and each club: games left, what it still plays for

The owner: "knowing where we are in the seasons and who's going to be used and who's not and who's clinched and who's
not". Each league had its own file for its last games (engine/stakes and lastgame for the NFL, nba/stakes, nhl/stakes,
mlb/stakes, cfb/bowls) and no file knew the dates between. This one holds the dates and asks those files for a club
(`club`); it repeats none of their rules.

THE DATES are the leagues' own as their announcements were reported, looked up on 29 December 2026 (docs/DATA_SOURCES.md
has the links); the ones with only one or two outlets behind them say "about". WHAT A DATE DOES TO WHO PLAYS is said only
where it was measured:

  * AN NBA MAN WHO CHANGES CLUBS IN SEASON (120 moves of 105 men who had run 20 minutes or more, 2022-23 to 27 December
    2026) plays .82 of his old minutes in his first game there (.77 to .89 by season, give or take .03 in all), .87 in the second, .89 in the third and .90 to .93 to the
    twentieth;
  * THE FIRST NBA GAME AFTER THE ALL-STAR BREAK: .964 of the usual minutes for a man who runs 24 or more (657 games in
    four seasons, each below 1); the site's minutes already take 4% off after a week without a game;
  * COLLEGE'S CONFERENCE TOURNAMENTS: a man who runs 26 minutes or more gets 1.018 of them that week (5,479 games, every
    season 1.014 to 1.023) and on a second day running 1.022, but scores .950 of his usual points a minute's worth there
    against .986 on an ordinary night (2,344 games): full minutes, tired legs;
  * nothing measured for the NHL's deadline or baseball's spring, so nothing is claimed.

The game reports say the NBA's and college's lines on the days they matter (`lines`, engine/leaguereport.nba_who). No
number and no pick reads this file. Standard library only.
"""
from __future__ import annotations

import datetime as _dt

#: {league: ((first day, last day, what it is, what it does to who plays), ...)}, oldest first, 2026-27.
DATES = {
    "nfl": (("2027-01-09", "2027-01-10", "Week 18, the last of the regular season",
             "teams with nothing left to play for rest their starters; the game reports name them"),
            ("2027-01-16", "2027-01-18", "the wild card round", "everybody plays"),
            ("2027-01-23", "2027-01-24", "the divisional round", "everybody plays"),
            ("2027-01-31", "2027-01-31", "the conference championships", "everybody plays"),
            ("2027-02-14", "2027-02-14", "the Super Bowl", "everybody plays")),
    "cfb": (("2026-12-30", "2027-01-01", "the playoff's quarterfinals", "everybody plays"),
            ("2026-12-19", "2027-01-05", "the other bowls",
             "men going to the draft or another school sit; the game reports name the ones with no price"),
            ("2027-01-14", "2027-01-15", "the playoff's semifinals", "everybody plays"),
            ("2027-01-25", "2027-01-25", "the title game", "everybody plays")),
    "nba": (("2027-02-11", "2027-02-11", "the trade deadline",
             "a man who changes teams plays about 82% of his old minutes in his first game there"),
            ("2027-02-19", "2027-02-24", "the All-Star break",
             "regulars play about 4% fewer minutes in the first game after it"),
            ("2027-04-02", "2027-04-11", "the last ten days of the regular season",
             "settled teams sit their regulars; the game reports name them"),
            ("2027-04-13", "2027-04-16", "the play-in", "everybody plays")),
    "nhl": (("2027-02-05", "2027-02-06", "All-Star weekend", ""),
            ("2027-03-01", "2027-03-01", "the trade deadline", ""),
            ("2027-04-05", "2027-04-10", "the last week of the regular season",
             "teams already in the playoffs sit some first men; the game reports say which teams")),
    "cbb": (("2027-03-02", "2027-03-14", "the conference tournaments",
             "regulars play all their minutes on back-to-back days, and score less in them"),
            ("2027-03-14", "2027-03-14", "Selection Sunday", ""),
            ("2027-03-16", "2027-04-05", "the NCAA tournament", "everybody plays")),
    "mlb": (("2027-02-19", "2027-03-23", "spring training games, if the lockout ends in time",
             "nobody plays a full game, and nothing here is priced off one"),
            ("2027-03-24", "2027-03-24", "Opening Day, if the lockout ends in time", "")),
}
#: The first day that counts as the postseason this season, for engine/playoffs: the NBA's play-in and college's First
#: Four came a day or two before the dates it keeps for any year. The WNBA's 2026 season ran to 24 September, two weeks past
#: its date there: all fifteen clubs played four games from the 17th to the 24th and only the playoffs' eight from the 27th, so
#: the final bracket stood on the page as eight rounds, "First Round" to "Round 8" (30 December 2026).
POSTSEASON_FROM = {("nba", 2026): "2027-04-13", ("cbb", 2026): "2027-03-16", ("wnba", 2026): "2026-09-27"}
NAMES = {"nfl": "NFL", "cfb": "College football", "nba": "NBA", "nhl": "NHL", "cbb": "College basketball", "mlb": "MLB"}
#: How many days before the deadline the reports speak of it.
DEADLINE_SAID = 3


def _day(day) -> _dt.date:
    return day if isinstance(day, _dt.date) else _dt.date.fromisoformat(str(day)[:10])


def where(league: str, day) -> dict:
    """{"phase", "on": [what is on today], "next": [what is still to come]} for one league; each row is
    {"first", "last", "what", "means", "in_days"}."""
    from .oddsplan import season_phase
    d = _day(day)
    rows = [{"first": a, "last": b, "what": w, "means": m, "in_days": (_day(a) - d).days}
            for a, b, w, m in DATES.get(league, ())]
    return {"phase": season_phase(league, d) or "off season", "on": [r for r in rows if r["first"] <= d.isoformat() <= r["last"]],
            "next": sorted((r for r in rows if r["in_days"] > 0), key=lambda r: r["first"])}


def clubs(conn, league: str, day) -> dict:
    """{club: {"left": games left tonight's counted, "state", "says"}} from the league's own file; {} for the two college
    games, whose schedules nobody here proves, and where that file has nothing to say yet."""
    from . import divisions, standings
    from .seasons import season_of
    d = _day(day).isoformat()
    season = season_of(league, d)
    if league == "nhl":
        from .nhl import stakes
        return {t: {**s, "says": stakes.words(s)} for t, s in stakes.standing(conn, season, d).items()}
    if league in ("nba", "mlb"):
        if league == "nba":
            from .nba import stakes
            rows = [r for r in standings.team_rows(standings.compute(conn, league, season, d)) if r.get("team")]
            got = stakes.standing(rows, lambda t: divisions.group_of("nba", t)[0])
        else:                                              # the league's own table, as its file insists (the finals on
            from .mlb import stakes                        # file hold spring training)
            got = stakes.standing(stakes._table(season, d), lambda t: divisions.group_of("mlb", t))
        return {t: {"left": s.get("left"), "state": s.get("state", ""), "says": STATES.get(s.get("state"), "")}
                for t, s in got.items()}
    if league == "nfl":
        from .stakes import raced
        return {t: {"left": None, "state": "in" if v.get("in") else "out" if v.get("out") else "open",
                    "says": f"in, the {v['seed']} seed for certain" if v.get("in") and v.get("seed") else
                            "in the playoffs" if v.get("in") else "out" if v.get("out") else "still playing for a place"}
                for t, v in raced(season).items()}
    return {}


STATES = {"out": "cannot reach the play-in any more", "locked": "cannot move from its seed", "top6": "sure of a top-six seed",
          "playin": "in the play-in for certain", "climb": "in the play-in at least, and can still climb",
          "open": "nothing settled yet", "first": "has won its division", "in": "in the playoffs"}


def lines(league: str, day, played_yesterday=()) -> list:
    """The report's sentences for a game on ``day``: the NBA's trade deadline, and college's second day running in its
    conference tournaments (``played_yesterday``: the clubs' names in a sentence)."""
    d, out = _day(day), []
    if league == "nba":
        end = _day(DATES["nba"][0][0])
        n = (end - d).days
        if 0 <= n <= DEADLINE_SAID:
            when = "is today" if n == 0 else "is tomorrow" if n == 1 else f"is {end.strftime('%A')}"
            out.append(f"The trade deadline {when}. A player who changes teams has played about 82% of his old minutes in "
                       "his first game with the new one, so check for news before you bet on a player in the rumors.")
    elif league == "cbb":
        a, b, _w, _m = DATES["cbb"][0]
        if a <= d.isoformat() <= b:
            for club in played_yesterday:
                out.append(f"{club[:1].upper()}{club[1:]} played yesterday too. In conference tournaments regulars keep all their "
                           "minutes on a second day, but score about 4% less in them.")
    return out


def main(argv=None) -> int:
    import argparse
    import sqlite3
    from .db import DEFAULT_DB
    ap = argparse.ArgumentParser(prog="python3 -m engine.seasonstage")
    ap.add_argument("--league", choices=sorted(DATES))
    ap.add_argument("--date", default=_dt.date.today().isoformat())
    a = ap.parse_args(argv)
    for lg in ([a.league] if a.league else DATES):
        w = where(lg, a.date)
        print(f"{NAMES[lg]}: {w['phase']}")
        for r in w["on"]:
            print(f"  now, until {r['last']}: {r['what']}" + (f" ({r['means']})" if r["means"] else ""))
        for r in w["next"]:
            print(f"  {r['first']}, in {r['in_days']} days: {r['what']}" + (f" ({r['means']})" if r["means"] else ""))
    if a.league:
        conn = sqlite3.connect(f"file:{DEFAULT_DB}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        got = clubs(conn, a.league, a.date)
        for t, s in sorted(got.items(), key=lambda kv: (kv[1]["left"] or 0, kv[0])):
            print(f"  {t:4} {'' if s['left'] is None else str(s['left']) + ' left, '}{s['says'] or 'nothing settled'}")
        if not got:
            print("  no club of this league is close enough to the end for its own file to say anything")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
