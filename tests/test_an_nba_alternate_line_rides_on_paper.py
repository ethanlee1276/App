"""An NBA Most Likely pick on an alternate line rides on paper (engine/stakeplan ALT_PAPER, step AJJ, 29 November 2026).

Ethan, 29 November: "ok keep going". The NBA's staked Most Likely book, split by where each pick sat on the book's
ladder: picks at the main line made +3.4% on 505 units staked (+17.2 units), picks at a safer alternate line -0.1% on
407 (-0.4), the main line ahead in each half-month the book has been staked. An alternate ladder carries a bigger hold.
Staked on the main line only, the book makes the same money on 44% less. What these hold:

  * for a game from 1 December, an NBA Most Likely pick on an alternate line (``rung`` "alt") carries no stake; a
    main-line pick, a game row, another league, an earlier game, a row with no day, or QB_ALT_LINE_PAPER off keeps it;
  * the journal puts such a pick on paper (still published, still graded) and marks it, so its card says so; the
    publish marks it too, whichever runs first; the list itself is untouched;
  * the staked record agrees: an NBA Most Likely row journaled on paper from the day carries no stake there;
  * the card's words name no one's pronoun.

    python3 tests/test_an_nba_alternate_line_rides_on_paper.py
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L, stakeplan as SP                                  # noqa: E402

DAY = "2026-12-02"


def _ml(rung="alt", day=DAY, **kw):
    r = {"kind": "prop", "player": "Jalen Brunson", "team": "NYK", "opponent": "BOS", "market": "ast",
         "market_label": "Assists", "side": "OVER", "line": 5.5, "odds": -220, "book": "fanduel",
         "model_prob": 0.70, "implied_prob": 0.69, "rung": rung, "main_line": 7.5, "game_date": day, "date": day}
    r.update(kw)
    return r


def _switch(value):
    was = os.environ.get(SP.ALT_PAPER_ENV)
    if value is None:
        os.environ.pop(SP.ALT_PAPER_ENV, None)
    else:
        os.environ[SP.ALT_PAPER_ENV] = value
    return was


def test_the_rule_names_its_league_its_day_and_its_rung():
    assert SP.ALT_PAPER == {"sports": ("nba",), "since": "2026-12-01"}
    assert SP.alt_papered("nba", _ml("alt")) and SP.alt_papered("NBA", _ml("alt"))
    assert not SP.alt_papered("nba", _ml("main")), "the main line keeps its stake"
    assert not SP.alt_papered("nba", _ml("", kind="game")), "a game row has no rung"
    for sport in ("nfl", "cfb", "nhl", "mlb", "cbb"):
        assert not SP.alt_papered(sport, _ml("alt")), sport
    assert not SP.alt_papered("nba", _ml("alt", day="2026-11-30")), "not before the day"
    assert not SP.alt_papered("nba", _ml("alt", game_date=None, date=None)), "a row with no day keeps its stake"
    assert SP.alt_papered("nba", _ml("alt", game_date=None, date=None), today="2026-12-03"), "the board's own day"
    was = _switch("off")
    try:
        assert not SP.alt_papered("nba", _ml("alt")), "switched off"
    finally:
        _switch(was)


def test_the_publish_marks_an_alternate_line_once():
    board = {"date": DAY, "most_likely": [_ml("alt"), _ml("main"), _ml("alt", day="2026-11-30")]}
    assert SP.stamp_alt_paper(board, "nba") == 1
    alt, main, early = board["most_likely"]
    assert alt.get("alt_unstaked") and not main.get("alt_unstaked") and not early.get("alt_unstaked")
    assert SP.stamp_alt_paper(board, "nba") == 0, "never twice"
    assert SP.stamp_alt_paper(board, "nfl") == 0 and SP.stamp_alt_paper(None, "nba") == 0
    gate = (ROOT / "engine" / "gate.py").read_text(encoding="utf-8")
    assert "stakeplan.stamp_alt_paper(payload, sport)" in gate


def test_the_journal_puts_an_alternate_line_on_paper():
    conn = L.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
    L.configure_bankroll(conn, starting=1000, unit_pct=1.0)
    L.set_cfg(conn, L.STAKE_PLAN_KEY, json.dumps({"nba": {"likely": {"staked": True}}}))
    assert L.likely_is_staked("nba", conn)
    soon = max((_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=1)).date().isoformat(), SP.ALT_PAPER["since"])
    alt = _ml("alt", day=soon, player="Jalen Brunson")
    main = _ml("main", day=soon, player="Josh Hart", line=7.5, odds=-130, model_prob=0.6)
    L.log_most_likely(conn, {"sport": "nba", "date": soon, "most_likely": [alt, main]})
    got = {r["player"]: (r["category"], float(r["stake_units"]), float(r["stake_dollars"] or 0))
           for r in conn.execute("SELECT player, category, stake_units, stake_dollars FROM bets")}
    assert got["Jalen Brunson"][0] == "likely" and got["Jalen Brunson"][2] == 0.0, got
    assert got["Josh Hart"][0] == L.LIKELY_LIVE_CATEGORY and got["Josh Hart"][1] > 0, got
    assert alt.get("alt_unstaked") and not main.get("alt_unstaked"), "the card hears it from the journal"
    was = _switch("off")
    try:
        conn2 = L.connect(os.path.join(tempfile.mkdtemp(), "t2.db"))
        L.configure_bankroll(conn2, starting=1000, unit_pct=1.0)
        L.set_cfg(conn2, L.STAKE_PLAN_KEY, json.dumps({"nba": {"likely": {"staked": True}}}))
        L.log_most_likely(conn2, {"sport": "nba", "date": soon, "most_likely": [_ml("alt", day=soon)]})
        cat = conn2.execute("SELECT category FROM bets").fetchone()["category"]
        assert cat == L.LIKELY_LIVE_CATEGORY, "switched off, staked as before"
    finally:
        _switch(was)


def test_the_staked_record_agrees_from_the_day():
    def row(day, category, status="won"):
        return {"day": day, "date": day, "sport": "nba", "player": f"P{day}{category}", "market": "ast",
                "side": "OVER", "category": category, "odds": -200, "status": status, "stake_units": 0.25,
                "pnl_units": 0.125 if status == "won" else -0.25}
    rows = [row("2026-11-30", "likely"), row("2026-12-02", "likely"), row("2026-12-02", "likely_live")]
    # The NBA's Most Likely book staked from the first day, as the plan says it is now.
    old_go = dict(SP.LIKELY_GO)
    try:
        SP.LIKELY_GO.update({"n": 0, "z": -99.0, "off": -999.0})
        flags, _state = SP.replay(rows)
    finally:
        SP.LIKELY_GO.clear()
        SP.LIKELY_GO.update(old_go)
    assert flags == [True, False, True], flags


def test_the_card_says_it_in_words_that_name_no_one():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    i = js.index("if (r.alt_unstaked && !r.price_short) {")
    words = js[i:i + 400]
    assert "Alternate line, not staked" in words
    for w in (" his ", " her ", " he ", " she ", " him "):
        assert w not in words, w
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    body = src[src.index("def log_most_likely("):]
    assert "if staked and stake_units and _alt_papered(sport, r, row_date):" in body


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
