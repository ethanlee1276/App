"""The NFL has a second look of its own, from box scores and snap counts (engine/nfl/secondlook, 29 December 2026).

What these hold:

  * off, it is as if it were not there: nothing is made and nothing is refused;
  * its numbers follow the work: a man who gets the ball more has more yards ahead of him, a man whose teammate is out
    more again, and a defence that allows more gives more;
  * a bet's votes are read at its own price, and one no number backs is refused, through engine/secondlooks as well;
  * it says nothing about a man it does not know, a market it does not read, or a bet with no price;
  * a board it could not be made for refuses nothing and says why.

    python3 tests/test_the_nfl_can_read_its_bets_from_the_box_scores_alone.py
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import secondlooks as ALL                            # noqa: E402
from engine.nfl import secondlook as L                           # noqa: E402

GAMES = [{"home": "KC", "away": "BUF"}]


def _switch(value):
    os.environ.pop(L.ENV, None) if value is None else os.environ.__setitem__(L.ENV, value)


def _db(weeks=8, gone_last=None):
    """Two seasons of one made-up division: KC's lead back carries 18 times and his second 6."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport, season, period, player, team, opponent, home, position, market, value)")
    def man(season, week, who, team, opp, pos, **stats):
        for k, v in stats.items():
            conn.execute("INSERT INTO player_game_logs VALUES ('nfl',?,?,?,?,?,1,?,?,?)",
                         (season, f"{week:03d}", who, team, opp, pos, k, v))
    for season in (2025, 2026):
        for w in range(1, weeks + 1):
            for t, u in (("KC", "BUF"), ("BUF", "KC"), ("NYJ", "MIA"), ("MIA", "NYJ")):
                soft = 1.3 if u == "MIA" else 1.
                man(season, w, f"{t} Passer", t, u, "QB", snap_pct=1., pass_att=34, pass_cmp=22, pass_yds=240 * soft, pass_td=1,
                    pass_int=1, carries=3, rush_yds=12)
                if not (gone_last and season == 2026 and w == weeks and t == "KC"):
                    man(season, w, f"{t} Lead", t, u, "RB", snap_pct=.65, carries=18, rush_yds=80, targets=3, receptions=2, rec_yds=15,
                        rush_td=1 if w % 2 else 0)
                man(season, w, f"{t} Second", t, u, "RB", snap_pct=.3, carries=6, rush_yds=25, targets=2, receptions=1, rec_yds=8)
                man(season, w, f"{t} Wideout", t, u, "WR", snap_pct=.9, targets=9, receptions=6, rec_yds=80 * soft, rec_td=w % 2)
    return conn


def _table(hurt=frozenset(), **kw):
    _switch("on")
    try:
        return L.build(_db(**kw), 2026, 9, GAMES, hurt)
    finally:
        _switch(None)


def _bet(who, market, side, line, odds):
    return {"player": who, "market": market, "side": side, "line": line, "odds": odds}


def test_off_nothing_is_made_and_nothing_is_refused():
    _switch(None)
    assert L.build(_db(), 2026, 9, GAMES, set()) == {"men": {}, "off": True}
    table = _table()
    bad = _bet("KC Lead", "rush_yds", "Over", 150.5, -200)
    assert L.votes(table, bad) == 0 and not L.refuses(table, bad)
    assert ALL.tonight({L.KEY: table}, "nfl") is None, "a look that is off was handed to the parlays"


def test_a_bet_is_read_at_its_own_price():
    table = _table()
    assert not table.get("error"), table
    assert L.votes(table, _bet("KC Lead", "rush_yds", "Over", 45.5, -200)) == 2
    assert L.votes(table, _bet("KC Lead", "rush_yds", "Over", 150.5, -200)) == 0
    assert L.votes(table, _bet("KC Lead", "rush_yds", "Under", 150.5, -200)) == 2
    # The same bet, dearer: at -1000 the over 45.5 needs 91 in 100, and neither number says so.
    assert L.votes(table, _bet("KC Lead", "rush_yds", "Over", 45.5, -1000)) == 0
    assert L.votes(table, _bet("KC Lead", "anytime_td", "Yes", None, 300)) == 2
    for quiet in (_bet("Nobody Here", "rush_yds", "Over", 45.5, -200), _bet("KC Lead", "fg_made", "Over", 1.5, -200),
                  _bet("KC Lead", "rush_yds", "Over", 45.5, None), _bet("KC Wideout", "pass_yds", "Over", 45.5, -110)):
        assert L.votes(table, quiet) is None, quiet


def test_on_the_parlays_door_refuses_what_no_number_backs():
    table = _table()
    _switch("on")
    try:
        got = ALL.tonight({L.KEY: table}, "nfl")
        assert got is not None
        assert ALL.refuses(got, _bet("KC Lead", "rush_yds", "Over", 150.5, -200))
        assert not ALL.refuses(got, _bet("KC Lead", "rush_yds", "Over", 45.5, -200))
        assert not ALL.refuses(got, _bet("Nobody Here", "rush_yds", "Over", 45.5, -200))
    finally:
        _switch(None)


