"""A college player's base is read back to an average schedule (step AJU, 30 November 2026).

Tonight's defence is read against the league, but a player's recent numbers were earned against defences too, and a
college schedule is lopsided: a November base is full of soft ones. The base is divided by the minutes-weighted mean
of the multipliers his last twenty games' defences carry today (this season's games; last season's and an unrated
opponent read 1). Five college seasons, each held out, in the board's own form: closer in every season in points,
rebounds, assists and threes. The NBA's balanced schedule left two of them a hair worse: college only.

    python3 tests/test_a_college_base_is_read_back_to_an_average_schedule.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import hoopsdvp as H                                  # noqa: E402


def _r(f):
    return {"pg": 70.0, "league": 70.0, "rank": 1, "of": 360, "games": 10, "factor": f}


RATING = {"SOFT": {"pts": _r(1.10), "reb": _r(1.10), "ast": _r(1.10)},
          "HARD": {"pts": _r(0.90), "reb": _r(0.90), "ast": _r(0.90)},
          "EVEN": {"pts": _r(1.00), "reb": _r(1.00), "ast": _r(1.00)}}


def test_the_base_reads_the_defences_he_faced_weighted_by_his_minutes():
    opps = ["SOFT", "SOFT", "HARD", "NOPE"]
    mins = [30.0, 30.0, 20.0, 20.0]
    dates = ["2026-11-25", "2026-11-22", "2026-11-18", "2026-11-14"]
    got = H.base_schedule("cbb", RATING, "reb", opps, mins, dates, 2026)
    want = (30 * 1.10 + 30 * 1.10 + 20 * 0.90 + 20 * 1.0) / 100.0      # an unrated defence reads 1
    assert abs(got - want) < 1e-9, (got, want)
    pts = H.base_schedule("cbb", RATING, "pts", opps, mins, dates, 2026)
    assert abs(pts - (60 * (1 + 0.93 * 0.10) + 20 * (1 - 0.93 * 0.10) + 20) / 100.0) < 1e-9, "at college's 0.93"


def test_last_seasons_games_and_a_game_he_sat_read_nothing():
    got = H.base_schedule("cbb", RATING, "reb", ["SOFT", "SOFT", "HARD"], [30.0, 0.0, 30.0],
                          ["2026-11-25", "2026-11-22", "2026-03-01"], 2026)
    assert abs(got - (30 * 1.10 + 30 * 1.0) / 60.0) < 1e-9, "March belongs to last season; a zero-minute game is out"
    assert H.base_schedule("cbb", RATING, "reb", [], [], [], 2026) is None
    assert H.base_schedule("cbb", RATING, "reb", ["SOFT"], [0.0], ["2026-11-25"], 2026) is None


def test_only_its_newest_twenty_games():
    opps = ["EVEN"] * 20 + ["SOFT"] * 10
    got = H.base_schedule("cbb", RATING, "reb", opps, [30.0] * 30, ["2026-11-25"] * 30, 2026)
    assert got == 1.0


def test_college_only_and_the_switch_turns_it_off():
    args = (RATING, "reb", ["SOFT"], [30.0], ["2026-11-25"], 2026)
    assert H.base_schedule("nba", *args) is None and H.base_schedule("wnba", *args) is None
    assert H.base_schedule("cbb", *args) == 1.10
    old = os.environ.get(H.SCHEDULE_ENV)
    try:
        os.environ[H.SCHEDULE_ENV] = "off"
        assert H.base_schedule("cbb", *args) is None and not H.schedule_on("cbb")
    finally:
        if old is None:
            os.environ.pop(H.SCHEDULE_ENV, None)
        else:
            os.environ[H.SCHEDULE_ENV] = old


def test_a_combo_reads_its_parts_by_his_mix():
    mix = {"pts": 20.0, "reb": 10.0, "ast": 0.0}
    got = H.base_schedule("cbb", RATING, "pts_reb", ["SOFT"], [30.0], ["2026-11-25"], 2026, mix=mix)
    assert abs(got - (20 * (1 + 0.93 * 0.10) + 10 * 1.10) / 30.0) < 1e-4
    assert H.rated(RATING, "SOFT", "pra") and not H.rated({"SOFT": {"pts": _r(1.1)}}, "SOFT", "pra")
    assert H.rated(RATING, "HARD", "pts") and not H.rated(RATING, "NOPE", "pts")


def test_the_card_says_it_and_the_build_reads_it():
    assert H.schedule_note(1.06, 12) == ("His last 12 games came against defenses 6% softer than average in this "
                                         "stat — -6% on the projection (measured: a college base read back to an "
                                         "average schedule)")
    assert "tougher" in H.schedule_note(0.95, 20) and "+5% on the projection" in H.schedule_note(0.95, 20)
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_dvp0.base_schedule(args.league, _dvp_rating, prop.market" in build
    assert "if _dvp0 and not _dvp_last and _dvp0.rated(_dvp_rating, _opp, prop.market):" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
