"""A section's title is one size on every page (DESIGN_QUEUE, "One size for a section's title"; the owner's yes to the
December audit's taste items, 9 December 2026: "I say yes to everything if you think everything improves the site").

The audit's drift check (rendercheck.py `sweep_drift`) found the section titles drawn two ways at every shape: 11.5 px
at weight 800 on the home and the boards (the home deck's own head, `#home-deck .section-title`, which the one board
lives inside) and 13.5 px at 700 on Edge, a game, Live, Most Likely and tonight's picks. The 13.5 px head is the
house's: the head most pages wear, the one the type ramp's section rules set, and under a page's name (the display
face at 22 px) it reads as the second level. Measured on the sweep's member boards, 9 December: the board's heads
12 px at 800 on a 390 phone and 11.5 at 800 on a 1440 desktop before, 13.5 at 700 at both after, as Edge's. What is
held here:
  * the deck's head sets the house's size, weight and tracking (the deck keeps its own block, margin and colour);
  * in a browser (QB_BROWSER_TESTS=1), every section head in tracked caps on the board and on Edge is drawn alike.

Run directly: `python3 tests/test_a_sections_title_is_one_size_on_every_page.py` (QB_BROWSER_TESTS=1 for the browser)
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

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    m = re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", CSS)
    assert m, selector
    return m.group(1)


def test_the_decks_head_wears_the_houses_size():
    deck = _rule("#home-deck .section-title")
    assert "font-size: var(--fs-md)" in deck and "font-weight: 700" in deck and "letter-spacing: .06em" in deck, deck
    assert "font-weight: 800" not in deck and "var(--fs-xs)" not in deck
    assert "display: block" in deck and "margin: 0 0 10px" in deck, "the deck keeps its own block and margin"
    heads = [m.group(1) for m in re.finditer(r"(?m)^\.section-title \{([^}]*)\}", CSS)]
    assert any("font-size: var(--fs-md)" in h and "letter-spacing: .06em" in h for h in heads), "the house's head"
    assert any("font-weight: 700" in h and "uppercase" in h for h in heads)


def test_in_a_browser_the_board_and_edge_draw_their_heads_alike():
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
        RC.sweep(str(Path(d) / "out"), str(data), ["phone-390"], ["nba-board", "nba-edge"], ("dark",), ("member",),
                 jobs=2, shots=False)
        rows = json.loads((Path(d) / "out" / "sweep.json").read_text())
    ways: dict = {}
    for r in rows:
        for kind, drawn in ((r.get("drawn") or {}).get("heading") or {}).items():
            if ".section-title" not in kind or ".minor" in kind:
                continue
            for way in drawn:
                _fam, size, weight, transform, _track = way.split(" ")
                if transform == "uppercase":                # a page's name (display face, no caps) is the level above
                    ways.setdefault(r["route"], set()).add((size, weight))
    assert set(ways) == {"nba-board", "nba-edge"}, ways
    assert ways["nba-board"] == ways["nba-edge"] == {("13.5px", "700")}, ways


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
