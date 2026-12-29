"""Clinched means PROVED: what an NFL club can still finish as, over every way the games left can go.

The owner, 2026-12-28: "our NFL playoff race chart doesn't seem to be that correct. We're showing teams have a 100%
clinch chance when they actually don't, and they're still waiting on other games or it's not confirmed yet."

WHAT WAS WRONG. The race (engine/nflrace) plays the rest of the season 10,000 times and printed the share of runs a
club got in. A club that missed in 3 of them read "100%", and so did a club no run happened to keep out. On 28 December
2026 that was Seattle at 10-5, in on 9,999 of the 10,000. It had clinched nothing: with the league's own tiebreakers in
full (nflrace, the same day) it is in on 94 in 100.

WHAT THIS DOES. For one club it finds the best and the worst seed it can still finish with, by a search over the games
left, not by drawing them:

  * the worst: the club loses every game it has left, and the search looks for a way the other games can go that leaves
    it at seed k or lower (8 = out); the best is the mirror image, the club winning out;
  * a branch is cut as soon as the records alone settle it. A club level with it on record may finish either side of
    it, so a level club counts as ahead when a miss is being looked for and as behind when a place is;
  * only games of clubs that can still finish level with it are branched on (won, lost, tied: the NFL has ties);
  * where the records leave a tie, the league's own steps decide it (nflrace.order): head-to-head, division record,
    common games, conference record, then strength of victory and of schedule. The last two hang on games between clubs
    that have nothing to do with this one: every such game goes, for each two of the clubs level, the way that closes
    the gap between them most, and only a gap still open then decides;
  * a tie no step settles, among any clubs, is tried every way it can go: which of two rivals wins their division can
    be what keeps a third club out.

So `clinched` is never said early. It can be said LATE, by a tie that comes down to points: until then such a club
reads ">99%". Late is a line on a page; early is wrong.

A search that runs out of its budget (NODES) answers None, and None is "not proved".

Pure: a table, the games left and a club in, an answer out. Standard library only.
"""
from __future__ import annotations

OUT = 8                 # the first place that is not a seed: seven a conference
CHAMPS = 4              # the division winners' seeds
#: How far one question may be searched before the answer is "not proved", and how far all of one race's may be. Read
#: off the last four weeks of 2019, 2021, 2023 and 2025: with two weeks left or fewer a search a quarter as long found
#: everything one four times as long did; with three weeks left this one found 114 of its 119 facts in 2 seconds where
#: it took 11 to 15. Further out (FAR games left) a quarter of it loses one fact in 141.
NODES = 1_500
FAR = 48
RACE_NODES = 12_000
#: What a chance that is not settled is held to: the page prints these as ">99%" and "<1%".
NEAR = 0.999
FAINT = 0.001


def shown(count: float, runs: float, sure: bool = False, never: bool = False) -> float:
    """A share of simulated seasons as a page may print it: 1 and 0 are kept for what is PROVED (``sure``, ``never``);
    a run of the season that merely never saw it happen says so as ``NEAR`` or ``FAINT``."""
    if sure:
        return 1.0
    if never:
        return 0.0
    if not runs:
        return FAINT
    return min(NEAR, max(FAINT, round(count / runs, 3)))


