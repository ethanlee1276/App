"""The trade search finds every deal the full search finds, and scores far fewer lineups doing it.

THE COST, MEASURED 2026-12-16. `fantasy_trade.generate` tries every bundle of one or two of my men against every
bundle of one or two of a rival's: 136 x 136 = 18,496 deals for two 16-man rosters. It scored four lineups for
each: my roster's and his before the deal, which are the same for all 18,496, and both after. A row carrying its
`starting` flag also had `lineup()` work out every change to the set lineup, only for the total to be kept. One
rival took 13 to 16 seconds, so a twelve-team desk took between two and three minutes.

WHAT CHANGED, AND WHY THE TRADES CANNOT. The before-totals are scored once. A deal that does not lift my lineup by
MIN_GAIN is not scored for him. The flags are left off, and the best lineup's total does not depend on them. And
each bundle gets a ceiling, once: what I get can lift my lineup at most to my roster with them added and nobody
gone, counting only men worth zero or more, because `lineup()` seats a man under zero where nobody else can play
and giving him away can raise a total. A bundle whose ceiling is short of MIN_GAIN is in no deal worth proposing.

On 22 seeded leagues with men under zero, superflex and set lineups, the trades came out the same, the time fell
9 to 14 times, and lineup() calls fell from 1,709,312 to 344,462. Leaving the men under zero out of the ceiling
matters: a ceiling that counted them changed the trades in 4 of those leagues. One rival on two 16-man rosters
now takes 0.6 seconds, and eleven of them 8.6.
"""

import os
import random
import sys
from itertools import combinations

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import fantasy_lineup as fl                       # noqa: E402
from engine import fantasy_trade as ft                        # noqa: E402

