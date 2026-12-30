"""A failed fetch says so; it never borrows the empty-ledger copy.

Audit 2026-09-30, V-2 / D-6 / V-12 / O19 (roadmap #24). With every data
fetch failing, the Record said "No graded picks yet", the Lab "No backtests
published yet", Memes "No meme-coin data yet", Intel forced a green "Live
data" badge over zeros, and the phone chip read a green "4m". A subscriber
would conclude the site had no record. Now:

  * fetchJSON tells FAILED (throw, gateway, 5xx) from NOT BUILT (404);
  * a failed view draws outageHTML — what could not load, when it last
    did, Retry, Status — and never its empty copy;
  * the standalone badge follows the fetch result;
  * the phone chip reads "Updated 3m · LIVE" / "· DEMO" and turns amber
    the moment any fetch on the page has failed.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

ROOT = Path(__file__).resolve().parents[1]
# The meme-coin page moved to js/memes.js (2026-10-24); its renderMemes
# is read first, ahead of app.js's loader of the same name.
APP = app_js()
CSS = (ROOT / "web" / "css" / "styles.css").read_text()


def _fn(name):
    i = APP.index(f"function {name}(")
    if APP[i - 6:i] == "async ":
        i -= 6
    return APP[i:APP.index("\n}\n", i) + 2]


def _node(src, expr):
    if not shutil.which("node"):
        return None
    p = os.path.join(tempfile.mkdtemp(), "o.js")
    Path(p).write_text(src + f"\n(async () => {{ process.stdout.write(JSON.stringify(await ({expr}))); }})();")
    out = subprocess.run(["node", p], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[:900]
    return json.loads(out.stdout)


def test_failed_and_not_built_are_different_answers():
    src = ("const _lastGood = new Map();\n" + _fn("fetchJSON")
           + "\nconst R = (status, body) => async () => ({ ok: status < 300, status, json: async () => body });")
    got = _node(src, "(async () => [...await Promise.all([fetchJSON(R(200, {a: 1}), 'k'),"
                     " fetchJSON(R(404)), fetchJSON(R(502)), fetchJSON(R(500)),"
                     " fetchJSON(async () => { throw new Error('net'); })]), _lastGood.has('k')])()")
    if got is None:
        return
    ok, missing, gateway, server, thrown, remembered = got
    assert ok["data"] == {"a": 1} and ok["failed"] is False and remembered
    assert missing["data"] is None and missing["failed"] is False, "a 404 is 'not built yet'"
    for r in (gateway, server, thrown):
        assert r["data"] is None and r["failed"] is True


def test_the_outage_card_says_what_when_and_what_to_do():
    src = ("const _lastGood = new Map([['record', Date.now() - 180000]]);\n"
           "const icon = () => '<i></i>';\n"
           "const escapeHtml = (s) => String(s).replace(/[&<>\"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\n"
           "const ageText = (s) => Math.round(s / 60) + ' min';\n" + _fn("outageHTML"))
    got = _node(src, "Promise.resolve([outageHTML('the record', 'record'), outageHTML('the Lab', 'x')])")
    if got is None:
        return
    seen, never = got
    assert "Couldn’t load the record" in seen and "3 min ago" in seen
    assert "data-retry" in seen and 'href="#status"' in seen and 'role="status"' in seen
    # It went on "nothing here means there is nothing to show", which reads as the opposite (29 December 2026).
    assert "not an empty result. The last copy" in seen and "nothing here means" not in seen
    assert "Nothing from it has loaded in this visit." in never


def test_every_silent_view_draws_the_outage_card():
    for name, what in (("renderLab", "the Lab’s backtests"), ("renderRecord", "the record"),
                       ("renderIntel", "the prediction-market boards"),
                       ("renderMemes", "the meme-coin board"), ("renderFantasy", "the NFL usage board"),
                       ("renderFutures", "the season projections"), ("renderUFC", "the UFC card"),
                       ("renderWhy", "the live record")):
        body = _fn(name)
        assert f'outageHTML("{what}"' in body, f"{name} still reads a failed fetch as an empty one"
    # The empty copy is reached only when the fetch did NOT fail.
    rec = _fn("renderRecord")
    assert rec.index('outageHTML("the record"') < rec.index("No graded picks yet")
    lab = _fn("renderLab")
    assert lab.index("if (got.failed)") < lab.index("No backtests published yet")


def test_the_badge_follows_the_fetch():
    body = _fn("setStandaloneSource")
    assert "ok = true" in body and "Couldn’t load" in body
    for name in ("renderIntel", "renderMemes", "renderUFC"):
        assert re.search(r'setStandaloneSource\([^;]*, false\)', _fn(name)), name


def test_the_phone_chip_says_updated_and_live_or_demo_and_goes_amber():
    body = _fn("updateAgo")
    assert "`Updated ${ago}`" in body and '? `<span class="lr-src"> · LIVE</span>` : " · DEMO"' in body
    assert 'el.classList.toggle("failing", wireDown().length > 0)' in body
    assert ".live-refresh.failing {" in CSS


def test_the_record_and_the_injury_report_ask_for_everything_at_once_and_say_when_nothing_answered():
    """29 December 2026. With no answer the Record stood empty for six seconds, one file's second try after another's,
    and the injury report ended on "nobody carries a designation right now"."""
    stubs = """
      const asked = [], box = { innerHTML: "" };
      const document = { getElementById: () => box };
      const never = new Promise(() => {}), state = { sport: "nfl" }, _lastGood = new Map(), _wire = new Map();
      const outageHTML = (what) => `COULD NOT LOAD ${what}`, icon = () => "", newsSectionHTML = () => "NEWS";
      const boardFetch = (u) => { asked.push(u); return Promise.reject(new Error("net")); };
      const paidFetch = (n) => { asked.push(n); return never; };
      const zenoTickets = () => { asked.push("zeno"); return never; };
      let _nextUp;
    """
    record = _node(stubs + _fn("renderRecord"),
                   "Promise.race([renderRecord(), new Promise((r) => setTimeout(r, 300))])"
                   ".then(() => [asked, box.innerHTML])")
    if record is None:
        return
    assert sorted(record[0]) == ["data/record.json", "predmarkets.json", "zeno"], record
    assert record[1] == "COULD NOT LOAD the record", record
    inj = stubs + """
      let answer = null, letGo;
      const loadInjuryBoard = () => { asked.push("board"); return new Promise((r) => { letGo = () => r(answer); }); };
      const loadNews = async () => { asked.push("news"); return null; };
      const loadNextUp = async () => { asked.push("nextup"); return null; };
      const go = async (wire) => {
        _wire.set("data/injuries.json", wire); box.innerHTML = ""; asked.length = 0;
        const done = renderInjuries(), before = asked.slice();
        letGo(); await done; return [before, box.innerHTML]; };
    """ + _fn("renderInjuries")
    failed, none = _node(inj, "go(false).then(async (a) => [a, await go(true)])")
    assert sorted(failed[0]) == ["board", "news", "nextup"], "all three before the first has answered: %r" % failed
    assert failed[1] == "COULD NOT LOAD the injury reportNEWS", failed
    assert "No injury designations to show" in none[1] and "COULD NOT" not in none[1], none


def test_one_missed_file_is_asked_for_again_and_is_not_kept_for_the_visit():
    """29 December 2026. The standings, the rosters, the short record and the day's top pick are kept for the visit, and
    so was the nothing one dropped connection left: empty until the page was opened afresh, whatever Retry did."""
    i = APP.index("const MISS_KEEP_MS")
    helper = APP[i:APP.index("\n}\n", i) + 2].replace("20000", "60")
    src = """
      let down = true, asks = 0, code = 0;
      const _rosterCache = {}, _standingsCache = {}, state = { sport: "nfl" };
      let _recordCache = null, _topPickCache = null;
      const oneAsk = (k, go) => go(), adoptPooledRecord = (r) => r;
      const boardFetch = async (u) => { asks++; if (code) return { ok: false, status: code }; if (down) throw new Error("net");
        return { ok: true, json: async () => ({ u }) }; };
      const paidFetch = (n) => boardFetch("data/" + n), nap = (ms) => new Promise((r) => setTimeout(r, ms));
    """ + helper + "\n" + "\n".join(map(_fn, ("loadRosters", "loadStandings", "loadRecordOnce", "loadTopPickOnce")))
    src += """
      const all = () => Promise.all([loadRosters("nfl"), loadStandings("nfl"), loadRecordOnce(), loadTopPickOnce()]);
      const go = async () => {
        const out = [await all()], first = asks; await all(); out.push(asks - first);   // held: a redraw asks nothing
        down = false; await nap(90); out.push(await all());
        const after = asks; await all(); out.push(asks - after);                       // and what came is kept
        down = true; delete _rosterCache.nba; await loadRosters("nba"); down = false;
        _misses.forEach((g) => g()); out.push(await loadRosters("nba"));               // Retry waits for nothing
        for (code of [500, 404]) {                                                    // a server's error, and no such file
          await nap(90); const was = asks; delete _rosterCache.nfl; delete _standingsCache.nfl; _recordCache = null;
          const three = () => Promise.all([loadRosters("nfl"), loadStandings("nfl"), loadRecordOnce()]);
          await three(); await nap(90); await three(); out.push(asks - was); }
        return out; };
    """
    got = _node(src, "go()")
    if got is None:
        return
    assert got[0] == [{}, {}, {}, {}] and got[1] == 0, got
    assert [d.get("u") for d in got[2]] == ["data/rosters_nfl.json", "data/standings_nfl.json",
                                            "data/record_head.json", "data/day_top_pick.json"], got[2]
    assert got[3] == 0 and got[4] == {"u": "data/rosters_nba.json"}, got
    # Four asks a time: the short record that does not come is followed by the whole one.
    assert got[5] == 8, (got[5], "an error on the server is a miss: it was kept as an empty page for the visit")
    assert got[6] == 4, (got[6], "a file the server does not have is not asked for again and again")
    i = APP.index('closest("[data-retry]")')
    assert "_misses.forEach((go) => go());" in APP[i:i + 200]
    for name, what in (("renderStandings", "the standings"), ("renderRosters", "the rosters"), ("renderRace", "the race")):
        assert f'outageHTML("{what}"' in _fn(name), name


def test_the_standings_the_rosters_and_the_race_say_it_when_nothing_answered():
    """Each page's own drawing, run on a file that did not come and on one the server says is not there."""
    src = """
      const box = { innerHTML: "", querySelectorAll: () => [] };
      const named = { childNodes: [{}], innerHTML: "", querySelectorAll: () => [] };
      const document = { getElementById: (i) => (/-body$/.test(i) ? box : /title$/.test(i) ? named : null),
                         querySelectorAll: () => [], querySelector: () => null };
      const window = {}, state = { sport: "nfl", view: "race", data: {} }, _wire = new Map(), SPORT_META = {};
      const outageHTML = (what) => `COULD NOT LOAD ${what}`, icon = () => "", lgCode = (s) => s, escapeHtml = String;
      const loadStandings = async () => ({}), loadRosters = async () => ({}), rcLoad = async () => null;
      const ROSTER_COPY = {}, ROSTER_PLACEHOLDER = {}, rcNbaMode = () => "", rcNbaModesHTML = () => "";
      const RACE_FILES = { nfl: "race.json" }, RACE_TITLES = {}, RC_NBA_MODES = {};
    """
    for name, what in (("renderStandings", "the standings"), ("renderRosters", "the rosters"), ("renderRace", "the race")):
        body = _fn(name)
        js = src + body + """
          const go = async (wire) => { _wire.get = () => wire; box.innerHTML = "";
            try { await """ + name + """(); } catch (e) { return `${box.innerHTML} threw ${e.message}`; } return box.innerHTML; };
        """
        got = _node(js, "go(false).then(async (a) => [a, await go(true)])")
        if got is None:
            return
        assert got[0] == f"COULD NOT LOAD {what}", (name, got[0][:300])
        assert "COULD NOT LOAD" not in got[1], (name, "a file the server says is not there is not an outage")


