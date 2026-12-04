"""College football's matchup reads tonight's defence against the ones his games faced (step ALD, 1 December 2026).

College schedules run far more lopsided than the NFL's: a back whose September was three soft run defences carries
their yards into his form, and tonight's matchup then read a soft defence as a lift on top. On the college board's
walk (2023-2025, each season held out, the live matchup and home step on both sides), dividing the matchup by
1 + w x b x (the mean rating of the rated defences his games this season faced - 1) read closer in every season:
rushing and receiving yards at every w from 0.125 to the whole step (0.5 ships), catches from 0.125 to 0.75 (0.375
ships). Passing yards lost 2023's regular passers and read tonight's defence alone.

    python3 tests/test_cfb_matchup_reads_the_defences_behind_his_numbers.py
"""
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import defensevs as DV                               # noqa: E402
from engine.matchup import evaluate_matchup                      # noqa: E402
from engine.models import DefenseProfile, Game, Prop, Weather   # noqa: E402


def _rating(stat, factor):
    return {stat: {"factor": factor, "raw": factor, "games": 6, "rank": 10, "of": 130, "pg": 150.0,
                   "league": 140.0}}


def _table(stat="rb_rush_yds", **factors):
    return {t: _rating(stat, f) for t, f in factors.items()}


def _prop(sched=None, position="RB", market="rush_yds"):
    return Prop(player="A Back", team="UGA", opponent="BAMA", position=position, market=market, logs=[],
                career_avg=80.0, vs_opponent_avg=None, lines=[], aux={"schedule": sched} if sched else {})


def _game():
    return Game(home="UGA", away="BAMA", weather=Weather())


def test_the_weights_are_by_market_at_each_positions_own_strength():
    t = _table(A=1.20, B=1.10, C=1.00)
    mean = 1.10
    back = DV.schedule("RB", "rush_yds", ["A", "B", "C"], t, sport="cfb")
    assert back == {"mult": round(1 + 0.5 * DV.transfer("RB", "rush_yds", "cfb") * (mean - 1), 4), "games": 3,
                    "rating": round(mean, 4), "stat": "rb_rush_yds"}
    qb_run = DV.schedule("QB", "rush_yds", ["A", "B", "C"], t, sport="cfb")
    assert qb_run["mult"] == round(1 + 0.5 * DV.transfer("QB", "rush_yds", "cfb") * (mean - 1), 4)
    catches = DV.schedule("WR", "receptions", ["A", "B", "C"], _table("wr_rec", A=1.2, B=1.1, C=1.0), sport="cfb")
    assert catches["mult"] == round(1 + 0.375 * DV.transfer("WR", "receptions", "cfb") * (mean - 1), 4)
    te = DV.schedule("TE", "rec_yds", ["A", "B", "C"], _table("te_rec_yds", A=1.2, B=1.1, C=1.0), sport="cfb")
    assert te["mult"] == round(1 + 0.5 * DV.transfer("TE", "rec_yds", "cfb") * (mean - 1), 4)
    assert DV.SCHEDULE_W_CFB == {"rush_yds": 0.5, "rec_yds": 0.5, "receptions": 0.375}


def test_passing_and_the_rest_read_none():
    t = _table("qb_pass_yds", A=1.2, B=1.1, C=1.0)
    assert DV.schedule("QB", "pass_yds", ["A", "B", "C"], t, sport="cfb") is None, "passing lost 2023"
    for pos, market in (("QB", "pass_att"), ("RB", "rush_att"), ("WR", "anytime_td")):
        assert DV.schedule(pos, market, ["A", "B", "C"], t, sport="cfb") is None, (pos, market)
    assert DV.schedule("RB", "rush_yds", ["A", "B", "C"], _table(A=1.2, B=1.1, C=1.0), sport="nba") is None


def test_an_fcs_side_has_no_rating_and_drops_out():
    t = _table(A=1.20, B=1.10)
    assert DV.schedule("RB", "rush_yds", ["A", "B", "FCS1"], t, sport="cfb") is None, "two rated games read none"
    got = DV.schedule("RB", "rush_yds", ["A", "B", "FCS1", "A"], t, sport="cfb")
    assert got["games"] == 3 and got["rating"] == round((1.2 + 1.1 + 1.2) / 3, 4)


