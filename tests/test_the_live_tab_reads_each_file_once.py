#!/usr/bin/env python3
"""THE LIVE TAB ON A SLOW PHONE (29 December 2026).

Measured on a phone-sized page, slow 4G and a processor four times slower, football and basketball in progress: the
games came 9.4 seconds in, under bets that had been drawn at 6.5, and pushed them 530 pixels down (layout shift 0.62,
where 0.1 is the most a page should move). Three causes, each held here by running the page's own functions in node:

  the tab, its strip and its clock asked at once, and all fourteen files came down twice;
  a score waited for its league's board (260 KB for seven, beside 25 KB of scoreboards), and for the standings;
  the league on screen has its board already, and 205 KB of it was sent again.

After: 0.01, and the games at 6.4 seconds with the bets under them.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text()


def _cut(start):
    i = APP.index(start)
    return APP[i:APP.index("\n}\n", i) + 3]


def _run(body, tail, viewed=None):
    """The real fetchAllLive over a stub network: a scoreboard answers in 10 ms, a board in BOARD_MS."""
    js = """
const asked = {}; const drawn = [];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const LIVE_FEEDS = { nfl: "data/recommendations.json", nba: "data/nba.json" };
const LIVE_FAST = { nfl: "data/live_nfl.json", nba: "data/live_nba.json" };
const SPORT_META = { nfl: { api: "/n" }, nba: { api: "/b" } };
const LIVE_READ_MS = 4000, LIVE_IDLE_READ_MS = 30000, LIVE_BOARD_MS = 30000, LIVE_BOARD_WAIT_MS = 40, BOARD_MS = 300;
let _liveAll = { at: 0, games: [], finals: [], all: [] }, _liveBoards = {}, _liveFeedState = {}, _cfbTeams, _cbbTeams;
const state = { view: "live", sport: "nfl", data: VIEWED }; const _boardFor = "/n";
const settings = () => ({}); const applyTeamColors = () => {};
const renderLiveBoard = () => drawn.push(1); const whenStill = (k, fn) => fn();
const game = (live) => ({ away: "A", home: "B", live });
async function fetch(url) {
  asked[url] = (asked[url] || 0) + 1;
  const fast = url.includes("live_");
  await wait(fast ? 10 : BOARD_MS);
  return { ok: true, status: 200, json: async () => fast ? { games: [game({ state: "live" })], generated_at: "x" }
    : { games: [{ ...game({}), odds_grid: 1 }], game_bets: [] } };
}
""".replace("VIEWED", json.dumps(viewed)) + _cut("function oneAsk(key, make)") + body + tail
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_three_callers_at_once_share_one_read():
    got = _run(_cut("async function fetchAllLive() {"), """
(async () => { const r = await Promise.all([fetchAllLive(), fetchAllLive(), fetchAllLive()]);
  console.log(JSON.stringify({ asked, same: r[0] === r[1] && r[1] === r[2], n: r[0].length })); process.exit(0); })();""")
    assert set(got["asked"].values()) == {1}, got
    assert got["same"] and got["n"] == 2, got


def test_a_score_does_not_wait_for_the_board_and_the_odds_follow():
    got = _run(_cut("async function fetchAllLive() {"), """
(async () => { const t = Date.now(); const first = await fetchAllLive(); const took = Date.now() - t;
  const early = drawn.length; await wait(BOARD_MS + 60);
  const then = await fetchAllLive();
  console.log(JSON.stringify({ took, early, n: first.length, bare: first.every((x) => !x.g.odds_grid), later: drawn.length,
    odds: then.every((x) => x.g.odds_grid === 1), asked })); process.exit(0); })();""")
    assert got["n"] == 2 and got["took"] < 200, (got, "the games came with the boards, not with the scoreboards")
    assert got["bare"] and got["early"] == 0
    assert got["later"] == 1 and got["odds"], (got, "the odds never came to the cards")
    assert got["asked"]["data/nba.json"] == 1, (got, "a board that landed late is not asked for again")


def test_the_board_on_screen_is_not_sent_twice():
    got = _run(_cut("async function fetchAllLive() {"), """
(async () => { const r = await fetchAllLive(); await wait(BOARD_MS + 60); await fetchAllLive();
  console.log(JSON.stringify({ asked, odds: r.find((x) => x.sport === "nfl").g.odds_grid })); process.exit(0); })();""",
               viewed={"games": [{"away": "A", "home": "B", "live": {}, "odds_grid": 7}]})
    assert "data/recommendations.json" not in got["asked"], got
    assert got["odds"] == 7, (got, "the card lost the odds the page was holding")


def test_a_game_page_asks_the_scoreboards_and_the_tab_then_asks_the_boards():
    got = _run(_cut("async function fetchAllLive() {"), """
