"""The pairs a book was seen refusing on one ticket, written down from the owner's desk.

9 December 2026. The FanDuel and DraftKings marks on every ticket (engine/gameparlays.main_books) know a book's menu
from our odds pull and the NBA's rules, but no book publishes the pairs its same-game builder refuses. The ones seen
were remembered from chat and typed into engine/parlays.REFUSED_PAIRS by hand (a steals under beside a blocks under;
DraftKings' assists over beside a steals under), and the audit plan said it plainly: "a desk button to log 'this book
refused this ticket' (so refusals are collected, not remembered) is not built". This is it.

The desk's Ticket prices card (js/owner.js) carries "FanDuel refused" and "DraftKings refused" on each open ticket.
A press writes the ticket's legs and the book here (`record`). A TWO-LEG ticket names its pair: from the next build
every ticket is screened for it (`rows`, read by parlays.refusals), at that book alone, inside one game where the two
legs shared one. A longer ticket can't say which two of its legs the book refused, so it is kept and listed, and names
no pair until the owner presses it on a two-leg ticket. An undo removes it (`remove`).

ITS OWN FILE, beside the journal (``book_refusals.json``, as the shadow book's ``shadow.db``): a few rows, read once a
build and again when the file changes. Never raises on a read: a file it can't read refuses nothing.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

FILE_NAME = "book_refusals.json"
PATH_ENV = "QB_BOOK_REFUSALS"
#: The books a refusal may be written for (the site's main books), by the key parlays.book_key gives.
BOOKS = {"fanduel": "FanDuel", "draftkings": "DraftKings"}
#: The most refusals kept; the oldest go first.
MAX_ROWS = 500
#: How often a build asks the file whether it changed (a pair is screened thousands of times a build).
RECHECK_S = 5.0
_CACHE: dict = {"key": None, "rows": (), "checked": 0.0, "where": None}


def path() -> Path:
    got = os.environ.get(PATH_ENV, "").strip()
    if got:
        return Path(got)
    from . import ledger
    return Path(ledger.DEFAULT_DB).parent / FILE_NAME


def load(where=None) -> list:
    """Every refusal written down, oldest first: ``[{"book", "legs": [{player, market, side, line, team}], "one_game",
    "date", "at"}]``. [] for a file that isn't there or can't be read."""
    p = Path(where) if where is not None else path()
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = doc.get("rows") if isinstance(doc, dict) else None
    return [r for r in rows or [] if isinstance(r, dict) and r.get("book") in BOOKS and isinstance(r.get("legs"), list)]


def _save(rows: list, where=None) -> None:
    p = Path(where) if where is not None else path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps({"rows": rows[-MAX_ROWS:]}, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    _CACHE["key"] = None


def _side(leg: dict) -> str:
    return "over" if str((leg or {}).get("side") or "").strip().upper() in ("OVER", "O", "YES", "Y") else "under"


def _leg(leg: dict) -> dict:
    return {"player": str(leg.get("player") or ""), "market": str(leg.get("market") or ""), "side": _side(leg),
            "line": leg.get("line"), "team": str(leg.get("team") or "")}


def record(book: str, legs: list, one_game: bool, date: str = "", where=None) -> dict:
    """Write one refusal; the same book and legs again is one row. ``{"rows": n, "pair": words or None}``."""
    book = str(book or "").strip().lower()
    if book not in BOOKS:
        raise ValueError("FanDuel or DraftKings")
    clean = [_leg(l) for l in legs or [] if isinstance(l, dict) and l.get("market")]
    if len(clean) < 2:
        raise ValueError("a ticket of two legs or more")
    rows = load(where)
    key = (book, tuple(sorted((l["player"], l["market"], l["side"], str(l["line"])) for l in clean)))
    rows = [r for r in rows if (r["book"], tuple(sorted((l.get("player"), l.get("market"), l.get("side"),
                                                         str(l.get("line"))) for l in r["legs"]))) != key]
    rows.append({"book": book, "legs": clean, "one_game": bool(one_game), "date": str(date or "")[:10],
                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    _save(rows, where)
    return {"rows": len(rows), "pair": pair_words(clean) if len(clean) == 2 else None}


def remove(book: str, legs: list, where=None) -> int:
    """Remove the refusal of these legs at this book (an undo); how many rows went."""
    book = str(book or "").strip().lower()
    key = tuple(sorted((l["player"], l["market"], l["side"], str(l["line"])) for l in (_leg(x) for x in legs or [])))
    rows = load(where)
    kept = [r for r in rows if not (r["book"] == book and tuple(sorted(
        (l.get("player"), l.get("market"), l.get("side"), str(l.get("line"))) for l in r["legs"])) == key)]
    if len(kept) != len(rows):
        _save(kept, where)
    return len(rows) - len(kept)


def _label(leg: dict) -> str:
    """"an under on steals": the market in words (basketball's own map first, then the site's labels)."""
    m = str(leg.get("market") or "")
    word = None
    try:
        from .hoopsdvp import MARKETS as HOOPS
        word = HOOPS.get(m)
    except Exception:                                        # noqa: BLE001
        word = None
    if not word:
        try:
            from .models import MARKET_LABELS
            word = MARKET_LABELS.get(m)
        except Exception:                                    # noqa: BLE001
            word = None
    return f"an {leg['side']} on {str(word or m.replace('_', ' ')).lower()}"


def pair_words(legs: list) -> str:
    a, b = legs[0], legs[1]
    return f"{_label(a)} beside {_label(b)}"


def rows(where=None) -> tuple:
    """The pairs the two-leg refusals name, in parlays.REFUSED_PAIRS' shape: ``((market, side), (market, side),
    frozenset({book}), one_game, words)``. Read once and again when the file changes. Never raises."""
    p = Path(where) if where is not None else path()
    now = time.monotonic()
    if _CACHE["key"] is not None and _CACHE["where"] == str(p) and now - _CACHE["checked"] < RECHECK_S:
        return _CACHE["rows"]
    _CACHE.update(checked=now, where=str(p))
    try:
        st = p.stat()
        key = (str(p), st.st_mtime_ns, st.st_size)
    except OSError:
        _CACHE.update(key=None, rows=())
        return ()
    if _CACHE["key"] != key:
        out = []
        try:
            for r in load(p):
                legs = r["legs"]
                if len(legs) != 2:
                    continue
                a, b = legs
                out.append(((str(a.get("market") or ""), _side(a)), (str(b.get("market") or ""), _side(b)),
                            frozenset({r["book"]}), bool(r.get("one_game", True)), pair_words(legs)))
        except Exception:                                    # noqa: BLE001
            out = []
        _CACHE.update(key=key, rows=tuple(out))
    return _CACHE["rows"]
