"""How you see it: tap how a game goes and its parlays stand best fit first, each with two numbers side by side, as posted
and if you are right (web/js/report.js seeButtons, seeChance, seeOrder, seeRowHTML, seePut; web/js/bestparlays.js bpSeeFill;
30 December 2026).

Every member has a view on a game, and its parlays stood in one order for all of them. The chance of each parlay in each kind
of game was in the page already (engine/scriptodds, measured on past seasons). What these hold:

  * a button's "31 in 100" is the sum of its columns, and a parlay's chance under it is those columns weighed by how often each
    happens, whichever side was the favorite when it posted;
  * nothing moves until somebody taps: on opening no button is pressed and the order is today's;
  * pressed, the order changes inside each size only, a parlay with a man ruled out stays last and one we have not measured gets
    no second number; pressed again, today's order is back;
  * where no button moves a parlay five points there are no buttons but one quiet line, and with no numbers nothing at all;
  * somebody signed out never gets the numbers, and a finished game's report shows no row;
  * in a browser (QB_BROWSER_TESTS=1): the cards move, what is open in one stays open, a redraw keeps the button, the keyboard's
    place holds, and nothing is wider than a 320 px phone.

    python3 tests/test_how_you_see_it_sorts_a_games_parlays.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
REPORT, PAGE = ROOT / "web" / "js" / "report.js", ROOT / "web" / "js" / "bestparlays.js"
NODE = shutil.which("node") or "/opt/node22/bin/node"

#: Jaguars at Cowboys, 27 December 2026: how often each kind of game happens there, the favorite's biggest win first.
JAX = {"often": [.173, .133, .282, .24, .09, .082, .219, .227], "fav": "JAX", "dog": "DAL", "cuts": [15, 8, 1], "low": 47.5, "high": 67.5}
PHI = {"often": [.251, .32, .277, .152, .201, .284], "fav": "CHI", "dog": "PHI", "cuts": [3, 1], "low": 4, "high": 8}
#: A parlay posted at 45 whose five answers are known: 37, 51, 38, 26 and 63. No column of a button is its answer.
P = [.30, .461, .55, .463, .42, .336, .26, .63]
NAMES = {"JAX": "Jaguars", "DAL": "Cowboys", "PHI": "Flyers", "CHI": "Blackhawks"}
BEFORE = ("const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\"/g, '&quot;');"
          "globalThis.window = {}; globalThis.document = { addEventListener() {} }; globalThis.escapeHtml = esc; globalThis.escapeAttr = esc;"
          "globalThis.slugify = (s) => String(s).toLowerCase(); globalThis.plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's');"
          f"const NAMES = {json.dumps(NAMES)}; globalThis.teamName = (t) => NAMES[t] || t; globalThis.teamNameIn = (s, t) => NAMES[t] || t;"
          "globalThis.playerAvatar = () => ''; globalThis.icon = () => ''; globalThis.bookTileHTML = () => '';\n")


def _node(expr, src=None):
    js = BEFORE + (src or REPORT.read_text(encoding="utf-8")) + f"\nconst R = window.QBReport; process.stdout.write(JSON.stringify({expr}));"
    out = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _have_node():
    if not Path(NODE).exists():
        print("      (skipped: node not installed)")
        return False
    return True


def test_a_button_adds_up_its_columns_and_a_parlay_is_weighed_by_them(src=None):
    if not _have_node():
        return
    got = _node(f"R.seeButtons({json.dumps(JAX)}, 'nfl')", src)
    assert [(b["label"], b["share"]) for b in got] == [
        ("Jaguars by 8 or more", 31), ("Decided by 7 or fewer", 52), ("Cowboys by 8 or more", 17),
        ("Low-scoring, 47 or fewer", 22), ("High-scoring, 68 or more", 23)], got
    for b, cols in zip(got, ([0, 1], [2, 3], [4, 5], [6], [7])):
        assert b["at"] == cols and abs(b["share"] - 100 * sum(JAX["often"][i] for i in cols)) < 1, b
    assert sum(b["share"] for b in got[:3]) == 100, "somebody wins by something: the three say 100"
    now = _node(f"R.seeButtons({json.dumps(JAX)}, 'nfl').map((b) => R.seeChance({P}, 'JAX', {json.dumps(JAX)}, b))", src)
    assert now == [37, 51, 38, 26, 63], now
    # Hockey counts goals and calls a game close at 1 or 2; a league with no low and high has its three.
    assert [(b["label"], b["share"]) for b in _node(f"R.seeButtons({json.dumps(PHI)}, 'nhl')", src)] == [
        ("Blackhawks by 3 or more", 25), ("Decided by 1 or 2", 60), ("Flyers by 3 or more", 15),
        ("Low-scoring, 4 goals or fewer", 20), ("High-scoring, 8 goals or more", 28)]
    assert len(_node(f"R.seeButtons({json.dumps(dict(PHI, low=None, high=None))}, 'nhl')", src)) == 3
    for none in ("null", "{}", json.dumps(dict(JAX, often=[])), json.dumps(dict(JAX, cuts=[1]))):
        assert _node(f"[R.seeButtons({none}, 'nfl'), R.seeRowHTML({none}, 'nfl', [{{as: 45, p: {P}}}, {{as: 45, p: {P}}}], 'k')]", src) == [[], ""]


def test_a_favorite_that_changed_since_it_posted_is_turned_round(src=None):
    if not _have_node():
        return
    turned = P[:6][::-1] + P[6:]                         # the same parlay, posted while Dallas was the favorite
    both = _node("[%s].map(([p, fav]) => R.seeButtons(%s, 'nfl').map((b) => R.seeChance(p, fav, %s, b)))"
                 % (f"[{P}, 'JAX'], [{turned}, 'DAL'], [{P}, undefined]", json.dumps(JAX), json.dumps(JAX)), src)
    assert both == [[37, 51, 38, 26, 63]] * 3, both
    assert _node(f"R.seeChance({P[:5]}, 'JAX', {json.dumps(JAX)}, R.seeButtons({json.dumps(JAX)}, 'nfl')[0])", src) is None, "no made-up number"


#: A game's cards in our order: two three-leg, three two-leg, one of them with a man ruled out (its own block, last), one not measured.
TAGS = ["0|35|26,41,31,21,49", "0|31|40,35,27,22,30", "1|48|38,54,50,37,59", "1|47|", "1|46|40,55,41,28,68", "10|50|60,61,62,63,64"]


def test_nothing_moves_until_a_tap_and_then_only_inside_its_size(src=None):
    if not _have_node():
        return
    got = _node(f"[-1, 0, 1, 2, 3, 4].map((n) => R.seeOrder({json.dumps(TAGS)}, n))", src)
    assert got[0] == [0, 1, 2, 3, 4, 5], "nothing pressed: today's order"
    assert got[1:] == [[1, 0, 4, 2, 3, 5], [0, 1, 4, 2, 3, 5], [0, 1, 2, 4, 3, 5], [1, 0, 2, 4, 3, 5], [0, 1, 4, 2, 3, 5]], got
    for order in got[1:]:
        assert [TAGS[i].split("|")[0] for i in order] == ["0", "0", "1", "1", "1", "10"], "a size never leaves its place"
    row = _node(f"R.seeRowHTML({json.dumps(JAX)}, 'nfl', [{{as: 45, p: {P}, fav: 'JAX'}}, {{as: 40, p: {P}, fav: 'JAX'}}], 'nfl|JAX@DAL|2026-12-27')", src)
    assert row.count('aria-pressed="false"') == 5 and 'aria-pressed="true"' not in row and 'class="gr-see-note" hidden' in row, row
    assert "How do you see this game?" in row and "31 in 100" in row and "Tap one: the parlays below go best fit first, size by size" in row
    assert "the" + chr(8212) not in row and chr(8212) not in row, "no long dash"


def test_the_buttons_stand_only_where_they_are_worth_it():
    if not _have_node():
        return
    flat = [.45] * 8
    row = lambda ps: _node("R.seeRowHTML(%s, 'nfl', %s.map((p) => ({ as: 45, p, fav: 'JAX' })), 'k')" % (json.dumps(JAX), json.dumps(ps)))  # noqa: E731
    assert row([flat, flat]) == '<p class="gr-see-none">How this game goes changes little for these parlays.</p>'
    four, five = [.45] * 7 + [.49], [.45] * 7 + [.50]
    assert "gr-see-b" not in row([flat, four]) and row([flat, five]).count("data-see-b=") == 5, "five points in one kind of game is enough"
    assert row([P]) == "" and row([P, None]) == "" and row([]) == "", "one parlay has nothing to be put in order with"


def _report(kept=False):
    """A game's report as it stands before the game: two two-leg parlays with their numbers, and the grid's half."""
    leg = lambda who: {"pick": f"{who} over 4.5 receptions", "player": who, "team": "JAX", "chance": .67, "price": "-200 DraftKings"}      # noqa: E731
    two = lambda i, p, a: {"title": f"Two-leg parlay {i}", "price_line": f"{a}% by our numbers", "legs": [leg("Al One"), leg(f"Bo {i}")],  # noqa: E731
                           "kinds": p, "kinds_fav": "JAX"}
    r = {"game": "JAX@DAL", "date": "2099-12-27", "away": "JAX", "home": "DAL", "minutes": 4, "posted_at": "2099-12-27T15:00:00Z", "sections": [
        {"key": "parlays", "title": "Parlays for this game", "blocks": [{"type": "h", "text": "Two-leg parlays"},
                                                                       {"type": "parlays", "kind": "two", "items": [two(1, P, 45), two(2, P[::-1], 44)]}]},
        {"key": "kinds", "title": "How each pick holds up", "blocks": [{"type": "list", "items": ["x"]},
                                                                      {"type": "table", "title": "", "head": ["Pick"], "rows": [["x"]], "heat": JAX}]}]}
    return dict(r, kept=True) if kept else r


def test_a_report_has_the_row_before_its_game_and_not_after():
    if not _have_node():
        return
    html = lambda r: _node(f"R.html({json.dumps(r)}, {{ sport: 'nfl', parlays: null }})")       # noqa: E731
    before = html(_report())
    assert before.count('data-gr-see="nfl|JAX@DAL|2099-12-27"') == 1 and before.count("data-see-b=") == 5, before[:800]
    assert before.index("data-gr-see=") < before.index("Two-leg parlays") < before.index("data-see="), "over the parlays, once"
    assert before.count(' data-see="0|45|37,51,38,26,63"') == 1 and before.count(' data-see="0|44|') == 1, before
    for r in (_report(kept=True), dict(_report(), sections=_report()["sections"][:1])):
        after = html(r)
        assert "gr-see" not in after and "data-see" not in after and "Two-leg parlay 1" in after, after[:800]


def test_somebody_signed_out_never_gets_the_numbers():
    from engine import gate
    board = {"date": "2026-12-27", "games": [{"away": "JAX", "home": "DAL", "kinds": JAX}],
             "game_parlays": {"games": [{"away": "JAX", "home": "DAL", "twos": [{"joint": .45, "kinds": {"p": P, "fav": "JAX"}}]}]},
             "game_reports": [dict(_report())]}
    text = json.dumps(gate.redact(json.loads(json.dumps(board)), "recommendations.json"))
    assert '"often"' not in text and '"kinds"' not in text and "0.463" not in text, text[:600]
    if not _have_node():
        return
    page = PAGE.read_text(encoding="utf-8")
    at = page.index("let _bpSee = [];")
    fn = page[at:page.index("function bpSeeFill(", at)]
    got = _node(f"(() => {{ {fn} return [bpSeeHTML({{ g: {{ away: 'JAX' }} }}), bpSeeHTML({{}}), bpSeeHTML({{ g: {{ kinds: {json.dumps(JAX)} }} }})]; }})()")
    assert got == ["", "", '<div class="bp-see" data-bp-see="0"></div>'], got


def _board():
    """One NFL game with its parlays, as a member's page gets it, each parlay with known chances by kind of game."""
    from engine import gameparlays as GP
    from engine import scriptodds as K
    EG = __import__("test_each_game_gets_its_parlays")
    board = EG.board()
    board["game_parlays"] = GP.build(board, "nfl")
    game = board["game_parlays"]["games"][0]
    for kind in ("twos", "threes", "scorers"):
        for i, t in enumerate(game.get(kind) or []):              # known numbers: each one's best button is another one
            t["kinds"] = {"p": [round(min(.95, t["joint"] * f), 4) for f in ([.7, .7, 1, 1, 1.4, 1.4, .6, 1.5], [1.4, 1.4, 1, 1, .7, .7, 1.5, .6],
                                                                         [1, 1, 1.2, 1.2, .8, .8, 1.1, .9])[i % 3]], "fav": "NYG"}
    K.stamp(board, "nfl")
    assert (board["games"][0].get("kinds") or {}).get("fav") == "NYG", board["games"][0].get("kinds")
    GP.attach_ranked(board, "nfl")
    board.pop("locked", None)
    return board


