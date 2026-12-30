"""A live game stays on the Live tab when one ask for the scores is lost (web/js/app.js fetchAllLive; 29 December 2026).

The tab asks every five seconds while a game is on. One ask lost in a lift took every game off it, and with no game on it
the tab stopped asking: on a phone with an NBA game live, the scores were still gone 45 seconds after the connection was
back, under "Nothing from it has loaded in this visit". A scoreboard that does not answer keeps its last games for a minute
now, and after that the tab asks again by itself.

Since 30 December the games stand for longer than that minute too (a score never goes back to the board's older one,
tests/test_an_outage_never_reads_as_a_quiet_night.py), so the tab says over the cards which scores it cannot reach and from
when the ones on it are. Before, only the chip by the date changed colour.

CONTROL: on the code before, the first and the last fail (the game goes with the first lost ask; nothing asks again). The
second holds the other side: kept through a 404, it fails.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
APP = (Path(__file__).resolve().parents[1] / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name):
    i = re.search(r"^(async )?function %s\(" % name, APP, re.M).start()
    return APP[i:APP.index("\n}\n", i) + 2]


def _run(body):
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    i = APP.index("const MISS_KEEP_MS")
    js = """
let t = 1e12, say = {}, drawn = 0, _liveAll = { at: 0, games: [] }, _liveBoards = {}, _liveFeedState = {};
Date.now = () => t;
const LIVE_FEEDS = { nfl: "b/nfl", nba: "b/nba" }, LIVE_FAST = { nfl: "nfl", nba: "nba" }, SPORT_META = { nfl: {}, nba: {} };
const LIVE_READ_MS = 4000, LIVE_IDLE_READ_MS = 30000, LIVE_BOARD_MS = 30000, LIVE_BOARD_WAIT_MS = 1, _boardFor = "";
const state = { view: "live", sport: "mlb", data: null }, settings = () => ({}), applyTeamColors = () => {};
const whenStill = (k, f) => f(), renderLiveBoard = () => { drawn++; }, oneAsk = (k, go) => go();
const G = { away: "BOS", home: "ATL", live: { state: "live" } };
async function fetch(u) { const a = say[u]; if (!a) throw new Error("net");
  return { ok: a === 200, status: a, json: async () => { if (say.torn) throw new Error("half a file"); return { games: u === "nba" ? [G] : [] }; } }; }
""" + APP[i:APP.index("\n}\n", i) + 2] + "\n" + _fn("stampMs") + "\n" + _fn("fetchAllLive") + "\n" + _fn("liveUnread") + """
const up = { nfl: 200, nba: 200, "b/nfl": 404, "b/nba": 404 };
const ask = async (answers, later) => { t += later; say = answers; const g = await fetchAllLive(); return [g.length, liveUnread("all", _liveFeedState), liveUnread("nba", _liveFeedState)]; };
(async () => { const out = []; """ + body + """ process.stdout.write(JSON.stringify(out)); process.exit(0); })();
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_game_stays_and_after_a_minute_its_scores_count_as_lost():
    got = _run("""out.push(await ask(up, 0), await ask({}, 5000), await ask({ ...up, nba: 502 }, 5000), await ask({ ...up, torn: 1 }, 5000),
      await ask({}, 40000), await ask({}, 10000)); const since = _liveFeedState.nba.from; out.push(await ask(up, 31000), since, _liveFeedState.nba.from || 0);""")
    if got is not None:
        assert got[0] == [1, False, False]
        assert got[1:5] == [[1, False, False]] * 4, (got, "nothing answered, a 502, half a file, and 55 s on")
        assert got[5] == [1, False, True], (got[5], "past the minute the game stands, and its scores count as lost")
        assert got[6] == [1, False, False], got[6]
        assert got[7:] == [1e12, 0], (got[7:], "from when the scores that stand are: the last answer's own moment")


