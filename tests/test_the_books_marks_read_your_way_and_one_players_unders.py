"""FanDuel's and DraftKings' marks say what each book takes, not only what it hangs at our exact number.

Ethan, 9 December 2026, of the NBA's parlays and SGPX: "still is not working on FanDuel or DraftKings, even though
you're saying they are ... But they will work, but you say they won't be working ... u can parlay some of the picks
together with the 'your way' feature on FanDuel so maybe note that on the parlays that can be used with that
feature"; and "dont ruin the record by just not using those props any more".

The marks read one thing, whether our latest pull had the book at each leg's exact number, and both errors came out of
that (engine/gameparlays.main_books). What is held here:
  * two unders on one player: no book takes them in a parlay (the NBA's memo of 16 October 2026), every book's mark
    says so, and the pair screen kills it on basketball's markets only (parlays.SAME_PLAYER_UNDERS);
  * an NBA ticket of overs FanDuel's Your Way builds at our numbers is ✓ FanDuel "Your Way", whatever its menu hangs,
    when FanDuel has each player's prop at some number; an NBA under is never set there, and the ✗ says so; an NFL
    leg either side; college and the WNBA have no Your Way;
  * a book's own number that wins whenever ours does (an under above ours, an over below) is a leg it takes, said;
  * an over the book hangs only higher, on a market whose ladder our pull doesn't buy, is unread (?), not ✗;
  * the rank puts a ticket FanDuel or DraftKings takes first, by those marks; no leg is dropped for it;
  * the page wears the name on FanDuel's mark and says how under the legs.

Run directly: `python3 tests/test_the_books_marks_read_your_way_and_one_players_unders.py`
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as G  # noqa: E402
from engine import parlays as P  # noqa: E402
from engine.sliplive import _key as name_key  # noqa: E402


def _leg(player, team, market, side, line, home="SAS", away="BOS", odds=-150, book="DraftKings"):
    return {"player": player, "team": team, "opponent": away if team == home else home, "market": market,
            "side": side, "line": line, "home": home, "away": away, "game_date": "2026-12-09", "p": 0.6,
            "odds": odds, "book": book, "position": "G"}


def _index(rows):
    """The quote index's shape (sliplive.quote_index): {(name, market): {"quotes": [(line, book, over, under)]}}."""
    out = {}
    for player, market, line, book, over, under in rows:
        out.setdefault((name_key(player), market), {"quotes": []})["quotes"].append((line, book, over, under))
    return out


WHITE_AST_O = _leg("Derrick White", "BOS", "ast", "over", 4.5)
CASTLE_REB_O = _leg("Stephon Castle", "SAS", "reb", "over", 3.5)
CASTLE_STL_U = _leg("Stephon Castle", "SAS", "stl", "under", 1.5)
CASTLE_REB_U = _leg("Stephon Castle", "SAS", "reb", "under", 5.5)


def test_two_unders_on_one_player_no_book_takes():
    a, b = _leg("Stephon Castle", "SAS", "pts", "under", 14.5), _leg("Stephon Castle", "SAS", "reb", "under", 5.5)
    assert P.books_refuse(a, b) and P.books_refuse(b, a)
    assert P.every_book_refusal([a, b]) == P.SAME_PLAYER_UNDERS
    assert not P.books_refuse(a, dict(b, side="over")), "an over beside an under on one player is not the rule"
    assert not P.books_refuse(a, dict(b, player="Victor Wembanyama")), "two players' unders are not the rule"
    nfl_a = _leg("Malik Nabers", "NYG", "rec_yds", "under", 70.5, home="NYG", away="DAL")
    nfl_b = dict(nfl_a, market="receptions", line=5.5)
    assert not P.books_refuse(nfl_a, nfl_b), "the NBA's rule, on basketball's markets"
    # every book's mark says it, quotes or none
    for idx in (None, _index([("Stephon Castle", "pts", 14.5, "FanDuel", -110, -110),
                              ("Stephon Castle", "reb", 5.5, "FanDuel", -110, -110)])):
        m = G.main_books([a, b], idx, None, "nba")
        assert m["fanduel"]["ok"] is False and m["draftkings"]["ok"] is False and m["fanduel"]["refused"], m
        assert "No book takes two unders on one player" in m["draftkings"]["why"], m
    # and the pair screen kills it (our builders never pair one player twice anyway)
    assert P.relate("nba", a, b).verdict == "kill"


