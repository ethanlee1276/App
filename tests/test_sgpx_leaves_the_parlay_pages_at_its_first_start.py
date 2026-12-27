"""An SGPX ticket loses its Bet it when the first of its games starts, leaves the parlay pages when the last does, and
stays on the Live tab throughout
(engine/sgpx `_say_starts`, web/js/bestparlays.js, reportpicks.js, report.js; 24 December 2026, the last start since 27 December).

The owner, 27 December: "When games are live, they should not show on this page unless they are parlayed with a game that
is still waiting to start ... a 4 p.m. pick parlayed with a 8 p.m. game. That can still stay".

The owner: "one issue is SGPX parlays where the game is started or completed, those parlays are still showing as able
too bet on the parlay pages so they need to be removed when the games start". A posted window has stayed on the board
through its games since 15 December so the Live tab can follow it, and the Parlays page, Report Picks and the reports
drew every posted ticket with its Bet it button. What these hold:

  * each posted ticket says when the first of its games starts, and is ``begun`` once that is past, read again off the
    board each build: a moved start moves it, and a game the board says is under way early has started;
  * a doubleheader's ticket keeps the start it went up with, never the other game's;
  * a report draws no ticket whose games have all started, nor a heading over none, and the Live tab has every one;
  * in a browser (QB_BROWSER_TESTS=1), on a board built BEFORE the start: the Parlays page and Report Picks leave out a
    ticket whose games have all started, and drop one as its last game starts, with no reload; one with a game still to
    start stays, last, says so and offers no bet.

    python3 tests/test_sgpx_leaves_the_parlay_pages_at_its_first_start.py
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

from engine import gameparlays as GP, reportlive as RL, sgpx as S  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2030, 12, 17, 0, 0, tzinfo=UTC)                    # 7 PM ET, 16 December


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _leg(player, game, p=0.7, market="reb"):
    a, h = game.split("@")
    return {"player": player, "team": h, "home": h, "away": a, "market": market, "side": "OVER", "line": 5.5,
            "odds": -150, "book": "FanDuel", "p": p, "sgpx_game": game}


def _ticket(*games, joint=0.4, **kw):
    legs = [_leg(f"P{i} {g}", g) for i, g in enumerate(games)]
    return {"legs": legs, "games": sorted(set(games)), "joint": joint, "fair_words": "+150", "take_words": "+163",
            "fair": 150, "take": 163, "take_dec": 2.63, **kw}


def _games(**at):
    return [{"away": k.split("_")[0], "home": k.split("_")[1], "kickoff": _iso(t)} for k, t in at.items()]


def test_each_ticket_says_its_first_start_and_when_it_has_begun():
    early, late = T0, T0 + dt.timedelta(hours=1)
    res = {"games": _games(AAA_BBB=early, CCC_DDD=late, EEE_FFF=late)}
    mixed, later = _ticket("AAA@BBB", "CCC@DDD"), _ticket("CCC@DDD", "EEE@FFF")
    e = {"props2": [mixed, later]}

    def at(now, res=res):
        n = S._say_starts([e], S._starts(res, [], now), now)
        return n, [t.get("starts_at") for t in e["props2"]], [bool(t.get("begun")) for t in e["props2"]]
    assert at(T0 - dt.timedelta(minutes=1)) == (0, [_iso(early), _iso(late)], [False, False])
    assert at(T0) == (1, [_iso(early), _iso(late)], [True, False]), "at the tip itself"
    assert at(late) == (2, [_iso(early), _iso(late)], [True, True])
    # Pushed back an hour on the next build: both are to come again.
    moved = {"games": _games(AAA_BBB=late, CCC_DDD=late, EEE_FFF=late)}
    assert at(T0 + dt.timedelta(minutes=5), moved) == (0, [_iso(late)] * 2, [False, False]), "a moved start moves it"
    # …and one the board says is under way before its listed time has started.
    live = copy.deepcopy(moved)
    live["games"][1]["live"] = {"state": "live"}
    n, _starts, begun = at(T0 + dt.timedelta(minutes=10), live)
    assert n == 2 and begun == [True, True], "the board's word that a game is under way"


def test_a_ticket_is_over_when_the_last_of_its_games_starts():
    one, four, eight = T0, T0 + dt.timedelta(hours=3), T0 + dt.timedelta(hours=7)
    res = {"games": _games(AAA_BBB=one, CCC_DDD=one, EEE_FFF=four, GGG_HHH=eight)}
    ones, one_four, four_eight = _ticket("AAA@BBB", "CCC@DDD"), _ticket("AAA@BBB", "EEE@FFF"), _ticket("EEE@FFF", "GGG@HHH")

    def over(now):
        S._say_starts([{"props2": [ones, one_four, four_eight]}], S._starts(res, [], now), now)
        return [bool(t.get("over")) for t in (ones, one_four, four_eight)]
    assert over(one - dt.timedelta(minutes=1)) == [False] * 3
    assert over(one) == [True, False, False], "two 1 PM games go; 1 PM with 4 PM stays"
    assert over(four) == [True, True, False], "4 PM with 8 PM stays"
    assert over(eight) == [True, True, True]
    assert (four_eight["starts_at"], four_eight["leaves_at"]) == (_iso(four), _iso(eight))
    # Off the board since (yesterday's): the times it went up with.
    S._say_starts([{"props2": [four_eight]}], {}, eight)
    assert four_eight["over"] and four_eight["leaves_at"] == _iso(eight)


def test_a_doubleheaders_ticket_keeps_the_start_it_went_up_with():
    one, two = T0, T0 + dt.timedelta(hours=4)
    res = {"games": _games(AAA_BBB=one, CCC_DDD=two) + _games(AAA_BBB=two)}
    t = _ticket("AAA@BBB", "CCC@DDD")
    S._say_starts([{"props2": [t]}], S._starts(res, [], one - dt.timedelta(hours=1)), one - dt.timedelta(hours=1))
    assert t["starts_at"] == _iso(one), "up before the first game: the first game's"
    now = one + dt.timedelta(minutes=30)
    S._say_starts([{"props2": [t]}], S._starts(res, [], now), now)
    assert t["begun"] and t["starts_at"] == _iso(one), "never read as the night game's once the day game is under way"
    night = _ticket("AAA@BBB", "CCC@DDD")
    S._say_starts([{"props2": [night]}], S._starts(res, [], now), now)
    assert not night.get("begun") and night["starts_at"] == _iso(two), "up between the two: the night game's"


def test_a_report_draws_only_what_has_a_game_to_come_and_the_live_tab_keeps_every_one():
    begun, open_ = _ticket("AAA@BBB", "CCC@DDD", begun=True, over=True, starts_at=_iso(T0)), _ticket(
        "CCC@DDD", "EEE@FFF", begun=True, starts_at=_iso(T0 + dt.timedelta(hours=1)), leaves_at=_iso(T0 + dt.timedelta(hours=4)))
    e = {"key": "2030-12-17T00:00Z", "label": "Mon 7:00 PM ET", "games": ["AAA@BBB", "CCC@DDD", "EEE@FFF"],
         "posted_at": _iso(T0 - dt.timedelta(hours=1)), "sport": "nba", "props2": [begun, open_],
         "props": [dict(begun)]}
    sec = S.section([e])
    cards = [c for b in sec["blocks"] if b.get("type") == "parlays" for c in b["items"]]
    assert [c["title"] for c in cards] == ["SGPX two-leg parlay 2"], "the open one, under the number it went up with"
    assert cards[0]["starts_at"] == _iso(T0 + dt.timedelta(hours=1)), "the card says when its bet goes"
    assert cards[0]["leaves_at"] == _iso(T0 + dt.timedelta(hours=4)), "…and when it does"
    assert [b["text"] for b in sec["blocks"] if b.get("type") == "h"] == ["Two-leg player props from different games"]
    assert S.section([dict(e, props2=[begun])]) is None, "nothing to bet draws nothing"
    was = RL.live_state
    RL.live_state = lambda x, fast_dir=None, now=None: {"state": "live", "start": _iso(T0)}
    try:
        got = RL.sgpx_tickets("nba", {"sgpx": {"slots": [e]}}, None, T0.timestamp() + 600)
    finally:
        RL.live_state = was
    assert got and len(got["tickets"]) == 3, "the Live tab follows the begun ones too"


def _board(now, soon):
    """A football board as a build before any of these starts left it: no ticket on it says ``begun``."""
    EG = __import__("test_each_game_gets_its_parlays")
    b = EG.board()
    b["game_parlays"] = GP.build(b, "nfl")
    GP.attach_ranked(b, "nfl")
    b.pop("locked", None)
    past, later = now - dt.timedelta(minutes=5), now + dt.timedelta(hours=3)
    e = {"key": now.strftime("%Y-%m-%dT%H:00Z"), "label": "Sun 1:00 PM ET", "sport": "nfl", "scorer": "touchdown",
         "games": ["AAA@BBB", "CCC@DDD", "EEE@FFF"], "posted": True, "posted_at": _iso(now - dt.timedelta(hours=1)),
         "props2": [_ticket("AAA@BBB", "CCC@DDD", joint=0.5, starts_at=_iso(past), leaves_at=_iso(past)),
                    _ticket("CCC@DDD", "EEE@FFF", joint=0.45, starts_at=_iso(soon), leaves_at=_iso(soon)),
                    _ticket("AAA@BBB", "GGG@HHH", joint=0.6, starts_at=_iso(past), leaves_at=_iso(later)),
                    _ticket("EEE@FFF", "GGG@HHH", joint=0.4, starts_at=_iso(later), leaves_at=_iso(later))]}
    for i, t in enumerate(e["props2"]):
        for l in t["legs"]:
            l["player"] = f"{('Started', 'Starting', 'Mixed', 'Later')[i]} {l['player']}"
    e["blocks"] = S.section([e])["blocks"]
    b["sgpx"] = {"sport": "nfl", "slots": [e], "note": S.NOTE}
    return b


def _routes(base_url, body):
    def route(r):
        u = r.request.url
        if not u.startswith(base_url):
            return r.abort()
        if "recommendations" in u:
            return r.fulfill(status=200, content_type="application/json", body=body)
        return r.continue_()
    return route


def test_in_a_browser_a_started_ticket_is_gone_and_one_goes_as_its_game_starts():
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
    seen = """(sel) => { const box = document.querySelector(sel); if (!box) return null;
      return ['Started', 'Starting', 'Mixed', 'Later'].filter((w) => box.textContent.includes(w + ' P')); }"""
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for hash_, sel, tab in (("bestparlays", '#bestparlays-body [data-subgroup="sgpx"]', None),
                                        ("reportpicks", '#view-reportpicks [data-subgroup="sgpx"]', "sgpx"),
                                        ("reportpicks", "#view-reportpicks .rpk-sgpx-today", None)):
                    page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    now = dt.datetime.now(UTC)
                    page.clock.install(time=now)
                    base_url = f"http://127.0.0.1:{port}/"
                    page.route("**/*", _routes(base_url, json.dumps(_board(now, now + dt.timedelta(seconds=25)))))
                    page.goto(f"{base_url}index.html?sport=nfl#{hash_}", wait_until="load")
                    for _ in range(100):
                        page.clock.run_for(100)
                        if page.evaluate(seen, sel):
                            break
                        page.wait_for_timeout(50)
                    before = page.evaluate(seen, sel)
                    # The today list names the likeliest one still open; the tabs list every one.
                    want = ["Starting"] if "today" in sel else ["Starting", "Mixed", "Later"]
                    assert before == want, (hash_, sel, before)
                    if "today" not in sel:
                        cards = page.evaluate("""(sel) => [...document.querySelectorAll(sel + ' .bp-card, ' + sel + ' .gr-parlay')]
                          .map((c) => [c.textContent.includes('Mixed P'), !!c.querySelector('.betit, .bp-bet, .parlay-bet'),
                            /too late to bet/.test(c.textContent)])""", sel)
                        mixed = [c for c in cards if c[0]]
                        assert mixed == [[True, False, True]], ("says so and offers no bet", hash_, cards)
                        assert hash_ != "bestparlays" or cards[-1][0], ("under the ones still to bet", cards)
                        assert all(not c[2] for c in cards if not c[0]), cards
                    # To five seconds past its start (the scoreboard is asked first, and the page waits for a still
                    # moment), before any refresh of the board is due: the page's own clock.
                    left = (now + dt.timedelta(seconds=25)).timestamp() * 1000 - page.evaluate("Date.now()")
                    assert left > 0, left
                    page.clock.run_for(int(left) + 3500)
                    page.wait_for_timeout(200)
                    page.clock.run_for(1500)
                    page.wait_for_timeout(200)
                    after = page.evaluate(seen, sel)
                    assert "Starting" not in after and ({"Later", "Mixed"} <= set(after) or "today" in sel), (hash_, sel, after)
                    assert not errors, errors
                    page.context.close()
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