def test_retry_asks_again_for_the_page_it_is_on():
    """29 December 2026: Retry drew the board and nothing else, so on eight pages the button went grey and that was all;
    and with no board in hand it did nothing on any page."""
    i = APP.index("const RETRY_DRAWS")
    draws = APP[i:APP.index("};", i)]
    # Every page with an outage card of its own is on the list.
    for name in ("renderRecord", "renderLab", "renderIntel", "renderFantasy", "renderMemes", "renderCrypto", "renderUFC",
                 "renderRace", "renderSimple", "renderProps", "renderFutures", "renderStandings", "renderRosters",
                 "renderInjuries", "renderPotdPage", "renderLiveBoard", "renderZeno", "renderVerify"):
        assert f'"{name}"' in draws and f"function {name}(" in APP, name
    src = """
      const did = [], window = {}, state = { view: "record", data: {} }, _misses = new Set([() => did.push("forgot")]);
      const load = () => did.push("load"), renderAll = () => did.push("all"), crashNote = (m) => did.push(m);
      let _loadKey = ""; const oneAsk = {};
      let tap; const document = { addEventListener: (n, f) => { tap = f; } };
    """ + APP[i:APP.index("\n});\n", i) + 5] + """
      Object.values(RETRY_DRAWS).forEach((n) => { window[n] = () => did.push(n); });
      const go = (view, data, chart) => { did.length = 0; state.view = view; state.data = data;
        const b = { disabled: false, classList: { contains: () => !!chart } };
        tap({ target: { closest: () => b } }); return [...did, b.disabled]; };
    """
    got = _node(src, "Promise.resolve([go('record', {}), go('likely', {}), go('likely', null), go('race', null),"
                     " go('fantasy', {}, true), go('likely', { unread: true })])")
    if got is None:
        return
    assert got == [["forgot", "renderRecord", True], ["forgot", "all", True], ["forgot", "load", True],
                   ["forgot", "renderRace", "load", True], [False], ["forgot", "load", True]], got


