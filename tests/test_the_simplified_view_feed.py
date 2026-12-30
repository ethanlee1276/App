"""Qellys Book Simplified View: one feed of every league's best parlays and picks (7 December 2026).

Ethan: "We can have a mode called Kelly's Book Simplified View and Kelly's Book Advanced View. Kind of think of
Coinbase and Coinbase Advanced, how it's the same app but two different views ... a feed with the best parlays and
picks listed at the top ... all sports included. So we could have the best NFL parlay and best NHL parlay in the same
spot up top, and you scroll through kind of like a feed to find the best picks and parlays."

Held here:
  * the feed (engine/simplefeed): each league's posted report tickets in its Best Parlays order, woven tier by tier
    across the two-leg, three-leg and scorer lists; its Most Likely picks in that board's order, only those its page
    shows as picks; a game under way or over leaves both; a board it cannot read is named and costs the rest nothing;
  * the file is mixed: its counts free, its parlays and picks paid keys (a reader without a plan sees how many);
  * the refresh cycle writes it once every board has had its turn, beside the day's top pick;
  * one app, two views: a switch in the bar and in the menu, remembered on the device and taken from `?mode=`, the
    Simplified View's chrome stepping aside and its home being the feed, the tour kept to the Advanced View;
  * in a browser (QB_BROWSER_TESTS=1), on a phone: the feed draws every league, narrows to one, the switch goes back
    to the Advanced View and is remembered, and a reader without a plan sees the counts and the plans.

    python3 tests/test_the_simplified_view_feed.py
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import gameparlays as GP                                  # noqa: E402
from engine import gate                                               # noqa: E402
from engine import simplefeed as SF                                   # noqa: E402

NOW = dt.datetime(2099, 12, 7, 18, 0, tzinfo=dt.timezone.utc)
DAY = "2099-12-07"


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _leg(p, player, team="COL", side="UNDER", market="goals", line=0.5, odds=-200):
    return {"player": player, "team": team, "market": market, "market_label": market.title(), "side": side,
            "line": line, "odds": odds, "book": "FanDuel", "p": p, "why": ["because " + player]}


def _ticket(legs, joint, book="FanDuel"):
    return {"legs": legs, "joint": joint, "take_words": "+150", "fair_words": "+120", "class": "balanced",
            "one_book": {"book": book, "words": f"{book} has every leg"}}


def _boards():
    late, early = "2099-12-08T02:00:00Z", f"{DAY}T17:00:00Z"
    games = [{"away": "NYI", "home": "COL", "date": DAY, "kickoff": late},
             {"away": "BOS", "home": "TOR", "date": DAY, "kickoff": early, "live": {"state": "live"}}]
    gp = {"games": [
        {"away": "NYI", "home": "COL", "date": DAY, "kickoff": late,
         "twos": [_ticket([_leg(.8, "A"), _leg(.75, "B")], .6), _ticket([_leg(.7, "C"), _leg(.7, "D")], .49)],
         "threes": [_ticket([_leg(.8, "A"), _leg(.75, "B"), _leg(.7, "C")], .42)],
         "scorers": [_ticket([_leg(.35, "E", side="OVER", market="anytime_goal"),
                              _leg(.3, "F", side="OVER", market="anytime_goal")], .1)]},
        {"away": "BOS", "home": "TOR", "date": DAY, "kickoff": early,
         "twos": [_ticket([_leg(.8, "G", team="TOR"), _leg(.75, "H", team="TOR")], .6)]}]}
    nhl = {"sport": "nhl", "games": games, "game_parlays": gp}
    nhl["game_parlays"]["ranked"] = GP.rank_parlays(nhl["game_parlays"], "nhl")
    row = lambda player, **k: {"player": player, "team": "COL", "market": "sog", "market_label": "Shots on Goal",
                               "side": "over", "line": 2.5, "odds": -150, "book": "DraftKings", **k}
    nhl["likely_board"] = {"rows": [
        row("A", model_prob=.7, tier="top", case_lines=["shoots a lot"]),
        row("B", model_prob=.8, tier="top", odds=-300),            # heavier than the page's price cap
        row("C", model_prob=.5, tier="look"),                      # under the page's bar
        row("D", model_prob=.7, tier="strong", reserve=True),      # a reserve, not a pick
        row("L", model_prob=.7, tier="strong", ranked=False),      # a lean
        row("G", model_prob=.7, tier="top", team="TOR")]}          # his game is under way
    nba = {"sport": "nba", "games": [{"away": "BOS", "home": "NYK", "date": DAY, "kickoff": late}],
           "likely_board": {"rows": [
               {"player": f"P{i}", "team": "NYK", "market": "points", "market_label": "Points", "side": "over",
                "line": 20.5 + i, "odds": -120, "model_prob": .7 - i * .01, "tier": "top" if i < 3 else "strong",
                "book": "FanDuel"} for i in range(15)]},
           "game_parlays": {"games": [], "ranked": {"twos": [], "threes": [], "scorers": [], "left_off": {}}}}
    return {"nhl": nhl, "nba": nba, "cbb": None}


def _feed():
    return SF.build(_boards(), NOW)


def test_each_leagues_parlays_are_woven_tier_by_tier_and_a_started_game_leaves():
    feed = _feed()
    got = [(c["type"], c["tier"], c["joint"]) for c in feed["parlays"] if c["sport"] == "nhl"]
    # the best two-leg, the best three-leg, the next two-leg (all Top), then the Strong scorer pair
    assert [g[0] for g in got] == ["twos", "threes", "twos", "scorers"], got
    assert [g[1] for g in got] == ["top", "top", "top", "strong"], got
    # BOS@TOR is under way: its ticket is gone
    assert all(c["game"] == "NYI@COL" for c in feed["parlays"]), feed["parlays"]
    card = feed["parlays"][0]
    assert card["title"] == "Two-leg parlay" and card["starts_at"] == "2099-12-08T02:00:00Z"
    assert card["book"] == "FanDuel" and card["take_words"] == "+150" and len(card["legs"]) == 2
    assert card["legs"][0]["why"] == ["because A"] and card["legs"][0]["p"] == .8
    assert len({c["id"] for c in feed["parlays"]}) == len(feed["parlays"]), "every card has its own id"
    assert [c["title"] for c in feed["parlays"] if c["type"] == "scorers"] == ["Goal-scorer pair"]


def test_a_leg_that_reads_lower_than_its_own_card_says_why():
    """30 December 2026: "Jaylen Brown over 9.5 rebounds" 73% on his card and 69% on the ticket above it. A ticket counts
    a leg at the lower of our chance and the book's; the Parlays page and the report say so, and Simple did not. The page
    writes the line from the two chances, so a half (68.5%) reads the same in it as beside the leg."""
    import shutil
    import subprocess
    boards = _boards()
    first = boards["nhl"]["game_parlays"]["games"][0]["twos"][0]["legs"]
    first[0].update(p=0.685, p_own=0.725)
    first[1].update(p=0.75, p_own=0.79)
    cards = SF.build(boards, now=NOW)["parlays"]
    held = next(c for c in cards if any("own" in l for l in c["legs"]))
    plain = next(c for c in cards if not any("own" in l for l in c["legs"]))
    assert [(l["p"], l["own"]) for l in held["legs"]] == [(0.685, 0.725), (0.75, 0.79)], held
    src = _read("web", "js", "simple.js")
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not os.path.exists(node):
        print("      (skipped: no node)")
        return
    fns = "".join(src[src.index(f"function {f}("):src.index("\n}", src.index(f"function {f}(")) + 2] + "\n"
                  for f in ("sfHeldHTML", "sfParlayHTML", "sfSgpxHTML") if f"function {f}(" in src)
    code = ("const _sf = {bets: []}, no = () => '', escapeHtml = String, escapeAttr = String, icon = no, sfLabel = no, sfTeam = no,"
            " sfNews = () => [], sfOuts = () => [], sfWhat = no, sfGamePath = no, sfHeadHTML = no, sfMainsHTML = no, sfOutHTML = no,"
            " sfFace = no, sfNewsHTML = no, sfOdds = no, " + next(x for x in src.split("\n") if x.startswith("const sfPct"))[6:] + "\n" + fns
            + f"for (const c of {json.dumps([held, plain])}) for (const f of [sfParlayHTML, sfSgpxHTML]) console.log(JSON.stringify(f(c, false)));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    drawn = [json.loads(x) for x in out.stdout.split("\n") if x]
    line = "<li>Each leg counts at the lower of our chance and the book’s: A 69% (ours 73%); B 75% (ours 79%)</li></ul></details>"
    assert [d.count(line) for d in drawn] == [1, 1, 0, 0] and all("because" in d for d in drawn), drawn[0][-700:]
    assert ['<span class="sf-lp">69%</span>' in d for d in drawn] == [True, True, False, False]


def test_the_picks_are_the_ones_the_most_likely_page_shows():
    feed = _feed()
    nhl = [c["player"] for c in feed["picks"] if c["sport"] == "nhl"]
    assert nhl == ["A"], nhl
    a = next(c for c in feed["picks"] if c["player"] == "A")
    assert a["p"] == .7 and a["tier"] == "top" and a["game"] == "NYI@COL" and a["why"] == ["shoots a lot"]
    nba = [c["player"] for c in feed["picks"] if c["sport"] == "nba"]
    assert nba == [f"P{i}" for i in range(SF.PICKS_PER_LEAGUE)], nba
    # a locked pick stays while it is at the bar, as on the page
    assert SF.showable({"player": "X", "model_prob": .6, "locked": True, "odds": -400})
    assert not SF.showable({"player": "X", "model_prob": .5, "locked": True})
    # a touchdown the matchup backs stays under the bar, as on the page
    assert SF.showable({"player": "X", "model_prob": .42, "backed_note": "42% — backed by the matchup"})


def test_the_over_under_pages_strong_picks_are_woven_in():
    """Ethan, 7 December 2026: "new features needs too use all of our data and wrap into everything". The Over/Under
    page's Strong picks join each league's picks, every third card, at most OU_PER_LEAGUE; never one the Most Likely
    list already has for the player and market, one whose player is listed or gone from the board, or a game under
    way. The page's copy is the one before (it is written right after the feed)."""
    boards = _boards()
    nba = boards["nba"]
    nba["recommendations"] = [
        {"player": n, "team": "NYK", "market": m, "line": 5.5, "injury_status": st}
        for n, m, st in (("Q1", "reb", ""), ("Q2", "ast", ""), ("Q3", "reb", "Questionable"), ("P0", "points", ""),
                         ("Q5", "reb", ""), ("Q6", "reb", ""), ("Q7", "reb", ""), ("Q8", "fg3m", ""))]
    def ou(player, market, tier="strong", **k):
        return {"sport": "nba", "kind": "overunder", "player": player, "team": "NYK", "market": market,
                "market_label": market.upper(), "side": "under", "line": 5.5, "odds": -115, "book": "FanDuel",
                "p": .61, "tier": tier, "away": "BOS", "home": "NYK", "date": DAY, "why": ["the sims say under"], **k}
    page = {"picks": [ou("Q1", "reb"), ou("Q2", "ast", tier="solid"), ou("Q3", "reb"), ou("P0", "points"),
                      ou("Gone", "reb"), ou("Q5", "reb"), ou("Q6", "reb"), ou("Q7", "reb"), ou("Q8", "fg3m"),
                      dict(ou("Q1", "reb"), sport="nhl")]}
    feed = SF.build(boards, NOW, overunder=page)
    got = [(c["player"], c["kind"]) for c in feed["picks"] if c["sport"] == "nba"]
    names = [g[0] for g in got]
    assert [g[0] for g in got if g[1] == "overunder"] == ["Q1", "Q5", "Q6", "Q7"], got
    assert names[:6] == ["P0", "P1", "Q1", "P2", "P3", "Q5"], names
    assert len(got) == SF.PICKS_PER_LEAGUE + SF.OU_PER_LEAGUE
    q1 = next(c for c in feed["picks"] if c["player"] == "Q1")
    assert q1["tier_label"] == "Over/Under: Strong" and q1["side"] == "under" and q1["p"] == .61, q1
    assert q1["game"] == "BOS@NYK" and q1["why"] == ["the sims say under"] and q1["id"].startswith("nba:ou:Q1")
    assert next(x for x in feed["leagues"] if x["sport"] == "nba")["n_overunder"] == 4
    assert not [c for c in feed["picks"] if c["sport"] == "nhl" and c["kind"] == "overunder"], "no NHL line for Q1"
    assert SF.build(_boards(), NOW) == SF.build(_boards(), NOW, overunder=None), "no page: the feed as it was"
    la = _read("launch.py")
    assert 'feed = simplefeed.build(boards, overunder=ou_last if isinstance(ou_last, dict) else None)' in la
    assert '_gate.board_source(ROOT / "web" / "data" / "over_under.json")' in la
    assert 'c.kind === "overunder" ? "Over/Under" : "Player prop"' in _read("web", "js", "simple.js")


