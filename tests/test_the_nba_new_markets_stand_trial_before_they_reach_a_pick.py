"""The NBA's new markets stand trial before they reach a pick, a report or a parlay (14 December 2026).

The owner: "Add new markets like I've told u before ... Just make sure we are still selecting winning bets. The whole
point of our game reports is to give our winning bets and parlays". Field goals made and free throws made (stored by
both NBA ingests since 2026-10-20, never priced) and steals + blocks (the sum of two counts stored since 2026-10-13).
Pinned here:

  * the pull asks for the three on a game's pulls inside its last six hours only, as the doubles ride, behind the
    drop-and-retry guard, an unnamed refusal dropping them first; the NBA's credits a game stay twenty; a market whose
    test has failed is not asked for again;
  * a missing row is not a zero: the history reads the run of his newest boxes that stored each one, and steals +
    blocks only where both parts are on file;
  * each is priced as an exact count on the high-hold bar, and the Edge gate refuses it while it is on trial;
  * the build keeps their priced rows off the board's rows (every pick, report, parlay and Most Likely row is read off
    them) and hands them to the shadow book's gap log, which journals them unranked;
  * each is its own forward test (engine/livebar): 150 decided rows at the board's floor and under its price cap,
    their hit rate past their prices' break-even with the interval clear of zero; a pass admits it once every table
    downstream knows it (`livebar.WIRED`, all three since the night they were registered), a fail keeps it off and
    stops its pull;
  * a journaled steals + blocks settles off both parts of his box, and a game missing a part is not graded short.

Run directly: `python3 tests/test_the_nba_new_markets_stand_trial_before_they_reach_a_pick.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
os.environ.pop("QB_LIVE_BAR", None)

# The fitted models must not decide this file (see tests/test_nba.py).
from engine import calibrate as _cal, losspatterns as _lp, playerfit as _pf   # noqa: E402
_void = Path(tempfile.gettempdir()) / "qb-no-such-fit.json"
for _m in (_cal, _pf, _lp):
    _m.DEFAULT_PATH = _void
    _m._cache = {}

import nba_build                                                      # noqa: E402
from engine import db, hoops, ledger, likely, livebar as LB, oddsbudget  # noqa: E402
from engine import shadowbook as SH                                   # noqa: E402
from engine.nba import pipeline, prob                                 # noqa: E402
from engine.sources import oddsapi as oa                              # noqa: E402

TRIAL = ("fgm", "ftm", "stl_blk")
KEYS = {"player_field_goals": "fgm", "player_frees_made": "ftm", "player_blocks_steals": "stl_blk"}
# Tuesday 15 December 2026, 3 PM Eastern; the games tip at 7:30 PM Eastern.
NOW = dt.datetime(2026, 12, 15, 20, 0, tzinfo=dt.timezone.utc)
TIP = "2026-12-16T00:30:00Z"


def _fresh_store():
    p = Path(os.environ["QB_MODELS_DIR"]) / LB.STORE
    if p.exists():
        p.unlink()
    LB._CACHE.update(mtime=None, doc={})


def _kept(doc):
    """The forward tests' kept verdicts, as the settle pass's learner writes them."""
    _fresh_store()
    LB.save(doc)
    LB._CACHE.update(mtime=None, doc={})


def test_the_pull_asks_the_three_near_tip_only_behind_the_guard():
    assert hoops.TRIAL == TRIAL and oa.HOOPS_TRIAL_ODDS_TO_MARKET == KEYS
    cfg = oa.SPORT_CONFIG["nba"]
    assert cfg["late_props"] == KEYS
    assert not set(KEYS) & set(cfg["markets"]), "never on every pull: near tip only, as the doubles"
    assert set(KEYS) == oa.TRIAL_ODDS_KEYS and set(KEYS) <= oa.UNPROVEN_MARKETS
    assert "late_props" not in oa.SPORT_CONFIG["wnba"]
    assert oddsbudget.EVENT_CREDITS["nba"] == 20, "one near-tip pull a game; the month's plan stays as it was"
    _fresh_store()
    assert oa._late_props("nba", cfg) == KEYS
    # A market whose test failed is not bought again; the others still are.
    _kept({"nba:ftm": {"state": "fail", "words": "fails", "at": "2026-12-30"}})
    try:
        assert oa._late_props("nba", cfg) == {"player_field_goals": "fgm", "player_blocks_steals": "stl_blk"}
        assert LB.failed("nba", "ftm") and not LB.failed("nba", "fgm") and not LB.failed("nba", "pts")
    finally:
        _fresh_store()
    src = (ROOT / "engine" / "sources" / "oddsapi.py").read_text(encoding="utf-8")
    assert "late_keys = list(late_map) + list(late_props)" in src
    assert "ev_markets = markets + (late_keys if late_keys and starts_within(ev, LATE_HOURS) else [])" in src
    assert "for k, lines in parse_event_lines(payload, prop_map).items():" in src
    # The books' lines for the three parse as over/under props, beside a main market.
    payload = {"bookmakers": [{"key": "draftkings", "title": "DraftKings", "markets": [
        {"key": "player_blocks_steals", "outcomes": [
            {"name": "Over", "description": "Board Center", "price": -125, "point": 2.5},
            {"name": "Under", "description": "Board Center", "price": -105, "point": 2.5}]},
        {"key": "player_points", "outcomes": [
            {"name": "Over", "description": "Board Center", "price": -110, "point": 14.5},
            {"name": "Under", "description": "Board Center", "price": -110, "point": 14.5}]}]}]}
    got = oa.parse_event_lines(payload, {**cfg["markets"], **KEYS})
    name = oa.normalize_name("Board Center")
    assert (name, "stl_blk") in got and (name, "pts") in got
    ln = got[(name, "stl_blk")][0]
    assert (ln.line, ln.over_odds, ln.under_odds) == (2.5, -125, -105)
    assert (name, "stl_blk") not in oa.parse_event_lines(payload, cfg["markets"]), "the standing map never reads them"


def test_an_unnamed_refusal_drops_the_three_first_and_never_the_doubles():
    asked = []

    def fake(url, name, ttl=300, cache_only=False):
        markets = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["markets"][0].split(",")
        asked.append(markets)
        if set(markets) & set(KEYS):
            raise oa.OddsAPIError("Odds API HTTP 422: INVALID_MARKET")
        return {}, None
    real, oa._request = oa._request, fake
    before = set(oa.REJECTED_MARKETS)
    cfg = oa.SPORT_CONFIG["nba"]
    try:
        oa.fetch_event_odds("evt", api_key="k", sport="nba",
                            markets=list(cfg["markets"]) + list(cfg["late"]) + list(KEYS))
    finally:
        oa._request = real
        oa.REJECTED_MARKETS.clear()
        oa.REJECTED_MARKETS.update(before)
    assert len(asked) == 2, asked
    assert not set(KEYS) & set(asked[1])
    assert set(cfg["late"]) <= set(asked[1]) and set(cfg["markets"]) <= set(asked[1]), \
        "the doubles and every standing market stay"


def test_a_refused_field_goals_key_is_remembered_under_its_league():
    """"player_field_goals" is the NBA's field goals made and the NFL kickers' field goals: one league's refusal must
    never cost the other its market, nor an NFL refusal drop the NBA's trial keys first."""
    asked = []

    def fake_nba(url, name, ttl=300, cache_only=False):
        markets = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["markets"][0].split(",")
        asked.append(("nba", markets))
        if "player_field_goals" in markets:
            raise oa.OddsAPIError("Odds API HTTP 422: invalid market player_field_goals")
        return {}, None

    def fake_ok(url, name, ttl=300, cache_only=False):
        markets = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["markets"][0].split(",")
        asked.append(("ok", markets))
        return {}, None
    real = oa._request
    before = set(oa.REJECTED_MARKETS)
    nba = list(oa.SPORT_CONFIG["nba"]["markets"]) + list(KEYS)
    nfl = list(oa.SPORT_CONFIG["nfl"]["markets"])
    assert "player_field_goals" in nfl, "the NFL kickers' field goals ride every NFL pull"
    try:
        oa._request = fake_nba
        oa.fetch_event_odds("evt", api_key="k", sport="nba", markets=nba)
        assert "nba:player_field_goals" in oa.REJECTED_MARKETS and "player_field_goals" not in oa.REJECTED_MARKETS
        oa._request = fake_ok
        oa.fetch_event_odds("evt", api_key="k", sport="nfl", markets=nfl)
        assert "player_field_goals" in asked[-1][1], "the NFL still asks for its kickers' field goals"
        oa.fetch_event_odds("evt", api_key="k", sport="nba", markets=nba)
        assert "player_field_goals" not in asked[-1][1] and "player_frees_made" in asked[-1][1], \
            "the NBA does not ask again, and keeps its other trial keys"
        # The other way round: an NFL refusal, remembered as it always was, never touches the NBA's request.
        oa.REJECTED_MARKETS.clear()
        oa.REJECTED_MARKETS.update(before | {"player_field_goals"})
        oa.fetch_event_odds("evt", api_key="k", sport="nba", markets=nba)
        assert "player_field_goals" in asked[-1][1]
    finally:
        oa._request = real
        oa.REJECTED_MARKETS.clear()
        oa.REJECTED_MARKETS.update(before)


