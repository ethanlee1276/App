"""A big moment's alert names the player who made it, and reaches the people who follow him.

Recorded on 29 December 2026, Syracuse at Florida State: Kam Taylor's go-ahead jump shot. ESPN names a basket with an
assist twice over (`player`, and `players` with the passer after him) and one without only as `player`: 128 of the
461 baskets recorded in the first quarter of an hour. The alert read `players` alone, so an unassisted winner said
"Jump Shot, Q1, 9:23" with nobody's name, and a member following Kam Taylor was not told. College basketball's halves
were called quarters.

    python3 tests/test_a_big_moment_names_who_did_it.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_DIR = tempfile.mkdtemp()
os.environ["QB_ACCOUNTS_DB"] = os.path.join(_DIR, "accounts.db")

from engine import accounts as A                                  # noqa: E402
from engine import alerts as AL                                   # noqa: E402
from engine import finals as FN                                   # noqa: E402
from engine import pushalerts as PA                               # noqa: E402
from engine import pushmine as PM                                 # noqa: E402

NOW = 1_760_000_000.0

#: The two shapes, as recorded (cbb_401918093.json): alone, and with the man who passed to him.
ALONE = {"kind": "hoops", "id": "401918093101", "period": 1, "clock": "9:23", "team": "FSU", "player": "Kam Taylor",
         "event": "Jump Shot", "scoring": True, "points": 3, "away_score": 12, "home_score": 13, "wp": 49.1, "wpa": 6.2,
         "swing": "go_ahead", "rating": 2.9}
PASSED = dict(ALONE, id="401918093190", clock="0:45", away_score=23, home_score=26, rating=4.0,
              players=["Kam Taylor", "Anthony Robinson II"])


def _doc(plays, league="cbb", state="live"):
    return {"league": league, "event_id": "401918093", "home": "FSU", "away": "SYR", "plays": plays, "players": [],
            "live": {"state": state, "away_score": 23, "home_score": 26}}


def test_a_basket_without_an_assist_has_a_name():
    title, body = PM.clutch_line(_doc([]), ALONE)
    assert title == "Go-ahead: SYR 12–13 FSU", title
    assert body == "Kam Taylor — Jump Shot, 1st half, 9:23. Rated 2.9.", body
    assert PM.clutch_line(_doc([]), PASSED)[1] == "Kam Taylor — Jump Shot, 1st half, 0:45. Rated 4.0."


def test_the_final_names_him_too():
    _t, body = FN.message(_doc([ALONE], state="final"))
    assert body == "Play of the game: Kam Taylor — Jump Shot, 1st half, 9:23 (2.9).", body


def test_each_league_counts_its_own_periods():
    def when(league, period):
        return PM.clutch_line(_doc([], league), dict(ALONE, period=period))[1].split(", ")[1]
    assert [when("cbb", n) for n in (1, 2, 3, 4)] == ["1st half", "2nd half", "overtime", "overtime"]
    assert [when("nba", n) for n in (1, 4, 5)] == ["Q1", "Q4", "overtime"]
    assert [when("nhl", n) for n in (1, 3, 4)] == ["period 1", "period 3", "overtime"]


def test_the_people_who_follow_him_hear_it():
    conn = A.connect()
    try:
        PM.ensure_tables(conn)
        code, out = A.create_user(conn, "fan@example.com", "correct horse battery", confirmed=True)
        assert code == 200, out
        PA.subscribe(conn, "https://fcm.googleapis.com/fcm/send/clutch1:APA91bHxyz", topics=["clutch"], user_id=out["id"])
        AL.add_watch(conn, out["id"], "player", "Kam Taylor")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cbb_401918093.json"
            for n, plays in enumerate(([], [dict(ALONE, rating=8.9)])):
                p.write_text(json.dumps(_doc(plays)))
                os.utime(p, (NOW + 30 * n, NOW + 30 * n))
                told = PM.clutch_pass(conn, d, now=NOW + 30 * n + 5)
        assert told == 1, "the member who follows him is told of his own basket"
    finally:
        conn.close()


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
