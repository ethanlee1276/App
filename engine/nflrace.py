"""The NFL playoff race, played out from our ratings.

Ethan, 2026-11-03, on the 30 October audit's list — "an NFL playoff race:
the same engine (play out the rest of the season with our game model) gives
each team's chance at the playoffs, the seeds if it ended today, and the
Sunday games that swing it" — "do all of them".

THE FORMAT. Fourteen teams, seven a conference: the four division winners
seeded 1-4 by record, then the three best records left as wild cards, 5-7.
Seed 1 alone sits out the Wild Card round, where 2 meets 7, 3 meets 6 and 4
meets 5 at the higher seed; the divisional round reseeds (1 meets the lowest
seed left); the conference title games are at the higher seed and the Super
Bowl is neutral.

TIEBREAKERS, THE LEAGUE'S OWN STEPS AS FAR AS RESULTS TELL THEM (all of them
since 28 December 2026; before that common games and the two strength steps
were missing, and three clubs level did not start again when one dropped out).
A tie in win percentage (a tie game counts half a win) is broken by, in order:

  * in a division: head-to-head among them, division record, common games,
    conference record, strength of victory, strength of schedule;
  * a wild card, or seeding division winners: head-to-head (two clubs that
    met; three or more only if one beat all the others or lost to all of
    them), conference record, common games (four or more), strength of
    victory, strength of schedule; and before any of it, only the
    highest-ranked club of each division can be chosen, as the league
    eliminates the rest first.

A step that leaves some of them level drops the others and starts again with
those left; when one is chosen, the rest start again without it: the league's
own restarts. What is still level after that is points in the league's rules
and OUR RATING here, since a game not played yet has no score. Stated, not
hidden.

CLINCHED IS PROVED, NEVER DRAWN (engine/clinch, 28 December 2026). The share
of our 10,000 seasons a club got in on is a chance, and a chance is not a
clinch: only a club no way the games left can go keeps out reads 100%, and
only one no way gets in reads 0%.

WHAT CLINCHES THIS WEEK (`clinching`, 29 December 2026) is the same proof
asked of the coming week's games: which results settle a place for a club
whatever else happens, at most three of them to a way and three ways to a
club. A club the search could not settle in its allowance is not named.

OURS AND NOT OURS. The standings, the seeds if it ended today and what
clinches this week are facts off the schedule's results, and free. The chances, each game left at our
price and the games that swing the race are the model's, and paid
(gate.PAID_KEYS_BY_FILE). Every game left is one draw at `futures.win_prob`
on the ratings the futures board plays the season with
(`futuresdata.blended_ratings`), so the race and the Futures page agree about
every game; ratings stay where they are for the rest of the season (no
injuries, no trades), and no game is drawn as a tie.

PURE BELOW `publish`: schedule rows, ratings and a date in, a payload out —
tested without a network (tests/test_the_nfl_playoff_race.py).
"""

from __future__ import annotations

import datetime as _dt
import math
import random
from collections import defaultdict

from . import clinch as CL
from . import futures as FU
from .divisions import MAPS, canonical

CONFERENCES = ("AFC", "NFC")
DIVISIONS = ("East", "North", "South", "West")
BERTHS = 7
#: The Wild Card round, by seed: the higher seed hosts. Seed 1 rests.
WILD_CARD = ((2, 7), (3, 6), (4, 5))
SIMS = 10000
SWING_SHOWN = 8
#: A move smaller than this, or a game with fewer draws than this on its
#: short side, is a finite run's noise, not a finding (as in cfprace).
SWING_FLOOR = 0.03
SWING_MIN_SIMS = 150
#: The teams just outside the seven, listed under "If it ended today": never one that is out for certain.
HUNT_SHOWN = 4
#: Common games count for a wild card (and seeding division winners) from this many; in a division, from any.
COMMON_MIN = 4
EPS = 1e-9


def _num(v):
    try:
        if str(v).strip() in ("", "NA", "None"):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def league() -> list:
    """Every club, as the site codes them, with its conference and division."""
    return sorted((t, c, d) for t, (c, d) in MAPS.get("nfl", {}).items()
                  if c in CONFERENCES and d in DIVISIONS)


