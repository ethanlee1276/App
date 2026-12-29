"""College assists and rebounds read tonight's spread against the club's usual night (engine/nba/clubmargin).

A club that beat November's visitors by twenty is a small favourite in January, and the same minutes hold fewer
assists and rebounds. Measured on 133,010 college games over three seasons, judged on a season it was not fitted on:
assists 0.33% to 0.49% closer, rebounds 0.14% to 0.27%, better all four ways. Off until the owner turns it on.

    python3 tests/test_a_college_number_reads_tonights_margin_against_its_clubs_usual.py
"""
import math
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                            # noqa: E402
from engine.nba import clubmargin as M                           # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402
from engine.hoops import CBB, NBA                                # noqa: E402

os.environ.pop(M.ENV, None)


def _conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    n = 0

    def game(day, home, away, hs, as_):
        nonlocal n
        n += 1
        conn.execute("INSERT INTO games (game_id, sport, period, home, away, home_score, away_score) "
                     "VALUES (?,?,?,?,?,?,?)", (f"g{n}", "cbb", day, home, away, hs, as_))
    for i in range(12):                                          # DUKE wins every game by 20, UNC by 8
        game(f"2026-11-{5 + i:02d}", "DUKE", f"X{i}", 90, 70)
        game(f"2026-11-{5 + i:02d}", f"Y{i}", "UNC", 72, 80)
    game("2026-03-01", "DUKE", "UNC", 60, 100)                   # last season's: never read
    game("2026-12-30", "DUKE", "UNC", 60, 100)                   # tonight's own and later: never read
    return conn


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "ast", "line": 5.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 20, "values": [6.0] * 20, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day", "game_total": 0, "total_norm": 145.0}
    p.update(kw)
    return p


def _switched(value, fn):
    old = os.environ.get(M.ENV)
    os.environ[M.ENV] = value
    try:
        return fn()
    finally:
        os.environ.pop(M.ENV, None)
        if old is not None:
            os.environ[M.ENV] = old


def test_the_clubs_usual_is_this_seasons_games_before_tonight():
    got = M.club_margins(_conn(), "cbb", "2026-12-30")
    assert got["DUKE"] == (20.0, 12) and got["UNC"] == (8.0, 12), got
    assert got["X0"] == (-20.0, 1)
    league = (M.shrunk(20, 12) + M.shrunk(8, 12)) / 2
    assert abs(got[None][0] - league) < 1e-9 and got[None][1] == 2, "clubs with one game are not the league"
    assert M.season_start("2027-02-10") == "2026-11-01" and M.season_start("2026-11-03") == "2026-11-01"


def test_a_harder_night_takes_assists_and_rebounds_down_and_an_easier_one_up():
    margins = {"DUKE": (20.0, 12), None: (2.0, 300)}
    gap = M.against_usual("DUKE", -3.0, True, margins)
    assert abs(gap - (3 - 20 * 12 / 18 + 2)) < 1e-9, gap
    assert M.against_usual("DUKE", 3.0, False, margins) < gap, "an underdog's night is harder still"
    assert M.against_usual("DUKE", None, False, margins) is None and M.against_usual("ELON", -3, True, margins) is None

    def run():
        a, note = M.factor("cbb", "ast", -10.0)
        assert abs(a - math.exp(-.059)) < 1e-3 and "10 points harder" in note and "-6%" in note, (a, note)
        assert abs(M.factor("cbb", "reb", 10.0)[0] - math.exp(.035)) < 1e-3
        assert M.factor("cbb", "ast", -90.0)[0] == 0.8 and M.factor("cbb", "ast", 90.0)[0] == 1.2
        assert M.factor("cbb", "pts", -10.0) == (1.0, "") and M.factor("cbb", "fg3m", -10.0) == (1.0, "")
        assert M.factor("nba", "ast", -10.0) == (1.0, ""), "measured on college alone"
        combo, _ = M.factor("cbb", "pra", -10.0, {"pts": 12.0, "reb": 5.0, "ast": 3.0})
        want = (12 + 5 * math.exp(-.035) + 3 * math.exp(-.059)) / 20
        assert abs(combo - want) < 1e-3, combo
        assert M.factor("cbb", "pra", -10.0, None) == (1.0, ""), "a combo with no mix is left alone"
    _switched("on", run)


def test_it_is_off_until_it_is_turned_on():
    assert not M.on() and M.factor("cbb", "ast", -10.0) == (1.0, "")
    assert _switched("off", M.on) is False and _switched("on", M.on) is True


def test_the_projection_carries_it_and_says_it():
    plain = project(_prop(), CBB)
    m = project(_prop(margin_mult=0.94, margin_note="ten points harder"), CBB)
    assert abs(m["projection"] / plain["projection"] - 0.94) < 0.005, (m["projection"], plain["projection"])
    assert "ten points harder" in m["context"] and any(s["key"] == "margin" for s in m["chain"]["steps"]), m["chain"]
    assert not any(s["key"] == "margin" for s in plain["chain"]["steps"]), "nothing said where nothing moved"
    assert project(_prop(margin_mult=1.0, margin_note=""), NBA)["projection"] == project(_prop(), NBA)["projection"]


def test_the_build_hands_it_over_only_with_the_switch_on():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"margin_mult": _gm' in src
    assert "if args.league in _cm.LEAGUES and _cm.on():" in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
