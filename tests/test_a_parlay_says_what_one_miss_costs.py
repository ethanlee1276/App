"""A parlay's card says what one miss costs (web/js/report.js outOf; 29 December 2026).

A card printed how likely each leg is and how likely all of them are together, and nothing on the rest of the time: most
parlays that lose, lose by one leg, and that one leg is the whole bet. Every card still to be bet says it now, on the
Parlays page and on a game's report: "44 in 100 miss by one leg, 11 by both. One miss loses it.", under a bar
cut the same way, the winning part first (the chance is the card's own number, so the words do not say it again). What these hold:

  * the three always add up to 100, the first is the chance printed on the card, and they are what the legs' chances make,
    counted out by hand here, for two legs and three, linked or not;
  * a ticket with a leg that has no chance says nothing;
  * in a browser (QB_BROWSER_TESTS=1): every card on the Parlays page carries it, one whose game has started does not, and
    its place is kept from the first draw, so nothing moves when the words land.

    python3 tests/test_a_parlay_says_what_one_miss_costs.py
"""
from __future__ import annotations

import datetime as dt
import itertools
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
REPORT_JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")


def _out_of(cases):
    at = REPORT_JS.index("  function outOf(")
    fn = REPORT_JS[at:REPORT_JS.index("\n  }\n", at) + 5]
    node = shutil.which("node") or "/opt/node22/bin/node"
    out = subprocess.run([node, "-e", f"{fn}\nconsole.log(JSON.stringify({json.dumps(cases)}.map((c) => outOf(...c))))"],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _counted(ps):
    """[all land, one misses, more miss] for legs with nothing to do with each other, every way they can fall."""
    got = [0.0, 0.0, 0.0]
    for falls in itertools.product((1, 0), repeat=len(ps)):
        p = 1.0
        for x, hit in zip(ps, falls):
            p *= x if hit else 1 - x
        got[min(2, falls.count(0))] += p
    return got


def test_the_three_are_what_the_legs_make_and_add_to_a_hundred():
    legs = [[.7, .65], [.52, .48], [.7, .68, .66], [.62, .55, .51], [.9, .35, .4]]
    joints = [_counted(ps)[0] for ps in legs]
    for ps, joint, x in zip(legs, joints, _out_of([[ps, j] for ps, j in zip(legs, joints)])):
        assert x["win"] + x["one"] + x["more"] == 100 and x["win"] == round(100 * joint), (ps, x)
        assert abs(x["one"] - 100 * _counted(ps)[1]) <= .51 and abs(x["more"] - 100 * _counted(ps)[2]) <= 1.01, (ps, x)
    # Two legs tied together: both land 50 times, so each misses alone 70 - 50 and 65 - 50 times.
    tied = _out_of([[[.7, .65], .50]])[0]
    assert (tied["win"], tied["one"], tied["more"]) == (50, 35, 15), tied
    # The card's own number leads, whatever rounding it was printed with.
    assert _out_of([[[.7, .65], .455, 45]])[0]["words"] == (
        "44 in 100 miss by one leg, 11 by both. One miss loses it."), _out_of([[[.7, .65], .455, 45]])
    assert " by more. " in _out_of([[[.7, .68, .66], .31]])[0]["words"]


def test_a_ticket_it_cannot_read_says_nothing():
    assert _out_of([[[.7, None], .4], [[.7], .7], [[.7, .6], None], [[], .3], [[.7, 1.2], .4]]) == [None] * 5


def test_in_a_browser_every_card_says_it_and_nothing_moves():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    T = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    now = dt.datetime.now(dt.timezone.utc)
    board = T._board(now, now + dt.timedelta(hours=2))
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    routes, held = T._routes(base, json.dumps(board)), []

    def route(r):
        if r.request.url.split("?")[0].endswith("js/report.js") and held is not None and len(held) == 0:
            held.append(r)                                    # the report's file, kept back until the cards are drawn
            return None
        return routes(r)
    read = """() => [...document.querySelectorAll('#bestparlays-body [data-subgroup="all"] .bp-card')].map((c) => {
      const of = c.querySelector('.bp-of');
      return { dial: c.querySelector('.bp-dial b').textContent, stands: !!c.querySelector('.bp-stands'),
        words: of && of.textContent.trim(), high: of && of.getBoundingClientRect().height,
        bars: of && [...of.querySelectorAll('i')].map((i) => parseFloat(i.style.width)) }; })"""
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for width in (360, 390, 1280):
                    held.clear()
                    page = browser.new_context(viewport={"width": width, "height": 844}, service_workers="block").new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.route("**/*", route)
                    page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                    page.wait_for_selector("#bestparlays-body .bp-card .bp-of", state="attached", timeout=20000)
                    before = page.evaluate(read)
                    assert held and all(not c["words"] for c in before), "the report's file is still on its way"
                    routes(held[0])
                    page.wait_for_selector("#bestparlays-body .bp-of .of100-bar", state="attached", timeout=20000)
                    after = page.evaluate(read)
                    assert len(after) == len(before) >= 4 and not errors, (len(before), len(after), errors)
                    for a, b in zip(after, before):
                        if a["stands"]:
                            assert a["words"] is None, ("a started one is followed leg by leg", a)
                            continue
                        win, one = a["bars"]
                        assert a["words"].startswith(f"{round(one)} in 100 miss by one leg, "), a
                        assert a["dial"] == f"{round(win)}%", ("the card's own chance", a)
                        assert abs(a["high"] - b["high"]) < 1, ("its place was kept", width, a, b)
                    assert any(not a["stands"] for a in after)
                    if os.environ.get("QB_SHOT"):
                        page.wait_for_timeout(500)
                        page.screenshot(path=f"{os.environ['QB_SHOT']}_{width}.png", full_page=True)
                    page.context.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} tests passed.")
