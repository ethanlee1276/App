"""The Smith-Njigba signature and confluence are read off the journal's picks and the sims kept before each game.

9 December 2026, the December audit's section 7 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "we predicted that Jaxon
Smith-Njigba was going to go under on his receptions last night, and we were able to use a combination of game sims
and stuff"; H5 and H6 in docs/AUDIT_2026-12_PLAN.md). `python3 homecheck.py signals` (engine/simsignature). What is
held here:
  * a pick finds its game's pre-game sim by its day and its club, and the player's median for its market;
  * the signature is a pick on the sim's side where the market's fair favours the other side;
  * confluence counts the projection, the sim and the market agreeing with the pick's side;
  * the read says what it cannot see (no matchup read per pick), and writes nothing; it is not part of `all`.

Run directly: `python3 tests/test_the_smith_njigba_signature_and_confluence_are_read.py`
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger  # noqa: E402
from engine import simsignature as SS  # noqa: E402


def _sims(base: Path):
    d = base / "nfl"
    d.mkdir(parents=True)
    doc = {"sim": {"away": "SEA", "home": "LAR", "players": [
        {"name": "Jaxon Smith-Njigba", "side": "away", "lines": {"receptions": {"p10": 3, "p50": 5.0, "p90": 8}}},
        {"name": "Puka Nacua", "side": "home", "lines": {"receptions": {"p10": 4, "p50": 7.0, "p90": 10}}}]},
        "inputs": None, "graded": None}
    with gzip.open(d / "2026-12-07_SEA_LAR.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(doc, fh)


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    rows = [
        # The signature: the sim's median (5.0) under the line 6.5, the market's fair over 0.56 (it favours the over),
        # the pick the under at +115: won.
        ("Jaxon Smith-Njigba", "SEA", "receptions", "UNDER", 6.5, 115, 0.47, 0.56, 6.1, "won", 1.15, "likely"),
        # Not the signature: the sim (7.0) and the market (0.60) both on the over; the pick the over; lost.
        ("Puka Nacua", "LAR", "receptions", "OVER", 6.5, -150, 0.62, 0.60, 7.2, "lost", -1.0, "board"),
        # No sim kept for this game: read for the market and the projection only.
        ("Tyreek Hill", "MIA", "receptions", "OVER", 5.5, -120, 0.58, 0.55, 6.0, "won", 0.83, "report"),
    ]
    for who, team, market, side, line, odds, hp, fc, proj, status, pnl, cat in rows:
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, team, market, side, line, book, odds, hit_prob, "
            "fair_consensus, projection, stake_units, status, pnl_units, category) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-07T15:00", "nfl", "2026-W14", "2026-12-07", who, team, market, side, line, "FanDuel", odds, hp,
             fc, proj, 1.0, status, pnl, cat))
    conn.commit()
    return conn


def test_each_pick_finds_its_sim_and_its_reads():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "sims"
        _sims(base)
        conn = _journal(d)
        rows = {r["player"]: r for r in SS.picks(conn, SS.Sims(base))}
        jsn, puka, hill = rows["Jaxon Smith-Njigba"], rows["Puka Nacua"], rows["Tyreek Hill"]
        assert jsn["sim_p50"] == 5.0 and jsn["sim_side"] == "UNDER" and jsn["market_side"] == "OVER"
        assert jsn["signature"] is True and jsn["agree"] == 2 and jsn["reads"] == 3, \
            "the projection (6.1) and the sim with the pick, the market against it"
        assert puka["signature"] is False and puka["agree"] == 3, "projection, sim and market all on the over"
        assert hill["sim_p50"] is None and hill["reads"] == 2 and hill["signature"] is False
        conn.close()
    assert SS.market_side(0.56) == "OVER" and SS.market_side(0.44) == "UNDER" and SS.market_side(0.5) is None
    assert SS.market_side(None) is None and SS.market_side(1.2) is None


def test_the_read_says_what_it_cannot_see_writes_nothing_and_is_not_in_all():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "sims"
        _sims(base)
        conn = _journal(d)
        before = conn.total_changes
        text = "\n".join(homecheck.signals(conn, where=base))
        assert conn.total_changes == before
        assert text.startswith("SIGNALS (H5 and H6, registered 2026-12-09)")
        assert "3 settled prop picks; 2 with their game's sim kept (67%)." in text
        assert "the journal keeps no matchup read per pick" in text
        assert "H5 the signature (sim's side, market's other): n 1 · hit 100.0%" in text
        assert "H6 3 of 3 reads agree: n 1 · hit 0.0%" in text and "H6 2 of 3 reads agree: n 1 · hit 100.0%" in text
        conn.close()
    assert homecheck.CHECKS["signals"][2] is False


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
