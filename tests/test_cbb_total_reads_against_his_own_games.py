"""College points, assists and their three-stat combo read tonight's total against his own games (step ALB).

The total step reads tonight's total against the league's average, but a player's numbers already played at his
club's pace: a fast club's man took the lift every night. On five college seasons, each held out with every live
read on both sides, points read closer in every season against the minutes-weighted totals of the games his rate
reads (at 0.25 to 0.5 of the excess; 0.375 here), assists too (0.375 to 0.75; 0.5 here) and points + rebounds +
assists (0.25 to 0.625; 0.375). Rebounds, threes, the other combos and the NBA keep the league's step.

    python3 tests/test_cbb_total_reads_against_his_own_games.py
"""
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.hoops import CBB, NBA                                # noqa: E402
from engine.nba import context as C                              # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "pts", "line": 14.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 20, "values": [16.0] * 20, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day", "game_total": 170.0, "total_norm": 145.0,
         "totals": [150.0] * 20}
    p.update(kw)
    return p


def test_his_total_is_minutes_weighted_over_his_twenty():
    assert C.own_total([150, None, 140, 160, 0], [30, 30, 20, 10, 30]) == (150 * 30 + 140 * 20 + 160 * 10) / 60
    assert C.own_total([150, 140], [30, 30]) is None, "fewer than three on file read nothing"
    assert C.own_total([150] * 20 + [300] * 5, [30] * 25) == 150.0, "only his twenty"
    assert C.own_total([150, 140, 130], [30, 0, 20]) is None, "a game he did not play does not count"


def test_college_points_and_assists_read_against_his_own_games():
    m, note = C.env_own_factor(170.0, [150.0] * 20, [32.0] * 20, "cbb", "pts")
    assert m == round(1 + (170 / 150 - 1) * 0.375, 4)
    assert note.startswith("Total of 170 against 150 in the games his numbers come from — a faster game")
    assert "(+5% on the projection; measured)" in note
    a, _ = C.env_own_factor(130.0, [150.0] * 20, [32.0] * 20, "cbb", "ast")
    assert a == round(1 - (20 / 150) * 0.5, 4)
    pra, _ = C.env_own_factor(170.0, [150.0] * 20, [32.0] * 20, "cbb", "pra")
    assert pra == m, "points + rebounds + assists at its points' strength"
    out = project(_prop(), CBB)
    assert out["projection"] == round(16.0 * round(1 + (170 / 150 - 1) * 0.375, 4), 2)
    assert any(n.startswith("Total of 170 against 150") for n in out.get("context", []))


def test_rebounds_threes_and_the_nba_keep_the_league_step():
    for league, stat in (("cbb", "reb"), ("cbb", "fg3m"), ("cbb", "pts_reb"), ("nba", "pts"), ("wnba", "ast")):
        assert C.env_own_factor(170.0, [150.0] * 20, [32.0] * 20, league, stat) is None
    league_step, _ = C.env_factor(170.0, "cbb", 145.0)
    assert project(_prop(market="reb"), CBB)["projection"] == round(16.0 * league_step, 2)
    assert project(_prop(), NBA)["projection"] == round(16.0 * C.env_factor(170.0, "nba", 145.0)[0], 2)


def test_the_cap_and_what_reads_nothing():
    assert C.env_own_factor(250.0, [150.0] * 20, [32.0] * 20, "cbb", "ast")[0] == 1.10
    assert C.env_own_factor(60.0, [150.0] * 20, [32.0] * 20, "cbb", "ast")[0] == 0.90
    assert C.env_own_factor(170.0, None, [32.0] * 20, "cbb", "pts") == (1.0, None), "no totals on file"
    assert C.env_own_factor(None, [150.0] * 20, [32.0] * 20, "cbb", "pts") == (1.0, None), "no total posted"
    small = C.env_own_factor(151.0, [150.0] * 20, [32.0] * 20, "cbb", "pts")
    assert small[1] is None and small[0] == round(1 + (151 / 150 - 1) * 0.375, 4), "a sliver moves, unsaid"


def test_the_switch_puts_the_league_step_back():
    old = os.environ.get(C.ENV_OWN_ENV)
    try:
        os.environ[C.ENV_OWN_ENV] = "off"
        assert not C.env_own_on()
        assert C.env_own_factor(170.0, [150.0] * 20, [32.0] * 20, "cbb", "pts") is None
        assert project(_prop(), CBB)["projection"] == round(16.0 * C.env_factor(170.0, "cbb", 145.0)[0], 2)
    finally:
        if old is None:
            os.environ.pop(C.ENV_OWN_ENV, None)
        else:
            os.environ[C.ENV_OWN_ENV] = old


def test_the_build_reads_each_games_total_beside_its_margin():
    import nba_build
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, period TEXT, home TEXT, away TEXT, home_score REAL, "
                 "away_score REAL)")
    conn.executemany("INSERT INTO games VALUES (?,?,?,?,?,?)", [
        ("cbb", "2026-11-20", "DUKE", "UNC", 80, 70), ("cbb", "2026-11-24", "KU", "DUKE", 66, 71),
        ("cbb", "2026-11-28", "DUKE", "UK", None, None)])
    hist = {"A": {"dates": ["2026-11-28", "2026-11-24", "2026-11-20"], "opps": ["UK", "KU", "UNC"]}}
    nba_build.history_context(conn, "cbb", hist)
    assert hist["A"]["totals"] == [None, 137.0, 150.0]
    assert hist["A"]["margins"] == [None, 5.0, 10.0]
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"margins": h.get("margins"), "rests": h.get("rests"), "totals": h.get("totals"),' in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
