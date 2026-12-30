"""The book's hold is one number in every calculator (30 December 2026).

The same two prices, -115 and -105, were "Book's hold 4.50%" on the Tools page and "hold 4.71%" on the Why us page, and
Ask Qellys and the line scanner worked it out the second way. Both sums exist: what the chances add up to over 100
(4.71), and what the book keeps of the money bet (1 less 1 over that sum, 4.50). The Tools page's line under it says
"What the book keeps", and the scanner's says what $1,000 bet through costs: that is the second, so it is the one.

CONTROL: on the code before it all three tests fail (4.71 against 4.50)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import askbot, marketscan                            # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
EXTRAS = (ROOT / "web" / "js" / "extras.js").read_text(encoding="utf-8")
PAIRS = [(-115, -105), (-110, -110), (-102, -102), (-250, 200)]


def _hold(a, b):
    p = [100 / (o + 100) if o > 0 else -o / (-o + 100) for o in (a, b)]
    return 1 - 1 / sum(p)


def _fn(src, name, indent=""):
    at = src.index(f"{indent}function {name}(")
    return src[at:src.index(f"\n{indent}}}\n", at) + len(indent) + 3]


def test_the_two_calculators_agree():
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    line = [l for l in APP.split("\n") if l.startswith(("const amToProb", "const probToAm"))]
    assert len(line) == 2
    js = ("const american = String; const box = {}; const document = {getElementById: (id) => box[id]};\n"
          + "\n".join(line) + "\n" + "".join(_fn(APP, n) for n in ("devigMult", "devigPower", "devigShin", "whyCalcDevig"))
          + "const implied = amToProb;\n" + _fn(EXTRAS, "noVig", "  ")
          + f"const out = []; for (const [a, b] of {json.dumps(PAIRS)}) {{ box['dv-a'] = {{value: a}}; box['dv-b'] = {{value: b}};"
            " box['dv-out'] = {}; whyCalcDevig(); out.push([box['dv-out'].innerHTML, noVig([a, b]).hold]); }"
            " console.log(JSON.stringify(out));")
    run = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-600:]
    for pair, (html, tools) in zip(PAIRS, json.loads(run.stdout)):
        why = float(re.search(r"hold <strong[^>]*>(-?[\d.]+)%", html).group(1))
        assert why == round(tools * 100, 2) == round(_hold(*pair) * 100, 2), (pair, why, tools)


def test_ask_and_the_scanner_work_it_out_the_same_way():
    for a, b in PAIRS[:3]:
        two = askbot.odds_calc([a, b])["as_two_sides_of_one_market"]
        assert two["hold"] == round(_hold(a, b), 4), (a, b, two)
    T = __import__("test_marketscan")
    low = marketscan.scan_recommendations([T._rec("Cheap Guy", [("DraftKings", 5.5, -102, -110), ("FanDuel", 5.5, -110, -102)],
                                                  market="strikeouts", label="Strikeouts")])["low_holds"][0]
    assert low["hold_pct"] == round(_hold(-102, -102), 4) == 0.0098, low
    assert low["cost_per_1k"] == round(_hold(-102, -102) * 1000, 2), low


def test_the_why_page_says_what_a_standard_line_keeps():
    said = re.search(r"it keeps ([\d.]+)% of the money, its hold", APP)
    assert said and float(said.group(1)) == round(_hold(-110, -110) * 100, 1), said


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
