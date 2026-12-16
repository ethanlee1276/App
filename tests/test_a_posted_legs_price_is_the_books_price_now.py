"""A posted ticket's legs say the book's price now, and keep the price they went up at (16 December 2026).

The owner, with the Parlays page beside a book's screen: "We state 1 line the books offer the other so we need
to be showing the updated book prices. We will take the picks at the price we get them then never remove the
picks and just update the prices for the user." A posted ticket is held exactly as it posted
(gameparlays.hold_posted), each leg at the price it went up at, while the books move: the owner's Spurs at
Cavaliers ticket read Harden -230 FanDuel, Castle -218 DraftKings and Mitchell -250 DraftKings above "One book has
every leg now: FanDuel (-230, -220, -270)".

What these hold (engine/gameparlays.price_now, price_ticket, label_tickets, now_words; engine/sgpx._price_books):

  * a leg's price now is the best a book in the latest pull lists at its own number and side, FanDuel's or
    DraftKings' where either lists it, else another book a reader can bet (never a sharp book), its own book on a tie;
  * a leg whose number the books have moved off says so, with the nearest number a book has; a leg the pull cannot
    speak for (a game leg, a prop not on file) says nothing;
  * every build writes it afresh, on a posted ticket held as posted, and the leg's own price (the record's,
    journal_rows) is never touched;
  * the report's ticket card says both: the price it went up at and the price now;
  * an SGPX ticket kept in its file keeps its legs as they went up; the copy shown carries the price now;
  * once a leg's game is under way (the board's games say so, or its own kickoff has passed) it says no price now:
    a book's price then is an in-game one, never the price to take a pre-game pick at.

    python3 tests/test_a_posted_legs_price_is_the_books_price_now.py
"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP  # noqa: E402
from engine import sgpx as SG  # noqa: E402
from engine import sliplive  # noqa: E402


def _row(player, market, quotes, alt=()):
    """A board prop row with each book's main number (``quotes``: (book, line, over, under)) and its ladder."""
    return {"player": player, "market": market, "line": quotes[0][1], "side": "OVER",
            "all_lines": [{"book": b, "line": ln, "over_odds": o, "under_odds": u} for b, ln, o, u in quotes],
            "alt_lines": [{"book": b, "line": ln, "over_odds": o, "under_odds": u} for b, ln, o, u in alt]}


def _index():
    return sliplive.quote_index({"recommendations": [
        # Harden over 3.5 rebounds: FanDuel -220 and DraftKings -235 now; a sharp book's -200 and a third book's
        # -190 are no price for a reader at a main book.
        _row("James Harden", "player_rebounds", [("FanDuel", 3.5, -220, 170), ("DraftKings", 3.5, -235, 180),
                                                 ("Pinnacle", 3.5, -200, 165), ("BetMGM", 3.5, -190, 150)]),
        # Castle over 4.5 rebounds: neither main book lists it now, a third book does.
        _row("Stephon Castle", "player_rebounds", [("BetMGM", 4.5, -210, 160)]),
        # Mitchell over 3.5 assists: the books have moved to 4.5 (and a ladder at 2.5).
        _row("Donovan Mitchell", "player_assists", [("FanDuel", 4.5, -130, 105), ("DraftKings", 4.5, -125, 100)],
             alt=[("FanDuel", 2.5, -600, None)]),
        # A tie: both main books at -240.
        _row("Evan Mobley", "player_rebounds", [("FanDuel", 8.5, -240, 180), ("DraftKings", 8.5, -240, 180)]),
    ]})


def _leg(player, market, line, odds, book, side="OVER"):
    return {"player": player, "team": "CLE", "market": market, "side": side, "line": line, "odds": odds,
            "book": book, "p": 0.66}


