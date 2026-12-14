"""The board's prop menu counts, market by market, how many players the books quoted on both sides and how many on one
side only (engine/propmenu.sides, 14 December 2026).

The owner: "it just seems like every game report and all parlays and all picks is either just rebounds or assists or
steals". On the NBA board of 14 December 18 three-point props reached Most Likely across 11 games, where every
rostered man's threes are projected, and a prop with no two-sided quote is "no real book price" to the board
(`nba_build.best_two_way`). Whether the books quoted the rest on one side only, or not at all, was a count per game
across every market; now each market carries its own, a count of sides and never a number or its odds.

    python3 tests/test_the_menu_counts_each_markets_sides.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import propmenu as PM                    # noqa: E402

NOW = 1797249600.0          # 2026-12-14T12:00Z


def _o(name, who, point, odds):
    return {"name": name, "description": who, "point": point, "price": odds}


def _write(folder, books, name="odds_event_nba_e1_x.json"):
    path = Path(folder) / name
    path.write_text(json.dumps({"away_team": "Brooklyn Nets", "home_team": "Detroit Pistons",
                                "commence_time": "2026-12-15T00:10:00Z", "bookmakers": books}))
    os.utime(path, (NOW - 3600, NOW - 3600))


def _game(folder):
    _write(folder, [
        {"key": "fanduel", "title": "FanDuel", "markets": [
            {"key": "player_points", "outcomes": [_o("Over", "Cade Cunningham", 26.5, -115),
                                                  _o("Under", "Cade Cunningham", 26.5, -105)]},
            {"key": "player_threes", "outcomes": [_o("Over", "Cade Cunningham", 2.5, 120),
                                                  _o("Under", "Cade Cunningham", 2.5, -150),
                                                  _o("Over", "Cam Thomas", 2.5, -140),
                                                  _o("Over", "Michael Porter Jr.", 3.5, 110)]},
            {"key": "player_threes_alternate", "outcomes": [_o("Over", "Cam Thomas", 4.5, 300)]}]},
        {"key": "draftkings", "title": "DraftKings", "markets": [
            {"key": "player_threes", "outcomes": [_o("Under", "Michael Porter Jr.", 3.5, -135)]},
            {"key": "player_rebounds", "outcomes": [_o("Over", "Jalen Duren", 11.5, -120),
                                                    _o("Under", "Jalen Duren", 11.5, -110)]}]},
    ])


def test_each_market_counts_its_players_on_both_sides_and_on_one():
    d = tempfile.mkdtemp()
    _game(d)
    r = PM.census("nba", now=NOW, cache_dir=d)[0]
    # Cunningham's threes both sides at FanDuel; Thomas's over alone; Porter's over at FanDuel and under at
    # DraftKings is two books' one side each, not one two-sided quote. The ladder is not a standard market.
    assert r["by_market"] == {"player_points": {"both": 1, "one_side": 0},
                              "player_rebounds": {"both": 1, "one_side": 0},
                              "player_threes": {"both": 1, "one_side": 2}}, r["by_market"]
    assert sum(v["both"] for v in r["by_market"].values()) == r["both_sides"] == 3
    assert sum(v["one_side"] for v in r["by_market"].values()) == r["one_side"] == 2
    assert list(r["by_market"]) == sorted(r["by_market"]), "in a steady order"


def test_no_number_and_no_price_in_the_count():
    d = tempfile.mkdtemp()
    _game(d)
    text = json.dumps(PM.census("nba", now=NOW, cache_dir=d))
    assert "price" not in text
    for odds in ("-115", "-105", "120", "-150", "-140", "110", "300", "-135", "-120"):
        assert odds not in text, f"{odds} leaked into the census"
    for line in ("26.5", "2.5", "3.5", "11.5"):
        assert line not in text, f"the number {line} leaked into the census"


def test_control_a_game_with_no_player_markets_carries_no_count():
    d = tempfile.mkdtemp()
    _write(d, [{"key": "fanduel", "title": "FanDuel", "markets": [{"key": "h2h", "outcomes": []}]}])
    r = PM.census("nba", now=NOW, cache_dir=d)[0]
    assert r["posted"] == "no player markets" and "by_market" not in r, r


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
