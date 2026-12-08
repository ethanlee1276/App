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
    assert '<b>${m.won} of ${m.graded}</b> ${Number(m.graded) === 1 ? "leg" : "legs"} hit' in REC
    assert "</b> legs hit ·" not in REC


def test_each_parlay_familys_total_is_said_once_as_the_top_record_counts_it():
    # The live NFL numbers of 8 December: the tile said game parlays +30.0u and SGPX +36.0u; the SGPX sections
    # began with "SGPX parlays +11.65u".
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    i = REC.index("const GP_KINDS = [")
    kinds = REC[i:REC.index("\n", i) + 1]
    j = REC.index("const GP_FAMILIES = [")
    fam = REC[j:REC.index("\n// The parlays half", j)]
    rows = (("three", 97, 24, 2.11), ("two", 112, 44, 2.95), ("scorers", 119, 26, 24.93),
            ("sgpx_props", 14, 7, 11.65), ("sgpx_td", 15, 5, 15.95), ("sgpx_day_props", 9, 3, 1.68),
            ("sgpx_day_td", 9, 1, -1.34), ("sgpx2_props", 13, 8, 6.14), ("sgpx2_td", 9, 2, -1.73),
            ("sgpx_day2_props", 6, 4, 3.29), ("sgpx_day2_td", 6, 2, 0.34))
    mine = {k: {"graded": n, "wins": w, "net_units": u} for k, n, w, u in rows}
    prog = (_line(APP, "const MINUS") + _line(APP, "const RE_SIGN") + _line(APP, "const trueMinus")
            + _line(APP, "const toneOf") + "const escapeHtml = (s) => String(s);\n"
            + kinds + fam + f"\nconst mine = {json.dumps(mine)};\n"
            + "process.stdout.write(JSON.stringify(GP_FAMILIES.map(([w, ks]) => {"
            + " const t = gpFamilyTotal(mine, ks); return [w, t.w, t.n, gpUnits1(t.u)]; })));")
    r = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    games, sgpx = json.loads(r.stdout)
    # Since the kinds became one list (8 December 2026), the family's total heads its rows (gpKindsHTML).
    assert games == ["Game parlays", 94, 328, "+30.0u"], games
    assert sgpx == ["SGPX parlays", 32, 81, "+36.0u"], sgpx
    src = REC[REC.index("function gpParlaysHTML("):]
    assert "gpFamilyTotal(mine, ks)" in src[:1500], "said at the head of the family's rows"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