def test_the_price_now_is_the_best_main_books_at_the_legs_own_number():
    idx = _index()
    assert GP.price_now(_leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel"), idx) == \
        {"odds": -220, "book": "FanDuel"}
    # Its own book on a tie.
    assert GP.price_now(_leg("Evan Mobley", "player_rebounds", 8.5, -250, "DraftKings"), idx)["book"] == "DraftKings"
    assert GP.price_now(_leg("Evan Mobley", "player_rebounds", 8.5, -250, "FanDuel"), idx)["book"] == "FanDuel"
    # Neither main book lists it: another a reader can bet, never the sharp book.
    assert GP.price_now(_leg("Stephon Castle", "player_rebounds", 4.5, -218, "DraftKings"), idx) == \
        {"odds": -210, "book": "BetMGM"}
    # The under at Harden's number is its own price.
    assert GP.price_now(_leg("James Harden", "player_rebounds", 3.5, 160, "FanDuel", side="UNDER"), idx) == \
        {"odds": 180, "book": "DraftKings"}


def test_a_number_the_books_moved_off_says_so_and_a_leg_the_pull_cannot_read_says_nothing():
    idx = _index()
    gone = GP.price_now(_leg("Donovan Mitchell", "player_assists", 3.5, -250, "DraftKings"), idx)
    # The nearest number, at the book paying most there.
    assert gone == {"gone": True, "near": (4.5, "DraftKings", -125)}, gone
    # A prop not on file, a game leg, and no pull at all: nothing to say.
    assert GP.price_now(_leg("Nobody Here", "player_rebounds", 3.5, -200, "FanDuel"), idx) is None
    assert GP.price_now({"team": "CLE", "market": "spread", "side": "CLE", "line": -4.5, "odds": -110,
                         "book": "FanDuel", "_game_leg": True}, idx) is None
    assert GP.price_now(_leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel"), {}) is None


def _posted_game():
    t = {"joint": 0.29, "legs": [_leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel"),
                                 _leg("Stephon Castle", "player_rebounds", 4.5, -218, "DraftKings"),
                                 _leg("Donovan Mitchell", "player_assists", 3.5, -250, "DraftKings")]}
    return {"home": "CLE", "away": "SAS", "date": "2026-12-15", "threes": [t], "twos": [], "scorers": []}


def test_a_held_ticket_keeps_its_posted_prices_and_says_the_books_now():
    x = _posted_game()
    posted = copy.deepcopy(x)
    GP.label_tickets(x, "nba", _index(), {})
    legs = x["threes"][0]["legs"]
    for was, now in zip(posted["threes"][0]["legs"], legs):
        assert (now["odds"], now["book"]) == (was["odds"], was["book"]), "the price it went up at is never touched"
    assert (legs[0]["now_odds"], legs[0]["now_book"], legs[0]["now_listed"]) == (-220, "FanDuel", True)
    assert (legs[1]["now_odds"], legs[1]["now_book"]) == (-210, "BetMGM")
    assert legs[2]["now_listed"] is False and legs[2]["now_near"] == [4.5, "DraftKings", -125]
    assert "now_odds" not in legs[2]
    # The record journals the price each leg went up at.
    rows = GP.journal_rows({"games": [x]})
    assert [r["odds"] for r in rows] == [-230, -218, -250], rows
    # A later build that cannot read the books says nothing it read before.
    GP.label_tickets(x, "nba", None, None)
    assert not any(k in leg for leg in x["threes"][0]["legs"] for k in GP.NOW_KEYS)


def test_the_reports_ticket_card_says_the_price_it_went_up_at_and_the_price_now():
    x = _posted_game()
    GP.label_tickets(x, "nba", _index(), {})
    legs = GP.card(x["threes"][0], 1, "three", "nba")["legs"]
    assert legs[0]["price"] == "-230 FanDuel" and legs[0]["now"] == "-220 FanDuel", legs[0]
    assert legs[1]["price"] == "-218 DraftKings" and legs[1]["now"] == "-210 BetMGM", legs[1]
    assert "now" not in legs[2] and legs[2]["now_gone"] == (
        "No book in our latest pull lists 3.5 now (the nearest number a book has is 4.5, DraftKings -125)"), legs[2]
    # A leg no build has priced says nothing new.
    plain = GP.card(_posted_game()["threes"][0], 1, "three", "nba")["legs"][0]
    assert "now" not in plain and "now_gone" not in plain


def test_an_sgpx_ticket_kept_as_it_went_up_shows_a_copy_at_the_price_now():
    kept_leg = _leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel")
    t = {"legs": [kept_leg, _leg("Evan Mobley", "player_rebounds", 8.5, -250, "DraftKings")]}
    shown = dict(t)
    SG._price_books([shown], (_index(), {}, None), "nba")
    assert shown["legs"][0]["now_odds"] == -220 and shown["legs"][1]["now_book"] == "DraftKings"
    assert "now_odds" not in kept_leg and t["legs"][0] is kept_leg, "the kept file's leg is not written"


def test_a_leg_whose_game_is_under_way_says_no_price_now():
    import datetime as dt
    clock = dt.datetime(2026, 12, 16, 1, 30, tzinfo=dt.timezone.utc)
    # By its own kickoff: an hour before, priced; half an hour after and a day after, not.
    for start, priced in (("2026-12-16T02:30:00Z", True), ("2026-12-16T01:00:00Z", False),
                          ("2026-12-15T01:00:00Z", False)):
        t = {"legs": [dict(_leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel"), kickoff=start,
                           now_odds=-999, now_book="Old", now_listed=True)]}
        GP.price_ticket(t, _index(), {}, now=clock)
        leg = t["legs"][0]
        assert (leg.get("now_odds") == -220) is priced and leg.get("now_odds") != -999, (start, leg)
        assert (leg["odds"], leg["book"]) == (-230, "FanDuel")
    # By the board's own games (hockey's rows carry no kickoff of their own): a kept SGPX ticket's leg in a game
    # under way says no price now; one still to start does.
    board = {"games": [{"home": "CLE", "away": "SAS", "date": "2026-12-15", "live": {"state": "live"}},
                       {"home": "BOS", "away": "NYK", "date": "2026-12-15", "live": {"state": "pre"},
                        "kickoff": "2099-12-15T01:00:00Z"}]}
    shown = {"legs": [dict(_leg("James Harden", "player_rebounds", 3.5, -230, "FanDuel"), home="CLE", away="SAS"),
                      dict(_leg("Evan Mobley", "player_rebounds", 8.5, -250, "DraftKings"), team="BOS", home="BOS",
                           away="NYK")]}
    SG._price_books([shown], (_index(), {}, None), "nba")
    assert SG._now_off_under_way([shown], board) == 1
    assert not any(k in shown["legs"][0] for k in GP.NOW_KEYS), shown["legs"][0]
    assert shown["legs"][1]["now_book"] == "DraftKings", shown["legs"][1]
    assert SG._now_off_under_way([shown], None) == 0, "no board, no game it can say is under way"
    # A kept slot is shown with the board whose games say so (sgpx.attach).
    src = (ROOT / "engine" / "sgpx.py").read_text(encoding="utf-8")
    assert src.index("_price_books(e[k], books, sp)") < src.index("_now_off_under_way(e[k], result)")


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
