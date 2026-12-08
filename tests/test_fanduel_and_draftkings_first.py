"""FanDuel and DraftKings first: the price to take is theirs wherever either quotes the bet (8 December 2026).

Ethan: "make sure too remember that the main books everyone uses is FanDuel and draft kings and a lot of the bets u
recommend were not on there". Of the 800 NFL bets graded from 22 November to 7 December, 400 were priced at FanDuel
or DraftKings: the shop took the best number among nine books, and theScore Bet, BetRivers, Hard Rock, Caesars,
BetMGM, Fanatics and Fliff won the other half.

What is held here (engine/odds.MAIN_BOOKS, main_first, takes_main):
  * every shop takes FanDuel's or DraftKings' quote wherever either has the bet, the one paying more of the two,
    even where another book pays more: the props' over and under shops, the plain bettable field, the exchange-near
    shop and the scorers' shop; the field stands where neither quotes it;
  * the game lines read the same way, and the book named beside each price is the book that posts it: the
    moneyline, the total and the spread; a read of named books (the sharp anchor) is untouched;
  * Most Likely refuses a row still priced at another book ("not on FanDuel or DraftKings") and prices its
    alternate lines at the main books alone;
  * a parlay names a main book among the books with every leg, and a ticket only another book has whole ranks
    with the ones no single book has;
  * `QB_MAIN_BOOKS=off` shops every book again.

Run directly: `python3 tests/test_fanduel_and_draftkings_first.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as G  # noqa: E402
from engine import likely  # noqa: E402
from engine import odds as O  # noqa: E402
from engine.models import SportsbookLine  # noqa: E402
from engine.sources import oddsapi as A  # noqa: E402


class _Rule:
    """The rule on (the default) or off, for one block, whatever the process had."""

    def __init__(self, on: bool = True):
        self.on = on

    def __enter__(self):
        self.keep = os.environ.pop(O.MAIN_BOOKS_ENV, None)
        if not self.on:
            os.environ[O.MAIN_BOOKS_ENV] = "off"
        return self

    def __exit__(self, *a):
        os.environ.pop(O.MAIN_BOOKS_ENV, None)
        if self.keep is not None:
            os.environ[O.MAIN_BOOKS_ENV] = self.keep


def _ln(book, line, over=-110, under=-110):
    return SportsbookLine(book=book, line=line, over_odds=over, under_odds=under)


def test_the_names_read_either_way():
    assert O.is_main_book("FanDuel") and O.is_main_book("fanduel") and O.is_main_book("DraftKings")
    assert O.is_main_book("Draft Kings") and not O.is_main_book("BetRivers") and not O.is_main_book("")
    with _Rule():
        assert O.takes_main("DraftKings") and not O.takes_main("Hard Rock") and O.takes_main(""), \
            "a pick with no book named is for the other checks"
    with _Rule(on=False):
        assert O.takes_main("Hard Rock")


def test_the_prop_shops_take_a_main_book_wherever_one_has_it():
    field = [_ln("BetRivers", 24.5, -105, -115), _ln("DraftKings", 25.5, -110, -110),
             _ln("FanDuel", 25.5, -105, -115), _ln("Hard Rock", 24.5, +100, -120)]
    with _Rule():
        over = O.best_over_line(field)
        assert (over.book, over.line, over.odds) == ("FanDuel", 25.5, -105), over
        under = O.best_under_line(field)
        assert (under.book, under.line) == ("DraftKings", 25.5), under
        assert {ln.book for ln in O.bettable_lines(field)} == {"DraftKings", "FanDuel"}
        # neither main book quotes him: the field stands, for the boards to refuse
        rest = [_ln("BetRivers", 24.5, -105, -115), _ln("Hard Rock", 24.5, +100, -120)]
        assert O.best_over_line(rest).book == "Hard Rock"
    with _Rule(on=False):
        assert O.best_over_line(field).line == 24.5, "every book shopped again"


def test_an_exchange_or_a_longer_price_never_beats_a_main_book():
    class Q:
        def __init__(self, book, over):
            self.book, self.over_odds = book, over
    with _Rule():
        got = O.prefer_sportsbook([Q("Novig", 120), Q("Fliff", 125), Q("DraftKings", 105)])
        assert got.book == "DraftKings"
        best = A.best_scorer_price([{"book": "Caesars", "yes_odds": 210}, {"book": "FanDuel", "yes_odds": 180},
                                    {"book": "DraftKings", "yes_odds": 175}])
        assert best["book"] == "FanDuel" and best["yes_odds"] == 180, best
    with _Rule(on=False):
        best = A.best_scorer_price([{"book": "Caesars", "yes_odds": 210}, {"book": "FanDuel", "yes_odds": 180}])
        assert best["book"] == "Caesars"


def _event():
    def book(key, ml, total, spread):
        (h, a), (tl, to, tu), (sp, hs, as_) = ml, total, spread
        return {"key": key, "markets": [
            {"key": "h2h", "outcomes": [{"name": "Lakers", "price": h}, {"name": "Celtics", "price": a}]},
            {"key": "totals", "outcomes": [{"name": "Over", "point": tl, "price": to},
                                           {"name": "Under", "point": tl, "price": tu}]},
            {"key": "spreads", "outcomes": [{"name": "Lakers", "point": sp, "price": hs},
                                            {"name": "Celtics", "point": -sp, "price": as_}]}]}
    return {"bookmakers": [book("betrivers", (-105, -105), (221.5, -102, -108), (-1.5, -102, -108)),
                           book("fanduel", (-115, -105), (222.5, -110, -110), (-2.5, -110, -110)),
                           book("draftkings", (-112, -108), (222.5, -108, -112), (-2.5, -105, -115)),
                           book("hardrockbet", (-110, +100), (221.5, -105, -105), (-1.5, -105, -105)),
                           book("pinnacle", (-108, -102), (222.0, -104, -106), (-2.0, -104, -106))]}


TEAMS = {"Lakers": "LAL", "Celtics": "BOS"}


def test_the_game_lines_and_the_books_named_beside_them():
    ev = _event()
    with _Rule():
        assert A.parse_event_h2h(ev, TEAMS) == {"LAL": -112, "BOS": -105}
        assert A.best_h2h_books(ev, TEAMS) == {"LAL": "DraftKings", "BOS": "FanDuel"}
        assert A.parse_event_totals(ev) == (222.5, -108, -110)
        assert A.best_total_books(ev) == {"over": "DraftKings", "under": "FanDuel"}
        assert A.parse_event_spreads(ev, TEAMS, "LAL", "BOS") == (-2.5, -105, -110)
        assert A.best_spread_books(ev, TEAMS, "LAL", "BOS") == {"LAL": "DraftKings", "BOS": "FanDuel"}
        # a read of named books (the sharp anchor's own pair) is its own
        assert A.parse_event_totals(ev, only_books={"pinnacle"}) == (222.0, -104, -106)
    with _Rule(on=False):
        assert A.parse_event_h2h(ev, TEAMS) == {"LAL": -105, "BOS": +100}
    # a game neither main book prices: the field stands
    bare = {"bookmakers": [b for b in _event()["bookmakers"] if b["key"] in ("betrivers", "hardrockbet")]}
    with _Rule():
        assert A.parse_event_h2h(bare, TEAMS) == {"LAL": -105, "BOS": +100}


def _row(**kw):
    r = {"model_prob": 0.70, "odds": -120, "book": "DraftKings", "implied_prob": 0.66, "market": "hits", "player": "X"}
    r.update(kw)
    return r


def test_most_likely_refuses_a_row_neither_posts():
    with _Rule():
        assert likely.admissible(_row(book="Fanatics")) == "not on FanDuel or DraftKings"
        assert likely.admissible(_row(book="FanDuel")) == ""
    with _Rule(on=False):
        assert likely.admissible(_row(book="Fanatics")) == ""
    src = (ROOT / "engine" / "likely.py").read_text(encoding="utf-8")
    assert src.count("or not takes_main(book)") == 3, "every alternate-line price at the main books alone"


def test_a_parlay_names_a_main_book_and_ranks_one_only_another_book_has_last():
    legs = [{"player": "A", "market": "pts", "side": "over", "line": 20.5, "book": "", "odds": -110},
            {"player": "B", "market": "reb", "side": "over", "line": 8.5, "book": "", "odds": -110}]
    quotes = {("A", "pts", "over"): [(20.5, "BetRivers", -105), (20.5, "FanDuel", -115)],
              ("B", "reb", "over"): [(8.5, "BetRivers", -105), (8.5, "FanDuel", -120)]}
    keep = G._side_quotes
    try:
        G._side_quotes = lambda leg, index: quotes.get((leg["player"], leg["market"], leg["side"]), [])
        with _Rule():
            ob = G.one_book(legs, {"x": 1})
            assert ob["book"] == "FanDuel", ob
            rank = G.book_ranker({"x": 1})
            assert rank({"legs": legs}) == 0
            only = {("A", "pts", "over"): [(20.5, "BetRivers", -105)], ("B", "reb", "over"): [(8.5, "BetRivers", -105)]}
            G._side_quotes = lambda leg, index: only.get((leg["player"], leg["market"], leg["side"]), [])
            assert G.one_book(legs, {"x": 1})["book"] == "BetRivers", "the card still says who has it"
            assert G.book_ranker({"x": 1})({"legs": legs}) == 2, "ranked with the ones no main book can take"
        G._side_quotes = lambda leg, index: quotes.get((leg["player"], leg["market"], leg["side"]), [])
        with _Rule(on=False):
            assert G.one_book(legs, {"x": 1})["book"] == "BetRivers", "every book again: the one paying most"
    finally:
        G._side_quotes = keep


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
