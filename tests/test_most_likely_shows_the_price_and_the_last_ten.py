"""A Most Likely card says what its price needs, who he plays and when, and how his last ten games went
(web/js/likelytop.js, fetched with the page's own line; 29 December 2026).

On a phone the page's first pick began 670 px down, under a legend and a count its own chips repeat, and a card that
ends the reason for its pick on "the model has no matchup step for this market". It begins at 535 now. The ring wears
a mark at the chance the price needs, ten small bars stand under it with tonight's line across them, the start is
beside the name, the league's pick of the day wears its name, and a card with no reason of its own says what we expect and what the bet needs.

CONTROL: on the code before it every test fails (no such file, the legend shown, the sentence printed); broken by
hand, the mark left at our chance, the bars newest first, an under's bars green over the line, the words kept
when our projection is on the wrong side, and the pick of the day named by the man alone each fail the test that names them.
With QB_BROWSER_TESTS=1 the last test draws the real page as a member, on a phone, an iPad and a computer."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
WEB = ROOT / "web"
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")


def _read(*p):
    f = WEB.joinpath(*p)
    return f.read_text(encoding="utf-8") if f.exists() else ""


JS = _read("js", "likelytop.js")
CSS = re.sub(r"/\*.*?\*/", "", _read("css", "styles.css"), flags=re.S)

STUBS = r"""
const window = globalThis, state = {view: "home", data: {games: [{away: "ATL", home: "CHI", kickoff: "2026-12-30T01:00:00Z", date: "2026-12-29"}]}};
const escapeHtml = (s) => String(s), escapeAttr = escapeHtml, american = (o) => (o > 0 ? "+" + o : "" + o);
const icon = () => "";
const obImplied = (o) => { o = Number(o); return !o ? null : o < 0 ? -o / (-o + 100) : 100 / (o + 100); };
const tzOpts = (o) => Object.assign({timeZone: "America/New_York"}, o);
const tzTime = (t, o) => new Intl.DateTimeFormat("en-US", tzOpts(o || {hour: "numeric", minute: "2-digit"})).format(new Date(t));
const gameStartMs = (g) => { const t = Date.parse(g.kickoff || ""); return Number.isFinite(t) ? t : null; };
Date.now = () => Date.parse("2026-12-29T20:00:00Z");
function obRingHTML(r) { return "<svg><circle/></svg>"; }
function obWhyLine(r) { return r.why || ""; }
function obCardHTML(r) { return `<span class="ob-what"><b>${r.player}</b>${obWhyLine(r)}</span><span class="ob-ringcol">${obRingHTML(r)}</span>
    <button class="ob-door" type="button">`; }