def schedule(rows: list, season: int) -> tuple:
    """(played, left) regular-season games of one season off nflverse's
    schedule, each as a dict: week, date, home, away, neutral, and the two
    scores when played."""
    played, left = [], []
    for r in rows:
        if str(r.get("season", "")).strip() != str(season):
            continue
        if str(r.get("game_type", "REG")).strip().upper() != "REG":
            continue
        h, a = canonical("nfl", str(r.get("home_team", ""))), canonical("nfl", str(r.get("away_team", "")))
        if not h or not a:
            continue
        try:
            week = int(float(r.get("week") or 0))
        except (TypeError, ValueError):
            week = 0
        g = {"week": week, "date": str(r.get("gameday") or "")[:10], "home": h, "away": a,
             "neutral": str(r.get("location", "")).strip().lower() == "neutral"}
        hs, as_ = _num(r.get("home_score")), _num(r.get("away_score"))
        if hs is not None and as_ is not None:
            g["home_score"], g["away_score"] = hs, as_
            played.append(g)
        else:
            left.append(g)
    return played, left


def landed(rows: list, conn, season: int) -> list:
    """The schedule with the finals our own history already holds written in where it still has none (29 December 2026).

    The schedule file is read again twice a day (sources.fetch.DEFAULT_TTL), so a Sunday's results reached this page as
    much as half a day late, while the scoreboard's finals are in the history minutes after each game
    (livescores.ingest_finals). The file's own score is the one that counts as soon as it has one."""
    late = {(int(w), h, a): (hs, as_) for w, h, a, hs, as_ in conn.execute(
        "SELECT period, home, away, home_score, away_score FROM games WHERE sport='nfl' AND season=? "
        "AND home_score IS NOT NULL AND away_score IS NOT NULL", (int(season),)) if str(w).isdigit()}
    out = []
    for r in rows:
        if (str(r.get("season", "")).strip() == str(season) and _num(r.get("home_score")) is None
                and _num(r.get("week")) is not None):
            got = late.get((int(_num(r["week"])), str(r.get("home_team", "")), str(r.get("away_team", ""))))
            if got:
                r = {**r, "home_score": got[0], "away_score": got[1]}
        out.append(r)
    return out


