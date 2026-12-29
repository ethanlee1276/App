"""Every word on a playoff page can be read, on the dark theme and on paper.

29 December 2026: every league's race page was drawn in both themes and each word measured against the pixels really
behind it. Of 6,122 words 866 were under 4.5:1 on the light theme, the bar contrast.py holds that theme to, and 552 on
the dark one. Three causes:

  * a team that is out, and a side that lost, faded as a whole to 55%, its words with it: a loser's score was 2.7:1 on
    paper and "11-6, Won the NFC North" 2.2:1, thirteen of the fourteen teams once the Super Bowl is played;
  * the gold of the page's shapes was also the gold of its words, and on paper it is 3.5:1 at best: the winner's score,
    "Won the East", "Racing", "WC", "First four out";
  * a small grey word stood on a club's colour, and a seed's number on a half-lit gold cell.

Now what is out goes quiet by colour alone: its tile drains, its mark goes grey, its words are the page's quiet ones.
Gold words wear the accent's gold, which each theme has fitted to its own ground.

    python3 tests/test_every_word_on_a_race_page_can_be_read.py
    QB_BROWSER_TESTS=1 python3 tests/test_every_word_on_a_race_page_can_be_read.py
"""

import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "web" / "css" / "race.css").read_text(), flags=re.S)
SITE = re.sub(r"/\*.*?\*/", "", (ROOT / "web" / "css" / "styles.css").read_text(), flags=re.S)
RACE = (ROOT / "web" / "js" / "race.js").read_text()
BAR = 4.5


def _token(name, theme):
    block = SITE[SITE.index(':root[data-theme="light"] {'):] if theme == "light" else SITE
    if theme == "dark":                                      # the value the page's last :root layer gives it
        block = block[:block.index(':root[data-theme="light"] {')]
    found = re.findall(r"--%s: ([^;]+);" % name, block)
    value = found[0] if theme == "light" else found[-1]
    if value.startswith("#"):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)) + (1.0,)
    return tuple(float(x) for x in re.findall(r"[\d.]+", value))


def _over(top, under, share=None):
    a = top[3] if share is None else share
    return tuple(t * a + u * (1 - a) for t, u in zip(top[:3], under[:3])) + (1.0,)


def _lum(c):
    lin = [v / 255 / 12.92 if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4 for v in c[:3]]
    return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


# --- the three causes -------------------------------------------------------------
def test_what_is_out_goes_quiet_by_colour_and_never_by_fading():
    quiet = re.search(r"([^{}]*\.rc-bk-lost[^{}]*)\{([^}]*--text: var\(--text-mute\)[^}]*)\}", CSS)
    assert quiet, "a loser's words are the page's quiet ones"
    for who in (".rc-row, .rc-tw-t).rc-gone", ".rc-team.rc-gone > summary", ".rc-bk-lost", ".rc-bub-far .rc-rg-t"):
        assert who in quiet[1], who
    for ink in ("--text", "--text-dim", "--good", "--bad"):
        assert f"{ink}: var(--text-mute);" in quiet[2], ink
    # what still fades is a mark, a bar's band or a light laid behind, never a box with words in it
    still = re.sub(r"@keyframes [^{]*\{(?:[^{}]*\{[^}]*\})*[^}]*\}", "", CSS)
    faded = [s.strip() for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", still)
             if re.search(r"(?<![-\w])opacity: (?!0;|1;|0\b(?!\.)|1\b(?!\.))", body) for s in re.split(r",\s*(?![^(]*\))", sel)]
    marks = (".team-mark-wrap", ".rc-bd-t", ".rc-outs-t", ".rc-span-b", "::before", "::after")
    assert faded and [s for s in faded if not s.endswith(marks)] == [], [s for s in faded if not s.endswith(marks)]


def test_a_quiet_tile_never_loses_its_colours():
    """Quiet points --text-dim at --text-mute, and a small word on a club's colour points --text-mute at --text-dim. A tile
    under both has neither: college basketball's "Next four out" printed in full ink on paper, as loud as who is in."""
    louder = [s.strip() for sel in re.findall(r"([^{}]+)\{[^{}]*--text-mute: var\(--text-dim\)", CSS) for s in re.split(r",\s*(?![^(]*\))", sel)]
    assert louder, "nothing is a step stronger on a club's colour"
    for sel in louder:
        for tile, quiet in ((".rc-bk-side", ".rc-bk-lost"), (".rc-bk-mine", ".rc-bk-lost"), (".rc-tw-t", ".rc-gone"), (".rc-rg-t", ".rc-bub-far *")):
            for after in re.findall(re.escape(tile) + r"(?![-\w])(?! \.)((?::not\([^)]*\))?)", sel):
                assert quiet in after, (tile, "quiet and louder at once", sel)


