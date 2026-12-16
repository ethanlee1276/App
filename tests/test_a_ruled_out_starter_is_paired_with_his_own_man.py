"""Who comes out for whom in the desk's "Change these" list (2026-12-16).

The second fantasy review ran the pairing on 3,997 random lineups. Taking
the largest single move first wrote 112 rows that LOSE points ("start WR5
over TE0, -11.3" beside "start RB4 over WR1, +9.4", where RB4 over TE0 and
WR5 over WR1 are +9.4 and +0.8). In a superflex it sent the quarterback
coming in to replace a receiver while a tight end "replaced" the ruled-out
quarterback. `engine/fantasy_lineup.lineup` now chooses the pairing as a
whole (`_pairing`, the Hungarian method). The lineups below are ones the
review and the fix's own measurement printed. The last test runs random
lineups built the way the review built them.

Standard library only.
"""

import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from engine import fantasy_lineup as fl  # noqa: E402

SF = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"]
STD = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX"]


def _lineup(rows, slots):
    """rows: (name, position, PPR points, starting?)."""
    roster = [{"player": n, "position": p, "starting": s} for n, p, _, s in rows]
    means = {n: {"position": p, "fp_ppr": pts, "_games": 10} for n, p, pts, _ in rows}
    return fl.lineup(roster, slots, {}, means)


def _pairs(L):
    return {s["in"]: s["out"] for s in L["swaps"]}


def _every_pairing(n, k):
    """Each newcomer to a starter (each used once) or to no one."""
    def go(i, used):
        if i == n:
            yield ()
            return
        for j in [None] + [j for j in range(k) if j not in used]:
            for rest in go(i + 1, used | ({j} if j is not None else set())):
                yield (j,) + rest
    yield from go(0, frozenset())


def test_it_matches_trying_every_pairing():
    rng = random.Random(7)
    for _ in range(400):
        n, k = rng.randint(1, 5), rng.randint(0, 5)
        # Few distinct values, so ties are common, as they are on a roster.
        table = [[rng.choice([-3, 0, 0, 2, 5, 5, 9]) for _ in range(k + 1)] for _ in range(n)]

        def score(i, j):
            return table[i][k if j is None else j]

        got = fl._pairing(n, k, score)
        taken = [j for j in got if j is not None]
        assert len(taken) == len(set(taken)), (table, got)
        best = max(sum(score(i, c[i]) for i in range(n)) for c in _every_pairing(n, k))
        assert sum(score(i, got[i]) for i in range(n)) == best, (table, got)


def test_no_row_loses_points():
    # The review's first example: a three-slot superflex.
    L = _lineup([("TE0", "TE", 12.1, True), ("WR1", "WR", 0.0, True),
                 ("WR2", "WR", 0.0, False), ("RB3", "RB", 15.9, False),
                 ("RB4", "RB", 21.5, False), ("WR5", "WR", 0.8, False)],
                ["QB", "WR", "SUPER_FLEX"])
    assert _pairs(L) == {"RB4": "TE0", "WR5": "WR1"}, L["swaps"]
    assert sorted(s["gain"] for s in L["swaps"]) == [0.8, 9.4], L["swaps"]


def test_a_newcomer_worth_nothing_fills_an_empty_seat():
    # Standard slots, two seats empty. RB6 is in the best lineup only
    # because a running back's seat would otherwise stand empty; paired
    # with WR2 he was "start RB6 over WR2, -6.3".
    L = _lineup([("WR0", "WR", 1.7, True), ("TE1", "TE", 4.8, False),
                 ("WR2", "WR", 6.3, True), ("WR3", "WR", 14.9, True),
                 ("TE4", "TE", 6.7, False), ("QB5", "QB", 3.5, False),
                 ("RB6", "RB", 0.0, False), ("RB7", "RB", 3.7, True),
                 ("TE8", "TE", 17.2, False), ("WR9", "WR", 21.1, False),
                 ("QB10", "QB", 21.8, True)], STD)
    assert _pairs(L)["RB6"] is None, L["swaps"]
    assert all(s["gain"] >= 0 for s in L["swaps"]), L["swaps"]


def test_a_small_change_is_shown_small():
    # TE6 and TE4 come in for RB9 and QB0; both pairings add up to 23.3.
    # The one shown puts the big move (+22.6) apart from the marginal
    # one (+0.7), rather than two moves of 12.3 and 11.0.
    L = _lineup([("QB0", "QB", 12.9, True), ("RB1", "RB", 5.5, True),
                 ("TE2", "TE", 18.2, True), ("QB3", "QB", 0.0, False),
                 ("TE4", "TE", 13.6, False), ("QB5", "QB", 5.4, False),
                 ("TE6", "TE", 23.9, False), ("QB7", "QB", 23.3, True),
                 ("RB8", "RB", 5.7, True), ("RB9", "RB", 1.3, True),
                 ("WR10", "WR", 0.4, True)], SF)
    assert _pairs(L) == {"TE6": "RB9", "TE4": "QB0"}, L["swaps"]
    assert [s["gain"] for s in L["swaps"]] == [22.6, 0.7], L["swaps"]


