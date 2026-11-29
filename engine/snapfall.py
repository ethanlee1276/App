"""A receiver's or tight end's snap share, fallen: catches and receiving yards come in under form the next game
(step AJL, 29 November 2026); and a back's, moved either way: carries follow it (step AJM, the same day).

Ethan, 29 November 2026: "ok keep going and work harder and do more ideas like i was saying" — better player prop
picks. A receiver's role moves the way a back's does (engine/roletrend, step AJD): a game on fewer snaps (a smaller
part, a game the player left early) says more about the next game than the form believes, because the form weighs
it as one game among several.

WHAT WAS MEASURED, before anything was built (snapfallfit.py, every receiver's and tight end's game 2017-2026 from
the fourth game, on the board's base: form, last season where engine/carry pulls it, the defence step, and the
questionable-tag cut engine/playinghurt takes, so a player who left the last game hurt and is listed this week is not
cut twice for one thing):

  * A receiver or tight end whose share of the offense's snaps in the last game fell FALL (15 points) or more below
    the mean of the three games before came in under the base by more than the average game did (MEASURED, of the
    average game): catches 0.933, receiving yards 0.916, over 1,601 and 1,702 games. A first read found it further
    under after a game the player left early (under half the snaps) than after a full game on fewer snaps.
  * The cut each market takes (MULT) is what a fall adds to the average game: sized by the house's one-standard-error
    rule on three of 2022-2025 against what all the games made of the base there (the level the board's calibration
    answers), and scored on the fourth. No held-out season came out worse (receiving yards' 2023 fold chose no cut),
    and the unseen seasons (2017-2021, 2026) better in five of six in each (catches' 2020 and receiving yards' 2026
    the other way by a little). The fall was read at 10, 15 and 20 points: at 10 one held-out season came out worse,
    at 15 and 20 both markets passed, and 15 is used.
  * Left alone: a rise of 15 points or more (1.07 of an ordinary game, but the rule sized no lift in any season), and
    a first game back after two or more of the club's games missed, which is engine/firstback's (the last game before
    an absence is often the one the player got hurt in) and was left out of the fit.
  * OUR OWN PICKS, 2026: overs on a receiver's or tight end's catches or receiving yards after a fall that size went
    18-15 (55% where we said 64%, -17% at flat stakes; the overs after a level game -8%), and unders 16-10.

A BACK'S CARRIES AFTER A RISE (step AJM, snapfallfit.py's second and third rules, the same base, the same games
left out). engine/roletrend (step AJD) found carries follow a back's snap move in all ten seasons and held Most Likely
picks against it; the number did not move, so every other list kept making those picks. Measured against the average
game, a rise of 15 points or more ran 1.126 of one (885 games), more carries than the base in all ten seasons; the
one-standard-error rule sized ×1.04 (CARRIES), every held-out season better and every unseen one too. A fall of 10
points or more ran 0.924 (1,141 games), fewer in all ten seasons, but the 2025 fold came out worse, so a fall stays
with engine/roletrend's Most Likely hold and moves no number (CARRIES_FALL_READ is the size read). A back's rushing
yards and catches showed nothing the rule would size and are left alone.
  * OUR OWN PICKS, 2026: carries unders after a rise of 15 points or more went 5-16 (24% where we said 56%), Edge and
    Most Likely alike; carries overs after a fall of 10 or more 3-15 (the Most Likely board holds those).

WHAT IT DOES: the NFL build reads the season's snap counts (already read for the short-line and backs' role steps)
and puts each club's receivers', tight ends' and backs' moves on each game (``stamp``). In the projection's lineup
step (engine/projection, outside the hand-tuned cap, beside the other measured lineup steps) a receiver's fall of
FALL or more takes MULT off catches and receiving yards, and a back's carries take CARRIES the way the move went,
with a reason line on the card. Off without a deploy: ``sudo ./deploy/setenv.sh QB_SNAP_FALL off`` (both).

Standard library only.
"""
from __future__ import annotations

