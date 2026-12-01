"""A skater's assists and points read his team's shooting luck (step AKV, 1 December 2026).

A skater's assists and points ride on his team's goals, and a team's shooting percentage over a few dozen games is
mostly luck. On five NHL seasons of box scores, each held out, his number times 1 + lift * x (his team's shooting over
the games his rate reads against its own long run, read against the league's drift that night) read the 0.5 line
closer in every season for points at every lift from -0.10 to -0.40 and for assists at -0.10 to -0.20; it ships at
-0.30 and -0.15. Shots, goals and blocks read as before; NHL_TEAM_SHOOTING=off prices exactly as before.

    python3 tests/test_nhl_assists_and_points_read_team_shooting_luck.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine.nhl import model as M                                  # noqa: E402


def _switch(value):
    old = os.environ.get(M.TEAM_SH_ENV)
    if value is None:
        os.environ.pop(M.TEAM_SH_ENV, None)
    else:
        os.environ[M.TEAM_SH_ENV] = value
    return old


def _days(n, start=1):
    return [f"2025-01-{start + i:02d}" for i in range(n)]


def _teams(team="BOS", goals=4.0, shots=30.0, n=20, long_=0.10, start=1):
    """One team with ``n`` game days of ``goals`` on ``shots`` and a long run of ``long_``."""
    return {team: {"gf": 3.0, "sh_long": long_, "sh_games": {d: (goals, shots) for d in _days(n, start)}}}


def _his_games(team="BOS", n=20, start=1, toi=18.0):
    """His games newest first, each played for ``team``."""
    return [{"date": d, "team": team, "toi": toi, "assists": 0.6, "points": 0.9, "sog": 2.5, "goals": 0.3,
             "blocks": 0.4} for d in reversed(_days(n, start))]


def test_team_totals_sum_the_skaters_goals_and_shots_per_game():
    conn = db.connect(":memory:")
    rows = []
    for player, team, goals, sog in (("A One", "BOS", 1, 5), ("B Two", "BOS", 2, 7), ("C Three", "TOR", 0, 9)):
        for market, value in (("goals", goals), ("sog", sog), ("assists", 1)):
            rows.append({"sport": "nhl", "season": 2025, "period": "2025-01-05", "game_id": "g1", "player": player,
                         "team": team, "opponent": "X", "position": "C", "home": 1, "market": market, "value": value})
    db.upsert_player_logs(conn, rows)
    tsh = M.team_shooting(conn)
    assert tsh[("BOS", "2025-01-05")] == (3.0, 12.0)
    assert tsh[("TOR", "2025-01-05")] == (0.0, 9.0)
    assert M.team_sh_seasons([2026, 2025]) == [2024, 2025, 2026] and M.team_sh_seasons([]) == []


def test_a_teams_long_run_reads_its_games_newest_first_with_a_long_memory():
    tsh = {("BOS", d): (3.0 if i % 2 else 2.0, 30.0) for i, d in enumerate(_days(20))}
    tsh[("NYR", "2025-01-01")] = (1.0, 30.0)                     # too few shots for a long run
    tsh[("ZZZ", "2025-01-01")] = (9.0, 30.0)                     # no profile: left out
    teams = {"BOS": {"gf": 3.0}, "NYR": {"gf": 3.0}}
    M.attach_team_shooting(teams, tsh)
    days = sorted(_days(20), reverse=True)
    w = [0.5 ** (i / M.TEAM_SH_LONG_HALF_LIFE) for i in range(20)]
    want = sum(wi * tsh[("BOS", d)][0] for wi, d in zip(w, days)) / sum(wi * 30.0 for wi in w)
    assert abs(teams["BOS"]["sh_long"] - want) < 1e-12
    assert teams["BOS"]["sh_games"]["2025-01-03"] == tsh[("BOS", "2025-01-03")]
    assert teams["NYR"]["sh_long"] is None
    assert "ZZZ" not in teams
    # the league's drift: BOS alone has 20 games, its last 60 weighed as a rate is, against its own long run
    r = [M._w(i, M.RATE_HALF_LIFE) for i in range(20)]
    recent = sum(ri * tsh[("BOS", d)][0] for ri, d in zip(r, days)) / sum(ri * 30.0 for ri in r)
    assert abs(teams["BOS"]["sh_drift"] - (recent / want - 1.0)) < 1e-12
    assert teams["NYR"]["sh_drift"] == teams["BOS"]["sh_drift"], "one league, one drift"


def test_the_read_is_against_the_leagues_drift():
    old = _switch(None)
    try:
        teams = _teams(goals=4.0, shots=30.0)
        teams["BOS"]["sh_drift"] = 0.05                            # the league is running 5% over its own run
        f, window, long_ = M.team_sh_read("points", _his_games(), teams, "BOS")
        level = _teams(goals=3.15, shots=30.0)                     # a team running just at the league's drift
        level["BOS"]["sh_drift"] = 0.05
        flat = M.team_sh_read("points", _his_games(), level, "BOS")[0]
    finally:
        _switch(old)
    assert abs(f - (1.0 - 0.30 * ((4.0 / 30.0) / 0.10 / 1.05 - 1.0))) < 1e-12
    assert abs(flat - 1.0) < 1e-12, "no luck to take out when a team runs with the league"


def test_a_hot_shooting_team_brings_his_points_and_assists_down():
    old = _switch(None)
    try:
        teams = _teams(goals=4.0, shots=30.0)                      # 13.3% against a 10% long run
        pts = M.team_sh_read("points", _his_games(), teams, "BOS")
        ast = M.team_sh_read("assists", _his_games(), teams, "BOS")
    finally:
        _switch(old)
    x = (4.0 / 30.0) / 0.10 - 1.0
    assert abs(pts[0] - (1.0 - 0.30 * x)) < 1e-12 and pts[0] < 1.0
    assert abs(ast[0] - (1.0 - 0.15 * x)) < 1e-12 and pts[0] < ast[0] < 1.0
    assert abs(pts[1] - 4.0 / 30.0) < 1e-12 and pts[2] == 0.10


def test_a_cold_shooting_team_brings_them_up():
    old = _switch(None)
    try:
        f, window, long_ = M.team_sh_read("points", _his_games(), _teams(goals=2.0, shots=30.0), "BOS")
    finally:
        _switch(old)
    assert abs(f - (1.0 - 0.30 * ((2.0 / 30.0) / 0.10 - 1.0))) < 1e-12 and f > 1.0


def test_shots_goals_and_blocks_read_no_team_shooting():
    old = _switch(None)
    try:
        for market in ("sog", "goals", "anytime_goal", "blocks", "saves"):
            assert M.team_sh_read(market, _his_games(), _teams(), "BOS") == (1.0, None, None), market
    finally:
        _switch(old)


def test_no_read_without_enough_shots_or_a_long_run_or_with_the_switch_off():
    old = _switch(None)
    try:
        thin = M.team_sh_read("points", _his_games(n=3), _teams(n=3), "BOS")
        assert thin[0] == 1.0 and thin[1] is None, "three games of 30 shots are under the floor"
        no_long = _teams()
        no_long["BOS"]["sh_long"] = None
        assert M.team_sh_read("points", _his_games(), no_long, "BOS") == (1.0, None, None)
        assert M.team_sh_read("points", _his_games(), {}, "BOS") == (1.0, None, None)
        _switch("off")
        assert not M.team_sh_on()
        assert M.team_sh_read("points", _his_games(), _teams(), "BOS") == (1.0, None, None)
    finally:
        _switch(old)


def test_a_traded_skater_reads_each_games_own_team_against_tonights_long_run():
    old = _switch(None)
    try:
        teams = _teams("BOS", goals=2.0, shots=30.0, n=20, long_=0.09)
        teams.update(_teams("TOR", goals=5.0, shots=30.0, n=20, long_=0.11, start=21))
        games = _his_games("TOR", n=10, start=21) + _his_games("BOS", n=10, start=11)
        f, window, long_ = M.team_sh_read("points", games, teams, "TOR")
    finally:
        _switch(old)
    w = [M._w(i, M.RATE_HALF_LIFE) for i in range(20)]
    goals = [5.0] * 10 + [2.0] * 10
    want = sum(wi * g for wi, g in zip(w, goals)) / sum(wi * 30.0 for wi in w)
    assert abs(window - want) < 1e-12 and long_ == 0.11
    assert abs(f - (1.0 - 0.30 * (want / 0.11 - 1.0))) < 1e-12


def test_the_projection_moves_by_the_factor_and_says_it():
    lg = M.league_rates({"A": {"position": "C", "games": _his_games(n=60)},
                         "G": {"position": "G", "games": [{"date": "2025-01-01", "toi": 60.0, "saves": 25.0,
                                                           "shots_against": 27.0}]}})
    p = {"position": "C", "team": "BOS", "games": _his_games()}
    old = _switch(None)
    try:
        hot = M.skater_projection(p, "points", lg, _teams(goals=4.0), "")
        plain = M.skater_projection(p, "points", lg, {}, "")
        shots = M.skater_projection(p, "sog", lg, _teams(goals=4.0), "")
        shots_plain = M.skater_projection(p, "sog", lg, {}, "")
    finally:
        _switch(old)
    assert abs(hot["mean"] / plain["mean"] - hot["team_sh_factor"]) < 1e-3
    assert hot["team_sh_factor"] < 1.0 and hot["team_sh_window"] == round(4.0 / 30.0, 4) and hot["team_sh_long"] == 0.1
    assert plain["team_sh_factor"] == 1.0 and plain["team_sh_window"] is None
    assert shots["mean"] == shots_plain["mean"] and shots["team_sh_factor"] == 1.0


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
