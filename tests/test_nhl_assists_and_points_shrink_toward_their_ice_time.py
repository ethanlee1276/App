"""A skater's assists and points shrink toward skaters at his ice time, not toward his position (step AKR, 1 Dec 2026).

His assists and points a minute were shrunk toward his position's league rate by 120 minutes, which pulls a top-line
forward toward the average forward. On five NHL seasons, each held out, shrinking toward his position's skaters at
his ice time by 300 minutes read the 0.5 line closer in every season, with the squared error closer too. Shots,
blocks and goals keep their read; the switch NHL_TOI_BAND_PRIOR=off prices exactly as before.

    python3 tests/test_nhl_assists_and_points_shrink_toward_their_ice_time.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nhl import backtest as NB                              # noqa: E402
from engine.nhl import model as M                                  # noqa: E402


def _games(n, toi, assists, points, start=1):
    return [{"date": f"2025-01-{start + i:02d}", "toi": toi, "assists": assists, "points": points, "sog": 2.0,
             "goals": points - assists, "blocks": 0.5} for i in range(n)]


#: Two skaters of one position: a top-liner at 20 minutes a game, a fourth-liner at 10.
LEAGUE_PLAYERS = {"Top": {"position": "C", "games": _games(60, 20.0, 0.6, 0.9)},
                  "Low": {"position": "C", "games": _games(60, 10.0, 0.1, 0.15)},
                  "Pad": {"position": "G", "games": [{"date": "2025-01-01", "toi": 60.0, "saves": 25.0,
                                                      "shots_against": 27.0}]}}
#: A top-liner with five scoreless games behind him.
NEW = {"position": "C", "games": _games(5, 20.0, 0.0, 0.0)}


def _switch(value):
    old = os.environ.get(M.TOI_BAND_ENV)
    if value is None:
        os.environ.pop(M.TOI_BAND_ENV, None)
    else:
        os.environ[M.TOI_BAND_ENV] = value
    return old


def _restore(old):
    if old is None:
        os.environ.pop(M.TOI_BAND_ENV, None)
    else:
        os.environ[M.TOI_BAND_ENV] = old


def _by_hand(prior60, minutes, games, stat):
    num = sum(M._w(i, M.RATE_HALF_LIFE) * g[stat] for i, g in enumerate(games))
    den = sum(M._w(i, M.RATE_HALF_LIFE) * g["toi"] for i, g in enumerate(games))
    tw = [M._w(i, M.TOI_HALF_LIFE) for i in range(len(games[:15]))]
    toi = sum(w * g["toi"] for w, g in zip(tw, games[:15])) / sum(tw)
    return (num + prior60 * minutes / 60.0) / (den + minutes) * 60.0 * toi / 60.0


def test_the_bands_edges():
    assert [M.toi_band(t) for t in (0, 11.99, 12.0, 14.99, 15.0, 17.99, 18.0, 20.99, 21.0, 26.0)] == \
        [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    assert M.toi_band(None) == 0 and M.toi_band("x") == 0


def test_the_league_keeps_assists_and_points_by_ice_time_band():
    lg = M.league_rates(LEAGUE_PLAYERS)
    bands = lg["bands"]["F"]
    assert set(bands) == {0, 3}, "the fourth-liner's games in the under-12 band, the top-liner's in 18-21"
    assert abs(bands[3]["toi"] - 1200.0) < 1e-9 and abs(bands[3]["assists"] - 0.6 / 20 * 60) < 1e-9
    assert abs(bands[0]["points"] - 0.15 / 10 * 60) < 1e-9
    assert "G" not in lg["bands"], "a goalie's minutes are no skater's band"
    assert abs(lg["F"]["assists"] - 42.0 / 1800 * 60) < 1e-9, "the position's own rate is unchanged"


def test_a_top_liners_assists_and_points_are_shrunk_toward_top_liners():
    lg = M.league_rates(LEAGUE_PLAYERS)
    old = _switch(None)
    try:
        for market, stat in (("assists", "assists"), ("points", "points")):
            got = M.skater_projection(NEW, market, lg, {}, "")["mean"]
            want = _by_hand(lg["bands"]["F"][3][stat], M.BAND_PRIOR_MINUTES[market], NEW["games"], stat)
            assert abs(got - want) < 1e-3, (market, got, want)
            pos = _by_hand(lg["F"][stat], M.PRIOR_MINUTES, NEW["games"], stat)
            assert got > pos, "toward the top-liners' rate, not the average forward's"
    finally:
        _restore(old)


def test_the_switch_off_prices_exactly_as_before():
    lg = M.league_rates(LEAGUE_PLAYERS)
    old = _switch("off")
    try:
        assert not M.toi_band_on()
        for market, stat in (("assists", "assists"), ("points", "points")):
            got = M.skater_projection(NEW, market, lg, {}, "")["mean"]
            assert abs(got - _by_hand(lg["F"][stat], M.PRIOR_MINUTES, NEW["games"], stat)) < 1e-3, market
            assert M.rate_prior(lg, "F", stat, market, 20.0) == (lg["F"][stat], M.PRIOR_MINUTES)
    finally:
        _restore(old)


def test_a_thin_band_falls_back_to_his_position():
    thin = {"Top": {"position": "C", "games": _games(20, 20.0, 0.6, 0.9)},       # 400 minutes in the band
            "Low": {"position": "C", "games": _games(60, 10.0, 0.1, 0.15)}}
    lg = M.league_rates(thin)
    assert lg["bands"]["F"][3]["toi"] < M.BAND_MIN_MINUTES
    old = _switch(None)
    try:
        assert M.rate_prior(lg, "F", "assists", "assists", 20.0) == (lg["F"]["assists"], M.PRIOR_MINUTES)
        assert M.rate_prior({"F": {"assists": 1.0}}, "F", "assists", "assists", 20.0) == (1.0, M.PRIOR_MINUTES), \
            "a league table without bands (an older caller) reads his position as before"
    finally:
        _restore(old)


def test_shots_blocks_and_goals_keep_their_read():
    lg = M.league_rates(LEAGUE_PLAYERS)
    for market in ("sog", "blocks", "goals"):
        old = _switch(None)
        try:
            on = M.skater_projection(NEW, market, lg, {}, "")
            _switch("off")
            off = M.skater_projection(NEW, market, lg, {}, "")
        finally:
            _restore(old)
        assert on["mean"] == off["mean"] and on["rate60"] == off["rate60"], market


def test_the_walk_reads_the_bands_from_the_games_before_each_day():
    players = {"Top": {"position": "C", "games": _games(10, 20.0, 0.6, 0.9)}}
    by_day = NB._league_by_date(players)
    first, third = by_day["2025-01-01"], by_day["2025-01-03"]
    assert first["bands"] == {}, "nothing before the first day"
    assert abs(third["bands"]["F"][3]["toi"] - 40.0) < 1e-9, "two games of 20 minutes before the third day"
    assert abs(third["bands"]["F"][3]["points"] - 0.9 / 20 * 60) < 1e-9


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
