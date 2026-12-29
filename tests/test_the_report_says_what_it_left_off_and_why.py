"""What a game's parlays left off, and why, and who is next in line (29 December 2026; engine/leftoff,
gamereport.sec_left, js/report.js's "left" block).

The research the owner bet the Giants at Lions game with ended on the bets it had turned down, each with its reason, and
named a man to put in for another; the owner bet it both ways and both came in. Seven bets of our own Most Likely list won
that night with no parlay of ours carrying them, and the report said nothing about any of them. What these hold:

  * the report names the backup its parlays' own cards name, for the same men, who is next up, and what kept the others
    off, none of them on its picks or parlays;
  * the next man up clears a leg's own bar and fits beside every leg he would join; no held-back bet, no man on the injury
    report;
  * the reason is the one the parlays' own census gives: a market we stopped betting, the weather, a rule of ours, box
    scores that do not back the price, our Most Likely page's own hold; every answer the census knows has words here or
    is left out on purpose, so a new rule cannot go unsaid;
  * nothing on it is a pick: the parlays, the bets the report posts and what it is graded on are the same without it;
  * it stands only once the parlays have posted, not once the game is on, and a report it cannot read stands without;
  * the page draws it, copies it and marks each line right or wrong after the game;
  * in a browser (QB_BROWSER_TESTS=1): nothing cut, over another or too faint, from a 320 px phone to a computer.

    python3 tests/test_the_report_says_what_it_left_off_and_why.py
"""
from __future__ import annotations

import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gameparlays as GP                                # noqa: E402
from engine import gamereport as GR                                 # noqa: E402
from engine import leftoff as F                                     # noqa: E402
from engine import scriptodds as K                                  # noqa: E402

REPORT = ROOT / "web" / "js" / "report.js"
#: The census answers a reader is told nothing of: a scorer's or a read's own path, no price a bet can be made at, a bet at
#: another number, or a man who is out (the injuries say so).
SILENT = {"read", "td_apart", "unlisted", "other_line", "matchup_only", "scorer_only", "refused_out", "refused_book",
          "refused", "props_not_bought", "absent"}


def _likely(player, team, market, label, line, prob, odds, pos, **more):
    opp = "GB" if team == "DET" else "DET"
    return dict({"kind": "prop", "player": player, "team": team, "opponent": opp, "home": "DET", "away": "GB", "position": pos,
                 "market": market, "market_label": label, "side": "OVER", "line": line, "model_prob": prob, "book": "DraftKings",
                 "odds": odds, "game_date": "2099-10-25", "kickoff": "2099-10-25T13:00:00-04:00"}, **more)


def _night(change=None, post="off", game=None, **env):
    """(report, the game's parlays, board, game): Packers at Lions, five picks and their parlays, by the site's own
    builders. Jacobs' carries and Williams' yards clear every bar and ride nowhere; Goff's completions are a market we
    stopped betting. ``change`` adds to the board before anything is built."""
    T = __import__("test_the_parlays_are_made_of_the_reports_picks")
    was = {k: os.environ.get(k) for k in ("QB_PARLAY_POST_LATE", "QB_REPORT_PICKS_POST", *env)}
    os.environ.update({"QB_PARLAY_POST_LATE": post, "QB_REPORT_PICKS_POST": post}, **env)
    try:
        r, _ = T._nfl_result()
        g = dict(T.NFL_GAME, **(game or {}))
        r["games"] = [g]
        if change:
            change(r)
        r["game_parlays"] = GP.build(r, "nfl")
        return GR.build(g, r, sport="nfl", names={"GB": "Packers", "DET": "Lions"}), GP.for_game(r, "DET", "GB"), r, g
    finally:
        for k, v in was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def _left(rep):
    return next((s for s in rep["sections"] if s["key"] == "left"), None)


def _lines(rep):
    s = _left(rep)
    return {v["player"]: v for v in s["blocks"][0]["items"]} if s else {}


def _legs(x, kinds=("threes", "twos")):
    return [t["legs"] for k in kinds for t in x.get(k) or []]


