"""The open iPhone Duo on its side holds its two panes (14 December 2026).

The owner, three screenshots from their open iPhone Duo on its side, a live Spurs-Celtics game opened beside the NBA board:
"fix how glitch this view is". At 1000 x 703 with the App Store app's strip beside the clock (80px on the right),
measured with the board on the left and the game on the right (styles.css "LIST BESIDE DETAIL", app.js paneSplit):

  * the list pane could be dragged sideways: the slate's strip reached 8px past its left edge (the desktop's bleed into
    the gutter), the Live list's game cards were the desktop's two-column rows, 580px in a 364px pane, and the Edge
    page's four figures stood four across with "Suggested exposure" running out of it; an iPhone lets such a box be
    dragged and spring back, so the column jumped under the finger;
  * the slate's live card wore the desktop's 380px minimum and its totals were cut at the pane's edge; the board's
    four doors kept a desktop's arrow over their names; the Pick of the Day's heading split into two columns; a pick
    card's name and bet stood a word a line in 130px beside its price;
  * the game's pane, its bar of the score, the chat bar and the top bar's last buttons ran on under the clock: the
    strip's rules were a phone's, under 761px;
  * the game chat's 360px bar lay across two thirds of the game's pane, over the plays (and once a button, at the
    pane's foot it still covered two thirds of the court's Full screen button on the game's first view);
  * scrolling the game, its row of tabs went up under the bar of the score while the bar still showed none, only the
    row's foot peeking out: the bar's two watchers drew their lines 84px and 96px down the SCREEN, and the pane's top
    is 113px down.

These hold: the list pane is a phone's width in everything it holds, and neither pane scrolls sideways; the page
stops at the strip; the chat beside a list is its button, at the empty end of the league row, over nothing that can
be tapped; and the bar's watchers draw their lines from the pane.

Run directly: `python3 tests/test_the_open_duo_holds_its_two_panes.py` (QB_BROWSER_TESTS=1 for the browser check).
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _block(start, end="\n/*"):
    i = CSS.index(start)
    return CSS[i:CSS.index(end, i + len(start))]


def test_the_list_pane_wears_a_phones_blocks_and_never_moves_sideways():
    b = _block("/* THE LIST PANE IS A PHONE'S WIDTH, ALL OF IT", "/* The game chat beside a list")
    for rule in ("body.two-pane .view.pane-list, body.two-pane .view.active { overflow-x: hidden; }",
                 "body.two-pane .pane-list .games-scroller { padding-inline: 18px; margin-inline: -18px;",
                 "body.two-pane .pane-list .hero-games .skeleton-game { min-width: min(300px, 100%); }",
                 "body.two-pane .pane-list .strip-arrow { display: none !important; }",
                 "body.two-pane .pane-list .lb-card { display: block; }",
                 'body.two-pane .pane-list .potd-hero[data-art="ball"] .player { display: block;'):
        assert rule in b, rule
    # The four doors' and the Edge page's figures are named by id, so their rules sit beside the phone's own, ahead of
    # the sheet's tokens-only end (tests/test_most_likely_opens_its_own_page.py): the phone's rule, then the pane's.
    for phone, pane in (("  #stats > .tile:not(.lead) .k { min-height: 2.9em; }",
                         "body.two-pane .pane-list #stats { grid-template-columns: repeat(3, 1fr); gap: 10px 0; }"),
                        ("  #quick-tools .qt-t .k, #quick-tools .qt-go { display: none; }",
                         "body.two-pane .pane-list #quick-tools .qt-t .k, body.two-pane .pane-list #quick-tools .qt-go "
                         "{ display: none; }")):
        assert phone in CSS and pane in CSS, pane
        assert 0 < CSS.index(pane) - CSS.index(phone) < 4000, "the pane's rules sit beside the phone's"
        assert "#" not in b, "the pane's own block is tokens and classes only"
    # The pane's 18px is the strip's bleed (styles.css: the desktop's 26px gutter, a phone's 12px).
    assert "body.two-pane .view.pane-list, body.two-pane .view.active { position: sticky;" in CSS
    assert "overflow-y: auto; overscroll-behavior: contain; padding-left: 18px; padding-right: 18px; }" in CSS
    # A pick card takes the phone's shape: the price a pill under the name.
    assert ('body.two-pane .pane-list .ob-card { position: relative; padding: 10px 10px 8px 12px; gap: 6px 8px; '
            'row-gap: 8px;\n  grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "who ring" "odds ring" '
            '"checks checks"; }') in CSS
    assert '.ob-card { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "who ring" "odds ring" ' \
           '"checks checks"; row-gap: 8px; }' in CSS


def test_the_chat_beside_a_list_is_its_button():
    b = _block("/* The game chat beside a list is its button", "/* …and folded like a book")
    assert "body.two-pane .gch-fab .gch-fab-main, body.two-pane .gch-fab .gch-fab-go { display: none; }" in b
    # At the right end of the league row, which never scrolls, not at the foot of the game's pane.
    assert ("body.two-pane .gch-fab { width: auto; gap: 0; padding: 4px; border-radius: 999px; "
            "top: calc(var(--topbar-h) + 4px);\n  bottom: auto; }") in b
    assert "padding-bottom" not in b, "the pane keeps no room at its foot for a button that is not there"
    # Its name stays for a screen reader: the button carries it whole.
    chat = (ROOT / "web" / "js" / "chat.js").read_text(encoding="utf-8")
    assert 'f.setAttribute("aria-label", `Open the game chat${n ? `, ${n} new` : ""}' in chat


def test_open_the_page_stops_at_the_strip():
    b = _block("/* …AND OPEN, THE PAGE KEEPS CLEAR OF THE STRIP TOO", "/* THE BAR STAYS ON THE SCREEN'S FOOT")
    assert "@media (min-width: 761px) {" in b
    for rule in ("html.side-rail body { padding-right: var(--strip-w); }",
                 "html.side-rail-left body { padding-right: 0; padding-left: var(--strip-w); }",
                 "html.side-rail .gch-fab { right: calc(var(--strip-w) + 18px); }"):
        assert rule in b, rule
    # boot.js marks the strip on any width; the phone's block is the one under 761px.
    boot = (ROOT / "web" / "js" / "boot.js").read_text(encoding="utf-8")
    assert 'var side = r >= 60 && l <= 16 ? "right" : l >= 60 && r <= 16 ? "left" : "";' in boot


def test_the_bars_watchers_draw_their_lines_from_the_pane():
    i = DETAIL.index("function gpWire(")
    wire = DETAIL[i:DETAIL.index("\n}\n", i)]
    assert 'const pane = document.body.classList.contains("two-pane") ? host.closest(".view") : null;' in wire
    assert "const rowH = pane ? Math.max(40, Math.round(bar.offsetHeight - (ctabs ? ctabs.offsetHeight : 0))) : 0;" \
        in wire
    assert "{ root: pane, rootMargin: `-${rowH}px 0px ${GP_IN_BELOW} 0px` }" in wire
    assert "}, line(96));" in wire and "}, line(84));" in wire


# ---------------------------------------------------------------------------- the browser
PROBE = r"""() => {
  const q = (s) => document.querySelector(s);
  const inScroller = (el, pane) => { for (let e = el.parentElement; e && e !== pane; e = e.parentElement) {
      const o = getComputedStyle(e).overflowX; if (o !== 'visible') return true; } return false; };
  const spill = (pane) => { const pr = pane.getBoundingClientRect(); const out = [];
    for (const el of pane.querySelectorAll('*')) { const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2 || inScroller(el, pane)) continue;
      if (r.right > pr.right + 1 || r.left < pr.left - 1) {
        const s = getComputedStyle(el); if (s.visibility === 'hidden' || s.display === 'none') continue;
        out.push(el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0] + ' ' + Math.round(r.left) + '-' + Math.round(r.right)); }
      if (out.length > 5) break; }
    return out; };
  const list = q('.view.pane-list'), act = q('.view.active');
  const strip = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--strip-w')) || 0;
  const edge = innerWidth - strip, under = [];
  for (const sel of ['#nav-acct', '#theme-toggle', '.gch-fab', '#view-pbp .gp-compact', '.view.active']) {
    const e = q(sel); if (!e || getComputedStyle(e).display === 'none') continue;
    const r = e.getBoundingClientRect(); if (r.width && r.right > edge + 1) under.push(sel + ' ' + Math.round(r.right)); }
  const fab = q('.gch-fab');
  // What the chat button sits on: anything that can be tapped, on the game's page (as much of it as its pane shows),
  // in the league row or in the top bar.
  const fr = fab && getComputedStyle(fab).display !== 'none' ? fab.getBoundingClientRect() : null;
  const fabOver = [], ar = act && act.getBoundingClientRect(), row = q('main > .sportbar');
  if (fr) for (const el of document.querySelectorAll('#view-pbp :is(button, a, [role=button], [tabindex], input, select), '
                                                     + 'main > .sportbar :is(button, a), .topbar :is(button, a)')) {
    if (el === fab || fab.contains(el) || getComputedStyle(el).visibility === 'hidden') continue;
    let r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (act && act.contains(el)) r = {left: Math.max(r.left, ar.left), right: Math.min(r.right, ar.right),
                                      top: Math.max(r.top, ar.top), bottom: Math.min(r.bottom, ar.bottom)};
    const ox = Math.min(r.right, fr.right) - Math.max(r.left, fr.left), oy = Math.min(r.bottom, fr.bottom) - Math.max(r.top, fr.top);
    if (ox > 2 && oy > 2) fabOver.push((el.getAttribute('aria-label') || el.innerText || String(el.className)).slice(0, 30));
  }
  let rowEnd = 0; if (row) for (const el of row.querySelectorAll('button, a')) { const r = el.getBoundingClientRect();
    if (r.width && r.height) rowEnd = Math.max(rowEnd, r.right); }
  const rr = row ? row.getBoundingClientRect() : null;
  return {two: document.body.classList.contains('two-pane'), list: list && list.id, act: act && act.id, strip,
          listW: list && [list.scrollWidth, list.clientWidth], actW: act && [act.scrollWidth, act.clientWidth],
          listSpill: list ? spill(list) : null, under, fabW: fr ? Math.round(fr.width) : null, fabOver,
          fab: fr && [Math.round(fr.left), Math.round(fr.top), Math.round(fr.right), Math.round(fr.bottom)],
          row: rr && [Math.round(rr.top), Math.round(rr.bottom), Math.round(rowEnd)]};
}"""

#: The page's own tab row brought up under the bar of the score, its foot 10px above the bar's: the bar shows its tabs.
UNDER_BAR = r"""async () => {
  const pane = document.querySelector('.view.active'), bar = document.querySelector('#view-pbp .gp-compact');
  const row = document.querySelector('#view-pbp .gp .pbp-tabs');
  const frames = (n) => new Promise((ok) => { const f = () => (n-- <= 0 ? ok() : requestAnimationFrame(f)); f(); });
  pane.scrollTop = Math.max(0, row.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop - 300);
  await frames(6);
  if (!bar.classList.contains('on')) return {err: 'bar not on', top: pane.scrollTop};
  bar.classList.remove('tabs-on');
  const tabs = bar.querySelector('.gp-c-tabs');
  const barBottom = bar.getBoundingClientRect().bottom - (tabs ? tabs.getBoundingClientRect().height : 0);
  pane.scrollTop += row.getBoundingClientRect().bottom - (barBottom - 10);
  await frames(8);
  const r = row.getBoundingClientRect(), b = bar.getBoundingClientRect();
  return {tabsOn: bar.classList.contains('tabs-on'), rowBottom: Math.round(r.bottom), barTop: Math.round(b.top),
          barBottom: Math.round(barBottom)};
}"""


def _browser_rows(lists=("recommended", "live", "edge")):
    from playwright.sync_api import sync_playwright
    import rendercheck
    import _sweep_boards
    from engine import lightboard
    from test_every_sport_is_drawn_on_the_one_game_page import _games
    doc = [d for lg, d in _games() if lg == "nba"][0]
    ev = doc["event_id"]
    board = _sweep_boards.nba()
    g0 = board["games"][0]
    g0["event_id"] = ev
    doc = dict(doc, home=g0["home"], away=g0["away"])
    live = {"league": "nba", "games": [{"event_id": ev, "home": g0["home"], "away": g0["away"], "live": doc["live"],
                                        "plays_state": "live"}]}
    member = json.dumps(rendercheck.SWEEP_MEMBER)
    me = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"})
    light = json.dumps(lightboard.light(board))

    def serve(body):
        return lambda r: r.fulfill(status=200, content_type="application/json",
                                   body=body if isinstance(body, str) else json.dumps(body))
    rows = {}
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for name in lists:
                    ctx = browser.new_context(viewport={"width": 1000, "height": 703}, device_scale_factor=2,
                                              is_mobile=True, has_touch=True, service_workers="block")
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride",
                                                   {"insets": {"top": 0, "left": 0, "bottom": 20, "right": 80}})
                    page.add_init_script(rendercheck.SWEEP_INIT)
                    page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
                    page.route("**/api/billing/status*", serve(member))
                    page.route("**/api/account/me*", serve(me))
                    for pat in ("**/api/nba/recommendations*", "**/data/nba.json*", "**/api/board/nba.json*"):
                        page.route(pat, serve(board))
                    for pat in ("**/data/nba_picks.json*", "**/api/board/nba_picks.json*"):
                        page.route(pat, serve(light))
                    page.route("**/data/live_nba.json*", serve(live))
                    page.route(f"**/data/pbp/nba_{ev}.json*", serve(doc))
                    page.goto(f"{base}/index.html?app=ios&sport=nba#{name}", wait_until="load")
                    page.wait_for_timeout(1800)
                    page.evaluate(f"location.hash = '#pbp/nba/{ev}'")
                    page.wait_for_selector("#view-pbp .gp-compact", timeout=30000)
                    page.wait_for_timeout(1500)
                    page.evaluate("document.querySelectorAll('#tour-overlay, .tour-pop').forEach((n) => n.remove())")
                    got = []
                    for top in (0, 900, 2200):
                        page.evaluate(f"(() => {{ const l = document.querySelector('.view.pane-list'); "
                                      f"if (l) l.scrollTop = {top}; }})()")
                        page.wait_for_timeout(250)
                        got.append(page.evaluate(PROBE))
                    # the game's pane scrolled too: its first view, part way down, and its foot
                    for top in (700, 100000, 0):
                        page.evaluate(f"(() => {{ const a = document.querySelector('.view.active'); "
                                      f"if (a) a.scrollTop = {top}; }})()")
                        page.wait_for_timeout(300)
                        got.append(page.evaluate(PROBE))
                    rows[name] = {"probes": got, "under_bar": page.evaluate(UNDER_BAR), "errors": errors}
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return rows


def test_in_a_browser_the_open_duo_on_its_side_holds_its_two_panes():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    rows = _browser_rows()
    for name, row in rows.items():
        for p in row["probes"]:
            assert p["two"] and p["list"] == f"view-{name}" and p["act"] == "view-pbp", (name, p)
            assert p["strip"] == 80, (name, p)
            assert p["listW"][0] <= p["listW"][1] + 1 and p["actW"][0] <= p["actW"][1] + 1, (name, p)
            assert not p["listSpill"], (name, p)
            assert not p["under"], (name, p)
            assert p["fabW"] is None or p["fabW"] <= 64, (name, p)
            # the chat button covers nothing that can be tapped, and sits in the league row past its last league
            assert not p["fabOver"], (name, p["fabOver"], p["fab"])
            if p["fab"]:
                assert p["row"][0] <= p["fab"][1] and p["fab"][3] <= p["row"][1], (name, p["fab"], p["row"])
                assert p["fab"][0] > p["row"][2], (name, p["fab"], p["row"])
        ub = row["under_bar"]
        assert "err" not in ub, (name, ub)
        # The row's foot is under the bar's score row, so the bar shows its own tabs.
        assert ub["barTop"] < ub["rowBottom"] <= ub["barBottom"], (name, ub)
        assert ub["tabsOn"], (name, ub)
        assert not row["errors"], (name, row["errors"])
    print("      " + "; ".join(f"{n}: list {r['probes'][0]['listW'][0]}px in {r['probes'][0]['listW'][1]}, "
                                f"chat {r['probes'][0]['fabW']}px at {r['probes'][0]['fab']} over nothing, "
                                f"tabs under the bar shown {r['under_bar']['tabsOn']}"
                                for n, r in rows.items()))


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
