"""A parlay page left open takes a parlay off as its game starts, where the reader is, and not before the ball is up
(web/js/bestparlays.js `bpWatch`, web/js/simple.js `sfArm` / `sfNoBets` / `sfMore`, web/js/report.js `begun`,
web/js/reportpicks.js `rpSgpxTodayHTML`; 24 December 2026).

The owner: "those parlays are still showing as able too bet on the parlay pages so they need to be removed when the
games start". The first version took them off at the printed start; a review of it found four holes, each held here:

  * the Simple view kept a started ticket's Bet it while the reader was scrolled into the feed, and could add one as
    they scrolled on;
  * a report's parlays left at the printed time though a fresh scoreboard said the ball was not up yet;
  * the page was drawn again under a moving thumb;
  * Report Picks lost its door to every SGPX ticket when the likeliest ones had started.

And a ticket made from the day's later games says so, not that it posted with the first.

    python3 tests/test_a_parlay_page_left_open_takes_started_ones_off.py      (QB_BROWSER_TESTS=1 for the pages)
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP                                  # noqa: E402

UTC = dt.timezone.utc


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _play(checks, *, now, url, routes, scale=844):
    """``checks(page)`` on ``url`` at 390px with the page's clock set to ``now``; ``routes``: {part of an address:
    a function giving the body served for it}. Skips without a browser."""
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
    base = f"http://127.0.0.1:{port}/"
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"

    def route(r):
        u = r.request.url
        if not u.startswith(base) or r.request.method != "GET":
            return r.abort()
        for part, body in routes.items():
            if part in u:
                return r.fulfill(status=200, content_type="application/json", body=json.dumps(body()))
        return r.continue_()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 390, "height": scale}, is_mobile=True, has_touch=True,
                                           service_workers="block").new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.clock.install(time=now)
                page.route("**/*", route)
                page.goto(base + url, wait_until="load")
                checks(page)
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


def _run(page, seconds):
    """The page's clock on by ``seconds``, a second at a time, with what it fetched let in."""
    for _ in range(int(seconds)):
        page.clock.run_for(1000)
        page.wait_for_timeout(15)


def _until(page, js, tries=120):
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.clock.run_for(100)
        page.wait_for_timeout(40)
    raise AssertionError(f"never: {js}")


def test_the_simple_view_offers_no_bet_on_a_started_ticket_wherever_the_reader_is():
    now = dt.datetime(2030, 12, 17, 23, 0, tzinfo=UTC)
    soon, later = now + dt.timedelta(seconds=40), now + dt.timedelta(hours=4)

    def card(i, start):
        legs = [{"player": f"Man {i} {j}", "team": "BOS", "market": "reb", "market_label": "Rebounds", "side": "OVER",
                 "line": 5.5, "odds": -150, "book": "FanDuel", "p": .7, "why": [], "game": "BOS@NYK"} for j in (0, 1)]
        return {"id": f"c{i}", "kind": "parlay", "type": "sgpx", "sport": "nba", "tier": "top", "tier_label": "SGPX",
                "title": f"Ticket {i}", "legs": legs, "games": ["BOS@NYK"], "joint": .6 - i / 100, "take_words": "+150",
                "book": "FanDuel", "book_words": "FanDuel has every leg", "starts_at": _iso(start)}
    # The third on the page, the ninth, and two of the next page's start in forty seconds.
    gone = {2, 8, 12, 13}
    feed = {"generated_at": _iso(now), "picks": [], "leagues": [{"sport": "nba", "short": "NBA"}],
            "parlays": [card(i, soon if i in gone else soon + dt.timedelta(seconds=30) if i == 5 else later)
                        for i in range(26)]}
    seen = """() => ({ y: Math.round(scrollY), pill: !document.querySelector('.sf-new').hidden,
      ids: [...document.querySelectorAll('#view-simple .sf-card:not(.sf-top)')].map((c) => +c.dataset.sfId.slice(1)),
      bets: [...document.querySelectorAll('#view-simple .sf-card:not(.sf-top)')].filter((c) => c.querySelector('.betit'))
        .map((c) => +c.dataset.sfId.slice(1)) })"""

    def checks(page):
        _until(page, "document.querySelectorAll('#view-simple .betit').length >= 10")
        page.evaluate("_sf.io && _sf.io.disconnect(); scrollTo({ top: 1500, behavior: 'instant' })")
        before = page.evaluate(seen)
        first = before["ids"]
        assert before["y"] > 1000 and len(first) >= 10 and {2, 8} <= set(before["bets"]), before
        _run(page, 45)                              # the feed is read again every 90 s: this is the start itself
        after = page.evaluate(seen)
        assert after["ids"] == first and after["y"] == before["y"], ("nothing moves under the reader", before, after)
        assert after["pill"], after
        assert set(after["bets"]) == set(first) - gone, ("a started ticket still says Bet it", after)
        _run(page, 30)
        after = page.evaluate(seen)
        assert after["y"] == before["y"] and set(after["bets"]) == set(first) - gone - {5}, ("the next start", after)
        # Scrolling on: the next ones still to start, each once.
        page.evaluate("sfMore(document.getElementById('view-simple'))")
        more = page.evaluate(seen)["ids"][len(first):]
        want = [i for i in range(len(first), 26) if i not in gone][:len(more)]
        assert len(more) >= 8 and more == want, (more, want)
        # Back at the top the button draws the feed without them.
        page.evaluate("document.querySelector('.sf-new').click()")
        _run(page, 2)
        assert not set(page.evaluate(seen)["ids"]) & (gone | {5})
    _play(checks, now=now, url="index.html?mode=simple", routes={"simple_feed.json": lambda: feed})


