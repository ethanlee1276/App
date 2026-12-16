"""THE GAME'S VALUE PICKS: the bets a report names for their price, apart from its parlays' legs (16 December 2026).

The owner, 16 December 2026, on the NFL's and college football's reports: "if you want to bet just one certain game,
it feels like they do bad ... I feel like we should just focus more on making those reports better."

WHY. Since 3 December a game's picks are its parlays' legs (gamereport.PICKS_ARE_LEGS): the likeliest props, mostly
alternate lines priced -180 to -250, which a parlay needs and a single cannot carry. On the public record (the
receipts, read 16 December 2026 at 14:12Z, each pick at one flat stake):

    the report's picks   NFL       213-116, +0.1% a bet (329, 12 November to 14 December); our own chance sat under
                                   the price's break-even on 294 of them
                         college   305-224, -5.8% a bet (529, 17 November to 15 December); under it on 472
    the Edge book        NFL       419-382, +4.8% a bet (801, the whole season); 132-110, +11.5%, on the 242 of the
                                   reports' weeks
                         college   171-130, +8.7% a bet (301); 112-79, +12.1%, on the 191 of the reports' weeks

The Edge book's picks are props priced near even money (the NFL's middle price +100, college's -113), taken because
our number beats the line, and the reports carried 7 and 14 of them. Kept to two a game, the two with the most edge
(our chance less the price's break-even), the NFL's went 191-173, +6.8% a bet (364, the season's 193 games; each
pick's game read off the season's box scores) and 74-61, +11.9% (135) in the reports' weeks. College football's
averaged 1.3 a game, so two a game is nearly all of them.

WHAT A VALUE PICK IS. One of the game's Edge recommendations that the journal files in the Edge book itself (`book_of`:
the rules ledger.log_recommendations applies, so a pick the stake rule, a bench, the price cap or the record sends to
paper is not one, and a league whose Edge book is stopped has none), on a player the card does not already seat, at
most VALUE_MAX a game, the most edge first. The report shows them under its picks (gamereport.sec_card), apart from
them and never a parlay's leg; the record files them with the report's picks under their own label (reportbets
SOURCE_WORDS "Value pick"), so the Record's report book says how they do beside the legs.

OFF UNTIL THE OWNER SAYS YES (CLAUDE.md: a change to which tickets post needs the owner's OK first). QB_VALUE_PICK=on
turns it on in VALUE_SPORTS.

Standard library only. Every reader here never raises.
"""
from __future__ import annotations

import os

#: The switch: off until the owner says yes ("on", "1", "yes" or "true" turns it on).
ENV = "QB_VALUE_PICK"
#: The leagues whose reports name value picks: the two whose Edge book has made money all season (above).
VALUE_SPORTS = ("nfl", "cfb")
#: The most value picks a report names.
VALUE_MAX = 2
#: What a value pick's item on the card carries, so the record can tell it from a leg (reportbets.source_of).
GROUP = "value"
#: The book a value pick must journal to: the Edge book itself.
EDGE_BOOK = "main"


def on(sport) -> bool:
    """Value picks on this league's reports (QB_VALUE_PICK=on, in VALUE_SPORTS)."""
    return (str(sport or "").lower() in VALUE_SPORTS
            and os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true"))


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def need(odds):
    """The chance a bet at these American odds needs to break even, the book's cut left in; None for no price."""
    o = _f(odds)
    if o is None or abs(o) < 100:
        return None
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)


def chance(r: dict):
    """The chance the page shows for an Edge pick: its own ``model_prob`` where it has one, else its ``hit_prob``."""
    if not isinstance(r, dict):
        return None
    p = _f(r.get("model_prob"))
    return p if p is not None else _f(r.get("hit_prob"))


def edge(r: dict):
    """Our chance less the price's break-even (the Edge book's own measure); None without both."""
    p, n = chance(r), need((r or {}).get("odds")) if isinstance(r, dict) else None
    return None if p is None or n is None else p - n


def book_of(conn, r: dict, sport: str, likely=None, kick=None, category=None) -> str:
    """The book ledger.log_recommendations files this Edge recommendation in: "main" for the Edge book itself, else
    the paper, held or benched book its rules send it to, and "" where the journal passes it by. The same calls in the
    same order as the journal's props loop (a test holds the two together). ``category`` is the league's book before
    the per-pick rules (the journal works it out once a build; worked out here when not given)."""
    from . import ledger as L
    try:
        if L.journal_skip_reason(r, True, kick):
            return ""
        if L.record_held(r):
            return L.EDGE_HELD_CATEGORY
        if category is None:
            paper = str(L.get_cfg(conn, "paper_mode") or "0") == "1"
            category = L._edge_book(conn, sport, L.book_for(sport, paper))
        book = L.market_book(conn, L.edge_price_book(L.prop_book(category, sport, r.get("side", "OVER")),
                                                     r.get("odds", -110)), sport, r.get("market"))
        return L.shared_book(conn, book, sport, r, likely or set())
    except Exception:                                        # noqa: BLE001 — a book we cannot read names no value pick
        return ""


def _in_game(r: dict, teams) -> bool:
    """A player's pick in this game (gamereport._card_in_game's test for a prop)."""
    teams = set(teams or ())
    return r.get("team") in teams and (not r.get("opponent") or r.get("opponent") in teams)


def for_game(result: dict, teams, sport: str, seated=(), conn=None) -> list:
    """The game's value picks, the most edge first: its Edge recommendations (props with a real price) that the
    journal files in the Edge book, one a player, none on a player in ``seated`` (the card's), at most VALUE_MAX.
    Each a copy of the board's row with ``model_prob`` set to the chance the page shows. [] with the switch off, in
    another league, without a ledger, or on any fault."""
    if not on(sport) or not isinstance(result, dict):
        return []
    try:
        cands = [r for r in result.get("recommendations") or []
                 if isinstance(r, dict) and r.get("recommended") and r.get("player") and r.get("market")
                 and _in_game(r, teams) and chance(r) is not None and need(r.get("odds")) is not None
                 and str(r.get("book") or "").lower() != "proxy" and r.get("has_market") is not False]
        if not cands:
            return []
        from . import ledger as L
        from .stakeplan import likely_sides
        own = conn is None
        if own:
            conn = L.connect()
        try:
            likely = likely_sides(result.get("most_likely"))
            kick = L._kickoff_map(result)
            paper = str(L.get_cfg(conn, "paper_mode") or "0") == "1"
            category = L._edge_book(conn, sport, L.book_for(sport, paper))
            kept = [r for r in cands if book_of(conn, r, sport, likely, kick, category) == EDGE_BOOK]
        finally:
            if own:
                conn.close()
        seated = {str(x or "") for x in seated or ()}
        out, seen = [], set()
        for r in sorted(kept, key=lambda r: -(edge(r) or 0.0)):
            who = str(r.get("player") or "")
            if who in seen or who in seated:
                continue
            seen.add(who)
            out.append(dict(r, model_prob=round(chance(r), 4)))
            if len(out) == VALUE_MAX:
                break
        return out
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the value picks not read ({type(exc).__name__}: {exc}); the report names none")
        return []