def test_retry_never_waits_on_an_ask_that_hangs():
    """30 December 2026: `fetch` has no timeout. With the board's ask hung (a lift, wifi to mobile), a tap on Retry inside
    fifteen seconds joined that same ask, and inside thirty the scoreboards' own: the card came back, nothing was asked."""
    i = APP.index("const RETRY_DRAWS")
    src = """
      const asks = [], window = {}, state = { view: "live", sport: "nfl", data: null }, _misses = new Set();
      const renderAll = () => {}, crashNote = (m) => asks.push(m), hang = (n) => () => { asks.push(n); return new Promise(() => {}); };
      const LOAD_JOIN_MS = 15000; let _loadInFlight = null, _loadKey = "", _loadAt = 0;
      const _loadNow = hang("board");
      let tap; const document = { addEventListener: (n, f) => { tap = f; }, getElementById: () => null };
    """ + _fn("load") + _fn("oneAsk") + APP[i:APP.index("\n});\n", i) + 5] + """
      window.renderLiveBoard = () => { oneAsk("live", hang("scores")); };
      const go = async () => { load(); window.renderLiveBoard(); load(); window.renderLiveBoard();      // joined, both
        const before = asks.splice(0);
        tap({ target: { closest: () => ({ classList: { contains: () => false } }) } });
        return [before, asks]; };
    """
    got = _node(src, "go()")
    if got is None:
        return
    assert got[0] == ["board", "scores"], (got, "asked once while an ask is out, whoever draws")
    assert sorted(got[1]) == ["board", "scores"], (got, "and a tap on Retry asks for both afresh")


