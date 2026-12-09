"""A basketball crew's past is read against the market's total, walk-forward (section 10's referee candidate).

9 December 2026 (docs/DATA_CANDIDATES_2026-12.md: "An NBA crew's foul rate moves free throws and the pace enough to
price", which needs a new fetch; refcheck.py asked the NFL and found no). `python3 homecheck.py crews`
(engine/crewread). What is held here:
  * each game's prediction uses only the nights before it: the league's recent level, and each official's excess
    over it shrunk by K, summed over the crew; an alternate listed with the crew is not on it;
  * where crews do move totals, the later half's error falls below the level's with a positive correlation crew
    against crew on the same night: a yes; where the market has it, a no, even while the whole league drifts over
    then under, and nothing is fetched;
  * a league with too few games says so; the read writes nothing, and is its own command, not part of `all`.

Run directly: `python3 tests/test_a_crews_past_is_read_against_the_total.py`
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
from engine import crewread as CW  # noqa: E402


def _db(effect=0.0, drift=0.0, n=900, seed=3):
    """Ten games a night; each official adds their share to a game's points when ``effect``; the whole league runs
    over, level, then under by ``drift`` across the three months."""
    rnd = random.Random(seed)
    refs = [f"Ref {i}" for i in range(30)]
    share = {r: rnd.gauss(0, 3) * effect for r in refs}
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
                 "home_score REAL, away_score REAL, spread REAL, total REAL, date TEXT)")
    conn.execute("CREATE TABLE game_officials (sport TEXT, game_id TEXT, date TEXT, name TEXT, role TEXT)")
    for i in range(n):
        day = (dt.date(2026, 10, 20) + dt.timedelta(days=i // 10)).isoformat()
        crew = rnd.sample(refs, 3)
        pts = 225 + sum(share[r] for r in crew) + drift * (1 - i // 300) + rnd.gauss(0, 14)
        conn.execute("INSERT INTO games VALUES ('nba', 2027, ?, ?, 'A', 'B', ?, ?, -2, 225, ?)",
                     (day, f"g{i}", pts / 2 + 1, pts / 2 - 1, day))
        for r in crew:
            conn.execute("INSERT INTO game_officials VALUES ('nba', ?, ?, ?, 'Referee')", (f"g{i}", day, r))
        conn.execute("INSERT INTO game_officials VALUES ('nba', ?, ?, 'Spare', 'Alternate')", (f"g{i}", day))
    return conn


def test_each_prediction_uses_only_the_days_before_it():
    gs = [{"day": "2026-11-01", "crew": ["A", "B"], "miss": 10.0},
          {"day": "2026-11-01", "crew": ["C", "D"], "miss": 2.0},
          {"day": "2026-11-02", "crew": ["A", "C"], "miss": -4.0}]
    got = CW.walk(gs, 1)
    assert got[0] == ("2026-11-01", 0.0, 0.0, 10.0), "the first night knows nothing"
    assert got[1] == ("2026-11-01", 0.0, 0.0, 2.0), "a game never sees a result from its own night"
    assert got[2] == ("2026-11-02", 6.0, 10.0 / 2 + 2.0 / 2, -4.0), \
        "the league's level from the night before; A's and C's excess, each shrunk by one, summed"


def test_an_alternate_is_not_on_the_crew():
    gs = CW.games(_db(n=20), "nba")
    assert gs and all(len(g["crew"]) == 3 and "Spare" not in g["crew"] for g in gs)


def test_a_crew_that_moves_totals_is_found_and_a_drifting_league_is_not():
    yes = CW.report(_db(effect=1.0), leagues=("nba",))
    assert any(x.startswith("  nba THE TEST: a crew's past predicts") for x in yes), yes
    no = CW.report(_db(effect=0.0, drift=6.0), leagues=("nba",))
    assert any(x.startswith("  nba THE TEST: no: the market's total has") for x in no), no
    few = CW.report(_db(n=50), leagues=("nba",))
    assert "too few to read" in few[-1], few


def test_its_own_command_and_read_only():
    assert "crews" in homecheck.CHECKS and homecheck.CHECKS["crews"][2] is False
    src = (ROOT / "engine" / "crewread.py").read_text(encoding="utf-8")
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