def test_it_names_the_backup_who_is_next_and_what_kept_the_rest_off():
    rep, x, _, g = _night()
    keys, s = [q["key"] for q in rep["sections"]], _left(rep)
    assert keys[:4] == ["card", "verdict", "kinds", "left"] and keys.count("left") == 1, keys
    assert s["title"] == "What we left off, and why" and s["hint"] == "1 backup, 1 next up, 1 left off", s
    got = _lines(rep)
    assert [(v["label"], v["title"], v["price"]) for v in got.values()] == [
        ("Backup", "Josh Jacobs over 13.5 carries", "FanDuel \u2212220"),
        ("Next up", "Jameson Williams over 24.5 receiving yards", "FanDuel \u2212210"),
        ("Left off", "Jared Goff over 19.5 completions", "FanDuel \u2212230")], got
    assert got["Jared Goff"]["why"] == "We stopped betting quarterback completions: ours went 44-53 and lost 11.9 units."
    assert "chance" not in got["Jared Goff"] and got["Josh Jacobs"]["chance"] == round(got["Josh Jacobs"]["chance"], 4) >= .6
    # The men on its picks and its parlays are not repeated here.
    on = {l["player"] for legs in _legs(x) for l in legs}
    on |= {it["player"] for b in rep["sections"][0]["blocks"] if b["type"] == "picks" for it in b["items"]}
    assert on and not on & set(got), on & set(got)
    said = GR.to_text(rep)
    assert "Josh Jacobs over 13.5 carries (FanDuel \u2212220), 66% [Backup]: On our parlays' cards" in said and F.NOTE in said


def test_the_backup_is_the_one_the_parlays_cards_name_for_the_same_men():
    rep, x, _, _ = _night()
    cards: dict = {}
    for t in [t for k in ("threes", "twos") for t in x[k]]:
        for b in t["backups"]:
            cards.setdefault(b["leg"]["player"], set()).add(b["for"])
    men = {l["player"] for t in _legs(x) for l in t}
    got = {n: v for n, v in _lines(rep).items() if v["label"] == "Backup"}
    # The men who ride a parlay themselves (Kraft, St. Brown) are the other cards' backups and are not listed here.
    assert set(got) == set(cards) - men == {"Josh Jacobs"} and cards["Josh Jacobs"] < men, (got, cards)
    for n, v in got.items():
        assert all((m in v["why"]) == (m in cards[n]) for m in men), (v["why"], cards[n])
        assert v["chance"] == round(next(b["leg"]["p"] for k in ("threes", "twos") for t in x[k] for b in t["backups"] if b["leg"]["player"] == n), 4)
    # The card's own words for the first of them, in the same report.
    assert "Backup: If any leg is out or its number moves: Josh Jacobs over 13.5 carries (-220, 66%)" in GR.to_text(rep)


def test_the_next_man_up_fits_beside_every_leg_he_would_join():
    rep, x, r, g = _night()
    legs, sh = {l["player"]: l for l in GP._board_legs(r, "nfl")}, K.shares("nfl", g)
    # Each man named: take him off every parlay he rides, and the next man stands beside what is left.
    for name, v in _lines(rep).items():
        if v["label"] != "Next up":
            continue
        leg, men = legs[name], sorted({l["player"] for t in _legs(x) for l in t})
        assert leg["p"] >= GP.LEG_FLOOR, leg
        ok = [m for m in men if all(GP.pair_link("nfl", leg, o, g)[0] and not K.apart_words("nfl", [leg, o], sh)
                                    for t in _legs(x) if m in [l["player"] for l in t] for o in t if o["player"] != m)]
        want = "any of our players" if ok == men else None
        assert ok and (want in v["why"] if want else all((m in v["why"]) == (m in ok) for m in men)), (name, ok, v["why"])
    # Two backs do best with opposite results: with no backup of the cards' own, Jacobs is next up, and not for the men who
    # ride beside Gibbs (Kraft, Doubs).
    for t in [t for k in ("threes", "twos") for t in x[k]]:
        t["backups"] = []
    got = {v["player"]: v for v in F.items(r, "nfl", g)}["Josh Jacobs"]
    assert got["label"] == "Next up" and got["why"].endswith("fits in place of Amon-Ra St. Brown, Sam LaPorta or Jahmyr Gibbs."), got


