"""The Sim Game's own chance at a pick's line is read against ours, held out by date (H13's first half).

9 December 2026, the December audit's section 8, method 3 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Script-conditional
props: P(over) = the sum over scripts of P(over | script) × P(script), with the scripts taken from the sims").
`python3 homecheck.py scripts` (engine/scriptread). What is held here:
  * the sim's chance at a line is read off its kept p10/p50/p90 by straight lines, carried past the ends and kept off
    0 and 1; a range with no width is a step; an under takes the share at or under the line;
  * each decided over/under pick finds its game's sim by day and club, and falls in its league's script-moved group
    or the control;
  * the weight is fitted on history and judged forward; a group passes only at FORWARD_N with its interval clear;
  * the read writes nothing, and is its own command, not part of `all`.

Run directly: `python3 tests/test_the_sims_own_chance_is_read_against_ours.py`
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger  # noqa: E402
from engine import scriptread as SR  # noqa: E402


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def test_the_sims_chance_is_read_off_its_three_quantiles():
    q = {"p10": 2, "p50": 5, "p90": 9}
    assert close(SR.sim_cdf(q, 2), 0.10) and close(SR.sim_cdf(q, 5), 0.50) and close(SR.sim_cdf(q, 9), 0.90)
    assert close(SR.sim_cdf(q, 3.5), 0.30), "halfway from p10 to p50"
    assert close(SR.sim_cdf(q, 7), 0.70), "halfway from p50 to p90"
    assert close(SR.sim_cdf(q, 1.5), 0.10 - 0.5 * 0.4 / 3), "past p10 at the first segment's slope"
    assert SR.sim_cdf(q, -50) == SR.SIM_LO and SR.sim_cdf(q, 500) == SR.SIM_HI, "kept off 0 and 1"
    # an over takes the share above the line, an under the share at or under it
    assert close(SR.sim_chance(q, 6.5, "OVER"), 1 - (0.5 + 0.4 * 1.5 / 4))
    assert close(SR.sim_chance(q, 6.5, "under"), 0.5 + 0.4 * 1.5 / 4)
    # no width: a step at the point
    flat = {"p10": 0, "p50": 0, "p90": 0}
    assert close(SR.sim_chance(flat, 0.5, "UNDER"), SR.SIM_HI) and close(SR.sim_chance(flat, 0.5, "OVER"), SR.SIM_LO)
    # a tie between two quantiles: the step's middle
    assert close(SR.sim_cdf({"p10": 1, "p50": 1, "p90": 3}, 1), 0.30)
    # missing or out of order: nothing
    assert SR.sim_cdf({"p10": 5, "p50": 2, "p90": 9}, 3) is None and SR.sim_chance({"p50": 3}, 2.5, "OVER") is None
    assert SR.sim_chance(q, None, "OVER") is None


def test_each_market_falls_in_its_leagues_group():
    assert SR.group("nfl", "rush_yds") == "script" and SR.group("cfb", "receptions") == "script"
    assert SR.group("nba", "reb") == "script" and SR.group("nba", "stl") == "other"
    assert SR.group("nhl", "sog") == "script" and SR.group("mlb", "strikeouts") == "other"
    assert SR.group("NFL", "anytime_td") == "other"


def _sims(base: Path):
    d = base / "nba"
    d.mkdir(parents=True)
    doc = {"sim": {"away": "BOS", "home": "SAS", "players": [
        {"name": "Derrick White", "side": "away", "lines": {"ast": {"p10": 2, "p50": 5, "p90": 8}}},
        {"name": "Stephon Castle", "side": "home", "lines": {"stl": {"p10": 0, "p50": 1, "p90": 2}}}]}}
    with gzip.open(d / "2026-12-07_BOS_SAS.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(doc, fh)


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    rows = [
        ("Derrick White", "BOS", "ast", "OVER", 4.5, -120, 0.58, 0.55, "won", "likely"),
        ("Stephon Castle", "SAS", "stl", "UNDER", 1.5, -160, 0.66, 0.62, "lost", "board"),
        ("Jalen Brunson", "NYK", "pts", "OVER", 25.5, -110, 0.55, 0.52, "won", "report"),   # no sim kept
        ("Derrick White", "BOS", "reb", "OVER", 3.5, -110, 0.55, 0.52, "push", "likely"),   # a push: not decided
    ]
    for who, team, market, side, line, odds, hp, fc, status, cat in rows:
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, team, market, side, line, book, odds, hit_prob, "
            "fair_consensus, stake_units, status, pnl_units, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-07T15:00", "nba", "2026-12-07", "2026-12-07", who, team, market, side, line, "FanDuel", odds,
             hp, fc, 1.0, status, 0.0, cat))
    conn.commit()
    return conn


def test_each_decided_pick_finds_its_sim_and_its_group():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "sims"
        _sims(base)
        conn = _journal(d)
        rows = {r["market"]: r for r in SR.rows(conn, __import__("engine.simsignature", fromlist=["Sims"]).Sims(base))}
        assert set(rows) == {"ast", "stl"}, "no sim for Brunson's game; a push is not decided"
        ast, stl = rows["ast"], rows["stl"]
        assert ast["key"] == ("nba", "script") and stl["key"] == ("nba", "other")
        assert close(ast["sim"], 1 - (0.10 + 0.40 * 2.5 / 3)) and ast["won"] is True and close(ast["ours"], 0.58)
        assert close(stl["sim"], 0.5 + 0.4 * 0.5) and stl["won"] is False and close(stl["fair"], 0.38)
        lines = SR.report(conn, base)
        assert lines[0].startswith("SCRIPTS (H13's first half") and "2 decided over/under picks" in lines[1], lines[:2]
        assert any("THE TEST" in x and "0 passed, 0 failed, 0 waiting" in x for x in lines), lines
        conn.close()


def _rows(n, day, won_every=2, ours=0.6, sim=0.7):
    return [{"key": ("nba", "script"), "sport": "nba", "market": "reb", "day": day, "won": i % won_every == 0,
             "ours": ours, "sim": sim, "fair": None, "close": None} for i in range(n)]


def test_the_weight_is_fitted_on_history_and_judged_forward():
    # Half the picks win: our 0.6 is nearer than the sim's 0.7, and a stack at w = 1 is ours alone
    hist = _rows(200, "2026-11-20")
    w, single = SR.fit(hist)
    assert single == "ours" and w == 1.0
    j = SR.judge(_rows(SR.FORWARD_N, "2026-12-10"), w, single)
    state, words = SR.verdict(j)
    assert state == "fail" and close(j["diff"], 0.0), (state, j)
    assert SR.verdict(SR.judge(_rows(10, "2026-12-10"), w, single))[0] == "waiting"
    # where the sim's chance is the better one forward, a stack between them passes once its interval clears zero
    sharp = [dict(r, ours=0.5, sim=0.8, won=True) for r in _rows(400, "2026-11-20")]
    w, single = SR.fit(sharp)
    assert single == "sim" and w == 0.0
    mixed = [dict(r, ours=0.9, sim=0.6, won=(i % 3 != 0)) for i, r in enumerate(_rows(600, "2026-11-20"))]
    w, single = SR.fit(mixed)
    assert 0.0 < w < 1.0, w
    # (a stack worth .009 a pick against the sim alone needs about four times FORWARD_N to clear its interval)
    fwd = [dict(r, ours=0.9, sim=0.6, won=(i % 3 != 0)) for i, r in enumerate(_rows(4 * SR.FORWARD_N, "2026-12-10"))]
    assert SR.verdict(SR.judge(fwd, w, single))[0] == "pass"


def test_it_is_its_own_command_and_writes_nothing():
    assert "scripts" in homecheck.CHECKS and homecheck.CHECKS["scripts"][2] is False
    src = (ROOT / "engine" / "scriptread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", "open(", ".commit("):
        assert word not in src, word


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
