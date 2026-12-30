"""The "picks are up" alert says the right day and whose picks it counts (30 December 2026).

College football's said "Saturday's college football picks are up" whatever the day: on the three bowls of Tuesday the
29th, and on every weekday game before them. And its number, like the morning email's "6 picks on the board today", is
the Edge picks alone, on a board whose Most Likely page and reports have ten times as many; a game bet we staked was
left out of it, where the Edge page's own "On tonight" tile counts it.

CONTROL: on the code before it all three tests fail."""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import digest, pushalerts as P                          # noqa: E402

TUE = dt.date(2026, 12, 29)
PICK = {"player": "A Back", "market": "rush_yds", "side": "OVER", "line": 60.5, "odds": -110, "book": "FanDuel",
        "ev_per_unit": 0.05, "recommended": True}


def _said(file, date, today, games=0):
    web = Path(tempfile.mkdtemp())
    (web / "data").mkdir()
    (web / "data" / file).write_text(json.dumps({
        "date": date, "recommendations": [PICK, {**PICK, "player": "B Back"}, {**PICK, "recommended": False}],
        "game_bets": [{"pick_label": "Home -3", "recommended": True}] * games}), encoding="utf-8")
    got = [m for m in P.due({}, web, today) if m["kind"] == "posted"]
    assert len(got) == 1, got
    return got[0]["title"], got[0]["body"], web


def test_a_boards_picks_are_its_own_days():
    cfb = {s: f for s, f, _l in P.LEAGUES}["cfb"]
    assert _said(cfb, "2026-12-29", TUE)[0].startswith("Today’s "), _said(cfb, "2026-12-29", TUE)[0]
    assert _said(cfb, "2027-01-01", TUE)[0].startswith("Friday’s ")
    assert _said(cfb, "2026-10-03", dt.date(2026, 10, 1))[0].startswith("Saturday’s ")
    names = {s: f for s, f, _l in P.LEAGUES}
    assert _said(names["nba"], "2026-12-29", TUE)[0].startswith("Tonight’s ")
    assert _said(names["nfl"], "2026-W17", TUE)[0].startswith("This week’s ")


def test_the_number_is_the_edge_picks_with_the_game_bets():
    names = {s: f for s, f, _l in P.LEAGUES}
    assert _said(names["nba"], "2026-12-29", TUE)[1] == "2 Edge picks on the board — see them before the lines move."
    assert _said(names["nba"], "2026-12-29", TUE, games=1)[1].startswith("3 Edge picks on the board")
    both = P.merge_posted([{"league": "nba", "label": "NBA", "n": 6}, {"league": "nhl", "label": "NHL", "n": 4}])
    assert both["body"].startswith("Edge picks: NBA 6 · NHL 4."), both


def test_the_morning_email_says_edge_picks_too():
    web = _said({s: f for s, f, _l in P.LEAGUES}["nba"], "2026-12-29", TUE)[2]
    for entitled in (True, False):
        msg = digest.morning(entitled=entitled, web=web, token="t")
        assert "2 Edge picks" in msg["subject"] and "2 Edge picks on the board today" in msg["text"], msg["text"][:120]


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
