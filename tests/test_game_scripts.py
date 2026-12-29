"""What each kind of game does to a game's picks, on the pages outside its report: the Most Likely page, the game's own
page and a pick's own page.

The owner, 24 September 2026: "there could be 10 different most likely bets for one game but I feel like they can all fall
into a different game script … if you're making a parlay with those picks, there could be one pick that hurts another …
clarify like what falls under what game script … figure out how we can organize that for the user." 4 October: "this could
be more of a back and forth game and not a Bengals ahead game."

Until 29 December 2026 the pages answered with a rule of thumb: a trailing team throws, so a catch over "needs" his side
behind, and two picks that lean opposite ways "clash". Ten seasons say otherwise (tests/test_how_a_pick_holds_up_in_each_
kind_of_game.py holds the numbers). So the pages read what was measured: `engine/scriptodds.stamp` puts each pick's chance
in each kind of game on the board, for members only, and the pages draw it.

Run directly: `python3 tests/test_game_scripts.py`
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)
from engine import scriptodds as K  # noqa: E402

APP = app_js()
REPORT = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def _row(player, team, pos, market, label, side, line, p, odds=-180, home="DET", away="NYG", **kw):
    return dict({"player": player, "team": team, "opponent": away if team == home else home, "home": home, "away": away,
                 "position": pos, "market": market, "market_label": label, "side": side, "line": line, "odds": odds,
                 "book": "FanDuel", "model_prob": p, "fair_prob": p - .02, "kind": "td" if market == "anytime_td" else "prop",
                 "game_date": "2099-01-04", "kickoff": "2099-01-04T20:15:00-05:00", "projection": (line or 0) + 2}, **kw)


def _nfl():
    """The Giants at the Lions, as our own Most Likely list had it on 28 December 2026, and a second game with one pick."""
    rows = [_row("Jahmyr Gibbs", "DET", "RB", "rush_yds", "Rushing yards", "OVER", 89.5, .62),
            _row("Malik Nabers", "NYG", "WR", "receptions", "Receptions", "OVER", 4.5, .70, -245),
            _row("Jared Goff", "DET", "QB", "pass_yds", "Pass yards", "OVER", 229.5, .68, -205),
            _row("Tyrone Tracy Jr.", "NYG", "RB", "rush_yds", "Rushing yards", "UNDER", 48.5, .58, -130),
            _row("Josh Jacobs", "GB", "RB", "rush_yds", "Rushing yards", "OVER", 58.5, .64, home="GB", away="ATL")]
    when = {"date": "2099-01-04", "game_date": "2099-01-04", "kickoff": "2099-01-04T20:15:00-05:00"}
    return {"sport": "nfl", "week": 18, "season": 2098, "generated_at": "2099-01-04T10:00:00-05:00", "as_of": "2099-01-04",
            "games": [dict(when, home="DET", away="NYG", spread=-7.0, favorite="DET", total=50.5, home_ml=-340, away_ml=270),
                      dict(when, home="GB", away="ATL", spread=-2.5, favorite="GB", total=43.5)],
            "most_likely": rows, "recommendations": [], "game_bets": [], "long_shots": []}


def _league(sport):
    """One game of a league and two of its picks, one a side."""
    market = {"nfl": "rec_yds", "cfb": "rec_yds", "nba": "reb", "cbb": "pts", "nhl": "sog", "wnba": "reb", "mlb": "hits"}[sport]
    pos = "WR" if sport in ("nfl", "cfb") else "C"
    g = {"home": "HOM", "away": "AWY", "spread": -4.5, "total": {"nba": 228.5, "wnba": 166.5, "cbb": 148.5, "nhl": 6.0}.get(sport, 47.5),
         "home_ml": -170, "away_ml": 145, "kickoff": "2099-01-04T20:15:00-05:00"}
    return {"sport": sport, "games": [g],
            "most_likely": [_row("One Man", "HOM", pos, market, market, "OVER", 3.5, .64, home="HOM", away="AWY"),
                            _row("Two Man", "AWY", pos, market, market, "UNDER", 3.5, .61, home="HOM", away="AWY")]}


# --- the board ---------------------------------------------------------------------------------------

def test_every_league_with_a_table_says_what_each_kind_of_game_does_to_its_picks():
    for sport in ("nfl", "cfb", "nba", "cbb", "nhl", "mlb"):
        b = _league(sport)
        assert K.stamp(b, sport) == 2, sport
        g, n = b["games"][0]["kinds"], len(b["games"][0]["kinds"]["words"])
        assert n == len(g["sub"]) == len(g["often"]) == sum(k for _t, k in g["groups"]) and n in (6, 8), (sport, g)
        assert g["lines"][0].startswith("How this game could go: HOM by ") and K.CLOSE[sport] in g["lines"][0], g["lines"]
        assert g["close"] == K.CLOSE[sport] and b["kinds_note"] == K.note(sport)
        for r in b["most_likely"]:
            k = r["kinds"]
            assert len(k["p"]) == len(k["t"]) == n and all(isinstance(x, int) and 0 < x < 100 for x in k["p"]), (sport, k)
            p, m = 100 * r["model_prob"], n - 2
            # The kinds of result cover every game, so weighed by how often each happens they come back to the pick's own
            # chance (whole percents and three-decimal shares: a point at the most).
            assert abs(sum(w * x for w, x in zip(g["often"][:m], k["p"][:m])) / sum(g["often"][:m]) - p) < 1.0, (sport, k)
            assert min(k["p"]) < p < max(k["p"]), (sport, k)
            for x, t in zip(k["p"], k["t"]):
                assert (t > 0) == (t != 0 and x > p) and abs(t) <= 2, (sport, x, t)


def test_a_league_with_no_table_a_game_under_way_and_the_switch_say_nothing():
    for sport in ("wnba", "ufc"):
        b = _league("mlb" if sport == "ufc" else sport)
        assert K.stamp(b, sport) == 0 and "kinds" not in json.dumps(b), sport
    b = _nfl()
    b["games"][0]["kickoff"] = "2020-01-04T20:15:00-05:00"          # it has begun: its picks are for its report to grade
    assert K.stamp(b, "nfl") == 1 and "kinds" not in b["games"][0] and "kinds" in b["games"][1]
    assert [bool(r.get("kinds")) for r in b["most_likely"]] == [False] * 4 + [True]
    os.environ[K.SWITCH] = "off"
    try:
        b = _nfl()
        assert K.stamp(b, "nfl") == 0 and "kinds" not in json.dumps(b)
    finally:
        os.environ.pop(K.SWITCH, None)
    assert K.stamp(None, "nfl") == 0 and K.stamp({"games": [None, {}]}, "nfl") == 0


def test_a_games_picks_say_what_they_share():
    b = _nfl()
    K.stamp(b, "nfl")
    one, two = b["games"][0]["kinds"], b["games"][1]["kinds"]
    said = " ".join(one["lines"])
    assert one["hint"] == "the danger: a low-scoring game" and "The danger: a low-scoring game. 3 of the 4 player picks land less often then" in said, one
    assert "Holds up best: Malik Nabers over 4.5 receptions, never under " in said, said
    assert "Swings the most: Jared Goff over 229.5 pass yards, 82% in a high-scoring game, 52% in a low-scoring game" in said, said
    # The sentence and the cells are one set of numbers: "never under 65%" is the lowest cell a reader can find for him,
    # leaving out the kinds that hardly ever happen.
    nabers = next(r for r in b["most_likely"] if r["player"] == "Malik Nabers")["kinds"]["p"]
    low = min(x for x, often in zip(nabers, one["often"]) if often >= K.RARE)
    assert f"never under {low}% in any kind of game" in said, (low, said)
    assert two["hint"] == "" and len(two["lines"]) == 1, "one pick shares nothing with anyone: how the game could go, no more"


def test_the_one_board_and_the_edge_board_carry_them_too():
    b = _nfl()
    extra = _row("Sam LaPorta", "DET", "TE", "receptions", "Receptions", "OVER", 3.5, .60)
    edge = dict(_row("Jameson Williams", "DET", "WR", "rec_yds", "Receiving yards", "OVER", 49.5, .50), hit_prob=.61, recommended=True)
    passed = dict(edge, player="Passed Over", recommended=False)
    b["likely_board"] = {"rows": [extra, copy.deepcopy(b["most_likely"][0])]}
    b["recommendations"] = [edge, passed]
    assert K.stamp(b, "nfl") == 7
    assert extra["kinds"] and edge["kinds"] and "kinds" not in passed
    assert "kinds" not in b["likely_board"]["rows"][1], "the list's own row holds them: a pick's page reads that one first"
    assert abs(sum(edge["kinds"]["p"][:6]) / 6 - 61) < 12, "an Edge pick's own chance is hit_prob"


def test_the_numbers_are_a_members():
    """The public copy of the board is what a visitor's browser gets (gate.publish): no pick, no grid."""
    from engine import gate
    public = Path(tempfile.mkdtemp()) / "web" / "data" / "recommendations.json"
    public.parent.mkdir(parents=True)
    b = _nfl()
    b["recommendations"] = [dict(_row("Jameson Williams", "DET", "WR", "rec_yds", "Receiving yards", "OVER", 49.5, .61), recommended=True)]
    keep, gate.enabled = gate.enabled, lambda: True
    try:
        open_, full = [Path(p).read_text(encoding="utf-8") for p in gate.publish(b, public)]
    finally:
        gate.enabled = keep
    assert '"kinds"' in full and "How this game could go" in full, "stamped by the one place that publishes every board"
    for word in ('"kinds"', "How this game could go", "Holds up best", "Malik Nabers"):
        assert word not in open_, word


