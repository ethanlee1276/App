"""A NORMAL NIGHT (30 December 2026): how many of a night's parlays land when our chances are right.

The owner's parlays lost 72, 54 and 56 units on the three nights to 28 December, and nothing on the site said beforehand
that about 7 in 10 of them lose on a normal night. The Record says it now for every night that is over (``span`` on the
journal, parlayledger.ticket_calendar) and the Parlays page before the games (js/bestparlays.js bpNightSpan, the same sum
on the board in the page, held to this one by tests/test_a_normal_night_is_said_before_and_after.py).

THE SUM is arithmetic, no simulation. What we said is the parlays' own chances added up. How far a night strays from it
is each parlay's own luck, c x (1 - c), and what parlays that share a bet add: they land and miss together, so for each
pair that shares one, twice what the chance of both is over the product of the two. A pair's chance of both is that
product over the chance of the bets they share (each is paid for once), never more than either parlay's own.

HOW WIDE, MEASURED. On the 42 nights of 20 parlays or more from 16 November to 28 December 2026 (6,910 graded parlays)
the plain spread held 32, where 8 in 10 is 34; legs of one game move together in more ways than sharing a bet. Times
WIDER it held 35: 20 of 22 to 8 December and 15 of 20 after, 3 nights worse and 4 better, and 74 of 87 nights of one
league. WIDER was chosen on those same nights, so the Record prints its own running count beside the picture.

Reads nothing, posts nothing, changes no pick: arithmetic on the parlays it is handed.
"""
from __future__ import annotations

import itertools
import math

#: Half of an 8 in 10 range, in spreads of a bell curve.
EIGHT_IN_TEN = 1.2816
#: How much wider than the sum a real night is (the module's note: 35 of 42 nights held, 32 without it).
WIDER = 1.2
#: Under this many parlays a night says what we expected and no range: at 11 parlays it would read "0 to 6".
MIN_FOR_RANGE = 20


def _whole(x: float) -> int:
    """Rounded half up, as the page's Math.round does, so the two print one number."""
    return int(math.floor(x + 0.5))


def sums(tickets) -> tuple:
    """``(what we said, the square of its spread)`` over ``tickets``, each ``(our chance of it, [(bet, our chance of the
    bet), ...])``. A bet is any key two parlays on the same bet share; one with no chance of its own takes its parlay's,
    spread evenly over its bets. Two leagues share no bet, so theirs add up to the night's."""
    chances = [float(c) for c, _ in tickets]
    on: dict = {}                                            # bet: the parlays on it, and each one's chance of it
    for i, (_, bets) in enumerate(tickets):
        bets = dict(bets)
        for bet, p in bets.items():
            on.setdefault(bet, []).append((i, float(p) if p else chances[i] ** (1.0 / len(bets))))
    both: dict = {}                                          # a pair of parlays: the chance of every bet they share
    for held in on.values():
        if len(held) > 1:
            p = math.fsum(x for _, x in held) / len(held)
            for (a, _), (b, _) in itertools.combinations(held, 2):
                both[a, b] = both.get((a, b), 1.0) * p
    spread = math.fsum(c * (1.0 - c) for c in chances)
    for (a, b), p in both.items():
        one, two = chances[a], chances[b]
        spread += 2.0 * (min(one * two / p, one, two) - one * two)
    return math.fsum(chances), spread


def band(n: int, said: float, spread: float) -> dict:
    """``{"n", "said"}`` for a night of ``n`` parlays, and from MIN_FOR_RANGE of them ``lo`` and ``hi``, the counts 8
    nights in 10 should land between."""
    out = {"n": n, "said": round(said, 2)}
    if n < MIN_FOR_RANGE:
        return out
    half = EIGHT_IN_TEN * WIDER * math.sqrt(spread)
    return dict(out, lo=max(0, _whole(said - half)), hi=min(n, _whole(said + half)))


def span(tickets) -> dict:
    """One night's ``tickets`` (`sums`) as the page says them (`band`)."""
    return band(len(tickets), *sums(tickets))
