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
  * a board pricing "the number most books post" takes the number a main book posts (odds.main_number), and
    basketball's and hockey's shops name each side's own book (the Under named the Over's before);
  * every board refuses to recommend a price neither main book posts (odds.NOT_MAIN): basketball's gate,
    football's and baseball's rules (the "book" check, counted in the funnel), hockey's Edge board, the game
    lines (gamebets.apply_loss_veto), the long shots (no grade), the NBA doubles and the one board's matchup
    picks and scenarios;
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


def test_a_board_pricing_the_most_quoted_number_takes_one_a_main_book_posts():
    groups = {24.5: [_ln("BetRivers", 24.5), _ln("Hard Rock", 24.5), _ln("Caesars", 24.5)],
              25.5: [_ln("FanDuel", 25.5), _ln("Fliff", 25.5)]}
    with _Rule():
        assert O.main_number(groups, key=lambda kv: len(kv[1]))[0] == 25.5
        assert O.main_number({24.5: groups[24.5]}, key=lambda kv: len(kv[1]))[0] == 24.5, "the field where none does"
    with _Rule(on=False):
        assert O.main_number(groups, key=lambda kv: len(kv[1]))[0] == 24.5, "the most-quoted number again"
    assert O.main_number({}, key=len) is None


def test_basketball_and_hockey_name_each_sides_own_book_and_a_main_number():
    import nba_build
    import nhl_build
    lines = [_ln("BetRivers", 24.5, -105, -105), _ln("Hard Rock", 24.5, -102, -118), _ln("Caesars", 24.5),
             _ln("FanDuel", 25.5, -110, -112), _ln("DraftKings", 25.5, -120, -102)]
    with _Rule():
        assert nba_build.best_two_way(lines) == (25.5, -110, -102, "FanDuel", "DraftKings")
        assert nhl_build.best_price(lines) == (25.5, -110, -102, "FanDuel", "DraftKings")
    with _Rule(on=False):
        assert nba_build.best_two_way(lines) == (24.5, -102, -105, "Hard Rock", "BetRivers"), \
            "the Under names the book quoting the Under's price"
        assert nhl_build.best_price(lines)[3:] == ("Hard Rock", "BetRivers")


def _hoops_prop(**kw):
    prop = {"player": "X", "team": "BOS", "opponent": "NYK", "market": "pts", "line": 24.5,
            "over_odds": -110, "under_odds": -110, "book": "FanDuel", "minutes": [34, 33, 35, 36, 34, 33, 35, 34],
            "values": [26, 24, 30, 22, 27, 25, 29, 23], "is_starter": True, "spread": -4.0, "is_favorite": True,
            "game_total": 228.0, "rest": "1day"}
    prop.update(kw)
    return prop


def test_basketballs_gate_refuses_a_price_neither_main_book_posts():
    from engine.hoops import for_league
    from engine.nba.pipeline import evaluate_prop
    tune = for_league("nba")
    with _Rule():
        card = evaluate_prop(_hoops_prop(book="BetRivers", under_book="BetRivers"), tune)
        assert card["kind"] == "near_miss" and any(f.startswith(O.NOT_MAIN) for f in card["fails"]), card
        card = evaluate_prop(_hoops_prop(), tune)
        assert not any(f.startswith(O.NOT_MAIN) for f in card.get("fails") or []), card
        under = evaluate_prop(_hoops_prop(line=26.5, under_book="DraftKings"), tune)
        over = evaluate_prop(_hoops_prop(line=24.5, under_book="DraftKings"), tune)
        assert (under["side"], under["book"]) == ("UNDER", "DraftKings"), "the Under is DraftKings' price"
        assert (over["side"], over["book"]) == ("OVER", "FanDuel")
    with _Rule(on=False):
        card = evaluate_prop(_hoops_prop(book="BetRivers", under_book="BetRivers"), tune)
        assert not any(f.startswith(O.NOT_MAIN) for f in card.get("fails") or [])


