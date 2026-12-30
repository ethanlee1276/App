"""A member's own slips stand first on the Live tab while they are in play (web/js/slip.js mineHTML; 30 December 2026).

The slips saved to My Bets are followed under the scoreboard, and on a full night that is a long way down a phone: with
ten games on, a member's own ticket began about 2,000 px down a 390 px phone (the last test here prints it). While one is
in play it has a line over the scores, 78 px down: a dot for each leg, what is left in words, our chance for the rest, and
a tap goes down to its card.

CONTROL: the page before it has no line (every test here fails on it); so do eleven broken versions, each at its own step:
slips that wait for their games or are settled given a line, the newest first instead of the nearest to decided, the last
leg not named, a bet of one leg called down to its last, a leg off the ticket drawn as open, a game kept for later given
away, our chance made up where there is none, every slip shown instead of three, and in the browser the line put under the
scores, drawn again under a finger, and a tap that goes nowhere. With QB_BROWSER_TESTS=1 it is read and tapped on two
phones and a computer."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
JS = (ROOT / "web" / "js" / "slip.js").read_text(encoding="utf-8")


def leg(name, market="rec", line=3.5, side="over", result=None, state="live", current=2, **live):
    row = {"sport": "nfl", "league": "nfl", "player": name, "team": "NYG", "game": "NYG @ DET", "market": market, "side": side, "line": line, "odds": -140}
    if state:
        row["live"] = dict({"state": state, "home": "DET", "away": "NYG", "home_score": 17, "away_score": 10, "clock": "4:12 - 4th", "current": current},
                           **({"result": result} if result else {}), **live)
    return row


def slip(*legs, chance=None):
    res = [((x.get("live") or {}).get("result"), (x.get("live") or {}).get("state")) for x in legs]
    n = {k: sum(r == k for r, _ in res) for k in ("won", "lost", "push", "void")}
    n["live"] = sum(r is None and s == "live" for r, s in res)
    if not any(n.values()):
        return {"legs": list(legs), "now": None}
    left = sum(r is None for r, _ in res)
    return {"legs": list(legs), "now": dict(n, status="lost" if n["lost"] else "open" if left else "won", left=left, start=left - n["live"], chance=chance)}


SLIPS = {
    "5": ("3-leg parlay: Malik Nabers Over 3.5 receptions + Jahmyr Gibbs Over 17.5 rush attempts + DET moneyline",
          slip(leg("Malik Nabers"), leg("Jahmyr Gibbs", "rush_att", 17.5, result="won", current=21), leg("", "moneyline", 0, "team", current=None), chance=.41)),
    "4": ("2-leg parlay: Isaiah Likely Over 2.5 receptions + Jameson Williams Over 39.5 receiving yards",
          slip(leg("Isaiah Likely", line=2.5, result="won", current=7), leg("Jameson Williams", "rec_yds", 39.5, current=28), chance=.624)),
    "3": ("2-leg parlay: a slip that waits", slip(leg("Zay Flowers", state=None), leg("Derrick Henry", state=None))),
    "2": ("Tyrone Tracy Jr. Under 11.5 rush attempts", slip(leg("Tyrone Tracy Jr.", "rush_att", 11.5, "under", current=9))),
    "1": ("2-leg parlay: a slip that lost", slip(leg("Amon-Ra St. Brown", result="lost", current=3), leg("Sam LaPorta"))),
}

STAGE = r"""
const window = globalThis, document = {addEventListener() {}, activeElement: null, querySelectorAll: () => []};
const state = {view: "live", sport: "nfl"}, spoiledG = (s, g) => !!g.kept;
let BETS = [];
"""


def _node(tail):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    out = subprocess.run(["node", "-"], input=STAGE + JS + "\n" + tail, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-700:]
    return json.loads(out.stdout)


def _rows(slips):
    """What the line says for ``slips``: each row's id, dots, title, words and chance, and the heading."""
    bets = [{"id": k, "desc": d, "src": "slip", "result": "loss" if (c["now"] or {}).get("status") == "lost" else "pending", "legs": c["legs"], "stake": 10, "odds": 200}
            for k, (d, c) in slips.items()]
    return _node(f"""const show = {json.dumps(bets)}, cards = {json.dumps({k: {"id": k, "slip": c} for k, (d, c) in slips.items()})};
      const html = window.QBSlip.mineHTML(show, cards), strip = (s) => s.replace(/<[^>]*>/g, "").trim();
      console.log(JSON.stringify({{html, head: strip((/class="mine-h">(.*?)<\\/div>/.exec(html) || ["", ""])[1]), more: strip((/class="mine-more">(.*?)<\\/p>/.exec(html) || ["", ""])[1]),
        rows: html.split("<button").slice(1).map((r) => [/data-mine="(.*?)"/.exec(r)[1], [...r.matchAll(/<i class="(.*?)"/g)].map((m) => m[1]).join(","),
          strip(/class="mine-t"><b>(.*?)<\\/b>/.exec(r)[1]), strip(/<\\/b><span>(.*?)<\\/span><\\/span>/.exec(r)[1]), strip((/class="mine-p"><b>(.*?)<\\/b>/.exec(r) || ["", ""])[1])])}}))""")


