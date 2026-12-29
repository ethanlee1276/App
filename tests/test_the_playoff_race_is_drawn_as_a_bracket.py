"""The playoff race drawn as a bracket (BRACKET1).

Ethan, 2026-11-17, over a screenshot of the NFL's seed lists: "the playoff
page should be layed out as a bracket and not this chart". The NFL's "If the
season ended today" and college football's "If it started today" are drawn
as brackets (js/race.js rcBkRoundsHTML, css/race.css): the rounds left to
right, each game level with the middle of the two that feed it, thin lines
between; the NFL's AFC on the left, the Super Bowl between, the NFC mirrored
on the right.

ONE SCREEN, WHATEVER THE SCREEN (RACE3, 2026-12-28; the owner: "Make the
playoff charts look better"). The two sides were one above the other on a
phone, each swiping sideways, so nobody saw the field at once. The bracket
"if the season ended today" now fits any screen whole (.rc-bk-fit): the AFC
on the left, the cup between, the NFC facing it, on a phone too, where a club
is its mark, its seed and its letters.

Guarded here: who meets whom (the NFL's 1 seed's bye, 4 v 5, 3 v 6, 2 v 7;
college's 8/9 to the 1 seed, 5/12 to the 4, 7/10 to the 2, 6/11 to the 3,
the 1 and 4 sides meeting in one semifinal); that the later rounds say who
meets whom in words, never a guessed winner; that a reader without a plan
sees the same bracket, and never one of our chances; that a side turns right
to left only inside a size where the whole bracket fits (a right-to-left
bracket in a narrow box overflows to the side no one can scroll to); that a
club reads "In" and wears a tick only when it is proved; and, in a browser,
that each game sits level with the middle of its two feeders, the page never
scrolls sideways, every round can be reached, and at a phone's width the
whole field is on the screen with no name cut.

    python3 tests/test_the_playoff_race_is_drawn_as_a_bracket.py
    QB_BROWSER_TESTS=1 python3 tests/test_the_playoff_race_is_drawn_as_a_bracket.py
"""

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import gate                                       # noqa: E402


class _Races:
    """The race pages' own fixtures and node render (tests/test_the_race_pages.py), loaded when first
    used: a sibling test module is not imported at module scope (test_doctor)."""
    def __getattr__(self, name):
        import test_the_race_pages
        return getattr(test_the_race_pages, name)


T = _Races()

CSS = (ROOT / "web" / "css" / "race.css").read_text()
RACE = (ROOT / "web" / "js" / "race.js").read_text()


#: Which side of the bracket each conference is drawn on (left, right; the title game in the centre).
SIDE = {"AFC": "l", "NFC": "r"}


def _section(html, cls):
    i = html.index(f'<section class="{cls}')
    return html[i:html.index("</section>", i)]


def _seeds(part):
    return [int(x) for x in re.findall(r'<span class="rc-bk-seed">(\d+)</span>', part)]


def _marks(part):
    return re.findall(r'data-mark="([^"]+)"', part)


def test_the_nfl_bracket_pairs_the_seeds_the_way_the_playoffs_do():
    d = T._nfl()
    html = T._render("nflHTML", d)
    for conf in ("AFC", "NFC"):
        part = _section(html, f"rc-bk-conf rc-bk-{SIDE[conf]}")
        # The Wild Card column: the 1 seed beside its bye, then 4 v 5, 3 v 6, 2 v 7; then the 1 seed at home.
        assert _seeds(part) == [1, 4, 5, 3, 6, 2, 7, 1], (conf, _seeds(part))
        by = {s["seed"]: s["team"] for s in d["today"][conf]["seeds"]}
        assert _marks(part) == [by[n] for n in (1, 4, 5, 3, 6, 2, 7, 1)], conf
        assert "Bye" in part and "Lowest seed left" in part and "Wild Card winner" in part
        assert f"{conf} title game" in part and "Divisional winner" in part
        assert ("rc-bk-mirror" in part) == (conf == "NFC"), conf
    sb = _section(html, 'rc-bk-c"')
    assert "AFC champion" in sb and "NFC champion" in sb
    assert html.index('class="rc-bk-conf rc-bk-l"') < html.index('class="rc-bk-c"') < html.index('class="rc-bk-conf rc-bk-r"')
    assert "The divisional round is reseeded" in html
    assert "Just outside in the AFC:" in html and "back of the 7 seed" in html


