"""THE SECOND LOOK, WITH TONIGHT'S OWN NEWS IN IT (29 December 2026). Off: ``QB_NBA_LATE_NEWS``.

The second look (engine/nba/secondlook) counts a teammate out once he has missed a game. A man ruled out TONIGHT, his
first, it leaves out, and that is when the others' minutes move most: on 41 to 51% of a man's nights somebody who plays
15 minutes is newly out, 18 minutes of basketball a club a game on average.

WHAT IS NEW. Tonight's names count from the first game they miss, and the minutes line (its own fit, `B`) reads three
things more: how far over his usual a man ran in the games each of them missed (shrunk by 3 games), how alike the
missing man and he play (their rebounds against their assists), and what is left of the club's season
(engine/nba/stakes: the regulars of a settled club sit down, a club that is out plays its bench).

MEASURED on the box scores of 2023-24 to 27 December 2026, every man who runs 12 minutes, each season by a fit on the
other three full ones (76,428 man-games). Squared error of the minutes 38.00 to 35.53, 37.73 to 34.48, 37.36 to 34.85
and 36.27 to 33.85: 6.5, 8.6, 6.7 and 6.7% less, 8.6 to 14.7 standard errors. Every stat follows: points 1.6 to 2.1%
less, rebounds 1.1 to 1.6, assists 1.4 to 1.9, threes .6 to .9, steals and blocks .2 to .4. The stat lines are the
second look's own, unchanged. With the whole of tonight's news still to come it is no worse than the look as it is; from
a third of it known it is better.

WHAT IT DOES TO THE PICKS, and why it is off. On this season's 15,813 settled NBA picks the ones no number backs lost
5.7% before and 6.5% with it, the ones a number backs made .6% and 1.0%. But on the 2,154 REPORT PICKS and the 2,561
PARLAY LEGS it is flat: it moves 125 and 142 of them, those let in made 2.2 units and lost 10.5, those turned away made
6.3 and 6.5. Better minutes, not yet better tickets.
"""
from __future__ import annotations

import datetime as dt
import os
from math import exp, log

from . import secondlook, stakes

ENV = "QB_NBA_LATE_NEWS"
#: The minutes line: the second look's 22 inputs, then `extras`' seven. Least squares on 2023-24, 2024-25 and 2025-26.
B = (-1.9908, .7385, -.1576, .4061, .0744, .9828, -1.0094, 1.9285, .0609, -.1301, -1.9312, -1.1852, .0110, -.0703,
     -.0403, .3364, .6557, .0362, -1.5380, -.0617, .6036, -.8126, .2538, 1.0025, -.0601, -3.8002, 1.2948, 1.1696,
     -.6789)
#: A missing man counts who runs this many minutes, has missed this many games at most, inside this many days.
ROTATION, STREAK, DAYS = 15., 10, 30
#: What is still to be announced: a club loses 18 minutes of basketball to new absences by its tip, 11 assists per 100
#: minutes of it, and this share is public so many hours before (176 of them on the league's reports, 6 to 27 December).
NEWS, ASSISTS = 18., .11
KNOWN = ((0., 1.), (1., .94), (2., .70), (4., .68), (6., .57), (12., .34))


def on() -> bool:
    return str(os.environ.get(ENV, "off")).strip().lower() in ("on", "1", "true", "yes")


def share_known(kickoff, now=None) -> float:
    """The share of a game's new absences that is public ``now``, by the hours to its ``kickoff`` (ISO, with its zone).
    1.0 once it has started, and where the start cannot be read."""
    try:
        tip = dt.datetime.fromisoformat(str(kickoff).replace("Z", "+00:00"))
    except ValueError:
        return 1.
    if tip.tzinfo is None:
        return 1.
    hours = (tip - (now or dt.datetime.now(dt.timezone.utc))).total_seconds() / 3600.
    if hours <= 0:
        return 1.
    for (h0, s0), (h1, s1) in zip(KNOWN, KNOWN[1:]):
        if hours < h1:
            return s0 + (s1 - s0) * (hours - h0) / (h1 - h0)
    return KNOWN[-1][1]


