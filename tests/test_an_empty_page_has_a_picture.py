"""A page with nothing on it yet carries a drawing of what will be there (web/js/emptyart.js, web/css/emptyart.css).

The owner, 28 December 2026: "We can use better graphics on that page. The site can use better graphics and animations".
On a quiet morning thirty-odd pages were one 22 px grey mark over a sentence, and nothing else. Every one of them passes
through app.js enhanceEmpties, so one late file draws them all: the league's own field with the lights coming on, three
parlay tickets, a play on a clipboard, a locker room, a podium. Held here:

  * every page has a drawing that is there, and each league its own field;
  * the picture's place is kept from the first paint, so nothing moves when the file comes in late, and on a wide screen
    it stands beside the words, never on them;
  * it moves once, when the page is opened, and is still when the board is drawn again; never for a reader who asked for
    less movement;
  * a panel that is one part of a full page (.es-part) keeps its small mark;
  * no words in a drawing, as they would be read out with the page's own.

Run directly: `python3 tests/test_an_empty_page_has_a_picture.py`
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WEB = ROOT / "web"
ART = (WEB / "js" / "emptyart.js").read_text(encoding="utf-8")
ART_CSS = (WEB / "css" / "emptyart.css").read_text(encoding="utf-8")
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")

#: A panel as app.js hands it over: its mark's box, and the classes it wears.
PANEL = """
const panel = (...classes) => { const box = { html: "small mark", firstElementChild: null,
    querySelector: () => (box.html.includes('class="ea"') ? {} : null),
    get innerHTML() { return box.html; },
    set innerHTML(h) { const on = new Set(); box.html = h; box.firstElementChild = { on, classList: { add: (c) => on.add(c) } }; } };
  return { box, querySelector: (s) => (s === ":scope > .es-icon" ? box : null), classList: { contains: (c) => classes.includes(c) } }; };
