"""How far basketball's finals land from their closing lines is measured for the sims (engine/simclose): the margin's
and the total's spread and tails off every game the tape has a close for, at most once a day, on the heartbeat beside
the league's sim pass (the sim audit's 2f waits on this number)."""
import datetime as dt
import os
import random
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import simclose as SC                                  # noqa: E402
from engine.seasons import season_of                               # noqa: E402


def _db(n=400, sd=12.5, tsd=18.0, seed=7):
    rng = random.Random(seed)
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, home TEXT, away TEXT, "
                  "home_score REAL, away_score REAL)")
    conn.execute("CREATE TABLE odds_history (sport TEXT, taken_at TEXT, event_id TEXT, home TEXT, away TEXT, "
                  "player TEXT, market TEXT, book TEXT, line REAL, over_odds INTEGER, under_odds INTEGER, "
                  "commence_time TEXT)")
    start = dt.date(2025, 10, 22)
    for i in range(n):
        day = (start + dt.timedelta(days=i // 6)).isoformat()
        home, away = f"H{i % 30}", f"A{i % 29}"
        spread = rng.choice([-9.5, -6.5, -3.5, -1.5, 2.5, 4.5, 7.5])     # the home side's number
        total = rng.choice([218.5, 224.5, 231.5])
        margin = -spread + rng.gauss(0, sd)
        tot = total + rng.gauss(0, tsd)
        hs, as_ = round((tot + margin) / 2), round((tot - margin) / 2)
        conn.execute("INSERT INTO games VALUES ('nba', ?, ?, ?, ?, ?, ?)",
                     (season_of("nba", day), day, home, away, hs, as_))
        ev = f"{day}:{away}@{home}"
        tip = f"{day}T23:30:00Z"
        for taken, drift in ((f"{day}T15:00:00Z", 1.0), (f"{day}T23:00:00Z", 0.0), (f"{day}T23:45:00Z", 5.0)):
            conn.execute("INSERT INTO odds_history VALUES ('nba', ?, ?, ?, ?, ?, 'spread', 'best', ?, -110, -110, ?)",
                         (taken, ev, home, away, home, spread + drift, tip))
            conn.execute("INSERT INTO odds_history VALUES ('nba', ?, ?, ?, ?, 'TOTAL', 'total', 'best', ?, -110, "
                         "-110, ?)", (taken, ev, home, away, total + drift, tip))
    return conn


def test_the_spread_and_tails_about_the_close():
    got = SC.measure(_db(), "nba")
    m, t = got["margin"], got["total"]
    assert m["n"] == 400 and t["n"] == 400, got
    assert 11.0 < m["sd"] < 14.0 and abs(m["mean"]) < 2.0, m
    assert 14.0 < t["sd"] < 22.0, t
    assert 2.2 < m["kurt"] < 3.8 and 0.0 <= m["past3"] < 0.02 and 0.0 < m["far"] < 0.2, m
    assert got["newest"]["season"] == got["seasons"][-1] and got["newest"]["margin"]["n"] == 400


def test_only_prices_taken_before_the_tip_are_the_close():
    # the in-game price (5 points off) is never read: the miss about the true close is centred
    got = SC.measure(_db(sd=0.001, tsd=0.001), "nba")
    assert abs(got["margin"]["mean"]) < 0.6 and got["margin"]["sd"] < 0.7, got["margin"]
    assert abs(got["total"]["mean"]) < 0.6, got["total"]


def test_measured_once_a_day_and_said_on_the_heartbeat():
    conn = _db(n=60)
    day = dt.date(2026, 12, 7)
    first = SC.current(conn, "nba", today=day)
    conn.execute("DELETE FROM games")
    assert SC.current(conn, "nba", today=day) == first, "kept for the day"
    assert SC.current(conn, "nba", today=day + dt.timedelta(days=1)).get("margin") is None
    pub = SC.public(first)
    assert set(pub) <= {"margin", "total", "newest", "day"} and pub["margin"]["n"] == 60
    assert SC.current(conn, "nfl", today=day) == {} and SC.public({}) is None
    assert SC.spread_of([1.0] * 10) is None


def test_the_pass_notes_it_and_the_heartbeat_carries_it():
    from engine import simgameboard as SB
    assert "closes" in SB.STATE_KEYS
    src = open(os.path.join(ROOT, "simgame_build.py")).read()
    assert '**({"closes": closes_now(league)} if hoops else {})' in src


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
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
