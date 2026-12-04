"""A quarterback's passing-yards matchup reads tonight's defence against the ones his games faced (step ALC).

The matchup reads tonight's pass defence against the league's average, but a passer's form is his own games this
season, and those faced their own defences. On the NFL board's walk (2022-2026, each season held out, the live matchup
and home step on both sides), dividing the matchup by 1 + w x b x (the mean rating, on tonight's table, of the pass
defences his games faced - 1) read closer in every season at w 0.125 to 0.375; 0.25 ships. Receivers' and backs'
markets read tonight's defence alone.

    python3 tests/test_nfl_matchup_reads_the_defences_behind_his_numbers.py
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import defensevs as DV                               # noqa: E402
from engine.matchup import evaluate_matchup                      # noqa: E402
from engine.models import DefenseProfile, Game, Prop, Weather   # noqa: E402

B = DV.transfer("QB", "pass_yds")


def _table(**factors):
    return {t: SimpleNamespace(ratings={"qb_pass_yds": {"factor": f}}) for t, f in factors.items()}


def _rating(factor):
    return {"qb_pass_yds": {"factor": factor, "raw": factor, "games": 10, "rank": 5, "of": 32, "pg": 250.0,
                            "league": 225.0}}


def _prop(sched=None, position="QB", market="pass_yds"):
    return Prop(player="A Passer", team="AAA", opponent="BBB", position=position, market=market, logs=[],
                career_avg=240.0, vs_opponent_avg=None, lines=[], aux={"schedule": sched} if sched else {})


def _game():
    return Game(home="AAA", away="BBB", weather=Weather())


def test_the_mean_of_his_games_on_tonights_table():
    t = _table(A=1.10, B=1.05, C=0.90, D=1.20)
    out = DV.schedule("QB", "pass_yds", ["A", "B", "C"], t)
    mean = (1.10 + 1.05 + 0.90) / 3
    assert B == 0.73 and DV.SCHEDULE_W[("QB", "pass_yds")] == 0.25
    assert out == {"mult": round(1 + 0.25 * B * (mean - 1), 4), "games": 3, "rating": round(mean, 4),
                   "stat": "qb_pass_yds"}
    assert DV.schedule("QB", "pass_yds", ["D", "D", "D", "A"], t)["rating"] == round((1.2 * 3 + 1.1) / 4, 4)


def test_fewer_than_three_rated_games_read_nothing():
    t = _table(A=1.10, B=1.05)
    assert DV.schedule("QB", "pass_yds", ["A", "B"], t) is None
    assert DV.schedule("QB", "pass_yds", ["A", "B", "ZZZ"], t) is None, "an unrated defence does not count"
    assert DV.schedule("QB", "pass_yds", [], t) is None


def test_other_positions_markets_and_leagues_read_nothing():
    t = _table(A=1.10, B=1.05, C=0.90)
    for pos, market in (("WR", "rec_yds"), ("WR", "receptions"), ("TE", "rec_yds"), ("RB", "rush_yds"),
                        ("QB", "pass_td"), ("QB", "rush_yds"), ("QB", "pass_att")):
        assert DV.schedule(pos, market, ["A", "B", "C"], t) is None, (pos, market)
    assert DV.schedule("QB", "pass_yds", ["A", "B", "C"], t, sport="cfb") is None, "college passing lost 2023"


def test_the_matchup_divides_it_out():
    sched = DV.schedule("QB", "pass_yds", ["A", "B", "C"], _table(A=1.20, B=1.15, C=1.10))
    assert sched["mult"] > 1, "his games faced soft pass defences"
    d = DefenseProfile(team="BBB", ratings=_rating(1.10))
    plain = evaluate_matchup(_prop(), d, _game(), measured_context=True)
    read = evaluate_matchup(_prop(sched), d, _game(), measured_context=True)
    assert plain.multiplier == DV._clamp(1 + B * 0.10, 0.80, 1.25)
    assert abs(read.multiplier - plain.multiplier / sched["mult"]) < 1e-9
    assert read.card["model"]["applied"] == round(read.multiplier, 3)
    assert read.card["model"]["schedule"] == sched
    note = [r for r in read.reasons if r.startswith("His 3 games this season came against defences that allow")]
    assert len(note) == 1 and "15% more passing yards than average" in note[0] and "(-3% on it; measured)" in note[0]
    assert read.reasons.index(note[0]) == len(read.reasons) - 1, "after tonight's own read"


def test_stingy_games_lift_it_and_the_bounds_hold():
    sched = DV.schedule("QB", "pass_yds", ["A", "B", "C"], _table(A=0.80, B=0.85, C=0.90))
    d = DefenseProfile(team="BBB", ratings=_rating(1.00))
    read = evaluate_matchup(_prop(sched), d, _game(), measured_context=True)
    assert read.multiplier == 1 / sched["mult"] > 1, "an average defence after stingy ones reads up"
    assert any("15% fewer passing yards than average" in r for r in read.reasons)
    top = evaluate_matchup(_prop(sched), DefenseProfile(team="BBB", ratings=_rating(1.60)), _game(),
                           measured_context=True)
    assert top.multiplier == 1.25, "the matchup's own bounds"


def test_an_unrated_defence_and_no_schedule_read_as_before():
    sched = {"mult": 1.03, "games": 5, "rating": 1.16}
    none = evaluate_matchup(_prop(sched), DefenseProfile(team="BBB", ratings={"other": {"factor": 1.2}}), _game(),
                            measured_context=True)
    assert none.multiplier == 1.0 and not any(r.startswith("His ") for r in none.reasons)
    d = DefenseProfile(team="BBB", ratings=_rating(1.10))
    assert evaluate_matchup(_prop(), d, _game(), measured_context=True).multiplier == DV._clamp(1 + B * 0.1, .8, 1.25)
    small = evaluate_matchup(_prop({"mult": 1.002, "games": 4, "rating": 1.01}), d, _game(), measured_context=True)
    assert small.multiplier != evaluate_matchup(_prop(), d, _game(), measured_context=True).multiplier
    assert not any(r.startswith("His ") for r in small.reasons), "a sliver moves, unsaid"
    mlb = evaluate_matchup(_prop(sched), d, _game(), measured_context=True, sport="mlb")
    assert not any(r.startswith("His ") for r in mlb.reasons), "only football reads it"


def test_the_switch_turns_it_off():
    old = os.environ.get(DV.SCHEDULE_ENV)
    try:
        os.environ[DV.SCHEDULE_ENV] = "off"
        assert not DV.schedule_on()
        assert DV.schedule("QB", "pass_yds", ["A", "B", "C"], _table(A=1.2, B=1.2, C=1.2)) is None
    finally:
        if old is None:
            os.environ.pop(DV.SCHEDULE_ENV, None)
        else:
            os.environ[DV.SCHEDULE_ENV] = old


def test_the_slate_reads_his_own_games_this_season():
    src = (ROOT / "engine" / "sources" / "nflverse.py").read_text(encoding="utf-8")
    at = src.index("_DV.schedule(pos, spec.market, [g.opponent for g in logs], defenses)")
    guard = src.rindex("if carried is None and thin is None:", 0, at)
    assert at - guard < 200, "never a carried or thin log: last season's games faced last season's defences"
    assert src.index('aux = {**aux, "schedule": _sched}') > at
    assert src.index("defenses = build_defense_profiles(stats, upto_week, last_season)") < at


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
