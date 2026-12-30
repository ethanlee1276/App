"""The arena stands behind the title of the proof and pick pages, and takes no room there.

Audit 2026-09-30, brand (roadmap #51): the renders were on the home cards, the hero and the game page, and the Record,
Live, Edge and Most Likely were the plainest pages; the share card did not carry one either.

29 December 2026. As a strip above the title the render put the Picks switch 76px lower on Most Likely than on the three
pages it leads to, and the "Back to Most Likely" line put it another 44px lower on every page reached with the switch
itself: the row under the finger jumped at every tap. The arena is behind the title now, faint (its file is), on all of
them, a tap on the switch is a tab like any other, and a table with no scroll bar keeps no room for one (every table
the site wraps stood 15px short of the cards beside it on a computer).

    QB_BROWSER_TESTS=1 python3 tests/test_the_venue_heads_the_proof_pages.py
"""

import os
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text()
CSS = (ROOT / "web" / "css" / "styles.css").read_text()
HTML = (ROOT / "web" / "index.html").read_text()
CARD = (ROOT / "web" / "og-card.html").read_text()


def _fn(name):
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\n}\n", i) + 2]


def _leagues():
    """Every league with a crest in the sport bar, and the family of its render."""
    i = APP.index("const VENUE_FAMILY = {")
    return dict(re.findall(r'(\w+): "(\w+)"', APP[i:APP.index("};", i)]))


def test_an_arena_stands_behind_each_proof_and_pick_page_once():
    assert 'const VENUE_BAND_VIEWS = ["record", "live", "edge", ...PICKS_PAGES];' in APP
    assert 'const PICKS_PAGES = ["likely", "reportpicks", "bestparlays", "props"];' in APP
    body = _fn("paintVenueBands")
    assert 'sec.querySelector(":scope > .venue-band")' in body, "once per page"
    assert 'aria-hidden="true"' in body and 'loading="lazy"' in body, "decorative and lazy"
    assert 'img.setAttribute("src", src)' in body, "a league switch swaps the picture"
    assert "if (band) band.remove();" in body, "a league with no render shows none"
    assert "paintVenueBands();" in _fn("enhanceSectionSubs")
    src = _fn("venueBandSrc")
    assert 'sport === "ufc" ? "octagon" : VENUE_FAMILY[sport]' in src and '`img/venues/backdrop/${fam}${phone ? "@phone" : ""}.webp?v=${VENUE_BAND_V}`' in src


def test_the_picture_is_of_the_league_the_page_is_on():
    """The owner, 30 December 2026: "they need to match the sport that ur on, like in this photo it's showing a
    basketball court on CFB". The Record's own row said CFB; the bar's league was the NBA."""
    import shutil
    import subprocess
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    i = APP.index("const VENUE_FAMILY = {")
    code = (APP[i:APP.index("};", i) + 2] + _fn("venueBandSport") + """
let _recordScope = "cfb", _liveChip = "nhl"; const state = { sport: "nba" };
const now = () => ["record", "live", "likely"].map((v) => venueBandSport(v)).join(), out = [now()];
_recordScope = "all"; _liveChip = "all"; out.push(now()); _recordScope = null; out.push(now());
_recordScope = "ufc"; _liveChip = "ufc"; out.push(now()); console.log(out.join(" "));""")
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert out.stdout.split() == ["cfb,nhl,nba", "nba,nba,nba", "nba,nba,nba", "ufc,ufc,nba"], out.stdout + out.stderr[-400:]
    record = (ROOT / "web" / "js" / "record.js").read_text()
    # Both are set before app.js first starts the page: asked for sooner, Live's stopped every page from opening.
    assert max(APP.index("let _recordScope = "), APP.index("let _liveChip = ")) < APP.index("function paintVenueBands("), "read before it is set"
    assert "_recordScope = b.dataset.scope;\n      paintVenueBands();" in record, "a tap on a league changes the picture"


def test_every_league_has_a_backdrop_that_is_small_and_faint_in_the_file():
    fams = _leagues()
    assert {"nfl", "cfb", "mlb", "nba", "wnba", "cbb", "nhl"} <= set(fams), fams
    for fam in sorted(set(fams.values()) | {"octagon"}):
      for tail, size in (("", (1536, 363)), ("@phone", (1170, 780))):
        f = ROOT / "web" / "img" / "venues" / "backdrop" / f"{fam}{tail}.webp"
        raw = f.read_bytes()
        # As many pixels as a phone's screen draws (390 x 260 at 3): from 1100 x 260 it was a blur there.
        assert tuple(int.from_bytes(raw[i:i + 3], "little") + 1 for i in (24, 27)) == size, f"{fam}{tail}"
        assert raw[:4] == b"RIFF" and raw[8:16] == b"WEBPVP8X", f"{fam}: an extended WebP"
        assert raw[20] & 0x10, f"{fam}: the fade and the faintness are its own, so a phone blends nothing"
        assert len(raw) <= 150_000, f"{fam}: {len(raw)} bytes for a picture nobody reads"
    tool = (ROOT / "tools" / "venue_backdrop.py").read_text()
    assert "STRENGTH = .18" in tool, "the strongest that keeps every line of text over it readable (measured there)"


