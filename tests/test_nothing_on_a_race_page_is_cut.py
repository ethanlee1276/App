"""No name on a race page is cut, on any screen, and no two columns run together.

29 December 2026: every league's race page was drawn in every state it has, on
ten screens from a small phone to a wide desktop, and read by a script for words
cut short. A laptop had most of them: the NFL's bracket with its results in it
said "Seahawk...", "SE... 41" and "Sea... 29" in the Super Bowl itself; the
NHL's said "Golden K..."; a small phone broke "Commanders" in two in its own
division, and an iPad said "28-6-3 - Metropoli...". What fits hangs on the
screen, the score beside the name and the name itself, so the bracket's names
are measured on the page (js/race.js rcFitNames): a name with no room loses the
star of a team you follow, is set a little smaller, then smaller again, then
gives way to the club's letters, and letters with no room lose the seed. The
tables around it are given the room by css/race.css.

Guarded here: the order of those steps, that each is undone when there is room
again, that nothing in a bracket is mid-change while it is measured (a reader
who asked for less movement has every change made a transition of a hundredth of
a millisecond, and a name measured in one still has its old size), and, in a
browser, every league's page with the longest names in the tightest places: no
word cut, none broken in the middle, no club's mark squeezed by its name.

And, the same day, words of two columns with next to nothing between them, found
by the same reading of 320 pages: on an iPad the NFL's divisions printed four
clubs with a tie as "2-2-15-4-1", and the NBA's bracket "EAST FINALSBEST OF
SEVEN"; on a folding phone the NBA's race was headed "PLAY-INCONF". A space is 3
to 4 pixels at these sizes: nothing in two cells of a line stands closer.
Nor does a line end between two seeds that meet: on a small phone the NBA Cup's
semifinal waited for the "Winner of 2 v" over a "3".

    python3 tests/test_nothing_on_a_race_page_is_cut.py
    QB_BROWSER_TESTS=1 python3 tests/test_nothing_on_a_race_page_is_cut.py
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

CSS = (ROOT / "web" / "css" / "race.css").read_text()
RACE = (ROOT / "web" / "js" / "race.js").read_text()


# --- the steps, one at a time ------------------------------------------------------
#: A tile whose name is 100 wide, 92 set smaller, 84 smaller again; its letters 30, or 28 when smaller; its seed 13, 11
#: when smaller; its star 17. `rcFitNames` reads only where its pieces end.
FIT = """
const STEPS = ["rc-bk-lean", "rc-bk-snug", "rc-bk-small", "rc-bk-short", "rc-bk-bare"];
function tile() {
  const on = new Set(), has = (c) => on.has(c);
  const side = { classList: { add: (...c) => c.forEach((x) => on.add(x)), remove: (...c) => c.forEach((x) => on.delete(x)) } };
  const wide = () => {
    const seed = has("rc-bk-bare") ? 0 : has("rc-bk-snug") ? 11 : 13, star = has("rc-bk-lean") ? 0 : 17;
    const name = has("rc-bk-short") ? 1 : has("rc-bk-small") ? 84 : has("rc-bk-snug") ? 92 : 100;
    const ab = has("rc-bk-short") ? (has("rc-bk-snug") ? 28 : 30) : 0;
    return [seed, seed + name, ab ? seed + ab : 0, star ? seed + name + star : 0];
  };
  const piece = (i) => ({ getBoundingClientRect: () => ({ right: wide()[i] }) });
  const b = { closest: () => side, children: [0, 1, 2, 3].map(piece), getBoundingClientRect: () => ({ right: tile.room }) };
  return { b, said: () => STEPS.filter(has).map((c) => c.slice(6)).join(" ") };
}
const two = [tile(), tile()], host = { querySelectorAll: () => two.map((t) => t.b) }, out = [];
for (const room of %s) { tile.room = room; rcFitNames(host); out.push(two.map((t) => t.said())); }
console.log(JSON.stringify(out));
"""


def _node(js):
    done = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-600:]
    return json.loads(done.stdout)


def test_a_name_gives_way_a_step_at_a_time_and_comes_back():
    rooms = [130, 129, 112, 102, 94, 28, 129, 130]
    got = _node(RACE + FIT % json.dumps(rooms))
    assert all(a == b for a, b in got), "both tiles are the same size"
    assert [a for a, _ in got] == [
        "",                                                  # the seed, the name and the star, with not a pixel over
        "lean",                                              # a team you follow loses its star first
        "lean snug",                                         # then its name is set smaller
        "lean snug small",                                   # and smaller again
        "lean snug small short",                             # then it is the club's letters
        "lean snug small short bare",                        # and in the tightest tile its letters alone
        "lean",                                              # with room again each step is undone
        ""], got


def test_a_cut_of_under_a_pixel_is_a_cut():
    """`scrollWidth` is a whole number: "Patriots" in a tile a third of a pixel too narrow read as fitting, and
    ended in dots."""
    assert [a for a, _ in _node(RACE + FIT % "[129.7, 130.2]")] == ["lean", ""]


def test_nothing_in_a_bracket_is_mid_change_while_it_is_measured():
    assert re.search(r"\.rc-bk, \.rc-bk \* \{ transition-property: none; \}", CSS)
    # each step is one the stylesheet knows, and the letters are drawn by the last but one
    for step in ("lean .rc-bk-star", "snug .rc-bk-nm", "small .rc-bk-nm", "bare .rc-bk-seed"):
        assert f".rc-bk-side.rc-bk-{step}" in CSS, step
    assert ".rc-bk-short .rc-bk-ab { display: inline; }" in CSS


# --- every league's page, in a browser ----------------------------------------------
#: The words a reader sees cut: text wider than the box that hides it, or one line of it in two pieces (an ellipsis can
#: bite by less than a pixel), or a word that ends one line and starts the next. And marks squeezed by a name.
CUT = r"""() => {
  const host = document.querySelector('#race-body'), out = [];
  const gone = (e) => { for (; e && e !== host; e = e.parentElement) { const s = getComputedStyle(e), up = e.parentElement;
      if (s.display === 'none' || s.visibility === 'hidden' || s.clipPath.includes('inset(50%)')) return true;
      if (up.tagName === 'DETAILS' && !up.open && e.tagName !== 'SUMMARY') return true; } return false; };
  const walk = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
  const stood = [], near = [];
  let words = 0;
  for (let n; (n = walk.nextNode());) {
    const word = n.nodeValue.trim().replace(/\s+/g, ' '), p = n.parentElement;
    if (!word || p.closest('.team-mark-wrap, svg') || gone(p)) continue;
    words += 1;
    const r = document.createRange(); r.selectNodeContents(n);
    const lines = [...r.getClientRects()].filter((q) => q.width > 1 && q.height > 1), pieces = lines.length;
    let cell = p;
    while (cell !== host && getComputedStyle(cell).display === 'inline') cell = cell.parentElement;
    lines.forEach((q) => stood.push({ word, cell, l: q.left, r: q.right, t: q.top, b: q.bottom }));
    let why = '';
    for (let e = p; e !== host && !why; e = e.parentElement) { const s = getComputedStyle(e);
      if (/hidden|clip/.test(s.overflowX) && s.display !== 'inline' && e.clientWidth > 2 && e.scrollWidth > e.clientWidth + 1) why = `${e.scrollWidth} in ${e.clientWidth}`; }
    if (!why && lines.some((q) => q.right > innerWidth + .5 || q.left < -.5)) why = 'off the screen';
    if (!why && pieces > 1 && getComputedStyle(p).whiteSpace === 'nowrap') why = 'under a pixel';
    if (!why && pieces > 1 && !/[\s\u00ad]/.test(word) && word.length > 3) why = 'broken in two';       // "Divi-sional" is broken at its own hyphen
    const pair = p.closest('.rc-bk') && /\w+\sv\s\w+/.exec(n.nodeValue);
    if (!why && pair) { r.setStart(n, pair.index); r.setEnd(n, pair.index + pair[0].length);
      if ([...r.getClientRects()].filter((q) => q.width > 1).length > 1) why = 'two seeds that meet on two lines'; }
    if (why) out.push(`${word}: ${why} (${p.className || p.parentElement.className})`);
  }
  const thin = [...host.querySelectorAll('.rc-who > .team-mark-wrap')].filter((m) => !gone(m) && Math.abs(m.getBoundingClientRect().width - parseFloat(getComputedStyle(m).height)) > 1)
    .map((m) => `${m.parentElement.textContent.trim().slice(0, 20)}: its mark is ${m.getBoundingClientRect().width.toFixed(1)} wide`);
  // Two words of two cells on one line, less than a space apart.
  stood.sort((x, y) => x.t - y.t);
  stood.forEach((x, i) => { for (let j = i + 1; j < stood.length && stood[j].t < x.b - 1; j += 1) { const y = stood[j];
      if (x.cell === y.cell || x.cell.contains(y.cell) || y.cell.contains(x.cell) || Math.min(x.b, y.b) - y.t < .5 * Math.min(x.b - x.t, y.b - y.t)) continue;
      const [a, b] = x.l < y.l ? [x, y] : [y, x];
      if (b.l - a.r < 3) near.push(`${a.word} | ${b.word}: ${(b.l - a.r).toFixed(1)} apart (${a.cell.className})`); } });
  return { words, cut: [...new Set(out)], near: [...new Set(near)], thin: [...new Set(thin)], wide: document.documentElement.scrollWidth > innerWidth + 1,
           names: [...host.querySelectorAll('.rc-bk-nm')].filter((e) => !gone(e)).map((e) => e.textContent) };
}"""

#: A folding phone's outer screen, a small phone, a phone, a window dragged narrow, three iPads upright, one on its side, two
#: laptops and a desktop. 600 and 834 since 29 December 2026: at 600 two records ran together, at 834 a division leader's own
#: line lost its last letter.
WIDTHS = (344, 360, 390, 600, 744, 820, 834, 1180, 1280, 1366, 1440)
LONGEST = {"nfl": ["WAS", "TB", "ARI", "SEA", "LAC", "MIA", "PIT", "NE", "CAR", "GB", "NYG", "TEN", "JAX", "CLE"],
           "nba": ["MIN", "POR", "CLE", "GSW", "MEM", "WAS", "MIL", "OKC", "PHX", "NOP"],
           "nhl": ["VGK", "TOR", "CBJ", "CAR", "CHI", "NSH", "DET", "TBL", "WSH", "MTL"]}


def _tight(sport, payload):
    """The page with clubs traded one for one, so its longest names are its favourite and stand first in its bracket."""
    ch = payload.get("chances") or {}
    seen = [max(ch, key=lambda t: ch[t].get("title") or 0)] if ch else []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and re.fullmatch(r"[A-Z]{2,3}", x) and x not in ("WC", "AFC", "NFC", "OT", "NBA", "NHL", "NFL"):
            if x not in seen:
                seen.append(x)
    walk((payload.get("bracket") or {}).get("super_bowl") or {})
    walk(payload.get("bracket") or {})
    walk(payload.get("today") or {})
    now = dict(zip(seen, LONGEST[sport]))
    spare = [a for a in now if a not in now.values()]
    for b in [b for b in now.values() if b not in now]:
        now[b] = spare.pop()
    assert sorted(now) == sorted(now.values()), "one for one"
    return json.loads(re.sub(r'"([A-Z]{2,3})"', lambda m: json.dumps(now.get(m[1], m[1])), json.dumps(payload)))


def _pages():
    """(what, league, file, the NBA page's half, payload), each league's race and each playoff under way."""
    import test_the_nba_and_nhl_playoff_races as season
    import test_the_nba_cup_bracket as cup
    import test_the_nfl_playoff_bracket as nfl
    import test_the_playoff_race_is_drawn_as_a_bracket as drawn
    import test_the_race_pages as pages
    race = {s: season._race(s)[0] for s in ("nba", "nhl")}
    football = _tight("nfl", pages._nfl())
    for clubs in football["standings"].values():                            # two of each four have a tie in every record
        for r in clubs[:2]:
            r.update(record="8-6-1", div="2-2-1", conf="5-4-1")
    for conf in football["today"].values():                                 # "9-4-1 · North leader", the longest line in the bracket
        for x in conf["seeds"]:
            if re.search("North|South", str(x.get("why"))):
                x["record"] = "9-4-1"
    return [("the NFL's race", "nfl", "nfl_race.json", "", football)] + [
        (f"the NFL's playoffs after {k} games", "nfl", "nfl_race.json", "", _tight("nfl", nfl._at(2025, k))) for k in (3, 6, 13)] + [
        ("the NBA's race", "nba", "nba_race.json", "playoffs", _tight("nba", race["nba"])),
        ("the NBA Cup's groups", "nba", "nba_cup.json", "cup", pages._fixtures()[1]),
        ("the NBA Cup's bracket", "nba", "nba_cup.json", "cup", cup._built()),
        ("the NHL's race", "nhl", "nhl_race.json", "", _tight("nhl", race["nhl"])),
        ("college basketball's race", "cbb", "ncaa_race.json", "", pages._ncaa()),
        ("the NCAA tournament", "cbb", "ncaa_race.json", "", pages._ncaa_bracket()),
        ("college football's race", "cfb", "cfp_race.json", "", pages._fixtures()[0]),
        ("college football's playoff", "cfb", "cfp_race.json", "", drawn._playoff_on())]


def _drawn():
    from playwright.sync_api import sync_playwright
    import rendercheck
    pages, got, errs = _pages(), {}, []
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for width in WIDTHS:
                    # Half the screens ask for less movement: the names are measured the same either way.
                    ctx = browser.new_context(viewport={"width": width, "height": {744: 1133, 820: 1180, 834: 1194}.get(width, 900)}, service_workers="block",
                                              reduced_motion="reduce" if WIDTHS.index(width) % 2 else "no-preference")
                    page, body = ctx.new_page(), {}
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.route(lambda u: not u.startswith(base), lambda r: r.abort())
                    page.route("**/api/**", lambda r, *_: r.fulfill(status=200, content_type="application/json", body="{}"))
                    for name in {p[2] for p in pages}:
                        for pat in (f"**/api/board/{name}", f"**/data/{name}"):
                            page.route(pat, lambda r, *_, n=name: r.fulfill(status=200, content_type="application/json", body=body.get(n, "{}")))
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                    on = None
                    for what, sport, name, half, payload in pages:
                        body[name] = json.dumps(payload)
                        if sport != on:
                            page.goto(f"{base}index.html?sport={sport}#race", wait_until="load")
                            page.wait_for_selector("#race-body > *", timeout=15000)
                            page.wait_for_function("() => typeof rcWire === 'function'", timeout=15000)      # js/race.js is in
                            on = sport
                        page.evaluate("""async (o) => { const s = settings(); s.teams = o.mine; if (o.half) state.raceNba = o.half;
                            await document.fonts.ready; await renderRace();
                            for (let i = 0; i < 2; i += 1) await new Promise((r) => requestAnimationFrame(r));
                            for (const a of document.getAnimations()) try { a.finish(); } catch (e) { /* one that never ends */ } }""",
                                      {"half": half, "mine": [f"nfl:{t}" for t in ("WAS", "TB")] + ["nba:MIN", "nba:BOS", "nhl:VGK"]})
                        got[(what, width)] = page.evaluate(CUT)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got, errs


def test_in_a_browser_no_name_on_any_race_page_is_cut_and_no_two_columns_run_together():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    got, errs = _drawn()
    assert not errs, errs
    assert len(got) == len(WIDTHS) * 12
    bad = {f"{what} at {width}px": g["cut"][:4] + g["near"][:4] + g["thin"][:2]
           for (what, width), g in got.items() if g["cut"] or g["near"] or g["thin"]}
    assert not bad, json.dumps(bad, indent=1)[:3000]
    for (what, width), g in got.items():
        assert g["words"] > 60, (what, width, g["words"], "the page was drawn")
        assert not g["wide"], f"{what} at {width}px: the page scrolls sideways"
    # On a laptop the longest name stands in full, whether or not the reader asked for less movement.
    for width in (1180, 1280, 1366, 1440):
        assert "Golden Knights" in got[("the NHL's race", width)]["names"], (width, got[("the NHL's race", width)]["names"])
        assert "Timberwolves" in got[("the NBA's race", width)]["names"], width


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
