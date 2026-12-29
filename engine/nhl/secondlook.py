"""A SECOND LOOK AT A HOCKEY PICK, from the box scores alone (29 December 2026).

The owner: "NBA, college football, NHL, MLB, they all need to be focused on more ... more tools, invent more things". The
NBA's look (engine/nba/secondlook) earned its place the day before; this is hockey's, asked through engine/secondlooks. It
never sees a price. It makes two numbers for a man's shots, points, assists, goals and blocked shots tonight:

  * FITTED: his ice time, then each stat, on lines fitted to every man's game of 2023-24 to 2025-26: his minutes over 4,
    12 and 40 games, his rates over 12, 40 and 150, WHAT HIS POWER PLAY GIVES HIM, how good his own shots were (from
    where, on the power play or not), the goals and shots the other club allows, the goalie he faces, his own club's
    goals, home ice, and either club on the second night of a back-to-back;
  * PLAIN: his recent minutes, times his rate, times what tonight's opponent allows.

IT SAYS NOTHING OF A GOALIE'S SAVES: the same work on 5,000 starts read them no better than the price (398 settled saves
picks, z 0.5), so `votes` answers None there.

WHAT WAS TRIED AND LEFT OUT, each on three seasons held out one at a time: a third game in four nights, games in six
nights, the length of a road trip, the men missing on either side, penalties, the other goalie's own back-to-back or how new
he is, line mates' scoring, and points into an empty net. None read a stat closer in more than one season.

HOW GOOD IT IS, on 2026-27, a season its lines never saw (13,700 man-games): a goal said 6, 15, 25, 34 and 43 times in 100
came 6, 15, 24, 34 and 43; a point said 25, 45, 64 and 73 came 24, 44, 64 and 77.

WHAT IT SAYS OF THE BETS ON THE RECORD, walked day by day (13 October to 27 December 2026, each day read only the days
before it), at the price each was posted at, one unit a bet (a report pick is posted at a tenth of that). A bet is REFUSED
where the fitted number puts it more than 2.5 points under what its price needs (`SLACK`). Won / needed, units, before and
after 8 December. Worked out twice; these are the second reading's, through a history file filled the way the site fills it:
  * every prop bet priced, 8,815: refused 2,621, 60.3 / 63.8, -154.7 units (-2.4% and -10.9%); the rest +30.7;
  * the reports' picks, 1,511: refused 521, 64.1 / 67.8, -27.8 (-8.7% and -2.5%); the rest 990 at +28.3. NOT PROVED: the
    gap is 1.8 standard errors by day, refusals shuffled among the same night's bets on the same market did as badly 13
    times in 100, and on 28 December, the one night after the rule was set, the 15 it refused won 12 and the 24 it kept 10;
  * Most Likely, 4,954: refused 1,703, 63.1 / 66.6, -89.1 (-2.6% and -11.7%); the rest +50.0 (3.3 standard errors; shuffled,
    as bad 5 times in 10,000).
  * With tonight's goalies not known it says the same (reports -28.3, Most Likely -89.3).
  * It does not pick goal scorers: `votes` answers, `refuses` never does.
  * THE PARLAYS ARE NOT HELPED YET. The 933 posted twos and threes with a leg it refuses made +65.6 units, the 665 without
    one +28.7. Built again with the look on, 152 of 183 December games had three twos and three threes, where 177 had them
    with it off: before it goes on, a game left short must be given its best refused legs back (engine/gameparlays).
About ten versions were looked at: the inputs three ways, the line drawn at 0, 2.5 and 5 points, one number or both.

SWITCHES, both off until the owner says yes:
  * QB_NHL_LOOK=on: a hockey bet it refuses rides no parlay and is no pick of its report's card (gameparlays.legs_for);
  * QB_NHL_LIKELY_LOOK=on: on Most Likely, a pick our own number calls too dear (likely.VALUE_FLOOR) stays where the look
    does not refuse it. Of the 2,870 the price rule leaves off, the look refuses 1,444 (-91.4 units, both halves) and
    gives back 1,426 that came out level (+4.1).
A look that cannot be made refuses nothing.

Standard library only. It reads `player_game_logs` and `nhl_shots`, last season's and this one's, once a day, and keeps the
walk until the rows it read change (engine/logcache).
"""
from __future__ import annotations