def test_the_matchup_divides_it_out_inside_colleges_bounds():
    sched = DV.schedule("RB", "rush_yds", ["A", "B", "C"], _table(A=1.30, B=1.20, C=1.10), sport="cfb")
    d = DefenseProfile(team="BAMA", ratings=_rating("rb_rush_yds", 1.10))
    plain = evaluate_matchup(_prop(), d, _game(), measured_context=True, sport="cfb")
    read = evaluate_matchup(_prop(sched), d, _game(), measured_context=True, sport="cfb")
    b = DV.transfer("RB", "rush_yds", "cfb")
    assert abs(plain.multiplier - DV._clamp(1 + b * 0.10, 0.70, 1.40)) < 1e-9
    assert abs(read.multiplier - plain.multiplier / sched["mult"]) < 1e-9
    note = [r for r in read.reasons if r.startswith("His 3 games this season came against defences that allow")]
    assert len(note) == 1 and "20% more rushing yards to RBs than average" in note[0], read.reasons
    assert "% on it; measured)" in note[0]
    top = evaluate_matchup(_prop({"mult": 0.9, "games": 4, "rating": 0.8}), DefenseProfile(
        team="BAMA", ratings=_rating("rb_rush_yds", 1.6)), _game(), measured_context=True, sport="cfb")
    assert top.multiplier == 1.40, "college's own bounds"


def test_the_switch_is_colleges_own():
    t = _table(A=1.2, B=1.2, C=1.2)
    old = {k: os.environ.get(k) for k in (DV.SCHEDULE_ENV_CFB, DV.SCHEDULE_ENV)}
    try:
        os.environ[DV.SCHEDULE_ENV_CFB] = "off"
        assert not DV.schedule_on("cfb") and DV.schedule_on("nfl")
        assert DV.schedule("RB", "rush_yds", ["A", "B", "C"], t, sport="cfb") is None
        assert DV.schedule("QB", "pass_yds", ["A", "B", "C"], _table("qb_pass_yds", A=1.2, B=1.2, C=1.2)) is not None
        os.environ.pop(DV.SCHEDULE_ENV_CFB)
        os.environ[DV.SCHEDULE_ENV] = "off"
        assert DV.schedule_on("cfb") and not DV.schedule_on("nfl")
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _db():
    """A back with six games this season against four schools, and five last season."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE player_game_logs (
        sport TEXT, season INT, period TEXT, game_id TEXT, player TEXT,
        team TEXT, opponent TEXT, position TEXT, market TEXT, value REAL,
        home INT)""")
    rows = []
    for i, opp in enumerate(("AUB", "LSU", "FCS1", "TENN", "LSU", "MISS")):
        for market, val in (("rush_yds", 90.0), ("carries", 18.0)):
            day = f"2025-{9 + (6 + 7 * i) // 30:02d}-{(6 + 7 * i) % 30 or 30:02d}"     # a week apart
            rows.append(("cfb", 2025, day, f"g{i}", "Alpha Back", "UGA", opp, "RB", market, val, 1))
    for i in range(5):
        for market, val in (("rush_yds", 60.0), ("carries", 12.0)):
            day = f"2024-{9 + (7 + 7 * i) // 30:02d}-{(7 + 7 * i) % 30 or 30:02d}"
            rows.append(("cfb", 2024, day, f"p{i}", "Alpha Back", "UGA", "OLD", "RB", market, val, 1))
    conn.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return conn


def _build(ratings):
    from engine.cfb import props as cfbprops
    from engine.sources import cfbdata
    real = cfbdata.fetch_team_roster
    cfbdata.fetch_team_roster = lambda team_id, ttl=0: {}
    try:
        return cfbprops.build_props(_db(), [{"home": "UGA", "away": "BAMA", "game_id": "g99"}], 2025,
                                    census={}, ratings=ratings)
    finally:
        cfbdata.fetch_team_roster = real


def test_the_slate_reads_his_own_games_this_season():
    ratings = _table(AUB=1.10, LSU=1.20, TENN=0.90, MISS=1.00, OLD=2.00, BAMA=1.05)
    built = [p for p in _build(ratings) if p.player == "Alpha Back" and p.market == "rush_yds"]
    assert built, "the fixture built no rushing prop"
    sched = built[0].aux.get("schedule")
    mean = (1.10 + 1.20 + 0.90 + 1.20 + 1.00) / 5
    assert sched and sched["games"] == 5, "five rated games this season; FCS1 and last season's read none"
    assert sched["rating"] == round(mean, 4)
    pos = built[0].position
    assert sched["mult"] == round(1 + 0.5 * DV.transfer(pos, "rush_yds", "cfb") * (mean - 1), 4)
    none = [p for p in _build({}) if p.player == "Alpha Back" and p.market == "rush_yds"]
    assert none and "schedule" not in none[0].aux, "no table, no schedule"


def test_the_slate_hands_its_table_to_the_props():
    src = (ROOT / "engine" / "cfb" / "props.py").read_text(encoding="utf-8")
    assert "build_props(conn, games, season, census=census, current=current, ratings=ratings)" in src
    assert "[o for _p, o, _h, _v, pr in rows if not pr]" in src, "last season's games read none"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
