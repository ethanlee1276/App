"""THE NBA'S LAST TEN GAMES: what a club is still playing for, and what that does to who plays (29 December 2026).

The owner: "knowing where we are in the seasons and who's going to be used and who's not and who's clinched and who's
not". The NFL's rule is engine/stakes; this is the NBA's, where a settled club takes its regulars off for a fortnight.

WHERE A CLUB STANDS is proved from the wins alone, over every way the games left can go (`standing`): the best and the
worst seed it can still finish. Level on wins counts against it both ways, so no tiebreaker is needed:

    out       ten clubs of its conference are sure to finish ahead of it
    locked    the best and the worst seed are the same
    top6      it cannot fall out of the six that go straight in, but its seed can move
    playin    it is in the play-in for certain
    climb     it is in the play-in or better, and can still reach the first six
    open      anything else

MEASURED on the last ten games of 2022-23 to 2025-26 (12,512 man-games who had run 8 minutes or more), against what the
second look (engine/nba/secondlook) gave each man that night, each season by a table made on the other three. Squared
error of the minutes 51.68 before, 48.60 with the club's state and the games left read; better in every season (54.24 to
50.11, 48.01 to 47.54, 55.35 to 50.99, 49.28 to 45.85). Minutes against what he would run:

    a regular (28 or more)     last game .87, two or three left .97 (a locked club .81 and .94), more than that 1.00
    the bench (under 18)       last game 1.52, two or three left 1.22; a club that is out 1.16 from ten games left on;
                               a club still climbing .80 to .89
    who sits altogether        of the men who run 28 and have not missed more than three: 12% with more than twenty
                               left, 26% with two or three (locked 53, top6 31, out 34, playin 24, climb 7), 44% in the
                               last game

FLAT, so not read: more than three left for a regular, the clubs eleven to twenty games from the end, and the last
three days before the All-Star break (.98 of his minutes).

The state feeds the minutes in engine/nba/latenews (switched off with it); the words are engine/nba/whoplays.lines.
"""
from __future__ import annotations

GAMES = 82
DIRECT, PLAYIN = 6, 10
#: The rule speaks from this many games left, tonight's counted.
LAST = 10


def cup_final() -> str:
    """The night of the NBA Cup's final (engine/nbacup): the one stored game that is not among the 82 of its two clubs."""
    from ..nbacup import KNOCKOUTS
    return KNOCKOUTS["final"]


def standing(rows: list, group) -> dict:
    """``{club: {"state", "left", "best", "worst"}}`` before tonight. ``rows`` is the league's table ([{"team", "wins",
    "games"}], `standings.team_rows`), ``group(club)`` its conference."""
    have = {r["team"]: int(r.get("wins") or 0) for r in rows if r.get("team")}
    left = {r["team"]: max(0, GAMES - int(r.get("games") or 0)) for r in rows if r.get("team")}
    out = {}
    for t in have:
        rivals = [x for x in have if x != t and group(x) == group(t)]
        best = 1 + sum(1 for x in rivals if have[x] > have[t] + left[t])
        worst = 1 + sum(1 for x in rivals if have[x] + left[x] >= have[t])
        state = ("out" if best > PLAYIN else "locked" if best == worst else "top6" if worst <= DIRECT
                 else "playin" if worst <= PLAYIN and best > DIRECT else "climb" if worst <= PLAYIN else "open")
        out[t] = {"state": state, "left": left[t], "best": best, "worst": worst}
    return out