def test_a_gold_word_wears_the_gold_each_theme_has_for_words():
    assert not re.search(r"(?<![-\w])color: var\(--gold\)", CSS), "the gold of a shape"
    paper, card = _token("panel", "light"), _token("panel", "dark")
    assert _contrast(_token("gold", "light"), paper) < 3.5 < BAR < _contrast(_token("brand", "light"), paper)
    # "Won the East" on its own tint, and the lane's "Racing" on a fainter one
    # "take the NFC North", 13 px on a club's tile, was the button's gold: 4.44 to 1 on Kansas City's.
    assert ".rc-cl-won { color: var(--brand-2); }" in CSS
    tint = int(re.search(r"\.rc-st-gold \{ background: color-mix\(in oklab, var\(--brand\) (\d+)%, transparent\); color: var\(--brand-2\); \}", CSS)[1])
    for theme, ground in (("light", paper), ("dark", card)):
        assert _contrast(_token("brand-2", theme), _over(_token("brand", theme), ground, tint / 100)) >= BAR, theme


def test_the_light_is_measured_at_its_warmest_and_a_gold_word_on_the_bare_page_reads_there():
    # what the browser half paints behind every word is the light of the site's own sheet, 60 px down a 900 px window
    sheet = (ROOT / "web/css/styles.css").read_text()
    glows = re.findall(r"--amb-top: radial-gradient\(120% (\d+)% at 50% 0%, color-mix\(in oklab, var\(--amb-1\) (\d+)%, transparent\) 0%, "
                       r"color-mix\(in oklab, var\(--amb-1\) (\d+)%, transparent\) (\d+)%", sheet)
    assert len(glows) == 2, glows
    for theme, (deep, top, then, at) in zip(("dark", "light"), glows):
        down = 60 / (int(deep) / 100 * 900)
        there = int(top) - (int(top) - int(then)) * down / (int(at) / 100)
        assert there <= WARMEST[theme] < there + 1, (theme, round(there, 1))
    ground = _over(_token("gold", "light"), _token("bg", "light"), WARMEST["light"] / 100)
    assert _contrast(_token("brand", "light"), ground) < BAR <= _contrast(_token("brand-2", "light"), ground)
    for rule in (r"\.rc-bub-out > b \{ color: var\(--brand-2\); \}", r"\.rc-bub-cut span \{ color: var\(--brand-2\);"):
        assert re.search(rule, CSS), rule


def test_a_seeds_number_reads_on_every_shade_of_its_cell():
    ps = [i / 200 for i in range(1, 201)]
    js = ('const escapeHtml = String, state = {};\n' + RACE + f"\nconst out = {json.dumps(ps)}"
          ".map((p) => { const h = rcSeedsHTML([p, 0, 0, 0, 0, 0, 0]);"
          ' const m = h.match(/<i class="([^"]*)" style="--p:([\\d.]+)">(?:<b>(\\d+)<\\/b>)?/); return [m[1], +m[2], m[3]]; });'
          "\nconsole.log(JSON.stringify(out));")
    done = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-600:]
    cells = json.loads(done.stdout)
    shades = [c[1] for c in cells]
    assert shades == sorted(shades) and shades[-1] == 1 and all(c[2] for c in cells), "brighter as it is likelier, its number on it"
    assert re.search(r'\[data-theme="light"\] \.rc-seeds \{ --brand: var\(--gold\); --brand-ink: var\(--text\); \}', CSS)
    for theme in ("dark", "light"):
        text = _token("text", theme)
        gold, ink = (_token("brand", theme), _token("brand-ink", theme)) if theme == "dark" else (_token("gold", theme), text)
        cell = _over(_token("fill-tone", theme), _token("panel", theme))
        low = min((_contrast(ink if "rc-hi" in cls else text, _over(gold, cell, shade)), p) for p, (cls, shade, _) in zip(ps, cells))
        assert low[0] >= BAR, (theme, "at a chance of", low[1], round(low[0], 2))