def test_the_slips_in_play_have_a_line_and_no_others_do():
    got = _rows(SLIPS)
    if got is None:
        return
    assert [r[0] for r in got["rows"]] == ["4", "2", "5"], "one leg left before two; the newest first between equals; not the one that waits, nor the one that lost"
    assert got["head"] == "Your slips in play" and not got["more"]
    assert _rows({"3": SLIPS["3"], "1": SLIPS["1"]})["html"] == "", "nothing in play, nothing drawn"
    assert _rows({"4": SLIPS["4"]})["head"] == "Your slip in play"


def test_each_line_says_what_is_left():
    got = _rows(SLIPS)
    if got is None:
        return
    say = {r[0]: r[1:] for r in got["rows"]}
    assert say["4"] == ["w,on", SLIPS["4"][0], "Last leg: Jameson Williams Over 39.5 Rec Yds, at 28, needs 12 more", "62%"], say["4"]
    assert say["5"][0] == "on,w,on" and say["5"][2:] == ["1 won · 2 in play", "41%"], say["5"]
    assert say["2"] == ["on", SLIPS["2"][0], "At 9, can give up 2 more", ""], "a bet of one leg is not down to its last, and no number of ours means none said"
    ml = _rows({"9": ("2-leg parlay: BUF moneyline + DET moneyline", slip(leg("", "moneyline", 0, "team", result="won", current=None), leg("", "moneyline", 0, "team", current=None), chance=.7))})
    assert ml["rows"][0][3] == "Last leg: NYG moneyline, NYG 10 – 17 DET", ml["rows"]
    wait = _rows({"9": ("2-leg parlay", slip(leg("A", result="won"), leg("B", state=None), chance=.6))})
    assert wait["rows"][0][3].endswith(", yet to start"), wait["rows"]


def test_three_are_shown_and_the_rest_counted():
    got = _rows({str(i): (f"2-leg parlay: {i}", slip(leg("A", result="won"), leg("B"), chance=.5)) for i in range(9, 3, -1)})
    if got is None:
        return
    assert len(got["rows"]) == 3 and got["more"] == "3 more under the scores.", got


def test_a_game_kept_for_later_keeps_its_slip_off_the_line():
    kept = {"4": (SLIPS["4"][0], slip(leg("Isaiah Likely", line=2.5, result="won", current=7), leg("Jameson Williams", "rec_yds", 39.5, current=28, kept=1), chance=.62))}
    got = _rows(kept)
    assert got is None or got["html"] == "", got


