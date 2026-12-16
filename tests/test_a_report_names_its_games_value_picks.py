"""A game report names its game's value picks: its Edge picks, chosen for their price, apart from its parlays' legs
(engine/valuepick, 16 December 2026; on since the owner's yes that evening, apart from the report's own picks).

The owner, 16 December 2026: "if you want to bet just one certain game, it feels like they do bad". A report's picks
are its parlays' legs (gamereport.PICKS_ARE_LEGS), mostly alternate lines at -180 to -250; on the public record they
went +0.1% a bet in the NFL (329) and -5.8% in college football (529), where the Edge book's near-even picks went
+4.8% (801) and +8.7% (301). What these hold:

  * the switch is on (the owner, 16 December 2026: "Turn on the value picks as long as the game reports don't change
    and the roi or rate the picks hit goes down"), names only the NFL and college football, and QB_VALUE_PICK=off
    turns it off;
  * a value pick is one the Edge journal files in the Edge book itself: `book_of` says, for every rule the journal
    applies (the price cap, a benched market, the record's hold, a pick it passes by), the book
    ledger.log_recommendations writes, read back off a real journal;
  * a game names its Edge picks the most edge first, one a player, never a player its card seats, two at most, and
    none from another game or none at all with the switch off;
  * none goes against the report's read on its player (ONE VERDICT A PLAYER): a breakout candidate gets no under;
  * the report's own card shows them under its picks with their heading and note; the card the tickets are built
    from never carries one, so a value pick is never a parlay's leg;
  * a value pick is no report bet: not on Report Picks, not in the report book, in no count of a report's picks;
  * on or off, a whole NFL report's own picks, its bets, its parlays and its tickets are the same: the switch adds
    the card's value block and nothing else.

    python3 tests/test_a_report_names_its_games_value_picks.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R, ledger as L, reportbets as RB, stakeplan as SP, valuepick as V  # noqa: E402

DAY = "2099-11-12"


def _switch(value):
    was = os.environ.get(V.ENV)
    if value is None:
        os.environ.pop(V.ENV, None)
    else:
        os.environ[V.ENV] = value
    return was


def _rec(player, market="receptions", side="UNDER", line=4.5, odds=105, p=0.52, team="SF", opp="MIN", **kw):
    return dict({"player": player, "team": team, "opponent": opp, "market": market, "side": side, "line": line,
                 "odds": odds, "book": "DraftKings", "hit_prob": p, "stake_units": 0.5, "recommended": True,
                 "grade": "B+", "edge": round(p - V.need(odds), 4)}, **kw)


def _ledger():
    return L.connect(os.path.join(tempfile.mkdtemp(), "t.db"))


def test_the_switch_is_on_since_the_owners_yes():
    was = _switch(None)
    try:
        assert V.on("nfl") and V.on("CFB"), "on since the owner's yes of 16 December 2026"
        for sport in ("nhl", "nba", "cbb", "mlb", "wnba", ""):
            assert not V.on(sport), sport
        for off in ("off", "0", "no", "false", " OFF "):
            os.environ[V.ENV] = off
            assert not V.on("nfl") and not V.on("cfb"), off
        os.environ[V.ENV] = "on"
        assert V.on("nfl")
    finally:
        _switch(was)
    assert V.VALUE_SPORTS == ("nfl", "cfb") and V.VALUE_MAX == 2 and V.EDGE_BOOK == "main"


def test_a_picks_book_is_the_one_the_edge_journal_writes():
    """Each rule the journal applies, read back off a real journal: the book `book_of` names is the one
    ledger.log_recommendations wrote the pick in."""
    conn = _ledger()
    bench = next((b for b in SP.MARKET_BENCH if b["sport"] == "nfl"), None)
    rows = [_rec("Plain Under"),                                                   # the Edge book
            _rec("Long Price", odds=175),                                          # past the price cap: paper
            _rec("Held Back", recommended=False, record_hold=True),                # the record's hold: edge_held
            _rec("Not Posted", recommended=False),                                 # never journaled
            _rec("No Stake", stake_units=0),                                       # never journaled
            _rec("Proxy Line", has_market=False)]                                  # never journaled
    if bench is not None:
        rows.append(_rec("Benched Market", market=bench["market"], line=10.5))    # a benched market: paper
    L.log_recommendations(conn, {"sport": "nfl", "date": DAY, "games": [], "recommendations": rows})
    wrote = {r["player"]: r["category"] for r in conn.execute("SELECT player, category FROM bets")}
    for r in rows:
        assert V.book_of(conn, r, "nfl") == wrote.get(r["player"], ""), (r["player"], wrote)
    assert wrote["Plain Under"] == "main" and wrote["Long Price"] == "paper" and wrote["Held Back"] == "edge_held"
    assert not {"Not Posted", "No Stake", "Proxy Line"} & set(wrote)
    # A league whose Edge picks go on paper has no value pick (hockey's, ledger.PAPER_SPORTS).
    assert V.book_of(conn, _rec("Hockey Pick"), "nhl") == "paper"
    assert V.book_of(conn, None, "nfl") == "", "a row that is no pick names no book and never raises"


def test_a_game_names_its_edge_picks_most_edge_first_two_at_most():
    conn = _ledger()
    result = {"sport": "nfl", "date": DAY, "most_likely": [], "recommendations": [
        _rec("Small Edge", p=0.50, odds=-102),
        _rec("Big Edge", p=0.56, odds=110),
        _rec("Middle Edge", p=0.53, odds=100),
        _rec("Big Edge", market="rec_yds", line=40.5, p=0.58, odds=110),      # one a player
        _rec("Card Player", p=0.60, odds=120),                                 # the card seats him
        _rec("Other Game", p=0.60, odds=120, team="DAL", opp="NYG"),           # another game
        _rec("Long Price", p=0.45, odds=175),                                  # paper: no value pick
        _rec("Not Posted", p=0.60, odds=120, recommended=False)]}
    was = _switch("on")
    try:
        got = V.for_game(result, ("MIN", "SF"), "nfl", seated=["Card Player"], conn=conn)
        assert [r["player"] for r in got] == ["Big Edge", "Middle Edge"], got
        assert got[0]["market"] == "rec_yds", "his pick with the most edge"
        assert got[0]["model_prob"] == 0.58, "the chance the page shows is the pick's own"
        assert V.for_game(result, ("MIN", "SF"), "nhl", conn=conn) == [], "not in another league"
        assert V.for_game({"recommendations": []}, ("MIN", "SF"), "nfl", conn=conn) == []
        assert V.for_game(None, ("MIN", "SF"), "nfl", conn=conn) == []
        os.environ[V.ENV] = "off"
        assert V.for_game(result, ("MIN", "SF"), "nfl", conn=conn) == [], "switched off"
    finally:
        _switch(was)


def test_a_value_pick_never_goes_against_the_reports_read_on_him():
    """ONE VERDICT A PLAYER (gamereport.one_verdict, the owner's rule of 7 December 2026): a value pick against the
    report's read on its player is passed by, and the next one takes its place."""
    conn = _ledger()
    result = {"sport": "nfl", "date": DAY, "most_likely": [], "recommendations": [
        _rec("Breakout Man", p=0.60, odds=110),                                    # under: against his read
        _rec("Breakout Man", market="rec_yds", side="OVER", line=40.5, p=0.56, odds=105),   # over: with it
        _rec("Torn Man", p=0.59, odds=110),                                        # two reads, two ways: none
        _rec("Fade Man", p=0.58, odds=110)]}                                       # under: with his read
    was = _switch("on")
    try:
        leans = {"Breakout Man": {"over"}, "Torn Man": {"over", "under"}, "Fade Man": {"under"}}
        got = V.for_game(result, ("MIN", "SF"), "nfl", conn=conn, leans=leans)
        assert [(r["player"], r["market"], r["side"]) for r in got] == [
            ("Fade Man", "receptions", "UNDER"), ("Breakout Man", "rec_yds", "OVER")], got
        # The names as the reads write them: case and accents aside.
        got = V.for_game(result, ("MIN", "SF"), "nfl", conn=conn, leans={"BREAKOUT MAN": {"over"}})
        assert ("Breakout Man", "receptions") not in [(r["player"], r["market"]) for r in got], got
        # No read, no lean: the most edge first, as always.
        got = V.for_game(result, ("MIN", "SF"), "nfl", conn=conn)
        assert [(r["player"], r["market"]) for r in got] == [("Breakout Man", "receptions"),
                                                             ("Torn Man", "receptions")], got
    finally:
        _switch(was)
    # The leans the card hands it: a read's side (matchpicks.LEAN_SIDE); a read one_verdict settled leans none.
    c = _ctx()
    c.reads = [{"player": "Breakout Man", "read": "breakout"}, {"player": "Good Spot", "read": "good"},
               {"player": "Tough Spot", "read": "tough"}, {"player": "Fade Man", "read": "avoid"},
               {"player": "Settled Man", "read": "neutral", "mixed": "his card pick goes the other way",
                "mixed_was": "breakout"},
               {"player": "Mixed Flag", "read": "breakout", "mixed": "a read marked mixed"},
               {"player": "", "read": "breakout"}, "not a read"]
    assert R.read_leans(c) == {"Breakout Man": {"over"}, "Good Spot": {"over"}, "Tough Spot": {"under"},
                               "Fade Man": {"under"}}, R.read_leans(c)
    assert R.read_leans(types.SimpleNamespace()) == {}


def _ctx(sport="nfl", result=None):
    return types.SimpleNamespace(sport=sport, teams=("MIN", "SF"), home="SF", away="MIN", featured=False,
                                 result=result or {}, form={}, reads=[], angle_tables=None, g={}, season=None,
                                 conn=None, scan={})


def _card_row(player, p=0.66):
    return {"player": player, "team": "SF", "opponent": "MIN", "market": "receptions", "side": "OVER", "line": 2.5,
            "odds": -220, "book": "FanDuel", "model_prob": p, "tier": "strong", "tier_label": "Top pick"}


def test_the_reports_card_shows_them_under_its_picks_and_the_tickets_card_never_does():
    value = [dict(_rec("Value Man", p=0.55, odds=110), model_prob=0.55)]
    c = _ctx()
    saved = (R._leg_rows, R._card_rows, V.for_game)
    R._leg_rows = lambda _c: [_card_row("Leg One"), _card_row("Leg Two", 0.64)]
    R._card_rows = lambda _c: [_card_row("Leg One"), _card_row("Leg Two", 0.64)]
    asked, leaned = [], []
    c.reads = [{"player": "Value Man", "read": "tough"}]

    def _for_game(result, teams, sport, seated=(), conn=None, leans=None):
        asked.append(list(seated))
        leaned.append(leans)
        return list(value)
    V.for_game = _for_game
    was = _switch("on")
    try:
        card = R.sec_card(c, {}, legs=True)
        heads = [b.get("text") for b in card["blocks"] if b.get("type") == "h"]
        picks = [b for b in card["blocks"] if b.get("type") == "picks"]
        assert heads == [R.VALUE_HEAD] and len(picks) == 2, card["blocks"]
        assert [it["player"] for it in picks[0]["items"]] == ["Leg One", "Leg Two"]
        assert picks[1]["group"] == V.GROUP and [it["player"] for it in picks[1]["items"]] == ["Value Man"]
        assert all(it["group"] == V.GROUP and it.get("bet") for it in picks[1]["items"])
        assert card["blocks"][-1] == {"type": "note", "text": R.VALUE_NOTE}, "its note last"
        assert asked == [["Leg One", "Leg Two"]], "never a player the card seats"
        assert leaned == [{"Value Man": {"under"}}], "nor one against the report's read on him"
        assert not hasattr(c, "_value_rows"), "no report bet: nothing kept for the record's pool"
        # The card the tickets are built from (`_parlays_from_picks`) carries none: never a parlay's leg.
        asked.clear()
        first = R.sec_card(c, {})
        assert all(b.get("group") != V.GROUP for b in first["blocks"]) and not asked
        assert R.VALUE_HEAD not in [b.get("text") for b in first["blocks"]]
        # Switched off, the card is as it was.
        os.environ[V.ENV] = "off"
        V.for_game = saved[2]
        off = R.sec_card(_ctx(), {}, legs=True)
        assert all(b.get("group") != V.GROUP for b in off["blocks"])
        assert R.VALUE_HEAD not in [b.get("text") for b in off["blocks"]]
    finally:
        R._leg_rows, R._card_rows, V.for_game = saved
        _switch(was)


def test_a_value_pick_is_no_report_bet():
    """The owner turned them on "as long as the game reports don't change and the roi or rate the picks hit goes
    down": a value pick is none of the report's picks, so no list, book or tally of them takes it."""
    assert "value" not in RB.SOURCES and "value" not in RB.SOURCE_WORDS and RB.NOT_BETS == ("value",)
    item = {"player": "Value Man", "group": V.GROUP, "bet": {"market": "receptions", "side": "under", "line": 4.5,
                                                               "player": "Value Man", "team": "SF"}}
    leg = {"player": "Leg One", "bet": {"market": "receptions", "side": "over", "line": 2.5, "player": "Leg One",
                                        "team": "SF"}}
    assert RB.source_of("card", item) == "value" and RB.source_of("card", leg) == "card"
    rows = RB.pool([dict(_rec("Value Man"), model_prob=0.52), dict(_card_row("Leg One"), side="OVER")], [])
    sections = [{"key": "card", "blocks": [{"type": "picks", "items": [leg]},
                                           {"type": "picks", "group": V.GROUP, "items": [item]}]}]
    bets = RB.bets_of(sections, rows)
    assert [(b["player"], b["sources"]) for b in bets] == [("Leg One", ["card"])], bets
    # Nor does a value pick's place lend its label to a report pick on the same bet elsewhere on the page.
    read = {"player": "Value Man", "bet": dict(item["bet"])}
    bets = RB.bets_of(sections + [{"key": "matchups", "blocks": [{"type": "picks", "items": [read]}]}], rows)
    assert [(b["player"], b["sources"]) for b in bets] == [("Leg One", ["card"]), ("Value Man", ["read"])], bets


def _dump(x):
    import json
    return json.dumps(x, sort_keys=True, default=str)


def _nfl_report(switch, value_row):
    """A whole NFL report (tests/test_the_parlays_are_made_of_the_reports_picks), its tickets built first, with the
    switch as given; the value picks chosen by the real chooser on a ledger of the test's own."""
    TP = __import__("test_the_parlays_are_made_of_the_reports_picks")
    from engine import gameparlays as GP
    real, conn = V.for_game, _ledger()

    def _own_ledger(result, teams, sport, seated=(), conn_=None, leans=None):
        return real(result, teams, sport, seated=seated, conn=conn, leans=leans)
    keys = ("QB_PARLAY_POST_LATE", "QB_REPORT_PICKS_POST", V.ENV)
    was = {k: os.environ.get(k) for k in keys}
    os.environ["QB_PARLAY_POST_LATE"] = os.environ["QB_REPORT_PICKS_POST"] = "off"   # read as built (that test)
    os.environ[V.ENV] = switch
    V.for_game = _own_ledger
    try:
        result, _priced = TP._nfl_result()
        result["recommendations"].append(dict(value_row))
        result["game_parlays"] = GP.build(result, "nfl")
        rep = R.build(TP.NFL_GAME, result, sport="nfl", names={"GB": "Packers", "DET": "Lions"})
        return result, rep
    finally:
        V.for_game = real
        for k, v in was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_on_or_off_a_reports_own_picks_its_bets_and_its_tickets_are_the_same():
    """The owner's condition, "as long as the game reports don't change": the switch adds the card's value block and
    nothing else, on a whole NFL report built twice from one board."""
    value_row = _rec("Value Man", team="GB", opp="DET", p=0.57, odds=105)
    on_res, on_rep = _nfl_report("on", value_row)
    off_res, off_rep = _nfl_report("off", value_row)
    assert on_rep.get("_bets") and _dump(on_rep["_bets"]) == _dump(off_rep["_bets"]), "the report's own bets"
    assert "Value Man" not in [b.get("player") for b in on_rep["_bets"]]
    assert on_res["game_parlays"] and _dump(on_res["game_parlays"]) == _dump(off_res["game_parlays"]), "the tickets"
    # The page's length and reading time count the value block's words; everything else the report carries is as was.
    grew = ("sections", "words", "minutes")
    assert _dump({k: v for k, v in on_rep.items() if k not in grew}) \
        == _dump({k: v for k, v in off_rep.items() if k not in grew})
    assert on_rep["words"] > off_rep["words"] and on_rep["minutes"] >= off_rep["minutes"]
    on_secs, off_secs = ({s["key"]: s for s in r["sections"]} for r in (on_rep, off_rep))
    assert list(on_secs) == list(off_secs)
    for k in on_secs:
        if k != "card":
            assert _dump(on_secs[k]) == _dump(off_secs[k]), k
    on_card, off_card = on_secs["card"], off_secs["card"]
    assert on_card.get("legs") and _dump({k: v for k, v in on_card.items() if k != "blocks"}) \
        == _dump({k: v for k, v in off_card.items() if k != "blocks"})
    n = len(off_card["blocks"])
    assert _dump(on_card["blocks"][:n]) == _dump(off_card["blocks"]), "the card's own picks, as they were"
    extra = on_card["blocks"][n:]
    assert [b.get("type") for b in extra] == ["h", "picks", "note"] and extra[1]["group"] == V.GROUP, extra
    assert [(it["player"], it.get("price")) for it in extra[1]["items"]] == [("Value Man", "DraftKings +105")], \
        extra[1]["items"]


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