# --- every league's page, in a browser ------------------------------------------------
#: The site's light behind the page (styles.css .ambient) is warmest at the top of the window, and a word is scrolled
#: through all of it. So each word is measured on the warmest it can stand on, just under the top bar: 60 px down a glow
#: 855 px deep is 16% gold on paper and 18% at night. It is the same picture every time, too: the window is made as tall
#: as the page for it, and how far the light had been stretched by then was a matter of luck (the same two words read
#: 4.41, 4.67 and 4.91 to 1 in three runs of 29 December 2026).
LIT = """(share) => { const st = document.createElement('style');
  st.textContent = `.ambient { background: color-mix(in oklab, var(--amb-1) ${share}%, transparent) !important; }`; document.head.append(st); }"""
WARMEST = {"light": 16, "dark": 18}
#: Each word: where it is, its colour with every fade above it, and what it is called.
WORDS = r"""() => {
  const host = document.querySelector('#race-body'), out = [];
  const gone = (e) => { for (; e && e !== host; e = e.parentElement) { const s = getComputedStyle(e), up = e.parentElement;
      if (s.display === 'none' || s.visibility === 'hidden' || s.clipPath.includes('inset(50%)')) return true;
      if (up.tagName === 'DETAILS' && !up.open && e.tagName !== 'SUMMARY') return true; } return false; };
  // the bars that float over the page, out of the picture
  document.querySelectorAll('body *').forEach((e) => { const s = getComputedStyle(e).position; if (s === 'fixed' || (s === 'sticky' && !host.contains(e))) e.style.visibility = 'hidden'; });
  const pen = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const rgb = (c) => { pen.clearRect(0, 0, 1, 1); pen.fillStyle = c; pen.fillRect(0, 0, 1, 1); return [...pen.getImageData(0, 0, 1, 1).data]; };
  const walk = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const p = n.parentElement;
    if (!n.nodeValue.trim() || p.closest('.team-mark-wrap, svg') || gone(p)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const q = [...r.getClientRects()].find((x) => x.width > 5 && x.height > 4);
    if (!q) continue;
    let fade = 1; for (let e = p; e; e = e.parentElement) fade *= +getComputedStyle(e).opacity;
    const c = rgb(getComputedStyle(p).color);
    out.push({ x: q.left + scrollX, y: q.top + scrollY, w: q.width, h: q.height, c: c.slice(0, 3), a: c[3] / 255 * fade,
               s: n.nodeValue.trim().slice(0, 28), k: p.className || p.parentElement.className });
  }
  const st = document.createElement('style'); st.id = 'see-through';
  st.textContent = '#race-body * { color: transparent !important; -webkit-text-fill-color: transparent !important; text-shadow: none !important; }';
  document.head.append(st);
  return out;
}"""
#: A box that has lost one of the page's colours for words.
LOST = """() => [...new Set([...document.querySelectorAll('#race-body *')].filter((e) => { const s = getComputedStyle(e);
  return ['--text', '--text-dim', '--text-mute', '--good', '--bad'].some((k) => !s.getPropertyValue(k).trim()); }).map((e) => String(e.className.baseVal ?? e.className)))]"""
#: The picture of the page without its words, and each word's worst spot on it.
WORST = r"""async ({ png, words }) => {
  document.querySelector('#see-through').remove();
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0)), img = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
  const cv = Object.assign(document.createElement('canvas'), { width: img.width, height: img.height }).getContext('2d', { willReadFrequently: true });
  cv.drawImage(img, 0, 0);
  const px = cv.getImageData(0, 0, img.width, img.height).data;
  const lum = (c) => { const [r, g, b] = c.map((v) => (v / 255 <= .04045 ? v / 255 / 12.92 : ((v / 255 + .055) / 1.055) ** 2.4)); return .2126 * r + .7152 * g + .0722 * b; };
  return words.map((t) => {
    let low = 99;
    for (let i = 0; i < 12; i += 1) for (let j = 0; j < 4; j += 1) {
      const x = Math.round(t.x + 2 + (t.w - 4) * i / 11), y = Math.round(t.y + 2 + (t.h - 4) * j / 3), at = 4 * (y * img.width + x);
      if (x < 0 || y < 0 || x >= img.width || y >= img.height) continue;
      const under = [px[at], px[at + 1], px[at + 2]], ink = t.c.map((v, k) => v * t.a + under[k] * (1 - t.a));
      const [hi, lo] = [lum(ink), lum(under)].sort((a, b) => b - a);
      low = Math.min(low, (hi + .05) / (lo + .05));
    }
    return [Math.round(low * 100) / 100, t.s, t.k];
  });
}"""


