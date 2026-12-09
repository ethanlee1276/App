"""Each stat's stabilisation point is fitted on earlier seasons and judged on the next (H11's first half).

9 December 2026, the December audit's section 8, method 1 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Empirical-Bayes /
hierarchical shrinkage. Shrink player rates toward position, role and team priors, using each stat's measured
stabilisation point"). `python3 homecheck.py shrink` (engine/shrinkread). What is held here:
  * a player-game is predicted from his earlier games of the same season only, shrunk toward his position's mean of
    the season before (the league's where his position has none);
  * K is chosen on the seasons before the one judged, never on it; a noisy stat earns a larger K than a steady one;
  * weeks sort as numbers ("10" after "9"), dates as dates;
  * the read writes nothing, and is its own command on the results database, not part of `all`.

Run directly: `python3 tests/test_each_stats_stabilisation_point_is_read.py`
"""
from __future__ import annotations

import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import shrinkread as SH  # noqa: E402


def _db(rows):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL, "
                 "PRIMARY KEY (sport, season, period, game_id, player, market))")
    conn.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    return conn


def _league(seed=7, noise=6.0, spread=1.0, seasons=(2023, 2024, 2025), players=60, games=16):
    """Players whose true rates sit close to their position's (spread) and whose games are noisy (noise): the
    position's mean should earn real weight for a while."""
    rnd = random.Random(seed)
    rows = []
    for s in seasons:
        for i in range(players):
            pos = "WR" if i % 2 else "RB"
            true = (8.0 if pos == "WR" else 4.0) + rnd.gauss(0, spread)
            for w in range(1, games + 1):
                rows.append(("nfl", s, str(w), f"{s}-{w}-{i // 2}", f"P{i}", "T", "O", pos, 1, "receptions",
                             max(0.0, true + rnd.gauss(0, noise))))
    return rows


def test_weeks_sort_as_numbers_and_games_bucket_by_count():
    assert sorted(["10", "9", "1"], key=SH.period_key) == ["1", "9", "10"]
    assert sorted(["2026-01-03", "2025-12-30"], key=SH.period_key) == ["2025-12-30", "2026-01-03"]
    assert SH.bucket(1) == "1-3" and SH.bucket(3) == "1-3" and SH.bucket(4) == "4-10" and SH.bucket(11) == "11+"


def test_a_noisy_stat_shrinks_and_the_fit_never_sees_the_season_it_judges():
    conn = _db(_league())
    acc = SH.walk(conn, "nfl")
    js = SH.judge(acc, "receptions")
    assert [j["season"] for j in js] == [2025], "2023 has no prior season; 2024's prior is 2023 but nothing to fit on"
    j = js[0]
    assert j["K"] >= 3, j
    assert j["shrunk"] < j["raw"], j
    first, late = j["by"]["1-3"], j["by"]["11+"]
    assert (first[0] - first[1]) / first[0] > (late[0] - late[1]) / late[0], "the shrink matters most early"
    # the fit for 2025 used only 2024's player-games (2023's have no prior): perturbing 2025 cannot move its K
    rows = [r if r[1] != 2025 else r[:10] + (r[10] * 3.0,) for r in _league()]
    assert SH.judge(SH.walk(_db(rows), "nfl"), "receptions")[0]["K"] == j["K"]


def test_a_steady_stat_earns_a_small_k():
    steady = _league(noise=0.3, spread=3.0)
    k_steady = SH.judge(SH.walk(_db(steady), "nfl"), "receptions")[0]["K"]
    k_noisy = SH.judge(SH.walk(_db(_league()), "nfl"), "receptions")[0]["K"]
    assert k_steady < k_noisy, (k_steady, k_noisy)


def test_a_position_with_no_prior_takes_the_leagues():
    rows = _league(seasons=(2024, 2025))
    rows = [r[:7] + ("TE" if r[1] == 2025 and r[4] == "P1" else r[7],) + r[8:] for r in rows]
    pri = SH.priors(_db(rows), "nfl", 2025)
    assert ("receptions", 2024, "TE") not in pri and ("receptions", 2024, "") in pri
    acc = SH.walk(_db(rows), "nfl")
    assert sum(c for (m, s, b, k), (e, c) in acc.items() if s == 2025 and k == 0) == 60 * 15, "every player read"


def test_the_report_and_its_command():
    lines = SH.report(_db(_league()), sports=("nfl",))
    assert lines[0].startswith("SHRINK (H11's first half") and "market(s) better shrunk" in lines[1], lines[:2]
    assert any(x.startswith("  nfl receptions: stabilises at K") for x in lines), lines
    assert SH.report(_db([]), sports=("nfl",))[1] == "  0 market(s) better shrunk in every judged season, 0 not"
    assert "shrink" in homecheck.CHECKS and homecheck.CHECKS["shrink"][2] is False
    src = (ROOT / "engine" / "shrinkread.py").read_text(encoding="utf-8")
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
