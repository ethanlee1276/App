"""A SECOND LOOK AT AN NFL PICK, from box scores and snap counts alone (29 December 2026).

The NBA has had one since 28 December (engine/nba/secondlook): a man's numbers tonight worked out without ever seeing a
price, and a bet neither of its two numbers backs at its price is one the box scores do not back. This is football's.

  * FITTED: each stat on a line fitted to every man's game of 2015 to 2024 (his last two and his last eight games with the
    recent ones heavier, his snaps, his club's throws and runs, what tonight's defence allows, who is out around him);
  * PLAIN: his recent work times what tonight's defence allows, and nothing else.

A bet gets a VOTE from each number that puts it at or above what its price needs: 0, 1 or 2. The first number for yards
is turned into a chance by curves fitted to how far men land from it (`CURVE`); catches, throws, runs and scores by a
count's own spread (`SPREAD`).

WHAT IT IS GOOD FOR, AND WHAT IT IS NOT.
  * Its chances are true on games it never saw (2025 and 2026 to week 16, five lines a man-game, 39,000 man-games of the
    nine stats): receiving yards said 60 and 70 came in 59 and 70; carries 59 and 70 came in 64 and 73; catches 59 and
    70, 60 and 70. A quarterback's run a little high (said 66, 57), touchdowns a little low (said 59, 63).
  * AS A FILTER IT DOES NOT PAY. This season's settled picks at the price each was posted at: Most Likely, no vote 1,213
    at -2.8%, one 619 at -5.9%, two 462 at -7.7%; the reports' parlay legs, no vote 208 at -2.1%, one or two 189 at
    -6.1%. Only the reports' own picks lean its way: no vote 220 at -18.9 units (-10.1 to week 13, -8.8 after), one or
    two 191 at +6.5; votes shuffled inside a week, a market and a side refused -4.7% on average (3.3), it -8.6%.
  * Beside the price it adds a little on every settled prop of the season (9,536; 1.9 standard errors), all of it before
    week 14. So: off, and nothing is refused, until weeks it was not read on say otherwise.

SWITCH: QB_NFL_LOOK (off until the owner says yes). A look that cannot be made refuses nothing.

Standard library only; one read of `player_game_logs` a season, kept until the rows it read change (engine/logcache).
"""
from __future__ import annotations

import os
from math import exp, log

from ..nba.secondlook import over

ENV = "QB_NFL_LOOK"
KEY = "_second_look"

#: What is read of a man's game, by the names the history stores them under (engine/ingest NFL_USAGE_MARKETS).
STORED = ("snap_pct", "targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_cmp", "pass_yds",
          "pass_td", "pass_int", "rush_td", "rec_td")
#: The markets the look speaks to, and the stored stats each is the sum of.
MARKETS = {"receptions": ("receptions",), "rec_yds": ("rec_yds",), "rush_att": ("carries",), "rush_yds": ("rush_yds",),
           "rush_rec_yds": ("rush_yds", "rec_yds"), "pass_att": ("pass_att",), "pass_cmp": ("pass_cmp",),
           "pass_yds": ("pass_yds",), "pass_td": ("pass_td",), "pass_int": ("pass_int",),
           "anytime_td": ("rush_td", "rec_td")}
#: The work each market is made of: the volume his own number is read beside.
WORK = {"receptions": "targets", "rec_yds": "targets", "rush_att": "carries", "rush_yds": "carries",
        "rush_rec_yds": "touches", "pass_att": "pass_att", "pass_cmp": "pass_att", "pass_yds": "pass_att",
        "pass_td": "pass_att", "pass_int": "pass_att", "anytime_td": "touches"}
#: What a defence allows, read for each market: the volume, then what is done with it.
ALLOWS = {"receptions": ("pass_cmp", "pos_rec"), "rec_yds": ("pass_yds", "pos_yds"), "rush_att": ("carries", "carries"),
          "rush_yds": ("rush_yds", "rush_yds"), "rush_rec_yds": ("rush_yds", "pass_yds"),
          "pass_att": ("pass_att", "pass_att"), "pass_cmp": ("pass_cmp", "pass_cmp"), "pass_yds": ("pass_yds", "pass_att"),
          "pass_td": ("pass_td", "pass_yds"), "pass_int": ("pass_int", "pass_att"), "anytime_td": ("tds", "pos_yds")}
