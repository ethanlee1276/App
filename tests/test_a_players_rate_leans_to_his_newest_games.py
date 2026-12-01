"""A player's rate a minute leans to his newest games (step AKD, 30 November 2026).

His twenty games were summed flat. On five seasons of box scores, each held out, against the board's own rebuilt and
blended rates, weighting them ``0.5 ** (i / half_life)`` was closer in every season: the NBA's points, threes,
rebounds and assists at a half-life of 10 games, its steals and blocks at 20; college's points, rebounds and assists
at 10. Turnovers, college threes and the WNBA read flat. Every reader of the twenty takes the same weights.

    python3 tests/test_a_players_rate_leans_to_his_newest_games.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import recency as R, rates as RT, shooting as SH      # noqa: E402
from engine.nba.pipeline import _rate_per_min, project                # noqa: E402


def _switch(value):
    old = os.environ.get(R.ENV)
    if value is None:
        os.environ.pop(R.ENV, None)
    else:
        os.environ[R.ENV] = value
    return old


def test_each_league_and_stat_reads_its_measured_half_life():
    # Judged at the main line, each league and stat on its own (step AKL): the NBA's points, rebounds and assists and
    # college's rebounds and assists read their twenty flat again.
    assert [R.half_life("nba", s) for s in ("pts", "fg3m", "reb", "ast", "stl", "blk", "tov")] == \
        [None, 10.0, None, None, None, 20.0, None]
    assert [R.half_life("cbb", s) for s in ("pts", "reb", "ast", "fg3m", "stl", "tov")] == \
        [10.0, None, None, None, None, None], "college threes were worse in 2022; rebounds and assists at the line (AKL)"
    for combo in ("pra", "pts_reb", "pts_ast", "reb_ast"):
        assert R.half_life("nba", combo) is None and R.half_life("cbb", combo) is None, combo
    assert R.half_life("wnba", "pts") is None, "the WNBA was worse in 2022"
    assert R.half_life(None, "pts") is None and R.half_life("nba", None) is None


def test_the_weights_count_only_the_games_he_played():
    w = R.weights([30.0, 0.0, 20.0, None, "x", 10.0], 10.0)
    assert w[0] == 1.0 and w[1] == 0.0 and w[3] == 0.0 and w[4] == 0.0
    assert abs(w[2] - 0.5 ** 0.1) < 1e-12 and abs(w[5] - 0.5 ** 0.2) < 1e-12
    assert R.weights([30.0, 0.0, 20.0], None) == [1.0, 0.0, 1.0]


def test_the_rate_leans_to_last_night():
    mins, vals = [30.0] * 4, [30.0, 20.0, 20.0, 10.0]            # newest first: a man warming up
    flat = _rate_per_min(mins, vals)
    lean = _rate_per_min(mins, vals, 10.0)
    ws = [0.5 ** (i / 10.0) for i in range(4)]
    assert abs(flat - 80.0 / 120.0) < 1e-12
    assert abs(lean - sum(w * v for w, v in zip(ws, vals)) / sum(w * 30.0 for w in ws)) < 1e-12 and lean > flat
    assert _rate_per_min([30.0, 30.0], [1.0, 2.0], 10.0) is None, "three games before a rate, as before"


def _prop(league_vals, **kw):
    p = {"player": "A Wing", "team": "BOS", "opponent": "NYK", "market": "pts", "line": 20.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 10, "values": league_vals, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_reads_it_and_the_switch_turns_it_off():
    from engine.hoops import CBB, NBA, WNBA
    vals = [30.0, 28.0, 26.0, 24.0, 22.0, 20.0, 18.0, 16.0, 14.0, 12.0]
    old = _switch(None)
    try:
        lean = project(_prop(vals), CBB)["chain"]["base"]["rate_per_min"]
        nba = project(_prop(vals), NBA)["chain"]["base"]["rate_per_min"]
        w = project(_prop(vals), WNBA)["chain"]["base"]["rate_per_min"]
        os.environ[R.ENV] = "off"
        flat = project(_prop(vals), CBB)["chain"]["base"]["rate_per_min"]
    finally:
        _switch(old)
    assert flat == round(sum(vals) / 320.0, 4) and lean > flat, "college's points lean"
    assert nba == flat, "the NBA's points read their twenty flat (AKL)"
    assert w == flat, "the WNBA reads its twenty flat"


def _game(pts, mins=30.0, fga=15.0, fg3a=5.0, fta=4.0, reb=6.0, tov=2.0):
    return {"min": mins, "pts": pts, "fgm": 6.0, "fga": fga, "fg3m": 2.0, "fg3a": fg3a, "ftm": 3.0, "fta": fta,
            "reb": reb, "ast": 4.0, "stl": 1.0, "blk": 1.0, "tov": tov}


def test_the_shooting_read_weighs_the_same_twenty():
    recent = [_game(30.0, fga=20.0), _game(20.0), _game(10.0, fga=10.0)]
    old = _switch(None)
    try:
        nba = SH.bundle(recent, recent, None, "cbb", market="pts")          # college's points lean
        cbb3 = SH.bundle(recent, recent, None, "cbb", market="fg3m")
        nba_pts = SH.bundle(recent, recent, None, "nba", market="pts")      # the NBA's read flat (AKL)
        os.environ[R.ENV] = "off"
        flat = SH.bundle(recent, recent, None, "cbb", market="pts")
    finally:
        _switch(old)
    ws = R.weights([g["min"] for g in recent], 10.0)
    assert abs(nba["recent"]["pts"] / nba["recent"]["min"]
               - _rate_per_min([g["min"] for g in recent], [g["pts"] for g in recent], 10.0)) < 1e-12, \
        "the raw rate the multiplier divides by is the projection's own rate"
    assert abs(nba["recent"]["fga"] - sum(w * g["fga"] for w, g in zip(ws, recent))) < 1e-12
    assert flat["recent"] == SH.sums(recent) and cbb3["recent"] == SH.sums(recent)
    assert nba_pts["recent"] == SH.sums(recent)
    assert nba["long"] == SH.sums(recent), "the long-run percentages read flat"


def test_the_rates_read_weighs_the_twenty_and_keeps_their_minutes():
    recent = [_game(20.0, reb=10.0, tov=4.0), _game(20.0, reb=6.0), _game(20.0, reb=2.0, tov=0.0)]
    for g, blk in zip(recent, (3.0, 1.0, 0.0)):
        g["blk"] = blk
    dates = ["2026-11-29", "2026-11-27", "2026-11-25"]
    old = _switch(None)
    try:
        read = RT.bundle(recent, dates, [], True, "nba")
    finally:
        _switch(old)
    flat = RT.sums(recent)
    ws = R.weights([g["min"] for g in recent], 20.0)
    v, m = read["recent"]["blk"]
    assert m == flat["blk"][1] == 90.0, "the twenty's minutes keep their weight beside the older games"
    assert abs(v / m - sum(w * g["blk"] for w, g in zip(ws, recent)) / sum(w * 30.0 for w in ws)) < 1e-12
    assert read["recent"]["tov"] == flat["tov"] and read["recent"]["stl"] == flat["stl"], "turnovers and steals flat"
    assert read["recent"]["reb"] == flat["reb"], "the NBA's rebounds read flat again (AKL)"
    assert RT.bundle(recent, dates, [], True, "wnba")["recent"] == flat


def test_the_build_and_the_replay_hand_the_market_over():
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_shoot_lg, args.league, market=prop.market)" in build
    replay = (ROOT / "engine" / "hoopsreplay.py").read_text(encoding="utf-8")
    assert "return SH.bundle(recent, longrun, None, sport, market=market)" in replay
    pipe = (ROOT / "engine" / "nba" / "pipeline.py").read_text(encoding="utf-8")
    assert "rate = _rate_per_min(minutes, rate_values, _recency.half_life(tune.key, stat))" in pipe


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