def test_the_work_moves_the_number():
    men = _table()["men"]
    assert men["kc lead"]["rush_att"][0] > 2 * men["kc second"]["rush_att"][0], men["kc lead"]
    # His lead back out: the second one's carries go up, and the man who is out is not read at all.
    out = _table(hurt={"kc lead"})["men"]
    assert "kc lead" not in out
    assert out["kc second"]["rush_att"][0] > men["kc second"]["rush_att"][0] * 1.15, (out["kc second"], men["kc second"])
    # With no report read, a man who missed the last game is taken as out: the same lift.
    assert _table(hurt=None, gone_last=True)["men"]["kc second"]["rush_att"][0] > men["kc second"]["rush_att"][0] * 1.1


def _late(conn, week, who, team, opp, **stats):
    for k, v in dict({"snap_pct": .65, "carries": 18, "rush_yds": 80}, **stats).items():
        conn.execute("INSERT INTO player_game_logs VALUES ('nfl',2026,?,?,?,?,1,'RB',?,?)", (f"{week:03d}", who, team, opp, k, v))


def test_the_weeks_own_games_are_never_in_its_numbers():
    conn, plain = _db(), _table()["men"]["kc lead"]
    _late(conn, 9, "KC Lead", "KC", "BUF", carries=40, rush_yds=300)        # the night itself, already in the store
    _late(conn, 9, "BUF Lead", "BUF", "KC")
    _switch("on")
    try:
        assert L.build(conn, 2026, 9, GAMES, set())["men"]["kc lead"] == plain
        assert L.build(conn, 2026, 10, GAMES, set())["men"]["kc lead"]["rush_yds"][1] > plain["rush_yds"][1] * 1.2
    finally:
        _switch(None)


def test_a_man_who_changed_clubs_or_dropped_off_the_report():
    def without_him(weeks, lead_goes_to=None):
        conn = _db()
        for w in weeks:
            for t, u in (("KC", "BUF"), ("BUF", "KC"), ("NYJ", "MIA"), ("MIA", "NYJ")):
                _late(conn, w, f"{t} Second", t, u, carries=6, rush_yds=25, snap_pct=.3)
            if lead_goes_to:
                _late(conn, w, "KC Lead", lead_goes_to, "MIA")
        return conn
    _switch("on")
    try:
        men = L.build(without_him((9, 10, 11), "NYJ"), 2026, 12, GAMES, set())["men"]
        assert "kc lead" not in men and "kc second" in men, "a man was read for the club he left"
        # Two games gone and no word of him: he is back tonight. Three, and the report no longer names him: he is out.
        two, three = (L.build(without_him(range(9, 9 + n)), 2026, 9 + n, GAMES, set())["men"]["kc second"]["rush_att"][0] for n in (2, 3))
        assert three > two * 1.1, (two, three)
    finally:
        _switch(None)


def test_a_soft_defence_gives_more():
    _switch("on")
    try:
        look = L.walked(_db(), 2026, 9)
    finally:
        _switch(None)
    soft = look.project("kc wideout", "KC", "MIA", True, 9, out=set())["rec_yds"]
    hard = look.project("kc wideout", "KC", "NYJ", True, 9, out=set())["rec_yds"]
    assert soft[0] > hard[0] and soft[1] > hard[1], (soft, hard)


def test_the_curves_are_chances():
    """Every stat's chance falls as the line rises, over and under add to one, and it never leaves 0 to 1."""
    for market, mean in (("rec_yds", 60.), ("rush_yds", 55.), ("rush_rec_yds", 80.), ("pass_yds", 240.),
                         ("receptions", 4.6), ("rush_att", 14.), ("pass_att", 34.), ("pass_cmp", 22.), ("pass_td", 1.5)):
        last = 1.
        for f in (.4, .6, .8, 1., 1.2, 1.5):
            line = int(mean * f) + .5
            o, u = L.chance(mean, market, "Over", line), L.chance(mean, market, "Under", line)
            assert 0. < o < 1. and abs(o + u - 1.) < 1e-9 and o <= last + 1e-9, (market, line, o, u, last)
            last = o


def test_one_that_cannot_be_made_says_why_and_refuses_nothing():
    _switch("on")
    try:
        table = L.build(sqlite3.connect(":memory:"), 2026, 9, GAMES, set())
        assert table["men"] == {} and "no such table" in table["error"], table
        assert not L.refuses(table, _bet("KC Lead", "rush_yds", "Over", 150.5, -200))
    finally:
        _switch(None)


def test_the_nfl_build_makes_it_only_when_it_is_on():
    src = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    at = src.index("from engine.nfl import secondlook as _second")
    here = src[at:at + 1100]
    assert "if _second.on():" in here and "result[_second.KEY]" in here and "args.season, args.week" in here
    assert at < src.index("_lb.build(result, record=_rec"), "made after the board that may ask it"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