class _Table:
    """One season's records — played so far, or one run of the rest of it —
    and the head-to-head the tiebreakers read."""

    def __init__(self, n, conf, div, net):
        self.n, self.conf, self.div, self.net = n, conf, div, net
        self.w, self.l, self.t = [0] * n, [0] * n, [0] * n
        self.dw, self.dl, self.dt = [0] * n, [0] * n, [0] * n
        self.cw, self.cl, self.ct = [0] * n, [0] * n, [0] * n
        self.pf, self.pa = [0.0] * n, [0.0] * n
        self.h2h = defaultdict(float)          # (i, j): i's points against j (a win 1, a tie ½)
        self.met = defaultdict(int)            # (i, j): games they played
        self.beat = defaultdict(int)           # (i, j): times i beat j
        #: What is asked when head-to-head and the records leave clubs level: engine/clinch puts its own here, since a
        #: tie it cannot settle has to be tried both ways. None: strength of victory, of schedule, then our rating.
        self.level = None

    def copy(self):
        c = _Table.__new__(_Table)
        c.n, c.conf, c.div, c.net, c.level = self.n, self.conf, self.div, self.net, self.level
        for k in ("w", "l", "t", "dw", "dl", "dt", "cw", "cl", "ct", "pf", "pa"):
            setattr(c, k, list(getattr(self, k)))
        c.h2h, c.met = defaultdict(float, self.h2h), defaultdict(int, self.met)
        c.beat = defaultdict(int, self.beat)
        return c

    def add(self, h, a, hs, as_):
        """A result: home index, away index, the two scores."""
        same_div = self.div[h] == self.div[a]
        same_conf = self.conf[h] == self.conf[a]
        if hs > as_:
            res = ((h, "w"), (a, "l"))
        elif as_ > hs:
            res = ((h, "l"), (a, "w"))
        else:
            res = ((h, "t"), (a, "t"))
        for i, r in res:
            getattr(self, r)[i] += 1
            if same_div:
                getattr(self, "d" + r)[i] += 1
            if same_conf:
                getattr(self, "c" + r)[i] += 1
        self.pf[h] += hs
        self.pa[h] += as_
        self.pf[a] += as_
        self.pa[a] += hs
        pts_h = 1.0 if hs > as_ else 0.5 if hs == as_ else 0.0
        self.h2h[(h, a)] += pts_h
        self.h2h[(a, h)] += 1.0 - pts_h
        self.met[(h, a)] += 1
        self.met[(a, h)] += 1
        if hs != as_:
            self.beat[(h, a) if hs > as_ else (a, h)] += 1

    def draw(self, i, j):
        """A tie with no score: half a win each."""
        for x in (i, j):
            self.t[x] += 1
            self.dt[x] += self.div[i] == self.div[j]
            self.ct[x] += self.conf[i] == self.conf[j]
        self.h2h[(i, j)] += 0.5
        self.h2h[(j, i)] += 0.5
        self.met[(i, j)] += 1
        self.met[(j, i)] += 1

    def win(self, wi, li):
        """A drawn result: no scores, no ties."""
        same_div = self.div[wi] == self.div[li]
        same_conf = self.conf[wi] == self.conf[li]
        self.w[wi] += 1
        self.l[li] += 1
        if same_div:
            self.dw[wi] += 1
            self.dl[li] += 1
        if same_conf:
            self.cw[wi] += 1
            self.cl[li] += 1
        self.h2h[(wi, li)] += 1.0
        self.met[(wi, li)] += 1
        self.met[(li, wi)] += 1
        self.beat[(wi, li)] += 1

    @staticmethod
    def _pct(w, l, t):
        g = w + l + t
        return (w + 0.5 * t) / g if g else 0.0

    def pct(self, i):
        return self._pct(self.w[i], self.l[i], self.t[i])

    def dpct(self, i):
        return self._pct(self.dw[i], self.dl[i], self.dt[i])

    def cpct(self, i):
        return self._pct(self.cw[i], self.cl[i], self.ct[i])

    def common(self, pool) -> dict:
        """{club: (its win percentage against the clubs every one of ``pool`` has met, games)}."""
        shared = [j for j in range(self.n) if j not in pool and all(self.met.get((i, j)) for i in pool)]
        out = {}
        for i in pool:
            n = sum(self.met[(i, j)] for j in shared)
            out[i] = (sum(self.h2h[(i, j)] for j in shared) / n if n else 0.0, n)
        return out

    def strength(self, i, beaten: bool) -> float:
        """The combined win percentage of the clubs it beat (``beaten``: strength of victory) or met (of schedule),
        each counted as often as it beat or met them, off records that include those games, as the league's do."""
        src = self.beat if beaten else self.met
        pts = games = 0.0
        for j in range(self.n):
            k = src.get((i, j), 0)
            if k:
                pts += k * (self.w[j] + 0.5 * self.t[j])
                games += k * (self.w[j] + self.l[j] + self.t[j])
        return pts / games if games else 0.0

    def record(self, i, kind=""):
        w, l, t = (getattr(self, kind + "w")[i], getattr(self, kind + "l")[i], getattr(self, kind + "t")[i])
        return f"{w}-{l}" + (f"-{t}" if t else "")


# --- the tiebreakers ------------------------------------------------------------------
def _met_all(i, pool, tb) -> float:
    """Head-to-head for clubs of different divisions: two that met, their games; three or more, a sweep alone (1 beat
    every other, -1 lost to every other)."""
    others = [j for j in pool if j != i]
    if len(others) == 1:
        n = tb.met[(i, others[0])]
        return tb.h2h[(i, others[0])] / n if n else 0.5
    if all(tb.met[(i, j)] and tb.h2h[(i, j)] > tb.h2h[(j, i)] for j in others):
        return 1.0
    if all(tb.met[(i, j)] and tb.h2h[(i, j)] < tb.h2h[(j, i)] for j in others):
        return -1.0
    return 0.0


def _among(i, pool, tb) -> float:
    """Head-to-head for clubs of one division: each one's win percentage in the games among them."""
    n = sum(tb.met[(i, j)] for j in pool if j != i)
    return sum(tb.h2h[(i, j)] for j in pool if j != i) / n if n else 0.5


