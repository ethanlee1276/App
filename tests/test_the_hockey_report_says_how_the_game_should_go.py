"""The hockey report says how the game should go (7 December 2026).

Ethan: "I feel like NFL is pretty dialed in ... but NHL and NBA and all those other sports could be doing better and
have more information." Basketball's report says its game environment (the pace, the total against the league's
average game); football's says how the game could go; hockey's said neither. What these hold:
  * the hockey tape carries the league's own averages, each team's goals and shots a game over every team
    (engine/nhl/scan.tape "league");
  * hockey's report says tonight's total against the league's average game, high, low or close (a total at least
    GOALS_SAID from it), and grades it on the final in goals (engine/reportfacts: a hockey game's total in goals, a
    baseball game's in runs, basketball's and football's in points as before);
  * it says a busy night for both goalies, or a tight-checking one, when the two sides' shots taken and allowed run at
    least SHOTS_SAID from the league's average game, with the numbers behind it;
  * a tape without the league's averages (a board built before this) writes no section, and the section sits in the
    NFL's place for how the game goes (gamereport.REPORT_ORDER).

    python3 tests/test_the_hockey_report_says_how_the_game_should_go.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import gamereport as R  # noqa: E402
from engine import leaguereport as L  # noqa: E402
from engine import reportfacts as F  # noqa: E402
from engine.nhl import scan as S  # noqa: E402


class _Fixtures:
    """The every-league report test's boards, imported when a test needs them (tests/test_doctor: no test file
    imports another at module scope)."""
    def __getattr__(self, attr):
        import importlib
        return getattr(importlib.import_module("test_every_league_gets_a_game_report"), attr)


E = _Fixtures()


def _report(league=None, total=6.5):
    board = copy.deepcopy(E._nhl_board())
    g = board["games"][0]
    g["total"] = total
    if league is not None:
        g["nhl_tape"]["league"] = league
    L.attach(board, "nhl")
    return board["game_reports"][0]


def _script(rep):
    return next((s for s in rep["sections"] if s["key"] == "script"), None)


def _items(sec):
    out = []
    for b in sec["blocks"]:
        for x in b.get("items") or []:
            out.append(x if isinstance(x, str) else (x.get("text") or ""))
    return out


def test_the_tape_carries_the_leagues_own_game():
    teams = {"BOS": {"gf": 3.0, "sog_for": 30.0}, "TOR": {"gf": 3.4, "sog_for": 32.0}, "MTL": {"gf": 2.6}}
    t = S.tape("TOR", "BOS", teams, {})
    assert t["league"] == {"gf": 3.0, "sog_for": 31.0}, t["league"]
    assert S.tape("TOR", "BOS", {}, {})["league"] == {}


def test_a_high_total_and_a_busy_night_are_said_with_their_numbers():
    rep = _report({"gf": 3.05, "sog_for": 27.5})
    sec = _script(rep)
    assert sec and sec["title"] == "How the game should go", [s["key"] for s in rep["sections"]]
    text = " ".join(_items(sec))
    assert "The total, 6.5, is 0.4 goals over the league's average game (6.1): a higher-scoring night by the line" \
        in text, text
    # TOR takes 33.2 and BOS allows 31.5 (32.35); BOS takes 28.1 and TOR allows 27.0 (27.55): 59.9 against 55
    assert "A busy night for both goalies: about 59.9 shots between them (BOS 27.6, TOR 32.4" in text, text
    assert "against 55 in the league's average game" in text, text
    keys = [s["key"] for s in rep["sections"]]
    assert keys.index("injuries") < keys.index("script") < keys.index("watch"), keys


def test_a_low_total_and_an_average_night():
    sec = _script(_report({"gf": 3.3, "sog_for": 29.8}, total=5.5))
    text = " ".join(_items(sec))
    assert "The total, 5.5, is 1.1 goals under the league's average game (6.6): a tighter, lower-scoring night" in text
    assert "busy night" not in text and "tight-checking" not in text, "59.9 against 59.6: neither"
    sec = _script(_report({"gf": 3.1}, total=6.5))
    assert "The total, 6.5, is close to the league's average game (6.2)" in " ".join(_items(sec))


def test_a_tape_without_the_leagues_averages_writes_no_section():
    assert _script(_report()) is None
    assert "nhl_script" in [f.__name__ for f in L.NHL[0]]
    assert "script" in R.REPORT_ORDER


def test_the_total_is_graded_in_goals():
    claim = {"kind": "scoring", "avg": 6.1, "total": 6.5, "read": "high", "unit": "goals"}
    g = {"away": "BOS", "home": "TOR", "live": {"state": "final", "away_score": 2, "home_score": 3}}
    got = F.claim_grade("nhl", claim, None, g, {})
    assert got["status"] == "wrong" and got["words"] == "Wrong: 5 goals, 1.1 under the average game (6.1).", got
    claim2 = {"kind": "scoring", "avg": 8.8, "read": "high"}
    g2 = {"away": "NYY", "home": "BOS", "live": {"state": "final", "away_score": 6, "home_score": 5}}
    assert F.claim_grade("mlb", claim2, None, g2, {})["words"] == "Right: 11 runs, 2.2 over the average game (8.8)."
    g3 = {"away": "MIA", "home": "BOS", "live": {"state": "final", "away_score": 100, "home_score": 120}}
    assert F.claim_grade("nba", {"kind": "scoring", "avg": 230, "read": "low"}, None, g3, {})["words"] \
        == "Right: 220 points, 10 under the average game (230)."


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
