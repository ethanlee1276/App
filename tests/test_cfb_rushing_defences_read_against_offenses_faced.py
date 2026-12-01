"""College rushing defences read against the offenses they faced (step ALE, 1 December 2026).

A college defence's rushing yards allowed carry its schedule. Each game's rushing yards allowed to backs are read over
that offense's own level a game before the date; the defence's faced read is their mean over the league's, shrunk.
Tonight's rushing rating is raw^0.9 x faced^0.1, in the matchup and in ALD's schedule; displays stay raw. On the
college board's walk (2023-2025, each season held out) rushing yards read closer in every season at 0.0625 to 0.125.

    python3 tests/test_cfb_rushing_defences_read_against_offenses_faced.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import defensevs as DV                               # noqa: E402
from engine.cfb import defense as CD                             # noqa: E402

# Two offenses: A runs for 200 a game against everyone, B for 100. D and E each allow 150, D against A, E against B.
WEEKS = ("2025-09-06", "2025-09-13", "2025-09-20", "2025-09-27", "2025-10-04")


def _rows():
    rows = []
    for day in WEEKS:
        # the offenses' level first: A and B each play X (a neutral defence) a day before
        rows.append({"period": day, "team": "A", "opponent_team": "X", "position": "RB", "rushing_yards": 200.0})
        rows.append({"period": day, "team": "B", "opponent_team": "Y", "position": "RB", "rushing_yards": 100.0})
    for day in WEEKS[2:]:
        later = day[:-2] + f"{int(day[-2:]) + 1:02d}"
        rows.append({"period": later, "team": "A", "opponent_team": "D", "position": "RB", "rushing_yards": 150.0})
        rows.append({"period": later, "team": "B", "opponent_team": "E", "position": "RB", "rushing_yards": 150.0})
    return rows


def test_a_defence_is_read_against_the_offenses_it_faced():
    got = CD.faced_from_rows(_rows())
    d, e = got["D"]["rb_rush_yds"], got["E"]["rb_rush_yds"]
    assert d < 1.0 < e, "150 against a 200-yard offense is stingy; 150 against a 100-yard one is soft"
    assert "X" in got and "Y" in got, "every defence with three games carries a read"


def test_fewer_than_three_games_read_nothing_and_other_groups_do_not_count():
    rows = [r for r in _rows() if r["opponent_team"] != "D" or r["period"] < "2025-09-21"]
    assert "D" not in CD.faced_from_rows(rows), "one game against D: no read"
    wr = [dict(r, position="WR") for r in _rows()]
    assert CD.faced_from_rows(wr) == {}, "a receiver's rushing yards are not a back's"


def test_the_rating_blends_only_colleges_rushing_where_a_faced_read_exists():
    r = {"factor": 1.20, "faced": 0.90}
    assert DV.FACED_W_CFB == {"rb_rush_yds": 0.1}
    assert abs(DV.rating_factor(r, "rb_rush_yds", "cfb") - 1.20 ** 0.9 * 0.90 ** 0.1) < 1e-12
    assert DV.rating_factor(r, "rb_rush_yds", "nfl") == 1.20, "the NFL reads its own"
    assert DV.rating_factor(r, "wr_rec_yds", "cfb") == 1.20, "receiving read the raw rating"
    assert DV.rating_factor({"factor": 1.20}, "rb_rush_yds", "cfb") == 1.20, "no faced read, the raw one"


def test_the_matchup_and_the_schedule_read_it():
    rating = {"rb_rush_yds": {"factor": 1.20, "faced": 0.90, "raw": 1.2, "games": 6, "rank": 5, "of": 130,
                              "pg": 200.0, "league": 160.0}}
    blended = 1.20 ** 0.9 * 0.90 ** 0.1
    f, _why, card = DV.effect("BAMA", rating, "RB", "rush_yds", sport="cfb")
    b = DV.transfer("RB", "rush_yds", "cfb")
    assert abs(f - (1 + b * (blended - 1))) < 1e-12
    assert card["per_game"] == 200.0 and card["model"]["applied"] == round(f, 3), "the card's numbers stay raw"
    table = {t: rating for t in ("A", "B", "C")}
    sched = DV.schedule("RB", "rush_yds", ["A", "B", "C"], table, sport="cfb")
    assert sched["rating"] == round(blended, 4)
    wr = DV.effect("BAMA", {"wr_rec_yds": dict(rating["rb_rush_yds"])}, "WR", "rec_yds", sport="cfb")[0]
    assert abs(wr - (1 + DV.transfer("WR", "rec_yds", "cfb") * 0.20)) < 1e-12


def test_the_switch_puts_the_raw_rating_back():
    old = os.environ.get(DV.FACED_ENV_CFB)
    try:
        os.environ[DV.FACED_ENV_CFB] = "off"
        assert not DV.faced_on_cfb()
        assert DV.rating_factor({"factor": 1.2, "faced": 0.9}, "rb_rush_yds", "cfb") == 1.2
    finally:
        if old is None:
            os.environ.pop(DV.FACED_ENV_CFB, None)
        else:
            os.environ[DV.FACED_ENV_CFB] = old


def test_the_ratings_carry_the_faced_read():
    src = (ROOT / "engine" / "cfb" / "defense.py").read_text(encoding="utf-8")
    assert "faced_from_rows(now, tuple(D.FACED_W_CFB))" in src
    assert 'r["faced"] = round(v, 4)' in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
