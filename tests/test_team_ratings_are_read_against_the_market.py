"""Opponent-adjusted team ratings are read against the market's spread and total (H18's first half).

9 December 2026, the December audit's section 8, method 8 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Team strength done
properly in each sport ... Each with opponent adjustment and recency, and checked against what already exists").
`python3 homecheck.py ratings` (engine/rateread). What is held here:
  * each game is predicted from the games before it only; a new season carries part of each rating;
  * the market's implied margin is minus the home side's spread; a row with no spread or total is left out of the
    judging, never filled;
  * where the market already knows the teams, the blend's weight sits near zero and is not clear of the market;
    where the market's number is blind to them, the weight rises and the blend is clear;
  * the read writes nothing, and is its own command on the results database, not part of `all`.

Run directly: `python3 tests/test_team_ratings_are_read_against_the_market.py`
"""
from __future__ import annotations

import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import rateread as RA  # noqa: E402


def _league(market="knows", seed=2, seasons=(2022, 2023, 2024, 2025), teams=20, rounds=30):
    rnd = random.Random(seed)
    names = [f"T{i}" for i in range(teams)]
    rows = []
    strength = {t: rnd.gauss(0, 6) for t in names}
    for s in seasons:
        strength = {t: 0.7 * v + rnd.gauss(0, 3) for t, v in strength.items()}
        day = 0
        for _r in range(rounds):
            order = names[:]
            rnd.shuffle(order)
            for i in range(0, teams, 2):
                h, a = order[i], order[i + 1]
                day += 1
                true = 2.5 + strength[h] - strength[a]
                margin = round(true + rnd.gauss(0, 10))
                total = round(210 + rnd.gauss(0, 15))
                hs, as_ = (total + margin) / 2, (total - margin) / 2
                spread = -(true + rnd.gauss(0, 1.0)) if market == "knows" else -2.5
                rows.append(("nba", s, f"{day:03d}", f"{s}-{day}", h, a, hs, as_, spread, 210.0,
                             None, None, None, None, None, f"{s}-01-01"))
    return rows


def _db(rows):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
                 "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
                 "wind REAL, extra TEXT, date TEXT)")
    conn.executemany("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    return conn


def test_a_game_is_predicted_from_the_games_before_it_only():
    gs = [{"season": 1, "home": "A", "away": "B", "margin": 10.0, "total": 200.0},
          {"season": 1, "home": "A", "away": "B", "margin": 10.0, "total": 200.0},
          {"season": 2, "home": "B", "away": "A", "margin": 0.0, "total": 200.0}]
    preds = RA.run(gs, 0.5)
    assert preds[0] == (0.0, 200.0), "the first game knows nothing"
    assert preds[1][0] > 0.0, "the second has learned A is better"
    carried = RA.run(gs, 0.5, carry=0.0)
    assert abs(carried[2][0] - RA.run(gs[:2], 0.5, carry=0.0)[1][0]) > 0 and abs(carried[2][0]) < abs(preds[2][0]) + 1e-9


def test_the_market_margin_is_minus_the_home_spread_and_missing_numbers_stay_missing():
    rows = _league()[:3]
    rows.append(("nba", 2025, "999", "x", "T1", "T2", 100.0, 90.0, None, 0.0, None, None, None, None, None,
                 "2025-02-01"))
    gs = RA.games(_db(rows), "nba")
    g0 = next(g for g in gs if g["game_id"] == rows[0][3])
    assert g0["mkt_margin"] == -rows[0][8] and g0["margin"] == rows[0][6] - rows[0][7]
    last = next(g for g in gs if g["game_id"] == "x")
    assert last["mkt_margin"] is None and last["mkt_total"] is None, "no spread, and a zero total, are not numbers"


def test_where_the_market_knows_the_teams_our_ratings_add_nothing():
    js = RA.judge(RA.games(_db(_league("knows")), "nba"), "margin")
    assert [j["season"] for j in js] == [2023, 2024, 2025]
    last = js[-1]
    assert last["market"] < last["ours"], last
    assert not (last["ci"] is not None and last["diff"] + last["ci"] < 0), last


def test_where_the_market_is_blind_to_them_the_blend_is_clear():
    js = RA.judge(RA.games(_db(_league("blind")), "nba"), "margin")
    last = js[-1]
    assert last["w"] > 0.3 and last["ours"] < last["market"], last
    assert last["diff"] + last["ci"] < 0, last


def test_the_report_and_its_command():
    lines = RA.report(_db(_league("blind")), sports=("nba",))
    assert lines[0].startswith("RATINGS (H18's first half") and "league-season reads" in lines[1], lines[:2]
    assert any(x.startswith("  nba margin 2025 (n ") for x in lines), lines
    assert RA.report(_db([]), sports=("nba",))[1] == "  0 of 0 league-season reads where the blend is clear of the market's own number"
    assert "ratings" in homecheck.CHECKS and homecheck.CHECKS["ratings"][2] is False
    src = (ROOT / "engine" / "rateread.py").read_text(encoding="utf-8")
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
