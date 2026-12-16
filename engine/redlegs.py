"""THE GAME TICKETS SPLIT BY THEIR LEGS' PRICES, READ OFF THE JOURNAL (16 December 2026). A read: nothing is written.

The owner asked this chat to make the hockey, NFL and college football game reports better ("focus on hockey and
focus on NFL and college football ... work on the game reports, make them better"). A report's picks are its
tickets' legs (gamereport.PICKS_ARE_LEGS), and two kinds of leg lost as singles all season
(docs/GAME_REPORTS_2026-12-16.md, sections 4 and 5):

  * hockey's Red-priced picks (engine/pricegrade: the price's break-even more than 2 points over our chance): the
    report's, 16 November to 15 December, 380 picks at -4.6% a bet, its Green ones 426 at +4.6%;
  * college football's props other than touchdowns priced past -180 (-181 to -250): every college book lost on
    them (the board 670 at -8.2%, the parlay legs 226 at -8.5%, the report 192 at -13.2%).

What either did to the tickets the public record cannot say: it lists no ticket's legs. The journal does
(engine/parlayledger: parlays, parlay_legs), so this reads it, on the box. For hockey, the NBA, the NFL and college
football, and each kind of game ticket made of player legs (three legs, two legs: gameparlays.SOURCES), the graded
tickets each report carried at its game's start (parlayledger AT_START), split twice: by how many of their legs were
Red when posted (`own_chance`, our own chance against the leg's own price), in the leagues whose cards grade a price
(pricegrade.GRADE_SPORTS: hockey and the NBA), and by how many were priced past SHORT_PRICE. Each group: how many,
how many won, the units at our take price, at the legs' prices multiplied and after a book's same-game cut at either
end of the band, each by parlayledger.at_book, the Record's own arithmetic, and the units at the legs' prices month
by month (each ticket's day, parlayledger.ticket_day). Then hockey's Edge picks, which the journal keeps on paper
(ledger.PAPER_SPORTS), by the same grade, at one unit a pick.

OUR OWN CHANCE, NOT THE JOURNAL'S FINAL ONE (16 December 2026, from the review of this read before it ran). A leg's
journaled chance (`p_final`) is ours after the league's learned correction (engine/legfit) and, in football and the
NBA, no higher than the book's own chance (gameparlays.book_capped): graded on it, almost every NBA and football leg
reads Red, since a chance held to the book's is short of its price's break-even by the book's cut, and a hockey leg
whose market's correction moved reads another grade from its card's. The card graded our own number, which the
journal keeps as `p_raw` wherever either changed it; the Red split reads that, and says how many legs carried it. And
football has no Red split: its numbers are tied to the books' prices, so a grade there reads back the books' cut
(pricegrade.GRADE_SPORTS).

    python3 -m engine.redlegs [journal]

The journal is opened read-only (SQLite's mode=ro): the read can neither write nor hold the writers' lock.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from . import pricegrade as PG

LEAGUES = ("nhl", "nba", "nfl", "cfb")
#: The game tickets made of player legs (gameparlays.SOURCES' keys); the scorer pairs carry no price grade.
KINDS = ("three", "two")
KIND_WORDS = {"three": "three-leg tickets", "two": "two-leg tickets"}
#: A leg priced past this (American odds below it: -181 and shorter) is the college band that lost
#: (docs/GAME_REPORTS_2026-12-16.md, section 5: -181 to -250).
SHORT_PRICE = -180
#: The two ways a leg is counted against its ticket.
TESTS = ("red", "short")
TEST_WORDS = {"red": "by their Red-priced legs", "short": f"by their legs priced past {SHORT_PRICE}"}
#: A ticket by how many of its legs the test counts; the last, a ticket with a leg the test cannot read.
BUCKETS = ("none", "one", "two or more", "a leg not read")
#: The Edge picks' game lines, apart from their props.
GAME_MARKETS = ("moneyline", "side", "total", "team_total", "spread", "puckline", "runline")


def open_ro(path) -> sqlite3.Connection:
    # The path quoted: a '#', '?' or '%' in it would end SQLite's file name early and drop "mode=ro".
    from urllib.parse import quote
    conn = sqlite3.connect(f"file:{quote(str(Path(path).resolve()))}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _num(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def own_chance(leg):
    """Our own chance for a leg, as its card graded it: ``p_raw`` (ours before the learned correction and the book's
    cap) where the journal kept it, else ``p_final``."""
    try:
        raw = leg["p_raw"]
    except (KeyError, IndexError):
        raw = None
    return raw if raw is not None else leg["p_final"]


def is_flagged(leg, test: str):
    """True or False for one leg under one test; None where the test cannot read it (no chance, or no price)."""
    if test == "red":
        g = PG.grade_of(own_chance(leg), leg["odds"])
        return None if g is None else g == "red"
    o = _num(leg["odds"])
    return None if o is None or -100 < o < 100 else o < SHORT_PRICE


def flagged(legs, test: str = "red") -> int | None:
    """How many of a ticket's legs the test counts; None where one cannot be read, or there are none."""
    if not legs:
        return None
    n = 0
    for l in legs:
        f = is_flagged(l, test)
        if f is None:
            return None
        n += bool(f)
    return n


