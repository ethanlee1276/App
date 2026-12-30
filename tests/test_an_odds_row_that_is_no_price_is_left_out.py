"""A row of the odds feed that is no price is left out: it never tops a card and never stops a board.

30 December 2026, the audit of what happens when something breaks. A price of 1, 0 or 1.91 (a market shut, or quoted
in another odds format) read as "+1", which beats the -110 beside it, so it was the best price on the game's moneyline,
spread and total; the props' own shop has refused such numbers since August (odds.is_quotable), the game lines never
asked. A price in words, a line that is no number or an empty list stopped the whole build, and every free build after
it until the next paid pull.

Run directly: `python3 tests/test_an_odds_row_that_is_no_price_is_left_out.py`
"""
import copy
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import nba_build as N                                                     # noqa: E402
from engine import pricedplayers as PP                                    # noqa: E402
from engine.sources import oddsapi as O                                   # noqa: E402

KICK = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
HOME, AWAY = "Boston Celtics", "Miami Heat"


def _book(key, home, away, both=-110):
    def pair(a, b, **k):
        return [{"name": a, "price": both, **k}, {"name": b, "price": both, **k}]
    return {"key": key, "title": key, "markets": [
        {"key": "h2h", "outcomes": [{"name": HOME, "price": home}, {"name": AWAY, "price": away}]},
        {"key": "totals", "outcomes": pair("Over", "Under", point=221.5)},
        {"key": "spreads", "outcomes": [{"name": HOME, "price": both, "point": -3.5},
                                        {"name": AWAY, "price": both, "point": 3.5}]},
        {"key": "player_points", "outcomes": pair("Over", "Under", point=22.5, description="Jaylen Brown")}]}


def _game():
    return {"id": "e1", "commence_time": KICK, "home_team": HOME, "away_team": AWAY,
            "bookmakers": [_book("draftkings", -170, 145), _book("fanduel", -165, 140, -112)]}


def _board(ev, events=None):
    """The pull for one game off the disk, through the real reader: (the game, its props, the game's own lines)."""
    d = Path(tempfile.mkdtemp())
    keep, save = O.CACHE_DIR, PP.Tracker.save
    O.CACHE_DIR, PP.Tracker.save = d, lambda *a, **k: None
    try:
        (d / "odds_events_nba.json").write_text(json.dumps(events or [{k: v for k, v in ev.items() if k != "bookmakers"}]))
        cfg = O.SPORT_CONFIG["nba"]
        asked = list(cfg["markets"]) + list(cfg.get("scorers") or {}) + list(cfg.get("alternates") or {}) \
            + ["h2h", "totals", "spreads"]
        (d / O.event_cache_name("e1", asked, None, "nba")).write_text(json.dumps(ev))
        (d / "odds_board_nba_lines.json").write_text(json.dumps([ev]))
        slate = N._Slate([N._Game("BOS", "MIA", KICK)], [N._Prop("Jaylen Brown", "pts", "BOS")])
        O.apply_odds_to_slate(slate, sport="nba", cache_only=True)
        lines = N._Slate([N._Game("BOS", "MIA", KICK)], [])
        O.apply_board_lines_to_slate(lines, sport="nba", cache_only=True)
        return slate.games[0], slate.props[0], lines.games[0]
    finally:
        O.CACHE_DIR, PP.Tracker.save = keep, save


def _numbers(g):
    return (g.home_ml, g.away_ml, g.total, g.total_over_odds, g.spread, g.spread_home_odds)


GOOD, WITHOUT_ONE_BOOK = (-165, 145, 221.5, -110, -3.5, -110), (-165, 140, 221.5, -112, -3.5, -112)


def test_a_number_no_book_could_post_never_tops_the_card():
    g, _p, b = _board(_game())
    assert _numbers(g) == _numbers(b) == GOOD
    for price in (1, 1.0, 1.91, 0, -97, 99, None, True, "EVEN", "", [], "1.95"):
        ev = _game()
        for m in ev["bookmakers"][0]["markets"]:
            for o in m["outcomes"]:
                o["price"] = price
        g, p, b = _board(ev)
        assert _numbers(g) == _numbers(b) == WITHOUT_ONE_BOOK, (price, _numbers(g), _numbers(b))
        assert g.home_ml_book == b.home_ml_book == "FanDuel", (price, g.home_ml_book)
        assert [(ln.book, ln.over_odds) for ln in p.lines] == [("FanDuel", -112)], (price, p.lines)


def test_one_odd_row_costs_that_row_and_never_the_build():
    rows = ("oops", None, 7, {"name": "Over", "price": -110, "point": "abc", "description": "Jaylen Brown"},
            {"name": 5, "price": 400, "point": 221.5}, {"name": "Over", "description": 9, "price": 400, "point": 22.5},
            {"name": "Over", "description": "Jaylen Brown", "price": 400, "point": float("inf")}, {})
    for row in rows:
        ev = _game()
        for bm in ev["bookmakers"]:
            for m in bm["markets"]:
                m["outcomes"].insert(0, row)
        g, p, b = _board(ev)
        assert _numbers(g) == _numbers(b) == GOOD, (row, _numbers(g))
        assert {ln.line for ln in p.lines} == {22.5} and len(p.lines) == 2, (row, p.lines)


def test_an_empty_place_where_a_list_was_is_an_empty_list():
    for where in ("books", "markets", "outcomes", "a book", "a market"):
        ev = _game()
        first = ev["bookmakers"][0]
        if where == "markets":
            first["markets"] = None
        elif where == "outcomes":
            for m in first["markets"]:
                m["outcomes"] = None
        elif where == "a book":
            ev["bookmakers"][0] = None
        elif where == "a market":
            first["markets"] = [None, "h2h"]
        elif where == "books":
            ev["bookmakers"] = [None, *ev["bookmakers"][1:]]
        g, _p, b = _board(ev)
        assert _numbers(g) == _numbers(b) == WITHOUT_ONE_BOOK, (where, _numbers(g), _numbers(b))


def test_a_game_on_the_list_without_its_id_is_passed_over():
    good = {k: v for k, v in _game().items() if k != "bookmakers"}
    odd = [{k: v for k, v in good.items() if k != "id"}, {**good, "id": None}, "oops", None]
    g, _p, _b = _board(_game(), events=[*odd, good])
    assert _numbers(g) == GOOD


def test_a_good_payload_comes_through_as_it_was():
    for whole in (_game(), [_game(), _game()], {"timestamp": "x", "data": _game()}, {"timestamp": "x", "data": [_game()]},
                  [{"id": "e1", "home_team": HOME}], []):
        assert O._readable(copy.deepcopy(whole)) == whole


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
