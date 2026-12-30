"""One tap on the Parlays page keeps every player to one parlay (30 December 2026).

The likeliest parlays lean on the same few players. From 16 November to 28 December a night's three likeliest two-leg
parlays shared a player on 85 of 115 league nights, and on 41 of them one player's miss took down two or more of the
three. "No player twice", on the page's first tab (js/bestparlays.js bpEachOnce), walks that list from its top and leaves
out every parlay with a player who is on one above it:

  * best first, by the list's own order: a parlay is left out for a better one, never the other way round;
  * a parlay keeps its place on the whole list, and nothing is ranked, priced or posted differently;
  * the page says how many of how many, and the button is there only when some parlay shares a player;
  * a second tap brings all of them back, and a keyboard stays on the button.

    python3 tests/test_no_player_twice_on_the_parlays_page.py            (QB_BROWSER_TESTS=1 for the walk in a browser)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
JS = ROOT / "web" / "js"
PAGE = (JS / "bestparlays.js").read_text(encoding="utf-8")
APP = (JS / "app.js").read_text(encoding="utf-8")


def _cut(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


def _once(*tickets):
    """The places (0 first) of the parlays kept, each ticket given as its players' names."""
    node = shutil.which("node")
    if not node:
        return None
    rows = [{"i": i, "r": {"t": {"legs": [n if isinstance(n, dict) or n is None else {"player": n} for n in t]}}}
            for i, t in enumerate(tickets)]
    js = f"{_cut(APP, 'function slugify(text) {')}{_cut(PAGE, 'function bpEachOnce(rows) {')}" \
         f"console.log(JSON.stringify(bpEachOnce({json.dumps(rows)}).map((x) => x.i)));"
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_the_better_parlay_stays_and_the_ones_that_share_its_player_go():
    got = _once(["Brown", "Tatum"], ["Tatum", "White"], ["White", "Brunson"], ["Brunson", "Towns"], ["Hart", "Towns", "Bridges"])
    if got is None:
        print("      (skipped: no node)")
        return
    # White is free again because the second went, and Towns because the fourth did.
    assert got == [0, 2, 4], got


def test_a_name_is_one_player_however_it_is_spelled_and_a_bet_without_a_player_is_its_own():
    if not shutil.which("node"):
        return
    assert _once(["Luka Dončić", "A"], ["luka doncic", "B"]) == [0]
    team = {"pick": "Celtics to win", "team": "BOS"}
    assert _once([team, "A"], [team, "B"], [{"pick": "Knicks to win"}, "B"]) == [0, 2]
    assert _once([None, "A"], [None, "B"], [{}, "C"]) == [0, 1, 2], "a leg that says nothing shares nothing"
    assert _once(["A", "A"], ["B", "C"]) == [0, 1], "two bets on one man are one parlay of his"


def test_only_the_list_of_every_kind_has_it():
    assert PAGE.count("bpEachOnce(") == 2, "written once, asked once"
    body = PAGE[PAGE.index("async function renderBestParlays() {"):]
    assert body.count('data-bp-once="1"') == 1 and "const alOnce = bpEachOnce(alFull)" in body
    rank = PAGE[PAGE.index("function bpAllRows(d, size) {"):PAGE.index("function bpEachOnce(rows) {")]
    assert "_bpOnce" not in rank.split("let _bpOnce")[0], "the ranking knows nothing of it"


def _board():
    """Three games whose own parlays share players; the first game's last one is made the likeliest of all, so the list has
    a hole in it once the two it shares a player with are out."""
    import copy
    from engine import gameparlays as GP
    board = __import__("test_each_game_gets_its_parlays").board()
    board["game_parlays"] = GP.build(board, "nfl")
    first, game = board["game_parlays"]["games"][0], board["games"][0]
    for a, h in (("DAL", "PHI"), ("KC", "BUF")):
        x = copy.deepcopy(first)
        x.update(away=a, home=h)
        for kind in ("twos", "threes", "scorers"):
            for t in x.get(kind) or []:
                for leg in t.get("legs") or []:
                    leg["player"] = f"{leg['player']} of {a}"
        board["game_parlays"]["games"].append(x)
        board["games"].append(dict(copy.deepcopy(game), away=a, home=h))
    first["scorers"][0].update(joint=.62, one_book=dict(first["twos"][0]["one_book"]))
    GP.attach_ranked(board, "nfl")
    board.pop("locked", None)
    return board


