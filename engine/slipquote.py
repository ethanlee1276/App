"""A book's real price for a posted ticket, from a member's uploaded slip (the December audit's section 5, fix #5:
docs/PARLAY_AUDIT_2026-12.md).

THE PROBLEM. Every parlay and SGPX ticket on the Record is graded at our own take price (the legs' prices
multiplied, less an assumed same-game cut), because no feed we read carries a same-game parlay's price: only the
book knows it. Those units are not money. The owner can log a book's price on a ticket from the desk (S3,
POST /api/owner/quote), and the brief asks for the other source we already hold: the slips members upload to Ask.
The slip reader reads each slip's printed price for the whole ticket and its book (`slipgrade.clean_slip`:
``total_odds``, ``book``).

WHAT THIS DOES. On an upload, the posted ticket with exactly the slip's legs (each leg's player, market, side and
line; names compared as the odds feed compares them, `sources.oddsapi.normalize_name`), journaled in the last LOOKBACK_DAYS
and with no price logged yet, gets the slip's price through `parlayledger.record_quote` (which reopens a settled
ticket so the settle pass grades it at the book's price), its basis "slip" so a slip's price is told from the
owner's. Nothing about the member is kept: the price and the book only, on our own ticket's row.

WHAT IT REFUSES. A slip with no printed price or one leg; a price that is not a sportsbook's; no ticket with those
legs, or two from different days (the newest is taken only within one day); and a price further from the legs'
own prices multiplied than the band (MIN_RATIO to MAX_RATIO of the naive product): a misread "+125" for "+1250"
is worse than no price, because the by-book tax table cannot tell it is wrong. A price above the naive product is
a boost and is recorded, as the desk's is (`record_quote` says ``boosted``).

QB_SLIP_QUOTES=off turns it off. Never raises: an upload's grade never fails for this.
"""
from __future__ import annotations

import datetime as _dt
import os

SWITCH = "QB_SLIP_QUOTES"
LOOKBACK_DAYS = 3
MIN_RATIO = 0.40
MAX_RATIO = 1.25
#: The markets a scorer leg is: its line is 0.5 on our tickets, whatever a slip prints.
SCORER = ("anytime_td", "anytime_goal")
#: Display names for the main books (engine/gameparlays.MAIN_NAMES), so the tax table groups one book once.
BOOK_NAMES = {"fanduel": "FanDuel", "draftkings": "DraftKings", "betmgm": "BetMGM", "caesars": "Caesars",
              "espnbet": "ESPN BET", "fanatics": "Fanatics", "betrivers": "BetRivers", "hardrockbet": "Hard Rock Bet"}


def on() -> bool:
    return str(os.environ.get(SWITCH, "on")).strip().lower() not in ("0", "off", "false", "no")


def _name(s) -> str:
    from .sources.oddsapi import normalize_name
    try:
        return normalize_name(str(s or ""))
    except Exception:                                         # noqa: BLE001
        return str(s or "").strip().lower()


def leg_key(leg: dict) -> tuple | None:
    """``(name, market, SIDE, line)`` for a player leg, None for one this cannot match (a game leg, no name)."""
    market = str(leg.get("market") or "")
    who = _name(leg.get("player"))
    if not market or not who:
        return None
    try:
        line = 0.5 if market in SCORER else round(float(leg.get("line")), 2)
    except (TypeError, ValueError):
        return None
    return (who, market, str(leg.get("side") or "").strip().upper(), line)


def ticket_key(legs) -> tuple | None:
    keys = [leg_key(l) for l in legs or [] if isinstance(l, dict)]
    if len(keys) < 2 or any(k is None for k in keys):
        return None
    return tuple(sorted(keys))


def book_name(book) -> str:
    from .parlays import book_key
    k = book_key(book)
    return BOOK_NAMES.get(k, str(book or "").strip()[:40])


def match(conn, legs, now=None) -> dict | None:
    """The one posted ticket with exactly these legs and no price logged, journaled in the last LOOKBACK_DAYS:
    ``{"id", "naive", "ts"}``, or None."""
    key = ticket_key(legs)
    if key is None:
        return None
    now = now or _dt.datetime.utcnow()
    since = (now - _dt.timedelta(days=LOOKBACK_DAYS)).isoformat(timespec="seconds")
    cands = conn.execute("SELECT id, ts, naive_product_dec FROM parlays WHERE quoted_dec IS NULL AND n_legs=? "
                         "AND ts >= ? ORDER BY ts DESC", (len(key), since)).fetchall()
    found = []
    for c in cands:
        rows = conn.execute("SELECT player, market, side, line FROM parlay_legs WHERE parlay_id=?", (c[0],)).fetchall()
        mine = ticket_key([{"player": r[0], "market": r[1], "side": r[2], "line": r[3]} for r in rows])
        if mine == key:
            found.append({"id": c[0], "ts": str(c[1] or ""), "naive": c[2]})
    if not found:
        return None
    # The same legs on two days are two tickets; the newest is the slip's only when the other is a day older.
    if len(found) > 1 and found[0]["ts"][:10] == found[1]["ts"][:10]:
        return None
    return found[0]


def harvest(conn, slip: dict, now=None) -> dict | None:
    """Record ``slip``'s printed price on its posted ticket (`match`): `parlayledger.record_quote`'s answer with the
    ticket's id, or None when the slip, its price or its ticket does not qualify (the module's docstring)."""
    from . import parlayledger
    from .odds import american_to_decimal
    if not isinstance(slip, dict):
        return None
    try:
        total = int(slip.get("total_odds") or 0)
    except (TypeError, ValueError):
        return None
    legs = [l for l in slip.get("legs") or [] if isinstance(l, dict)]
    if abs(total) < 100 or len(legs) < 2:
        return None
    parlayledger.ensure_schema(conn)
    hit = match(conn, legs, now)
    if hit is None:
        return None
    naive = float(hit["naive"] or 0.0)
    dec = american_to_decimal(total)
    if naive and not (MIN_RATIO <= dec / naive <= MAX_RATIO):
        return None
    got = parlayledger.record_quote(conn, hit["id"], f"{total:+d}", book=book_name(slip.get("book")) or None,
                                    basis="slip")
    return dict(got, ticket=hit["id"])


def harvest_upload(slip: dict) -> dict | None:
    """The server's call on an upload (server._ask_slip): the journal opened, `harvest`, closed. Never raises."""
    if not on():
        return None
    try:
        from . import ledger
        conn = ledger.connect()
    except Exception:                                         # noqa: BLE001
        return None
    try:
        return harvest(conn, slip)
    except Exception:                                         # noqa: BLE001
        return None
    finally:
        try:
            conn.close()
        except Exception:                                     # noqa: BLE001
            pass