def test_the_reasons_ride_with_each_seed_and_a_free_reader_sees_the_same_bracket():
    d = T._nfl()
    html = T._render("nflHTML", d)
    one = d["today"]["AFC"]["seeds"][0]
    said = re.sub(r"<[^>]+>", "", html)     # the reason is a span of its own: a narrow bracket keeps the record alone
    assert f"{one['record']} · {one['why'].replace('AFC ', '')}" in said
    assert "AFC North leader" not in said, "the conference is the bracket's own heading"
    pub = T._render("nflHTML", gate.redact(d, "nfl_race.json"))
    a, b = (_section(x, "rc-bk-conf rc-bk-l") for x in (html, pub))
    assert a == b, "the bracket is the standings' fact: a member and a reader without a plan see the same one"


#: College football's two halves, as the semifinals are played (engine/cfprace SEMIS): the seeds in each, the first
#: round in the order its winners meet the two bye seeds, the better seed first; then the bye seeds themselves.
HALVES = {"l": [8, 9, 5, 12, 1, 4], "r": [7, 10, 6, 11, 2, 3]}


def test_the_college_bracket_feeds_each_bye_seed_its_own_first_round_game():
    cfp, _ = T._fixtures()
    html = T._render("cfpHTML", cfp)
    by = {s["seed"]: s["team"] for s in cfp["today"]["seeds"]}
    for side, words in (("l", ("8/9 winner", "5/12 winner", "1\u00a0v\u00a08/9 winner", "4\u00a0v\u00a05/12 winner")),
                        ("r", ("7/10 winner", "6/11 winner", "2\u00a0v\u00a07/10 winner", "3\u00a0v\u00a06/11 winner"))):
        part = _section(html, f"rc-bk-conf rc-bk-{side}")
        assert _seeds(part) == HALVES[side], (side, _seeds(part))
        assert _marks(part) == [by[n] for n in HALVES[side]]
        for w in words:
            assert w in part, w
        sf = part[part.index("Semifinals"):]
        assert sf.count('class="rc-bk-game"') == 1 and sf.index(words[2]) < sf.index(words[3])
    mid = _section(html, 'rc-bk-c"')
    assert "National title" in mid and mid.count("Semifinal winner") == 2 and "rc-cup-art" in mid
    assert html.index('class="rc-bk-conf rc-bk-l"') < html.index('class="rc-bk-c"') < html.index('class="rc-bk-conf rc-bk-r"')


def test_the_later_rounds_say_who_meets_whom_never_a_guessed_winner():
    d = T._nfl()
    html = T._render("nflHTML", d)
    for conf in ("AFC", "NFC"):
        part = _section(html, f"rc-bk-conf rc-bk-{SIDE[conf]}")
        later = part[part.index(f"{conf} title game"):]
        assert "data-mark" not in later, "no team is drawn into a round it has not reached"


def test_no_line_ends_between_two_seeds_that_meet():
    """On a phone the NBA's play-in could read "9 v" over "10 winner", and the Cup's semifinal waited for "Winner of 2 v"
    over a "3" (29 December 2026): the two seeds and the v between them are one word to the page, in every league."""
    import importlib
    season, nfl, cup, cfp = (importlib.import_module(f"test_the_{x}") for x in
                             ("nba_and_nhl_playoff_races", "nfl_playoff_bracket", "nba_cup_bracket", "cfp_bracket"))
    drawn = {s: season._render("seasonRaceHTML", s, season._race(s)[0]) for s in ("nba", "nhl")}
    drawn.update({"college football": T._render("cfpHTML", T._fixtures()[0]), "its playoff": cfp._render(cfp._built()),
                  "the NBA Cup": cup._render(cup._built()), "the NFL's playoffs": nfl._page(nfl._at(2025, 8, sims=200))})
    for league, html in drawn.items():
        open_ = [w for w in re.findall(r'rc-bk-tbd">.*?<b>(.*?)</b>', html) if re.search(r"\w[ \u00a0]v[ \u00a0]\w", w)]
        assert open_ and not [w for w in open_ if " v" in w or "v " in w], (league, open_)


