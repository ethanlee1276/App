"""A skater's blocked shots read the rink's scorekeeping (step AKW, 1 December 2026).

A blocked shot is a call the home rink's scorer makes, and rinks call them differently. Each rink's blocked shots a
game at home (both sides) over its team's on the road, against the league's mean of that ratio, shrunk by
n / (n + 246) (n its home games weighed, half-life 82 games a side); his number moves by tonight's rink over the rinks
of his rate's games, weighed as the rate is. On five NHL seasons of box scores, each held out, on the board's own
curve, it read every season closer at the practice line and a book-like line, all skaters and 15+ minutes, and the
squared error. Shots, points, assists and goals read as before; NHL_RINK_BLOCKS=off prices exactly as before.

    python3 tests/test_nhl_blocks_read_the_rinks_scorekeeping.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine.nhl import model as M                                  # noqa: E402


def _switch(value):
    old = os.environ.get(M.RINK_ENV)
    if value is None:
        os.environ.pop(M.RINK_ENV, None)
    else:
        os.environ[M.RINK_ENV] = value
    return old


def _weighed(n):
    return sum(0.5 ** (i / M.RINK_HALF_LIFE) for i in range(n))


def _his_games(n=20, team="BOS", away_at="TOR", toi=20.0):
    """His games newest first: home and road in turn, the road games at ``away_at``."""
    out = []
    for i in range(n):
        home = 1 if i % 2 == 0 else 0
        out.append({"date": f"2025-02-{28 - i:02d}", "team": team, "opponent": away_at, "home": home, "toi": toi,
                    "blocks": 1.5, "sog": 2.0, "assists": 0.3, "points": 0.5, "goals": 0.2})
    return out


def test_a_games_blocks_sum_both_sides_and_need_both_sides_logged():
    conn = db.connect(":memory:")
    rows = []
    for player, team, opp, home, blocks in (("A One", "BOS", "TOR", 1, 3), ("B Two", "BOS", "TOR", 1, 4),
                                            ("C Three", "TOR", "BOS", 0, 5)):
        for market, value in (("blocks", blocks), ("sog", 9)):
            rows.append({"sport": "nhl", "season": 2025, "period": "2025-01-05", "game_id": "g1", "player": player,
                         "team": team, "opponent": opp, "position": "D", "home": home, "market": market,
                         "value": value})
    rows.append({"sport": "nhl", "season": 2025, "period": "2025-01-06", "game_id": "g2", "player": "D Four",
                 "team": "MTL", "opponent": "NYR", "position": "D", "home": 1, "market": "blocks", "value": 6})
    db.upsert_player_logs(conn, rows)
    assert M.rink_blocks(conn) == {("BOS", "2025-01-05"): ("TOR", 12.0)}, "MTL's game has one side only: left out"
    assert M.rink_seasons([2026, 2025]) == [2023, 2024, 2025, 2026] and M.rink_seasons([]) == []


def test_a_rinks_factor_is_home_over_road_against_the_league_shrunk():
    n = 12
    games, day = {}, 0

    def play(home, away, total):
        nonlocal day
        day += 1
        games[(home, f"2025-{1 + day // 28:02d}-{1 + day % 28:02d}")] = (away, total)
    for _ in range(n):
        play("AAA", "DDD", 30.0)                                   # AAA's scorer counts half again as many
        play("BBB", "AAA", 20.0)
        play("BBB", "CCC", 20.0)
        play("CCC", "AAA", 20.0)
        play("CCC", "BBB", 20.0)
    for _ in range(3):
        play("EEE", "DDD", 40.0)                                   # three games a side: too few to read
        play("FFF", "EEE", 20.0)
    f = M.rink_factors(games)
    assert not {"EEE", "FFF", "DDD"} & set(f), "thin rinks and a team that never hosts are not read"
    # AAA 30 at home against 20 on the road; BBB and CCC 20 against 20 (BBB's road games at CCC, CCC's at BBB)
    mean = (1.5 + 1.0 + 1.0) / 3.0
    na, nb = _weighed(n), _weighed(2 * n)
    assert abs(f["AAA"] - (1.0 + (1.5 / mean - 1.0) * na / (na + M.RINK_K))) < 1e-12
    assert abs(f["BBB"] - (1.0 + (1.0 / mean - 1.0) * nb / (nb + M.RINK_K))) < 1e-12
    assert f["AAA"] > 1.0 > f["BBB"]
    teams = {"AAA": {"gf": 3.0}, "BBB": {"gf": 3.0}}
    M.attach_rinks(teams, f)
    assert teams["AAA"]["rink_blocks"] == f["AAA"] and "CCC" not in teams


def test_tonight_at_a_generous_rink_against_the_rinks_of_his_games():
    teams = {"MTL": {"rink_blocks": 1.05}, "BOS": {"rink_blocks": 0.95}, "TOR": {}}
    games = _his_games()
    old = _switch(None)
    try:
        road = M.rink_read("blocks", games, teams, "BOS", "MTL", 0)
        home = M.rink_read("blocks", games, teams, "BOS", "MTL", 1)
    finally:
        _switch(old)
    w = [M._w(i, M.RATE_HALF_LIFE) * 20.0 for i in range(20)]
    window = sum(wi * (0.95 if i % 2 == 0 else 1.0) for i, wi in enumerate(w)) / sum(w)
    assert abs(road[2] - window) < 1e-12 and road[1] == 1.05
    assert abs(road[0] - 1.05 / window) < 1e-12 and road[0] > 1.0
    assert home[1] == 0.95 and abs(home[0] - 0.95 / window) < 1e-12 and home[0] < 1.0, "his own rink, at home"


def test_rinks_without_a_factor_read_level():
    old = _switch(None)
    try:
        f, tonight, window = M.rink_read("blocks", _his_games(), {"BOS": {"gf": 3.0}}, "BOS", "TOR", 0)
    finally:
        _switch(old)
    assert f == 1.0 and tonight == 1.0 and window == 1.0


def test_other_markets_an_unknown_venue_and_the_switch_off_read_nothing():
    teams = {"MTL": {"rink_blocks": 1.05}, "BOS": {"rink_blocks": 0.95}}
    old = _switch(None)
    try:
        for market in ("sog", "points", "assists", "goals", "anytime_goal", "saves"):
            assert M.rink_read(market, _his_games(), teams, "BOS", "MTL", 0) == (1.0, None, None), market
        assert M.rink_read("blocks", _his_games(), teams, "BOS", "MTL", None) == (1.0, None, None)
        assert M.rink_read("blocks", _his_games(), {}, "BOS", "MTL", 0) == (1.0, None, None)
        _switch("off")
        assert not M.rink_on()
        assert M.rink_read("blocks", _his_games(), teams, "BOS", "MTL", 0) == (1.0, None, None)
    finally:
        _switch(old)


def test_the_projection_moves_by_the_factor_and_says_it():
    lg = M.league_rates({"A": {"position": "D", "games": _his_games(n=60)},
                         "G": {"position": "G", "games": [{"date": "2025-01-01", "toi": 60.0, "saves": 25.0,
                                                           "shots_against": 27.0}]}})
    p = {"position": "D", "team": "BOS", "games": _his_games()}
    rinks = {"MTL": {"rink_blocks": 1.05}, "BOS": {"rink_blocks": 0.95}}
    old = _switch(None)
    try:
        at_mtl = M.skater_projection(p, "blocks", lg, rinks, "MTL", home=0)
        plain = M.skater_projection(p, "blocks", lg, {"MTL": {}, "BOS": {}}, "MTL", home=0)
        shots = M.skater_projection(p, "sog", lg, rinks, "MTL", home=0)
        shots_plain = M.skater_projection(p, "sog", lg, {"MTL": {}, "BOS": {}}, "MTL", home=0)
    finally:
        _switch(old)
    assert abs(at_mtl["mean"] / plain["mean"] - at_mtl["rink_factor"]) < 1e-3
    assert at_mtl["rink_factor"] > 1.0 and at_mtl["rink_tonight"] == 1.05 and at_mtl["rink_window"] < 1.0
    assert plain["rink_factor"] == 1.0 and plain["rink_tonight"] == 1.0
    assert shots["mean"] == shots_plain["mean"] and shots["rink_factor"] == 1.0 and shots["rink_tonight"] is None


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