def test_footballs_and_baseballs_rules_refuse_a_price_neither_main_book_posts():
    from types import SimpleNamespace as NS
    from engine.rules import apply_rules
    from engine.census import GATE_WORDS
    rec = NS(grade="A", confidence=8.0, edge=0.06, odds=-110, has_market=True, book="Hard Rock")
    prop = NS(player="P", market="rush_yds", team="AAA", opponent="BBB", injury_status="", status="")
    game = NS(live=None, date="", kickoff="", injuries=[], weather=None)
    with _Rule():
        d = apply_rules(rec, prop, game)
        book = [c for c in d.checks if c["key"] == "book"]
        assert not d.recommend and book and not book[0]["passed"], d
        assert any(w.startswith("Not on FanDuel or DraftKings") for w in d.warnings)
        assert GATE_WORDS["book"] == O.NOT_MAIN
        d = apply_rules(NS(**dict(vars(rec), book="DraftKings")), prop, game)
        assert d.recommend and [c["passed"] for c in d.checks if c["key"] == "book"] == [True], d
        d = apply_rules(NS(**dict(vars(rec), book="proxy", has_market=False)), prop, game)
        assert not [c for c in d.checks if c["key"] == "book"], "a proxy line has no book to judge"
    with _Rule(on=False):
        assert apply_rules(rec, prop, game).recommend
    # Baseball holds it as football does: run, not read off the source (each MLB rule has its own switch since
    # 9 December, so the rule is a `check(...)` now; every rule is on unless the box names it off).
    from engine.mlb.rules import apply_mlb_rules
    from engine.mlb.models import MLBGame
    mrec = NS(grade="A", stake_units=0.5, odds=-115, confidence=8.0, edge=0.05, has_market=True, book="BetMGM")
    mprop, mgame = NS(market="strikeouts", lineup_spot=3, player="P"), MLBGame(home="H", away="A", park="generic")
    md = apply_mlb_rules(mrec, mprop, mgame, NS(warnings=[]), off=())
    mbook = [c for c in md.checks if c["key"] == "book"]
    assert not md.recommend and mbook and not mbook[0]["passed"], "baseball holds it as football does"
    assert mbook[0]["label"] == "Posted at FanDuel or DraftKings"
    assert apply_mlb_rules(NS(**dict(vars(mrec), book="FanDuel")), mprop, mgame, NS(warnings=[]), off=()).recommend


def test_a_game_line_neither_main_book_posts_is_withdrawn():
    from engine.gamebets import apply_loss_veto
    card = {"bet_type": "spread", "team": "AAA", "recommended": True, "grade": "A", "stake_units": 1.0,
            "book": "BetRivers"}
    with _Rule():
        d = apply_loss_veto("nfl", dict(card))
        assert not d["recommended"] and d["grade"] == "Pass" and d["off_main"], d
        assert apply_loss_veto("nfl", dict(card, book="FanDuel"))["recommended"]
        assert apply_loss_veto("nfl", dict(card, book=""))["recommended"], "a team total names no book"
    with _Rule(on=False):
        assert apply_loss_veto("nfl", dict(card))["recommended"]


def test_the_pick_of_the_day_is_a_main_books_price():
    from engine import potd
    src = (ROOT / "engine" / "potd.py").read_text(encoding="utf-8")
    body = src[src.index("def disqualify("):src.index("def shortfall(")]
    assert "if book != SHOPPED_BEST and not takes_main(book):\n        return NOT_MAIN" in body
    assert body.index("return NOT_MAIN") < body.index("return STALE_PRICE"), "asked with the other price refusals"
    assert potd.SHOPPED_BEST == "best", "the backtest's replayed price names no one book"
    from engine import potdbacktest
    assert potdbacktest._row("mlb", "2026-06-01", "A", "B", "A", "B", 0.6, -120, 0.6)["book"] == potd.SHOPPED_BEST


