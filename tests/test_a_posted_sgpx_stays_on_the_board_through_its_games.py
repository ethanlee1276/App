"""A posted SGPX window stays on the board through its games (engine/sgpx.attach, 15 December 2026).

The owner's screenshot of the Live tab, 14 December at 9:06 PM ET, with eight NBA games under way: "No NBA SGPX
parlays posted on today's card". They had posted: the heartbeat read a window's tickets and the day's at 8:45 PM ET,
and none at 9:19. A game leaves the board's game parlays at its start (engine/gameparlays.attach; its entry comes
back with the kept reports, after the SGPX step), and the SGPX windows were read off that list, so a posted window
went from the board, the Live tab and the Simple view when its first game started, and the day's tickets once fewer
than two windows were left to come. The record was never short of them: each ticket is journaled when it posts.
What these hold:

  * after its games start, a posted window is on the board as posted, its tickets the ones it posted;
  * so is the day's, and the day's still comes first, then each window by its start;
  * a window the same two clubs played on another day is not shown again;
  * with nothing kept (no public path), nothing comes back, as before.

    python3 tests/test_a_posted_sgpx_stays_on_the_board_through_its_games.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP, sgpx as S                   # noqa: E402

UTC = dt.timezone.utc
#: A Sunday still to come (fixture players and lines, not real ones).
DAY = "2030-11-24"


def _leg(player, team, home, away, market, p, odds=-150, line=0.5, side="Over", pos="WR"):
    return {"player": player, "team": team, "home": home, "away": away, "market": market, "side": side,
            "line": line, "odds": odds, "book": "DraftKings", "p": p, "position": pos, "game_date": DAY}


def _game(away, home, kickoff, props):
    return {"away": away, "home": home, "kickoff": kickoff, "date": DAY,
            "threes": [{"legs": props[:3]}], "twos": [{"legs": props[3:5]}] if len(props) > 3 else [],
            "scorers": []}


def _slate():
    """Two 1 PM games and two 4:05 PM games, each with its posted legs (so the day has two windows)."""
    return [
        _game("TB", "DET", "13:00", [_leg("Amon-Ra St. Brown", "DET", "DET", "TB", "receptions", 0.78),
                                     _leg("Jahmyr Gibbs", "DET", "DET", "TB", "rush_yds", 0.72, line=59.5)]),
        _game("CLE", "BAL", "13:00", [_leg("Derrick Henry", "BAL", "BAL", "CLE", "rush_yds", 0.74, line=79.5),
                                      _leg("Zay Flowers", "BAL", "BAL", "CLE", "receptions", 0.70)]),
        _game("NYJ", "LAC", "16:05", [_leg("Ladd McConkey", "LAC", "LAC", "NYJ", "receptions", 0.71),
                                      _leg("Omarion Hampton", "LAC", "LAC", "NYJ", "rush_yds", 0.66, line=59.5)]),
        _game("SEA", "LA", "16:05", [_leg("Puka Nacua", "LA", "LA", "SEA", "receptions", 0.73),
                                     _leg("Kyren Williams", "LA", "LA", "SEA", "rush_yds", 0.68, line=69.5)]),
    ]


def _result(started=()):
    """The board as a build leaves it: every game on its own list, and in the game parlays only the games still to
    start (gameparlays.attach drops a started one)."""
    games = _slate()
    return {"date": DAY,
            "games": [{"away": g["away"], "home": g["home"], "kickoff": g["kickoff"], "date": g["date"]}
                      for g in games],
            "game_parlays": {"sport": "nfl",
                             "games": [g for g in games if f"{g['away']}@{g['home']}" not in started]}}


def _stub_pairs():
    was = GP.ticket

    def pair(sport, legs, game, memo=None):
        j = 0.9
        for leg in legs:
            j *= float(leg["p"])
        return {"joint": round(j, 4), "links": []}
    GP.ticket = pair
    return was


def _public(root):
    out = Path(root) / "web" / "data" / "recommendations.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


def _tickets(e):
    return [[leg["player"] for leg in t["legs"]] for k in S.KINDS for t in e.get(k) or []]


def test_a_posted_window_and_the_days_stay_after_their_games_start():
    was = _stub_pairs()
    try:
        out = _public(tempfile.mkdtemp())
        before = dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC)          # 11:50 AM ET: the 1 PM games posted
        r = _result()
        S.attach(r, "nfl", out, now=before)
        posted = {e["key"]: e for e in r["sgpx"]["slots"] if e.get("posted_at")}
        assert sorted(posted) == ["2030-11-24T18:00Z", "2030-11-24T21:05Z", "day:2030-11-24"], sorted(posted)
        # 1:30 PM ET: the 1 PM games are under way and out of the game parlays, one window left to come.
        during = dt.datetime(2030, 11, 24, 18, 30, tzinfo=UTC)
        r2 = _result(started=("TB@DET", "CLE@BAL"))
        S.attach(r2, "nfl", out, now=during)
        slots = r2["sgpx"]["slots"]
        keys = [e["key"] for e in slots]
        assert keys == ["day:2030-11-24", "2030-11-24T18:00Z", "2030-11-24T21:05Z"], keys
        early = next(e for e in slots if e["key"] == "2030-11-24T18:00Z")
        assert early["posted"] and early["posted_at"] == posted["2030-11-24T18:00Z"]["posted_at"]
        assert _tickets(early) == _tickets(posted["2030-11-24T18:00Z"]), "the tickets it posted, as posted"
        day = slots[0]
        assert day.get("day") and _tickets(day) == _tickets(posted["day:2030-11-24"])
        # The heartbeat's count (launch.py) reads both windows as posted.
        assert len([e for e in slots if e.get("posted_at") and not e.get("day")]) == 2
        # 7 PM ET: every game started; the three entries are still the board's.
        r3 = _result(started=("TB@DET", "CLE@BAL", "NYJ@LAC", "SEA@LA"))
        S.attach(r3, "nfl", out, now=dt.datetime(2030, 11, 25, 0, 0, tzinfo=UTC))
        assert [e["key"] for e in r3["sgpx"]["slots"]] == keys
    finally:
        GP.ticket = was


def test_another_days_window_between_the_same_clubs_is_not_shown():
    was = _stub_pairs()
    try:
        root = tempfile.mkdtemp()
        out = _public(root)
        kept = Path(root) / "data" / "built" / "sgpx_nfl.json"
        kept.parent.mkdir(parents=True, exist_ok=True)
        old = {"key": "2030-11-17T18:00Z", "label": "Sun 1:00 PM ET", "games": ["TB@DET", "CLE@BAL"],
               "posted_at": "2030-11-17T16:50:00Z",
               "props": [{"legs": [_leg("A", "DET", "DET", "TB", "receptions", 0.7),
                                   _leg("B", "BAL", "BAL", "CLE", "receptions", 0.7)], "joint": 0.49}]}
        old_day = dict(old, key="day:2030-11-17", day=True)
        kept.write_text(json.dumps({"slots": {old["key"]: old, old_day["key"]: old_day}}), encoding="utf-8")
        r = _result(started=("TB@DET", "CLE@BAL"))
        S.attach(r, "nfl", out, now=dt.datetime(2030, 11, 24, 18, 30, tzinfo=UTC))
        keys = [e["key"] for e in r["sgpx"]["slots"]]
        assert "2030-11-17T18:00Z" not in keys and "day:2030-11-17" not in keys, keys
        assert S._on_slate(old, r["games"]) is False and S._on_slate({"key": "bad"}, r["games"]) is False
    finally:
        GP.ticket = was


def test_with_nothing_kept_nothing_comes_back():
    was = _stub_pairs()
    try:
        r = _result(started=("TB@DET", "CLE@BAL"))
        S.attach(r, "nfl", None, now=dt.datetime(2030, 11, 24, 18, 30, tzinfo=UTC))
        assert all(e["key"] != "2030-11-24T18:00Z" for e in r["sgpx"]["slots"]), "never posted: never shown"
    finally:
        GP.ticket = was


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
