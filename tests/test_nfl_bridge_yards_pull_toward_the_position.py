"""The usage bridge's yards a target and a carry are pulled toward his position's (step AKS, 1 December 2026).

The bridge supplies part of an NFL projection's base as his recent targets (carries) times this season's yards a
target (a carry), and that rate was his own, raw: three games in, one long catch makes a receiver an 11-yards-a-target
man. On five NFL seasons, each walked the way the live slate builds a prop, pulling it toward his position's rate
(last season and this season's earlier weeks) by 20 targets or carries read the board's line closer in every season,
on priced games and regulars, with the squared error closer too. Catches a target and yards an attempt did not hold
and stay his own; NFL_BRIDGE_EFF_PRIOR=off reads every rate raw again.

    python3 tests/test_nfl_bridge_yards_pull_toward_the_position.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db                                              # noqa: E402
from engine import nflusage as U                                   # noqa: E402
from engine.models import Game, GameLog, Prop, SportsbookLine, Team, Weather, DefenseProfile  # noqa: E402
from engine.projection import build_projection                     # noqa: E402


def _row(season, player, team, wk, market, value, pos):
    return {"sport": "nfl", "season": season, "period": f"{wk:03d}", "game_id": f"{team}-{wk:03d}",
            "player": player, "team": team, "opponent": "OPP", "position": pos, "home": 1,
            "market": market, "value": value}


def _seed(conn, last_weeks=20, last_targets=20.0, last_yards=150.0):
    """Last season: one receiver at 7.5 yards a target (400 targets) and one back at 4 a carry (400 carries).
    This season: the star at 15 yards a target and the filler at 6, weeks 1-4."""
    rows = []
    for wk in range(1, last_weeks + 1):
        rows += [_row(2025, "Old Hand", "NYJ", wk, "rec_yds", last_yards, "WR"),
                 _row(2025, "Old Hand", "NYJ", wk, "receptions", 12, "WR"),
                 _row(2025, "Old Hand", "NYJ", wk, "targets", last_targets, "WR"),
                 _row(2025, "Old Back", "NYJ", wk, "rush_yds", 80, "RB"),
                 _row(2025, "Old Back", "NYJ", wk, "carries", 20, "RB")]
    for wk in range(1, 5):
        rows += [_row(2026, "A Star", "KC", wk, "rec_yds", 150, "WR"),
                 _row(2026, "A Star", "KC", wk, "receptions", 7, "WR"),
                 _row(2026, "A Star", "KC", wk, "targets", 10, "WR"),
                 _row(2026, "B Filler", "KC", wk, "rec_yds", 30, "WR"),
                 _row(2026, "B Filler", "KC", wk, "receptions", 3, "WR"),
                 _row(2026, "B Filler", "KC", wk, "targets", 5, "WR"),
                 _row(2026, "C Back", "KC", wk, "rush_yds", 120, "RB"),
                 _row(2026, "C Back", "KC", wk, "carries", 15, "RB")]
    db.upsert_player_logs(conn, rows)
    return conn


def _switch(value):
    old = os.environ.get(U.EFF_PRIOR_ENV)
    if value is None:
        os.environ.pop(U.EFF_PRIOR_ENV, None)
    else:
        os.environ[U.EFF_PRIOR_ENV] = value
    return old


def _restore(old):
    _switch(old)


def test_the_positions_rate_reads_last_season_and_this_seasons_earlier_weeks():
    conn = _seed(db.connect(":memory:"))
    rates = U.peer_rates(conn, 2026, upto_week=3)
    wr, n = rates[("rec_yds", "WR")]
    # last season 3000 yards on 400 targets, this season weeks 1-2: (150 + 30) x 2 yards on (10 + 5) x 2 targets
    assert abs(n - 430.0) < 1e-9 and abs(wr - (3000.0 + 360.0) / 430.0) < 1e-9
    rb, m = rates[("rush_yds", "RB")]
    assert abs(m - 430.0) < 1e-9 and abs(rb - (1600.0 + 240.0) / 430.0) < 1e-9
    assert ("receptions", "WR") not in rates, "catches a target are not pulled"
    later = U.peer_rates(conn, 2026)
    assert abs(later[("rec_yds", "WR")][1] - 460.0) < 1e-9, "every played week when no week is named"


def test_a_receivers_yards_a_target_and_a_backs_a_carry_are_pulled_by_twenty():
    conn = _seed(db.connect(":memory:"))
    old = _switch(None)
    try:
        roles = U.volume_roles(conn, 2026, upto_week=5)
    finally:
        _restore(old)
    star = roles[("a", "star", "KC")]["rec_yds"]
    rate = U.peer_rates(conn, 2026, upto_week=5)[("rec_yds", "WR")][0]
    want = (600.0 + 20.0 * rate) / (40.0 + 20.0)
    assert abs(star["eff"] - round(want, 3)) < 1e-9, (star, want)
    assert star["eff_raw"] == 15.0 and star["eff_pos"] == "WR" and abs(star["eff_prior"] - round(rate, 3)) < 1e-9
    assert star["eff"] < 15.0, "a hot start reads lower"
    filler = roles[("b", "filler", "KC")]["rec_yds"]
    assert filler["eff_raw"] == 6.0 and filler["eff"] > 6.0, "a cold one reads higher"
    back = roles[("c", "back", "KC")]["rush_yds"]
    brate = U.peer_rates(conn, 2026, upto_week=5)[("rush_yds", "RB")][0]
    assert abs(back["eff"] - round((480.0 + 20.0 * brate) / (60.0 + 20.0), 3)) < 1e-9 and back["eff_raw"] == 8.0


def test_catches_a_target_stay_his_own():
    conn = _seed(db.connect(":memory:"))
    old = _switch(None)
    try:
        roles = U.volume_roles(conn, 2026, upto_week=5)
    finally:
        _restore(old)
    rec = roles[("a", "star", "KC")]["receptions"]
    assert rec["eff"] == 0.7 and "eff_raw" not in rec


def test_the_switch_off_reads_every_rate_raw():
    conn = _seed(db.connect(":memory:"))
    old = _switch("off")
    try:
        assert not U.eff_prior_on()
        roles = U.volume_roles(conn, 2026, upto_week=5)
    finally:
        _restore(old)
    star = roles[("a", "star", "KC")]["rec_yds"]
    assert star["eff"] == 15.0 and "eff_raw" not in star
    assert roles[("c", "back", "KC")]["rush_yds"]["eff"] == 8.0


def test_a_thin_position_leaves_his_own_rate():
    conn = _seed(db.connect(":memory:"), last_weeks=2)        # 40 + 60 targets: under EFF_PRIOR_MIN
    old = _switch(None)
    try:
        roles = U.volume_roles(conn, 2026, upto_week=5)
    finally:
        _restore(old)
    assert U.peer_rates(conn, 2026, upto_week=5)[("rec_yds", "WR")][1] < U.EFF_PRIOR_MIN
    star = roles[("a", "star", "KC")]["rec_yds"]
    assert star["eff"] == 15.0 and "eff_raw" not in star


def test_a_table_made_without_positions_reads_as_before():
    conn = db.connect(":memory:")
    conn.execute("DROP TABLE player_game_logs")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, home INTEGER, market TEXT, value REAL)")
    for wk in range(1, 5):
        for market, value in (("rec_yds", 150), ("targets", 10)):
            conn.execute("INSERT INTO player_game_logs VALUES ('nfl', 2026, ?, ?, 'A Star', 'KC', 'OPP', 1, ?, ?)",
                         (f"{wk:03d}", f"KC-{wk:03d}", market, value))
    assert U.peer_rates(conn, 2026) == {}
    assert U.volume_roles(conn, 2026)[("a", "star", "KC")]["rec_yds"]["eff"] == 15.0


def test_the_projection_says_the_pull():
    logs = [GameLog(week=4 - j, opponent="", value=40.0) for j in range(3)]
    prop = Prop(player="A Star", team="KC", opponent="AWAY", position="WR", market="rec_yds", logs=logs,
                career_avg=40.0, vs_opponent_avg=None, lines=[SportsbookLine("proxy", 39.5, -110, -110)], aux={})
    game = Game(home="KC", away="AWAY", weather=Weather(dome=True))
    opp = Team(abbr="AWAY", name="Away", defense=DefenseProfile(team="AWAY"))
    usage = {"opp_per_game": 8.0, "eff": 9.0, "opp_market": "targets", "n_weeks": 3,
             "eff_raw": 12.0, "eff_prior": 7.9, "eff_pos": "WR", "eff_prior_opps": 20.0}
    proj = build_projection(prop, game, opp, sport="nfl", usage=usage)
    said = " ".join(proj.reasons)
    assert "× 9.00 per target (his own 12.00, pulled toward the WRs' 7.90)" in said, said
    plain = build_projection(prop, game, opp, sport="nfl", usage={k: usage[k] for k in
                                                                ("opp_per_game", "eff", "opp_market", "n_weeks")})
    assert "pulled toward the WRs'" not in " ".join(plain.reasons)
    assert abs(plain.mean - proj.mean) < 1e-9, "the words change, the number does not"


def test_the_kept_copy_changes_with_the_switch():
    from engine import logcache
    conn = db.connect(":memory:")
    orig = logcache.enabled_for
    logcache.enabled_for = lambda c: True
    old = _switch(None)
    try:
        on = U._kept_inputs(conn)
        _switch("off")
        off = U._kept_inputs(conn)
    finally:
        logcache.enabled_for = orig
        _restore(old)
    assert on is not None and off is not None
    assert on["eff_prior"] is True and off["eff_prior"] is False and on != off


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
