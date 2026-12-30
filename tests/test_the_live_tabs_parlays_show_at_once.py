"""The Live tab's report bets show at once (8 December 2026).

Ethan, with a screenshot of the Live tab's Game Report Bets during Cowboys at Seahawks: "when you go on this page, it
takes forever for the parlays too actually load up on the screen". Three waits stood in a row before the first parlay:

* the server made the answer while the member waited, every board looked at (parsed again after each build) and every
  followed game's box file read, and members who asked together each made their own (engine/reportlive.snapshot);
* the live files it reads were kept parsed 64 at a time and emptied whole when one more came, so on a busy night every
  box file was parsed again on every read (engine/sliplive._read);
* the page asked only once the tab was open, and loaded the report's script only after the answer landed (app.js
  reportLiveAsk).

Now an answer up to reportlive.STALE_S old answers at once (marked ``kept``) while the next is made behind it, one
making at a time; server.report_live_warm makes it ahead in the background; the live files are kept by the one read
longest ago, a game's deep file by its box rows alone; and a member's page asks ahead (idle after its first board, and
the moment a finger lands on a Live button) with the report's script, so the tab opens on what is in hand.

Run directly: `python3 tests/test_the_live_tabs_parlays_show_at_once.py`.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import reportlive as RL  # noqa: E402
from engine import sliplive as SL  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


# ---- the server --------------------------------------------------------------------------------------------------
def _counting():
    loads = []

    def boards():
        loads.append(1)
        return {}
    return boards, loads


def test_a_kept_answer_past_its_seconds_answers_at_once_and_the_next_is_made_behind_it():
    RL.forget()
    try:
        boards, loads = _counting()
        t0 = 1_000_000.0
        first = RL.snapshot(boards, None, t0)
        assert loads == [1] and "kept" not in first
        # Inside CACHE_S: the same answer, nothing made, nothing started behind.
        started = []
        assert RL.snapshot(boards, None, t0 + 2, behind=started.append) is first and not started and loads == [1]
        # Past CACHE_S, inside STALE_S: the kept answer at once, marked, and one making handed to the background.
        got = RL.snapshot(boards, None, t0 + RL.CACHE_S + 5, behind=started.append)
        assert got["kept"] is True and got["at"] == first["at"] and loads == [1], "nothing made while the member waits"
        assert len(started) == 1 and callable(started[0])
        assert "kept" not in first, "the kept copy itself is not marked"
        # The making behind it keeps the next answer, on the asker's clock (the server's is the real one).
        made = started[0]()
        assert loads == [1, 1] and made["at"] == int(t0 + RL.CACHE_S + 5) and "kept" not in made
        assert RL.snapshot(boards, None, t0 + RL.CACHE_S + 6, behind=started.append) is made and len(started) == 1
        # Past STALE_S, an answer is made while the member waits, as before.
        RL.forget()
        RL.snapshot(boards, None, t0)
        later = RL.snapshot(boards, None, t0 + RL.STALE_S + 1, behind=started.append)
        assert "kept" not in later and len(started) == 1 and loads == [1, 1, 1, 1]
        # Without `behind` (Ask's tool, the warm thread) nothing changes: past CACHE_S it is made again.
        assert RL.snapshot(boards, None, t0 + RL.STALE_S + 1 + RL.CACHE_S + 1) is not later and len(loads) == 5
    finally:
        RL.forget()


def test_members_who_ask_together_wait_for_one_making_not_one_each():
    RL.forget()
    gate = threading.Event()
    loads = []

    def slow():
        loads.append(1)
        gate.wait(5)
        return {}
    got = []
    try:
        threads = [threading.Thread(target=lambda: got.append(RL.snapshot(slow))) for _ in range(4)]
        for t in threads:
            t.start()
        time.sleep(0.3)
        gate.set()
        for t in threads:
            t.join(10)
        assert loads == [1], f"one making for four members, not {len(loads)}"
        assert len(got) == 4 and all(g is got[0] for g in got)
    finally:
        RL.forget()


def test_the_endpoint_answers_from_the_kept_copy_and_the_server_makes_it_ahead():
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    fn = src[src.index("    def _report_live(self):"):src.index("    def _report_archive(self, q):")]
    assert 'reportlive.snapshot(_report_live_boards, behind=lambda make: _behind(("report_live",), make))' in fn
    boards = src[src.index("def _report_live_boards() -> dict:"):src.index("def report_live_warm(")]
    assert "AB.board_at(gate.board_source(path)) for sp, path in LIVE_FILES.items()" in boards, \
        "every league's board, from the private copy, through Ask's one parse"
    # Started by both entry points: server.main's --live and the box's own launch.py.
    main = src[src.index("def main() -> None:"):]
    assert "report_live_warm()" in main
    launch = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert "from server import report_live_warm\n        report_live_warm()" in launch
    import server
    assert server.REPORT_LIVE_WARM_S < server.REPORT_LIVE_QUIET_S < RL.STALE_S, \
        "a member's first look is never handed an answer too old to answer at once"


def _warm_run(live):
    """The warm thread for two turns, on a fake snapshot: how long the second turn waited for the first."""
    import server
    calls = []

    def fake(boards, fast_dir=None, now=None, behind=None):
        calls.append(time.monotonic())
        if len(calls) >= 2:
            raise SystemExit                                  # ends the thread
        return {"live": live}
    keep = (RL.snapshot, server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S, server._RL_WARM[0])
    RL.snapshot = fake
    server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S = 0.05, 1.5
    server._RL_WARM[0] = None
    try:
        t = server.report_live_warm(delay=0)
        assert server.report_live_warm(delay=0) is t, "one thread a process"
        t.join(5)
        return calls
    finally:
        RL.snapshot, server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S, server._RL_WARM[0] = keep


def test_the_warm_thread_makes_it_every_half_minute_while_a_game_is_played_and_slower_when_none_is():
    busy = _warm_run(live=2)
    assert len(busy) == 2 and busy[1] - busy[0] < 1.0, "a followed game under way: the quick turn"
    quiet = _warm_run(live=0)
    assert len(quiet) == 2 and quiet[1] - quiet[0] >= 1.4, "nothing followed: the slow turn"


def test_a_warm_turn_that_fails_says_so_once_and_keeps_turning():
    import io
    import server
    calls = []

    def fake(boards, fast_dir=None, now=None, behind=None):
        calls.append(1)
        if len(calls) >= 3:
            raise SystemExit
        raise OSError("disk")
    keep = (RL.snapshot, server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S, server._RL_WARM[0], sys.stderr)
    RL.snapshot = fake
    server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S = 0.01, 0.01
    server._RL_WARM[0] = None
    err = io.StringIO()
    sys.stderr = err
    try:
        server.report_live_warm(delay=0).join(5)
    finally:
        RL.snapshot, server.REPORT_LIVE_WARM_S, server.REPORT_LIVE_QUIET_S, server._RL_WARM[0], sys.stderr = keep
    assert len(calls) == 3, "a failed turn is followed by the next"
    assert err.getvalue().count("not made ahead") == 1, err.getvalue()


def test_the_heartbeat_says_when_it_was_made_how_long_it_took_and_whether_it_is_made_ahead():
    import launch
    import server
    assert '"report_live": _report_live_public(),' in (ROOT / "launch.py").read_text(encoding="utf-8")
    RL.forget()
    try:
        boards, _loads = _counting()
        t0 = 2_000_000.0
        RL.snapshot(boards, None, t0)
        RL.snapshot(boards, None, t0 + RL.CACHE_S + 1, behind=lambda make: True)
        got = RL.status()
        assert got["made"] == 1 and got["kept"] == 1 and got["took_s"] >= 0 and got["at"] >= int(time.time()) - 5
        assert (got["games"], got["live"], got["tickets"], got["picks"]) == (0, 0, 0, 0)
        keep = server._RL_WARM[0]
        server._RL_WARM[0] = None
        try:
            pub = launch._report_live_public()
        finally:
            server._RL_WARM[0] = keep
        assert pub["warm"] is False and pub["made"] == 1, pub
        assert set(pub) == {"at", "took_s", "made", "kept", "games", "live", "tickets", "picks", "warm"}, \
            "counts only: no ticket, no leg, no name on the public heartbeat"
    finally:
        RL.forget()
    assert RL.status()["made"] == 0

# ---- the live files ----------------------------------------------------------------------------------------------
def test_the_live_files_are_kept_by_the_one_read_longest_ago_never_emptied_whole():
    keep = SL.FILES_KEPT
    SL._FILES.clear()
    SL.FILES_KEPT = 4
    try:
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for i in range(6):
                p = Path(d) / f"f{i}.json"
                p.write_text(json.dumps({"i": i}))
                paths.append(p)
            for p in paths[:4]:
                SL._read(p)
            SL._read(paths[0])                     # read again: the last to go
            SL._read(paths[4])                     # one more: the one read longest ago goes (f1), not all of them
            assert len(SL._FILES) == 4 and str(paths[1]) not in SL._FILES and str(paths[0]) in SL._FILES
            SL._read(paths[5])
            assert len(SL._FILES) == 4 and str(paths[2]) not in SL._FILES
            # A file rewritten is read again, in its place.
            paths[3].write_text(json.dumps({"i": 33, "pad": "x" * 10}))
            assert SL._read(paths[3]) == {"i": 33, "pad": "x" * 10}
    finally:
        SL.FILES_KEPT = keep
        SL._FILES.clear()


def test_a_games_deep_file_is_held_by_its_box_rows_alone():
    SL._FILES.clear()
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "nba_401.json"
        p.write_text(json.dumps({"players": [{"player": "Jalen Brunson", "stats": {"pts": 26}}], "current": {},
                                 "plays": [{"text": "x"}] * 500, "box": {"a": 1}, "drives": []}))
        got = SL._read(p, SL.DEEP_KEYS)
        assert set(got) == {"players", "current"}, "the plays and the box are the game page's, not held here"
        assert SL._player_stats(got, "Jalen Brunson") == {"pts": 26}
    src = (ROOT / "engine" / "sliplive.py").read_text(encoding="utf-8")
    assert 'deep = _read(base / "pbp" / f"{league}_{key}.json", DEEP_KEYS)' in src
    assert "_FILES.clear()" not in src
    SL._FILES.clear()


# ---- the page ----------------------------------------------------------------------------------------------------
def _node(script):
    block = APP[APP.index("const RL_MS = 15000;"):APP.index("/* What a reader without the membership is shown")]
    src = """
