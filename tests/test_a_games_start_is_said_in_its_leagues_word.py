"""A game's start in its league's word (8 December 2026). SGPX reached hockey and basketball, whose cards said
"Kickoff 7:00 PM" and "Across Tuesday's kickoff windows", and the next-slate note said "Lines firm up as kickoff
nears" on every board. app.js startWord says kickoff for football, puck drop for hockey, first pitch for baseball and
tip-off for basketball, and a window is a puck-drop window."""

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
BP = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
RP = (ROOT / "web" / "js" / "reportpicks.js").read_text(encoding="utf-8")


def test_each_league_says_its_own_start():
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    i = APP.index("const startWord = ")
    fn = APP[i:APP.index("\n", i) + 1]
    prog = fn + ("process.stdout.write(JSON.stringify(['nfl', 'cfb', 'nhl', 'mlb', 'nba', 'wnba', 'cbb']"
                 ".map(startWord)));")
    r = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["kickoff", "kickoff", "puck drop", "first pitch", "tip-off", "tip-off", "tip-off"]


def test_the_sgpx_cards_and_the_next_slate_note_read_it():
    assert "Lines firm up as ${startWord(state.sport)} nears." in APP and "as kickoff nears" not in APP
    assert "const sw = startWord(state.sport);" in BP and "kickoff windows" not in BP and "`Kickoff ${" not in BP
    assert "a ${startWord(state.sport).replace(\" \", \"-\")} window’s tickets post" in BP
    assert "${startWord(state.sport).replace(\" \", \"-\")} windows`" in RP and "kickoff windows`" not in RP
    assert "`${startWord(state.sport)} ${e.label}`" in RP


def test_the_best_parlays_lock_names_the_sgpx_it_holds():
    assert "Every parlay our game reports posted, and the SGPX \"\n      + \"tickets that join the best picks across games" in BP
    assert "How the reports’ parlays and the SGPX have done is free, on the Record page." in BP


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
