"""The playoff pages' entrance: once, in under six tenths of a second, and not at all for a reader who asked for less.

The owner, 28 December: "The site can use better graphics and animations ... better ways the site moves and scrolls."
The rounds of a bracket rise one after the other, the lines draw from each game to the one it feeds, and the cup lands
last; a card's bars fill when it is first seen. What these hold:

  * every movement in race.css sits inside prefers-reduced-motion: no-preference and moves by transform or opacity alone;
  * delay and length together end by 600 ms (a row lit after a tap is an answer to the tap, not the entrance);
  * in a browser: the page's own animations end by 600 ms, a reader who asked for less movement has none, and nothing
    repeats.

Run directly: `python3 tests/test_the_race_pages_move_once_and_stop.py`
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "web" / "css" / "race.css").read_text(encoding="utf-8"), flags=re.S)
STYLES = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
LONGEST = 600


def _block(css, head):
    i = css.index(head)
    j, depth = css.index("{", i), 0
    for k in range(j, len(css)):
        depth += {"{": 1, "}": -1}.get(css[k], 0)
        if not depth:
            return i, k + 1
    raise AssertionError(head)


def _ms(word):
    m = re.fullmatch(r"var\((--dur-[a-z]+)\)", word)
    if m:
        word = re.search(re.escape(m.group(1)) + r":\s*([\d.]+m?s)", STYLES).group(1)
    m = re.fullmatch(r"([\d.]+)(m?s)", word)
    return float(m.group(1)) * (1 if m.group(2) == "ms" else 1000) if m else None


def test_every_move_is_a_short_one_and_waits_for_leave():
    i, j = _block(CSS, "@media (prefers-reduced-motion: no-preference)")
    moves, rest = CSS[i:j], CSS[:i] + CSS[j:]
    assert not re.search(r"(?<![-\w])animation(-name)?\s*:", rest), "a movement outside the reader's leave"
    seen = 0
    delays = {}
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", moves[moves.index("{") + 1:]):
        for prop, value in re.findall(r"(animation-delay|animation|transition)\s*:\s*([^;]+)", body):
            assert "infinite" not in value, sel
            if ".rc-lit" in sel:
                continue
            times = [t for t in (_ms(w) for w in value.split()) if t is not None]
            assert times and sum(times) <= LONGEST, (sel.strip(), value)
            if prop == "transition":          # a bar's fill is over before it is read (tests/test_design_tells.py)
                assert sum(times) <= 300, (sel.strip(), value)
            seen += 1
            if prop == "animation-delay":
                delays[sel.strip()] = times[0]
    assert seen >= 10
    # A delayed round still ends in time: the longest wait plus the rounds' own length.
    rise = _ms("var(--dur-slow)")
    assert delays and max(delays.values()) + rise <= LONGEST, delays
    for name, body in re.findall(r"@keyframes\s+(rc\w+)\s*\{((?:[^{}]*\{[^{}]*\})*)", CSS):
        props = set(re.findall(r"([a-z-]+)\s*:", body))
        assert props <= {"transform", "opacity"}, (name, props)


LOOK = """async () => { await renderRace();
  const own = document.getAnimations().filter((x) => x.effect && x.effect.target && x.effect.target.closest('#race-body'));
  return { n: own.length, ends: Math.max(0, ...own.map((x) => x.effect.getComputedTiming().endTime)),
    names: [...new Set(own.map((x) => x.animationName || x.transitionProperty))].sort() }; }"""


def test_in_a_browser_the_bracket_draws_in_once_and_only_with_leave():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    import test_the_cfp_bracket as C
    body = json.dumps(C._built())
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for asked in ("no-preference", "reduce"):
                    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block", reduced_motion=asked)
                    page = ctx.new_page()
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    for where in ("**/api/board/cfp_race.json", "**/data/cfp_race.json"):
                        page.route(where, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=cfb#race", wait_until="load")
                    page.wait_for_selector("#race-body .rc-bk-game", timeout=15000)
                    page.wait_for_timeout(900)
                    got[asked] = page.evaluate(LOOK)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    moving, still = got["no-preference"], got["reduce"]
    assert still["n"] == 0, still
    assert moving["n"] and moving["ends"] <= LONGEST + 1, moving
    assert {"rcRise", "rcAcross", "rcDown", "rcLand"} <= set(moving["names"]), moving


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print(f"  ok  {name}")
    print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
