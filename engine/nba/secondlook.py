"""A SECOND LOOK AT AN NBA PICK, from the box scores alone (28 December 2026).

The owner: "NBA has been struggling, it feels like ... we've collected enough data to where we can start learning from our
own mistakes and figure out what works, what doesn't". Our own NBA chance is pulled more than half way to the market's
before it is shown (engine/nba/prob), so it seldom tells a good price from a bad one, and the reports paid -180 to -250 on
numbers the box scores did not back. This look never sees a price. It makes two numbers for a man's line:

  * FITTED: his minutes tonight, then each stat, on lines fitted to every man's game of 2023-24 to 2025-26 (his form over
    3, 8, 20 and 40 games, starting, rest, who is out, who is back, the club he meets and what it allows, the pace);
  * PLAIN: his recent minutes, times his rate, times what tonight's opponent allows.

A bet gets a VOTE from each number that puts it at or above what its price needs: 0, 1 or 2. ONE IS ENOUGH; a bet with
NONE is one the box scores do not back, and rides no NBA parlay (engine/gameparlays.legs_for), so it is no pick on its
report's card either (gamereport.PICKS_ARE_LEGS) and on no SGPX.

WHAT IT DID, walked forward day by day over every settled NBA pick from 14 October to 27 December 2026 (each day read only
the days before it), at the price each was posted at:
  * the legs our parlays rode: 0 votes 1,430 at -134.7 units (-29.3 to 8 December, -105.4 after); 1 or 2 votes 1,131 at
    +20.3 (+17.2 and +3.1);
  * read with only what the box holds, two seasons, no positions: the reports' picks 1,150 with none at -104.5 units and 825
    with one or two at +36.8 (+18.6 and +18.2).
  * It is a filter, not an edge: votes shuffled among the same day's bets on the same market never did as well (a second
    reader, 500 tries), and a bet with two votes does no better than one with one.

THE BOX DOES NOT KNOW A MAN'S POSITION (its rows say started or not), so the terms that ask for one read nothing. They are
left in the lines as fitted. Same yes or no as with them on 93 of 100 bets.

WHO IS OUT comes from the injury report the build already reads: a man who missed his club's last game and is still ruled
out leaves minutes, one who missed two or more and is off the report takes his back. With no report read, everybody who
missed the last game is taken as out.

SWITCH: QB_NBA_SECOND_LOOK=off (on by the owner's word, 28 December 2026: "Yes to everything if it makes shit better").
A look that cannot be made refuses nothing.

Standard library only; one read of `player_game_logs` a season, kept until the rows it read change (engine/logcache).
"""
from __future__ import annotations

import datetime as dt
import os
from collections import deque
from math import exp, floor, log, log1p

ENV = "QB_NBA_SECOND_LOOK"
#: Where the build keeps tonight's numbers for the parlays: an underscore key, dropped at the publish (engine/gate).
KEY = "_second_look"

STATS = ("pts", "reb", "ast", "stl", "blk", "fg3m")
RATED = STATS + ("fga", "fg3a", "oreb")
COMBO = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast")}
#: What each man's row must carry to be read (the rows of one man-game, `player_game_logs`).
STORED = ("min", "pts", "reb", "ast", "stl", "blk", "fg3m", "fga", "fg3a", "fta", "oreb", "tov")
#: A season's rows are read only where this share of its man-games carry the shots and the glass: the possessions, and
#: the points and threes lines, are counted from them.
WHOLE = 0.95
#: Fewer games than this behind him and a man has no look.
MIN_GAMES = 5

EPS = {"pts": .02, "reb": .01, "ast": .005, "stl": .003, "blk": .002, "fg3m": .003}
#: What an opponent allows, read for each stat (threes: the threes it lets men take).
ALLOWS = {"pts": "pts", "reb": "reb", "ast": "ast", "stl": "stl", "blk": "blk", "fg3m": "fg3a"}
#: The minutes line (ridge, 2023-24 to 2025-26): see `project` for what each number multiplies.
MIN_B = (2.8623, .8306, -.3907, .2586, .1018, 2.2131, -1.1248, .7052, .6295, .0268, -1.8103, -.9109, .0636, -.0941,
         -.0708, .3629, .5148, -.0144, -1.2274, .0429, .9046, -.7749)