#: The work that goes free when a man is out: his targets, his carries, and a quarterback's throws.
OUT = ("targets", "carries", "pass_att")
PASSING = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int")
YARDS = ("rec_yds", "rush_yds", "rush_rec_yds", "pass_yds")
#: A little added to each stat before its logarithm: about a twentieth of an ordinary game of it.
EPS = {"receptions": .2, "rec_yds": 2., "rush_att": .4, "rush_yds": 2., "rush_rec_yds": 3., "pass_att": 1.5, "pass_cmp": 1.,
       "pass_yds": 10., "pass_td": .1, "pass_int": .1, "anytime_td": .05, "targets": .3, "carries": .4, "touches": .5}
#: Fewer games than this behind him and a man has no look; nor has one with less work than this a game.
MIN_GAMES = 3
MIN_WORK = {"targets": 1., "carries": 1.5, "touches": 2., "pass_att": 10.}
HALF = (2, 8)
DEC = {h: .5 ** (1. / h) for h in HALF}
#: What last season's games weigh in a man's and a club's numbers once a new one starts.
CARRY = .6
#: A club's own games are read with half forgotten every six, beside five games of the league's average.
CLUB_DEC, CLUB_K = .5 ** (1. / 6), 5.
CLUB = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "carries", "rush_yds", "tds")
#: Each market's line, in the order `inputs` builds it (fitted on 2015 to 2024).
B = {"receptions": (-0.1323, 0.6285, 0.1179, 0.3258, -0.0722, 0.1012, 0.639, 0.1801, 0.3301, 0.2292, 0.0225, -0.0964,
          -0.3078, 0.078, 0.0207, -0.388, -0.292, 0.1514, 0.1343, 0.0074, 0.0445, 0.0193, 0.0, 0.0942, -0.0588),
     "rec_yds": (1.1488, 0.4765, 0.0162, 0.4768, 0.0497, 0.1366, 0.5911, 0.2046, 0.3395, 0.2227, 0.0301, -0.0795,
          -0.3333, 0.0623, 0.0163, -0.6046, -0.2143, 0.2416, 0.1418, 0.0023, -0.1989, -0.0623, 0.0, 0.1075, -0.0654),
     "rush_att": (-0.2717, 0.5005, 0.1824, 0.5005, 0.1824, -0.0735, 0.2356, 0.1732, 0.3944, 0.3944, 0.0227, -0.0803,
          -0.2129, 0.0594, 0.0577, -0.4954, -0.9161, 0.0861, -0.0068, 0.0282, 0.1738, 0.2094, 0.1343, 0.1866, -0.022),
     "rush_yds": (0.0524, 0.7385, 0.0517, 0.2728, 0.1723, -0.0871, 0.3858, 0.1789, 0.4028, 0.4028, 0.0397, -0.063,
          -0.2203, 0.0425, 0.0686, -0.6642, -0.9679, 0.1363, 0.0202, 0.0197, 0.175, 0.3037, 0.2018, 0.1634, -0.006),
     "rush_rec_yds": (0.7585, 0.6368, 0.0013, 0.3147, 0.075, 0.0545, 0.56, 0.1811, 0.3588, 0.4271, 0.0285, -0.0711,
          -0.2818, 0.0514, 0.0336, -0.5384, -0.416, 0.1938, 0.0791, 0.0192, -0.0881, -0.0446, 0.0, 0.1494, -0.0557),
     "pass_att": (1.9759, 0.2142, 0.0038, 0.2142, 0.0038, -0.2117, 0.1116, -0.0056, 0.1834, 0.1834, 0.0098, -0.1261,
          -0.1035, 0.0238, -0.0108, 0.2978, -0.2204, 0.1798),
     "pass_cmp": (1.8021, 0.6689, -0.2293, -0.2347, 0.296, -0.1907, 0.0429, -0.0012, 0.2731, 0.2731, 0.0274, -0.1393,
          -0.1125, 0.0427, -0.0174, 0.3162, -0.2319, 0.1934),
     "pass_yds": (2.5903, 0.5905, -0.2788, -0.1105, 0.2356, -0.2157, 0.2635, -0.0066, 0.7678, -0.3287, 0.035,
          -0.1319, -0.1469, 0.0304, -0.0148, 0.1283, -0.1251, 0.2451),
     "pass_td": (-0.6733, 0.3492, -0.0866, 0.2447, -0.044, -0.0912, 0.2905, -0.0005, 0.1867, 0.2282, 0.1104, -0.0783,
          -0.1347, 0.0177, 0.0173, -0.054, -0.043, 0.6043),
     "pass_int": (-1.2453, 0.1266, -0.0409, 0.269, 0.0927, -0.5107, 0.6529, -0.1257, 0.2887, 0.0007, -0.0418,
          -0.0336, -0.3061, 0.0341, -0.0168, -0.0183, -0.4604, 0.0234),
     "anytime_td": (-2.428, 0.2359, -0.0511, 0.7705, 0.0784, 0.1242, 0.5077, 0.2077, 0.5297, 0.094, 0.103, -0.1138,
          -0.3039, 0.0039, 0.0334, -0.8416, -0.3873, 0.8034, 0.0819, 0.0054, -0.2352, 0.0623, -0.0804, 0.1134,
          -0.141)}
