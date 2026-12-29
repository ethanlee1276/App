"""A parlay's card shows its players and its chance, not words alone (web/js/bestparlays.js bpFaceHTML, bpDial;
web/css/bestparlays.css; 28 December 2026).

The owner: "We can use better graphics on that page. The site can use better graphics and animations." The Parlays page was
the plainest on the site: a card was a grey column of text. Each leg opens on its player's face on the club's colour, in a
ring filled as far as our chance of the leg, the club's mark at its corner; the head wears the clubs' marks and the whole
ticket's chance in a ring. What these hold, in a browser (QB_BROWSER_TESTS=1):

  * every leg has its picture, and every ring is filled to the number printed beside it, on every list of the page;
  * a face that loads covers the initials, one that does not leaves them on the club's colour, so no card has a hole;
  * a picture says nothing a screen reader or a copied leg would say twice;
  * a leg that is in closes its ring in green, one that missed in red;
  * two cards stand side by side where there is room for them and one a row on a phone, neither page wider than its screen;
  * a leg's picture stays light, since a Saturday's page holds hundreds.

    QB_BROWSER_TESTS=1 python3 tests/test_a_parlay_card_shows_its_players_and_its_chance.py
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

#: One leg's picture, the most it may weigh in the page's markup (measured 29 December 2026 on this page's 17 legs: 626 to 905
#: characters, 909 with a real photo's address, where the drawn helmet the reports use is 1,626, and 2,116 with its photo).
PICTURE_MAX = 1300
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

READ = """() => {
  const pct = (e) => parseInt(e.textContent, 10), fill = (e) => parseFloat(e.querySelector('circle + circle').getAttribute('stroke-dasharray'));
  const cards = [...document.querySelectorAll('#bestparlays-body .bp-card')];
  return cards.map((c) => ({
    list: c.closest('[data-subgroup]').dataset.subgroup, marks: c.querySelectorAll('.bp-crests .bp-crest').length,
    dial: [fill(c.querySelector('.bp-dial')), pct(c.querySelector('.bp-dial b'))],
    legs: [...c.querySelectorAll('.bp-legs li')].map((li) => { const p = li.querySelector('.bp-pic'), f = p.querySelector('.bp-face');
      return { who: li.querySelector('b').textContent, fill: fill(p), said: pct(li.querySelector('.bp-leg-p')), i: f.dataset.i, own: p.textContent.trim(),
        hidden: p.getAttribute('aria-hidden'), up: f.classList.contains('art-on'), word: getComputedStyle(f, '::before').visibility,
        club: getComputedStyle(f).backgroundColor, ring: getComputedStyle(p.querySelector('circle + circle')).stroke,
        whole: getComputedStyle(p.querySelector('circle + circle')).strokeDasharray, size: p.outerHTML.length }; }) })); }"""


def _board(now):
    """A football day with a game's own tickets and two SGPX ones, one under way: a face that loads, one that does not."""
    T = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    from engine import gameparlays as GP
    board = __import__("test_each_game_gets_its_parlays").board()
    board["game_parlays"] = GP.build(board, "nfl")
    GP.attach_ranked(board, "nfl")
    board.pop("locked", None)
    n = 0
    for g in board["game_parlays"]["games"]:
        for k in ("threes", "twos", "scorers"):
            for leg in (l for t in g.get(k) or [] for l in t["legs"]):
                leg["headshot"] = f"https://a.espncdn.com/i/headshots/nfl/players/full/{'here' if n % 2 else 'gone'}{n}.png"
                n += 1
    past, later = T._iso(now - dt.timedelta(minutes=5)), T._iso(now + dt.timedelta(hours=3))
    sg = T._board(now, now + dt.timedelta(hours=2))["sgpx"]
    going = T._ticket("AAA@BBB", "GGG@HHH", joint=0.6, starts_at=past, leaves_at=later)
    going["legs"][0]["player"], going["legs"][1]["player"] = "In Already", "Missed Already"
    sg["slots"][0]["props2"] = [going, T._ticket("GGG@HHH", "III@JJJ", joint=0.37, starts_at=later, leaves_at=later)]
    board["sgpx"] = sg
    return board


def test_every_leg_wears_its_face_and_every_ring_its_number():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    L = __import__("test_a_started_parlay_shows_its_legs_live")
    now = dt.datetime.now(dt.timezone.utc)
    board = _board(now)
    live = json.dumps(L._doc(board, now, {"In Already": {"current": 6, "result": "won"}, "Missed Already": {"current": 2, "result": "lost"}}))
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"

    def route(r):
        u = r.request.url
        if not u.startswith(base):
            return r.fulfill(status=200, content_type="image/png", body=PNG) if "here" in u or "teamlogos" in u else r.abort()
        if "report_live" in u:
            return r.fulfill(status=200, content_type="application/json", body=live)
        if "recommendations" in u and (".json" in u or "/api/recommendations" in u):
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(board))
        return r.continue_()

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for width, columns in ((390, 1), (1280, 2)):
                    page = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block").new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.route("**/*", route)
                    page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                    for tab in ("props", "sgpx", "all"):
                        page.locator(f'#bestparlays-body [data-subtab="{tab}"]').first.click(timeout=20000)
                        page.wait_for_timeout(400)
                        shown = page.evaluate("""(t) => { const g = document.querySelector(`#bestparlays-body [data-subgroup="${t}"] .bp-grid`);
                            return [getComputedStyle(g).gridTemplateColumns.split(' ').length, document.documentElement.scrollWidth - innerWidth]; }""", tab)
                        assert shown == [columns, 0], (width, tab, shown)
                    page.wait_for_selector("#bestparlays-body li.r-won", state="attached", timeout=20000)
                    got = page.evaluate(READ)
                    assert not errors, errors
                    assert {c["list"] for c in got} >= {"all", "games", "props", "sgpx"}, "the lists drawn"
                    legs = [l for c in got for l in c["legs"]]
                    assert len(legs) >= 10, len(legs)
                    for c in got:
                        assert c["dial"][0] == c["dial"][1] > 0, c
                        assert 1 <= c["marks"] <= 3, c
                    for l in legs:
                        assert l["fill"] == l["said"] > 0, ("a ring that is not its number", l)
                        assert l["hidden"] == "true" and l["own"] == "", ("said twice", l)
                        assert l["i"] and l["club"] != "rgba(0, 0, 0, 0)", ("no initials, or none to stand on", l)
                        assert l["word"] == ("hidden" if l["up"] else "visible"), ("a hole, or initials under a face", l)
                        assert l["size"] <= PICTURE_MAX, (l["size"], l)
                    seen = {l["up"] for c in got if c["list"] == "all" for l in c["legs"]}
                    assert seen == {True, False}, ("a face that loaded and one that did not", seen)
                    by = {l["who"]: l for l in legs}
                    won, lost, to_come = by["In Already"], by["Missed Already"], by["P0 GGG@HHH"]
                    assert won["whole"] == lost["whole"] == "100px, 100px" != to_come["whole"], (won, lost, to_come)
                    assert len({won["ring"], lost["ring"], to_come["ring"]}) == 3, "three colours"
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