def test_the_over_under_page_takes_a_main_books_price_and_posts_nothing_neither_has():
    from engine import overunder as OU
    row = {"line": 24.5, "side": "OVER", "all_lines": [
        {"book": "Pinnacle", "line": 24.5, "over_odds": 120, "under_odds": -130},
        {"book": "BetRivers", "line": 24.5, "over_odds": 110, "under_odds": -135},
        {"book": "DraftKings", "line": 24.5, "over_odds": -105, "under_odds": -115},
        {"book": "FanDuel", "line": 24.5, "over_odds": -102, "under_odds": -120},
        {"book": "Caesars", "line": 25.5, "over_odds": 150, "under_odds": -180}]}
    j = {"side": "over", "veto": False, "for": 9, "share": 1.0}
    with _Rule():
        assert OU.price(row, "over") == (-102, "FanDuel") and OU.price(row, "under") == (-115, "DraftKings")
        only = dict(row, all_lines=[q for q in row["all_lines"] if q["book"] in ("Pinnacle", "BetRivers")])
        assert OU.price(only, "over") == (110, "BetRivers"), "never the sharp reference while a book takes it"
        assert OU._stop(j, 0.7, 110, "BetRivers") == O.NOT_MAIN and OU._stop(j, 0.7, -102, "FanDuel") == ""
        assert OU.status("over", O.NOT_MAIN) == "lean", "a side short of a pick, with its reason"
    with _Rule(on=False):
        assert OU.price(row, "over") == (110, "BetRivers") and OU._stop(j, 0.7, 110, "BetRivers") == ""


def test_hockeys_edge_board_refuses_a_price_neither_main_book_posts():
    import nhl_build
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert 'pick = eh["play"] and not loss_block and not off_main' in src
    assert "census[NOT_MAIN] = off" in src, "the funnel counts what the book kept off"
    games = src[src.index("def game_bets("):src.index("def current_players(")]
    assert 'if eh["play"] and not takes_main(eh["best_book"]):' in games, "the game lines' Edge plays too"
    row = {"recommended": True, "grade": "A", "stake_units": 1.0, "edge_hunter": {"play": True, "passes": []}}
    nhl_build._edge_pass(row, f"{O.NOT_MAIN} — Hard Rock's price")
    assert row["grade"] == "Pass" and not row["edge_hunter"]["play"] and not row["recommended"]


def test_a_long_shot_neither_main_book_posts_carries_no_grade():
    from engine import longshots as L
    from engine import quality as Q
    keep = Q.longshot_score
    try:
        Q.longshot_score = lambda *a, **k: 80
        args = dict(model_prob=0.30, under_odds=None, opportunities=6.0, opp_target=6.0, primary_reason="",
                    reasons=[], caveats=[], sport="nfl")
        with _Rule():
            on = L.build_pick("X", "AAA", "BBB", "anytime_td", "Anytime TD", "DraftKings", 300, **args)
            off = L.build_pick("X", "AAA", "BBB", "anytime_td", "Anytime TD", "BetRivers", 300, **args)
            assert on.grade != "Pass" and off.grade == "Pass", (on.grade, off.grade)
            assert any(c.startswith("Not on FanDuel or DraftKings") for c in off.caveats)
        with _Rule(on=False):
            assert L.build_pick("X", "AAA", "BBB", "anytime_td", "Anytime TD", "BetRivers", 300, **args).grade != "Pass"
    finally:
        Q.longshot_score = keep


def test_the_nba_doubles_and_the_one_board_take_only_a_main_books_price():
    from engine import nbadoubles as D
    rows = [{"player": f"P{i}", "team": "NYK", "game": f"G{i}", "odds": 500, "prob": 0.3, "raw_prob": 0.3,
             "credible": True, "book": book} for i, book in enumerate(("BetRivers", "FanDuel", "DK"))]
    with _Rule():
        assert [r["book"] for r in D.pick(rows)] == ["FanDuel", "DK"]
    with _Rule(on=False):
        assert len(D.pick(rows)) == 3
    src = (ROOT / "engine" / "likelyboard.py").read_text(encoding="utf-8")
    assert 'if source != "likely" and not takes_main(r.get("book")):' in src
    assert 'out["off_main"] = off_main' in src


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