def test_most_likely_says_it_could_not_load_the_picks():
    """With no answer from any copy of the board, the page said "Nothing to rank yet ... as the books post their menus"."""
    src = """
      const els = { "likely-board": { innerHTML: "x" }, "likely-note": { innerHTML: "" } };
      const document = { getElementById: (i) => els[i] || null }, icon = () => "", likelyHiddenWhy = () => "";
      const state = { sport: "nfl", data: { most_likely: [] } }, oneBoardOn = () => true, showableLikelyRow = () => true;
      const rowStarted = () => false, likelyDropped = () => false, likelyEmptyWhy = () => "WHY", bindEmptyDoors = () => {};
      const boardEmptyFacts = () => "", boardEmptyDoors = () => "", outageHTML = (w) => `COULD NOT LOAD ${w}`;
    """ + _fn("renderLikely") + """
      const go = (unread) => { state.data.unread = unread; renderLikely(); return els["likely-note"].innerHTML; };
    """
    got = _node(src, "Promise.resolve([go(true), go(false)])")
    if got is None:
        return
    assert got[0] == "COULD NOT LOAD the picks" and "Nothing to rank yet" in got[1], got
    load = _fn("_loadNow")
    assert 'state.data.unread = e2.message !== "fallback";' in load and 'res.status === 404 ? "fallback"' in load


def test_report_picks_and_parlays_say_they_could_not_load():
    """29 December 2026. With no copy of the board answering, Most Likely said so and these two still said "No game reports
    on this board yet" and "No parlays ranked on this board yet", with no Retry."""
    for name, file, what, empty in (("renderReportPicks", "reportpicks", "the game reports", "No game reports on this board yet"),
                                    ("renderBestParlays", "bestparlays", "the parlays", "No parlays ranked on this board yet")):
        body = (ROOT / "web" / "js" / f"{file}.js").read_text()
        i = body.index(f"function {name}(")
        body = "async " * (body[i - 6:i] == "async ") + body[i:body.index("\n}\n", i) + 2]
        src = """
          const box = { innerHTML: "", querySelectorAll: () => [], querySelector: () => null };
          const document = { getElementById: (i) => (/-body$/.test(i) ? box : null) }, window = {}, _subtab = {};
          const state = { sport: "nfl", data: {} }, icon = () => "", escapeHtml = String, subtabbedHTML = (v, t) => t[0][3];
          const outageHTML = (w) => `COULD NOT LOAD ${w}`, bpNewsKey = () => "", bpLostKey = () => "", rpNewsKey = () => "";
          let _bpBet, _bpLegs, _bpLostDrawn;
          const rpFactsHTML = () => "", RP_SGPX_SPORTS = [], nothing = () => {};
          const bindSubtabs = nothing, revealChildren = nothing, rpOnShow = nothing, rpSlateFill = nothing, rpFactsScroll = nothing;
        """ + body + """
          const go = async (unread) => { state.data = { unread }; await """ + name + """(); return box.innerHTML; };
        """
        got = _node(src, "go(true).then(async (a) => [a, await go(false)])")
        if got is None:
            return
        assert got[0] == f"COULD NOT LOAD {what}", (name, got[0][:200])
        assert empty in got[1] and "COULD NOT" not in got[1], (name, got[1][:200])


# --- the pages that still read as a quiet night (29 December 2026) ---------------------------------------------------
#: Runs one page's own function with a stand-in for everything it names and is not told about: a function that draws
#: nothing. `box` is every host on the page; what the page says is what was put in it.
STAGE = """
const box = { innerHTML: "", classList: { toggle() {}, add() {}, remove() {} }, querySelectorAll: () => [], querySelector: () => null,
  firstElementChild: {}, dataset: {}, style: {}, addEventListener() {} };
const escapeHtml = String, icon = () => "", outageHTML = (w) => `<div class="empty-slate outage">COULD NOT LOAD ${w}</div>`;
const stage = (src, name, known) => new Function("env", `with (env) { ${src}\n; return ${name}; }`)(
  new Proxy({ box, escapeHtml, icon, outageHTML, ...known },
    { has: (t, k) => typeof k === "string" && (k in t || !(k in globalThis)),
      get: (t, k) => typeof k !== "string" ? undefined : k in t ? t[k] : () => "" }));
const doc = { getElementById: () => box, querySelector: () => null, querySelectorAll: () => [], createElement: () => box };
"""


def _says(src, name, known="", call=None, unread="false"):
    """What `name` puts on its page, with the board in hand marked `unread` or not."""
    js = STAGE + """
    const state = { sport: "nfl", view: "x", search: "", data: { unread: UNREAD, recommendations: [], games: [], game_bets: [],
      most_likely: [], longshots: [], long_shots: [] } };
    const run = stage(SRC, NAME, { state, document: doc, window: {}, KNOWN });
    """
    js = (js.replace("UNREAD", unread).replace("KNOWN", known).replace("SRC", json.dumps(src)).replace("NAME", json.dumps(name)))
    return _node(js, "(async () => { const r = await " + (call or "run()") + "; return box.innerHTML || r || ''; })()")


def test_the_pages_that_read_the_board_say_it_when_the_board_did_not_come():
    """With nothing answering, Home said "This slate hasn't been built yet", Edge and Tonight "Nothing clears the bar right
    now", Long Shots "No touchdown board right now", Trending "A quiet page is a quiet slate, not a broken one", Weather
    "No conditions to report" and Line Shopping "Nothing out of line right now"."""
    pages = (
        ("renderEmptySlate", "tonight’s games", "No slate loaded", ""),
        ("renderEdgeBoard", "the edge picks", "The Edge Board lists", ""),
        ("renderLongShots", "the long shots", "No touchdown board right now", ""),
        ("renderTonight", "tonight’s bets", "Tonight’s bets", "_tonightScope: 'sport', "
                          "tonightPick: () => ({ props: [], bets: [], shots: [], ml: [], n: 0 })"),
        ("renderTrending", "tonight’s board", "Nothing moving yet", ""),
        ("renderWeather", "the weather", "No conditions to report", ""),
        ("renderScanner", "the books’ prices", "Nothing out of", ""),
    )
    for name, what, quiet, known in pages:
        src = _fn(name)
        down, up = _says(src, name, known, unread="true"), _says(src, name, known)
        if down is None:
            return
        assert f"COULD NOT LOAD {what}" in down, (name, down[:200])
        assert "COULD NOT LOAD" not in up and quiet in up, (name, up[:200])
        assert quiet not in down, (name, "it says both", down[:300])
    # Home's own box is the panel already: one panel inside another was drawn 60 pixels further down.
    assert "empty-slate" not in _says(_fn("renderEmptySlate"), "renderEmptySlate", unread="true")