def test_the_ruled_out_quarterback_gets_the_quarterback():
    # The review's second example: QB1 is ruled out, QB7 is on the bench.
    # The pushed pairing wrote "start TE4 over QB1" and "start QB7 over
    # WR2".
    L = _lineup([("RB0", "RB", 17.9, False), ("QB1", "QB", 0.0, True),
                 ("WR2", "WR", 0.0, True), ("TE3", "TE", 8.3, True),
                 ("TE4", "TE", 20.5, False), ("TE5", "TE", 9.3, False),
                 ("WR6", "WR", 3.3, False), ("QB7", "QB", 19.7, False),
                 ("RB8", "RB", 8.2, False), ("RB9", "RB", 5.0, False),
                 ("TE10", "TE", 4.9, True), ("WR11", "WR", 16.5, True),
                 ("RB12", "RB", 24.7, True), ("RB13", "RB", 14.9, True)], SF)
    assert _pairs(L)["QB7"] == "QB1", L["swaps"]


def test_with_two_coming_out_he_replaces_the_ruled_out_one():
    # QB2 (ruled out) and QB7 (1.1 points) both start; QB5 is the one
    # quarterback coming in. Either pairing adds up the same, so the
    # tie decides, and it must send him in for QB2.
    L = _lineup([("RB0", "RB", 24.5, True), ("TE1", "TE", 2.5, False),
                 ("QB2", "QB", 0.0, True), ("WR3", "WR", 1.9, False),
                 ("TE4", "TE", 23.5, False), ("QB5", "QB", 8.5, False),
                 ("TE6", "TE", 13.1, True), ("QB7", "QB", 1.1, True),
                 ("TE8", "TE", 18.5, False), ("TE9", "TE", 9.2, False),
                 ("WR10", "WR", 6.3, True), ("RB11", "RB", 20.3, False),
                 ("RB12", "RB", 15.5, False), ("RB13", "RB", 0.0, True),
                 ("WR14", "WR", 5.8, True)], SF)
    assert _pairs(L)["QB5"] == "QB2", L["swaps"]


#: Built as the review built them: five layouts, a random legal lineup set,
#: about one player in eight at 0.0 (ruled out).
LAYOUTS = [STD, SF,
           ["QB", "RB", "RB", "WRRB_FLEX", "WR", "WR", "REC_FLEX", "TE", "SUPER_FLEX", "FLEX"],
           ["QB", "WR", "FLEX"], ["QB", "WR", "SUPER_FLEX"]]


def test_every_starter_out_is_named_once_no_losing_row_no_quarterback_mixup():
    rng = random.Random(3)
    lineups = rows = 0
    for _ in range(4000):
        slots = rng.choice(LAYOUTS)
        players, pos_of, pts_of = [], {}, {}
        for i in range(rng.randint(len(slots), len(slots) + 7)):
            pos = rng.choice(["QB", "RB", "WR", "TE"])
            pts = round(rng.uniform(0, 25), 1)
            if rng.random() < 0.12:
                pts = 0.0
            players.append(f"{pos}{i}")
            pos_of[f"{pos}{i}"], pts_of[f"{pos}{i}"] = pos, pts
        pool, starting = players[:], set()
        rng.shuffle(pool)
        for s in slots:
            if rng.random() < 0.05:
                continue
            can = [p for p in pool if p not in starting and fl._eligible(s, pos_of[p])]
            if can:
                starting.add(rng.choice(can))
        L = _lineup([(p, pos_of[p], pts_of[p], p in starting) for p in players], slots)
        if L["current"] is None:
            continue
        lineups += 1
        outs = [s["out"] for s in L["swaps"] if s["out"]]
        assert len(outs) == len(set(outs)), L["swaps"]
        # Every starter who is not in the best lineup is named on a row.
        best = {s["player"] for s in L["starters"] if s["player"]}
        have = set(L["current"]["players"])
        assert set(outs) == have - best, L["swaps"]
        for s in L["swaps"]:
            rows += 1
            assert s["gain"] >= 0, L["swaps"]

        def ruled_out_qb(name):
            return name and pos_of[name] == "QB" and pts_of[name] == 0.0
        mixed = [s for s in L["swaps"] if ruled_out_qb(s["out"]) and pos_of[s["in"]] != "QB"]
        elsewhere = [s for s in L["swaps"] if pos_of[s["in"]] == "QB" and not ruled_out_qb(s["out"])]
        assert not (mixed and elsewhere), L["swaps"]
    # The same draws as the fix's measurement (seed 3): 3,996 lineups
    # with a lineup set, 7,629 rows.
    assert (lineups, rows) == (3996, 7629), (lineups, rows)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
