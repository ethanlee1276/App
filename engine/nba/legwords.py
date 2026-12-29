"""THE REASON ON A BASKETBALL PICK FITS THE PICK (29 December 2026).

A report gives each pick the reasons its player's matchup read found, on the pick's side (gamereport.card_why,
gameparlays.why_lines). The read is one per man, whatever the bet: found on a rendered report on 29 December, a rebounds
over opened with "NYK allows the 2nd most points a game", and an under on steals was backed by "NYK is expected to score
only 104". The owner wants more kinds of bet on the NBA's reports, so each kind has to say its own reason:

  * ``own``: of a read's reasons, those about this bet. What a defense allows is said on a bet on that stat (a sum: any of
    its parts); a side's expected points, a man's share of the shots and a missing man's points, on scoring bets alone. His
    minutes, the pace, the schedule and a lopsided game bear on every kind.
  * ``recent``: how often his own last games landed on this side of this number, for every kind. A football card has said
    it since November off its game log; no basketball report carries one, but the board's row for the bet has his last games.

Words only: no number, pick or parlay moves. Standard library only.
"""
from __future__ import annotations

import re

#: Each market and the stats in it.
PARTS = {"pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "fg3m": ("fg3m",), "stl": ("stl",), "blk": ("blk",),
         "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast")}
#: The scan's word for a stat a defense allows (engine/nba/scan.LEAN_STATS).
WORDS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
#: The bets a side's scoring and a man's share of the shots bear on.
SCORING = {"pts", "ast", "fg3m"}
_ALLOWS = re.compile(r"\ballows .*\b(points|rebounds|assists|threes) a game\b")
_SCORING = re.compile(r"is expected to score|^Usage (?:up|down)\b|this player took \d+% of ")
#: His last games a line counts, and the ones it lists.
GAMES, LISTED, LEAST = 10, 5, 5


def about(market: str, text: str) -> bool:
    """Is this reason about a bet on ``market``? True for a market that is not basketball's."""
    parts = PARTS.get(str(market or "").lower())
    if not parts:
        return True
    m = _ALLOWS.search(str(text))
    if m:
        return WORDS[m.group(1)] in parts
    return not _SCORING.search(str(text)) or bool(SCORING & set(parts))


def own(market: str, lines) -> list:
    """The reasons in ``lines`` that are about a bet on ``market``, in their order."""
    return [x for x in lines or [] if x and about(market, x)]


def _n(v: float) -> str:
    return f"{v:g}"


def recent(row: dict, side: str) -> str:
    """"Under 1.5 in 8 of the last 10 games (last 5: 1, 0, 2, 1, 1)": the man's own last games against this number, newest
    first, off the board's row for the bet; "" where it carries fewer than LEAST."""
    if str((row or {}).get("market") or "").lower() not in PARTS or side not in ("OVER", "UNDER"):
        return ""
    try:
        line = float(row["line"])
        vals = [float(v) for v in row.get("recent_values") or []][:GAMES]
    except (KeyError, TypeError, ValueError):
        return ""
    if len(vals) < LEAST:
        return ""
    hit = sum(v > line if side == "OVER" else v < line for v in vals)
    return (f"{'Over' if side == 'OVER' else 'Under'} {_n(line)} in {hit} of the last {len(vals)} games "
            f"(last {min(LISTED, len(vals))}: {', '.join(_n(v) for v in vals[:LISTED])})")