def test_the_pick_of_the_day_keeps_its_picks_when_a_refresh_fails():
    """The page reads its file again every three minutes; one read that failed put "No league has named today's pick yet"
    over the day's picks. They stay, and the file is asked for again in 20 seconds."""
    src = """
      const box = { innerHTML: "", firstElementChild: {}, querySelector: () => null, querySelectorAll: () => [] };
      const document = { getElementById: (i) => (i === "potd-body" ? box : null) };
      const state = { view: "potd" }, isWalled = () => false, outageHTML = (w) => `COULD NOT LOAD ${w}`, _lastGood = new Map();
      const pdPageHTML = (top) => (top.leagues ? `PICKS ${top.leagues}` : "No league has named today’s pick yet");
      const loadRecordOnce = async () => ({}), pdAlertWire = () => {}, pdShareWire = () => {}, MISS_KEEP_MS = 20000;
      let _topPickCache = null, answer, waits = [];
      const setTimeout = (f, ms) => waits.push(ms), clearTimeout = () => {};
      const paidFetch = async () => { if (!answer) throw new Error("net"); return answer; };
      const ok = (b) => ({ ok: true, status: 200, json: async () => b }), gone = { ok: false, status: 404 };
    """ + _fn("fetchJSON") + "\n" + (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8").split("const PD_REFRESH_MS")[1].join(
        ["const PD_REFRESH_MS", ""]).split("\n/* TELL THIS PHONE")[0] + """
      const go = async (a) => { answer = a; await renderPotdPage(); return [box.innerHTML, waits.pop()]; };
    """
    got = _node(src, "(async () => [await go(gone), await go(null), await go(ok({ leagues: 5 })), await go(null), await go(ok({ leagues: 6 }))])()")
    if got is None:
        return
    assert got == [["No league has named today’s pick yet", 180000], ["COULD NOT LOAD the Pick of the Day", 20000],
                   ["PICKS 5", 180000], ["PICKS 5", 20000], ["PICKS 6", 180000]], got


def test_the_live_tab_and_homes_strip_know_a_quiet_night_from_scores_that_did_not_come():
    """With nothing answering both said "No games live"."""
    i = APP.index("const MISS_KEEP_MS")
    src = """
      const LIVE_FEEDS = { nfl: "b/nfl", nba: "b/nba" }, LIVE_FAST = { nfl: "nfl", nba: "nba" };
      const LIVE_READ_MS = 4000, LIVE_IDLE_READ_MS = 30000, LIVE_BOARD_MS = 30000, LIVE_BOARD_WAIT_MS = 5, SPORT_META = { nfl: {}, nba: {} };
      let _liveAll = { at: 0, games: [] }, _liveBoards = {}, _liveFeedState = {}, _deckFast = { at: 0, games: [] }, asks = 0, say = {};
      const state = { view: "live", sport: "mlb", data: null }, _boardFor = "", settings = () => ({}), whenStill = (k, f) => f();
      const applyTeamColors = () => {}, renderLiveBoard = () => {}, oneAsk = (k, go) => go();
      async function fetch(u) { asks++; const a = say[u]; if (a === undefined) throw new Error("net");
        return { ok: a === 200, status: a, json: async () => ({ games: [] }) }; }
      const boardFetch = fetch, deckFirstWord = () => "First game";
    """ + APP[i:APP.index("\n}\n", i) + 2] + "\n" + "\n".join(map(_fn, ("fetchAllLive", "liveUnread", "fetchFastLiveAll", "deckQuietLine"))) + """
      const go = async (a) => { say = a; _liveAll = { at: 0, games: [] }; _liveBoards = {}; _deckFast = { at: 0, games: [] }; _misses.clear();
        fetchAllLive.held = {};        await fetchAllLive(); await fetchFastLiveAll(); const was = asks; await fetchAllLive(); const held = asks - was;
        _misses.forEach((f) => f()); await fetchAllLive();
        return [liveUnread("all", _liveFeedState), liveUnread("nfl", _liveFeedState), _deckFast.down, held, asks > was]; };
    """
    got = _node(src, "(async () => { const out = [await go({}), await go({ nfl: 200, nba: 200, 'b/nfl': 200, 'b/nba': 200 }),"
                     " await go({ nba: 200, 'b/nba': 200 }), await go({ nfl: 404, nba: 404, 'b/nfl': 404, 'b/nba': 404 }),"
                     " deckQuietLine({ league: 'NFL', sport: 'nfl', down: true, queued: 2 }), deckQuietLine({ league: 'NFL', sport: 'nfl' })];"
                     " process.stdout.write(JSON.stringify(out)); process.exit(0); })()")
    if got is None:
        return
    assert got[0] == [True, True, ["nfl", "nba"], 0, True], (got[0], "nothing came: said so, held, and asked again by Retry")
    assert got[1] == [False, False, [], 0, False], got[1]
    assert got[2] == [False, True, ["nfl"], 0, True], (got[2], "one league's scores came: the tab still knows which did not")
    assert got[3] == [False, False, [], 0, False], (got[3], "a league with no scoreboard file is not an outage")
    assert got[4] == "The live NFL scores didn’t load. 2 bets queued." and got[5] == "No NFL games live.", got[4:]
    body = _fn("renderLiveBoard")
    i = body.index("if (liveUnread(_liveChip, _liveFeedState))")
    assert 'outageHTML("the live scores", "live")' in body[i:i + 250] and i < body.index("<b>No games live</b>"), "the quiet card comes first"