#: Each stat's line (Poisson, the same seasons), in the order `project` builds it.
B = {"pts": (-.1472, 1.0349, .8595, .7419, -.0029, -.0046, .0165, -.0055, .0192, .0022, .0082, -.0949, -.0063, .0614,
             .0141, .0092, .0009, -.0311, .1792, 1.0046),
     "reb": (-.1355, 1.0008, .9979, .4351, -.0028, -.0052, .0048, -.0117, .1441, .0128, -.0006, -.0501, -.0224, .0288,
             .0087, .0470, .0219, .0002, .7900, -.0156, .0166, .0134, -.2045),
     "ast": (-.3433, 1.0652, .9778, .5693, .0334, .0023, .0296, -.0188, .2157, -.0034, .0235, -.1314, -.0114, -.0557,
             .0150, -.0121, -.0250, -.0294, .9728, .1658),
     "stl": (-.4538, .9412, .8265, .0289, .0136, .0030, -.0127, -.0186, .1243, .0142, -.0139, -.0264, -.0123, .0483,
             .0181, -.0730, -.0338, -.0560, .7904),
     "blk": (-.1996, .9314, .9438, .0809, .0166, .0158, .0405, -.0393, .6404, .0111, -.0280, -.0033, .0115, -.0072,
             .0525, .1164, .0556, .0590, .7568),
     "fg3m": (-.3819, 1.0092, .5497, .0271, .0452, -.0074, .0277, -.0117, -.0615, .0167, .0162, -.1024, .0109, .0252,
              .0056, -.0354, -.0099, -.0213, .9992, .5481, .7856)}
#: How wide each stat runs around its number: variance = a x mean^c (the same seasons).
SPREAD = {"pts": (5.5592, .7836), "reb": (1.4386, .9942), "ast": (1.3143, .9721), "stl": (1.0775, .9322),
          "blk": (1.1171, 1.0131), "fg3m": (1.0966, 1.2711), "pra": (10.308, .6182), "pts_reb": (8.1878, .6770),
          "pts_ast": (6.6151, .7250), "reb_ast": (2.3888, .8149)}
#: How this season's scoring runs against the fitted lines so far: about 400 of the average man's games of "as fitted"
#: behind it, half of what it has seen forgotten every 10 days.
DRIFT_BASE = {"pts": 12., "reb": 4.5, "ast": 2.9, "stl": .9, "blk": .5, "fg3m": 1.4}
DRIFT_K, DRIFT_HALF = 400., 10.
#: Club-games of last season's league average mixed into this season's.
LEAGUE_K = 100.
HM, HR = (3, 8, 20), (10, 40)
DM = {h: .5 ** (1. / h) for h in HM}
DR = {h: .5 ** (1. / h) for h in HR}


