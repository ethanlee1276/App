"""Tomorrow's game of a series never prices tonight's card.

30 December 2026, the audit of what happens when something breaks: the odds feed lists every game to come, and a
series puts the same two clubs on it two and three days running, home side unchanged. The day window is a day wide
either side, the pair is the same and so is the home side, so the LATER game's moneyline, spread and total were
written over tonight's, and a man's quotes for both days stood on one row. Every baseball series, and basketball's
and hockey's two in a row in one building.

Run directly: `python3 tests/test_tomorrows_game_of_a_series_never_prices_tonights_card.py`
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.models import Game, Prop, SportsbookLine, Weather            # noqa: E402
from engine.sources import oddsapi as O                                  # noqa: E402

TONIGHT, NOON_AFTER, NIGHT_AFTER = "2026-08-14T23:10:00Z", "2026-08-15T17:05:00Z", "2026-08-15T23:10:00Z"
HOME, AWAY = "Boston Red Sox", "New York Yankees"


class _Slate:
    def __init__(self, games, props=()):
        self.games, self.props, self.date = games, list(props), "2026-08-14"


def _game(kickoff=TONIGHT, date="2026-08-14", number=1):
    g = Game(home="BOS", away="NYY", weather=Weather(), date=date, kickoff=kickoff)
    g.game_number = number
    return g


def _prop():
    return Prop(player="Aaron Judge", team="NYY", opponent="BOS", position="OF", market="total_bases", logs=[],
                career_avg=2.0, vs_opponent_avg=None, lines=[SportsbookLine(book="proxy", line=1.5)], usage_role="")


def _ev(ident, when, ml, total, line):
    h, a = ml
    return {"id": ident, "home_team": HOME, "away_team": AWAY, "commence_time": when, "bookmakers": [
        {"key": "draftkings", "title": "DraftKings", "markets": [
            {"key": "h2h", "outcomes": [{"name": HOME, "price": h}, {"name": AWAY, "price": a}]},
            {"key": "totals", "outcomes": [{"name": "Over", "price": -110, "point": total},
                                           {"name": "Under", "price": -110, "point": total}]},
            {"key": "spreads", "outcomes": [{"name": HOME, "price": 150, "point": -1.5},
                                            {"name": AWAY, "price": -170, "point": 1.5}]},
            {"key": "batter_total_bases", "outcomes": [
                {"name": "Over", "description": "Aaron Judge", "price": -115, "point": line},
                {"name": "Under", "description": "Aaron Judge", "price": -105, "point": line}]}]}]}


NOW = _ev("tonight", TONIGHT, (-150, 130), 8.5, 1.5)
LATER = _ev("tomorrow", NIGHT_AFTER, (120, -140), 10.5, 2.5)
NOON = _ev("noon", NOON_AFTER, (105, -125), 9.5, 2.5)


def _pull(events, games, props=()):
    """The prop pull's result, the slate it priced, and the events it bought."""
    bought = []

    def fetch(eid, key, markets=None, books=None, ttl=300, sport="nfl", cache_only=False):
        bought.append(eid)
        return next(e for e in events if e["id"] == eid), O.Quota("491", "9")
    slate = _Slate(games, props)
    kept = O.list_events, O.fetch_event_odds
    O.list_events = lambda key, ttl=300, sport="nfl", cache_only=False: [dict(e) for e in events]
    O.fetch_event_odds = fetch
    try:
        res = O.apply_odds_to_slate(slate, api_key="k", sport="mlb", cache_only=False)
    finally:
        O.list_events, O.fetch_event_odds = kept
    return res, slate, bought


def _board(events, games):
    slate = _Slate(games)
    kept = O.fetch_sport_odds, O.sport_cache_age
    O.fetch_sport_odds = lambda *a, **k: ([dict(e) for e in events], O.Quota("491", "9"))
    O.sport_cache_age = lambda *a, **k: 0.0
    try:
        return O.apply_board_lines_to_slate(slate, api_key="k", sport="mlb"), slate
    finally:
        O.fetch_sport_odds, O.sport_cache_age = kept


def test_the_card_keeps_tonights_prices_and_tomorrows_game_is_not_bought():
    for later in (LATER, NOON):
        for events in ([NOW, later], [later, NOW]):
            res, slate, bought = _pull(events, [_game()], [_prop()])
            g, p = slate.games[0], slate.props[0]
            assert (g.home_ml, g.away_ml, g.total) == (-150, 130, 8.5), (g.home_ml, g.away_ml, g.total)
            assert {ln.line for ln in p.lines} == {1.5}, "tomorrow's number stands on tonight's row"
            assert bought == ["tonight"], f"credits spent on another day's game: {bought}"
            assert res.other_day_events == 1 and not res.dropped_events, res


def test_the_one_request_for_every_game_keeps_them_apart_too():
    for events in ([NOW, LATER], [LATER, NOW], [NOW, NOON]):
        res, slate = _board(events, [_game()])
        g = slate.games[0]
        assert (g.home_ml, g.away_ml, g.total) == (-150, 130, 8.5), (g.home_ml, g.away_ml, g.total)
        assert res.other_day_events == 1 and res.games_priced == 1, res


def test_a_finished_game_is_not_priced_off_the_next_one():
    """Late at night the feed has dropped the game that ended and lists only tomorrow's."""
    _res, slate, bought = _pull([LATER], [_game()], [_prop()])
    assert slate.games[0].home_ml == 0 and bought == []
    assert _board([LATER], [_game()])[1].games[0].home_ml == 0


def test_a_days_two_games_still_get_their_own_prices():
    first, second = _game("2026-08-14T17:05:00Z", number=1), _game(TONIGHT, number=2)
    noon_today = _ev("game1", "2026-08-14T17:05:00Z", (-105, -115), 9.0, 1.5)
    _res, slate, bought = _pull([noon_today, NOW, NOON], [first, second])
    assert (first.home_ml, second.home_ml) == (-105, -150), (first.home_ml, second.home_ml)
    assert bought == ["game1", "tonight"]


def test_a_start_that_moved_or_is_not_known_yet_still_finds_its_price():
    # a rain delay of three hours, and a tip filed at midnight of its own day until it is announced
    for kickoff, when in ((TONIGHT, "2026-08-15T02:10:00Z"), ("2026-08-14T04:00:00Z", TONIGHT)):
        _res, slate = _board([_ev("tonight", when, (-150, 130), 8.5, 1.5)], [_game(kickoff)])
        assert slate.games[0].home_ml == -150, (kickoff, when)
    # football's kickoff is a bare clock: its games are told apart by their date, as before
    _res, slate = _board([NOW], [_game("19:10")])
    assert slate.games[0].home_ml == -150


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
