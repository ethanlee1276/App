"""The Live tab's panels are folded as they are drawn, so nothing under them jumps (9 December 2026).

The visual audit's layout-shift check (rendercheck --sweep) read a member's Live tab at 0.15 to 0.37 on phones and a
tablet the first night it had a live read to draw. Traced with every shift's sources recorded: the page folds a long
heading's line behind "why?" and a long note behind "more" in its settle pass (app.js settleNow, one pass per animation
frame over what changed), and the Live tab's panels are drawn again whenever a board, the live scoreboard or the report
read lands. A draw that came in a frame's own turn was painted unfolded and folded a frame later: each heading 132 px,
then 21, and every panel under it moving up 110 px. Measured on an idle machine with the read held back 0.4 to 0.9 s:
0.090 to 0.107 on a phone, 0.046 on a tablet, 0.015 to 0.019 on a desktop and a phone on its side before; 0.002 at most
on every shape and both themes after.

What holds it:
  * renderLivePicks folds its own panel (enhanceSectionSubs(host, true)) before it returns, and the fold is the same
    idempotent pass the settle pass runs, which then finds it done;
  * in a browser, a draw made in a frame's own turn and left to the settle pass moves the page (the control: the
    instrument sees a late fold), and the tab's own draw in the same turn is folded before it is painted and moves
    nothing.

    python3 tests/test_the_live_tab_folds_its_headings_as_it_draws.py       (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import reportlive as RL  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start)]


def test_the_panel_is_folded_before_the_draw_returns():
    live = _body("renderLivePicks")
    draw = live.index("host.innerHTML = html;", live.index("const html = potdPanel + panel(reportLeft, \"Game report bets\","))
    fold = live.index('if (typeof enhanceSectionSubs === "function") enhanceSectionSubs(host, true);', draw)
    assert live.index("mountLiveTicks(host)", draw) > fold, "folded before the numbers start to tick"
    # The fold is the settle pass's own, and safe to run twice: a heading or a note it has seen is passed by.
    subs = _body("enhanceSectionSubs")
    assert "if (!title || title.dataset.subEnhanced) return;" in subs and "enhanceNotes(root);" in subs
    assert "if (note.dataset.noteEnhanced) return;" in _body("enhanceNotes")
    # Why it is needed here: the settle pass runs on the next animation frame.
    assert "requestAnimationFrame(settleNow)" in _body("domSettled")


def test_in_a_browser_a_late_fold_moves_the_page_and_the_tabs_own_draw_does_not():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    lt = importlib.import_module("test_the_live_tab_draws_every_report_bet_by_game")
    RL.forget()
    with tempfile.TemporaryDirectory() as d:
        doc = RL.snapshot({"nfl": lt.BOARD}, lt._fast(d, "live", "live"), time.time())
    RL.forget()
    assert doc["tickets"] >= 1 and doc["live"] >= 1
    board = json.dumps({"sport": "nfl", "generated_from": "live", "games": [], "recommendations": [],
                        "most_likely": [], "player_stats": {}, "report_bets": [], "game_parlays": {"games": []}})
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script(
                    "try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');"
                    " localStorage.setItem('qb.tour', 'done'); } catch (e) {}"
                    " window.__cls = 0; try { new PerformanceObserver((l) => { for (const e of l.getEntries())"
                    " if (!e.hadRecentInput) window.__cls += e.value; }).observe({type: 'layout-shift', buffered: true});"
                    " } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/recommendations*", "**/data/recommendations.json*", "**/api/board/*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                page.route("**/api/report_live*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                      body=json.dumps(doc)))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#live", wait_until="load")
                page.wait_for_function("() => { const h = document.getElementById('live-picks');"
                                       " return h && h.querySelector('.grl-game'); }", timeout=20000)
                got = page.evaluate("""async () => {
                  const frames = (n) => new Promise((res) => {
                    const step = (k) => (k ? requestAnimationFrame(() => step(k - 1)) : res()); step(n); });
                  const rest = async () => { await frames(4); await new Promise((r) => setTimeout(r, 300)); };
                  const host = document.getElementById("live-picks");
                  const long = () => [...host.querySelectorAll(".section-title .sub")]
                    .filter((s) => s.textContent.trim().length > SUB_COLLAPSE_CHARS);
                  // The panel in view: the list of who we need now stands over it (30 December 2026), and only what moves in
                  // view is counted.
                  host.scrollIntoView();
                  await rest();
                  const c0 = window.__cls;
                  // The control: the same panel unfolded, drawn in a frame's own turn and left to the settle pass.
                  const t = document.createElement("template");
                  t.innerHTML = host.innerHTML;
                  t.content.querySelectorAll(".why-toggle").forEach((b) => b.remove());
                  t.content.querySelectorAll(".sub-collapsed, .note-folded")
                    .forEach((e) => e.classList.remove("sub-collapsed", "note-folded"));
                  t.content.querySelectorAll("[data-sub-enhanced], [data-note-enhanced]")
                    .forEach((e) => { delete e.dataset.subEnhanced; delete e.dataset.noteEnhanced; });
                  const bare = t.innerHTML;
                  let lateAtOnce = null;
                  await new Promise((res) => requestAnimationFrame(() => {
                    host.innerHTML = bare;
                    lateAtOnce = long().filter((s) => s.classList.contains("sub-collapsed")).length;
                    res();
                  }));
                  await rest();
                  const c1 = window.__cls, lateAfter = long().filter((s) => s.classList.contains("sub-collapsed")).length;
                  // The tab's own draw, in the same kind of turn.
                  let own = null;
                  await new Promise((res) => requestAnimationFrame(() => {
                    renderLivePicks();
                    const subs = long();
                    own = { n: subs.length, folded: subs.filter((s) => s.classList.contains("sub-collapsed")).length };
                    res();
                  }));
                  await rest();
                  return { c0, c1, c2: window.__cls, lateAtOnce, lateAfter, own,
                           games: host.querySelectorAll(".grl-game").length };
                }""")
                assert got["games"] >= 1, got
                # The control: unfolded when painted, folded a frame later, and the page moved.
                assert got["lateAtOnce"] == 0 and got["lateAfter"] >= 3, got
                assert got["c1"] - got["c0"] > 0.02, f"the instrument must see a late fold move the page: {got}"
                # The tab's own draw: every long heading folded before the frame is painted, and nothing moves.
                assert got["own"]["n"] >= 3 and got["own"]["folded"] == got["own"]["n"], got
                assert got["c2"] - got["c1"] < 0.005, f"the tab's own draw moved the page: {got}"
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