# --- the pages ---------------------------------------------------------------------------------------

def _fn(name, src=None):
    src = src or APP
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 2]


def _node(body, given=None):
    node = shutil.which("node")
    if not node:
        return None
    js = ("const window = { QBReport: null }; const document = { addEventListener() {} };\n"
          "const escapeHtml = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); const escapeAttr = (s) => escapeHtml(s).replace(/\"/g, '&quot;');\n"
          "const teamName = (t) => ({ DET: 'Lions', NYG: 'Giants', GB: 'Packers', ATL: 'Falcons' }[t] || t); const teamMarkIn = () => '';\n"
          "const plural = (n, one) => `${n} ${n === 1 ? one : one + 's'}`; const placeAddr = () => 'here'; let _foldMemo = {};\n"
          "const likelyOpen = (r) => ` data-open=\"likely:${r.player}\"`; let QBIn = null;\n"
          f"const state = {{ sport: 'nfl', data: {json.dumps(given or {})} }};\n" + body)
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def _stamped():
    b = _nfl()
    K.stamp(b, "nfl")
    return b


def test_a_picks_page_says_where_it_does_best_worst_and_in_a_close_game():
    b = _stamped()
    got = _node(_fn("scriptGameOf") + "\n" + _fn("scriptWhyItem") + "\nconst L = state.data.most_likely;\n"
                "const flat = { ...L[1], kinds: { p: Array(8).fill(70), t: Array(8).fill(0) } };\n"
                "const dip = { ...L[1], kinds: { p: [70, 70, 70, 70, 70, 66, 70, 70], t: Array(8).fill(0) } };\n"   # only the rare one is under
                "console.log(JSON.stringify([scriptWhyItem(L[1], .7), scriptWhyItem(L[3], .58), scriptWhyItem(flat, .7), scriptWhyItem(dip, .7), scriptWhyItem({ ...L[1], kinds: null }, .7),"
                " scriptWhyItem(L[1], NaN), scriptWhyItem({ ...L[1], kinds: { p: [1, 2], t: [0, 0] } }, .7)]));", b)
    if got is None:
        return
    (name, nabers), tracy, flat, dip, *none = got
    p, often = b["most_likely"][1]["kinds"]["p"], b["games"][0]["kinds"]["often"]
    seen = [x for x, w in zip(p, often) if w >= K.RARE]
    assert name == "Each kind of game"
    assert f"Best in a high-scoring game: {max(seen)}%. Worst in a low-scoring game: {min(seen)}%." in nabers, nabers
    close = round((often[2] * p[2] + often[3] * p[3]) / (often[2] + often[3]))
    assert f"A one-score game, about {round(100 * (often[2] + often[3]))}% likely, leaves it at {close}%." in nabers, nabers
    assert nabers.count("<i ") == 8 and 'style="--own:70"' in nabers and nabers.count("%</b>") == 8, "a bar a kind, his own chance the mark on it"
    for said in ("DET by 15+", "DET by 8–14", "DET by 1–7", "NYG by 1–7", "NYG by 8–14", "NYG by 15+", "Low-scoring", "High-scoring"):
        assert f"<span>{said}</span>" in nabers, said
    assert "The mark on each bar is our own chance, 70%." in nabers and "Measured on ten NFL seasons" in nabers
    # The Giants winning by 15 or more is about 1 game in 17: the bar is drawn, faint, and never called his best or worst.
    rare = [i for i, w in enumerate(often) if w < K.RARE]
    assert rare == [4, 5] and nabers.count(" rare") == 2, often
    worst = b["most_likely"][3]["kinds"]["p"]
    assert min(worst) == worst[5] < worst[3], worst
    # ... so his words say which games they mean: his lowest bar is under the number they call his worst.
    assert tracy[1].startswith("Of the games likely here: best ") and f"Worst of them with NYG winning by 1 to 7: {worst[3]}%." in tracy[1], tracy[1][:160]
    assert flat[1].startswith("Much the same in every kind of game: never under 70%."), flat[1][:90]
    assert dip[1].startswith("Much the same in every kind of game likely here: never under 70%."), dip[1][:90]
    assert none == [None, None, None], "nothing measured, nothing said"