def test_no_held_back_bet_and_no_hurt_man_is_next_up():
    note = "held back: our chance is 57% \u2014 the NFL board asks 60% of a prop or a game line"
    hold = _likely("Josh Jacobs", "GB", "rush_att", "Carries", 13.5, .80, -220, "RB", tier="held", held_note=note, book="FanDuel")

    def change(r):
        r["likely_board"]["held"].append(hold)
        for b in r["recommendations"]:
            if b["player"] == "Jameson Williams":
                b["injury_status"] = "QUESTIONABLE"
    rep, x, r, g = _night(change)
    # The parlays' cards name Jacobs all the same (a leg our page holds back has done no worse on them), and so does this…
    assert "Jameson Williams" not in _lines(rep) and _lines(rep)["Josh Jacobs"]["label"] == "Backup", _lines(rep)
    # …but a man they do not name is never put forward against our own page.
    for t in [t for k in ("threes", "twos") for t in x[k]]:
        t["backups"] = []
    got = {v["player"]: v for v in F.items(r, "nfl", g)}
    assert "Jameson Williams" not in got and got["Josh Jacobs"]["label"] == "Left off", got
    assert got["Josh Jacobs"]["why"] == ("Our Most Likely page holds it back: our chance is 57% \u2014 the NFL board asks "
                                         "60% of a prop or a game line."), got["Josh Jacobs"]
    assert F.held_words("on paper, not posted: our NBA pts picks said 66% and hit 58% over 131 \u2014 our rule records them "
                        "without posting them until 40 run honest") == "our NBA pts picks said 66% and hit 58% over 131"


def test_it_is_a_short_list_with_no_reason_said_three_times():
    def change(r):
        like, sack = r["recommendations"][0], []
        r["recommendations"] += [dict(like, player=n, team=t, market="rec_yds", line=l, odds=-190, hit_prob=.72, position="WR")
                                 for n, t, l in (("Kalif Raymond", "DET", 19.5), ("Bo Melton", "GB", 12.5), ("Isaac TeSlaa", "DET", 14.5))]
        r["recommendations"] += [dict(like, player=n, market="sacks", line=.5, odds=-150, hit_prob=.75) for n in ("A One", "B Two", "C Three")]
        r["recommendations"] += [dict(like, player=n, market="rush_yds", line=9.5, odds=-300 - i, hit_prob=.78 - i / 100, position="RB")
                                 for i, n in enumerate(("D Four", "E Five", "F Six"))]
    rep, x, _, _ = _night(change)
    got = list(_lines(rep).values())
    spare, left = [v for v in got if v["label"] in ("Backup", "Next up")], [v for v in got if v["label"] == "Left off"]
    assert len(spare) == F.SPARES == 2 and len(left) == F.LEFT == 4 and got == spare + left, [v["title"] for v in got]
    # Our own likeliest first, and the third heavy price gives its place to the next reason.
    assert [v["player"] for v in left] == ["Jared Goff", "D Four", "E Five", "A One"], [v["title"] for v in left]


def test_the_reason_is_the_rule_that_decided():
    # The same bets, one thing changed at a time.
    rain = {"measured": True, "temp_f": 39.0, "wind_mph": 17.0, "precip_chance": .9, "rain": True, "snow": False}
    rep, x, _, _ = _night(game={"weather": rain})
    wet = _lines(rep)
    assert wet["Jameson Williams"]["label"] == "Left off" and "wind 17 mph" in wet["Jameson Williams"]["why"], wet
    assert wet["Jameson Williams"]["why"].endswith("We keep passing and catching overs off parlays in that.")
    assert [[l["player"] for l in t] for t in _legs(x)] == [["Jahmyr Gibbs", "Josh Jacobs"]], "a back's carries are not the weather's business"

    def change(r):
        r["recommendations"] += [dict(r["recommendations"][0], player="Emanuel Wilson", market="rush_yds", line=14.5, odds=-310,
                                      hit_prob=.81), dict(r["recommendations"][0], player="Kingsley Enagbare", market="sacks",
                                                          line=.5, odds=-150, hit_prob=.70)]
    got = _lines(_night(change)[0])
    assert got["Emanuel Wilson"]["why"] == "Too heavy a price: \u2212310, and we stop at \u2212250.", got
    assert got["Kingsley Enagbare"]["why"] == "Tackles, sacks and kicks never ride our parlays.", got


