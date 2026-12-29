"""The search box finds our own pages by the words people use for them (web/js/pagefind.js, 29 December 2026).

The box looked up players and teams only, so "parlays", "bankroll" or "cancel my subscription" answered "No NFL players
match". Every page of the side menu is in the list now, named by the menu's own button and opened by pressing it, with
the account, messages, the Pick of the Day and the simple view.

CONTROL: on the code before it every test fails (no such file, the box never asks for one). Broken by hand, a page
left out of the list, a page the menu hides offered anyway, and any one word of a sentence being enough each fail the
test that names them."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
FIND = WEB / "js" / "pagefind.js"
SIDE = HTML[HTML.index('id="sidebar"'):HTML.index("</aside>", HTML.index('id="sidebar"'))]
BUTTONS = {}
for m in re.finditer(r'<button[^>]*?data-(view|sport|subtab)="([^"]+)"[^>]*>(.*?)</button>', SIDE, re.S):
    BUTTONS[f"{m.group(1)}:{m.group(2)}"] = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>|<[^>]+>", " ", m.group(3), flags=re.S)).strip()


def _fn(name):
    at = APP.index(f"function {name}(")
    return APP[at:APP.index("\n}", at) + 2]


def _ask(queries, hidden=()):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = _fn("searchNorm") + _fn("moreSelector") + f"""
const B = {json.dumps(BUTTONS)}, HID = {json.dumps(list(hidden))};
const morePillLabel = (b) => b.name;
const document = {{ querySelector(sel) {{
  const m = /data-(view|sport|subtab)="([^"]+)"/.exec(sel), k = m[1] + ":" + m[2];
  return k in B ? {{ name: B[k], hidden: HID.includes(k) }} : null; }} }};
{FIND.read_text(encoding="utf-8")}
const out = {{}};
{json.dumps(queries)}.forEach((q) => {{ out[q] = pageHits(q).map((h) => h.ref); }});
console.log(JSON.stringify({{ out, refs: PGF_PAGES.map((p) => p[0]) }}));"""
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-600:]
    return json.loads(got.stdout)


def test_every_page_of_the_menu_is_found_by_its_own_name():
    refs = [r for r in BUTTONS if r != "view:players"]           # the search page itself
    assert len(refs) > 25
    got = _ask([BUTTONS[r] for r in refs])
    if got is None:
        return
    for r in refs:
        assert r in got["refs"], f"{r} is in the menu and not in the search"
        assert got["out"][BUTTONS[r]][:1] == [r], (BUTTONS[r], got["out"][BUTTONS[r]])
    # and nothing in the list points at a button the menu does not have
    assert not [r for r in got["refs"] if r[0] != "#" and r not in BUTTONS]


def test_the_words_people_use_open_the_page_they_mean():
    want = {"game reports": "view:reportpicks", "parlay": "view:bestparlays", "same game parlays": "view:bestparlays",
            "sgpx": "#reportpicks", "cancel my subscription": "#account", "log out": "#account", "password": "#account",
            "arbitrage": "view:scanner", "best odds": "view:scanner", "bankroll": "view:bankroll",
            "how did we do last night?": "sport:record", "did we win": "sport:record", "roi": "sport:record",
            "injury report": "view:injuries", "touchdown scorer": "view:longshots", "moneyline": "subtab:gamebets",
            "pick of the day": "#potd", "potd": "#potd", "super bowl": "view:futures", "bracket": "view:race",
            "scores": "view:live", "calculator": "view:tools", "contact": "sport:about", "bitcoin": "sport:crypto",
            "unsubscribe": "#account", "free trial": "#account", "discord": "view:feed", "hot players": "view:trending",
            "who is out tonight": "view:injuries", "kelly": "view:tools", "power rankings": "view:standings", "wind": "view:weather", "zenos picks": "view:zeno"}
    got = _ask(list(want))
    if got is None:
        return
    wrong = {q: got["out"][q] for q, r in want.items() if got["out"][q][:1] != [r]}
    assert not wrong, wrong


def test_a_name_is_left_to_the_players_and_a_hidden_page_is_not_offered():
    names = ["brock purdy", "rams", "josh allen", "mahomes", "de", "st", "the", "how do i", "jokic", "cam ward", "bo nix"]
    got = _ask(names)
    if got is None:
        return
    assert not {q: h for q, h in got["out"].items() if h}, got["out"]
    assert "view:weather" not in _ask(["weather"], hidden=["view:weather"])["out"]["weather"]


def test_the_box_asks_for_it_and_every_address_opens():
    at = APP.index("function renderTeamHits(")
    assert 'loadRoom("js/pagefind.js", "css/pagefind.css")' in APP[at:at + 700]
    views = json.loads(re.search(r"const VIEW_ORDER = (\[.*?\]);", APP, re.S).group(1))
    for ref in re.findall(r'\["#([a-z]+)"', FIND.read_text(encoding="utf-8")):
        assert ref in views, ref
    for f in ("web/sw.js", "engine/shrink.py"):
        text = (ROOT / f).read_text(encoding="utf-8")
        assert "js/pagefind.js" in text and "css/pagefind.css" in text, f


def test_an_emptied_box_takes_its_pages_with_it_and_a_row_presses_the_menus_button():
    """The rows found for the last word stood on over the players' list once the box was cleared (the checker, 29 December
    2026). A row for a page in the menu presses the menu's own button; one with none there goes to its address."""
    if not shutil.which("node"):
        return
    js = _fn("searchNorm") + _fn("moreSelector") + _fn("renderTeamHits") + """
const els = { "team-hits": { hidden: true, innerHTML: "", after(x) { els[x.id] = x; } } }, went = [], pressed = [];
const morePillLabel = (b) => b.name, escapeHtml = String, escapeAttr = String, teamSearchHits = () => [], location = {
  set hash(h) { went.push(h); } };
const document = { getElementById: (id) => els[id] || null, querySelector: (sel) => sel.includes("bestparlays")
    ? { name: "Parlays", hidden: false, click() { pressed.push(sel); } } : null,
  createElement: () => ({ hidden: false, innerHTML: "", addEventListener(k, f) { this.tap = f; } }) };
const state = { search: "" }; let asked = 0; const loadRoom = () => { asked += 1; return { then: (f) => f(true) }; };
""" + FIND.read_text(encoding="utf-8") + """
const out = []; renderTeamHits(); out.push(asked);
state.search = "parlays"; renderTeamHits(); out.push(els["page-hits"].hidden, els["page-hits"].innerHTML.includes("Parlays"));
const tap = (ref) => els["page-hits"].tap({ target: { closest: () => ({ dataset: { ref } }) } });
tap("view:bestparlays"); tap("#account");
state.search = ""; renderTeamHits(); out.push(els["page-hits"].hidden, els["page-hits"].innerHTML, pressed.length, went);
console.log(JSON.stringify(out));"""
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-600:]
    assert json.loads(got.stdout) == [0, False, True, True, "", 1, ["#account"]], got.stdout


def test_the_phones_menu_and_the_page_say_what_the_box_finds():
    """The phone's menu said "Search a player" over a box that now opens every page, and the page was headed "Player
    search, pull up form, game logs and the active prop". CONTROL: on the page before it, this fails."""
    menu = HTML[HTML.index('id="tb-search"'):]
    assert "Search players, teams and pages</button>" in menu[:menu.index("</button>") + 9]
    page = HTML[HTML.index('id="view-players"'):]
    assert "a player, a team or one of our pages" in page[:400]


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
