"""A college football play shows its quarter alone where the feed's clock had not moved, never a clock five minutes old.

29 December 2026, Oklahoma State at Clemson: ESPN's college feed moves a play's clock at a punt, a time-out and most
scores, and every play between carries the last one, so a drive of eleven plays read "Q1 13:34" on every row, and a
touchdown caught at 9:12 said 12:39 (engine/sources/espnplays._stuck_clocks). 81 of the game's first 107 plays. The NFL's
feed has each play's own clock and is left as it is.

    python3 tests/test_a_college_play_shows_no_clock_the_feed_never_moved.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import espnplays as E                    # noqa: E402

#: The second quarter as the feed had it: (clock, what, a score).
SECOND = [("15:00", "Rush", 0), ("15:00", "Pass Reception", 0), ("12:39", "Passing Touchdown", 1), ("12:39", "Kickoff", 0), ("12:39", "Pass Reception", 0),
          ("12:39", "Rush", 0), ("12:39", "Passing Touchdown", 1), ("9:12", "Kickoff", 0), ("9:12", "Pass Reception", 0), ("4:55", "Passing Touchdown", 1),
          ("4:51", "Kickoff", 0), ("2:00", "Timeout", 0), ("1:49", "Timeout", 0), ("1:39", "Pass Interception Return", 0), ("1:49", "Rush", 0),
          ("0:56", "Field Goal Good", 1)]
SHOWN = ["15:00", "", "12:39", "", "", "", "9:12", "9:12", "", "4:55", "4:51", "2:00", "1:49", "1:39", "", "0:56"]


def _payload():
    play = lambda i, q, clock, what, score: {
        "id": str(i), "sequenceNumber": str(i), "type": {"text": what}, "period": {"number": q}, "clock": {"displayValue": clock}, "scoringPlay": bool(score),
        "awayScore": 0, "homeScore": 0, "wallclock": "2026-12-29T23:30:00Z", "start": {"down": 1, "distance": 10}, "end": {}, "statYardage": 5}
    rows = [play(i, 2, *r) for i, r in enumerate(SECOND)] + [play(90, 3, "15:00", "Kickoff", 0), play(91, 3, "15:00", "Rush", 0)]
    return {"drives": {"previous": [{"id": "1", "team": {"id": "228", "abbreviation": "CLEM"}, "plays": rows[:9]},
                                    {"id": "2", "team": {"id": "197", "abbreviation": "OKST"}, "plays": rows[9:]}]}}


def test_a_clock_the_quarter_has_shown_is_left_out():
    for rows in (E.football_plays(_payload(), "cfb", 0), [r for d in E.football_drives(_payload(), "cfb") for r in d["plays"]]):
        assert [r["clock"] for r in rows if r["period"] == 2] == SHOWN, [(r["clock"], r["event"]) for r in rows]
        assert [r["clock"] for r in rows if r["period"] == 3] == ["15:00", ""], "a new quarter starts its own list"
    assert [r["clock"] for r in E.football_plays(_payload(), "cfb", 6)] == ["1:49", "1:39", "", "0:56", "15:00", ""], "the card's last six, read in the whole game"


def test_the_nfls_rows_keep_theirs():
    rows = E.football_plays(_payload(), "nfl", 0)
    assert [r["clock"] for r in rows if r["period"] == 2] == [c for c, _w, _s in SECOND]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