def test_a_lost_answer_never_turns_the_live_tabs_score_back():
    """30 December 2026, Chicago at Atlanta: 60-58 on the Live tab, and with the phone's connection gone for longer than a minute 50-44, the
    score its board was built with. The last scoreboard that came stays, with the board's odds, until a board newer than it is in hand (a
    board's stamp is the box's own Eastern time). For the first minute it counts as read; after that it does not. A league whose file is not
    there falls back to its board as before, and a scoreboard with no games is no score to keep."""
    src = """
      const LIVE_FEEDS = { nba: "b/nba" }, LIVE_FAST = { nba: "nba" }, SPORT_META = { nba: {} };
      const LIVE_READ_MS = 4000, LIVE_IDLE_READ_MS = 30000, LIVE_BOARD_MS = 30000, LIVE_BOARD_WAIT_MS = 5, _boardFor = "";
      let _liveAll = {}, _liveBoards = {}, _liveFeedState = {}, say = {}, on = 0;
      const now = Date.now; Date.now = () => now() + on;                                  // the clock, moved on
      const state = { view: "live", sport: "mlb", data: null }, settings = () => ({}), whenStill = (k, f) => f();
      const applyTeamColors = () => {}, renderLiveBoard = () => {}, missed = () => {}, oneAsk = (k, go) => go();
      async function fetch(u) { const a = say[u]; if (a === undefined) throw new Error("net");
        return { ok: typeof a === "object", status: typeof a === "object" ? 200 : a, json: async () => { if (a.cut) throw new Error("net"); return a; } }; }
      const row = (a, h, more) => ({ away: "CHI", home: "ATL", live: { state: "live", away_score: a, home_score: h }, ...more });
      const board = (at, a, h) => ({ generated_at: at, games: [row(a, h, { odds: 1 })] }), fast = (a, h) => ({ generated_at: "2026-12-30T01:39:50Z", games: [row(a, h)] });
    """ + _fn("stampMs") + "\n" + _fn("fetchAllLive") + """
      const go = async (later, b, f) => { on += later * 1000; say = { "b/nba": b, nba: f }; _liveAll = { at: 0, games: [] }; _liveBoards = {};
        return (await fetchAllLive()).map((x) => `${x.g.live.away_score}-${x.g.live.home_score}${x.g.odds ? "+odds" : ""}`).join() + (_liveFeedState.nba.ok ? "" : " (not loaded)"); };
      const old = board("2026-12-29T20:20:00", 50, 44), newer = board("2026-12-29T20:45:00", 71, 70), none = { generated_at: "2026-12-30T01:41:00Z", games: [] };
    """
    got = _node(src, """(async () => { const out = []; for (const a of [[0, old, fast(60, 58)], [5, old], [50, newer, 503], [10, old], [600, old, 503], [5, old, { cut: 1 }],
      [5, newer], [5, old, 404], [5, old, fast(62, 58)], [5, old, none], [5, old], [90, old]]) out.push(await go(...a));
      process.stdout.write(JSON.stringify(out)); process.exit(0); })()""")
    if got is None:
        return
    assert got[:3] == ["60-58+odds"] * 3, (got[:3], "for a minute a lost answer changes nothing")
    assert got[3:6] == ["60-58+odds (not loaded)"] * 3, (got[3:6], "the score went back to the board's")
    assert got[6] == "71-70+odds (not loaded)", (got[6], "a newer board is not held back by an older scoreboard")
    assert got[7:] == ["50-44+odds (not loaded)", "62-58+odds", "50-44+odds", "50-44+odds", "50-44+odds (not loaded)"], (got[7:], "no file, and a file with no games, as before")