def _rows(player, games, team="BOS"):
    """``games`` newest LAST: (minutes, {stat: value}) per game."""
    out = []
    for i, (mn, stats) in enumerate(games):
        day = f"2026-11-{i + 1:02d}"
        for market, v in {"min": mn, "pts": 20, "reb": 5, "ast": 4, "fg3m": 2, **stats}.items():
            out.append({"sport": "nba", "season": 2026, "period": day, "game_id": f"g{i}",
                        "player": player, "team": team, "opponent": "NYK",
                        "position": "S", "home": 1, "market": market, "value": float(v)})
    return out


def test_a_missing_row_is_not_a_zero_and_a_sum_needs_both_parts():
    conn = db.connect(":memory:")
    # Five games: the shots stored for the newest three, steals for the newest four, blocks for the newest two.
    db.upsert_player_logs(conn, _rows("Guard One", [
        (30, {}),
        (31, {"stl": 1}),
        (32, {"stl": 2, "fgm": 6, "ftm": 2}),
        (33, {"stl": 0, "blk": 1, "fgm": 8, "ftm": 4}),
        (34, {"stl": 3, "blk": 2, "fgm": 7, "ftm": 0})]))
    conn.commit()
    g = nba_build.player_history(conn, {"BOS"})["Guard One"]
    assert g["minutes"] == [34.0, 33.0, 32.0, 31.0, 30.0]
    assert g["fgm"] == [7.0, 8.0, 6.0] and g["ftm"] == [0.0, 4.0, 2.0]
    assert g["stl_blk"] == [5.0, 1.0], "steals + blocks only where both are on file"
    assert g["stl"] == [3.0, 0.0, 2.0, 1.0] and g["blk"] == [2.0, 1.0], "the counts read as before"
    assert g["pts"] == [20.0] * 5
    assert nba_build.slate_markets("nba")[-3:] == TRIAL
    assert not set(TRIAL) & set(nba_build.slate_markets("wnba")) and not set(TRIAL) & set(nba_build.slate_markets("cbb"))
    assert not set(TRIAL) & set(hoops.SUMS), "the season tile and the rank walk read SUMS, a missing part as a zero"