def test_the_cup_s_knockouts_and_the_college_playoff_s_real_bracket_draw_the_same_way():
    """The NBA Cup's eight and college football's twelve, once named, on the same bracket: every league's
    playoff page reads alike (Ethan, 2026-11-17: "all sports match eachother where it can")."""
    import importlib
    cup_t = importlib.import_module("test_the_nba_cup_bracket")
    cup = cup_t._render(cup_t._built())
    east, west = _section(cup, "rc-bk-conf rc-bk-l"), _section(cup, "rc-bk-conf rc-bk-r")
    assert "rc-bk-mirror" in west and "rc-bk-mirror" not in east, "the West faces the East across the final"
    for half in (east, west):
        assert len(re.findall(r'class="rc-bk-game[ "]', half)) == 3 and "Winner of 1\u00a0v\u00a04" in half
    assert "East champion" in _section(cup, 'rc-bk-c"') and "rc-brk" not in cup
    cfp_t = importlib.import_module("test_the_cfp_bracket")
    cfp = cfp_t._render(cfp_t._built())
    for side, words in (("l", "Winner of 8\u00a0v\u00a09"), ("r", "Winner of 7\u00a0v\u00a010")):
        part = _section(cfp, f"rc-bk-conf rc-bk-{side}")
        assert _seeds(part) == HALVES[side], (side, _seeds(part))
        assert words in part and 'class="rc-bk-odds"' in part and "rc-brk" not in cfp
        assert part.index("First round") < part.index("Quarterfinals") < part.index("Semifinals")
    assert "National championship" in _section(cfp, 'rc-bk-c"')


def _render_following(fn, payload, teams):
    """The race page drawn for a reader who follows ``teams`` ("nfl:DET")."""
    import json
    import subprocess
    js = f"""
    const state = {{ sport: "nfl", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const teamMarkIn = (sp, t) => `<i data-mark="${{t}}"></i>`;
    const teamNameIn = (sp, t) => t;
    const plural = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`;
    const formatGameDate = (s) => s;
    const memberLockHTML = (t, b) => `<div class="card member-lock"><b>${{t}}</b><p>${{b}}</p></div>`;
    const settings = () => ({{ teams: {json.dumps(teams)} }});
    const isFavTeam = (abbr, sport) => settings().teams.includes(`${{sport || state.sport}}:${{abbr}}`);
    {RACE}
    console.log(JSON.stringify({fn}({json.dumps(payload)})));
    """
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_team_you_follow_is_lit_on_the_bracket_and_said_first():
    d = T._nfl()
    seeded = d["today"]["AFC"]["seeds"][2]["team"]
    hunted = d["today"]["AFC"]["hunt"][0]
    gone = next(t for t, v in sorted(d["settled"].items()) if v.get("out"))
    html = _render_following("nflHTML", d, [f"nfl:{seeded}", f"nfl:{hunted['team']}", f"nfl:{gone}"])
    mine = html[html.index('class="rc-card rc-mine"'):html.index("</ul>", html.index('class="rc-card rc-mine"'))]
    assert f"the AFC’s 3 seed if the season ended today" in mine
    assert "back of the AFC’s 7 seed" in mine or "level with the AFC’s 7 seed" in mine
    # A club that is out is said to be out, and nothing else: not how many games back it is.
    assert f"</b>: out of the race for certain</span>" in mine and "outside the race today" not in mine, mine
    assert "to make the playoffs" in mine, "a member sees each one's chance"
    afc = _section(html, "rc-bk-conf rc-bk-l")
    assert afc.count("rc-bk-mine") == 1 and "a team you follow" in afc, "the 3 seed is lit where it is drawn"
    free = _render_following("nflHTML", gate.redact(d, "nfl_race.json"), [f"nfl:{seeded}"])
    card = free[free.index('class="rc-card rc-mine"'):free.index("</ul>", free.index('class="rc-card rc-mine"'))]
    assert "the AFC’s 3 seed" in card and "to make the playoffs" not in card, "the chance is a member's"
    assert "rc-mine" not in T._render("nflHTML", d), "no teams followed, no card"