def test_a_board_it_cannot_read_is_named_and_costs_the_rest_nothing():
    feed = _feed()
    assert feed["missing"] == ["cbb"], feed.get("missing")
    lg = {x["sport"]: x for x in feed["leagues"]}
    assert lg["nhl"]["n_parlays"] == 4 and lg["nhl"]["n_picks"] == 1 and lg["nba"]["n_picks"] == 12
    assert lg["nhl"]["next_game"] == "2099-12-08T02:00:00Z"
    broken = SF.build({"nhl": {"games": "not a list", "game_parlays": {"games": 7}}}, NOW)
    assert broken["parlays"] == [] and broken["picks"] == []
    assert SF.summary(feed).startswith("simple feed: NBA 0+12, NHL 4+1")


def test_the_file_is_mixed_its_counts_free_and_its_cards_paid():
    assert "simple_feed.json" in gate.KNOWN_BOARDS and "simple_feed.json" in gate.MIXED_FILES
    assert not gate.is_free("simple_feed.json") and not gate.is_wholly_paid("simple_feed.json")
    assert "parlays" in gate.PAID_KEYS and "picks" in gate.PAID_KEYS
    out = gate.redact(_feed(), "simple_feed.json")
    assert out["parlays"] == [] and out["picks"] == []
    assert out["locked"] == {"parlays": 4, "picks": 13} and out["locked_reason"] == "subscription"
    assert {x["sport"] for x in out["leagues"]} == {"nba", "nhl"}, "the counts stay free"