import datetime as dt
import os
from collections import deque
from math import exp, log

from ..nba.secondlook import over
from . import stakes

ENV = "QB_NHL_LOOK"
LIKELY_ENV = "QB_NHL_LIKELY_LOOK"
#: Where the build keeps tonight's numbers for the parlays: an underscore key, dropped at the publish (engine/gate).
KEY = "_second_look"

STATS = ("goals", "assists", "points", "sog", "blocks")
#: What the box calls a man's row; a man-game without one of these is not read.
STORED = ("goals", "assists", "points", "sog", "blocks", "toi")
GOALIE = ("shots_against", "goals_against", "started")
#: A season is read only where this share of its games have their shots stored: the power play and the shot quality are
#: counted from them.
WHOLE = 0.9
#: Fewer games than this behind him and a man has no look; the lines were fitted on ten or more.
MIN_GAMES = 10
#: …nor one who plays under this many minutes a night.
MIN_TOI = 9.

#: How far under what the price needs the fitted number may put a bet before it is refused: about the book's own cut on a
#: hockey prop, so a bet is refused where the look puts it under the market's own fair chance, not merely under its price.
SLACK = 0.025

#: Goals per unblocked try at a tended net, by how far out (feet), straight on and from a wide angle (over 50 degrees), at
#: even strength and on the power play: 336,000 tries of
#: 2023-24 to 2025-26; on 2026-27 it said 3,586 goals and 3,645 were scored.
FAR = (6., 10., 15., 20., 27., 35., 45., 60.)
WIDE = 50.
#: (band, wide, power play): chance.
XG = {(0, 0, 0): .2469, (0, 0, 1): .2484, (0, 1, 0): .1248, (0, 1, 1): .2093, (1, 0, 0): .1403, (1, 0, 1): .1383,
      (1, 1, 0): .0760, (1, 1, 1): .1300, (2, 0, 0): .1259, (2, 0, 1): .1347, (2, 1, 0): .0729, (2, 1, 1): .0953,
      (3, 0, 0): .1170, (3, 0, 1): .1356, (3, 1, 0): .0592, (3, 1, 1): .1017, (4, 0, 0): .1097, (4, 0, 1): .1298,
      (4, 1, 0): .0393, (4, 1, 1): .1115, (5, 0, 0): .0827, (5, 0, 1): .0970, (5, 1, 0): .0248, (5, 1, 1): .0748,
      (6, 0, 0): .0410, (6, 0, 1): .0675, (6, 1, 0): .0103, (6, 1, 1): .0306, (7, 0, 0): .0183, (7, 0, 1): .0419,
      (7, 1, 0): .0066, (7, 1, 1): .0270, (8, 0, 0): .0077, (8, 0, 1): .0180}

#: Halves: a man's minutes (games), his rates, a club's numbers, a goalie's.
HM, HR = (4, 12, 40), (12, 40, 150)
DM = {h: .5 ** (1. / h) for h in HM}
DR = {h: .5 ** (1. / h) for h in HR}
DT, DG = .5 ** (1. / 25.), .5 ** (1. / 60.)
#: Rates are shrunk toward his position's by this many minutes.
SHRINK = {"goals": 400., "assists": 400., "points": 300., "sog": 150., "blocks": 150.}
#: Club-games of the league's average in a club's number, and shots of it in a goalie's.
CLUB_K, GOALIE_K = 8., 600.

