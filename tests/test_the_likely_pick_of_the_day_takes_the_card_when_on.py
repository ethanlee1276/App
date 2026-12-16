"""Once it is on, each league's Pick of the Day is the Likely Pick of the Day; until then nothing changes
(engine/potd.attach and build_likely, engine/likelypotd; 16 December 2026).

The owner asked for Picks of the Day that hit more. The Likely Pick of the Day (S1, engine/shadowbook) is each
league's first row on the one board priced -200 to +120 at FanDuel or DraftKings; it switches in when its registered
test passes, or when the owner switches it on. On, the card is that row, says whose rule chose it ("source": "likely",
kept through a relock), its call is a bet, and the journal records it as the day's Pick of the Day. Off, the card is
the Pick of the Day's own. The fight card, with no one board, keeps its own either way.

    python3 tests/test_the_likely_pick_of_the_day_takes_the_card_when_on.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import ledger, likelypotd, potd                   # noqa: E402

# Tuesday 8 December 2026, 3 PM Eastern; the games tip at 7:30 PM Eastern (00:30Z on the 9th).
NOW = dt.datetime(2026, 12, 8, 20, 0, tzinfo=dt.timezone.utc)
TIP = "2026-12-09T00:30:00Z"


def _brow(player, odds, tier="top", book="draftkings", prob=0.62, **kw):
    r = {"player": player, "team": "BOS", "market": "pts", "market_label": "Points", "side": "OVER", "line": 20.5,
         "odds": odds, "book": book, "model_prob": prob, "implied_prob": 0.55, "tier": tier,
         "game_date": "2026-12-08", "kickoff": TIP}
    r.update(kw)
    return r


BOARD = [_brow("Too Heavy", -250), _brow("Not Main", 110, book="betmgm"),
         _brow("Started", -130, kickoff="2026-12-08T19:00:00Z"), _brow("Reserve", -140, reserve=True),
         _brow("The Pick", 110, tier="strong", prob=0.62), _brow("Runner Up", -150, tier="look")]


def _result(board=BOARD, sport="nba"):
    return {"sport": sport, "date": "2026-12-08", "most_likely": [dict(r) for r in board],
            "likely_board": {"rows": [dict(r) for r in board]}, "games": []}


class _Switch:
    """The owner's switch on (or off) for the length of a test, the verdict kept in a fresh folder."""

    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
        os.environ.pop("QB_LIKELY_POTD", None)
        self.was = likelypotd.OWNER_SWITCH
        likelypotd.OWNER_SWITCH = self.on
        return self

    def __exit__(self, *exc):
        likelypotd.OWNER_SWITCH = self.was


def test_off_the_card_is_the_pick_of_the_days_own():
    with _Switch(False):
        res = _result()
        potd.attach(res, "nba", now=NOW, prev={})
        card = res["pick_of_the_day"]
        assert card.get("source") is None, card
        assert card["pick"] is None or card["pick"].get("player") != "The Pick", card["pick"]


def test_on_the_card_is_the_one_boards_first_row_in_the_band():
    with _Switch(True):
        res = _result()
        line = potd.attach(res, "nba", now=NOW, prev={})
        card = res["pick_of_the_day"]
        assert card["source"] == "likely" and card["band"] == [-200, 120], card
        pick = card["pick"]
        assert pick["player"] == "The Pick" and pick["odds"] == 110 and pick["source"] == "likely", pick
        assert pick["tier_label"] == "Strong" and pick["model_prob"] == 0.62 and not pick["below_bar"], pick
        assert card["verdict"]["call"] == "bet" and card["verdict"]["odds"] == 110, card["verdict"]
        assert "the Likely Pick of the Day (Strong, our chance 62%)" in line, line


def test_on_a_day_with_nothing_in_the_band_says_why():
    with _Switch(True):
        res = _result(board=[_brow("Heavy", -260)])
        potd.attach(res, "nba", now=NOW, prev={})
        card = res["pick_of_the_day"]
        assert card["pick"] is None and card["verdict"]["call"] == "no bet", card
        assert card["note"].startswith("No pick today") and "-200..+120" in card["note"], card["note"]