def test_in_a_browser_the_cards_move_and_come_back():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    body, (srv, port) = json.dumps(_board()), rendercheck._serve()
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    READ = """() => { const s = document.querySelector('#bestparlays-body .bp-game-sec'), cs = [...s.querySelectorAll('.bp-card')];
      return { who: cs.map((c) => c.querySelector('.bp-legs, .bp-leg-what').textContent + c.querySelector('.bp-dial b').textContent),
        size: cs.map((c) => c.querySelectorAll('.bp-leg-what').length), dial: cs.map((c) => parseInt(c.querySelector('.bp-dial b').textContent)),
        rank: cs.map((c) => +c.querySelector('.bp-rank').textContent), line: cs.map((c) => (c.querySelector('.gr-see-line') || {}).textContent || ''),
        open: cs.filter((c) => c.querySelector('details[open]')).length, on: [...s.querySelectorAll('[aria-pressed="true"]')].map((b) => b.dataset.seeB),
        at: document.activeElement.dataset.seeB || '', wide: document.documentElement.scrollWidth - innerWidth,
        small: [...s.querySelectorAll('.gr-see-b')].filter((b) => b.offsetHeight < 44 || b.offsetWidth < 44 || b.scrollWidth > b.clientWidth + 1).length }; }"""
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 320, "height": 700}, is_mobile=True, has_touch=True, service_workers="block").new_page()
                errors, base = [], f"http://127.0.0.1:{port}/"
                page.on("pageerror", lambda e: errors.append(str(e)))

                def route(r):
                    u = r.request.url
                    if not u.startswith(base):
                        return r.abort()
                    if "recommendations" in u and (".json" in u or "/api/recommendations" in u):
                        return r.fulfill(status=200, content_type="application/json", body=body)
                    return r.continue_()
                page.route("**/*", route)
                page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                page.locator('#bestparlays-body [data-subtab="games"]').first.click(timeout=20000)
                page.wait_for_selector("#bestparlays-body .bp-game-sec .gr-see-b", timeout=20000)
                ours = page.evaluate(READ)
                assert ours["on"] == [] and not any(ours["line"]) and ours["wide"] <= 0 and not ours["small"], ours
                page.locator("#bestparlays-body .bp-game-sec details summary").first.click()     # "Why this parlay" of the first card
                page.locator('#bestparlays-body [data-see-b="high"]').first.click()
                page.wait_for_timeout(500)
                now = page.evaluate(READ)
                assert now["on"] == ["high"] and now["open"] == 1 and now["wide"] <= 0, now
                assert sorted(now["who"]) == sorted(ours["who"]) and now["size"] == ours["size"] and now["rank"] == ours["rank"], (ours, now)
                assert now["who"] != ours["who"], "a call that moves them moves their cards"
                right = [int(x.split("posted. ")[1].split("%")[0]) for x in now["line"]]
                assert [x.split("%")[0] for x in now["line"]] == [str(d) for d in now["dial"]], ("as posted is the card's own number", now)
                for n in set(now["size"]):
                    block = [r for r, s in zip(right, now["size"]) if s == n]
                    assert len(block) < 2 or n == 2 or block == sorted(block, reverse=True), (n, block)
                page.evaluate("renderBestParlays()")                   # the board came again: what was pressed stands
                page.wait_for_function("document.querySelector('#bestparlays-body .bp-game-sec .gr-see-line')", timeout=20000)
                again = page.evaluate(READ)
                assert again["on"] == ["high"] and again["who"] == now["who"] and again["line"] == now["line"], (now, again)
                page.locator('#bestparlays-body [data-see-b="high"]').first.focus()
                page.keyboard.press("Enter")
                page.wait_for_timeout(500)
                back = page.evaluate(READ)
                assert back["who"] == ours["who"] and back["on"] == [] and not any(back["line"]) and back["at"] == "high", (ours, back)
                assert not errors, errors
                if os.environ.get("QB_SHOT"):
                    page.screenshot(path=os.environ["QB_SHOT"])
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_in_a_browser_another_league_chosen_while_the_script_loads_keeps_its_own_clubs():
    """The buttons come with js/report.js. A reader who goes from the NFL to hockey while that file is on its way gets
    hockey's: Chicago is the Blackhawks there and Philadelphia the Flyers, not the Bears and the Eagles."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    body = json.dumps(_board()).replace("NYG", "PHI").replace("WAS", "CHI")       # one board for both leagues: each has these clubs
    srv, port = rendercheck._serve()
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block", bypass_csp=True).new_page()
                errors, base, held = [], f"http://127.0.0.1:{port}/", []
                page.on("pageerror", lambda e: errors.append(str(e)))

                def route(r):
                    u = r.request.url
                    if not u.startswith(base):
                        return r.abort()
                    if "recommendations" in u or "/data/nhl.json" in u:
                        return r.fulfill(status=200, content_type="application/json", body=body)
                    return held.append(r) if "/js/report.js" in u else r.continue_()
                page.route("**/*", route)
                page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                page.locator('#bestparlays-body [data-subtab="games"]').first.click(timeout=20000)
                page.wait_for_selector("#bestparlays-body .bp-game-sec", timeout=20000)
                page.evaluate("document.querySelector('.sport-btn[data-sport=\"nhl\"]').click()")
                page.wait_for_function("(document.querySelector('#bestparlays-body .bp-game-h') || {}).textContent.includes('Flyers')", timeout=20000)
                assert held and not page.query_selector("#bestparlays-body .gr-see-b"), "the script is still on its way"
                for r in held:
                    r.continue_()
                page.wait_for_selector("#bestparlays-body .bp-game-sec .gr-see-b", state="attached", timeout=20000)
                got = page.evaluate("""() => [document.querySelector('#bestparlays-body [data-gr-see]').dataset.grSee.split('|')[0],
                  [...document.querySelectorAll('#bestparlays-body .bp-game-sec .gr-see-b b')].map((b) => b.textContent).join(' / ')]""")
                assert got[0] == "nhl" and "Flyers by" in got[1] and "Blackhawks by" in got[1] and "goals" in got[1], got
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
