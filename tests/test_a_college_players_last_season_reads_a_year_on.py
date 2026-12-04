"""A college player's games from last season read a year on (step AKA, 30 November 2026).

Early in a season his per-minute rate still holds last season's games, and a college player is a year further on.
On five college seasons, each held out, last season's games read 5% up in the rate were closer in every season for
points, rebounds, assists and threes. The NBA's were mixed: college only. The lists the page shows stay as played.

    python3 tests/test_a_college_players_last_season_reads_a_year_on.py
"""
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nba_build as B                                             # noqa: E402
from engine.hoops import CBB                                     # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402


def _conn(sport):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    days = [("2026-03-01", 2025), ("2026-03-05", 2025), ("2026-11-10", 2026), ("2026-11-14", 2026)]
    for i, (day, season) in enumerate(days):
        for market, value in (("min", 30.0), ("pts", 12.0)):
            conn.execute("INSERT INTO player_game_logs VALUES (?, ?, ?, ?, 'A Guard', 'DUKE', 'UNC', 'S', 1, ?, ?)",
                         (sport, season, day, f"g{i}", market, value))
    return conn


def test_the_build_marks_last_seasons_games_for_college_only():
    h = B.player_history(_conn("cbb"), {"DUKE"}, "cbb", seasons=[2026, 2025])["A Guard"]
    assert h["dates"] == ["2026-11-14", "2026-11-10", "2026-03-05", "2026-03-01"]
    assert h["older"] == [False, False, True, True]
    nba = B.player_history(_conn("nba"), {"DUKE"}, "nba", seasons=[2026, 2025])["A Guard"]
    assert "older" not in nba
    assert B.growth_for("cbb") == 1.05 and B.growth_for("nba") == 1.0 and B.growth_for("wnba") == 1.0
    old = os.environ.get(B.GROWTH_ENV)
    try:
        os.environ[B.GROWTH_ENV] = "off"
        assert B.growth_for("cbb") == 1.0
    finally:
        if old is None:
            os.environ.pop(B.GROWTH_ENV, None)
        else:
            os.environ[B.GROWTH_ENV] = old


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "pts", "line": 12.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [30.0] * 8, "values": [12.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_rate_reads_last_seasons_games_up_and_the_page_keeps_them_as_played():
    flat = project(_prop(), CBB)
    older = [False, False, False, True, True, True, True, True]
    grown = project(_prop(older_games=older, growth=1.05), CBB)
    # (The eight weigh 0.5 ** (i / 10), newest first: college's points lean to his newest games, steps AKD/AKL.)
    ws = [0.5 ** (i / 10.0) for i in range(8)]
    want = sum(w * 12.0 * (1.05 if o else 1.0) for w, o in zip(ws, older)) / sum(w * 30.0 for w in ws)
    assert abs(grown["chain"]["base"]["rate_per_min"] - round(want, 4)) < 1e-4
    assert grown["projection"] > flat["projection"]
    assert any("read 5% up in his rate" in n for n in grown.get("context") or [])
    assert project(_prop(older_games=[False] * 8, growth=1.05), CBB)["projection"] == flat["projection"]
    assert project(_prop(older_games=older, growth=1.0), CBB)["projection"] == flat["projection"]
    assert project(_prop(older_games=[True], growth=1.05), CBB)["projection"] == flat["projection"], \
        "a list of another length is not read"
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"older_games": h.get("older"), "growth": growth_for(args.league),' in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