def _text(html):
    """What a reader reads: the tags, and the numbers inside them, gone."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_a_reader_without_a_plan_never_reads_one_of_our_chances():
    d = T._nfl()
    assert "%" in _text(T._render("nflHTML", d)), "the control: a member's page is full of them"
    free = T._render("nflHTML", gate.redact(d, "nfl_race.json"))
    assert "%" not in _text(free), "the page without a plan prints no chance of ours, anywhere"
    assert "Our chances are for members" in free


def test_only_a_proved_club_reads_in_and_wears_a_tick():
    """The owner, 2026-12-28: "We're showing teams have a 100% clinch chance when they actually don't". The word and
    the tick come from `settled`, what is proved over every way the games left can go, never from a chance."""
    d = T._nfl()
    club = d["today"]["AFC"]["seeds"][0]["team"]
    d["chances"][club].update(playoffs=0.999)
    d["settled"] = {}
    html = T._render("nflHTML", d)
    row = html[html.index(f'<details class="rc-team" data-rc-row="{club}"'):]
    row = row[:row.index("</summary>")]
    assert "&gt;99%" in row or ">99%" in row, row[-200:]
    assert "Clinched" not in row and ">In<" not in row and "rc-ck" not in _section(html, "rc-bk-conf rc-bk-l")
    assert "Where it stands" not in html, "nothing is settled: there are no lanes to draw"
    d["settled"] = {club: {"in": True}}
    d["chances"][club].update(playoffs=1.0)
    html = T._render("nflHTML", d)
    row = html[html.index(f'<details class="rc-team" data-rc-row="{club}"'):]
    row = row[:row.index("</summary>")]
    assert "Clinched" in row and ">In<" in row
    assert _section(html, "rc-bk-conf rc-bk-l").count("rc-ck") == 1, "one tick, where it is drawn in the first round"
    assert "Where it stands" in html and "1 of 7" in html
    free = T._render("nflHTML", gate.redact(d, "nfl_race.json"))
    assert "Where it stands" in free, "what is proved is a fact, and free"


def test_a_side_turns_right_to_left_only_where_the_whole_bracket_fits():
    # The NFC faced left to right on a phone while the two sides were stacked and swiped; now the whole field is on
    # the phone's screen and the NFC mirrors the AFC there too, but only inside the sizes that fit it whole: a
    # bracket still being played (its scores and sites) is wider than a phone and never turned there.
    code = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    turned = [m.start() for m in re.finditer(r"\.rc-bk-mirror \{ direction: rtl; \}", code)]
    # The NBA's play-in is two short columns a side: it fits every screen, so its West is turned at every width.
    turned = [i for i in turned if code[i - 10:i] != ".rc-bk-pi "]
    assert len(turned) == 2, turned
    wide = code.index("@container (min-width: 980px)")
    fit = code.index("@container (max-width: 979.98px)")
    assert wide < turned[0] < fit < turned[1]
    assert code[turned[1] - 11:turned[1]] == ".rc-bk-fit ", "under 980px only a bracket that fits is turned"
    assert ".rc-bk-side {" in CSS and "direction: ltr;" in CSS[CSS.index(".rc-bk-side {"):]
    # The lines are bars placed on the inline axis, so they turn with the mirror; never side borders,
    # which would stay put when the NFC turns.
    sect = CSS[CSS.index("/* A BRACKET, DRAWN AS ONE"):]
    assert "border-left" not in sect and "border-right" not in sect and "border-inline" not in sect
    assert "inset-inline-start" in sect and "inset-inline-end" in sect


#: The two class names race.css styles that no source line spells out, because
#: `rc-bk-${side}` builds them from SIDE above (AFC -> l, NFC -> r). Every other
#: class in the stylesheet must appear literally in something that renders.
RACE_CSS_BUILT_NAMES = ("rc-bk-l", "rc-bk-r")


def test_every_class_the_race_stylesheet_styles_is_one_something_renders():
    """Two rules in race.css outlived their elements: `.rc-side .rc-meta`, a
    meta line on a bracket side that ncSlotSide never wrote, and `.rc-conf-k`,
    a heading variant left behind when every caller settled on `.rc-conf-h`.
    Found by the nightly sweep on 2026-11-28; neither had a symptom, because
    dead CSS cannot report itself — it parses, it ships, and it waits to be
    re-used for something else and hand it rules nobody remembers writing.

    The lesson the stylesheets already taught twice (test_typography.py's
    balance check, whose list of files may not name files) applies to the
    other direction too, so this ENUMERATES: read every class back out of
    race.css and require that something under web/ actually emits it. The
    only names allowed to be absent are the ones built from a template, and
    they are named above with the expression that builds them — a list that
    stays short because a growing one means the check has stopped working.

    Source-level and store-free: a dead-rule claim that needed a browser or
    a built slate would pass on CI and rot on the laptop, or the reverse."""
    classes = sorted(set(m.group(1) for m in re.finditer(
        r"\.(-?[_a-zA-Z][\w-]*)", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S))))
    assert len(classes) > 60, "the class scan stopped reading the stylesheet"

    rendered = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in sorted((ROOT / "web").rglob("*"))
        if p.suffix in (".js", ".html") and "vendor" not in p.parts)
    assert "rcBkRoundsHTML" in rendered, "the renderers are not in the corpus"

    for cls in classes:
        if cls in RACE_CSS_BUILT_NAMES:
            continue
        # As a renderer would write it: the name ends where the attribute,
        # a space or an interpolation ends it (`class="rc-bk-game${...}"` is
        # the literal class with a template appending the next one). A bare
        # substring search would call `.rc-conf-h` live off `rc-conf-held`.
        assert re.search(r"[\"'`\s]" + re.escape(cls) + r"""[\"'`\s$]""", rendered), \
            (f".{cls} in race.css matches no element anything under web/ "
             f"renders — the rule is dead, so delete it or render it")

    for built in RACE_CSS_BUILT_NAMES:
        assert f".{built}" in CSS, f"{built} is allowed for a rule that is gone"
        stem = built.rsplit("-", 1)[0]
        assert stem + "-${" in rendered, \
            f"{built} is no longer built from a template; it needs no exemption"


