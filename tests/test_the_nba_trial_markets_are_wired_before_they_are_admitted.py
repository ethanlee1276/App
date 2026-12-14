"""The NBA's markets on trial are wired into every table downstream before any can be admitted (14 December 2026).

Field goals made, free throws made and steals + blocks stand trial (engine/livebar.TRIAL): kept off every pick, report
and parlay until each one's own record at real prices passes. A pass admits a market only once every table a market
reaches knows it (`livebar.WIRED`), so a market never lands on a ticket whose rules have never heard of it. Pinned
here, for all three:

  * the parlays: each one's family (field goals and free throws are his scoring, steals + blocks his stops), tier and
    the low counts' ban from compounding tickets; a steals + blocks under is refused beside a steals, blocks or
    steals + blocks under, as the steals and blocks unders are (the owner: "we can't parlay under steals and under
    blocks together"), and two unders on one player's makes are refused as any two unders on one player;
  * Most Likely's shelves: field goals and free throws with points, steals + blocks with the low counts;
  * the over/under page: field goals made sit inside points as threes do, free throws too, steals + blocks holds
    both; and every pair of the markets before them relates as it did;
  * the live tracker, the slip reader and grader and the report's words know each by name;
  * the looser-gates book takes their near misses once they are on the board;
  * and all three are on `livebar.WIRED`.

Run directly: `python3 tests/test_the_nba_trial_markets_are_wired_before_they_are_admitted.py`
"""
from __future__ import annotations

import itertools
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import boards, ledger, livebar, livepicks, overunder, parlays, proplive  # noqa: E402
from engine import reportgrade, slipgrade, sliplive, slipread                        # noqa: E402
from engine.sources import espnhoops                                                  # noqa: E402

TRIAL = ("fgm", "ftm", "stl_blk")


def _leg(player, market, side, game="BOS@NYK", team="BOS"):
    return {"player": player, "market": market, "side": side, "line": 2.5, "game": game, "team": team,
            "sport": "nba", "odds": -110}


def test_all_three_are_wired():
    assert livebar.WIRED == livebar.TRIAL == frozenset(("nba", m) for m in TRIAL)


def test_the_parlays_know_them():
    assert {m: parlays.FAMILY[m] for m in TRIAL} == {"fgm": "score", "ftm": "score", "stl_blk": "stops"}
    assert parlays.FAMILY["stl"] == parlays.FAMILY["blk"] == "stops" and parlays.FAMILY["pts"] == "score"
    assert {m: parlays.TIER[m] for m in TRIAL} == {"fgm": 2, "ftm": 3, "stl_blk": 3}
    assert {"ftm", "stl_blk"} <= parlays.EXTREME_MARKETS and "fgm" not in parlays.EXTREME_MARKETS
    assert set(TRIAL) <= parlays.HOOPS_PROP_MARKETS
    # A steals + blocks under is refused beside a steals, blocks or steals + blocks under: two players, any games.
    for other in ("stl", "blk", "stl_blk"):
        a, b = _leg("Board Center", "stl_blk", "UNDER"), _leg("Wing Two", other, "UNDER", game="LAL@GSW", team="LAL")
        assert parlays.books_refuse(a, b) and parlays.books_refuse(b, a), other
    # Its over, or an over beside it, is a pair the books take.
    assert not parlays.books_refuse(_leg("Board Center", "stl_blk", "OVER"), _leg("Wing Two", "stl", "UNDER"))
    assert not parlays.books_refuse(_leg("Board Center", "stl_blk", "UNDER"), _leg("Wing Two", "blk", "OVER"))
    # Two unders on one player's makes: refused as any two unders on one player.
    one = [_leg("Guard One", "fgm", "UNDER"), _leg("Guard One", "ftm", "UNDER")]
    assert parlays.SAME_PLAYER_UNDERS in [w for _b, w in parlays.refusals(*one)]
    # The steals and blocks unders' own rule stands as it was.
    assert parlays.books_refuse(_leg("A", "stl", "UNDER"), _leg("B", "blk", "UNDER"))


def test_most_likely_shelves_them():
    shelf = {s[0]: s[2] for s in boards.HOOPS_SHELVES}
    assert shelf["scoring"] == ("pts", "pra", "pts_reb", "pts_ast", "fgm", "ftm")
    assert shelf["counts"] == ("stl", "blk", "tov", "stl_blk")
    assert sorted(m for ms in shelf.values() for m in ms if m in TRIAL) == sorted(TRIAL), "each on one shelf"


