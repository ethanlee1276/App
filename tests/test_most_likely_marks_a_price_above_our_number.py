"""Most Likely marks a pick whose price asks more than our number (step AIW, 29 November 2026).

The Record's week of 20 to 26 November: Most Likely went 430-251 (63.1%) and lost 2.57 units, its prices implying
64.2% where our own chances averaged 61.6%. Asked to choose (keep them, drop them, or keep and mark them), Ethan
answered "3, C": keep every pick, and mark the ones whose price needs a bigger chance to break even than ours. What
these hold:

  * a row is marked when its price's break-even chance (its American odds, the margin in them) is above our chance
    as the card says them, in whole points: never "needs 60%, we give it 60%";
  * the mark is made last, on the chance each row ends up showing (likelyboard.harmonize writes the board's number
    onto the list first), on the list and on the board alike, and the board counts them;
  * the Record keeps how marked and unmarked picks did, apart (ledger.likely_report ``by_price``);
  * the list wears "Priced above our number" with both numbers, and the Record draws the two rows. The words
    travel with the row, written by the engine, so the first visit's script carries none of them.

    python3 tests/test_most_likely_marks_a_price_above_our_number.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger  # noqa: E402
from engine import likelyboard as LB  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
RECORD = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def test_a_price_that_needs_more_than_our_chance_is_marked():
    r = {"player": "A", "odds": -180, "model_prob": 0.61}          # needs 64.3%
    assert LB.mark_price(r) is True
    assert r[LB.PRICE_KEY] == {"needs": 0.6429, "ours": 0.61, "tag": "Priced above our number",
                               "tip": "This price needs a 64% chance to break even, and we give it 61%: likely to "
                                      "hit, but if our number is right, this price loses money over time."}
    r = {"player": "B", "odds": -150, "model_prob": 0.66}          # needs 60%: within
    assert LB.mark_price(r) is False and LB.PRICE_KEY not in r
    r = {"player": "C", "odds": -151, "model_prob": 0.6}           # needs 60.2%, both read 60%: not marked
    assert LB.mark_price(r) is False, "never 'needs 60%, we give it 60%'"
    r = {"player": "D", "odds": 120, "model_prob": 0.42}           # needs 45.5%: marked, plus money too
    assert LB.mark_price(r) is True and r[LB.PRICE_KEY]["needs"] == 0.4545
    for odds in (None, "", 0, "x"):
        r = {"player": "E", "odds": odds, "model_prob": 0.5, LB.PRICE_KEY: {"needs": 1}}
        assert LB.mark_price(r) is False and LB.PRICE_KEY not in r, "no price, no mark, and a stale one comes off"
    r = {"player": "F", "odds": -200}
    assert LB.mark_price(r) is False, "no chance, no mark"


def test_the_mark_is_made_on_the_chance_each_row_ends_up_showing():
    src = (ROOT / "engine" / "likelyboard.py").read_text(encoding="utf-8")
    at = src.index("def harmonize(result: dict) -> int:")
    body = src[at:src.index("\ndef ", at + 10)]
    tail = body[body.index("_read_picks_follow_the_board(result, by, dropped)"):]
    assert "mark_price(r)" in tail and 'board["priced_above"]' in tail, "after every write of a chance"
    assert body.count("return ") == 1, "one way out, so the mark is always made"
    result = {"most_likely": [{"player": "A", "market": "receptions", "side": "OVER", "line": 4.5, "odds": -180,
                               "model_prob": 0.61}],
              "likely_board": {"rows": [{"player": "B", "market": "points", "side": "OVER", "line": 20.5,
                                         "odds": -110, "model_prob": 0.56}], "held": []}}
    LB.harmonize(result)
    assert result["most_likely"][0][LB.PRICE_KEY]["needs"] == 0.6429
    assert LB.PRICE_KEY not in result["likely_board"]["rows"][0]
    assert result["likely_board"]["priced_above"] == 1


def test_the_record_keeps_how_each_kind_did():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    rows = [
        # priced above our number: -200 needs 66.7%, we said 60%
        ("nfl", "A", -200, 0.60, "won", 0.05, 0.1), ("nfl", "B", -200, 0.60, "lost", -0.1, 0.1),
        ("nfl", "C", -200, 0.60, "lost", -0.1, 0.1),
        # within: -120 needs 54.5%, we said 62%
        ("nfl", "D", -120, 0.62, "won", 0.0833, 0.1), ("nfl", "E", -120, 0.62, "won", 0.0833, 0.1),
        # another league's, for the scoped read
        ("nba", "F", -300, 0.61, "won", 0.0333, 0.1)]
    for sp, who, odds, p, st, pnl, stake in rows:
        conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, odds, hit_prob, status, "
                     "pnl_units, stake_units, category) VALUES ('2026-11-28T12:00', ?, '2026-11-28', ?, 'receptions',"
                     " 'OVER', 4.5, ?, ?, ?, ?, ?, 'likely')", (sp, who, odds, p, st, pnl, stake))
    conn.commit()
    rep = ledger.likely_report(conn, sport="nfl")
    bp = rep["by_price"]
    assert set(bp) == {"above", "within"}, bp
    assert (bp["above"]["n"], bp["above"]["w"], bp["above"]["needs"], bp["above"]["claimed"]) == (3, 1, 0.6667, 0.6)
    assert bp["above"]["units"] == -0.15 and bp["above"]["enough"] is False
    assert (bp["within"]["n"], bp["within"]["w"]) == (2, 2) and bp["within"]["units"] == 0.17
    assert ledger.likely_report(conn, sport="nba")["by_price"] == {
        "above": {"n": 1, "w": 1, "claimed": 0.61, "needs": 0.75, "actual": 1.0, "units": 0.03, "roi": 0.333,
                  "enough": False}}


def _node(script: str):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    at = APP.index("function likelyTagsHTML(r) {")
    fn = APP[at:APP.index("\n}\n", at) + 3]
    head = ("const vm = require('vm');"
            "const esc = (s) => String(s == null ? '' : s).replace(/[&<>\"']/g, (c) => '&#' + c.charCodeAt(0) + ';');"
            "const ctx = { escapeHtml: esc, escapeAttr: esc, state: { data: {} }, likelyHeldTag: () => null,"
            " cardScanRead: () => null, scanReadForBet: () => null, surname: (s) => s };"
            "vm.createContext(ctx);"
            f"vm.runInContext({json.dumps(fn)}, ctx);")
    out = subprocess.run([node, "-e", head + script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_the_list_and_the_record_say_it():
    row = {"odds": -180, "model_prob": 0.61}
    LB.mark_price(row)
    pa = json.dumps(row[LB.PRICE_KEY])
    got = _node("process.stdout.write(JSON.stringify(["
                f"vm.runInContext('likelyTagsHTML', ctx)({{ player: 'A', priced_above: {pa} }}),"
                f"vm.runInContext('likelyTagsHTML', ctx)({{ kind: 'game', priced_above: {pa} }}),"
                f"vm.runInContext('likelyTagsHTML', ctx)({{ player: 'C', price_short: true, priced_above: {pa} }}),"
                "vm.runInContext('likelyTagsHTML', ctx)({ player: 'D' })]));")
    if got is not None:
        prop, game, college, plain = got
        assert ('<span class="ml-tag down" title="This price needs a 64% chance to break even, and we give it 61%: '
                'likely to hit, but if our number is right, this price loses money over time.">Priced above our number'
                '</span>') in prop
        assert "Priced above our number" in game, "a game line's price is judged the same way"
        assert "Priced above our number" not in college and "Price too high to stake" in college, "said once"
        assert plain == ""
    assert '[["within", "Priced within our number"], ["above", "Priced above our number"]]' in RECORD
    assert "Priced above our number" not in APP and "break even, and we give it" not in APP, "the engine's words"
    assert ".filter(([k]) => bp[k] && bp[k].n).map(([k, w]) => mkRow(w, bp[k])).join(\"\");" in RECORD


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
