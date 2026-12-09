"""S6, each Most Likely pick's reads kept at pick time, for H6 as the brief wrote it (9 December 2026).

docs/SIMS_REPORTS_AUDIT_2026-12.md fix #2: the journal keeps three of the brief's seven reads, so the confluence count
(H6) could only be read on those. From this push every Most Likely pick is kept in the shadow book with its reads for
its own side: the projection against the line, the price's own chance, what the defence allows per game against the
league, and the game script's tilt on the market's projection; each +1 its way, -1 against, 0 even. What is held:
  * each read's sign follows the pick's side, a read the row does not carry is left out, and a row with no read is
    not kept;
  * once a prop a day, before its game, in the shadow file only;
  * `homecheck.py shadow` reads hit less the price by how many reads leaned the pick's way, and the test (three or
    more against one or none at 2,000 settled) says not proven yet, holds and no.

Run directly: `python3 tests/test_each_pick_s_reads_are_kept_for_the_confluence_test.py`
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

from engine import ledger  # noqa: E402
from engine import shadowbook as SB  # noqa: E402

NOW = dt.datetime(2026, 12, 8, 20, 0, tzinfo=dt.timezone.utc)
TIP = "2026-12-09T00:30:00Z"


def _row(player, side="OVER", **kw):
    r = {"player": player, "team": "BOS", "market": "pts", "side": side, "line": 20.5, "odds": -130,
         "book": "fanduel", "model_prob": 0.62, "implied_prob": 0.565, "projection": 23.1, "game_date": "2026-12-08",
         "kickoff": TIP, "matchup_card": {"per_game": 24.0, "league": 22.0},
         "game_script": {"tilt": 1.02}}
    r.update(kw)
    return r


def test_each_read_leans_by_the_pick_s_side():
    assert SB.reads_of(_row("A")) == {"proj": 1, "market": 1, "matchup": 1, "script": 1}
    assert SB.reads_of(_row("A", side="UNDER")) == {"proj": -1, "market": 1, "matchup": -1, "script": -1}, \
        "the price is the side's own chance"
    even = _row("B", implied_prob=0.51, matchup_card={"per_game": 22.3, "league": 22.0}, game_script={"tilt": 1.002})
    assert SB.reads_of(even) == {"proj": 1, "market": 0, "matchup": 0, "script": 0}
    bare = _row("C", matchup_card=None, game_script="favourite runs", implied_prob=None)
    assert SB.reads_of(bare) == {"proj": 1}, "a read the row does not carry is left out"
    assert SB.reads_of(_row("D", side="")) == {}


def _sandbox():
    d = tempfile.TemporaryDirectory()
    keep = (ledger.DEFAULT_DB, {k: os.environ.pop(k, None) for k in (SB.SWITCH, SB.PATH_ENV)})
    ledger.DEFAULT_DB = Path(d.name) / "ledger.db"
    return d, keep


def _restore(d, keep):
    ledger.DEFAULT_DB = keep[0]
    for k, v in keep[1].items():
        if v is not None:
            os.environ[k] = v
    d.cleanup()


def test_kept_once_a_day_before_the_game_in_the_shadow_file_and_read_by_count():
    d, keep = _sandbox()
    try:
        sconn = SB.connect()
        res = {"sport": "nba", "date": "2026-12-08", "games": [],
               "most_likely": [_row("Four"), _row("Started", kickoff="2026-12-08T19:00:00Z")],
               "likely_board": {"rows": [_row("Four"), _row("Two", side="UNDER", projection=19.0,
                                                            matchup_card={"per_game": 23.0, "league": 22.0})]}}
        assert SB.log_reads(sconn, res, "nba", now=NOW) == 2, "Four once, Two; the started game not at all"
        assert SB.log_reads(sconn, res, "nba", now=NOW) == 0, "once a prop a day"
        four = sconn.execute("SELECT * FROM bets WHERE category='reads' AND player='Four'").fetchone()
        assert four["edge"] == 4 and four["hit_prob"] == 0.62 and four["confidence"] == 0.565
        assert json.loads(four["evidence"]) == {"matchup": 1, "market": 1, "proj": 1, "script": 1}
        two = sconn.execute("SELECT * FROM bets WHERE category='reads' AND player='Two'").fetchone()
        assert two["edge"] == 2, json.loads(two["evidence"])
        assert ledger.connect().execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0, "never the journal"
        sconn.execute("UPDATE bets SET status='won' WHERE player='Four'")
        sconn.execute("UPDATE bets SET status='lost' WHERE player='Two'")
        sconn.commit()
        text = "\n".join(SB.reads_report(sconn))
        assert "4 reads its way: n 1 · hit 100.0%" in text and "2 reads its way: n 1 · hit 0.0%" in text
        assert f"THE TEST: not proven yet: 2 settled, under {SB.READS_AT}" in text
    finally:
        _restore(d, keep)


def test_the_test_says_holds_and_no_at_its_sample():
    d, keep = _sandbox()
    try:
        sconn = SB.connect()
        stamp = "2026-12-08T12:00:00"

        def put(i, edge, won):
            sconn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, odds, hit_prob, edge, "
                          "confidence, grade, stake_units, status, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (stamp, "nba", "2026-12-08", f"P{i}", "pts", "OVER", 20.5, -130, 0.6, edge, 0.565,
                           "reads", 1.0, "won" if won else "lost", "reads"))

        for i in range(1200):
            put(i, 4, i % 100 < 70)            # 70% against a 56.5% price
        for i in range(1200, 2400):
            put(i, 1, i % 100 < 52)            # 52%
        sconn.commit()
        assert any(x.startswith("  THE TEST: holds") for x in SB.reads_report(sconn))
        sconn.execute("UPDATE bets SET status='lost' WHERE category='reads' AND edge=4 AND CAST(substr(player, 2) AS "
                      "INTEGER) % 100 >= 52")
        sconn.commit()
        assert any(x.startswith("  THE TEST: no") for x in SB.reads_report(sconn))
    finally:
        _restore(d, keep)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