#: How wide each count runs around its number: variance = a x mean^c (the same seasons).
SPREAD = {"receptions": (1.6105, 0.8618),
     "rush_att": (2.9666, 0.9469),
     "pass_att": (392.2421, -0.475),
     "pass_cmp": (67.0107, -0.2024),
     "pass_td": (0.92, 0.7519),
     "pass_int": (1.0037, 0.7796),
     "anytime_td": (0.881, 0.8993)}
#: Yards: the chance of the over = 1 / (1 + e^-z), z on (1, r, r^2, m, r x m) for r = ln(line / number) and
#: m = ln(number / 40), the same seasons.
CURVE = {"rec_yds": (-0.3357, -2.0208, -0.3792, 0.2231, -0.7347),
     "rush_yds": (-0.3233, -2.189, -0.5467, 0.2587, -0.5613),
     "rush_rec_yds": (-0.3534, -2.1025, -0.4519, 0.2005, -0.965),
     "pass_yds": (0.2073, 3.7409, -1.6346, -0.1391, -5.2401)}


def on() -> bool:
    """Is the look in force: off until the box's switch says on."""
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def _clip(x: float, a: float, b: float) -> float:
    return a if x < a else b if x > b else x


def _ln(x: float) -> float:
    return log(x if x > 1e-3 else 1e-3)


def _group(pos) -> str:
    p = str(pos or "").upper()
    return p if p in ("QB", "RB", "TE") else "RB" if p in ("FB", "HB") else "WR"


def chance(mean: float, market: str, side: str, line: float) -> float:
    """The chance of a side of a line with this number; a push is left out of it."""
    mean = max(float(mean), 1e-3)
    if market in YARDS:
        r, m = _ln(max(float(line), .5) / mean), _ln(mean / 40.)
        z = sum(a * b for a, b in zip(CURVE[market], (1., r, r * r, m, r * m)))
        o = 1. / (1. + exp(-_clip(z, -12., 12.)))
    else:
        a, c = SPREAD[market]
        o, push = over(float(line), mean, max(a * mean ** c, mean))
        if push:
            o = o / max(1e-9, 1. - push)
    return o if str(side).upper() in ("OVER", "YES") else 1. - o


class Man:
    """One man so far: his work and what he made of it, the last two and the last eight games heavier."""
    __slots__ = ("s", "w", "n", "ns", "last", "team", "pos", "snap", "outs")

    def __init__(self):
        self.s = {h: {} for h in HALF}
        self.w = {h: 0. for h in HALF}
        self.n = self.ns = 0
        self.last = self.team = None
        self.pos, self.snap = "", 0.
        self.outs = {k: 0. for k in OUT}          # the work out around him, his recent games

    def avg(self, k: str, h: int) -> float:
        if k == "touches":
            return self.avg("targets", h) + self.avg("carries", h)
        return self.s[h].get(k, 0.) / self.w[h] if self.w[h] else 0.

    def add(self, g: dict, team: str, when: tuple, gone: dict) -> None:
        for h in HALF:
            d = DEC[h]
            s = self.s[h]
            for k in STORED:
                s[k] = s.get(k, 0.) * d + g.get(k, 0.)
            self.w[h] = self.w[h] * d + 1.
        for k in self.outs:
            self.outs[k] = .75 * self.outs[k] + .25 * gone[k]
        self.n += 1
        self.ns += 1
        self.last, self.team, self.pos = when, team, g.get("pos") or self.pos
        self.snap = g.get("snap_pct", 0.)


