"""The board's self-check reads the game reports' picks, their parlays, the SGPX tickets and each game's sim.

9 December 2026, the December audit's section 7 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Make contradictions.py check
that the report's picks, its parlays and the sim never disagree inside one game"). engine/contradictions read the
Edge picks, Most Likely, the one board, the matchup picks and the plans; a report's pick, a ticket's leg and an SGPX
leg were not in it. What is held here:
  * a report pick over and a report parlay leg under on one player's line is BOTH WAYS, and so is an SGPX leg against
    either;
  * a leg carries no chance of its own here (a ticket's leg can be held to the book's by design), so one bet is never
    called "two numbers" over a leg;
  * a kept started game's report bets are not called STARTED (engine/reportkeep keeps them on purpose);
  * with the kept sims, a report pick, a ticket's leg or an SGPX leg whose game's sim puts the median well across the
    line is SIM AGAINST; one within the gap is not.

Run directly: `python3 tests/test_the_self_check_reads_the_reports_parlays_sgpx_and_the_sim.py`
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import contradictions as C  # noqa: E402
from engine import simsignature as SS  # noqa: E402

NOW = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)
PAST = "2026-12-09T17:00:00Z"


def _leg(who, team, market, side, line, p=0.66, **kw):
    return {"player": who, "team": team, "market": market, "side": side, "line": line, "odds": -150, "p": p, **kw}


BOARD = {
    "date": "2026-12-09",
    "report_bets": [dict(_leg("Jaylen Brown", "BOS", "pts", "OVER", 24.5), model_prob=0.62, kickoff=PAST),
                    dict(_leg("Trae Young", "ATL", "ast", "OVER", 10.5), model_prob=0.60)],
    "game_parlays": {"games": [{"away": "BOS", "home": "ATL", "twos": [
        # Under 23.5 beside the report's over 24.5 cannot both win (an under at 26.5 would be a window, not this).
        {"legs": [_leg("Jaylen Brown", "BOS", "pts", "UNDER", 23.5), _leg("Jalen Johnson", "ATL", "reb", "OVER", 9.5)],
         "joint": 0.4}], "threes": [], "scorers": []}]},
    "sgpx": {"slots": [{"posted_at": "2026-12-09T16:00:00Z", "props": [
        {"legs": [_leg("Trae Young", "ATL", "ast", "UNDER", 9.5), _leg("Jayson Tatum", "BOS", "pts", "OVER", 27.5)],
         "joint": 0.35}]}]},
}


def test_report_picks_parlay_legs_and_sgpx_legs_are_read_against_each_other():
    found = C.scan(BOARD, now=NOW)
    both = [f for f in found if f["kind"] == "BOTH WAYS"]
    who = sorted(f["player"] for f in both)
    assert who == ["Jaylen Brown", "Trae Young"], found
    assert not [f for f in found if f["kind"] == "TWO NUMBERS"], "a leg carries no chance of its own"
    assert not [f for f in found if f["kind"] == "STARTED"], "a kept started game's report bets are kept on purpose"
    boards = {e["board"] for e in C.entries(BOARD)}
    assert {"Report picks", "Report parlays", "SGPX"} <= boards


def test_the_games_sim_is_held_against_them():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        (base / "nba").mkdir()
        sim = {"sim": {"away": "BOS", "home": "ATL", "players": [
            {"name": "Jaylen Brown", "lines": {"pts": {"p50": 19.0}}},       # well under the 24.5 the report took over
            {"name": "Jalen Johnson", "lines": {"reb": {"p50": 9.0}}},       # under the 9.5 by less than the gap
            {"name": "Jayson Tatum", "lines": {"pts": {"p50": 30.0}}}]}}     # with the SGPX leg's over
        with gzip.open(base / "nba" / "2026-12-09_BOS_ATL.json.gz", "wt", encoding="utf-8") as fh:
            json.dump(sim, fh)
        sims = SS.Sims(base, sport="nba")
        found = C.scan(BOARD, now=NOW, sims=sims)
    against = [f for f in found if f["kind"] == "SIM AGAINST"]
    assert [f["player"] for f in against] == ["Jaylen Brown"], against
    assert "the game's sim puts his median at 19" in against[0]["text"]


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
