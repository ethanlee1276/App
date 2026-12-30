"""A shot ESPN has not named yet reads as a shot.

Recorded on 29 December 2026, Clippers at Pacers, 35 seconds in: the play's type was "No Shot (Default Shot)", the
label ESPN's scorer leaves until the kind is chosen, and the card said "Ivica Zubac misses a no shot (default shot)".

    python3 tests/test_a_shot_the_feed_has_not_named_is_a_shot.py
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HC = (ROOT / "web" / "js" / "hoopscast.js").read_text(encoding="utf-8")

CARD = {"home": "IND", "away": "LAC", "event_id": "401910213",
        "players": [{"player": "Ivica Zubac", "team": "IND", "side": "home"}]}
#: The row as recorded (live_nba.json, 00:11:45Z), and the same one made, for three, and with a name of its own.
MISS = {"kind": "hoops", "team": "IND", "player": "Ivica Zubac", "event": "No Shot (Default Shot)", "scoring": False,
        "shot": True, "points": 0, "points_attempted": 2, "period": 1, "clock": "11:25"}
PLAYS = [MISS, dict(MISS, scoring=True, points=2), dict(MISS, points_attempted=3), dict(MISS, event="Pullup Jump Shot")]


def _said():
    node = shutil.which("node")
    if not node:
        return None
    js = """globalThis.window = globalThis;
      globalThis.escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
      globalThis.teamNameIn = () => ""; globalThis.chatPlayBadge = () => "";\n""" + HC + f"""
      const say = window.QBHoops.cardSay({json.dumps(CARD)}, "nba");
      console.log(JSON.stringify({json.dumps(PLAYS)}.map((p) => say(p).html)));"""
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip())


def test_it_reads_as_a_shot():
    got = _said()
    if got is None:
        print("      (skipped: no node)")
        return
    assert got == ["<b>Ivica Zubac</b> misses a shot", "<b>Ivica Zubac</b> makes a shot",
                   "<b>Ivica Zubac</b> misses a 3-point shot", "<b>Ivica Zubac</b> misses a pull-up jump shot"], got


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