# --- in a browser --------------------------------------------------------------------
GEOMETRY = """() => {
  const mid = (el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; };
  const cols = (sec) => [...sec.querySelectorAll('.rc-bk-col')].map((c) => [...c.querySelectorAll('.rc-bk-game')].map(mid));
  const box = (sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect();
    return [r.left, r.right]; };
  const secs = [...document.querySelectorAll('#race-body .rc-bk-conf')];
  const swipe = [...document.querySelectorAll('#race-body .rc-bk-scroll')].map((s) => {
    s.scrollLeft = 1e6;
    const last = [...s.querySelectorAll('.rc-bk-col')].pop().getBoundingClientRect();
    const r = s.getBoundingClientRect();
    const reach = last.right <= r.right + 1 && last.left >= r.left - 1;
    s.scrollLeft = 0;
    return reach;
  });
  const nfc = document.querySelector('.rc-bk-r .rc-bk-rounds');
  const nfcCols = nfc ? [...nfc.querySelectorAll('.rc-bk-col')].map((c) => c.getBoundingClientRect().left) : [];
  const seen = (el) => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 2 && s.clipPath === 'none'; };
  const cut = [...document.querySelectorAll('#race-body .rc-bk-fit .rc-bk-who b, #race-body .rc-bk-live .rc-bk-who b')].filter((b) => b.closest('.rc-bk-who') && seen(b.closest('.rc-bk-who'))
    && b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent);
  // A club reads "4 CAR" on both sides, never "CAR4" where the NFC is turned.
  const turned = [...document.querySelectorAll('#race-body .rc-bk-fit .rc-bk-who, #race-body .rc-bk-last .rc-bk-who')].filter((w) => seen(w)).filter((w) => {
    const n = w.querySelector('.rc-bk-seed'), t = [...w.querySelectorAll('.rc-bk-nm, .rc-bk-ab')].find(seen);
    return n && t && n.getBoundingClientRect().left > t.getBoundingClientRect().left; }).map((w) => w.textContent);
  // The last game's middle, the three parts top to bottom, and any note that runs past its game.
  const last = document.querySelector('#race-body .rc-bk-live .rc-bk-c .rc-bk-game');
  const tall = ['.rc-bk-l', '.rc-bk-c', '.rc-bk-r'].map((q) => { const e = document.querySelector('#race-body ' + q);
    const r = e && e.getBoundingClientRect(); return r ? [r.top, r.bottom] : null; });
  const notes = [...document.querySelectorAll('#race-body .rc-bk-note')].filter((n) => n.scrollWidth > n.clientWidth + 1
    || [...n.children].some((x) => x.getBoundingClientRect().right > n.getBoundingClientRect().right + 1)).map((n) => n.textContent);
  return {cols: secs.map(cols), fin: last && mid(last), tall, notes, swipe, wide: document.documentElement.scrollWidth > innerWidth + 1, cut, turned,
          dir: nfc ? getComputedStyle(nfc).direction : null, nfcCols, inner: innerWidth,
          afc: box('.rc-bk-l'), sb: box('.rc-bk-c'), nfcBox: box('.rc-bk-r')};
}"""


