"""A football drive that is still going shows no time of "0:00" and does not start on the goal line.

Recorded on 29 December 2026, Oklahoma State at Clemson: ESPN files a running drive's time as "0:00" and its start as
yard line 0 until the drive is over. The Live tab's card said "CLEM DRIVE, 3 PLAYS, 27 YD, 0:00", the game page "3 plays,
27 yards, 0:00", and the field under the score drew 64 yards of drive from Clemson's goal line; it had begun on their 37.

    python3 tests/test_a_running_drive_has_no_made_up_time_or_start.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import espnplays as E  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _play(i, down, yard, clock, text="Rush", yards=0):
    return {"id": f"p{i}", "sequenceNumber": str(i), "period": {"number": 2}, "clock": {"displayValue": clock},
            "start": {"down": down, "distance": 10 if down else 0, "yardLine": yard}, "end": {"yardLine": yard + yards},
            "statYardage": yards, "type": {"text": text}, "awayScore": 24, "homeScore": 7}


def _drive(**over):
    """Clemson's drive as the feed had it at 00:08Z: a kickoff (filed "1st and 10" at the kicker's 35), then three plays
    from their own 37."""
    d = {"id": "40187442519", "offensivePlays": 3, "yards": 27, "timeElapsed": {"displayValue": "0:00"},
         "start": {"period": {"number": 2}, "yardLine": 0}, "team": {"abbreviation": "CLEM", "id": "228"},
         "plays": [_play(1, 1, 65, "0:49", "Kickoff"), _play(2, 1, 37, "0:49", "Pass Reception", 23), _play(3, 1, 60, "0:49", yards=4),
                   _play(4, 2, 64, "0:35", "Pass Incompletion")]}
    d.update(over)
    return d


def _payload(cur, previous=()):
    return {"drives": {"current": cur, "previous": list(previous)}}


def test_the_cards_drive_line_leaves_the_time_out_and_starts_at_the_first_snap():
    got = E.current_drive(_payload(_drive()), "cfb")
    assert got["elapsed"] == "" and got["start_yard_line"] == 37, got
    assert got["plays"] == 3 and got["yards"] == 27 and got["team"] == "CLEM", got


def test_the_pages_list_of_drives_does_too():
    done = _drive(id="40187442516", offensivePlays=9, yards=24, timeElapsed={"displayValue": "3:12"},
                  start={"period": {"number": 2}, "yardLine": 22}, displayResult="Interception")
    rows = E.football_drives(_payload(_drive(), [done, _drive()]), "cfb")
    assert [(r["elapsed"], r["start_yard_line"]) for r in rows] == [("3:12", 22), ("", 37)], rows


def test_a_drive_with_no_snap_yet_has_no_start_and_a_finished_one_keeps_what_the_feed_says():
    kick = E.current_drive(_payload(_drive(plays=[_play(1, 1, 65, "0:49", "Kickoff")], offensivePlays=0, yards=0)), "cfb")
    assert kick["start_yard_line"] is None and kick["elapsed"] == "", kick
    over = E.current_drive(_payload(_drive(displayResult="End of Half")), "cfb")
    assert over["elapsed"] == "0:00" and over["start_yard_line"] == 0 and over["result"] == "End of Half", over
    real = E.current_drive(_payload(_drive(timeElapsed={"displayValue": "0:14"}, start={"period": {"number": 2}, "yardLine": 25})), "cfb")
    assert real["elapsed"] == "0:14" and real["start_yard_line"] == 25, real


def test_the_cards_drive_line_goes_once_the_drive_is_over():
    assert "const driveLine = d && d.team && !d.result ? `<div class=\"lb-drive\">" in APP


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
