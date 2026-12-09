"""The keyboard walk reads a date field and a colour swatch as a reader meets them (9 December 2026).

The first walk at a desktop zoomed to 200% (rendercheck.py --sweep, desk-zoom-1280 and -1440) reached deeper into
the pages than the walks at full width, where the sidebar's links spend the keys, and read two native controls wrong:
  * MY BETS' DATE FIELD as a trap with no sign of focus. Chromium's date field takes a Tab for its month, its day and
    its year, each ringed, and then one for its calendar button, whose ring the browser draws inside the field where
    no style of the page can be read. A field with parts (date, time, datetime-local, month, week) may now hold the
    keys for up to KEYS_PARTS Tabs without being a trap, and a part inside it is not judged for its ring; a field that
    holds them longer is still a trap.
  * THE ACCOUNT'S COLOUR SWATCHES as focus on something no one can see. Each is a radio faded to nothing inside a
    round label that is its face, and the label rings when the radio has the keyboard (social.css .fd-swatch). A
    control drawn by its label is now seen where its label is.
Each is shown on a planted page beside its control: a swatch whose label shows nothing is still a control with no
sign of focus, and a radio hidden with its label is still focus no one can see.

Run directly: `python3 tests/test_the_keyboard_walk_reads_a_date_field_and_a_swatch.py` (QB_BROWSER_TESTS=1 for the
browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import rendercheck as RC  # noqa: E402


def _step(i, **kw):
    return dict({"at": f"input#f{i}", "id": i, "ring": True, "seen": True}, **kw)


def test_a_field_with_parts_holds_the_keys_for_its_parts_and_no_longer():
    date = [_step(0)] + [_step(1, parts=True)] * 4 + [_step(2)]
    assert RC.keys_verdict(date, 5)["trap"] == "", "month, day, year and the picker: four Tabs, no trap"
    held = [_step(0)] + [_step(1, parts=True)] * (RC.KEYS_PARTS + 1)
    assert RC.keys_verdict(held, 5)["trap"] == "Tab stays on input#f1", "past its parts it is a trap again"
    assert RC.keys_verdict([_step(0), _step(1), _step(1)], 5)["trap"] == "Tab stays on input#f1", "a plain control"
    # The picker's own ring is drawn inside the field: not judged (the walk reports it as None, not False).
    assert RC.keys_verdict([_step(0), _step(1, parts=True, ring=None)], 5)["focus"] == []
    assert "date|time|datetime-local|month|week" in RC.SWEEP_KEYS_STEP
    assert "parts && !el.matches(':focus')" in RC.SWEEP_KEYS_STEP
    assert "el.labels && el.labels[0]" in RC.SWEEP_KEYS_STEP


PLANTED = """<!doctype html><html><head><style>
  body { background: #fff; color: #111; font: 16px sans-serif; margin: 0; padding: 20px; }
  button, input { margin: 6px; }
  button:focus-visible, input:focus-visible { outline: 2px solid #b8860b; outline-offset: 2px; }
  input[type=date]:focus { border-color: #b8860b; }
  .sw { display: inline-block; width: 32px; height: 32px; border-radius: 50%; background: #3a6; margin: 6px; position: relative; }
  .sw input { position: absolute; opacity: 0; pointer-events: none; margin: 0; }
  .sw:has(input:focus-visible) { outline: 2px solid #b8860b; outline-offset: 4px; }
  .mute { display: inline-block; width: 32px; height: 32px; border-radius: 50%; background: #36a; margin: 6px; position: relative; }
  .mute input { position: absolute; opacity: 0; pointer-events: none; margin: 0; }
  .gone { position: absolute; left: -9999px; }
</style></head><body>
  <button id="before">Before</button>
  <label>Date <input id="when" type="date" value="2026-12-09"></label>
  <label class="sw"><input id="swatch" type="radio" name="tint" value="green"></label>
  <label class="mute"><input id="mute" type="radio" name="shade" value="blue"></label>
  <label class="gone"><input id="gone" type="radio" name="far" value="x">Far away</label>
  <button id="after">After</button>
</body></html>"""


def test_in_a_browser_the_date_field_and_the_swatch_pass_and_their_controls_do_not():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists("/opt/pw-browsers/chromium"):
            kw["executable_path"] = "/opt/pw-browsers/chromium"
        browser = pw.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": 720, "height": 450}, device_scale_factor=2)
            page.set_content(PLANTED, wait_until="load")
            got = RC._keys(page, presses=14)
        finally:
            browser.close()
    assert got["trap"] == "", got
    focus, unseen = " ".join(got["focus"]), " ".join(got["unseen_focus"])
    assert "#when" not in focus and "#when" not in unseen, ("the date field and its parts", got)
    assert "#swatch" not in unseen and "#swatch" not in focus, ("a swatch is seen and ringed where its label is", got)
    assert "#mute" in focus, ("a swatch whose label shows nothing is still a control with no sign of focus", got)
    assert "#gone" in unseen, ("a radio parked off the page with its label is still focus no one can see", got)


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
