"""A league's Pick of the Day is locked on its game's day, not the UTC date it was written (16 December 2026).

The owner: "once we make that selection for the pick of the day, it needs to stay like that." It did not. The
journal kept one pick a league a day, and the day was the UTC date of the moment it wrote the row. The site's day is
the Eastern one, so after 7 PM Eastern the UTC date was already tomorrow's: an evening pick for one of tonight's
late games found tomorrow's date empty, was written as a second pick for tonight, and took tomorrow's place. The
next day the league's real pick, the one its card showed as BET all day, was refused by the journal, so it was never
graded and nothing held the card to it. On 16 December the live journal held 15 December's SAS moneyline in the
16th's place: the NBA card showed the Pacers' moneyline, the journal could not record it, and the day's top pick
named nobody ("nba: the board has changed its pick since the one it locked today").

What these hold, each against the code before it:

  * an evening pick written after midnight UTC does not take the next day's place, and the next day's pick is
    journaled;
  * a league still journals only one pick for a game day (the lock itself is kept);
  * the readers of the lock (`locked_potd_picks`, so `locked_potd_keys` and the day's top pick, and
    `potd_results`) find a day's pick by its game's day, whatever UTC date it was written on;
  * `relock_potd` holds the card to that day's pick when yesterday's evening pick shares its UTC date.

    python3 tests/test_the_days_pick_is_locked_on_its_games_day.py
"""
from __future__ import annotations

import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import ledger                                     # noqa: E402

D0, D1 = "2026-12-15", "2026-12-16"      # an Eastern slate, and the next one


def _journal():
    """A throwaway journal: the suite never reads the box's."""
    return ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))


def _row(conn, ts, player, game_day, status="open", pnl=None, sport="nba", odds=-150):
    """A Pick of the Day row as the journal writes one, at a chosen moment."""
    conn.execute(
        "INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, hit_prob, stake_units, "
        "status, pnl_units, category, game_day) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts, sport, game_day, player, "moneyline", "OVER", 0.5, "FanDuel", odds, 0.6, 1.0, status, pnl,
         ledger.POTD_CATEGORY, game_day))
    conn.commit()


def _pick(team, game_date, odds=-138):
    """A qualifying game pick whose game is still to come."""
    return {"kind": "game", "market": "moneyline", "player": f"{team} ML", "team": team, "opponent": "GSW",
            "pick": team, "side": "", "line": None, "odds": odds, "book": "FanDuel", "game_date": game_date,
            "date": game_date, "kickoff": "23:30", "fair_prob": 0.6, "sharp_fair": 0.6, "sharp_anchored": True,
            "evidence": "sharp", "below_bar": ""}


def _days_ahead(n: int) -> str:
    return (datetime.datetime.utcnow().date() + datetime.timedelta(days=n)).isoformat()


def test_an_evening_pick_does_not_take_the_next_days_place():
    """Last night's late-game pick was written this UTC date (after midnight UTC, still last night in the East).
    The next game day's pick must still be journaled."""
    conn = _journal()
    utc_now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    last_night = _days_ahead(-1)
    _row(conn, utc_now, "SAS", last_night)               # 15 December's evening pick, written 16 December UTC
    tomorrow = _days_ahead(1)                            # a game still to come, so nothing refuses it as in play
    n = ledger.log_pick_of_the_day(conn, {"sport": "nba", "date": tomorrow, "pick": _pick("IND", tomorrow)})
    assert n == 1, "the next game day's pick was refused because last night's evening pick shares its UTC date"
    got = conn.execute("SELECT player, game_day FROM bets WHERE category=? ORDER BY id",
                       (ledger.POTD_CATEGORY,)).fetchall()
    assert [tuple(r) for r in got] == [("SAS", last_night), ("IND", tomorrow)], got


def test_a_league_still_journals_one_pick_a_game_day():
    """The lock itself is kept: a second, different pick for the same game day is refused."""
    conn = _journal()
    tomorrow = _days_ahead(1)
    assert ledger.log_pick_of_the_day(conn, {"sport": "nba", "date": tomorrow, "pick": _pick("IND", tomorrow)}) == 1
    assert ledger.log_pick_of_the_day(
        conn, {"sport": "nba", "date": tomorrow, "pick": _pick("BOS", tomorrow, odds=-120)}) == 0, \
        "a second pick for the same game day was journaled"
    # …and another league's pick that day is its own.
    nhl = dict(_pick("VGK", tomorrow), opponent="SJS")
    assert ledger.log_pick_of_the_day(conn, {"sport": "nhl", "date": tomorrow, "pick": nhl}) == 1


def test_the_readers_find_a_days_pick_by_its_games_day():
    """15 December's evening pick, written 00:30 UTC on the 16th, is the 15th's; the 16th's is the one written that
    afternoon for the 16th's game."""
    conn = _journal()
    _row(conn, f"{D1}T00:30:00", "SAS", D0)
    _row(conn, f"{D1}T15:51:30", "IND", D1)
    on_d1 = ledger.locked_potd_picks(conn, D1)
    assert on_d1["nba"]["player"] == "IND" and on_d1["nba"]["game_day"] == D1, on_d1
    assert ledger.locked_potd_keys(conn, D1)["nba"][0] == "IND"
    on_d0 = ledger.locked_potd_picks(conn, D0)
    assert on_d0["nba"]["player"] == "SAS", on_d0


def test_a_graded_pick_is_reported_on_its_games_day():
    conn = _journal()
    _row(conn, f"{D1}T00:30:00", "SAS", D0, status="won", pnl=0.51)
    _row(conn, f"{D1}T15:51:30", "IND", D1)
    assert ledger.potd_results(conn, D0)["nba"]["status"] == "won"
    assert ledger.potd_results(conn, D1) == {}, "today's open pick is not graded, and yesterday's is not today's"


def test_a_row_without_a_game_day_keeps_its_utc_date():
    """Rows journaled before `game_day` was filled have no other day, and keep the one they had."""
    conn = _journal()
    conn.execute(
        "INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, status, category, game_day) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (f"{D0}T16:00:00", "nfl", "2026-W15", "KC", "moneyline", "OVER", 0.5, "FanDuel", -150, "open",
         ledger.POTD_CATEGORY, None))
    conn.commit()
    assert ledger.locked_potd_picks(conn, D0)["nfl"]["player"] == "KC"
    assert ledger.potd_day_taken(conn, "nfl", D0) and not ledger.potd_day_taken(conn, "nfl", D1)


def test_the_card_is_held_to_its_days_pick_when_last_nights_shares_the_utc_date():
    """The board has moved off the 16th's locked pick; the card goes back to it, not to the 15th's evening pick and
    not to nothing."""
    conn = _journal()
    _row(conn, f"{D1}T00:30:00", "SAS", D0)
    _row(conn, f"{D1}T15:51:30", "IND", D1)
    payload = {"sport": "nba", "date": D1, "pick": _pick("BOS", D1, odds=-120)}
    out = ledger.relock_potd(payload, [], conn=conn, day=D1)
    assert (out.get("pick") or {}).get("player") == "IND", out.get("pick")
    assert out["pick"].get("locked") is True and out.get("relocked"), out


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
