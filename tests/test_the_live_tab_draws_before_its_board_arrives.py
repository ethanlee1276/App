"""The Live tab draws its picks before the league's board has arrived, without a crash (10 December 2026).

The bug scan's one crash on a reader's screen in its first box run: "null is not an object (evaluating
'state.data.long_shots')" at reportLiveDraw, Safari on an iPhone, the Live tab, 9 December 02:05 UTC. The report's
live read (reportLiveDraw) draws the tab's picks panel (renderLivePicks) the moment it lands, and on a cold open it
can land before the league's board: `state.data` is still null, and the panel read the board's long shots off it
unguarded (and, for a live game bet, its games). Both reads now take an absent board as an empty one, as the tab's
other reads already did (tonightSignals, the panel's own live_picks read).

    python3 tests/test_the_live_tab_draws_before_its_board_arrives.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    i = APP.index(f"function {name}(")
    j = APP.index("\nfunction ", i + 10)
    return APP[i:j]


def test_the_panel_reads_no_board_field_unguarded():
    body = _fn("renderLivePicks")
    # The code alone: block comments and line comments out (a comment may name the board's fields).
    code = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    code = "\n".join(l.split("//", 1)[0] if not l.strip().startswith("//") else "" for l in code.splitlines())
    bare = re.findall(r"state\.data\.[A-Za-z_]+", code)
    assert not bare, f"renderLivePicks reads the board unguarded: {bare}"
    assert "((state.data || {}).long_shots || []).forEach(" in body
    assert "((state.data || {}).games || []).find((x) =>" in body


def test_the_report_read_still_draws_the_panel_at_once():
    draw = _fn("reportLiveDraw")
    assert 'if (first || typeof whenStill !== "function") renderLivePicks();' in draw
    # The tab's signals were already safe on an absent board: the panel leans on them.
    assert "const d = state.data || {};" in _fn("tonightSignals")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