def test_every_answer_the_census_gives_has_words_or_is_left_out_on_purpose():
    row = {"player": "A B", "market": "receptions", "side": "OVER", "line": 3.5, "odds": -300}
    how = {"benched": {"words": "carries", "was": "40-46, -6.7 units"}, "weather": "snow likely", "our_rule": "new_qb", "argued": "edge"}
    said = {f: F.reason({"fate": f, "p": .47, "how": how.get(f)}, row, None, True, .55, True) for f in GP.PICK_FATES}
    from engine.nba.secondlook import _name
    look = {"sport": "nba", "men": {_name("A B"): {"reb": (5.1, 5.6)}}}
    said["not_backed"] = F.reason({"fate": "not_backed"}, dict(row, market="reb", line=5.5, odds=-250), look)
    assert {f for f, w in said.items() if not w} == SILENT, {f: w for f, w in said.items() if bool(w) == (f in SILENT)}
    assert set(F.RULES) == set(GP.OFF_PARLAY_WORDS), "every rule that keeps a leg off has its words"
    words = [w for w in said.values() if w] + list(F.RULES.values()) + [F.reason({"fate": "argued", "how": "shelf"}, row)]
    for w in words:
        assert w[0].isupper() and w[-1] == "." and len(w) < 140 and GR.plain_all(w) == w, w
    assert said["benched"] == "We stopped betting carries: ours went 40-46 and lost 6.7 units."
    assert said["low"].endswith(f"about 47 in 100. A leg needs {round(100 * GP.FILL_LEG_FLOOR)}."), said["low"]
    assert said["strong"] == "On our Most Likely page, but every leg we used lands more often."
    assert F.reason({"fate": "strong", "p": .7}, row, None, True, .55, True).endswith("does not fit beside our picks.")
    # …which is said only where the fit was read, and neither is said of a bet our Most Likely page never listed.
    assert F.reason({"fate": "strong", "p": .7}, row, None, True, .55) == "" == F.reason({"fate": "strong", "p": .5}, row, None, False, .55)


def test_the_box_scores_say_their_number_and_the_prices():
    from engine import secondlooks as L
    from engine.nba import secondlook as N
    bet = {"player": "Josh Hart", "market": "reb", "side": "OVER", "line": 7.5, "odds": -250}
    table = {"sport": "nba", "men": {N._name("Josh Hart"): {"reb": (8.0, 9.0)}}}
    best, needs = L.says(table, bet)
    assert abs(needs - 250 / 350) < 1e-9 and best == N.chance(9.0, "reb", "OVER", 7.5) > N.chance(8.0, "reb", "OVER", 7.5)
    assert N.votes(table, bet) == sum(p >= needs for p in N._read(table, bet)[0]) == 0 and L.refuses(table, bet), (best, needs)
    assert N.votes(table, dict(bet, odds=100)) == 2 and L.says(table, dict(bet, player="No One")) is None is L.says(None, bet)
    assert F.reason({"fate": "not_backed"}, bet, table) == (f"The box scores make it {F._pc(best)} in 100 at best, and the "
                                                            "price needs 71.")