let NOW = 1000000;
Date.now = () => NOW;
const _timers = [];
function setTimeout(fn, ms) { const t = { at: NOW + ms, fn, ms }; _timers.push(t); return t; }
function clearTimeout(t) { const i = _timers.indexOf(t); if (i >= 0) _timers.splice(i, 1); }
const listeners = {};
const document = { hidden: false, addEventListener: (ev, fn) => { (listeners[ev] = listeners[ev] || []).push(fn); } };
const navigator = {};
const state = { view: "recommended", sport: "nfl" };
const log = [];
let walled = false;
const isWalled = () => walled;
let answer = { at: 1, leagues: [], live: 1, tickets: 3, picks: 2 };
async function fetch(url) { log.push("fetch"); return { ok: true, json: async () => answer }; }
function loadReport() { log.push("script"); return Promise.resolve({}); }
function reportLiveDraw() { log.push("draw"); }
function requestIdleCallback(fn) { log.push("idle"); fn(); }
""" + block + "\n(async () => {\n" + script + "\n})().catch((e) => { console.error(e); process.exit(1); });"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
        path = fh.name
    try:
        out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_members_page_asks_ahead_with_the_script_and_the_tab_opens_on_it():
    got = _node("""
reportLiveAheadSoon();
await new Promise((r) => setImmediate(r));
const ahead = { log: log.splice(0), doc: !!_rl.doc, isAhead: _rl.ahead };
reportLiveAheadSoon();                        // once a page
await new Promise((r) => setImmediate(r));
const twice = log.splice(0);
// The tab opens five seconds later: drawn from the read in hand, nothing asked, its next turn kept.
NOW += 5000; state.view = "live";
await reportLiveAsk();
const opened = { log: log.splice(0), turns: _timers.map((t) => t.at - NOW), isAhead: _rl.ahead };
console.log(JSON.stringify({ ahead, twice, opened }));
""")
    assert got["ahead"] == {"log": ["idle", "fetch", "script"], "doc": True, "isAhead": True}, got
    assert got["twice"] == [], got
    assert got["opened"]["log"] == [] and got["opened"]["turns"] == [10000], got
    assert got["opened"]["isAhead"] is False, "the tab takes the read as its own: no age limit on it from here"


def test_a_finger_on_a_live_button_asks_and_a_reader_without_the_membership_is_not_asked_for():
    got = _node("""
