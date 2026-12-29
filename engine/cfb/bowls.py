"""WHO PLAYS IN A BOWL: which of a team's season leaders sit it out, and how anyone would know (29 December 2026).

The owner: "knowing ... who's going to be used and who's not". In a bowl that is not a playoff game, healthy players
stay home to protect a draft place or because they are changing schools, and nothing the site read said who. ESPN's
college injury list had nobody on it on 29 December, a bowl day, and the conferences file reports for their own games
only. A report could name a man as his team's leading receiver on the morning he had already gone home.

HOW MANY SIT. Every bowl of six seasons (2021 to 26 December 2026), the men who led their team in the season and played
at least three of its last four games, share with no line in the box score:

                       ordinary bowl      playoff game
    quarterback          22.9% of 345       2.6% of 77
    first back           22.6% of 380       5.5% of 73
    second back          19.8% of 354       6.1% of 66
    leading receiver     26.8% of 381       6.8% of 74
    second               24.2% of 364       7.2% of 69
    third                19.3% of 326      14.9% of 67
    all of them          22.7%              7.1%

Between 19 and 28% in each of the six seasons, and 0 to 10% in the playoff. An ordinary week from a team's ninth game on
is in between: 2,183 of 18,093 such men (12.1%) had no line in it, a knock from the week before most of all. So a bowl
loses about one in nine more than a week of the season, and a playoff game fewer.

HOW TO KNOW. The sportsbooks take a man down, or never put him up. In this season's bowls, on teams with prices up (four
men or more on every one of them): of 31 such leaders no book had a price on, 28 did not play; of 151 with a price, 12 did
not. A price at any time of the game's day counted, so a morning's read names men a book may still put up: "so far".
CORRECTED the same evening: the prices counted were those of settled bets, and a bet on a man who does not play is voided
and leaves none, so about four of the 28 probably did have a price. 24 of 27 is the fair count. Both are nine in ten, and
nine in ten is what the report says.

WHAT IT DOES. It says so in the report, and moves nothing. The men behind them are NOT raised: the books have raised
them already, and too far. This season's bowl overs on a man behind a missing leader at his position hit 6 of 20 (57.7%
needed), the unders 26 of 34 (55.6% needed): a lead, from too few games to act on.

Standard library only.
"""
from __future__ import annotations

#: A season worth reading, and a man who was playing at the end of it (the study's own bars).
MIN_TEAM_GAMES, MIN_GAMES, LAST, OF_LAST = 8, 5, 4, 3
#: A team's prices are up once this many of its men have one: the fewest on any team the 28 of 31 came from.
MIN_PRICED = 4
#: What the study counted (the men with no price: 24 of 27 on the fair count, 28 of 31 on the first), said in the report.
UNPRICED = "about nine in ten"
#: …and the men with one, who did (139 of 151, or 139 of 155 with those four put where they belong).
PRICED = "about nine in ten"
PLAY = {"bowl": 77, "playoff": 93, "week": 88}
#: Where the build leaves the reads for the report: a working key, never published (engine/gate drops an underscore key).
KEY = "_bowl_reads"
#: What each leader is called.
WORDS = {"QB": ("quarterback",), "RB": ("leading rusher", "second back"),
         "REC": ("leading receiver", "second receiver", "third receiver")}


def kind(game: dict) -> str:
    """"playoff", "bowl", or "" for any other game, from what ESPN bills it as. A postseason game with no billing is
    "": which of the two it is changes everything said here, so it is never guessed."""
    if int((game or {}).get("season_type") or 0) != 3:
        return ""
    said = str(game.get("notes") or "").lower()
    if not said:
        return ""
    return "playoff" if "playoff" in said or "cfp" in said else "bowl"


def leaders(roster: dict, days: list) -> list:
    """[(what he is, his name)] for one team's season leaders who were playing at its end. ``roster`` and ``days`` as
    engine/cfb/lineup.season_games gives them: {name: {"role", "games": {day: {market: value}}}} and the team's days."""
    days = sorted(days or [])
    if len(days) < MIN_TEAM_GAMES:
        return []
    late = set(days[-LAST:])

    def total(name, market):
        return sum(g.get(market, 0.0) for g in roster[name]["games"].values())

    def first(names, market, n):
        got = sorted((x for x in names if total(x, market) > 0), key=lambda x: (-total(x, market), x))
        return got[:n]
    men = [n for n, p in roster.items() if len(p["games"]) >= MIN_GAMES]
    top = [("QB", first(men, "pass_att", 1)),
           ("RB", first([n for n in men if roster[n]["role"] == "RB"], "rush_att", 2)),
           ("REC", first([n for n in men if roster[n]["role"] in ("WR", "TE")], "receptions", 3))]
    return [(WORDS[group][i], name) for group, names in top for i, name in enumerate(names)
            if len(late & set(roster[name]["games"])) >= OF_LAST]