def test_tonight_in_every_league_says_which_boards_did_not_come():
    """"No board built for this league yet" was said of a board that did not answer, and the nothing was kept a minute."""
    src = """
      const SPORT_CODES = ["nfl", "nba", "nhl"], SPORT_META = { nfl: { fallback: "data/nfl" }, nba: { fallback: "data/nba" }, nhl: { fallback: "data/nhl" } };
      let _tonightAll = { at: 0, boards: {} }, _tonightScope = "all", asks = 0;
      const box = { innerHTML: "", querySelectorAll: () => [] }, state = { sport: "nfl", view: "tonight" }, window = {};
      const say = { nba: 404 }, lightNameFor = () => "light", normalizeSlate = (d) => d, tonightChipsHTML = () => "", escapeHtml = String;
      const paidFetch = async (n) => { asks++; if (n === "light") return { ok: false, status: 404 };
        if (!(n in say)) throw new Error("net"); return { ok: say[n] === 200, status: say[n], json: async () => ({}) }; };
      say.nhl = 200;
      const tonightLeagueOrder = (c) => c, tonightLeagueHTML = (s) => `BOARD ${s}`, lgCode = (s) => s.toUpperCase(), bindTonightChips = () => {};
    """ + _fn("tonightBoards") + "\n" + _fn("renderTonightAll")
    got = _node(src, "(async () => { await renderTonightAll(box); const first = asks, html = box.innerHTML; await renderTonightAll(box);"
                     " say.nfl = 200; const again = asks; await renderTonightAll(box); const now = asks; await renderTonightAll(box);"
                     " return [html, again > first, box.innerHTML, asks - now]; })()")
    if got is None:
        return
    assert re.search(r"NFL\s*<span class=\"sub\">— this league’s board didn’t load</span>", got[0]), got[0]
    assert re.search(r"NBA\s*<span class=\"sub\">— no board built for this league yet</span>", got[0]) and "BOARD nhl" in got[0], got[0]
    assert got[1], "a board that did not come is asked for again the next time the list is drawn"
    assert "BOARD nfl" in got[2] and got[3] == 0, (got[2], "and once all have answered they are kept for the minute")


def test_zeno_the_proof_and_the_status_page_say_it_too():
    """"The first import will fill this page", "No witness file yet" and "The site has stopped updating" were each a guess."""
    src = STAGE + """
      const known = { state: { view: "zeno" }, document: doc, window: {}, _wire: new Map(), loadRecordOnce: async () => ({}) };
      const page = (src, name, more) => stage(src, name, { ...known, ...more });
      const says = async (run) => { box.innerHTML = ""; await run(); return box.innerHTML; };
      const zeno = %s, verify = %s, status = %s;
      const answer = (status, body) => async () => { if (!status) throw new Error("net"); return { ok: status === 200, status, json: async () => body }; };
      const fetchJSON = async (f) => { try { const r = await f(); return { data: r.ok ? await r.json() : null, failed: !r.ok && r.status !== 404 }; }
        catch (e) { return { data: null, failed: true }; } };
      const boards = [["a.json", "A"], ["b.json", "B"]];
      const st = (stamp, hb) => says(page(status, "renderStatus", { STATUS_BOARDS: boards, boardStamp: async (f) => stamp(f), boardFetch: hb,
        STATUS_SPORT_OF: {}, STATUS_MAX_AGE_H: {}, staleAfterMs: () => 9e9, plural: (n, w) => `${n} ${w}s`, problemSaid: () => [""], LEAGUE_LABEL: {},
        ageText: () => "1 min", pluralWord: () => "" }));
      const now = { at: Date.now() }, beat = { at_epoch: Date.now() / 1000, cycle_p50_s: 600, interval_s: 300 };
    """ % tuple(json.dumps(_fn(n)) for n in ("renderZeno", "renderVerify", "renderStatus"))
    got = _node(src, """(async () => [
      await says(page(zeno, "renderZeno", { _wire: new Map([["data/record_head.json", false]]) })),
      await says(page(zeno, "renderZeno", { _wire: new Map([["data/record_head.json", true]]) })),
      await says(page(verify, "renderVerify", { fetchJSON, boardFetch: answer(0) })),
      await says(page(verify, "renderVerify", { fetchJSON, boardFetch: answer(404) })),
      await st(() => ({ unreachable: true }), answer(0)),
      await st((f) => (f === "a.json" ? now : { unreachable: true }), answer(0)),
      await st(() => now, answer(200, beat))])()""")
    if got is None:
        return
    assert "COULD NOT LOAD Zeno’s picks" in got[0] and "first" not in got[0], got[0]
    assert "will fill this page" in got[1] and "COULD NOT" not in got[1], got[1]
    assert "COULD NOT LOAD the proof" in got[2] and "No witness file yet" in got[3] and "COULD NOT" not in got[3], got[2:4]
    verdict = [re.search(r'class="st-verdict[^>]*>([^<]*)<', g).group(1) for g in got[4:]]
    assert verdict[0].startswith("Nothing on the site is answering this page. It may be your connection"), verdict
    assert verdict[1].startswith("The site has stopped updating"), (verdict, "a board answered, so the connection is fine")
    assert verdict[2] == "Everything is running and every board is current.", verdict


#: Every page that reads files, and what it says it could not load.
PAGES = {"recommended": "tonight’s games", "edge": "the edge picks", "longshots": "the long shots", "live": "the live scores",
         "potd": "the Pick of the Day", "likely": "the picks", "reportpicks": "the game reports", "bestparlays": "the parlays",
         "tonight": "tonight’s bets", "trending": "tonight’s board", "weather": "the weather", "scanner": "the books’ prices",
         "players": "tonight’s props", "sim": "the games", "zeno": "Zeno’s picks", "verify": "the proof",
         "standings": "the standings", "rosters": "the rosters", "injuries": "the injury report", "futures": "the season projections"}
QUIET = ("Nothing clears the bar", "No games live", "Nothing moving yet", "No conditions to report", "hasn’t been built", "No priced props",
         "No touchdown board", "has named today’s pick", "Nothing out of", "No witness file", "No games are on the board", "first import",
         "0.00u", "No NFL games live")


DOORS = (("game/NYG@DET", "game", "this game"), ("pick/some-body-over-1-5-receptions", "prop", "this pick"),
         ("player/nfl/some-body", "players", "the players"), ("team/nfl/DET", "team", "this team’s page"))


