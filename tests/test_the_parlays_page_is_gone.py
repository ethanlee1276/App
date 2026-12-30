"""The Parlays page is gone from every league; the game report picks and parlays replace it.

Ethan, 2026-11-16, circling Parlays in the menu: "Also get rid of these
parlays and the parlay page for all sports since we have replaced it with the
game report picks and parlays".

What the page showed lives on, or goes, like this:

* each game's three-leg parlays and scorer pairs (engine/gameparlays) stay:
  on each game's report and on the Report Picks page, graded on the Record
  page under "The Game Report Picks and Parlays";
* the Edge and Most Likely two-leg tickets (engine/twoleg) are no longer
  built: no board carries `two_leg`, nothing new is journaled, and their
  record stays on the Record page, marked retired;
* an old #parlays link opens Report Picks (the Best Parlays page since 21
  November), and Ask answers "parlays" from each game's report parlays.

Run directly: `python3 tests/test_the_parlays_page_is_gone.py`
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())


def _read(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


HTML = _read("web", "index.html")
APP = _read("web", "js", "app.js")


def _block(start, end="];"):
    i = APP.index(start)
    return APP[i:APP.index(end, i)]


def test_no_menu_has_a_door_to_it():
    assert 'data-view="parlays"' not in HTML and 'id="parlays-tab"' not in HTML, "the sidebar button"
    assert 'id="view-parlays"' not in HTML and 'id="parlays-body"' not in HTML, "the page itself"
    assert '"view:parlays"' not in _block("const MORE_GROUPS = ["), "the phone's More sheet"
    more = _read("web", "js", "more.js")
    assert '"parlays"],' not in more, "the Features page's entry"


def test_every_list_of_pages_forgot_it():
    for start in ("const VIEW_ORDER = [", "const BOARD_VIEWS = [", "const SWIPE_VIEWS = [",
                  "const OFFSCREEN_PAGES = ["):
        # Quoted: the old page's name, not Best Parlays' ("bestparlays", 21 November).
        assert '"parlays"' not in _block(start), start
    assert '"parlays"' not in _block("const EMPTY_DOOR_VIEWS = new Set([", "]);")
    assert '"parlays"' not in _block("const HIDDEN_VIEWS = {", "};")
    # A key of its own, not Best Parlays' ("bestparlays:", 21 November).
    import re
    assert not re.search(r"(?<![a-z])parlays:", _block("const HIDDEN_WHY = {", "};"))
    for gone in ("function renderParlayPage(", "function fillGameParlays(", "const TL_POOLS", "function tlTicketHTML(",
                 'if (name === "parlays")'):
        assert gone not in APP, gone
    report = _read("web", "js", "report.js")
    assert "function gameParlays(" not in report and "function gameParlaysRecord(" not in report
    # The report's own tickets and, since 20 November, the same tickets followed live (liveTickets, liveGame).
    # parlayBet since 21 November: the Best Parlays page's cards wear the report's Bet it button. liveLeague since
    # 7 December: the Live tab's report panel draws one league's games, every bet in each. liveSgpx since 9 December:
    # the Live tab's SGPX parlays, their own panel.
    assert ("window.QBReport = { html, block, toText, teaser, gameTickets, slipCombine, liveTickets, liveGame, "
            "liveLeague, livePanel, liveSgpx,\n    parlayBet };" in report)
    assert ".tl-card" not in _read("web", "css", "styles.css")


def test_an_old_link_opens_the_best_parlays():
    """A bookmark or a shared #parlays opens the page that carries every game's
    parlays, and the address says so, on a cold load and on a click alike: Report
    Picks until 21 November 2026, the ranked Best Parlays page since (Ethan: "takes
    the best two leg and three leg parlays for each sport and ranks them")."""
    assert 'const MOVED_VIEWS = { parlays: "bestparlays", overunder: "props" };' in APP
    assert APP.count('const h = movedView((location.hash || "").replace("#", ""));') == 2, "both routers ask"
    fn = APP[APP.index("function movedView(h) {"):APP.index("function initialView() {")]
    assert 'history.replaceState(history.state, "", `#${to}`)' in fn


def test_no_board_builds_two_leg_tickets_but_each_game_keeps_its_parlays():
    from engine import parlays as P
    import inspect
    for sport in ("nfl", "cfb", "nba", "cbb", "mlb", "nhl", "wnba"):
        board = {"recommendations": [], "most_likely": [], "date": "2026-11-16"}
        P.attach(board, sport, state="normal")
        assert "two_leg" not in board, sport
    src = inspect.getsource(P.attach)
    assert "gameparlays.attach(slate, sport)" in src, "each game's parlays still hang on every board"


def test_the_journal_and_the_record_keep_what_they_made():
    """No board carries `two_leg`, so nothing new is journaled; the journal
    still reads one if an old board on disk carries it; the Record page let
    their history go on 2026-11-16."""
    from engine import parlayledger
    src = _read("engine", "parlayledger.py")
    assert 'tl = board.get("two_leg")' in src and "log_twoleg(conn, tl, sport" in src
    assert callable(parlayledger.log_twoleg)
    # The Record page's retired heading went too (2026-11-16; Ethan: "retire the 2 leg parlays record and
    # shit"): the journal keeps every ticket, the page draws each game report's parlays.
    rec = _read("web", "js", "record.js")
    assert "Two-leg parlays — retired" not in rec and "recTwoLegSection" not in rec


def test_ask_answers_parlays_from_each_games_report():
    from engine import askbot
    boards = {"nba": {"game_parlays": {"games": [{"game": "IND @ PHI", "home": "PHI", "away": "IND",
        "threes": [{"joint": 0.33, "legs": [{"player": "Tyrese Maxey", "side": "Over", "line": 24.5,
                                             "market": "points", "odds": -110}]}], "scorers": []}]},
                      "two_leg": {"edge": {"tickets": [{"joint": 0.9, "legs": [{"player": "Old Ticket"}]}]}}}}
    got = askbot.our_picks(boards, kind="parlays", sport="nba")
    assert got["count"] == 1 and got["rows"][0]["game"] == "IND @ PHI", got
    assert got["rows"][0]["legs"] == ["Tyrese Maxey Over 24.5 points (-110)"], got
    assert "playable" not in got["rows"][0] and "game_started" not in got["rows"][0], "said only when so"
    # What Report Picks leaves out of the likeliest tickets (ZM) is said to Ask too, so its answer leaves it out:
    # a ticket its own card says to pass on, and a game already under way (its tickets kept from the start).
    leg = {"player": "Joel Embiid", "side": "Over", "line": 9.5, "market": "rebounds", "odds": -120}
    boards["nba"]["game_parlays"]["games"] += [
        {"game": "BOS @ NYK", "home": "NYK", "away": "BOS", "twos": [{"joint": 0.61, "legs": [leg], "playable": False}]},
        {"game": "LAL @ GSW", "home": "GSW", "away": "LAL", "kept": True, "twos": [{"joint": 0.58, "legs": [leg]}]}]
    rows = askbot.our_picks(boards, kind="parlays", sport="nba")["rows"]
    assert [r["game"] for r in rows] == ["BOS @ NYK", "IND @ PHI", "LAL @ GSW"], \
        "likeliest first, a game already under way last (the Parlays page's order, 30 December 2026)"
    assert rows[0]["playable"] is False and "game_started" not in rows[0]
    assert rows[2]["game_started"] is True and "playable" not in rows[2]
    assert "playable false is a ticket its own card says to pass on" in " ".join(
        t["description"] for t in askbot.TOOLS if t["name"] == "our_picks")


def _browser(run):
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return None
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return None
    import rendercheck
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                return run(browser, port)
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_in_a_browser_the_menu_has_no_parlays_and_an_old_link_lands_on_the_best_parlays():
    leg = lambda who, m, line, p: {"player": who, "team": "BUF", "market": m, "side": "Over", "line": line,  # noqa: E731
                                   "odds": -115, "p": p}
    board = {"sport": "nfl", "date": "2026-11-16", "recommendations": [], "most_likely": [],
             "games": [{"home": "BUF", "away": "LAC", "date": "2026-11-16", "kickoff": "13:00"}],
             "game_parlays": {"games": [{"game": "LAC @ BUF", "home": "BUF", "away": "LAC", "threes": [
                 {"joint": 0.3, "independent": 0.25, "fair_words": "+233", "take_words": "+270", "class": "pop", "legs": [
                     leg("Josh Allen", "pass_yds", 249.5, 0.6), leg("James Cook", "rush_yds", 59.5, 0.62),
                     leg("Dalton Kincaid", "receptions", 3.5, 0.66)]}], "scorers": []}],
                 # The ranking the build puts on it (engine/gameparlays.rank_parlays), since 21 November.
                 "ranked": {"twos": [], "threes": [{"game": "LAC@BUF", "i": 0, "tier": "strong", "against": ["book"],
                                                    "joint": 0.3, "rank": 1}],
                            "scorers": [], "left_off": {"gone": 0, "started": 0}}}}

    def run(browser, port):
        ctx = browser.new_context(viewport={"width": 412, "height": 823}, is_mobile=True, has_touch=True,
                                  device_scale_factor=1, service_workers="block")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        local = f"http://127.0.0.1:{port}/"
        page.route(lambda u: not u.startswith(local), lambda r: r.abort())
        for pat in ("**/api/recommendations*", "**/data/recommendations*"):
            page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(board)))
        page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}"
                             "catch(e){}")
        page.goto(f"{local}index.html?sport=nfl#parlays", wait_until="load")
        page.wait_for_function("() => typeof state !== 'undefined' && state.view === 'bestparlays'", timeout=30000)
        page.wait_for_selector("#view-bestparlays .bp-card", timeout=30000)
        out = {"hash": page.evaluate("location.hash"),
               "menu": page.evaluate("[...document.querySelectorAll('.nav-btn')].map((b) => b.textContent.trim())"),
               "views": page.evaluate("[...document.querySelectorAll('.nav-btn')].map((b) => b.dataset.view)"),
               "game": page.inner_text("#view-bestparlays .bp-card .bp-game")}
        # And a click on an old link inside the app, not only a cold load.
        page.evaluate("location.hash = '#recommended'")
        page.wait_for_function("() => state.view === 'recommended'", timeout=10000)
        page.evaluate("location.hash = '#parlays'")
        page.wait_for_function("() => state.view === 'bestparlays'", timeout=10000)
        out["hash2"] = page.evaluate("location.hash")
        out["errors"] = errors
        ctx.close()
        return out
    got = _browser(run)
    if got is None:
        return
    assert got["hash"] == "#bestparlays" and got["hash2"] == "#bestparlays", got
    # The ranked page is called "Parlays" from 14 December 2026 (the owner, asked whether "Best Parlays" should be
    # renamed to just "Parlays": "yes to anything else"), so the page that left on 16 November is read gone by its
    # view, not by the label the ranked page now wears.
    assert "parlays" not in got["views"] and "bestparlays" in got["views"], got["views"]
    assert "Report Picks" in got["menu"] and "Parlays" in got["menu"] and "Best Parlays" not in got["menu"], got["menu"]
    assert "BUF" in got["game"] or "Bills" in got["game"], got["game"]
    assert not got["errors"], got["errors"]


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  ok  {name}")
            except Exception as exc:                                  # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    if fails:
        print(f"\n{fails} failed")
        sys.exit(1)
    print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
