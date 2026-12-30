"""A football game's page has the win chance of every play, as basketball's has.

Recorded on the night of 29 December 2026, Oklahoma State at Clemson, 21-7 in the second quarter: the scoreboard's
six plays each carried ESPN's win chance and our 0-10 rating, and the game's own file, with 92 plays, carried
neither on any of them. The card's rows were rated (espnplays.football_plays); the file's are written drive by drive
(espnplays.football_drives) and never were, so football's page drew no Win chance line, its finals named no play of
the game, and no phone was ever told of a football game's big moment.

    python3 tests/test_a_football_games_page_has_its_win_chance.py
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import livescore_build as LB                                 # noqa: E402
from engine import finals, pushmine                          # noqa: E402

DETAIL = open(os.path.join(ROOT, "web", "js", "detail.js"), encoding="utf-8").read()


def _play(pid, kind, period, clock, away, home, scoring=False, yards=0):
    return {"id": pid, "type": {"text": kind}, "period": {"number": period}, "clock": {"displayValue": clock},
            "awayScore": away, "homeScore": home, "scoringPlay": scoring, "statYardage": yards,
            "wallclock": f"2026-12-30T00:0{int(pid[-1])}:00Z", "start": {"down": 1, "distance": 10, "yardsToEndzone": 40}}


def _payload():
    """ESPN's summary: two drives, the one in progress listed twice as it is live, and the chance after each play."""
    first = {"id": "d1", "team": {"abbreviation": "OKST", "id": "197"}, "offensivePlays": 3, "yards": 75,
             "timeElapsed": {"displayValue": "3:01"}, "displayResult": "Touchdown",
             "plays": [_play("p1", "Kickoff", 1, "15:00", 0, 0), _play("p2", "Rush", 1, "14:10", 0, 0, yards=6),
                       _play("p3", "Passing Touchdown", 1, "12:39", 7, 0, True, 30)]}
    now = {"id": "d2", "team": {"abbreviation": "CLEM", "id": "228"}, "offensivePlays": 2, "yards": 80,
           "timeElapsed": {"displayValue": "1:02"},
           "plays": [_play("p4", "Rush", 4, "0:48", 7, 0, yards=4),
                     _play("p5", "Passing Touchdown", 4, "0:20", 7, 8, True, 76)]}
    chance = {"p1": .62, "p2": .60, "p3": .41, "p4": .12, "p5": .97}
    return {"drives": {"previous": [first, now], "current": now},
            "winprobability": [{"playId": k, "homeWinPercentage": v} for k, v in chance.items()]}


def _doc(state="live"):
    g = {"event_id": "401874425", "home": "CLEM", "away": "OKST", "home_name": "Clemson", "away_name": "Oklahoma State",
         "live": {"state": state, "home_score": 8, "away_score": 7, "period": "Q4", "clock": "0:20"}, "players": []}
    return LB.pbp_doc("cfb", g, _payload())


def test_every_play_of_the_file_has_its_chance_and_rating():
    doc = _doc()
    assert [p["id"] for p in doc["plays"]] == ["p1", "p2", "p3", "p4", "p5"], [p["id"] for p in doc["plays"]]
    assert [p.get("wp") for p in doc["plays"]] == [62.0, 60.0, 41.0, 12.0, 97.0]
    assert [p.get("wpa") for p in doc["plays"]] == [None, -2.0, -19.0, -29.0, 85.0]
    assert all(isinstance(p.get("rating"), float) for p in doc["plays"])
    inside = [p for d in doc["drives"] for p in d["plays"]]
    assert [p.get("wp") for p in inside] == [62.0, 60.0, 41.0, 12.0, 97.0], "the drives' own rows too"
    assert doc["plays"][-1]["rating"] > 9 and doc["plays"][-1]["swing"] == "go_ahead"


def test_a_summary_without_the_list_costs_nothing():
    pay = _payload()
    pay.pop("winprobability")
    g = {"event_id": "1", "home": "CLEM", "away": "OKST", "live": {"state": "live"}, "players": []}
    doc = LB.pbp_doc("cfb", g, pay)
    assert len(doc["plays"]) == 5 and not any("wp" in p for p in doc["plays"])


def test_the_final_names_the_play_and_the_phone_hears_of_it():
    title, body = finals.message(_doc("final"))
    assert title == "Final: OKST 7–8 CLEM" and body.startswith("Play of the game: ") and "Passing Touchdown" in body, body
    assert _doc()["plays"][-1]["rating"] >= pushmine.CLUTCH_MIN, "a football game's swing can reach a phone"


def test_the_page_draws_the_line():
    node = shutil.which("node")
    if not node:
        return

    def fn(name):
        i = DETAIL.index(f"function {name}(")
        return DETAIL[i:DETAIL.index("\n}\n", i) + 3]
    js = ("const escapeHtml = (s) => String(s); const escapeAttr = (s) => String(s); const WP_W = 320, WP_H = 110;\n"
          + "".join(fn(n) for n in ("pbpWinRows", "pbpWinIsOurs", "pbpWinChartHTML"))
          + f"\nconsole.log(JSON.stringify(pbpWinChartHTML({json.dumps(_doc())}, 'cfb')));")
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    card = json.loads(out.stdout)
    assert "Win chance" in card and "CLEM 97% now" in card, card[:200]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
