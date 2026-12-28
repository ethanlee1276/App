"""The parlays page lists every game's tickets under its game (14 December 2026).

The owner: "It feels like the game parlays are kind of in a bunch of different spots and it's kind of hard to find
them." The Best Parlays page ranked them best to worst (every kind together, the player-prop tickets, the scorer pairs,
the SGPX); to find one game's tickets a reader went to its report or to Report Picks. Its "By game" tab (js/bestparlays.js
bpGameRows, bpByGameHTML) holds:

  * every report ticket still to play under its game, the games in the order they start, each game's tickets by
    size (three-leg, two-leg, then the scorer pairs) and then our chance of the whole ticket;
  * the cards are the ranked tabs' own (bpCardHTML: tier, book marks, Bet it), and the SGPX keep their own tab;
  * in a browser at a phone's width the tab sits second, after "All parlays", its games in start order, no sideways
    scroll and no page error.

Run directly: `python3 tests/test_the_parlays_page_lists_every_games_tickets_by_game.py`
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

PAGE = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "bestparlays.css").read_text(encoding="utf-8")


def _piece(name, end):
    i = PAGE.index(name)
    return PAGE[i:PAGE.index(end, i) + len(end)]


def test_each_games_tickets_sit_under_it_in_start_order_by_size_then_chance():
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    lib = "\n".join([_piece("const BP_GAME_KINDS = ", ";"), _piece("function bpStartOf(g) {", "\n}"),
                     _piece("function bpGameRows(d) {", "\n}")])
    late = {"date": "2026-12-20", "kickoff": "2026-12-20T20:20:00-05:00"}
    early = {"date": "2026-12-20", "kickoff": "13:00"}
    row = lambda game, g, joint: {"e": {"game": game}, "g": g, "t": {"joint": joint}}       # noqa: E731
    rows = {"twos": [row("DAL@PHI", late, 0.40), row("DET@GB", early, 0.45), row("DET@GB", early, 0.50)],
            "threes": [row("DET@GB", early, 0.20), row("DAL@PHI", late, 0.25)],
            "scorers": [row("DET@GB", early, 0.30)]}
    prog = f"""function bpRows(d, kind) {{ return d.rows[kind] || []; }}
      {lib}
      const out = bpGameRows({{rows: {json.dumps(rows)}}});
      console.log(JSON.stringify(out.map((x) => [x.game, x.rows.map((y) => [y.kind, y.r.t.joint])])));"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog)
        path = fh.name
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got == [["DET@GB", [["threes", 0.2], ["twos", 0.5], ["twos", 0.45], ["scorers", 0.3]]],
                   ["DAL@PHI", [["threes", 0.25], ["twos", 0.4]]]], got


def test_the_tab_draws_the_ranked_cards_second_after_every_kind():
    body = _piece("function bpByGameHTML(d, sport) {", "\n}")
    assert "bpCardHTML(y.r, i + 1, y.kind, sport)" in body, "the ranked tabs' own cards, Bet it and all"
    assert '["all", "All parlays", "Every kind, ranked together", all, "All"],\n    ["games", "By game",' in PAGE
    assert "bpByGameHTML(d, sport)]" in PAGE
    assert '[["threes", 0], ["twos", 1], ["scorers", 2]]' in PAGE, "the SGPX keep their own tab"
    for sel in (".bp-game-sec {", ".bp-game-h {", ".bp-game-h span {"):
        assert sel in CSS, sel


def test_in_a_browser_the_by_game_tab_lists_each_game_in_start_order():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    from engine import gameparlays as GP
    EG = __import__("test_each_game_gets_its_parlays")
    board = EG.board()
    board["game_parlays"] = GP.build(board, "nfl")
    base = board["game_parlays"]["games"][0]
    first = board["games"][0]
    # the fixture's game kicks off at 20:15; one starts before it and one after (the list is in start order, not by name)
    for a, h, kick in (("DAL", "PHI", "13:00"), ("KC", "BUF", "23:30")):
        x = copy.deepcopy(base)
        x["away"], x["home"] = a, h
        board["game_parlays"]["games"].append(x)
        g = copy.deepcopy(first)
        g["away"], g["home"], g["kickoff"] = a, h, kick
        board["games"].append(g)
    GP.attach_ranked(board, "nfl")
    board.pop("locked", None)
    body = json.dumps(board)
    srv, port = rendercheck._serve()
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                base_url = f"http://127.0.0.1:{port}/"

                def route(r):
                    u = r.request.url
                    if not u.startswith(base_url):
                        return r.abort()
                    if "recommendations" in u and (".json" in u or "/api/recommendations" in u):
                        return r.fulfill(status=200, content_type="application/json", body=body)
                    return r.continue_()
                page.route("**/*", route)
                page.goto(f"{base_url}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                for _ in range(200):
                    if page.evaluate("document.querySelectorAll('#bestparlays-body .bp-card').length > 0"):
                        break
                    page.wait_for_timeout(100)
                tabs = page.evaluate("[...document.querySelectorAll('#bestparlays-body .subnav-btn')].map((b) => b.dataset.subtab)")
                assert tabs[:2] == ["all", "games"], tabs
                page.click('#bestparlays-body [data-subtab="games"]')
                page.wait_for_timeout(300)
                got = page.evaluate("""() => {
                  const grp = document.querySelector('#bestparlays-body [data-subgroup="games"]');
                  return { open: !!grp && !grp.hidden,
                    games: [...grp.querySelectorAll('.bp-game-sec')].map((s) => [s.getAttribute('aria-label'),
                      s.querySelectorAll('.bp-card').length, [...s.querySelectorAll('.bp-rank')].map((r) => +r.textContent)]),
                    bets: grp.querySelectorAll('[data-bp-bet], .pb-bet, .bet-it, button').length,
                    wide: document.documentElement.scrollWidth };
                }""")
                assert got["open"] and len(got["games"]) == 3, got
                total = sum(n for _name, n, _r in got["games"])
                ranked = board["game_parlays"]["ranked"]
                assert total == sum(len(ranked.get(k) or []) for k in ("twos", "threes", "scorers")), (got, ranked.keys())
                for _name, n, ranks in got["games"]:
                    assert ranks == list(range(1, n + 1)), got
                # by start: Dallas at 13:00, Washington at 20:15, Kansas City at 23:30 (by name it would be DAL, KC, WAS)
                assert [name.split(" at ")[0] for name, _n, _r in got["games"]] == ["Cowboys", "Commanders", "Chiefs"], got
                assert got["wide"] <= 390 and not errors, (got, errors)
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