def _steps(pool, tb, same_div):
    """The league's steps for these clubs, in order: each a {club: value}, the most the best."""
    def common():
        got = tb.common(pool)
        need = 1 if same_div else COMMON_MIN
        return {i: v if all(n >= need for _v, n in got.values()) else 0.0 for i, (v, n) in got.items()}
    if same_div:
        yield {i: _among(i, pool, tb) for i in pool}
        yield {i: tb.dpct(i) for i in pool}
        yield common()
        yield {i: tb.cpct(i) for i in pool}
    else:
        yield {i: _met_all(i, pool, tb) for i in pool}
        yield {i: tb.cpct(i) for i in pool}
        yield common()
    if tb.level is None:
        yield {i: tb.strength(i, True) for i in pool}
        yield {i: tb.strength(i, False) for i in pool}


def _first(pool, tb, same_div):
    """The club the league's steps choose from these, all level on record. A step that drops some of them starts
    again with the rest; what no step separates goes to our rating."""
    pool = list(pool)
    while len(pool) > 1:
        for vals in _steps(pool, tb, same_div):
            top = max(vals.values())
            best = [i for i in pool if vals[i] >= top - EPS]
            if len(best) < len(pool):
                pool = best
                break
        else:
            pool = tb.level(pool) if tb.level else [max(pool, key=lambda i: tb.net[i])]
    return pool[0]


def _break(tied, tb, same_div, div_rank=None):
    """Clubs level on win percentage, best first. With `div_rank` (a wild
    card), only each division's highest-ranked club may be chosen next."""
    if len(tied) <= 1:
        return list(tied)
    pool = list(tied)
    if div_rank is not None:
        best = {}
        for i in tied:
            d = tb.div[i]
            if d not in best or div_rank[i] < div_rank[best[d]]:
                best[d] = i
        pool = list(best.values())
    first = _first(pool, tb, same_div)
    rest = [i for i in tied if i != first]
    return [first] + _break(rest, tb, same_div, div_rank)


def order(group, tb, same_div, div_rank=None) -> list:
    """Clubs best first: win percentage, then the tiebreakers above."""
    group = sorted(group, key=lambda i: -tb.pct(i))
    out, k = [], 0
    while k < len(group):
        j = k + 1
        while j < len(group) and abs(tb.pct(group[j]) - tb.pct(group[k])) < EPS:
            j += 1
        out += _break(group[k:j], tb, same_div, div_rank)
        k = j
    return out


def seed(tb, members) -> dict:
    """{conference: (seven seeds in order, every division's order, the
    clubs left out in order)} for one table."""
    out = {}
    for conf in CONFERENCES:
        div_rank, champs, divs = {}, [], {}
        for d in DIVISIONS:
            ranked = order(members[(conf, d)], tb, True)
            divs[d] = ranked
            for r, i in enumerate(ranked):
                div_rank[i] = r
            if ranked:
                champs.append(ranked[0])
        champs = order(champs, tb, False)
        rest = [i for d in DIVISIONS for i in divs[d][1:]]
        wild = order(rest, tb, False, div_rank)
        seeds = champs + wild[:BERTHS - len(champs)]
        out[conf] = (seeds, divs, wild[BERTHS - len(champs):])
    return out


# --- what clinches this week ----------------------------------------------------------
#: What a week can settle for a club, the best first, and what in its facts says it can no longer have it.
PRIZES = (("top", ("no_top",)), ("division", ("no_division",)), ("in", ("in", "out")), ("out", ("in", "out")))
#: The ways shown for one club, over every place it can settle.
WAYS_SHOWN = 3


