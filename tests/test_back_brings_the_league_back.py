"""Back to a page of another league opens it in that league (web/js/app.js withLeague, leagueOfStep; 30 December 2026).

"#game/bos-nyk-1230", "#standings", "#likely": the addresses name no league, the page draws them for the league in force.
Read an NBA game, look at Live, tap NFL, go Back: the address went back to the NBA game and the page looked for it on the
NFL's board, "That game isn’t on the current slate". Back to the NBA's standings showed the NFL's. Every entry of the
browser's history now carries the league it was drawn for, and a step puts that league and its board back before the
router opens the page. A page read again (a reload, a phone that had put it away) opens on its own league too.

A shared pick's page said "That pick is not on tonight’s board" for as long as its board took to come: it says it is
loading (web/js/detail.js renderPropPage).

CONTROL: on the code before, every test but the third fails (no entry has a league; "isn’t on the current slate"; the
NFL's teams under the NBA's standings; "not on tonight’s board" before any board).

    QB_BROWSER_TESTS=1 python3 tests/test_back_brings_the_league_back.py
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
OPEN = {"paywall": False, "account_wall": False, "entitled": True, "analytics": False}


def _node(js):
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _steps(body):
    """The page's own history code on a stand-in browser that keeps its entries; ``said`` is what happened, in order."""
    at = APP.index("var _hashWas = ")
    own = APP[at:APP.index("\n}\n", APP.index('window.addEventListener("popstate", () => { _backNavAt', at)) + 3]
    return _node("""
var _backNavAt = 0, _routerNavAt = 0, _touchedAt = 0, _hashSeenAt = 0, _boardFor = null, _rosterOpen = null;
const said = [], ears = {}, location = { hash: "" };
const SPORT_CODES = ["nfl", "nba", "nhl"];
const SPORT_META = { nfl: { api: "/api/nfl" }, nba: { api: "/api/nba" }, nhl: { api: "/api/nhl" } };
const state = { sport: "nba", view: "game", data: { who: "nba" } };
const kept = { nba: { data: { who: "nba" }, builtAt: 7 } }, light = { nhl: { data: { who: "nhl", light: true }, builtAt: 9 } };
const boardMemGet = (m) => Object.entries(kept).filter(([s]) => SPORT_META[s] === m).map(([, v]) => v)[0] || null;
const lightMemGet = (m) => Object.entries(light).filter(([s]) => SPORT_META[s] === m).map(([, v]) => v)[0] || null;
const rosterClear = () => {}, sheetsDown = () => {};
const whose = () => (state.data ? state.data.who : "none");
const applySport = () => said.push(`league ${state.sport}${typeof _leagueStep === "undefined" || _leagueStep ? "" : ", free to leave the page"}`);
const renderAll = () => said.push(`drawn from ${whose()}`), load = (quiet) => said.push(`asked for ${state.sport}${quiet ? ", quietly" : ""}`);
const entries = [{ st: null, hash: "" }]; let on = 0;
const cut = (u) => { const s = String(u == null ? location.hash : u); return s.includes("#") ? s.slice(s.indexOf("#")) : ""; };
const history = { get state() { return entries[on].st; },
  pushState(st, t, u) { entries.splice(on + 1, 99, { st, hash: cut(u) }); on += 1; location.hash = entries[on].hash; },
  replaceState(st, t, u) { entries[on] = { st, hash: cut(u) }; location.hash = entries[on].hash; } };
class HashChangeEvent { constructor(type) { this.type = type; } }
const window = { addEventListener: (k, fn) => (ears[k] = ears[k] || []).push(fn), dispatchEvent: (e) => (ears[e.type] || []).forEach((fn) => fn(e)) };
""" + own + """
window.addEventListener("hashchange", () => { _hashSeenAt = Date.now(); said.push(`router ${location.hash} in ${state.sport} with ${whose()}`); });
const step = (n) => { const was = location.hash; on += n; location.hash = entries[on].hash; window.dispatchEvent({ type: "popstate" });
  if (location.hash !== was) window.dispatchEvent({ type: "hashchange" }); };
const link = (h) => { entries.splice(on + 1, 99, { st: null, hash: h }); on += 1; location.hash = h; window.dispatchEvent({ type: "hashchange" }); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const leagues = () => entries.map((e) => (e.st || {}).lg || "none");
(async () => { const out = {};
""" + body + """
  console.log(JSON.stringify(out));
})();
""")


