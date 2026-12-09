"""The sweep sets the pages side by side: one class drawn two ways, and a page whose margin is not its shape's.

9 December 2026, the audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md, "Automated bug checks"): "spacing, radius,
type and button styles drifting between pages" was the last class the first sweeps left unmeasured
(docs/VISUAL_AUDIT_2026-12.md, Open). Each page now records how its controls, headings and boxed surfaces are drawn
(at rest, by their classes: a control in its selected state is drawn apart on purpose and left out; font, size,
weight, case, spacing, radius and padding, never colour) and its side margins; `sweep_drift` lists every class drawn more than one way at one shape, and every
page whose margin sits off its shape's usual one by more than DRIFT_PX. It is a list for the eye: a deliberate
variant reads as drift until it has a class of its own.

Run directly: `python3 tests/test_the_sweep_sets_pages_side_by_side.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import rendercheck as RC  # noqa: E402


def _row(route, device="desk-1440", btn="Inter 14px 600 none normal 8px 8px 14px", gutter=(260, 32)):
    return {"route": route, "device": device, "theme": "dark", "auth": "member", "gutter": list(gutter),
            "drawn": {"control": {"button.btn": [btn]}, "heading": {"h2": ["Bodoni 28px 700 none normal"]},
                      "surface": {"div.card": ["radius 12px"]}}}


def test_one_class_drawn_two_ways_is_drift_and_one_way_is_not():
    rows = [_row("home"), _row("record-overview"), _row("account", btn="Inter 13px 600 none normal 6px 6px 12px")]
    got = RC.sweep_drift(rows)
    assert [(w, k) for w, k, _ways, _d in got] == [("control", "button.btn")], got
    ways = dict((w, rs) for w, rs in got[0][2])
    assert ways["Inter 13px 600 none normal 6px 6px 12px"] == ["account"]
    assert ways["Inter 14px 600 none normal 8px 8px 14px"] == ["home", "record-overview"]
    assert got[0][3] == ["desk-1440"]
    # the same at another shape is another device on the same line, not a second line
    got2 = RC.sweep_drift(rows + [dict(r, device="desk-1280") for r in rows])
    assert len(got2) == 1 and got2[0][3] == ["desk-1280", "desk-1440"], got2


def test_a_margin_off_its_shapes_usual_one_is_named():
    rows = [_row("home"), _row("record-overview"), _row("account", gutter=(262, 33)), _row("simple", gutter=(16, 16)),
            _row("home", device="phone-390", gutter=(16, 16)), _row("account", device="phone-390", gutter=(12, 12))]
    got = [d for d in RC.sweep_drift(rows) if d[0] == "margin"]
    assert len(got) == 1 and got[0][1] == "desk-1440 (member), usually 260/32 px" and got[0][2] == [("16/16 px", ["simple"])], got
    # signed out, most pages are the sign-up wall: its margins are compared with each other, never a member's page's
    walled = [dict(_row(r, gutter=(420, 420)), auth="visitor") for r in ("home", "nba-board", "record-overview")]
    assert [d for d in RC.sweep_drift(rows + walled) if d[0] == "margin"] == got, "the wall sets no member's usual margin"
    # two pages a shape, one each way: the usual one is the larger set, then the larger margin; a 4 px difference passes
    assert RC.DRIFT_PX == 4


def test_the_first_drift_found_is_fixed_the_records_range_buttons_take_the_sites_face():
    # The first full sweep's drift list (9 December): every control on the site draws in Inter but the Record's range
    # buttons, which drew in the browser's default face (Arial in the sweep, the system font on a phone): a button does
    # not inherit its font unless told to.
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    i = css.index(".ra-range { background:")
    assert "font-family: inherit;" in css[i:css.index("}", i)]


def test_the_sweep_writes_the_drift_beside_its_findings():
    src = (ROOT / "rendercheck.py").read_text(encoding="utf-8")
    body = src[src.index("def sweep(out_dir"):src.index("\nSHEET_DEVICES")]
    assert "drift = sweep_drift(rows)" in body and "## Drift between pages" in body and '"drift": drift' in body
    assert "out.drawn" in RC.SWEEP_JS and "out.gutter" in RC.SWEEP_JS
    assert "never colour" in __doc__ and "s.color" not in RC.SWEEP_JS.split("// DRIFT")[1].split("out.drawn")[0]


PAGE = """<!doctype html><html><head><style>
  body {{ margin: 0; background: #111; color: #eee; font: 16px sans-serif; }}
  main {{ padding: 0 {pad}px; }}
  .btn {{ font-size: {size}px; padding: 8px 14px; border-radius: 8px; }}
  .btn.active {{ color: gold; }}
  .card {{ background: #222; border-radius: 12px; padding: 10px; min-height: 60px; }}
</style></head><body><main class="view active">
  <h2>Tonight</h2><p>Three picks clear the bar.</p>
  <button class="btn">Bet it</button> <button class="btn active">Bet it</button>
  <div class="card">A card</div>
</main></body></html>"""


def test_in_a_browser_two_pages_drawn_apart_read_as_drift():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    rows = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            for route, size, pad in (("one", 14, 24), ("two", 14, 24), ("three", 13, 60)):
                page.set_content(PAGE.format(size=size, pad=pad), wait_until="load")
                rows.append(dict(page.evaluate(RC.SWEEP_JS, False), route=route, device="desk-1280"))
        finally:
            browser.close()
    assert rows[0]["drawn"]["control"]["button.btn"] == rows[1]["drawn"]["control"]["button.btn"]
    assert len(rows[0]["drawn"]["control"]["button.btn"]) == 1 and "button.active.btn" not in rows[0]["drawn"]["control"], \
        "the selected one is drawn apart on purpose: left out"
    assert rows[0]["drawn"]["surface"]["div.card"] == ["radius 12px"]
    got = RC.sweep_drift(rows)
    keys = {(w, k) for w, k, _ways, _d in got}
    assert ("control", "button.btn") in keys, got
    margin = [d for d in got if d[0] == "margin"]
    assert margin and margin[0][2][0][1] == ["three"], got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
