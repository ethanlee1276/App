"""A player's seat on an NFL report card goes to the pick our record backs (15 December 2026).

The owner, 14 December: "add more markets ... if we know they're going to win, like how our other shit is winning
... the game report parlays, the same game parlays ... that's where all the profit is coming from". A card seats one
pick a player, and its order gave a pass catcher's seat to his receptions over on our chance alone: a receptions
ladder steps a catch at a time, so its last rung inside the -250 gate sits near it, while a yards ladder steps ten
yards and its last rung inside sits lighter (Christian Watson, 14 December: 3.5 catches at -250, our 61.7%, over
59.5 yards at -204, our 60.3%). To 14 December the NFL's reports picked receptions 124 times and receiving yards 6,
and none of the 914 graded legs on its tickets was receiving or rushing yards, though the Most Likely list's
receiving-yards overs hit 67.2% of 509 (we said 65.8%) and its receptions overs 64.4% of 410 (we said 65.6%).

Now, in the NFL, among a player's prop picks of his first one's tier and matchup backing, the one whose chance stands
highest once moved toward what its kind hits on our record (engine/gamereport.record_backed: the row's own
``record_seen``) takes his seat. Nothing is added to or taken off the board. Switch: QB_RECORD_SEAT=off.

Offline. Run directly: `python3 tests/test_a_players_seat_goes_to_the_pick_our_record_backs.py`
"""
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R                                   # noqa: E402

#: The record as it might read: receptions overs in their band hit under what we said, yards overs over it.
CATCHES = {"n": 300, "need": 20, "rate": 0.62, "claimed": 0.65}
YARDS = {"n": 300, "need": 20, "rate": 0.68, "claimed": 0.66}


def _row(player, market, p, line, team="GB", tier="strong", strength=1, seen=None, lane="prop", side="OVER"):
    return {"player": player, "team": team, "opponent": "BUF" if team == "GB" else "GB", "market": market,
            "side": side, "line": line, "model_prob": p, "tier": tier, "matchup_strength": strength, "lane": lane,
            "home": "GB", "away": "BUF", **({"record_seen": seen} if seen is not None else {})}


def _card(rows, sport="nfl", featured=False):
    """The card's (player, market) pairs, in its order, from ``rows`` in the one board's order."""
    c = types.SimpleNamespace(featured=featured, sport=sport, home="GB", away="BUF", result={})
    was = R._card_pool
    R._card_pool = lambda _c, key="rows": list(rows)
    try:
        return [(r["player"], r["market"]) for r in R._card_rows(c)]
    finally:
        R._card_pool = was


def _watson_board(catch_tier="strong", yards_tier="strong", catch_strength=1, yards_strength=1,
                  catch_seen=CATCHES, yards_seen=YARDS):
    # The one board's order: tier, then the matchup's backing, then our chance.
    rows = [_row("Josh Allen", "pass_yds", 0.6457, 189.5, team="BUF", seen={"n": 200, "need": 20, "rate": 0.70,
                                                                             "claimed": 0.65}),
            _row("Christian Watson", "receptions", 0.6172, 3.5, tier=catch_tier, strength=catch_strength,
                 seen=catch_seen),
            _row("Dalton Kincaid", "receptions", 0.6069, 2.5, team="BUF", seen=CATCHES),
            _row("Christian Watson", "rec_yds", 0.6034, 59.5, tier=yards_tier, strength=yards_strength,
                 seen=yards_seen)]
    rank = {"top": 0, "strong": 1, "look": 2}
    return sorted(rows, key=lambda r: (rank[r["tier"]], -r["matchup_strength"], -r["model_prob"]))


def test_the_watson_seat_goes_to_the_yards_the_record_backs():
    card = _card(_watson_board())
    assert card == [("Josh Allen", "pass_yds"), ("Christian Watson", "rec_yds"), ("Dalton Kincaid", "receptions")], \
        card
    # On chance alone (the old order) his catches took it.
    os.environ[R.RECORD_SEAT_ENV] = "off"
    try:
        assert _card(_watson_board())[1] == ("Christian Watson", "receptions")
    finally:
        os.environ.pop(R.RECORD_SEAT_ENV, None)


def test_the_seat_follows_the_record_whichever_way_it_reads():
    # A record that backs the catches keeps them: no market is ruled in.
    card = _card(_watson_board(catch_seen=YARDS, yards_seen=CATCHES))
    assert ("Christian Watson", "receptions") in card and ("Christian Watson", "rec_yds") not in card, card
    # A record too short to speak leaves our chance to decide.
    short = {"n": 12, "need": 20}
    card = _card(_watson_board(catch_seen=short, yards_seen=short))
    assert ("Christian Watson", "receptions") in card, card
    # One side's record short, the other's backing it: the backed one is moved, the short one is our chance.
    card = _card(_watson_board(catch_seen=short, yards_seen=YARDS))
    assert ("Christian Watson", "rec_yds") in card, "0.6034 + 0.015 beats 0.6172 untouched"


def test_tier_and_matchup_backing_come_first():
    # A Top pick is never given up for a Strong one, whatever the record says.
    card = _card(_watson_board(catch_tier="top"))
    assert ("Christian Watson", "receptions") in card, card
    # Nor a pick the matchup backs harder.
    card = _card(_watson_board(catch_strength=2))
    assert ("Christian Watson", "receptions") in card, card