const live = { closest: (sel) => sel === '[data-view="live"]' ? {} : null };
const other = { closest: () => null };
listeners.pointerdown.forEach((f) => f({ target: other }));
await new Promise((r) => setImmediate(r));
const elsewhere = log.splice(0);
listeners.pointerdown.forEach((f) => f({ target: live }));
await new Promise((r) => setImmediate(r));
const tapped = log.splice(0);
listeners.pointerdown.forEach((f) => f({ target: live }));        // a moment later: the read in hand stands
await new Promise((r) => setImmediate(r));
const again = log.splice(0);
NOW += 60000; walled = true;
listeners.pointerdown.forEach((f) => f({ target: live }));
await new Promise((r) => setImmediate(r));
const locked = log.splice(0);
console.log(JSON.stringify({ elsewhere, tapped, again, locked }));
""")
    assert got == {"elsewhere": [], "tapped": ["fetch", "script"], "again": [], "locked": []}, got


def test_a_read_that_lands_after_the_tab_opened_is_drawn_and_followed():
    got = _node("""
let release;
fetch = async () => {
  log.push("fetch");
  await new Promise((r) => { release = r; });
  return { ok: true, json: async () => answer };
};
const on = reportLiveAhead();
await new Promise((r) => setImmediate(r));
state.view = "live";
await reportLiveAsk();                        // the tab's own ask finds one on its way, and leaves it be
release();
await on;
console.log(JSON.stringify({ log, turns: _timers.map((t) => t.at - NOW), ahead: _rl.ahead }));
""")
    assert got["log"] == ["fetch", "script", "draw"], got
    assert got["turns"] == [15000] and got["ahead"] is False, got


def test_the_tab_brings_the_script_beside_the_read_and_asks_again_soon_for_a_kept_answer():
    got = _node("""
