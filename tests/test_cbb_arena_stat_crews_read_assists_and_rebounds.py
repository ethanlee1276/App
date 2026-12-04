"""College assists and rebounds read the arena's stat crew (step AKX, 1 December 2026).

Each college arena is read twice: its own side's assists (rebounds) at home over that club's road level, and its
visitors' over theirs, each against the league's mean of that read and shrunk by n / (n + k) (assists 82, rebounds
164). A player's number moves by tonight's read over the reads of his twenty games, weighed by his minutes; PRA moves
through its parts by his mix. Measured on five college seasons, each held out, with home court and the matchup read on
both sides: closer in every season on every check. Points joined (step AKY, k 164) on their own market; PRA's points
part, the NBA and threes read as before; CBB_ARENA=off undoes it.

    python3 tests/test_cbb_arena_stat_crews_read_assists_and_rebounds.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine.nba import arena as A                                  # noqa: E402
from engine.nba.pipeline import project                           # noqa: E402


def _switch(value):
    old = os.environ.get(A.ARENA_ENV)
    if value is None:
        os.environ.pop(A.ARENA_ENV, None)
    else:
        os.environ[A.ARENA_ENV] = value
    return old


def _weighed(n):
    return sum(0.5 ** (i / A.HALF_LIFE) for i in range(n))


def test_a_club_games_assists_and_rebounds_sum_its_players():
    conn = db.connect(":memory:")
    rows = []
    for player, team, opp, home, ast, reb in (("A One", "DUKE", "UNC", 1, 4, 6), ("B Two", "DUKE", "UNC", 1, 3, 2),
                                              ("C Three", "UNC", "DUKE", 0, 5, 9)):
        for market, value in (("ast", ast), ("reb", reb), ("pts", 20)):
            rows.append({"sport": "cbb", "season": 2025, "period": "2025-12-01", "game_id": "g1", "player": player,
                         "team": team, "opponent": opp, "position": "G", "home": home, "market": market,
                         "value": value})
    db.upsert_player_logs(conn, rows)
    got = A.team_games(conn, "cbb")
    assert got[("2025-12-01", "DUKE")] == {"home": 1, "opp": "UNC", "ast": 7.0, "reb": 8.0, "pts": 40.0}
    assert got[("2025-12-01", "UNC")] == {"home": 0, "opp": "DUKE", "ast": 5.0, "reb": 9.0, "pts": 20.0}
    assert A.arena_seasons([2026, 2025]) == [2022, 2023, 2024, 2025, 2026] and A.arena_seasons([]) == []


def _league(own_home_ast=15.0, visitors_at_bbb=10.0, n=12):
    """Three clubs whose numbers are 10 everywhere, but for AAA's crew crediting its own players ``own_home_ast``
    assists and BBB's crediting visitors ``visitors_at_bbb``; each club first visits EEE ten times (its road level)."""
    games, day = {}, [0]

    def play(home, away, h_ast=10.0, a_ast=10.0):
        day[0] += 1
        d = f"2025-{1 + day[0] // 28:02d}-{1 + day[0] % 28:02d}"
        games[(d, home)] = {"home": 1, "opp": away, "ast": h_ast, "reb": 10.0}
        games[(d, away)] = {"home": 0, "opp": home, "ast": a_ast, "reb": 10.0}
    for _ in range(10):
        for club in ("AAA", "BBB", "CCC"):
            play("EEE", club)
    for _ in range(n):
        play("AAA", "CCC", h_ast=own_home_ast)
        play("BBB", "AAA", a_ast=visitors_at_bbb)
        play("CCC", "BBB")
    return games


def test_an_arenas_own_side_read_is_home_over_road_against_the_league_shrunk():
    rd = A.reads(_league(own_home_ast=15.0))
    own = rd["own"]
    assert "EEE" not in own, "a club with no road games has no level to read its home side against"
    mean = (1.5 + 1.0 + 1.0) / 3.0
    n = _weighed(12)
    assert abs(own["AAA"]["ast"] - (1.0 + (1.5 / mean - 1.0) * n / (n + A.ARENA_K["ast"]))) < 1e-12
    assert abs(own["BBB"]["ast"] - (1.0 + (1.0 / mean - 1.0) * n / (n + A.ARENA_K["ast"]))) < 1e-12
    assert own["AAA"]["reb"] == 1.0 and rd["visitors"]["AAA"]["ast"] == 1.0, "nothing else moved"


def test_a_crew_generous_to_visitors_reads_above_the_league():
    rd = A.reads(_league(own_home_ast=10.0, visitors_at_bbb=13.0))
    vis = rd["visitors"]
    assert vis["BBB"]["ast"] > 1.0 > vis["CCC"]["ast"] and vis["AAA"]["ast"] < 1.0


def _hist(n=20, club="AAA", road_at="BBB"):
    """His games newest first, home and road in turn, the road games at ``road_at``."""
    days = [f"2025-02-{28 - i:02d}" for i in range(n)]
    return {"team": club, "dates": days, "homes": [1 if i % 2 == 0 else 0 for i in range(n)],
            "opps": [road_at] * n, "minutes": [30.0] * n, "club": {d: club for d in days}}


