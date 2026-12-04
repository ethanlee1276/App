"""An NBA overtime game counts at regulation length in the minutes base (step AJS, 30 November 2026).

An overtime game hands its starters five more minutes a period, and the minutes base read them as his role. On four
NBA seasons of box scores, each held out, the base with each overtime game scaled to 48/(48 + 5 per overtime)
predicted the next game's minutes better in every season, and points, rebounds and assists with it. The per-minute
rate keeps every minute he played; only the base, the role-jump read and the recent high read the scaled list.

    python3 tests/test_an_overtime_game_counts_at_regulation.py
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nba_build as B                                             # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402


def test_a_games_length_comes_from_its_clubs_minutes():
    assert B.regulation_share(240.0) == 1.0
    assert abs(B.regulation_share(265.0) - 48 / 53) < 1e-9, "one overtime"
    assert abs(B.regulation_share(290.0) - 48 / 58) < 1e-9, "two"
    assert B.regulation_share(None) == 1.0 and B.regulation_share(0) == 1.0
    assert B.regulation_share(200.0) == 1.0, "a club missing box rows is never scaled up"
    assert B.regulation_share(250.0) == 1.0, "ten extra minutes is a rounding of the box, not an overtime"


def _conn(sport="nba"):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    days = ["2026-11-20", "2026-11-22", "2026-11-24", "2026-11-26"]
    for i, day in enumerate(days):
        ot = day == "2026-11-24"                      # a double overtime: 290 club minutes
        for k in range(10):
            mins = (34.0 if k < 5 else 14.0) * (58 / 48 if ot else 1.0)       # 240 a regulation game
            conn.execute("INSERT INTO player_game_logs VALUES (?, 2026, ?, ?, ?, 'BOS', 'NYK', ?, 1, 'min', ?)",
                         (sport, day, f"g{i}", f"Celtic {k}", "S" if k < 5 else "B", mins))
            conn.execute("INSERT INTO player_game_logs VALUES (?, 2026, ?, ?, ?, 'BOS', 'NYK', 'S', 1, 'pts', ?)",
                         (sport, day, f"g{i}", f"Celtic {k}", 12.0))
    return conn


def test_the_build_hands_the_regulation_minutes_beside_the_played_ones():
    h = B.player_history(_conn(), {"BOS"}, "nba", seasons=[2026])["Celtic 0"]
    assert h["dates"][1] == "2026-11-24"
    assert round(h["minutes"][1], 1) == round(34.0 * 58 / 48, 1), "what he played stays as played"
    assert h["minutes_regulation"][1] == 34.0 and h["minutes_regulation"][0] == 34.0, "the overtime night at 48"
    wnba = B.player_history(_conn("wnba"), {"BOS"}, "wnba", seasons=[2026])["Celtic 0"]
    assert "minutes_regulation" not in wnba, "the NBA only, the league it was measured in"
    import os
    old = os.environ.get(B.OVERTIME_ENV)
    try:
        os.environ[B.OVERTIME_ENV] = "off"
        off = B.player_history(_conn(), {"BOS"}, "nba", seasons=[2026])["Celtic 0"]
        assert "minutes_regulation" not in off and not B.overtime_on(), "the switch turns it off"
    finally:
        if old is None:
            os.environ.pop(B.OVERTIME_ENV, None)
        else:
            os.environ[B.OVERTIME_ENV] = old


def _prop(**kw):
    p = {"player": "A Starter", "team": "BOS", "opponent": "NYK", "market": "pts", "line": 20.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [40.0, 34.0, 34.0, 34.0, 34.0, 34.0],
         "values": [22.0, 20.0, 20.0, 20.0, 20.0, 20.0], "is_starter": True, "spread": -3.0, "is_favorite": True,
         "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_reads_the_base_at_regulation_and_the_rate_as_played():
    raw = project(_prop())
    reg = project(_prop(minutes_regulation=[40.0 * 48 / 53, 34.0, 34.0, 34.0, 34.0, 34.0]))
    assert reg["proj_min"] < raw["proj_min"], (reg["proj_min"], raw["proj_min"])
    assert reg["projection"] < raw["projection"]
    assert reg["chain"]["base"]["rate_per_min"] == raw["chain"]["base"]["rate_per_min"], "the per-minute rate is his"
    assert reg["minutes"] == raw["minutes"], "the minutes he played are handed back as played"
    same = project(_prop(minutes_regulation=[40.0, 34.0, 34.0, 34.0, 34.0, 34.0]))
    assert same["projection"] == raw["projection"], "no overtime, no change"
    odd = project(_prop(minutes_regulation=[30.0]))
    assert odd["projection"] == raw["projection"], "a list of another length is not read"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
