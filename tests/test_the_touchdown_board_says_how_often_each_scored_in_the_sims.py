"""The touchdown board says how often each scorer scored in the game's own sims (engine/simgameboard
football_scorer_shares, engine/gamereport td_board_table's Sims column).

7 December, Ethan: "make sure we have every data point possible, every tool possible, every resource possible,
invent new things if we have to ... Make sure the most likely picks, game reports, and sims are all getting the
correct data". The football sims play each game 10,000 times snap by snap and keep how often every player scored a
touchdown, running or catching (simgame.summary's ``players``, each one's ``td``), but the report's touchdown board
said only our chance and the prices. Hockey's goal-scorer board says its sims' share beside ours since the same day.
What is held here:
  * a kept file's players give each one's share, the likeliest first; a passer's throws are not his touchdowns;
  * the report's sim block carries them for the NFL and college (report_sim's ``scorers``), and not without them;
  * the board shows a Sims column after Ours when the game's sims are on file, a dash for a scorer they did not keep,
    and its note says what the column is; without them the board is as it was.

Run directly: `python3 tests/test_the_touchdown_board_says_how_often_each_scored_in_the_sims.py`
"""
from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import gamereport as R  # noqa: E402
from engine import simgameboard as SB  # noqa: E402

PLAYERS = [{"name": "Jared Goff", "pos": "QB", "td": 0.031},
           {"name": "Jahmyr Gibbs", "pos": "RB", "td": 0.6412},
           {"name": "Jake Bates", "pos": "K", "td": None},
           {"name": "D'Andre Swift", "pos": "RB", "td": 0.4823},
           {"name": "", "pos": "WR", "td": 0.3},
           {"name": "Rome Odunze", "pos": "WR", "td": "a lot"},
           {"name": "Cole Kmet", "pos": "TE", "td": 1.5}]


def _doc(players=PLAYERS) -> dict:
    hist = [0] * 61
    hist[33], hist[27] = 6000, 4000
    doc = {"trials": 10000, "p_home_win": 0.6, "p_home_cover": 0.52, "p_push": 0.03, "p_over": 0.49,
           "margin_sd": 13.1, "spread": -1.5, "total": 55.5, "margin_hist": hist}
    if players is not None:
        doc["players"] = players
    return doc


def _ctx(scorers=None, trials=10000):
    c = importlib.import_module("test_the_report_reads_like_ethans_research")._ctx()
    if scorers is not None:
        c.g["sim"] = {"source": "simgame", "league": "nfl", "trials": trials, "scorers": scorers}
    return c


def test_a_kept_file_gives_each_players_share_likeliest_first():
    assert SB.football_scorer_shares(_doc()) == {"Jahmyr Gibbs": 0.6412, "D'Andre Swift": 0.4823, "Jared Goff": 0.031}
    assert list(SB.football_scorer_shares(_doc())) == ["Jahmyr Gibbs", "D'Andre Swift", "Jared Goff"]
    many = [{"name": f"Player {i:02d}", "td": i / 100} for i in range(60)]
    kept = SB.football_scorer_shares(_doc(many))
    assert len(kept) == SB.FOOTBALL_SCORER_SHARES == 40 and next(iter(kept)) == "Player 59", kept
    assert SB.football_scorer_shares(None) == {} and SB.football_scorer_shares(_doc(None)) == {}


def test_the_reports_sim_block_carries_them_in_both_football_leagues():
    for league in ("nfl", "cfb"):
        out = SB.report_sim(_doc(), league)
        assert out["scorers"] == {"Jahmyr Gibbs": 0.6412, "D'Andre Swift": 0.4823, "Jared Goff": 0.031}, out
        assert out["trials"] == 10000 and out["league"] == league
    assert "scorers" not in SB.report_sim(_doc(None), "nfl"), "a file without its players says nothing of them"


def test_the_board_shows_the_sims_beside_ours():
    shares = {"Jahmyr Gibbs": 0.6412, "D'Andre Swift": 0.4823, "Amon-Ra St. Brown": 0.4612, "Colston Loveland": 0.31}
    t = R.td_board_table(_ctx(shares))
    assert t["head"] == ["Scorer", "Ours", "Sims", "Fair", "Best price", "FanDuel", "DraftKings"], t["head"]
    assert t["rows"] == [
        ["Jahmyr Gibbs (DET RB)", "67%", "64%", "−203", "−250 BetMGM", "−270", "−280"],
        ["D'Andre Swift (CHI RB)", "53%", "48%", "−113", "−115 DraftKings", "−125", "−115"],
        ["Amon-Ra St. Brown (DET WR)", "49%", "46%", "+104", "−140 FanDuel", "−140", "−145"],
        ["Colston Loveland (CHI TE)", "39%", "31%", "+156", "+130 FanDuel", "+130", "—"],
        ["Sam LaPorta (DET TE)", "28%", "—", "+257", "−290 FanDuel (past −250)", "−290", "—"],
    ], t["rows"]
    assert "Sims is how often the player scored a touchdown, running or catching, in the 10,000 games" in t["note"]
    assert "not the number our picks are made from" in t["note"]
    assert not re.search(r"\b(he|him|his)\b", t["note"]), "the board's note names no one by a pronoun"


def test_without_the_sims_the_board_is_as_it_was():
    plain = R.td_board_table(_ctx())
    assert plain["head"] == ["Scorer", "Ours", "Fair", "Best price", "FanDuel", "DraftKings"]
    for c in (_ctx({"Someone Else": 0.5}), _ctx({"Jahmyr Gibbs": 0.6412}, trials=0)):
        t = R.td_board_table(c)
        assert t["head"] == plain["head"] and t["rows"] == plain["rows"] and t["note"] == plain["note"], t


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