def _football(kick="20:15"):
    """A football board with one game's report parlays, at ``kick`` Eastern, and one three hours later."""
    EG = __import__("test_each_game_gets_its_parlays")
    board = EG.board()
    board["game_parlays"] = GP.build(board, "nfl")
    x, g = copy.deepcopy(board["game_parlays"]["games"][0]), copy.deepcopy(board["games"][0])
    for d in (x, g):
        d.update(away="KC", home="BUF", kickoff="23:15")
    for k in ("twos", "threes", "scorers"):
        for t in x.get(k) or []:
            for leg in t["legs"]:
                leg["player"] = f"Late {leg['player']}"
    board["game_parlays"]["games"].append(x)
    board["games"].append(g)
    for d in board["games"][:1] + board["game_parlays"]["games"][:1]:
        d["kickoff"] = kick
    GP.attach_ranked(board, "nfl")
    board.pop("locked", None)
    return board


def test_a_reports_parlays_wait_for_the_ball():
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)               # 8:15 PM Eastern, 12 November
    state = {"is": "pre"}
    live = lambda: {"games": [dict(copy.deepcopy(g), live={"state": state["is"] if g["away"] == "WAS" else "pre"})
                              for g in board["games"]]}
    seen = """() => { const all = document.querySelector('#bestparlays-body [data-subgroup="all"]') ||
        document.getElementById('bestparlays-body');
      const cards = [...all.querySelectorAll('.bp-card')];
      return { early: cards.filter((c) => !c.textContent.includes('Late ')).length,
        late: cards.filter((c) => c.textContent.includes('Late ')).length }; }"""

    # The game's own report draws the same tickets (js/report.js gameTickets).
    report = "QBReport.gameTickets(state.data.game_parlays.games[0], 'nfl').includes('class=\"betit\"')"

    def checks(page):
        _until(page, "document.querySelectorAll('#bestparlays-body .bp-card').length > 1 && !!window.QBReport")
        page.evaluate("document.querySelectorAll('#bestparlays-body .bp-more').forEach((b) => b.click())")
        before = page.evaluate(seen)
        assert before["early"] and before["late"], before
        _run(page, 80)                                                # a minute past the printed start
        assert page.evaluate("Date.now()") > kick.timestamp() * 1000 + 50_000
        assert page.evaluate(seen)["early"], "the scoreboard says the ball is not up: still to bet"
        assert page.evaluate(report), "…and so in its report"
        state["is"] = "live"
        _run(page, 40)
        after = page.evaluate(seen)
        assert not after["early"] and after["late"] == before["late"], (before, after)
        assert not page.evaluate(report), "its report offers no bet once it is"
    _play(checks, now=kick - dt.timedelta(seconds=20), url="index.html?sport=nfl#bestparlays",
          routes={"recommendations": lambda: board, "live_nfl.json": live})


