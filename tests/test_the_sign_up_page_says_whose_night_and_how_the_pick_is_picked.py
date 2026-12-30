"""Two lines a visitor reads before they have an account (30 December 2026).

"Last night 8-9 -0.6u" on the sign-up page is the Edge picks alone; that same night the Record counts 491 graded picks
from the reports and 172 on Most Likely. And the list of what is free called the Pick of the Day "priced against a sharp
book", which it has not been since 16 December: it is the likeliest pick on each league's board (engine/likelypotd).

CONTROL: on the page before it both tests fail."""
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

from engine import likelypotd                                    # noqa: E402

ACC = (ROOT / "web" / "js" / "account.js").read_text(encoding="utf-8")


def test_last_night_says_it_is_the_edge_picks():
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    at = ACC.index("function flTonightHTML(")
    js = ("const escapeHtml = String, SPORT_META = {}, icon = () => '', iconMark = () => '',"
          " plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's');\n" + ACC[at:ACC.index("\n}\n", at) + 3]
          + "console.log(JSON.stringify([flTonightHTML({tonight: [], last_night: {w: 8, l: 9, p: 0, units: -0.62}}),"
            " flTonightHTML({tonight: []})]));")
    run = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-600:]
    night, none = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)) for h in json.loads(run.stdout)]
    assert "Last night’s Edge picks 8–9 −0.6u" in night, night
    assert "Last night" not in none, none


def test_the_free_list_says_how_the_pick_of_the_day_is_picked():
    line = re.search(r'\["star", "Pick of the Day", "([^"]+)", 1\]', ACC).group(1)
    assert all(likelypotd.on(lg) for lg in likelypotd.LEAGUES), "say the other rule if this is ever turned off"
    assert "likeliest to hit" in line and "sharp" not in line, line


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
