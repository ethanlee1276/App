"""The Futures page says a club's chances as its league's playoff page does (28 December 2026).

The owner: "We're showing teams have a 100% clinch chance when they actually don't, and they're still waiting on other
games". The race page was put right that evening (engine/clinch): 100% only for what is proved. The Futures page kept
its own count of the same thing, by simpler tiebreakers, and rounded 0.998 up to "100%": two numbers for one chance, and
the wrong one of them the one the owner had seen.
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import futures_build as FB
from engine import gate, seasonrace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _board(left=16):
    return {"sport": "nfl", "season": 2026, "trials": 20000, "fixtures_remaining": left, "teams": [
        {"team": "KC", "p_division": 1.0, "p_playoffs": 1.0, "p_title": 0.21, "title_implied": 0.2, "title_edge_pts": 1.0},
        {"team": "BUF", "p_division": 0.98, "p_playoffs": 1.0, "p_title": 0.2},
        {"team": "NYJ", "p_division": 0.0, "p_playoffs": 0.004, "p_title": 0.0001}]}


RACE = {"season": 2026, "sims": 10000, "settled": {"BUF": {"in": True}, "NYJ": {"out": True}}, "chances": {
    "KC": {"playoffs": 0.999, "division": 0.94, "title": 0.18}, "BUF": {"playoffs": 1.0, "division": 0.97, "title": 0.23},
    "NYJ": {"playoffs": 0.0, "division": 0.0, "title": 0.0}}}


def _with(race, fn):
    old = gate.full_board
    gate.full_board = lambda name: race if name == "nfl_race.json" else None
    try:
        return fn()
    finally:
        gate.full_board = old


def test_every_chance_is_the_races_own():
    d = _with(RACE, lambda: FB.as_the_race_says("nfl", _board()))
    by = {t["team"]: t for t in d["teams"]}
    assert (by["KC"]["p_playoffs"], by["KC"]["p_division"], by["KC"]["p_title"]) == (0.999, 0.94, 0.18), by["KC"]
    assert by["BUF"]["p_playoffs"] == 1.0, "proved in"
    assert by["NYJ"]["p_playoffs"] == 0.0 and by["NYJ"]["p_title"] == 0.0, "proved out"
    assert by["KC"]["title_edge_pts"] == -2.0, "the edge is the shown chance less the book's"
    assert [t["team"] for t in d["teams"]] == ["BUF", "KC", "NYJ"], "still the likeliest champion first"
    assert d["trials"] == 10000 and "playoff page's own" in d["how"]


def test_a_league_without_a_race_stops_short_of_100_until_it_is_over():
    for race in (None, dict(RACE, season=2025)):
        d = _with(race, lambda: FB.as_the_race_says("nfl", _board()))
        by = {t["team"]: t for t in d["teams"]}
        assert by["KC"]["p_playoffs"] == 0.999 and by["KC"]["p_division"] == 0.999, by["KC"]
        assert by["BUF"]["p_division"] == 0.98 and by["NYJ"]["p_playoffs"] == 0.004 and "how" not in d
        assert by["KC"]["title_edge_pts"] == 1.0 and d["trials"] == 20000
    done = _with(None, lambda: FB.as_the_race_says("nfl", _board(left=0)))
    assert done["teams"][0]["p_playoffs"] == 1.0, "nothing left to play: it is a fact"


def test_the_race_is_built_first_and_never_stops_the_board():
    did = []
    olds = gate.publish, seasonrace.publish, gate.full_board
    gate.publish = lambda data, path, *a, **k: did.append(("board", data["teams"][0]["p_playoffs"]))
    gate.full_board = lambda name: dict(RACE, chances={"KC": {"playoffs": 0.5}}) if did else None
    try:
        seasonrace.publish = lambda sport, data, conn, out: did.append(("race", sport)) or "race built"
        assert FB.publish("nba", dict(_board(), sport="nba"), None) == "race built"
        assert did == [("race", "nba"), ("board", 0.5)], did
        did.clear()

        def broken(*a):
            raise ValueError("no table")
        seasonrace.publish = broken
        assert "not built (ValueError: no table)" in FB.publish("nhl", dict(_board(), sport="nhl"), None)
        assert did == [("board", 0.999)], did
    finally:
        gate.publish, seasonrace.publish, gate.full_board = olds


def test_the_page_prints_100_only_for_1():
    app = open(os.path.join(ROOT, "web", "js", "app.js"), encoding="utf-8").read()
    fn = re.search(r"^const fxPct = .*$", app, re.M).group(0)
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not os.path.exists(node):
        print("      (skipped: no node)")
        return
    out = subprocess.run([node, "-e", fn + "\nprocess.stdout.write(JSON.stringify([1, 0.999, 0.995, 0.994, 0.68, 0.031, 0, null].map(fxPct)))"],
                         capture_output=True, text=True, timeout=60)
    assert json.loads(out.stdout) == ["100%", ">99%", ">99%", "99%", "68%", "3.1%", "0.0%", "—"], out.stdout + out.stderr


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ok  {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL  {t.__name__}: {exc}")
    print(f"\n{len(tests) - failed} tests passed.")
    sys.exit(1 if failed else 0)