def test_the_cycle_writes_it_once_every_board_has_had_its_turn():
    src = _read("launch.py")
    i = src.index("        _write_day_top_pick()\n")
    assert src.index("        _write_simple_feed()\n", i) < src.index("        _checkpoint_wal()\n", i)
    j = src.index("def _write_simple_feed()")
    body = src[j:src.index("\ndef ", j + 10)]
    assert '_gate.publish(feed, ROOT / "web" / "data" / "simple_feed.json", "simple_feed.json")' in body
    assert "_gate.board_source(ROOT / BOARD_FILES[sport])" in body, "the full private copy, as the top pick reads"
    assert '(_seasons_public() or {}).get("over")' in body, "a league whose season is over is left out"


def test_the_feed_takes_the_boards_the_top_pick_just_read():
    # Every board was parsed twice a cycle, once for the day's top pick and again for the feed a moment later; the
    # top pick hands its boards over, the feed takes them once and only while fresh, and reads its own otherwise.
    import time as _t
    import launch
    src = _read("launch.py")
    j = src.index("def _write_day_top_pick()")
    top = src[j:src.index("\ndef ", j + 10)]
    assert top.index("_HANDED_BOARDS.clear()") < top.index("for sport in potd.TOP_PICK_LEAGUES:")
    assert "_HANDED_BOARDS.update(at=time.monotonic(), boards=dict(boards))" in top
    k = src.index("def _write_simple_feed()")
    feed = src[k:src.index("\ndef ", k + 10)]
    assert feed.index("handed = _take_handed_boards()") < feed.index("simplefeed.build(boards, overunder=")
    assert "if sport in handed:" in feed and "boards[sport] = handed[sport] or None" in feed
    nhl, nba = _boards()["nhl"], _boards()["nba"]
    launch._HANDED_BOARDS.clear()
    launch._HANDED_BOARDS.update(at=_t.monotonic(), boards={"nhl": nhl, "nba": nba, "mlb": None, "cbb": {}})
    got = launch._take_handed_boards()
    assert got == {"nhl": nhl, "nba": nba, "mlb": None, "cbb": {}}, "None: no file; {}: a board it could not parse"
    assert launch._take_handed_boards() == {}, "taken once"
    launch._HANDED_BOARDS.update(at=_t.monotonic() - launch._HANDED_BOARDS_TTL - 1, boards={"nhl": nhl})
    assert launch._take_handed_boards() == {} and not launch._HANDED_BOARDS, "too old: the feed reads its own"