class Look:
    """The league's box scores, a week at a time, oldest first (`season`, `add_week`); then `project` for a man."""

    def __init__(self):
        self.men, self.clubs, self.roster = {}, {}, {}
        self.lg = {}
        self.seas = None

    def season(self, year) -> None:
        """A new season: everybody keeps a part of what he was (`CARRY`)."""
        self.seas = int(year)
        self.roster = {}
        for p in self.men.values():
            p.ns = 0
            for h in HALF:
                p.w[h] *= CARRY
                p.s[h] = {k: v * CARRY for k, v in p.s[h].items()}
        for c in self.clubs.values():
            for k in c:
                c[k] *= CARRY

    def _club(self, t: str) -> dict:
        return self.clubs.setdefault(t, {})

    def _mean(self, k: str) -> float:
        n = self.lg.get("n", 0.)
        return max(self.lg.get(k, 0.) / n, 1e-6) if n else 1.

    def _reads(self, t: str, k: str, kind: str) -> float:
        """What this club does (``kind`` "own") or allows ("al") of ``k`` a game, over the league's average."""
        c, g = self._club(t), self._mean(k)
        return (c.get(kind + k, 0.) + CLUB_K * g) / (c.get("n", 0.) + CLUB_K) / g

    def absent(self, team: str, week: int, out=None) -> dict:
        """{"targets", "carries", "pass_att"}: the work a game of the men out, those named in ``out``, or with none
        given everyone who missed the club's last game."""
        got = {k: 0. for k in OUT}
        for i, r in self.roster.get(team, {}).items():
            if r["missed"] > 6 or not ((i in out) if out is not None else r["missed"] >= 1):
                continue
            for k in got:
                got[k] += r[k]
        return got

    def inputs(self, p: Man, market: str, team: str, opp: str, home: bool, week: int, gone: dict) -> list:
        """One market's line, as fitted: the numbers `B` multiplies."""
        parts, work = MARKETS[market], WORK[market]
        e, ew = EPS[market], EPS[work]
        m2, m8 = (sum(p.avg(k, h) for k in parts) + e for h in HALF)
        w2, w8 = (p.avg(work, h) + ew for h in HALF)
        s2, s8 = p.avg("snap_pct", 2) + .03, p.avg("snap_pct", 8) + .03
        g = _group(p.pos)
        a1, a2 = ALLOWS[market]
        a2 = a2.replace("pos", g) if a2.startswith("pos_") else a2
        off = week - p.last[1] if p.last and p.last[0] == self.seas else 1
        new = 1. if p.team != team else 0.
        free = {k: _clip(gone[k] - p.outs[k], -20., 20.) / 10. for k in gone}
        f = [1., _ln(m8), _ln(m2) - _ln(m8), _ln(w8), _ln(w2) - _ln(w8), _ln(s8), _ln(s2) - _ln(s8),
             _ln(p.snap + .03) - _ln(s8), _ln(self._reads(opp, a1, "al")), _ln(self._reads(opp, a2, "al")),
             1. if home else 0., 1. if off >= 3 else 0., new, 1. if week <= 3 else 0., 1. if week >= 17 else 0.,
             _ln(self._reads(team, "pass_att", "own")), _ln(self._reads(team, "carries", "own")),
             _ln(self._reads(team, "tds", "own"))]
        if market not in PASSING:
            f += [free["targets"], free["carries"], 1. if g == "RB" else 0., 1. if g == "TE" else 0.,
                  1. if g == "QB" else 0., free["carries"] if g == "RB" else 0., 1. if free["pass_att"] >= 1. else 0.]
        return f

    def reads(self, p: Man, market: str) -> bool:
        """Does the look speak to this market for this man: enough games, and enough of the work."""
        qb = p is not None and _group(p.pos) == "QB"
        if p is None or p.n < MIN_GAMES or (market in PASSING and not qb):
            return False
        if qb and market in ("receptions", "rec_yds", "rush_rec_yds"):
            return False
        return p.avg(WORK[market], 8) >= MIN_WORK[WORK[market]]

    def project(self, man, team: str, opp: str, home: bool, week: int, out=None) -> dict | None:
        """{a market: (the fitted number, the plain one)}, or None for a man the look does not know."""
        p = self.men.get(man)
        if p is None:
            return None
        gone, o = self.absent(team, week, out), {}
        for market, parts in MARKETS.items():
            if not self.reads(p, market):
                continue
            fitted = exp(_clip(sum(a * b for a, b in zip(B[market], self.inputs(p, market, team, opp, home, week, gone))),
                               -6., 7.))
            o[market] = (fitted, self.plain(p, market, opp))
        return o or None

    def plain(self, p: Man, market: str, opp: str) -> float:
        """His recent games, two parts the last eight to one the last two, times what this defence allows."""
        mine = sum(2. * p.avg(k, 8) + p.avg(k, 2) for k in MARKETS[market]) / 3.
        return mine * _clip(self._reads(opp, ALLOWS[market][0], "al"), .8, 1.25)

    def add_week(self, week: int, games: list) -> None:
        """One finished week: [{"teams": {club: {"home"}}, "men": [{"id", "team", "pos", a stat}]}]."""
        for g in games:
            ts = list(g["teams"])
            for t in ts:
                u = ts[1] if t == ts[0] else ts[0]
                here = {m["id"]: m for m in g["men"] if m["team"] == t}
                R = self.roster.setdefault(t, {})
                gone = {k: 0. for k in OUT}
                for i, r in R.items():
                    if i not in here and r["missed"] <= 6:
                        for k in gone:
                            gone[k] += r[k]
                for i, m in here.items():
                    p = self.men.setdefault(i, Man())
                    p.add(m, t, (self.seas, week), gone)
                    R[i] = {**{k: p.avg(k, 8) for k in OUT}, "missed": 0}
                for i, r in R.items():
                    if i not in here:
                        r["missed"] += 1
                tot = {k: sum(m.get(k, 0.) for m in here.values()) for k in STORED}
                tot["tds"] = tot["rush_td"] + tot["rec_td"]
                for q in ("RB", "TE", "WR"):
                    tot[q + "_rec"] = sum(m.get("receptions", 0.) for m in here.values() if _group(m.get("pos")) == q)
                    tot[q + "_yds"] = sum(m.get("rec_yds", 0.) for m in here.values() if _group(m.get("pos")) == q)
                tot["QB_rec"] = tot["QB_yds"] = 1.
                keys = [k for k in tot if k not in ("snap_pct", "rush_td", "rec_td", "targets", "receptions", "rec_yds")]
                a, b = self._club(t), self._club(u)
                for c, kind in ((a, "own"), (b, "al")):
                    for k in keys:
                        c[kind + k] = c.get(kind + k, 0.) * CLUB_DEC + tot[k]
                a["n"] = a.get("n", 0.) * CLUB_DEC + 1.
                self.lg["n"] = self.lg.get("n", 0.) * .995 + 1.
                for k in keys:
                    self.lg[k] = self.lg.get(k, 0.) * .995 + tot[k]