def test_nothing_is_drawn_under_a_moving_thumb():
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)

    def checks(page):
        _until(page, "document.querySelectorAll('#bestparlays-body .bp-card').length > 1")
        page.evaluate("""() => { window._draws = 0;
          new MutationObserver(() => { window._draws += 1; }).observe(document.getElementById('bestparlays-body'),
            { childList: true }); }""")
        left = (kick.timestamp() * 1000 - page.evaluate("Date.now()")) / 1000
        _run(page, max(0, left - 1))
        for _ in range(20):                                           # a finger moving for ten seconds over the start
            page.evaluate("_scrolledAt = Date.now()")
            page.clock.run_for(500)
            page.wait_for_timeout(15)
        assert page.evaluate("window._draws") == 0, "drawn under the thumb"
        _run(page, 4)
        assert page.evaluate("window._draws") >= 1, "drawn once it is still"
        got = page.evaluate("""[...document.querySelectorAll('#bestparlays-body .bp-card')]
          .filter((c) => !c.textContent.includes('Late ')).length""")
        assert got == 0, got
    _play(checks, now=kick - dt.timedelta(seconds=12), url="index.html?sport=nfl#bestparlays",
          routes={"recommendations": lambda: board, "live_nfl.json": lambda: {"games": []}})


def test_report_picks_keeps_its_door_while_a_ticket_is_open_and_a_later_card_says_when_it_posted():
    B = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    now = dt.datetime(2030, 12, 17, 23, 0, tzinfo=UTC)
    soon = now + dt.timedelta(seconds=30)
    board = B._board(now, soon)
    e = board["sgpx"]["slots"][0]
    e["props2"][1]["starts_at"] = _iso(soon)
    later = dict(copy.deepcopy(e), key="day:2030-12-17", day=True, label="Tuesday")
    later["props2"] = [dict(copy.deepcopy(e["props2"][2]), later="2030-12-17T23:00Z")]
    board["sgpx"]["slots"].insert(0, later)
    door = "!!document.querySelector('#view-reportpicks .rpk-sgpx-today .rpk-sgpx-all')"

    def picks(page):
        _until(page, "!!document.querySelector('#view-reportpicks .rpk-sgpx-today')")
        _until(page, "!!window.QBReport")
        box = page.evaluate("document.querySelector('.rpk-sgpx-today').textContent")
        assert "From Tuesday’s later games" in box and page.evaluate(door), box
        _run(page, 34)
        box = page.evaluate("document.querySelector('.rpk-sgpx-today').textContent")
        assert "P0" not in box and page.evaluate(door), ("the door goes with the last open ticket", box)
    # Both tickets it names start; one it does not name is still open.
    first = copy.deepcopy(board)
    first["sgpx"]["slots"][0]["props2"][0]["starts_at"] = _iso(soon)
    _play(picks, now=now, url="index.html?sport=nfl#reportpicks", routes={"recommendations": lambda: first})

    def parlays(page):
        _until(page, """!!document.querySelector('#bestparlays-body [data-subgroup="sgpx"] .bp-card')""")
        words = page.evaluate("""[...document.querySelectorAll('#bestparlays-body [data-subgroup="sgpx"] .bp-game')]
          .map((x) => x.textContent)""")
        mine = [w for w in words if "SGPX day" in w]
        assert mine and all("From Tuesday’s later games · posted after the first ones started" in w for w in mine), words
        assert not any("later games" in w for w in words if "SGPX day" not in w), words
    _play(parlays, now=now, url="index.html?sport=nfl#bestparlays", routes={"recommendations": lambda: board})


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
