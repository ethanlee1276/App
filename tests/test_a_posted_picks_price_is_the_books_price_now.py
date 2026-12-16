"""A report's posted picks say the book's price now, and keep the price they posted at (16 December 2026).

The owner: "We will take the picks at the price we get them then never remove the picks and just update the
prices for the user." Once a game's picks post, its card is the one it posted, as posted
(gamereport.picks_timeline), prices and all, while the books move. What these hold
(engine/gamereport.price_card_now):

  * each posted pick on the card, the value picks' too, says the best price a book in the latest pull lists at
    its own number and side (gameparlays.price_now): ``now_price``, in the card's words;
  * a pick whose number the books have moved off says so, with the nearest number a book has (``now_gone``);
  * the pick, its ``price`` (the one it posted at) and its ``bet`` (what the record grades) are as posted, and the
    kept card the report reads them from is not written;
  * a read, a game bet and a pick the pull cannot speak for say nothing new, and an earlier build's price is never
    said as today's;
  * the board's quotes are read once for every game's card on it, and afresh for a new board.

    python3 tests/test_a_posted_picks_price_is_the_books_price_now.py
"""
import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as GR  # noqa: E402
from engine.reportlog import game_key  # noqa: E402

GAME = {"away": "SAS", "home": "CLE", "date": "2026-12-15", "kickoff": "2026-12-16T01:00:00Z"}


def _row(player, market, quotes):
    return {"player": player, "market": market, "line": quotes[0][1], "side": "OVER",
            "all_lines": [{"book": b, "line": ln, "over_odds": o, "under_odds": u} for b, ln, o, u in quotes]}


def _board():
    return {"recommendations": [
        _row("James Harden", "player_rebounds", [("FanDuel", 3.5, -220, 170), ("DraftKings", 3.5, -235, 180)]),
        _row("Donovan Mitchell", "player_assists", [("FanDuel", 4.5, -130, 105), ("DraftKings", 4.5, -125, 100)]),
        _row("Evan Mobley", "player_points", [("FanDuel", 15.5, 105, -125)]),
        # The read's prop is priced too: a read still says no price.
        _row("Jarrett Allen", "player_rebounds", [("FanDuel", 9.5, -120, -110)]),
    ]}


def _item(rank, player, market, line, price, **kw):
    return dict({"rank": rank, "player": player, "pick": f"{player} over {line}", "price": price,
                 "bet": {"market": market, "side": "over", "line": line, "player": player, "team": "CLE"}}, **kw)


def _card():
    return {"key": "card", "title": "Our picks for this game", "posted_at": "2026-12-15T23:30:00Z", "blocks": [
        {"type": "picks", "items": [
            _item(1, "James Harden", "player_rebounds", 3.5, "FanDuel −230"),
            _item(2, "Donovan Mitchell", "player_assists", 3.5, "DraftKings −250"),
            # A read is not a bet: no price to say.
            _item(3, "Jarrett Allen", "player_rebounds", 9.5, "", read_only="A read, not a bet"),
            # A game bet: the pull carries no game line.
            {"rank": 4, "pick": "Cavaliers −4.5", "price": "FanDuel −110",
             "bet": {"market": "spread", "side": "cle", "line": -4.5, "team": "CLE", "game": True}},
            # An earlier build's price for a prop the pull no longer carries.
            _item(5, "Max Strus", "player_threes", 1.5, "FanDuel −150", now_price="FanDuel −140")]},
        {"type": "h", "text": GR.VALUE_HEAD},
        {"type": "picks", "group": "value", "items": [
            dict(_item(1, "Evan Mobley", "player_points", 15.5, "FanDuel +110"), group="value")]}]}


def _ctx(result):
    return SimpleNamespace(g=GAME, sport="nba", result=result, away="SAS", home="CLE")


def _items(card):
    return [it for b in card["blocks"] if b.get("type") == "picks" for it in b["items"]]


def test_each_posted_pick_says_the_books_price_now_and_keeps_its_own():
    card = _card()
    before = copy.deepcopy(card)
    GR.price_card_now(_ctx(_board()), [card])
    got = _items(card)
    assert got[0]["now_price"] == "FanDuel −220", got[0]
    assert got[1]["now_gone"] == ("No book in our latest pull lists 3.5 now "
                                  "(the nearest number a book has is 4.5, DraftKings −125)"), got[1]
    assert "now_price" not in got[1]
    for i in (2, 3, 4):
        assert not any(k in got[i] for k in GR.CARD_NOW_KEYS), got[i]
    # The value pick too.
    assert got[5]["now_price"] == "FanDuel +105", got[5]
    # What posted is as posted: its price and the bet the record grades.
    for was, now in zip(_items(before), got):
        assert (now["price"], now["bet"], now["pick"]) == (was["price"], was["bet"], was["pick"])


def test_a_later_build_reads_the_kept_card_and_never_writes_it():
    kept_card = _card()
    kept = {"card": kept_card, "at": kept_card["posted_at"], "sections": {}}
    result = dict(_board(), **{GR.PICKS_POSTED_KEY: {game_key(GAME): kept}})
    was = copy.deepcopy(kept)
    fresh = {"key": "card", "title": "Our picks for this game", "blocks": [{"type": "picks", "items": [
        _item(1, "Someone Else", "player_points", 20.5, "FanDuel −110")]}]}
    other = {"key": "matchup", "title": "The matchup", "blocks": [{"type": "p", "text": "updates every build"}]}
    out = GR.picks_timeline(_ctx(result), [fresh, other])
    card = next(s for s in out if s.get("key") == "card")
    assert [it.get("player") for it in _items(card)] == [it.get("player") for it in _items(kept_card)]
    assert _items(card)[0]["now_price"] == "FanDuel −220"
    # Each pick as it posted: its price and the bet the record grades.
    assert [(it["price"], it.get("bet")) for it in _items(card)] == \
        [(it["price"], it.get("bet")) for it in _items(kept_card)]
    assert kept == was, "the kept card is read, never written"
    assert out[1] is other


def test_with_no_pull_a_posted_card_says_no_price_now():
    card = _card()
    GR.price_card_now(_ctx({}), [card])
    assert not any(k in it for it in _items(card) for k in GR.CARD_NOW_KEYS)


def test_a_boards_quotes_are_read_once_for_every_games_card():
    # Through the tickets' own reads of the board (gameparlays.quote_index, `_board_reads`): one board's every
    # book's number is read once, however many games' cards are priced on it (149 ms for a 2,400-row board on the
    # build machine, measured 16 December 2026, which fifteen posted games would pay fifteen times a build).
    from engine import sliplive
    real, calls = sliplive.quote_index, []
    sliplive.quote_index = lambda board: calls.append(1) or real(board)
    try:
        board = _board()
        for _game in range(3):
            card = _card()
            GR.price_card_now(_ctx(board), [card])
            assert _items(card)[0]["now_price"] == "FanDuel −220"
        assert len(calls) == 1, f"read {len(calls)} times for three games on one board"
        GR.price_card_now(_ctx(_board()), [_card()])
        assert len(calls) == 2, "a new board is read afresh"
    finally:
        sliplive.quote_index = real


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