def test_in_a_browser_one_tap_leaves_each_player_on_one_parlay():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck as RC
    body = json.dumps(_board())
    srv, port = RC._serve()
    base = f"http://127.0.0.1:{port}"
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"

    def press(button, phone):
        button.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
        (button.tap if phone else button.click)()
        button.page.wait_for_timeout(300)

    def route(q):
        u = q.request.url
        path = u[len(base):].split("?")[0] if u.startswith(base) else None
        if path is None:
            return q.abort()
        if not path.startswith(("/api/", "/data/")):
            return q.continue_()
        text = json.dumps(RC.SWEEP_MEMBER) if path.startswith("/api/billing/status") else body if "recommendations" in path else "{}"
        return q.fulfill(status=200, content_type="application/json", body=text)
    ALL = '#bestparlays-body [data-subgroup="all"]'
    READ = """() => { const all = document.querySelector('#bestparlays-body [data-subgroup="all"]'), b = all.querySelector('[data-bp-once]');
      return { cards: [...all.querySelectorAll('.bp-card')].map((c) => ({ n: +c.querySelector('.bp-rank').textContent, p: parseInt(c.querySelector('.bp-p b').textContent, 10),
                 men: [...c.querySelectorAll('.bp-legs li, .bp-leg')].map((l) => (l.querySelector('b') || {}).textContent).filter(Boolean) })),
               on: b ? b.getAttribute('aria-pressed') : null, say: (all.querySelector('.bp-once-say') || {}).textContent || '',
               top: Math.round(all.querySelector('.bp-card').getBoundingClientRect().top + scrollY), here: document.activeElement === b,
               wide: document.documentElement.scrollWidth - innerWidth }; }"""
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(**kw)
            for w, h, phone in ((320, 700, True), (390, 844, True), (1280, 900, False)):
                errors = []
                c = br.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone, service_workers="block")
                g = c.new_page()
                g.on("pageerror", lambda e: errors.append(str(e)))
                g.route("**/*", route)
                g.add_init_script(RC.SWEEP_INIT)
                g.goto(f"{base}/index.html?sport=nfl#bestparlays", wait_until="load")
                g.wait_for_selector(f"{ALL} .bp-card", timeout=20000)
                g.wait_for_timeout(400)
                before = g.evaluate(READ)
                assert before["on"] == "false" and not before["say"], (w, before)
                assert [x["n"] for x in before["cards"]] == list(range(1, len(before["cards"]) + 1)), w
                button = g.locator(f"{ALL} [data-bp-once]")
                box = button.bounding_box()
                assert box["height"] >= 34 and box["x"] >= 0 and box["x"] + box["width"] <= w, (w, box)
                press(button, phone)
                on = g.evaluate(READ)
                men = [m for x in on["cards"] for m in x["men"]]
                assert on["on"] == "true" and on["here"] and len(men) >= 2 * len(on["cards"]), (w, on)
                assert len(men) == len(set(men)), (w, "a player is on two of these", men)
                assert f"{len(on['cards'])} of {len(before['cards'])} parlays, best first." in on["say"], (w, on["say"])
                # Each keeps its place on the whole list, and the best one is always there.
                was = {x["n"]: x for x in before["cards"]}
                assert on["cards"][0]["n"] == 1 and all(was[x["n"]] == x for x in on["cards"]), (w, on["cards"])
                places = [x["n"] for x in on["cards"]]
                assert places == sorted(places) and places != list(range(1, len(places) + 1)) and len(places) < len(was), (w, places)
                # Every one left out shares a player with a better one that stayed.
                kept = {x["n"]: set(x["men"]) for x in on["cards"]}
                for n, x in was.items():
                    assert n in kept or any(k < n and v & set(x["men"]) for k, v in kept.items()), (w, x)
                press(button, phone)
                back = g.evaluate(READ)
                assert back["cards"] == before["cards"] and back["on"] == "false" and not back["say"], w
                assert on["wide"] <= 0 and before["wide"] <= 0 and not errors, (w, errors)
                c.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            n += 1
            print("ok", k)
    print(f"{n} tests passed.")