def test_the_heartbeat_counts_the_feed():
    import launch
    c = SF.census(_feed())
    # `weighed` is every league the pass was handed a board for whatever came of it (10 December 2026): the feed
    # lists a league only once it has a parlay, a pick or a game still to come, so without it the live check reads a
    # league waiting on its prices — or one whose last game has started — as a board that never reached the feed.
    assert c == {"at": "2099-12-07T18:00:00Z", "leagues": {"nba": [0, 12], "nhl": [4, 1]},
                 "weighed": ["nba", "cbb", "nhl"], "missing": ["cbb"]}, c
    broke = SF.census({"generated_at": "x", "leagues": [], "missing": ["nhl"], "errors": {"nhl": "KeyError: 'away'"}})
    assert broke["errors"] == {"nhl": "KeyError"}, "the error's name only"
    assert SF.census({}) == {"at": None, "leagues": {}}
    assert '"simple_feed": _simple_feed_public()' in _read("launch.py")
    launch._SIMPLE_FEED_LAST.clear()
    assert launch._simple_feed_public() == {}, "nothing before the first pass"
    launch._SIMPLE_FEED_LAST.update(c, ms=12, handed=2)
    pub = launch._simple_feed_public()
    assert pub["leagues"] == {"nba": [0, 12], "nhl": [4, 1]} and pub["ms"] == 12 and pub["handed"] == 2
    pub["leagues"] = {}
    assert launch._simple_feed_public()["leagues"], "the heartbeat gets a copy"
    launch._SIMPLE_FEED_LAST.clear()
    json.dumps(c)