state.view = "live";
_rl.doc = { live: 1, tickets: 2, picks: 0 }; _rl.at = NOW - 20000;
answer = { at: 1, leagues: [], live: 1, tickets: 2, picks: 0, kept: true };
await reportLiveAsk();
const first = { log: log.splice(0), turns: _timers.map((t) => t.at - NOW) };
NOW += 3000;
answer = { at: 2, leagues: [], live: 1, tickets: 2, picks: 0 };
await _timers.shift().fn();
const second = { log: log.splice(0), turns: _timers.map((t) => t.at - NOW) };
// Another kept answer after a fresh one is asked again soon too; two in a row are not (one quick turn, never a loop).
NOW += 15000; answer = { at: 3, leagues: [], live: 1, tickets: 2, picks: 0, kept: true };
await _timers.shift().fn();
const third = _timers.map((t) => t.at - NOW);
NOW += 3000;
await _timers.shift().fn();
const fourth = _timers.map((t) => t.at - NOW);
console.log(JSON.stringify({ first, second, third, fourth }));
""")
    assert got["first"]["log"][:2] == ["script", "fetch"], "the script loads beside the read, not after it"
    assert got["first"]["turns"] == [3000], got
    assert got["second"]["log"][:2] == ["script", "fetch"] and got["second"]["turns"] == [15000], got
    assert got["third"] == [3000] and got["fourth"] == [15000], got


def test_a_visit_that_opens_on_the_live_tab_brings_the_script_beside_its_first_read():
    got = _node("""
