"""The chart library waits until somebody is about to see a chart (29 December 2026).

The owner, that day: "make sure … every page loads fast, everything's snappy and good, and nothing is slow or laggy or
glitchy". The library that draws the big charts (js/vendor/echarts.min.js) is 327 KB on the wire and a megabyte to read.
Two pages asked for it before anybody could see a chart:

* the Record, on opening, for a chart in a room nobody had opened: 327 of the page's 805 KB on the live record;
* every game's page, 0.2 s in, beside its own code and its board, for two charts under the whole report.

And two charts were never drawn at all: the replay's dial, because the page's own sheet hides it until it is drawn and
the drawing skipped whatever was hidden, and both of the replay's charts on a page with a report, because the report
folds them away and nothing drew them when the fold was opened.

`QB_BROWSER_TESTS=1` also opens both pages and watches what they ask for.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

VISUALS = (ROOT / "web/js/visuals.js").read_text(encoding="utf-8")
DETAIL = (ROOT / "web/js/detail.js").read_text(encoding="utf-8")
CSS = (ROOT / "web/css/detail.css").read_text(encoding="utf-8")
_BROWSER = os.environ.get("QB_BROWSER_TESTS") == "1"


def _cut(src, name):
    """The top-level function `name`, up to its closing brace at column 0."""
    a = src.index(f"function {name}(")
    return src[a:src.index("\n}\n", a) + 3]


def _node(body):
    code = "\n".join([
        VISUALS[VISUALS.index("const CHART_NEAR = "):].split("\n", 1)[0], _cut(VISUALS, "chartBox"), _cut(VISUALS, "chartsNear"),
        # a stand-in for the browser's watcher: it says a box is near when it is told to
        "const seen = []; class Watch { constructor(fn, o) { this.fn = fn; this.o = o; this.on = []; seen.push(this); }"
        " observe(e) { this.on.push(e); } disconnect() { this.on = []; } near(e) { this.fn([{ isIntersecting: true, target: e }]); }"
        " far(e) { this.fn([{ isIntersecting: false, target: e }]); } }",
        "globalThis.window = { IntersectionObserver: Watch }; globalThis.IntersectionObserver = Watch;",
        "const box = (w, up) => ({ clientWidth: w, parentElement: up || null }); const out = {};",
        "const settled = (p) => Promise.race([p.then((n) => n.length), new Promise((r) => setTimeout(() => r('waiting'), 20))]);",
        f"(async () => {{ {body} console.log(JSON.stringify(out)); }})();"])
    run = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-900:]
    return json.loads(run.stdout)


def test_the_team_shapes_card_is_as_tall_before_its_chart_as_after():
    """The chart comes as the reader nears it now: 30 px more of it pushed the picks under it down the screen."""
    import re
    room = re.search(r"\.gp-shape-radar \{ min-height: (\d+)px; \}", CSS).group(1)
    drawn = re.search(r"\.gp-shape-radar\[data-echarted\] \{ height: (\d+)px; \}", CSS).group(1)
    assert room == drawn, (room, drawn)


def test_a_chart_in_a_closed_room_asks_for_nothing():
    got = _node("out.shut = await settled(chartsNear([box(0), box(0, box(0))])); out.watched = seen.length; out.none = await settled(chartsNear([]));")
    assert got == {"shut": 0, "watched": 0, "none": 0}, got


def test_a_chart_far_down_waits_until_the_reader_is_near():
    got = _node("""const a = box(300), b = box(0, box(320)); const p = chartsNear([a, b]);
      out.first = await settled(p); out.margin = seen[0].o.rootMargin; out.watches = seen[0].on.length; out.parent = seen[0].on[1] === b.parentElement;
      seen[0].far(a); out.passing = await settled(p); seen[0].near(a); out.near = await settled(p); out.still = seen[0].on.length;""")
    assert got["first"] == got["passing"] == "waiting", got
    assert got["near"] == 2, "once one is near, every chart of the page is handed over"
    assert got["watches"] == 2 and got["parent"], "a chart its own sheet hides is watched by the box it will stand in"
    assert got["still"] == 0, "and the watcher is let go"
    assert got["margin"] == "1200px 0px", got["margin"]


def test_nothing_waits_once_the_library_is_in_or_where_nothing_can_watch():
    got = _node("""window.echarts = {}; out.have = await settled(chartsNear([box(300)])); delete window.echarts;
      delete window.IntersectionObserver; out.old = await settled(chartsNear([box(300)])); out.watched = seen.length;""")
    assert got == {"have": 1, "old": 1, "watched": 0}, got


def test_both_kinds_of_chart_wait_and_the_dial_can_be_drawn():
    for name in ("mountEChartsPanels", "mountEChartsAnalytics"):
        fn = VISUALS[VISUALS.index(f"async function {name}("):]
        fn = fn[:fn.index("await loadECharts()")]
        assert "const nodes = await chartsNear([...host.querySelectorAll(" in fn, name
    panels = VISUALS[VISUALS.index("async function mountEChartsPanels("):VISUALS.index("async function mountEChartsAnalytics(")]
    # The page's sheet keeps an undrawn dial out of the way, so its own width says nothing about its room.
    assert ".gp-sim-gauge:not([data-echarted]) { display: none; }" in CSS
    assert "if (!chartBox(el)) continue;" in panels and "el.clientWidth) continue;" not in panels


def test_the_charts_room_is_held_while_the_library_comes():
    panels = VISUALS[VISUALS.index("async function mountEChartsPanels("):VISUALS.index("async function mountEChartsAnalytics(")]
    a, b, c = (panels.index(x) for x in ('chartRoom = "held"', "await loadECharts()", 'chartRoom = ""'))
    assert a < b < c < panels.index("if (!ec) return;"), "given back even when the library never comes"
    assert '.gp-sim-viz[data-chart-room="held"] .gp-sim-gauge { display: block; }' in CSS
    assert '.gp-sim-viz[data-chart-room="held"] .gp-sim-hist { min-height: 170px; }' in CSS
    assert '<div class="gp-sim-viz" data-chart-room>' in DETAIL


def test_a_games_page_does_not_ask_while_its_report_is_on_its_way():
    assert 'mountEChartsPanels === "function" && !host.querySelector("#gp-sec-report > .loading")) mountEChartsPanels(host);' in DETAIL
    assert '<div id="gp-sec-report" class="gr"><p class="loading">' in DETAIL, "what the page shows while it waits"


# --- the pages themselves ---------------------------------------------------
def _game_board():
    """A whole football report, with the simulated games' own numbers and both clubs' shapes."""
    T = __import__("test_the_parlays_are_made_of_the_reports_picks")
    from engine import gamereport
    keep = {k: os.environ.get(k) for k in ("QB_PARLAY_POST_LATE", "QB_REPORT_PICKS_POST")}
    os.environ.update({k: "off" for k in keep})
    try:
        board, _ = T._nfl_result()
        board["game_parlays"] = T.GP.build(board, "nfl")
        T.GP.attach_ranked(board, "nfl")
        board.pop("locked", None)
        for g in board["games"]:
            g["sim"] = {"source": "simgame", "league": "nfl", "trials": 10000, "p_home_win": .58, "one_score": .47, "blowout": .24, "cover": .5,
                        "over": .49, "margin_hist": [.17, .19, .22, .19, .13, .10], "margin_sd": 13.5, "spread": g.get("spread"), "total": g.get("total")}
        gamereport.attach(board)
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    clubs = sorted({t for g in board["games"] for t in (g["home"], g["away"])})
    board["team_shapes"] = {t: {"games": 15, "pct": {"offense": 60 + i, "defense": 40, "form": 55, "home_edge": 50 + i, "steadiness": 45}}
                            for i, t in enumerate(clubs)}
    board["team_shapes_season"] = "2026"
    return board


def _record():
    """A made-up season with enough settled picks for the chart of what we said against what happened."""
    import random
    import tempfile
    from engine import ledger
    rng = random.Random(7)
    conn = ledger.connect(":memory:")
    today = dt.date.today()
    for i in range(700):
        day = (today - dt.timedelta(days=1 + i % 40)).isoformat()
        p = .52 + (i % 9) * .03
        won = rng.random() < p
        conn.execute("INSERT INTO bets (ts,sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,stake_dollars,status,category,pnl_units)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (f"{day} 18:00:00", "nba", day, day, f"Player {i}", "pts", "OVER", 20.5, -120, "FanDuel", p, 1, 10,
                      "won" if won else "lost", "main", .83 if won else -1))
    conn.commit()
    out = Path(tempfile.mkdtemp()) / "record.json"
    ledger.export_json(conn, out)
    return out.read_text(encoding="utf-8")


#: every chart host: its class, whether it was drawn, and whether its room is held
LOOK = """() => [...document.querySelectorAll('[data-echart-gauge],[data-echart-hist],[data-echart-radar],[data-echart-reliability]')].map((e) =>
  ({ cls: e.className, kind: Object.keys(e.dataset).find((k) => /^echart[A-Z]/.test(k)), drawn: !!e.querySelector('canvas'),
     shown: e.clientWidth > 0, tall: Math.round(e.getBoundingClientRect().height) }))"""


#: What a closed fold is in a browser that does not lay out what it hides (Safari before 2025, Firefox): nothing in it has a width.
OLD_FOLDS = """(() => { const s = new CSSStyleSheet(); s.replaceSync('details:not([open]) > :not(summary) { display: none !important; }');
  document.adoptedStyleSheets = [s]; })();"""


def _run(url, files, act, seconds=3.0, slow=0, first=""):
    """Open `url` on a phone and hand the page to `act(page, asked)`; `asked` fills with every request for the library."""
    import rendercheck
    from playwright.sync_api import sync_playwright
    srv, port = rendercheck._serve()
    local = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            page = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", is_mobile=True, has_touch=True).new_page()
            errors, asked = [], []
            page.on("pageerror", lambda e: errors.append(str(e)[:200]))

            def serve(route):
                link = route.request.url
                if not link.startswith(local):
                    return route.abort()
                rel = link[len(local):].split("?")[0]
                if "echarts" in rel:
                    asked.append(rel)
                    time.sleep(slow)
                for part, body in files.items():
                    if part in rel:
                        return route.fulfill(status=200, content_type="application/json", body=body)
                if "billing/status" in rel:
                    return route.fulfill(status=200, content_type="application/json", body='{"paywall": false, "account_wall": false, "entitled": true}')
                if rel.startswith(("api/", "data/")):
                    return route.fulfill(status=404, body="{}")
                return route.continue_()
            page.route("**/*", serve)
            page.add_init_script("try { localStorage.setItem('qb_intro_v1', '1'); localStorage.setItem('qb-seen-intro', '1');"
                                 " localStorage.setItem('qb.tour', 'done'); localStorage.setItem('qb_mode', 'advanced'); } catch (e) {}")
            if first:
                page.add_init_script(first)
            page.goto(f"{local}index.html{url}", wait_until="load", timeout=60000)
            page.wait_for_timeout(int(seconds * 1000))
            act(page, asked)
            assert not errors, errors
            b.close()
    finally:
        srv.shutdown()


def _until(page, js, want=True, ms=8000):
    end = time.time() + ms / 1000
    while time.time() < end:
        if page.evaluate(js) == want:
            return True
        page.wait_for_timeout(60)
    return False


def test_a_games_page_brings_it_when_the_replay_is_opened():
    if not _BROWSER:
        return
    board = _game_board()
    g = board["games"][0]
    slug = f"{g['away']}-{g['home']}-{g['date'][5:7]}{g['date'][8:10]}".lower()

    kinds = {"echartGauge", "echartHist", "echartRadar"}

    def act(page, asked):
        assert page.evaluate("document.querySelector('.view.active').id") == "view-game"
        assert page.evaluate("document.querySelectorAll('#gp-sec-report [id^=gr-]').length") >= 6, "the report is in"
        looks = page.evaluate(LOOK)
        assert {x["kind"] for x in looks} == kinds, looks
        assert not asked and not any(x["drawn"] for x in looks), ("nobody is near a chart yet", asked, looks)
        # The fold the replay stands in.
        page.evaluate("""() => { const d = document.querySelector('.gp-sim-hist').closest('details'); const s = d.querySelector('summary');
          s.scrollIntoView({ block: 'start' }); s.click(); }""")
        assert _until(page, "!!document.querySelector('.gp-sim-viz[data-chart-room=held]')"), "its room is held while the library comes"
        held = page.evaluate("Math.round(document.querySelector('.gp-sim-viz').getBoundingClientRect().height)")
        assert _until(page, "document.querySelectorAll('.gp-sim-gauge canvas, .gp-sim-hist canvas').length", 2), page.evaluate(LOOK)
        after = page.evaluate("Math.round(document.querySelector('.gp-sim-viz').getBoundingClientRect().height)")
        assert len(asked) == 1 and abs(after - held) <= 2, (asked, held, after)
        assert not page.evaluate("!!document.querySelector('[data-chart-room=held]')")
        # Each chart as wide as its own box, turned over and back too: the dial was drawn 27 px wider than its card, off the
        # middle, and 200 px wider once the phone had been on its side (the column kept the width of what stood in it).
        wide = """[...document.querySelectorAll('.gp-sim-gauge, .gp-sim-hist')].every((e) => Math.abs(
          e.querySelector('canvas').getBoundingClientRect().width - e.getBoundingClientRect().width) < 2)"""
        for w, h in ((390, 844), (844, 390), (390, 844)):
            page.set_viewport_size({"width": w, "height": h})
            assert _until(page, wide, ms=2500), (w, page.evaluate(LOOK))
    _run(f"?sport=nfl#game/{slug}", {"recommendations": json.dumps(board, default=str)}, act, slow=.6)
    # …and where a closed fold's charts have no width, so nothing can watch them, and no other chart stands on the page: then
    # opening the fold is what asks.
    del board["team_shapes"]
    kinds.discard("echartRadar")
    _run(f"?sport=nfl#game/{slug}", {"recommendations": json.dumps(board, default=str)}, act, slow=.6, first=OLD_FOLDS)


def test_the_record_brings_it_when_the_charts_room_is_opened():
    if not _BROWSER:
        return
    rec = _record()

    def act(page, asked):
        looks = page.evaluate(LOOK)
        assert looks and all(x["kind"] == "echartReliability" and not x["shown"] for x in looks), looks
        assert not asked, "opening the Record asks for no chart library"
        # Open the room and the chip the first chart stands in, as a reader would.
        page.evaluate("""() => { const e = document.querySelector('[data-echart-reliability]'); const room = e.closest('.subgroup').dataset.subgroup;
          document.querySelector(`#view-record [data-subtab="${room}"]`).click(); }""")
        page.evaluate("""() => { const p = document.querySelector('[data-echart-reliability]').closest('.rec-more-panel');
          if (p) document.querySelector(`#view-record [data-rec-more="${p.dataset.recMorePanel}"]`).click(); }""")
        page.wait_for_timeout(200)
        page.evaluate("document.querySelector('[data-echart-reliability]').scrollIntoView({ block: 'center' })")
        assert _until(page, "!!document.querySelector('[data-echart-reliability] canvas')"), page.evaluate(LOOK)
        assert len(asked) == 1, asked
    _run("?sport=nba#record", {"data/record": rec}, act, seconds=2.5)


def _run_all():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
    print(f"{len(tests)} tests passed.")


if __name__ == "__main__":
    _run_all()
