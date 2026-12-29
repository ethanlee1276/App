"""A parlay page left open takes a parlay off as its game starts, where the reader is, and not before the ball is up
(web/js/report.js `startWatch` / `begun`, web/js/bestparlays.js `bpWatch`, web/js/reportpicks.js, web/js/simple.js
`sfArm` / `sfNoBets` / `sfMore` / `sfBack`, web/js/app.js `tipWatch`; 24 December 2026).

The owner: "those parlays are still showing as able too bet on the parlay pages so they need to be removed when the
games start". The first version took them off at the printed start; two reviews of it found these, each held here:

  * the Simple view kept a started ticket's Bet it while the reader was scrolled into the feed, for up to 90 seconds
    after a start its tab slept through, and could add one as they scrolled on;
  * a report's parlays left at the printed time though a fresh scoreboard said the ball was not up yet, or stayed for
    up to two minutes on Report Picks and the game's own page once it was;
  * the page was drawn again under a moving thumb, by its own clock and by the late tip's, and what a reader was on
    moved up by the height of what had gone from above it (345px on Report Picks, 1,073px on the Parlays page);
  * a scoreboard slow to say the ball was not up yet left that game's tickets off until the next poll;
  * Report Picks named no ticket, and lost its door to the rest, when the likeliest ones had started.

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


def _play(checks, *, now, url, routes, scale=844, held=None):
    """``checks(page)`` on ``url`` at 390px with the page's clock set to ``now``; ``routes``: {part of an address:
    a function giving the body served for it, or None to leave it unanswered}. Skips without a browser."""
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
    held = [] if held is None else held                               # the requests left unanswered
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"

    def route(r):
        u = r.request.url
        if not u.startswith(base) or r.request.method != "GET":
            return r.abort()
        for part, body in routes.items():
            if part in u:
                got = body()
                return held.append(r) if got is None else r.fulfill(status=200, content_type="application/json",
                                                                    body=json.dumps(got))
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


def _until(page, js, tries=120, step=100):
    """Until ``js`` is true, the page's clock on by ``step`` ms at each look."""
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.clock.run_for(step)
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
        # A start the tab slept through: gone as the reader comes back, not at the next look.
        page.evaluate("""() => { window._hid = true; Object.defineProperty(document, 'hidden', { get: () => window._hid });
          _sf.order.forEach((x) => { if (x.c.id === 'c7') x.c.starts_at = new Date(Date.now() + 20000).toISOString(); }); }""")
        _run(page, 100)
        assert 7 in page.evaluate(seen)["bets"], "hidden: nothing is drawn"
        page.evaluate("window._hid = false; document.dispatchEvent(new Event('visibilitychange'))")
        assert 7 not in page.evaluate(seen)["bets"], "back, and it still says Bet it"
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


def _a_moving_thumb(first):
    """The page scrolled over the printed start with the scoreboard saying ``first`` of the game, then with it live."""
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)
    state = {"is": first}
    live = lambda: {"games": [] if not state["is"] else [
        dict(copy.deepcopy(g), live={"state": state["is"] if g["away"] == "WAS" else "pre"}) for g in board["games"]]}
    early = """[...document.querySelectorAll('#bestparlays-body .bp-card')]
      .filter((c) => !c.textContent.includes('Late ')).length"""

    def thumb(page, seconds):
        for _ in range(int(seconds * 2)):
            page.evaluate("_scrolledAt = Date.now()")
            page.clock.run_for(500)
            page.wait_for_timeout(15)

    def checks(page):
        _until(page, "document.querySelectorAll('#bestparlays-body .bp-card').length > 1")
        page.evaluate("""() => { window._draws = 0;
          new MutationObserver(() => { window._draws += 1; }).observe(document.getElementById('bestparlays-body'),
            { childList: true }); }""")
        left = (kick.timestamp() * 1000 - page.evaluate("Date.now()")) / 1000
        _run(page, max(0, left - 1))
        thumb(page, 10)                                               # a finger moving for ten seconds over the start
        assert page.evaluate("window._draws") == 0, "drawn under the thumb"
        _run(page, 4)
        assert page.evaluate("window._draws") >= 1, "drawn once it is still"
        if state["is"]:
            assert page.evaluate(early), "the ball is not up: still to bet"
            # It goes up while the reader scrolls on: the watch reads it within thirty seconds.
            state["is"] = "live"
            seen = 0
            for _ in range(40):
                page.evaluate("window._draws = 0")
                thumb(page, 1)
                seen += page.evaluate("window._draws")
                if page.evaluate("typeof _tipRead === 'object' && _tipRead.games.some((g) => g.live.state === 'live')"):
                    break
            thumb(page, 5)
            assert not seen and page.evaluate("window._draws") == 0, "the late tip's redraw came under the thumb"
            _run(page, 4)
        assert page.evaluate(early) == 0
    _play(checks, now=kick - dt.timedelta(seconds=12), url="index.html?sport=nfl#bestparlays",
          routes={"recommendations": lambda: board, "live_nfl.json": live})


