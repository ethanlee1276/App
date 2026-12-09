"""An Edge pick shows its safer line, off the Most Likely board (the December audit's idea 4).

9 December 2026 (docs/QELLYS_FULL_AUDIT_PROMPT.md section 9: "Safer line. Next to each pick, show the alt line where
our chance is about 75% and the price is still no heavier than −200. Same read, more wins."; docs/IDEAS.md scored it
1.5, the next to build). What is held here (web/js/app.js saferLineOf, saferHTML):
  * the safer line is the same player's same market and side at a number that wins whenever the pick's does (an over
    below, an under above), taken from the Most Likely board so both pages say one number;
  * it is the one nearest 75%, never under SAFER_MIN_P, never heavier than −200; none qualifying, nothing is shown;
  * it rides in the Edge row's words, never staked or journaled, and the first paint stays inside its budget.

Run directly: `python3 tests/test_an_edge_pick_shows_its_safer_line.py`
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    i = APP.index(f"function {name}(")
    j = APP.index("\n}\n", i) + 3
    return APP[i:j]


def test_the_row_carries_it_and_the_card_says_it():
    assert "bet_links: r.bet_links, bet_ev: r.bet_ev, safer: saferLineOf(r)," in APP
    assert "${saferHTML(r.safer)}</span>" in APP
    assert ".hd-what .hd-safer" in (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def test_the_nearest_to_75_kinder_number_at_minus_200_or_shorter():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    consts = re.search(r"const SAFER_MIN_P = [^\n]+\n", APP).group(0)
    code = ("const escapeHtml = (s) => String(s); const oddsTxt = (v) => (v > 0 ? '+' + v : String(v));\n"
            "const wholePct = (x) => `${Math.round(Number(x) * 100)}%`;\n"
            "const state = {data: {likely_board: {rows: [\n"
            "  {player: 'Stephon Castle', market: 'reb', side: 'over', line: 3.5, odds: -190, model_prob: 0.74, book: 'FanDuel'},\n"
            "  {player: 'Stephon Castle', market: 'reb', side: 'over', line: 2.5, odds: -320, model_prob: 0.86, book: 'FanDuel'},\n"
            "  {player: 'Stephon Castle', market: 'reb', side: 'over', line: 4.5, odds: -150, model_prob: 0.66, book: 'DraftKings'},\n"
            "  {player: 'Stephon Castle', market: 'reb', side: 'under', line: 6.5, odds: -170, model_prob: 0.72},\n"
            "  {player: 'Stephon Castle', market: 'ast', side: 'over', line: 1.5, odds: -180, model_prob: 0.75},\n"
            "  {player: 'Derrick White', market: 'reb', side: 'over', line: 2.5, odds: -150, model_prob: 0.70}]},\n"
            "  most_likely: [{player: 'Derrick White', market: 'reb', side: 'over', line: 3.5, odds: -140, model_prob: 0.6}]}};\n"
            + consts + _fn("saferLineOf") + _fn("saferHTML")
            + "\nconst a = saferLineOf({player: 'Stephon Castle', market: 'reb', side: 'OVER', line: 5.5});"
              "\nconst b = saferLineOf({player: 'Stephon Castle', market: 'reb', side: 'UNDER', line: 5.5});"
              "\nconst c = saferLineOf({player: 'Stephon Castle', market: 'reb', side: 'OVER', line: 3.5});"
              "\nconst w = saferLineOf({player: 'Derrick White', market: 'reb', side: 'OVER', line: 4.5});"
              "\nconsole.log(JSON.stringify([a, b, c, w, saferHTML(a), saferHTML(null), saferLineOf({side: 'OVER'})]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    a, b, c, w, words, none, bare = json.loads(out.stdout)
    # 3.5 at 74% is nearest 75%; 2.5 is too heavy (-320); 4.5 (66%) is further from 75%; the under and assists are not his
    assert a == {"side": "OVER", "line": 3.5, "odds": -190, "p": 0.74, "book": "FanDuel"}, a
    assert b == {"side": "UNDER", "line": 6.5, "odds": -170, "p": 0.72}, "an under's safer number is above it"
    assert c is None, "no over below 3.5 at -200 or shorter"
    assert w == {"side": "OVER", "line": 2.5, "odds": -150, "p": 0.7}, "the other board's 60% is under the floor"
    assert words == '<span class="hd-safer">Safer: Over 3.5 -190 FanDuel · we have it at 74%</span>', words
    assert none == "" and bare is None


def test_the_first_paint_stays_inside_its_budget():
    sys.path.insert(0, str(ROOT / "tests"))
    import importlib
    mod = importlib.import_module("test_the_first_paint_has_a_budget")
    for name in dir(mod):
        if name.startswith("test_"):
            getattr(mod, name)()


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