def test_nothing_on_it_is_a_pick():
    from engine import reportbets, reportgrade
    rep, x, r, g = _night()
    off, y, _, _ = _night(QB_LEFT_OFF="off")
    assert _left(rep) and _left(off) is None
    assert json.dumps(x, default=str) == json.dumps(y, default=str), "the parlays are the same with it off"
    assert rep["_bets"] == off["_bets"] and len(rep["_bets"]) == 5, len(rep["_bets"])
    assert list(reportgrade._cards(rep)) == list(reportgrade._cards(off)) and reportbets.bets_of([_left(rep)], []) == []
    assert [s for s in rep["sections"] if s["key"] != "left"] == off["sections"]
    for v in _lines(rep).values():
        assert not {"bet", "pick"} & set(v) and v["off"]["player"] == v["player"] and v["off"]["line"], v
    # The census counts what it counted before; ``each`` only says which bet is which.
    rows, each = list(F.rows_of(r, g).values()), {}
    assert GP._picks_census(r, "nfl", g, rows) == GP._picks_census(r, "nfl", g, rows, each=each)
    assert len(each) == 8 and each[GP._pick_key(r["recommendations"][1])]["how"]["was"].startswith("44-53"), each


def test_it_waits_for_the_parlays_and_goes_when_the_game_is_on():
    early, x, _, _ = _night(post="on")
    assert x.get("post_at") and _left(early) is None and "left off" not in GR.to_text(early)
    _, x, r, g = _night()
    assert F.items(r, "nfl", g)
    x["post_at"] = "2099-10-25T15:45:00Z"
    assert F.items(r, "nfl", g) == [], "not a word of them before the parlays post"
    x.pop("post_at")
    x["kept"] = "2099-10-25T17:00:00Z"
    assert F.items(r, "nfl", g) == [], "a game under way keeps the report it started with"
    x.pop("kept")
    x["threes"], x["twos"] = [], []
    assert F.items(r, "nfl", g) == [], "with no parlay there is nothing it was left off"


def test_a_report_it_cannot_read_stands_without_one():
    was, F.items = F.items, lambda *a, **k: {}["gone"]
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            rep = _night()[0]
    finally:
        F.items = was
    assert _left(rep) is None and next(s for s in rep["sections"] if s["key"] == "kinds")
    assert "what its parlays left off not written for GB@DET (KeyError" in out.getvalue(), out.getvalue()


def test_the_page_draws_it_copies_it_and_marks_a_finished_game():
    H = __import__("test_how_a_pick_holds_up_in_each_kind_of_game")
    rep = {"title": "T", "sport": "nfl", "sections": [_left(_night()[0])]}
    draw = lambda grade: H._node(REPORT.read_text(encoding="utf-8") + """                                             // noqa: E731
        const act = {"Jameson Williams": 94, "Josh Jacobs": 11}, seen = [];
        const R = %s ? { sport: "nfl", home: "DET", away: "GB", final: { home: 17, away: 10 }, ticket: () => null, words: (x) => `went ${x.actual}`,
          grade: (b) => { seen.push(b); const a = act[b.player]; return a == null ? null : { status: a > b.line ? "won" : "lost", actual: a }; } } : null;
        process.stdout.write(JSON.stringify([window.QBReport.html(%s, { sport: "nfl", results: R }), window.QBReport.toText(%s, ""), seen.length]));"""
                                 % (json.dumps(grade), json.dumps(rep), json.dumps(rep)))
    html, text, _ = draw(False)
    assert html.count('class="gr-person') - html.count('class="gr-person-') == 3 and [html.count(f">{w}<") for w in ("Backup", "Next up", "Left off")] == [1, 1, 1], html
    assert "we say 66%" in html and "gr-left-went" not in html and "gr-res" not in html
    assert "\u2022 Josh Jacobs over 13.5 carries (FanDuel \u2212220), 66% [Backup]: On our parlays' cards as the backup if " in text, text
    html, _, seen = draw(True)
    assert "1 of these 2 landed." in html and seen >= 3 and html.count('class="gr-res won"') == 1 == html.count('class="gr-res lost"'), html