def test_every_entry_carries_the_league_it_was_drawn_for():
    got = _steps("""
  history.replaceState({ view: "recommended" }, "", "#recommended");
  history.pushState({ view: "game" }, "", "#game/bos-nyk-1230");
  history.pushState({ view: "live" }, "", "#live");
  state.sport = "nfl"; history.replaceState(null, "", "/?sport=nfl#live");           // the league button's
  out.leagues = leagues();
  // A door into another league: the league is changed first, then the page being left is told how it looked.
  state.sport = "nhl"; history.replaceState(Object.assign({}, history.state, { here: { y: 400 } }), "");
  history.pushState({ view: "prop" }, "", "#pick/connor-mcdavid-shots");
  out.after = leagues(); out.here = entries[2].st.here;
""")
    if got is not None:
        assert got["leagues"] == ["nba", "nba", "nfl"], got
        assert got["after"] == ["nba", "nba", "nfl", "nhl"], got
        assert got["here"] == {"y": 400}, got


def test_a_step_puts_the_league_and_its_board_back_before_the_page_opens():
    got = _steps("""
  history.replaceState({}, "", "#recommended"); history.pushState({}, "", "#game/bos-nyk-1230"); history.pushState({}, "", "#live");
  state.sport = "nfl"; state.data = { who: "nfl" }; _boardFor = "/api/nfl"; history.replaceState(null, "", "/?sport=nfl#live");
  step(-1); await wait(120); out.back = said.splice(0); out.has = [state.sport, whose(), _boardFor, state.builtAt, state.lightBoard];
  step(1); await wait(120); out.forward = said.splice(0); out.none = [state.sport, whose(), _boardFor];
  state.sport = "nhl"; history.pushState({}, "", "#standings"); state.sport = "nfl"; history.pushState({}, "", "#race");
  step(-1); await wait(120); out.light = said.splice(0); out.lightHas = [whose(), state.lightBoard];
""")
    if got is not None:
        assert got["back"] == ["league nba", "router #game/bos-nyk-1230 in nba with nba", "drawn from nba", "asked for nba, quietly"], got["back"]
        assert got["has"] == ["nba", "nba", "/api/nba", 7, False], got["has"]
        # A league whose board is not in memory: the page opens with none (it says it is loading), never with the NBA's.
        assert got["forward"] == ["league nfl", "router #live in nfl with none", "drawn from none", "asked for nfl"], got["forward"]
        assert got["none"] == ["nfl", "none", "/api/nfl"], got["none"]
        assert got["light"][1] == "router #standings in nhl with nhl" and got["lightHas"] == ["nhl", True], got


def test_a_step_within_a_league_asks_for_nothing():
    got = _steps("""
  history.replaceState({}, "", "#recommended"); history.pushState({}, "", "#standings");
  step(-1); await wait(120); step(1); await wait(120); out.said = said.splice(0);
""")
    if got is not None:
        assert got["said"] == ["router #recommended in nba with nba", "router #standings in nba with nba"], got


def test_a_page_a_link_opened_is_told_its_league_once_the_router_has_read_it():
    got = _steps("""
  history.replaceState({}, "", "#recommended");
  window.addEventListener("hashchange", () => { if (location.hash.startsWith("#game/nhl/")) state.sport = "nhl"; });     // the router's own reading
  link("#standings"); await wait(30); link("#game/nhl/bos-nyr-1230"); await wait(30);
  out.leagues = leagues();
""")
    if got is not None:
        assert got["leagues"] == ["nba", "nba", "nhl"], got


def test_a_page_read_again_opens_on_its_own_league():
    i = APP.index("function startSport(")
    fn = APP[i:APP.index("\n}\n", i) + 3]
    got = _node("""
const localStorage = { getItem: () => "nfl" };
let location = { search: "" }, history = { state: { lg: "nba" } };
""" + fn + """
const out = [startSport()];
location = { search: "?sport=nhl" }; out.push(startSport());                       // the address names one: that one
location = { search: "" }; history = { state: null }; out.push(startSport());      // a new visit: the league last used
history = { state: { lg: "curling" } }; out.push(startSport());
console.log(JSON.stringify(out));
""")
    if got is not None:
        assert got == ["nba", "nhl", "nfl", "nfl"], got


def _until(page, js, tries=120):
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.wait_for_timeout(60)
    raise AssertionError(f"never: {js} ({page.evaluate('[state.sport, state.view, location.hash]')}: "
                         f"{page.evaluate('document.querySelector(`.view.active`).innerText')[:200]!r})")


def _board(sport, away, home, now):
    game = {"game_id": f"{away}@{home}", "away": away, "home": home, "date": now.date().isoformat(),
            "kickoff": (now + dt.timedelta(hours=5)).isoformat(), "live": {"state": "scheduled"}}
    return {"sport": sport, "status": "ok", "generated_at": now.isoformat(), "date": now.date().isoformat(), "games": [game],
            "recommendations": [], "game_bets": [], "most_likely": []}


def _teams(*names):
    return {"status": "ok", "team_count": len(names), "groups": [{"name": "East", "teams": [
        {"team": n, "name": n, "w": 10, "l": 5, "record": "10-5", "pct": .667} for n in names]}], "playoffs": {}}


