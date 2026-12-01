"""Tests for the NBA (Scalpy) engine — minutes, probability, discipline."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# THE FITTED MODELS MUST NOT DECIDE WHETHER THIS FILE PASSES.
#
# engine/nba/pipeline.py reads playerfit and calibrate at request time. Both
# read data/models/*.json, which is gitignored — so on every machine that
# had never fitted anything these returned their neutral defaults, and the
# assertions below were written against that. The moment a real
# calibration.json existed the temperature moved the probabilities and two
# tests failed, on the production droplet, during a deploy.
#
# Found 2026-08-16, minutes after seeding the live box with real fitted
# models for the first time. Third instance of the same shape in one day: a
# check that only passed because the machine had no data.
#
# A unit test about the GATE's doctrine must not depend on which machine it
# runs on. Pointing both stores at a path that does not exist restores the
# neutral model everywhere — dev container, laptop and server alike.
import tempfile as _tempfile                                  # noqa: E402
from pathlib import Path as _Path                             # noqa: E402
from engine import calibrate as _cal                          # noqa: E402
from engine import losspatterns as _lp                        # noqa: E402
from engine import playerfit as _pf                           # noqa: E402

# ALL THREE the hoops pipeline reads, not just the one that looks guilty:
# playerfit (line 75), calibrate (85, 111) and losspatterns.veto (112). The
# blind-spot miner is the likeliest culprit — 19,889 bytes of real patterns
# on the live box against 153 here, and vetoing picks is precisely what
# `no_qualifying` measures — but isolating one and leaving two is how this
# recurs with a different name next month.
_void = _Path(_tempfile.gettempdir()) / "qb-no-such-fit.json"
_cal.DEFAULT_PATH = _void
_cal._cache = {}          # already-loaded fits would survive the repoint
_pf.DEFAULT_PATH = _void
_pf._cache = {}
_lp.DEFAULT_PATH = _void
_lp._cache = {}


from engine.nba.minutes import (
    base_minutes, blowout_mult, blowout_prob, project_minutes, minutes_grade,
)
from engine.nba.prob import (
    p_over, p_over_negbin, p_over_normal, devig_multiplicative, devig_power,
    market_hold, humility_clamp, approval_gate, break_even,
)
from engine.nba.pipeline import evaluate_prop, run_nba_slate


# --- minutes engine ---------------------------------------------------------
def test_base_minutes_weights_recent_role():
    # Last 5 at 34, games 6-10 at 30, 11-20 at 24 → the NBA's measured
    # 0.60/0.25/0.15 blend (2026-11-04; 0.50/0.30/0.20 was the spec's).
    mins = [34.0] * 5 + [30.0] * 5 + [24.0] * 10
    # Since step AKG each game weighs 0.5 ** (i / 4), i games back (the NBA's half-life, measured on five seasons);
    # the switch off reads the nested windows as before.
    ws = [0.5 ** (i / 4.0) for i in range(20)]
    assert abs(base_minutes(mins) - sum(w * m for w, m in zip(ws, mins)) / sum(ws)) < 1e-2
    import os
    old = os.environ.get("HOOPS_MINUTES_DECAY")
    try:
        os.environ["HOOPS_MINUTES_DECAY"] = "off"
        assert abs(base_minutes(mins) - (0.60 * 34 + 0.25 * 30 + 0.15 * 24)) < 1e-9
    finally:
        if old is None:
            os.environ.pop("HOOPS_MINUTES_DECAY", None)
        else:
            os.environ["HOOPS_MINUTES_DECAY"] = old
    assert base_minutes([30.0, 31.0]) is None       # thin sample


def test_blowout_asymmetry_favors_the_dog():
    # Favorite's starters take the full haircut, the dog ~60% of it
    # (measured 0.58-0.70). The size is measured too (2026-11-04): a
    # 12-point favourite's starters lose 3%, not the spec's 9%.
    fav = blowout_mult(-12.0, is_starter=True, is_favorite=True)
    dog = blowout_mult(12.0, is_starter=True, is_favorite=False)
    assert fav == 0.97 and fav < dog < 1.0
    # Rotation bench players do NOT gain minutes in a projected blowout
    # (the spec gave them +20%; measured, about -1%).
    assert blowout_mult(-14.5, is_starter=False, is_favorite=True) == 0.99


def test_blowout_prob_matches_spec_table():
    # Spread 12 → ~30%; spread 3 → ~9% (margin ~ Normal(spread, 11.5)).
    assert abs(blowout_prob(12) - 0.30) < 0.02
    assert abs(blowout_prob(3) - 0.095) < 0.015


def test_vacancy_cap_and_rest():
    # +12 vacancy minutes wants 40; the cap holds it to recent high + 8.
    proj = project_minutes(28.0, 0.0, True, False, rest="1day",
                           vacancy_minutes=12.0, recent_high=30.0)
    assert proj == 38.0
    road_b2b = project_minutes(30.0, 0.0, True, False, rest="b2b_road")
    assert road_b2b == 29.7                        # ×0.99, measured (the spec's ×0.93 was 2-8% light)


def test_minutes_grades_gate_bets():
    assert minutes_grade(True, -3.0, 15) == "A"
    assert minutes_grade(True, -13.0, 15) == "B"   # blowout risk drops a grade
    assert minutes_grade(False, 0.0, 5) == "D"     # thin bench sample = no bet
    assert minutes_grade(True, 0.0, 15, restriction=True) == "D"


# --- probability layer ------------------------------------------------------
def test_negative_binomial_beats_poisson_in_the_tail():
    # Overdispersed rebounds: P(10-rpg guy grabs 15+) is materially larger
    # under NB than a normal approximation admits — that gap IS the edge.
    nb = p_over_negbin(10.0, 14.5, cv=0.40)
    normal = p_over_normal(10.0, 14.5, sd=0.40 * 10.0)
    assert nb > normal > 0
    # And the mean is still the mean: P(over mean-ish line) ≈ fair.
    assert 0.40 < p_over_negbin(10.0, 9.5, cv=0.40) < 0.60


def test_p_over_uses_exact_for_discrete():
    assert 0.0 < p_over("fg3m", 2.8, 3.5) < 0.5
    # The NBA's points ride the skewed count curve since step AKK: a night's median sits under its mean, so the half
    # point under the mean is a little less than an even over; the normal path (the switch off, or college) more.
    assert p_over("pts", 25.0, 24.5) < 0.5
    from engine.hoops import CBB
    assert p_over("pts", 25.0, 24.5, CBB) > 0.5
    old = os.environ.get("NBA_SKEWED_POINTS")
    try:
        os.environ["NBA_SKEWED_POINTS"] = "off"
        assert p_over("pts", 25.0, 24.5) > 0.5          # normal path
    finally:
        if old is None:
            os.environ.pop("NBA_SKEWED_POINTS", None)
        else:
            os.environ["NBA_SKEWED_POINTS"] = old


def test_power_devig_reprices_longshots():
    mult = devig_multiplicative(-480, 350)
    power = devig_power(-480, 350)
    # Power gives the favorite side MORE probability on skewed markets —
    # the 2-3 point difference that flips DD/alt-line bets.
    assert power[0] > mult[0]
    assert abs(sum(power) - 1.0) < 1e-6
    assert market_hold(-110, -110) > 0.045


def test_humility_clamp_and_kill_rule():
    p, note = humility_clamp(0.60, 0.55, w=0.28)
    assert abs(p - (0.28 * 0.60 + 0.72 * 0.55)) < 1e-9
    # 12+ point disagreement = an input is wrong, not a goldmine.
    killed, why = humility_clamp(0.70, 0.55)
    assert killed is None and "input is wrong" in why


def test_approval_gate_thresholds():
    # Clear pass: 57% final on -110 (be 52.4) with sane hold and grade A.
    assert approval_gate(0.57, -110, 0.045, "A") == []
    fails = approval_gate(0.54, -110, 0.045, "A")     # edge < 3 pts
    assert any("edge" in f for f in fails)
    assert any("−250" in f for f in approval_gate(0.80, -300, 0.045, "A"))
    assert any("hold" in f for f in approval_gate(0.60, -110, 0.12, "A"))
    assert any("grade D" in f for f in approval_gate(0.60, -110, 0.045, "D"))
    assert break_even(-110) == 0.5238


# --- pipeline discipline ----------------------------------------------------
def _prop(player="Guard One", stat="pts", line=22.5, over=-110, under=-110,
          mins=32.0, rate_val=24.0, games=15, **over_kw):
    d = {"player": player, "team": "BOS", "opponent": "NYK", "market": stat,
         "line": line, "over_odds": over, "under_odds": under, "book": "DK",
         "minutes": [mins] * games, "values": [rate_val] * games,
         "is_starter": True, "spread": -3.0, "is_favorite": True,
         "rest": "1day"}
    d.update(over_kw)
    return d


def test_pipeline_no_qualifying_is_a_correct_output():
    # A fair line on a fairly-priced market: clamp pulls p_final to the
    # market and the gate refuses. That's the doctrine working.
    r = run_nba_slate([_prop()])
    assert r["no_qualifying"] is True
    assert r["counts"]["picks"] == 0
    assert r["counts"]["near_misses"] >= 1
    assert r["near_misses"][0]["what_would_change"]


def test_pipeline_max_picks_and_per_game_cap():
    # Force qualifying picks: model far above a mispriced market but inside
    # the kill window, wide sample, plus-money price.
    props = []
    for i, (team, opp) in enumerate([("BOS", "NYK")] * 3 + [("LAL", "GSW")] * 3
                                    + [("MIA", "ORL")] * 3):
        # A modest, realistic mispricing: model ~53% on a +130 over whose
        # de-vig implies ~45% — inside the kill window, clears the gate.
        props.append(_prop(player=f"P{i}", line=22.5, over=130, under=-110,
                           rate_val=23.0, team=team, opponent=opp))
    r = run_nba_slate(props)
    assert 1 <= r["counts"]["picks"] <= 4             # slate cap binds
    by_game = {}
    for p in r["picks"]:
        k = tuple(sorted((p["team"], p["opponent"])))
        by_game[k] = by_game.get(k, 0) + 1
    assert all(v <= 2 for v in by_game.values())      # per-game cap


def test_pipeline_thin_sample_gets_heavier_clamp():
    r = evaluate_prop(_prop(games=6, line=22.5, over=130, under=-110,
                            rate_val=23.0))
    assert r["kind"] in ("pick", "near_miss")
    assert r["w"] == 0.15                             # thin-sample weight


def test_pipeline_kill_rule_refuses_fantasy_edges():
    # Model 20+ points above a liquid market = an input is wrong. No bet.
    r = evaluate_prop(_prop(line=19.5, over=115, under=-135, rate_val=24.0))
    assert r["kind"] == "skip" and "input is wrong" in r["why"]


def test_pipeline_skips_unusable():
    assert evaluate_prop(_prop(games=2))["kind"] == "skip"


# --- CDN parsers ------------------------------------------------------------
def test_nba_cdn_parsers():
    from engine.sources.nbadata import (parse_minutes, parse_schedule_day,
                                        parse_boxscore, log_rows)
    assert parse_minutes("PT31M30.00S") == 31.5
    assert parse_minutes("") == 0.0

    sched = {"leagueSchedule": {"gameDates": [{"games": [
        {"gameId": "0022500001", "gameDateEst": "2026-01-15T00:00:00Z",
         "gameStatus": 3, "gameDateTimeUTC": "2026-01-16T00:30:00Z",
         "homeTeam": {"teamTricode": "BOS", "score": 112},
         "awayTeam": {"teamTricode": "NYK", "score": 104}}]}]}}
    games = parse_schedule_day(sched, "2026-01-15")
    assert games[0]["home"] == "BOS" and games[0]["home_score"] == 112
    assert parse_schedule_day(sched, "2026-01-14") == []


def test_a_live_games_partial_score_never_leaves_the_parser():
    """The premature-settle bug's fourth cause, pinned at its source.

    The CDN schedule updates scores LIVE: a game in the third quarter
    arrives with gameStatus 2 and a real partial score. Everything
    downstream treats a scored games row as proof the game ended — game
    bets grade against it on the next settle pass, and _team_day_final
    reads it as license to grade the team's whole day — so the only safe
    contract is the one every other results parser here already keeps:
    scores carry when the game is FINAL, and not one second before.

    The old `score or None` guard caught only the PRE-game case, where the
    feed says 0. A halftime 52-45 sailed through it, moneylines and totals
    graded mid-game, and the repair pass never corrected them because team
    markets were exempt from it. WNBA imports this parser, so this test
    covers both leagues.
    """
    from engine.sources.nbadata import parse_schedule_day
    day = {"leagueSchedule": {"gameDates": [{"games": [
        # In progress, third quarter — the dangerous shape.
        {"gameId": "0022500002", "gameDateEst": "2026-01-15T00:00:00Z",
         "gameStatus": 2, "gameDateTimeUTC": "2026-01-16T00:30:00Z",
         "homeTeam": {"teamTricode": "LAL", "score": 52},
         "awayTeam": {"teamTricode": "GSW", "score": 45}},
        # Scheduled, feed says 0-0 — the case the old guard did catch.
        {"gameId": "0022500003", "gameDateEst": "2026-01-15T00:00:00Z",
         "gameStatus": 1, "gameDateTimeUTC": "2026-01-16T03:00:00Z",
         "homeTeam": {"teamTricode": "DEN", "score": 0},
         "awayTeam": {"teamTricode": "PHX", "score": 0}},
        # Final — the only shape allowed to carry a score.
        {"gameId": "0022500004", "gameDateEst": "2026-01-15T00:00:00Z",
         "gameStatus": 3, "gameDateTimeUTC": "2026-01-16T00:00:00Z",
         "homeTeam": {"teamTricode": "MIL", "score": 118},
         "awayTeam": {"teamTricode": "CHI", "score": 109}}]}]}}
    by_id = {g["game_id"]: g for g in parse_schedule_day(day, "2026-01-15")}
    live, sched_g, final = (by_id["0022500002"], by_id["0022500003"],
                            by_id["0022500004"])
    assert live["home_score"] is None and live["away_score"] is None
    assert sched_g["home_score"] is None and sched_g["away_score"] is None
    assert final["home_score"] == 118 and final["away_score"] == 109
    # Status still rides along so the log-ingest gate keeps working.
    assert live["status"] == 2 and final["status"] == 3


def test_nba_cdn_boxscore_parser():
    from engine.sources.nbadata import parse_boxscore, log_rows
    box = {"game": {
        "homeTeam": {"teamTricode": "BOS", "players": [
            {"name": "Jay Star", "starter": "1", "personId": 1629029,
             "statistics": {
                 "minutes": "PT36M00.00S", "points": 30, "reboundsTotal": 8,
                 "assists": 5, "threePointersMade": 4}}]},
        "awayTeam": {"teamTricode": "NYK", "players": []}}}
    rows = parse_boxscore(box)
    assert rows[0]["min"] == 36.0 and rows[0]["starter"] is True
    # Identity is kept, not thrown away — the id the face is filed under.
    assert rows[0]["person_id"] == "1629029"
    logs = log_rows(rows, "2026-01-15", "0022500001")
    by_market = {r["market"]: r for r in logs}
    assert by_market["min"]["value"] == 36.0
    assert by_market["pts"]["position"] == "S"        # starter flag rides along
    assert by_market["fg3m"]["value"] == 4.0


def test_nba_ingest_stores_faces_beside_the_logs(monkeypatch=None):
    """The empty-player_assets regression: WNBA captured faces during
    ingest since #89 while NBA — a different feed, no photo href — never
    wrote a single assets row, and the 2026-08-18 backfill had nothing to
    fill from. The CDN carries the personId; the ingest now keeps it and
    the constructed league headshot beside every log row."""
    from unittest import mock
    from engine import db
    from engine.sources import nbadata

    sched = {"leagueSchedule": {"gameDates": [{"games": [
        {"gameId": "0022500001", "gameDateEst": "2026-01-15T00:00:00Z",
         "gameStatus": 3, "gameDateTimeUTC": "2026-01-16T00:30:00Z",
         "homeTeam": {"teamTricode": "BOS", "score": 112},
         "awayTeam": {"teamTricode": "NYK", "score": 104}}]}]}}
    box = {"game": {
        "homeTeam": {"teamTricode": "BOS", "players": [
            {"name": "Jay Star", "starter": "1", "personId": 1629029,
             "statistics": {"minutes": "PT36M00.00S", "points": 30}},
            {"name": "No Id Guy", "starter": "0",
             "statistics": {"minutes": "PT03M00.00S"}}]},
        "awayTeam": {"teamTricode": "NYK", "players": []}}}
    conn = db.connect(":memory:")
    with mock.patch.object(nbadata, "fetch_schedule", return_value=sched), \
         mock.patch.object(nbadata, "fetch_boxscore", return_value=box):
        res = nbadata.ingest_nba_date(conn, "2026-01-15")
    assert res["assets"] == 1, "one player carries an id, one does not"
    row = conn.execute("SELECT espn_id, headshot FROM player_assets "
                       "WHERE sport='nba' AND player='Jay Star'").fetchone()
    assert row["espn_id"] == "1629029"
    assert row["headshot"] == nbadata.HEADSHOT.format(pid="1629029")


def test_shared_schema_maps_scalpy_without_changing_it():
    """The adapter that lets NBA render on the shared seven pages: a pick
    is recommended (grade Play), a near-miss is a Pass wearing its gate
    failures as warnings, a skip vanishes, and edge keeps the shared
    meaning (model minus de-vigged fair)."""
    from engine.nba.pipeline import shared_recommendations

    good = _prop(player="Pick Guy", line=22.5, over=115, under=-135,
                 rate_val=23.2)
    thin = _prop(player="Skip Guy", games=2)
    props = [good, thin]
    lines = {("Pick Guy", "pts"): [
        {"book": "DK", "line": 22.5, "over_odds": 115, "under_odds": -135},
        {"book": "FanDuel", "line": 22.5, "over_odds": 110, "under_odds": -130}]}
    dates = {"Pick Guy": ["2026-01-15", "2026-01-13"]}
    recs = shared_recommendations(props, lines, dates)

    assert [r["player"] for r in recs] != []          # skip dropped
    assert all(r["player"] != "Skip Guy" for r in recs)
    r = next(x for x in recs if x["player"] == "Pick Guy")
    # Shared-schema essentials the pages read:
    for key in ("market_label", "hit_prob", "fair_prob", "edge", "grade",
                "recommended", "all_lines", "logs", "form", "headline"):
        assert key in r, key
    assert abs(r["edge"] - (r["hit_prob"] - r["fair_prob"])) < 1e-9
    assert len(r["all_lines"]) == 2                   # multi-book, for Scanner
    assert r["logs"][0]["date"] == "2026-01-15"       # real dates on logs
    if r["recommended"]:
        assert r["grade"] == "Play" and r["stake_units"] > 0
    else:
        assert r["grade"] == "Pass" and r["warnings"]


def test_shared_schema_near_miss_is_an_honest_pass():
    from engine.nba.pipeline import shared_recommendations, evaluate_prop
    # A fine player at a price with no value: evaluates, fails the gate.
    p = _prop(player="Near Guy", line=24.5, over=-125, under=-105,
              rate_val=24.0)
    kind = evaluate_prop(p)["kind"]
    recs = shared_recommendations([p], {}, {})
    if kind == "near_miss":
        r = recs[0]
        assert r["recommended"] is False and r["grade"] == "Pass"
        assert any("Approval gate" in w for w in r["warnings"])
    else:
        assert kind == "pick" and recs[0]["recommended"] is True


def test_gate_is_not_mathematically_closed():
    """REGRESSION (2026-07-29): the old pairing (clamp w=0.28, gate 3pts
    over break-even) made a pick impossible at standard juice — the largest
    clamped edge the model could produce was ~0.9pts over a −110 break-even
    against a 3pt requirement. The maximum achievable edge must exceed the
    requirement by a real margin, forever."""
    from engine.nba.prob import (CLAMP_W_DEFAULT, CLAMP_KILL_DIFF,
                                 GATE_EDGE_PTS)
    max_edge_vs_fair = CLAMP_W_DEFAULT * CLAMP_KILL_DIFF
    vig_at_110 = 0.024                      # break-even minus fair at −110
    window = max_edge_vs_fair - vig_at_110 - GATE_EDGE_PTS
    assert window >= 0.005, (max_edge_vs_fair, window)


def test_a_real_value_spot_produces_a_visible_pick():
    """Model 24.0 on a 22.5 line at +115 is genuine, in-bounds value — the
    gate must approve it, and its confidence must clear the site's default
    min-confidence slider (6.0), or the page built to show picks hides them.
    (23.2 until step AKK: on the skewed curve a night's points now ride, 24.0
    is the spot 23.2 was on the normal one — about a 54% over.)"""
    from engine.nba.pipeline import shared_recommendations
    p = _prop(player="Pick Guy", line=22.5, over=115, under=-135, rate_val=24.0)
    r = shared_recommendations([p], {}, {})[0]
    assert r["recommended"] is True and r["grade"] == "Play"
    assert r["confidence"] >= 7.0
    assert r["stake_units"] > 0


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
