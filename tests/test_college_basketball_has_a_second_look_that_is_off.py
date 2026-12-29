"""College basketball's second look at a pick (engine/cbbsecondlook), asked through engine/secondlooks. It is off.

Run directly: ``python3 tests/test_college_basketball_has_a_second_look_that_is_off.py``
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import cbbsecondlook as K, secondlooks as L       # noqa: E402
from engine.seasons import season_of                          # noqa: E402

DAY = "2026-12-20"
GAMES = [{"home": "DUKE", "away": "UNC"}]


def _on(value=None):
    os.environ.pop(K.ENV, None)
    if value:
        os.environ[K.ENV] = value


def _game(minutes=30., pts=15., start=True):
    return {"min": minutes, "pts": pts, "reb": 5., "ast": 3., "fg3m": 1., "starter": start}


def _box():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport, season, period, player, team, opponent, home, position, market, value)")
    now = season_of("cbb", DAY)

    def add(day, who, team, opp, pts, minutes=30., season=now):
        for m, v in (("min", minutes), ("pts", pts), ("reb", 5.), ("ast", 3.), ("fg3m", 1.)):
            conn.execute("INSERT INTO player_game_logs VALUES ('cbb',?,?,?,?,?,1,'S',?,?)", (season, day, who, team, opp, m, v))
    for d in range(1, 13):
        add(f"2026-12-{d:02d}", "Steady Man", "DUKE", "UNC", 15.)
        add(f"2026-12-{d:02d}", "Other Man", "UNC", "DUKE", 8.)
        add(f"2026-12-{d:02d}", "Hurt Man", "UNC", "DUKE", 12.)
    add("2026-12-20", "Steady Man", "DUKE", "UNC", 60.)              # tonight's own game is never read
    add("2026-12-11", "New Man", "UNC", "DUKE", 9.)
    return conn


def _bet(who="Steady Man", side="OVER", line=14.5, odds=-110, market="pts"):
    return {"player": who, "side": side, "line": line, "odds": odds, "market": market}


def test_it_is_off_until_the_switch_is_set_and_then_refuses_nothing():
    _on()
    assert not K.on() and K.build(_box(), DAY, GAMES) == {"men": {}, "off": True}
    table = {"men": {"steady man": {"team": "DUKE", "pts": [5., 5.]}}}
    assert L.tonight({K.KEY: table}, "cbb") is None and not K.refuses(table, _bet())
    _on("on")
    try:
        assert L.tonight({K.KEY: dict(table)}, "cbb") and K.refuses(table, _bet())
    finally:
        _on()


def test_the_build_reads_the_box_only_before_tonight_and_leaves_out_the_injured():
    _on("on")
    try:
        got = K.build(_box(), DAY, GAMES, {"hurt man": {"status": "Out"}})
        men = got["men"]
        assert set(men) == {"steady man", "other man"}, got        # …and a man of one game has no look
        fitted, plain = men["steady man"]["pts"]
        assert 11. < plain < 16. and 11. < fitted < 16., men
        assert "error" in K.build(None, DAY, GAMES) and not K.refuses(K.build(None, DAY, GAMES), _bet())
    finally:
        _on()


def test_a_bet_is_refused_only_when_neither_number_backs_it():
    _on("on")
    try:
        table = K.build(_box(), DAY, GAMES)
        assert K.votes(table, _bet(line=6.5)) == 2 and K.votes(table, _bet(line=24.5)) == 0
        assert K.votes(table, _bet(side="UNDER", line=24.5)) == 2
        assert K.refuses(table, _bet(line=24.5)) and not K.refuses(table, _bet(line=6.5))
        for nothing in (_bet("Nobody Here"), _bet(market="stl"), _bet(odds=None), _bet(side="YES")):
            assert K.votes(table, nothing) is None and not K.refuses(table, nothing), nothing
        assert L.refuses(dict(table, sport="cbb"), _bet(line=24.5)), "the parlays ask through engine/secondlooks"
    finally:
        _on()


def test_one_number_behind_a_bet_is_enough_to_keep_it():
    _on("on")
    try:
        for pair in ([20., 5.], [5., 20.]):
            table = {"men": {"steady man": {"team": "DUKE", "pts": pair}}}
            assert K.votes(table, _bet()) == 1 and not K.refuses(table, _bet()), pair
    finally:
        _on()


def test_two_men_of_one_name_tonight_have_no_look():
    _on("on")
    try:
        conn = _box()
        conn.execute("INSERT INTO player_game_logs SELECT sport, season, period, 'Steady Man', team, opponent, home, position, "
                     "market, value FROM player_game_logs WHERE player='Other Man'")
        men = K.build(conn, DAY, GAMES)["men"]
        assert "steady man" not in men and "other man" in men, men
    finally:
        _on()


def test_a_neutral_floor_is_nobodys_home():
    _on("on")
    try:
        at_home = K.build(_box(), DAY, GAMES)["men"]["steady man"]["pts"]
        neutral = K.build(_box(), DAY, [dict(GAMES[0], neutral=True)])["men"]["steady man"]["pts"]
        assert neutral[0] < at_home[0] and neutral[1] == at_home[1], (neutral, at_home)
    finally:
        _on()


def test_last_seasons_games_count_a_third():
    now, before = [_game(pts=15.)] * 10, [_game(pts=5.)] * 10
    alone, both = K.numbers(now, [], {}, 0.)["pts"][1], K.numbers(now, before, {}, 0.)["pts"][1]
    even = K.numbers([_game(pts=10.)] * 20, [], {}, 0.)["pts"][1]
    assert even < both < alone, (even, both, alone)


def test_more_minutes_lately_and_a_soft_opponent_raise_a_mans_number():
    flat = K.numbers([_game()] * 8, [], {}, 0.)
    more = K.numbers([_game(36., 18.)] * 5 + [_game(24., 12.)] * 5, [], {}, 0.)
    less = K.numbers([_game(24., 12.)] * 5 + [_game(36., 18.)] * 5, [], {}, 0.)
    assert more["min"] > less["min"] and more["pts"][0] > less["pts"][0]
    assert K.numbers([_game()] * 8, [], {"pts": 1.2}, 0.)["pts"][0] > flat["pts"][0]
    assert K.numbers([_game()] * 8, [], {}, .5)["pts"][0] > K.numbers([_game()] * 8, [], {}, -.5)["pts"][0]
    assert K.numbers([_game()] * 2, [_game()] * 20, {}, 0.) is None, "three games this season first"


def test_the_college_build_asks_for_it_only_when_it_is_on():
    src = open(os.path.join(ROOT, "nba_build.py"), encoding="utf-8").read()
    i = src.index("from engine import cbbsecondlook as _second")
    assert 'elif args.league == "cbb":' in src[i - 60:i] and "if _second.on():" in src[i:i + 90]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