def bucket_of(n) -> str:
    return BUCKETS[3] if n is None else BUCKETS[min(int(n), 2)]


def tickets(conn, sport: str, kind: str) -> tuple[list, list]:
    """(graded tickets at the start, their legs) for one league and kind."""
    from .gameparlays import SOURCES
    from .parlayledger import AT_START
    graded = conn.execute(f"SELECT * FROM parlays WHERE source=? AND lower(sport)=? AND {AT_START} "
                          "AND status IN ('won', 'lost') ORDER BY date, id", (SOURCES[kind], sport)).fetchall()
    ids = [t["id"] for t in graded]
    legs: list = []
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        legs += conn.execute(
            "SELECT parlay_id, leg_no, player, team, market, side, line, odds, book, p_final, p_raw, status "
            f"FROM parlay_legs WHERE parlay_id IN ({','.join('?' * len(chunk))}) ORDER BY parlay_id, leg_no",
            chunk).fetchall()
    return graded, legs


def _cell(ts: list, mine: dict) -> dict:
    from .parlayledger import at_book
    got = at_book(ts, [l for t in ts for l in mine.get(t["id"]) or []], same_game=True) or {}
    c = got.get("all") or {}
    return {"tickets": len(ts), "wins": sum(t["status"] == "won" for t in ts), "priced": c.get("graded", 0),
            "at_take": c.get("at_take", 0.0), "at_legs": c.get("at_legs", 0.0), "after_cut": c.get("after_cut", 0.0),
            "after_worst": c.get("after_worst", 0.0)}


def split(conn, sport: str, kind: str, test: str = "red", got: tuple | None = None) -> dict:
    """{bucket: cell, with ``months``: {YYYY-MM: cell}} for one league's tickets of one kind under one test
    (``got``: the tickets and legs already read)."""
    from .parlayledger import ticket_day
    graded, legs = got if got is not None else tickets(conn, sport, kind)
    mine: dict = {}
    for l in legs:
        mine.setdefault(l["parlay_id"], []).append(l)
    groups: dict = {b: [] for b in BUCKETS}
    for t in graded:
        groups[bucket_of(flagged(mine.get(t["id"]), test))].append(t)
    out: dict = {}
    for b, ts in groups.items():
        if not ts:
            continue
        months: dict = {}
        for t in ts:
            # The ticket's day (a week-labelled NFL ticket, "2026-W11", by the day it was journaled).
            months.setdefault(ticket_day(t)[:7], []).append(t)
        out[b] = dict(_cell(ts, mine), months={m: _cell(x, mine) for m, x in sorted(months.items())})
    return out


def _flat(odds, won: bool) -> float | None:
    from .parlayledger import _dec_of
    d = _dec_of(odds)
    return None if d is None else (d - 1.0 if won else -1.0)


