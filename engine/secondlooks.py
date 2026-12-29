"""EVERY LEAGUE'S SECOND LOOK, asked in one place (29 December 2026).

The NBA has had one since 28 December (engine/nba/secondlook): a man's numbers tonight from the box scores alone, never a
price; a bet neither of its two numbers backs at its price rides no parlay and is no pick of a report. The owner, the day
after: "NBA, college football, NHL, MLB, they all need to be focused on more ... invent more things". Another league's look
is a file of its own (`MODULES`); the parlays and the reports ask here and never name a league.

What such a file must have:
  * ``KEY``: where its build leaves tonight's numbers on the board, `KEY` below; an underscore key, so it is dropped at the
    publish (engine/gate);
  * ``on()``: its own switch. Off until a replay on the record says it helps and the owner has said yes;
  * ``votes(table, bet)``: how many of its numbers put the bet at or above what its price needs, or None where it has
    nothing to say (a man it does not know, a market it does not read, no price);
  * ``refuses(table, bet)``: whether the bet is to be left out.
A league whose file is not there has no look, and nothing of its is refused.
"""
from __future__ import annotations

import importlib

KEY = "_second_look"

#: Where each league's look is, or will be.
MODULES = {"nba": "engine.nba.secondlook", "nhl": "engine.nhl.secondlook", "nfl": "engine.nfl.secondlook",
           "cfb": "engine.cfb.secondlook", "cbb": "engine.cbbsecondlook", "mlb": "engine.mlb.secondlook"}


def module(sport: str):
    """The league's own look, or None where it has none. A file that is there and does not load is a fault, and raises."""
    name = MODULES.get(str(sport or "").lower())
    if not name:
        return None
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        return None


def tonight(board: dict | None, sport: str) -> dict | None:
    """What the league's look said for tonight, as the build left it on this board and marked with its league; or None: a
    league without one, the look switched off, none made, or one another league made."""
    sp, got = str(sport or "").lower(), (board or {}).get(KEY)
    if not (isinstance(got, dict) and got.get("men")) or got.setdefault("sport", sp) != sp:
        return None
    look = module(sp)
    return got if look is not None and look.on() else None


def votes(table: dict | None, bet: dict) -> int | None:
    """How many of the look's numbers back this bet at its price (`tonight`'s table), or None: nothing to say."""
    look = module((table or {}).get("sport") or "")
    return look.votes(table, bet) if look is not None else None


def says(table: dict | None, bet: dict) -> tuple | None:
    """(the best chance any of the look's numbers gives this bet, what its price needs), or None: a league whose file does
    not say its chances (``_read``), or a bet it has nothing to say of. For the reader (engine/leftoff); no pick asks."""
    read = getattr(module((table or {}).get("sport") or ""), "_read", None)
    got = read(table, bet) if read is not None else None
    return None if not got or not got[0] else (max(got[0]), got[1])


def refuses(table: dict | None, bet: dict) -> bool:
    """Whether the league's look leaves this bet out (`tonight`'s table). False with no table."""
    look = module((table or {}).get("sport") or "")
    return bool(look is not None and look.refuses(table, bet))
