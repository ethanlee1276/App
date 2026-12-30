"""A live card says its plays are behind its score only when they are.

On a night with more live games than the live pull reads plays for in one pass (eight), the others keep the plays they
had, and every one of those cards carried two lines: "Catching up, this strip is a pass or two behind while the feed works
through the other live games". Recorded on 29 December 2026 on college basketball's file: of 191 such cards 126 were level
with their score, and the note came or went on 105 of 249 reads of a card, moving the page two lines each time.

    python3 tests/test_a_live_strip_says_it_is_behind_only_when_it_is.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from _app import decl  # noqa: E402


def _card(card, play, state="carried", kind="hoops"):
    return {"plays_state": state, "live": {"state": "live", "away_score": card[0], "home_score": card[1]},
            "plays": [{"kind": kind, "event": "TV Timeout", "period": 1, "clock": "12:59", "away_score": None, "home_score": None},
                      {"kind": kind, "event": "Jump Shot", "period": 1, "clock": "13:19", "away_score": play[0], "home_score": play[1]}]}


#: (the card, whether it says so): two as recorded (level at 14-33; a basket behind at 9-24 with 9-22), then the rest.
CARDS = [(_card((14, 33), (14, 33)), False), (_card((9, 24), (9, 22)), False), (_card((10, 13), (10, 10)), False),
         (_card((17, 10), (12, 8)), True), (_card((17, 10), (12, 8), state="ok"), False),
         (_card((2, 1), (1, 1), kind="hockey"), True), (_card((1, 1), (1, 1), kind="hockey"), False)]


def test_it_is_said_only_past_a_basket_or_a_goal():
    node = shutil.which("node")
    if not node:
        print("      (skipped: no node)")
        return
    js = "\n".join(["const escapeHtml = (s) => String(s), chatPlayBadge = () => '';", decl("PLAYS_EMPTY"), decl("hockeyPeriod"),
                    decl("halfPeriod"), decl("playsHTML"),
                    f"console.log(JSON.stringify({json.dumps([c for c, _ in CARDS])}.map((g) => playsHTML(g))));"])
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-1500:]
    got = json.loads(out.stdout.strip())
    assert [("Catching up" in g) for g in got] == [says for _, says in CARDS], [g[:120] for g in got]
    assert "Catching up: these plays are a little behind the score." in got[3]
    assert all(g.count("lb-play") >= 2 for g in got), "the plays are drawn either way"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
