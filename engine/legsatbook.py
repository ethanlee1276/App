"""THE LEGS AT THEIR BOOKS' OWN PRICES, WALKED FORWARD (15 December 2026).

The game reports' parlays and SGPX tickets are graded at our take price: our fair price for the whole ticket, plus 5%.
In the NFL, college football and the NBA a leg's chance there is never more than the book's own fair chance
(engine/gameparlays.book_capped), so that price stands above what a book pays for the same legs. On the record of 15
December (14:43 ET) the 4,318 tickets came to +662 units at the take price, -122 at each leg's own book quote multiplied
and -374 after the smallest cut a book takes for legs from one game (engine/parlayledger.at_book), and 253 of them
were on offer at the take price or better. The owner: "we wanna make sure the game reports and parlays and sgpx are elite and
winning and returning positive roi".

A ticket pays at a book where its legs do: a leg whose kind hits more often than its price says adds to it, and one
whose kind hits less takes from it, however the other legs do. This read asks it of every leg the record graded on
those tickets, each bet once (its day, player, market, side and line), on the journal opened read-only:

  * CELLS: by league, market and side, how often the legs hit, at what average price, and what they returned as
    singles at their own quotes, one unit each, with a standard error. Every leg to date: what a rule would judge on
    tomorrow, not a test of it.
  * WALKED FORWARD, the test: each ticket the record counts judged on the days before its own. A leg passes while the
    legs of its league, market and side graded on earlier days returned more than they cost as singles (MIN_PRIOR of
    them at least; fewer and it is unjudged, and passes). The tickets whose every leg passed against the ones with a
    leg that did not, at the legs' own quotes multiplied, after the smallest same-game cut a book takes (none on the
    SGPX, legs from different games) and at our take price, game parlays and SGPX apart, then by league. (16 December:
    an SGPX ticket can hold two legs of one game, and those now take that game's cut; see THE WHOLE BAND below.)

THE BAR, registered 15 December 2026 before the read was run: the rule is put to the owner where, walked forward, the
passing tickets made money after the cut (game parlays and SGPX together) and their return a ticket beat the others'
by more than two standard errors. A game's tickets share legs, so that error is smaller than the truth, and the bar is
the least it takes. The tickets with the rule on would not be these: the builder would put other legs in the failing
ones' place, which no replay of the posted tickets can price.

THE WHOLE BAND, AND THE BOOKS (16 December 2026). "After the cut" here was the smallest cut a book takes
(parlays.BEST_CASE_SGP_TAX), the kind end of a band nobody has measured; on the record of 16 December the 4,489
tickets came to -354u after it and -866u after the largest (WORST_CASE_SGP_TAX; that record was built before an SGPX
ticket's legs of one game were cut, which a review put at about 7u and 28u more). Each group now says both, and how
many of its tickets took their legs' quotes from more than one book (a product no one book offered; 2,903 of the
4,489); the legs' clubs are read, so an SGPX ticket's two legs of one game take that game's cut
(parlayledger._leg_game). That moves the bar's own figure: it was registered with no cut on the SGPX at all. So the
BAR line is worked out exactly as registered (``as_registered``: the smallest cut, none on the SGPX); beside it, and
not the bar, the same test with an SGPX ticket's legs of one game cut, and the same after the largest cut. A review on
the record's 327 newest tickets moved the passing tickets' figure from +27.7u to +25.3u with those legs cut.
(16 December, 15:00Z: "exactly" was not yet true. The arithmetic of 15 December also charged a game's ticket left
with one leg standing the two-leg cut, which that morning's correction stopped (313e152f: a lone leg is a single).
The BAR line now repeats that charge too, through parlayledger.at_book's ``registered``, so it is the registered
arithmetic bit for bit; the line beside it carries both of 16 December's corrections.)

Read-only (homecheck `legsatbook`); it changes no ticket. A journal it cannot read is one line saying so.
"""
from __future__ import annotations

import math

#: The legs of a league, market and side graded on earlier days a leg needs before the walk judges it.
MIN_PRIOR = 30
#: The legs a cell needs to be listed among the CELLS.
MIN_CELL = 20
#: (name, which tickets, legs from one game): each game's own parlays (gameparlays.SOURCES, None here) and the SGPX
#: tickets across games (parlayledger.SGPX_SOURCES).
PARTS = (("game parlays", None, True), ("SGPX", "sgpx", False))
#: The return a ticket must beat the others' by, in standard errors (the BAR).
BAR_Z = 2.0

