"""Report Picks is drawn, not only said (29 December 2026).

The owner, 28 December: "The site can use better graphics and animations ... now you're more advanced, so we can add
better shit on the site as well." The tickets inside each game already wore their players' faces; the likeliest
tickets, the SGPX tickets and the games' own lines above them were joined-up words, "Last night" was a sentence of
seven numbers, and "How our reports did" was tiles of bare numbers, bullets and a table. What these hold:

  * a ticket on the day's lists is a card: the two clubs, the price to take it at, our chance in a ring, and each leg
    on its own line beside its man's face;
  * a picture never says a number that is not printed beside it, and is kept from a screen reader: a ring is filled to
    the share inside it, a bar to the count over it;
  * a kind of read is drawn against an ordinary game where the kind has one (a candidate or a good spot against how
    often a player beats his average, a fade against how often he falls short of it), and how sure we were as a line:
    the chance we gave it lit, how often it won the dot;
  * the day's line and the button say the same number of SGPX tickets: the two-leg kinds came later (step AIP) and the
    line never learned of them ("2 SGPX tickets" over "All 5 SGPX tickets");
  * a phone swipes through the cards, the next one's edge in sight, so a day's list is one ticket tall (328 px before
    for three tickets of joined words, 227 now with their faces); a computer, which cannot swipe, shows them all.

    python3 tests/test_report_picks_are_drawn_not_only_said.py
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

LIKELIEST = __import__("test_report_picks_leads_with_the_likeliest_tickets")   # its board, its harness and node runner
WEB = ROOT / "web"
PAGE = LIKELIEST.PAGE
VISUALS = (WEB / "js" / "visuals.js").read_text(encoding="utf-8")
MOTION = (WEB / "js" / "motion.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


_AT = VISUALS.index("const chanceRing = ")
#: The real ring, and two pictures that say what they were asked for.
DRAWN = LIKELIEST.HARNESS + VISUALS[_AT:VISUALS.index("</svg>`;", _AT) + 8] + """
  const betMark = (l, n) => `[face ${l.player} ${n}]`;
  const teamMarkIn = (sport, a, n) => `[club ${sport} ${a} ${n}]`;
