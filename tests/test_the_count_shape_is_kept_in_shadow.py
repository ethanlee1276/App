"""S5, the count shape, kept in the shadow book (9 December 2026; H3's live half).

H3 held for the NFL's tackles plus assists in ten held-out seasons (engine/shapeheld; receptions in nine of ten),
so before the board prices either on a negative binomial, each prop it prices in those markets is logged with three
chances for its own side: the board's own (calibrated), the normal's raw one at its mean and width, and the count's
raw one at the same mean and width. Pre-registered in docs/AUDIT_2026-12_PLAN.md ("Shadow logs, pre-registered").
What is held here:
  * only the NFL's tackles plus assists and receptions with a projection, a width and a half-point line, before the
    game, once a prop a day; the under's chances are the over's complement;
  * the row is in the shadow file, never the journal;
  * `homecheck.py shadow` reads the three by log loss, and the test at 1,000 settled tackles plus assists.

Run directly: `python3 tests/test_the_count_shape_is_kept_in_shadow.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger  # noqa: E402
from engine import shadowbook as SB  # noqa: E402
from engine.shapeheld import p_over_count, p_over_normal  # noqa: E402

NOW = dt.datetime(2026, 12, 6, 15, 0, tzinfo=dt.timezone.utc)
KICK = "2026-12-06T18:00:00Z"


def _row(player, market="tackles_ast", side="OVER", line=6.5, mu=7.1, sd=2.9, **kw):
    r = {"player": player, "team": "SEA", "market": market, "side": side, "line": line, "odds": -115,
         "book": "fanduel", "hit_prob": 0.57, "projection": mu, "proj_std": sd, "kickoff": KICK,
         "game_date": "2026-12-06"}
    r.update(kw)
    return r


def _result(recs):
    return {"sport": "nfl", "date": "2026-W14", "recommendations": list(recs), "games": []}


def test_the_rows_are_the_nfl_s_counts_with_both_shapes_for_their_side():
    rows = SB.shape_rows(_result([
        _row("Tackler"),
        _row("Catcher", market="receptions", side="UNDER", line=4.5, mu=4.2, sd=1.9),
        _row("Yards", market="rec_yds", line=55.5, mu=60.0, sd=20.0),
        _row("Whole", line=6.0),
        _row("No Width", proj_std=None),
        _row("Started", kickoff="2026-12-06T13:00:00Z"),
        _row("Tackler", side="UNDER"),
    ]), "nfl", now=NOW)
    assert [x["row"]["player"] for x in rows] == ["Tackler", "Catcher"], rows
    t, c = rows
    assert abs(t["normal"] - p_over_normal(6.5, 7.1, 2.9 ** 2)) < 1e-12
    assert abs(t["count"] - p_over_count(6.5, 7.1, 2.9 ** 2)) < 1e-12
    assert abs(c["count"] - (1 - p_over_count(4.5, 4.2, 1.9 ** 2))) < 1e-12, "the under is the over's complement"
    assert SB.shape_rows(_result([_row("Tackler")]), "nba", now=NOW) == [], "the NFL's alone"


def test_logged_once_a_day_in_the_shadow_file_and_read_by_log_loss():
    with tempfile.TemporaryDirectory() as d:
        keep_db = ledger.DEFAULT_DB
        keep = {k: os.environ.pop(k, None) for k in (SB.SWITCH, SB.PATH_ENV)}
        try:
            ledger.DEFAULT_DB = Path(d) / "ledger.db"
            sconn = SB.connect()
            res = _result([_row("Tackler"), _row("Catcher", market="receptions", line=4.5, mu=4.2, sd=1.9)])
            assert SB.log_shapes(sconn, res, "nfl", now=NOW) == 2
            assert SB.log_shapes(sconn, res, "nfl", now=NOW) == 0, "once a prop a day"
            row = sconn.execute("SELECT * FROM bets WHERE category='shape' AND player='Tackler'").fetchone()
            assert row["hit_prob"] == 0.57 and abs(row["edge"] - round(p_over_normal(6.5, 7.1, 8.41), 4)) < 1e-9
            assert abs(row["confidence"] - round(p_over_count(6.5, 7.1, 8.41), 4)) < 1e-9
            jconn = ledger.connect()
            assert jconn.execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0, "never the journal"
            sconn.execute("UPDATE bets SET status='won' WHERE player='Tackler'")
            sconn.execute("UPDATE bets SET status='lost' WHERE player='Catcher'")
            sconn.commit()
            text = "\n".join(SB.shape_report(sconn))
            assert "tackles_ast: n 1" in text and "receptions: n 1" in text
            assert f"THE TEST: not proven yet: 1 settled, under {SB.SHAPE_READ_AT}" in text
            assert "shape_report(sconn)" in (ROOT / "engine" / "shadowbook.py").read_text(encoding="utf-8")
            assert SB.say({"gap": 0, "shape": 2}) == "Shadow book: 0 gap row(s), 2 count-shape row(s) on paper (engine/shadowbook)."
        finally:
            ledger.DEFAULT_DB = keep_db
            for k, v in keep.items():
                if v is not None:
                    os.environ[k] = v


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