def test_hockey_and_baseball_count_their_goals_and_runs_on_a_picks_page():
    for sport, few, many, close in (("nhl", "0–4 goals", "8+ goals", "A game decided by 1 or 2, about "), ("mlb", "0–5 runs", "12+ runs", "A one-run game, about ")):
        b = _league(sport)
        assert K.stamp(b, sport) == 2
        line = b["games"][0]["kinds"]["lines"][0]
        assert f"{few[2:]} or fewer " in line and f"{many.split('+')[0]} or more " in line, line
        got = _node(_fn("scriptGameOf") + "\n" + _fn("scriptWhyItem") + "\nconsole.log(JSON.stringify(scriptWhyItem(state.data.most_likely[0], .64)));", b)
        if got is None:
            return
        assert f"<span>{few}</span>" in got[1] and f"<span>{many}</span>" in got[1] and close in got[1] and "-scoring" not in got[1], got[1]


def test_a_game_folds_to_its_picks_and_its_danger_and_opens_as_it_was_left():
    b = _stamped()
    fold = APP[APP.index("const _gameKinds = new Map();"):APP.index("/* TOUCHDOWN SCENARIOS (engine/tdscenarios)")]
    got = _node(_fn("scriptGameOf") + "\n" + fold + "\nconst L = state.data.most_likely, g = state.data.games[0];\n"
                "const shut = likelyScriptsHTML(L), one = likelyScriptsHTML(L.slice(4)), none = likelyScriptsHTML(L.map((r) => ({ ...r, kinds: null })));\n"
                "_foldMemo = { here: { '#lk-NYG-DET|1': true } }; const waits = likelyScriptsHTML(L);\n"
                "window.QBReport = { kindsHTML: (sport, g, rows, o) => `<b class=gr-kinds>${sport} ${g.home} ${rows.length} ${o.note.slice(0, 9)}${o.open(rows[0])}</b>` };\n"
                "const open = likelyScriptsHTML(L), page = gameKindsFold(g, L.slice(0, 4), 'gk');\n"
                "console.log(JSON.stringify([shut, one, none, waits, open, page]));", b)
    if got is None:
        return
    shut, one, none, waits, open_, page = got
    assert shut.count("<details") == 1 and 'id="lk-NYG-DET"' in shut and "Falcons" not in shut, "a game with one pick has nothing to sort"
    assert "Giants" in shut and "4 picks · the danger: a low-scoring game" in shut and "row-fold-chev" in shut, shut
    assert "Loading…" in shut and " open>" not in shut and one == none == "", (one, none)
    assert " open>" not in waits, "the grid's own code is not in yet: shut, to be filled when it is opened"
    assert ' open><summary>' in open_ and "nfl DET 4 How often" in open_ and "Loading…" not in open_, open_
    assert 'data-open="likely:Jahmyr Gibbs"' in open_, "a name in the grid opens its pick"
    assert 'id="gk-NYG-DET"' in page and "Giants" not in page and '<span class="gs-game-k">4 picks</span>' in page, page