def _key(name: str) -> str:
    from .lineup import _norm
    return _norm(name)


def _near(name: str) -> tuple:
    """First letter and last name: a book that spells him another way still has a price on him."""
    words = _key(name).split()
    return (words[0][:1], words[-1]) if words else ("", "")


def read(game: dict, roster: dict, days: list, priced, out=()) -> dict:
    """One team's read: ``{"kind", "playing": [...], "unpriced": [...], "priced_men": n}``. ``priced``: every name a
    book has any price on in this game; ``out``: the men a report already lists out, who are said there."""
    what = kind(game)
    if not what:
        return {}
    have, near = {_key(n) for n in priced or ()}, {_near(n) for n in priced or ()}
    gone = {_key(n) for n in out or ()}
    up = lambda n: _key(n) in have or _near(n) in near                         # noqa: E731
    lead = [(w, n) for w, n in leaders(roster or {}, days) if _key(n) not in gone]
    n_priced = sum(1 for n in roster or {} if _key(n) in have)
    r = {"kind": what, "priced_men": n_priced, "playing": [], "unpriced": []}
    if n_priced >= MIN_PRICED:
        for w, n in lead:
            r["playing" if up(n) else "unpriced"].append({"player": n, "is": w})
    return r


def reads(games: list, players: dict, team_days: dict, priced_by_game: list, injuries=()) -> dict:
    """{team: read} for a slate's bowls and playoff games. ``priced_by_game``: for each game, the names a book has a
    price on."""
    out_by: dict = {}
    for i in injuries or ():
        if str(getattr(i, "status", "")).upper() in ("OUT", "IR", "DOUBTFUL"):
            out_by.setdefault(getattr(i, "team", ""), []).append(getattr(i, "player", ""))
    found = {}
    for g, priced in zip(games or [], priced_by_game or []):
        for t in (g.get("home"), g.get("away")):
            r = read(g, (players or {}).get(t) or {}, (team_days or {}).get(t) or [], priced, out_by.get(t) or ())
            if r:
                found[t] = r
    return found


def _names(rows: list) -> str:
    said = [f"{r['player']} ({r['is']})" for r in rows]
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


def say(r: dict) -> list:
    """The report's lines for one team."""
    if not r:
        return []
    if r["kind"] == "playoff":
        return [f"A playoff game, so the starters play: {PLAY['playoff']} in 100 have over six seasons, against "
                f"{PLAY['week']} in 100 in an ordinary week and {PLAY['bowl']} in the other bowls"]
    if r["priced_men"] < MIN_PRICED:
        return [f"Not a playoff game, and some starters sit these out: {100 - PLAY['bowl']} in 100 have over six seasons, "
                f"against {100 - PLAY['week']} in an ordinary week. We have too few prices on this team's players so far, "
                "and who the sportsbooks leave off is the best sign of who sits"]
    if not r["unpriced"]:
        return [f"The sportsbooks have a price on every one of the season's leaders not already listed out. In this "
                f"season's bowls {PRICED} men like that played"] if r["playing"] else []
    one = len(r["unpriced"]) == 1
    return [f"Most likely not playing: {_names(r['unpriced'])}. No sportsbook we read has a price on "
            f"{'him' if one else 'them'} so far, with prices up on {r['priced_men']} of the team's players. In this "
            f"season's bowls {UNPRICED} leaders left off like that did not play"]


def short(r: dict, team: str) -> str:
    """One line for the top of the report, where a leader is most likely not playing; "" otherwise."""
    if not r or r.get("kind") != "bowl" or not r.get("unpriced"):
        return ""
    return f"{team} most likely plays this bowl without {_names(r['unpriced'][:3])}: no sportsbook we read has a price on " \
           f"{'him' if len(r['unpriced']) == 1 else 'them'} so far"