#: The multiplier each measured market takes (snapfallfit.py: 1 + the cut fitted on 2022-2025, against the average game).
MULT = {"receptions": 0.97, "rec_yds": 0.98}
#: What the fit found, said on the card: actual over the base after a fall, as a share of the average game, 2017-2026.
MEASURED = {"receptions": 0.933, "rec_yds": 0.916}
#: A fall: the last game's share of the snaps at least this far under the mean of the three before.
FALL = 0.15
#: The positions read.
POSITIONS = frozenset({"WR", "TE"})
#: A BACK'S CARRIES (step AJM): (the move at least this far, the multiplier), the way the bar passed; a rise only.
BACKS = frozenset({"RB", "HB", "FB"})
CARRIES = {"rise": (0.15, 1.04)}
#: The fall read and not priced (it failed 2025): engine/roletrend's Most Likely hold answers it.
CARRIES_FALL_READ = 0.10
#: What the fit found, said on the card: carries after the move, as a share of the average game, 2017-2026.
CARRIES_MEASURED = {"rise": 1.126, "fall": 0.924}
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_SNAP_FALL off``.
HOLD_ENV = "QB_SNAP_FALL"
#: The words a market takes on the card.
WORDS = {"receptions": "catches", "rec_yds": "receiving yards"}


def on() -> bool:
    """The cut is on unless QB_SNAP_FALL says off."""
    import os
    return os.environ.get(HOLD_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def stamp(games, snap_rows, before_week: int) -> int:
    """Put each club's receivers', tight ends' and backs' snap moves on each game (``game.snap_moves``, ``{club:
    {folded name: {"last", "before", "move"}}}``, engine/roletrend.moves); returns how many moved far enough to be
    priced (a receiver's fall of FALL, a back's move past CARRIES)."""
    from .roletrend import _team, moves
    table = moves(snap_rows, before_week=before_week, positions=POSITIONS)
    backs = moves(snap_rows, before_week=before_week, positions=BACKS)
    by_club: dict = {}
    for (club, name), got in list(table.items()) + list(backs.items()):
        by_club.setdefault(club, {})[name] = got
    for g in games or []:
        g.snap_moves = {t: by_club.get(_team(t)) or {} for t in (g.home, g.away)}
    return (sum(1 for got in table.values() if got["move"] < -FALL)
            + sum(1 for got in backs.values() if _carries_way(got["move"])))


def _carries_way(move) -> str:
    """"fall" or "rise" when a back's move reaches CARRIES that way, else ""."""
    m = float(move)
    if "fall" in CARRIES and m <= -CARRIES["fall"][0] - 1e-9:
        return "fall"
    if "rise" in CARRIES and m >= CARRIES["rise"][0] + 1e-9:
        return "rise"
    return ""


def move_of(prop, game) -> dict | None:
    """The player's move going into tonight (``{"last", "before", "move"}``), or None."""
    from .roletrend import _name
    club = (getattr(game, "snap_moves", None) or {}).get(getattr(prop, "team", "")) or {}
    return club.get(_name(getattr(prop, "player", "")))


def effect(prop, game, sport: str = "nfl") -> tuple:
    """(multiplier, reason) for one prop: MULT for an NFL receiver's or tight end's catches or receiving yards after
    a fall of FALL or more, CARRIES for a back's carries after a rise past it, else (1.0, ""). A first game back after
    two or more missed games is engine/firstback's."""
    market = getattr(prop, "market", "")
    pos = str(getattr(prop, "position", "") or "").upper()
    if str(sport or "nfl") != "nfl" or not on():
        return 1.0, ""
    if market == "rush_att" and pos in BACKS:
        return _carries(prop, game)
    mult = MULT.get(market)
    if mult is None or pos not in POSITIONS:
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


def _carries(prop, game) -> tuple:
    """A back's carries after a move past CARRIES (step AJM: a rise)."""
    got = move_of(prop, game)
    way = _carries_way(got["move"]) if got else ""
    if not way:
        return 1.0, ""
    from .firstback import MIN_MISSED, games_missed
    if len(games_missed(prop, game)) >= MIN_MISSED:
        return 1.0, ""
    mult = CARRIES[way][1]
    who = getattr(prop, "player", "") or "The player"
    share = CARRIES_MEASURED[way]
    how = (f"about {round((1 - share) * 100)}% under" if way == "fall" else f"about {round((share - 1) * 100)}% over")
    return mult, (f"Snap share {'fell' if way == 'fall' else 'rose'}: {who} played {float(got['last']):.0%} of the "
                  f"offense's snaps last game, {'down' if way == 'fall' else 'up'} from {float(got['before']):.0%} "
                  f"over the three before, and since 2017 backs after a {way} that size came in {how} their usual "
                  f"carries (measured) (×{mult:.2f})")