_SIDES = {"O": "OVER", "U": "UNDER", "Y": "YES", "N": "NO"}


def _side(raw) -> str:
    s = str(raw or "").strip().upper()
    return _SIDES.get(s, s)


def _cell(sp: str, leg: dict) -> tuple:
    """A leg's league, market and side."""
    return (str(sp or "").lower(), str(leg["market"] or "").lower(), _side(leg["side"]))


def _bet(day: str, leg: dict) -> tuple:
    """One bet, however many tickets it rode: its day, player, market, side and line."""
    return (day, str(leg["player"] or "").strip().lower(), str(leg["market"] or "").lower(), _side(leg["side"]),
            leg["line"])


def _single(leg: dict) -> float | None:
    """What a graded leg returned as a single at its own quote, one unit; None when it has no price or no result."""
    from .parlayledger import _dec_of
    dec = _dec_of(leg["odds"])
    if dec is None or leg["status"] not in ("won", "lost"):
        return None
    return dec - 1.0 if leg["status"] == "won" else -1.0


def load(conn) -> list:
    """[(part, legs from one game, tickets, legs)] for each of PARTS: the graded tickets the record counts
    (parlayledger._graded_tickets, each with its league ``sp`` and calendar ``day``) and their legs' journal rows."""
    from . import parlayledger as PL
    out = []
    for name, which, same_game in PARTS:
        tickets = PL._graded_tickets(conn, None if which is None else PL.SGPX_SOURCES)
        ids = [t["id"] for t in tickets]
        legs: list = []
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            legs += [dict(r) for r in conn.execute(
                f"SELECT parlay_id, leg_no, player, team, market, side, line, odds, book, status FROM parlay_legs "
                f"WHERE parlay_id IN ({','.join('?' * len(chunk))}) ORDER BY parlay_id, leg_no", chunk).fetchall()]
        out.append((name, same_game, tickets, legs))
    return out


def cells(parts: list) -> dict:
    """{(league, market, side): {"n", "won", "dec", "ret", "se"}} over every graded, priced leg of ``parts`` (`load`),
    each bet once: legs, wins, the average decimal price, the return a unit as singles and its standard error."""
    from .parlayledger import _dec_of
    seen: set = set()
    acc: dict = {}
    for _name, _same, tickets, legs in parts:
        day_of = {t["id"]: (t["sp"], t["day"]) for t in tickets}
        for leg in legs:
            sp, day = day_of.get(leg["parlay_id"], ("", ""))
            r = _single(leg)
            if r is None or not sp:
                continue
            k = (sp, *_bet(day, leg))
            if k in seen:
                continue
            seen.add(k)
            a = acc.setdefault(_cell(sp, leg), {"n": 0, "won": 0, "decs": [], "rets": []})
            a["n"] += 1
            a["won"] += leg["status"] == "won"
            a["decs"].append(_dec_of(leg["odds"]))
            a["rets"].append(r)
    return {k: {"n": a["n"], "won": a["won"], "dec": sum(a["decs"]) / a["n"], "ret": sum(a["rets"]) / a["n"],
                "se": _se(a["rets"])} for k, a in acc.items()}


def _se(xs: list) -> float | None:
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1) / len(xs))


def walk(parts: list, min_prior: int = MIN_PRIOR) -> dict:
    """Each ticket of ``parts`` (`load`) judged on the days before its own (see the module's words):
    {part: {"pass": [ticket ids], "fail": [ticket ids], "undated": n}}. A leg passes while the legs of its league,
    market and side graded on earlier days, each bet once, returned more than they cost as singles at their own
    quotes, ``min_prior`` of them at least; under that it is unjudged and passes."""
    by_day: dict = {}
    for name, _same, tickets, legs in parts:
        legs_of: dict = {}
        for leg in legs:
            legs_of.setdefault(leg["parlay_id"], []).append(leg)
        for t in tickets:
            by_day.setdefault(str(t["day"] or ""), []).append((name, t, legs_of.get(t["id"], [])))
    out = {name: {"pass": [], "fail": [], "undated": 0} for name, *_ in parts}
    prior: dict = {}
    seen: set = set()
    for day in sorted(by_day):
        rows = by_day[day]
        if not day:
            for name, _t, _legs in rows:
                out[name]["undated"] += 1
            continue
        # Judged on the days before this one only: the day's own legs join the record once all its tickets are judged.
        for name, t, legs in rows:
            ok = True
            for leg in legs:
                n, total = prior.get(_cell(t["sp"], leg), (0, 0.0))
                if n >= min_prior and total / n <= 0.0:
                    ok = False
            out[name]["pass" if ok else "fail"].append(t["id"])
        for _name, t, legs in rows:
            for leg in legs:
                r = _single(leg)
                k = (t["sp"], *_bet(day, leg))
                if r is None or k in seen:
                    continue
                seen.add(k)
                c = _cell(t["sp"], leg)
                n, total = prior.get(c, (0, 0.0))
                prior[c] = (n + 1, total + r)
    return out