MIN_B = (0.2782, 0.8342, -0.2456, 0.2720, 0.1202, 0.0146, -0.0109, 0.0159, -0.2690, -0.0669, 0.0865)
B = {"goals": (-5.4949, 1.3584, 0.3364, -0.0001, 0.0448, -0.2828, 0.0621, -0.0746, 0.0374, -0.0249, 0.0776, 0.4791, 0.2692, 0.8596, 0.2745, 0.0747, 0.1911),
     "assists": (-5.3944, 1.4942, 0.7092, 0.1471, 0.3650, -0.0426, 0.0670, -0.0682, 0.0434, -0.1873, 0.1032, 0.0866, 0.3412, 0.9273, 0.2816, 0.0552, 0.0076),
     "points": (-5.0631, 1.4225, 0.6658, 0.0854, 0.2205, -0.0457, 0.0652, -0.0706, 0.0407, -0.1295, 0.0784, 0.1802, 0.2951, 0.9455, 0.2966, 0.0131, 0.0344),
     "sog": (-4.6721, 1.0477, 0.6120, 0.2504, 0.0538, -0.0218, 0.0325, -0.0349, 0.0282, 0.0049, 0.0167, 0.0651, 0.9725, 0.4312, 0.0220),
     "blocks": (-4.0103, 0.9759, 0.9939, 0.2844, 0.5153, -0.0369, -0.0244, 0.0148, -0.0200, 0.1043, -0.0240, 0.0018, 0.3252, 0.7982)}
#: How wide each stat runs around its number: variance = a x mean^c (the same seasons).
SPREAD = {"goals": (1.0483, 1.0266), "assists": (0.9656, 0.9716), "points": (0.9724, 0.9676), "sog": (1.0846, 1.0306), "blocks": (1.0964, 1.035)}
#: How this season runs against the fitted lines so far: this much of "as fitted" behind it, half of what it has seen
#: forgotten every 20 days.
DRIFT_BASE = {"goals": 76., "assists": 128., "points": 204., "sog": 720., "blocks": 332.}
DRIFT_HALF = 20.