def paper(conn, sport: str = "nhl") -> dict:
    """{(kind, grade): {"picks", "wins", "units"}} for one league's Edge picks on paper, settled, at one unit each;
    kind "props" or "game lines", grade Green, Yellow, Red or "not graded" (no chance or no price to grade)."""
    rows = conn.execute("SELECT market, odds, hit_prob, status FROM bets WHERE lower(sport)=? AND category='paper' "
                        "AND status IN ('won', 'lost')", (sport,)).fetchall()
    out: dict = {}
    for r in rows:
        u = _flat(r["odds"], r["status"] == "won")
        if u is None:
            continue
        kind = "game lines" if str(r["market"] or "").lower() in GAME_MARKETS else "props"
        g = PG.grade_of(r["hit_prob"], r["odds"]) or "not graded"
        c = out.setdefault((kind, g), {"picks": 0, "wins": 0, "units": 0.0})
        c["picks"] += 1
        c["wins"] += r["status"] == "won"
        c["units"] += u
    return out


def _u(x) -> str:
    return f"{float(x or 0.0):+.1f}u"


def _lines(name: str, c: dict) -> list[str]:
    n = c["tickets"]
    roi = f" ({float(c['at_legs']) / c['priced'] * 100:+.1f}% a ticket)" if c["priced"] else ""
    return [f"  {name:<15} {n:5d} ticket{'' if n == 1 else 's'}, {c['wins']:4d} won | at take {_u(c['at_take'])}, "
            f"at the legs' prices {_u(c['at_legs'])}{roi}, after the cut {_u(c['after_cut'])} to "
            f"{_u(c['after_worst'])}",
            "      at the legs' prices by month: " + ", ".join(
                f"{m} {_u(x['at_legs'])} ({x['tickets']})" for m, x in c["months"].items())]


def report(conn) -> list[str]:
    lines: list[str] = []
    for sport in LEAGUES:
        for kind in KINDS:
            try:
                got = tickets(conn, sport, kind)
            except sqlite3.Error as exc:
                lines += [f"{sport.upper()} {KIND_WORDS[kind]}: the journal could not be read ({exc}).", ""]
                continue
            lines.append(f"{sport.upper()} {KIND_WORDS[kind]} each report carried at its game's start, graded: "
                         f"{len(got[0])}")
            if got[0]:
                for test in TESTS:
                    if test == "red" and sport not in PG.GRADE_SPORTS:
                        lines.append(f" {TEST_WORDS[test]}: none, since {sport.upper()}'s numbers are tied to the "
                                     "books' prices and a grade there reads back the books' cut")
                        continue
                    if test == "red":
                        raw = sum(1 for leg in got[1] if leg["p_raw"] is not None)
                        lines.append(f" {TEST_WORDS[test]} (our own chance: {raw} of {len(got[1])} legs carry it "
                                     "apart from the journal's final one):")
                    else:
                        lines.append(f" {TEST_WORDS[test]}:")
                    for b, c in split(conn, sport, kind, test, got).items():
                        lines += _lines(b, c)
            lines.append("")
    try:
        pp = paper(conn, "nhl")
    except sqlite3.Error as exc:
        pp = None
        lines.append(f"NHL Edge picks on paper: the journal could not be read ({exc}).")
    if pp is not None:
        lines.append(f"NHL Edge picks on paper, settled, one unit each: {sum(c['picks'] for c in pp.values())}")
        # Props first, then game lines; each by its grade, Green to Red, then the picks the grade cannot read.
        order = {"green": 0, "yellow": 1, "red": 2}
        for (kind, g), c in sorted(pp.items(), key=lambda kv: (kv[0][0] != "props", order.get(kv[0][1], 3))):
            n = c["picks"]
            lines.append(f"  {kind:<10} {g:<10} {n:5d} pick{'' if n == 1 else 's'}, {c['wins']:4d} won, "
                         f"{_u(c['units'])} ({c['units'] / n * 100:+.1f}% a pick)")
    return lines


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv:
        path = Path(argv[0])
    else:
        from .ledger import DEFAULT_DB
        path = Path(DEFAULT_DB)
    if not path.is_file():
        print(f"No journal at {path}.")
        return 1
    conn = open_ro(path)
    try:
        print("\n".join(report(conn)))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
