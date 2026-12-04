"""A goalie's saves read the rink's shot count (step AKZ, 1 December 2026).

A shot on goal is the home rink's scorer's call, and a goalie's saves are the shots he faces less the goals. Each
rink's shots on goal a game at home (both sides) over its team's on the road, against the league's mean of that ratio,
newest first at half-life 41 games a side, shrunk by n / (n + 492); the shots he faces move by tonight's rink over the
rinks behind his team's and the opponent's shot profiles, each weighed as team_profiles weighs its games. On five NHL
seasons of box scores, every start walked through the live saves number, each season held out: every season closer at
both lines, every start and the established starters, and the squared error. NHL_RINK_SAVES=off prices exactly as
before.

    python3 tests/test_nhl_goalie_saves_read_the_rinks_shot_count.py
"""
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine.nhl import model as M                                  # noqa: E402


def _switch(value):
    old = os.environ.get(M.RINK_SOG_ENV)
    if value is None:
        os.environ.pop(M.RINK_SOG_ENV, None)
    else:
        os.environ[M.RINK_SOG_ENV] = value
    return old


def test_a_games_shots_sum_both_sides_and_the_blocks_read_is_unchanged():
    conn = db.connect(":memory:")
    rows = []
    for player, team, opp, home, sog, blocks in (("A One", "BOS", "TOR", 1, 4, 2), ("B Two", "BOS", "TOR", 1, 5, 1),
                                                 ("C Three", "TOR", "BOS", 0, 7, 3)):
        for market, value in (("sog", sog), ("blocks", blocks)):
            rows.append({"sport": "nhl", "season": 2025, "period": "2025-01-05", "game_id": "g1", "player": player,
                         "team": team, "opponent": opp, "position": "C", "home": home, "market": market,
                         "value": value})
    db.upsert_player_logs(conn, rows)
    assert M.rink_totals(conn, "sog") == {("BOS", "2025-01-05"): ("TOR", 16.0)}
    assert M.rink_blocks(conn) == {("BOS", "2025-01-05"): ("TOR", 6.0)}


def _rink_league():
    """Three rinks; each team plays its road games at EEE's rink and 12 home games against ZZZ (no rink of its own);
    AAA's scorer counts 10% more."""
    games, d = {}, [0]

    def play(home, away, total):
        d[0] += 1
        games[(home, f"2025-{1 + d[0] // 28:02d}-{1 + d[0] % 28:02d}")] = (away, total)
    for _ in range(12):
        for club in ("AAA", "BBB", "CCC"):
            play("EEE", club, 60.0)
        play("AAA", "ZZZ", 66.0)
        play("BBB", "ZZZ", 60.0)
        play("CCC", "ZZZ", 60.0)
    return games


def test_the_shot_count_reads_at_its_own_half_life_and_shrink():
    f = M.rink_factors(_rink_league(), half_life=M.RINK_SOG_HALF_LIFE, k=M.RINK_SOG_K)
    n = sum(0.5 ** (i / M.RINK_SOG_HALF_LIFE) for i in range(12))
    ratios = {"AAA": 66.0 / 60.0, "BBB": 1.0, "CCC": 1.0}
    mean = sum(ratios.values()) / 3
    for rink, r in ratios.items():
        assert abs(f[rink] - (1.0 + (r / mean - 1.0) * n / (n + M.RINK_SOG_K))) < 1e-12, rink
    blocks = M.rink_factors(_rink_league())
    nb = sum(0.5 ** (i / M.RINK_HALF_LIFE) for i in range(12))
    assert abs(blocks["AAA"] - (1.0 + (1.1 / mean - 1.0) * nb / (nb + M.RINK_K))) < 1e-12, "the blocks keep theirs"
    assert M.RINK_SOG_HALF_LIFE == 41.0 and M.RINK_SOG_K == 492.0