const moves = (p) => p.box.firstElementChild.on.has("ea-go");
"""


def _node(body, before=""):
    got = subprocess.run(["node", "-"], input=f"{before}\n{ART}\n{PANEL}\nconsole.log(JSON.stringify((() => {{ {body} }})()));",
                         capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-1500:]
    return json.loads(got.stdout)


def test_every_page_has_a_drawing_that_is_there():
    got = _node("""return { kinds: Object.keys(EA_PAGES), drawn: Object.keys(EA_REST), views: EA_OF,
      art: Object.fromEntries([...Object.keys(EA_REST), "field"].map((k) => [k, eaSVG(k, "nfl")])) };""")
    assert set(got["kinds"]) - {"field"} == set(got["drawn"]) - {"plug"}, "a drawing for every kind, and none that no page shows"
    page = (WEB / "index.html").read_text(encoding="utf-8")
    real = set(re.findall(r'id="view-([a-z]+)"', page))
    assert set(got["views"]) <= real, set(got["views"]) - real
    for kind, svg in got["art"].items():
        assert svg.startswith('<svg class="ea" viewBox="0 0 360 140" aria-hidden="true"') and svg.count("<svg") == 1, kind
        assert "<text" not in svg and "undefined" not in svg and "NaN" not in svg, kind
        styled = set(re.findall(r'class="([^"]+)"', svg)) - {"ea"}
        for c in {c for cs in styled for c in cs.split()}:
            assert re.search(rf"\.{c}[ ,]", ART_CSS) or c in ("ea-tower", "ea-west"), f"{kind}: {c} has no style"


def test_each_league_has_its_own_field_and_no_two_drawings_share_a_name():
    leagues = re.search(r"const SPORT_META = \{(.*?)\n\};", APP, re.S)[1]
    leagues = re.findall(r"^  (\w+): \{", leagues, re.M) + ["ufc"]
    assert {"nfl", "cfb", "nba", "cbb", "nhl", "mlb"} <= set(leagues), leagues
    got = _node(f"return {{ of: EA_SURFACE, art: {json.dumps(leagues)}.map((l) => eaSVG('field', l)) }};")
    assert set(got["of"]) == set(leagues), set(got["of"]) ^ set(leagues)
    kind = dict(zip(leagues, got["art"]))
    plain = {l: re.sub(r"ea-cone\d+", "ea-cone", a) for l, a in kind.items()}
    assert plain["nfl"] == plain["cfb"] and plain["nba"] == plain["cbb"] == plain["wnba"]
    assert len({plain[l] for l in ("nfl", "nba", "nhl", "mlb", "ufc")}) == 5, "five fields"
    ids = [i for a in got["art"] for i in re.findall(r'id="([^"]+)"', a)]
    assert len(ids) == len(set(ids)) == len(leagues), ids


def test_it_moves_once_for_a_page_and_is_still_when_the_board_is_drawn_again():
    got = _node("""
      const seen = [];
      const at = (hash, view) => { location.hash = hash; const p = panel(); emptyArt(p, view); seen.push([view, moves(p)]); return p; };
      at("#bestparlays", "bestparlays"); at("#bestparlays", "likely");       // one draw of the board draws two pages
      at("#bestparlays", "bestparlays"); at("#bestparlays", "likely");       // a minute later
      at("#live", "live"); at("#bestparlays", "bestparlays");                // the reader goes away, and comes back
      state.sport = "nhl"; at("#bestparlays", "bestparlays");                // and changes league
      const p = at("#live", "live"), was = p.box.html; emptyArt(p, "live");
      const part = panel("es-part"), out = panel("outage"), ufc = panel(); emptyArt(part, "game"); emptyArt(out, "live"); emptyArt(ufc, "ufc");
      return { seen, same: p.box.html === was, part: part.box.html, out: out.box.html.includes("ea-paper") && !out.box.html.includes("ea-lamp"), ufc: ufc.box.html.split("ea-f4").length };
    """, "const location = { hash: '' }, state = { sport: 'nba' };")
    assert [m for _v, m in got["seen"]] == [True, True, False, False, True, True, True, True], got["seen"]
    assert got["same"], "a panel that has its picture is not drawn again"
    assert got["part"] == "small mark", "one part of a full page"
    assert got["out"] and got["ufc"] == 9, "a feed that is out shows a plug; the fights' page is the octagon on any league"


def test_the_movement_is_short_ends_and_asks_first():
    quiet, moving = ART_CSS.split("@media (prefers-reduced-motion: no-preference) {")
    assert "animation" not in quiet and "infinite" not in ART_CSS
    rules = moving[:moving.index("\n}\n")]
    assert all(ln.strip().startswith(".ea-go ") for ln in rules.strip().splitlines()), "only on a page just opened"
    frames = moving[moving.index("\n}\n"):]
    props = set(re.findall(r"([a-z-]+):", frames))
    assert props == {"opacity", "transform", "stroke-dashoffset"}, props
    names = set(re.findall(r"animation: ([\w-]+)", rules))
    assert names == set(re.findall(r"@keyframes ([\w-]+)", frames)), "every movement is there, and none is spare"


def test_the_page_asks_for_it_after_the_first_paint():
    fade = (WEB / "js" / "washfade.js").read_text(encoding="utf-8")
    assert 'loadRoom("js/emptyart.js", "css/emptyart.css");' in fade
    assert "js/emptyart.js" not in (WEB / "index.html").read_text(encoding="utf-8"), "not part of a first visit"
    body = APP[APP.index("function enhanceEmpties("):]
    body = body[:body.index("\n}\n")]
    assert body.index("es-also") < body.index("if (window.emptyArt) emptyArt(es, key);") < body.index("EMPTY_DOOR_VIEWS.has(key)")
    for name, n in (("detail.js", 1), ("memes.js", 2), ("more.js", 1)):
        assert (WEB / "js" / name).read_text(encoding="utf-8").count('class="empty-slate es-part"') == n, name


def test_every_empty_panel_has_a_place_for_its_picture():
    # The race page's two panels had no mark at all, so they were the only pages with nothing drawn on them.
    seen = 0
    for path in sorted((WEB / "js").glob("*.js")):
        src = path.read_text(encoding="utf-8")
        for m in re.finditer(r'class="empty-slate[^"]*"[^>]*>\s*', src):
            seen += 1
            assert src.startswith('<div class="es-icon">', m.end()), f"{path.name}:{src[:m.start()].count(chr(10)) + 1}"
    assert seen >= 40, seen


# --- the pages, in a browser ----------------------------------------------------------
#: Where the panel's words and its picture's place are, and what is on it.
READ = """() => { const es = document.querySelector('.view.active .empty-slate'); if (!es) return null;
  const at = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top + scrollY, r.right, r.bottom + scrollY].map((x) => Math.round(x * 10) / 10); };
  const box = es.querySelector(':scope > .es-icon'), svg = es.querySelector('.ea');
  return { panel: at(es), place: at(box), words: [...es.children].filter((e) => e !== box && e.offsetParent).map(at), art: document.querySelectorAll('.view.active .ea').length,
    drawn: svg ? at(svg) : null, kind: svg ? [...new Set([...svg.querySelectorAll('[class]')].map((e) => e.getAttribute('class')))] : [],
    wide: document.documentElement.scrollWidth > innerWidth,
    moving: document.getAnimations().filter((a) => a.effect && a.effect.target && a.effect.target.closest && a.effect.target.closest('.ea')).map((a) => a.effect.getComputedTiming().endTime) }; }"""
#: A phone, the open Duo upright (the menu takes a third of it) and on its side, and a laptop: width, height, touch, less
#: movement asked for.
SCREENS = ((390, 844, True, False), (669, 825, True, True), (951, 560, True, False), (1280, 900, False, True))
#: page, something only its drawing has
PAGES = (("bestparlays", "ea-fan"), ("standings", "ea-num"), ("tonight", "ea-orange"))


def _pages():
    import rendercheck
    from playwright.sync_api import sync_playwright
    board = {"sport": "nba", "generated_from": "live", "date": "2026-12-23", "built_at": "2026-12-23T16:00:00Z", "games": [], "recommendations": [], "props": []}
    srv, port = rendercheck._serve()
    base, got, errs = f"http://127.0.0.1:{port}/", {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for w, h, touch, still in SCREENS:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=touch, has_touch=touch, service_workers="block",
                                              reduced_motion="reduce" if still else "no-preference")
                    ctx.add_init_script("try{for(const k of ['qb_intro_v1','qb-seen-intro'])localStorage.setItem(k,'1');localStorage.setItem('qb.tour','done');}catch(e){}")
                    page, held = ctx.new_page(), []
                    page.on("pageerror", lambda e: errs.append(str(e)))

                    def answer(route):
                        u = route.request.url
                        if not u.startswith(base):
                            return route.abort()
                        if "/js/emptyart.js" in u and not held:
                            return held.append(route)                    # the late file, as late as we like
                        if "/api/billing/status" in u:
                            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"paywall": False, "account_wall": False, "entitled": True}))
                        if u.split("?")[0].endswith("/nba.json"):
                            return route.fulfill(status=200, content_type="application/json", body=json.dumps(board))
                        if "/data/" in u or "/api/board/" in u:
                            return route.fulfill(status=404, content_type="application/json", body="{}")
                        if "/api/" in u:
                            return route.fulfill(status=200, content_type="application/json", body="{}")
                        return route.continue_()
                    page.route("**/*", answer)
                    page.goto(f"{base}index.html?sport=nba#{PAGES[0][0]}", wait_until="load")

                    def until(js, what):
                        for _ in range(150):
                            if page.evaluate(js):
                                return
                            page.wait_for_timeout(100)
                        raise AssertionError(f"{what} never came, {w}px")
                    until("!!document.querySelector('.view.active .empty-slate > .es-icon')", "the panel")
                    for _ in range(80):
                        if held:
                            break
                        page.wait_for_timeout(100)
                    assert held, "the file is never asked for"
                    page.evaluate("() => document.fonts.ready.then(() => 1)")
                    page.wait_for_timeout(400)
                    got[(w, "before")] = page.evaluate(READ)
                    held[0].continue_()
                    until("!!document.querySelector('.view.active .empty-slate .ea')", "the picture")
                    got[(w, PAGES[0][0])] = page.evaluate(READ)
                    for view, _mark in PAGES[1:]:
                        page.evaluate("(v) => { location.hash = v; }", view)
                        until(f"!!document.querySelector('#view-{view}.active .empty-slate > .es-icon')", view)
                        page.wait_for_timeout(300)
                        got[(w, view)] = page.evaluate(READ)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got, errs


def test_in_a_browser_the_picture_comes_in_late_and_nothing_moves():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    got, errs = _pages()
    assert not errs, errs
    for w, _h, _touch, still in SCREENS:
        before, after = got[(w, "before")], got[(w, PAGES[0][0])]
        assert before["art"] == 0 and after["art"] == 1, w
        for part in ("panel", "place", "words"):
            assert before[part] == after[part], f"{w}px: the {part} moved, {before[part]} to {after[part]}"
        for view, mark in PAGES:
            g = got[(w, view)]
            assert g["art"] == 1 and mark in g["kind"], (w, view, g["art"], g["kind"][:6])
            assert g["drawn"] == g["place"] and not g["wide"], (w, view, g["drawn"], g["place"])
            left, top, right, foot = g["place"]
            assert right - left >= 300 and foot - top >= 115, (w, view, g["place"])
            p = g["panel"]
            assert p[0] - .5 <= left and right <= p[2] + .5 and p[1] - .5 <= top and foot <= p[3] + .5, (w, view, p, g["place"])
            for x0, y0, x1, y1 in g["words"]:
                assert x0 >= right + 16 if w >= 860 else y0 >= foot, (w, view, "words on the picture", [x0, y0, x1, y1], g["place"])
            assert max(x1 for _x0, _y0, x1, _y1 in g["words"]) <= p[2] + .5 and p[2] - max(p[0], right if w >= 860 else 0) >= 250, (w, view)
            assert (g["moving"] == []) if still else (g["moving"] and max(g["moving"]) <= 1500), (w, view, g["moving"][:4])


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(fns)} tests passed.")