state.view = "live";
state.data = { report_bets: [{ market: "receptions" }], game_parlays: { games: [] } };
await reportLiveAsk();
const member = log.splice(0);
// A reader without the membership: no report script, whatever the board says.
_rl.doc = null; _rl.at = 0; walled = true;
answer = { locked: true, at: 1, live: 1, games: 1, tickets: 3, picks: 2 };
await reportLiveAsk();
const locked = log.splice(0);
// A member's board with no report bet: the read alone first, the script only with a read that has one.
_rl.doc = null; _rl.at = 0; walled = false; state.data = { report_bets: [], game_parlays: { games: [] } };
answer = { at: 1, leagues: [], live: 0, tickets: 0, picks: 0 };
await reportLiveAsk();
const none = log.splice(0);
console.log(JSON.stringify({ member, locked, none }));
""")
    assert got["member"][:2] == ["script", "fetch"], got
    assert "script" not in got["locked"] and got["locked"][0] == "fetch", got
    assert got["none"] == ["fetch", "draw"], got


def test_a_lost_answer_is_asked_for_again_at_the_next_turn():
    """30 December 2026: an answer that did not come set no turn, so the parlays stood still until something else drew
    the tab (asked at 24 s, then not before 114 s on a page watched with one answer lost)."""
    got = _node("""
state.view = "live";
await reportLiveAsk();
const before = _timers.map((t) => t.at - NOW);
const turn = async () => { const t = _timers.shift(); NOW = t.at; log.splice(0); await t.fn(); return { log: log.splice(0), turns: _timers.map((x) => x.at - NOW) }; };
const good = fetch;
fetch = async () => { log.push("fetch"); throw new Error("offline"); };
const lost = await turn();
fetch = async () => { log.push("fetch"); return { ok: false, status: 502 }; };
const again = await turn();
const kept = _rl.doc && _rl.doc.at;
fetch = good; answer = { ...answer, at: 9 };
const back = await turn();
// Left for another page meanwhile: the turn that was set asks nothing and sets no other.
fetch = async () => { log.push("fetch"); throw new Error("offline"); };
await turn();
state.view = "record";
const left = await turn();
// A reader without the membership waits the longer turn after a lost answer too.
state.view = "live"; _rl.doc = { locked: true, live: 1 }; _rl.at = 0; _timers.length = 0;
await reportLiveAsk();
const locked = _timers.map((t) => t.at - NOW);
console.log(JSON.stringify({ before, lost, again, kept, back, at: _rl.doc.at, left, locked }));
""")
    assert got["before"] == [15000], got
    assert got["lost"] == {"log": ["script", "fetch"], "turns": [15000]}, (got["lost"], "asked again fifteen seconds later")
    assert got["again"]["turns"] == [15000] and got["kept"] == 1, (got, "and the answer in hand stands meanwhile")
    assert got["back"]["log"] == ["script", "fetch", "script", "draw"] and got["back"]["turns"] == [15000], got
    assert got["left"] == {"log": [], "turns": []} and got["locked"] == [60000], got


def test_an_ask_that_failed_does_not_make_an_old_answer_new():
    """A page read ahead of the Live tab, left for an hour and opened with the connection down: the failed ask moved the
    one clock on, and the hour-old parlays were drawn as if they had just come."""
    got = _node("""