def test_the_grid_sorts_the_picks_by_the_game_they_are_best_in():
    b = _stamped()
    got = _node("window.QBReport = null; globalThis.window = window; const teamMark = () => '', icon = () => '', playerAvatar = () => '', chanceRing = () => '';\n"
                "const slugify = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-');\n" + REPORT +
                "\nconst L = state.data.most_likely.slice(0, 4).reverse(), g = state.data.games[0], o = { open: likelyOpen, note: state.data.kinds_note }, R = window.QBReport;\n"
                # A finished game's report was on the screen a moment ago, and these two clubs meet again.
                "R.html({ away: 'NYG', home: 'DET', sections: [] }, { sport: 'nfl', results: { sport: 'nfl', home: 'DET', away: 'NYG', final: { home: 17, away: 10 }, grade: () => null, ticket: () => null } });\n"
                "const calm = { ...L[0], player: 'Mr Steady', kinds: { p: Array(8).fill(58), t: Array(8).fill(0) } };\n"
                "console.log(JSON.stringify([R.kindsHTML('nfl', g, L.concat(calm), o), R.kindsHTML('nfl', g, [{ ...L[0], kinds: null }], o), R.kindsHTML('nfl', {}, L, o)]));", b)
    if got is None:
        return
    html, none, bare = got
    assert none == bare == ""
    grid = html[html.index('class="gr-heat"'):]
    rout, high = grid.index("Best with DET winning by 15 or more"), grid.index("Best in a high-scoring game")
    assert rout < grid.index("Jahmyr Gibbs") < grid.index("Tyrone Tracy") < high < grid.index("Malik Nabers") < grid.index("Jared Goff") \
        < grid.index("Much the same in every kind of game") < grid.index("Mr Steady"), \
        "two and two: the favorite's rout first, as the columns run, and the likeliest pick first in each"
    assert "How this game could go:" in html and "The danger:" in html and "How this game" not in grid, "what they share, then the grid"
    for r in b["most_likely"][:4]:
        assert f'data-open="likely:{r["player"]}"' in html, r["player"]
        for p in r["kinds"]["p"]:
            assert f"{p}%" in html, (r["player"], p)
    assert "Measured on ten NFL seasons" in html and "What it turned out to be" not in html, "a finished game's outline is its report's"


