"""An Edge pick on a side the same day's Most Likely list also took carries no stake (engine/stakeplan SHARED_BENCH,
step AJG, 29 November 2026).

Ethan, 29 November: "keep inventing and keep creating new ways to find better picks". Read off the record: an NFL
Edge pick on the player, market and side one of that day's Most Likely picks also took went 48-55 at the stakes the
rule gives (47% where the prices said 53%, -6.6 units), where the NFL's other Edge picks went 192-132 (+40.5); the
NBA's went 47-49 (+0.1 units) where its others went 120-104 (+27.7). Benched the way a losing market is ("bench and
learn"). What these hold:

  * from 30 November an NFL or NBA Edge pick on a side that day's Most Likely list took (same league, player, market
    and side; any line) carries no stake in the staked record, is counted as tracked, and is left out of its league's
    evidence; before the day, on the other side, another player, another league, or with QB_SHARED_BENCH off, it is
    staked as it was; a row with no player never matches;
  * its own record since is kept apart and lifts the bench by itself once MARKET_RELEASE_N graded since have made
    money at flat stakes, from the next day;
  * the stored plan says where the bench stands and the journal reads it: the build's own Most Likely list puts a
    shared Edge pick on paper; the board marks it tracked so its card says "Tracked · no stake";
  * the NBA build hands the journal its Most Likely list, as the NFL's always did.

    python3 tests/test_an_edge_pick_on_a_side_most_likely_took_rides_on_paper.py
"""
from __future__ import annotations

import datetime as _dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L, stakeplan as SP                                  # noqa: E402


def _row(day, sport, player, market="receptions", side="OVER", status="won", category="main", odds=-110):
    return {"day": day, "date": day, "sport": sport, "player": player, "market": market, "side": side,
            "category": category, "odds": odds, "status": status, "stake_units": 1.0,
            "pnl_units": (100 / 110) if status == "won" else -1.0}


def _switch(value):
    was = os.environ.get(SP.SHARED_ENV)
    if value is None:
        os.environ.pop(SP.SHARED_ENV, None)
    else:
        os.environ[SP.SHARED_ENV] = value
    return was


def test_the_bench_names_its_leagues_and_its_day():
    assert SP.SHARED_BENCH["sports"] == ("nfl", "nba") and SP.SHARED_BENCH["since"] == "2026-11-30"
    assert SP.shared_benched("nfl", {}, "2026-11-30") and SP.shared_benched("NBA", {}, "2026-12-03")
    assert SP.shared_benched("nfl", {}, "2026-11-29") is None, "not before the day"
    for sport in ("cfb", "mlb", "nhl", "cbb", "wnba"):
        assert SP.shared_benched(sport, {}, "2026-12-03") is None, sport
    assert SP.shared_benched("nfl", {"nfl": {"shared_bench": {"released": "2026-12-20"}}}, "2026-12-21") is None
    was = _switch("off")
    try:
        assert SP.shared_benched("nfl", {}, "2026-12-03") is None, "switched off"
    finally:
        _switch(was)
    assert SP.pick_key({"player": "  A.J.  Brown ", "market": "REC_YDS", "side": "under"}) == ("a.j. brown", "rec_yds", "UNDER")
    assert SP.pick_key({"player": "", "market": "rec_yds"}) is None and SP.pick_key({"player": "X"}) is None
    assert SP.likely_sides([{"player": "X", "market": "receptions", "side": "OVER"}, {"bad": 1}, None]) == \
        {("x", "receptions", "OVER")}


def test_a_shared_edge_pick_carries_no_stake_and_stays_out_of_its_leagues_evidence():
    d = "2026-12-01"
    rows = [_row(d, "nfl", "Amon-Ra St. Brown", status="lost"),                       # 0 shared: no stake
            _row(d, "nfl", "Amon-Ra St. Brown", category="likely"),                   # 1 the Most Likely pick
            _row(d, "nfl", "Sam LaPorta"),                                             # 2 not on the list: staked
            _row(d, "nfl", "Jahmyr Gibbs", side="UNDER"),                             # 3 the other side: staked
            _row(d, "nfl", "Jahmyr Gibbs", category="likely_live"),                   # 4 the list took the over
            _row(d, "nba", "Jalen Brunson", market="ast", status="lost"),            # 5 shared: no stake
            _row(d, "nba", "Jalen Brunson", market="ast", category="likely"),        # 6
            _row(d, "cfb", "Dante Moore", market="pass_yds"),                        # 7 college keeps its stake
            _row(d, "cfb", "Dante Moore", market="pass_yds", category="likely"),
            _row("2026-11-29", "nfl", "Puka Nacua"),                                  # 9 before the day: staked
            _row("2026-11-29", "nfl", "Puka Nacua", category="likely"),
            _row(d, "nfl", "Josh Allen", market="pass_yds"),                          # 11 the list was the NBA's
            _row(d, "nba", "Josh Allen", market="pass_yds", category="likely"),
            _row(d, "nfl", "Kyle Pitts", category="board"),                           # the one board's tiers do not count
            _row(d, "nfl", "Kyle Pitts")]                                             # 14 staked
    flags, state = SP.replay(rows)
    assert [flags[i] for i in (0, 2, 3, 5, 7, 9, 11, 14)] == [False, True, True, False, True, True, True, True], flags
    assert state[("shared", "nfl")]["book"].n == 1 and state[("shared", "nba")]["book"].n == 1
    assert state[("edge", "nfl")]["book"].n == 5, "the shared loss is not in the NFL's evidence"
    rep = SP.report(rows)
    plan = rep["plan"]
    b = plan["nfl"]["shared_bench"]
    assert b["since"] == "2026-11-30" and not b["released"] and b["n"] == 1, b
    assert b["why"].startswith("NFL Edge picks on a side Most Likely also took: tracked, not staked, since 30 November "
                               "(they went 48-55, -6.6 units, where its other Edge picks went 192-132, +40.5)"), b["why"]
    assert "staked again once 60 graded since make money at flat stakes" in b["why"]
    was = _switch("off")
    try:
        flags, _state = SP.replay(rows)
        assert flags[0] and flags[5], "switched off, staked as before"
    finally:
        _switch(was)


