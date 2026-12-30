"""A hockey pick on the Live tab counts his shots, points and saves while the game is played.

The night of 29 December 2026, five hockey games on: every hockey pick in the Pick of the Day, Most Likely, Edge,
Over/Under and Long Shots panels said "in play" and nothing else, from the first faceoff to the last. The Live tab
counts a pick from the lines on its game's own row in live_{league}.json (js/app.js trackerCurrent); hockey's lines are
the league's own and went into live_nhl_box.json alone, which only a saved slip reads. The box pass now lays them on
the row too. The game below is Columbus at Montreal as the league had it at 00:33:40Z, late in the first period.
"""

import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import livescore_build as B                                  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
BOX_PASS = B.nhl_box_pass
NAMES = {"8481540": "Cole Caufield", "8480018": "Nick Suzuki", "8482705": "Cole Sillinger", "8482982": "Jet Greaves"}


def _man(pid, short, pos, sog=0, goals=0, assists=0, toi="04:46"):
    return {"playerId": int(pid), "name": {"default": short}, "position": pos, "goals": goals, "assists": assists,
            "points": goals + assists, "sog": sog, "blockedShots": 0, "hits": 1, "plusMinus": 0, "pim": 0, "toi": toi}


def _box(shots=1, goals=0):
    return {"homeTeam": {"abbrev": "MTL"}, "awayTeam": {"abbrev": "CBJ"}, "playerByGameStats": {
        "homeTeam": {"forwards": [_man("8481540", "C. Caufield", "R", sog=shots, goals=goals), _man("8480018", "N. Suzuki", "C")],
                     "defense": [], "goalies": []},
        "awayTeam": {"forwards": [_man("8482705", "C. Sillinger", "C", sog=1)], "defense": [],
                     "goalies": [{"playerId": 8482982, "name": {"default": "J. Greaves"}, "toi": "15:32", "saves": 7,
                                  "shotsAgainst": 7, "goalsAgainst": 0, "starter": True}]}}}


def _games(state="live"):
    return [{"event_id": "401893019", "away": "CBJ", "home": "MTL", "players": [],
             "live": {"state": state, "away_score": 0, "home_score": 0, "period": "P1", "clock": "4:08"}}]


def _pass(games, box, state="LIVE", out=None):
    day = {"games": [{"id": 2026020626, "gameType": 2, "gameState": state, "startTimeUTC": "2026-12-30T00:00:00Z",
                      "homeTeam": {"abbrev": "MTL", "score": 0}, "awayTeam": {"abbrev": "CBJ", "score": 0}}]}
    return BOX_PASS(games, Path(out or tempfile.mkdtemp()), names=NAMES, today=dt.date(2026, 12, 29),
                          fetch_day=lambda d: day if d == "2026-12-29" else {},
                          fetch_box=lambda gid, final=False, fresh=False: box)


def _page(rows, games):
    """The page's own tracker over the row as the live file carries it."""
    i = APP.index("/* Tracker rows with their phase read off the fast scoreboard")
    js = f"""
    const state = {{ sport: "nhl" }}, spoiledG = () => false;
    const _liveAll = {{ at: 1, games: {json.dumps([{"sport": "nhl", "g": g} for g in games])}, finals: [] }};
    {APP[i:APP.index("function renderLivePicks() {")]}
    console.log(JSON.stringify(liveTrackerRows({json.dumps(rows)})));
    """
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _pick(player, market, line):
    return {"player": player, "market": market, "side": "OVER", "line": line, "phase": "upcoming", "status": "upcoming",
            "current": None, "game": {"home": "MTL", "away": "CBJ"}}


def test_a_live_games_row_carries_the_lines_a_pick_counts_from():
    games = _games()
    assert _pass(games, _box()).startswith("nhl box: 1 of 1")
    by = {p["player"]: p["stats"] for p in games[0]["players"]}
    assert by["Cole Caufield"]["sog"] == 1.0 and by["Cole Sillinger"]["sog"] == 1.0 and by["Jet Greaves"]["saves"] == 7.0, by
    got = _page([_pick("Cole Caufield", "sog", 2.5), _pick("Nick Suzuki", "points", 0.5), _pick("Jet Greaves", "saves", 24.5)], games)
    assert [(r["status"], r["current"]) for r in got] == [("tracking", 1), ("tracking", 0), ("tracking", 7)], got
    # His third shot is in: the pick is home while the game goes on.
    games = _games()
    _pass(games, _box(shots=3, goals=1))
    got = _page([_pick("Cole Caufield", "sog", 2.5), _pick("Cole Caufield", "anytime_goal", 0.5)], games)
    assert [(r["status"], r["current"]) for r in got] == [("cleared", 3), ("cleared", 1)], got


def test_the_row_carries_what_a_hockey_pick_can_be_on_and_no_more():
    from engine.nhl import model as M
    assert set(B.NHL_CARD_STATS) == set(M.SKATER_MARKETS) | set(M.GOALIE_MARKETS)
    games, out = _games(), Path(tempfile.mkdtemp())
    _pass(games, _box(), out=out)
    assert all(set(p["stats"]) <= set(B.NHL_CARD_STATS) for p in games[0]["players"]), games[0]["players"]
    kept = json.loads((out / B.NHL_BOX_FILE).read_text())["games"][0]["players"]
    assert any("toi" in p["stats"] and "hits" in p["stats"] for p in kept), "the whole line stays in the box file"


def test_the_count_stands_through_a_pass_that_brings_none():
    """The scoreboard is written first, before the league's box is read: a reader of that copy, or of a pass the league
    did not answer, keeps the last count."""
    prev = {"games": [dict(_games()[0], players=[{"player": "Cole Caufield", "stats": {"sog": 2.0}}])]}
    games = _games()
    B._carry_rink(games, prev)
    assert games[0]["players"] == prev["games"][0]["players"]
    over = _games("final")
    B._carry_rink(over, prev)
    assert not over[0]["players"], "never a mid-game line on a finished game"


def test_the_file_is_written_again_with_the_lines():
    """No play of the league's own yet (its play-by-play did not answer), and the lines still reach the file."""
    out = Path(tempfile.mkdtemp())
    real = B.build, B.nhl_box_pass, B.nhl_rink_pass
    try:
        B.build = lambda league, pbp_dir=None, prev=None: {"league": league, "games": _games()}
        B.nhl_box_pass = lambda games, d: _pass(games, _box(), out=d)
        B.nhl_rink_pass = lambda games, d: ""
        B.write("nhl", out)
    finally:
        B.build, B.nhl_box_pass, B.nhl_rink_pass = real
    row = json.loads((out / "live_nhl.json").read_text())["games"][0]
    assert {p["player"] for p in row["players"]} == set(NAMES.values()), row


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
