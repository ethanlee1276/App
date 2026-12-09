"""A pair one book will not take is never sent to that book, and every ticket says FanDuel's and DraftKings' word.

Ethan, 8 December 2026 (evening): DraftKings would not take Derrick White over on assists beside Stephon Castle under
on steals on one ticket, and FanDuel did; then: "put in the corner of that bet if that's something that can or cannot
be bet on FanDuel or can or cannot be bet on DraftKings ... so users know before they try to put the bet in".

What is held here (engine/parlays.REFUSED_PAIRS, refused_books; engine/gameparlays.one_book, main_books):
  * the pair is DraftKings' alone and one game's: no ticket is killed for it, either order, whoever's legs; across two
    games it is nothing (a DraftKings SGPx joins one game's ticket to another's);
  * the one-book line never names DraftKings for it: FanDuel where it has every leg (saying why not DraftKings), and
    no book where DraftKings was the only one;
  * each ticket carries FanDuel's and DraftKings' word: ✗ refused, ✓ every leg listed at its number, ✗ a leg listed at
    another number, ? not checked; the refusal is said even with no quotes at all, and SGPX tickets carry it too;
  * the page draws the marks in each card's corner, and Bet it offers no book that refuses the ticket.

Run directly: `python3 tests/test_a_book_that_refuses_a_pair_is_never_named.py`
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
from engine import sgpx as X  # noqa: E402
from engine.sliplive import _key as name_key  # noqa: E402


def _leg(player, team, market, side, line, home="SAS", away="BOS", day="2026-12-08", odds=-150, book="DraftKings"):
    return {"player": player, "team": team, "opponent": away if team == home else home, "market": market,
            "side": side, "line": line, "home": home, "away": away, "game_date": day, "p": 0.6, "odds": odds,
            "book": book, "position": "G"}


AST_O = _leg("Derrick White", "BOS", "ast", "over", 4.5)
STL_U = _leg("Stephon Castle", "SAS", "stl", "under", 1.5)


def _index(rows):
    """{(name, market): {"quotes": [(line, book, over, under)]}} — the quote index's shape (sliplive.quote_index)."""
    out = {}
    for player, market, line, book, over, under in rows:
        out.setdefault((name_key(player), market), {"quotes": []})["quotes"].append((line, book, over, under))
    return out


def test_the_pair_is_draftkings_alone_and_one_games():
    assert not P.books_refuse(AST_O, STL_U) and not P.books_refuse(STL_U, AST_O)
    assert P.refused_books([AST_O, STL_U]) == {"draftkings": "an over on assists beside an under on steals"}
    assert P.refused_books([STL_U, dict(AST_O, side="O")]) == P.refused_books([AST_O, STL_U]), "either order, any spelling"
    assert P.refused_books([AST_O, dict(STL_U, side="over")]) == {}
    assert P.refused_books([dict(AST_O, side="under"), STL_U]) == {}
    other = _leg("Jalen Brunson", "NYK", "stl", "under", 1.5, home="NYK", away="MIA")
    assert P.refused_books([AST_O, other]) == {}, "two games: each game's ticket is its own"
    assert P.relate("nba", AST_O, STL_U).verdict != "kill"
    # the every-book pair is still every book's
    blk = _leg("Victor Wembanyama", "SAS", "blk", "under", 3.5)
    assert P.books_refuse(STL_U, blk) and P.refused_books([STL_U, blk]) == {}
    assert P.book_key("Draft Kings") == P.book_key("DK") == P.book_key("draftkings") == "draftkings"


def test_the_one_book_line_never_names_draftkings_for_it():
    # DraftKings pays more on both legs, and still FanDuel is the one named
    idx = _index([("Derrick White", "ast", 4.5, "DraftKings", -110, -120), ("Derrick White", "ast", 4.5, "FanDuel", -125, -105),
                  ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140), ("Stephon Castle", "stl", 1.5, "FanDuel", 110, -160)])
    ob = G.one_book([AST_O, STL_U], idx)
    assert ob["book"] == "FanDuel", ob
    assert "Not DraftKings: it won't take an over on assists beside an under on steals on one ticket" in ob["words"], ob
    # only DraftKings has both at these numbers: no book is named, and the line says why
    only = _index([("Derrick White", "ast", 4.5, "DraftKings", -110, -120), ("Derrick White", "ast", 5.5, "FanDuel", 120, -150),
                   ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140), ("Stephon Castle", "stl", 1.5, "FanDuel", 110, -160)])
    ob = G.one_book([AST_O, STL_U], only)
    assert ob.get("none") and ob.get("refused") and not ob.get("book"), ob
    assert ob["words"].startswith("DraftKings won't take an over on assists beside an under on steals on one ticket"), ob
    # (9 December 2026: the rank reads the marks, which read the league: FanDuel's 5.5 on an over at 4.5 is a
    # harder number on a ladder the NBA pull buys, so FanDuel won't take it either. Unread without a league.)
    assert G.book_ranker(only, None, "nba")({"legs": [AST_O, STL_U]}) == 2
    # a pair no book refuses is untouched: DraftKings named where it pays more
    reb = dict(AST_O, market="reb", line=4.5)
    idx2 = _index([("Derrick White", "reb", 4.5, "DraftKings", -110, -120), ("Derrick White", "reb", 4.5, "FanDuel", -125, -105),
                   ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140), ("Stephon Castle", "stl", 1.5, "FanDuel", 110, -160)])
    assert G.one_book([reb, STL_U], idx2)["book"] == "DraftKings"


