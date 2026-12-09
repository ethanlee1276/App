"""H19: the Long Shots' claim read against what landed, and a haircut fitted on the days before each pick.

9 December 2026 (docs/AUDIT_2026-12_PLAN.md H19). The public record's NBA first-basket picks said 11.2% and landed
5.7% over 261; the Long Shots never pass through the main board's selection haircut. `python3 homecheck.py
longshots` (engine/longshotread). What is held here:
  * each pick's haircut is fitted on the picks of the days before its own only, none before BURN;
  * where the picks claim double what lands and the price sits between, the haircut prices them better and the picks
    still clearing the bar after it lose less: a hold; where the claim is honest, a no; few wins, "not proven yet";
  * the read writes nothing and is its own command.

Run directly: `python3 tests/test_the_long_shots_claim_is_read_against_what_landed.py`
"""
from __future__ import annotations

import datetime as dt
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import longshotread as LR  # noqa: E402
from engine.selectionfit import shift_prob  # noqa: E402


def _journal(rows):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE bets (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, sport TEXT, date TEXT, player TEXT, "
                 "market TEXT, side TEXT, line REAL, book TEXT, odds INTEGER, projection REAL, hit_prob REAL, edge REAL, "
                 "confidence REAL, grade TEXT, stake_units REAL, stake_dollars REAL, status TEXT DEFAULT 'open', "
                 "actual REAL, pnl_units REAL, pnl_dollars REAL, closing_line REAL, category TEXT DEFAULT 'main', "
                 "game_day TEXT, leg INTEGER)")
    for r in rows:
        conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, odds, hit_prob, stake_units, status, "
                     "pnl_units, category, game_day) VALUES (?,?,?,?,?, 'OVER', ?,?, 0.1, ?, ?, ?, ?)", r)
    return conn


def _picks(n, said_over_truth, seed, market="first_basket", sport="nba", category="longshot"):
    """Picks on n nights: the truth between 3% and 12%, our claim `said_over_truth` times it, the price a 25% margin on
    the truth, so the bar picks the ones our claim puts furthest above the price."""
    rnd = random.Random(seed)
    out = []
    day0 = dt.date(2026, 10, 21)
    for i in range(n):
        day = (day0 + dt.timedelta(days=i // 3)).isoformat()
        truth = rnd.uniform(0.03, 0.12)
        said = min(0.6, truth * said_over_truth * rnd.uniform(0.85, 1.15))
        price = min(0.9, truth * 1.25)
        dec = 1.0 / price
        odds = int(round((dec - 1.0) * 100))
        won = rnd.random() < truth
        units = 0.1 * (dec - 1.0) if won else -0.1
        out.append((f"{day}T12:{i % 60:02d}:00", sport, day, f"P{i}", market, odds, said, "won" if won else "lost",
                    units, category, day))
    return out


def test_each_haircut_is_fitted_on_the_days_before_only():
    rs = [{"sport": "nba", "market": "m", "day": f"2026-11-{1 + i // 10:02d}", "p": 0.2, "odds": 400,
           "won": i % 2 == 0, "units": 0.0, "stake": 0.1} for i in range(LR.BURN + 30)]
    got = LR.walk(rs)
    first = next(i for i, (_, s) in enumerate(got) if s is not None)
    before = [r for r in rs[:first] if r["day"] < rs[first]["day"]]
    assert len(before) >= LR.BURN and len([r for r in rs[:first - 1] if r["day"] < rs[first - 1]["day"]]) < LR.BURN
    assert got[first][1] == LR.fit([(r["p"], 1.0 if r["won"] else 0.0) for r in before])
    same_day = [s for r, s in got if r["day"] == rs[first]["day"]]
    assert len(set(same_day)) == 1, "a night's picks share the nights before them, never each other"
    assert all(s is None for _, s in got[:first])


def test_a_claim_twice_the_truth_is_found_and_an_honest_one_is_not():
    over = LR.report(_journal(_picks(900, 2.0, seed=5)))
    assert any(x.startswith("  nba first_basket THE TEST: holds") for x in over), over
    honest = LR.report(_journal(_picks(900, 1.0, seed=5)))
    assert any(x.startswith("  nba first_basket THE TEST: no") or "not proven yet" in x
               for x in honest if "THE TEST" in x), honest
    assert not any("THE TEST: holds" in x for x in honest), honest
    few = LR.report(_journal(_picks(80, 2.0, seed=5)))
    assert any("not proven yet" in x for x in few if "THE TEST" in x), few


def test_the_claim_landed_and_price_are_the_journals_own():
    conn = _journal(_picks(300, 2.0, seed=9) + _picks(40, 1.0, seed=2, category="main"))
    j = LR.judge(LR.rows(conn))
    raw = conn.execute("SELECT AVG(hit_prob), AVG(status='won'), COUNT(*), SUM(pnl_units) FROM bets "
                       "WHERE category='longshot'").fetchone()
    assert j["n"] == raw[2] == 300, "the Long Shots alone"
    assert abs(j["said"] - raw[0]) < 1e-9 and abs(j["landed"] - raw[1]) < 1e-9 and abs(j["units"] - raw[3]) < 1e-9
    assert j["z"] < -3, "a claim twice the truth lands well under it"
    assert j["shift"] < -0.3, "and the haircut learned on the earlier nights cuts it"
    assert abs(shift_prob(0.112, -0.735) - 0.057) < 0.002, "the record's 11.2% said to 5.7% landed is a -0.74 shift"


def test_its_own_command_and_read_only():
    assert "longshots" in homecheck.CHECKS and homecheck.CHECKS["longshots"][2] is False
    src = (ROOT / "engine" / "longshotread.py").read_text(encoding="utf-8")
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
