"""The record-backed seat reaches the NBA and college football (engine/gamereport.RECORD_SEAT_SPORTS, 15 December 2026).

The owner: "we should add those if it makes money and see what other markets all other sports are missing and if they
make money then add them to the game report bets and parlays". A report card seats one pick a player and its tickets
are made of the card's picks, so a market that loses the seat on our chance alone never rides a parlay. On the public
record (read 15 December): college football's receiving-yards overs hit 65.4% on the Most Likely book (123-65, +0.28u)
and rode 4 legs, its receptions overs 61.4% (121-76, -2.30u) and 335 legs; the NBA's rebounds-plus-assists overs went
98-56 (+3.82u) and sat on 9 report cards. Since 15 December the NFL's seats go to the pick our record backs (the same
rule, tests/test_a_players_seat_goes_to_the_pick_our_record_backs.py). These hold:

  * in college football a pass catcher's seat goes to his yards over when the record backs it over his catches;
  * in the NBA a player's seat goes to his rebounds-plus-assists over when the record backs it over his rebounds;
  * hockey and college basketball keep chance alone; QB_RECORD_SEAT=off turns it off everywhere.

Offline. Run directly: `python3 tests/test_the_record_seat_reaches_the_nba_and_college_football.py`
"""
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R                                   # noqa: E402

BEHIND = {"n": 300, "need": 20, "rate": 0.61, "claimed": 0.65}      # hits under what we say
AHEAD = {"n": 300, "need": 20, "rate": 0.69, "claimed": 0.66}       # hits over it


def _row(player, market, p, line, team, opp, seen, tier="strong", side="OVER"):
    return {"player": player, "team": team, "opponent": opp, "market": market, "side": side, "line": line,
            "model_prob": p, "tier": tier, "matchup_strength": 1, "lane": "prop", "home": team, "away": opp,
            "record_seen": seen}


def _card(rows, sport):
    c = types.SimpleNamespace(sport=sport, featured=False, teams=(rows[0]["team"], rows[0]["opponent"]), g={})
    old = R._card_pool
    R._card_pool = lambda _c: rows
    try:
        return [(r["player"], r["market"]) for r in R._card_rows(c)]
    finally:
        R._card_pool = old


def _college():
    return [_row("Slot Star", "receptions", 0.63, 5.5, "OSU", "MICH", BEHIND),
            _row("Slot Star", "rec_yds", 0.615, 59.5, "OSU", "MICH", AHEAD)]


def _nba():
    return [_row("Glass Eater", "reb", 0.64, 8.5, "BOS", "NYK", BEHIND),
            _row("Glass Eater", "reb_ast", 0.625, 11.5, "BOS", "NYK", AHEAD)]


def test_college_football_seats_the_yards_the_record_backs():
    assert R.record_seat_on("cfb")
    assert _card(_college(), "cfb") == [("Slot Star", "rec_yds")]


def test_the_nba_seats_the_market_the_record_backs():
    assert R.record_seat_on("nba")
    assert _card(_nba(), "nba") == [("Glass Eater", "reb_ast")]


def test_hockey_and_college_basketball_keep_chance_alone_and_the_switch_turns_it_off():
    for sport in ("nhl", "cbb"):
        assert not R.record_seat_on(sport), sport
        assert _card(_nba(), sport) == [("Glass Eater", "reb")], sport
    os.environ[R.RECORD_SEAT_ENV] = "off"
    try:
        assert _card(_college(), "cfb") == [("Slot Star", "receptions")]
        assert _card(_nba(), "nba") == [("Glass Eater", "reb")]
    finally:
        os.environ.pop(R.RECORD_SEAT_ENV, None)


def test_the_record_behind_it_is_in_its_words():
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert R.RECORD_SEAT_SPORTS == ("nfl", "nba", "cfb")
    for words in ("hit 65.4% on the Most Likely book (123-65, +0.28u)", "(121-76, -2.30u)",
                  "went 98-56 (+3.82u at 0.1u a pick) and sat on 9 report cards", "lose on the reports, 78-46"):
        assert words in src, words


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