SHAPES = (["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "K", "DEF"],
          ["QB", "RB", "WR", "WR", "TE", "FLEX", "SUPER_FLEX", "K", "DEF"],
          ["QB", "RB", "WR", "TE", "FLEX", "FLEX", "DEF"])


def _full_search(mine, rosters, slots, scoring, means):
    """Every deal scored from scratch, set lineups and all, the way the search worked before 2026-12-16. Each
    rival's deals that lift both lineups by MIN_GAIN, best first: the answer `generate` has to match."""
    def total(rows):
        return fl.lineup(rows, slots, scoring, means)["total"]

    by_team = {}
    for label, theirs in rosters.items():
        found = []
        mine_before, theirs_before = total(mine), total(theirs)
        for k in (1, 2):
            for j in (1, 2):
                for give in combinations(mine, k):
                    for get in combinations(theirs, j):
                        gave, got = {r["player"] for r in give}, {r["player"] for r in get}
                        mg = total([r for r in mine if r["player"] not in gave] + list(get)) - mine_before
                        tg = total([r for r in theirs if r["player"] not in got] + list(give)) - theirs_before
                        if mg >= ft.MIN_GAIN and tg >= ft.MIN_GAIN:
                            found.append({"with": label, "give": [r["player"] for r in give],
                                          "get": [r["player"] for r in get],
                                          "my_gain": round(mg, 2), "their_gain": round(tg, 2),
                                          "gap": round(abs(mg - tg), 2)})
        found.sort(key=lambda t: (-(t["my_gain"] + t["their_gain"]), t["gap"]))
        by_team[label] = found
    return by_team


def _top(by_team, per_team):
    out = [t for found in by_team.values() for t in found[:per_team]]
    out.sort(key=lambda t: -(t["my_gain"] + t["their_gain"]))
    return out


def _seen(trades):
    return [(t["with"], t["give"], t["get"], t["my_gain"], t["their_gain"]) for t in trades]


def _league(seed, size):
    """Two teams, each long at one position and short at another (the shape trades live in), some men worth
    less than zero, some teams with no kicker or defence or only one worth less than zero, and a set lineup
    with two seats set wrong."""
    rng = random.Random(seed)
    slots = SHAPES[seed % len(SHAPES)]
    scoring = ({}, {"rec": 0.5}, {"rec": 0.0})[seed % 3]
    means = {}

    def team(t):
        long_pos, short_pos = rng.sample(["QB", "RB", "WR", "TE"], 2)
        roster = []
        for pos, n in (("QB", 1 + (size > 9)), ("RB", size // 3), ("WR", size // 3), ("TE", 1),
                       ("K", rng.choice([0, 1])), ("DEF", rng.choice([0, 1, 1]))):
            for i in range(n):
                name = f"S{seed}T{t}{pos}{i}"
                hi = 24 if pos == long_pos else 9 if pos == short_pos else 17
                v = round(rng.uniform(2, hi), 1)
                if rng.random() < 0.12 or (pos in ("K", "DEF") and rng.random() < 0.4):
                    v = round(rng.uniform(-4, -0.1), 1)
                means[name] = {"position": pos, "fp_ppr": v, "_games": rng.choice([1, 2, 6, 13]),
                               "receptions": round(rng.uniform(0, 6), 1)}
                roster.append({"player": name, "position": pos})
        best = [s["player"] for s in fl.lineup(roster, slots, scoring, means)["starters"] if s.get("player")]
        bench = [r["player"] for r in roster if r["player"] not in best]
        for b in bench[:2]:
            if best:
                best[rng.randrange(len(best))] = b
        return [{**r, "starting": r["player"] in set(best)} for r in roster]

    return team(0), {"Rival": team(1)}, slots, scoring, means


def test_the_search_finds_every_deal_the_full_search_finds():
    compared = 0
    for seed in (1, 2, 5, 7, 8, 9, 10, 11):
        mine, rosters, slots, scoring, means = _league(seed, 8)
        every = _full_search(mine, rosters, slots, scoring, means)
        for per_team in (ft.PER_TEAM, 500):
            got = ft.generate(mine, rosters, slots, scoring, means, per_team=per_team)
            want = _top(every, per_team)
            assert _seen(got) == _seen(want), (seed, per_team, _seen(got)[:4], _seen(want)[:4])
            compared += len(want)
    assert compared > 400, f"only {compared} deals compared: the leagues are not making trades"


def test_giving_away_a_man_under_zero_who_has_to_play_is_still_found():
    """My only defence scores under zero, so `lineup()` starts him. Giving him away with a back they need, for a
    receiver who would not start for me, lifts my lineup by the points he was costing me and theirs by the
    back. Adding their receiver to my roster lifts it by nothing, so a ceiling that counted my defence would
    rule the receiver out of every deal."""
    slots = ["QB", "RB", "WR", "DEF"]
    means = {n: {"position": p, "fp_ppr": v, "_games": 13} for n, p, v in (
        ("My QB", "QB", 15), ("My RB", "RB", 12), ("My RB2", "RB", 11), ("My WR", "WR", 10),
        ("My D", "DEF", -3), ("Th QB", "QB", 14), ("Th RB", "RB", 5), ("Th WR", "WR", 13),
        ("Th WR2", "WR", 4), ("Th D", "DEF", 6))}
    mine = [{"player": n, "position": means[n]["position"]} for n in means if n.startswith("My")]
    theirs = [{"player": n, "position": means[n]["position"]} for n in means if n.startswith("Th")]
    deal = ("Rival", ["My RB2", "My D"], ["Th WR2"], 3.0, 6.0)
    want = _seen(_top(_full_search(mine, {"Rival": theirs}, slots, {}, means), 500))
    assert deal in want, want
    got = _seen(ft.generate(mine, {"Rival": theirs}, slots, {}, means, per_team=500))
    assert got == want, (got, want)


def test_the_search_scores_a_fraction_of_the_lineups_it_used_to():
    mine, rosters, slots, scoring, means = _league(3, 16)
    deals = sum(len(list(combinations(rows, k))) * len(list(combinations(mine, j)))
                for rows in rosters.values() for k in (1, 2) for j in (1, 2))
    calls, flagged = [0], [0]
    real = fl.lineup

    def counted(roster, *a, **kw):
        calls[0] += 1
        flagged[0] += any(r.get("starting") for r in roster or [])
        return real(roster, *a, **kw)

    ft.fl.lineup = counted
    try:
        trades = ft.generate(mine, rosters, slots, scoring, means)
    finally:
        ft.fl.lineup = real
    assert trades, "the league makes no trades, so the count says nothing"
    # Four a deal before: 4 x 11,025 = 44,100 here. Measured after: 7,457.
    assert calls[0] < deals, f"{calls[0]} lineups scored for {deals} deals"
    assert flagged[0] == 0, f"{flagged[0]} lineups scored with the set lineup's flags on"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