#: The over/under page's parts before 14 December 2026, for every market that had one.
OLD_PARTS = {
    "pass_yds": ("pass",), "pass_att": ("pass",), "pass_cmp": ("pass",), "pass_td": ("pass",), "pass_tds": ("pass",),
    "longest_pass": ("pass",), "pass_int": ("int",),
    "rush_yds": ("rush",), "rush_att": ("rush",), "longest_rush": ("rush",),
    "receptions": ("rec",), "rec_yds": ("rec",), "longest_rec": ("rec",),
    "rush_rec_yds": ("rush", "rec"), "pass_rush_yds": ("pass", "rush"),
    "kick_pts": ("kick",), "fg_made": ("kick",),
    "tackles_ast": ("tackles",), "tackles_solo": ("tackles",),
    "pts": ("pts2", "fg3"), "fg3m": ("fg3",), "reb": ("reb",), "ast": ("ast",),
    "pra": ("pts2", "fg3", "reb", "ast"), "pts_reb": ("pts2", "fg3", "reb"), "pts_ast": ("pts2", "fg3", "ast"),
    "reb_ast": ("reb", "ast"), "stl": ("stl",), "blk": ("blk",), "stocks": ("stl", "blk"), "tov": ("tov",),
    "goals": ("goals",), "assists": ("assists",), "points": ("goals", "assists"), "sog": ("sog",),
    "shots": ("sog",), "blocks": ("blocks",), "saves": ("saves",),
    "hits": ("h",), "home_runs": ("xb",), "total_bases": ("h", "xb"), "runs": ("r",), "rbis": ("rbi",),
    "hits_runs_rbis": ("h", "r", "rbi"), "strikeouts": ("k",), "outs": ("outs",),
}


def test_the_over_under_page_relates_them_and_every_older_pair_as_before():
    keep = overunder.PARTS
    assert set(OLD_PARTS) <= set(keep) and set(TRIAL) <= set(keep)
    changed = []
    for m1, m2 in itertools.product(sorted(OLD_PARTS), repeat=2):
        for s1, s2 in itertools.product(("over", "under"), repeat=2):
            now = overunder.clash(m1, s1, m2, s2)
            try:
                overunder.PARTS = OLD_PARTS
                was = overunder.clash(m1, s1, m2, s2)
            finally:
                overunder.PARTS = keep
            if now != was:
                changed.append((m1, s1, m2, s2, was, now))
    assert not changed, changed[:5]
    clash = overunder.clash
    # A part over while a sum holding it is under points two ways; the part under and the sum over can both come in.
    assert clash("fgm", "over", "pts", "under") and not clash("fgm", "under", "pts", "over")
    assert clash("ftm", "over", "pra", "under") and not clash("ftm", "under", "pts", "over")
    assert clash("fg3m", "over", "fgm", "under"), "a three is a field goal"
    assert clash("stl", "over", "stl_blk", "under") and not clash("stl", "under", "stl_blk", "over")
    assert clash("stl_blk", "over", "stocks", "under"), "the same two counts, as the page's old name says them"
    assert not clash("fgm", "over", "ftm", "under") and not clash("fgm", "over", "reb", "under")


def test_the_tracker_and_the_slips_know_them():
    assert {m: livepicks.TRACKER_LABELS[m] for m in TRIAL} == {
        "fgm": "Field Goals Made", "ftm": "Free Throws Made", "stl_blk": "Steals + Blocks"}
    assert {m: proplive.FALLBACK_D[m] for m in TRIAL} == {"fgm": 1.1, "ftm": 1.5, "stl_blk": 1.1}
    assert {m: sliplive.BOX_STAT[m] for m in TRIAL} == {"fgm": ("fgm",), "ftm": ("ftm",), "stl_blk": ("stl", "blk")}
    # ...and the live box carries every key they read (the summary parser the box score page and the tracker share).
    assert {"fgm", "ftm", "stl", "blk"} <= set(espnhoops.STAT_MAP.values())
    assert {m: slipread.HOOPS_LOGS[m] for m in TRIAL} == {
        "fgm": (("fgm",),), "ftm": (("ftm",),), "stl_blk": (("stl", "blk"),)}
    assert all(slipread.LEAGUES_FOR[m] == ("nba", "wnba", "cbb") for m in TRIAL)
    assert set(TRIAL) <= set(slipgrade.MARKETS) and all(slipgrade.MARKET_WORDS[m] for m in TRIAL)
    assert "fgm (field goals made), ftm (free throws made), stl_blk (steals + blocks)" in slipgrade.SYSTEM
    web = ROOT / "web" / "js"
    assert 'fgm: "FG Made", ftm: "FT Made", stl_blk: "Steals + Blocks"' in (web / "slip.js").read_text(encoding="utf-8")
    assert 'fgm: "FGM", ftm: "FTM", stl_blk: "STL+BLK"' in (web / "social.js").read_text(encoding="utf-8")
    sim = (web / "simgame.js").read_text(encoding="utf-8")
    block = sim[sim.index("const SLIP_MARKETS = new Set(["):sim.index("]);", sim.index("const SLIP_MARKETS = new Set(["))]
    assert all(f'"{m}"' in block for m in TRIAL), "a saved slip may carry them, as slipgrade reads them"


def test_the_reports_and_the_looser_gates_book_know_them():
    assert {m: reportgrade.STAT_WORDS[m] for m in TRIAL} == {
        "fgm": ("field goal", "field goals"), "ftm": ("free throw", "free throws"),
        "stl_blk": ("steal or block", "steals and blocks")}
    assert reportgrade.SUMS["stl_blk"] == ("stl", "blk"), "graded off both parts, as the journal settles it"
    assert ledger.DERIVED_MARKETS[("nba", "stl_blk")] == ("stl", "blk")
    assert set(TRIAL) <= ledger.NEAR_PROP_MARKETS


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
