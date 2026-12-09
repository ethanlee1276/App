"""The market's number for a played game: one answer for every audit read that judges against it (10 December 2026).

WHY. Five leagues' game rows carry no market. The basketball ingests (engine/sources/espnhoops, nbadata, nbaespn)
and the hockey and baseball results (engine/sources/nhldata, engine/ingest's MLB rows) store ``spread 0.0``, a
placeholder rather than a pick'em, and a ``total`` that is NULL, or on a baseball slate row whatever the slate held,
8.5 when no book posted one (engine/mlb/data_loader). H18's ratings read and the altitude read took the row's spread
as the market's, so every basketball, hockey and baseball game looked like a pick'em to them, and "ours beats the
market" there measured a team rating against zero: the 00w paste of 9 December 2026, "17 of 36 league-season reads
clear", every one of the 17 in those leagues, is withdrawn.

Only the football rows carry a published close: the NFL's from nflverse (spread_line, total_line), college's from
cfbfastR's line file and, for the season cfbfastR has not published yet, the build's own tape
(engine/lineledger.closes_into_games). Every other league's close is read off that tape, which the builds have
written since engine/lineledger shipped (engine/hoopscal.pregame_closes for the spread, engine/simclose.total_closes
for the total: the last price taken before the start, the sharp book's where it quoted), so it covers the seasons
the builds ran and none before. Hockey's puck line and baseball's run line sit at 1½ whatever the game: a spread
there says nothing about the margin, so those two leagues have a total and no spread.

Read-only (SELECTs only). Standard library only.
"""
from __future__ import annotations

#: Leagues whose game rows carry a published close.
ROW_LEAGUES = ("nfl", "cfb")
#: Leagues whose spread is a fixed 1½ line, never a margin.
FIXED_LINE = ("nhl", "mlb")


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _day(r: dict) -> str:
    """A played game's calendar day, the tape's key: the row's ``period`` for the leagues the tape is read for
    (their rows file the game under its date), else its ``date``."""
    for k in ("period", "date"):
        s = str(r.get(k) or "")[:10]
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            return s
    return ""


def market(conn, sport: str):
    """A function from a played game's row (``home``, ``away``, ``period`` or ``date``, ``spread``, ``total``) to
    the market's ``(spread, total)``, the spread the home side's number; either is None where nothing is stored."""
    if sport in ROW_LEAGUES:
        def from_row(r: dict) -> tuple:
            sp, tot = _num(r.get("spread")), _num(r.get("total"))
            return sp, (tot if tot and tot > 0 else None)
        return from_row
    from .hoopscal import pregame_closes
    from .simclose import total_closes
    spreads = {} if sport in FIXED_LINE else pregame_closes(conn, sport)
    totals = total_closes(conn, sport)

    def from_tape(r: dict) -> tuple:
        key = (_day(r), r.get("home"), r.get("away"))
        sp = _num((spreads.get(key) or {}).get("spread"))
        tot = _num(totals.get(key))
        return sp, (tot if tot and tot > 0 else None)
    return from_tape


def source(sport: str) -> str:
    """Where a league's market number comes from, in a report's words."""
    if sport in ROW_LEAGUES:
        return "the game row's published close"
    if sport in FIXED_LINE:
        return "the build tape's closing total (no spread: its line sits at 1½ whatever the game)"
    return "the build tape's closes (only the seasons the builds ran)"