def _prop(market, values, minutes=None, **kw):
    games = len(values)
    p = {"player": "Guard One", "team": "BOS", "opponent": "NYK", "market": market,
         "line": 1.5, "over_odds": -110, "under_odds": -110, "book": "DraftKings",
         "minutes": minutes or [32.0] * games, "values": values,
         "is_starter": True, "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_each_is_priced_as_a_count_and_the_edge_gate_holds_it_on_trial():
    assert set(TRIAL) <= prob.DISCRETE and set(TRIAL) <= set(pipeline.HIGH_HOLD_MARKETS)
    assert {pipeline.MARKET_LABELS[m] for m in TRIAL} == {"Field Goals Made", "Free Throws Made", "Steals+Blocks"}
    assert all(m in hoops.NBA.sd_cv and m in prob.SD_CV for m in TRIAL)
    import math
    # Near the Poisson floor at a typical line: steals + blocks at a mean of two is exactly Poisson.
    assert prob.p_over("stl_blk", 2.0, 1.5) == round(1 - 3 * math.exp(-2.0), 4)
    assert prob.p_over("fgm", 7.0, 8.5) < 0.5 < prob.p_over("fgm", 7.0, 5.5)
    _fresh_store()
    # Two a game against a line of 1.5 at -110 both ways: priced, and the trial is among its refusals. (On the Edge
    # board a high-hold count clears its bar only on a low-hold price: the disagreement cap, twelve points, clamped at
    # 0.45, leaves 5.4 points over the market's chance against a bar of four over break-even. A market that passes
    # its test reaches a reader through Most Likely and the tickets, as steals and blocks do.)
    r = pipeline.evaluate_prop(_prop("stl_blk", [2.0] * 15, line=1.5))
    assert r["kind"] == "near_miss" and pipeline.ON_TRIAL in r["fails"], r
    # The same prop once its own test has passed and the tables downstream know it (`LB.WIRED`): the trial is the
    # one refusal that leaves. Passed but not wired, it waits.
    _kept({"nba:stl_blk": {"state": "pass", "words": "passes", "at": "2026-12-30"}})
    keep_wired = LB.WIRED
    try:
        assert LB.WIRED == LB.TRIAL, "all three wired the night they were registered"
        LB.WIRED = frozenset()
        assert LB.admitted("nba", "stl_blk") and LB.on_trial("nba", "stl_blk"), "passed, not wired: held"
        LB.WIRED = keep_wired
        assert not LB.on_trial("nba", "stl_blk") and LB.on_trial("nba", "fgm")
        r2 = pipeline.evaluate_prop(_prop("stl_blk", [2.0] * 15, line=1.5))
        assert r2["p_final"] == r["p_final"], "the trial never moves a number"
        assert set(r["fails"]) - set(r2.get("fails") or []) == {pipeline.ON_TRIAL}, (r, r2)
        assert pipeline.ON_TRIAL not in (r2.get("fails") or []), r2
        os.environ[LB.SWITCH] = "off"
        try:
            assert LB.on_trial("nba", "stl_blk"), "with the switch off nothing is admitted"
        finally:
            os.environ.pop(LB.SWITCH, None)
    finally:
        LB.WIRED = keep_wired
        _fresh_store()
    # A market that was never on trial is never held by it.
    assert not LB.on_trial("nba", "pts") and not LB.on_trial("nba", "stl") and not LB.on_trial("wnba", "fgm")


def test_the_build_prices_them_apart_and_hands_them_to_the_gap_log():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    taken = src.index('trial_props = [p for p in props if _on_trial(args.league, p.get("market"))]')
    left = src.index('props = [p for p in props if not _on_trial(args.league, p.get("market"))]')
    audit = src.index("out[\"menu_audit\"] = menu_audit(")
    slate = src.index("picks_result = run_nba_slate(props, tune=tune, meta={")
    rows = src.index("recs = shared_recommendations(props, lines_map, dates_map,")
    apart = src.index("trial_rows = shared_recommendations(trial_props, lines_map, dates_map, tune=tune,")
    board = src.index('out["recommendations"] = recs')
    ml = src.index('out.get("recommendations") or [], sport=args.league,')
    # Off the list before the menu audit, the slate (its picks, census and counts) and the board's rows read it;
    # priced on their own after the board's rows, into a list the board never carries.
    assert taken < left < audit < slate < rows < apart and rows < board < ml
    block = src[apart:src.index("except Exception as _tx:", apart)]
    assert "out[" not in block and "recs" not in block, "the trial pass writes nothing the board carries"
    assert "trial_rows: list = []" in src[:taken] and "trial_props: list = []" in src[:taken], \
        "named on every path before the journal reads them"
    assert "_shadow.journal(dict(out, trial_rows=trial_rows), args.league, args.date)" in src
    # Nothing the page counts moves: a market asked near tip only is not "built" or "without a price" all day.
    assert 'out["counts"]["props_built"] = sum(1 for pr in slate.props if pr.market not in _TRIAL)' in src
    assert "if prop.market not in _TRIAL:\n                    census[\"no_real_price\"] += 1" in src
    osrc = (ROOT / "engine" / "sources" / "oddsapi.py").read_text(encoding="utf-8")
    assert "elif prop.market not in late_prop_markets:" in osrc, "never a name miss for a market asked near tip only"


def test_a_trial_prop_never_moves_the_boards_own_slate():
    """The same slate with and without a market on trial beside it: the board's picks, near misses, census and
    counts are the board's alone (the build takes the trial props off first; this is what that buys)."""
    import json
    base = [_prop("pts", [24.0] * 15, line=19.5), _prop("reb", [9.0] * 15, line=6.5)]
    trial = [_prop("stl_blk", [2.0] * 15, line=1.5), _prop("fgm", [7.0] * 15, line=6.5)]
    _fresh_store()
    alone = pipeline.run_nba_slate([dict(p) for p in base])
    from engine.livebar import on_trial
    kept = [p for p in base + trial if not on_trial("nba", p["market"])]
    after = pipeline.run_nba_slate([dict(p) for p in kept])
    strip = lambda r: json.dumps({k: r.get(k) for k in ("picks", "near_misses", "counts", "gate_census")},
                                 sort_keys=True, default=str)
    assert strip(alone) == strip(after)
    rows = pipeline.shared_recommendations([dict(p) for p in trial])
    assert {r["market"] for r in rows} == {"stl_blk", "fgm"}
    assert all(r["grade"] == "Pass" and any(pipeline.ON_TRIAL in w for w in r["warnings"]) for r in rows), rows


def _rec(player, market, side="OVER", hit=0.62, fc=0.55, line=2.5, odds=-120, book="draftkings"):
    return {"player": player, "team": "BOS", "market": market, "side": side, "line": line, "book": book,
            "odds": odds, "hit_prob": hit, "fair_consensus": fc, "consensus_books": 5, "fair_prob": None,
            "has_market": True, "game_date": "2026-12-15", "kickoff": TIP, "projection": 3.4}


class _Sandbox:
    """The journal and the shadow book in a temp folder."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.keep_db = ledger.DEFAULT_DB
        self.keep_env = {k: os.environ.pop(k, None) for k in (SH.SWITCH, SH.PATH_ENV)}
        ledger.DEFAULT_DB = Path(self.dir.name) / "ledger.db"
        _fresh_store()
        return self

    def __exit__(self, *exc):
        ledger.DEFAULT_DB = self.keep_db
        for k, v in self.keep_env.items():
            if v is not None:
                os.environ[k] = v
        self.dir.cleanup()


def test_the_gap_log_journals_the_trial_rows_unranked():
    result = {"sport": "nba", "date": "2026-12-15", "games": [], "most_likely": [], "likely_board": {"rows": []},
              "recommendations": [],
              "trial_rows": [_rec("Board Center", "stl_blk"), _rec("Shooting Guard", "fgm", side="UNDER", line=7.5,
                                                                    hit=0.60, fc=0.45)]}
    with _Sandbox():
        got = {g["row"]["player"]: g for g in SH.gap_rows(result, "nba", now=NOW)}
        assert set(got) == {"Board Center", "Shooting Guard"}
        assert all(g["status"] == SH.UNRANKED for g in got.values()), "never measured, so the rank bar refuses them"
        assert SH.journal(result, "nba", now=NOW)["gap"] == 2
        sconn = SH.connect()
        rows = {r["market"]: r for r in sconn.execute("SELECT * FROM bets WHERE category='gap'")}
        assert set(rows) == {"stl_blk", "fgm"} and rows["stl_blk"]["evidence"] == SH.UNRANKED
        sconn.close()
        # The same rows on the board's own list are not journaled twice.
        assert SH.journal(dict(result, recommendations=result["trial_rows"]), "nba", now=NOW)["gap"] == 0


def _book():
    return ledger.connect(Path(tempfile.mkdtemp()) / "shadow.db")


def _row(conn, i, market, status, *, date="2026-12-16", odds=-110, ours=0.60, evidence="unranked"):
    conn.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, "
                 "stake_units, stake_dollars, status, category, evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (date, "2026-12-16T15:00:00", "nba", date, f"Player {market} {i}", market, "OVER", 2.5,
                  "DraftKings", odds, ours, 1.0, 0.0, status, "gap", evidence))


def test_each_market_is_its_own_forward_test_from_the_fifteenth():
    for m in TRIAL:
        assert LB.REGISTERED[("nba", m)] == LB.TRIAL_SINCE == "2026-12-15"
    assert LB.REGISTERED[("cbb", "pts")] == "2026-12-10", "H24's first registration stands"
    c = _book()
    # Steals + blocks: 150 decided rows at -110, 100 won (66.7% against 52.4% to break even): a pass.
    for i in range(100):
        _row(c, i, "stl_blk", "won")
    for i in range(100, 150):
        _row(c, i, "stl_blk", "lost")
    # Field goals made: 150 decided, 75 won: a fail.
    for i in range(150):
        _row(c, i, "fgm", "won" if i % 2 else "lost")
    # Free throws made: 40 decided rows, and older rows before the registered day that do not count.
    for i in range(40):
        _row(c, i, "ftm", "won")
    for i in range(40, 200):
        _row(c, i, "ftm", "won", date="2026-12-14")
    c.commit()
    _fresh_store()
    try:
        kept = LB.refresh(c, today="2026-12-31")
        assert kept["nba:stl_blk"]["state"] == "pass", kept["nba:stl_blk"]
        assert kept["nba:fgm"]["state"] == "fail", kept["nba:fgm"]
        assert kept["nba:ftm"]["state"] == "waiting" and "40 of 150" in kept["nba:ftm"]["words"], kept["nba:ftm"]
        LB._CACHE.update(mtime=None, doc={})
        assert LB.failed("nba", "fgm") and oa._late_props("nba", oa.SPORT_CONFIG["nba"]) == {
            "player_frees_made": "ftm", "player_blocks_steals": "stl_blk"}
        # Wired (all three are): the pass admits, the fail never does, the one still waiting stays on trial.
        assert not LB.on_trial("nba", "stl_blk") and LB.on_trial("nba", "fgm") and LB.on_trial("nba", "ftm")
        assert likely.rankable("stl_blk", "nba") and not likely.rankable("fgm", "nba")
        lines = "\n".join(LB.report(c))
        assert "H24 nba stl_blk (rows from 2026-12-15): pass" in lines and "H24 nba fgm (rows from 2026-12-15): fail" in lines
        assert "held: not yet wired" not in lines
        # A pass before the wiring waits, and says so on the read.
        keep_wired, LB.WIRED = LB.WIRED, frozenset()
        try:
            assert LB.on_trial("nba", "stl_blk"), "a pass waits for the wiring (LB.WIRED)"
            assert "held: not yet wired" in "\n".join(LB.report(c))
        finally:
            LB.WIRED = keep_wired
    finally:
        _fresh_store()


def test_a_journaled_steals_blocks_settles_off_both_parts():
    assert ledger.DERIVED_MARKETS[("nba", "stl_blk")] == ("stl", "blk")
    hist = db.connect(":memory:")
    db.upsert_player_logs(hist, [
        {"sport": "nba", "season": 2026, "period": "2026-12-15", "game_id": "g1", "player": "Board Center",
         "team": "BOS", "opponent": "NYK", "position": "S", "home": 1, "market": m, "value": v}
        for m, v in (("min", 33.0), ("stl", 2.0), ("blk", 1.0))] + [
        {"sport": "nba", "season": 2026, "period": "2026-12-15", "game_id": "g1", "player": "Half Box",
         "team": "BOS", "opponent": "NYK", "position": "S", "home": 1, "market": m, "value": v}
        for m, v in (("min", 30.0), ("stl", 3.0))])
    hist.commit()
    where, wargs = "sport=? AND period=?", ["nba", "2026-12-15"]
    got = ledger._derived_rows(hist, {"sport": "nba", "market": "stl_blk", "player": "Board Center"}, where, wargs)
    assert [r["value"] for r in got] == [3.0]
    assert ledger._derived_rows(hist, {"sport": "nba", "market": "stl_blk", "player": "Half Box"}, where, wargs) == [], \
        "a game missing a part is not graded short"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
