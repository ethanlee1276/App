"""The Record says how the Pick of the Day is picked, as it is picked now (30 December 2026).

Its section read "one pick per sport per day, priced near even money", and that a day when nothing cleared the bar "shows
the best available on the board", two weeks after the pick became the likeliest row on each league's own board at -200 to
+120 (engine/likelypotd, the owner's switch of 16 December): the NBA's seven newest under those words were -164 to -195.
The sentence is held to the rule itself here, so a rule that moves again fails until its words move with it.

CONTROL: on the page before it every test fails."""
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

from engine import likelypotd, shadowbook                      # noqa: E402

REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def _said(scope):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    at = REC.index("function recPotdSection(")
    js = ("const icon = () => '', recLg = (s) => s.toUpperCase(), escapeHtml = String, MINUS = '\\u2212', POTD_MIN_N = 40,"
          " plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;\n" + REC[at:REC.index("\n}\n", at) + 3]
          + f"console.log(JSON.stringify(recPotdSection({{settled: 124, wins: 65, losses: 59, net_units: -10.57, "
            f"win_rate: 0.524}}, {json.dumps(scope)}, [], {{slates: 28, picked: 19}})));")
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", json.loads(out.stdout)))


def test_the_words_are_the_rule_the_pick_follows():
    assert all(likelypotd.on(lg) for lg in likelypotd.LEAGUES), "the rule moved: the Record's words must say the new one"
    band = f"at −{abs(shadowbook.POTD_MIN_ODDS)} to +{shadowbook.POTD_MAX_ODDS}"
    for scope in ("", "nba", "nfl"):
        got = _said(scope)
        if got is None:
            return
        assert "the pick we think is likeliest to hit, " + band in got, got
        assert "Since December 16, 2026" in got and "; until then it was one priced near even money." in got, got
        assert "per day, priced near even money" not in got, got


def test_a_day_without_a_pick_is_said_as_it_is():
    got = _said("")
    if got is not None:
        assert "best available" not in got, "the rule names no lean on a day with nothing in its band: " + got
        assert "A day when nothing qualifies records nothing." in got, got


def test_the_fight_card_keeps_its_own_rule():
    got = _said("ufc")
    if got is None:
        return
    assert "ufc" not in likelypotd.LEAGUES
    assert "likeliest" not in got and "The UFC’s is the price furthest off a sharp book’s." in got, got
    assert "The UFC’s" in _said("") and "The UFC’s" not in _said("nba")


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
