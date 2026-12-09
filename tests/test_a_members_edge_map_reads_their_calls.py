"""A member's edge map reads their settled tail and fade calls by league and market (the December audit's idea 10).

9 December 2026 (docs/QELLYS_FULL_AUDIT_PROMPT.md section 9: "Your edge map. From a user's Tail/Fade history, the
sports and markets where the site's picks have won for them"; docs/IDEAS.md). What is held here
(engine/tailfade.edge_map, web/js/app.js tfMapHTML):
  * every settled call counts, not only the recent twelve the card lists; open and void calls do not;
  * each league, market and stance is one row, the most decided first, MAP_ROWS at most;
  * the card draws a row only at three decided calls or more, green where it is up and red where it is down.

Run directly: `python3 tests/test_a_members_edge_map_reads_their_calls.py`
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import tailfade as TF  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _conn(calls):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE tf_calls (user_id INTEGER, call_id TEXT, sport TEXT, date TEXT, player TEXT, market TEXT, "
                 "side TEXT, line REAL, stance TEXT, status TEXT, result TEXT, created_at REAL)")
    conn.executemany("INSERT INTO tf_calls VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", calls)
    return conn


def test_every_settled_call_by_league_market_and_stance():
    calls = []
    for i in range(20):
        calls.append((1, f"a{i}", "nba", "2026-12-01", f"P{i}", "reb", "OVER", 5.5, "tail", "settled",
                      "won" if i % 4 else "lost", float(i)))
    calls += [(1, "b1", "nfl", "2026-12-01", "Q", "rec_yds", "OVER", 50.5, "fade", "settled", "lost", 1.0),
              (1, "b2", "nfl", "2026-12-01", "Q", "rec_yds", "OVER", 50.5, "fade", "settled", "won", 2.0),
              (1, "b3", "nfl", "2026-12-01", "Q", "rec_yds", "OVER", 50.5, "fade", "open", "", 3.0),
              (1, "b4", "nfl", "2026-12-01", "Q", "rec_yds", "OVER", 50.5, "fade", "settled", "void", 4.0),
              (2, "c1", "nba", "2026-12-01", "Z", "reb", "OVER", 5.5, "tail", "settled", "won", 1.0)]
    got = TF.edge_map(_conn(calls), 1)
    assert got[0] == {"sport": "nba", "market": "reb", "stance": "tail", "w": 15, "l": 5}, "all twenty, not twelve"
    assert got[1] == {"sport": "nfl", "market": "rec_yds", "stance": "fade", "w": 1, "l": 1}, "open and void left out"
    assert len(got) == 2, "another member's calls are theirs"
    many = [(1, f"m{i}", "nhl", "2026-12-01", "X", f"mkt{i}", "OVER", 1.5, "tail", "settled", "won", 1.0)
            for i in range(TF.MAP_ROWS + 5)]
    assert len(TF.edge_map(_conn(many), 1)) == TF.MAP_ROWS
    src = (ROOT / "engine" / "tailfade.py").read_text(encoding="utf-8")
    assert '"map": edge_map(conn, user_id),' in src


def test_the_card_draws_rows_at_three_calls_or_more():
    assert "${tfMapHTML(me.map)}" in APP and ".tf-map-c.up" in (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    i = APP.index("function tfMapHTML(")
    j = APP.index("\n}\n", i) + 3
    code = ("const escapeHtml = (s) => String(s); const lgCode = (s) => s.toUpperCase();"
            " const marketWord = (k) => ({reb: 'rebounds', rec_yds: 'receiving yards'})[k] || k;\n" + APP[i:j]
            + "\nconsole.log(JSON.stringify([tfMapHTML([{sport: 'nba', market: 'reb', stance: 'tail', w: 15, l: 5},"
              " {sport: 'nfl', market: 'rec_yds', stance: 'fade', w: 1, l: 3}, {sport: 'nhl', market: 'sog', stance: 'tail', w: 1, l: 1}]),"
              " tfMapHTML([]), tfMapHTML(undefined)]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    html, empty, none = json.loads(out.stdout)
    assert '<span class="tf-map-c up">NBA rebounds · tailed 15-5</span>' in html, html
    assert '<span class="tf-map-c dn">NFL receiving yards · faded 1-3</span>' in html, html
    assert "NHL" not in html and empty == "" and none == ""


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
