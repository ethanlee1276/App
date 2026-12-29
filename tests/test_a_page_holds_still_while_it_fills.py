"""A player's page and a coin's page hold still while they fill in (29 December 2026).

Measured on the live site's own answers, layout shift on an iPad held upright (820 px) and on a phone:

* a player's page stood under the search page's head for half a second, then the head dropped away (0.09 on a phone);
  and its chart came half a second after everything under it and pushed that down (0.17 on an iPad);
* a member's coin page drew its price chart first and the day's report over it half a second later: 0.65 on an iPad,
  0.42 on a phone. The row of section buttons wrapped on to a second line at the same moment.

Now the search's head stands aside from the first draw (app.js leagueSearchAfterPause `plr-soon`, styles.css) and comes
back for a name nobody has; the chart's room is kept until its script is in, and given back when it cannot be had
(js/playerpage.js `plr-chart-room`); the report's shape stands in its place, as tall as the report
(js/crypto.js `cx-report-wait`); and the section buttons stand while the coin's own file is on its way.

The answers here are made up; each late one is held back inside the page, so the page is really waiting. Under 0.05 is
the bar the site's other first screens are held to; 0.1 is where a reader is said to notice.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
PLR = (ROOT / "web" / "js" / "playerpage.js").read_text(encoding="utf-8")
SHIFT = 0.05

COLS = [{"key": k, "label": k.upper(), "title": k} for k in ("cmp", "att", "yds", "pct", "td", "int")]
GROUPS = [{"key": "passing", "title": "Passing", "cols": COLS}]
VALS = {f"passing.{c['key']}": 20.0 + i for i, c in enumerate(COLS)}
ROWS = [{"key": k, "label": lb, "gp": n, "values": VALS} for k, lb, n in (
    ("season", "Season", 13), ("home", "Home", 6), ("away", "Away", 7), ("m:2026-12", "December", 4), ("vs:MIA", "vs MIA", 2))]
LAST = {"date": "2026-12-20", "opponent": "MIA", "home": True, "team": "BUF", "values": VALS, "dnp": False, "pending": False,
        "no_line": False, "week": 16, "result": "W", "score": "30-24", "record": "11-4", "opp_record": "5-10",
        "tiles": [{"id": "passing.yds", "label": "YDS", "value": 254}]}
PAGE = {"sport": "nfl", "player": "Josh Allen", "team": "BUF", "position": "QB", "role": "passing", "seasons": [2026, 2025],
        "season": 2026, "league_season": 2026, "bio": {"number": "17", "position": "QB", "height": "6'5\"", "weight": "237 lb"},
        "notes": {}, "last": LAST, "splits": {"season": 2026, "groups": GROUPS, "rows": ROWS},
        "headline": [{"key": k, "label": k.upper(), "title": k, "value": 100.0 * i, "rank": i, "per_game": False, "low": False}
                     for i, k in enumerate(("yds", "td", "int", "rtg"), 1)],
        "career": {"groups": GROUPS, "per_game": False, "total": {}, "rows": [{"season": 2026, "team": "BUF", "gp": 13, "values": VALS}]}}
COIN = {"id": "bitcoin", "sym": "BTC", "name": "Bitcoin", "kind": "coin", "rank": 1, "price": 48490.0, "mcap": 9.6e11, "vol": 3e10,
        "chg_1h": .1, "chg_24h": -3.0, "chg_7d": 7.7, "chg_30d": -18.2, "chg_1y": -44.8, "chart": True, "cats": []}
#: As long as a report the engine writes (measured on one: a headline, four horizons, eight lines of these lengths).
WORDS = ("The price is under its 20, 50 and 200 day averages, and the shortest of them turned down eleven days ago; each of the "
         "last times all three stood over the price, the month after was lower more often than not. ") * 2
REPORT = {"date": "2026-12-29", "as_of": 1798416000, "headline": "Bitcoin: leaning down; the week ahead about the usual",
          "lines": [WORDS[:n] for n in (200, 155, 140, 37, 94, 70, 120, 70)],
          "horizons": [{"h": h, "label": lb, "words": "About the usual", "p": .49, "base": .52, "n": 1200, "years": 9, "lean": "flat",
                        "lo50": 47000, "hi50": 50000, "lo90": 43000, "hi90": 54000}
                       for h, lb in (("1", "By tomorrow"), ("7", "In a week"), ("30", "In a month"), ("365", "In a year"))]}
DAY = 86400
CANDLES = [[1798416000 - (120 - i) * DAY, 48000 + i, 49000 + i, 47000 + i, 48400 + i, 900.0] for i in range(120)]

#: The answers named here come late, each by the milliseconds beside it: held in the page, not by the server.
LATE = """(() => {
  try { localStorage.setItem('qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}
  const late = %s, f = window.fetch;
  window.fetch = (u, o) => {
    const at = String((u && u.url) || u), k = Object.keys(late).find((x) => at.includes(x));
    return k ? new Promise((ok) => setTimeout(() => ok(f(u, o)), late[k])) : f(u, o);
  };
  window.__cls = 0;
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) window.__cls += e.value; }))
    .observe({ type: 'layout-shift', buffered: true });
})();"""


def _pages(run):
    """`run(open)`, where open(hash, width, height, late, answers, drop) gives a page on it. None where there is no browser."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    local = f"http://127.0.0.1:{port}/"
    base = {"/api/billing/status": {"billing": False, "entitled": True}, "/data/news.json": {"sports": {"nfl": []}},
            "recommendations": {"sport": "nfl", "player_stats": {}, "recommendations": []},
            "/api/players/logs": {"player": "x", "stats": {}}}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)

            def open_at(where, width, height, late, answers, drop=""):
                page = browser.new_context(viewport={"width": width, "height": height}, service_workers="block",
                                           is_mobile=width < 1000, has_touch=width < 1000).new_page()
                page.errors = []
                page.on("pageerror", lambda e: page.errors.append(str(e)))

                def serve(route):
                    url = route.request.url
                    if not url.startswith(local) or (drop and drop in url):
                        return route.abort()
                    for part, obj in {**base, **answers}.items():
                        if part in url:
                            return route.fulfill(status=200, content_type="application/json", body=json.dumps(obj))
                    return route.continue_()
                page.route("**/*", serve)
                page.add_init_script(LATE % json.dumps(late))
                page.goto(f"{local}index.html?sport=nfl{where}", wait_until="load")
                return page
            try:
                run(open_at)
            finally:
                browser.close()
    finally:
        srv.shutdown()


