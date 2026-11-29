"""A receiver's or tight end's snap share, fallen: catches and receiving yards come in under form the next game
(step AJL, 29 November 2026).

Ethan, 29 November 2026: "ok keep going and work harder and do more ideas like i was saying" — better player prop
picks. A receiver's role moves the way a back's does (engine/roletrend, step AJD): a game on fewer snaps (a smaller
part, a game the player left early) says more about the next game than the form believes, because the form weighs
it as one game among several.

WHAT WAS MEASURED, before anything was built (snapfallfit.py, every receiver's and tight end's game 2017-2026 from
the fourth game, on the board's base: form, last season where engine/carry pulls it, the defence step):

  * A receiver or tight end whose share of the offense's snaps in the last game fell FALL (15 points) or more below
    the mean of the three games before came in under the base by more than an ordinary game did (MEASURED, of an
    ordinary game): catches 0.921, receiving yards 0.901, over 1,601 and 1,702 games. A first read found it further
    under after a game the player left early (under half the snaps) than after a full game on fewer snaps.
  * The cut each market takes (MULT) is what a fall adds to an ordinary game: sized by the house's one-standard-error
    rule on three of 2022-2025 against what ordinary games made of the base there, and scored on the fourth. Every
    held-out season came out better in both markets, and the unseen seasons (2017-2021, 2026) better in five of six
    in each (catches' 2020 the other way by a hair, receiving yards' 2026). The fall was read at 10, 15 and 20
    points: at 10 one held-out season came out worse, at 15 and 20 both markets passed, and 15 is used.
  * Left alone: a rise of 15 points or more (1.07 of an ordinary game, but the rule sized no lift in any season), and
    a first game back after two or more of the club's games missed, which is engine/firstback's (the last game before
    an absence is often the one the player got hurt in) and was left out of the fit.
  * OUR OWN PICKS, 2026: overs on a receiver's or tight end's catches or receiving yards after a fall that size went
    18-15 (55% where we said 64%, -17% at flat stakes; the overs after a level game -8%), and unders 16-10.

WHAT IT DOES: the NFL build reads the season's snap counts (already read for the short-line and backs' role steps)
and puts each club's receivers' and tight ends' moves on each game (``stamp``). In the projection's lineup step
(engine/projection, outside the hand-tuned cap, beside the other measured lineup steps) a fall of FALL or more takes
MULT off catches and receiving yards, with a reason line on the card. Off without a deploy:
``sudo ./deploy/setenv.sh QB_SNAP_FALL off``.

Standard library only.
"""
from __future__ import annotations

#: The multiplier each measured market takes (snapfallfit.py: 1 + the cut fitted on 2022-2025, against an ordinary game).
MULT = {"receptions": 0.96, "rec_yds": 0.97}
#: What the fit found, said on the card: actual over the base after a fall, as a share of an ordinary game, 2017-2026.
MEASURED = {"receptions": 0.921, "rec_yds": 0.901}
#: A fall: the last game's share of the snaps at least this far under the mean of the three before.
FALL = 0.15
#: The positions read.
POSITIONS = frozenset({"WR", "TE"})
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_SNAP_FALL off``.
HOLD_ENV = "QB_SNAP_FALL"
#: The words a market takes on the card.
WORDS = {"receptions": "catches", "rec_yds": "receiving yards"}


def on() -> bool:
    """The cut is on unless QB_SNAP_FALL says off."""
    import os
    return os.environ.get(HOLD_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def stamp(games, snap_rows, before_week: int) -> int:
    """Put each club's receivers' and tight ends' snap moves on each game (``game.snap_moves``, ``{club: {folded
    name: {"last", "before", "move"}}}``, engine/roletrend.moves); returns how many fell FALL or more."""
    from .roletrend import _team, moves
    table = moves(snap_rows, before_week=before_week, positions=POSITIONS)
    by_club: dict = {}
    for (club, name), got in table.items():
        by_club.setdefault(club, {})[name] = got
    for g in games or []:
        g.snap_moves = {t: by_club.get(_team(t)) or {} for t in (g.home, g.away)}
    return sum(1 for got in table.values() if got["move"] < -FALL)


def move_of(prop, game) -> dict | None:
    """The player's move going into tonight (``{"last", "before", "move"}``), or None."""
    from .roletrend import _name
    club = (getattr(game, "snap_moves", None) or {}).get(getattr(prop, "team", "")) or {}
    return club.get(_name(getattr(prop, "player", "")))


def effect(prop, game, sport: str = "nfl") -> tuple:
    """(multiplier, reason) for one prop: MULT for an NFL receiver's or tight end's catches or receiving yards after
    a fall of FALL or more, else (1.0, ""). A first game back after two or more missed games is engine/firstback's."""
    market = getattr(prop, "market", "")
    mult = MULT.get(market)
    if str(sport or "nfl") != "nfl" or not on() or mult is None:
        return 1.0, ""
    if str(getattr(prop, "position", "") or "").upper() not in POSITIONS:
        return 1.0, ""
    got = move_of(prop, game)
    if not got or float(got["move"]) >= -FALL:
        return 1.0, ""
    from .firstback import MIN_MISSED, games_missed
    if len(games_missed(prop, game)) >= MIN_MISSED:
        return 1.0, ""
    who = getattr(prop, "player", "") or "The player"
    gap = round((1 - MEASURED[market]) * 100)
    return mult, (f"Snap share fell: {who} played {float(got['last']):.0%} of the offense's snaps last game, down "
                  f"from {float(got['before']):.0%} over the three before, and since 2017 receivers and tight ends "
                  f"after a fall that size came in about {gap}% under their usual {WORDS[market]} (measured) "
                  f"(×{mult:.2f})")