def _measured():
    from playwright.sync_api import sync_playwright
    import rendercheck
    import test_nothing_on_a_race_page_is_cut as cut
    pages, got, errs, lost = cut._pages(), {}, [], set()
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for theme, width in (("light", 1366), ("dark", 1366)):        # a laptop, where no column is put away
                    ctx = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block", reduced_motion="reduce")
                    page, body = ctx.new_page(), {}
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.route(lambda u: not u.startswith(base), lambda r: r.abort())
                    page.route("**/api/**", lambda r, *_: r.fulfill(status=200, content_type="application/json", body="{}"))
                    for name in {p[2] for p in pages}:
                        for pat in (f"**/api/board/{name}", f"**/data/{name}"):
                            page.route(pat, lambda r, *_, n=name: r.fulfill(status=200, content_type="application/json", body=body.get(n, "{}")))
                    page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');localStorage.setItem('ge-theme','%s');}catch(e){}" % theme)
                    on = None
                    for what, sport, name, half, payload in pages:
                        body[name] = json.dumps(payload)
                        if sport != on:
                            page.goto(f"{base}index.html?sport={sport}#race", wait_until="load")
                            page.wait_for_selector("#race-body > *", timeout=15000)
                            page.wait_for_function("() => typeof rcSeedsHTML === 'function'", timeout=15000)      # js/race.js is in
                            assert page.evaluate("document.documentElement.dataset.theme || 'dark'") == theme
                            page.evaluate(LIT, WARMEST[theme])
                            on = sport
                        page.evaluate("""async (o) => { const s = settings(); s.teams = o.mine; if (o.half) state.raceNba = o.half;
                            document.querySelectorAll('.a2hs, #tour-overlay').forEach((e) => e.remove());
                            await document.fonts.ready; await renderRace();
                            for (let i = 0; i < 2; i += 1) await new Promise((r) => requestAnimationFrame(r)); }""",
                                      {"half": half, "mine": {"nfl": ["nfl:WAS", "nfl:SEA"], "nba": ["nba:MIN", "nba:ORL"], "nhl": ["nhl:VGK"]}.get(sport, [])})
                        lost.update((what, theme, k) for k in page.evaluate(LOST))
                        # The window as tall as the page, then an ordinary picture: full_page=True makes the window one pixel for a
                        # moment, and now and then the picture is of the page before it has settled again.
                        page.set_viewport_size({"width": width, "height": page.evaluate("document.documentElement.scrollHeight")})
                        page.evaluate("async () => { for (let i = 0; i < 2; i += 1) await new Promise((r) => requestAnimationFrame(r)); }")
                        words = page.evaluate(WORDS)
                        png = base64.b64encode(page.screenshot()).decode()
                        page.set_viewport_size({"width": width, "height": 900})
                        got[(what, theme, width)] = page.evaluate(WORST, {"png": png, "words": words})
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return got, errs, lost


def test_in_a_browser_every_word_can_be_read_in_both_themes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    got, errs, lost = _measured()
    assert not errs, errs[:3]
    assert not lost, ("a box whose colours point at each other has none", sorted(lost)[:5])
    assert len(got) == 2 * 12 and all(len(v) > 60 for v in got.values()), {k: len(v) for k, v in got.items() if len(v) <= 60}
    faint = {}
    for (what, theme, width), words in got.items():
        for ratio, word, cls in words:
            # the star of a team you follow is a shape: 3:1 is a shape's bar
            if ratio < (3 if "rc-bk-star" in cls else BAR):
                faint.setdefault(f"{what}, {theme} at {width}px", []).append(f"{word!r} {ratio}:1 ({cls})")
    assert not faint, json.dumps({k: [len(v)] + sorted(v, key=lambda x: float(re.search(r" ([\d.]+):1", x)[1]))[:4] for k, v in faint.items()}, indent=1)


if __name__ == "__main__":
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items(), key=lambda kv: getattr(kv[1], "__code__", None) and kv[1].__code__.co_firstlineno or 0)
             if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:  # noqa: BLE001 (each test reports its own fault)
            fails += 1
            print(f"  FAIL {name}: {e!r}")
    print(f"\n{fails} failed" if fails else f"\n{len(tests)} tests passed.")
    sys.exit(1 if fails else 0)