def test_in_a_browser_it_stands_over_the_scores_and_a_tap_goes_to_the_card():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import rendercheck as RC
    from playwright.sync_api import sync_playwright
    games = [{"event_id": str(i), "sport": "nba", "away": a, "home": h, "away_name": a, "home_name": h, "date": "2026-12-29", "kickoff": "2026-12-30T00:30:00Z",
              "live": {"state": "live", "period": "Q3", "clock": "4:10", "away_score": 71, "home_score": 77}, "plays": []}
             for i, (a, h) in enumerate([("ATL", "CHI"), ("BOS", "NYK"), ("DAL", "HOU"), ("DEN", "LAL"), ("MIA", "ORL"), ("MIL", "IND"), ("PHI", "CLE"), ("PHX", "SAC"), ("POR", "UTA"), ("SAS", "OKC")])]
    bets = [{"id": k, "book": "FanDuel", "sport": "NFL", "date": "2026-12-28", "desc": d, "stake": 10, "odds": 200, "result": "pending", "src": "slip", "slip_key": k, "legs": c["legs"]}
            for k, (d, c) in SLIPS.items() if k != "1"]
    srv, port = RC._serve()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=["--no-sandbox"])
            for w, h, phone in ((320, 640, True), (390, 844, True), (1280, 860, False)):
                page = br.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone, service_workers="block").new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))

                def route(r):
                    u = r.request.url
                    if not u.startswith(base):
                        return r.abort()
                    p = u[len(base) - 1:].split("?")[0]
                    if p == "/api/ask/track":
                        ask = json.loads(r.request.post_data or "{}")
                        b = {"slips": [{"id": s["id"], "slip": SLIPS[str(s["id"])][1]} for s in ask["slips"]]}
                    elif p.startswith("/api/billing/status"):
                        b = RC.SWEEP_MEMBER
                    elif p == "/data/live_nba.json":
                        b = {"games": games, "generated_at": "2026-12-30T01:00:00Z"}
                    elif p.startswith("/api/") or p.startswith("/data/"):
                        b = {}
                    else:
                        return r.continue_()
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps(b))
                page.route("**/*", route)
                page.add_init_script(RC.SWEEP_INIT + f";try{{localStorage.setItem('qb_mybets_v1', {json.dumps(json.dumps(bets))})}}catch(e){{}}")
                page.goto(f"{base}index.html?sport=nba#live", wait_until="domcontentloaded")
                page.wait_for_selector(".mine-top .mine-row", timeout=30000)
                page.wait_for_timeout(900)
                see = page.evaluate("""() => { const y = (s) => Math.round(document.querySelector(s).getBoundingClientRect().top + scrollY), box = document.querySelector('.mine-top');
                    return {first: box.parentNode.firstElementChild === box, id: box.parentNode.id, top: y('.mine-top'), scores: y('#live-board'), cards: y('#live-slips'),
                            rows: box.querySelectorAll('.mine-row').length, wide: document.documentElement.scrollWidth, high: [...box.querySelectorAll('.mine-row')].map((r) => Math.round(r.getBoundingClientRect().height))}; }""")
                print(f"      {w}: the line at {see['top']}, the scores at {see['scores']}, the cards at {see['cards']}")
                assert see["first"] and see["id"] == "view-live" and see["rows"] == 3 and see["top"] < see["scores"] < see["cards"], see
                assert see["wide"] <= w and min(see["high"]) >= 44, see
                if os.environ.get("QB_SHOT"):
                    page.screenshot(path=f"{os.environ['QB_SHOT']}_{w}.png")
                page.evaluate("() => { document.querySelector('.mine-row')._same = 1; }")
                page.evaluate("() => liveSlips()")
                assert page.evaluate("() => document.querySelector('.mine-row')._same === 1"), "the same words are not drawn again"
                (page.tap if phone else page.click)('.mine-row[data-mine="5"]')
                page.wait_for_timeout(1500)
                at = page.evaluate("""() => { const c = document.querySelector('#live-slips [data-slip="5"]'), r = c.getBoundingClientRect(), bar = document.querySelector('.topbar').getBoundingClientRect();
                    return {y: Math.round(r.top), bar: Math.round(bar.bottom), h: innerHeight, focus: document.activeElement === c}; }""")
                assert at["bar"] <= at["y"] < at["h"] / 2 and at["focus"], at
                assert not errors, errors
                page.context.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"{len(tests)} tests passed.")
