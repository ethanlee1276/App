"""A back's role, moving: no carries pick against a snap share that just jumped (step AJD, 29 November 2026).

Ethan, 29 November 2026: "create new ideas that could help select better picks, better player prop picks". A back's
role does not drift, it jumps: a new starter, a committee that tilts, a veteran phased out. The book moves his
carries line the week it happens; the board's base is his form, which takes weeks to believe a jump.

THE MOVE (`move_of`): his share of the offensive snaps in the last game he played, less his average over the three
games he played before it (nflverse's snap counts, which arrive the day after a game: knowable the week of the next).

WHAT WAS MEASURED, before anything was built:

  * HISTORY (roletrendfit.py, every back's carries game 2017-2026 from his fourth game, against the board's base:
    his form, his last season, the defence step). Backs whose share rose more than MOVE got more carries than the
    base in all ten seasons (×1.04 to ×1.18); backs whose share fell more than MOVE got fewer in all ten (×0.85 to
    ×0.99). A slope sized by the one-standard-error rule improved the held-out season in 2022, 2023 and 2024 and
    every unseen one (2017-2021, 2026: +0.5% to +2.1% of the squared error), and missed 2025 (-0.26%), the season
    whose effect was the weakest of the ten.
  * OUR OWN PICKS, 2026 (the public Record's graded NFL picks, read 29 November, split at MOVE as the history was,
    before the record was looked at): carries and rushing-yards picks AGAINST the move (an over on a share that fell,
    an under on one that rose) went 29-48 (38%, where we said 57%) for -11.5 units; carries alone 12-33 (27%, said
    54%) for -10.6; with the move or level they ran about even. Larger moves did worse (5-22 past 0.20). Rushing yards
    alone went 17-15 and receivers showed nothing, so only carries are held.

WHAT IT DOES: on the NFL's Most Likely board a carries pick against a move past MOVE comes off as a held-back pick
does (engine/likelyboard.held_reason): journaled under "held" and graded, so the record keeps judging the hold. A
pick already posted keeps its seat. Edge's carries picks were benched from stakes and parlays in step AEX. Off
without a deploy: ``sudo ./deploy/setenv.sh QB_ROLE_TREND_HOLD off``.

Standard library only.
"""
from __future__ import annotations

from collections import defaultdict

#: A move past this (a share of the snaps, either way) is a role that jumped.
MOVE = 0.10
#: The games before his last that the move is measured against.
BEFORE = 3
#: The markets the hold reaches, and the positions whose snaps are read.
MARKETS = ("rush_att",)
POSITIONS = frozenset({"RB", "HB", "FB"})

#: The record behind the hold (29 November 2026), said on the held pick.
RECORD = {"carries_against": (12, 33), "rushing_against": (29, 48)}
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_ROLE_TREND_HOLD off``.
HOLD_ENV = "QB_ROLE_TREND_HOLD"


def hold_on() -> bool:
    """The hold is on unless QB_ROLE_TREND_HOLD says off."""
    import os
    return os.environ.get(HOLD_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _team(t) -> str:
    from .divisions import canonical
    return canonical("nfl", str(t or ""))


def _name(n) -> str:
    from .sources.oddsapi import normalize_name
    return normalize_name(str(n or ""))


def moves(snap_rows, before_week: int | None = None, positions=None) -> dict:
    """``{(team, folded name): {"last", "before", "move"}}`` for every back (or every player at ``positions``,
    engine/snapfall's receivers and tight ends) with BEFORE + 1 games before ``before_week`` (every week when None):
    the share in the last of them, and the mean of the BEFORE before it."""
    keep = POSITIONS if positions is None else frozenset(str(x).upper() for x in positions)
    seen: dict = defaultdict(dict)
    for r in snap_rows or []:
        if str(r.get("game_type") or "REG") != "REG" or str(r.get("position") or "").upper() not in keep:
            continue
        try:
            wk = int(float(r.get("week") or 0))
            pct = float(r.get("offense_pct") or 0)
        except (TypeError, ValueError):
            continue
        if before_week is not None and wk >= before_week:
            continue
        seen[(_team(r.get("team")), _name(r.get("player")))][wk] = pct
    out = {}
    for key, by_week in seen.items():
        weeks = sorted(by_week)
        if len(weeks) < BEFORE + 1 or not key[1]:
            continue
        last = by_week[weeks[-1]]
        before = sum(by_week[w] for w in weeks[-(BEFORE + 1):-1]) / BEFORE
        out[key] = {"last": round(last, 3), "before": round(before, 3), "move": round(last - before, 3)}
    return out


def move_of(table: dict, team, name) -> float | None:
    """His move, or None when he has no four games in ``table`` (`moves`)."""
    got = (table or {}).get((_team(team), _name(name)))
    return None if got is None else float(got["move"])


def against(side, move) -> bool:
    """An over on a share that fell past MOVE, or an under on one that rose past it."""
    if move is None:
        return False
    s = str(side or "").strip().upper()
    return (s == "OVER" and move < -MOVE) or (s == "UNDER" and move > MOVE)


def hold_note(r: dict, table: dict) -> str | None:
    """Why this carries pick comes off the board, or None."""
    if not isinstance(r, dict) or str(r.get("market") or "") not in MARKETS or r.get("kind") == "game":
        return None
    got = (table or {}).get((_team(r.get("team")), _name(r.get("player"))))
    if not got or not against(r.get("side"), got["move"]):
        return None
    w, l = RECORD["carries_against"]
    way = "fell" if got["move"] < 0 else "rose"
    return (f"held back: the back's share of the snaps {way} from {got['before']:.0%} to {got['last']:.0%} last "
            f"game, and our carries picks against a move that size went {w}-{l} this season")


def stamp(rows: list, table: dict | None) -> int:
    """Mark each row the hold catches (``trend_hold``); a posted pick keeps its seat. Returns how many."""
    n = 0
    on = hold_on()
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        why = None if (r.get("locked") or not table or not on) else hold_note(r, table)
        if why:
            r["trend_hold"] = why
            n += 1
        else:
            r.pop("trend_hold", None)
    return n
