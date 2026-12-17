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
them and never a parlay's leg.

ON SINCE 16 DECEMBER 2026, APART FROM THE REPORT'S OWN PICKS. The owner, that evening: "Turn on the value picks as long
as the game reports don't change and the roi or rate the picks hit goes down" (read: as long as the reports' own picks
and parlays stay as they are, and the value picks do not pull those picks' return or hit rate down). So a value pick is
no report bet (reportbets.bets_of passes it by): it is not on the Report Picks page, not in the report book and not in
any count or tally of a report's picks, whose record is as it was. It is an Edge pick, recorded in the Edge book as it
always was, and graded on its game's report once the game is over. The tickets are built from the card before any
value pick is named, so they are as they were too. Off without a deploy: ``sudo ./deploy/setenv.sh QB_VALUE_PICK off``,
then ``sudo systemctl restart qellys``, as that script says.

Standard library only. Every reader here never raises.
"""
from __future__ import annotations

import os

#: The switch: on since the owner's yes of 16 December 2026 ("off", "0", "no" or "false" turns it off).
ENV = "QB_VALUE_PICK"
#: The leagues whose reports name value picks: the two whose Edge book has made money all season (above).
VALUE_SPORTS = ("nfl", "cfb")
#: The most value picks a report names.
VALUE_MAX = 2
#: What a value pick's item on the card carries, so the report's bets can tell it from a leg and pass it by
#: (reportbets.source_of, bets_of).
GROUP = "value"
#: The book a value pick must journal to: the Edge book itself.
EDGE_BOOK = "main"


#: THE PAUSE (16 December 2026; the owner, asked whether value picks should go off by themselves if they start
#: losing: "Yes"). A league's value picks stand down while its Edge book's last PAUSE["n"] graded props lose at a
#: flat-stake z of PAUSE["z"] or under, and come back once those picks climb above it. Built switched off,
#: on since the owner's yes of 17 December 2026 (QB_VALUE_PAUSE=off turns it off). Replayed on the public record (/api/record/receipts.csv, 16 December, every Edge
#: book prop before each slate day): NFL 801 picks, college 301 and NBA 585 never reach it this season, so it would
#: have hidden none of theirs; MLB's losing Edge book (942 picks, -4.8% flat) reaches it on 9 days, and the 144
#: picks it would have hidden went -14.1% (-20.2 units flat), the rest -3.1%. A looser bar, z -1.0, fires on noise:
#: it would have hidden an NFL week whose 35 picks went +17.0% and a college day whose 36 went +8.8%. The stake rule's
#: own stop (engine/stakeplan EDGE_STOP: the season's book, 100 graded at z -2.0) already takes a league's value
#: picks away, since a value pick must journal to the Edge book itself (EDGE_BOOK); this is the quicker of the two.
PAUSE = {"n": 100, "z": -1.5}
PAUSE_ENV = "QB_VALUE_PAUSE"
#: A game line in the Edge book is no prop, and no value pick is a game line.
LINE_MARKETS = ("spread", "moneyline", "total")


def pause_on() -> bool:
    """The pause's switch (QB_VALUE_PAUSE: on since the owner's yes of 17 December 2026; "off", "0", "no" or
    "false" turns it off)."""
    return os.environ.get(PAUSE_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _flat(odds, status) -> float:
    if status == "push":
        return 0.0
    o = float(odds)
    return (o / 100 if o > 0 else 100 / -o) if status == "won" else -1.0


def paused(conn, sport: str) -> dict | None:
    """{"n", "roi", "z"} of the league's last PAUSE["n"] graded Edge book props when they stand at or under the
    pause's bar, else None (fewer graded, above the bar, or a ledger that cannot be read)."""
    import math
    try:
        rows = conn.execute(
            "SELECT odds, status FROM bets WHERE sport=? AND category=? AND status IN ('won','lost','push')"
            " AND stake_units > 0 AND COALESCE(player,'') != '' AND market NOT IN (?,?,?)"
            " ORDER BY date DESC, id DESC LIMIT ?",
            (str(sport or "").lower(), EDGE_BOOK, *LINE_MARKETS, int(PAUSE["n"]))).fetchall()
        xs = [_flat(r[0], r[1]) for r in rows if r[0] is not None]
    except Exception:                                        # noqa: BLE001 — a ledger we cannot read pauses nothing
        return None
    n = len(xs)
    if n < PAUSE["n"]:
        return None
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    # Every pick the same result has no spread: all lost is as far under the bar as it goes, all won as far over.
    z = m / math.sqrt(var / n) if var > 0 else (-math.inf if m < 0 else math.inf if m > 0 else 0.0)
    return {"n": n, "roi": round(m, 4), "z": max(round(z, 2), -99.0)} if z <= PAUSE["z"] else None


def on(sport) -> bool:
    """Value picks on this league's reports (in VALUE_SPORTS, unless QB_VALUE_PICK=off)."""
    return (str(sport or "").lower() in VALUE_SPORTS
            and os.environ.get(ENV, "on").strip().lower() not in ("off", "0", "no", "false"))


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


def for_game(result: dict, teams, sport: str, seated=(), conn=None, leans=None) -> list:
    """The game's value picks, the most edge first: its Edge recommendations (props with a real price) that the
    journal files in the Edge book, one a player, none on a player in ``seated`` (the card's), at most VALUE_MAX.
    ``leans`` ({player: the sides the report's reads on him lean}, gamereport.sec_card) passes by a pick against the
    report's read on its player (ONE VERDICT A PLAYER, gamereport.one_verdict): a breakout candidate gets no under.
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
            stop = paused(conn, sport) if pause_on() else None
            if stop:
                print(f"  value picks paused for {sport}: the Edge book's last {stop['n']} props at "
                      f"{stop['roi']:+.1%} (z {stop['z']:+.2f})")
                return []
            likely = likely_sides(result.get("most_likely"))
            kick = L._kickoff_map(result)
            paper = str(L.get_cfg(conn, "paper_mode") or "0") == "1"
            category = L._edge_book(conn, sport, L.book_for(sport, paper))
            kept = [r for r in cands if book_of(conn, r, sport, likely, kick, category) == EDGE_BOOK]
        finally:
            if own:
                conn.close()
        from .gameresults import norm
        seated = {str(x or "") for x in seated or ()}
        leans = {norm(k): set(v) for k, v in (leans or {}).items() if v}
        out, seen = [], set()
        for r in sorted(kept, key=lambda r: -(edge(r) or 0.0)):
            who = str(r.get("player") or "")
            if who in seen or who in seated:
                continue
            lean = leans.get(norm(who))
            if lean and lean != {str(r.get("side") or "").lower()}:
                continue
            seen.add(who)
            out.append(dict(r, model_prob=round(chance(r), 4)))
            if len(out) == VALUE_MAX:
                break
        return out
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the value picks not read ({type(exc).__name__}: {exc}); the report names none")
        return []
