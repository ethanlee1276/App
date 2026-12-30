"""The menu's Game Lines never lands on nothing.

30 December 2026: the Dashboard has the Game bets tab only when the board has a moneyline, spread or total as a bet. On a
night without one, a tap on the menu's Game Lines (or on its row of the Features page) opened the Dashboard's first tab and
said nothing. A tap that did find the tab opened it under the games, off the first screen of a phone. A free account saw a lock
on the row and was led to its own Home, when every other locked row opens the plans. A phone still loading the board was given
up on after 1.3 seconds. Now a tap lands on the room, which says so when there is no bet, and a locked row opens the plans.
CONTROL: on the page before (git show 83baa930:web/js/app.js) all six walks of the browser half fail, and eight broken versions
of the new code are caught by the plain half.

Run directly: `python3 tests/test_the_menus_game_lines_never_lands_on_nothing.py` (QB_BROWSER_TESTS=1 for the browser)
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
QUIET = "No moneyline, spread or total is a bet right now."
BET = {"recommended": True, "bet_type": "moneyline", "market": "moneyline", "pick": "BOS", "team": "BOS", "home": "ATL", "away": "BOS",
       "book": "fanduel", "odds": -122, "win_prob": 0.58, "edge": 0.05, "confidence": 8.0, "grade": "A", "stake_units": 1.0,
       "pick_label": "BOS to win", "matchup": "BOS @ ATL"}


def _fn(head):
    i = APP.index("\n" + head) + 1
    return APP[i:APP.index("\n}\n", i) + 3]


def _room(**state):
    """The room as renderGameBets leaves it: [the heading's display, the words, what askGameBets answered]."""
    node = shutil.which("node")
    if not node:
        return None
    js = """
const els = { 'gamebets-title': { style: { display: 'none' } }, gamebets: { innerHTML: '', querySelectorAll: () => [] } };
const document = { getElementById: (id) => els[id] };
const state = Object.assign({ sport: 'nba', view: 'recommended', minConf: 0, minEdge: 0, maxJuice: -500, data: { game_bets: [], games: [] } }, %s);
const panelEmpty = (t) => '<p>' + t + '</p>', gameBetCard = (r) => '[' + r.pick + ']', fillMeters = () => {}, revealChildren = () => {};
let grouped = 0; const groupRecommended = () => { grouped++; };
%s
renderGameBets(); const before = [els['gamebets-title'].style.display, els.gamebets.innerHTML];
const said = askGameBets(), again = askGameBets();
console.log(JSON.stringify({ before, said, again, grouped, after: [els['gamebets-title'].style.display, els.gamebets.innerHTML] }));
""" % (json.dumps(state), "\n".join([_fn("function passesGameBet("), APP[APP.index("\nconst GAMEBET_GROUPS = ["):APP.index("];", APP.index("\nconst GAMEBET_GROUPS = [")) + 2],
                                     _fn("function askGameBets("), _fn("function renderGameBets(")]))
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def test_asked_for_by_name_the_room_says_there_is_no_bet():
    g = _room(data={"game_bets": [], "games": [{}, {}]})
    if g is None:
        return print("      (skipped: no node)")
    assert g["before"] == ["none", ""], "nobody asked: the Dashboard keeps no empty room"
    assert g["said"] is True and g["again"] is False and g["grouped"] == 1, g
    assert g["after"] == ["", f"<p>{QUIET} Every game’s own lines are on its card above.</p>"], g
    assert _room()["after"][1] == f"<p>{QUIET}</p>", "no games on the board: no word about their cards"
    assert _room(gbAsked="nhl")["before"] == ["none", ""], "asked for in hockey, the NBA's Dashboard keeps no empty room"
    passed = _room(data={"game_bets": [dict(BET, grade="Pass")], "games": [{}]})
    assert QUIET in passed["after"][1], "a row that did not make it is not a bet"


def test_a_board_with_a_bet_shows_it_and_never_the_quiet_words():
    g = _room(data={"game_bets": [BET], "games": [{}]})
    if g is None:
        return print("      (skipped: no node)")
    assert "[BOS]" in g["before"][1] and g["before"][0] == "" and QUIET not in g["after"][1], g


def test_a_board_still_on_its_way_says_nothing_yet():
    for held in ({"data": None}, {"lightBoard": True}, {"data": {"unread": True, "games": []}}, {"view": "likely"}):
        if held.get("data", 1) is None:
            assert "|| !d ||" in _fn("function askGameBets("), "no board at all is no answer"
            continue
        g = _room(**held)
        if g is None:
            return print("      (skipped: no node)")
        assert g["said"] is False and g["after"] == ["none", ""], (held, g)


def test_a_locked_row_opens_the_plans_and_a_slow_board_is_waited_for():
    i = APP.index('document.querySelectorAll(".sb-subtab").forEach((b) =>')
    body = APP[i:APP.index("// Collapsible groups", i)]
    lock = body.index("if (wallBlocked(b.dataset.subtab)) {")
    assert "return switchView(b.dataset.subtab, true);" in body[lock:lock + 160] and lock < body.index('switchView("recommended", true)')
    assert "(state.data && !state.lightBoard ? 8 : 80)" in body
    assert 'else if (b.dataset.subtab === "gamebets" && askGameBets()) open();' in body


def _walk(page_of, board, *, member=True, slow=0, phone=True):
    """A tap on the Features page's Game Lines row: where the reader stands three seconds later."""
    import rendercheck as RC
    ctx = page_of.new_context(viewport={"width": 390 if phone else 1440, "height": 844 if phone else 900}, is_mobile=phone,
                              has_touch=phone, service_workers="block")
    g = ctx.new_page()
    g.add_init_script(RC.SWEEP_INIT)
    who = RC.SWEEP_MEMBER if member else {"paywall": True, "account_wall": True, "signed_in": True, "entitled": False, "email": "reader@example.com"}

    def answer(r):
        p = r.request.url.split("?")[0].split("/", 3)[-1]
        if "127.0.0.1" not in r.request.url:
            return r.abort()
        if p.startswith("api/billing/status"):
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(who))
        if p in ("api/nba/recommendations", "data/nba.json", "api/board/nba"):
            if slow:
                g.wait_for_timeout(slow)
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(board))
        return r.fulfill(status=404, body="") if p.startswith(("api/", "data/")) else r.continue_()
    g.route("**/*", answer)
    g.goto(f"http://127.0.0.1:{_walk.port}/?sport=nba#features", wait_until="load")
    g.wait_for_selector("[data-fttab]", timeout=20000)
    g.wait_for_timeout(400)
    row = g.locator('[data-fttab="gamebets"]').first
    row.scroll_into_view_if_needed()
    row.tap() if phone else row.click()
    g.wait_for_timeout(3000 + 2 * slow)
    got = g.evaluate("""() => { const v = document.querySelector('.view.active'), e = document.getElementById('gamebets'), b = e.getBoundingClientRect();
      return { view: v.id, seen: e.getClientRects().length > 0 && b.top >= 0 && b.top < innerHeight - 60, words: e.innerText.replace(/\\s+/g, ' ').trim() }; }""")
    ctx.close()
    return got


def test_in_a_browser_the_tap_lands_on_the_room():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return print("      (skipped: set QB_BROWSER_TESTS=1)")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("      (skipped: no Playwright)")
    import _sweep_boards as SB
    import rendercheck as RC
    srv, _walk.port = RC._serve()
    bad = []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=["--no-sandbox"])
            none = dict(SB.nba(), game_bets=[])
            one = dict(SB.nba(), game_bets=[BET])
            for phone in (True, False):
                g = _walk(br, none, phone=phone)
                if not (g["view"] == "view-recommended" and g["seen"] and QUIET in g["words"]):
                    bad.append(("a night without one", "phone" if phone else "computer", g))
                g = _walk(br, one, phone=phone)
                if not (g["view"] == "view-recommended" and g["seen"] and g["words"] and QUIET not in g["words"]):
                    bad.append(("a night with one", "phone" if phone else "computer", g))
            g = _walk(br, none, slow=2500)
            if not (g["seen"] and QUIET in g["words"]):
                bad.append(("a slow phone", g))
            g = _walk(br, none, member=False)
            if g["view"] != "view-paywall":
                bad.append(("a free account", g))
            br.close()
    finally:
        srv.shutdown()
    assert not bad, bad


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
