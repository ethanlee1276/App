"""A game report names its game's value picks: its Edge picks, chosen for their price, apart from its parlays' legs
(engine/valuepick, 16 December 2026; switched off until the owner says yes).

The owner, 16 December 2026: "if you want to bet just one certain game, it feels like they do bad". A report's picks
are its parlays' legs (gamereport.PICKS_ARE_LEGS), mostly alternate lines at -180 to -250; on the public record they
went +0.1% a bet in the NFL (329) and -5.8% in college football (529), where the Edge book's near-even picks went
+4.8% (801) and +8.7% (301). What these hold:

  * the switch is off until the owner says yes, and names only the NFL and college football;
  * a value pick is one the Edge journal files in the Edge book itself: `book_of` says, for every rule the journal
    applies (the price cap, a benched market, the record's hold, a pick it passes by), the book
    ledger.log_recommendations writes, read back off a real journal;
  * a game names its Edge picks the most edge first, one a player, never a player its card seats, two at most, and
    none from another game or none at all with the switch off;
  * the report's own card shows them under its picks with their heading and note; the card the tickets are built
    from never carries one, so a value pick is never a parlay's leg;
  * the record files each under its own label, "Value pick".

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


def test_the_switch_is_off_until_the_owner_says_yes():
    was = _switch(None)
    try:
        assert not V.on("nfl") and not V.on("cfb"), "off until the owner says yes"
        os.environ[V.ENV] = "on"
        assert V.on("nfl") and V.on("CFB")
        for sport in ("nhl", "nba", "cbb", "mlb", "wnba", ""):
            assert not V.on(sport), sport
        os.environ[V.ENV] = "off"
        assert not V.on("nfl")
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
    asked = []
    V.for_game = lambda result, teams, sport, seated=(), conn=None: asked.append(list(seated)) or list(value)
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
        assert c._value_rows == value, "kept for the record's pool (finish)"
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


def test_the_record_files_each_under_its_own_label():
    assert RB.SOURCE_WORDS["value"] == "Value pick" and RB.SOURCES.index("value") == 1
    item = {"player": "Value Man", "group": V.GROUP, "bet": {"market": "receptions", "side": "under", "line": 4.5,
                                                               "player": "Value Man", "team": "SF"}}
    leg = {"player": "Leg One", "bet": {"market": "receptions", "side": "over", "line": 2.5, "player": "Leg One",
                                        "team": "SF"}}
    assert RB.source_of("card", item) == "value" and RB.source_of("card", leg) == "card"
    row = dict(_rec("Value Man"), model_prob=0.52)
    sections = [{"key": "card", "blocks": [{"type": "picks", "items": [leg]},
                                           {"type": "picks", "group": V.GROUP, "items": [item]}]}]
    bets = RB.bets_of(sections, RB.pool([row], []))
    by = {b["player"]: b for b in bets}
    assert by["Value Man"]["sources"] == ["value"] and RB.first_source(by["Value Man"]) == "value"
    assert by["Value Man"]["odds"] == 105 and by["Value Man"]["book"] == "DraftKings" \
        and by["Value Man"]["model_prob"] == 0.52, "its own row: the price, the book and our chance"
    assert by["Leg One"]["sources"] == ["card"]
    # Journaled into the report book under "Value pick", the chance the page showed.
    conn = _ledger()
    n = RB.journal(conn, {"date": DAY, "games": [], RB.KEY: [dict(by["Value Man"], game="MIN@SF")]}, "nfl")
    got = conn.execute("SELECT category, grade, hit_prob, odds FROM bets WHERE player='Value Man'").fetchall()
    assert n == 1 and [tuple(g) for g in got] == [("report", "Value pick", 0.52, 105)], [tuple(g) for g in got]


def test_finish_hands_the_value_picks_rows_to_the_records_pool():
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    fin = src[src.index("def finish("):]
    fin = fin[:fin.index("\ndef ")]
    assert '+ list(getattr(c, "_value_rows", None) or [])' in fin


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
