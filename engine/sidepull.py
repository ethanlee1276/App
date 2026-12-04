"""Our chance, pulled partway toward even where the record says it runs high (step AJB, 29 November 2026).

Ethan's answer to decision 2's test, 29 November: "1 and 2 yes". The test read every graded pick the public Record
lists and moved our chance for the side we picked toward even money (where a main line sits), a quarter of the way
at 25%, in probit units (``Phi((1 - k) * Phi^-1(p))``), to see whether the moved number fits what happened better:

  * NFL yardage UNDERS (receiving, rushing, passing, rushing plus receiving; Edge, 223 graded picks) said 57.4% and
    hit 52.5%. Moving them 20-30% fit better at every step and would have dropped about 130-150 picks that lost about
    4 units together, the rest about even.
  * College PASSING YARDS, both sides (Edge, 206 picks) said 59.2% and hit 54.9%; a 30-40% move fit better and would
    have dropped picks that lost about 1.7-2.5 units. Most Likely's (76) said 65.3% and hit 60.5%.
  * Not moved, because the test said not to: NBA points overs (151 picks, 56.7% said, 56.3% hit, worse moved), NFL
    yardage overs (588, 64.6% said, 62.2% hit, the units no better moved), Most Likely's NFL yardage overs (447,
    65.3% said, 65.5% hit).

So 25% for those groups only, applied to the side we picked AFTER it is picked (it never turns an over into an
under: a correction that changed sides would be a different model), on every board that says a chance for it: the
Edge card (engine/betting.evaluate_prop, after the selection haircut) and Most Likely (engine/likely, where it prices
a number with its own fit rather than taking the Edge card's already-moved one). The Record's side rows (step AIX)
say whether it holds.
"""
from __future__ import annotations

import functools as _functools
import inspect as _inspect
from contextlib import contextmanager as _contextmanager
from contextvars import ContextVar as _ContextVar
from statistics import NormalDist

_N = NormalDist()

#: (sport, market, side) -> how far toward even: 0.25 is a quarter of the way, in probit units.
PULL = {
    ("nfl", "rec_yds", "UNDER"): 0.25,
    ("nfl", "rush_yds", "UNDER"): 0.25,
    ("nfl", "pass_yds", "UNDER"): 0.25,
    ("nfl", "rush_rec_yds", "UNDER"): 0.25,
    ("cfb", "pass_yds", "OVER"): 0.25,
    ("cfb", "pass_yds", "UNDER"): 0.25,
}


def pull_for(sport, market, side) -> float:
    """How far this side's chance moves toward even (0.0 for every group the test did not move)."""
    s = str(side or "").strip().upper()
    s = "UNDER" if s in ("UNDER", "U", "NO") else "OVER" if s in ("OVER", "O", "YES") else s
    return PULL.get((str(sport or "").lower(), str(market or "").lower(), s), 0.0)


def pulled(sport, market, side, p):
    """``p`` (the chance of ``side``) moved toward even by this group's pull; ``p`` unchanged elsewhere, or when it
    is not a number. Never crosses 50%, so the side it is the chance of stays the likelier one if it was."""
    k = pull_for(sport, market, side)
    if not k:
        return p
    try:
        q = float(p)
    except (TypeError, ValueError):
        return p
    q = min(max(q, 1e-6), 1.0 - 1e-6)
    return _N.cdf((1.0 - k) * _N.inv_cdf(q))


# --- the league a Most Likely number is priced for -----------------------------------------------------------------
# engine/likely prices a number in helpers that are not told the league (the main line's shown chance, a rung of the
# ladder, a posted pick's chance today), so the board's own build says it once, here, for the thread it runs in:
# a ContextVar, so two leagues' boards built at once in two threads never read each other's.
_LEAGUE = _ContextVar("sidepull_league", default="")


@_contextmanager
def league(sport):
    """Price inside this block for ``sport`` (engine/likely's build, the input check's own loop)."""
    tok = _LEAGUE.set(str(sport or "").lower())
    try:
        yield
    finally:
        _LEAGUE.reset(tok)


def in_league(fn):
    """A function with a ``sport`` argument prices inside `league` of it (engine/likely.build and its doors)."""
    sig = _inspect.signature(fn)

    @_functools.wraps(fn)
    def inner(*a, **kw):
        try:
            b = sig.bind_partial(*a, **kw)
            sport = b.arguments.get("sport", sig.parameters["sport"].default)
        except (TypeError, KeyError):
            sport = _LEAGUE.get()
        with league(sport):
            return fn(*a, **kw)
    return inner


def pulled_here(market, side, p):
    """`pulled` for the league the caller is pricing in ("" outside any board: unchanged)."""
    return pulled(_LEAGUE.get(), market, side, p)
