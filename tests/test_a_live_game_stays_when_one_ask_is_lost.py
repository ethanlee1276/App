"""A live game stays on the Live tab when one ask for the scores is lost (web/js/app.js fetchAllLive; 29 December 2026).

The tab asks every five seconds while a game is on. One ask lost in a lift took every game off it, and with no game on it
the tab stopped asking: on a phone with an NBA game live, the scores were still gone 45 seconds after the connection was
back, under "Nothing from it has loaded in this visit". A scoreboard that does not answer keeps its last games for a minute
now, and after that the tab asks again by itself.

CONTROL: on the code before, the first and the last fail (the game goes with the first lost ask; nothing asks again). The
second holds the other side: kept through a 404, it fails.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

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
""" + APP[i:APP.index("\n}\n", i) + 2] + "\n" + _fn("fetchAllLive") + "\n" + _fn("liveUnread") + """
const up = { nfl: 200, nba: 200, "b/nfl": 404, "b/nba": 404 };
const ask = async (answers, later) => { t += later; say = answers; const g = await fetchAllLive(); return [g.length, liveUnread("all", _liveFeedState), liveUnread("nba", _liveFeedState)]; };
(async () => { const out = []; """ + body + """ process.stdout.write(JSON.stringify(out)); process.exit(0); })();
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_game_stays_for_a_minute_and_then_the_card_says_so():
    got = _run("""out.push(await ask(up, 0), await ask({}, 5000), await ask({ ...up, nba: 502 }, 5000), await ask({ ...up, torn: 1 }, 5000),
      await ask({}, 40000), await ask({}, 10000), await ask(up, 31000));""")
    if got is not None:
        assert got[0] == [1, False, False]
        assert got[1:5] == [[1, False, False]] * 4, (got, "nothing answered, a 502, half a file, and 55 s on")
        assert got[5] == [0, False, True], (got[5], "past the minute the scores are not shown as live")
        assert got[6] == [1, False, False], got[6]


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


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
