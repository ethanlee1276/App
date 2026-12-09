"""Opponent-adjusted team ratings are read against the market's spread and total (H18's first half).

9 December 2026, the December audit's section 8, method 8 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Team strength done
properly in each sport ... Each with opponent adjustment and recency, and checked against what already exists").
`python3 homecheck.py ratings` (engine/rateread). What is held here:
  * each game is predicted from the games before it only; a new season carries part of each rating;
  * the market's implied margin is minus the home side's spread; a row with no spread or total is left out of the
    judging, never filled;
  * only football's rows carry a close (corrected 10 December 2026): every other league's market is the build
    tape's last price before the start (engine/gamemarket), never the row's 0.0 placeholder, and hockey and
    baseball have a total and no spread (their lines sit at 1½); a league whose closes begin in the judged season
    fits the blend's weight on the days before each game, never on the game's own day;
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


def _league(market="knows", seed=2, seasons=(2022, 2023, 2024, 2025), teams=20, rounds=30, sport="nfl"):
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
                rows.append((sport, s, f"{day:03d}", f"{s}-{day}", h, a, hs, as_, spread, 210.0,
                             None, None, None, None, None, f"{s}-01-01"))
    return rows


def _db(rows, tape=()):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
                 "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
                 "wind REAL, extra TEXT, date TEXT)")
    conn.executemany("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.execute("CREATE TABLE odds_history (sport TEXT, taken_at TEXT, event_id TEXT, home TEXT, away TEXT, "
                 "player TEXT, market TEXT, book TEXT, line REAL, over_odds INTEGER, under_odds INTEGER, "
                 "commence_time TEXT)")
    conn.executemany("INSERT INTO odds_history VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", tape)
    return conn


def _tape_league(sport="nba", market="blind", closes_from=2025, seed=4):
    """A league filed the way the basketball and hockey ingests file it: each game on its own day (``period`` the
    date), its row's spread the 0.0 placeholder and no total; the true closes on the tape from ``closes_from``,
    each taken an hour before its start. ``market`` "blind": a close that knows nothing of the teams."""
    import datetime as dt
    rows, tape = [], []
    for r in _league(market, seed=seed, sport=sport, rounds=60):
        s, n = r[1], int(r[2])
        day = (dt.date(s, 1, 1) + dt.timedelta(days=n)).isoformat()
        rows.append((sport, s, day, r[3], r[4], r[5], r[6], r[7], 0.0, None, None, None, None, None, None, day))
        if s >= closes_from:
            ev, start, taken = f"{day}-{r[5]}@{r[4]}", f"{day}T23:00:00Z", f"{day}T22:00:00Z"
            tape.append((sport, taken, ev, r[4], r[5], r[4], "spread", "best", r[8], -110, -110, start))
            tape.append((sport, taken, ev, r[4], r[5], "TOTAL", "total", "best", 211.5, -110, -110, start))
            tape.append((sport, f"{day}T23:30:00Z", ev, r[4], r[5], "TOTAL", "total", "best", 300.5, -110, -110,
                         start))
    return rows, tape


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
    rows.append(("nfl", 2025, "999", "x", "T1", "T2", 100.0, 90.0, None, 0.0, None, None, None, None, None,
                 "2025-02-01"))
    gs = RA.games(_db(rows), "nfl")
    g0 = next(g for g in gs if g["game_id"] == rows[0][3])
    assert g0["mkt_margin"] == -rows[0][8] and g0["margin"] == rows[0][6] - rows[0][7]
    last = next(g for g in gs if g["game_id"] == "x")
    assert last["mkt_margin"] is None and last["mkt_total"] is None, "no spread, and a zero total, are not numbers"


def test_where_the_market_knows_the_teams_our_ratings_add_nothing():
    js = RA.judge(RA.games(_db(_league("knows")), "nfl"), "margin")
    assert [j["season"] for j in js] == [2023, 2024, 2025]
    last = js[-1]
    assert last["market"] < last["ours"], last
    assert not (last["ci"] is not None and last["diff"] + last["ci"] < 0), last


def test_where_the_market_is_blind_to_them_the_blend_is_clear():
    js = RA.judge(RA.games(_db(_league("blind")), "nfl"), "margin")
    last = js[-1]
    assert last["w"] > 0.3 and last["ours"] < last["market"], last
    assert last["diff"] + last["ci"] < 0, last


def test_the_report_and_its_command():
    lines = RA.report(_db(_league("blind")), sports=("nfl",))
    assert lines[0].startswith("RATINGS (H18's first half") and "league-season reads" in lines[1], lines[:2]
    assert any(x.startswith("  nfl margin 2025 (n ") for x in lines), lines
    assert "== nfl: the market is the game row's published close; a close for 1,200 spreads and 1,200 totals of 1,200 played games" in lines, lines[:4]
    assert RA.report(_db([]), sports=("nba",))[1] == "  0 of 0 league-season reads where the blend is clear of the market's own number"
    rows, _tape = _tape_league()
    none = RA.report(_db(rows), sports=("nba",))
    assert "  no season with 100 judged games beside a close yet" in none, none
    assert "== nba: the market is the build tape's closes (only the seasons the builds ran); a close for 0 spreads and 0 totals of 2,400 played games" in none, none
    assert "ratings" in homecheck.CHECKS and homecheck.CHECKS["ratings"][2] is False
    src = (ROOT / "engine" / "rateread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", "open(", ".commit("):
        assert word not in src, word


def test_a_placeholder_spread_is_never_the_market():
    rows, tape = _tape_league(closes_from=2025)
    bare = RA.games(_db(rows), "nba")
    assert all(g["mkt_margin"] is None and g["mkt_total"] is None for g in bare), "0.0 and no total: no market"
    gs = RA.games(_db(rows, tape), "nba")
    with_close = [g for g in gs if g["mkt_margin"] is not None]
    assert len(with_close) == 600 and {g["season"] for g in with_close} == {2025}, len(with_close)
    g = with_close[0]
    src = next(r for r in _league("blind", seed=4, sport="nba", rounds=60) if r[3] == g["game_id"])
    assert g["mkt_margin"] == -src[8] == 2.5, "minus the tape's home spread, never the row's 0.0"
    assert g["mkt_total"] == 211.5, "the last price before the start, not the one taken after it"


def test_hockey_and_baseball_have_a_total_and_no_spread():
    for sport in ("nhl", "mlb"):
        rows, tape = _tape_league(sport=sport)
        gs = RA.games(_db(rows, tape), sport)
        assert all(g["mkt_margin"] is None for g in gs), f"{sport}: its 1½ line is no margin"
        assert sum(g["mkt_total"] == 211.5 for g in gs) == 600, sport
        assert RA.judge(gs, "margin") == [], sport


def test_one_season_of_closes_fits_the_weight_on_the_days_before():
    rows, tape = _tape_league(market="blind", closes_from=2025)
    js = RA.judge(RA.games(_db(rows, tape), "nba"), "margin")
    assert [(j["season"], j["fit"]) for j in js] == [(2025, "games before")], js
    j = js[0]
    assert j["n"] == 600 - RA.WARM, "the first WARM closes only fit"
    assert j["w"] > 0.3 and j["diff"] + j["ci"] < 0, j
    knows, ktape = _tape_league(market="knows", closes_from=2025)
    k = RA.judge(RA.games(_db(knows, ktape), "nba"), "margin")[0]
    assert k["fit"] == "games before" and not (k["diff"] + k["ci"] < 0), k
    # a day's games never fit one another. Five a day after one close before (a) and one alone (b): the first day
    # judged is the tenth, whose days before hold 2 + 5 × 10 = 52 closes, so 104 − 50 = 54 are judged (fitting game
    # by game would judge 56, its first from the closes of its own day)
    assert RA.WARM == 50
    gs = [{"season": 1, "date": "2025-01-01", "game_id": "a", "home": "A", "away": "B", "margin": 5.0,
           "total": 200.0, "mkt_margin": 0.0, "mkt_total": 200.0},
          {"season": 2, "date": "2025-01-02", "game_id": "b", "home": "A", "away": "B", "margin": 5.0,
           "total": 200.0, "mkt_margin": 1.0, "mkt_total": 200.0}]
    gs += [dict(gs[1], game_id=f"c{i:03d}", date=f"2025-01-{3 + i // 5:02d}") for i in range(104)]
    js = RA.judge(gs, "margin")
    assert js and js[0]["fit"] == "games before" and js[0]["n"] == 54, js


def test_every_league_reads_the_market_the_same_way():
    from engine import gamemarket as GM
    assert GM.ROW_LEAGUES == ("nfl", "cfb") and GM.FIXED_LINE == ("nhl", "mlb")
    for name in ("rateread", "altituderead", "crewread"):
        src = (ROOT / "engine" / f"{name}.py").read_text(encoding="utf-8")
        assert "gamemarket import market" in src, name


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