def test_one_app_two_views():
    app = _read("web", "js", "app.js")
    html = _read("web", "index.html")
    css = _read("web", "css", "styles.css")
    # the switch in the bar, both views in the menu, the feed's own page
    assert 'id="mode-switch"' in html and 'data-mode-pick="simple"' in html and 'data-mode-pick="advanced"' in html
    # the menu's pair is one small row of two words, no lines saying what each is (Ethan, 8 December 2026)
    assert 'title="Simplified View">Simple</button>' in html and 'title="Advanced View">Advanced</button>' in html
    assert "One feed of the best picks and parlays, every sport" not in html and "Every page, board and tool" not in html
    sb = css[css.index(".sb-mode {"):css.index(".simple-mode .sidebar")]
    assert ".sb-mode-btn span" not in sb and "white-space: nowrap" in sb and "min-height: 30px" in sb
    assert '<section class="view" id="view-simple"></section>' in html
    assert 'id="mode-feed" href="#simple" hidden' in html
    # remembered on the device, taken from ?mode=, applied before the first view is chosen
    assert 'function modeKey() { return "qb_mode"; }' in app and "var _modeMem = null;" in app
    boot = app[app.index("adoptCleanURL();\n// The reader's view"):]
    assert boot.index("adoptViewMode();") < boot.index("initialView();")
    assert 'new URLSearchParams(location.search).get("mode")' in app
    # the feed is a page: routed, off any one league, open to a reader without a plan, drawn from its room
    i = app.index("const VIEW_ORDER")
    assert '"simple"' in app[i:app.index("];", i)]
    j = app.index("const OFF_LEAGUE_VIEWS")
    assert '"simple"' in app[j:app.index("];", j)]
    k = app.index("const WALL_OPEN")
    assert '"simple"' in app[k:app.index("];", k)]
    assert 'roomCall(renderSimple, "renderSimple", "js/simple.js", "css/simple.css", a)' in app
    # …its day's Top Pick asked for as it opens, beside the feed (8 December 2026).
    assert 'if (name === "simple") { loadTopPickOnce(); renderSimple(); }' in app
    # its home is the feed: a cold load, an empty address and the brand
    assert 'if (viewMode() === "simple" && (!h || h === "recommended")) { switchView("simple"); return; }' in app
    assert 'const home = viewMode() === "simple" ? "simple" : "recommended";' in app
    g = app.index("function goHome()")
    assert 'if (viewMode() === "simple") {' in app[g:g + 400]
    # the tour walks the Advanced View only
    t = app.index("function tourMaybe()")
    assert 'if (viewMode() === "simple") return;' in app[t:t + 300]
    # the chrome steps aside
    assert (".simple-mode .sidebar, .simple-mode .sb-grip, .simple-mode .tabbar, "
            ".simple-mode .sportbar") in css
    assert ".simple-mode .shell { --side-col: 0px; }" in css
    # …decided before the first paint (js/boot.js), so a desktop does not draw the sidebar and then drop it
    boot = _read("web", "js", "boot.js")
    assert 'document.documentElement.classList.add("simple-mode");' in boot and 'localStorage.getItem("qb_mode")' in boot
    assert 'document.documentElement.classList.toggle("simple-mode", simple);' in _read("web", "js", "app.js")
    # past a phone's width the Advanced View's bar is full: its switch is the menu's (the Simplified View keeps it)
    assert "@media (min-width: 761px) {\n  body:not(.simple-mode) #mode-switch { display: none; }\n}" in css


