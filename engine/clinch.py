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
#: WHAT CLINCHES THIS WEEK (`Race.week`): the results one way may ask for, and how far it may look, in nodes: one
#: search, one question (every one with the small allowance, then those still open with the large one), and all of them
#: together. Seeding a conference costs a search about TOLL steps. Looked for once a club has less than a quarter of its
#: games left; with more than FAR left, only as far as the small allowance goes. Measured over 2019 to 2025 with one, two
#: and three weeks left, and since 2021 with four: 166 of 166 questions answered, 314 of 328, 467 of 517 and 415 of 476,
#: in 10 seconds at the most.
WAY = 3
TOLL = 12
WAY_NODES = 30_000
ASK_NODES = (15_000, 100_000)
WEEK_NODES = 600_000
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
        self.case: dict = {}
        self.toll = 1               # what seeding a conference costs a search, in nodes
        self.spent = 0

    # -- the question ------------------------------------------------------------------
    def can(self, team: int, seed: int, worse: bool, fixed: dict | None = None):
        """Can ``team`` still finish at ``seed`` or lower down (``worse``), or at ``seed`` or higher up (not worse)?
        True, False (proved it cannot), or None (the search ran out). ``fixed`` pins games of ``left`` by index to
        "h", "a" or "t", or to "x": either side, but no tie."""
        key = (team, seed, worse, tuple(sorted((fixed or {}).items())))
        if key not in self.memo:
            room = min(NODES if len(self.left) <= FAR else NODES // 4, max(NODES // 15, RACE_NODES - self.spent))
            budget = [room]
            self.memo[key] = self._search(team, seed, worse, dict(fixed or {}), budget)
            self.spent += room - max(0, budget[0])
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

    # -- what settles it this week ----------------------------------------------------
    def week(self, facts: list, ix) -> dict:
        """WHAT CAN BE SETTLED BY THE GAMES IN ``ix`` (indexes of ``left``: the coming week's), and by which results:
        {(club, "top", "division", "in" or "out"): `ways`}, for every place ``facts`` (`settled`, a club each) leaves
        open. A question the search could not settle is not in it: the page says nothing of that club rather than
        guess."""
        if max(self.rest) * 4 >= max(self.games):
            return {}
        # A way the season can go that keeps a club out also costs it its division and the top seed: ``held`` are the
        # questions whose cases answer this one too.
        asks = (("in", "out", OUT, True, ()), ("division", "no_division", CHAMPS + 1, True, ("in",)),
                ("top", "no_top", 2, True, ("in", "division")), ("out", "in", OUT - 1, False, ()))
        got, left, ix, cases = {}, WEEK_NODES, frozenset(ix), {}
        self.toll = TOLL
        for room in ASK_NODES[:1 if len(self.left) > FAR else 2]:
            for i in range(self.n):
                for name, shut, seed, worse, held in asks:
                    if (i, name) in got or facts[i][name] or facts[i][shut] or left < ASK_NODES[0]:
                        continue
                    known = [c for x in (*held, name) for c in cases.get((i, x), ())]
                    purse, n = [min(room, left)], len(known)
                    left -= purse[0]
                    ways = self.ways(i, seed, worse, ix, purse, known)
                    left += max(0, purse[0])
                    cases.setdefault((i, name), []).extend(known[n:])
                    # [{}]: settled already, further in than `facts` had the allowance to see. Nothing has to happen.
                    if ways is not None:
                        got[i, name] = [w for w in ways if w]
        self.toll = 1
        return got

    def ways(self, team: int, seed: int, worse: bool, week, purse: list, cases: list | None = None):
        """THE LEAST RESULTS OF THE GAMES IN ``week`` THAT SETTLE IT: with them in, ``team`` cannot finish at ``seed`` or
        lower down (``worse``), or at ``seed`` or higher up, whatever every other game left does, ties included. A list
        of {game: "h", "a" or "x"}, fewest results first, each of WAY results at most ("x", no tie in that game, is no
        result, and a way holds one of those at most); empty when no such results do it; None when ``purse`` (nodes, a
        list of one number) runs out first, since half a list would read as the whole of it.

        FROM THE CASES AGAINST IT. Where some results do not settle it the search has a case: a way the season can go in
        which it fails. Every set of results that does settle it has to turn over at least one of that case's, so only
        those are tried next, and ``cases``, kept, answers most of them without a search. What holds for a set of
        results holds for any larger one, so the shortest are asked first and nothing longer is kept."""
        cases = cases if cases is not None else []
        found: list = []
        queue, been = {(0, 0): [()]}, {()}

        def covers(way, by):
            """Every result ``way`` asks for is one ``by`` gives."""
            return all(by.get(k) == r or (r == "x" and k in by) for k, r in way.items())

        def fits(case, way):
            """The case can still happen with the results of ``way`` in."""
            return all(case.get(k) != "t" if r == "x" else case.get(k, r) == r for k, r in way.items())
        for size in range(WAY + 1):
            for level in (0, 1):
                for key in queue.pop((size, level), []):
                    way = dict(key)
                    if any(covers(f, way) for f in found):
                        continue
                    case = next((c for c in cases if fits(c, way)), None)
                    if case is None:
                        room = min(WAY_NODES, purse[0])
                        budget = [room]
                        got = self._search(team, seed, worse, way, budget)
                        purse[0] -= room - max(0, budget[0])
                        if got is None:
                            return None
                        if not got:
                            found.append(way)
                            continue
                        case = self.case
                        cases.append(case)
                    for k, r in case.items():
                        if k not in week or way.get(k) == r:
                            continue
                        for new in ("h", "a", "x") if r == "t" else ("a" if r == "h" else "h",):
                            more = {**way, k: new}
                            ties = sum(1 for v in more.values() if v == "x")
                            at, key2 = (len(more) - ties, ties), tuple(sorted(more.items()))
                            if at[0] <= WAY and ties <= 1 and key2 not in been:
                                been.add(key2)
                                queue.setdefault(at, []).append(key2)
        return found

    # -- the search --------------------------------------------------------------------
    def _search(self, team, seed, worse, fixed, budget):
        """The answer to one question, out of ``budget`` (a list of one number). Where it is True, ``self.case`` is a way
        it can happen: {game: result} for the games that had to be set to know."""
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
            if r != "x":
                put(k, r)
        for k, (h, a) in enumerate(self.left):
            if k not in out and team in (h, a):
                put(k, ("a" if h == team else "h") if worse else ("h" if h == team else "a"))
        mine = pts[team] / (2.0 * self.games[team]) if self.games[team] else 0.0
        div = self.base.div
        rivals = [i for i in self.conf[self.base.conf[team]] if i != team]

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
            if (worst < seed) if worse else (best > seed):
                return False
            if (best >= seed) if worse else (worst <= seed):
                self.case = dict(out)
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
                got = self._leaf(team, seed, worse, out, pts, rest, budget)
                if got:
                    self.case = dict(out)
                return got
            h, a = self.left[pick]
            # The result that helps what is being looked for goes first: the open club up when a miss is looked for.
            up = "h" if (h in live and (a not in live or pts[h] >= pts[a])) else "a"
            down = "a" if up == "h" else "h"
            unknown = False
            for r in ((up, down, "t") if worse else (down, up, "t")):
                if r == "t" and fixed.get(pick) == "x":
                    continue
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

        return walk()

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
        gaps: dict = {}
        picks: list = []

        def share(src, i):
            """The part of ``i``'s strength each club's points are."""
            n = 2.0 * sum(src.get((i, j), 0) * self.games[j] for j in range(self.n)) or 1.0
            return [src.get((i, j), 0) / n for j in range(self.n)]

        def most(src, i, j):
            """The most ``i`` can still end ahead of ``j`` by."""
            if (id(src), i, j) not in gaps:
                d = [x - y for x, y in zip(share(src, i), share(src, j))]
                gaps[id(src), i, j] = (sum(x * p for x, p in zip(d, pts))
                                       + sum(2 * max(d[h], d[a]) for h, a in todo))
            return gaps[id(src), i, j]

        def level(pool):
            """The clubs of ``pool`` that go on: by strength of victory, then of schedule, where no result still to
            come can close the gap; else the one this pass gives the tie to.

            TWO CLUBS' GAP IS ONE NUMBER (29 December 2026). Each club's strength used to be a range of its own, as if a
            game between a club one of them beat and a club the other beat could be won by both: with a week of 2024 left
            the Rams, whom the league had crowned that Sunday, still read as racing Seattle."""
            for src in (tb.beat, tb.met):
                gap = {(i, j): most(src, i, j) for i in pool for j in pool if i != j}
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
            budget[0] -= self.toll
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
