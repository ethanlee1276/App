"""The change log opens with what the models learned this week (the December audit's idea 11).

9 December 2026 (docs/QELLYS_FULL_AUDIT_PROMPT.md section 9: "What the model learned this week. An auto-written note,
in plain words, of the model changes the record drove."; docs/IDEAS.md scored it 1.5). What is held here
(web/js/more.js weekNoteHTML):
  * the week is the seven days to the log's newest entry; older entries are not counted;
  * it says how often the numbers moved and in which league, what was fixed, refused and shipped, and lists each model
    change by its title (eight at most, the rest counted);
  * it is written from the entries alone, and an empty or undated log draws nothing;
  * it says "This week" only while it is (30 December 2026: the newest entry was sixteen days old, and the page still
    called it this week). Control: on the page before it the late reading still says "This week".

Run directly: `python3 tests/test_the_change_log_says_what_the_models_learned_this_week.py`
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    i = MORE.index(f"function {name}(")
    j = MORE.index("\n}\n", i) + 3
    return MORE[i:j]


def test_it_sits_above_the_log():
    assert "const note = weekNoteHTML(entries);" in MORE
    assert 'host.innerHTML = note + rows.slice(0, shown).join("")' in MORE
    assert ".cl-week" in (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")


def test_the_week_counts_and_names_the_model_changes():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    leagues = re.search(r"const WEEK_LEAGUES = \[.*?\]\];", MORE, re.S).group(0)
    entries = [
        {"date": "2026-12-08", "kind": "model", "title": "NFL Sim Games: third down is the hard down"},
        {"date": "2026-12-08", "kind": "model", "title": "NFL Sim Games: more first-down runs near the goal"},
        {"date": "2026-12-06", "kind": "model", "title": "Hockey sims: ice time learned"},
        {"date": "2026-12-05", "kind": "fix", "title": "The record's base row"},
        {"date": "2026-12-03", "kind": "refuse", "title": "A shooter's night"},
        {"date": "2026-12-02", "kind": "model", "title": "NBA rebounds: a thing"},
        {"date": "2026-12-01", "kind": "model", "title": "MLB: last week's, not counted"},
    ]
    code = ("const escapeHtml = (s) => String(s); const formatGameDate = (d) => d;"
            " let today = '2026-12-10'; Date.now = () => Date.parse(today + 'T12:00:00Z');\n" + leagues + "\n"
            + _fn("weekNoteHTML")
            + f"\nconst e = {json.dumps(entries)};"
              "\nconst many = Array.from({length: 10}, (_, i) => ({date: '2026-12-08', kind: 'model', title: 'NBA change ' + i}));"
              "\nconsole.log(JSON.stringify([weekNoteHTML(e), weekNoteHTML([]), weekNoteHTML([{title: 'x'}]), weekNoteHTML(many),"
              "\n  (today = '2026-12-15', weekNoteHTML(e)), (today = '2026-12-16', weekNoteHTML(e))]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    week, empty, undated, lots, seventh, eighth = json.loads(out.stdout)
    assert "This week in the models" in seventh and "This week" not in eighth, (seventh[:90], eighth[:90])
    assert eighth.startswith('<div class="cl-week"><b>The last week logged, 2026-12-02 to 2026-12-08:</b>'), eighth
    assert week.startswith('<div class="cl-week"><b>This week in the models, 2026-12-02 to 2026-12-08:</b>'), week
    assert "the numbers moved 4 times (NFL 2, NHL 1, NBA 1); 1 fixed; 1 measured and refused." in week, week
    assert "<li>NFL Sim Games: third down is the hard down</li>" in week and "MLB" not in week, week
    assert empty == "" and undated == ""
    assert lots.count("<li>") == 9 and "<li>and 2 more below</li>" in lots, lots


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