def clinching(race, facts, rem, clubs, order) -> list:
    """WHAT CLINCHES THIS WEEK (29 December 2026): each club the coming week's games can settle something for, and the
    results that do it, each proved (engine/clinch `Race.week`) over every way the rest of the season can go. Facts off
    the schedule and the rules, not our chances: every reader gets them.

    A row for each club and place, the clubs in ``order``: {"team", "prize": "top", "division", "in" or "out", "ways":
    [{"all": [results it needs], "any": [results it needs one of]}]}, the ways to a lower place left out where they give
    a better one, and those that differ only in which club loses said as one ("a win and a loss by the Browns or the
    Patriots"). A result is {"team", "win", "opp", "date"}: the one of the two clubs the race for that place is about,
    since a reader watches the Browns lose, not the Colts win; "vs" where it is about both. {"tie": False} is a game that
    may go either way but not end level. "more" counts ways left out."""
    week = min((g["week"] for _h, _a, _p, g in rem if g["week"]), default=None)
    ix = [k for k, x in enumerate(rem) if x[3]["week"] == week]
    got = race.week(facts, ix) if ix else {}
    teams, conf, div = [t for t, _c, _d in clubs], [c for _t, c, _d in clubs], [(c, d) for _t, c, d in clubs]
    at = {i: n for n, i in enumerate(order)}
    shut = dict(PRIZES)

    def after(j, i, prize):
        """2: club ``j`` is still after the place ``i`` is; 1: it is not, but is of the same conference; else 0."""
        if conf[j] != conf[i]:
            return 0
        return 1 if (prize == "division" and div[j] != div[i]) or any(facts[j][x] for x in shut[prize]) else 2

    def result(x, i, prize):
        k, r = x
        h, a, _p, g = rem[k]
        if r == "x":
            return {"team": teams[a], "opp": teams[h], "tie": False, "date": g["date"]}
        won, lost = (h, a) if r == "h" else (a, h)
        if i in (won, lost):
            who, other = i, lost if i == won else won
            both = after(other, i, prize) == 2
        else:
            who, other = (won, lost) if after(won, i, prize) >= after(lost, i, prize) else (lost, won)
            both = after(who, i, prize) == after(other, i, prize)
        return {"team": teams[who], "win": who == won, "opp": teams[other], "date": g["date"], **({"vs": True} if both else {})}

    def said(i, prize, better):
        """The ways to one place that give no ``better`` one, shortest first, as they are said."""
        ways = [frozenset(w.items()) for w in got[i, prize] if w not in better]
        # Ties are not counted in the words, so a way that is only longer to be safe from one is not a way of its own.
        bare = {w: frozenset(x for x in w if x[1] != "x") for w in ways}
        ways = [w for w in ways if not any(bare[v] < bare[w] for v in ways)]
        name = {x: result(x, i, prize) for w in ways for x in w}
        own = {x for x in name if i in rem[x[0]][:2]}
        spot = lambda x: (x not in own, x[1] == "x", at[teams.index(name[x]["team"])], x)            # noqa: E731
        one = {x: name[x]["win"] for x in name if x[1] != "x" and x not in own and not name[x].get("vs")}
        ways.sort(key=lambda w: (len(bare[w]), sorted(spot(x) for x in w)))
        out = []
        while ways:
            need, any_ = ways[0], []
            for x in ways[0]:
                rest = ways[0] - {x}
                like = [y for w in ways if rest < w and len(w) == len(ways[0]) for y in w - rest if x in one and one.get(y) == one[x]]
                if len(like) > max(1, len(any_)):
                    need, any_ = rest, like
            ways = [w for w in ways if w != need and w - need not in [{y} for y in any_]]
            out.append({"all": [name[x] for x in sorted(need, key=spot)], "any": [name[x] for x in sorted(any_, key=spot)]})
        return out

    out = []
    for i in order:
        rows, better = [], []
        for prize, _shut in PRIZES:
            if got.get((i, prize)):
                rows.append([prize, said(i, prize, better), 0])
                better += got[i, prize]
        # The first way to each place, then the second, until there are as many as are shown.
        for n in range(WAYS_SHOWN):
            for row in rows:
                if len(row[1]) > n and sum(r[2] for r in rows) < WAYS_SHOWN:
                    row[2] = n + 1
        out += [{"team": teams[i], "prize": prize, "ways": ways[:n], **({"more": len(ways) - n} if len(ways) > n else {})}
                for prize, ways, n in rows if n]
    return out


def _bracket(seeds, net, rng):
    """One conference's playoffs: its champion."""
    s = {k + 1: t for k, t in enumerate(seeds)}

    def game(home, away, neutral=False):
        p = FU.win_prob("nfl", net[home], net[away], neutral=neutral)
        return home if rng.random() < p else away
    alive = [1] + [h if game(s[h], s[a]) == s[h] else a for h, a in WILD_CARD]
    alive.sort()
    top, a, b, c = alive
    d1 = top if game(s[top], s[c]) == s[top] else c
    d2 = a if game(s[a], s[b]) == s[a] else b
    hi, lo = sorted((d1, d2))
    return s[hi] if game(s[hi], s[lo]) == s[hi] else s[lo]


