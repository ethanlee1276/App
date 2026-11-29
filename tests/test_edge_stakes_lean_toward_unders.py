"""An Edge prop's stake leans toward the under (engine/stakeplan SIDE_TILT, step AJI, 29 November 2026).

Ethan, 29 November: "ok keep going". The record, on the Edge picks the stake rule stakes (no benched market, no shared
side, nothing past +130): the NFL's overs made +11.7% at flat stakes and its unders +23.1%; the NBA's -1.2% and +16.5%;
college's -10.0% and +18.8%. Books shade overs because the public bets them, so an under at the same price and edge is
the better bet, and unders at 1.25 times the ladder with overs at 0.75 did better in 16 of 18 half-months. What these
hold:

  * for a game from 1 December, an NFL, NBA or college Edge player prop is staked at the ladder times 1.25 for an under
    and 0.75 for an over; another league, a game line, an earlier game or QB_SIDE_TILT off keeps the ladder's stake;
  * the tilt happens once, wherever it is asked first (the journal or the publish), and a board read back from disk is
    never tilted twice; the card says why, in words that name no one's pronoun;
  * the journal records the tilted stake, and the publish tilts before it stamps tracked picks.

    python3 tests/test_edge_stakes_lean_toward_unders.py
"""
from __future__ import annotations

import datetime as _dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L, stakeplan as SP                                  # noqa: E402

DAY = "2026-12-02"


def _row(side="UNDER", market="receptions", stake=1.0, day=DAY, **kw):
    r = {"player": "Sam LaPorta", "market": market, "side": side, "line": 4.5, "odds": -110,
         "stake_units": stake, "game_date": day, "date": day}
    r.update(kw)
    return r


def _switch(value):
    was = os.environ.get(SP.SIDE_TILT_ENV)
    if value is None:
        os.environ.pop(SP.SIDE_TILT_ENV, None)
    else:
        os.environ[SP.SIDE_TILT_ENV] = value
    return was


def test_the_tilt_names_its_leagues_its_day_and_its_factors():
    assert SP.SIDE_TILT["sports"] == ("nfl", "nba", "cfb") and SP.SIDE_TILT["since"] == "2026-12-01"
    assert SP.side_factor("nfl", _row("UNDER")) == 1.25 and SP.side_factor("NBA", _row("OVER")) == 0.75
    assert SP.side_factor("cfb", _row("under")) == 1.25, "a side in any case"
    for sport in ("mlb", "nhl", "cbb", "wnba", ""):
        assert SP.side_factor(sport, _row("UNDER")) == 1.0, sport
    for market in ("moneyline", "spread", "total", "team_total"):
        assert SP.side_factor("nfl", _row("UNDER", market=market)) == 1.0, market
    assert SP.side_factor("nfl", _row("UNDER", market="x", bet_type="total")) == 1.0, "a game total by its bet type"
    assert SP.side_factor("nfl", _row("UNDER", day="2026-11-30")) == 1.0, "not before the day"
    assert SP.side_factor("nfl", _row("UNDER", game_date=None, date="2026-W13"), today="2026-12-03") == 1.25, \
        "a week key is not a day: the board's own day is"
    assert SP.side_factor("nfl", _row("UNDER", game_date=None, date="2024-W05")) == 1.0, \
        "a row with no day anywhere keeps the ladder's stake"
    assert SP.side_factor("nba", _row("OVER", game_date="2026-12-04T00:10:00Z")) == 0.75, "an ISO kickoff is a day"
    assert SP.side_factor("nfl", _row("YES")) == 1.0 and SP.side_factor("nfl", None) == 1.0
    was = _switch("off")
    try:
        assert SP.side_factor("nfl", _row("UNDER")) == 1.0, "switched off"
    finally:
        _switch(was)


def test_the_tilt_happens_once_and_the_card_says_why():
    board = {"recommendations": [_row("UNDER", stake=1.0, stake_basis="1u — the base unit, at standard juice"),
                                 _row("OVER", stake=0.64),
                                 _row("UNDER", stake=0.0),
                                 _row("UNDER", market="moneyline", stake=1.0)],
             "game_bets": [_row("UNDER", market="total", stake=1.0)]}
    assert SP.tilt_stakes(board, "nfl") == 2
    under, over, zero, ml = board["recommendations"]
    assert under["stake_units"] == 1.25 and under["side_tilt"] == 1.25
    assert under["stake_basis"] == ("1u — the base unit, at standard juice, ×1.25 for an under: our Edge unders have "
                                    "paid more than our overs this season"), under["stake_basis"]
    assert over["stake_units"] == 0.48 and over["stake_basis"].startswith("0.48u, ×0.75 for an over")
    assert zero["stake_units"] == 0.0 and "side_tilt" not in zero
    assert ml["stake_units"] == 1.0 and "side_tilt" not in ml
    assert board["game_bets"][0]["stake_units"] == 1.0, "game bets are never touched"
    assert SP.tilt_stakes(board, "nfl") == 0 and under["stake_units"] == 1.25, "never twice"
    assert SP.tilt_stakes([_row("UNDER")], "nba") == 1, "a list of rows works too"
    for words in SP.SIDE_TILT_WORDS.values():
        for w in (" his ", " her ", " he ", " she ", " him "):
            assert w not in f" {words} ", w
    assert SP.tilt_stakes({"recommendations": [_row("UNDER")]}, "mlb") == 0


def test_the_journal_records_the_tilted_stake():
    conn = L.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
    L.configure_bankroll(conn, starting=1000, unit_pct=1.0)
    # A game the tilt reaches (its day or later, and never one already played), so the journal is asked for real.
    soon = max((_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=1)).date().isoformat(), SP.SIDE_TILT["since"])
    row = {"player": "Jalen Brunson", "team": "NYK", "opponent": "BOS", "market": "ast", "market_label": "Assists",
           "side": "UNDER", "line": 7.5, "book": "fanduel", "odds": -110, "hit_prob": 0.56, "raw_prob": 0.56,
           "implied_prob": 0.52, "model_prob": 0.56, "projection": 6.9, "game_date": soon, "date": soon,
           "has_market": True, "recommended": True, "edge": 0.04, "confidence": 0.7, "grade": "A",
           "stake_units": 1.0, "logs": [], "recent_values": []}
    L.log_recommendations(conn, {"sport": "nba", "date": soon, "recommendations": [row]})
    got = conn.execute("SELECT stake_units FROM bets WHERE player = 'Jalen Brunson'").fetchone()
    assert got is not None and abs(float(got["stake_units"]) - 1.25) < 1e-9, dict(got) if got else None
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    body = src[src.index("def log_recommendations("):src.index("def log_recommendations(") + 3000]
    assert "_tilt_stakes(result.get(\"recommendations\"), sport, today=result.get(\"date\"))" in body
    assert body.index("_tilt_stakes(result.get") < body.index("for r in result.get(\"recommendations\", []):")


def test_the_publish_tilts_before_it_stamps():
    src = (ROOT / "engine" / "gate.py").read_text(encoding="utf-8")
    i = src.index("stakeplan.tilt_stakes(payload, sport)")
    assert i < src.index("stakeplan.stamp_tracked(payload, sport)"), "the stake is sized before the stamp reads it"
    doc = " ".join(SP.__doc__.split())
    assert "THE SIDE A PICK TAKES (step AJI, for games from 2026-12-01)" in doc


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