class Fresh(secondlook.Look):
    """The second look with tonight's newly ruled-out men counted, and three things more read into the minutes: how he
    ran in the games each of them missed, how alike they play, and what is left of the club's season."""
    SINCE = 0

    def __init__(self):
        super().__init__()
        self.without = {}                       # man -> {(club, the man out): [his minutes over his usual, games]}
        self.won, self.gone_by = {}, {}         # club -> wins, games this season
        self._where = None
        self.unheard = 0.                       # minutes a club has still to lose to tonight's news (`hear`)

    def hear(self, kickoff, now=None) -> None:
        """How much of tonight's news is still to come for a game that starts at ``kickoff``."""
        self.unheard = NEWS * (1. - share_known(kickoff, now))

    def absent(self, team: str, date, out=None) -> tuple:
        mins, bigs, asts = super().absent(team, date, out)
        return (mins, bigs, asts) if out is None else (mins + self.unheard, bigs, asts + self.unheard * ASSISTS)

    def season(self, year) -> None:
        super().season(year)
        self.won, self.gone_by, self._where = {}, {}, None

    def _add_game(self, date, g: dict) -> None:
        ts = list(g["teams"])
        for t in ts:
            here = {m["id"] for m in g["men"] if m["team"] == t}
            outs = [i for i, r in self.roster.get(t, {}).items() if i not in here and r[1] >= ROTATION and r[4] <= DAYS]
            for m in g["men"]:
                q = self.men.get(m["id"])
                if m["team"] != t or not outs or q is None or not q.n:
                    continue
                w, over = self.without.setdefault(m["id"], {}), m["min"] - q.mins(8)
                for i in outs:
                    s = w.setdefault((t, i), [0., 0])
                    s[0] += over
                    s[1] += 1
            u = ts[1] if t == ts[0] else ts[0]
            if str(date) != stakes.cup_final():
                self.gone_by[t] = self.gone_by.get(t, 0) + 1
                self.won[t] = self.won.get(t, 0) + (g["teams"][t]["score"] > g["teams"][u]["score"])
        self._where = None
        super()._add_game(date, g)

    def where(self, team: str) -> tuple:
        """(what the club is still playing for, games left with tonight's), read only in its last ten: nothing before
        them, nothing once the 82 are played (the play-in and the playoffs are another matter)."""
        left = stakes.GAMES - self.gone_by.get(team, 0)
        if not 0 < left <= stakes.LAST:
            return "", left
        if self._where is None:
            from ..divisions import group_of
            self._where = stakes.standing([{"team": t, "wins": self.won.get(t, 0), "games": n}
                                           for t, n in self.gone_by.items()], lambda t: group_of("nba", t)[0])
        return self._where.get(team, {}).get("state", ""), left

    def _hands(self, man) -> float:
        """Rebounds against assists: how a big man's minutes go to another big man."""
        q = self.men[man]
        return log((q.rate("reb", 40) + .02) / (q.rate("ast", 40) + .02))

    def extras(self, man, team: str, date, out, m8: float) -> tuple:
        """The seven inputs the second look has not: see the module's docstring."""
        R = self.roster.get(team, {})
        gone = [i for i in (out or ()) if i in R and R[i][1] >= ROTATION and R[i][4] <= STREAK
                and (date - R[i][0]).days <= DAYS]
        w = self.without.get(man) or {}
        got = [w[team, i] for i in gone if (team, i) in w]
        own = sum(s[0] for s in got) / (sum(s[1] for s in got) + 3.)
        like = 0.
        if gone:
            mine = self._hands(man)
            like = sum(R[i][1] * exp(-abs(self._hands(i) - mine)) for i in gone if R[i][4] <= 3) / 30.
        state, left = self.where(team)
        safe, reg = state in ("locked", "top6", "playin"), m8 >= 24.
        return (own, like * (34. - min(m8, 34.)) / 10., like, (1. / left if safe and reg else 0.),
                (1. / left if safe and not reg else 0.), float(state == "out" and not reg),
                float(state == "climb" and not reg))

    def minutes(self, man, team: str, date, out, x: tuple) -> float:
        if out is None:
            return super().minutes(man, team, date, out, x)
        return secondlook._clip(sum(a * b for a, b in zip(B, x + self.extras(man, team, date, out, x[2]))), 2., 42.)