def test_a_scorer_or_a_games_line_keeps_its_seat():
    rows = [_row("Christian Watson", "anytime_td", 0.55, 0.5, lane="td", seen=CATCHES),
            _row("Christian Watson", "receptions", 0.6172, 3.5, seen=CATCHES),
            _row("Christian Watson", "rec_yds", 0.6034, 59.5, seen=YARDS)]
    assert _card(rows) == [("Christian Watson", "anytime_td")], "his first row is a scorer: it sits"
    game = {"kind": "game", "player": "GB -3", "team": "GB", "market": "spread", "bet_type": "spread",
            "side": "home", "line": -3.0, "model_prob": 0.58, "tier": "strong", "home": "GB", "away": "BUF"}
    rows = [game] + _watson_board()
    card = _card(rows)
    assert card[0] == ("GB -3", "spread") and ("Christian Watson", "rec_yds") in card, card


def test_not_in_hockey_or_college_basketball():
    # The NBA and college football joined on 15 December (tests/test_the_record_seat_reaches_the_nba_and_college_football.py).
    for sport in ("nhl", "cbb"):
        assert not R.record_seat_on(sport), sport
        card = _card(_watson_board(), sport=sport)
        assert ("Christian Watson", "receptions") in card, (sport, card)
    assert R.record_seat_on("nfl") and R.record_seat_on("NFL")


def test_one_pick_a_player_and_the_cards_size_hold():
    rows = _watson_board() + [_row("Romeo Doubs", "rec_yds", 0.60, 44.5, seen=YARDS),
                              _row("Jordan Love", "pass_yds", 0.616, 224.5, seen=CATCHES)]
    card = _card(rows)
    players = [p for p, _m in card]
    # Every game's card goes as deep as a featured one's since 15 December (gamereport.card_deep_on): all five
    # players here have a seat, one pick each.
    assert len(players) == len(set(players)) == len(card) == 5 <= R.CARD_MAX_FEATURED, card
    assert card[1] == ("Christian Watson", "rec_yds"), "the seat is taken in his first one's place"


def test_the_record_backed_chance():
    rb = R.record_backed
    assert rb({"model_prob": 0.6}) == 0.6, "no record: our chance"
    assert rb({"model_prob": None}) is None and rb(None) is None and rb({}) is None
    assert rb({"model_prob": 0.6, "record_seen": {"n": 10, "need": 20, "rate": 0.9, "claimed": 0.6}}) == 0.6
    # 300 settled, hit 3 points over what we said: moved 300/400 of it.
    got = rb({"model_prob": 0.6, "record_seen": {"n": 300, "need": 20, "rate": 0.69, "claimed": 0.66}})
    assert abs(got - (0.6 + 0.03 * 0.75)) < 1e-9, got
    # Never more than RECORD_SEAT_MAX either way.
    got = rb({"model_prob": 0.6, "record_seen": {"n": 5000, "need": 20, "rate": 0.40, "claimed": 0.66}})
    assert abs(got - (0.6 - R.RECORD_SEAT_MAX)) < 1e-9, got
    assert rb({"model_prob": "0.6", "record_seen": {"n": "x"}}) == 0.6, "a record it cannot read: our chance"


def test_the_box_reads_what_the_record_moves():
    board = {"likely_board": {"rows": _watson_board() + [
        _row("Josh Allen", "pass_td", 0.55, 1.5, team="BUF", tier="look"),
        _row("Held Man", "rec_yds", 0.7, 40.5, tier="held", seen=YARDS)]}}
    lines = R.record_seat_report(board, "nfl")
    text = "\n".join(lines)
    assert "in force for nfl" in text and "seats the record moves on this board: 1" in text, text
    assert "Christian Watson: receptions OVER 3.5 our 61.7% (backed 59.5%) -> rec_yds OVER 59.5 our 60.3% " \
           "(backed 61.8%)" in text, text
    assert "rec_yds        OVER  n   300  hit 68.0% vs said 66.0% (+2.0%)" in text, text
    assert "Held Man" not in text, "a held pick is no seat"
    assert R.record_seat_report(None) and "could not be read" not in R.record_seat_report({})[0]
    # Another league's board reads what the rule WOULD move there, the rule not in force.
    other = "\n".join(R.record_seat_report(board, "nhl"))
    assert "NOT in force (what it would move) for nhl" in other and "would move on this board: 1" in other, other
    import homecheck
    assert "seats" in homecheck.CHECKS and homecheck.CHECKS["seats"][2] is False, "read on request, not in `all`"
    got = homecheck.seats({"nfl": board, "nba": board, "nhl": None})
    assert got[0].startswith("SEATS") and "(in force: nfl, nba, cfb)" in got[0], got[0]
    assert "nfl:" in got and "nba:" in got and "nhl:" not in got, got
    assert set(homecheck.SEAT_LEAGUES) >= {"nfl", "nba", "nhl", "cbb", "cfb"}


def test_the_board_rows_carry_the_record_it_reads():
    src = (ROOT / "engine" / "likelyboard.py").read_text(encoding="utf-8")
    assert '"record_seen": record_seen(record, r.get("market"), _side(r), prob)' in src
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert "kept = _record_seated(kept)" in src


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