def test_an_nba_ticket_of_overs_fanduel_builds_in_your_way():
    # FanDuel hangs both overs a number higher than ours; DraftKings hangs both at ours
    idx = _index([("Derrick White", "ast", 5.5, "FanDuel", 120, -150), ("Derrick White", "ast", 4.5, "DraftKings", -150, 120),
                  ("Stephon Castle", "reb", 4.5, "FanDuel", 110, -140), ("Stephon Castle", "reb", 3.5, "DraftKings", -150, 120)])
    m = G.main_books([WHITE_AST_O, CASTLE_REB_O], idx, None, "nba")
    assert m["fanduel"]["ok"] is True and m["fanduel"]["how"] == "yourway", m
    assert "Your Way" in m["fanduel"]["why"] and "its own slip" in m["fanduel"]["why"], m
    assert m["draftkings"] == {"ok": True, "how": "menu", "why": "DraftKings lists every leg at its number"}, m
    # without Your Way (college, the WNBA) FanDuel's higher numbers on laddered markets are numbers it won't take
    for sport in ("cbb", "wnba"):
        m = G.main_books([WHITE_AST_O, CASTLE_REB_O], idx, None, sport)
        assert m["fanduel"]["ok"] is False and "doesn't list Derrick White over 4.5" in m["fanduel"]["why"], (sport, m)
    # and Your Way needs FanDuel to have the player's prop at some number
    bare = _index([("Derrick White", "ast", 4.5, "DraftKings", -150, 120), ("Stephon Castle", "reb", 4.5, "FanDuel", 110, -140),
                   ("Stephon Castle", "reb", 3.5, "DraftKings", -150, 120)])
    m = G.main_books([WHITE_AST_O, CASTLE_REB_O], bare, None, "nba")
    assert m["fanduel"]["ok"] is False and "didn't list Derrick White's ast" in m["fanduel"]["why"], m


def test_your_way_sets_no_nba_under():
    idx = _index([("Derrick White", "ast", 5.5, "FanDuel", 120, -150), ("Derrick White", "ast", 4.5, "DraftKings", -150, 120),
                  ("Stephon Castle", "reb", 4.5, "FanDuel", 110, -140), ("Stephon Castle", "reb", 5.5, "DraftKings", 120, -150)])
    m = G.main_books([WHITE_AST_O, CASTLE_REB_U], idx, None, "nba")
    assert m["fanduel"]["ok"] is False, m
    why = m["fanduel"]["why"]
    assert "doesn't list Stephon Castle under 5.5" in why and "its number is 4.5" in why, m
    assert why.endswith("Your Way can't set an NBA under"), m
    assert m["draftkings"]["ok"] is True, m
    # an NFL leg either side: Your Way builds an under at our number there
    rec_u = _leg("Malik Nabers", "NYG", "rec_yds", "under", 60.5, home="NYG", away="DAL", book="DraftKings")
    rush_o = _leg("Javonte Williams", "DAL", "rush_yds", "over", 40.5, home="NYG", away="DAL", book="DraftKings")
    nfl = _index([("Malik Nabers", "rec_yds", 55.5, "FanDuel", -110, -110), ("Malik Nabers", "rec_yds", 60.5, "DraftKings", -110, -110),
                  ("Javonte Williams", "rush_yds", 45.5, "FanDuel", -110, -110),
                  ("Javonte Williams", "rush_yds", 40.5, "DraftKings", -110, -110)])
    assert G.main_books([rec_u, rush_o], nfl, None, "nfl")["fanduel"]["how"] == "yourway"
    assert G.main_books([rec_u, rush_o], nfl, None, "cfb")["fanduel"]["ok"] is False, "college has no Your Way"


def test_a_number_that_wins_whenever_ours_does_is_taken():
    # FanDuel hangs Castle's steals at 2.5: its under wins every time our under 1.5 does
    idx = _index([("Derrick White", "ast", 4.5, "FanDuel", -125, 105), ("Derrick White", "ast", 4.5, "DraftKings", -150, 120),
                  ("Stephon Castle", "stl", 2.5, "FanDuel", 300, -500), ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140)])
    reb = dict(WHITE_AST_O, market="reb")      # (assists over beside steals under is DraftKings' refusal: kept apart)
    idx.update(_index([("Derrick White", "reb", 4.5, "FanDuel", -125, 105), ("Derrick White", "reb", 4.5, "DraftKings", -150, 120)]))
    m = G.main_books([reb, CASTLE_STL_U], idx, None, "nba")
    assert m["fanduel"]["ok"] is True and m["fanduel"]["how"] == "kinder", m
    assert m["fanduel"]["at"] == "Stephon Castle under 2.5 stl (ours 1.5), a number that wins whenever ours does", m
    assert m["draftkings"]["how"] == "menu", m
    # an over below ours is kinder too; an under below ours is a harder number, which no book is taken at
    low = _index([("Derrick White", "reb", 3.5, "FanDuel", -200, 160), ("Stephon Castle", "stl", 0.5, "FanDuel", -150, 120),
                  ("Derrick White", "reb", 4.5, "DraftKings", -150, 120), ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140)])
    m = G.main_books([reb, CASTLE_STL_U], low, None, "nba")
    assert m["fanduel"]["ok"] is False and "doesn't list Stephon Castle under 1.5 stl: its number is 0.5" in m["fanduel"]["why"], m


