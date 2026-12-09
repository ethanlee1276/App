"""The sweep reads every page at 200%: zoomed whole on a desktop, and with only its text twice the size (9 December 2026).

The audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md, "Matrix"): "Also check the installed (standalone) PWA and
200% text zoom." The installed app was in the matrix; 200% was not. Two halves, both now in `rendercheck.py --sweep`:
  * PAGE ZOOM: a desktop browser at 200% lays the page out at half the width in CSS pixels and twice the density, with
    a mouse, not a finger (`desk-zoom-1280`, `-1440`, `-1920`: 640 x 400, 720 x 450 and 960 x 540 at density 2);
  * TEXT ZOOM (`--text 2`): Firefox's "Zoom text only" and Android's text scaling make the letters twice the size in
    boxes that keep their widths and heights; the sweep doubles every element's drawn font size once the page has
    settled, then measures it as it measures any page. A job at the page's own size carries no `text` key, as before.
The clipped-text check reads a box cut at its foot beside one cut at its side, since a fixed-height box is where
doubled letters go first; a line clamp folds on purpose and ends in its own ellipsis, so it is set aside.

Each is shown to fire on a planted page and to stay quiet on its controls: a box that grows with its text, and a
caveat folded by a line clamp.

Run directly: `python3 tests/test_the_sweep_reads_pages_at_200_percent.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import rendercheck as RC  # noqa: E402


def test_the_zoomed_desktops_are_the_briefs_desktops_at_200_percent():
    for name, (w, h) in (("desk-zoom-1280", (1280, 800)), ("desk-zoom-1440", (1440, 900)),
                         ("desk-zoom-1920", (1920, 1080))):
        zw, zh, touch, scale, insets, q = RC.SWEEP_DEVICES[name]
        assert (zw * 2, zh * 2) == (w, h) and scale == 2, name
        assert touch is False and insets is None and q == "", "a desktop at 200%: a mouse, no safe areas"
        assert (w, h, False, 1, None, "") == RC.SWEEP_DEVICES[f"desk-{w}"], "beside the desktop it zooms"


def test_a_job_at_200_percent_text_says_so_and_one_at_its_own_size_is_as_before():
    jobs = RC.sweep_jobs(["desk-1440"], ["home"], ("dark",), ("member",), texts=(1, 2))
    assert [j.get("text") for j in jobs] == [None, 2]
    assert RC.sweep_jobs(["desk-1440"], ["home"], ("dark",), ("member",)) == jobs[:1]
    rows = [dict(jobs[1], clipped=['div.name "Golden Knights"']), dict(jobs[0], clipped=[])]
    (key, sev, _w, route, where), = RC.sweep_findings(rows)
    assert (key, sev, route) == ("clipped", "medium", "home") and where[0][0] == "desk-1440 text 200%", where
    assert "SWEEP_TEXT_ZOOM" in RC._sweep_page.__code__.co_names
    assert "webkitLineClamp" in RC.SWEEP_JS and "(foot)" in RC.SWEEP_JS
    # Every size was written over it, so it says nothing about drift between pages; its shots sit beside the page's.
    drawn = {"heading": {".section-title": ["11.5px/800"]}}
    plain = [dict(jobs[0], route=r, drawn=drawn, gutter=[16, 16]) for r in ("home", "nba-board")]
    zoomed = dict(jobs[1], route="nba-edge", drawn={"heading": {".section-title": ["23px/800"]}}, gutter=[40, 40])
    assert RC.sweep_drift(plain + [zoomed]) == RC.sweep_drift(plain) == []
    assert '@text{int(job[\'text\'] * 100)}' in Path(RC.__file__).read_text()


#: A planted page: two boxes that hold their text at its own size and cut it at twice, beside two that never cut it.
PLANTED = """<!doctype html><html><head><meta charset="utf-8"><style>
  body { margin: 20px; font: 12px/1.2 sans-serif; background: #fff; color: #111; }
  #side { width: 140px; overflow: hidden; white-space: nowrap; }
  #foot { width: 300px; height: 20px; overflow: hidden; }
  #grows { width: 300px; }
  #clamp { width: 140px; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
</style></head><body>
  <div id="side">Golden Knights</div>
  <p id="foot">One line of text</p>
  <p id="grows">A box that grows with its text</p>
  <p id="clamp">A long caveat that folds on purpose behind its own ellipsis, as a note does</p>
</body></html>"""


def test_in_a_browser_doubled_text_is_cut_at_the_side_and_the_foot_and_the_controls_hold():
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
            before = page.evaluate(RC.SWEEP_JS, False)["clipped"]
            assert before == [], f"at its own size every box holds its text: {before}"
            n = page.evaluate(RC.SWEEP_TEXT_ZOOM, 2)
            assert n >= 6
            sizes = page.evaluate("['side', 'foot', 'grows', 'clamp'].map((id) =>"
                                  " getComputedStyle(document.getElementById(id)).fontSize)")
            assert sizes == ["24px"] * 4, sizes
            after = page.evaluate(RC.SWEEP_JS, False)["clipped"]
            side = [c for c in after if "#side" in c or "Golden Knights" in c]
            foot = [c for c in after if "One line of text" in c]
            assert side and "(foot)" not in side[0], after
            assert foot and "(foot)" in foot[0], after
            assert not [c for c in after if "grows" in c or "caveat" in c], f"the controls hold: {after}"
        finally:
            browser.close()


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
