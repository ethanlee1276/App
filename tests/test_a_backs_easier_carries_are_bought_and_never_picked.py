"""A back's easier carries are bought, shown in a safer parlay and kept on paper, and never picked (29 December 2026).

The likeliest leg of the owner's own winning research was "18+ carries", a number we did not buy. What these hold:

  * the NFL asks for the ladder, college does not, and the price of a call says so;
  * no pick takes its number from it and no card lists its bigger lines, with it or without;
  * the safer version of a parlay finds it;
  * the shadow book keeps one a back a week, at the number that version takes, and it grades like any bet.

    python3 tests/test_a_backs_easier_carries_are_bought_and_never_picked.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays, likely, saferlines               # noqa: E402
from engine import oddsbudget as B                               # noqa: E402
from engine import shadowbook as SB                              # noqa: E402
from engine.sources import oddsapi as oa                         # noqa: E402

KEY = "player_rush_attempts_alternate"
NOW = dt.datetime(2026, 12, 29, 12, 0)


def _row(market="rush_att", who="Lead Back", **kw):
    """A back at 21.5 with a ladder under him: 17.5 at -400, 14.5 at -900, 24.5 at +240."""
    return dict({"player": who, "team": "DET", "opponent": "NYG", "market": market, "side": "OVER", "line": 21.5, "odds": -115,
                 "book": "DraftKings", "projection": 22.0, "proj_std": 5.0, "hit_prob": .54, "game_date": "2026-12-30",
                 "all_lines": [{"book": "DraftKings", "line": 21.5, "over_odds": -115, "under_odds": -105}],
                 "alt_lines": [{"book": "DraftKings", "line": 17.5, "over_odds": -400, "under_odds": 300},
                               {"book": "DraftKings", "line": 19.5, "over_odds": -200, "under_odds": 160},
                               {"book": "DraftKings", "line": 14.5, "over_odds": -900, "under_odds": 600},
                               {"book": "DraftKings", "line": 24.5, "over_odds": 240, "under_odds": -310}]}, **kw)


def test_the_nfl_asks_for_it_and_the_price_says_so():
    nfl = oa.SPORT_CONFIG["nfl"]
    assert nfl["alternates"].get(KEY) == "rush_att" and KEY not in oa.SPORT_CONFIG["cfb"]["alternates"]
    assert KEY in oa.UNPROVEN_MARKETS and KEY in oa.NEWEST_ODDS_KEYS, "a refused key must not cost the game's call"
    assert B.EVENT_CREDITS["nfl"] == len(nfl["markets"]) + len(nfl["scorers"]) + len(nfl["alternates"]) + 3


def test_no_pick_takes_its_number_from_it():
    with_it, without = likely.rungs(_row(), "rush_att", fits={}), likely.rungs(_row(alt_lines=[]), "rush_att", fits={})
    assert with_it == without, with_it
    # The same row in a market whose ladder is picked from does find its easier numbers: the fixture can.
    assert any(c["line"] == 19.5 for c in likely.rungs(_row("rush_rec_yds"), "rush_rec_yds", fits={}))
    pick = {"market": "rush_att", "side": "OVER", "line": 21.5, "model_prob": .54, "odds": -115}
    assert likely.bigger_lines(_row("rush_rec_yds"), dict(pick, market="rush_rec_yds"), fits={}), "no fixture"
    assert likely.bigger_lines(_row(), pick, fits={}) == []


def test_the_market_census_says_nothing_is_picked_from_it():
    line = {k: next(l for l in (ROOT / "docs" / "MARKET_CENSUS.md").read_text(encoding="utf-8").splitlines() if f"| {k} |" in l)
            for k in (KEY, "player_reception_yds_alternate")}
    assert "no rung is picked" in line[KEY] and "Most Likely rungs only" not in line[KEY], line[KEY]
    assert "Most Likely rungs only" in line["player_reception_yds_alternate"]


def test_the_safer_version_of_a_parlay_finds_it():
    board = {"recommendations": [_row(), _row("rush_yds", line=89.5, all_lines=[
        {"book": "DraftKings", "line": 89.5, "over_odds": -115, "under_odds": -105}], alt_lines=[
        {"book": "DraftKings", "line": 69.5, "over_odds": -390, "under_odds": 290}])]}
    legs = [{"player": "Lead Back", "market": m, "side": "OVER", "line": n, "odds": -115, "p": .54, "book": "DraftKings"}
            for m, n in (("rush_att", 21.5), ("rush_yds", 89.5))]
    got = saferlines.version(legs, gameparlays.quote_index(board))
    assert got and [l["line"] for l in got["legs"]] == [17.5, 69.5] and got["moved"] == 2, got


def test_the_shadow_book_keeps_one_a_back_a_week():
    board = {"date": "2026-W17", "recommendations": [_row(), _row(who="No Ladder", alt_lines=[]), _row(who="Under Man", side="UNDER",
             hit_prob=.46, odds=-105), _row("rush_yds", who="Other Bet")]}
    with tempfile.TemporaryDirectory() as d:
        conn = SB.connect(os.path.join(d, "shadow.db"))
        assert SB.log_carries(conn, board, "nfl", now=NOW) == 2
        assert SB.log_carries(conn, board, "nfl", now=NOW) == 0, "written twice"
        assert SB.log_carries(conn, dict(board, date="2026-12-29"), "cfb", now=NOW) == 0
        rows = {r["player"]: dict(r) for r in conn.execute("SELECT * FROM bets WHERE category=?", (SB.CARRY_CATEGORY,))}
        assert sorted(rows) == ["Lead Back", "Under Man"]
        lead = rows["Lead Back"]
        assert (lead["line"], lead["odds"], lead["side"], lead["status"]) == (17.5, -400, "OVER", "open")
        assert .70 < lead["hit_prob"] < .80, lead["hit_prob"]
        # An under's row says our chance of the under; the over's is the rest of it.
        assert abs(rows["Under Man"]["hit_prob"] - lead["hit_prob"]) < 1e-9
        conn.execute("UPDATE bets SET status='won', pnl_units=0.25 WHERE player='Lead Back'")
        assert "settled 1 of the 300" in "\n".join(SB.carry_report(conn))
        assert SB.heartbeat(os.path.join(d, "shadow.db")) is not None
        conn.commit()
        assert SB.heartbeat(os.path.join(d, "shadow.db"))["carryrung"] == {"open": 1, "won": 1}
        conn.close()
    assert "2 easier carries" in SB.say({"carries": 2})


def test_the_shadow_book_takes_the_price_a_reader_could_have_had():
    two = [{"book": b, "line": 17.5, "over_odds": o, "under_odds": 300} for b, o in (("DraftKings", -400), ("FanDuel", -350), ("Bovada", -300))]
    got = SB.carry_rows({"date": "2026-W17", "recommendations": [_row(alt_lines=two)]}, "nfl", now=NOW)
    assert [(c["book"], c["odds"]) for c in got] == [("FanDuel", -350)], got
    # Once his game is under way the number is no longer one: nothing is written.
    began = {"date": "2026-W17", "recommendations": [_row(kickoff="2026-12-29T17:00:00Z", game_date="2026-12-29")],
             "games": [{"home": "DET", "away": "NYG", "date": "2026-12-29", "kickoff": "2026-12-29T17:00:00Z", "status": "in_progress"}]}
    late = dt.datetime(2026, 12, 29, 19, 0, tzinfo=dt.timezone.utc)
    assert SB.carry_rows(began, "nfl", now=late) == []


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