#: A small phone, a phone, an iPad upright, a laptop.
WIDTHS = (360, 390, 820, 1366)


def _playoff_on():
    """College football's playoff with its first round played, the twelve under names and letters as long as real ones."""
    import importlib
    cfp_t = importlib.import_module("test_the_cfp_bracket")
    s = {x["seed"]: x["team"] for x in cfp_t._built()["bracket"]["seeds"]}
    out = cfp_t._built([cfp_t._post(s[5], s[12], "2026-12-19", 44, 18), cfp_t._post(s[6], s[11], "2026-12-19", 24, 25),
                        cfp_t._post(s[7], s[10], "2026-12-19", 35, 33), cfp_t._post(s[8], s[9], "2026-12-18", 31, 21)],
                       today="2026-12-20")
    real = {1: ("UGA", "Georgia"), 2: ("UTAH", "Utah"), 3: ("ND", "Notre Dame"), 4: ("WAKE", "Wake Forest"), 5: ("TEX", "Texas"),
            6: ("TENN", "Tennessee"), 7: ("MIA", "Miami"), 8: ("BYU", "BYU"), 9: ("IU", "Indiana"), 10: ("TTU", "Texas Tech"),
            11: ("IOWA", "Iowa"), 12: ("BOIS", "Boise St")}
    text = json.dumps(out)
    for n, (code, _name) in real.items():
        text = text.replace(json.dumps(s[n]), json.dumps("@" + code))
    out = json.loads(text.replace('"@', '"'))
    for x in out["bracket"]["seeds"]:
        x["name"] = real[x["seed"]][1]
    for g, bowl in zip(out["bracket"]["quarterfinals"], ("Sugar Bowl", "Rose Bowl", "Cotton Bowl", "Orange Bowl")):
        g["bowl"] = bowl
    return out


def _nfl_playoffs_on():
    """The NFL's own bracket with eight of last season's thirteen playoff games played."""
    import importlib
    return importlib.import_module("test_the_nfl_playoff_bracket")._at(2025, 8, sims=1500)


def _browser():
    from playwright.sync_api import sync_playwright
    import rendercheck
    cfp, _ = T._fixtures()
    nfl = T._nfl()
    srv, port = rendercheck._serve()
    got, errs = {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for what, name, payload in (("nfl", "nfl_race.json", nfl), ("nfl on", "nfl_race.json", _nfl_playoffs_on()),
                                            ("cfb", "cfp_race.json", cfp),
                                            ("cfb on", "cfp_race.json", _playoff_on())):
                    sport = what.split()[0]
                    for width in WIDTHS:
                        # Still: the rounds rise into place as the page opens, and a round read halfway up is not level.
                        ctx = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block",
                                                  reduced_motion="reduce")
                        page = ctx.new_page()
                        page.on("pageerror", lambda e: errs.append(str(e)))
                        page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                        page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                        body = json.dumps(payload)

                        def ok(text):
                            return lambda r, *_: r.fulfill(status=200, content_type="application/json", body=text)
                        page.route(f"**/api/board/{name}", ok(body))
                        page.route(f"**/data/{name}", ok(body))
                        page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                        page.goto(f"http://127.0.0.1:{port}/index.html?sport={sport}#race", wait_until="load")
                        page.wait_for_selector("#race-body .rc-bk-game", timeout=15000)
                        got[(what, width)] = page.evaluate(GEOMETRY)
                        ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got, errs


