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

AND AGAIN ON 29 DECEMBER 2026, because a desk still waited on it. A lineup's best total is now read off a count of the
men by position instead of seating them (`fantasy_trade._seating`), and a deal is scored only when the most it could
bring both sides reaches the best three found so far. Eleven rivals of 16 men went from 8.2 seconds to 0.15, and the
trades came out the same on 719 made-up leagues, 138,038 deals: superflex, two men with one name, men with no position,
men under zero, seats nobody can fill, rosters of 5 to 13. A gain of exactly MIN_GAIN always counts now; floating point
used to drop some of those. What is held here: the total is `lineup()`'s own on any roster, the
trades are the full search's on the odd leagues too, few deals are scored, and a search that runs out of time says which
teams it did not reach.
"""

import os
import random
import sys
from itertools import combinations
from types import SimpleNamespace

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
                        if round(mg, 2) >= ft.MIN_GAIN and round(tg, 2) >= ft.MIN_GAIN:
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
        for per_team in (1, 2, ft.PER_TEAM, 5, 500):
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
    # Four a deal before: 4 x 11,025 = 44,100 here. Measured on 16 December: 7,457. Since 29 December: none.
    assert calls[0] < deals, f"{calls[0]} lineups scored for {deals} deals"
    assert flagged[0] == 0, f"{flagged[0]} lineups scored with the set lineup's flags on"


ODD = (["QB", "QB", "RB", "WR", "WRRB_FLEX", "REC_FLEX", "TE", "BN", "BN", "IR"],
       ["SUPERFLEX", "FLEX", "FLEX", "REC_FLEX", "IDP_FLEX", "LB", "DST"],
       ["RB", "RB", "RB"], ["qb", "rb", "wr", "te", "flex"], ["FLEX", "FLEX", "FLEX", "K"])


def _odd_league(seed, size):
    """Whatever a league can send: two men with one name, a man with no position or one nobody starts, a man we have no
    points for, lower-case seats, a seat nobody can fill, and men under zero."""
    rng = random.Random(seed)
    slots = (SHAPES + ODD)[seed % (len(SHAPES) + len(ODD))]
    scoring = ({}, {"rec": 0.5}, {"rec": 0.0}, {"rec": 0.5, "bonus_rec_te": 0.5, "pass_td": 6})[seed % 4]
    means = {}

    def team(t):
        roster = []
        for i in range(size):
            pos = rng.choice(["QB", "RB", "RB", "WR", "WR", "TE", "K", "DEF", "LB", "rb", ""])
            name = f"T{t}P{i}" if rng.random() > 0.1 else f"T{t}P0"
            if rng.random() > 0.05:
                v = round(rng.uniform(2, {"QB": 24, "RB": 20, "WR": 20, "TE": 15}.get(pos.upper(), 10)),
                          rng.choice([0, 1, 2]))
                if rng.random() < 0.15:
                    v = round(rng.uniform(-4, -0.1), 1)
                means[name] = {"position": pos.upper() or "WR", "fp_ppr": v, "_games": rng.choice([1, 6, 13]),
                               "receptions": round(rng.uniform(0, 6), 1)}
            roster.append({"player": name, "position": pos, "starting": rng.random() < 0.4})
        return roster

    return team(0), {"One": team(1), "Two": team(2)}, slots, scoring, means


def test_a_total_read_off_a_count_is_the_lineups_own():
    """Every deal is judged on this number, so it is held on its own: any roster, any seats, to the hundredth."""
    seen = set()
    for seed in range(700):
        mine, _rosters, slots, scoring, means = _odd_league(seed, seed % 15)
        read, total = ft._seating(slots, scoring, means)
        got, want = total(sorted(map(read, mine))), fl.lineup(mine, slots, scoring, means)["total"]
        assert got == round(100 * want), (seed, slots, got, want, mine)
        seen.add(got)
    assert len(seen) > 500, f"only {len(seen)} different totals: the rosters are not saying much"


def test_the_odd_leagues_trades_are_the_full_searchs_too():
    compared = 0
    # Rosters of seven for the number of deals; of four and five, where few men sit out and the best deals differ.
    for seed, size in [(n, 7) for n in range(36)] + [(n, 4 + n % 2) for n in range(200)]:
        mine, rosters, slots, scoring, means = _odd_league(seed, size)
        every = _full_search(mine, rosters, slots, scoring, means)
        for per_team in (1, 2, ft.PER_TEAM, 5, 500):
            got = ft.generate(mine, rosters, slots, scoring, means, per_team=per_team)
            want = _top(every, per_team)
            assert _seen(got) == _seen(want), (seed, size, per_team, _seen(got)[:4], _seen(want)[:4])
            compared += len(want)
    assert compared > 500, f"only {compared} deals compared: the leagues are not making trades"


def test_few_deals_are_scored():
    """Every deal is ruled on, and few need a lineup worked out: the rest cannot reach the three already found."""
    mine, rosters, slots, scoring, means = _league(3, 24)
    theirs = rosters["Rival"]
    deals = (sum(len(list(combinations(mine, k))) for k in (1, 2))
             * sum(len(list(combinations(theirs, k))) for k in (1, 2)))
    asked, real = [0], ft._seating

    def counted(*a):
        read, total = real(*a)

        def one(pairs):
            asked[0] += 1
            return total(pairs)
        return read, one

    ft._seating = counted
    try:
        trades = ft.generate(mine, rosters, slots, scoring, means)
    finally:
        ft._seating = real
    assert trades, "the league makes no trades, so the count says nothing"
    # 44,100 deals. Measured: 7,741 totals, the ones asked once for each bundle among them.
    assert asked[0] < deals / 4, f"{asked[0]} totals for {deals} deals"


def test_the_labels_agree_with_the_numbers_beside_them():
    """The page prints two gains and the gap to a hundredth, so what it says of them has to be true of those: 14.9 each
    is even, 10.7 against 6.7 is the 4.0 that reads as a fleece, and a gain of 0.75 is enough."""
    def said(me, them):
        d = ft._deal([], [], me, them)
        return d["my_gain"], d["their_gain"], d["gap"], d["favours"], d["lopsided"], d["both_gain"]
    assert (100.1 + 14.9) - 100.1 != 14.9, "the sum this is about no longer leaves dust"
    assert said((100.1 + 14.9) - 100.1, 14.9) == (14.9, 14.9, 0.0, "even", False, True)
    assert 10.7 - 6.7 < 4.0
    assert said(10.7, 6.7) == (10.7, 6.7, 4.0, "me", True, True) and ft.LOPSIDED == 4.0
    assert said(6.7, 10.69) == (6.7, 10.69, 3.99, "them", False, True)
    assert said(0.7499999999, 5) == (0.75, 5, 4.25, "them", True, True) and ft.MIN_GAIN == 0.75
    assert said(0.74, 5)[-1] is False


def test_a_search_out_of_time_names_the_teams_it_did_not_reach():
    mine, rosters, slots, scoring, means = _league(8, 8)
    many = {name: rosters["Rival"] for name in ("Ann", "Bo", "Cy", "Di")}
    whole = ft.generate(mine, many, slots, scoring, means)
    assert whole.unsearched == [] and {t["with"] for t in whole} == set(many)
    assert "no trades were tried" not in ft.summary(whole)["acceptance_note"]
    clock, real = iter([0.0, 0.1, ft.SEARCH_SECONDS, ft.SEARCH_SECONDS + .01, ft.SEARCH_SECONDS + .02]), ft.time
    ft.time = SimpleNamespace(thread_time=lambda: next(clock))
    try:
        some = ft.generate(mine, many, slots, scoring, means)
    finally:
        ft.time = real
    assert {t["with"] for t in some} == {"Ann", "Bo"} and some.unsearched == ["Cy", "Di"], some.unsearched
    assert [t for t in whole if t["with"] in ("Ann", "Bo")] == list(some), "the teams reached keep their trades"
    said = ft.summary(some)["acceptance_note"]
    assert said.endswith("so no trades were tried with Cy and Di this time."), said[-120:]
    some.unsearched = ["Cy"]
    assert ft.summary(some)["acceptance_note"].endswith("tried with Cy this time.")
    some.unsearched = ["Bo", "Cy", "Di"]
    assert ft.summary(some)["acceptance_note"].endswith("tried with Bo, Cy and Di this time.")
    assert ft.summary([]) and "tried with" not in ft.summary([])["acceptance_note"], "a plain list says nothing of it"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