# --- the box's rows ----------------------------------------------------------------------------

def _name(who) -> str:
    from ..sources.oddsapi import normalize_name
    return normalize_name(str(who or ""))


def _club_of(code) -> str:
    from .. import divisions
    return divisions.canonical("nfl", code)


def season_weeks(conn, season: int, before: int | None = None) -> list:
    """[(week, games)] of one stored season, oldest first, the weeks before ``before`` only: the offence's men who
    played, each game its two clubs."""
    q = ("SELECT period, player, team, opponent, position, market, value FROM player_game_logs "
         "WHERE sport='nfl' AND season=? AND market IN (%s)" % ",".join("?" * len(STORED)))
    men: dict = {}
    for period, player, team, opp, pos, market, value in conn.execute(q, (int(season), *STORED)):
        try:
            week = int(str(period))
        except ValueError:
            continue
        if week < 1 or (before is not None and week >= int(before)) or str(pos or "").upper() not in (
                "QB", "RB", "FB", "HB", "WR", "TE"):
            continue
        team, opp = _club_of(team), _club_of(opp)
        m = men.setdefault((week, team, _name(player)), {"id": _name(player), "team": team, "opp": opp, "pos": ""})
        m["pos"] = m["pos"] or str(pos).upper()
        m[market] = float(value or 0.)
    weeks: dict = {}
    for (week, team, _i), m in men.items():
        if not team or not m["opp"] or team == m["opp"]:
            continue
        g = weeks.setdefault(week, {}).setdefault(frozenset((team, m["opp"])), {"teams": {}, "men": []})
        g["teams"].setdefault(team, {})
        g["men"].append(m)
    return [(w, [g for g in weeks[w].values() if len(g["teams"]) == 2]) for w in sorted(weeks)]


