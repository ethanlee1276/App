"""A game whose lines are old says so on every league's board, and those lines are never kept as its close.

30 December 2026, the audit of what happens when something breaks. With the odds feed down the boards go on showing the
last lines they have for up to two days, dated. Only the NFL's games carried the date: a hoops, hockey, college or
baseball game on lines 30 hours old said nothing, its page never warned the reader, and engine/lineopen, told nothing,
took them for the last line before the game, which the journal keeps as the close.

    python3 tests/test_a_games_old_lines_say_so.py
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.chdir(ROOT)

from engine import lineopen                                              # noqa: E402
from engine.sources import oddsapi as oa                                 # noqa: E402

OLD = 30 * 3600.0


def _no_network(*a, **k):
    raise urllib.error.URLError("no network in a test")


urllib.request.urlopen = _no_network


def _says(sport, game):
    """Does the game say its lines are old, and does the store the close comes from leave them out?"""
    assert game.get("price_stale") is True and game.get("price_age_s") == OLD, (sport, game.get("price_age_s"))
    game = dict(game, kickoff=game.get("kickoff") or f"{game.get('date') or '2026-07-01'}T23:00:00Z")
    conn = sqlite3.connect(":memory:")
    lineopen.ensure_tables(conn)
    before = dt.datetime.fromisoformat(str(game["kickoff"]).replace("Z", "+00:00")).timestamp() - 3600
    for lines, kept in ((dict(game, price_stale=False), before), (game, before)):
        lineopen.record(conn, sport, [lines], now=before if lines is not game else before + 600)
        assert conn.execute("SELECT now_ts FROM line_opens").fetchall() == [(kept,)], sport


def _dated(g):
    g.spread, g.total, g.home_ml, g.away_ml = -3.5, 47.5, -160, 140
    g.price_age_s, g.price_stale, g.priced_from = OLD, True, "board"


def test_hockey():
    H = __import__("test_nhl_board_builds")

    def odds(slate):
        said = H._odds(slate)
        for g in slate.games:
            g.price_age_s, g.price_stale = OLD, True
        return said
    out, _ = H.B.build("2025-10-30", H.TONIGHT, H._history(), attach_odds=odds, injuries={}, starters={}, lines={})
    _says("nhl", next(g for g in out["games"] if g["home_ml"]))
    assert out["game_bets"] and all(b["price_stale"] and b["price_age_s"] == OLD for b in out["game_bets"]), \
        [(b["bet_type"], b.get("price_age_s")) for b in out["game_bets"]]


def test_college():
    C = __import__("test_cfb_build_runs")
    lines = {"spread": (-3.5, -110, -110), "total": (47.5, -110, -110), "moneyline": (-160, 140), "price_age_s": OLD,
             "price_stale": True}
    kept = C.cfb_build.attach_odds, C.cfb_build.main

    def main():
        sys.argv.append("--cached-odds")                          # the prices on file, as every build between two pulls
        kept[1]()
    C.cfb_build.attach_odds = lambda games, lookup, **k: ({g["game_id"]: dict(lines) for g in games}, "old lines")
    C.cfb_build.main = main
    try:
        got = C._board({C.DATE: {"events": [C._game_event()]}})
    finally:
        C.cfb_build.attach_odds, C.cfb_build.main = kept
    _says("cfb", got["games"][0])


def test_hoops():
    N = __import__("test_nba_build_runs")
    asked = []

    def board_lines(slate, **k):
        for g in slate.games:
            asked.append(_dated(g))
        return SimpleNamespace(quota=SimpleNamespace(remaining=0), games_priced=1, moneylines=1, spreads=1, totals=1)
    kept = N.nba_build._board_lines_cached, oa.apply_board_lines_to_slate
    N.nba_build._board_lines_cached, oa.apply_board_lines_to_slate = (lambda league: True), board_lines
    try:
        got = N._board({N.DATE: {"events": [N._espn_event(state="pre", home_score="0", away_score="0", clock="7 PM")]}})
    finally:
        N.nba_build._board_lines_cached, oa.apply_board_lines_to_slate = kept
    assert asked, "the game was never asked for its lines"
    _says("wnba", got["games"][0])


def test_baseball():
    M = __import__("test_mlb")
    from engine.mlb.data_loader import load_mlb_slate
    from engine.mlb.pipeline import run_mlb_slate
    slate = load_mlb_slate(M.SLATE)
    for g in slate.games:
        g.price_age_s, g.price_stale = OLD, True
    game = next(g for g in run_mlb_slate(slate, il_map={})["games"] if g["home_ml"])
    _says("mlb", game)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
