"""The small controls answer a finger 41 to 45 px tall (28 December 2026).

At 390 px Most Likely's filters answered 25 px, its tiers and views 29, a report's door on Report Picks 17, the Pick of
the Day's door to its board 19, and "Why these legs" on Simple 18. The look is unchanged: the reach is an unseen edge.
Most Likely's rows scroll sideways, and a row that scrolls cuts what reaches past it, so each carries the reach as
padding. Standard library only."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _css(name):
    return re.sub(r"/\*.*?\*/", "", (ROOT / "web/css" / name).read_text(encoding="utf-8"), flags=re.S)


def _touch(css):
    """The text of every plain (pointer: coarse) block."""
    out = []
    for m in re.finditer(r"@media \(pointer: coarse\) \{", css):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    return "\n".join(out)


CSS = _touch(_css("styles.css"))


def _reach(cls):
    """How far past its box the control answers, up and down."""
    total = 0
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS):
        if "::after" in sel and re.search(re.escape(cls) + r"(?![\w-])", sel) and "inset:" in body:
            v = [abs(int(x)) for x in re.findall(r"-?\d+(?=px|\b)", re.search(r"inset: ([^;]+);", body).group(1))]
            total = max(total, v[0] + (v[2] if len(v) > 2 else v[0]))
    return total


def test_each_small_control_reaches_a_finger():
    for cls, tall in ((".ob-filter", 26), (".ob-tier-chip", 30), (".ob-view-btn", 29), (".rpk-slate-go", 17), (".pd-door", 18)):
        assert tall + _reach(cls) >= 42, (cls, tall, _reach(cls))
        hold = re.search(r":is\(([^)]*(?:\([^)]*\)[^)]*)*)\)\s*\{\s*position: relative;", CSS)
        assert hold and cls in hold.group(1), (cls, "its reach is measured from itself")


def test_a_row_that_scrolls_does_not_cut_the_reach():
    css = _css("styles.css")
    at = css.index("@media (pointer: coarse) and (max-width: 760px), (pointer: coarse) and (max-height: 500px) {")
    block = css[at:css.index("\n}\n", at)]
    assert "html .one-board .ob-bar, html .one-board .ob-bar > *, html .one-board .ob-filters { padding-block: 7px; margin-block: -7px; }" in block
    m = re.search(r"html \.one-board \.ob-filters \{ padding-bottom: (\d+)px; margin-bottom: -9px; \}", block)
    assert m and int(m.group(1)) >= 11, "the lower row reaches further down, where nothing is tapped"


def test_why_these_legs_reaches_one_too():
    touch = _touch(_css("simple.css"))
    assert ".sf-why > summary { position: relative; }" in touch
    assert 'content: ""; position: absolute; inset: -13px 0;' in touch


def test_the_live_tabs_two_rows_stand_apart():
    assert ".pf-view + .lb-chips { margin-top: 8px; }" in _css("styles.css")


if __name__ == "__main__":
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(tests)} tests, {fails} failed" if fails else f"{len(tests)} tests passed.")
    sys.exit(1 if fails else 0)