RD = {"own": {"AAA": {"ast": 1.10, "reb": 1.00}}, "visitors": {"BBB": {"ast": 0.95, "reb": 1.02}}}


def test_tonight_against_the_crews_of_his_games():
    old = _switch(None)
    try:
        home = A.arena_factor("cbb", "ast", RD, "AAA", 1, _hist())
        road = A.arena_factor("cbb", "ast", RD, "BBB", 0, _hist())
        other = A.arena_factor("cbb", "ast", RD, "ZZZ", 0, _hist())
    finally:
        _switch(old)
    window = (1.10 + 0.95) / 2
    assert home[0] == round(1.10 / window, 4) and home[0] > 1.0 and "assists" in home[1]
    assert road[0] == round(0.95 / window, 4) and road[0] < 1.0
    assert other[0] == round(1.0 / window, 4), "an arena with no read is the league's"


def test_pra_moves_through_its_parts_by_his_mix():
    mix = {"pts": 10.0, "reb": 5.0, "ast": 5.0}
    old = _switch(None)
    try:
        m, _note = A.arena_factor("cbb", "pra", RD, "AAA", 1, _hist(), mix=mix)
        none = A.arena_factor("cbb", "pra", RD, "AAA", 1, _hist(), mix=None)
    finally:
        _switch(old)
    r_ast = 1.10 / ((1.10 + 0.95) / 2)
    r_reb = 1.00 / ((1.00 + 1.02) / 2)
    assert m == round((10.0 + 5.0 * r_reb + 5.0 * r_ast) / 20.0, 4)
    assert none == (1.0, None)


RDP = {"own": {"AAA": {"ast": 1.10, "reb": 1.00, "pts": 1.04}},
       "visitors": {"BBB": {"ast": 0.95, "reb": 1.02, "pts": 0.98}}}


def test_points_read_the_arena_on_their_own_market_not_through_pra():
    # Step AKY: points read the arena (k 164); through PRA they lost 2022's book-like line, so PRA moves by its
    # assists and rebounds only, exactly as before.
    assert A.ARENA_K["pts"] == 164.0 and A.COMBO_READS == ("ast", "reb") and "pts" in A.STATS
    mix = {"pts": 10.0, "reb": 5.0, "ast": 5.0}
    old = _switch(None)
    try:
        home = A.arena_factor("cbb", "pts", RDP, "AAA", 1, _hist())
        road = A.arena_factor("cbb", "pts", RDP, "BBB", 0, _hist())
        pra_with = A.arena_factor("cbb", "pra", RDP, "AAA", 1, _hist(), mix=mix)
        pra_without = A.arena_factor("cbb", "pra", RD, "AAA", 1, _hist(), mix=mix)
    finally:
        _switch(old)
    window = (1.04 + 0.98) / 2
    assert home[0] == round(1.04 / window, 4) and "points" in home[1] and "his own arena" in home[1]
    assert "crew" not in home[1], "a point is no crew's call"
    assert road[0] == round(0.98 / window, 4) and road[0] < 1.0 and "this arena" in road[1]
    assert pra_with == pra_without, "PRA's points part reads 1"
    assert "points" not in (pra_with[1] or "")


def test_points_sum_into_the_arena_reads():
    games = _league()
    for g in games.values():
        g["pts"] = 70.0
    for (d, club), g in list(games.items()):
        if club == "AAA" and g["home"] == 1:
            g["pts"] = 77.0
    rd = A.reads(games)
    n = _weighed(12)
    mean = (1.1 + 1.0 + 1.0) / 3.0
    assert abs(rd["own"]["AAA"]["pts"] - (1.0 + (1.1 / mean - 1.0) * n / (n + A.ARENA_K["pts"]))) < 1e-12


def test_what_reads_nothing():
    old = _switch(None)
    try:
        assert A.arena_factor("nba", "ast", RD, "AAA", 1, _hist()) == (1.0, None), "the NBA's crews did not hold"
        for market in ("fg3m", "stl", "pts_reb"):
            assert A.arena_factor("cbb", market, RDP, "AAA", 1, _hist(), mix={"pts": 1.0, "reb": 1.0}) == (1.0, None), \
                market
        assert A.arena_factor("cbb", "ast", RD, None, 1, _hist()) == (1.0, None), "a neutral site has no home crew"
        assert A.arena_factor("cbb", "ast", {}, "AAA", 1, _hist()) == (1.0, None)
        assert A.arena_factor("cbb", "ast", RD, "AAA", None, _hist()) == (1.0, None)
        _switch("off")
        assert not A.arena_on()
        assert A.arena_factor("cbb", "ast", RD, "AAA", 1, _hist()) == (1.0, None)
    finally:
        _switch(old)


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "ast", "line": 4.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 8, "values": [5.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_chain_says_it():
    flat = project(_prop())
    crew = project(_prop(arena_mult=1.06, arena_note="Arena: this arena's crew"))
    assert abs(crew["projection"] / flat["projection"] - 1.06) < 0.01
    keys = [st.get("key") for st in (crew["chain"].get("steps") or [])]
    assert "arena" in keys and "arena" not in [st.get("key") for st in (flat["chain"].get("steps") or [])]
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"arena_mult": _am, "arena_note": _an or "",' in build
    assert "None if _g is None or _g.get(\"neutral\") else _g[\"home\"]" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
