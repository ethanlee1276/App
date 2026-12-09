"""The sweep sees what a reader would: an emoji or markup printed on the page, and a mark that vanishes into its ground.

9 December 2026, the audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md, "Automated bug checks"): "emoji and
`::before` leaks (see the DESIGN_QUEUE's 'two rules')" and "light-theme asset errors" were the two classes the first
sweeps left unmeasured (docs/VISUAL_AUDIT_2026-12.md, Open). `rendercheck.py --sweep` now measures both on every page:
  * LEAKS: a colour emoji in the text or in a ::before or ::after's content, markup printed as text (an icon string
    handed to escapeHtml), a value that never arrived ("undefined", "NaN", "[object Object]");
  * FAINT MARKS: an inline icon, a masked icon or a picture whose paint stands under 1.5:1 against the first solid
    ground behind it (a white mark made for the dark theme, on paper).
Each detector is shown to fire on a planted case and to stay quiet on its negative control (DESIGN_QUEUE: "a negative
control proving the detector can fail"): a check mark, a cross and an arrow are type, not emoji; the sport logos and an
empty state's picture are illustration, as tests/test_icons.py rules (the first full sweep flagged the 🏀 beside every
NBA game line until they were set aside); a dark icon on paper is seen.

Run directly: `python3 tests/test_the_sweep_sees_leaks_and_faint_marks.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import rendercheck as RC  # noqa: E402


def test_the_two_classes_are_findings_of_their_own():
    sev = {k: s for k, s, _w in RC.SWEEP_FINDINGS}
    assert sev["leaks"] == "medium" and sev["faint"] == "medium"
    rows = [{"route": "home", "device": "phone-390", "theme": "light", "auth": "member",
             "leaks": ['emoji p#e "Tonight 🔥"'], "faint": ["div > svg icon 1.00:1"]},
            {"route": "nba-board", "device": "phone-390", "theme": "dark", "auth": "member", "leaks": [], "faint": []}]
    got = {(k, route): where for k, _s, _w, route, where in RC.sweep_findings(rows)}
    assert set(got) == {("leaks", "home"), ("faint", "home")}, set(got)
    assert got[("faint", "home")][0][:3] == ("phone-390", "light", "member")
    assert "svg icon 1.00:1" in got[("faint", "home")][0][3]
    assert "the two rules" in RC.SWEEP_JS.lower() or "two rules" in RC.SWEEP_JS, "the check says where it comes from"
    assert "'::before', '::after'" in RC.SWEEP_JS, "the pseudo-elements are read, not only the text"


#: A planted page: each leak and faint mark beside its negative control.
_DOT = "data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'%3E%3Ccircle cx='5' cy='5' r='5'/%3E%3C/svg%3E"


def _pic(fill):
    return ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='40' height='40'%3E%3Crect width='40' "
            f"height='40' fill='{fill.replace('#', '%23')}'/%3E%3C/svg%3E")


PLANTED = f"""<!doctype html><html><head><style>
  body {{ background: #ffffff; color: #111; margin: 0; font: 16px sans-serif; }}
  .pseudo::before {{ content: "\\2705"; }}
  .logopseudo::before {{ content: "\\1F3C0"; }}
  .typed::before {{ content: "\\2713"; }}
  .mask {{ display: inline-block; width: 20px; height: 20px; -webkit-mask-image: url("{_DOT}"); mask-image: url("{_DOT}"); }}
</style></head><body>
  <p id="emoji">Tonight's pick 🔥</p>
  <p id="markup">&lt;svg viewBox="0 0 24 24"&gt; Over 24.5</p>
  <p id="void">Line undefined</p>
  <p id="signed">−160 +NaN% EV</p>
  <span id="pseudo" class="pseudo">ball</span>
  <span id="logopseudo" class="logopseudo">NBA</span>
  <p id="typed">✓ FanDuel ✗ DraftKings → 3 &amp; 4, Undefined roles, NaNa, Nana Akufo, BANANA +4.0% EV</p>
  <p id="logo">🏀 Celtics @ Hawks · 🏈 · 🏒</p>
  <div class="crash-note"><span><span id="apology">(Cannot read properties of undefined (reading 'tail'))</span></span></div>
  <div class="es-icon">📭</div>
  <span id="typedpseudo" class="typed">ok</span>
  <div id="paper" style="background:#ffffff;padding:4px">
    <svg id="ghost" width="20" height="20" viewBox="0 0 20 20"><path d="M0 0h20v20H0z" fill="#fbfbfb"/></svg>
    <svg id="ink" width="20" height="20" viewBox="0 0 20 20"><path d="M0 0h20v20H0z" fill="#222"/></svg>
    <i id="ghostmask" class="mask" style="background-color:#f6f6f6"></i>
    <i id="inkmask" class="mask" style="background-color:#7a5a12"></i>
    <img id="ghostpic" width="40" height="40" src="{_pic('#fdfdfd')}">
    <img id="inkpic" width="40" height="40" src="{_pic('#333333')}">
  </div>
  <div id="night" style="background:#0b0b0c;padding:4px">
    <svg id="nightink" width="20" height="20" viewBox="0 0 20 20"><path d="M0 0h20v20H0z" fill="#e9e4d8"/></svg>
    <svg id="nightghost" width="20" height="20" viewBox="0 0 20 20"><path d="M0 0h20v20H0z" fill="oklch(0.17 0 0)"/></svg>
  </div>
</body></html>"""


def test_in_a_browser_each_detector_fires_on_its_plant_and_not_on_its_control():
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
            page = browser.new_page(viewport={"width": 600, "height": 900})
            page.set_content(PLANTED, wait_until="load")
            out = page.evaluate(RC.SWEEP_JS, False)
        finally:
            browser.close()
    leaks = "\n".join(out["leaks"])
    # A sign before it is still a number that never arrived: the game page's Edge picks printed "+NaN% EV" on every row
    # and the first pattern, wanting a space or a bracket before it, passed them by (9 December 2026).
    for want in ("emoji p#emoji", "markup p#markup", "void p#void", "void p#signed", "emoji span#pseudo.pseudo::before"):
        assert want in leaks, (want, out["leaks"])
    assert "#typed" not in leaks and "typedpseudo" not in leaks, ("type is not an emoji", out["leaks"])
    assert "#apology" not in leaks, ("the page's crash note quotes its error; the error itself is the finding", out["leaks"])
    assert "#logo" not in leaks and "es-icon" not in leaks and "logopseudo" not in leaks, \
        ("the sport logos and an empty state's picture are illustration (tests/test_icons.py)", out["leaks"])
    faint = "\n".join(out["faint"])
    for want in ("svg#ghost", "i#ghostmask", "img#ghostpic", "svg#nightghost"):
        assert want in faint, (want, out["faint"])
    for seen in ("svg#ink ", "i#inkmask", "img#inkpic", "svg#nightink"):
        assert seen not in faint, (seen, out["faint"])


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