def test_the_feed_page_weaves_every_league_and_is_shipped_like_every_room():
    js = _read("web", "js", "simple.js")
    assert "window.renderSimple = renderSimple;" in js
    assert 'paidFetch("simple_feed.json")' in js, "a member's copy through the entitled route"
    # each league's best parlay first, then each league's best pick, then the rest in rounds
    o = js[js.index("function sfOrder("):js.index("\nfunction ", js.index("function sfOrder(") + 10)]
    assert o.index("by[s].parlays[0]") < o.index("by[s].picks[0]") < o.index("for (let r = 1; r < most; r++)")
    assert "sfStarted(c)" in o, "a game under way leaves the feed between refreshes too"
    # more cards as the reader nears the end, appended (nothing above them moves)
    assert 'list.insertAdjacentHTML("beforeend"' in js and "IntersectionObserver" in js
    # a card's game report is a page of ours: the route after "#", every part of it encoded
    assert js.count('href="#${escapeAttr(href)}">Full game report</a>') == 2
    assert "return `game/${encodeURIComponent(c.sport)}/${encodeURIComponent(id)}`;" in js
    assert 'const id = `${c.date || ""}_${c.away}@${c.home}`;' in js
    sw = _read("web", "sw.js")
    assert '"/js/simple.js", "/css/simple.css"' in sw
    assert "/js/simple.js /css/simple.css" in _read("deploy", "Caddyfile")
    from engine import shrink
    assert "js/simple.js" in shrink.FILES and "css/simple.css" in shrink.FILES


