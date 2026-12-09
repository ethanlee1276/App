"""The keyboard always shows where it is, can always see what it lands on, and is never trapped.

9 December 2026, the audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md, "Automated bug checks"): "invisible focus
states and keyboard traps" was left unmeasured by the first sweeps (docs/VISUAL_AUDIT_2026-12.md, Open). On a desktop
`rendercheck.py --sweep` now walks every page with the Tab key (`_keys`, up to SWEEP_KEYS presses):
  * each control the keyboard reaches must look different from its unfocused self (a ring, a shadow, a fill, an
    underline; its ::before and ::after and its parent count), read once its transitions finish;
  * what the keyboard lands on must be on the screen and visible (a link parked off the page is a lost reader);
  * Tab must move on: stuck on one control, or circling a few while the page holds more and no dialog is open, is a
    trap (WCAG 2.1.2). A dialog keeps the keys inside on purpose, and a frame's controls read as the frame.
`keys_verdict` judges the walk; the browser half plants each class beside its negative control.

Run directly: `python3 tests/test_the_keyboard_always_shows_where_it_is.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import rendercheck as RC  # noqa: E402


def _step(i, ring=True, seen=True, **kw):
    return dict({"at": f"button#b{i}", "id": i, "ring": ring, "seen": seen, "modal": False, "frame": False}, **kw)


def test_a_lap_through_the_page_is_no_trap():
    steps = [_step(0), _step(1), _step(2), {"at": ""}, _step(0), _step(1)]
    assert RC.keys_verdict(steps, 3) == {"focus": [], "unseen_focus": [], "trap": ""}
    # Chromium may wrap from the last control to the first without the page between: a whole lap is still no trap.
    assert RC.keys_verdict([_step(0), _step(1), _step(2), _step(0)], 3)["trap"] == ""


def test_a_stuck_key_and_a_short_circle_are_traps():
    stuck = RC.keys_verdict([_step(0), _step(1), _step(1), _step(1)], 5)
    assert stuck["trap"] == "Tab stays on button#b1", stuck
    circle = RC.keys_verdict([_step(0), _step(1), _step(2), _step(1), _step(2)], 6)
    assert circle["trap"].startswith("Tab circles 2 control(s) from button#b1"), circle
    assert "the other 4" in circle["trap"]
    # Inside an open dialog the circle is the dialog's own, and a frame's controls all read as the frame.
    assert RC.keys_verdict([_step(0), _step(1, modal=True), _step(2, modal=True), _step(1, modal=True)], 6)["trap"] == ""
    assert RC.keys_verdict([_step(0), _step(9, frame=True), _step(9, frame=True), _step(9, frame=True)], 6)["trap"] == ""


def test_an_unringed_control_and_a_lost_focus_are_named_once():
    steps = [_step(0), _step(1, ring=False), _step(2, seen=False), _step(1, ring=False), _step(3, ring=None)]
    got = RC.keys_verdict(steps, 9)
    assert got["focus"] == ["button#b1"] and got["unseen_focus"] == ["button#b2"], got
    sev = {k: s for k, s, _w in RC.SWEEP_FINDINGS}
    assert sev["trap"] == "high" and sev["focus"] == "medium" and sev["unseen_focus"] == "medium"


def test_the_walk_runs_on_every_desktop_page():
    src = (ROOT / "rendercheck.py").read_text(encoding="utf-8")
    i = src.index("def _sweep_page(")
    body = src[i:src.index("\ndef ", i + 10)]
    assert 'if not touch and engine == "chromium":' in body and "row.update(_keys(page))" in body, \
        "the keys walk a desktop page, in Chromium: WebKit skips links on Tab by default, so the nightly strict job " \
        "would read every page as a trap"
    assert body.index("SWEEP_FOOT") < body.index("_keys(page)"), "after every other measure, so Tab moves nothing they read"
    assert "a.finish()" in RC.SWEEP_KEYS_STEP, "a ring that fades in is read at its end"


PLANTED = """<!doctype html><html><head><style>
  body { background: #fff; color: #111; font: 16px sans-serif; margin: 0; padding: 20px; }
  button, a, input { display: inline-block; margin: 6px; }
  .ringed:focus-visible { outline: 2px solid #b8860b; outline-offset: 2px; }
  .filled { transition: background-color .2s; }
  .filled:focus-visible { outline: none; background: #f3e2b0; }
  .bare:focus, .bare:focus-visible { outline: none; }
  .lost { position: absolute; left: -9999px; top: 0; }
</style></head><body>
  <button id="ringed" class="ringed">Ringed</button>
  <button id="filled" class="filled">Filled</button>
  <button id="bare" class="bare">Bare</button>
  <a id="lost" class="lost" href="#nowhere">Lost</a>
  <input id="trapA" class="ringed" value="a">
  <input id="trapB" class="ringed" value="b">
  <button id="after" class="ringed">After the trap</button>
  <input id="opened" class="ringed" value="focused as the page opens">
  <script>
    document.getElementById('opened').focus();
    document.getElementById('trapB').addEventListener('keydown', (e) => {
      if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); document.getElementById('trapA').focus(); }
    });
  </script>
</body></html>"""


def test_in_a_browser_the_walk_finds_each_plant_and_passes_its_control():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_content(PLANTED, wait_until="load")
            got = RC._keys(page)
            page.set_content(PLANTED.replace("document.getElementById('trapB')", "document.getElementById('none')"),
                             wait_until="load")
            free = RC._keys(page)
        finally:
            browser.close()
    focus = " ".join(got["focus"])
    assert "button#bare" in focus, got
    assert "#ringed" not in focus and "#filled" not in focus, ("a ring or a fill is a sign of focus", got)
    assert "#opened" not in focus, ("a field the page focused as it opened keeps its ring as a sign of focus", got)
    assert any("a#lost" in u for u in got["unseen_focus"]), got
    assert got["trap"].startswith("Tab circles 2 control(s) from"), got
    assert free["trap"] == "", ("without its handler the same page lets the keys go", free)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
