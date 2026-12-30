"""One lost request does not take a live game off the screen (web/js/detail.js renderPbpPage, web/js/app.js pbpStripGames).

Found 30 December 2026, reading the page beside the outage cards: a game's page asks for its file every five seconds, and one
request a phone lost (a lift, a tunnel) put "No play-by-play for this game yet" over a game that was being watched, and took
the row of the night's other games away, until the next request came back. The last copy that came stays up now. With no copy
to keep the page says "Couldn't load this game", with a Retry, where it used to say there was no play-by-play.

CONTROL: on the code before, the second read below hands back no game, and the strip hands back an empty night.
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
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _fn(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1800:]
    return json.loads(r.stdout)


#: The reading half of the page: everything up to "moved on while fetching", which is where the drawing starts.
def _reads():
    page = _fn(DETAIL, "async function renderPbpPage(tick) {")
    head = page[:page.index('  if (state.view !== "pbp") return;')]
    kept = DETAIL[DETAIL.index("let _pbpKept = "):].split("\n", 1)[0] if "let _pbpKept = " in DETAIL else ""
    lost = "lost" if "let lost" in head else "null"
    return f"{kept}\n{head}\n  return {{ d, raw, lost: {lost}, strip }};\n}}\n"


STAGE = """
const document = { getElementById: () => ({ querySelectorAll: () => [] }) }, window = {};
let _pbpTimer = null; const track = () => {}, pbpBack = () => ({ label: "Back", view: "live" }), pressureWarm = async () => {};
const PBP_LEFT_LIVE_ASKED = new Set(), PBP_ARCHIVE = new Map(), pbpLeftLive = () => false;
const state = { view: "pbp", pbp: { league: "nba", event: "401" } };
const file = (body, status = 200) => ({ ok: status < 300, status, text: async () => JSON.stringify(body), json: async () => body });
let say, archive;                                  // what the site answers to the game's file, and to the archive
const boardFetch = async () => { const r = say; if (r instanceof Error) throw r; return r; };
const fetch = async () => { if (archive instanceof Error) throw archive; return archive; };
const _pbpStrip = { league: "nba", games: [{ event_id: "401" }] }, pbpStripGames = async () => _pbpStrip.games;
"""


def test_the_last_copy_stays_when_a_request_is_lost_and_an_answer_is_believed():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    js = STAGE + _fn(DETAIL, "async function pbpArchived(league, event) {") + _reads() + """
(async () => {
  const out = {}, game = { event_id: "401", live: { state: "live" }, plays: [1, 2] }, gone = new Error("Failed to fetch");
  say = file(game); archive = file({}, 404);
  out.first = await renderPbpPage();
  say = gone; archive = gone;                      // the phone has no signal
  out.lost = await renderPbpPage(true);
  say = file({}, 502); archive = file({}, 503);    // the site is down
  out.down = await renderPbpPage(true);
  state.pbp = { league: "nba", event: "402" };     // another game, opened while nothing answers
  out.other = await renderPbpPage();
  say = file({}, 404); archive = file({}, 503);    // no live file, and the feed behind the archive is down
  out.feed = await renderPbpPage();
  archive = file({}, 404);                         // an answer: there is no such game
  out.none = await renderPbpPage();
  state.pbp = { league: "nba", event: "401" };     // the first again, its file gone for good: the answer wins over the copy
  out.gone = await renderPbpPage();
  console.log(JSON.stringify(out));
})();"""
    got = _node(js)
    assert got["first"]["d"]["plays"] == [1, 2] and not got["first"]["lost"]
    for when in ("lost", "down"):
        assert got[when]["d"] and got[when]["d"]["plays"] == [1, 2], (when, "the game being watched was taken off the screen")
        assert got[when]["raw"] == got["first"]["raw"], "the same bytes, so the page is not drawn again for nothing"
        assert got[when]["strip"] == got["first"]["strip"], (when, "and the row of the night's games stays with it")
    assert got["other"]["d"] is None and got["other"]["lost"] is True, "never another game's copy"
    assert got["feed"]["d"] is None and got["feed"]["lost"] is True
    assert got["none"]["d"] is None and got["none"]["lost"] is False, "no such game is an answer, not an outage"
    assert got["gone"]["d"] is None and got["gone"]["lost"] is False


def test_the_row_of_games_stays_when_the_scoreboard_does_not_answer():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    js = """
const PBP_POLL_MS = 5000, LIVE_FAST = { nba: "data/live_nba.json", nhl: "data/live_nhl.json" };
let _pbpStrip = { at: 0, league: "", games: [] }, say;
const boardFetch = async () => { if (say instanceof Error) throw say; return say; };
const file = (games, status = 200) => ({ ok: status < 300, status, json: async () => ({ games }) });
""" + _fn(APP, "async function pbpStripGames(league) {") + """
(async () => {
  const out = {}, later = () => { _pbpStrip.at -= 60000; };
  say = file([{ event_id: "2", live: { state: "scheduled" } }, { event_id: "1", live: { state: "live" } }]);
  out.first = await pbpStripGames("nba"); later();
  say = new Error("Failed to fetch"); out.lost = await pbpStripGames("nba");
  say = file([], 500); out.down = await pbpStripGames("nba");
  out.other = await pbpStripGames("nhl");
  say = file([]); out.quiet = await pbpStripGames("nba"); later();
  say = file([], 404); out.none = await pbpStripGames("nba");
  console.log(JSON.stringify(Object.fromEntries(Object.entries(out).map(([k, v]) => [k, v.map((g) => g.event_id)]))));
})();"""
    got = _node(js)
    assert got["first"] == ["1", "2"], "the live one first"
    assert got["lost"] == ["1", "2"] and got["down"] == ["1", "2"], (got, "the row of games came and went with one request")
    assert got["other"] == [], "never another league's games"
    assert got["quiet"] == [] and got["none"] == [], "an empty night is an answer"


def test_the_page_says_it_could_not_load_and_retry_draws_it():
    page = _fn(DETAIL, "async function renderPbpPage(tick) {")
    assert '${lost ? outageHTML("this game") : emptySlate("stadium", "No play-by-play for this game yet",' in page
    draws = APP[APP.index("const RETRY_DRAWS"):]
    assert 'pbp: "renderPbpPage"' in draws[:draws.index("};")]


def test_in_a_browser_the_game_stays_and_another_one_says_it_could_not_load():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    import test_the_nba_live_page as TB
    doc = TB._deep()
    ev = "401810010"
    row = {"event_id": ev, "home": doc["home"], "away": doc["away"], "live": doc["live"]}
    strip = {"games": [row, {"event_id": "401810011", "home": "BOS", "away": "MIA", "live": dict(doc["live"])}]}
    srv, port = rendercheck._serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            cx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
            cx.add_init_script("try{for(const k of ['qb-seen-intro','qb_intro_v1','qb.tour'])localStorage.setItem(k,'1')}catch(e){}")
            page = cx.new_page()
            errors, down, asked = [], [], []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def answer(route):
                path = route.request.url.split("?")[0].split("/", 3)[-1]
                if path.startswith("api/billing/status"):
                    return route.fulfill(status=200, content_type="application/json",
                                         body=json.dumps({"paywall": False, "account_wall": False, "entitled": True}))
                if down:
                    asked.append(path)
                    return route.abort()
                body = {f"data/pbp/nba_{ev}.json": doc, "data/live_nba.json": strip,
                        "data/pbp/nba_401810011.json": dict(doc, event_id="401810011")}.get(path)
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(body)) if body \
                    else route.fulfill(status=404, body="")
            page.route("**/data/**", answer)
            page.route("**/api/**", answer)
            page.goto(f"http://127.0.0.1:{port}/index.html#pbp/nba/{ev}", wait_until="load")
            page.wait_for_selector("#pbp-body .hc-stage", state="visible", timeout=20000)
            read = """() => { const h = document.getElementById("pbp-body");
              return { stage: h.querySelectorAll(".hc-stage").length, chips: h.querySelectorAll(".pbp-chip").length,
                none: h.innerText.includes("No play-by-play"), out: h.innerText.includes("Couldn’t load this game"),
                retry: h.querySelectorAll("[data-retry]").length, card: h.querySelectorAll(".outage .es-icon svg.ea").length }; }"""
            before = page.evaluate(read)
            assert before["stage"] == 1 and before["chips"] == 2, before
            down.append(True)
            seen = []
            for _ in range(48):                          # two of the page's own five-second asks, each tried twice
                seen.append(page.evaluate(read))
                page.wait_for_timeout(250)
            assert sum(1 for a in asked if a == f"data/pbp/nba_{ev}.json") >= 2, (asked, "the page went on asking")
            bad = [s for s in seen if s["stage"] != 1 or s["none"] or s["out"] or s["chips"] != 2]
            assert not bad, ("the game left the screen", bad[:2])
            page.evaluate("document.querySelector('[data-pbp-tab=plays]').click()")     # a tab works on the kept copy
            page.wait_for_timeout(1500)
            assert page.evaluate("document.querySelector('.pbp-panel').dataset.pbpPanel") == "plays"
            page.evaluate("openPbp('nba', '401810011')")
            for _ in range(40):
                got = page.evaluate(read)
                if got["out"]:
                    break
                page.wait_for_timeout(200)
            assert got["out"] and got["retry"] == 1 and got["card"] == 1 and not got["none"] and not got["stage"], got
            down.clear()
            page.evaluate("document.querySelector('#pbp-body [data-retry]').click()")
            page.wait_for_selector("#pbp-body .hc-stage", state="visible", timeout=8000)
            assert not page.evaluate(read)["out"] and not errors, errors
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
