"""College threes read each defence's tries against the offenses it faced (step ALF, 1 December 2026).

College offenses differ far more in how often they shoot threes than in how well, so a defence's three-point tries
allowed (the threes' read since AJR/AJT) carry its schedule. The faced read walks the tries the way college points
walk (AKY): each game's tries allowed over that offense's own tries a game so far, shrunk; the faced rating keeps the
tries' fields so the threes read it at the tries' transfer, and tonight's threes multiplier meets the raw read three
quarters of the way to it. Measured on five college seasons, each held out: closer in every season on every check at
every weight from a quarter to all of it. The NBA reads its tries as before; CBB_THREES_FACED=off undoes it alone.

    python3 tests/test_cbb_threes_read_against_offenses_faced.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine import hoopsdvp as H                                   # noqa: E402
from engine.seasons import season_of                               # noqa: E402

# (day, offense, defence, three-point tries): A shoots many threes, B few; D meets A twice, E meets B twice.
GAMES = (("2026-01-01", "A", "D", 30.0), ("2026-01-01", "B", "E", 15.0),
         ("2026-01-02", "A", "E", 32.0), ("2026-01-02", "B", "D", 14.0),
         ("2026-01-03", "A", "D", 31.0), ("2026-01-03", "B", "E", 16.0),
         ("2026-01-04", "A", "E", 29.0), ("2026-01-04", "B", "D", 15.0))


def _env(name, value):
    old = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    return old


def _conn():
    conn = db.connect(":memory:")
    season = season_of("cbb", "2026-01-02")
    rows = []
    for k, (day, off, dfn, tries) in enumerate(GAMES):
        for market, value in (("fg3a", tries), ("fg3m", tries / 3.0), ("pts", 70.0)):
            rows.append({"sport": "cbb", "season": season, "period": day, "game_id": f"g{k}", "player": f"{off} One",
                         "team": off, "opponent": dfn, "position": "G", "home": 1, "market": market, "value": value})
    db.upsert_player_logs(conn, rows)
    return conn


def test_the_threes_are_a_faced_market_read_from_the_tries():
    assert H.FACED_MARKETS["cbb"] == ("pts", "fg3m")
    assert H.FACED_SOURCE == {"fg3m": "fg3a"}
    assert H.FACED_WEIGHTS == {"fg3m": 0.75} and H.FACED_WEIGHT == 0.5
    assert H.faced_weight("fg3m") == 0.75 and H.faced_weight("pts") == 0.5 and H.faced_weight(None) == 0.5


def test_the_board_walks_the_tries_and_keys_them_to_the_threes():
    olds = (_env(H.FACED_ENV, None), _env("CBB_THREES_FACED", None))
    try:
        got = H.board_faced(_conn(), "cbb", "2026-01-05", False)
        want = H.ratings_faced([(d, o, df, "fg3a", t) for d, o, df, t in GAMES], ("fg3a",))
        for dfn in ("D", "E"):
            assert "fg3a" not in got[dfn], "the tries move to the market they price"
            row, w = got[dfn]["fg3m"], want[dfn]["fg3a"]
            assert row["factor"] == w["factor"] and row["pg"] == w["pg"]
            assert row["tries_pg"] == w["pg"] and row["league_tries"] == w["league"] and row["tries_rank"] == w["rank"]
            assert "pts" in got[dfn], "the points' faced read is still there"
        assert got["D"]["fg3m"]["factor"] < got["E"]["fg3m"]["factor"], (
            "D allowed more tries a game, but to the volume offense: read against it, D is the stingier")
    finally:
        _env(H.FACED_ENV, olds[0])
        _env("CBB_THREES_FACED", olds[1])


def test_the_threes_multiplier_reads_the_tries_transfer_and_meets_three_quarters():
    rating = {"D": {"fg3m": {"factor": 1.10, "pg": 1.1, "league": 1.0, "rank": 1, "of": 2, "games": 4,
                             "tries_pg": 1.1, "league_tries": 1.0, "tries_rank": 1}}}
    old = _env("CBB_THREES_FACED", None)
    try:
        fm = H.faced_mult("cbb", rating, "D", "fg3m", None, 2025, True)
        assert fm == round(1 + H.TRIES_TRANSFER["cbb"] * 0.10, 4)
    finally:
        _env("CBB_THREES_FACED", old)
    assert H.blend_faced(1.10, 0.90, "fg3m") == round(1.10 ** 0.25 * 0.90 ** 0.75, 4)
    assert H.blend_faced(1.10, 0.90, "pts") == round((1.10 * 0.90) ** 0.5, 4) == H.blend_faced(1.10, 0.90)
    assert H.blend_faced(1.10, None, "fg3m") == 1.10
    assert H.faced_words("fg3m") == "three quarters of the way" and H.faced_words("pts") == "halfway"


def test_each_switch_and_the_nba():
    olds = (_env(H.FACED_ENV, None), _env("CBB_THREES_FACED", None))
    try:
        assert H.faced_on("cbb", "fg3m") and H.faced_on("cbb", "pts")
        _env("CBB_THREES_FACED", "off")
        assert not H.faced_on("cbb", "fg3m") and H.faced_on("cbb", "pts"), "the threes' switch leaves the points"
        assert H.faced_on("cbb"), "the league still reads its faced points"
        _env("CBB_THREES_FACED", None)
        _env(H.FACED_ENV, "off")
        assert not H.faced_on("cbb", "fg3m") and not H.faced_on("cbb", "pts")
        _env(H.FACED_ENV, None)
        assert not H.faced_on("nba", "fg3m"), "the NBA's tries read as before"
        assert H.board_faced(_conn(), "nba", "2026-01-05", False) == {}
    finally:
        _env(H.FACED_ENV, olds[0])
        _env("CBB_THREES_FACED", olds[1])


def test_the_build_meets_each_market_at_its_own_weight():
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_dvp0.blend_faced(_dm, _fm, prop.market)" in build
    assert "_dvp0.faced_words(prop.market)" in build
    assert "halfway; measured" not in build, "the note says the market's own weight"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
