"""A parlay on the Parlays page with a game under way shows each leg live: its number so far on its line, green once the
leg is in, red once it has missed (web/js/bestparlays.js bpLive, off engine/reportlive.sgpx_tickets; 28 December 2026).

The owner, on a two-leg touchdown parlay with one game started and one to come: "it should be marked red if one of the
legs has lost already or green if one of the legs has won already and show that live line like how we do on the live
page, like how FanDuel tracks the live lines". What these hold:

  * the live read names a leg by the same game, market, side and player as the board's ticket, which is how the page
    finds it; a scorer's leg comes back as over a half, whatever its row says;
  * in a browser (QB_BROWSER_TESTS=1): a leg in is green and says Won, a leg missed is red and says Lost with its parlay
    called lost, a leg under way shows its number on a bar and what it needs, a leg to come says when it starts; the
    next read changes the leg in place; a ticket with no game started is drawn as before.

    python3 tests/test_a_started_parlay_shows_its_legs_live.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

UTC = dt.timezone.utc


def test_the_live_read_names_a_leg_as_the_boards_ticket_does():
    import test_sgpx_leaves_the_parlay_pages_at_its_first_start as T
    from engine import reportlive as RL
    now = dt.datetime.now(UTC)
    board = T._board(now, now + dt.timedelta(hours=1))
    raw = board["sgpx"]["slots"][0]["props2"][2]["legs"]
    raw[1].update(market="anytime_td", line=None, side="OVER")
    was = RL.live_state
    RL.live_state = lambda bet, *a: {"state": "live", "current": 0}
    try:
        got = RL.sgpx_tickets("nfl", board)["tickets"][2]["legs"]
    finally:
        RL.live_state = was
    for r, g in zip(raw, got):
        assert (g["game"], g["market"], g["side"], g["player"]) == (r["sgpx_game"], r["market"], r["side"].lower(), r["player"])
    assert got[0]["line"] == raw[0]["line"] and got[1]["line"] == 0.5, got


def _doc(board, now, state):
    """The read as /api/report_live answers it, each leg of the "Mixed" tickets as ``state`` says by player."""
    legs = []
    for t in board["sgpx"]["slots"][0]["props2"]:
        legs.append({"kind": "sgpx", "title": "x", "phase": "live", "state": "alive", "legs": [
            {"player": l["player"], "market": l["market"], "side": "over", "line": l["line"], "game": l["sgpx_game"],
             "pick": "", **state.get(l["player"], {"start": (now + dt.timedelta(hours=3)).isoformat()})} for l in t["legs"]]})
    return {"live": 1, "tickets": len(legs), "picks": 0, "leagues": [{"league": "nfl", "games": [
        {"sgpx": True, "state": "live", "away": "", "home": "", "tickets": legs}]}]}


def test_in_a_browser_the_legs_are_green_red_and_counting():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    import test_sgpx_leaves_the_parlay_pages_at_its_first_start as T
    now = dt.datetime.now(UTC)
    board = T._board(now, now + dt.timedelta(hours=2))
    past, later = T._iso(now - dt.timedelta(minutes=5)), T._iso(now + dt.timedelta(hours=3))
    mk = []
    for w in ("Won", "Lost", "Counting"):
        t = T._ticket("AAA@BBB", "GGG@HHH", joint=0.6, starts_at=past, leaves_at=later)
        for n, l in enumerate(t["legs"]):
            l["player"] = f"{w} {'first' if n == 0 else 'second'}"
        mk.append(t)
    board["sgpx"]["slots"][0]["props2"] = mk + [board["sgpx"]["slots"][0]["props2"][3]]
    state = {"Won first": {"current": 6, "result": "won"}, "Lost first": {"current": 2, "result": "lost"},
             "Counting first": {"current": 3, "need": "needs 3 more"}}
    read = """() => [...document.querySelectorAll('#bestparlays-body [data-subgroup="sgpx"] .bp-card')].map((c) => ({
      who: c.querySelector('.bp-legs b').textContent, stands: (c.querySelector('.bp-stands') || {}).textContent || '',
      legs: [...c.querySelectorAll('.bp-legs li')].map((li) => { const i = li.querySelector('.bp-bar i');
        return [li.className, ((li.querySelector('.bp-live') || {}).textContent || '').trim(), i ? i.style.width : '',
                getComputedStyle(li.querySelector('b')).color]; }) }))"""
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.clock.install(time=now)
                base = f"http://127.0.0.1:{port}/"
                page.route("**/*", T._routes(base, json.dumps(board)))
                page.route("**/api/report_live*", lambda r: r.fulfill(
                    status=200, content_type="application/json", body=json.dumps(_doc(board, now, state))))
                page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="load")

                def settle(ok):
                    for _ in range(120):
                        page.clock.run_for(250)
                        got = {c["who"].split()[0]: c for c in page.evaluate(read)}
                        if ok(got):
                            return got
                        page.wait_for_timeout(40)
                    raise AssertionError(("never drawn", got, errors))
                got = settle(lambda g: "Won" in g and g["Won"]["legs"][0][1])
                won, lost, count, open_ = got["Won"], got["Lost"], got["Counting"], got["Later"]
                assert "r-won" in won["legs"][0][0] and "Won" in won["legs"][0][1] and won["legs"][0][2] == "100%", won
                assert won["stands"] == "1 of 2 legs in, still alive.", won
                assert "Starts" in won["legs"][1][1] and "r-" not in won["legs"][1][0], won
                assert "r-lost" in lost["legs"][0][0] and "Lost" in lost["legs"][0][1], lost
                assert lost["stands"] == "This parlay has lost.", lost
                assert count["legs"][0][1:3] == ["Now 3 of 5.5needs 3 more", "55%"] and count["stands"] == "", count
                assert len({won["legs"][0][3], lost["legs"][0][3], count["legs"][0][3]}) == 3, "three colours"
                assert not open_["stands"] and all(not l[1] and not l[0] for l in open_["legs"]), open_
                # A lost one is under every other (28 December 2026; the owner: "any parlays that have lost should always be
                # pushed too the bottom of the list"), on each list it is on.
                order = page.evaluate("""() => [...new Set([...document.querySelectorAll('.bp-card')].map((c) => c.parentElement))]
                    .map((p) => [...p.children].filter((c) => c.matches('.bp-card')).map((c) => c.textContent.includes('Lost first')))
                    .filter((l) => l.includes(true))""")
                assert order and all(l[-1] and l.count(True) == 1 for l in order), order
                shot = os.environ.get("QB_SHOT")
                if shot:
                    page.locator('[data-subtab="sgpx"], [data-sub="sgpx"]').first.click(force=True)
                    page.clock.run_for(1500)
                    page.locator(".bp-card", has_text="Won first").last.scroll_into_view_if_needed()
                    page.screenshot(path=shot)
                # The next read: the leg gets there, in the same card, with nothing else drawn again.
                page.evaluate("() => document.querySelectorAll('.bp-card').forEach((c) => { c._kept = 1; })")
                state["Counting first"] = {"current": 6, "result": "won"}
                got = settle(lambda g: "r-won" in g["Counting"]["legs"][0][0])
                assert got["Counting"]["legs"][0][2] == "100%", got["Counting"]
                assert page.evaluate("[...document.querySelectorAll('.bp-card')].every((c) => c._kept)"), "drawn again"
                # Opened while another page's read is still out (28 December 2026): looked at again within seconds, not at the
                # next 15 s turn.
                left = page.evaluate("""async () => { const doc = _rl.doc, n = () => [...document.querySelectorAll('[data-bp-live]')]
                    .filter((e) => e.textContent.trim()).length, was = n();
                  document.querySelectorAll('[data-bp-live]').forEach((e) => { e.innerHTML = e._bpHtml = ''; });
                  _rl.doc = null; _rl.busy = true; bpLive(); await new Promise((r) => setTimeout(r, 300));
                  _rl.doc = doc; _rl.at = Date.now(); _rl.busy = false;
                  const t = Date.now(); while (n() < was && Date.now() - t < 6000) await new Promise((r) => setTimeout(r, 50));
                  return [was, n()]; }""")
                assert left[0] and left[0] == left[1], ("the live lines wait a whole turn", left)
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
