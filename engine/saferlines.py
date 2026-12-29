"""THE SAFER VERSION OF A GAME'S PARLAY: the same players, each at an easier number, all at one book (29 December 2026).

The owner sent the research they bet the Giants at Lions game with. It asked for much less of the same men than we did
(Gibbs 70+ rushing yards near -550 where our board had him at 90+ near -210) and six of its seven legs came in, while
every player-prop parlay of ours in that game lost: "Our game reports is not doing stuff like that ... use this example
as a way to learn and build and grow and do better for our game reports."

Our legs sit where they do on purpose: no pick is heavier than -250 (likely.HEAVIEST_PRICE, the owner's own word) and
the number taken is the one nearest it. This module leaves that alone. Beside each two- and three-leg parlay it puts
the same men at the number one book prices nearest AIM, says how often that lands and what it pays, and keeps its
record apart (engine/parlayledger `safer_record`). It is shown, never posted: no pick, stake or record of ours moves.

WHAT IT WOULD HAVE DONE. Every graded two- and three-leg parlay the reports posted since 16 November, each over stepped
down by the rule below and read off the man's real number (return: the legs' prices multiplied, no same-game cut):

    two-leg    1,103 of 2,154 have one   as posted 42.5% at x2.24 (-5.6%)   safer 57.6% at x1.66 (-5.8%, +-2.9)
    three-leg  1,115 of 1,977            as posted 29.8% at x3.31 (-3.2%)   safer 44.3% at x2.26 (-1.9%, +-4.0)

It lands far more often and pays less, and the money came out no better, behind both times: that is what the page says. The
easier numbers' prices in that replay are worked out, not kept (the box holds no alternate ladder past its night): a
count's off a curve matched to 1,500 pairs of real prices on one prop, a yardage number's off the same prop's. What is
really on offer is what this module reads, and what the record of it is kept at.

CHECKED BY ANOTHER HAND the same day, on a ladder of its own (each count's spread off the box scores): 48 to 52 in 100
landed against 34 to 36. The money hangs on what a book is taken to keep on an easier number, and next to no price past
-250 is on file to say: at 3 in 100 the safer ones came out 7 to 8% behind, at 4.5 8 to 10%, at 7 13 to 14%, where the
parlays they stand under were 4 to 7% behind (+-3). So the page says no more of the money than that.

Off without a deploy: ``sudo ./deploy/setenv.sh QB_SAFER_LINES off``."""
from __future__ import annotations

import math
import os

SWITCH = "QB_SAFER_LINES"
#: The price an easier number is looked for at, and how far from it one may be. In the replay the aim hardly mattered
#: (-300, -400 and -565 came within a point of each other: counts move in whole steps); at -400 most legs move once.
#: Nothing lighter than our own picks' heaviest price, and nothing heavier than -700: the owner on -1,200 props, "i
#: dont wanna be betting on" them, and two legs at -700 still pay 31 cents on the dollar.
AIM = -400
LIGHTEST = -250
HEAVIEST = -700
#: A number has to be this much likelier than the leg's own to be worth another ticket.
LEAST_STEP = 0.02
#: What a price past -250 says over what happens: of 2,778 legs stepped down to near -400, 82.1% came in where their
#: prices said 84.5%, 1.029 times as many (1.029 at -300 and at -565 as well). The main lines' own 1.045
#: (likely.BOOK_DEVIG) takes too much off a price this heavy: it says 80.9%.
EASIER_HOLD = 1.03
#: The tickets that get one. A scorer's bet has no easier number.
KINDS = ("threes", "twos")


#: Said once under a game's parlays (gamereport.sec_parlays; js/report.js SAFER_NOTE is the same words). The replay is the
#: one at the top of this file: 1,103 two-leg and 1,115 three-leg parlays that get one, 16 November to 28 December.
NOTE = ("A safer version is the same players at easier numbers, all at one book. Played back over 2,218 of our parlays "
        "since mid-November it would have landed 51 times in 100 where ours landed 36. It pays less, so it did no better for "
        "money: with the legs’ prices multiplied both came out behind, and the easier numbers’ prices in that test were "
        "worked out, not real. We count it apart from our record. A book’s own price for a parlay is usually lower than its "
        "legs multiplied, more so with three.")


def on() -> bool:
    return os.environ.get(SWITCH, "on").strip().lower() not in ("off", "0", "no", "false")


def _implied(odds) -> float | None:
    from .twoleg import _dec
    d = _dec(odds)
    return 1.0 / d if d else None


