"""A finished game reads final on the Sim Games list even when the live feed never said so (4 December 2026).

Ethan's screenshot: Chiefs at Rams still read "under way" the morning after. The list read "final" only off the live
feed's state, and with ESPN refusing the box the NFL's never arrived. A game past its league's longest real length
(web/js/simgame.js GAME_HOURS) now reads final.

    python3 tests/test_a_finished_sim_game_reads_final.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")


def test_a_game_past_its_length_reads_final():
    assert 'started ? ` · <em>${overOf(g, league) ? "final" : "under way"}</em>` : ""}' in JS
    node = shutil.which("node")
    if not node:
        return
    i = JS.index("  const GAME_HOURS = {")
    j = JS.index("3600e3);", i) + len("3600e3);")
    code = "const startOf = (g) => g.t;\n" + JS[i:j] + """
      const now = Date.now(), h = 3600e3;
      console.log(JSON.stringify([overOf({ t: now - 9 * h }, "nfl"), overOf({ t: now - 2 * h }, "nfl"),
        overOf({ t: now - 2 * h, live: { state: "post" } }, "nba"), overOf({ t: now - 4 * h }, "nba"),
        overOf({ t: NaN }, "nfl")]));"""
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [True, False, True, True, False], out.stdout


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