def _browse(feed, checks):
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    board = importlib.import_module("test_every_page_opens_clean")._board()
    feed_body, board_body = json.dumps(feed), json.dumps(board)
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board_body))
                for pat in ("**/data/simple_feed.json*", "**/api/board/simple_feed.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=feed_body))
                page.goto(f"http://127.0.0.1:{port}/index.html?mode=simple", wait_until="load")
                page.wait_for_timeout(2000)
                checks(page)
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_in_a_browser_the_simplified_view_is_one_feed_on_a_phone():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return

    def checks(page):
        s = page.evaluate("""() => ({view: document.querySelector('.view.active').id,
          simple: document.body.classList.contains('simple-mode'),
          cards: document.querySelectorAll('#view-simple .sf-card').length,
          best: [...document.querySelectorAll('#view-simple .sf-best')].map((b) => b.textContent.trim()),
          sidebar: getComputedStyle(document.querySelector('.sidebar')).display,
          tabbar: getComputedStyle(document.querySelector('.tabbar')).display,
          pill: document.getElementById('mode-switch').textContent.trim(),
          wide: document.documentElement.scrollWidth - innerWidth})""")
        assert s["view"] == "view-simple" and s["simple"], s
        assert s["cards"] == SF_PAGE_JS, s
        # each league's best parlay, then each league's best pick, at the top
        assert s["best"][:2] == ["Best NHL parlay", "Best NBA pick"], s["best"]
        assert s["sidebar"] == "none" and s["tabbar"] == "none" and s["pill"] == "Advanced", s
        assert s["wide"] <= 0, "nothing reaches past the screen's edge"
        page.click('[data-sf-league="nhl"]')
        page.wait_for_timeout(300)
        assert page.evaluate("document.querySelectorAll('#view-simple .sf-card').length") == 5
        page.click('[data-sf-league="all"]')
        page.wait_for_timeout(300)
        # a refresh that changes the cards never redraws under a scrolled reader: it waits behind a button
        held = page.evaluate("""async () => {
          scrollTo({top: 900, behavior: 'instant'}); await new Promise((r) => setTimeout(r, 150));
          const ids = () => [...document.querySelectorAll('#view-simple .sf-card')].map((c) => c.dataset.sfId).join('|');
          const before = {y: scrollY, ids: ids()};
          await renderSimple({background: true, keep: true});
          const same = {y: scrollY, ids: ids(), pill: !document.querySelector('.sf-new').hidden};
          _sf.data = JSON.parse(JSON.stringify(_sf.data)); _sf.data.picks.reverse();
          await renderSimple({background: true, keep: true});
          const changed = {y: scrollY, ids: ids(), pill: !document.querySelector('.sf-new').hidden};
          document.querySelector('.sf-new').click(); await new Promise((r) => setTimeout(r, 300));
          return {before, same, changed, after: {y: scrollY, ids: ids(), pill: !document.querySelector('.sf-new').hidden}};
        }""")
        assert held["before"]["y"] > 240, held
        assert held["same"] == {**held["before"], "pill": False}, held
        assert held["changed"] == {**held["before"], "pill": True}, held
        assert held["after"]["y"] == 0 and not held["after"]["pill"] and held["after"]["ids"] != held["before"]["ids"], held
        page.click("#mode-switch")
        page.wait_for_timeout(800)
        a = page.evaluate("""() => ({view: document.querySelector('.view.active').id,
          simple: document.body.classList.contains('simple-mode'), stored: localStorage.getItem('qb_mode')})""")
        assert a == {"view": "view-recommended", "simple": False, "stored": "advanced"}, a
    _browse(_feed(), checks)


def test_in_a_browser_a_reader_without_a_plan_sees_the_counts_and_the_plans():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return

    def checks(page):
        s = page.evaluate("""() => ({cards: document.querySelectorAll('#view-simple .sf-card').length,
          lock: !!document.querySelector('#view-simple .member-lock a[href="#paywall"]'),
          counts: [...document.querySelectorAll('#view-simple .sf-locked li')]
            .map((li) => li.textContent.replace(/\\s+/g, ' ').trim()),
          pill: document.getElementById('mode-switch').textContent.trim()})""")
        assert s["cards"] == 0 and s["lock"], s
        assert any("NHL" in c and "4 parlays" in c for c in s["counts"]), s["counts"]
        assert any("NBA" in c and "12 picks" in c for c in s["counts"]), s["counts"]
        assert s["pill"] == "Advanced", "the way round is in the bar"
    _browse(gate.redact(_feed(), "simple_feed.json"), checks)


#: The cards js/simple.js draws at a time (SF_PAGE).
SF_PAGE_JS = 10


def test_the_feed_is_asked_for_with_the_page_and_the_board_waits_for_it():
    """Ethan, 8 December 2026: "Also the simple page takes a while to load". The Simplified View opened on its feed,
    but the page asked for the feed only once app.js had run and the view's own code had arrived, asked for the day's
    Top Pick only once the feed had landed, and fetched and drew a league's whole board out of sight beside it. Now
    boot.js asks for the feed and the view's code with the page, the Top Pick is asked for as the view opens, and the
    board waits for the feed to draw (or a reader leaving it, or a few seconds)."""
    boot = _read("web", "js", "boot.js")
    app = _read("web", "js", "app.js")
    simple = _read("web", "js", "simple.js")
    i = boot.index("THE SIMPLIFIED VIEW'S FEED, ASKED FOR WITH THE PAGE")
    block = boot[i:boot.index("return;", i)]
    assert 'var feedName = "simple_feed.json";' in block and 'QB_EARLY_BOARD = { name: feedName, ask: feed };' in block
    assert 'soon("simple");' in block and '[["js/" + name + ".js", "script"], ["css/" + name + ".css", "style"]]' in block
    assert 'l.rel = "preload";' in block
    assert 'localStorage.getItem("qb_mode")' in block and "[?&]mode=" in block
    assert 'if (name === "simple") { loadTopPickOnce(); renderSimple(); }' in app
    assert 'if (state.view === "simple" || window.QB_ROOM_FIRST) boardAfterFeed(); else load();' in app
    after = app[app.index("function boardAfterFeed() {"):]
    after = after[:after.index("\n}\n")]
    for need in ('addEventListener("qb:simple-drawn", go);', 'addEventListener("hashchange", go);',
                 "setTimeout(go, FEED_FIRST_MS);", "load();"):
        assert need in after, need
    assert "const FEED_FIRST_MS = 4000;" in app
    assert "const topAsk = opts.background ? null : sfTopPickHTML();" in simple
    assert simple.index("const topAsk") < simple.index("const got = await sfLoad(!!opts.force);")
    assert 'window.dispatchEvent(new Event("qb:simple-drawn"))' in simple


def test_in_a_browser_the_feed_comes_first():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    board = importlib.import_module("test_every_page_opens_clean")._board()
    feed_body, board_body = json.dumps(_feed()), json.dumps(board)
    spy = """(() => { window.__asks = []; const real = window.fetch.bind(window);
      window.fetch = (u, o) => { const url = String((u && u.url) || u), at = performance.now();
        const row = {url, at, done: null}; window.__asks.push(row);
        // A slow network for the feed alone, so a Top Pick asked for after it would show.
        const slow = url.includes('simple_feed.json');
        const p = real(u, o).then((r) => (slow ? new Promise((res) => setTimeout(() => res(r), 800)) : r));
        p.then(() => { row.done = performance.now(); }, () => {}); return p; };
      addEventListener('qb:simple-drawn', () => { if (window.__drawn == null) window.__drawn = performance.now(); });
    })();"""
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script(spy)
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                for pat in ("**/api/recommendations*", "**/data/recommendations*.json*", "**/api/board/recommendations*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board_body))
                for pat in ("**/data/simple_feed.json*", "**/api/board/simple_feed.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=feed_body))
                page.goto(f"http://127.0.0.1:{port}/index.html?mode=simple", wait_until="load")
                page.wait_for_function("() => window.__drawn != null", timeout=20000)
                page.wait_for_timeout(1500)
                got = page.evaluate("""() => {
                  const res = performance.getEntriesByType('resource');
                  const ent = (part) => res.filter((e) => e.name.includes(part));
                  const app = ent('/js/app.js')[0];
                  return {asks: window.__asks.map((a) => [a.url.replace(location.origin, ''), a.at, a.done]),
                          drawn: window.__drawn, appEnd: app ? app.responseEnd : null,
                          roomJs: ent('/js/simple.js').map((e) => e.startTime),
                          roomCss: ent('/css/simple.css').map((e) => e.startTime),
                          cards: document.querySelectorAll('#view-simple .sf-card').length}; }""")
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()
    asks = got["asks"]
    feed = [a for a in asks if "simple_feed.json" in a[0]]
    top = [a for a in asks if "day_top_pick.json" in a[0]]
    boards = [a for a in asks if "recommendations" in a[0]]
    assert len(feed) == 1 and feed[0][0] == "/api/board/simple_feed.json", ("the feed, once, with the page", asks)
    assert got["appEnd"] and feed[0][1] < got["appEnd"], ("asked before app.js has landed", feed, got["appEnd"])
    assert got["roomJs"] and min(got["roomJs"]) < got["appEnd"], ("the view's code with the page", got)
    assert got["roomCss"] and min(got["roomCss"]) < got["appEnd"], ("the view's styles with the page", got)
    # As the view opens (app.js switchView), beside the feed: it waited for the feed to land first.
    assert top and top[0][1] < feed[0][2], ("the Top Pick asked for before the slow feed lands", top, feed)
    assert got["drawn"] >= feed[0][2], ("drawn once the feed is in", got["drawn"], feed)
    assert boards and min(b[1] for b in boards) >= got["drawn"], ("the board waits for the feed to draw", boards, got)
    assert got["cards"] >= 1, got


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
