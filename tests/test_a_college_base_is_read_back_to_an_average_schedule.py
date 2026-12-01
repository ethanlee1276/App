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
    # Weighed as his rate is (step AKF): each game also 0.5 ** (i / 10), newest first, where his rate leans -- since
    # step AKL college's points only (its rebounds and assists read the main line worse leaning and read flat).
    w = [0.5 ** (i / 10.0) for i in range(4)]
    pts = H.base_schedule("cbb", RATING, "pts", opps, mins, dates, 2026)
    fp = [1 + 0.93 * 0.10, 1 + 0.93 * 0.10, 1 - 0.93 * 0.10, 1.0]                # an unrated defence reads 1
    want = sum(wi * m * fi for wi, m, fi in zip(w, mins, fp)) / sum(wi * m for wi, m in zip(w, mins))
    assert abs(pts - want) < 1e-9, (pts, want)
    reb = H.base_schedule("cbb", RATING, "reb", opps, mins, dates, 2026)
    assert abs(reb - (30 * 1.10 + 30 * 1.10 + 20 * 0.90 + 20 * 1.0) / 100.0) < 1e-9, "rebounds read flat (AKL)"
    old = os.environ.get("HOOPS_RATE_RECENCY")
    try:
        os.environ["HOOPS_RATE_RECENCY"] = "off"
        flat = H.base_schedule("cbb", RATING, "pts", opps, mins, dates, 2026)
    finally:
        if old is None:
            os.environ.pop("HOOPS_RATE_RECENCY", None)
        else:
            os.environ["HOOPS_RATE_RECENCY"] = old
    assert abs(flat - sum(m * fi for m, fi in zip(mins, fp)) / sum(mins)) < 1e-9, "flat with the rate's switch off"


def test_last_seasons_games_and_a_game_he_sat_read_nothing():
    got = H.base_schedule("cbb", RATING, "pts", ["SOFT", "SOFT", "HARD"], [30.0, 0.0, 30.0],
                          ["2026-11-25", "2026-11-22", "2026-03-01"], 2026)
    w1 = 0.5 ** 0.1                                     # the second game he played
    assert abs(got - (30 * (1 + 0.93 * 0.10) + w1 * 30 * 1.0) / (30 + w1 * 30)) < 1e-9, \
        "March belongs to last season; a zero-minute game is out"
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