def _level(a, b, c=None):
    want = a if c is None else (a + c) / 2
    return abs(b - want) <= 2.5


def test_in_a_browser_each_game_sits_level_with_its_feeders_and_every_round_can_be_reached():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    got, errs = _browser()
    assert not errs, errs
    for (sport, width), g in got.items():
        assert not g["wide"], f"{sport} at {width}px: the page scrolls sideways"
        assert all(g["swipe"]), f"{sport} at {width}px: a round no one can swipe to"
    for width in WIDTHS:
        for what in ("nfl", "nfl on"):
            for wc, div, title in got[(what, width)]["cols"]:
                assert len(wc) == 4 and len(div) == 2 and len(title) == 1
                assert _level(wc[0], div[0], wc[1]) and _level(wc[2], div[1], wc[3]), (what, width, wc, div)
                assert _level(div[0], title[0], div[1]), (what, width, div, title)
        # The NFL's playoffs with results in them: the Super Bowl between the two title games where the conferences face
        # each other, and under both, last, where they do not; no name or note cut, no side turned round.
        g = got[("nfl on", width)]
        afc, cup, nfc = g["tall"]
        if width >= 1000:
            assert g["dir"] == "rtl" and all(_level(c[2][0], g["fin"]) for c in g["cols"]), (width, g["fin"], g["cols"])
        else:
            assert afc[1] <= nfc[0] + 1 and nfc[1] <= cup[0] + 1, (width, g["tall"])
        assert not g["cut"] and not g["notes"] and not g["turned"], (width, g["cut"], g["notes"], g["turned"])
        # College football's two halves, before selection day and while it is being played: each first-round game
        # level with the bye seed's its winner goes to, no name and no note cut. The last game is level with the
        # middle of the two semifinals beside it, or, on a phone, between the two halves.
        for what in ("cfb", "cfb on"):
            g = got[(what, width)]
            assert len(g["cols"]) == 2, (what, width)
            for fr, qf, sf in g["cols"]:
                assert len(fr) == len(qf) == 2 and all(_level(a, b) for a, b in zip(fr, qf)), (what, width, fr, qf)
                assert _level(qf[0], sf[0], qf[1]), (what, width, qf, sf)
            top, mid, low = g["tall"]
            if width < 700:
                assert top[1] <= mid[0] + 1 and mid[1] <= low[0] + 1, (what, width, g["tall"])
            else:
                assert _level(g["cols"][0][2][0], g["fin"], g["cols"][1][2][0]), (what, width, g["fin"], g["cols"])
            assert not g["cut"] and not g["notes"], (what, width, g["cut"], g["notes"])
    # The whole field on one screen at every width: the AFC, the cup, the NFC facing it, no name cut.
    for width in WIDTHS:
        g = got[("nfl", width)]
        assert g["dir"] == "rtl" and g["nfcCols"] == sorted(g["nfcCols"], reverse=True), (width, "the NFC mirrors the AFC")
        assert g["afc"][1] <= g["sb"][0] + 1 and g["sb"][1] <= g["nfcBox"][0] + 1, (width, "AFC, Super Bowl, NFC")
        assert g["afc"][0] >= 0 and g["nfcBox"][1] <= g["inner"] + 1, (width, "the whole field is on the screen")
        assert not g["cut"] and not g["turned"], (width, g["cut"], g["turned"])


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
    print()
    print(f"{fails} failed" if fails else f"{ran} tests passed.")
    sys.exit(1 if fails else 0)
