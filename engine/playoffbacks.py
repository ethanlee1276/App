"""In the NFL playoffs the second back does less.

The owner, 29 December 2026: the playoffs are another game, so measure what changes. Measured on every playoff game of
2015-2025 (131 with a line; each player's last eight games as his usual, the total and the spread allowed for, errors
counted by game), 32 stat-by-role reads:

  * the club's SECOND back by touches, 261 player games: 25% fewer rushing yards than his usual (-5.9 a game, t -4.6)
    and 16% fewer carries (12.5% with the opponent's class allowed for), in both halves of the years (-4.7 and -7.1
    yards). He went over his usual yards 37.8% of the time against 48.5% in the season. Fitted without the season being
    judged, the cut took the miss on his yards from 20.43 to 19.25 (t 2.4) and on his carries from 4.21 to 4.13 (t 1.4).
    2,000 random draws of 261 ordinary games gave nothing past -3.9 yards;
  * nothing else held on seasons not used to fit it: a first back's yards are 12% down and 5% once the opponent is a
    playoff team; a quarterback runs 12-16% more and throws 4-6% more, and neither made the number better; receivers,
    tight ends, touchdowns and the game's own total read as in the season.

There is no record of playoff prop prices to replay it on, so it waits for the owner's word. OFF by default: the report
says the fact and no number moves. ``sudo ./deploy/setenv.sh QB_PLAYOFF_BACKS on`` takes it into the projection's
lineup step.

Standard library only.
"""
from __future__ import annotations

import os

ENV = "QB_PLAYOFF_BACKS"
#: What a second back's number is multiplied by in the playoffs (the module note).
MULT = {"rush_yds": 0.75, "rush_att": 0.86}
WORDS = {"rush_yds": "rushing yards", "rush_att": "carries"}
#: His usual: this many of his latest games, five at least, as it was measured.
GAMES, FEWEST = 8, 5
#: Carries and catches a game under which nobody is called a second back (the 261 measured averaged 7.8; the 229 at this or more ran for 22.3 yards where 30.2 was usual).
TOUCHES = 3.0
_BACKS = ("RB", "HB", "FB")


def on() -> bool:
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def second_backs(slate) -> dict:
    """{club: its second back's name} for the slate's playoff games, by carries and catches of late. A man who is out is
    left aside, as in the measure, which ranked the backs who played: with the first back out, the second is the first."""
    from .sources.oddsapi import normalize_name
    games = [g for g in getattr(slate, "games", None) or [] if getattr(g, "playoff", False)]
    clubs = {t for g in games for t in (g.home, g.away)}
    if not clubs:
        return {}
    gone = {(i.team, normalize_name(str(i.player or ""))) for g in games for i in g.injuries or []
            if str(i.status or "").upper() in ("OUT", "DOUBTFUL", "IR")}
    touches: dict = {}
    seen: dict = {}
    for p in slate.props:
        if p.team in clubs and (p.team, normalize_name(str(p.player or ""))) not in gone and str(p.position or "").upper() in _BACKS and p.market in ("rush_att", "receptions"):
            got = [float(g.value) for g in p.logs or [] if not getattr(g, "prior", False)][:GAMES]
            if got:
                mine = touches.setdefault(p.team, {})
                mine[p.player] = mine.get(p.player, 0.0) + sum(got) / len(got)
                seen[(p.team, p.player)] = max(len(got), seen.get((p.team, p.player), 0))
    out = {}
    for club, men in touches.items():
        order = sorted(men, key=lambda n: (-men[n], n))
        # too few games to have a usual is nobody's second back, and nobody behind him is called one either
        if len(order) > 1 and men[order[1]] >= TOUCHES and seen[(club, order[1])] >= FEWEST:
            out[club] = order[1]
    return out


def stamp(slate) -> dict:
    """`second_backs`, each marked on his own props for the projection (`effect`)."""
    got = second_backs(slate)
    for p in slate.props if got else ():
        if got.get(p.team) == p.player:
            p.aux = {**(p.aux or {}), "second_back": True}
    return got


def effect(prop, sport: str = "nfl") -> tuple:
    """(multiplier, reason) for one prop: (1.0, "") for everyone but a playoff team's second back, and while off."""
    mult = MULT.get(getattr(prop, "market", ""))
    if mult is None or str(sport or "nfl") != "nfl" or not (getattr(prop, "aux", None) or {}).get("second_back") or not on():
        return 1.0, ""
    return mult, (f"Playoffs: a team's second back gets less. Since 2015 they came in {round((1 - mult) * 100)}% under "
                  f"their usual {WORDS[prop.market]} (measured) (×{mult:.2f})")


def say(backs: dict, teams, name) -> str:
    """The report's line, "" outside the playoffs. ``name(club)`` its name."""
    mine = [f"{backs[t]} ({name(t)})" for t in teams if (backs or {}).get(t)]
    if not mine:
        return ""
    return (f"In the playoffs a team's second back gets less: since 2015 they ran for 25% fewer yards than usual, on 16% "
            f"fewer carries. Here: {' and '.join(mine)}. "
            + ("Our numbers count that" if on() else "Our numbers do not count that"))