def test_the_tab_says_which_scores_it_cannot_reach_and_from_when_they_are():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    js = """
      const icon = () => "", lgCode = (s) => s.toUpperCase(), tzTime = (t) => `T${t}`;
    """ + _fn("liveLostHTML") + """
      const on = (...s) => s.map((sport) => ({ sport, g: {} })), words = (g, f) => liveLostHTML(g, f).replace(/<[^>]*>/g, "").trim();
      const down = (from) => ({ ok: false, down: true, from }), up = { ok: true };
      process.stdout.write(JSON.stringify([words(on("nba", "nba", "nhl"), { nba: down(5), nhl: up }), words(on("nba", "nhl"), { nba: down(9), nhl: down(4) }),
        words(on("nba", "nhl", "nfl"), { nba: down(NaN), nhl: down(), nfl: down(undefined) }), words(on("nba"), { nba: up, nhl: down(5) }),
        words(on("nba"), {}), words([], { nba: down(5) }), words(on("nba"), { nba: { ok: false, down: false } })]));
    """
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    got = json.loads(r.stdout)
    assert got[0] == "We can’t reach the live NBA scores right now. These are from T5. We keep trying.", got[0]
    assert got[1] == "We can’t reach the live NBA and NHL scores right now. These are from T4. We keep trying.", (got[1], "the older of the two")
    assert got[2] == "We can’t reach the live NBA, NHL and NFL scores right now. We keep trying.", (got[2], "no time known: none is said")
    assert got[3:] == ["", "", "", ""], (got[3:], "nothing about a league with no game on the page, or one that answered")
    # A lost scoreboard changes no score, so it counts as a change by itself: the tab redraws and says it, and again when it is back.
    i = APP.index("const liveSig = (games)")
    js = "const _liveAll = {}, _liveFeedState = {};" + APP[i:APP.index("));\n", i) + 3] + """
      const g = [{ sport: "nba", g: { away: "BOS", home: "ATL", live: {} } }], a = liveSig(g); _liveFeedState.nba = { ok: true }; const b = liveSig(g);
      _liveFeedState.nba = { down: true }; const c = liveSig(g); process.stdout.write(JSON.stringify([a === b, b === c]));"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and json.loads(r.stdout) == [True, False], (r.stdout, r.stderr[-600:])


def test_a_scoreboard_that_says_the_game_is_gone_is_believed():
    got = _run("""out.push(await ask(up, 0), await ask({ ...up, nba: 404 }, 5000));""")
    if got is not None:
        assert got == [[1, False, False], [0, False, False]], got


def test_the_tab_asks_again_by_itself_and_knows_when_the_scores_last_came():
    got = _run("""await ask({}, 0); _misses.forEach((go) => go()); out.push(drawn, _liveAll.at);
      await ask(up, 1000); await ask({ ...up, nfl: 0 }, 5000); await ask({ ...up, nfl: 0 }, 70000); _misses.forEach((go) => go()); out.push(drawn);
      state.view = "edge"; await ask({}, 90000); _misses.forEach((go) => go()); out.push(drawn);""")
    if got is not None:
        assert got == [1, 0, 1, 1], (got, "drawn again on the Live tab with no game on; a game on it has its own clock; no other page")
    draw = _fn("renderLiveBoard")
    assert "_lastGood.set(`live_${s}`, h.at)" in draw and "scores`, `live_${_liveChip}`)" in draw, "the card's own sentence"


def test_in_a_browser_the_tab_says_it_over_the_cards_and_stops_when_the_scores_are_back():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    live = {"state": "live", "period": "Q3", "clock": "4:10", "home_score": 58, "away_score": 60}
    strip = {"generated_at": "2026-12-30T01:39:50Z", "games": [{"event_id": "1", "home": "ATL", "away": "CHI", "live": live},
                                                              {"event_id": "2", "home": "BOS", "away": "MIA", "live": live}]}
    srv, port = rendercheck._serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            cx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
            cx.add_init_script("""try{for(const k of ['qb-seen-intro','qb_intro_v1','qb.tour'])localStorage.setItem(k,'1')}catch(e){}
              { const now = Date.now; let on = 0; window.__later = (ms) => { on += ms; }; Date.now = () => now() + on; }""")
            page = cx.new_page()
            errors, down = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def answer(route):
                path = route.request.url.split("?")[0].split("/", 3)[-1]
                if path.startswith("api/billing/status"):
                    return route.fulfill(status=200, content_type="application/json",
                                         body=json.dumps({"paywall": False, "account_wall": False, "entitled": True}))
                if down:
                    return route.abort()
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(strip)) if path == "data/live_nba.json" \
                    else route.fulfill(status=404, body="")
            page.route("**/data/**", answer)
            page.route("**/api/**", answer)
            page.goto(f"http://127.0.0.1:{port}/index.html#live", wait_until="load")
            page.wait_for_selector("#live-board .lb-chip[data-chip=all]", state="visible", timeout=20000)
            page.evaluate("document.querySelector('#live-board .lb-chip[data-chip=all]').click()")
            page.wait_for_selector("#live-board .lb-card", state="visible", timeout=8000)
            read = """() => { const h = document.getElementById("live-board"), p = h.querySelector("p[role=status]"), c = h.querySelector(".lb-card");
              return { cards: h.querySelectorAll(".lb-card").length, said: p ? p.innerText.trim() : "", over: !!p && p.getBoundingClientRect().bottom <= c.getBoundingClientRect().top + 1 }; }"""

            def until(ok):
                for _ in range(70):
                    got = page.evaluate(read)
                    if ok(got):
                        break
                    page.wait_for_timeout(200)
                return got
            assert page.evaluate(read) == {"cards": 2, "said": "", "over": False}
            down.append(True)
            page.wait_for_timeout(7000)                      # one of the tab's own five-second asks, lost
            assert page.evaluate(read) == {"cards": 2, "said": "", "over": False}, "inside the minute nothing is said"
            page.evaluate("__later(61000)")
            got = until(lambda g: g["said"])
            assert re.fullmatch(r"We can’t reach the live NBA scores right now\. These are from \d{1,2}:\d\d [AP]M( \w+)?\. We keep trying\.", got["said"]), got
            assert got["cards"] == 2 and got["over"], got
            down.clear()
            got = until(lambda g: not g["said"])
            assert got == {"cards": 2, "said": "", "over": False} and not errors, (got, errors)
        finally:
            b.close()
            srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