def test_each_ticket_says_fanduels_and_draftkings_word():
    idx = _index([("Derrick White", "ast", 4.5, "DraftKings", -110, -120), ("Derrick White", "ast", 4.5, "FanDuel", -125, -105),
                  ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140), ("Stephon Castle", "stl", 1.5, "FanDuel", 110, -160)])
    m = G.main_books([AST_O, STL_U], idx)
    assert m["fanduel"]["ok"] is True and m["draftkings"]["ok"] is False and m["draftkings"]["refused"], m
    assert "DraftKings won't take an over on assists beside an under on steals" in m["draftkings"]["why"]
    # no quotes at all: the refusal is still said, FanDuel not checked
    m = G.main_books([AST_O, STL_U], None)
    assert m["draftkings"]["ok"] is False and m["fanduel"]["ok"] is None, m
    # FanDuel lists a leg at another number: its mark says so
    reb = dict(AST_O, market="reb", line=4.5, book="")
    idx2 = _index([("Derrick White", "reb", 4.5, "DraftKings", -110, -120), ("Derrick White", "reb", 5.5, "FanDuel", 120, -150),
                   ("Stephon Castle", "stl", 1.5, "DraftKings", 120, -140), ("Stephon Castle", "stl", 1.5, "FanDuel", 110, -160)])
    m = G.main_books([reb, dict(STL_U, book="")], idx2, None, "nba")      # (the league: 9 December 2026)
    assert m["draftkings"]["ok"] is True and m["fanduel"]["ok"] is False and "doesn't list" in m["fanduel"]["why"], m
    assert G.main_books([AST_O], idx) == {}
    # labelled tickets and SGPX tickets carry it, quotes or none
    game = {"threes": [{"legs": [AST_O, STL_U]}]}
    G.label_tickets(game, "nba", None, None)
    assert game["threes"][0]["mains"]["draftkings"]["ok"] is False
    tickets = [{"legs": [AST_O, STL_U]}]
    X._price_books(tickets, None)
    assert tickets[0]["mains"]["draftkings"]["refused"]


def test_a_kept_sgpx_slot_is_priced_as_now():
    # Tonight's tickets went up before the refusal was known: the next build prices each kept ticket's book line and
    # marks again (sgpx.attach as_now), on copies, so the kept file keeps the tickets as they went up.
    import datetime as dt
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location("sgpx_case", ROOT / "tests" / "test_sgpx_joins_the_best_picks_across_games.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    was = T._stub_pairs()
    real = X._price_books
    try:
        root = tempfile.mkdtemp()
        out = T._public(root)
        noon = dt.datetime(2030, 11, 24, 16, 50, tzinfo=dt.timezone.utc)
        X.attach(T._result(), "nfl", out, now=noon)
        kept_file = Path(root) / "data" / "built" / "sgpx_nfl.json"
        before = kept_file.read_text(encoding="utf-8")
        seen = []

        def priced(tickets, books, sport=None):
            for t in tickets:
                t["one_book"] = {"words": "priced now"}
            seen.append(tickets)
        X._price_books = priced
        r2 = T._result()
        X.attach(r2, "nfl", out, now=noon + dt.timedelta(minutes=10))
        again = next(e for e in r2["sgpx"]["slots"] if e["key"] == "2030-11-24T18:00Z")
        assert again["posted"] and all(t["one_book"] == {"words": "priced now"} for t in again["props"]), again["props"][0]
        assert seen and kept_file.read_text(encoding="utf-8") == before, "the kept file keeps them as they went up"
    finally:
        X._price_books = real
        T.GP.ticket = was


def test_the_page_marks_each_card_and_bet_it_skips_the_book():
    bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    assert bp.count("${bpMainsHTML(t)}") >= 2 and "bpRefusedHTML(t)" in bp
    assert "R.parlayBet(b.legs, b.what, b.mains)" in bp
    rep = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
    assert "mainsHTML(t.mains)" in rep and "mains: t.mains || null" in rep
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    i, j = bp.index("const BP_MAIN = "), bp.index("function bpCardHTML(")
    code = ("const escapeHtml = (s) => String(s); const escapeAttr = (s) => String(s);\n" + bp[i:j]
            + "\nconst t = {mains: {fanduel: {ok: true, why: 'FanDuel lists every leg at its number'},"
              " draftkings: {ok: false, refused: true, why: \"DraftKings won't take an over on assists beside an under on steals on one ticket\"}}};"
              "\nconsole.log(JSON.stringify([bpMainsHTML(t), bpRefusedHTML(t), bpMainsHTML({})]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    marks, said, none = json.loads(out.stdout)
    assert 'class="bp-mb yes"' in marks and "✓</b> FanDuel" in marks, marks
    assert 'class="bp-mb no"' in marks and "✗</b> DraftKings" in marks, marks
    assert said.startswith('<p class="bp-refused">DraftKings won') and none == ""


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
