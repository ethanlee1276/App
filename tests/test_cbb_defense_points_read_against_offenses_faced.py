"""College points read each defence against the offenses it faced (step AKY, 1 December 2026).

A defence's points allowed a game carry its schedule. Each game's points allowed is read over that offense's own level
a game so far this season (shrunk toward the league's by eight games); a defence's faced read is the mean of those
against the league's mean, shrunk as every factor is. A college points prop's matchup multiplier is the geometric
middle of the raw read's and the faced read's (each with the base's schedule read back). Measured on five college
seasons, each held out, with home court and the points arena read on both sides: closer in every season on every
check. Rebounds, assists, PRA and the NBA read as before; CBB_DEFENSE_FACED=off undoes it.

    python3 tests/test_cbb_defense_points_read_against_offenses_faced.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine import hoopsdvp as H                                   # noqa: E402
from engine.seasons import season_of                               # noqa: E402

# (day, offense, defence, points): A and B score against D and E over four nights.
GAMES = (("2026-01-01", "A", "D", 80.0), ("2026-01-01", "B", "E", 60.0),
         ("2026-01-02", "A", "E", 90.0), ("2026-01-02", "B", "D", 50.0),
         ("2026-01-03", "A", "D", 70.0), ("2026-01-03", "B", "E", 70.0),
         ("2026-01-04", "A", "E", 75.0), ("2026-01-04", "B", "D", 65.0))


def _rows(games=GAMES, split=True):
    """Log rows ``(period, team, opponent, market, value)``: each game's points split over two players, and a
    rebounds row that must not count."""
    out = []
    for day, off, dfn, pts in games:
        if split:
            out += [(day, off, dfn, "pts", pts * 0.75), (day, off, dfn, "pts", pts * 0.25)]
        else:
            out.append((day, off, dfn, "pts", pts))
        out.append((day, off, dfn, "reb", 30.0))
    return out


def _switch(value):
    old = os.environ.get(H.FACED_ENV)
    if value is None:
        os.environ.pop(H.FACED_ENV, None)
    else:
        os.environ[H.FACED_ENV] = value
    return old


def test_each_game_reads_over_the_offense_s_level_before_it():
    k = H.OFFENSE_SHRINK
    # night one: no league level yet, nothing read; then each offense's level is its points so far, shrunk to 70
    a2, b2 = 90 / ((80 + k * 70) / (1 + k)), 50 / ((60 + k * 70) / (1 + k))
    a3, b3 = 70 / ((170 + k * 70) / (2 + k)), 70 / ((110 + k * 70) / (2 + k))
    a4, b4 = 75 / ((240 + k * 70) / (3 + k)), 65 / ((180 + k * 70) / (3 + k))
    d, e = [b2, a3, b4], [a2, b3, a4]
    league = (sum(d) + sum(e)) / 6
    got = H.ratings_faced(_rows())
    for club, ratios in (("D", d), ("E", e)):
        raw = (sum(ratios) / 3) / league
        want = round(1.0 + (raw - 1.0) * 3 / (3 + H.SHRINK_GAMES), 4)
        assert got[club]["pts"]["factor"] == want, (club, got[club]["pts"], want)
        assert got[club]["pts"]["games"] == 3
    assert got["E"]["pts"]["factor"] > 1.0 > got["D"]["pts"]["factor"]
    assert got["E"]["pts"]["rank"] == 1 and got["D"]["pts"]["of"] == 2
    assert "A" not in got and "B" not in got, "the offenses are not rated as defences here"
    assert H.ratings_faced(_rows(split=False)) == got, "a game's points sum over its players"


def test_it_is_walk_forward():
    assert H.ratings_faced(_rows(), before="2026-01-04") == {}, "two read games each: short of MIN_GAMES"
    assert H.ratings_faced(_rows(), before="2026-01-01") == {}
    reb = H.ratings_faced(_rows(), markets=("reb",))
    assert reb != {} and "pts" not in reb["D"], "it reads the markets it is asked for"


def test_a_defence_that_met_the_big_offenses_reads_less_soft_than_its_raw_points():
    # Four offenses score 90 a game and four score 60, whoever they meet. Twenty rounds against the X defences give
    # each offense its level; then SOFT meets only the big four and STOUT only the small four. Raw, SOFT allows 50%
    # more; read against whom they faced, the gap mostly closes (what is left is the offenses' levels' shrink).
    import datetime
    big, small = ("B1", "B2", "B3", "B4"), ("S1", "S2", "S3", "S4")
    games, day = [], datetime.date(2025, 11, 1)
    for rnd in range(22):
        for i, off in enumerate(big + small):
            day += datetime.timedelta(days=1)
            dfn = ("SOFT" if off in big else "STOUT") if rnd >= 20 else f"X{i % 2}"
            games.append((day.isoformat(), off, dfn, 90.0 if off in big else 60.0))
    rows = _rows(games)
    raw = H.ratings(rows)
    faced = H.ratings_faced(rows)
    assert raw["SOFT"]["pts"]["factor"] >= 1.09 and raw["STOUT"]["pts"]["factor"] <= 0.91
    gap_raw = raw["SOFT"]["pts"]["factor"] - raw["STOUT"]["pts"]["factor"]
    gap_faced = faced["SOFT"]["pts"]["factor"] - faced["STOUT"]["pts"]["factor"]
    assert 0.0 < gap_faced < gap_raw / 2, (gap_raw, gap_faced)


def test_college_points_only_and_the_switch():
    old = _switch(None)
    try:
        assert H.faced_on("cbb", "pts") and H.faced_on("cbb")
        # college threes read their tries the same way since step ALF (tests/test_cbb_threes_read_against_offenses_faced)
        for sport, market in (("cbb", "reb"), ("cbb", "ast"), ("cbb", "pra"), ("nba", "pts"), ("nba", "fg3m"),
                              ("wnba", "pts")):
            assert not H.faced_on(sport, market), (sport, market)
        _switch("off")
        assert not H.faced_on("cbb", "pts")
    finally:
        _switch(old)


RATING = {"D": {"pts": {"pg": 0.9, "league": 1.0, "rank": 2, "of": 2, "games": 9, "factor": 0.9}},
          "E": {"pts": {"pg": 1.1, "league": 1.0, "rank": 1, "of": 2, "games": 9, "factor": 1.1}}}


def test_the_faced_multiplier_and_the_halfway_blend():
    old = _switch(None)
    try:
        assert H.faced_mult("cbb", RATING, "D", "pts", None, 2025, True) == round(1 + 0.93 * (0.9 - 1), 4)
        assert H.faced_mult("cbb", RATING, "ZZZ", "pts", None, 2025, True) is None, "unrated: the raw read stands"
        assert H.faced_mult("cbb", RATING, "D", "reb", None, 2025, True) is None
        assert H.faced_mult("nba", RATING, "D", "pts", None, 2025, True) is None
        hist = {"opps": ["E"] * 10, "minutes": [30.0] * 10, "dates": ["2026-01-05"] * 10}
        sched = H.base_schedule("cbb", RATING, "pts", hist["opps"], hist["minutes"], hist["dates"], 2025)
        want = (1 + 0.93 * (0.9 - 1)) / sched
        assert abs(H.faced_mult("cbb", RATING, "D", "pts", hist, 2025, False) - want) < 1e-9, "his base's schedule too"
        _switch("off")
        assert H.faced_mult("cbb", RATING, "D", "pts", None, 2025, True) is None
    finally:
        _switch(old)
    assert H.FACED_WEIGHT == 0.5
    assert H.blend_faced(1.10, 0.90) == round((1.10 * 0.90) ** 0.5, 4)
    assert H.blend_faced(1.10, None) == 1.10 and H.blend_faced(1.0, 1.0) == 1.0


def test_the_board_reads_this_season_before_the_night_or_last_season_whole():
    conn = db.connect(":memory:")
    season = season_of("cbb", "2026-01-02")
    rows = []
    for k, (day, off, dfn, pts) in enumerate(GAMES):
        for s, d in ((season, day), (season - 1, day.replace("2026", "2025"))):
            rows.append({"sport": "cbb", "season": s, "period": d, "game_id": f"g{k}-{s}", "player": f"{off} One",
                         "team": off, "opponent": dfn, "position": "G", "home": 1, "market": "pts", "value": pts})
    db.upsert_player_logs(conn, rows)
    old = _switch(None)
    try:
        assert H.board_faced(conn, "cbb", "2026-01-05", False) == H.ratings_faced(_rows(split=False))
        assert H.board_faced(conn, "cbb", "2026-01-04", False) == {}
        assert H.board_faced(conn, "cbb", "2026-01-02", True) == H.ratings_faced(
            [(d.replace("2026", "2025"), o, df, "pts", p) for d, o, df, p in GAMES])
        assert H.board_faced(conn, "nba", "2026-01-05", False) == {}
        _switch("off")
        assert H.board_faced(conn, "cbb", "2026-01-05", False) == {}
    finally:
        _switch(old)


def test_the_build_meets_the_two_reads_after_the_base_schedule():
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_dvp0.board_faced(conn, args.league, args.date, _dvp_last)" in build
    i_sched = build.index("_dm = round(_dm / _ds, 4)")
    i_faced = build.index("_dvp0.blend_faced(_dm, _fm, prop.market)")
    i_home = build.index("# HOME COURT (step AJV)")
    assert i_sched < i_faced < i_home
    assert '"dvp_mult": _dm, "dvp_note": _dn,' in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