def build(rows: list, ratings: dict, today: str, season: int | None = None,
          sims: int = SIMS, seed_=None, clinch: dict | None = None) -> dict:
    """The race: the seeds if it ended today, the standings, what the coming
    week can settle, every club's chances, its games left at our price, and
    the coming week's games that move the field most. ``clinch`` is what the
    week can settle where it is already proved off these same results."""
    rng = random.Random(seed_)
    season = int(season if season is not None else today[:4])
    clubs = league()
    teams = [t for t, _c, _d in clubs]
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    conf = [c for _t, c, _d in clubs]
    div = [f"{c} {d}" for _t, c, d in clubs]
    net = [float(ratings.get(t, 0.0) or 0.0) for t in teams]
    members = defaultdict(list)
    for i, (_t, c, d) in enumerate(clubs):
        members[(c, d)].append(i)

    played, left = schedule(rows, season)
    base = _Table(n, conf, div, net)
    for g in played:
        h, a = idx.get(g["home"]), idx.get(g["away"])
        if h is not None and a is not None:
            base.add(h, a, g["home_score"], g["away_score"])

    # The games left, at our price.
    rem = []
    for g in left:
        h, a = idx.get(g["home"]), idx.get(g["away"])
        if h is None or a is None:
            continue
        p = FU.win_prob("nfl", net[h], net[a], neutral=g["neutral"])
        rem.append((h, a, p, g))
    weeks = sorted({r[3]["week"] for r in rem if r[3]["week"]})
    week = weeks[0] if weeks else None
    swing_ix = [k for k, r in enumerate(rem) if r[3]["week"] == week]

    inn, divw, bye, conf_c, title = [0] * n, [0] * n, [0] * n, [0] * n, [0] * n
    at = [[0] * (BERTHS + 1) for _ in range(n)]        # how often each club finished at each seed; the last is out
    sw_n = {k: [0, 0] for k in swing_ix}
    sw_in = {k: (defaultdict(int), defaultdict(int)) for k in swing_ix}
    for _ in range(sims):
        tb = base.copy()
        outcome = {}
        for k, (h, a, p, _g) in enumerate(rem):
            hw = rng.random() < p
            outcome[k] = hw
            if hw:
                tb.win(h, a)
            else:
                tb.win(a, h)
        field = seed(tb, members)
        champs = []
        in_field = set()
        for c in CONFERENCES:
            seeds, divs, _out = field[c]
            for s, i in enumerate(seeds):
                inn[i] += 1
                at[i][s] += 1
                in_field.add(i)
            bye[seeds[0]] += 1
            for d in DIVISIONS:
                if divs[d]:
                    divw[divs[d][0]] += 1
            if len(seeds) == BERTHS:
                ch = _bracket(seeds, net, rng)
                conf_c[ch] += 1
                champs.append(ch)
        if len(champs) == 2:
            a, b = champs
            title[a if rng.random() < FU.win_prob("nfl", net[a], net[b], neutral=True) else b] += 1
        for k in swing_ix:
            r = 0 if outcome[k] else 1
            sw_n[k][r] += 1
            bucket = sw_in[k][r]
            for i in in_field:
                bucket[i] += 1

    # WHAT IS SETTLED, AS A FACT (engine/clinch): proved over every way the games left can go, never read off the runs.
    race = CL.Race(base, [(h, a) for h, a, _p, _g in rem], members, seed)
    for i in range(n):
        at[i][BERTHS] = sims - inn[i]
    places = [[s + 1 for s, k in enumerate(row) if k] or [CL.OUT] for row in at]
    facts = race.facts([(s[0], s[-1]) for s in places])
    chances, remaining = {}, {}
    for i, t in enumerate(teams):
        fact = facts[i]
        sched = []
        for h, a, p, g in rem:
            if i not in (h, a):
                continue
            home = i == h
            sched.append({"week": g["week"], "date": g["date"], "opp": teams[a] if home else teams[h],
                          "home": home, "neutral": g["neutral"], "p": round(p if home else 1.0 - p, 3)})
        exp_w = base.w[i] + 0.5 * base.t[i] + sum(s["p"] for s in sched)
        games = base.w[i] + base.l[i] + base.t[i] + len(sched)
        chances[t] = {
            "playoffs": CL.shown(inn[i], sims, fact["in"], fact["out"]),
            "division": CL.shown(divw[i], sims, fact["division"], fact["no_division"]),
            "bye": CL.shown(bye[i], sims, fact["top"], fact["no_top"]),
            "conference": CL.shown(conf_c[i], sims, never=fact["out"]),
            "title": CL.shown(title[i], sims, never=fact["out"]),
            "seed": round(sum((s + 1) * k for s, k in enumerate(at[i][:BERTHS])) / inn[i], 1) if inn[i] else None,
            "seeds": [round(k / sims, 3) for k in at[i][:BERTHS]],
            "proj": [round(exp_w, 1), round(games - exp_w, 1)],
        }
        remaining[t] = sched

    # HOW MUCH A GAME MOVES THE FIELD (cfprace's measure): each club's chance
    # of the playoffs if the home side wins against if it loses, weighted by
    # how likely the game is to go either way, 2·p·(1−p).
    #
    # ONLY WHERE A RESULT CAN REACH, AND ONLY PAST THE SAMPLER'S NOISE. Two
    # AFC clubs' game cannot move an NFC club's chances, and on a finite run
    # thirty-two clubs times a week of games turned up "moves" like that
    # anyway (a 6-point one for the Falcons in Chiefs-Broncos, 2026-11-03,
    # gone at 12,000 runs): a club is weighed only in the two clubs'
    # conferences, and a move counts only past three standard errors.
    def given(i, k, side):
        """A club's chance of the playoffs with game ``k`` gone to its home ("h") or away ("a") side: settled only
        when that result settles it."""
        r = 0 if side == "h" else 1
        got, runs = sw_in[k][r].get(i, 0), sw_n[k][r]
        fact = race.settled(i, 1 if got else CL.OUT, CL.OUT if got < runs else 1, {k: side})
        return CL.shown(got, runs, fact["in"], fact["out"])

    swing = []
    for k in swing_ix:
        h, a, p, g = rem[k]
        nh, na = sw_n[k]
        if min(nh, na) < SWING_MIN_SIMS:
            continue
        reach = {conf[h], conf[a]}
        moves, total = [], 0.0
        for i in set(sw_in[k][0]) | set(sw_in[k][1]):
            if conf[i] not in reach:
                continue
            x, y = sw_in[k][0].get(i, 0) / nh, sw_in[k][1].get(i, 0) / na
            noise = 3.0 * math.sqrt(x * (1.0 - x) / nh + y * (1.0 - y) / na)
            if abs(x - y) < max(SWING_FLOOR, noise):
                continue
            total += 2.0 * p * (1.0 - p) * abs(x - y)
            moves.append((abs(x - y), i))
        if not moves:
            continue
        moves = [{"team": teams[i], "if_home": given(i, k, "h"), "if_away": given(i, k, "a")}
                 for _d, i in sorted(moves, key=lambda m: (-m[0], teams[m[1]]))[:4]]
        swing.append({"week": g["week"], "date": g["date"], "home": teams[h], "away": teams[a],
                      "neutral": g["neutral"], "p_home": round(p, 3), "swing": round(total, 3),
                      "moves": moves})
    swing.sort(key=lambda s: -s["swing"])

    now = seed(base, members)
    today_out, standings = {}, {}
    for c in CONFERENCES:
        seeds, divs, out = now[c]
        champs = set(seeds[:4])
        last = seeds[-1] if len(seeds) == BERTHS else None

        def back(i):
            if last is None:
                return None
            return round(((base.w[last] - base.w[i]) + (base.l[i] - base.l[last])) / 2.0, 1)
        today_out[c] = {
            "seeds": [{"seed": s, "team": teams[i], "record": base.record(i),
                       "why": f"{div[i]} leader" if i in champs else "Wild card"}
                      for s, i in enumerate(seeds, 1)],
            "hunt": [{"team": teams[i], "record": base.record(i), "back": back(i)}
                     for i in [i for i in out if not facts[i]["out"]][:HUNT_SHOWN]],
        }
        for d in DIVISIONS:
            standings[f"{c} {d}"] = [{
                "team": teams[i], "record": base.record(i), "div": base.record(i, "d"),
                "conf": base.record(i, "c"), "pf": int(base.pf[i]), "pa": int(base.pa[i]),
            } for i in divs[d]]

    if clinch is None:
        clinch = {"week": week, "rows": clinching(race, facts, rem, clubs, [i for c in CONFERENCES for i in now[c][0] + now[c][2]])}

    rows_out = sorted(({"team": t, "conference": conf[i], "division": div[i], "record": base.record(i)}
                       for i, t in enumerate(teams)),
                      key=lambda r: (-chances[r["team"]]["playoffs"], r["team"]))
    return {
        "sport": "nfl", "season": season, "date": today, "week": week, "sims": sims,
        "format": {"berths": BERTHS, "byes": 1, "wild_card": [list(x) for x in WILD_CARD]},
        "today": today_out,
        "standings": standings,
        "teams": rows_out,
        "settled": {t: {k: v for k, v in facts[i].items() if v} for i, t in enumerate(teams)},
        "clinch": clinch,
        "games_played": len(played),
        "games_left": len(rem),
        "tiebreakers": ("win percentage, then the league's own steps: head-to-head, division record (in a "
                        "division), common games, conference record, strength of victory, strength of schedule; "
                        "a wild-card tie takes each division's best club first; what is still level goes to "
                        "our rating"),
        # THE MODEL'S HALF — paid (gate.PAID_KEYS_BY_FILE["nfl_race.json"]).
        "chances": chances,
        "remaining": remaining,
        "swing": swing[:SWING_SHOWN],
    }