await reportLiveAhead();
const came = _rl.got === NOW && _rl.ahead;
NOW += 3600000; state.view = "live";
fetch = async () => { log.push("fetch"); throw new Error("offline"); };
await reportLiveAsk();
const old = _rl.ahead && NOW - _rl.got > RL_AHEAD_MAX_MS;
fetch = async () => ({ ok: true, json: async () => answer });
NOW += 15000;
await reportLiveAsk();
console.log(JSON.stringify({ came, old, now: _rl.got === NOW && !_rl.ahead }));
""")
    assert got == {"came": True, "old": True, "now": True}, got


def test_the_panel_never_opens_on_an_old_read_asked_ahead_and_a_new_read_redraws_on_a_still_page():
    live = APP[APP.index("function renderLivePicks() {"):APP.index("function renderTeamForm()")]
    assert "rlR.livePanel(_rl.ahead && Date.now() - _rl.got > RL_AHEAD_MAX_MS ? null : _rl.doc, state.sport," in live
    assert "const RL_AHEAD_MAX_MS = 120000;" in APP and "const RL_AGAIN_MS = 3000;" in APP
    draw = APP[APP.index("function reportLiveDraw() {"):APP.index("function reportLiveSlot(")]
    assert "if (first || typeof whenStill !== \"function\") renderLivePicks();" in draw
    assert 'else whenStill("live-report", () => { if (state.view === "live") renderLivePicks(); });' in draw
    load = APP[APP.index("async function _loadNow(quiet = false) {"):]
    load = load[:load.index("\n}\n")]
    assert 'prefetchLeaguesSoon();\n  if (typeof reportLiveAheadSoon === "function") reportLiveAheadSoon();' in load, \
        "asked ahead once a page, after its first board"


def test_in_a_browser_the_live_tab_opens_on_its_parlays_without_asking_again():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    sys.path.insert(0, str(ROOT / "tests"))
    lt = importlib.import_module("test_the_live_tab_draws_every_report_bet_by_game")
    RL.forget()
    with tempfile.TemporaryDirectory() as d:
        doc = RL.snapshot({"nfl": lt.BOARD}, lt._fast(d, "live", "live"), time.time())
    RL.forget()
    assert doc["tickets"] == 3 and doc["live"] == 2
    board = json.dumps({"sport": "nfl", "generated_from": "live", "games": [], "recommendations": [],
                        "most_likely": [], "player_stats": {}, "report_bets": [], "game_parlays": {"games": []}})
    asked = []
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/recommendations*", "**/data/recommendations.json*", "**/api/board/*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))

                def report_live(route):
                    asked.append(time.time())
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(doc))
                page.route("**/api/report_live*", report_live)
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#recommended", wait_until="load")
                page.wait_for_function("() => typeof switchView === 'function' && typeof _rl !== 'undefined'",
                                       timeout=20000)
                # Asked ahead while the page sat idle on Home, with the report's script.
                page.wait_for_function("() => _rl.doc && _rl.doc.tickets === 3 && !!window.QBReport", timeout=20000)
                assert len(asked) == 1, asked
                got = page.evaluate("""async () => {
                  const t0 = performance.now();
                  switchView("live");
                  for (let i = 0; i < 400; i++) {
                    const host = document.getElementById("live-picks");
                    if (host && host.querySelector(".grl-game")) break;
                    await new Promise((r) => setTimeout(r, 10));
                  }
                  const host = document.getElementById("live-picks");
                  return { ms: performance.now() - t0, games: host ? host.querySelectorAll(".grl-game").length : -1,
                           text: host ? host.textContent : "" };
                }""")
                assert got["games"] >= 1, got
                assert got["ms"] < 1500, f"the parlays drew {got['ms']:.0f} ms after the tab opened"
                assert "Nico Collins" in got["text"], got["text"][:400]
                page.wait_for_timeout(800)
                assert len(asked) == 1, "the read in hand stands: the tab does not ask again at once"
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
