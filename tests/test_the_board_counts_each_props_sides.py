"""The board counts, per bought game, how many player props the books quoted on both sides and how many on one side
only, and names the events the props pull could not place (9 December 2026).

The owner: college basketball "is not getting any most likely picks or game report picks or parlays or any of that".
The 7am board matched 113 of its props to a book's quote and 15 to a quote on both sides; a prop with no two-sided
quote is "no real book price" to the board (`nba_build.best_two_way`) and is never a pick. Whether the other 98 were
the books posting one side or our pairing losing the other could only be read on the box, and the odds line's "4
event(s) DROPPED — see the odds diagnosis" pointed at a terminal. Both are now on the board: a count of sides per game
and per book (`engine/propmenu.sides`), never a number or its odds, and the dropped events' names and reasons
(`odds_drops`).

    python3 tests/test_the_board_counts_each_props_sides.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import propmenu as PM                    # noqa: E402

NOW = 1796817600.0          # 2026-12-09T12:00Z


def _o(name, who, point, odds):
    return {"name": name, "description": who, "point": point, "price": odds}


def _write(folder, name, away, home, books):
    path = Path(folder) / name
    path.write_text(json.dumps({"away_team": away, "home_team": home, "commence_time": "2026-12-10T00:00:00Z",
                                "bookmakers": books}))
    os.utime(path, (NOW - 3600, NOW - 3600))


def _game(folder):
    _write(folder, "odds_event_cbb_e1_x.json", "Michigan Wolverines", "Rutgers Scarlet Knights", [
        {"key": "fanduel", "title": "FanDuel", "markets": [
            {"key": "player_points", "outcomes": [
                _o("Over", "Yaxel Lendeborg", 15.5, -118), _o("Under", "Yaxel Lendeborg", 15.5, -108),
                _o("Over", "Dylan Harper", 18.5, -125)]},
            {"key": "player_points_alternate", "outcomes": [_o("Over", "Yaxel Lendeborg", 19.5, 210)]}]},
        {"key": "draftkings", "title": "DraftKings", "markets": [
            {"key": "player_rebounds", "outcomes": [_o("Over", "Yaxel Lendeborg", 8.5, -131)]},
            {"key": "player_assists", "outcomes": [_o("Under", "Elliot Cadeau", 4.5, 102)]},
            {"key": "h2h", "outcomes": [{"name": "Michigan Wolverines", "price": -240}]}]},
        {"key": "betmgm", "title": "BetMGM", "markets": [{"key": "spreads", "outcomes": []}]},
    ])


def test_each_game_counts_its_props_on_both_sides_and_on_one():
    d = tempfile.mkdtemp()
    _game(d)
    rows = PM.census("cbb", now=NOW, cache_dir=d)
    assert len(rows) == 1
    r = rows[0]
    # Lendeborg's points both sides at FanDuel; Harper's points, Lendeborg's rebounds, Cadeau's assists one side.
    assert r["both_sides"] == 1 and r["one_side"] == 3, r
    assert r["by_book"] == {"DraftKings": {"both": 0, "over_only": 1, "under_only": 1},
                            "FanDuel": {"both": 1, "over_only": 1, "under_only": 0}}, r["by_book"]
    assert "BetMGM" not in r["by_book"], "a book with no player market is not a row"
    assert r["posted"] == "player props and ladders" and r["player_markets"] == 3


def test_a_prop_two_sided_at_any_book_counts_once_as_both():
    d = tempfile.mkdtemp()
    _write(d, "odds_event_cbb_e2_x.json", "A", "B", [
        {"key": "fanduel", "title": "FanDuel", "markets": [
            {"key": "player_points", "outcomes": [_o("Over", "P", 10.5, -110)]}]},
        {"key": "draftkings", "title": "DraftKings", "markets": [
            {"key": "player_points", "outcomes": [_o("Over", "P", 10.5, -112), _o("Under", "P", 10.5, -108)]}]},
    ])
    r = PM.census("cbb", now=NOW, cache_dir=d)[0]
    assert (r["both_sides"], r["one_side"]) == (1, 0), r
    # An Over and an Under at DIFFERENT numbers is not one two-sided quote.
    d2 = tempfile.mkdtemp()
    _write(d2, "odds_event_cbb_e3_x.json", "A", "B", [
        {"key": "fanduel", "title": "FanDuel", "markets": [
            {"key": "player_points", "outcomes": [_o("Over", "P", 10.5, -110), _o("Under", "P", 11.5, -110)]}]}])
    r2 = PM.census("cbb", now=NOW, cache_dir=d2)[0]
    assert (r2["both_sides"], r2["one_side"]) == (0, 1), r2
    assert r2["by_book"]["FanDuel"] == {"both": 0, "over_only": 1, "under_only": 1}


def test_control_a_game_with_no_player_markets_carries_no_count():
    d = tempfile.mkdtemp()
    _write(d, "odds_event_cbb_e4_x.json", "Rider Broncs", "Georgetown Hoyas", [
        {"key": "fanduel", "title": "FanDuel", "markets": [{"key": "h2h", "outcomes": []}]}])
    r = PM.census("cbb", now=NOW, cache_dir=d)[0]
    assert r["posted"] == "no player markets"
    assert "both_sides" not in r and "by_book" not in r


def test_the_line_says_the_sides_and_nothing_says_a_number():
    d = tempfile.mkdtemp()
    _game(d)
    rows = PM.census("cbb", now=NOW, cache_dir=d)
    assert PM.summary(rows).endswith("; 1 prop(s) quoted on both sides, 3 on one side only"), PM.summary(rows)
    text = json.dumps(rows)
    assert "price" not in text
    for odds in ("-118", "-108", "-125", "-131", "102", "210", "-240"):
        assert odds not in text, f"{odds} leaked into the census"
    # A board with no counted props keeps the old line.
    assert PM.summary([{"player_markets": 0, "ladders": 0}]) == \
        "1 game(s) bought: 0 with player props, 0 with ladders only, 1 with none"


def test_the_basketball_board_names_the_events_the_pull_dropped():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    i = src.index("if res.dropped_events:")
    block = src[i:i + 2200]
    assert 'out["odds_drops"] = [' in block
    assert '("away", "home", "reason", "unmapped", "mapped_to")' in block
    assert "res.dropped_events[:12]" in block


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