def test_the_rinks_behind_a_profile_are_weighed_as_team_profiles_weighs_its_games():
    f = {"AAA": 1.02, "BBB": 0.99}
    rows = [(2024, f"2024-12-{10 + i:02d}", "AAA" if i % 2 == 0 else "BBB", "BBB" if i % 2 == 0 else "AAA")
            for i in range(10)]
    rows += [(2025, f"2025-11-{10 + i:02d}", "BBB", "AAA") for i in range(4)]
    factors, behind = M.sog_rink_reads({}, rows)
    assert factors == {} and all(abs(v - 1.0) < 1e-12 for v in behind.values()), "no rink read: every rink reads 1"

    def avg(rinks):
        w = [0.5 ** (i / M.TEAM_HALF_LIFE) for i in range(len(rinks))]
        return sum(wi * f.get(r, 1.0) for wi, r in zip(w, rinks)) / sum(w)
    orig = M.rink_factors
    try:
        M.rink_factors = lambda games, half_life=None, k=None: dict(f)
        _f, behind = M.sog_rink_reads({}, rows)
    finally:
        M.rink_factors = orig
    cur = ["BBB"] * 4                                               # AAA's four games this season, all at BBB
    prior = ["BBB" if i % 2 else "AAA" for i in range(9, -1, -1)]   # last season's, newest first
    w = M.season_weight(4)
    assert abs(behind["AAA"] - (w * avg(cur) + (1 - w) * avg(prior))) < 1e-12


def test_tonight_over_the_rinks_behind_both_profiles():
    teams = {"BOS": {"rink_sog": 1.02, "rink_sog_behind": 1.01}, "TOR": {"rink_sog": 0.98, "rink_sog_behind": 0.99}}
    old = _switch(None)
    try:
        assert M.rink_sog_mult(teams, "BOS", "TOR", 1) == round(1.02 / (1.01 * 0.99), 4)
        assert M.rink_sog_mult(teams, "BOS", "TOR", 0) == round(0.98 / (1.01 * 0.99), 4)
        assert M.rink_sog_mult(teams, "BOS", "TOR", None) == 1.0, "a venue unknown reads nothing"
        assert M.rink_sog_mult({"BOS": {}, "TOR": {}}, "BOS", "TOR", 1) == 1.0
        assert M.rink_sog_mult({"BOS": {"rink_sog": 2.0}}, "BOS", "TOR", 1) == M.RINK_SOG_CLAMP[1]
        _switch("off")
        assert not M.rink_sog_on() and M.rink_sog_mult(teams, "BOS", "TOR", 1) == 1.0
    finally:
        _switch(old)


def _goalie():
    return {"games": [{"saves": 27.0, "shots_against": 30.0} for _ in range(20)]}


def test_the_saves_number_moves_by_it_and_its_spread_with_the_shots():
    teams = {"BOS": {"sog_against": 30.0, "sog_for": 31.0, "n": 40, "rink_sog": 1.03, "rink_sog_behind": 1.0},
             "TOR": {"sog_against": 31.0, "sog_for": 30.0, "n": 40, "rink_sog": 1.0, "rink_sog_behind": 1.0}}
    old = _switch(None)
    try:
        on = M.goalie_projection(_goalie(), {"sv": 0.9}, teams, "BOS", "TOR", home=1)
        _switch("off")
        off = M.goalie_projection(_goalie(), {"sv": 0.9}, teams, "BOS", "TOR", home=1)
    finally:
        _switch(old)
    assert on["rink_sog_factor"] == 1.03 and off["rink_sog_factor"] == 1.0
    assert abs(on["mean"] / off["mean"] - 1.03) < 1e-3
    assert abs(on["sd"] / off["sd"] - math.sqrt(1.03)) < 1e-3
    assert on["sv"] == off["sv"], "his save rate is read as before"


def test_profile_games_and_the_build():
    conn = db.connect(":memory:")
    conn.execute("INSERT INTO games (sport, game_id, period, season, home, away, home_score, away_score, extra) "
                 "VALUES ('nhl', 'x1', '2025-01-05', 2025, 'BOS', 'TOR', 3, 2, ?)", (json.dumps({"home_sog": 30}),))
    conn.execute("INSERT INTO games (sport, game_id, period, season, home, away, home_score, away_score, extra) "
                 "VALUES ('nhl', 'x2', '2025-01-06', 2025, 'MTL', 'NYR', NULL, NULL, '{}')")
    conn.execute("INSERT INTO games (sport, game_id, period, season, home, away, home_score, away_score, extra) "
                 "VALUES ('nhl', 'x3', '2023-01-06', 2023, 'MTL', 'NYR', 1, 0, '{}')")
    assert M.profile_games(conn, seasons=[2025]) == [(2025, "2025-01-05", "BOS", "TOR")], "finals of those seasons"
    build = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert 'M.rink_totals(conn, "sog", seasons=M.rink_seasons(seasons))' in build
    assert "M.profile_games(conn, seasons=seasons)" in build
    assert build.index("M.attach_sog_rinks(teams") < build.index("league = M.league_rates(players)")
    assert 'proj.get("rink_sog_factor")' in build and "rinks count shots differently; measured" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
