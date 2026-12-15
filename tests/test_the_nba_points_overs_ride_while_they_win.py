"""The NBA's points overs ride the tickets while they are winning (15 December 2026).

The owner, asked whether the NBA reports' points overs should ride the parlays and SGPX: "Yes if they are winning".
They have ridden since 14 December (5a8b513c: the legs read the bench as the record left it, and the record lifted
the NBA's points on 10 December, 61 Edge picks graded since at +10.8%), and a lift is for good. So the condition is
read every build, on the reports' own picks (engine/gameparlays.WINNING_LEGS, `winning_book`, `winning_rides`):

  * a points over is a leg while its last WINNING_LAST settled report picks hit at least as often as the league's
    other report picks over the same days, less WINNING_SLACK; behind that it rides no ticket until it catches up,
    and the heartbeat's census says "not_winning";
  * under WINNING_MIN settled the record is too short to judge and the bench's word stands;
  * nothing else moves: the points unders, the other markets and the other leagues ride as before;
  * no ledger on file, a ledger that cannot be read, or QB_WINNING_LEGS=off: every leg rides as the bench leaves it,
    and a failure is said once (WINNING_ERROR). The read never writes a file.

Run directly: `python3 tests/test_the_nba_points_overs_ride_while_they_win.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP          # noqa: E402
from engine import ledger as L                # noqa: E402

RELEASED = {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": "2026-12-10", "n": 61,
                                                "roi": 0.1083, "words": "points"}}}}
GAME = {"home": "BOS", "away": "NYK", "date": "2099-11-12", "kickoff": "19:30"}


def _row(player, market, side, line, p, odds=-220):
    return {"player": player, "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "position": "F",
            "market": market, "market_label": market, "side": side, "line": line, "odds": odds, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def _board():
    return {"date": "2099-11-12", "games": [dict(GAME)], "recommendations": [],
            "most_likely": [_row("Scoring Wing", "pts", "Over", 18.5, 0.66), _row("Big Man", "pts", "Under", 14.5, 0.66),
                            _row("Good Wing", "reb", "Over", 4.5, 0.66), _row("Point Guard", "ast", "Over", 5.5, 0.66)]}


def _ledger(points_won, points_n, others_won=66, others_n=100, sport="nba"):
    """A ledger holding settled report picks: ``points_n`` points overs (``points_won`` of them won) and ``others_n``
    other report picks over the same days."""
    path = Path(tempfile.mkdtemp()) / "ledger.db"
    conn = L.connect(path)
    day0 = dt.date(2026, 12, 1)
    rows = []
    for i in range(points_n):
        rows.append((sport, (day0 + dt.timedelta(days=i % 14)).isoformat(), f"Scorer {i}", "pts", "OVER",
                     "won" if i < points_won else "lost"))
    for i in range(others_n):
        rows.append((sport, (day0 + dt.timedelta(days=i % 14)).isoformat(), f"Other {i}", "reb", "OVER",
                     "won" if i < others_won else "lost"))
    # A pick in another book is no report pick, and an open one is not settled: neither counts.
    rows.append((sport, day0.isoformat(), "Main Book", "pts", "OVER", "lost"))
    conn.executemany("INSERT INTO bets (sport, date, player, market, side, status, category) VALUES (?,?,?,?,?,?,?)",
                     [r + ("report",) for r in rows[:-1]] + [rows[-1] + ("main",)])
    conn.execute("INSERT INTO bets (sport, date, player, market, side, status, category) VALUES "
                 "('nba', '2026-12-14', 'Open Man', 'pts', 'OVER', 'open', 'report')")
    conn.commit()
    conn.close()
    return path


class _World:
    """The stake plan as the export left it (NBA points lifted) and the ledger at ``path``, for one block."""

    def __init__(self, path):
        self.path, self.was = path, None

    def __enter__(self):
        self.was = (L.stake_plan, L.DEFAULT_DB)
        L.stake_plan = lambda conn=None: RELEASED
        L.DEFAULT_DB = self.path
        GP._WINNING.update(at=0.0, path=None, book={})
        GP._BOARD_LEGS.clear()
        return self

    def __exit__(self, *exc):
        L.stake_plan, L.DEFAULT_DB = self.was
        GP._WINNING.update(at=0.0, path=None, book={})
        GP._BOARD_LEGS.clear()
        return False


def _legs():
    return {(l["player"], l["market"], str(l["side"]).upper()) for l in GP.legs_for(_board(), "nba")}


def test_winning_points_overs_ride_the_tickets():
    # 45-24 like the reports to 14 December, against the league's 66%: within the slack, so they ride.
    with _World(_ledger(39, 60)):
        book = GP.winning_book()
        cell = book[("nba", "pts", "OVER")]
        assert cell["n"] == 60 and cell["won"] == 39 and cell["others_n"] == 100 and cell["rides"], cell
        legs = _legs()
        assert ("Scoring Wing", "pts", "OVER") in legs and ("Big Man", "pts", "UNDER") in legs, legs


def test_points_overs_that_fall_behind_ride_no_ticket_until_they_catch_up():
    with _World(_ledger(30, 60)):
        cell = GP.winning_book()[("nba", "pts", "OVER")]
        assert cell["rate"] == 0.5 and cell["others"] == 0.66 and not cell["rides"], cell
        legs = _legs()
        assert ("Scoring Wing", "pts", "OVER") not in legs, "50% against the league's 66%: off the tickets"
        assert {("Big Man", "pts", "UNDER"), ("Good Wing", "reb", "OVER"), ("Point Guard", "ast", "OVER")} <= legs, \
            "nothing else moves"
        # The heartbeat's census says why.
        picks = [{"player": "Scoring Wing", "market": "pts", "side": "OVER", "line": 18.5},
                 {"player": "Good Wing", "market": "reb", "side": "OVER", "line": 4.5}]
        fates = GP._picks_census(_board(), "nba", GAME, picks, now=dt.datetime(2099, 11, 12, 12, 0))
        assert fates.get("not_winning") == 1 and fates.get("strong") == 1, fates
    assert "not_winning" in GP.PICK_FATES and GP.PICK_FATES.index("not_winning") == GP.PICK_FATES.index("benched") + 1


def test_the_slack_and_the_window():
    # 61% against 66%: inside WINNING_SLACK (five points), so they ride; 60% is just outside... at exactly the slack
    # they still ride.
    with _World(_ledger(37, 60)):                       # 61.7%
        assert GP.winning_book()[("nba", "pts", "OVER")]["rides"]
    with _World(_ledger(36, 60, others_won=65)):        # 60.0% against 65.0%: exactly the slack, rides
        assert GP.winning_book()[("nba", "pts", "OVER")]["rides"]
    with _World(_ledger(35, 60, others_won=65)):        # 58.3% against 65.0%: behind
        assert not GP.winning_book()[("nba", "pts", "OVER")]["rides"]
    # Only the last WINNING_LAST settled are read.
    with _World(_ledger(80, 120)):
        assert GP.winning_book()[("nba", "pts", "OVER")]["n"] == GP.WINNING_LAST


def test_a_record_too_short_to_judge_leaves_the_bench_its_word():
    with _World(_ledger(2, GP.WINNING_MIN - 1)):        # 2 of 29: too short to say
        cell = GP.winning_book()[("nba", "pts", "OVER")]
        assert cell["n"] == GP.WINNING_MIN - 1 and cell["rides"], cell
        assert ("Scoring Wing", "pts", "OVER") in _legs()


def test_the_switch_and_a_ledger_that_is_not_there_or_will_not_read():
    path = _ledger(30, 60)
    with _World(path):
        os.environ[GP.WINNING_ENV] = "off"
        try:
            assert GP.winning_book() == {} and ("Scoring Wing", "pts", "OVER") in _legs(), "switched off: rides"
        finally:
            os.environ.pop(GP.WINNING_ENV, None)
    gone = Path(tempfile.mkdtemp()) / "nothing" / "ledger.db"
    with _World(gone):
        assert GP.winning_book() == {} and ("Scoring Wing", "pts", "OVER") in _legs()
        assert not gone.exists() and not gone.parent.exists(), "the read never writes a file"
    junk = Path(tempfile.mkdtemp()) / "ledger.db"
    junk.write_text("not a database", encoding="utf-8")
    with _World(junk):
        assert GP.winning_book() == {} and GP.WINNING_ERROR, "a ledger that will not read: said, and rides"
        assert ("Scoring Wing", "pts", "OVER") in _legs()


def test_only_the_named_cells_are_judged():
    book = {("nba", "pts", "OVER"): {"rides": False}}
    ride = GP.winning_rides
    assert not ride("nba", {"market": "pts", "side": "Over"}, book) and not ride("nba", {"market": "PTS", "side": "o"},
                                                                                  book)
    assert ride("nba", {"market": "pts", "side": "Under"}, book) and ride("nba", {"market": "reb", "side": "Over"}, book)
    assert ride("cbb", {"market": "pts", "side": "Over"}, book) and ride("nfl", {"market": "pts", "side": "Over"}, book)
    assert ride("nba", {"market": "pts", "side": "Over"}, {}) and ride("nba", None, book), "no record on hand: rides"
    assert GP.WINNING_LEGS == {"nba": (("pts", "OVER"),)}


def test_the_rule_reads_in_the_leg_filter_after_the_bench():
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    bench = src.index("if market_benched(sport, leg.get(\"market\"), plan) and not forward_admitted(sport, leg):")
    rule = src.index("if not winning_rides(sport, leg, winning):")
    assert bench < rule
    assert "Yes if they are winning" in src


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
                import traceback
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