(async () => { state.view = "game"; const r = await fetchAllLive(); const first = { ...asked };
  state.view = "live"; await fetchAllLive(); await wait(BOARD_MS + 60); const t = await fetchAllLive();
  console.log(JSON.stringify({ n: r.length, first, asked, odds: t.every((x) => x.g.odds_grid === 1) })); process.exit(0); })();""")
    assert got["n"] == 2 and set(got["first"]) == {"data/live_nfl.json", "data/live_nba.json"}, got
    assert got["asked"]["data/nba.json"] == 1 and got["odds"], (got, "the tab shows the bare rows the game page left")


def test_the_standings_are_asked_for_once_and_do_not_hold_the_games():
    got = _run(_cut("async function loadStandings(sport) {"), """
let _standingsCache = {}; const boardFetch = fetch;
(async () => { await Promise.all([loadStandings("nfl"), loadStandings("nfl"), loadStandings("nba")]); await loadStandings("nfl");
  console.log(JSON.stringify(asked)); process.exit(0); })();""")
    assert got == {"data/standings_nfl.json": 1, "data/standings_nba.json": 1}, got
    board = _cut("async function renderLiveBoard() {")
    assert "await pressureWarm(" not in board, "the games wait for the standings again"
    assert "warm.then(() => { if (state.view === \"live\") renderLiveBoard(); });" in board, "and draw again when they land"


def test_the_bets_are_drawn_once_an_opening_and_under_the_scoreboard():
    """29 December 2026, the NFL's 11,800 elements of bets: opened from another page, they were drawn six times for the
    same words (the board, the scoreboard, the tables, the wait), and first before the games above them, which pushed
    them 576 px down the phone (layout shift 1.17 on the way from another page)."""
    fn = APP[APP.index("function renderLivePicks() {"):]
    fn = fn[:fn.index("\n}\n") + 3]
    head = fn[fn.index("  if (!host) return;\n"):fn.index("  /* THE PHASE COMES FROM THE FAST FEED")]
    tail = fn[fn.index("  // The names a drawn face makes up"):fn.index("  /* FOLDED AS IT IS DRAWN")]
    tail = "  const html = NOW;\n" + tail
    r = subprocess.run(["node", "-e", """
let WROTE = 0, NOW = ""; const above = { firstElementChild: null };
const host = { get firstElementChild() { return this.h ? {} : null; }, h: "", set innerHTML(v) { WROTE++; this.h = v; } };
const document = { getElementById: (id) => (id === "live-board" ? above : host) };
function renderLivePicks() {
""" + head + tail + """}
const face = (uid, who) => `<svg aria-label="${who}"><defs><radialGradient id="${uid}bg"/></defs><circle fill="url(#${uid}bg)"/></svg>`;
const out = [], draw = (html) => { NOW = html; renderLivePicks(); out.push(WROTE); };
draw(face("axg2jnt", "Cam Ward"));                       // opened from another page: nothing stands above yet
above.firstElementChild = {}; renderLivePicks.hold = true;
draw(face("axg2jnt", "Cam Ward"));                       // the wait's card is up, the games are not
renderLivePicks.hold = false;
draw(face("axg2jnt", "Cam Ward"));                       // with the games
draw(face("a5yogcb", "Cam Ward")); draw(face("a3yg9yn", "Cam Ward"));   // the tables, the reports: nothing new
draw(face("a3yg9yn", "Bo Nix"));                         // news
console.log(JSON.stringify([out, host.h.includes("a3yg9yn")]));"""], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    assert json.loads(r.stdout) == [[0, 0, 1, 1, 1, 2], True], r.stdout


def test_a_connection_that_hangs_does_not_hold_the_tab():
    """29 December 2026, the check before the release: one read shared by every caller is one hung connection shared by
    every caller. After half a minute the next caller asks afresh, and the old answer landing late breaks nothing."""
    got = _run("", """
(async () => { let clock = 1000, n = 0; Date.now = () => clock; const lets = [];
  const ask = () => oneAsk("live", () => { n++; return new Promise((r) => lets.push(r)); });
  const first = ask(), out = []; clock += 29000; out.push(ask() === first, n);
  clock += 2000; const next = ask(); out.push(next !== first, n);
  lets[0]("old"); await first; out.push(ask() === next, n);      // the late one does not clear the new one's place
  lets[1]("new"); out.push(await next); ask(); out.push(n);      // and an answered one is asked again
  console.log(JSON.stringify(out)); process.exit(0); })();""")
    assert got == [True, 1, True, 2, True, 2, "new", 3], got


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed.")
