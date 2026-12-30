"""A player's price says how old IT is, not how old the game lines beside it are.

30 December 2026, the audit of what happens when something breaks. Player prices and game lines are two purchases: the
first dear and a few times a day, the second three credits and far more often. An NFL row took its game's stamp, and
the cheap pull overwrites that, so a prop bought nine hours ago said "priced 12m ago". Hoops, hockey, baseball and
college rows said nothing, and a row with no age reads as just bought to everything that asks (engine/potd).

    python3 tests/test_a_players_price_says_its_own_age.py
"""
from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.chdir(ROOT)

from engine import potd                                                  # noqa: E402
from engine.sources import oddsapi as oa                                 # noqa: E402

HOUR = 3600.0


def test_football_says_the_players_own_pull_and_the_game_its_own():
    C, L = __import__("test_stale_price_ceiling"), __import__("test_free_lines")
    from engine.pipeline import price_props
    from engine.sources import nflpart
    nflpart.load_participation = lambda *a, **k: []               # a 49 MB file, never asked for here
    _res, slate = C._attach_event(9 * HOUR)                       # his price: nine hours ago
    game, kept = slate.games[0], L._ev
    L._ev = lambda: {**C.PROP_EVENT, "bookmakers": [{**b, "markets": b["markets"][:1]} for b in C.PROP_EVENT["bookmakers"]]}
    try:
        L._apply(game, payload_age_s=12 * 60)                     # the game lines: twelve minutes ago
    finally:
        L._ev = kept
    assert game.priced_from == "board" and 700 < game.price_age_s < 800, (game.priced_from, game.price_age_s)
    row = next(r for r in price_props(slate, sport="nfl") if r["player"] == "Josh Allen")
    assert (row["price_age_s"], row["priced_from"]) == (9 * HOUR, "event"), (row["price_age_s"], row["priced_from"])


def test_a_hockey_row_says_it_and_the_pick_of_the_day_can_ask():
    H = __import__("test_nhl_board_builds")

    def odds(slate):
        said = H._odds(slate)
        for g in slate.games:
            g.props_age_s, g.price_age_s, g.priced_from = 40 * HOUR, 60.0, "board"
        return said
    out, _ = H.B.build("2025-10-30", H.TONIGHT, H._history(), attach_odds=odds, injuries={}, starters={}, lines={})
    rows = out["recommendations"]
    assert rows and all(r["price_age_s"] == 40 * HOUR for r in rows), [(r["player"], r.get("price_age_s")) for r in rows]
    assert all(potd._price_is_stale(r) for r in rows)


def test_a_college_row_says_the_age_of_its_own_games_pull():
    S = __import__("test_a_saturday_prices_more_college_games")
    from engine.cfb import props
    book, (games, priced) = S._Book(), S._saturday(6)
    book.written, book.now = {f"e{i}": S._at(3).timestamp() for i in range(6)}, S._at(12).timestamp()     # nine hours
    with S._Swap(oa, "fetch_event_odds", book.fetch), S._Swap(oa, "event_cache_age", book.age), \
            S._Swap(S.pricedplayers, "Tracker", S._Tracker):
        S.CB.attach_player_quotes(games, priced, cache_only=True, now=S._at(12), cap=6)
    _teams, objs = props._game_objects(games, {})
    ages = {oa.player_price_stamp(g)["price_age_s"] for g in objs }
    assert ages == {9 * HOUR} and len(objs) == 6, (ages, len(objs))


def test_a_baseball_row_says_it():
    M = __import__("test_mlb")
    from engine.mlb.data_loader import load_mlb_slate
    from engine.mlb.pipeline import run_mlb_slate
    slate = load_mlb_slate(M.SLATE)
    for g in slate.games:
        g.props_age_s = 7 * HOUR
    rows = [r for r in run_mlb_slate(slate, il_map={})["recommendations"] if r["has_market"]]
    assert rows and all(r["price_age_s"] == 7 * HOUR for r in rows), [r.get("price_age_s") for r in rows]


def test_a_hoops_row_takes_its_clubs_game():
    class G:
        def __init__(self, home, away, props_age_s=None, price_age_s=None, priced_from=""):
            self.home, self.away, self.props_age_s = home, away, props_age_s
            self.price_age_s, self.priced_from = price_age_s, priced_from
    rows = [{"team": "BOS", "odds": -110}, {"team": "UTA", "odds": -110}, {"team": "UTA", "has_market": False}, {"team": "SEA"}]
    n = oa.stamp_player_rows(rows, [G("BOS", "MIA", 8 * HOUR, 60.0, "board"), G("DEN", "UTA", None, 300.0, "board")])
    assert n == 2 and rows[0]["price_age_s"] == 8 * HOUR and rows[0]["priced_from"] == "event", rows
    assert rows[1]["price_age_s"] == 300.0 and "price_age_s" not in rows[2] and "price_age_s" not in rows[3], rows
    # The build does it to the rows it goes on with: right after they are made, before the Pick of the Day.
    main = next(f for f in ast.parse((ROOT / "nba_build.py").read_text(encoding="utf-8")).body
                if isinstance(f, ast.FunctionDef) and f.name == "main")
    at = {}
    for c in ast.walk(main):
        if isinstance(c, ast.Call):
            at.setdefault(getattr(c.func, "id", getattr(c.func, "attr", "")), c.lineno)
    assert at["shared_recommendations"] < at["_stamp_rows"] < at["attach"], at


def test_the_one_board_says_it_where_the_rows_maker_did_not():
    from engine import likelyboard
    row = {"kind": "prop", "player": "A", "team": "BOS", "market": "pts", "side": "OVER", "line": 20.5, "odds": -115,
           "book": "DraftKings", "model_prob": 0.56}
    result = {"date": "2026-12-30", "games": [], "recommendations": [{"player": "Z", "team": "BOS", "price_age_s": 8 * HOUR},
                                                                    {"player": "Y", "team": "MIA", "price_age_s": None}],
              "matchup_picks": [{"props": [row, dict(row, player="B", team="MIA")]}],
              "most_likely": [dict(row, player="C", locked=True, priced_at="2026-12-30T01:00:00Z")]}
    ages = {}
    real = likelyboard.model_matchups
    likelyboard.model_matchups = lambda recs: {}
    try:
        for r in likelyboard.build(result, sport="nba", band_verdict=None)["rows"]:
            ages[r["player"]] = r.get("price_age_s")
    finally:
        likelyboard.model_matchups = real
    assert ages == {"A": 8 * HOUR, "B": None, "C": None}, ages


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
