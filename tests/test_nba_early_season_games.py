"""The NBA's first games of a season (step ALG, 1 December 2026).

In a man's first ten games of a season his twenty lean on last season's, and the board's number ran high: on the
NBA's walk his points came in about 8% under it in his first five games and 2% under in the next five, his assists 9%
and 1%. Points and assists read the factor for how many of this season's games he has played before tonight (every
club's, the minutes he played over nothing): points half of the way, assists three quarters, each inside the range
that passed. Rebounds, threes, the combos, college and the WNBA keep their number. NBA_EARLY_SEASON=off undoes it.

    python3 tests/test_nba_early_season_games.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine.nba import context as C                                # noqa: E402
from engine.nba.pipeline import project                           # noqa: E402
from engine.seasons import season_of                               # noqa: E402


def _env(name, value):
    old = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    return old


def test_the_table_and_its_weight():
    assert C.EARLY_SEASON == {"nba": {"pts": (0.914, 0.981), "ast": (0.908, 0.990)}}
    assert C.EARLY_WEIGHT == {"pts": 0.5, "ast": 0.75}
    assert C.EARLY_BANDS == (5, 10) and C.EARLY_ENV == "NBA_EARLY_SEASON"


def test_each_band_reads_its_factor_as_far_as_its_market_goes():
    old = _env(C.EARLY_ENV, None)
    try:
        m, note = C.early_factor("nba", "pts", 0)
        assert m == round(0.914 ** 0.5, 4) == 0.956, "points: half of the way"
        assert note.startswith("His first game of the season") and "-4% on the projection; measured" in note
        assert C.early_factor("nba", "pts", 4)[0] == 0.956
        m, note = C.early_factor("nba", "pts", 5)
        assert m == round(0.981 ** 0.5, 4) == 0.9905 and note.startswith("Game 6 of his season")
        assert C.early_factor("nba", "pts", 9)[0] == 0.9905
        assert C.early_factor("nba", "pts", 10) == (1.0, None), "from his tenth game on, the board's own number"
        assert C.early_factor("nba", "ast", 0)[0] == round(0.908 ** 0.75, 4) == 0.9302, "assists: three quarters"
        assert C.early_factor("nba", "ast", 7)[0] == round(0.990 ** 0.75, 4) == 0.9925
    finally:
        _env(C.EARLY_ENV, old)


def test_only_what_was_measured_and_the_switch():
    old = _env(C.EARLY_ENV, None)
    try:
        for league, stat in (("nba", "reb"), ("nba", "fg3m"), ("nba", "pra"), ("cbb", "pts"), ("wnba", "pts")):
            assert C.early_factor(league, stat, 0) == (1.0, None), (league, stat)
        assert C.early_factor("nba", "pts", None) == (1.0, None), "no count, no factor"
        assert C.early_factor("nba", "pts", "x") == (1.0, None)
        _env(C.EARLY_ENV, "off")
        assert not C.early_on() and C.early_factor("nba", "pts", 0) == (1.0, None)
    finally:
        _env(C.EARLY_ENV, old)


def _conn():
    conn = db.connect(":memory:")
    now, last = season_of("nba", "2026-11-10"), season_of("nba", "2026-03-10")
    rows = []

    def game(player, team, day, minutes, season):
        rows.append({"sport": "nba", "season": season, "period": day, "game_id": f"{player}-{day}", "player": player,
                     "team": team, "opponent": "BOS", "position": "S", "home": 1, "market": "min", "value": minutes})
        rows.append({"sport": "nba", "season": season, "period": day, "game_id": f"{player}-{day}", "player": player,
                     "team": team, "opponent": "BOS", "position": "S", "home": 1, "market": "pts", "value": 20.0})

    for day in ("2026-10-22", "2026-10-24", "2026-10-26"):
        game("A Guard", "NYK", day, 30.0, now)
    game("A Guard", "NYK", "2026-10-28", 0.0, now)                 # sat out: a row, no minutes
    game("A Guard", "MIA", "2026-10-20", 25.0, now)                # his old club's game this season counts
    game("A Guard", "MIA", "2026-03-10", 32.0, last)               # last season's does not
    game("A Guard", "NYK", "2026-11-10", 31.0, now)                # tonight's, already filed, does not
    game("B Wing", "NYK", "2026-10-22", 12.0, now)
    db.upsert_player_logs(conn, rows)
    return conn


def test_his_games_this_season_are_every_clubs_he_played_minutes_in():
    old = _env(C.EARLY_ENV, None)
    try:
        conn = _conn()
        assert C.season_games(conn, "nba", "2026-11-10") == {"A Guard": 4, "B Wing": 1}
        assert C.season_games(conn, "cbb", "2026-11-10") is None, "college reads no factor"
        assert C.season_games(conn, "wnba", "2026-11-10") is None
        _env(C.EARLY_ENV, "off")
        assert C.season_games(conn, "nba", "2026-11-10") is None
    finally:
        _env(C.EARLY_ENV, old)


def _prop(**kw):
    p = {"player": "A Guard", "team": "NYK", "opponent": "BOS", "market": "pts", "line": 19.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 12, "values": [20.0] * 12, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_chain_says_it():
    old = _env(C.EARLY_ENV, None)
    try:
        flat = project(_prop())
        early = project(_prop(season_games=2))
        assert abs(early["projection"] - round(flat["projection"] * 0.956, 2)) <= 0.011
        steps = {s["key"]: s for s in early["chain"]["steps"]}
        assert steps["early"]["mult"] == 0.956 and steps["early"]["label"] == "Early season"
        assert "early" not in {s["key"] for s in flat["chain"]["steps"]}
        assert any(n.startswith("Game 3 of his season") for n in early["context"])
        assert project(_prop(season_games=10))["projection"] == flat["projection"]
        assert project(_prop(market="reb", values=[8.0] * 12, season_games=0))["projection"] == \
            project(_prop(market="reb", values=[8.0] * 12))["projection"], "rebounds keep their number"
    finally:
        _env(C.EARLY_ENV, old)


def test_the_season_minutes_note_is_said_only_where_that_base_was_read():
    reg = {"minutes_regulation": [32.0] * 12}
    plain = project(_prop(**reg))
    assert not any(n.startswith("Minutes read from the") for n in plain["context"]), (
        "the overtime-adjusted list is a new list: the note must ask after the list the base read")
    season = project(_prop(base_games=5, **reg))
    assert any(n.startswith("Minutes read from the 5 games this season") for n in season["context"])


def test_the_factor_stays_off_where_the_base_reads_this_seasons_games_alone():
    old = _env(C.EARLY_ENV, None)
    try:
        reg = {"minutes_regulation": [32.0] * 12}
        season = project(_prop(base_games=5, season_games=5, **reg))
        assert "early" not in {s["key"] for s in season["chain"]["steps"]}, "measured: those games already read low"
        assert season["projection"] == project(_prop(base_games=5, **reg))["projection"]
        twenty = project(_prop(base_games=2, season_games=2, **reg))
        assert {s["key"]: s["mult"] for s in twenty["chain"]["steps"]}["early"] == 0.956, (
            "under three of this season's games the base still reads his twenty: the factor applies")
    finally:
        _env(C.EARLY_ENV, old)


def test_the_build_counts_once_and_hands_each_prop_his_count():
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "early_games = _season_games(conn, args.league, args.date)" in build
    assert '"season_games": (early_games.get(prop.player, 0) if early_games is not None else None),' in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
