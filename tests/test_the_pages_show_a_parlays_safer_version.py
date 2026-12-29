"""Under each two- and three-leg parlay the pages show the same players at easier numbers, how often that lands and what it
pays, and once the game is over whether it did (29 December 2026; engine/saferlines, js/report.js, js/bestparlays.js).

The owner sent the research they bet the Giants at Lions game with: less of the same men than our report asked for, and
six of its seven legs came in. What these hold:

  * the report's panel: every easier number at the book's price now, one the book took down said so, and the two chances
    drawn as bars of their own length beside what each pays; nothing where there is no safer version, or a man on it is out;
  * once the game is over: landed or missed, from what each man really did; a man who did not play comes off, a number not
    in yet says nothing, and so does a parlay left with fewer than two men;
  * what a safer version is, said once under a game's parlays, in the engine's own words; the copied report says each one;
  * the Parlays page: one line on each card until a tap opens it, open after a redraw, and a tap in it opens nothing else;
  * in a browser (QB_BROWSER_TESTS=1): no word cut, over another or too faint to read, on a 320 px phone in both looks.

    python3 tests/test_the_pages_show_a_parlays_safer_version.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gameparlays as GP                                # noqa: E402
from engine import saferlines as SL                                 # noqa: E402

REPORT = ROOT / "web" / "js" / "report.js"
MINUS = "−"
BEFORE = """
const window = {}, esc = (s) => String(s == null ? "" : s), escapeHtml = esc, escapeAttr = esc, slugify = esc, teamName = esc;
const playerAvatar = () => "", betMark = () => "", american = (o) => String(o), chanceRing = () => "", icon = (n) => `[${n}]`;
const team = (t) => ({ id: t, primary: "#224466" }), teamsForSport = () => ({}), teamMark = () => "";
"""


def _node(js, before=BEFORE):
    # On standard input: one argument holds 128 KB at most, and report.js alone is nearly that.
    out = subprocess.run([shutil.which("node") or "/opt/node22/bin/node", "-"], input=before + js, capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def _page(js):
    return _node(REPORT.read_text(encoding="utf-8") + "\n" + js)


def _fn(src, head, end="\n}\n"):
    at = src.index(head)
    return src[at:src.index(end, at) + len(end)]


def _safer(**x):
    return dict({"book": "DraftKings", "joint": 0.462, "dec": 1.98, "pays": "-102", "take": "+127", "moved": 1, "legs": [
        {"line": 3.5, "odds": -400, "p": 0.78, "moved": True, "pick": "Malik Nabers over 3.5 receptions"},
        {"line": 24.5, "odds": -200, "p": 0.6, "moved": False, "pick": "Jayden Daniels over 24.5 rushing yards"}]}, **x)


def _ticket(**x):
    leg = lambda who, market, line, odds: {"player": who, "team": "NYG", "market": market, "side": "OVER", "line": line,  # noqa: E731
                                           "odds": odds, "book": "DraftKings", "p": 0.65}
    return dict({"legs": [leg("Malik Nabers", "receptions", 4.5, -250), leg("Jayden Daniels", "rush_yds", 24.5, -200)],
                 "joint": 0.421, "independent": 0.421, "naive_words": "+110", "naive_dec": 2.1, "take_words": "+150",
                 "fair_words": "+138", "safer": _safer()}, **x)


def _game(**x):
    return dict({"away": "WAS", "home": "NYG", "threes": [], "twos": [_ticket()], "scorers": []}, **x)


def _panels(g, opts="{}"):
    html = _page(f"process.stdout.write(JSON.stringify(window.QBReport.gameTickets({json.dumps(g)}, 'nfl', {opts})));")
    return re.findall(r'<div class="gr-safer">.*?</div></div>', html, flags=re.S), html


def test_the_panel_says_each_number_its_price_and_both_chances():
    (panel,), html = _panels(_game())
    said = " ".join(re.sub(r"<[^>]+>", " ", panel).split())
    assert said == ("Safer version DraftKings Malik Nabers over 3.5 receptions -400 Jayden Daniels over 24.5 rushing yards -200 "
                    "Safer 46% to land pays -102 As posted 42% to land pays +110 Take the safer one at +127 or better"), said
    assert re.findall(r'<i style="width:(\d+)%">', panel) == ["46", "42"], "each bar is its own chance"
    assert [bool(c) for c in re.findall(r"<li( class=\"same\")?>", panel)] == [False, True], "a leg that kept its number is quiet"
    assert html.index('class="gr-parlay-legs"') < html.index('class="gr-safer"'), "under the parlay's own legs"
    # The book's price now; a number it no longer lists says so and claims no price.
    moved = _safer(); moved["legs"][0]["now"] = -455; moved["legs"][1]["gone"] = True
    (panel,), _ = _panels(_game(twos=[_ticket(safer=moved)]))
    assert "-455" in panel and "-400" not in panel and "not listed now" in panel and "-200" not in panel, panel
    # …and with one of them down it cannot be placed: it says so, and no payout or price to take is said of it.
    said = " ".join(re.sub(r"<[^>]+>", " ", panel).split())
    assert said.endswith("Safer 46% to land As posted 42% to land pays +110 The safer one can’t be placed now: DraftKings no longer lists all of it"), said
    # A price that moved and is still there: what the two multiply to now.
    dearer = _safer(pays_now="-113"); dearer["legs"][0]["now"] = -455
    (panel,), _ = _panels(_game(twos=[_ticket(safer=dearer)]))
    assert "pays -113" in panel and "pays -102" not in panel and "Take the safer one at +127 or better" in panel, panel
    (panel,), _ = _panels(_game(twos=[_ticket(safer=dearer)], kept=True))
    assert "pays -102" in panel and "-113" not in panel, panel
    # …and once its game starts, the prices it went up with.
    (panel,), _ = _panels(_game(twos=[_ticket(safer=moved)], kept=True))
    assert "-400" in panel and "-455" not in panel and "not listed now" not in panel and "or better" not in panel, panel
    # One kept from before it had a price to take: nothing is said of it.
    (panel,), _ = _panels(_game(twos=[_ticket(safer=_safer(take=None))]))
    assert "or better" not in panel and "46%" in panel, panel


def test_no_safer_version_no_panel_and_no_words_about_one():
    for none in ({}, None):
        panels, html = _panels(_game(twos=[_ticket(safer=none)]))
        assert panels == [] and "afer version" not in html, html[-400:]
    # A touchdown parlay never has one.
    assert "afer version" not in _panels(_game(twos=[], scorers=[_ticket(safer=None)]))[1]


def test_the_bar_and_the_number_round_as_the_engine_does():
    (panel,), _ = _panels(_game(twos=[_ticket(safer=_safer(joint=.467), joint=.417)]))
    assert 'style="width:47%"' in panel and "<b>47%</b>" in panel and "<b>42%</b>" in panel, panel
    assert SL.text(_safer(joint=.467))[0].startswith("Safer version, 47%:")


def test_a_man_ruled_out_takes_the_safer_version_with_him():
    """The card says "Don't bet this one as written: Malik Nabers is out", and the same man at an easier number stood under
    it at 46% with a price to take it at, until the book took his numbers down."""
    import test_a_ruled_out_leg_is_said_on_its_parlay as N
    g = _game(home="NYG", away="WAS", posted_at=N._at(0))
    draw = f"return R.gameTickets({json.dumps(g)}, 'nfl', {{}});"
    for who, shown in (("Malik Nabers", 0), ("Somebody Else", 1)):
        html = N._node(N._doc([N._up(who, "NYG", "Out", 20)]), draw)
        assert ("gr-parlay-out" in html, html.count('class="gr-safer"')) == (not shown, shown), (who, html[:900])
    bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    assert '${outs.length ? "" : bpSaferHTML(t)}' in _fn(bp, "function bpCardHTML(row, n, kind, sport) {"), "the Parlays page too"


def test_what_it_is_is_said_once_in_the_engines_own_words():
    _, html = _panels(_game(twos=[_ticket(), _ticket()], threes=[_ticket()]))
    assert html.count(SL.NOTE) == 1, "js/report.js SAFER_NOTE is engine/saferlines.NOTE, once a game"
    # How often it lands is no promise of money: the replay had both behind, at prices of our own making.
    assert "it did no better for money" in SL.NOTE and "both came out behind" in SL.NOTE and "worked out, not real" in SL.NOTE, SL.NOTE
    from test_a_parlay_has_a_safer_version import _built
    from engine import gamereport as GR
    b, x = _built()
    ctx = type("C", (), {"sport": "nfl", "result": b, "home": x["home"], "away": x["away"], "game": {"home": x["home"], "away": x["away"]}})()
    was, GR._game_parlays = GR._game_parlays, lambda c: x
    try:
        texts = [k.get("text") for k in GR.sec_parlays(ctx)["blocks"] if k.get("type") == "note"]
        assert texts.count(SL.NOTE) == 1, texts
        for k in ("threes", "twos"):
            x[k] = [dict(t, safer={}) for t in x[k]]
        assert SL.NOTE not in [k.get("text") for k in GR.sec_parlays(ctx)["blocks"]]
    finally:
        GR._game_parlays = was


def test_the_pages_card_and_the_copied_report_are_the_engines():
    t = _ticket()
    got = _page("const rep = { title: 'T', sections: [{ key: 'parlays', title: 'P', blocks: [{ type: 'parlays', items: %s }] }] };"
                "process.stdout.write(JSON.stringify(window.QBReport.toText(rep, '')));" % json.dumps([GP.card(t, 1, "two", "nfl")]))
    line = [x.strip() for x in got.split("\n") if "Safer version" in x]
    assert line == SL.text(SL.words(t)["safer"]), (line, SL.text(SL.words(t)["safer"]))
    # The page's own card (Report Picks draws from the board): the same version beside the same parlay.
    src = REPORT.read_text(encoding="utf-8")
    assert "ours: { joint: t.joint, pays: t.naive_words }" in _fn(src, "  function card(t, n, kind, sport) {", "\n  }\n")
    assert SL.words(t)["safer"]["ours"] == {"joint": t["joint"], "pays": t["naive_words"]}


def test_a_finished_game_says_whether_it_landed():
    src = REPORT.read_text(encoding="utf-8")
    fn = _fn(src, "  function saferEnd(s, bets, rs) {", "\n  }\n")
    bets = [{"side": "OVER"}, {"side": "UNDER"}, {"side": "OVER"}]
    legs = [{"line": 3.5, "pick": "A over 3.5"}, {"line": 60.5, "pick": "B under 60.5"}, {"line": 14.5, "pick": "C over 14.5"}]
    s = {"pays": "-102", "legs": legs}
    r = lambda *xs: [({"status": "void"} if x == "void" else {"status": "pending"} if x is None else {"status": "won", "actual": x}) for x in xs]  # noqa: E731
    say = lambda *xs: _node(fn + "process.stdout.write(JSON.stringify(saferEnd(%s, %s, %s)));" % (json.dumps(s), json.dumps(bets), json.dumps(r(*xs))))  # noqa: E731
    won = say(4, 58, 15)
    assert 'gr-safer-end won">[check]' in won and "landed</b> at -102: A over 3.5, B under 60.5, C over 14.5" in won, won
    lost = say(3, 61, 15)
    assert 'gr-safer-end lost">[cross]' in lost and "missed</b>: A over 3.5 (3), B under 60.5 (61)" in lost and "C over" not in lost, lost
    assert "missed</b>: A over 3.5 (0)" in say(0, 58, 15), "a man who played and did nothing has a number"
    off = say(4, "void", 15)
    assert "landed</b>: A over 3.5, C over 14.5<" in off, f"a man who did not play comes off, and the price of all three with him: {off}"
    assert say(4, "void", "void") == "" and say(4, None, 15) == "", "too few men, or a number not in yet"
    assert _node(fn + "process.stdout.write(JSON.stringify([saferEnd(null, [], []), saferEnd({}, [], [])]));") == ["", ""]
    # In the finished parlay's own card: under its legs, over how it was built.
    assert 'const more = `${saferEnd(t.safer, bets, x.legs || [])}<details class="st-tix-more">' in src


def test_the_parlays_page_keeps_it_to_one_line():
    bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    before = ("const escapeHtml = (s) => String(s == null ? '' : s);"
              "const MINUS = '−'; const bpPct = (p) => `${Math.round(100 * p)}%`;" + _fn(bp, "const bpOdds = ", "};\n")
              + _fn(bp, "function bpSaferHTML(t) {"))
    t = _ticket()
    got = _node("process.stdout.write(JSON.stringify([bpSaferHTML(%s), bpSaferHTML({}), bpSaferHTML({ safer: {} })]));" % json.dumps(t), before)
    assert f"<summary>Safer version: 46% to land, pays {MINUS}102</summary>" in got[0] and got[0].startswith('<details class="bp-safer">'), got[0]
    assert got[1:] == ["", ""], got[1:]
    said = " ".join(re.sub(r"<[^>]+>", " ", got[0]).split())
    assert f"Malik Nabers over 3.5 receptions {MINUS}400" in said and "all at DraftKings" in said, said
    assert "all at DraftKings. Take it at +127 or better. The parlay above lands 42% of the time and pays +110" in said, said
    # Shut, the line already says a number has gone; and what it pays is today's.
    gone = _safer(pays_now="-113"); gone["legs"][1]["gone"] = True
    a, b = _node("process.stdout.write(JSON.stringify([bpSaferHTML(%s), bpSaferHTML(%s)]));" % (
        json.dumps(_ticket(safer=gone)), json.dumps(_ticket(safer=_safer(pays_now="-113")))), before)
    assert "<summary>Safer version: 46% to land, not all listed now</summary>" in a and "or better" not in a, a
    assert f"<summary>Safer version: 46% to land, pays {MINUS}113</summary>" in b and "or better" in b, b
    card = _fn(bp, "function bpCardHTML(row, n, kind, sport) {")
    assert card.index("bpSaferHTML(t)") < card.index("bpWhyHTML(t, spares)") and card.index("class=\"bp-legs\"") < card.index("bpSaferHTML(t)")


# --- in a browser --------------------------------------------------------------------------------------------------
LOOK = """(root) => {
  const lum = (c) => { const f = c.map((v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
    return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true }); cv.canvas.width = cv.canvas.height = 1;
  const px = (css, under) => { cv.clearRect(0, 0, 1, 1); if (under) { cv.fillStyle = `rgb(${under})`; cv.fillRect(0, 0, 1, 1); }
    cv.fillStyle = css; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data]; };
  const ground = (el) => { const up = []; for (let e = el; e; e = e.parentElement) up.unshift(getComputedStyle(e).backgroundColor);
    return up.reduce((g, c) => px(c, g).slice(0, 3), [255, 255, 255]); };
  const out = { cut: [], faint: [], over: [], words: 0 }, boxes = [];
  root.querySelectorAll('.gr-safer, .bp-safer').forEach((p) => {
    const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) {
      const t = n.textContent.trim(); if (!t) continue;
      const r = document.createRange(); r.selectNodeContents(n);
      const el = n.parentElement, bg = ground(el), ink = px(getComputedStyle(el).color, bg).slice(0, 3);
      const a = lum(ink), b = lum(bg), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
      out.words++;
      if (k < 4.5) out.faint.push([t, +k.toFixed(2)]);
      const mine = [...r.getClientRects()].filter((q) => q.width && q.height);
      for (const q of mine) {
        if (q.right > innerWidth + .5 || q.left < 0 || q.right > p.getBoundingClientRect().right + .5) out.cut.push(t);
        for (const o of boxes) if (o.t !== t && q.left < o.q.right - 1 && o.q.left < q.right - 1 && q.top < o.q.bottom - 4 && o.q.top < q.bottom - 4) out.over.push([t, o.t]);
      }
      mine.forEach((q) => boxes.push({ t, q }));
    }
  });
  return out;
}"""


def test_in_a_browser_nothing_is_cut_or_faint_and_a_tap_opens_the_line():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    import test_sgpx_leaves_the_parlay_pages_at_its_first_start as T
    now = dt.datetime.now(dt.timezone.utc)
    b = T._board(now, now + dt.timedelta(hours=2))
    gone = _safer(pays="+1050"); gone["legs"][1]["gone"] = True
    for g in b["game_parlays"]["games"]:
        for k in ("twos", "threes"):
            for x in g.get(k) or []:
                x["safer"], x["naive_words"] = gone, "+1250"
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for theme in ("dark", "light"):
                    page = browser.new_context(viewport={"width": 320, "height": 700}, service_workers="block", is_mobile=True,
                                               has_touch=True, device_scale_factor=2).new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    base = f"http://127.0.0.1:{port}/"
                    page.route("**/*", T._routes(base, json.dumps(b)))
                    page.add_init_script(f"try {{ localStorage.setItem('ge-theme', '{theme}'); }} catch (e) {{}}")
                    page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="load")
                    page.wait_for_selector("#bestparlays-body .bp-card .bp-safer", state="attached", timeout=15000)
                    page.evaluate("document.fonts.ready.then(() => null)")
                    card = page.locator("#bestparlays-body [data-subgroup]:not([hidden]) .bp-card:has(.bp-safer)").first
                    assert card.locator(".bp-safer:not([open])").count() == 1, "one line until it is tapped"
                    card.locator(".bp-safer summary").tap()
                    card.locator(".bp-safer ul").tap()
                    page.wait_for_timeout(150)
                    assert card.locator(".bp-safer[open]").count() == 1 and card.locator(".bp-more-why[open]").count() == 0, \
                        "a tap in it opens nothing else on the card"
                    got = card.evaluate(LOOK)
                    assert got["words"] >= 6 and not (got["cut"] or got["over"] or got["faint"]), (theme, "the Parlays page", got)
                    page.evaluate("() => { document.querySelectorAll('.bp-card').forEach((c) => { c.dataset.old = 1; }); return renderBestParlays(); }")
                    page.locator(".bp-card:not([data-old]) .bp-safer[open]").first.wait_for(state="attached", timeout=8000)
                    # The report's panel, drawn by its own script on the same phone.
                    page.evaluate("loadReport().then(() => null)")
                    page.evaluate("""(g) => { const h = document.getElementById('bestparlays-body');
                      h.innerHTML = '<div class="card gr">' + QBReport.gameTickets(g, 'nfl', {}) + '</div>'; }""",
                                  _game(twos=[_ticket(safer=gone, naive_words="+1250")]))
                    page.wait_for_timeout(300)
                    got = page.locator("#bestparlays-body .gr").evaluate(LOOK)
                    assert got["words"] >= 9 and not (got["cut"] or got["over"] or got["faint"]), (theme, "the report", got)
                    if os.environ.get("QB_SHOT"):
                        page.locator("#bestparlays-body .gr").screenshot(path=os.environ["QB_SHOT"] + theme + ".png")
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