def test_the_arena_takes_no_room_and_stays_out_of_the_light_theme():
    body = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    rule = re.search(r"\n\.venue-band \{([^}]*)\}", body).group(1)
    assert "position: absolute;" in rule and "z-index: -1;" in rule and "pointer-events: none;" in rule, rule
    assert "margin" not in rule, "nothing under it moves for it"
    assert ".view:has(> .venue-band) { position: relative; }" in body
    assert ':root[data-theme="light"] .venue-band { display: none; }' in body
    assert ".venue-band::after" not in body, "the fade is in the file"
    # a phone's stadium card leads with its prices (roadmap #51)
    m = re.search(r"@media \(max-width: 760px\) \{\s*\.game-card \.game-info \{(.*?)\n\}", body, re.S)
    assert m and ".game-card .game-info > .gc-mkts { order: -1;" in m.group(1)


PAGES = ["likely", "reportpicks", "bestparlays", "props"]
WHERE = """() => { const v = document.querySelector('.view.active'), sw = v.querySelector('.picks-switch'),
  b = v.querySelector(':scope > .venue-band'), im = b && b.querySelector('img');
  return { id: v.id, top: Math.round(sw.getBoundingClientRect().top + scrollY), back: !!v.querySelector('.way-back'),
           art: !!(im && im.complete && im.naturalWidth), shown: !!(b && b.getClientRects().length) }; }"""


def test_the_picks_switch_stands_still_from_page_to_page():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    home = f"http://127.0.0.1:{port}/"
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                for w, h, phone in ((390, 844, True), (1280, 900, False)):
                    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone,
                                              service_workers="block", reduced_motion="reduce", color_scheme="dark")
                    ctx.add_init_script("localStorage.setItem('qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done');")
                    page = ctx.new_page()
                    page.route(lambda u: not u.startswith(home), lambda r: r.abort())
                    page.goto(home + "index.html?sport=nba#likely", wait_until="load")
                    page.wait_for_timeout(1500)
                    got = []
                    for v in PAGES + ["likely"]:
                        if v != "likely" or got:
                            page.evaluate("(v) => document.querySelector(`.view.active [data-picks-go=${v}]`).click()", v)
                            page.wait_for_timeout(900)
                        got.append(page.evaluate(WHERE))
                    assert [g["id"] for g in got] == [f"view-{v}" for v in PAGES + ["likely"]], got
                    assert len({g["top"] for g in got}) == 1, f"the switch moves under the finger at {w}px: {got}"
                    assert not any(g["back"] for g in got), "the switch is its own way back"
                    assert all(g["art"] and g["shown"] for g in got), f"the arena on every one of them: {got}"
                    # Back is still the page before
                    page.go_back()
                    page.wait_for_timeout(500)
                    assert page.evaluate("document.querySelector('.view.active').id") == "view-props"
                    # and in the light theme the page is plain
                    page.evaluate("document.documentElement.dataset.theme = 'light'")
                    assert not page.evaluate(WHERE)["shown"], "no picture in the light theme"
                    if not phone:
                        wide = page.evaluate("""() => { const d = document.createElement('div'); d.innerHTML =
                          '<table class="agate"><tr><td>a</td></tr></table>';
                          const v = document.querySelector('.view.active'); v.appendChild(d); wrapTables(d);
                          return [d.clientWidth, d.firstElementChild.clientWidth]; }""")
                        assert wide[0] == wide[1], f"a table is as wide as the card beside it: {wide}"
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_the_share_card_carries_the_render_under_a_new_name():
    assert "img/venues/variants/football-gold.webp" in CARD
    assert HTML.count('content="https://qellysbook.com/og-card-v3.png"') == 2
    assert 'og-card-v3.png' in (ROOT / "tools" / "ogcard.py").read_text()
    assert 'og-card-v3.png' in (ROOT / "engine" / "routes.py").read_text()
    head = (ROOT / "web" / "og-card-v3.png").read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", head[16:24]) == (1200, 630)
    # The old name stays served: links already shared still unfurl.
    assert (ROOT / "web" / "og-card-v2.png").exists()


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); ran += 1; print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1; print(f"  FAIL {name}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
