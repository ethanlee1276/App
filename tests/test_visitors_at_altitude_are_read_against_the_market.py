"""NBA visitors at Denver and Utah are read against the market's number, beyond rest (section 10's altitude candidate).

9 December 2026 (docs/DATA_CANDIDATES_2026-12.md: "Denver's and Utah's altitude lowers visitors' second-half efficiency
in the NBA beyond rest", needing nothing new). `python3 homecheck.py altitude` (engine/altituderead). What is held here:
  * a visitor's miss is its points less the market's implied points, the spread read as the home side's number;
  * the market is the build tape's last price before the tip, never the game row's spread 0.0 and empty total, which
    are the basketball ingest's placeholders (corrected 10 December 2026: the first paste read no game at all);
  * a back-to-back is read off the league's own schedule in the table, and the effect is the rested visitors' alone;
  * the effect measured on the earlier seasons must hold, in sign and outside its interval, on the later ones;
    where the market already prices the altitude, it reads no effect and nothing is built;
  * the read writes nothing, and is its own command on the results database, not part of `all`.

Run directly: `python3 tests/test_visitors_at_altitude_are_read_against_the_market.py`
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
from engine import altituderead as AL  # noqa: E402


def _db(rows, tape=True):
    """The games filed as the basketball ingest files them, spread 0.0 and no total; each row's spread and total go
    on the build tape instead (``tape``), taken an hour before the tip, with a later price taken after it."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
                 "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
                 "wind REAL, extra TEXT, date TEXT)")
    conn.execute("CREATE TABLE odds_history (sport TEXT, taken_at TEXT, event_id TEXT, home TEXT, away TEXT, "
                 "player TEXT, market TEXT, book TEXT, line REAL, over_odds INTEGER, under_odds INTEGER, "
                 "commence_time TEXT)")
    for r in rows:
        r = list(r)
        day, home, away = r[2], r[4], r[5]
        ev, start = f"{day}-{away}@{home}", f"{day}T23:00:00Z"
        if tape:
            for player, market, line in ((home, "spread", r[8]), ("TOTAL", "total", r[9])):
                if line is None:
                    continue
                conn.execute("INSERT INTO odds_history VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                             ("nba", f"{day}T22:00:00Z", ev, home, away, player, market, "best", line, -110, -110,
                              start))
                conn.execute("INSERT INTO odds_history VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                             ("nba", f"{day}T23:40:00Z", ev, home, away, player, market, "best", line + 9, -110,
                              -110, start))
            r[8], r[9] = 0.0, None
        conn.execute("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", r)
    return conn


def _league(altitude_cost=0.0, seed=4, seasons=(2021, 2022, 2023, 2024, 2025, 2026)):
    rnd = random.Random(seed)
    teams = ["DEN", "UTAH", "BOS", "LAL", "MIA", "NYK", "PHX", "GSW"]
    rows = []
    for s in seasons:
        day = dt.date(s - 1, 10, 20)
        for k in range(160):
            day += dt.timedelta(days=1)
            h, a = rnd.sample(teams, 2)
            total, margin = 225.0, 3.0
            cost = altitude_cost if h in AL.ALTITUDE else 0.0
            away_pts = (total - margin) / 2 - cost + rnd.gauss(0, 9)
            home_pts = (total + margin) / 2 + rnd.gauss(0, 9)
            rows.append(("nba", s, day.isoformat(), f"{s}-{k}", h, a, home_pts, away_pts, -margin, total,
                         None, None, None, None, None, day.isoformat()))
    return rows


def test_a_visitors_miss_and_its_rest():
    rows = [("nba", 2026, "2026-12-01", "a", "BOS", "DEN", 110, 100, -4.0, 220.0, None, None, None, None, None,
             "2026-12-01"),
            ("nba", 2026, "2026-12-02", "b", "DEN", "BOS", 120, 105, -6.0, 225.0, None, None, None, None, None,
             "2026-12-02"),
            ("nba", 2026, "2026-12-03", "c", "MIA", "LAL", 99, 101, None, 210.0, None, None, None, None, None,
             "2026-12-03")]
    gs = {g["home"]: g for g in AL.games(_db(rows))}
    assert set(gs) == {"BOS", "DEN"}, "a game without a spread is left out, never filled"
    assert gs["BOS"]["miss_away"] == 100 - (220 - 4) / 2 and gs["BOS"]["b2b_away"] is False
    assert gs["DEN"]["miss_away"] == 105 - (225 - 6) / 2, "the spread is the home side's number"
    assert gs["DEN"]["b2b_away"] is True, "Boston played the night before"
    assert gs["DEN"]["miss_total"] == 225 - 225


def test_an_altitude_cost_holds_and_a_priced_one_reads_nothing():
    lines = AL.report(_db(_league(altitude_cost=4.0)))
    test = next(x for x in lines if x.startswith("  THE TEST:"))
    assert test.startswith("  THE TEST: holds"), lines
    lines = AL.report(_db(_league(altitude_cost=0.0)))
    test = next(x for x in lines if x.startswith("  THE TEST:"))
    assert "no effect in the earlier seasons" in test or "does not hold" in test, lines
    assert AL.report(_db([]))[-1] == ("  no nba game with a closing spread and total (the market is the build tape's "
                                      "closes (only the seasons the builds ran))")


def test_the_rows_placeholder_is_never_the_market():
    rows = _league(altitude_cost=4.0)
    assert AL.games(_db(rows, tape=False)) == [], "a row's spread 0.0 is no pick'em, its empty total no number"
    raw = sqlite3.connect(":memory:")
    raw.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
                "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
                "wind REAL, extra TEXT, date TEXT)")
    raw.execute("CREATE TABLE odds_history (sport TEXT, taken_at TEXT, event_id TEXT, home TEXT, away TEXT, "
                "player TEXT, market TEXT, book TEXT, line REAL, over_odds INTEGER, under_odds INTEGER, "
                "commence_time TEXT)")
    raw.executemany("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    assert AL.games(raw) == [], "even a row holding numbers is not the market for basketball: only the tape is"


def test_its_own_command_and_read_only():
    assert "altitude" in homecheck.CHECKS and homecheck.CHECKS["altitude"][2] is False
    src = (ROOT / "engine" / "altituderead.py").read_text(encoding="utf-8")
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