def test_the_fight_card_keeps_its_own():
    with _Switch(True):
        res = _result(sport="ufc")
        potd.attach(res, "ufc", now=NOW, prev={})
        assert res["pick_of_the_day"].get("source") is None, res["pick_of_the_day"]


def test_a_relock_keeps_it_a_likely_pick():
    """The board moved on to another first row; the card goes back to the locked pick and still says whose it is."""
    with _Switch(True):
        res = _result()
        potd.attach(res, "nba", now=NOW, prev={})
        locked = ledger.potd_row_key(res["pick_of_the_day"]["pick"])
        moved = _result(board=[_brow("New First", -120)] + BOARD)
        potd.attach(moved, "nba", now=NOW, prev={})
        assert moved["pick_of_the_day"]["pick"]["player"] == "New First"
        out = potd.relock(moved["pick_of_the_day"], moved["most_likely"], locked)
        assert out["pick"]["player"] == "The Pick" and out["pick"]["locked"], out["pick"]
        assert out["pick"]["source"] == "likely" and out["verdict"]["call"] == "bet", out


def test_the_journal_records_it_as_the_days_pick_of_the_day():
    with _Switch(True):
        res = _result()
        potd.attach(res, "nba", now=NOW, prev={})
        conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))
        assert ledger.log_pick_of_the_day(conn, res["pick_of_the_day"]) == 1
        row = conn.execute("SELECT player, market, odds, hit_prob, grade, category, game_day FROM bets").fetchone()
        assert tuple(row) == ("The Pick", "pts", 110, 0.62, "Likely Pick of the Day", ledger.POTD_CATEGORY,
                              "2026-12-08"), tuple(row)
        assert ledger.LIKELY_POTD_GRADE == "Likely Pick of the Day"


GAME_LINE = {"player": "IND", "team": "IND", "opponent": "BOS", "market": "moneyline", "side": "OVER", "line": 0.5,
             "odds": -138, "book": "fanduel", "fair_prob": 0.61, "evidence": "sharp", "game_date": "2026-12-08",
             "kickoff": TIP}


def _journal_with(card):
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))
    assert ledger.log_pick_of_the_day(conn, card) == 1
    return conn


def test_a_lock_from_before_the_switch_keeps_its_own_card():
    """The switch day: the NBA journaled its game line before the switch reached the box. The Likely card the next
    build makes is held to that lock, and shows it as what it is: the Pick of the Day's own band, no Likely mark."""
    conn = _journal_with({"sport": "nba", "date": "2026-12-08", "pick": dict(GAME_LINE, below_bar="")})
    assert conn.execute("SELECT grade FROM bets").fetchone()[0] == "Pick of the Day"
    with _Switch(True):
        res = _result()
        potd.attach(res, "nba", now=NOW, prev={})
        assert res["pick_of_the_day"]["source"] == "likely"
        out = ledger.relock_potd(res["pick_of_the_day"], res["most_likely"] + [dict(GAME_LINE)], conn=conn,
                                 day="2026-12-08")
    assert out["pick"]["player"] == "IND" and out["pick"]["locked"], out["pick"]
    assert "source" not in out and "source" not in out["pick"] and "tier_label" not in out["pick"], out
    assert out["band"] == [potd.MIN_ODDS, potd.effective_max_odds()] and out["verdict"]["call"] == "bet", out


def test_a_likely_lock_stays_a_likely_pick_when_the_board_moves_on():
    with _Switch(True):
        res = _result()
        potd.attach(res, "nba", now=NOW, prev={})
        conn = _journal_with(res["pick_of_the_day"])
        moved = _result(board=[_brow("New First", -120)] + BOARD)
        potd.attach(moved, "nba", now=NOW, prev={})
        out = ledger.relock_potd(moved["pick_of_the_day"], moved["most_likely"], conn=conn, day="2026-12-08")
    assert out["pick"]["player"] == "The Pick" and out["pick"]["source"] == "likely", out["pick"]
    assert out["source"] == "likely" and out["band"] == [-200, 120], out


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