def _logit(p: float) -> float:
    return math.log(p / (1.0 - p))


def _over(leg: dict) -> bool:
    return str((leg or {}).get("side") or "").upper() in ("OVER", "YES")


def _easier(leg: dict, book: str, quotes: list) -> dict | None:
    """The easier number on this leg's side that ``book`` (its key) prices nearest AIM, with our chance at it; None
    where it has none between LIGHTEST and HEAVIEST.

    THE CHANCE: ours at the leg's own number, moved by what the book's two prices say the easier one is worth, and
    never more than the book's own price for it less its cut (EASIER_HOLD). So a leg we like less than the book does
    stays liked less, and one we like more is not carried down the ladder."""
    from .gameparlays import _leg_line
    from .parlays import book_key
    at, over = _leg_line(leg), _over(leg)
    if at is None:
        return None
    here: dict = {}
    for line, name, odds in quotes:
        if book_key(name) == book:                           # its main line and its ladder can both list one number
            here[line] = max(odds, here.get(line, odds))
    own = _implied(next((o for line, o in here.items() if abs(line - at) < 1e-6), leg.get("odds")))
    try:
        p = float(leg.get("p"))
    except (TypeError, ValueError):
        return None
    if not own or not 0.0 < own < 1.0 or not 0.0 < p < 1.0:
        return None
    low, high, aim = _implied(LIGHTEST), _implied(HEAVIEST), _logit(_implied(AIM))
    best = None
    for line, odds in here.items():
        # Easier on this side, and never a whole number: that one can push.
        if (line >= at if over else line <= at) or abs(line - round(line)) < 1e-6:
            continue
        q = _implied(odds)
        if q is None or not low < q <= high + 1e-9 or q < own + LEAST_STEP:
            continue
        key = (abs(_logit(q) - aim), q)
        if best is None or key < best[0]:
            best = (key, line, odds, q)
    if best is None:
        return None
    _key, line, odds, q = best
    ours = 1.0 / (1.0 + math.exp(-(_logit(p) + _logit(q) - _logit(own))))
    easier = round(min(ours, q / EASIER_HOLD), 4)
    # A goalie we give 78% at his own number, whose easier one the book prices at -300: held to the book that one is 73%,
    # and an easier number is never less likely than the one it stands for. (Hockey's and college basketball's legs are
    # not held to the book's chance, gameparlays.BOOK_AGREE_SPORTS.)
    return {"line": line, "odds": int(odds), "p": easier, "moved": True} if easier > p else None


def version(legs: list, index: dict | None, joint=None, independent=None) -> dict | None:
    """The safer version of one parlay: ``{"book", "legs": [{"pick", "line", "odds", "p", "moved"}], "joint", "dec",
    "pays", "take", "moved"}`` (``pays``: its legs' prices multiplied, in American odds; ``take``: the least price worth
    taking it at, by the posted ticket's own rule), its legs in the ticket's own order; None where neither FanDuel nor
    DraftKings makes one.

    THE PRICE TO TAKE IT AT. A posted card says "Only at +264 or better" over its legs, and the safer one under it said only
    what it pays: 46% to land at -102, with no word that 46% wants +128. Each easier number stands at the book's price less
    its cut or under, so its legs always multiply to less than that: the reader is told, as they are for ours.

    ONE BOOK HAS ALL OF IT, so it is one slip: a leg with no easier number there keeps its own, if that book lists it.
    The book that moves most legs is taken, then the one that pays most. ``joint`` and ``independent``: the posted
    ticket's chance and its legs' chances multiplied. Legs that pull against each other keep the same share off; a
    link that helped is not counted again."""
    from . import parlays as P
    from .gameparlays import MAIN_NAMES, TAKE_EDGE, _dec, _price_words, _side_quotes, book_prices, pick_words
    legs = [l for l in legs or [] if isinstance(l, dict)]
    if len(legs) < 2 or not index:
        return None
    refused = P.refused_books(legs)
    quotes = [_side_quotes(l, index) for l in legs]
    best = None
    for key, name in MAIN_NAMES.items():
        if key in refused:
            continue
        made = []
        for l, q in zip(legs, quotes):
            m = _easier(l, key, q)
            if m is None:
                own = next((o for k, (_b, o) in book_prices(l, index).items() if P.book_key(k) == key), None)
                if own is None or not l.get("p"):
                    break
                m = {"line": l.get("line"), "odds": int(own), "p": round(float(l["p"]), 4), "moved": False}
            made.append(m)
        moved = sum(m["moved"] for m in made)
        if len(made) < len(legs) or not moved:
            continue
        dec = 1.0
        for m in made:
            dec *= _dec(m["odds"]) or 1.0
        if best is None or (moved, dec) > best[0]:
            best = ((moved, dec), name, made)
    if best is None:
        return None
    (moved, dec), name, made = best
    chance = 1.0
    for m in made:
        chance *= m["p"]
    try:
        chance *= min(1.0, float(joint) / float(independent))
        if chance <= float(joint):
            return None                                      # it would land no more often than the parlay it stands under
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    return {"book": name, "joint": round(chance, 4), "dec": round(dec, 4), "pays": _price_words(dec), "moved": moved,
            "take": _price_words((1.0 + TAKE_EDGE) / chance),
            "legs": [dict(m, pick=pick_words(dict(l, line=m["line"]))) for l, m in zip(legs, made)]}