def test_the_bench_lifts_itself_once_its_picks_since_make_money():
    days = [f"2026-12-{d:02d}" for d in range(1, 32)] + [f"2027-01-{d:02d}" for d in range(1, 31)]
    rows = []
    for i in range(SP.MARKET_RELEASE_N):
        day = days[i // 2]
        rows += [_row(day, "nba", f"Player {i}", market="reb", status="won" if i % 5 else "lost"),
                 _row(day, "nba", f"Player {i}", market="reb", category="likely")]
    nxt = [_row("2027-01-30", "nba", "Next One", market="reb"), _row("2027-01-30", "nba", "Next One", market="reb",
                                                                     category="likely")]
    flags, state = SP.replay(rows + nxt)
    b = state[("shared", "nba")]
    assert b["released"] == rows[-1]["day"], b["released"]
    assert flags[-2] is True, "staked again the day after its record lifted it"
    assert not any(f for r, f in zip(rows, flags) if r["category"] == "main"), "the picks that earned it back were on paper"
    assert SP.shared_benched("nba", SP.plan_from(state), "2027-01-31") is None


def test_the_board_marks_a_shared_pick_tracked():
    board = {"sport": "nfl", "recommendations": [
        {"player": "Amon-Ra St. Brown", "market": "receptions", "side": "OVER", "line": 7.5, "odds": -110},
        {"player": "Sam LaPorta", "market": "receptions", "side": "OVER", "line": 4.5, "odds": -110}],
        "most_likely": [{"player": "Amon-Ra St. Brown", "market": "receptions", "side": "OVER", "line": 5.5,
                         "odds": -190}],
        "game_bets": [{"player": "DET", "market": "moneyline", "side": "OVER", "odds": -150}]}
    assert SP.stamp_tracked(board, "nfl", _plan={}, today="2026-12-01") == 1
    assert board["recommendations"][0].get("tracked") and not board["recommendations"][1].get("tracked")
    assert not board["game_bets"][0].get("tracked")
    for r in board["recommendations"]:
        r.pop("tracked", None)
    assert SP.stamp_tracked(board, "nfl", _plan={}, today="2026-11-29") == 0, "not before the day"
    assert SP.stamp_tracked(board, "cfb", _plan={}, today="2026-12-01") == 0, "college keeps its stakes"
    assert SP.stamp_tracked(dict(board, most_likely=[]), "nfl", _plan={}, today="2026-12-01") == 0


def test_the_journal_puts_a_shared_pick_on_paper():
    conn = L.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
    likely = SP.likely_sides([{"player": "Amon-Ra St. Brown", "market": "receptions", "side": "OVER"}])
    shared = {"player": "Amon-Ra St. Brown", "market": "receptions", "side": "OVER"}
    other = {"player": "Sam LaPorta", "market": "receptions", "side": "OVER"}
    in_force = _dt.date.today().isoformat() >= SP.SHARED_BENCH["since"]
    assert L.shared_book(conn, "main", "nfl", shared, likely) == ("paper" if in_force else "main")
    assert L.shared_book(conn, "main", "nfl", other, likely) == "main"
    assert L.shared_book(conn, "main", "cfb", shared, likely) == "main"
    assert L.shared_book(conn, "likely", "nfl", shared, likely) == "likely", "only the Edge book's stake is benched"
    assert L.shared_book(conn, "main", "nfl", shared, set()) == "main"
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    body = src[src.index("def log_recommendations("):src.index("def log_recommendations(") + 9000]
    assert "likely = _likely_sides(result.get(\"most_likely\"))" in body
    assert "row_book = shared_book(conn, row_book, sport, r, likely)" in body
    nba = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"recommendations": recs, "most_likely": out.get("most_likely") or []})' in nba
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    i = rec.index("function recBenchNote(")
    assert ".concat((p || {}).shared_bench ? [p.shared_bench] : [])" in rec[i:rec.index("\n}\n", i)], \
        "the Record page names the shared-side bench beside the benched markets"


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