def publish(day: _dt.date, out_path: str = "web/data/nfl_race.json") -> str:
    """Build the race off the futures board's ratings and the schedule, and
    write it through the gate. Returns the build-log line. From the first
    week of the season to the last regular-season game; nothing else."""
    from pathlib import Path
    from . import gate
    from .db import connect
    from .futuresdata import blended_ratings
    from .seasons import season_of
    from .sources.nflverse import load_schedules
    season = season_of("nfl", day.isoformat())
    conn = connect()
    try:
        rows = landed(load_schedules(), conn, season)
        played, left = schedule(rows, season)
        ratings, prior_share, _n = blended_ratings(conn, "nfl", season) if played and left else ({}, 0.0, 0)
    finally:
        conn.close()
    if not left:
        return "NFL playoff race: no regular-season games left, not built"
    if not played:
        return "NFL playoff race: no games played yet, not built"
    # PLAYED OUT AGAIN ONLY WHEN SOMETHING IT READS HAS MOVED (engine/
    # racecache): a score, a game left, a rating, the day, or this code.
    from . import racecache
    p = Path(out_path)
    inputs = racecache.key("nfl", SIMS, day.isoformat(), season, played, left, ratings,
                           prior_share, racecache.source_of(__file__), racecache.source_of(CL.__file__))
    held = racecache.kept(p, inputs)
    if held:
        return (f"NFL playoff race: no score, game left or rating has moved since "
                f"{str(held['generated_at'])[:16].replace('T', ' ')} — kept "
                f"({int(held.get('sims') or SIMS):,} seasons)")
    # What clinches this week is a proof off the results alone: a new day or a moved rating keeps it.
    proved = racecache.key("nfl clinch", season, [(g["week"], g["home"], g["away"], g["home_score"] - g["away_score"]) for g in played],
                           left, racecache.source_of(__file__), racecache.source_of(CL.__file__))
    last = racecache.last(p).get("clinch") or {}
    out = build(rows, ratings, day.isoformat(), season=season, clinch=last if last.get("key") == proved else None)
    out["clinch"]["key"] = proved
    out["prior_share"] = prior_share
    out["inputs"] = inputs
    out["generated_at"] = _dt.datetime.now().isoformat(timespec="seconds")
    p.parent.mkdir(parents=True, exist_ok=True)
    gate.publish(out, p, p.name)
    top = ", ".join(f"{c} 1: {out['today'][c]['seeds'][0]['team']}" for c in CONFERENCES
                    if out["today"][c]["seeds"])
    return (f"NFL playoff race: week {out['week']}, {out['games_left']} games left, "
            f"{out['sims']:,} seasons played out — today {top}")