LOOK = """(el) => { const px = (e) => parseFloat(getComputedStyle(e).fontSize), rgb = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = (c) => { const f = c.slice(0, 3).map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
    return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const cv = document.createElement("canvas"); cv.width = cv.height = 1; const cx = cv.getContext("2d", { willReadFrequently: true });
  const solid = (c, on) => { cx.fillStyle = `rgb(${on.join(",")})`; cx.fillRect(0, 0, 1, 1); cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); return [...cx.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const behind = (e) => { const up = []; for (let q = e; q; q = q.parentElement) up.push(getComputedStyle(q).backgroundColor);
    let on = document.documentElement.dataset.theme === "light" ? [255, 255, 255] : [20, 20, 20]; for (const c of up.reverse()) on = solid(c, on); return on; };
  const words = [...el.querySelectorAll("b, .gr-person-who > span, .ms-read-tag, .gr-person-text, .gr-res, .gr-note, .gr-left-went")].filter((e) => e.offsetWidth);
  const cards = [...el.querySelectorAll(".gr-person")].map((e) => e.getBoundingClientRect());
  return { words: words.length, small: words.filter((e) => px(e) < 10).length,
    cut: words.filter((e) => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline").map((e) => e.textContent),
    faint: words.filter((e) => { const on = behind(e), a = lum(solid(getComputedStyle(e).color, on)), b = lum(on);
      return (Math.max(a, b) + .05) / (Math.min(a, b) + .05) < 4.5; }).map((e) => e.textContent.slice(0, 40)),
    over: cards.filter((a, i) => cards.some((b, j) => j > i && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)).length,
    out: cards.filter((r) => r.left < 0 || r.right > innerWidth + 1).length, wide: document.documentElement.scrollWidth - innerWidth }; }"""


def test_in_a_browser_no_line_is_cut_faint_or_over_another():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("  … browser half skipped (QB_BROWSER_TESTS=1 runs it)")
        return
    import rendercheck
    from playwright.sync_api import sync_playwright
    rep, _, r, _ = _night()
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            try:
                for w, h, touch, theme in ((320, 640, True, "dark"), (390, 844, True, "light"), (669, 825, True, "dark"), (1280, 900, False, "light")):
                    page = browser.new_context(viewport={"width": w, "height": h}, is_mobile=touch, has_touch=touch, service_workers="block").new_page()
                    errors: list = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    base = f"http://127.0.0.1:{port}/"
                    page.route("**/*", lambda q: (q.fulfill(status=200, content_type="application/json", body=json.dumps(r, default=str))
                                                  if "recommendations" in q.request.url else q.continue_()) if q.request.url.startswith(base) else q.abort())
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');localStorage.setItem('ge-theme','%s')}catch(e){}" % theme)
                    page.goto(f"{base}index.html?sport=nfl#edge", wait_until="load")
                    page.evaluate("(t) => { document.documentElement.dataset.theme = t; window.__r = 0; loadReport().then(() => { window.__r = 1; }); }", theme)
                    for _ in range(200):
                        if page.evaluate("window.__r"):
                            break
                        page.wait_for_timeout(100)
                    page.evaluate("""([rep, done]) => { const R = { sport: "nfl", home: "DET", away: "GB", final: { home: 17, away: 10 }, ticket: () => null,
                          words: (x) => `${x.actual} · ${x.status === "won" ? "Won" : "Lost"}`, grade: (b) => ({ status: b.player === "Josh Jacobs" ? "lost" : "won", actual: 20 }) };
                        const v = document.querySelector("main .view.active") || document.querySelector("main");
                        v.innerHTML = `<div style="padding:12px">${window.QBReport.html(rep, { sport: "nfl", results: done ? R : null })}</div>`;
                        document.querySelectorAll("#gr-left, #gr-left details").forEach((d) => { d.open = true; }); }""", [rep, w != 390])
                    page.wait_for_timeout(400)
                    got = page.locator("#gr-left").evaluate(LOOK)
                    assert got["words"] >= 13 and not (got["cut"] or got["faint"] or got["over"] or got["out"] or got["small"]) and got["wide"] <= 0, (w, theme, got)
                    assert not errors, errors
                    page.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