def walked(conn, season: int, week: int) -> Look:
    """The look walked through last season and this one's weeks before ``week``, kept until the rows it read change."""
    from .. import logcache

    def make():
        look = Look()
        for year, before in ((int(season) - 1, None), (int(season), week)):
            look.season(year)
            for w, games in season_weeks(conn, year, before):
                look.add_week(w, games)
        return look
    return logcache.memo(conn, "second_look", "nfl", [int(season) - 1, int(season)], make, code=__file__,
                         extra=[int(season), int(week)])


def tonight(look: Look, week: int, games: list, hurt=None) -> dict:
    """{a man: {"team", a market: [the fitted number, the plain one]}} for the clubs of ``games`` ([{"home", "away"}]).
    ``hurt`` is the set of men the injury report rules out: they are out, and so is a man gone three games, whom the
    weekly report no longer names (None: no report was read, and everybody who missed the last game is taken as out)."""
    out: dict = {}
    for g in games or []:
        h, a = _club_of(g.get("home")), _club_of(g.get("away"))
        if not h or not a:
            continue
        for t, u in ((h, a), (a, h)):
            gone = None if hurt is None else set(hurt) | {
                i for i, r in look.roster.get(t, {}).items() if r["missed"] >= 3}
            for i in look.roster.get(t, {}):
                if look.men[i].team != t or (hurt and i in hurt):
                    continue
                o = look.project(i, t, u, t == h, int(week), out=gone)
                if o:
                    out[i] = {"team": t, **{k: [round(x, 3), round(y, 3)] for k, (x, y) in o.items()}}
    return out


def build(conn, season: int, week: int, games: list, hurt=None) -> dict:
    """What the board carries for tonight (`KEY`): {"men": `tonight`}. Never raises: {"men": {}, "error": ...} where it
    could not be made, and nothing is refused."""
    if not on():
        return {"men": {}, "off": True}
    try:
        return {"men": tonight(walked(conn, season, week), week, games, hurt), "news": hurt is not None}
    except Exception as exc:                                 # noqa: BLE001
        return {"men": {}, "error": f"{type(exc).__name__}: {exc}"[:160]}


def votes(table: dict | None, bet: dict) -> int | None:
    """How many of the two numbers put this bet at or above what its price needs: 0, 1 or 2. None where the look has
    nothing to say: a man it does not know, a market it does not read, no price."""
    market = str(bet.get("market") or "").lower()
    got = (((table or {}).get("men") or {}).get(_name(bet.get("player"))) or {}).get(market)
    side = str(bet.get("side") or "").upper()
    if not got or side not in ("OVER", "UNDER", "YES", "NO"):
        return None
    try:
        line, odds = float(.5 if market == "anytime_td" else bet.get("line")), float(bet.get("odds"))
    except (TypeError, ValueError):
        return None
    if abs(odds) < 100:
        return None
    needs = 100. / (odds + 100.) if odds > 0 else -odds / (100. - odds)
    return sum(1 for mean in got if chance(mean, market, side, line) >= needs)


def refuses(table: dict | None, bet: dict) -> bool:
    """A bet neither number backs. False with the look off, and where it has nothing to say."""
    return bool(table) and on() and votes(table, bet) == 0
