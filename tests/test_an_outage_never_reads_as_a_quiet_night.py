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
    assert out.returncode == 0, out.stderr[-500:]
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
    assert "not an empty result" in seen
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
      let down = true, asks = 0;
      const _rosterCache = {}, _standingsCache = {}, state = { sport: "nfl" };
      let _recordCache = null, _topPickCache = null;
      const oneAsk = (k, go) => go(), adoptPooledRecord = (r) => r;
      const boardFetch = async (u) => { asks++; if (down) throw new Error("net"); return { ok: true, json: async () => ({ u }) }; };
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
        return out; };
    """
    got = _node(src, "go()")
    if got is None:
        return
    assert got[0] == [{}, {}, {}, {}] and got[1] == 0, got
    assert [d.get("u") for d in got[2]] == ["data/rosters_nfl.json", "data/standings_nfl.json",
                                            "data/record_head.json", "data/day_top_pick.json"], got[2]
    assert got[3] == 0 and got[4] == {"u": "data/rosters_nba.json"}, got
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
                 "renderInjuries"):
        assert f'"{name}"' in draws and f"function {name}(" in APP, name
    src = """
      const did = [], window = {}, state = { view: "record", data: {} }, _misses = new Set([() => did.push("forgot")]);
      const load = () => did.push("load"), renderAll = () => did.push("all"), crashNote = (m) => did.push(m);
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
    assert 'state.data.unread = e2.message !== "fallback";' in load and '"gateway" : "fallback"' in load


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


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
        print(f"  ok  {f.__name__}")
    print(f"\n{len(fns)} tests passed.")
