"""The Record splits every market by its side (step AIX, 29 November 2026).

Ethan's answer to decision 2, 29 November: "2, yes": add win and loss by over and under, per market, to the Record.
The public record read that day shows why: the Edge book's NFL receptions unders went 175-137 for +22.0 units while
its receptions overs went 137-104 for -6.5, and the Record's market split drew them as one row, 312-241. What these
hold:

  * the Edge record carries each market by side (ledger.performance ``by_market_side``, "receptions|UNDER"); a
    game's winner and its spread are said by team, not over and under, so each keeps one row;
  * the Most Likely record splits every market by side, not only the scorer markets (ledger.likely_report
    ``sides``), the pooled row kept for every reader of it;
  * the Record's split chips gain "Market and side", each row said "Receptions · Under", a scorer market's
    "Anytime TD · no TD"; the Most Likely table draws a row per side, over or under, a moneyline and a spread one.

    python3 tests/test_the_record_splits_every_market_by_side.py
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

RECORD = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def _journal(rows):
    """A journal of settled picks: (category, market, side, status, pnl, hit_prob)."""
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    for i, (cat, market, side, status, pnl, p) in enumerate(rows):
        conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, hit_prob, status, "
                     "pnl_units, stake_units, category, grade) VALUES ('2026-11-28T12:00', 'nfl', '2026-11-28', ?, ?, "
                     "?, 4.5, 'DraftKings', -110, ?, ?, ?, 1.0, ?, 'B')",
                     (f"Player {i}", market, side, p, status, pnl, cat))
    conn.commit()
    return conn


def test_the_edge_record_carries_each_market_by_side():
    conn = _journal([("main", "receptions", "UNDER", "won", 0.91, 0.56)] * 3
                    + [("main", "receptions", "UNDER", "lost", -1.0, 0.56)]
                    + [("main", "receptions", "OVER", "lost", -1.0, 0.6)] * 2
                    + [("main", "moneyline", "OVER", "won", 0.5, 0.62)]
                    + [("main", "anytime_td", "UNDER", "won", 0.3, 0.7)])
    p = ledger.performance(conn, sport="nfl")
    ms = p["by_market_side"]
    assert set(ms) == {"receptions|UNDER", "receptions|OVER", "moneyline", "anytime_td|UNDER"}, ms
    assert (ms["receptions|UNDER"]["w"], ms["receptions|UNDER"]["l"]) == (3, 1)
    assert round(ms["receptions|UNDER"]["net_u"], 2) == 1.73
    assert (ms["receptions|OVER"]["w"], ms["receptions|OVER"]["l"]) == (0, 2)
    assert (p["by_market"]["receptions"]["w"], p["by_market"]["receptions"]["l"]) == (3, 3), "the pooled row stays"


def test_the_most_likely_record_splits_every_market_by_side():
    conn = _journal([("likely", "rec_yds", "OVER", "won", 0.04, 0.66)] * 3
                    + [("likely", "rec_yds", "UNDER", "lost", -0.1, 0.58)]
                    + [("likely", "moneyline", "OVER", "won", 0.03, 0.7)])
    lk = ledger.likely_report(conn, sport="nfl")
    ry = lk["by_market"]["rec_yds"]
    assert (ry["n"], ry["w"]) == (4, 3), "the pooled row stays"
    assert (ry["sides"]["OVER"]["n"], ry["sides"]["OVER"]["w"]) == (3, 3)
    assert (ry["sides"]["UNDER"]["n"], ry["sides"]["UNDER"]["w"]) == (1, 0)


def _node(js: str):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_the_split_chips_say_each_side():
    at = RECORD.index("function recSplitsSection(o, booksDrawn) {")
    fn = RECORD[at:RECORD.index("\n}\n", at) + 3]
    split = {"receptions|UNDER": {"w": 3, "l": 1, "net_u": 1.73}, "receptions|OVER": {"w": 0, "l": 2, "net_u": -2},
             "moneyline": {"w": 1, "l": 0, "net_u": 0.5}, "anytime_td|UNDER": {"w": 1, "l": 0, "net_u": 0.3}}
    got = _node("const vm = require('vm');"
                "const ctx = { _recSplit: 'market_side', marketWord: (m) => ({ receptions: 'Receptions',"
                " moneyline: 'Moneyline', anytime_td: 'Anytime TD' })[m] || m,"
                " recBucketTable: (title, t) => JSON.stringify([title, Object.keys(t)]) };"
                "vm.createContext(ctx);"
                f"vm.runInContext({json.dumps(fn)}, ctx);"
                f"const html = vm.runInContext('recSplitsSection', ctx)({{ by_market_side: {json.dumps(split)},"
                " by_side: { OVER: {} } }, false);"
                "const m = html.match(/\\[\"By market and side\",\\[[^\\]]*\\]\\]/);"
                "process.stdout.write(JSON.stringify([m ? JSON.parse(m[0]) : null, html.includes('Market and side')]));")
    if got is not None:
        table, chip = got
        assert chip, "the chip"
        assert table == ["By market and side", ["Receptions · Under", "Receptions · Over", "Moneyline",
                                                "Anytime TD · no TD"]], table
    assert '["market_side", "Market and side", o.by_market_side]' in RECORD


def test_the_most_likely_table_draws_a_row_per_side():
    at = RECORD.index("function recLikelySection(lk, scope) {")
    body = RECORD[at:RECORD.index("\nfunction ", at + 10)]
    assert 'return yn ? yn[no ? 1 : 0] : no ? "Under" : "Over";' in body, "over or under, a scorer's yes or no"
    assert 'const sides = m === "moneyline" || m === "spread" ? [] : Object.entries(d.sides || {});' in body, \
        "a game's winner and its spread keep one row"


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