def test_every_page_asks_for_it():
    page = _fn("renderGamePage")
    assert 'inKinds.length > 1 ? gameKindsFold(g, inKinds, "gk") : ""' in page
    assert "gameLikely.filter((r) => r.kinds && !likelyDropped(r))" in page, "the picks the page shows"
    assert 'gpScripts ? ["gp-sec-scripts", "How they hold up"] : null' in page and '<div id="gp-sec-scripts">' in page
    assert _fn("renderLikely").count("+ likelyScriptsHTML(rows)") == 2, "with the one board and without"
    assert "scriptWhyItem(lk && lk.player ? { ...r, ...lk, kinds: lk.kinds } : r, p)" in _fn("whyLikelyHTML")
    assert "scriptWhyItem(" not in _fn("whyGameHTML"), "a moneyline is a bet on the kind of game itself"
    i = APP.index("const d = e.target, it = d && d.open && _gameKinds.get(d.id)")
    fill = APP[i:APP.index("}, true);", i)]
    assert "loadReport().then((R) => {" in fill and "This part did not load. Refresh the page and open it again." in fill, fill
    for sel in (".gs-game > summary {", ".gs-game .row-fold-chev {", ".gs-in {"):
        assert sel in CSS, sel


def test_the_rules_of_thumb_are_gone():
    """They were partly backwards: a favorite's back beats his usual rushing yards in 61% of games won by 15 or more, but a
    routed side's receivers beat theirs in 31%, not more often than usual."""
    for gone in ("GS_CATCH", "scriptNeed", "scriptClash", "gameScriptsHTML", "caseScriptFact", "Pull against each other",
                 "None of these need opposite games", "a trailing team throws more"):
        assert gone not in APP, gone
    assert "function slipScriptNote" not in APP and ".slip-clash" not in CSS, "the slip's own note left on 31 October"