def test_in_a_browser_back_opens_the_game_and_the_standings_of_the_league_they_were_read_in():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    now = dt.datetime.now().astimezone()
    files = {"api/recommendations": _board("nfl", "NYG", "DET", now), "api/nba/recommendations": _board("nba", "BOS", "NYK", now),
             "data/standings_nba.json": _teams("BOS", "NYK"), "data/standings_nfl.json": _teams("DET", "NYG"), "api/billing/status": OPEN}
    srv, port = rendercheck._serve()
    home = f"http://127.0.0.1:{port}/"
    slow, errors = [], []

    def answer(route):
        path = route.request.url.split("?")[0].split("/", 3)[-1]
        if slow and path.endswith("recommendations"):
            slow.append(route)                                    # its board is on the way
            return None
        if path in files:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(files[path]))
        return route.fulfill(status=404, body="")

    def visit(b, address):
        cx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
        cx.add_init_script("try{for(const k of ['qb-seen-intro','qb_intro_v1','qb.tour'])localStorage.setItem(k,'1')}catch(e){}")
        page = cx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route(lambda u: not u.startswith(home), lambda r: r.abort())
        page.route("**/data/**", answer)
        page.route("**/api/**", answer)
        page.goto(home + address, wait_until="load")
        return page
    tab = "document.querySelector('.tabbar [data-view=\"%s\"]').click()"
    league = "document.querySelector('.sportbar-in .sport-btn[data-sport=\"%s\"]').click()"
    lit = "document.documentElement.dataset.league"
    said = "document.querySelector('.view.active').innerText"
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            page = visit(b, "?sport=nba")
            _until(page, "state.data && (state.data.games || []).length === 1 && typeof renderStandings === 'function'")
            page.wait_for_timeout(1700)                           # a page's first steps replace the entry it came in on (app.js openedByTap)
            page.evaluate("openGame('bos-nyk-' + String(state.data.games[0].date).slice(5, 7) + String(state.data.games[0].date).slice(8, 10))")
            _until(page, "state.view === 'game' && !!document.querySelector('#game-body .gp-wrap, #game-body .gp-head, #game-body h1, #game-body [class*=gp-]')")
            first = page.evaluate(said)
            assert "isn’t on the current slate" not in first and "Loading" not in first, first[:300]
            address = page.evaluate("location.hash")
            page.wait_for_timeout(1600)
            page.evaluate(tab % "live")
            _until(page, "state.view === 'live'")
            page.evaluate(league % "nfl")
            _until(page, "state.sport === 'nfl' && state.data && state.data.sport === 'nfl'")
            page.go_back()
            _until(page, "state.view === 'game' && state.sport === 'nba'")
            page.wait_for_timeout(300)
            words = page.evaluate(said)
            assert page.evaluate("location.hash") == address and page.evaluate(lit) == "nba", page.evaluate("[location.hash, state.sport]")
            assert "isn’t on the current slate" not in words and "Loading" not in words, words[:300]
            page.go_forward()
            _until(page, "state.view === 'live' && state.sport === 'nfl' && state.data && state.data.sport === 'nfl'")
            assert page.evaluate(lit) == "nfl"
            page.context.close()
            # The standings of a link that names a league, left for another league and come back to.
            page = visit(b, "?sport=nba#standings")
            _until(page, "state.view === 'standings' && /BOS|Celtics/.test(document.getElementById('view-standings').innerText)")
            page.wait_for_timeout(1700)
            page.evaluate(tab % "live")
            _until(page, "state.view === 'live'")
            page.evaluate(league % "nfl")
            _until(page, "state.sport === 'nfl' && state.data && state.data.sport === 'nfl'")
            page.go_back()
            _until(page, "state.view === 'standings' && state.sport === 'nba' && /BOS|Celtics/.test(document.getElementById('view-standings').innerText)")
            assert not page.evaluate("/DET|Lions/.test(document.getElementById('view-standings').innerText)")
            page.context.close()
            # A shared pick, its board still on the way: it is loading. Then the board is in, and it is not on it.
            slow.append(None)
            page = visit(b, "?sport=nfl#pick/malik-nabers-receptions")
            _until(page, "state.view === 'prop'")
            page.wait_for_timeout(400)
            assert "Loading this pick" in page.evaluate(said) and "not on tonight" not in page.evaluate(said), page.evaluate(said)[:200]
            held, slow[:] = [r for r in slow if r], []
            assert held, "nobody asked for the board"
            for r in held:
                r.fulfill(status=200, content_type="application/json", body=json.dumps(files["api/recommendations"]))
            _until(page, "/not on tonight/.test(document.querySelector('.view.active').innerText)")
            page.context.close()
            b.close()
        assert not errors, errors
    finally:
        srv.shutdown()


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("  ok ", name)
    print(f"\n{n} tests passed.")