def priced(tickets: list, legs: list, same_game: bool) -> list:
    """[(ticket, {"at_legs", "after_cut", "after_worst", "as_registered", "at_take", "mixed"})] for each ticket a
    price can be put on, each at the record's own arithmetic (parlayledger.at_book, one ticket at a time):
    ``after_cut`` after the smallest same-game cut, ``after_worst`` after the largest, ``as_registered`` as the BAR
    was registered on 15 December (at_book's ``registered``: the smallest cut, none on the SGPX, and a game's ticket
    left with one leg standing cut as two legs, as the arithmetic of that day did), ``mixed`` 1 where its legs'
    quotes name more than one book."""
    from .parlayledger import at_book
    legs_of: dict = {}
    for leg in legs:
        legs_of.setdefault(leg["parlay_id"], []).append(leg)
    out = []
    for t in tickets:
        mine = legs_of.get(t["id"], [])
        got = at_book([t], mine, same_game)
        if got:
            a = got["all"]
            reg = at_book([t], mine, same_game, registered=True)["all"]["after_cut"]
            out.append((t, {"at_legs": a["at_legs"], "after_cut": a["after_cut"], "after_worst": a["after_worst"],
                            "as_registered": reg, "at_take": a["at_take"], "mixed": got["mixed_books"]}))
    return out


def tally(rows: list) -> dict:
    """``rows`` of (ticket, returns) as {"n", "won", "at_legs", "after_cut", "after_worst", "as_registered",
    "at_take", "mixed", "mean", "se", "mean_worst", "se_worst", "mean_reg", "se_reg"}: the return a ticket after the
    smallest cut and its standard error, the same after the largest, and the same as the BAR was registered."""
    cut = [r["after_cut"] for _t, r in rows]
    worst = [r.get("after_worst", r["after_cut"]) for _t, r in rows]
    reg = [r.get("as_registered", r["after_cut"]) for _t, r in rows]
    return {"n": len(rows), "won": sum(1 for t, _r in rows if t["status"] == "won"),
            "at_legs": round(sum(r["at_legs"] for _t, r in rows), 2), "after_cut": round(sum(cut), 2),
            "after_worst": round(sum(worst), 2), "as_registered": round(sum(reg), 2),
            "at_take": round(sum(r["at_take"] for _t, r in rows), 2),
            "mixed": sum(int(r.get("mixed") or 0) for _t, r in rows),
            "mean": sum(cut) / len(cut) if cut else None, "se": _se(cut),
            "mean_worst": sum(worst) / len(worst) if worst else None, "se_worst": _se(worst),
            "mean_reg": sum(reg) / len(reg) if reg else None, "se_reg": _se(reg)}


def _units(u: float) -> str:
    return f"{u:+.1f}u"


def _group_words(label: str, g: dict) -> str:
    if not g["n"]:
        return f"{label}: none"
    worst = g.get("after_worst", g["after_cut"])
    return (f"{label}: {g['n']:,} ticket{'' if g['n'] == 1 else 's'}, {g['won']:,} won; at the legs' quotes "
            f"{_units(g['at_legs'])} "
            f"({100 * g['at_legs'] / g['n']:+.1f}%), after the smallest cut {_units(g['after_cut'])} "
            f"({100 * g['after_cut'] / g['n']:+.1f}%), after the largest {_units(worst)} "
            f"({100 * worst / g['n']:+.1f}%), at our take price {_units(g['at_take'])}"
            + (f"; {g['mixed']:,} with legs at more than one book" if g.get("mixed") else ""))