def test_in_a_browser_the_three_pages_draw_it_on_a_phone():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    from test_the_pages_show_a_parlays_safer_version import LOOK
    look = LOOK.replace("'.gr-safer, .bp-safer'", "'.gs-game > summary, .gr-kinds, .wl-item:has(.pk-kinds)'")
    assert look != LOOK
    body = json.dumps(_stamped())
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"

    def route(q):
        u = q.request.url
        if not u.startswith(base):
            return q.abort()
        if "/api/billing/status" in u:
            return q.fulfill(status=200, content_type="application/json", body='{"paywall": false, "account_wall": false, "entitled": true}')
        if "recommendations" in u:
            return q.fulfill(status=200, content_type="application/json", body=body)
        if "/api/" in u or "/data/" in u:
            return q.fulfill(status=404, content_type="application/json", body="{}")
        return q.continue_()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                # The narrowest phone in the dark and the owner's own phone opened upright in the light.
                for w, h, theme in ((320, 700, "dark"), (669, 825, "light")):
                    page = browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True,
                                               service_workers="block").new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.route("**/*", route)
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');"
                                         f" localStorage.setItem('qb.tour', 'done'); localStorage.setItem('ge-theme', '{theme}'); }} catch (e) {{}}")
                    page.goto(f"{base}index.html?sport=nfl#likely", wait_until="load")
                    page.wait_for_selector("#likely-scripts #lk-NYG-DET", timeout=20000)
                    page.evaluate("document.fonts.ready.then(() => null)")
                    assert page.locator("#likely-scripts .gr-kinds").count() == 0, "shut, and its code not asked for"
                    tall = page.locator("#lk-NYG-DET > summary").evaluate("(e) => e.getBoundingClientRect().height")
                    assert tall >= 44, f"a thumb's height: {tall}"
                    page.locator("#lk-NYG-DET > summary").tap()
                    page.wait_for_selector("#lk-NYG-DET .gr-kinds .gr-heat-open", timeout=15000)
                    got = page.locator("#likely-scripts").evaluate(look)
                    assert got["words"] > 40 and not (got["cut"] or got["over"] or got["faint"]), (w, "Most Likely", got)
                    # A new board while it is open: still open, still full, nothing to wait for.
                    held = page.evaluate("(() => { document.querySelector('#lk-NYG-DET').dataset.old = 1; renderLikely();"
                                         " const d = document.querySelector('#lk-NYG-DET'); return [!!d.dataset.old, d.open, !!d.querySelector('.gr-kinds')]; })()")
                    assert held == [False, True, True], held
                    page.locator("#lk-NYG-DET .gr-heat-open", has_text="Malik Nabers").tap()
                    page.wait_for_selector(".pk-kinds", timeout=15000)
                    assert "malik-nabers" in page.evaluate("location.hash"), page.evaluate("location.hash")
                    item = page.locator(".wl-item:has(.pk-kinds)").first
                    got = item.evaluate("(e) => (" + look.replace("root.querySelectorAll('.gs-game > summary, .gr-kinds, .wl-item:has(.pk-kinds)')", "[root]") + ")(e)")
                    assert got["words"] >= 19 and not (got["cut"] or got["over"] or got["faint"]), (w, "a pick's page", got)
                    bars = page.locator(".pk-kinds-r > i").evaluate_all("(l) => l.map((e) => Math.round(10 * parseFloat(getComputedStyle(e, '::before').width)))")
                    p = _stamped()["most_likely"][1]["kinds"]["p"]
                    assert len(bars) == 8 and bars.index(max(bars)) == p.index(max(p)) and bars.index(min(bars)) == p.index(min(p)), (bars, p)
                    page.goto(f"{base}index.html?sport=nfl#game/nyg-det-0104", wait_until="load")
                    page.wait_for_selector("#gp-sec-scripts #gk-NYG-DET > summary", timeout=20000)
                    page.locator("#gk-NYG-DET > summary").tap()
                    page.wait_for_selector("#gk-NYG-DET .gr-kinds", timeout=15000)
                    got = page.locator("#gp-sec-scripts").evaluate(look)
                    assert got["words"] > 40 and not (got["cut"] or got["over"] or got["faint"]), (w, "the game's page", got)
                    assert not errors, errors
                    page.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
