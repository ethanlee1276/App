"""S4, the alt rung, kept in the shadow book (9 December 2026; H17, method 7 of docs/METHODS_2026-12.md).

Pre-registered in docs/AUDIT_2026-12_PLAN.md ("Shadow logs, pre-registered") before it wrote a row: for each prop
pick on the Most Likely board with bigger lines, the one rung where our chance stands furthest above the rung's own
de-vigged chance, when that is above zero, before its game, once a prop a day. H17 cannot be read from history (the
journal never kept the rungs), so it starts logging now. What is held here:
  * the rung chosen is the widest gap above zero at a main book; a rung at or under its own price, one at a book
    that is not FanDuel or DraftKings, and a started game's rungs are not logged;
  * a prop on both the Most Likely list and the one board is one row, once a day at its first sighting;
  * the row keeps the rung's line, price and book, our chance, the gap, the rung's fair as the over's, and the pick
    it hangs under; it is in the shadow file only, never the journal;
  * the build's line, the heartbeat and `homecheck.py shadow` count it.

Run directly: `python3 tests/test_the_alt_rung_is_kept_in_shadow.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger, likely  # noqa: E402
from engine import shadowbook as SH  # noqa: E402

# Tuesday 8 December 2026, 3 PM Eastern; the games tip at 7:30 PM Eastern (00:30Z on the 9th).
NOW = dt.datetime(2026, 12, 8, 20, 0, tzinfo=dt.timezone.utc)
TIP = "2026-12-09T00:30:00Z"


def _result(recs, board=(), most_likely=()):
    return {"sport": "nba", "date": "2026-12-08", "recommendations": list(recs),
            "most_likely": list(most_likely), "likely_board": {"rows": list(board)}, "games": []}


class _Sandbox:
    """The journal and the shadow book in a temp folder, and a stand-in for the store of measured AUCs."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.keep_db, self.keep_auc = ledger.DEFAULT_DB, likely.rank_auc
        self.keep_env = {k: os.environ.pop(k, None) for k in (SH.SWITCH, SH.PATH_ENV)}
        ledger.DEFAULT_DB = Path(self.dir.name) / "ledger.db"
        likely.rank_auc = lambda sport, market: {"pts": 0.72, "reb": 0.64}.get(market)
        return self

    def __exit__(self, *exc):
        ledger.DEFAULT_DB, likely.rank_auc = self.keep_db, self.keep_auc
        for k, v in self.keep_env.items():
            if v is not None:
                os.environ[k] = v
        self.dir.cleanup()


def _pick(player, rungs, side="OVER", line=20.5, odds=-160, **kw):
    r = {"player": player, "team": "BOS", "market": "pts", "side": side, "line": line, "odds": odds,
         "book": "fanduel", "model_prob": 0.66, "game_date": "2026-12-08", "kickoff": TIP, "projection": 23.0,
         "bigger_lines": rungs}
    r.update(kw)
    return r


def _rung(line, odds, prob, fair, book="draftkings"):
    return {"side": "over", "line": line, "odds": odds, "book": book, "prob": prob, "fair": fair}


def test_the_widest_gap_above_zero_at_a_main_book():
    rows = SH.alt_rows(_result([], most_likely=[
        _pick("Wide", [_rung(22.5, 120, 0.52, 0.44), _rung(24.5, 200, 0.40, 0.30), _rung(26.5, 300, 0.30, 0.29)]),
        _pick("Under Price", [_rung(22.5, 120, 0.44, 0.45), _rung(24.5, 200, 0.33, 0.33)]),
        _pick("Odd Book", [_rung(22.5, 120, 0.60, 0.44, book="pinnacle")]),
        _pick("Started", [_rung(22.5, 120, 0.60, 0.44)], kickoff="2026-12-08T19:00:00Z"),
    ]), "nba", now=NOW)
    assert [(a["row"]["player"], a["rung"]["line"]) for a in rows] == [("Wide", 24.5)], rows
    assert abs(rows[0]["gap"] - 0.10) < 1e-9


def test_once_a_prop_a_day_in_the_shadow_file_only():
    with _Sandbox() as box:
        pick = _pick("Jayson Tatum", [_rung(22.5, 120, 0.52, 0.44)])
        got = SH.journal(_result([], board=[pick], most_likely=[pick]), "nba", now=NOW)
        # S5 and S6 (9 December 2026) count their own rows: this build's Most Likely pick is logged with its reads
        assert got == {"gap": 0, "potd": 0, "alt": 1, "shape": 0, "reads": 1}, got
        again = _pick("Jayson Tatum", [_rung(23.5, 150, 0.48, 0.38)])
        assert SH.journal(_result([], most_likely=[again]), "nba", now=NOW)["alt"] == 0, "the first sighting is the row"
        under = _pick("Jaylen Brown", [{**_rung(17.5, 130, 0.50, 0.42), "side": "under"}], side="UNDER", line=19.5)
        assert SH.journal(_result([], most_likely=[under]), "nba", now=NOW)["alt"] == 1
        sconn = SH.connect()
        rows = {r["player"]: r for r in sconn.execute("SELECT * FROM bets WHERE category='altrung'")}
        t = rows["Jayson Tatum"]
        assert (t["line"], t["odds"], t["book"], t["side"], t["status"], t["stake_units"], t["grade"]) == \
            (22.5, 120, "draftkings", "OVER", "open", 1.0, "alt rung")
        assert t["hit_prob"] == 0.52 and abs(t["edge"] - 0.08) < 1e-9 and t["fair_consensus"] == 0.44
        assert t["evidence"] == "pick 20.5 at -160" and t["game_day"] == "2026-12-08"
        assert rows["Jaylen Brown"]["fair_consensus"] == 0.58, "kept as the over's, as every journal row keeps it"
        assert SH.say({"gap": 2, "alt": 1, "potd": 0}) == ("Shadow book: 2 gap row(s), 1 alt rung(s) on paper "
                                                           "(engine/shadowbook).")
        sconn.execute("UPDATE bets SET status='won', pnl_units=1.2 WHERE player='Jayson Tatum'")
        sconn.commit()
        out = "\n".join(SH.alt_report(sconn))
        sconn.close()
        assert "ALT RUNG (shadow book, category altrung; H17)" in out and "settled 1 of the 300" in out, out
        assert SH.heartbeat()["altrung"] == {"won": 1, "open": 1}
        main = ledger.connect(Path(box.dir.name) / "ledger.db")
        assert main.execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0, "the journal is never written"
        main.close()


def test_it_was_registered_before_it_logged():
    plan = (ROOT / "docs" / "AUDIT_2026-12_PLAN.md").read_text(encoding="utf-8")
    s4 = plan[plan.index("**S4. The alt rung**"):]
    assert "registered 9 December 2026, before it wrote a row" in s4[:200]
    assert "Sample: 300 settled rungs" in s4 and "Test (H17)" in s4
    src = (ROOT / "engine" / "shadowbook.py").read_text(encoding="utf-8")
    assert "alt_report(sconn)" in src[src.index("def report("):]


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