def on() -> bool:
    """Is the look in force: the box's switch. Off unless it says on."""
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def likely_on() -> bool:
    """May the look give Most Likely back a pick our own number calls too dear. Off unless the switch says on."""
    return os.environ.get(LIKELY_ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def _clip(x: float, a: float, b: float) -> float:
    return a if x < a else b if x > b else x


def _ln(x: float) -> float:
    return log(x if x > 1e-3 else 1e-3)


def chance(mean: float, stat: str, side: str, line: float) -> float:
    """The chance of a side of a line on a stat with this number; a push is left out of it."""
    a, c = SPREAD[stat]
    o, push = over(line, mean, max(a * max(mean, .05) ** c, mean))
    if push:
        o = o / max(1e-9, 1. - push)
    return o if str(side).upper() in ("OVER", "YES") else 1. - o


class Man:
    """One man's box scores so far: his minutes and rates with the recent games heavier."""
    __slots__ = ("m", "md", "r", "rm", "s", "sm", "lm", "ld", "team", "d", "n")

    def __init__(self):
        self.m = {h: 0. for h in HM}
        self.md = {h: 0. for h in HM}
        self.r = {(k, h): 0. for k in STATS for h in HR}
        self.rm = {h: 0. for h in HR}
        self.s = {k: 0. for k in ("pp", "xg", "tries")}      # half-life 40 games, over the games whose shots are stored
        self.sm = 0.
        self.lm, self.ld, self.team, self.d, self.n = 0., None, None, 0., 0

    def mins(self, h: int) -> float:
        return self.m[h] / self.md[h]

    def rate(self, k: str, h: int) -> float:
        """A stat per 60 minutes."""
        return self.r[k, h] / max(self.rm[h], 1.) * 60.

    def shots(self, k: str) -> float:
        return self.s[k] / max(self.sm, 1.) * 60.

    def add(self, g: dict, team: str, date) -> None:
        x = g["toi"]
        for h in HM:
            self.m[h] = self.m[h] * DM[h] + x
            self.md[h] = self.md[h] * DM[h] + 1.
        for h in HR:
            self.rm[h] = self.rm[h] * DR[h] + x
            for k in STATS:
                self.r[k, h] = self.r[k, h] * DR[h] + g[k]
        if g.get("tries") is not None:
            self.sm = self.sm * DR[40] + x
            for k in self.s:
                self.s[k] = self.s[k] * DR[40] + g[k]
        self.lm, self.ld, self.team, self.d = x, date, team, 1. if g["pos"] == "D" else 0.
        self.n += 1


class Look:
    """The league's box scores, a day at a time, oldest first (`season`, `add_day`); then `project` for a man tonight."""

    def __init__(self):
        self.men, self.clubs, self.nets, self.roster = {}, {}, {}, {}
        self.pos = {}                                       # position -> each stat's total, and minutes ("toi")
        self.lg, self.ln = {k: 0. for k in ("goals", "sog", "blocks", "sa", "ga")}, 0.
        self.da, self.dn, self.dd = {k: 0. for k in STATS}, {k: 0. for k in STATS}, None

    def season(self, year) -> None:
        """A new season: the drift and the schedule start again; the men, the clubs and the goalies keep their history."""
        for c in self.clubs.values():
            c["day"] = None
        self.roster = {}
        self.da, self.dn, self.dd = {k: 0. for k in STATS}, {k: 0. for k in STATS}, None

    def _club(self, t: str) -> dict:
        return self.clubs.setdefault(t, {"w": 0., "day": None, "sa": 0., "ga": 0.,
                                         "f": {"goals": 0., "sog": 0.}, "a": {"goals": 0., "sog": 0., "blocks": 0.}})

    def _run(self, t: str, side: str, k: str) -> float:
        """What a club makes ("f") or allows ("a") of a stat against the league's average, as a log."""
        c, g = self._club(t), (self.lg[k] / self.ln if self.ln else 1.)
        return _ln((c[side][k] + CLUB_K * g) / ((c["w"] + CLUB_K) * g)) if g > 0 else 0.

    def goalie(self, name, team: str) -> float:
        """How leaky tonight's goalie is against the league's average, as a log: his own shots, or with none named (or
        nothing known of him) the club's goalies' together."""
        lsv = self.lg["ga"] / self.lg["sa"] if self.lg["sa"] else .1
        s = self.nets.get(name) if name else None
        sa, ga = s if s else (self._club(team)["sa"], self._club(team)["ga"])
        return log((ga + GOALIE_K * lsv) / (sa + GOALIE_K) / lsv)

    def tired(self, team: str, date) -> float:
        d = self._club(team)["day"]
        return 1. if d is not None and (date - d).days <= 1 else 0.

    def _rate(self, p: Man, k: str, h: int) -> float:
        """His rate, shrunk toward his position's."""
        z = self.pos.get(p.d) or {}
        base = z.get(k, 0.) / z["toi"] * 60. if z.get("toi") else 0.
        return (p.r[k, h] * 60. + base * SHRINK[k]) / (p.rm[h] + SHRINK[k])

    def minutes_inputs(self, p: Man, team: str, opp: str, home: bool, date) -> list:
        off = (date - p.ld).days
        return [1., p.mins(4), p.mins(12), p.mins(40), p.lm, self.tired(team, date), self.tired(opp, date),
                1. if home else 0., 1. if off >= 8 else 0., 0. if p.team == team else 1., p.d]

    def inputs(self, p: Man, k: str, xm: float, team: str, opp: str, home: bool, date, goalie=None) -> list:
        """What a stat's line multiplies, in order."""
        r40 = max(self._rate(p, k, 40), .01)
        f = [1., _ln(xm), _ln(r40), _ln(self._rate(p, k, 12)) - _ln(r40), _ln(self._rate(p, k, 150)) - _ln(r40), p.d,
             1. if home else 0., self.tired(team, date), self.tired(opp, date), 0. if p.team == team else 1.,
             _ln(p.shots("pp") + .1), _ln(p.shots("xg") + .1)]
        if k in ("goals", "assists", "points"):
            f += [self._run(opp, "a", "goals"), self._run(opp, "a", "sog"), self.goalie(goalie, opp),
                  self._run(team, "f", "goals"), _ln(self._rate(p, "sog", 40))]
        elif k == "sog":
            f += [self._run(opp, "a", "sog"), _ln(p.shots("tries") + 2.), self._run(team, "f", "sog")]
        else:
            f += [self._run(opp, "f", "sog"), self._run(opp, "a", "blocks")]
        return f

    def project(self, man, team: str, opp: str, home: bool, date, goalie=None, stand=None) -> dict | None:
        """{"toi", a stat: the fitted number, "plain_" + a stat: the plain one}, or None for a man with too little behind
        him. ``goalie`` is the other club's starter, where he is known; ``stand`` what his own club still plays for in the
        season's last games (engine/nhl/stakes)."""
        p = self.men.get(man)
        if p is None or p.n < MIN_GAMES or p.mins(12) < MIN_TOI or not p.sm:
            return None
        xm = _clip(sum(a * b for a, b in zip(MIN_B, self.minutes_inputs(p, team, opp, home, date))), 5., 30.)
        xm *= stakes.minutes(stand, xm, p.d > 0)
        o = {"toi": xm}
        for k in STATS:
            f = self.inputs(p, k, xm, team, opp, home, date, goalie)
            o["raw_" + k] = exp(_clip(sum(a * b for a, b in zip(B[k], f)), -8., 4.))
            o[k] = o["raw_" + k] * self._drift(k, date)
            al = self._run(opp, "a", k) if k in ("sog", "blocks") else self._run(opp, "a", "goals")
            o["plain_" + k] = p.mins(12) / 60. * (.75 * p.rate(k, 40) + .25 * p.rate(k, 12)) * _clip(exp(al), .8, 1.25)
        return o

    def _drift(self, k: str, date) -> float:
        """How this season runs against the fitted lines so far (days before ``date`` only)."""
        w = .5 ** ((date - self.dd).days / DRIFT_HALF) if self.dd else 0.
        return (self.da[k] * w + DRIFT_BASE[k]) / (self.dn[k] * w + DRIFT_BASE[k])

    def add_day(self, date, games: list) -> None:
        """One finished day: the drift first, off the numbers it would have been given, then every man and club."""
        A, N = {k: 0. for k in STATS}, {k: 0. for k in STATS}
        for g in games:
            for m in g["men"]:
                t = m["team"]
                u = g["away"] if t == g["home"] else g["home"]
                o = self.project(m["id"], t, u, t == g["home"], date, _started(g, u)) if MIN_B else None
                if o is not None:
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
        tot = {t: {k: sum(m[k] for m in g["men"] if m["team"] == t) for k in ("goals", "sog", "blocks")}
               for t in (g["home"], g["away"])}
        for t, u in ((g["home"], g["away"]), (g["away"], g["home"])):
            c = self._club(t)
            c["w"], c["day"] = c["w"] * DT + 1., date
            for k in c["f"]:
                c["f"][k] = c["f"][k] * DT + tot[t][k]
            for k in c["a"]:
                c["a"][k] = c["a"][k] * DT + tot[u][k]
            for k in ("goals", "sog", "blocks"):
                self.lg[k] = self.lg[k] * .9995 + tot[t][k]
            self.ln = self.ln * .9995 + 1.
        for m in g["men"]:
            self.men.setdefault(m["id"], Man()).add(m, m["team"], date)
            z = self.pos.setdefault(self.men[m["id"]].d, {})
            for k in ("toi", *STATS):
                z[k] = z.get(k, 0.) + m[k]
            self.roster.setdefault(m["team"], {})[m["id"]] = date
        for q in g["goalies"]:
            s, c = self.nets.setdefault(q["id"], [0., 0.]), self._club(q["team"])
            for i, k in ((0, "shots_against"), (1, "goals_against")):
                s[i] = s[i] * DG + q[k]
                c[("sa", "ga")[i]] = c[("sa", "ga")[i]] * DG + q[k]
                self.lg[("sa", "ga")[i]] = self.lg[("sa", "ga")[i]] * .9995 + q[k]


def _started(g: dict, team: str):
    """Who started in goal for a club, or None."""
    return next((q["id"] for q in g["goalies"] if q["team"] == team and q["started"]), None)


# --- the box's rows ----------------------------------------------------------------------------

def _name(who) -> str:
    from ..sources.oddsapi import normalize_name
    return normalize_name(str(who or ""))


def band(dist: float) -> int:
    """Which distance band of `FAR` a try falls in."""
    return sum(1 for edge in FAR if dist >= edge)


def _xg_sql() -> str:
    """A try's chance to be a goal (`XG`) in SQL, so the shots are added up in the table's own read."""
    far = "CASE " + " ".join(f"WHEN dist < {edge} THEN {i}" for i, edge in enumerate(FAR)) + f" ELSE {len(FAR)} END"
    cell = " ".join(f"WHEN {b * 4 + w * 2 + p} THEN {v}" for (b, w, p), v in sorted(XG.items()))
    return (f"CASE ({far}) * 4 + (CASE WHEN ABS(angle) > {WIDE} THEN 2 ELSE 0 END) + "
            f"(CASE WHEN strength = 'PP' THEN 1 ELSE 0 END) {cell} ELSE 0 END")


def shot_days(conn, season: int, before: str = "") -> dict:
    """{(day, a man, club): {"tries", "xg", "pp"}} of one season's stored shots: every try at the net, what his unblocked
    ones were worth from where they were taken, and his points on the power play. {"games"} counts the (day, club)s.

    A BLOCKED TRY IS STORED UNDER THE CLUB THAT BLOCKED IT, the way the league files it (16,957 of this season's 18,500; a
    team-mate's block is under the shooter's own), so it is counted for its shooter on either side of the game."""
    where, args = "season=?", [int(season)]
    if before:
        where, args = where + " AND date<?", args + [str(before)[:10]]
    out: dict = {"games": set()}
    q = (f"SELECT date, shooter, team, opponent, COUNT(*), SUM(CASE WHEN kind='block' THEN 1 ELSE 0 END), "
         f"SUM(CASE WHEN kind IN ('goal','sog','miss') AND COALESCE(empty_net,0)=0 THEN {_xg_sql()} ELSE 0 END) "
         f"FROM nhl_shots WHERE {where} GROUP BY date, shooter, team, opponent")
    for day, who, team, opp, n, blocked, xg in conn.execute(q, args):
        out["games"].add((str(day)[:10], team))
        if who:
            for club, more in ((team, n), (opp, blocked)):
                if club and more:
                    m = out.setdefault((str(day)[:10], _name(who), club), {"tries": 0., "xg": 0., "pp": 0.})
                    m["tries"] += float(more)
                    m["xg"] += float(xg or 0.) if club == team else 0.
    q = (f"SELECT date, team, shooter, assist1, assist2 FROM nhl_shots WHERE {where} AND is_goal=1 AND strength='PP' "
         "AND COALESCE(empty_net,0)=0")
    for day, team, *who in conn.execute(q, args):
        for w in who:
            if w:
                out.setdefault((str(day)[:10], _name(w), team), {"tries": 0., "xg": 0., "pp": 0.})["pp"] += 1.
    return out


def season_days(conn, season: int, before: str = "") -> tuple[list, dict]:
    """([(date, games)], what was read) of one stored season, oldest first, the days before ``before`` only. ([], ...)
    where too few of its games have their shots stored."""
    q = ("SELECT period, player, team, opponent, home, position, market, value FROM player_game_logs WHERE sport='nhl' "
         "AND season=? AND market IN (%s)" % ",".join("?" * (len(STORED) + len(GOALIE))))
    args = [int(season), *STORED, *GOALIE]
    if before:
        q += " AND period<?"
        args.append(str(before)[:10])
    men: dict = {}
    for day, who, team, opp, home, pos, market, value in conn.execute(q, args):
        k = (str(day)[:10], who, team)
        m = men.get(k)
        if m is None:
            m = men[k] = {"id": _name(who), "team": team, "opp": opp, "home": home in (1, True, "1"), "pos": pos}
        m[market] = float(value or 0.)
    shots = shot_days(conn, season, before)
    days: dict = {}
    for (day, _who, team), m in men.items():
        if not (m.get("toi") or 0) > 0 or not team or not m["opp"]:
            continue
        g = days.setdefault(day, {}).setdefault(frozenset((team, m["opp"])), {"men": [], "goalies": []})
        g["home" if m["home"] else "away"] = team
        if m["pos"] == "G":
            if "shots_against" in m:
                g["goalies"].append({"id": m["id"], "team": team, "started": bool(m.get("started")),
                                     "shots_against": m["shots_against"], "goals_against": m.get("goals_against", 0.)})
            continue
        if all(k in m for k in STORED):
            if (day, team) in shots["games"]:
                m.update(shots.get((day, m["id"], team)) or {"tries": 0., "xg": 0., "pp": 0.})
            g["men"].append(m)
    out, n, whole = [], 0, 0
    for day in sorted(days):
        try:
            date = dt.date.fromisoformat(day)
        except ValueError:
            continue
        games = [g for g in days[day].values() if g.get("home") and g.get("away") and g["men"]]
        n += len(games)
        whole += sum(1 for g in games if (day, g["home"]) in shots["games"])
        if games:
            out.append((date, games))
    said = {"season": int(season), "games": n, "with_shots": round(whole / n, 3) if n else 0.}
    return (out if n and whole >= WHOLE * n else []), said


def walked(conn, date: str) -> tuple[Look, list]:
    """(the look walked through last season and this one's days before ``date``, what each season read), kept until the
    rows it read change: last season's by that season's own count, this one's by the days before tonight alone, so the
    night's own finals do not walk it again."""
    from .. import logcache
    from ..seasons import season_of
    now, day = season_of("nhl", str(date)[:10]), str(date)[:10]

    def last():
        look = Look()
        days, said = season_days(conn, now - 1)
        look.season(now - 1)
        for d, games in days:
            look.add_day(d, games)
        return look, said

    def both():
        look, before = logcache.memo(conn, "nhl_look_last", "nhl", [now - 1], last, code=__file__)
        days, said = season_days(conn, now, day)
        look.season(now)
        for d, games in days:
            look.add_day(d, games)
        return look, [before, said]
    seen: list = []
    for q in ("SELECT COUNT(*), MAX(rowid) FROM player_game_logs WHERE sport='nhl' AND season=? AND period<?",
              "SELECT COUNT(*), MAX(game_id) FROM nhl_shots WHERE season=? AND date<?"):
        try:
            seen += list(conn.execute(q, (now, day)).fetchone())
        except Exception:                                    # noqa: BLE001 — the read itself says what is wrong
            seen.append(None)
    return logcache.memo(conn, "nhl_look", "nhl", [now - 1], both, code=__file__, extra=[now, day, *seen])


def tonight(look: Look, date, games: list, where: dict | None = None, goalies: dict | None = None, hurt=None,
            stands: dict | None = None) -> dict:
    """{a man: {"team", "toi", a stat: [the fitted number, the plain one]}} for the clubs of ``games``
    ([{"home", "away"}]). ``where`` is each man's club now ({name: club}), where the build read the rosters, ``goalies``
    each club's named starter ({club: name}), ``hurt`` the men ruled out and ``stands`` engine/nhl/stakes.standing."""
    date = date if isinstance(date, dt.date) else dt.date.fromisoformat(str(date)[:10])
    where, goalies = where or {}, {t: _name(n) for t, n in (goalies or {}).items() if n}
    out: dict = {}
    for g in games or []:
        for t, u, home in ((g.get("home"), g.get("away"), True), (g.get("away"), g.get("home"), False)):
            here = {i for i in look.roster.get(t, {}) if (where.get(i) or look.men[i].team) == t}
            here |= {i for i, club in where.items() if club == t and i in look.men}
            for i in here - (hurt or set()):
                o = look.project(i, t, u, home, date, goalies.get(u), (stands or {}).get(t))
                if o is not None:
                    out[i] = {"team": t, "toi": round(o["toi"], 1),
                              **{k: [round(o[k], 4), round(o["plain_" + k], 4)] for k in STATS}}
    return out


def build(conn, date: str, games: list, roster: dict | None = None, goalies: dict | None = None, hurt=None,
          force: bool = False, stands: dict | None = None) -> dict:
    """What the board carries for tonight (`KEY`): {"men": `tonight`, "read": what each season gave}. Never raises:
    {"men": {}, "error": ...} where it could not be made, and nothing is refused. ``force``: made with every switch off."""
    if not (on() or likely_on() or force):
        return {"men": {}, "off": True}
    try:
        look, read = walked(conn, date)
        return {"sport": "nhl", "men": tonight(look, date, games, roster, goalies, hurt, stands), "read": read}
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️  hockey's second look was not made: {type(exc).__name__}: {exc}")
        return {"men": {}, "error": f"{type(exc).__name__}: {exc}"[:160]}


def _read(table: dict | None, bet: dict) -> tuple | None:
    """([the fitted chance, the plain one], what the price needs) of a bet, or None where the look has nothing to say: a
    man it does not know, a market it does not read, no price."""
    m = ((table or {}).get("men") or {}).get(_name(bet.get("player")))
    market, side = str(bet.get("market") or "").lower(), str(bet.get("side") or "").upper()
    stat = "goals" if market == "anytime_goal" else market
    got = (m or {}).get(stat) if stat in STATS else None
    if not got or side not in ("OVER", "UNDER", "YES", "NO"):
        return None
    line = .5 if bet.get("line") is None and market == "anytime_goal" else bet.get("line")
    try:
        line, odds = float(line), float(bet.get("odds"))
    except (TypeError, ValueError):
        return None
    if abs(odds) < 100:
        return None
    return [chance(mean, stat, side, line) for mean in got], 100. / (odds + 100.) if odds > 0 else -odds / (100. - odds)


def votes(table: dict | None, bet: dict) -> int | None:
    """How many of the two numbers put this bet at or above what its price needs: 0, 1 or 2, or None (`_read`)."""
    got = _read(table, bet)
    return None if got is None else sum(1 for p in got[0] if p >= got[1])


def _doubts(table: dict | None, bet: dict) -> bool | None:
    """Does the fitted number put this bet more than `SLACK` under what its price needs? None where it has nothing to say."""
    got = _read(table, bet)
    return None if got is None else got[0][0] < got[1] - SLACK


def refuses(table: dict | None, bet: dict) -> bool:
    """A bet the look doubts (`_doubts`). False with the look off, on a goal scorer (it does not pick them better), and
    where it has nothing to say."""
    return bool(table and on() and str(bet.get("market") or "").lower() != "anytime_goal" and _doubts(table, bet))


def spares(table: dict | None):
    """What engine/likely.build asks of a pick our own number calls too dear: a row -> does the look stand behind it at
    its price. None with that switch off or no look made, and the price rule stands alone."""
    if not (table and table.get("men") and likely_on()):
        return None
    return lambda row: _doubts(table, row) is False
