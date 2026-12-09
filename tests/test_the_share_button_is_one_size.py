"""The share button is one size wherever it sits (DESIGN_QUEUE, "One size for the share button"; the owner's yes to
the December audit's taste items, 9 December 2026: "I say yes to everything if you think everything improves the
site").

The audit's drift check (rendercheck.py `sweep_drift`) found "Copy link" drawn two ways: 11.5 px with a 4 px pad on a
player's page (12 px on a phone), where the page's own sheet shrank it (`.plr-share .btn`), and the site's button,
13.5 px with a 9 px pad, on a game's. One control reads as one: the player's page now draws the site's button.
Measured on the sweep's member boards, 9 December, at 390 and 1440: two ways before, one after. What is held here:
  * the player page's sheet sets no size of its own on the share button;
  * in a browser (QB_BROWSER_TESTS=1), "Copy link" is drawn alike on a player's page and on a game's.

Run directly: `python3 tests/test_the_share_button_is_one_size.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


def test_the_player_pages_sheet_leaves_the_button_its_size():
    css = (ROOT / "web" / "css" / "playerpage.css").read_text(encoding="utf-8")
    assert ".plr-share { margin-top: 8px; }" in css
    assert not re.search(r"\.plr-share[^{]*\.(btn|qb-share)[^{]*\{", css), "no size of its own on the share button"


def test_in_a_browser_copy_link_is_drawn_alike_on_a_player_and_a_game():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import _sweep_boards as SB
    import rendercheck as RC
    with tempfile.TemporaryDirectory() as d:
        data = Path(d) / "data"
        SB.write(data)
        RC.sweep(str(Path(d) / "out"), str(data), ["phone-390"], ["nba-player", "nba-game"], ("dark",), ("member",),
                 jobs=2, shots=False)
        rows = json.loads((Path(d) / "out" / "sweep.json").read_text())
    ways = {r["route"]: tuple(((r.get("drawn") or {}).get("control") or {}).get("button.btn.ghost.qb-share") or ())
            for r in rows}
    assert ways["nba-player"] and ways["nba-player"] == ways["nba-game"], ways
    assert " 13.5px " in ways["nba-game"][0], ways


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