def test_nothing_is_drawn_under_a_moving_thumb():
    _a_moving_thumb("")


def test_nor_when_the_scoreboard_says_the_ball_is_not_up_yet():
    _a_moving_thumb("pre")


def test_report_picks_and_the_games_own_page_drop_bet_it_as_the_game_starts():
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)
    live = lambda: {"games": [dict(copy.deepcopy(g), live={"state": "live" if g["away"] == "WAS" else "pre"})
                              for g in board["games"]]}
    board["game_reports"] = [{
        "title": "Washington at New York", "home": "NYG", "away": "WAS", "date": board["games"][0]["date"],
        "kickoff": "20:15", "sections": [{"key": "parlays", "title": "Parlays", "blocks": [
            {"type": "parlays", "kind": "two", "items": [{"title": "Two-leg parlay 1", "price_line": "x", "legs": [
                {"pick": "A over 1.5"}, {"pick": "B over 1.5"}]}]}]}]}]
    bets = {"reportpicks": """document.querySelectorAll('[data-rpk-tix="WAS@NYG"] .betit').length""",
            "game/was-nyg-1112": "document.querySelectorAll('#gp-sec-report .betit').length"}
    for hash_, js in bets.items():
        def checks(page):
            _until(page, f"{js} > 0")
            left = (kick.timestamp() * 1000 - page.evaluate("Date.now()")) / 1000
            assert left > 1, left
            _run(page, left - 1)
            assert page.evaluate(js), (hash_, "gone before the start")
            _run(page, 6)
            assert not page.evaluate(js), (hash_, "still says Bet it")
        _play(checks, now=kick - dt.timedelta(seconds=25), url=f"index.html?sport=nfl#{hash_}",
              routes={"recommendations": lambda: board, "live_nfl.json": live})


def test_what_the_reader_is_on_stays_where_it_is():
    B = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    now = dt.datetime(2030, 12, 17, 23, 0, tzinfo=UTC)
    soon = now + dt.timedelta(seconds=30)
    board = B._board(now, soon)
    e = board["sgpx"]["slots"][0]
    for k in ("props", "tds", "tds2"):                                # four named above the games, three of them to start
        e[k] = [dict(copy.deepcopy(e["props2"][1]), starts_at=_iso(soon))]
    e["props2"][0]["starts_at"] = _iso(soon)
    at = """() => { const c = [...document.querySelectorAll('#view-reportpicks [data-rpk-tix]')]
      .find((x) => x.getBoundingClientRect().height); return { game: c.dataset.rpkTix,
      top: c.getBoundingClientRect().top, rows: document.querySelectorAll('.rpk-sgpx-today .rpk-top-row').length }; }"""

    def checks(page):
        _until(page, "!!window.QBReport && !!document.querySelector('#view-reportpicks [data-rpk-tix] .betit')")
        # As Safari draws it: no hold of the browser's own.
        page.add_style_tag(content="*{overflow-anchor:none !important}")
        page.evaluate(f"window.scrollBy({{ top: ({at})().top - 200, behavior: 'instant' }})")
        _run(page, 2)
        was = page.evaluate(at)
        assert abs(was["top"] - 200) < 3 and was["rows"] > 1, was
        _run(page, 34)
        got = page.evaluate(at)
        assert got["rows"] < was["rows"], ("nothing left the box above", was, got)
        assert got["game"] == was["game"] and abs(got["top"] - was["top"]) < 3, (was, got)
    _play(checks, now=now, url="index.html?sport=nfl#reportpicks", routes={"recommendations": lambda: board})