def test_an_over_on_a_ladder_we_dont_buy_is_unread_not_refused():
    # FanDuel hangs Castle's steals at 1.5; our over 0.5 may be a rung of its ladder, which the NBA pull doesn't buy
    stl_o = dict(CASTLE_STL_U, side="over", line=0.5)
    reb = dict(WHITE_AST_O, market="reb")
    idx = _index([("Derrick White", "reb", 4.5, "FanDuel", -125, 105), ("Derrick White", "reb", 4.5, "DraftKings", -150, 120),
                  ("Stephon Castle", "stl", 1.5, "FanDuel", 150, -190), ("Stephon Castle", "stl", 0.5, "DraftKings", -300, 230)])
    assert "stl" not in G.ladder_markets("nba") and "reb" in G.ladder_markets("nba")
    m = G.main_books([reb, stl_o], idx, None, "nba")
    assert m["fanduel"]["ok"] is None and "isn't in our pull" in m["fanduel"]["why"], m
    assert m["draftkings"]["ok"] is True, m


def test_the_rank_puts_a_ticket_fanduel_or_draftkings_takes_first():
    yw = _index([("Derrick White", "ast", 5.5, "FanDuel", 120, -150), ("Stephon Castle", "reb", 4.5, "FanDuel", 110, -140),
                 ("Derrick White", "ast", 5.5, "BetMGM", 120, -150), ("Stephon Castle", "reb", 4.5, "BetMGM", 110, -140)])
    legs = [dict(WHITE_AST_O, book="BetMGM"), dict(CASTLE_REB_O, book="BetMGM")]
    # before, one book at every exact number: none here (BetMGM's own prices are its legs'), so it ranked last
    assert G.one_book(legs, yw).get("book") in (None, "BetMGM")
    assert G.book_ranker(yw, None, "nba")({"legs": legs}) == 0, "FanDuel's Your Way builds it"
    assert G.book_ranker(yw, None, "cbb")({"legs": legs}) == 2, "no Your Way in college: no main book takes it"
    under = [dict(WHITE_AST_O, book="BetMGM"), dict(CASTLE_REB_U, book="BetMGM")]
    assert G.book_ranker(yw, None, "nba")({"legs": under}) == 2
    assert G.book_ranker(None, None, "nba") is None


def test_the_page_wears_your_way_and_says_how():
    bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    assert bp.count("${bpWayHTML(t)}") == 2
    rep = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
    assert "mainsNot(mains)" in rep and "!v.refused && v.why" in rep, "a ✗'s reason in the Bet it sheet"
    assert "mainsWays(t.mains)" in rep and "mainsWays(mains)" in rep and 'class="bp-yw">· Your Way</i>' in rep
    simple = (ROOT / "web" / "js" / "simple.js").read_text(encoding="utf-8")
    assert 'class="bp-yw">· Your Way</i>' in simple
    for css in ("bestparlays.css", "report.css", "simple.css"):
        assert ".bp-yw" in (ROOT / "web" / "css" / css).read_text(encoding="utf-8"), css
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    i, j = bp.index("const BP_MAIN = "), bp.index("function bpCardHTML(")
    code = ("const escapeHtml = (s) => String(s); const escapeAttr = (s) => String(s);\n" + bp[i:j]
            + "\nconst t = {mains: {fanduel: {ok: true, how: 'yourway', why: \"Build it in FanDuel's Your Way: it sets each"
              " leg's number, on its own slip\"}, draftkings: {ok: true, how: 'kinder', why: 'DraftKings takes every leg:"
              " Stephon Castle under 2.5 stl (ours 1.5), a number that wins whenever ours does'}}};"
              "\nconst plain = {mains: {fanduel: {ok: true, how: 'menu', why: 'FanDuel lists every leg at its number'}}};"
              "\nconsole.log(JSON.stringify([bpMainsHTML(t), bpWayHTML(t), bpWayHTML(plain), bpMainsHTML(plain)]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    marks, way, none, plain = json.loads(out.stdout)
    assert '✓</b> FanDuel <i class="bp-yw">· Your Way</i>' in marks and "DraftKings <i" not in marks, marks
    assert way.startswith('<p class="bp-way">Build it in FanDuel') and "Stephon Castle under 2.5" in way, way
    assert none == "" and "bp-yw" not in plain


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