def on() -> bool:
    """Is the look in force: the box's switch where it is set, else the owner's word."""
    return os.environ.get(ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _clip(x: float, a: float, b: float) -> float:
    return a if x < a else b if x > b else x


def _ln(x: float) -> float:
    return log(x if x > 1e-3 else 1e-3)


def over(line: float, mean: float, var: float) -> tuple[float, float]:
    """(P(X > line), P(X = line) where the line is a whole number) for a count with this mean and variance: a negative
    binomial, or a Poisson where the variance is no wider than the mean."""
    mean = max(mean, 1e-4)
    k = floor(line + 1e-9)
    s = p = 0.
    if var <= mean * 1.0001:
        p = exp(-mean)
        for i in range(k + 1):
            if i:
                p *= mean / i
            s += p
    else:
        r = mean * mean / (var - mean)
        q = mean / (r + mean)
        p = exp(r * log1p(-q))
        for i in range(k + 1):
            if i:
                p *= (r + i - 1.) / i * q
            s += p
    return max(0., 1. - s), (p if abs(line - k) < 1e-9 else 0.)


def chance(mean: float, stat: str, side: str, line: float) -> float:
    """The chance of a side of a line on a stat (or a sum of stats) with this number; a push is left out of it."""
    a, c = SPREAD[stat]
    o, push = over(line, mean, max(a * max(mean, .05) ** c, mean))
    if push:
        o = o / max(1e-9, 1. - push)
    return o if str(side).upper() == "OVER" else 1. - o


class Man:
    """One man's box scores so far: his minutes and rates with the recent games heavier, and his last few as they were."""
    __slots__ = ("m", "md", "r", "rm", "rd", "l5", "st", "lm", "ls", "ld", "team", "n", "ns", "seas", "o5")

    def __init__(self):
        self.m = {h: 0. for h in HM}
        self.md = {h: 0. for h in HM}
        self.r = {(k, h): 0. for k in RATED for h in HR}
        self.rm = {h: 0. for h in HR}
        self.rd = {h: 0. for h in HR}
        self.l5 = {k: deque(maxlen=5) for k in STATS}
        self.st = deque(maxlen=10)                  # did he start, his last ten
        self.o5 = deque(maxlen=5)                   # the minutes out around him, his last five
        self.lm = self.ls = 0.                      # his last game: minutes, started
        self.ld = self.team = self.seas = None
        self.n = self.ns = 0                        # games ever, games this season

    def mins(self, h: int) -> float:
        return self.m[h] / self.md[h]

    def rate(self, k: str, h: int) -> float:
        return (self.r[k, h] / self.rd[h]) / max(self.rm[h] / self.rd[h], 1.) if self.rd[h] else 0.

    def add(self, g: dict, team: str, date, season, gone: float) -> None:
        x = g["min"]
        for h in HM:
            self.m[h] = self.m[h] * DM[h] + x
            self.md[h] = self.md[h] * DM[h] + 1.
        for h in HR:
            self.rm[h] = self.rm[h] * DR[h] + x
            self.rd[h] = self.rd[h] * DR[h] + 1.
            for k in RATED:
                self.r[k, h] = self.r[k, h] * DR[h] + g[k]
        for k in STATS:
            self.l5[k].append(g[k])
        self.ns = self.ns + 1 if self.seas == season else 1
        self.st.append(1. if g["starter"] else 0.)
        self.o5.append(gone)
        self.lm, self.ls, self.ld, self.team, self.seas = x, (1. if g["starter"] else 0.), date, team, season
        self.n += 1


class Look:
    """The league's box scores, a day at a time, oldest first (`season`, `add_day`); then `project` for a man tonight."""

    #: A man out tonight counts from this many games already missed: from one. The look that counts tonight's own news
    #: (engine/nba/latenews) reads him from none.
    SINCE = 1

    def __init__(self):
        self.men, self.clubs, self.roster = {}, {}, {}
        self.prev, self.sum, self.gn, self.seas = None, {}, 0, None
        self.da, self.dn, self.dd = {}, {}, None

    def season(self, year) -> None:
        """A new season: the clubs, the league's averages and the drift start again; the men keep their history."""
        if self.gn:
            self.prev = {k: x / self.gn for k, x in self.sum.items()}
        self.clubs, self.roster = {}, {}
        self.sum = {k: 0. for k in ("poss", "pts", "reb", "ast", "fg3a", "stl", "blk")}
        self.gn, self.seas, self.dd = 0, year, None
        self.da = {k: 0. for k in STATS}
        self.dn = {k: 0. for k in STATS}

    def _league(self, k: str) -> float:
        p = (self.prev or {}).get(k)
        if p:
            return max(1e-9, (self.sum[k] + LEAGUE_K * p) / (self.gn + LEAGUE_K))
        return max(1e-9, self.sum[k] / self.gn if self.gn else {"poss": 99., "pts": 114.}.get(k, 1.))

    def _club(self, t: str) -> dict:
        return self.clubs.setdefault(t, dict(n=0, poss=0., margin=0., treb=0., days=[],
                                             al={k: 0. for k in ("pts", "reb", "ast", "fg3a", "stl", "blk")}))

    def _allows(self, t: str, k: str) -> float:
        c, g = self._club(t), self._league(k)
        return ((c["al"][k] + 8. * g) / (c["n"] + 8.)) / g if g > 1e-6 else 1.

    def absent(self, team: str, date, out=None) -> tuple[float, float, float]:
        """(minutes, big men's minutes, assists) of the rotation men out: those named in ``out``, or with none given
        everyone who missed the club's last game."""
        mins = bigs = asts = 0.
        for i, r in self.roster.get(team, {}).items():
            if r[1] < 15 or (date - r[0]).days > 30 or r[4] > 10:
                continue
            if (i in out) if out is not None else r[4] >= 1:
                mins += r[1]
                asts += r[1] * r[2]
                bigs += r[1] if r[3] in ("C", "PF") else 0.
        return mins, bigs, asts

    def hear(self, kickoff, now=None) -> None:
        """How much of tonight's injury news is still to come. The look counts nobody newly out, so nothing."""

    def minutes(self, man, team: str, date, out, x: tuple) -> float:
        """His minutes tonight, off the line's own inputs."""
        return _clip(sum(a * b for a, b in zip(MIN_B, x)), 2., 42.)

    def project(self, man, team: str, opp: str, home: bool, date, out=None, opp_out=None, back: float = 0.,
                pos: str = "") -> dict | None:
        """{"min", a stat: the fitted number, "plain_" + a stat: the plain one}, or None with fewer than MIN_GAMES
        games behind him. ``out`` and ``opp_out`` name the men out for each club (None: not known), ``back`` is the
        minutes of the men his own club has back."""
        p = self.men.get(man)
        if p is None or p.n < MIN_GAMES:
            return None
        A, O = self._club(team), self._club(opp)
        m3, m8, m20 = p.mins(3), p.mins(8), p.mins(20)

        def g6(c, k, base):
            return (c[k] + 6. * base) / (c["n"] + 6.)
        pm = _clip(g6(A, "margin", 0.) - g6(O, "margin", 0.) + (2.2 if home else -2.2), -15., 15.)
        ap = abs(pm)
        rest = (date - A["days"][-1]).days if A["days"] else 7
        b2b = 1. if rest <= 1 else 0.
        busy = sum(1 for d in A["days"][-5:] if (date - d).days <= 5)
        off = min((date - p.ld).days, 30)
        st, s10 = p.ls, sum(p.st) / len(p.st)
        new, h = (0. if p.team == team else 1.), (1. if home else 0.)
        tot, big, asts = self.absent(team, date, out)
        otot, obig, _ = self.absent(opp, date, opp_out)
        usual = sum(p.o5) / len(p.o5) if p.o5 else 0.
        fr = _clip(tot - usual, -60., 90.) / 30.
        ns = p.ns if p.seas == self.seas else 0
        x = (1., m3, m8, m20, p.lm, st, s10, st * m8 / 30., b2b, 1. if busy >= 3 else 0., 1. if off >= 8 else 0.,
             1. if 5 <= off < 8 else 0., ap, ap * st, max(pm, 0.) * st, fr, fr * (34. - min(m8, 34.)) / 10., h, new,
             m8 * m8 / 30., min(ns, 20) / 20., back / 30.)
        xm = self.minutes(man, team, date, out, x)
        o = {"min": xm, "m8": m8}
        lp = self._league("poss")
        pace = _ln(g6(A, "poss", lp) * g6(O, "poss", lp) / 1e4)
        tail = (st, h, b2b, pace, pm / 10., ap / 10., new, fr / 2., _clip(tot, 0., 150.) / 60.,
                _clip(otot, 0., 150.) / 60., float(pos == "C"), float(pos in ("PF", "F")), float(pos == "SF"))
        for k in STATS:
            e = EPS[k]
            r10, r40 = p.rate(k, 10) + e, p.rate(k, 40) + e
            al = self._allows(opp, ALLOWS[k])
            l5 = sum(p.l5[k]) / len(p.l5[k])
            f = [1., _ln(xm), _ln(r40), _ln(r10) - _ln(r40), _ln((l5 + 20. * e) / (r40 * max(m8, 1.) + 20. * e))]
            f.extend(tail)
            if k == "pts":
                f += [_ln(p.rate("fga", 40) + .05), _ln(al)]
            elif k == "reb":
                f += [_ln(al), _ln((p.rate("oreb", 40) + .01) / (p.rate("reb", 40) + .02)), _clip(big, 0., 60.) / 30.,
                      _clip(obig, 0., 60.) / 30., _ln(g6(A, "treb", self._league("reb")) / self._league("reb"))]
            elif k == "ast":
                f += [_ln(al), _clip(asts, 0., 15.) / 10.]
            elif k == "fg3m":
                f += [_ln(al), _ln(p.rate("fg3a", 40) + .01),
                      _ln(p.rate("fg3a", 10) + .01) - _ln(p.rate("fg3a", 40) + .01)]
            else:
                f.append(_ln(al))
            o["raw_" + k] = exp(_clip(sum(a * b for a, b in zip(B[k], f)), -8., 6.))
            o[k] = o["raw_" + k] * self._drift(k, date)
            o["plain_" + k] = m8 * (.75 * (r40 - e) + .25 * (r10 - e)) * _clip(al, .8, 1.25)
        for c, ks in COMBO.items():
            o[c] = sum(o[k] for k in ks)
            o["plain_" + c] = sum(o["plain_" + k] for k in ks)
        return o

    def _drift(self, k: str, date) -> float:
        """How this season's scoring runs against the fitted lines so far (days before ``date`` only)."""
        w = .5 ** ((date - self.dd).days / DRIFT_HALF) if self.dd else 0.
        b = DRIFT_K * DRIFT_BASE[k]
        return (self.da[k] * w + b) / (self.dn[k] * w + b)

    def _who_was_back(self, g: dict) -> dict:
        """{club: (the men out who had already missed one, the minutes of the men back from two or more)} of a finished
        game: what the day's injury report told a reader before it."""
        o = {}
        for t in g["teams"]:
            here = {m["id"] for m in g["men"] if m["team"] == t}
            R = self.roster.get(t, {})
            o[t] = ({i for i, r in R.items() if i not in here and r[4] >= self.SINCE},
                    sum(r[1] for i, r in R.items() if i in here and r[4] >= 2 and r[1] >= 15))
        return o

    def add_day(self, date, games: list) -> None:
        """One finished day: the drift first, then every man and club. THE DRIFT IS MEASURED IN THE SAME STATE OF
        KNOWLEDGE THE NUMBERS ARE USED IN: measured blind to the men back and used with them known, every number
        came out 2.5% low."""
        A = {k: 0. for k in STATS}
        N = {k: 0. for k in STATS}
        for g in games:
            ts = list(g["teams"])
            info = self._who_was_back(g)
            for m in g["men"]:
                q = self.men.get(m["id"])
                if q is None or q.n < MIN_GAMES or q.mins(8) < 12:
                    continue
                t = m["team"]
                u = ts[1] if t == ts[0] else ts[0]
                o = self.project(m["id"], t, u, g["teams"][t]["home"], date, out=info[t][0], opp_out=info[u][0],
                                 back=info[t][1], pos=m.get("pos") or "")
                for k in STATS:
                    A[k] += m[k]
                    N[k] += o["raw_" + k]
        w = .5 ** ((date - self.dd).days / DRIFT_HALF) if self.dd else 0.
        for k in STATS:
            self.da[k] = self.da[k] * w + A[k]
            self.dn[k] = self.dn[k] * w + N[k]
        self.dd = date
        for g in games:
            self._add_game(date, g)

    def _add_game(self, date, g: dict) -> None:
        ts = list(g["teams"])
        tot = {t: {k: sum(m[k] for m in g["men"] if m["team"] == t)
                   for k in ("pts", "reb", "ast", "fg3a", "stl", "blk", "fga", "fta", "oreb", "tov")} for t in ts}
        for t in ts:
            u = ts[1] if t == ts[0] else ts[0]
            c, x = self._club(t), tot[t]
            poss = x["fga"] + .44 * x["fta"] - x["oreb"] + x["tov"]
            here = {m["id"]: m for m in g["men"] if m["team"] == t}
            R = self.roster.setdefault(t, {})
            gone = sum(r[1] for i, r in R.items()
                       if i not in here and r[1] >= 15 and (date - r[0]).days <= 30 and r[4] <= 10)
            for i, m in here.items():
                q = self.men.setdefault(i, Man())
                r = R.get(i)
                m8 = q.mins(8) if q.n else None
                a40 = q.rate("ast", 40) if q.n else 0.
                m0 = .85 * r[1] + .15 * m["min"] if r else (.85 * m8 + .15 * m["min"] if m8 is not None else m["min"])
                R[i] = [date, m0, a40, m.get("pos") or "", 0]        # last game, minutes, assists a minute, position, missed since
                q.add(m, t, date, self.seas, gone)
            for i, r in R.items():
                if i not in here:
                    r[4] += 1
            c["poss"] += poss
            c["margin"] += g["teams"][t]["score"] - g["teams"][u]["score"]
            c["treb"] += x["reb"]
            c["days"].append(date)
            for k in c["al"]:
                c["al"][k] += tot[u][k]
            c["n"] += 1
            self.gn += 1
            self.sum["poss"] += poss
            for k in ("pts", "reb", "ast", "fg3a", "stl", "blk"):
                self.sum[k] += x[k]


# --- the box's rows ----------------------------------------------------------------------------

def _name(who) -> str:
    from ..sources.oddsapi import normalize_name
    return normalize_name(str(who or ""))


def season_days(conn, season: int, before: str = "") -> tuple[list, dict]:
    """([(date, games)], what was read) of one stored season, oldest first, the days before ``before`` only: each game
    its two clubs and the men who played. ([], ...) where the season's rows do not carry the shots and the glass."""
    from .. import divisions
    q = ("SELECT period, player, team, opponent, home, position, market, value FROM player_game_logs "
         "WHERE sport='nba' AND season=? AND market IN (%s)" % ",".join("?" * len(STORED)))
    args = [int(season), *STORED]
    if before:
        q += " AND period<?"
        args.append(str(before)[:10])
    men: dict = {}
    for r in conn.execute(q, args):
        day, team, opp = str(r[0])[:10], divisions.canonical("nba", r[2]), divisions.canonical("nba", r[3])
        k = (day, r[1], team)
        m = men.get(k)
        if m is None:
            m = men[k] = {"id": _name(r[1]), "team": team, "opp": opp, "home": r[4] in (1, True, "1"),
                          "starter": r[5] == "S"}
        m[r[6]] = float(r[7] or 0.)
    played = [(k[0], m) for k, m in men.items() if (m.get("min") or 0) > 0]
    whole = sum(1 for _d, m in played if all(k in m for k in ("fga", "fg3a", "oreb", "tov")))
    said = {"season": int(season), "men": len(played), "whole": round(whole / len(played), 3) if played else 0.}
    if not played or whole < WHOLE * len(played):
        return [], said
    days: dict = {}
    for day, m in played:
        # The league's thirty clubs only: an All-Star side is nobody's opponent.
        if not (divisions.group_of("nba", m["team"])[0] and divisions.group_of("nba", m["opp"])[0]):
            continue
        for k in STORED:
            m.setdefault(k, 0.)
        g = days.setdefault(day, {}).setdefault(frozenset((m["team"], m["opp"])), {"teams": {}, "men": []})
        g["teams"].setdefault(m["team"], {"home": m["home"], "score": 0.})["score"] += m["pts"]
        g["men"].append(m)
    out = []
    for day in sorted(days):
        try:
            date = dt.date.fromisoformat(day)
        except ValueError:
            continue
        games = [g for g in days[day].values() if len(g["teams"]) == 2]
        if games:
            out.append((date, games))
    said["games"] = sum(len(g) for _d, g in out)
    return out, said


def _kind() -> tuple:
    """(the look the build walks, what its saved walk is called, the files behind it). The one that counts tonight's own
    news (engine/nba/latenews) where that switch is on."""
    from . import latenews, stakes
    if latenews.on():
        return latenews.Fresh, "late_look", (__file__, latenews.__file__, stakes.__file__)
    return Look, "second_look", __file__


def walked(conn, date: str) -> tuple[Look, list]:
    """(the look walked through last season and this one's days before ``date``, what each season read). Kept until the
    rows it read change: last season's by that season's own count, this one's by the days before tonight alone, so the
    night's own finals do not walk it again."""
    from .. import logcache
    from ..seasons import season_of
    now = season_of("nba", str(date)[:10])
    kind, name, files = _kind()

    def last():
        look = kind()
        days, said = season_days(conn, now - 1)
        look.season(now - 1)
        for d, games in days:
            look.add_day(d, games)
        return look, said

    def both():
        look, before = logcache.memo(conn, name + "_last", "nba", [now - 1], last, code=files)
        days, said = season_days(conn, now, date)
        look.season(now)
        for d, games in days:
            look.add_day(d, games)
        return look, [before, said]
    try:
        seen = list(conn.execute("SELECT COUNT(*), MAX(rowid) FROM player_game_logs WHERE sport='nba' AND season=? "
                                 "AND period<?", (now, str(date)[:10])).fetchone())
    except Exception:                                        # noqa: BLE001 — the read itself says what is wrong
        seen = []
    return logcache.memo(conn, name, "nba", [now - 1], both, code=files, extra=[now, str(date)[:10], *seen])


def tonight(look: Look, date, games: list, hurt=None, where: dict | None = None) -> dict:
    """{a man: {"team", "min", a stat: [the fitted number, the plain one]}} for the clubs of ``games``
    ([{"home", "away"}]). ``hurt`` is the set of men the injury report rules out (None: no report was read);
    ``where`` each man's club now ({name: club}), where the build read the rosters."""
    from .. import divisions
    where = where or {}
    date = date if isinstance(date, dt.date) else dt.date.fromisoformat(str(date)[:10])
    out: dict = {}
    for g in games or []:
        h, a = divisions.canonical("nba", g.get("home")), divisions.canonical("nba", g.get("away"))
        if not h or not a:
            continue
        look.hear(g.get("kickoff"))
        news = {}
        for t in (h, a):
            R = look.roster.get(t, {})
            if hurt is None:
                news[t] = (None, 0.)
                continue
            gone = {i for i, r in R.items() if r[4] >= look.SINCE and
                    (i in hurt or (where.get(i) or look.men[i].team) != t)}
            news[t] = (gone, sum(r[1] for i, r in R.items() if 2 <= r[4] <= 10 and r[1] >= 15 and i not in gone))
        for t, u in ((h, a), (a, h)):
            here = {i for i in look.roster.get(t, {}) if (where.get(i) or look.men[i].team) == t}
            here |= {i for i, club in where.items() if club == t and i in look.men}
            for i in here:
                if hurt and i in hurt:
                    continue
                o = look.project(i, t, u, t == h, date, out=news[t][0], opp_out=news[u][0], back=news[t][1])
                if o is not None:
                    out[i] = {"team": t, "min": round(o["min"], 1),
                              **{k: [round(o[k], 3), round(o["plain_" + k], 3)] for k in SPREAD}}
    return out


def build(conn, date: str, games: list, injuries: dict | None = None, injuries_read: bool = True,
          roster: dict | None = None, out_statuses=("out", "doubtful")) -> dict:
    """What the board carries for tonight (`KEY`): {"men": `tonight`, "read": what each season gave, "news": was an
    injury report read}. Never raises: {"men": {}, "error": ...} where it could not be made, and nothing is refused."""
    if not on():
        return {"men": {}, "off": True}
    try:
        look, read = walked(conn, date)
        hurt = {n for n, i in (injuries or {}).items()
                if str((i or {}).get("status") or "").strip().lower() in out_statuses} if injuries_read else None
        men = tonight(look, date, games, hurt, roster)
        from . import whoplays
        if whoplays.on():
            for who, sit in whoplays.chances(conn, date, games, roster).items():
                if who in men:
                    men[who]["sit"] = sit
        return {"men": men, "read": read, "news": hurt is not None}
    except Exception as exc:                                 # noqa: BLE001
        return {"men": {}, "error": f"{type(exc).__name__}: {exc}"[:160]}


def _read(table: dict | None, bet: dict) -> tuple | None:
    """([each number's chance], what the price needs) of a bet, or None where the look has nothing to say: a man it does
    not know, a market it does not read, no price."""
    m = ((table or {}).get("men") or {}).get(_name(bet.get("player")))
    got = (m or {}).get(str(bet.get("market") or "").lower())
    if not got:
        return None
    try:
        line, odds = float(bet.get("line")), float(bet.get("odds"))
    except (TypeError, ValueError):
        return None
    side = str(bet.get("side") or "").upper()
    if side not in ("OVER", "UNDER") or abs(odds) < 100:
        return None
    needs = 100. / (odds + 100.) if odds > 0 else -odds / (100. - odds)
    stat = str(bet.get("market")).lower()
    return [chance(mean, stat, side, line) for mean in got], needs


def votes(table: dict | None, bet: dict) -> int | None:
    """How many of the two numbers put this bet at or above what its price needs: 0, 1 or 2, or None (`_read`)."""
    got = _read(table, bet)
    return None if got is None else sum(1 for p in got[0] if p >= got[1])


def refuses(table: dict | None, bet: dict) -> bool:
    """A bet neither number backs (`votes` 0), or an over on a man who may well sit where that switch is on
    (engine/nba/whoplays). False with the look off, and where it has nothing to say."""
    from . import whoplays
    return bool(table) and on() and (votes(table, bet) == 0 or whoplays.refuses(
        (table.get("men") or {}).get(_name(bet.get("player"))), bet))
