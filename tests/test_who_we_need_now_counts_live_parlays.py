"""Who we need now: over the Live tab's panels, one list across every league of the bets most of our parlays in play still need
(web/js/report.js needNow, needWords, needRow, needDraw; 30 December 2026).

On a busy night the tab is a long scroll of parlays, one league at a time, and the same player stands on ten of them: on 28
December 160 parlays came down to 121 bets, and ten of those were on 74 parlays. What these hold:

  * a bet counts the parlays that are alive and still need it, never a lost one, and says how many of them need nothing else;
  * the same player's other number is another bet; an SGPX parlay counts with the same bet on the game's own parlays;
  * a game saved for later keeps its bets out of it, and so does every SGPX parlay with a leg in it; a parlay whose games have
    not started is not in play, and a bet of a finished game waits for the official result: neither is a row;
  * the lost parlays stand in the first sentence beside the ones alive; with everything decided it says so in one line;
  * a visitor's place under the scoreboard is never touched, and a night with nothing in play draws nothing;
  * a college player who missed is not named in the list of misses;
  * in a browser (QB_BROWSER_TESTS=1), over a new answer: the same rows stay (no flicker), what is open stays open, somebody
    further down the page is not moved, and nothing is wider than a 320 px phone; two minutes without an answer are said.

    python3 tests/test_who_we_need_now_counts_live_parlays.py
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import reportlive as RL  # noqa: E402

REPORT = ROOT / "web" / "js" / "report.js"
NODE = shutil.which("node") or "/opt/node22/bin/node"


def leg(who, team, words, market, side, line, cur=None, game="", start="", live=True):
    """One leg as engine/reportlive reads it: what it needs while its game is on, its result once its number has decided it."""
    out = {"player": who, "team": team, "pick": f"{who} {words}", "market": market, "side": side, "line": line}
    if game:
        out["game"] = game
    if start:
        return {**out, "start": start}
    if cur is None:
        return out
    need = RL.need_words(side, line, cur)
    out["current"] = cur
    if need.startswith(("Cleared", "Done")):
        out["result"] = "won"
    elif need.startswith(("Lost", "Past")):
        out["result"] = "lost"
    elif live:
        out["need"] = need
    return out


def ticket(*legs, over=False, **more):
    return {"kind": "two", "title": "2-leg parlay 1", "legs": list(legs), **RL.standing(list(legs), over), **more}


WARD = leg("Cam Ward", "TEN", "over 199.5 passing yards", "pass_yds", "over", 199.5, 139)
MORE = leg("Cam Ward", "TEN", "over 224.5 passing yards", "pass_yds", "over", 224.5, 139)
JEANTY = leg("Ashton Jeanty", "LV", "over 60.5 rushing yards", "rush_yds", "over", 60.5, 71)
POLLARD = leg("Tony Pollard", "TEN", "to score a touchdown", "anytime_td", "yes", .5, 0)
BOWERS = leg("Brock Bowers", "LV", "under 3.5 receptions", "receptions", "under", 3.5, 5)
RUN = leg("Christian McCaffrey", "SF", "to score a touchdown", "anytime_td", "yes", .5, game="SF@KC", start="2026-12-28T01:20Z")
MITCH = leg("Donovan Mitchell", "CLE", "over 3.5 assists", "assists", "over", 3.5, 2)
TATUM = leg("Jayson Tatum", "BOS", "over 7.5 rebounds", "rebounds", "over", 7.5, 9)
BROWN = leg("Jaylen Brown", "BOS", "over 22.5 points", "points", "over", 22.5, 25)
TRAE = leg("Trae Young", "ATL", "over 8.5 assists", "assists", "over", 8.5, 8, live=False)


def night():
    """Titans at Raiders in the third quarter, a later game, an SGPX group, and the NBA: a live game and a finished one."""
    return {"tickets": 11, "picks": 0, "live": 2, "leagues": [
        {"league": "nfl", "games": [
            {"away": "TEN", "home": "LV", "state": "live", "clock": "Q3 7:12", "tickets": [
                ticket(WARD, POLLARD), ticket(WARD, JEANTY), ticket(WARD, BOWERS), ticket(MORE, POLLARD)]},
            {"away": "SF", "home": "KC", "state": "upcoming", "clock": "", "start": "2026-12-28T01:20Z", "tickets": [ticket(RUN, RUN)]},
            {"away": "", "home": "", "sgpx": True, "state": "live", "clock": "", "tickets": [
                ticket({**WARD, "game": "TEN@LV"}, RUN, phase="live"), ticket(RUN, RUN, phase="upcoming")]}]},
        {"league": "nba", "games": [
            {"away": "CLE", "home": "BOS", "state": "live", "clock": "Q3 4:12", "tickets": [ticket(MITCH, TATUM), ticket(TATUM, BROWN)]},
            {"away": "ATL", "home": "SAS", "state": "final", "clock": "Final", "tickets": [
                ticket(TRAE, TATUM, over=True), ticket(TRAE, BOWERS, over=True)]}]}]}


BEFORE = ("const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\"/g, '&quot;');"
          "globalThis.window = {}; globalThis.touched = []; const place = new Proxy({ innerHTML: 'the lock card' },"
          " { set(o, k, v) { touched.push(k); o[k] = v; return true; }, get(o, k) { if (typeof k === 'string' && k !== 'innerHTML') touched.push(k); return o[k]; } });"
          "globalThis.document = { addEventListener() {}, getElementById: () => place }; globalThis.escapeHtml = esc; globalThis.escapeAttr = esc;"
          "globalThis.lgCode = (s) => s.toUpperCase(); globalThis.playerAvatar = () => ''; globalThis.icon = () => ''; globalThis.bookTileHTML = () => '';\n")


def _node(expr, src=None, doc=None):
    js = (BEFORE + (src or REPORT.read_text(encoding="utf-8")) + f"\nconst R = window.QBReport, doc = {json.dumps(doc or night())};"
          "const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim();"
          "const said = (x) => x && { words: text(R.needWords(x)), need: x.need.map((b) => [b.l.pick, b.n, b.last, text(R.needRow(b))]), on: x.on, soon: x.soon,"
          " saved: x.saved, won: x.won_bets.map((b) => text(R.needRow(b, 'won'))), lost: x.lost_bets.map((b) => text(R.needRow(b, 'lost'))) };"
          f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _have_node():
    if not Path(NODE).exists():
        print("      (skipped: node not installed)")
        return False
    return True


def test_a_bet_counts_the_live_parlays_that_still_need_it(src=None):
    if not _have_node():
        return
    got = _node("said(R.needNow(doc))", src)
    ward = got["need"][0]
    assert ward[:3] == ["Cam Ward over 199.5 passing yards", 3, 1], ("two of its game's and the SGPX one; the fourth has lost", got["need"])
    assert ward[3] == "Cam Ward over 199.5 passing yards Has 139 of 199.5 Needs 61 more On 3 live parlays 1 needs nothing else NFL TEN at LV, Q3 7:12", ward
    assert [b[:3] for b in got["need"][1:]] == [
        ["Tony Pollard to score a touchdown", 2, 0], ["Donovan Mitchell over 3.5 assists", 1, 1],
        ["Cam Ward over 224.5 passing yards", 1, 0],                     # his other number is another bet
        ["Christian McCaffrey to score a touchdown", 1, 0]], ("one on a game still to come goes last", got["need"])
    assert got["need"][2][3].endswith("Needs 2 more On 1 live parlay It needs nothing else NBA CLE at BOS, Q3 4:12"), got["need"][2]
    assert re.search(r"On 1 live parlay NFL SF at KC, starts (\w+ )?\d+:20", got["need"][4][3]), got["need"][4]
    # A parlay across two games: one is over and waits for its official result, the other is being played.
    both = {"leagues": [{"league": "nba", "games": [{"away": "CLE", "home": "BOS", "state": "live", "clock": "Q4 2:00", "tickets": []},
                                                    {"away": "ATL", "home": "SAS", "state": "final", "clock": "Final", "tickets": []},
                                                    {"away": "", "home": "", "sgpx": True, "state": "live", "clock": "", "tickets": [
                                                        ticket({**MITCH, "game": "CLE@BOS"}, {**TRAE, "game": "ATL@SAS"}, phase="live")]}]}]}
    got = _node("said(R.needNow(doc))", src, both)
    assert [b[0] for b in got["need"]] == ["Donovan Mitchell over 3.5 assists"], ("nobody can root for a finished game's bet", got["need"])


def test_the_sentence_says_the_lost_ones_beside_the_live_ones(src=None):
    if not _have_node():
        return
    got = _node("said(R.needNow(doc))", src)
    assert got["words"] == ("5 of our parlays are still alive, 1 has landed, 2 have lost, 1 waits for the official result. "
                            "2 of their games are being played."), got["words"]
    assert got["soon"] == 2, "the parlays whose games have not started are not in play"
    assert [w.split(" Has")[0] for w in got["won"]] == ["Jayson Tatum over 7.5 rebounds", "Ashton Jeanty over 60.5 rushing yards",
                                                        "Jaylen Brown over 22.5 points", "Jayson Tatum over 7.5 rebounds"], got["won"]
    assert got["won"][0].endswith("In On 2 parlays NBA CLE at BOS, Q3 4:12"), got["won"]
    assert got["lost"] == ["Brock Bowers under 3.5 receptions Has 5 of 3.5 Missed On 1 parlay NBA ATL at SAS, Final",
                           "Brock Bowers under 3.5 receptions Has 5 of 3.5 Missed On 1 parlay NFL TEN at LV, Q3 7:12"], got["lost"]
    assert not got["saved"]
    void = {"legs": [dict(MITCH, result="void"), TATUM], "state": "void", "won": 1, "left": 0}
    odd = {"leagues": [{"league": "nba", "games": [{"away": "CLE", "home": "BOS", "state": "final", "clock": "Final", "tickets": [
        void, void, {"legs": [dict(MITCH, result="push")] * 2, "state": "push", "won": 0, "left": 0}]}]}]}
    assert _node("said(R.needNow(doc))", src, odd)["words"] == "None landed, none lost, 1 pushed, 2 are void. Nothing left to need."


def test_a_saved_game_keeps_its_bets_out(src=None):
    if not _have_node():
        return
    got = _node("(() => { let asked = 0; const x = said(R.needNow(doc, (lg, g) => { asked += 1; return lg === 'nfl' && g.away === 'TEN'; }))"
                "; return { ...x, asked }; })()", src)
    assert [b[0] for b in got["need"]] == ["Donovan Mitchell over 3.5 assists"], ("nor the SGPX parlay with a leg in it", got["need"])
    assert got["saved"] and not any("TEN" in w for w in got["won"] + got["lost"]), got
    assert got["words"] == ("1 of our parlays is still alive, 1 has landed, 1 has lost, 1 waits for the official result. "
                            "1 of their games is being played."), got["words"]
    assert got["asked"] <= 5, ("once a game: it reads the browser's storage", got["asked"])


def test_nothing_in_play_draws_nothing_and_a_lock_card_is_left_alone(src=None):
    if not _have_node():
        return
    later = {**night(), "leagues": [{"league": "nfl", "games": night()["leagues"][0]["games"][1:2]}]}
    for doc in ({"locked": True, "tickets": 9, "picks": 4, "games": 2}, {"leagues": []}, later):
        assert _node("said(R.needNow(doc))", src, doc) is None, doc
    # As the page has it (the tab's own read, a place with a size), and no clock left running behind this test.
    look = ("(() => { globalThis._rl = { at: 1, html: null }; globalThis.setTimeout = () => 1; place.getBoundingClientRect = () => ({ top: 0 }); touched.length = 0;"
            " const drawn = R.livePanel(doc, 'nfl', {}); return [drawn === null, touched.length, place.innerHTML]; })()")
    seen = _node(look, src, {"locked": True, "tickets": 9, "picks": 4, "games": 2})
    assert seen == [True, 0, "the lock card"], ("a visitor's place is not even looked at", seen)
    assert _node(look, src)[1] > 0, "and a member's is"


def test_everything_decided_is_one_line(src=None):
    if not _have_node():
        return
    doc = {"leagues": [{"league": "nfl", "games": [{"away": "TEN", "home": "LV", "state": "live", "clock": "Q4 0:40", "tickets": [
        ticket(JEANTY, TATUM), ticket(WARD, BOWERS), ticket(POLLARD, BOWERS)]}]}]}
    got = _node("said(R.needNow(doc))", src, doc)
    assert got["words"] == "1 landed, 2 lost. Nothing left to need." and got["need"] == [], got
    early = {"leagues": [{"league": "nfl", "games": [{"away": "TEN", "home": "LV", "state": "live", "clock": "Q1 9:40", "tickets": [ticket(WARD, POLLARD)]}]}]}
    assert _node("said(R.needNow(doc))", src, early)["words"] == \
        "1 of our parlays is still alive, none has landed, none has lost. 1 of their games is being played."


def test_a_college_player_who_missed_is_not_named(src=None):
    if not _have_node():
        return
    doc = {"leagues": [{"league": "cfb", "games": [{"away": "HAW", "home": "SDSU", "state": "live", "clock": "Q2 3:10", "tickets": [
        ticket(leg("Nick Cenacle", "HAW", "under 45.5 receiving yards", "rec_yds", "under", 45.5, 61), leg("Pofele Ashlock", "HAW", "over 3.5 receptions", "receptions", "over", 3.5, 1)),
        ticket(leg("Pofele Ashlock", "HAW", "over 3.5 receptions", "receptions", "over", 3.5, 1), WARD)]}]}]}
    got = _node("said(R.needNow(doc))", src, doc)
    assert got["lost"] == ["HAW player under 45.5 receiving yards Has 61 of 45.5 Missed On 1 parlay CFB HAW at SDSU, Q2 3:10"], got["lost"]
    assert any("Pofele Ashlock" in b[0] for b in got["need"]), "somebody we still need is named, as in the parlays below"


def test_names_are_escaped_and_a_full_night_is_quick(src=None):
    if not _have_node():
        return
    doc = night()
    bad = leg("<img src=x onerror=alert(1)>", "TEN", "over 9.5 points", "points", "over", 9.5, 3)
    doc["leagues"][0]["games"][0].update(away="TE<img src=x>N", clock="Q3 <img src=x>")
    doc["leagues"][0]["games"][0]["tickets"] = [ticket(bad, POLLARD)] + [
        ticket(*[leg(f"Player {(i * 7 + j) % 90}", "TEN", "over 9.5 points", "points", "over", 9.5, (i + j) % 9) for j in range(3)]) for i in range(220)]
    html, n, ms = _node("(() => { const x = R.needNow(doc), html = x.need.map((b) => R.needRow(b)).join(''); let best = 1e9;"
                        " for (let i = 0; i < 5; i += 1) { const t = process.hrtime.bigint(); const y = R.needNow(doc); y.need.slice(0, 6).forEach((b) => R.needRow(b));"
                        " best = Math.min(best, Number(process.hrtime.bigint() - t) / 1e6); } return [html, x.alive, best]; })()", src, doc)
    assert "<img src=x" not in html and "&lt;img src=x" in html
    assert n > 200 and ms < 50, (n, ms)


FACE = "https://static.www.nfl.com/image/upload/f_auto,q_auto/league/one"
READ = """() => { const b = document.querySelector('.need-box'), rows = [...b.querySelectorAll('[data-need="list"] > li')];
  const words = (r) => [...r.querySelectorAll('.gr-parlay-who b, .grl-pick, .grl-has, .grl-need, .grl-chip, .need-foot > *')].map((e) => e.textContent).join(' ');
  return { rows: rows.map(words), kept: rows.filter((r) => r.__was).length, faces: rows.filter((r) => { const i = r.querySelector('img'); return i && i.__was; }).length,
    open: [...b.querySelectorAll('details[open]')].map((d) => d.id), missed: b.querySelectorAll('[data-need="lost-list"] > li').length, all: b.querySelector('[data-need="all"]').textContent,
    words: b.querySelector('.need-sum').textContent, note: b.querySelector('.need-small').textContent, tall: b.offsetHeight,
    wide: Math.max(...[...b.querySelectorAll('*')].map((e) => e.getBoundingClientRect().right)) - b.getBoundingClientRect().right,
    small: [...b.querySelectorAll('button, summary')].filter((e) => e.offsetHeight && (e.offsetHeight < 44 || e.offsetWidth < 44)).length }; }"""
ASK = "() => { _rl.at = 0; return reportLiveAsk(); }"


def _on_the_live_tab(say, play, at=None, tab="live"):
    """``play(page)`` on a member's Live tab on a 320 px phone, whose answer is ``say["doc"]`` (None: the request fails;
    a list: it is kept waiting there). ``at``: the page's own clock, stopped there and moved on by hand. ``tab``: another
    page to open on, before the Live tab."""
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
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 320, "height": 700}, is_mobile=True, has_touch=True, service_workers="block",
                                           timezone_id="America/New_York", bypass_csp=True).new_page()      # the waits below poll an expression
                errors, base = [], f"http://127.0.0.1:{port}/"
                page.on("pageerror", lambda e: errors.append(str(e)))

                def route(r):
                    u = r.request.url
                    if "/image/upload/" in u:
                        return r.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><circle cx="24" cy="24" r="24"/></svg>',
                                         headers={"Access-Control-Allow-Origin": "*"})
                    if not u.startswith(base):
                        return r.abort()
                    if "/api/report_live" in u and isinstance(say["doc"], list):
                        return say["doc"].append(r)
                    if "/api/report_live" in u:
                        return r.fulfill(status=200 if say["doc"] else 503, content_type="application/json", body=json.dumps(say["doc"] or {}))
                    return r.continue_()
                page.route("**/*", route)
                if at:
                    page.clock.install(time=at)
                page.goto(f"{base}index.html?sport=nfl#{tab}", wait_until="domcontentloaded")
                there = "!!document.querySelector('.need-box [data-need=\"list\"] > li')" if tab == "live" else "!!(_rl.doc && window.QBReport)"
                for _ in range(60 if at else 0):
                    page.clock.run_for(500)
                    page.wait_for_timeout(50)
                    if page.evaluate(there):
                        break
                page.wait_for_function(there, timeout=30000)
                play(page)
                assert not errors, errors
                if os.environ.get("QB_SHOT"):
                    page.screenshot(path=os.environ["QB_SHOT"])
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_in_a_browser_nothing_flickers_and_nothing_jumps():
    big = night()
    crowd = [leg(f"Reader Favorite {i}", "CLE", "over 4.5 rebounds", "rebounds", "over", 4.5, i % 4) for i in range(8)]
    big["leagues"][1]["games"][0]["tickets"] += [ticket(crowd[i], crowd[(i + 1) % 8]) for i in range(8)]
    for x in big["leagues"]:
        for g in x["games"]:
            for t in g["tickets"]:
                t["legs"] = [dict(l, headshot=FACE) for l in t["legs"]]
    text = json.dumps(big)
    moved = json.loads(text.replace('"current": 139, "need": "Needs 61 more"', '"current": 151, "need": "Needs 49 more"').replace("Q3 7:12", "Q3 5:02").replace("Q3 4:12", "Q3 3:20"))
    fewer = copy.deepcopy(moved)
    fewer["leagues"][1]["games"] = [dict(fewer["leagues"][1]["games"][0], tickets=[])]      # the other league's parlays are all gone
    say = {"doc": big}

    def play(page):
        first = page.evaluate(READ)
        assert len(first["rows"]) == 6 and first["all"] == "Show all 13" and first["wide"] < .5 and not first["small"], first
        assert first["rows"][0] == "Cam Ward over 199.5 passing yards Has 139 of 199.5 Needs 61 more On 3 live parlays 1 needs nothing else NFL TEN at LV, Q3 7:12", first["rows"][0]
        page.locator("#need-lost > summary").click()
        page.wait_for_timeout(300)
        page.evaluate("() => document.querySelectorAll('.need-list > li, .need-list img').forEach((e) => { e.__was = 1; })")
        say["doc"] = moved
        page.evaluate(ASK)
        page.wait_for_function("document.querySelector('.need-list > li').textContent.includes('Needs 49 more')", timeout=20000)
        now = page.evaluate(READ)
        assert now["kept"] == 6 and now["faces"] == 6, ("the rows and their faces are the same ones", now)
        assert now["open"] == ["need-lost"] and now["missed"] == 2, now
        for want in ([], ["need-lost"]):                      # a tap shuts the fold and it stays shut; another, and it stays open
            page.locator("#need-lost > summary").click()
            page.wait_for_timeout(300)
            assert page.evaluate(READ)["open"] == want, (want, page.evaluate(READ))
        page.locator('[data-need="all"]').click()
        page.wait_for_function("document.querySelectorAll('[data-need=\"list\"] > li').length === 13", timeout=5000)
        assert page.evaluate(READ)["all"] == "Show the top six"
        # Somebody reading further down: the list over them loses most of its rows, and they are not moved.
        # (An iPhone does not hold the page still by itself, so this browser may not either.)
        page.add_style_tag(content="* { overflow-anchor: none !important; }")
        page.evaluate("() => { const t = [...document.querySelectorAll('#live-picks .grl-t')].pop(); t.scrollIntoView({ block: 'center' }); window.__eye = t; }")
        page.wait_for_timeout(1200)
        was = page.evaluate("[window.__eye.getBoundingClientRect().top, document.querySelector('.need-box').offsetHeight]")
        say["doc"] = fewer
        page.evaluate(ASK)
        page.wait_for_function("document.querySelectorAll('[data-need=\"list\"] > li').length === 4", timeout=20000)
        page.wait_for_timeout(400)
        at = page.evaluate("[window.__eye.isConnected, window.__eye.getBoundingClientRect().top, document.querySelector('.need-box').offsetHeight]")
        assert at[0] and at[2] < was[1] - 300 and abs(at[1] - was[0]) < 3, (was, at)
        say["doc"] = moved
        page.reload(wait_until="domcontentloaded")                # the app was put away and is loaded again
        page.wait_for_selector('.need-box [data-need="list"] > li', timeout=30000)
        back = page.evaluate(READ)
        assert len(back["rows"]) == 13 and back["open"] == ["need-lost"] and back["missed"] == 2, back

    _on_the_live_tab(say, play)


def test_in_a_browser_a_lost_connection_is_said_in_its_own_line():
    say = {"doc": night()}

    def play(page):
        was = page.evaluate(READ)
        assert was["note"] == "Counted by our parlays, not by your money. 2 more wait for their games to start.", was["note"]
        since = page.evaluate("tzTime(new Date(_rl.at))")
        assert re.fullmatch(r"8:0[5-6] PM", since), since
        say["doc"] = None
        for _ in range(26):
            page.clock.run_for(5000)
        page.wait_for_function("document.querySelector('.need-small').textContent.startsWith('No new')", timeout=5000)
        now = page.evaluate(READ)
        assert now["note"] == f"No new numbers since {since}. 2 more wait for their games to start.", now["note"]
        assert now["rows"] == was["rows"] and now["tall"] == was["tall"], ("the numbers it has stay, and nothing under it moves", was, now)
        say["doc"] = night()
        page.evaluate(ASK)
        page.clock.run_for(4000)
        page.wait_for_function("document.querySelector('.need-small').textContent.startsWith('Counted')", timeout=5000)

    _on_the_live_tab(say, play, at="2026-12-28T01:05:00Z")


def test_in_a_browser_an_old_answer_is_never_shown_as_a_new_one():
    """Read ahead of the tab, and the tab opened an hour later. The panel waits for its own answer and so does the list;
    when that one is lost, the time said is the numbers' own. A phone asleep in a pocket ages them too."""
    first = 1798419900                                           # 8:05 PM Eastern on 27 December 2026
    say = {"doc": dict(night(), at=first)}
    note = "document.querySelector('.need-small').textContent"

    def play(page):
        assert page.evaluate("[state.view, _rl.ahead, !document.querySelector('.need-box')]") == ["bestparlays", True, True]
        say["doc"] = held = []
        page.clock.fast_forward(3600 * 1000)
        page.evaluate("switchView('live', true)")
        for _ in range(7):
            page.clock.run_for(1000)
            page.wait_for_timeout(50)
        assert held and page.evaluate("[state.view, document.querySelectorAll('.need-box, #live-picks .grl-game').length]") == ["live", 0], "both wait"
        say["doc"] = None                                        # …and the connection is gone
        for r in held:
            r.abort()
        for _ in range(45):
            page.clock.run_for(3000)
            page.wait_for_timeout(30)
        assert page.evaluate(note) == "No new numbers since 8:05 PM. 2 more wait for their games to start.", page.evaluate(f"[{note}, tzTime(new Date(_rl.at))]")
        say["doc"] = dict(night(), at=first + 3900)              # 9:10 PM: it is back
        page.evaluate(ASK)
        page.clock.run_for(4000)
        page.wait_for_function(f"{note}.startsWith('Counted')", timeout=5000)
        say["doc"] = None
        page.clock.fast_forward(40 * 60 * 1000)                  # asleep, and no connection where it wakes
        page.clock.run_for(4000)
        page.wait_for_function(f"{note}.startsWith('No new numbers since 9:10 PM.')", timeout=5000)

    _on_the_live_tab(say, play, at="2026-12-28T01:05:00Z", tab="bestparlays")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