class Race:
    """The season as it stands, ready to be asked what a club can still finish as.

    ``base`` is nflrace's table of the games played, ``left`` the games to come as (home index, away index), ``members``
    {(conference, division name): [club indexes]}, ``seed`` nflrace.seed (the league's own seeding of one table)."""

    def __init__(self, base, left, members, seed):
        self.base, self.left, self.members, self.seed = base, [tuple(g) for g in left], members, seed
        self.n = base.n
        self.pts = [2 * base.w[i] + base.t[i] for i in range(self.n)]
        self.rest = [0] * self.n
        for h, a in self.left:
            self.rest[h] += 1
            self.rest[a] += 1
        self.games = [base.w[i] + base.l[i] + base.t[i] + self.rest[i] for i in range(self.n)]
        self.conf = {}
        for (c, _d), ids in members.items():
            self.conf.setdefault(c, []).extend(ids)
        self.memo: dict = {}
        self.spent = 0

    # -- the question ------------------------------------------------------------------
    def can(self, team: int, seed: int, worse: bool, fixed: dict | None = None):
        """Can ``team`` still finish at ``seed`` or lower down (``worse``), or at ``seed`` or higher up (not worse)?
        True, False (proved it cannot), or None (the search ran out). ``fixed`` pins games of ``left`` by index to
        "h", "a" or "t"."""
        key = (team, seed, worse, tuple(sorted((fixed or {}).items())))
        if key not in self.memo:
            self.memo[key] = self._search(team, seed, worse, dict(fixed or {}))
        return self.memo[key]

    def facts(self, seen: list) -> list:
        """``settled`` for every club, off ``seen``: [(the best place a run found it at, the worst)]. In or out is
        asked of all of them first: the race has one budget, and that is the question the page leads with."""
        for i, (high, low) in enumerate(seen):
            if low < OUT:
                self.can(i, OUT, True)
            if high >= OUT:
                self.can(i, OUT - 1, False)
        return [self.settled(i, high, low) for i, (high, low) in enumerate(seen)]

    def settled(self, team: int, high: int = OUT, low: int = 1, fixed: dict | None = None) -> dict:
        """What is proved about it. ``high`` and ``low``: the best and the worst place some run of the season has found
        it at already (8: out), so that what has been seen to happen is not asked. ``seed`` is the seed it is locked
        into, or None."""
        never = lambda seed, worse: self.can(team, seed, worse, fixed) is False              # noqa: E731
        top = low <= 1 and never(2, True)
        division = top or (low <= CHAMPS and never(CHAMPS + 1, True))
        inside = division or (low < OUT and never(OUT, True))
        out = high >= OUT and never(OUT - 1, False)
        no_division = out or (high > CHAMPS and never(CHAMPS, False))
        no_top = no_division or (high > 1 and never(1, False))
        seed = 1 if top else None
        if seed is None and high == low < OUT and never(low + 1, True) and never(high - 1, False):
            seed = low
        return {"in": inside, "division": division, "top": top, "out": out, "no_division": no_division,
                "no_top": no_top, "seed": seed}

    # -- the search --------------------------------------------------------------------
    def _search(self, team, seed, worse, fixed):
        pts, rest = list(self.pts), list(self.rest)
        out: dict = {}

        def put(k, r):
            h, a = self.left[k]
            out[k] = r
            rest[h] -= 1
            rest[a] -= 1
            pts[h] += 2 if r == "h" else 1 if r == "t" else 0
            pts[a] += 2 if r == "a" else 1 if r == "t" else 0

        def take(k):
            h, a = self.left[k]
            r = out.pop(k)
            rest[h] += 1
            rest[a] += 1
            pts[h] -= 2 if r == "h" else 1 if r == "t" else 0
            pts[a] -= 2 if r == "a" else 1 if r == "t" else 0

        for k, r in fixed.items():
            put(k, r)
        for k, (h, a) in enumerate(self.left):
            if k not in out and team in (h, a):
                put(k, ("a" if h == team else "h") if worse else ("h" if h == team else "a"))
        mine = pts[team] / (2.0 * self.games[team]) if self.games[team] else 0.0
        div = self.base.div
        rivals = [i for i in self.conf[self.base.conf[team]] if i != team]
        room = min(NODES if len(self.left) <= FAR else NODES // 4, max(NODES // 15, RACE_NODES - self.spent))
        budget = [room]

        def span():
            """(best, worst) place the records alone still allow, and the clubs that can still finish level."""
            sure, may, open_ = {}, {}, []
            for i in rivals:
                g = 2.0 * self.games[i] or 1.0
                lo, hi = pts[i] / g, (pts[i] + 2 * rest[i]) / g
                if lo > mine + 1e-9:
                    sure[div[i]] = sure.get(div[i], 0) + 1
                    may[div[i]] = may.get(div[i], 0) + 1
                elif hi >= mine - 1e-9:
                    may[div[i]] = may.get(div[i], 0) + 1
                    open_.append(i)
            own = div[team]
            place = lambda d: ((CHAMPS + 1 + sum(v - 1 for v in d.values())) if d.get(own)      # noqa: E731
                               else 1 + sum(1 for v in d.values() if v))
            return min(OUT, place(sure)), min(OUT, place(may)), open_

        def walk():
            budget[0] -= 1
            if budget[0] < 0:
                return None
            best, worst, open_ = span()
            if worse:
                if worst < seed:
                    return False
                if best >= seed:
                    return True
            else:
                if best > seed:
                    return False
                if worst <= seed:
                    return True
            live = set(open_)
            pick, both = None, -1
            for k, (h, a) in enumerate(self.left):
                if k in out:
                    continue
                m = (h in live) + (a in live)
                if m > both and m:
                    pick, both = k, m
                    if m == 2:
                        break
            if pick is None:
                return self._leaf(team, seed, worse, out, pts, rest, budget)
            h, a = self.left[pick]
            # The result that helps what is being looked for goes first: the open club up when a miss is looked for.
            up = "h" if (h in live and (a not in live or pts[h] >= pts[a])) else "a"
            down = "a" if up == "h" else "h"
            unknown = False
            for r in ((up, down, "t") if worse else (down, up, "t")):
                put(pick, r)
                got = walk()
                take(pick)
                if got:
                    return True
                if got is None:
                    unknown = True
                    if budget[0] < 0:
                        break
            return None if unknown else False

        got = walk()
        self.spent += room - max(0, budget[0])
        return got

    def _leaf(self, team, seed, worse, out, pts, rest, budget):
        """Every game that could matter to it is played: seed the conference by the league's steps, once for every way
        the ties they leave open can go."""
        tb = self.base.copy()
        own = {k: v if k[0] == self.base.conf[team] else [] for k, v in self.members.items()}
        for k, (h, a) in enumerate(self.left):
            r = out.get(k, "h")             # a game no level club plays: either result leaves both on the same side of it
            if r == "t":
                tb.draw(h, a)
            else:
                tb.win(h, a) if r == "h" else tb.win(a, h)
        todo = [g for k, g in enumerate(self.left) if k not in out]
        picks: list = []

        def level(pool):
            """The clubs of ``pool`` that go on: by strength of victory, then of schedule, where no result still to
            come can close the gap; else the one this pass gives the tie to.

            TWO CLUBS' GAP IS ONE NUMBER (29 December 2026). Each club's strength used to be a range of its own, as if a
            game between a club one of them beat and a club the other beat could be won by both: with a week of 2024 left
            the Rams, whom the league had crowned that Sunday, still read as racing Seattle."""
            for src in (tb.beat, tb.met):
                share = {}
                for i in pool:
                    n = 2.0 * sum(src.get((i, j), 0) * self.games[j] for j in range(self.n)) or 1.0
                    share[i] = [src.get((i, j), 0) / n for j in range(self.n)]

                def most(i, j):
                    """The most ``i`` can still end ahead of ``j`` by."""
                    d = [x - y for x, y in zip(share[i], share[j])]
                    return sum(x * p for x, p in zip(d, pts)) + sum(2 * max(d[h], d[a]) for h, a in todo)
                gap = {(i, j): most(i, j) for i in pool for j in pool if i != j}
                may = [i for i in pool if all(gap[i, j] >= -1e-9 for j in pool if j != i)]
                settled = all(abs(gap[i, j] + gap[j, i]) < 1e-9 for i, j in gap)
                if len(may) == 1 or (settled and len(may) < len(pool)):
                    return may
                if not settled:
                    pool = may
                    break
            asked.append(len(pool))
            if len(asked) > len(picks):
                picks.append(0)
            return [pool[picks[len(asked) - 1]]]

        tb.level = level
        while True:
            budget[0] -= 1
            if budget[0] < 0:
                return None
            asked: list = []
            seeds = self.seed(tb, own)[self.base.conf[team]][0]
            at = seeds.index(team) + 1 if team in seeds else OUT
            if (at >= seed) if worse else (at <= seed):
                return True
            del picks[len(asked):]
            while picks and picks[-1] + 1 >= asked[len(picks) - 1]:
                picks.pop()
            if not picks:
                return False
            picks[-1] += 1