let rows = [];
function renderLikely() { return rows.map((r) => obCardHTML(r)).join("|"); }
"""


def _node(tail):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    out = subprocess.run(["node", "-"], input=STUBS + JS + "\n" + tail, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


ROW = {"player": "A", "team": "ATL", "opponent": "CHI", "game": "ATL@CHI", "market": "ast", "side": "over", "line": 2.5,
       "odds": -187, "model_prob": .62, "projection": 3.39, "recent_values": [1, 4, 5, 2, 6, 4, 3, 2, 4, 2, 9, 9]}


def test_a_cold_run_is_answered_on_the_card():
    """744 graded picks on players who had cleared the number in none or one of their last five won 62.0%, where we had said
    60.3: the card of such a pick says so under its reason, for the bets and the leagues it was measured in."""
    cold = dict(ROW, recent_values=[1, 2, 5, 2, 1, 4, 3, 2, 4, 2])
    rows = {"cold": cold, "cold with a reason": dict(cold, why="<i>His minutes are up.</i>"), "two of five": dict(cold, recent_values=[1, 4, 5, 2, 1, 4]),
            "hot, an under": dict(cold, side="under", recent_values=[4, 5, 3, 3, 1]), "cold, an under": dict(cold, side="under"),
            "a push is no win": dict(cold, line=2, recent_values=[2, 2, 5, 2, 1]), "four games": dict(cold, recent_values=[1, 2, 2, 1]),
            "a goal": dict(cold, market="goals"), "a touchdown": dict(cold, market="anytime_td"), "a long shot": dict(cold, model_prob=.41),
            "a game": dict(cold, kind="game")}
    got = _node(f"const R = {json.dumps(rows)}, out = {{}}; state.sport = 'nba'; for (const k in R) {{ rows = [R[k]]; out[k] = renderLikely(); }}"
                "state.sport = 'cfb'; rows = [R.cold]; out['a league it was not measured in'] = renderLikely();"
                "state.sport = 'nba'; out['another page'] = obCardHTML(R.cold); console.log(JSON.stringify(out))")
    if got is None:
        return
    over = '<span class="ob-plain ob-why1">Cold lately. Picks this cold have still won as often as we said.</span>'
    under = '<span class="ob-plain ob-why1">Over this number lately. Unders like that have still won as often as we said.</span>'
    assert {k for k, v in got.items() if over in v} == {"cold", "cold with a reason", "a push is no win"}, got
    assert [k for k, v in got.items() if under in v] == ["hot, an under"], got
    assert "We expect 3.4. This needs 3 or more.</span>" + over in got["cold"], "after what we expect"
    assert "<i>His minutes are up.</i>" + over in got["cold with a reason"], "and after a reason of the pick's own"


def test_the_ring_is_marked_at_the_chance_the_price_needs():
    got = _node(f"rows = [{json.dumps(ROW)}, {json.dumps(dict(ROW, odds=None))}]; console.log(JSON.stringify(renderLikely()))")
    if got is None:
        return
    priced, bare = got.split("|")
    turn = float(re.search(r'class="lkt-need"[^>]*rotate\(([\d.]+) ', priced).group(1))
    assert abs(turn - 360 * 187 / 287) < .1, "the mark stands at the price's own chance"
    assert ">needs 65%<" in priced
    assert "lkt-need" not in bare and "needs" not in bare.split("lkt-ten")[0].split("ob-ringcol")[1], "no price, no mark"


def test_the_bars_are_the_last_ten_games_oldest_first_green_where_the_pick_would_have_won():
    got = _node(f"""const r = {json.dumps(ROW)}, T = window.QBLikelyTop.tenHTML;
      console.log(JSON.stringify([T(r), T({{...r, side: "under"}}), T({{...r, recent_values: [1, 2, 3, 4]}}), T({{...r, line: null}}), T({{...r, kind: "game"}}), T({{...r, line: 4}}), T({{...r, line: 4, side: "under"}})]))""")
    if got is None:
        return
    over, under, few, no_line, game, whole, whole_under = got
    hit = lambda svg: [("lkt-hit" in b) for b in re.findall(r"<rect[^>]*>", svg)]  # noqa: E731
    newest_first = ROW["recent_values"][:10]
    assert hit(over) == [v > 2.5 for v in reversed(newest_first)]
    assert hit(under) == [v < 2.5 for v in reversed(newest_first)]
    assert "Over 2.5 in 6 of the last 10 games" in over and "Under 2.5 in 4 of the last 10 games" in under
    assert "in 2 of the last" in whole and "in 5 of the last" in whole_under, "the three that landed on the number won neither"
    assert few == no_line == game == ""


def test_a_card_with_no_reason_says_what_we_expect_and_what_the_bet_needs():
    got = _node(f"""const r = {json.dumps(ROW)}, E = window.QBLikelyTop.expectText;
      console.log(JSON.stringify([E(r), E({{...r, side: "under", projection: 1.2}}), E({{...r, side: "under", line: 0.5, projection: 0.3}}),
        E({{...r, line: 3, projection: 4}}), E({{...r, projection: 2.1}}), E({{...r, lane: "td"}}), E({{...r, projection: null}}),
        E({{...r, projection: 2.7}}), E({{...r, side: "under", line: 4.5, projection: 4.3}}), E({{...r, projection: 2.51}})]))""")
    if got is None:
        return
    assert got == ["We expect 3.4. This needs 3 or more.", "We expect 1.2. This needs 2 or fewer.", "We expect 0.3. This needs none.",
                   "We expect 4.0. This needs 4 or more.", "", "", "",
                   "We expect 2.7, and the line is 2.5.", "We expect 4.3, and the line is 4.5.", ""]
    kept = _node(f"rows = [{json.dumps(dict(ROW, why='His own reason'))}]; console.log(JSON.stringify(renderLikely()))")
    assert "His own reason" in kept and "We expect" not in kept, "a card's own reason stands"


def test_who_he_plays_and_when_is_beside_the_name_and_only_on_this_page():
    got = _node(f"""const r = {json.dumps(ROW)}; rows = [r];
      const W = window.QBLikelyTop.whenText;
      console.log(JSON.stringify([renderLikely(), obCardHTML(r) + window.obCardHTML(r) + window.obRingHTML(r) + window.obWhyLine(r), W({{...r, kickoff: "2026-12-31T01:00:00Z"}}), W({{...r, team: "CHI", opponent: "ATL"}})]))""")
    if got is None:
        return
    page, elsewhere, later, home = got
    assert '<b>A <small class="lkt-when">at CHI 8:00 PM</small></b>' in page.replace("\u202f", " ")
    assert "lkt-" not in elsewhere and "We expect" not in elsewhere, "a card drawn on another page is as it was"
    assert later.replace("\u202f", " ") == "at CHI Wed 8:00 PM" and home.startswith("vs ATL")


def test_the_leagues_pick_of_the_day_wears_its_name_on_its_card():
    got = _node(f"""const r = {json.dumps(ROW)}; rows = [r, {{...r, line: 3.5}}, {{...r, side: "under"}}, {{...r, player: "B"}}];
      const say = (d) => {{ state.data.pick_of_the_day = d; return renderLikely().split("|").map((h) => h.includes("Pick of the Day")); }};
      const pick = {{...r, side: "OVER"}};
      console.log(JSON.stringify([say({{pick, verdict: {{call: "bet"}}}}), say({{pick, verdict: {{call: "no bet"}}}}), say({{pick: {{...pick, below_bar: "x"}}}}), say(null)]))""")
    if got is None:
        return
    assert got == [[True, False, False, False]] + [[False] * 4] * 3, got


def test_the_pages_inner_words_never_stand_as_a_reason():
    i = APP.index("function obWhyLine(r)")
    fn = APP[i:APP.index("\n}", i) + 2]
    notes = ["the model has no matchup step for this market", "the matchup scan has no read on this market",
             "no matchup read for this sport yet", "no matchup read for the player", "the matchup does not move our number (x)"]
    if not shutil.which("node"):
        return
    out = subprocess.run(["node", "-"], input="const escapeHtml = String;\n" + fn + "\nconsole.log(JSON.stringify("
                         + json.dumps(notes + ["matchup read: Good spot"]) + ".map((t) => obWhyLine({check_notes: {matchup: t}}))))",
                         capture_output=True, text=True, timeout=60)
    got = json.loads(out.stdout)
    assert got[:-1] == [""] * len(notes) and "Good spot" in got[-1], got


def test_it_comes_after_the_first_paint_and_the_phone_starts_with_the_picks():
    line = _read("js", "prodline.js")
    assert 'if (view === "likely" && typeof loadRoom === "function") loadRoom("js/likelytop.js", "css/likelytop.css");' in line
    assert "likelytop" not in APP and "likelytop" not in _read("index.html")
    assert '"/js/likelytop.js", "/css/likelytop.css"' in _read("sw.js")
    assert '"js/likelytop.js", "css/likelytop.css"' in (ROOT / "engine" / "shrink.py").read_text(encoding="utf-8")
    assert ".ob-showing, .ob-on > .board-legend:not(.prodline) { display: none; }" in CSS


MEASURE = r"""() => {
  const v = document.querySelector('.view.active'), c = [...v.querySelectorAll('.ob-card')], a = c[0].getBoundingClientRect();
  const box = (s) => c[0].querySelector(s).getBoundingClientRect();
  return {first: a.top + scrollY, tall: a.height, marks: v.querySelectorAll('.lkt-need').length, cards: c.length,
    tens: v.querySelectorAll('.lkt-ten').length, inside: box('.lkt-under').bottom <= a.bottom && box('.lkt-under').right <= a.right,
    when: box('.lkt-when').height > 0, wide: document.documentElement.scrollWidth - innerWidth, cls: window.__cls};
}"""


LAND = r"""() => {
  const e = document.querySelector('#likely-scripts').getBoundingClientRect(), t = document.querySelector('.view.active .picks-switch').getBoundingClientRect();
  return {part: e.top, tabs: t.bottom, y: scrollY, end: document.documentElement.scrollHeight - innerHeight};
}"""


def test_by_kind_of_game_stands_at_the_top_only_when_the_page_has_that_part():
    """The games' own part comes after every card, 10,000 px down a phone with 34 of them: nobody scrolls to what they do
    not know is there. The chip is written with the page itself (no late shift), and never leads nowhere."""
    assert 'if (document.getElementById("likely-scripts")) note.querySelector(".ob-pill.gold").insertAdjacentHTML("afterend",' in APP
    assert 'data-jump="likely-scripts">${icon("gauge", 16)} By kind of game</button>' in APP
    assert "[note, host].forEach((box) => box.querySelectorAll(\"[data-jump]\")" in APP, "the chip stands in the page's heading, not among the cards"
    assert "#likely-scripts { scroll-margin-top: calc(var(--topbar-h) + 92px); }" in _read("css", "likelytop.css")


def test_in_a_browser_the_first_pick_is_in_the_first_screen_with_its_price_marked():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    import _sweep_boards as SB
    import rendercheck as RC
    member = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"})
    from engine import lightboard as LB
    from engine import scriptodds as K
    board = SB.nba()
    for g in board["games"]:
        g.update(home_ml=g.get("home_ml") or -160, away_ml=g.get("away_ml") or 140, spread=g.get("spread") or -4.5, total=g.get("total") or 228.5)
    board["most_likely"] = [dict(r) for r in board["likely_board"]["rows"]]
    assert K.stamp(board, "nba") > 3, "a board with kinds of game on it"
    boards = {"nba.json": json.dumps(board), f"nba{LB.SUFFIX}.json": json.dumps(LB.light(board))}
    srv, port = RC._serve()
    base = f"http://127.0.0.1:{port}"

    def api(route):
        path = route.request.url[len(base):].split("?")[0]
        if path.startswith("/api/billing/status"):
            body = json.dumps(RC.SWEEP_MEMBER)
        elif path.startswith("/api/account/me"):
            body = member
        else:
            m = re.fullmatch(r"/api/(\w+)/recommendations", path)
            body = boards.get(path.rsplit("/", 1)[-1]) or (boards.get(f"{m.group(1)}.json") if m else None) or "{}"
        route.fulfill(status=200, content_type="application/json", body=body)

    def data(route):
        body = boards.get(route.request.url.split("?")[0].rsplit("/", 1)[-1])
        route.fulfill(status=200, content_type="application/json", body=body) if body else route.continue_()

    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for w, h in ((390, 844), (820, 1180), (1440, 900)):
                ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=w < 900, has_touch=w < 900, service_workers="block")
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script(RC.SWEEP_INIT)
                page.route(base + "/api/**", api)
                page.route(base + "/data/**", data)
                page.goto(f"{base}/?sport=nba#likely")
                page.wait_for_selector(".view.active .ob-card .lkt-need", state="attached", timeout=15000)
                page.wait_for_timeout(900)
                m = page.evaluate(MEASURE)
                assert not errs, errs
                assert m["marks"] == m["cards"] > 3 and m["tens"] and m["inside"] and m["when"], (w, m)
                assert m["wide"] <= 0, (w, m)
                if w == 390:
                    assert m["first"] < 844 * .66, m
                if w == 820:
                    assert m["tall"] < 270, m
                # "By kind of game" goes to the games' own part and stops with its heading clear of what holds above it.
                chip = page.locator(".ob-pills [data-jump='likely-scripts']")
                assert chip.count() == 1 and page.locator("#likely-scripts .gs-game").count(), (w, "no way down to it")
                chip.scroll_into_view_if_needed()
                (chip.tap if w < 900 else chip.click)()
                was, at = None, page.evaluate(LAND)
                for _ in range(60):
                    page.wait_for_timeout(250)
                    was, at = at, page.evaluate(LAND)
                    if at["y"] == was["y"] > 200:
                        break
                assert at["part"] >= at["tabs"] and (at["part"] < h / 2 or at["y"] >= at["end"] - 2), (w, at)
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, AttributeError, IndexError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:300])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
