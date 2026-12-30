"""A pick on two or three stats together counts on the Live tab as the game goes.

29 December 2026: a points, rebounds and assists pick in a live game had no number from the tip to the final: the box
counts points, rebounds and assists each by itself, and the page looked for the sum under its own name (the board's
build, engine/livepicks.espn_progress, does the same). It is added up as the settler adds it (engine/ledger.
DERIVED_MARKETS, engine/boxsettle.YARD_SUMS).

    python3 tests/test_a_combined_pick_counts_on_the_live_tab.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import boxsettle, ledger                         # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

#: Lines of the night: Chicago at Atlanta in the first quarter, Oklahoma State at Clemson in the third.
HOOPS = [{"player": "Isaac Okoro", "team": "CHI", "stats": {"min": 7.0, "pts": 4.0, "reb": 0.0, "ast": 1.0, "stl": 0.0, "blk": 0.0}},
         {"player": "Nickeil Alexander-Walker", "team": "ATL", "stats": {"min": 9.0, "pts": 7.0, "reb": 2.0, "ast": 3.0, "stl": 1.0, "blk": 1.0}}]
FOOT = [{"player": "Broderick Vehrs", "team": "OKST", "stats": {"pass_yds": 136.0, "rush_yds": 26.0}},
        {"player": "Caleb Hawkins", "team": "OKST", "stats": {"rec": 2.0}}]


def _rows(sport, picks, players, state="live"):
    i = APP.index("/* Tracker rows with their phase read off the fast scoreboard")
    g = {"home": "ATL", "away": "CHI", "live": {"state": state, "home_score": 30, "away_score": 24}, "players": players}
    rows = [{"player": p, "market": m, "side": side, "line": line, "phase": "live", "status": "tracking", "current": None,
             "game": {"home": "ATL", "away": "CHI"}} for p, m, side, line in picks]
    out = subprocess.run(["node", "-"], capture_output=True, text=True, input=(
        f"const state = {{ sport: {json.dumps(sport)} }}, spoiledG = () => false;\n"
        f"const _liveAll = {{ at: 1, games: {json.dumps([{'sport': sport, 'g': g}] if state == 'live' else [])}, finals: "
        f"{json.dumps([{'sport': sport, 'g': g}] if state == 'final' else [])} }};\n"
        + APP[i:APP.index("function renderLivePicks() {")] + f"\nconsole.log(JSON.stringify(liveTrackerRows({json.dumps(rows)})));"))
    assert out.returncode == 0, out.stderr
    return [(r["current"], r["status"]) for r in json.loads(out.stdout)]


def test_basketballs_sums_run_with_the_box():
    naw = "Nickeil Alexander-Walker"
    got = _rows("nba", [(naw, "pra", "OVER", 11.5), (naw, "pts_reb", "OVER", 14.5), (naw, "pts_ast", "UNDER", 9.5), (naw, "reb_ast", "OVER", 6.5),
                        (naw, "stl_blk", "OVER", 1.5), ("Isaac Okoro", "pts", "OVER", 8.5)], HOOPS)
    assert got == [(12, "cleared"), (9, "tracking"), (10, "busted"), (5, "tracking"), (2, "cleared"), (4, "tracking")], got
    assert _rows("nba", [("Isaac Okoro", "pra", "OVER", 4.5), ("Isaac Okoro", "pts_reb", "OVER", 4.5)], HOOPS, "final") == [
        (5, "won_pending"), (4, "lost_pending")], "and they are called at the end like any other"


def test_footballs_add_what_he_has_and_nobody_gets_a_nought():
    got = _rows("cfb", [("Broderick Vehrs", "pass_rush_yds", "OVER", 170.5), ("Broderick Vehrs", "rush_rec_yds", "OVER", 24.5),
                        ("Caleb Hawkins", "rush_rec_yds", "OVER", 24.5), ("A Man Not In The Box", "pass_rush_yds", "OVER", 9.5)], FOOT)
    assert got == [(162, "tracking"), (26, "cleared"), (None, "tracking"), (None, "tracking")], got


def test_the_page_adds_up_what_the_settler_adds_up():
    page = {k: tuple(v.split()) for k, v in re.findall(r'(\w+): "([\w ]+)"', APP[APP.index("const TRACKER_SUMS = {"):].split("};", 1)[0])}
    want = {m: parts for (_lg, m), parts in ledger.DERIVED_MARKETS.items()}
    want.update(boxsettle.YARD_SUMS)
    assert page == want, (page, want)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
