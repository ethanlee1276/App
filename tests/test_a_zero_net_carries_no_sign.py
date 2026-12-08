"""A net that rounds to nothing carries no sign (8 December 2026). The Record's game-report lines read "Game bets
21 of 37 hit · 57% · +0.00u": a plus on nothing reads as a win. tlUnits (web/js/record.js) now says "0.00u" for any
net that rounds to zero, a plus only above it and a true minus below it. The same page's parlay legs by market
read "Anytime TD 1 of 1 legs hit": one leg is a leg."""

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def _line(src, start):
    i = src.index(start)
    return src[i:src.index("\n", i) + 1]


def test_a_zero_net_carries_no_sign():
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    i = REC.index("const tlUnits = (x) => {")
    fn = REC[i:REC.index("\n};\n", i) + 4]
    prog = (_line(APP, "const MINUS") + _line(APP, "const RE_SIGN") + _line(APP, "const trueMinus") + fn
            + "process.stdout.write(JSON.stringify([0, 0.004, -0.004, -0, 0.37, -1.2, null].map(tlUnits)));")
    r = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got[:4] == ["0.00u"] * 4, got
    assert got[4] == "+0.37u" and got[5] == "−1.20u" and got[6] == "0.00u", got
    assert not re.search(r"[+−-]0\.00u", " ".join(got))


def test_one_leg_is_a_leg():
    assert '<b>${m.won} of ${m.graded}</b> ${pluralWord(m.graded, "leg")} hit' in REC
    assert "</b> legs hit ·" not in REC


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