def verdict(passing: dict, failing: dict, z: float = BAR_Z, worst: bool = False, registered: bool = False) -> tuple:
    """(holds, words) against the BAR: the passing tickets made money after the smallest cut and their return a
    ticket beat the failing ones' by more than ``z`` standard errors. ``registered``: the BAR as registered on 15
    December, with that day's arithmetic (no cut on the SGPX; a game's lone standing leg cut as two); ``worst``: the
    same test after the largest cut. Only the registered one is the bar; the others are said beside it."""
    field, mean, se_k, words = (("after_worst", "mean_worst", "se_worst", "the largest") if worst
                                else ("as_registered", "mean_reg", "se_reg", "the smallest") if registered
                                else ("after_cut", "mean", "se", "the smallest"))
    if not passing["n"] or not failing["n"] or passing.get(se_k) is None or failing.get(se_k) is None:
        return False, "not judged: too few tickets on one side"
    gap = passing[mean] - failing[mean]
    se = math.sqrt(passing[se_k] ** 2 + failing[se_k] ** 2)
    zz = gap / se if se else 0.0
    holds = passing[field] > 0 and zz > z
    return holds, (f"{'HOLDS' if holds else 'DOES NOT HOLD'}: the passing tickets {_units(passing[field])} "
                   f"after {words} cut; a ticket returned {100 * gap:+.1f} points more than the others' "
                   f"(z {zz:.2f}; the bar asks money after the cut and z over {z:g})")


def report(conn, min_prior: int = MIN_PRIOR, min_cell: int = MIN_CELL) -> list:
    """The read's lines (see the module's words)."""
    head = ("LEGS AT THEIR BOOKS' PRICES: the legs of the game reports' parlays and SGPX tickets the record graded, "
            "each bet once, against their own quotes")
    try:
        parts = load(conn)
    except Exception as exc:                                 # noqa: BLE001
        return [head, f"  the journal could not be read ({type(exc).__name__}: {exc})"]
    if not any(tickets for _n, _s, tickets, _l in parts):
        return [head, "  no graded tickets"]
    out = [head, f"  CELLS, every leg to date ({min_cell} or more legs): as singles at their own quotes, one unit "
                 "each (+ beats its price by more than an error, - loses by more)"]
    for (sp, market, side), c in sorted(cells(parts).items(), key=lambda kv: (kv[0][0], -kv[1]["n"], kv[0][1:])):
        if c["n"] < min_cell:
            continue
        se = c["se"] or 0.0
        mark = " +" if c["ret"] - se > 0 else " -" if c["ret"] + se < 0 else ""
        out.append(f"    {sp:4} {market:12} {side:5} {c['n']:5,} legs, hit {100 * c['won'] / c['n']:5.1f}% at "
                   f"{c['dec']:.2f} on average: {100 * c['ret']:+6.1f}% ±{100 * se:4.1f}{mark}")
    out.append(f"  WALKED FORWARD: each ticket judged on the days before its own; a leg passes while its league, "
               f"market and side returned more than they cost ({min_prior} legs or more, else unjudged and passing)")
    judged = walk(parts, min_prior)
    every_pass, every_fail = [], []
    by_league: dict = {}
    for name, same_game, tickets, legs in parts:
        sides = judged[name]
        rows = priced(tickets, legs, same_game)
        ok = set(sides["pass"])
        p = [r for r in rows if r[0]["id"] in ok]
        f = [r for r in rows if r[0]["id"] not in ok and r[0]["day"]]
        every_pass += p
        every_fail += f
        out.append(f"    {name}:")
        out.append("      " + _group_words("every leg passing", tally(p)))
        out.append("      " + _group_words("a leg not passing", tally(f)))
        for r in p:
            by_league.setdefault(r[0]["sp"], ([], []))[0].append(r)
        for r in f:
            by_league.setdefault(r[0]["sp"], ([], []))[1].append(r)
    out.append("    by league, game parlays and SGPX together:")
    for sp in sorted(by_league):
        p, f = by_league[sp]
        out.append(f"      {sp}: " + _group_words("passing", tally(p)) + "; " + _group_words("not", tally(f)))
    passing, failing = tally(every_pass), tally(every_fail)
    _holds, words = verdict(passing, failing, registered=True)
    out.append("  BAR (registered 15 December 2026, with that day's arithmetic: after the smallest cut a book takes, "
               "none on the SGPX): " + words)
    _holds, words = verdict(passing, failing)
    out.append("  The same with 16 December's corrections (an SGPX ticket's legs of one game cut, a ticket left with "
               "one leg paid as a single; not the bar, said beside it): " + words)
    _holds, words = verdict(passing, failing, worst=True)
    out.append("  The same after the largest cut (not the bar, said beside it): " + words)
    out.append("  (These are the tickets the builder made. With the rule on it would put other legs in the failing "
               "ones' place, which this cannot price.)")
    return out