def test_a_team_page_that_did_not_come_can_be_asked_for_again():
    """The team page is asked for by openTeam, not by the board: Retry has to ask that."""
    assert 'team: "teamAgain"' in APP[APP.index("const RETRY_DRAWS"):][:900]
    src = """
      const asked = [], _teamState = { sport: "nfl", team: "DET", vs: "NYG", tab: "stats" };
      const openTeam = (...a) => asked.push(a);
    """ + _fn("teamAgain") + "\nteamAgain();"
    got = _node(src, "Promise.resolve(asked)")
    if got is None:
        return
    assert got == [["nfl", "DET", "NYG", "stats"]], got
    # An answer with a reason of the server's own keeps it: only a page nobody answered for is an outage.
    ask = _fn("openTeam")
    assert "unread: !(d && d.error)" in ask and ask.index("d = await r.json()") < ask.index("unread: !(d && d.error)")


def test_in_a_browser_every_page_says_it_and_retry_brings_the_page_back():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return
    import datetime as dt
    import sys
    sys.path.insert(0, str(ROOT))
    try:
        from playwright.sync_api import sync_playwright
        import rendercheck
    except ImportError:
        return
    now = dt.datetime.now(dt.timezone.utc)
    game = {"date": now.date().isoformat(), "away": "NYG", "home": "DET", "start_time": (now + dt.timedelta(hours=3)).isoformat(),
            "stadium": {"name": "Ford Field"}, "weather": {"temp_f": 41, "wind_mph": 17, "wind_dir": "out", "precip_chance": .4}}
    board = {"sport": "nfl", "status": "ok", "generated_at": now.isoformat(), "date": now.date().isoformat(), "games": [game],
             "recommendations": [], "game_bets": [], "most_likely": []}
    srv, port = rendercheck._serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            cx = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
            cx.add_init_script("try{for(const k of ['qb-seen-intro','qb_intro_v1','qb.tour'])localStorage.setItem(k,'1')}catch(e){}")
            page = cx.new_page()
            errors, up = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def answer(route):
                path = route.request.url.split("?")[0].split("/", 3)[-1]
                if path.startswith("api/billing/status"):
                    return route.fulfill(status=200, content_type="application/json",
                                         body=json.dumps({"paywall": False, "account_wall": False, "entitled": True}))
                if not up:
                    return route.abort()
                if path == "api/recommendations":
                    return route.fulfill(status=200, content_type="application/json", body=json.dumps(board))
                return route.fulfill(status=404, body="")
            page.route("**/data/**", answer)
            page.route("**/api/**", answer)
            page.goto(f"http://127.0.0.1:{port}/?sport=nfl#edge")
            read = """() => { const v = document.querySelector('.view.active'), up = (e) => e.offsetParent;
              return { id: v.id, words: v.innerText, titles: [...v.querySelectorAll('.outage .es-title')].filter(up).map((e) => e.textContent),
                retry: [...v.querySelectorAll('[data-retry]')].filter(up).length, art: v.querySelectorAll('.outage .es-icon svg.ea').length }; }"""
            for view, what in PAGES.items():
                page.evaluate("(v) => switchView(v)", view)
                want, got = f"Couldn’t load {what}", None
                for _ in range(60):
                    got = page.evaluate(read)
                    if got["id"] == f"view-{view}" and want in got["titles"] and got["art"]:
                        break
                    page.wait_for_timeout(200)
                assert got["titles"] == [want] and got["retry"] == 1, (view, got["titles"], got["retry"], got["words"][:300])
                assert got["art"] == 1, (view, "the card has its picture, as every empty page has")
                said = [q for q in QUIET if q in got["words"]]
                assert not said, (view, "it also reads as a quiet night", said)
            # A game, a pick, a player and a team opened from a link (29 December 2026): "That game isn't on the current slate",
            # "That pick is not on tonight's board", "No NFL players match" and "Failed to fetch".
            for href, view, what in DOORS:
                page.evaluate("(h) => { location.hash = h; }", href)
                want, got = f"Couldn’t load {what}", None
                for _ in range(60):
                    got = page.evaluate(read)
                    if got["id"] == f"view-{view}" and want in got["titles"]:
                        break
                    page.wait_for_timeout(200)
                assert got["titles"] == [want] and got["retry"] == 1, (view, got["titles"], got["words"][:300])
                said = [q for q in ("current slate", "tonight’s board", "players match", "Failed to fetch") if q in got["words"]]
                assert not said, (view, "it also says the thing is not there", said)
            # Retry, with the site answering again.
            page.evaluate("switchView('weather')")
            for _ in range(60):          # a computer changes page inside a view transition, a frame or more later: Retry is Weather's own
                if page.evaluate(read)["id"] == "view-weather":
                    break
                page.wait_for_timeout(100)
            up.append(True)
            page.evaluate("[...document.querySelectorAll('.view.active [data-retry]')].find((e) => e.offsetParent).click()")
            words = ""
            for _ in range(40):
                words = page.evaluate("document.getElementById('weather-body').innerText")
                if "Ford Field" in words:
                    break
                page.wait_for_timeout(200)
            assert "Ford Field" in words and "Couldn’t load" not in words, words[:300]
            assert not errors, errors
        finally:
            b.close()
            srv.shutdown()


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
        print(f"  ok  {f.__name__}")
    print(f"\n{len(fns)} tests passed.")