"""


def _run(body, harness=DRAWN):
    return LIKELIEST._node(harness + PAGE + body)


def _ring(share):
    """The filled part of a ring, as visuals.js draws it: a dash out of a hundred, the same whole number the page prints."""
    return f'stroke-dasharray="{share} 100"'


def test_a_ticket_is_a_card_with_its_clubs_its_chance_and_each_leg_by_its_mans_face():
    b = LIKELIEST._board()
    keys = ["IND@BOS", "MIA@CHI", "DEN@UTA"]
    html = _run(f"""
      const d = {json.dumps(b)};
      const byGame = new Map(d.game_parlays.games.map((x) => [`${{x.away}}@${{x.home}}`, {{ bets: [], tix: x }}]));
      process.stdout.write(JSON.stringify(rpTopHTML(rpTopTickets(d, byGame, {json.dumps(keys)}))));""")
    if html is None:
        print("      (skipped: no Node)")
        return
    first = html[html.index("<button"):html.index("</button>")]
    assert '<span class="rpk-clubs" aria-hidden="true">[club nba IND 26][club nba BOS 26]</span>' in first, first
    legs = re.findall(r'<span class="rpk-leg"><span class="rpk-leg-face" aria-hidden="true">\[face (.*?) 26\]</span>'
                      r'<span>(.*?)</span></span>', first)
    assert legs == [("Jaylen Brown", "Jaylen Brown over 3.5 assists"), ("Pascal Siakam", "Pascal Siakam over 5.5 rebounds")], first
    # Our chance: 58% in the ring, the ring filled to 58, and what the number is under it.
    dial = first[first.index('<span class="rpk-top-dial">'):first.index("<small>our chance</small>")]
    assert "<b>58%</b>" in dial and _ring(58) in dial, dial


def test_an_sgpx_ticket_wears_the_same_card():
    leg = {"player": "Trey Murphy III", "team": "NOP", "market": "pts", "market_label": "Points", "side": "OVER", "line": 24.5,
           "game": "NOP@GSW", "kickoff": "2099-01-01T00:00:00Z"}
    slot = {"label": "7:00 PM ET", "posted_at": "2026-12-29T20:00:00Z", "props": [
        {"legs": [leg, dict(leg, player="Jaylen Brown", team="BOS", game="BOS@ATL")], "joint": 0.31, "take_words": "+250"}]}
    html = _run(f"""
      const startWord = () => "tip-off", window = {{}};
      process.stdout.write(JSON.stringify(rpSgpxTodayHTML({json.dumps({"sgpx": {"slots": [slot]}})})));""")
    if html is None:
        return
    assert "[face Trey Murphy III 26]" in html and "[face Jaylen Brown 26]" in html, html
    assert "<b>SGPX parlay 1</b><small>tip-off 7:00 PM ET</small><small>take it at <b>+250</b> or better</small>" in html, html
    assert "<b>31%</b>" in html and _ring(31) in html


def test_a_picture_says_only_what_is_printed_beside_it():
    got = _run("""
      const out = { dial: rpDial(0.6234), most: rpDial(696 / 697), over: rpDial(1.4), none: rpDial(NaN), bar: rpBar(0.5, 0.42), plain: rpBar(0.5),
                    of: rpBar(242, 233.1, 300), clubs: rpClubs("IND", "BOS", 30), other: rpClubs("NYR", "BOS", 28, "nhl") };
      process.stdout.write(JSON.stringify(out));""")
    if got is None:
        return
    assert "<b>62%</b>" in got["dial"] and _ring(62) in got["dial"], got["dial"]
    assert "<b data-all>100%</b>" in got["over"] and _ring(100) in got["over"], got["over"]
    assert "<b>99%</b>" in got["most"], "696 of 697 is not all of them"
    assert "<b>0%</b>" in got["none"], got["none"]
    assert '<i style="width:50.0%"></i><em style="left:42.0%"></em>' in got["bar"], got["bar"]
    assert "<em" not in got["plain"], "nothing to compare it with, no line on it"
    assert 'width:80.7%' in got["of"] and "left:77.7%" in got["of"], got["of"]
    assert "[club nhl NYR 28]" in got["other"], "a game of the record's own league, whatever board is open"
    for k in ("bar", "plain", "of", "clubs"):
        assert re.match(r"<span [^>]*aria-hidden=\"true\"", got[k]), (k, got[k])
    assert '<span aria-hidden="true"><svg' in got["dial"].replace("\n", ""), got["dial"]
    # …and the words stand alone where a file that lends a picture is not here yet.
    bare = _run('process.stdout.write(JSON.stringify([rpDial(0.62), rpClubs("IND", "BOS", 30)]));', LIKELIEST.HARNESS)
    assert bare == ['<span class="rpk-dial"><b>62%</b></span>', ""], bare


def test_a_kind_of_read_is_drawn_against_an_ordinary_game_where_it_has_one():
    t = {"games": 285, "groups": {"candidates": [312, 626], "spots": [44, 86], "fades": [206, 389], "matchups": [806, 1671],
                                  "script": [177, 297]}, "tds": [242, 700, 233.1]}
    got = _run(f"""
      const t = {json.dumps(t)}, base = {{ words: "For comparison, x", over: 0.459, under: 0.533 }};
      process.stdout.write(JSON.stringify([rpTotalsHTML(t, base), rpTotalsHTML(t)]));""")
    if got is None:
        return
    def bars(h):
        return {k: (w, m) for k, w, m in re.findall(
            r'<li><b>(.*?)</b><span>.*?</span><span class="rpk-bar"[^>]*><i style="width:(.*?)"></i>(?:<em style="left:(.*?)"></em>)?</span></li>', h)}
    with_base, without = bars(got[0]), bars(got[1])
    assert with_base == {"Breakout candidates": ("49.8%", "45.9%"), "Good spots": ("51.2%", "45.9%"), "Fades": ("53.0%", "53.3%"),
                         "Matchup reads": ("48.2%", ""), "How the game would go": ("59.6%", "")}, with_base
    assert all(m == "" for _w, m in without.values()) and len(without) == 5, without
    # The scorers: the bar who scored, the line on it what our chances added up to.
    td = got[0][got[0].index("Touchdown chances"):]
    td = td[:td.index("</div>")]
    assert "242 scored" in td and "our chances said 233.1" in td and "width:83.3%" in td and "left:80.3%" in td, td


def test_how_sure_we_were_is_a_line_from_40_to_100():
    got = _run("""
      const c = { call: { 50: [48, 92], 60: [2, 8], 90: [1, 1] }, ratings: { 50: [57, 93] } };
      process.stdout.write(JSON.stringify(rpCalibHTML(c)));""")
    if got is None:
        return
    # The number first, as it was; then the lit chance (50 to 60 starts a sixth along) and the dot where it landed.
    assert '48 of 92 (52%)<span class="rpk-held" aria-hidden="true"' in got, got
    held = re.findall(r'<u style="left:(.*?)"></u><i style="left:(.*?)"></i>', got)
    assert held == [("16.7%", "20.3%"), ("16.7%", "35.5%"), ("33.3%", "0.0%"), ("83.3%", "100.0%")], held
    assert "the lit part is the chance\n      we gave and the dot is how often it won" in got


def test_the_days_line_and_the_button_count_the_same_sgpx_tickets():
    leg = {"player": "Trey Murphy III", "team": "NOP", "market": "pts", "side": "OVER", "line": 24.5, "kickoff": "2099-01-01T00:00:00Z"}
    t = {"legs": [leg, dict(leg, player="Jaylen Brown")], "joint": 0.31}
    slots = [{"label": "7:00 PM ET", "posted_at": "2026-12-29T20:00:00Z", "props": [t, t], "props2": [t, t, t], "tds": [t], "tds2": [t]},
             {"label": "10:00 PM ET", "posted_at": None, "props": [t]}]
    html = _run(f"""
      const startWord = () => "tip-off", window = {{}};
      const d = {{ ...{json.dumps(LIKELIEST._board())}, sgpx: {{ slots: {json.dumps(slots)} }} }};
      const byGame = new Map(d.game_parlays.games.map((x) => [`${{x.away}}@${{x.home}}`, {{ bets: [], tix: x }}]));
      process.stdout.write(JSON.stringify(rpTodayHTML(d, byGame, ["IND@BOS", "MIA@CHI"])));""")
    if html is None:
        return
    line = re.search(r"(\d+) SGPX tickets?</b>", html)
    button = re.search(r"All (\d+) SGPX tickets", html)
    assert line and button and line.group(1) == button.group(1) == "7", (line and line.group(0), button and button.group(0))


def test_the_rings_fill_when_a_tap_brings_them_in():
    # js/motion.js draws only what it names, and only after the reader's own tap (tests/test_a_tap_glides_...).
    assert '[".rpk-ring > circle + circle", "ring"]' in MOTION
    assert 'chanceRing(share, "rpk-ring")' in PAGE and "data-mv-bar" in _fn(PAGE, "rpBar")


def _board():
    """The sweeps' NBA night (long real names), three hours and more ahead, its parlays and SGPX by the site's own builders."""
    os.environ["QB_PARLAY_POST_LATE"] = os.environ["QB_REPORT_PICKS_POST"] = "off"
    from engine import gameparlays as GP, sgpx as SX
    now = dt.datetime.now(dt.timezone.utc)
    b = __import__("_sweep_boards").nba()
    for k, g in enumerate(b["games"]):
        g["kickoff"] = (now + dt.timedelta(hours=3 + 2 * (k // 2))).replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        for key in ("recommendations", "most_likely", "report_bets"):
            for r in b[key]:
                if r["home"] == g["home"]:
                    r["kickoff"] = g["kickoff"]
    b.pop("game_parlays", None)
    b["game_parlays"] = GP.build(b, "nba")
    GP.attach_ranked(b, "nba")
    b.pop("locked", None)
    for x in b["game_parlays"]["games"]:
        x["posted_at"] = (now - dt.timedelta(minutes=9)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for t in x.get("twos", []) + x.get("threes", []):
            t["playable"] = True
    SX.attach(b, "nba", None, now=now + dt.timedelta(hours=2, minutes=20))
    return b


RECORD = {"sport": "nba", "recent": {"games": 0}, "recent_days": 30, "more": 0,
          "totals": {"games": 285, "call": [176, 285], "reads": [1545, 3069], "ratings": [173, 280], "sim": [94, 146],
                     "injuries": [1613, 1650], "missed": 36, "groups": {"candidates": [312, 626], "fades": [206, 389]},
                     "calibration": {"call": {"50": [48, 92], "60": [51, 83]}, "ratings": {"50": [57, 93]}}},
          "base": {"words": "For comparison, a key player in an ordinary game beats that average 46% of the time", "over": .459, "under": .533},
          "games": [{"date": "2026-12-28", "away": "NOP", "home": "TOR", "names": {}, "final": {"away": 95, "home": 108},
                     "reads": [8, 13], "groups": {}, "call": {"team": "TOR", "right": True}}],
          "last_slate": {"date": "2026-12-28", "games": 4, "picks": [12, 13, 0], "units": -5.5, "open": 0,
                         "tickets": {"threes": [2, 8, 1.1], "twos": [2, 8, -4.0], "scorers": [0, 0, 0.0]}, "tickets_open": 0, "call": [4, 4]}}

#: What the page looks like, measured: the lists, the rings' numbers, last night's row, any word wider than its tile.
LOOK = """() => {
  const box = (e) => e.getBoundingClientRect(), mid = (r) => [r.left + r.width / 2, r.top + r.height / 2];
  const rows = [...document.querySelectorAll('.rpk-top-rows')].map((e) => ({ h: Math.round(box(e).height), scroll: e.scrollWidth - e.clientWidth,
    right: box(e).right, cards: [...e.children].map((c) => [Math.round(box(c).left), Math.round(box(c).right), Math.round(box(c).top)]) }));
  const off = [...document.querySelectorAll('.rpk-dial')].filter((e) => box(e).width).map((e) => {
    const a = mid(box(e.querySelector('svg'))), b = mid(box(e.querySelector('b'))); return Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1])); });
  const inside = [...document.querySelectorAll('.rpk-dial')].filter((e) => box(e).width).map((e) => {   // from a number's edge to its ring
    const b = box(e.querySelector('b')), r = (20 - 1.5) / 44 * box(e.querySelector('svg')).width; return Math.sqrt(r * r - 25) - b.width / 2; });
  return { rows, off: off.length ? Math.max(...off) : null, rings: off.length, air: Math.min(...inside),
           all: [...document.querySelectorAll('.rpk-dial b')].filter((e) => box(e).width && e.textContent === '100%').length,
           faces: document.querySelectorAll('.rpk-leg-face .av, .rpk-leg-face img, .rpk-leg-face svg, .rpk-leg-face [class]').length,
           legs: document.querySelectorAll('.rpk-leg').length,
           night: [...document.querySelectorAll('.rpk-slate .rpk-fact-tile')].map((e) => Math.round(box(e).top)),
           spill: [...document.querySelectorAll('.rpk-fact-tile > *, .rpk-top-game > *')].filter((e) => box(e).width && e.scrollWidth > e.clientWidth + 1
             && getComputedStyle(e).display !== 'inline').map((e) => e.textContent.trim().slice(0, 40)),
           wide: document.documentElement.scrollWidth - innerWidth };
}"""


def test_a_phone_swipes_the_cards_and_a_computer_shows_them_all():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    board, record = json.dumps(_board(), default=str), json.dumps(RECORD)
    srv, port = rendercheck._serve()
    got, errors = {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for name, w, h, touch in (("phone", 390, 844, True), ("small", 320, 640, True), ("computer", 1280, 900, False),
                                          ("window", 800, 900, False)):
                    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=touch, has_touch=touch, service_workers="block")
                    page = ctx.new_page()
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');"
                                         " localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.route("**/api/report_record?*", lambda r: r.fulfill(status=200, content_type="application/json", body=record))
                    for pat in ("**/api/recommendations*", "**/api/*/recommendations*", "**/data/recommendations*.json*", "**/data/nba.json*"):
                        page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#reportpicks", wait_until="load")
                    page.wait_for_function("""() => document.querySelectorAll('.rpk-top-row').length && document.querySelector('.rpk-slate')""",
                                           timeout=20000)
                    page.wait_for_timeout(300)
                    got[name] = page.evaluate(LOOK)
                    page.click('#reportpicks-body .subnav-btn[data-subtab="facts"]')
                    page.wait_for_function("""() => document.querySelector('.rpk-facts .rpk-fact-tile')""", timeout=20000)
                    page.wait_for_timeout(300)
                    got[name + " facts"] = page.evaluate(LOOK)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert not errors, errors
    for name, g in got.items():
        assert g["wide"] <= 0, (name, g["wide"], "the page itself never scrolls sideways")
        assert g["rings"] and g["off"] <= 1.5, (name, "a number stands in the middle of its ring", g["off"], g["rings"])
        assert g["air"] >= 1.5, (name, "a number has air inside its ring", g["air"])
        assert not g["spill"], (name, "a word wider than its place", g["spill"])
    assert (got["phone"]["all"], got["phone facts"]["all"]) == (1, 0), ("last night's four winners of four, and never 1,613 of 1,614",
                                                                        got["phone"]["all"], got["phone facts"]["all"])
    for name in ("phone", "small"):
        likeliest, sgpx = got[name]["rows"]
        assert len(likeliest["cards"]) == 3 and likeliest["scroll"] > 100 and sgpx["scroll"] > 100, (name, "a phone swipes", got[name]["rows"])
        for r in (likeliest, sgpx):
            assert len({c[2] for c in r["cards"]}) == 1, (name, "one ticket tall", r)
            assert r["cards"][0][1] < r["right"] - 16 and r["cards"][1][0] < r["right"] - 16, (name, "the next one's edge is in sight", r)
        assert likeliest["h"] <= 190, (name, likeliest["h"])
        assert len(set(got[name]["night"])) == 1 and len(got[name]["night"]) == 4, (name, "last night in one row", got[name]["night"])
        assert got[name]["legs"] and got[name]["faces"] >= got[name]["legs"], (name, got[name]["legs"], got[name]["faces"])
    for name in ("computer", "window"):
        for r in got[name]["rows"]:
            assert r["scroll"] <= 0, (name, "a computer has no swipe: every ticket is on the page", r)
            assert max(c[1] for c in r["cards"]) <= r["right"] + 1, (name, r)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    fails = 0
    for n, f in tests:
        try:
            f()
            print(f"  ok  {n}")
        except AssertionError as exc:
            fails += 1
            print(f"FAIL  {n}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
