"""The Weather page draws again when its league's board arrives (29 December 2026).

It was drawn when its page was opened and never again. Opened from its own link, or reloaded, that is before the board
is in, so it said "No conditions to report" over a rainy card until the reader left the page and came back; and with
another league chosen while it was open, the last league's games stayed up under the new league's name.

Run directly: `python3 tests/test_weather_draws_when_its_board_arrives.py`. With QB_BROWSER_TESTS=1 the page is opened
in a browser too.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _drawn(view):
    """The functions renderAll calls for a reader on `view`. Everything it names is a stand-in that notes its call."""
    i = APP.index("function renderAll() {")
    src = APP[i:APP.index("\n}\n", i) + 2]
    js = """
const calls = [];
const known = { state: { data: {}, view: %s, sport: "nfl" }, STANDALONE_MODES: [], OFFSCREEN_PAGES: [], SPORT_META: {},
  _boardFor: null, window: {}, document: { getElementById: () => ({}) } };
const env = new Proxy(known, { has: (t, k) => typeof k === "string",
  get: (t, k) => typeof k !== "string" ? undefined : k in t ? t[k] : () => { calls.push(k); } });
with (env) { %s; renderAll(); }
process.stdout.write(JSON.stringify(calls));
""" % (json.dumps(view), src)
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def test_a_new_board_draws_the_weather_page_for_a_reader_who_is_on_it():
    assert "renderWeather" in _drawn("weather")
    assert "renderWeather" not in _drawn("standings"), "a page nobody is looking at is not drawn"
    # its neighbours, whose rows come from the board or from the chosen league
    for view, fn in (("standings", "renderStandings"), ("injuries", "renderInjuries"), ("futures", "renderFutures"),
                     ("sim", "renderSim"), ("live", "renderLiveBoard"), ("rosters", "renderRosters")):
        assert fn in _drawn(view), view


# --- the page, in a browser -----------------------------------------------------------
MEMBER = {"paywall": False, "account_wall": False, "entitled": True}


def _board(sport, away, home, park):
    now = dt.datetime.now(dt.timezone.utc)
    game = {"date": now.date().isoformat(), "away": away, "home": home, "start_time": (now + dt.timedelta(hours=3)).isoformat(),
            "stadium": {"name": park}, "spread": -7, "total": 50.5,
            "weather": {"temp_f": 41, "wind_mph": 17, "wind_dir": "out", "precip_chance": .4}}
    return {"sport": sport, "status": "ok", "generated_at": now.isoformat(), "date": now.date().isoformat(), "games": [game],
            "recommendations": [], "game_bets": [], "most_likely": []}


def test_in_a_browser_it_shows_the_weather_from_its_own_link_and_after_a_change_of_league():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return
    try:
        from playwright.sync_api import sync_playwright
        import rendercheck
    except ImportError:
        return
    boards = {"api/recommendations": _board("nfl", "NYG", "DET", "Ford Field"),
              "api/cfb/recommendations": _board("cfb", "OKST", "CLEM", "Memorial Stadium")}
    srv, port = rendercheck._serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            cx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
            cx.add_init_script("try{for(const k of ['qb-seen-intro','qb_intro_v1','qb.tour'])localStorage.setItem(k,'1')}catch(e){}")
            page = cx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def answer(route):
                path = route.request.url.split("?")[0].split("/", 3)[-1]
                if path.startswith("api/billing/status"):
                    return route.fulfill(status=200, content_type="application/json", body=json.dumps(MEMBER))
                if path in boards:
                    page.wait_for_timeout(400)      # the page is drawn before its board is in, as on any real connection
                    return route.fulfill(status=200, content_type="application/json", body=json.dumps(boards[path]))
                return route.fulfill(status=404, body="")
            page.route("**/data/**", answer)
            page.route("**/api/**", answer)

            def says(want):
                text = ""
                for _ in range(40):
                    text = page.evaluate("(document.getElementById('weather-body') || {}).innerText || ''")
                    if want in text:
                        return text
                    page.wait_for_timeout(200)
                raise AssertionError(f"no {want!r} on the page: {text[:200]!r}")
            # While its board is on the way the page says so: it said "No conditions to report", which nobody knew yet.
            page.add_init_script("""new MutationObserver(() => { const e = document.getElementById('weather-body');
              if (e && e.innerText.trim()) (window.__said = window.__said || new Set()).add(e.innerText.trim().slice(0, 40)); })
              .observe(document, { childList: true, subtree: true })""")
            page.goto(f"http://127.0.0.1:{port}/?sport=nfl#weather")
            says("Ford Field")
            said = page.evaluate("[...window.__said]")
            assert any(s.startswith("Loading the slate") for s in said) and not any("No conditions" in s for s in said), said
            page.evaluate("document.querySelector('.sport-btn[data-sport=\"cfb\"]').click()")
            text = says("Memorial Stadium")
            assert "Ford Field" not in text, "the last league's games are still up"
            assert not errors, errors
        finally:
            b.close()
            srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