FOUND = {"/api/players/search": {"players": [{"player": "Josh Allen", "team": "BUF", "position": "QB", "sport": "nfl"}]},
         "/api/players/page": PAGE, "/api/players/gamelog": {}}
HEAD = "[...document.querySelectorAll('#view-players > .section-title, #view-players > .search-wrap')].some((e) => e.offsetHeight)"


def _until(page, js, what, ms=9000):
    for _ in range(ms // 50):
        if page.evaluate(js):
            return
        page.wait_for_timeout(50)
    raise AssertionError((what, page.errors))


def test_a_players_page_never_stands_under_the_searchs_head():
    def run(open_at):
        for w, h in ((390, 844), (820, 1180)):
            # The chart's own answers never come here: its waiting picture stands.
            page = open_at("#player/nfl/josh-allen", w, h, {"/api/players/search": 700, "/api/players/page": 300, "/api/players/chart": 60000,
                                                            "/api/players/carries": 60000}, FOUND)
            _until(page, "!!document.querySelector('.plr-soon')", "the name is not drawn while it is looked up")
            assert not page.evaluate(HEAD), (w, "the search's head stands over a page being opened")
            assert "josh allen" in page.evaluate("document.querySelector('.plr-soon').textContent").lower()
            _until(page, "!!document.querySelector('.plr-charts .cc-wait')", "the chart's waiting picture")
            page.wait_for_timeout(500)
            got = page.evaluate("""() => ({ cls: window.__cls, under: document.querySelector('.plr-splitlet').offsetHeight,
              room: document.querySelector('.plr-charts').offsetHeight })""")
            assert got["under"] > 100 and got["room"] > 500, (w, "nothing under the chart to move", got)
            assert got["cls"] < SHIFT, (w, got)
            assert not page.errors, page.errors
    _pages(run)


def test_a_name_nobody_has_gets_the_search_back():
    def run(open_at):
        page = open_at("#player/nfl/zz-nobody", 390, 844, {"/api/players/search": 600}, {**FOUND, "/api/players/search": {"players": []}})
        _until(page, "!!document.querySelector('.plr-soon')", "the name is not drawn while it is looked up")
        assert not page.evaluate(HEAD)
        _until(page, "/match/.test(document.getElementById('players-board').textContent)", "the answer that nobody has the name")
        assert page.evaluate(HEAD), "no search box to try another name in"
    _pages(run)


def test_the_charts_room_is_given_back_when_the_chart_cannot_be_had():
    def run(open_at):
        page = open_at("#player/nfl/josh-allen", 820, 1180, {}, FOUND, drop="js/carrychart.js")
        _until(page, "!!document.querySelector('.plr-splitlet > *')", "the page's own numbers")
        page.wait_for_timeout(600)
        assert page.evaluate("document.querySelector('.plr-charts').offsetHeight") < 60, "a hole where the chart would be"
    _pages(run)


def test_a_coins_report_lands_in_its_own_room():
    deep = {"reads": {"bitcoin": {"lean": "down", "report": REPORT}}}
    board = {"updated": 1798474553, "coins": [COIN], "reads": {"bitcoin": {"lean": "down"}}, "news": [], "categories": []}
    answers = {"cryptoreads.json": deep, "crypto/bitcoin.json": {"id": "bitcoin", "candles": CANDLES, "source": "Coinbase"}, "crypto.json": board}
    spot = """() => ({ chart: Math.round(document.getElementById('cx-sec-chart').getBoundingClientRect().top),
      report: document.getElementById('cx-sec-report').offsetHeight, row: document.querySelector('.cx-jump').offsetHeight,
      off: [...document.querySelectorAll('.cx-jump .chip')].filter((b) => b.hidden).length, cls: window.__cls })"""

    def run(open_at):
        for w, h in ((390, 844), (820, 1180), (1440, 900)):
            page = open_at("#crypto/bitcoin", w, h, {"cryptoreads.json": 900, "crypto/bitcoin.json": 400}, answers)
            _until(page, "!!document.querySelector('.cx-report-wait')", "the report's shape while it loads")
            was = page.evaluate(spot)
            assert was["off"] == 0, (w, "a section on its way has no button yet", was)
            _until(page, "!!document.querySelector('.cx-report-lines')", "the report")
            page.wait_for_timeout(500)
            now = page.evaluate(spot)
            assert abs(now["chart"] - was["chart"]) <= 80, (w, "the chart was moved by the report", was, now)
            assert now["cls"] - was["cls"] < SHIFT, (w, was, now)     # since the coin's page was drawn
            assert not page.errors, page.errors
    _pages(run)


def test_the_rules_the_pages_stand_on():
    assert "#view-players:has(.plr-soon) > :not(#players-board) { display: none; }" in CSS
    i = APP.index("async function leagueSearchAfterPause(q, seq, host) {")
    assert 'state.playerSlug ? `<p class="plr-soon">${escapeHtml(state.search)}</p>`' in APP[i:i + 400]
    # Only for a role with a chart: a defender's slot is hidden, and would leave a hole that closes.
    assert 'slot.classList.toggle("plr-chart-room", !!html && !!PLR_CHART_MKT[d.role]);' in PLR


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
