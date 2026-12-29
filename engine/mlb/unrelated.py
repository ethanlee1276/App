"""Baseball bets that have nothing to do with each other, for a game short of its three parlays (29 December 2026).

WHY. A ticket never carries one leg that likes a game of many runs beside one that likes few (engine/gameparlays.
script_need). In football that is right: both quarterbacks live off the same scoreboard. In baseball a hitter's over and
another hitter's under were treated the same way, so a game could hold ten good bets and still make one three-leg parlay.
Built from a real August slate, 5 of 15 games came up short.

MEASURED, 262,386 starting hitters' games, 2021 to 2026, each against how often a man in his place in the order does it
(how closely two men's results move together, where 1 is always and 0 is not at all):

    a hit or more, two hitters on opposite teams      0.002
    two bases or more, opposite teams                 0.002
    a hit or more, two teammates                      0.041
    two bases or more, two teammates                  0.043
    a starter's strikeouts with his own team's hits   0.005
    a starter's strikeouts with the other team's hits -0.068   (left alone: that one is real)

So one hitter over and another under are as good as strangers, and the ticket's chance is the legs' chances multiplied.
For two teammates, one over and one under, it is about one point in a hundred under that.

WHAT IT DOES, when switched on: only for a game still short of its three after every other fill, never in place of a
ticket the game already has.

THE RECORD. Last season's own picks, 25 July to 27 September, put through the site's own ticket maker (615 games; the
record holds the picks we wrote down, posted or not, not every price, so more games come up short here than would live):

    three-leg   games with all three 239 -> 362   349 added, hit 24.1% (needed 23.0), +13.1u, +3.8% a ticket (+/- 12.8)
                25 July to 31 August -9.0%, September +54.5%
    two-leg     games with all three 355 -> 465   260 added, hit 41.9% (needed 39.3), +21.0u, +8.1% a ticket (+/- 10.4)
                25 July to 31 August +0.3%, September +35.2%

Worked out again apart, with other code, on all of the same picks (616 games): three-leg games with all three 240 -> 365,
358 added, hit 23.5% (needed 22.9), +5.6u (+1.6%, +/- 12.7), -11.3% to 31 August and +54.5% in September; two-leg
358 -> 468, 257 added, hit 42.8% (needed 39.2), +27.3u (+10.6%, +/- 10.5).

Level money, near enough: what it buys is a full card, not an edge. No ticket the game already had was moved.

OFF until the owner says yes (which tickets post is the owner's decision): QB_MLB_MIXED_BATS=on turns it on.
"""
from __future__ import annotations

import itertools
import os

ENV = "QB_MLB_MIXED_BATS"
BATS = ("hits", "total_bases", "home_runs", "runs", "rbis", "hits_runs_rbis", "singles", "doubles")
KS = ("strikeouts", "pitcher_strikeouts")
SAID = ("One hitter over and one under in the same game: over six seasons two hitters' nights had almost nothing to do "
        "with each other, so each leg stands on its own")
#: …and when what is parted is a starter's strikeouts and his own side's bats, every hitter on the same side of his line.
SAID_K = ("A starter's strikeouts beside his own team's hitters: over six seasons the two had almost nothing to do with "
          "each other, so each leg stands on its own")


def on(sport: str) -> bool:
    return str(sport or "").lower() == "mlb" and os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def strangers(a: dict, b: dict) -> bool:
    """Two legs the points rule parts that the box scores say are unrelated: two different hitters, or a starter's
    strikeouts and his own team's hitter."""
    if not a.get("player") or a.get("player") == b.get("player"):
        return False
    ma, mb = str(a.get("market") or "").lower(), str(b.get("market") or "").lower()
    if ma in BATS and mb in BATS:
        return True
    return (ma in KS and mb in BATS or mb in KS and ma in BATS) and bool(a.get("team")) and a.get("team") == b.get("team")


def memo(legs: list, game: dict | None, held: dict | None = None) -> dict:
    """``held`` (engine/gameparlays.ticket's pair notes) with every pair of ``legs`` the points rule parts and the box
    scores do not marked as fitting, at no correlation."""
    from .. import gameparlays as G
    out = dict(held or {})
    need = [G.script_need(l, game)["points"] for l in legs]
    for (i, a), (j, b) in itertools.combinations(enumerate(legs), 2):
        if need[i] * need[j] < 0 and strangers(a, b):
            for x, y in ((a, b), (b, a)):
                out[(G._leg_id(x), G._leg_id(y))] = (True, 0.0, "", "")
    return out


def mixed(t: dict, game: dict | None) -> bool:
    """Does this ticket hold two legs wanting opposite kinds of game?"""
    from .. import gameparlays as G
    return len({n for n in (G.script_need(l, game)["points"] for l in t.get("legs") or []) if n}) > 1


def said(t: dict) -> str:
    """Which of the two sentences is true of this ticket."""
    bats = {str(l.get("side") or "").upper() for l in t.get("legs") or [] if str(l.get("market") or "").lower() in BATS}
    return SAID if len(bats) > 1 else SAID_K


def say(t: dict, game: dict | None) -> dict:
    """A mixed ticket says so, and claims no one kind of game: its legs do not share one."""
    if mixed(t, game):
        t["script"], t["script_chance"], t["need_points"], t["fill"] = "any script: each leg stands on its own", None, 0, "mixed"
    return t
