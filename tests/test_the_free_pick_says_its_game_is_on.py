"""The Pick of the Day page and the Simplified View know the pick's game is on, and offer no "Bet it" through it.

29 December 2026, 7:43 PM Eastern, Chicago at Atlanta in its second quarter: both free pages still drew "Bet it" beside the
NBA's Pick of the Day. The card gives the button up when a scoreboard says the game is on or the pick's own start has
passed (app.js potdPhase), but neither page read a scoreboard, only the Live tab's own read was looked at, and a
basketball pick carries no start. Now both read the scoreboards themselves, every read the page has made counts, and
while the page stays open only the line with the score is drawn again.

    python3 tests/test_the_free_pick_says_its_game_is_on.py
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
JS = ROOT / "web" / "js"
APP, POTD, SIMPLE = ((JS / n).read_text(encoding="utf-8") for n in ("app.js", "potd.js", "simple.js"))

#: As the free file had it: no start on the pick.
PICK = {"kind": "prop", "player": "Nickeil Alexander-Walker", "team": "ATL", "opponent": "CHI", "market": "ast", "market_label": "Assists", "side": "over",
        "line": 2.5, "book": "DraftKings", "odds": -210, "game_date": "", "kickoff": "", "below_bar": ""}
TOP = {"date": "2026-12-29", "generated_at": "2026-12-30T00:43:09Z", "sport": "nba", "pick": dict(PICK, sport="nba"), "verdict": {"call": "bet"},
       "runners_up": [], "leagues": {"nba": {"sport": "nba", "date": "2026-12-29", "pick": PICK, "verdict": {"call": "bet", "stake": 1.0}}}}


def _fn(src, name):
    m = re.search(rf"^(?:async )?function {name}\(", src, re.M)
    return src[m.start():src.index("\n}\n", m.start()) + 3] if m else ""


def _node(js):
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _game(away, home, period="Q2", state="live"):
    return {"away": "CHI", "home": "ATL", "live": {"state": state, "away_score": away, "home_score": home, "period": period}}


#: What both pages stand on: the page's reads of the scoreboards, and the card's own rule and line, the real ones.
BASE = f"""const state = {{ sport: "nba", view: "potd", data: {{}} }};
let _pbpStrip = {{ at: 0, league: "", games: [] }}, _liveAll = {{ at: 0, all: [] }}, _deckFast = {{ at: 0, games: [] }}, _tipRead = {{ at: 0, league: "", games: [] }};
const escapeHtml = (s) => String(s == null ? "" : s), escapeAttr = escapeHtml, teamNameIn = (s, a) => ({{ CHI: "Bulls", ATL: "Hawks" }})[a] || a;
const liveTrackerRows = (r) => r, tzTime = () => "7:00 PM", betItHTML = () => "[BET IT]";
const POTD_GAME_MS = 4 * 3600 * 1000;
let localStorage = {{ getItem: () => null }};
const SPOIL_KEY = "qb_spoil_v1";
{_fn(APP, "zonedInstant")}{_fn(APP, "gameStartMs")}{_fn(APP, "fastReads")}{_fn(APP, "spoiledG")}{_fn(APP, "potdPhase")}{_fn(APP, "potdStarted")}{_fn(APP, "potdClockWords")}{_fn(APP, "liveSaid")}{_fn(APP, "potdInPlayHTML")}
let score = {json.dumps(_game(31, 25))}, reads = 0;
const fetchFastLiveAll = async () => {{ reads++; _deckFast = {{ at: Date.now() + reads, games: [{{ sport: "nba", g: score }}] }}; }};
// Enough of a page to draw on: its html, how often it was drawn whole, and the parts these pages look for.
const host = {{ html: "", drawn: 0, get firstElementChild() {{ return this.html ? {{}} : null; }}, get innerHTML() {{ return this.html; }},
  set innerHTML(h) {{ this.html = h; this.drawn++; }}, querySelector(q) {{ return this.querySelectorAll(q)[0] || null; }},
  querySelectorAll(q) {{
    const find = (re) => [...this.html.matchAll(re)].map((m) => ({{ outerHTML: m[0], replaceWith: (t) => {{ this.html = this.html.replace(m[0], t.html); }} }}));
    return q.startsWith(".potd-inplay") ? find(/<p class="potd-inplay[\\s\\S]*?<\\/p>/g).filter((e) => !q.includes(":not(.done)") || !e.outerHTML.includes("potd-inplay done"))
      : q === ".pd-card" ? find(/<article class="card pd-card/g) : []; }} }};
const document = {{ hidden: false, getElementById: (id) => (id === "potd-body" ? host : null),
  createElement: () => ({{ set innerHTML(h) {{ this.html = h; }}, get innerHTML() {{ return this.html; }}, get content() {{ return this; }} }}) }};
"""


def test_any_scoreboard_the_page_has_read_says_the_game_is_on_the_newest_first():
    at = lambda sets, say="state": _node(BASE + f"""{sets}
      const ph = potdPhase({json.dumps(PICK)}, null, "nba"); console.log(JSON.stringify([ph.state, ph.game && ph.game.live.away_score]));""")
    on = json.dumps([{"sport": "nba", "g": _game(31, 25)}])
    assert at("") == ["", None], "nothing read, and no start of its own: nothing says so"
    assert at(f"_deckFast = {{ at: 5, games: {on} }};") == ["live", 31]
    assert at(f"_pbpStrip = {{ at: 5, league: 'nba', games: [{json.dumps(_game(31, 25))}] }};") == ["live", 31]
    old = json.dumps([{"sport": "nba", "g": _game(116, 121, "Q4")}])
    done = json.dumps([{"sport": "nba", "g": _game(118, 121, "Final", "final")}])
    assert at(f"_liveAll = {{ at: 5, all: {old} }}; _deckFast = {{ at: 9, games: {done} }};") == ["final", 118]
    assert at(f"_liveAll = {{ at: 9, all: {done} }}; _deckFast = {{ at: 5, games: {old} }};") == ["final", 118]


def test_overtime_and_the_shootout_go_by_name():
    """The files say P4 and P5; Nashville at Tampa Bay on 29 December 2026 went through both (4-4, then 5-4 in the shootout)."""
    say = lambda per, clock: _node(BASE + f"""_deckFast = {{ at: 5, games: [{{ sport: "nba", g: {json.dumps(_game(4, 4, per))} }}] }};
      _deckFast.games[0].g.live.clock = {json.dumps(clock)};
      console.log(JSON.stringify(potdInPlayHTML({json.dumps(PICK)}, null, "nba")));""")
    for per, clock, want in (("P3", "0:59", "P3"), ("P4", "4:50", "OT"), ("P5", "0:00", "SO"), ("P5", "11:02", "2OT"), ("Q2", "3:00", "Q2")):
        got = say(per, clock)
        assert f"Bulls 4–4 Hawks · {want}</p>" in got, (per, clock, got)


def test_last_nights_final_of_the_same_two_clubs_is_not_todays_picks_game():
    """The scoreboards turn over in the morning: the NBA's still held the evening before at 7:25 AM Eastern on 24 December 2026.
    The same two clubs meet on two days running 7 times in the NBA's 2026-27 season and 9 to 11 times in a hockey one."""
    got = _node(BASE + f"""
    const at = (t) => ({{ sport: "nba", g: {{ ...{json.dumps(_game(118, 121, "Final", "final"))}, live: {{ state: "final", away_score: 118, home_score: 121, start_time: t }} }} }});
    const say = (day, t, own) => {{ _deckFast = {{ at: 5, games: [at(t)] }};
      return potdPhase({{ ...{json.dumps(PICK)}, ...own }}, {{ date: day }}, "nba").state; }};
    console.log(JSON.stringify([
      say("2026-12-30", "2026-12-30T00:30Z"), say("2026-12-29", "2026-12-30T00:30Z"), say("2026-12-29", "2026-12-29T17:00Z"),
      say("2026-12-29", "2026-12-30T00:30Z", {{ game_date: "2026-12-30" }}),
      say("2026-W17", "2026-12-28T18:00Z"), say("", "2026-12-30T00:30Z"), say("2026-12-30", ""), say("2026-12-30", null)]));""")
    assert got[0] == "", "last night's final stood for today's game"
    assert got[1:3] == ["final", "final"], ("the evening's own game, and an afternoon's", got)
    assert got[3] == "", "the pick's own day comes before its card's"
    assert got[4:] == ["final"] * 4, ("a week, no day, or a game with no start is taken as before", got)
    for src, name in ((POTD, "pdBetHTML"), (SIMPLE, "sfPotdCardHTML")):
        fn = _fn(src, name)
        assert "potdStarted(pick, card, s" in fn and "potdInPlayHTML(pick, card, s" in fn, "the free cards hand over their day"


def test_a_game_saved_for_later_gives_its_score_away_on_neither_the_line_nor_the_strip():
    kept = json.dumps({"nba_401910211": {"exp": 4102444800000, "l": "nba", "a": "CHI", "h": "ATL"}})
    for state, word in (("live", "Game in progress"), ("final", "Final")):
        g = dict(_game(111, 112, "Q4", state), event_id="401910211")
        got = _node(BASE + f"""const teamName = (a) => a; {_fn(APP, "potdLiveStrip")}{_fn(APP, "potdDoneStrip")}
          _deckFast = {{ at: 5, games: [{{ sport: "nba", g: {json.dumps(g)} }}] }};
          const say = () => [potdInPlayHTML({json.dumps(PICK)}, null, "nba"), potdDoneStrip(potdPhase({json.dumps(PICK)}, null, "nba"))], open = say();
          localStorage = {{ getItem: (k) => (k === SPOIL_KEY ? {json.dumps(kept)} : null) }};
          console.log(JSON.stringify([open, say()]));""")
        for said in got[0]:
            assert "111–112" in said, ("a game nobody saved lost its score", state, said)
        for said in got[1]:
            assert said and "111" not in said and "112" not in said and "Q4" not in said, (state, said)
        assert f"<b>{word}</b>" in got[1][0], ("its state still moves", state, got[1][0])


def test_the_page_asks_for_the_scores_and_then_moves_only_the_line():
    got = _node(BASE + f"""
    const TOP = {json.dumps(TOP)}, waits = [];
    const setTimeout = (f, ms) => {{ waits.push(ms); return 0; }}, clearTimeout = () => {{}};
    let _topPickCache = null;
    const isWalled = () => true, fetchJSON = async (f) => ({{ data: await f() }}), paidFetch = async () => TOP, loadRecordOnce = async () => ({{}});
    const MISS_KEEP_MS = 7, outageHTML = () => "", pushKind = () => "", icon = () => "", leagueMark = () => "", playerAvatar = () => "", memberLockHTML = () => "";
    const american = String, plural = (n, w) => n + w, MINUS = "-", SPORT_META = {{}}, LEAGUE_LABEL = {{}}, potdBetText = () => "Alexander-Walker OVER 2.5 Assists", potdCallStrip = () => "";
    {POTD}
    (async () => {{
      const out = [], look = async (g) => {{ if (g) score = g; await renderPotdPage();
        out.push([(host.html.match(/<p class="potd-inplay[^>]*>(?:<span[^>]*><\\/span>)?([\\s\\S]*?)<\\/p>/) || ["", ""])[1], host.html.includes("[BET IT]"), host.drawn, waits[waits.length - 1]]); }};
      await look(); await look(); await look({json.dumps(_game(41, 33))}); await look({json.dumps(_game(118, 121, "Final", "final"))});
      console.log(JSON.stringify(out));
    }})();""")
    first, same, moved, over = got
    assert first[:2] == ["<b>Game in progress</b> · Bulls 31–25 Hawks · Q2", False], first
    assert first[3] == 60000, ("looked at again in a minute while the game is on", first)
    assert same[2] == first[2] == moved[2], ("the page was drawn whole again for a score", got)
    assert moved[0] == "<b>Game in progress</b> · Bulls 41–33 Hawks · Q2", moved
    assert over[0].startswith("<b>Final</b> · Bulls 118–121 Hawks") and over[3] == 180000, over


def test_the_simplified_views_card_gives_the_button_up_and_follows():
    got = _node(BASE + f"""
    const TOP = {json.dumps(TOP)}; let _topPickCache = TOP, asked = 0;
    const loadTopPickOnce = async () => {{ if (_topPickCache === null) {{ asked++; _topPickCache = TOP; }} return _topPickCache; }};
    const sfLabel = (s) => s.toUpperCase(), sfLogo = () => "", sfPct = String, sfOdds = String, SF_LEAGUES = ["nba"], SF_POTD_RESULT = {{ won: "Won" }}, sfPotdFace = () => "";
    const potdBetText = () => "Alexander-Walker OVER 2.5 Assists";
    {_fn(SIMPLE, "sfTopPickHTML")}{_fn(SIMPLE, "sfPotdCardHTML")}{_fn(SIMPLE, "sfPotdKeepUp")}
    // One card's html as the parts the keep-up reads: who it is, and the row under it.
    const card = (h) => ({{ dataset: {{ sfPotd: "nba" }}, get acts() {{ return this._a || (this._a = {{ innerHTML: /<footer class="sf-acts">([\\s\\S]*?)<\\/footer>/.exec(h)[1] }}); }},
      querySelector(q) {{ return q === ".sf-acts" ? this.acts : {{ textContent: /<span class="sf-pick-what"><b>(.*?)<\\/b>/.exec(h)[1] }}; }} }});
    document.createElement = () => ({{ set innerHTML(h) {{ this.html = h; }}, get content() {{ return {{ querySelectorAll: () => [card(this.html)] }}; }} }});
    (async () => {{
      state.view = "simple";
      const el = card(await sfTopPickHTML()), page = {{ querySelector: () => el }}, out = [];
      const look = async (again) => {{ if (typeof sfPotdKeepUp === "function") await sfPotdKeepUp(page, again); out.push(el.acts.innerHTML.replace(/<span class="live-dot"[^>]*><\\/span>/, "")); }};
      await look(); score = {json.dumps(_game(41, 33))}; await look(true);
      console.log(JSON.stringify([out, asked]));
    }})();""")
    (first, moved), asked = got
    assert "[BET IT]" not in first and "<b>Game in progress</b> · Bulls 31–25 Hawks · Q2" in first, first
    assert "[BET IT]" not in moved and "Bulls 41–33 Hawks · Q2" in moved, moved
    assert asked == 1, "a later look asks for the day's file again, for how the pick went"
    assert "sfPotdKeepUp(host);" in _fn(SIMPLE, "renderSimple") and "sfPotdKeepUp(host, true);" in _fn(SIMPLE, "renderSimple")


def test_in_a_browser_neither_page_offers_a_bet_on_a_game_that_is_on():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    srv, port = rendercheck._serve()
    got, errs = {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for view, row in (("potd", ".pd-acts"), ("simple", "[data-sf-potd] .sf-acts")):
                    ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", is_mobile=True, has_touch=True)
                    page = ctx.new_page()
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    say = lambda d: (lambda r, *_: r.fulfill(status=200, content_type="application/json", body=json.dumps(d)))
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", say({}))
                    page.route("**/api/billing/status*", say({"paywall": False, "account_wall": False, "entitled": True}))
                    page.route("**/api/board/**", lambda r, *_: r.fulfill(status=404, body="{}"))
                    page.route("**/data/live_*.json", say({"games": []}))
                    page.route("**/data/live_nba.json", say({"generated_at": "2026-12-30T00:43:29Z", "games": [_game(31, 25)]}))
                    page.route("**/data/day_top_pick.json", say(TOP))
                    page.route("**/data/simple_feed.json", say({"generated_at": "2026-12-30T00:43:09Z", "leagues": [], "parlays": [], "picks": []}))
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#{view}", wait_until="load")
                    page.wait_for_timeout(4000)
                    got[view] = page.evaluate("(q) => { const e = document.querySelector(q); return e && e.innerText.replace(/\\s+/g, ' ').trim(); }", row)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert not errs, errs
    for view, text in got.items():
        assert text and "Bet it" not in text and "Game in progress · Bulls 31–25 Hawks · Q2" in text, (view, text)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
