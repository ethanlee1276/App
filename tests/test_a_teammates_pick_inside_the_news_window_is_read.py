"""H16's second half: a teammate's pick posted inside the news window, against one posted after the move.

Registered 10 December 2026 (docs/AUDIT_2026-12_PLAN.md), the day after the first half's read (RUN_NEXT 00w) showed a
window in the NBA alone: the teammates' lines moved a median 18 to 115 minutes after we saw an OUT or DOUBTFUL filing.
engine/newslag now reads the picks against those windows. What is held here:
  * a window opens at our first sight of the filing and closes at the teammate's first moved quote; a line the market
    moved first, or never moved, opens none, and only WINDOW_LEAGUES are read;
  * a settled pick is counted once, at its first posting of the same player, market, side and day; posted inside a
    window it is INSIDE, at or after the move (within a day of the filing) AFTER, and before the filing left out;
  * each inside pick says whether its side went the line's way;
  * the test reads forward picks only, at PICKS_N decided inside a window: it passes when inside beats after on +BE
    with the interval clear, fails otherwise, and waits below the count; history prints beside it as description;
  * `homecheck.py newslag` prints both halves from one walk over the filings, and the read never writes.

Run directly: `python3 tests/test_a_teammates_pick_inside_the_news_window_is_read.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import db, ledger, newslag  # noqa: E402


def _hist(day="2026-12-01"):
    conn = db.connect(":memory:")
    conn.executemany("INSERT INTO injury_events (sport, player, team, status, posted_at, first_seen) "
                     "VALUES (?,?,?,?,?,?)",
                     [("nba", "Star Guy", "Boston Celtics", "Out", f"{day}T17:50:00Z", f"{day}T18:00:00Z")])
    logs = [("Star Guy", "BOS"), ("Mate One", "BOS"), ("Mate Two", "BOS"), ("Other Guy", "NYK")]
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES ('nba', 2026, '2026-11-30', 'g1', ?, ?, 'X', 'G', 1, 'pts', 10)",
                     logs)
    q = [("mate one", "pts", f"{day}T12:00:00Z", 18.5),
         ("mate one", "pts", f"{day}T17:00:00Z", 18.5),
         ("mate one", "pts", f"{day}T18:30:00Z", 20.5),      # rose 2 points, 30 minutes after we saw it
         ("mate two", "reb", f"{day}T12:00:00Z", 6.5),
         ("mate two", "reb", f"{day}T17:30:00Z", 7.5),       # the market first: no window
         ("mate two", "reb", f"{day}T19:00:00Z", 8.5),
         ("mate two", "ast", f"{day}T12:00:00Z", 4.5),
         ("mate two", "ast", f"{day}T19:00:00Z", 4.5)]       # never moved: no window
    conn.executemany("INSERT INTO odds_history (sport, taken_at, event_id, home, away, player, market, book, line) "
                     "VALUES ('nba', ?, 'e1', 'Boston Celtics', 'New York Knicks', ?, ?, 'FanDuel', ?)",
                     [(t, p, m, ln) for p, m, t, ln in q])
    conn.commit()
    return conn


def _journal(rows):
    j = ledger.connect(":memory:")
    for player, market, side, ts, status, day, cat in rows:
        pnl = {"won": 100 / 110, "lost": -1.0, "push": 0.0}[status]
        j.execute("INSERT INTO bets (game_day, sport, date, player, market, side, line, odds, book, hit_prob, edge, "
                  "stake_units, stake_dollars, ts, status, category, pnl_units) "
                  "VALUES (?,'nba',?,?,?,?,18.5,-110,'FanDuel',0.6,0.04,1.0,0,?,?,?,?)",
                  (day, day, player, market, side, ts, status, cat, pnl))
    j.commit()
    return j


D = "2026-12-01"
ROWS = [("Mate One", "pts", "over", f"{D}T18:10:00", "won", D, "likely"),     # inside, with the move
        ("Mate One", "pts", "over", f"{D}T18:20:00", "won", D, "board"),      # the same pick again: once
        ("Mate One", "pts", "under", f"{D}T18:15:00", "lost", D, "likely"),   # inside, against the move
        ("Mate One", "reb", "over", f"{D}T18:15:00", "won", D, "likely"),     # a market with no window of its own
        ("Mate Two", "reb", "over", f"{D}T18:10:00", "won", D, "likely"),     # the market moved first
        ("Mate Two", "ast", "over", f"{D}T18:10:00", "won", D, "likely"),     # never moved
        ("Other Guy", "pts", "over", f"{D}T18:10:00", "won", D, "likely")]    # the other side


def test_a_window_opens_at_our_sight_and_closes_at_the_first_move():
    ws = newslag.windows(newslag.walk(_hist()))
    assert [(w["player"], w["market"], w["move"]) for w in ws] == [("mate one", "pts", 2.0)], ws
    w, = ws
    assert (w["closed"] - w["opened"]).total_seconds() == 30 * 60, "our stamp to the first moved quote"
    assert newslag.windows(newslag.walk(_hist()), leagues=("nhl",)) == [], "only the leagues that showed one"


def test_each_pick_once_inside_after_or_left_out():
    rows = ROWS + [("Mate One", "pts", "over", f"{D}T19:00:00", "lost", D, "loose"),    # after the move
                   ("Mate One", "pts", "under", f"{D}T17:00:00", "won", D, "loose"),   # before the news
                   ("Mate One", "pts", "over", "2026-12-03T10:00:00", "won", "2026-12-03", "likely")]  # days on
    placed = newslag.place(newslag.picks(_journal(rows)), newslag.windows(newslag.walk(_hist())))
    got = sorted((p["side"], p["posted"].strftime("%H:%M"), p["where"], p["with_move"]) for p in placed)
    # the under first posted at 17:00 is that pick's first posting: before the news, so left out with it
    assert got == [("over", "18:10", "inside", True)], got
    rows2 = ROWS + [("Mate One", "pts", "over", f"{D}T19:00:00", "lost", "2026-12-02", "loose")]
    placed2 = newslag.place(newslag.picks(_journal(rows2)), newslag.windows(newslag.walk(_hist())))
    got2 = sorted((p["side"], p["posted"].strftime("%H:%M"), p["where"], p["with_move"]) for p in placed2)
    assert got2 == [("over", "18:10", "inside", True), ("over", "19:00", "after", True),
                    ("under", "18:15", "inside", False)], got2


def _forward(inside_status: str, after_status: str, n: int):
    day = "2026-12-11"
    rows = []
    for i in range(n):
        rows.append((f"Mate {i}", "pts", "over", f"{day}T18:10:00", inside_status, day, "likely"))
        rows.append((f"Mate {i}", "pts", "under", f"{day}T19:00:00", after_status, day, "likely"))
    return rows


def _windows_for(n: int, day="2026-12-11"):
    import datetime as dt
    opened = dt.datetime.fromisoformat(f"{day}T18:00:00")
    return [{"sport": "nba", "player": f"mate {i}", "market": "pts", "opened": opened,
             "closed": opened + dt.timedelta(minutes=30), "move": 2.0} for i in range(n)]


def test_the_test_waits_then_passes_or_fails_on_forward_picks_only():
    keep = newslag.PICKS_N
    newslag.PICKS_N = 40
    try:
        few = newslag.place(newslag.picks(_journal(_forward("won", "lost", 10))), _windows_for(10))
        state, words = newslag.window_verdict(few)
        assert state == "waiting" and words.startswith("waiting: 10 of 40 decided picks inside a window"), words
        good = newslag.place(newslag.picks(_journal(_forward("won", "lost", 40))), _windows_for(40))
        assert newslag.window_verdict(good)[0] == "pass", newslag.window_verdict(good)
        bad = newslag.place(newslag.picks(_journal(_forward("lost", "won", 40))), _windows_for(40))
        assert newslag.window_verdict(bad)[0] == "fail", newslag.window_verdict(bad)
        # history never decides it
        old = newslag.place(newslag.picks(_journal(ROWS)), newslag.windows(newslag.walk(_hist())))
        assert newslag.window_verdict(old)[0] == "waiting"
    finally:
        newslag.PICKS_N = keep


def test_the_report_and_its_command_print_both_halves():
    hist, j = _hist(), _journal(ROWS)
    out = newslag.report(hist, journal=j)
    text = "\n".join(out)
    assert out[0].startswith("NEWS LAG (H16's first half") and "NEWS WINDOW (H16's second half, registered 2026-12-10)" in text
    assert "  THE TEST (forward picks, inside against after): waiting: 0 of 150 decided picks inside a window" in text
    assert "== history, before 2026-12-10 (description, not the test)" in text
    assert "  inside the window (posted before the line moved): n 2 · hit 50.0%" in text, text
    assert "    with the move: n 1 · hit 100.0%" in text and "    against it: n 1 · hit 0.0%" in text, text
    assert newslag.report(hist)[-1].startswith("  ") and "NEWS WINDOW" not in "\n".join(newslag.report(hist)), \
        "without the journal, the first half alone"
    both = homecheck.newslag(conn=_hist(), journal=_journal(ROWS))
    assert any(x.startswith("NEWS WINDOW (H16's second half") for x in both), both
    assert "its second, the NBA's picks inside that window" in homecheck.CHECKS["newslag"][1]
    src = (ROOT / "engine" / "newslag.py").read_text(encoding="utf-8").lower()
    for verb in ("insert ", "update ", "delete ", "create ", "drop "):
        assert verb not in src, verb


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
