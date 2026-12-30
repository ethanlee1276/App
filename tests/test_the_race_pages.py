"""The race pages: the NFL's and college football's playoff races, the NBA
Cup and the NCAA tournament.

Ethan, 2026-10-29: "do all 3" — the second and third of which were the
playoff race and the Cup tracker; 2026-11-03, the NFL's: "do all of
them"; and 2026-11-14, college basketball's: "make it like nba cup ... I
want all the features like this is a complete sport". One page a league
(js/race.js, loaded the
first time it opens), named for its league in the menu, and quiet for every
league that has no race.

Guarded here: the wiring a page needs (its row, its section, its route, its
stub, the offline copy), what a member and a reader without a plan each
see — the facts for both, the model's numbers for the member only, and the
lock card in their place — and, in a browser, both pages drawn at a phone's
width without an error or a sideways scroll.

    python3 tests/test_the_race_pages.py
    QB_BROWSER_TESTS=1 python3 tests/test_the_race_pages.py
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import gate                                       # noqa: E402

WEB = ROOT / "web"
APP = (WEB / "js" / "app.js").read_text()
RACE = (WEB / "js" / "race.js").read_text()
HTML = (WEB / "index.html").read_text()


def _fixtures():
    import test_the_nba_cup as C
    import test_the_playoff_race as P
    from engine import nbacup
    cfp = P._race(sims=800)
    cfp["generated_at"] = "2026-10-29T18:00:00"
    cup = nbacup.build(C._schedule(), C._ratings(), "2026-11-08", 2.4, 8.5, sims=800, seed=1)
    return cfp, cup


def _ncaa():
    import test_the_ncaa_tournament_race as N
    out = N.built(sims=200)
    out["generated_at"] = "2026-11-14T18:00:00"
    return out


def _ncaa_bracket(done_through="r64", night="r32"):
    import test_the_ncaa_tournament_race as N
    from engine import ncaarace
    games = N._tournament(done_through)
    day = ncaarace.nights(N.SEASON)[night][0]
    out = ncaarace.build(games, N.ratings(games, day), day, names={t: f"School {t}" for t in N._teams()},
                         sims=200, seed=1)
    out["generated_at"] = "2027-03-20T18:00:00"
    return out


def _nfl():
    import test_the_nfl_playoff_race as N
    from engine import nflrace
    out = nflrace.build(N._season(), {t: (i % 9) - 4.0 for i, t in enumerate(N.TEAMS)}, "2026-10-15",
                        season=2026, sims=800, seed_=2)
    out["generated_at"] = "2026-11-03T18:00:00"
    return out


# --- the wiring --------------------------------------------------------------------
def test_the_page_is_wired_where_every_page_is():
    assert 'data-view="race"' in HTML and '<span class="sb-race">Playoff race</span>' in HTML
    assert 'id="view-race"' in HTML and 'id="race-body"' in HTML and 'id="race-sub"' in HTML
    order = APP[APP.index("const VIEW_ORDER = ["):APP.index("];", APP.index("const VIEW_ORDER = ["))]
    assert '"race"' in order
    assert 'if (name === "race") renderRace();' in APP
    assert 'function renderRace(...a) { return roomCall(renderRace, "renderRace", "js/race.js", "css/race.css", a); }' in APP
    assert "async function renderRace()" in RACE
    sw = (WEB / "sw.js").read_text()
    assert '"/js/race.js", "/css/race.css"' in sw
    acct = (WEB / "js" / "account.js").read_text()
    why = acct[acct.index("const PW_WHY = {"):acct.index("};", acct.index("const PW_WHY = {"))]
    assert "race:" not in why, "open to a reader without a plan since 2026-11-03: the page's own lock says what is a member's"
    wall = APP[APP.index("const WALL_OPEN = ["):APP.index("];", APP.index("const WALL_OPEN = ["))]
    assert '"race"' in wall


def test_the_row_is_named_for_its_league_and_quiet_elsewhere():
    # The NBA's row reads "Playoff race" since 2026-11-17: its page holds the playoff race and the Cup.
    assert 'el.textContent = state.sport === "cbb" ? "NCAA tournament" : "Playoff race";' in APP
    hidden = APP[APP.index("const HIDDEN_VIEWS = {"):APP.index("\n};", APP.index("const HIDDEN_VIEWS = {"))]
    for sport in ("mlb", "wnba", "ufc", "polymarket", "fantasy"):
        line = next(ln for ln in hidden.splitlines() if ln.strip().startswith(f"{sport}:")
                    or f" {sport}: [" in ln)
        assert '"race"' in line, sport
    for sport in ("nba", "cfb", "cbb", "nhl"):          # the NHL's opened 2026-11-17 (engine/seasonrace)
        line = next(ln for ln in hidden.splitlines() if ln.strip().startswith(f"{sport}:"))
        assert '"race"' not in line, sport
    assert "  nfl: [], mlb: [\"race\"]," in hidden, "the NFL's race is open (2026-11-03)"
    why = APP[APP.index("const HIDDEN_WHY = {"):APP.index("\n};", APP.index("const HIDDEN_WHY = {"))]
    cbb = why[why.index("  cbb: {"):why.index("},", why.index("  cbb: {"))]
    assert "race:" not in cbb, "college basketball's race is open (2026-11-14)"
    assert "the NBA Cup and the NCAA tournament" in APP[APP.index("const RACE_WHY"):APP.index("\n", APP.index("const RACE_WHY"))]


def test_it_reads_through_the_entitled_route():
    assert ('const RACE_FILES = { nfl: "nfl_race.json", cfb: "cfp_race.json", nba: "nba_cup.json", '
            'cbb: "ncaa_race.json",\n                     nhl: "nhl_race.json" };') in RACE
    assert "const res = await paidFetch(name);" in RACE
    for stem in ("cfp_race", "nba_cup", "nfl_race", "ncaa_race", "nba_race", "nhl_race"):
        assert f"data/{stem}" not in RACE, stem


# --- what each reader sees ----------------------------------------------------------
def _render(fn, payload):
    js = f"""
    const state = {{ sport: "cfb", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const teamMarkIn = (sp, t) => `<i data-mark="${{t}}"></i>`;
    const teamNameIn = (sp, t) => t;
    const plural = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`;
    const formatGameDate = (s) => s;
    const memberLockHTML = (t, b) => `<div class="card member-lock"><b>${{t}}</b><p>${{b}}</p></div>`;
    {RACE}
    console.log(JSON.stringify({fn}({json.dumps(payload)})));
    """
    # On stdin: a season of college basketball is more than a command
    # line holds.
    # ONCE MORE IF NODE WAS KILLED (2026-11-18): GitHub's runner failed this
    # file once with a bare AssertionError() on the college page, the largest
    # payload here, and passed it on the same commit minutes later. A process
    # killed by a signal exits negative with nothing on stderr; a real error
    # exits positive and says why, and is never retried.
    for _ in range(2):
        out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=180)
        if out.returncode >= 0:
            break
    assert out.returncode == 0, f"node exited {out.returncode}: {out.stderr[-2000:]}"
    return json.loads(out.stdout)


def test_a_member_sees_the_race_and_its_numbers():
    cfp, cup = _fixtures()
    html = _render("cfpHTML", cfp)
    assert "If it started today" in html and "The contenders" in html
    assert "member-lock" not in html
    top = cfp["teams"][0]
    assert f"{round(cfp['chances'][top['team']]['playoff'] * 100)}%" in html or ">99%" in html
    if cfp["swing"]:
        assert "The games that swing it" in html
    html = _render("cupHTML", cup)
    assert "The groups" in html and "To win the Cup" in html and "How a tie is broken" in html
    assert "point differential (overtime counts zero)" in html
    assert "member-lock" not in html


def test_a_reader_without_a_plan_sees_the_facts_and_the_lock():
    cfp, cup = _fixtures()
    pub = gate.redact(cfp, "cfp_race.json")
    html = _render("cfpHTML", pub)
    assert "If it started today" in html and "The conferences" in html
    assert "member-lock" in html and "Our chances are for members" in html
    assert "The contenders" not in html and "The games that swing it" not in html
    pub = gate.redact(cup, "nba_cup.json")
    html = _render("cupHTML", pub)
    assert "The groups" in html and "member-lock" in html
    assert "To win the Cup" not in html and "<span>Adv</span>" not in html
    assert "Group games left, at our price" not in html


def test_the_nfl_race_for_a_member_and_for_a_reader_without_a_plan():
    d = _nfl()
    html = _render("nflHTML", d)
    assert "If the season ended today" in html and "The race" in html and "The divisions" in html
    assert "member-lock" not in html and "Just outside in the AFC:" in html and "back of the 7 seed" in html
    top = d["teams"][0]["team"]
    c = d["chances"][top]["playoffs"]
    assert (f"{round(c * 100)}%" if 0.005 <= c < 0.995 else ">99%") in html
    if d["swing"]:
        assert "The games that swing it" in html
    pub = gate.redact(d, "nfl_race.json")
    html = _render("nflHTML", pub)
    assert "If the season ended today" in html and "The divisions" in html
    assert "member-lock" in html and "Our chances are for members" in html
    assert "The games that swing it" not in html and "<span>No. 1</span>" not in html


def test_the_ncaa_tournament_for_a_member_and_for_a_reader_without_a_plan():
    d = _ncaa()
    html = _render("ncaaHTML", d)
    for part in ("If the season ended today", "The bubble", "Last four in", "First four out", "The contenders",
                 "The conference races", "’s region", ">First Four<", "Selection Sunday", ">auto<"):
        assert part in html, part
    assert "member-lock" not in html, "a member sees no lock"
    assert "School T000" in html, "the schools by name"
    # The top line, read out: "2807 games played", "Selection Sunday Sun, Mar 14", "Detroit, Ford Field" until 30
    # December 2026.
    lede = html[html.index('<p class="rc-note rc-lede">'):html.index("</p>", html.index('<p class="rc-note rc-lede">'))]
    assert f"{d['played']:,} game" in lede, lede
    assert re.search(r"Selection Sunday, Mar \d+ ·", lede), lede
    assert re.search(r"the Final Four\s+2027-04-\d\d, Ford Field, Detroit\.", lede), lede
    top = d["teams"][0]["team"]
    c = d["chances"][top]["title"]
    said = f"{round(c * 100)}%" if 0.005 <= c < 0.995 else ">99%"
    assert said in html, (said, c)
    if d["swing"]:
        assert "The games that swing it" in html, "the swing games, when there are some"
    pub = gate.redact(d, "ncaa_race.json")
    html = _render("ncaaHTML", pub)
    for part in ("If the season ended today", "The bubble", "The conference races", "member-lock",
                 "Our chances are for members"):
        assert part in html, f"a reader without a plan: {part}"
    for part in ("The contenders", "The games that swing it", "<span>Bid</span>"):
        assert part not in html, f"a member's only: {part}"


def test_the_college_field_is_four_regions_of_tiles_with_the_cut_drawn_through_the_bubble():
    """The owner, 28 December: "Make the playoff charts look better." The field was four text tables and three plain
    lists, the contenders five columns of numbers, and thirty-two conferences a line each of capitals."""
    d = _ncaa()
    member, free = _render("ncaaHTML", d), _render("ncaaHTML", gate.redact(d, "ncaa_race.json"))
    field = {r["team"]: r for r in d["today"]["field"]}
    for html in (member, free):
        part = html[html.index("If the season ended today"):html.index("The bubble")]
        assert part.count('class="rc-rg"') == 4 and part.count('class="rc-rg-m"') == 32, "four regions, eight games each"
        assert part.count('class="rc-rg-t"') == 64, "one tile a place, a First Four pair on one"
        assert part.count(">First Four<") == 4
        # A game's two tiles are the seeds the committee's bracket pairs: 1 v 16 first, 2 v 15 last.
        seeds = [int(x) for x in re.findall(r'<i class="rc-bk-seed">(\d+)</i>', part)]
        order = [x for pair in d["format"]["first_round"] for x in pair]
        assert seeds == order * 4, seeds[:16]
        # The last four's stage sits between the first two regions and the last two.
        assert part.count("rc-cup-art") == 1 and "The Final Four" in part
        assert [m.start() < part.index("The Final Four") for m in re.finditer('class="rc-rg"', part)] == [True, True, False, False]
        # The bubble: in, the cut, out; each school with its mark.
        bub = html[html.index("The bubble"):]
        bub = bub[:bub.index('<div class="section-title">')]
        assert bub.index("Last four in") < bub.index("<span>the cut</span>") < bub.index("First four out")
        for r in d["today"]["last_four_in"] + d["today"]["first_four_out"]:
            assert f'data-mark="{r["team"]}"' in bub
        assert all(r["team"] in field for r in d["today"]["last_four_in"])
        # Each conference is a folded line with its leader's mark.
        races = html[html.index("The conference races"):]
        for k, c in d["conferences"].items():
            i = races.index("<span>" + re.sub(" Conference$", "", c["name"] or k) + "</span>")
            head = races[i:races.index("</summary>", i)]
            first = c["champion"] or c["leader"]
            if first:
                assert f'data-mark="{first}"' in head and ("won it" if c["champion"] else "leads") in head, k
            else:
                assert "data-mark" not in head, "nobody leads a conference with nothing to lead for"
        assert " open" not in races[:races.index("The 2026–27 tournament")]
    # A member's contenders: each chance over its bar, and who wins it all in a card of its own.
    row = member[member.index('data-rc-row="'):]
    row = row[:row.index("</summary>")]
    assert row.count("--w:") == 4 and "To win the national title" in member
    assert "--w:" not in free and "To win the national title" not in free, "no chance, not even as a bar"


def test_from_selection_sunday_the_college_page_is_the_bracket():
    d = _ncaa_bracket()
    html = _render("ncaaHTML", d)
    for part in ("The First Four", "The East region", "The Midwest region", "Sweet 16", "Elite Eight",
                 "The Final Four", "National championship", "Our chances", "final score"):
        assert part in html, part
    assert "If the season ended today" not in html and "member-lock" not in html
    html = _render("ncaaHTML", gate.redact(d, "ncaa_race.json"))
    assert "The East region" in html and "member-lock" in html
    # The first round still to play: our line on each game, a member's only.
    d = _ncaa_bracket(done_through="", night="r64")
    assert "our line School" in _render("ncaaHTML", d)
    assert "our line School" not in _render("ncaaHTML", gate.redact(d, "ncaa_race.json"))


def test_a_list_that_opens_ends_in_the_arrow_that_says_so():
    """Every fold on a race page but a club's own row in a table: the college conferences had the arrow; "Every other
    school with a chance (31)" and the Cup's "Group games left, at our price" read as plain words (29 December 2026)."""
    cfp, cup = _fixtures()
    seen = set()
    for fn, payload in (("cfpHTML", cfp), ("cupHTML", cup), ("ncaaHTML", _ncaa()), ("nflHTML", _nfl())):
        for names, said in re.findall(r'<details class="([^"]+)"[^>]*>\s*<summary[^>]*>(.*?)</summary>', _render(fn, payload), re.S):
            if names.split()[0] != "rc-team":
                assert '<i class="rc-caret" aria-hidden="true"></i>' in said, (fn, said)
                seen.add(names.split()[-1])
    assert seen == {"rc-conf", "rc-more", "rc-left"}, seen
    css = (WEB / "css" / "race.css").read_text()
    turned = next(line for line in css.splitlines() if "rotate(180deg)" in line)
    assert all(f".{name}[open]" in turned for name in seen), ("and it turns when the list is open", turned)


def test_a_cup_game_to_come_names_the_side_we_favour():
    """"Pacers 43% by 2.5 the other way", in red and on two lines of a phone, was "Knicks 57% by 2.5" (29 December 2026)."""
    cup = _fixtures()[1]
    said = re.findall(r'<span class="rc-game">[^·]+·\s*(\w+) at (\w+)\s*<b[^>]*>(\w+) ([^<]+)</b>\s*<small>by ([\d.]+)([^<]*)</small>',
                      _render("cupHTML", cup))
    want = {(g["opp"], home): (g["p"], g["margin"]) for home, left in cup["remaining"].items() for g in left if g["home"]}
    assert len(said) == len(want) > 10 and any(p < .5 for p, _m in want.values()), "some of them favour the road side"
    for away, home, club, chance, by, more in said:
        p, margin = want[(away, home)]
        assert club == (home if p >= .5 else away) and not more.strip(), (away, home, p, club, more)
        assert chance == ">99%" or int(chance.rstrip("%")) >= 50, (club, chance)
        assert abs(float(by) - abs(margin)) < .051, (by, margin)


def test_before_group_play_no_one_leads_the_cup():
    """At 0-0 the order is our rating's; the night before group play the
    page tagged a leader in every group and a wild-card holder anyway."""
    _, cup = _fixtures()
    for rows in cup["groups"].values():
        for r in rows:
            r.update(w=0, l=0, pd=0, pf=0)
    cup["played"] = 0
    html = _render("cupHTML", cup)
    assert "Group play has not started" in html
    assert "leads the group" not in html and "holds the wild card" not in html and "holds it today" not in html
    _, cup = _fixtures()
    assert "leads the group" in _render("cupHTML", cup), "once played, the leader is tagged"


# --- in a browser --------------------------------------------------------------------
def _browser():
    from playwright.sync_api import sync_playwright
    import rendercheck
    cfp, cup = _fixtures()
    nfl = _nfl()
    ncaa = _ncaa()
    srv, port = rendercheck._serve()
    got, errs = {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for sport, name, payload in (("cfb", "cfp_race.json", cfp), ("nba", "nba_cup.json", cup),
                                             ("nfl", "nfl_race.json", nfl), ("cbb", "ncaa_race.json", ncaa)):
                    for who in ("member", "free"):
                        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block",
                                                  is_mobile=True, has_touch=True)
                        page = ctx.new_page()
                        page.on("pageerror", lambda e: errs.append(str(e)))
                        page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                        page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                        body = json.dumps(payload if who == "member" else gate.redact(payload, name))

                        def ok(text, status=200):
                            return lambda r, *_: r.fulfill(status=status, content_type="application/json", body=text)
                        page.route(f"**/api/board/{name}", ok(body) if who == "member" else ok("{}", 402))
                        page.route(f"**/data/{name}", ok(body))
                        page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                        page.goto(f"http://127.0.0.1:{port}/index.html?sport={sport}#race", wait_until="load")
                        if sport == "nba":
                            # This fixture covers the Cup. After Dec 17 the
                            # playoffs tab opens first, so select the Cup as a reader would.
                            cup_tab = page.locator('[data-rc-mode="cup"]')
                            cup_tab.wait_for(state="visible")
                            if cup_tab.get_attribute("aria-selected") != "true":
                                cup_tab.click()
                        page.wait_for_timeout(2500)
                        got[(sport, who)] = page.evaluate("""() => ({
                            view: state.view, label: document.querySelector('.sb-race').textContent,
                            text: document.getElementById('race-body').innerText,
                            lock: !!document.querySelector('#race-body .member-lock'),
                            wide: document.documentElement.scrollWidth > window.innerWidth + 1})""")
                        ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got, errs


def nfl_swing():
    return bool(_nfl()["swing"])


def test_in_a_browser_both_pages_draw_at_a_phones_width():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    got, errs = _browser()
    assert not errs, errs
    for (sport, who), g in got.items():
        assert g["view"] == "race", (sport, who, g)
        assert g["label"] == {"cbb": "NCAA tournament"}.get(sport, "Playoff race")
        assert not g["wide"], f"{sport} {who}: the page scrolls sideways at 390px"
        assert g["lock"] == (who == "free"), (sport, who)
    assert "IF IT STARTED TODAY" in got[("cfb", "member")]["text"].upper()
    assert "THE GROUPS" in got[("nba", "free")]["text"].upper()
    assert "IF THE SEASON ENDED TODAY" in got[("nfl", "free")]["text"].upper()
    assert "THE GAMES THAT SWING IT" in got[("nfl", "member")]["text"].upper() or not nfl_swing()
    assert "IF THE SEASON ENDED TODAY" in got[("cbb", "free")]["text"].upper()
    assert "THE CONTENDERS" in got[("cbb", "member")]["text"].upper()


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
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