def _now(safer: dict, legs: list, index: dict) -> None:
    """Each leg's price at the safer version's book in the latest pull, where it moved since it was posted (``now``),
    or that the book lists that number no longer (``gone``), and what they multiply to at those (``pays_now``, where one
    moved and all are listed): the numbers stay as posted, as a posted pick's do. Nothing once a leg's game is under way:
    a book's price is an in-game one then (as gameparlays.price_ticket)."""
    from . import parlays as P
    from .gameparlays import _dec, _price_words, _side_quotes, leg_under_way
    book, made, dec = P.book_key(safer.get("book")), safer.get("legs") or [], 1.0
    safer.pop("pays_now", None)
    for m in made:
        m.pop("now", None)
        m.pop("gone", None)
    if any(leg_under_way(l) for l in legs):
        return
    for m, l in zip(made, legs):
        got = [o for line, b, o in _side_quotes(l, index) if P.book_key(b) == book
               and abs(line - float(m.get("line"))) < 1e-6]
        if not got:
            m["gone"] = True
        elif max(got) != m.get("odds"):
            m["now"] = int(max(got))
        dec *= _dec(m.get("now") or m.get("odds")) or 1.0
    if any("now" in m for m in made) and not any(m.get("gone") for m in made):
        safer["pays_now"] = _price_words(dec)


def attach(x: dict | None, index: dict | None) -> int:
    """Each of a game's two- and three-leg parlays with its safer version under ``safer``, or ``{}`` where there is
    none; how many have one. Called wherever the tickets get their labels (gameparlays.label_tickets).

    ONCE POSTED IT STAYS. The lock copies a posted ticket back whole every build (gameparlays.hold_posted), this key
    with it: a version that is there is only priced again, and a ticket that went up without one is not given one an
    hour later that its record would not hold. Never raises: a ticket it cannot read simply has none."""
    n = 0
    for kind in KINDS:
        for t in (x or {}).get(kind) or []:
            if not isinstance(t, dict):
                continue
            if not on():
                t.pop("safer", None)
                continue
            try:
                legs = [l for l in t.get("legs") or [] if isinstance(l, dict)]
                if "safer" not in t:
                    t["safer"] = version(legs, index, t.get("joint"), t.get("independent")) or {}
                elif t["safer"] and index:
                    _now(t["safer"], legs, index)
            except Exception as exc:                         # noqa: BLE001
                print(f"  ⚠️ a parlay's safer version not made ({type(exc).__name__}: {exc})")
                t.setdefault("safer", {})
            n += bool(t.get("safer"))
    return n


def words(t: dict) -> dict:
    """``{"safer": {...}}`` for a ticket's card, or {}: the version as made, and ``ours``, what it stands beside: the
    posted parlay's chance and what its own legs multiply to."""
    s = (t or {}).get("safer")
    if not on() or not isinstance(s, dict) or not s.get("legs"):
        return {}
    return {"safer": dict(s, ours={k: v for k, v in (("joint", t.get("joint")), ("pays", t.get("naive_words"))) if v})}


def text(safer: dict | None) -> list:
    """The safer version as the copied report says it: one line."""
    if not isinstance(safer, dict) or not safer.get("legs"):
        return []
    from .gameparlays import _odds_words
    legs = " + ".join(f"{m.get('pick')} {_odds_words(m.get('odds'))}" for m in safer["legs"])
    return [f"Safer version, {float(safer.get('joint') or 0):.0%}: {legs}. The legs multiplied pay {safer.get('pays')} "
            f"at {safer.get('book')}" + (f"; take it at {safer['take']} or better" if safer.get("take") else "")]