def test_and_on_the_parlays_page_where_the_ones_left_are_numbered_again():
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)
    live = lambda: {"games": [dict(copy.deepcopy(g), live={"state": "live" if g["away"] == "WAS" else "pre"})
                              for g in board["games"]]}
    # The first late ticket with three of the early game's above it, or the one with these legs.
    at = """(legs) => { const all = [...document.querySelectorAll('#bestparlays-body .bp-card')]
        .filter((c) => c.getBoundingClientRect().height);
      const mine = (c) => [...c.querySelectorAll('.bp-legs > *')].map((l) => l.textContent.trim()).join('|');
      const early = (c) => !c.textContent.includes('Late ');
      const i = legs ? all.findIndex((c) => mine(c) === legs)
        : all.findIndex((c, n) => !early(c) && all.slice(0, n).filter(early).length >= 3);
      return i < 0 ? null : { legs: mine(all[i]), rank: all[i].querySelector('.bp-rank').textContent,
        top: all[i].getBoundingClientRect().top }; }"""

    def checks(page):
        _until(page, "!!window.QBReport && !!document.querySelector('#bestparlays-body .bp-card')")
        page.evaluate("document.querySelector('#view-bestparlays .subnav-btn[data-subtab=all]')?.click()")
        _until(page, f"!!({at})()")
        page.add_style_tag(content="*{overflow-anchor:none !important}")
        page.evaluate(f"window.scrollBy({{ top: ({at})().top - 200, behavior: 'instant' }})")
        _run(page, 2)
        was = page.evaluate(at)
        assert abs(was["top"] - 200) < 3, was
        _run(page, 30)
        got = page.evaluate(at, was["legs"])
        assert got and int(got["rank"]) < int(was["rank"]), ("nothing left from above it", was, got)
        assert abs(got["top"] - was["top"]) < 3, (was, got)
    _play(checks, now=kick - dt.timedelta(seconds=25), url="index.html?sport=nfl#bestparlays",
          routes={"recommendations": lambda: board, "live_nfl.json": live})


def test_a_slow_scoreboard_brings_a_late_tips_tickets_back_as_it_lands():
    board = _football()
    kick = dt.datetime(2099, 11, 13, 1, 15, tzinfo=UTC)
    slow, held, polls = {"now": False}, [], {"n": 0}
    pre = {"games": [dict(copy.deepcopy(g), live={"state": "pre"}) for g in board["games"]]}
    early = """[...document.querySelectorAll('#bestparlays-body .bp-card')]
      .filter((c) => !c.textContent.includes('Late ')).length"""

    def checks(page):
        _until(page, f"{early} > 0")
        _run(page, (kick.timestamp() * 1000 - page.evaluate("Date.now()")) / 1000 - 5)
        page.evaluate("_tipRead.at = 0")                              # no read in hand from before the start
        polls["n"], slow["now"] = 0, True
        _run(page, 10)
        assert held and page.evaluate(early) == 0, "no answer: the clock decides"
        slow["now"] = False
        for r in held:
            r.fulfill(status=200, content_type="application/json", body=json.dumps(pre))
        _run(page, 3)
        assert page.evaluate(early), "the ball is not up: back at once"
        assert polls["n"] == 0, "the board's own two-minute poll brought them back, not the scoreboard"

    def polled():
        polls["n"] += 1
        return board
    _play(checks, now=kick - dt.timedelta(minutes=5), url="index.html?sport=nfl#bestparlays",
          routes={"recommendations": polled, "live_nfl.json": lambda: None if slow["now"] else pre}, held=held)


def test_report_picks_names_the_next_open_ticket_and_a_later_card_says_when_it_posted():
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
        assert "Later P" in box and "Starting P" not in box and "later games" not in box, ("the next ones named", box)
    # Both tickets it names start; one it does not name is still open, and is named in their place.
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
