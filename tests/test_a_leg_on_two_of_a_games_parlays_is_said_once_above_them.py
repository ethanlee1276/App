"""A leg on more than one of a game's parlays is said once above them (web/js/report.js sharedLegs; 29 December 2026).

A game's three parlays lean on the same few legs. Of the 666 games that posted two three-leg tickets or more, 16 November to
28 December, every one had a leg on two of them, and 65% of the 839 tickets that lost by one leg lost by one that another of
the game's tickets wore too (45% of 971 two-leg ones). A reader who bets all three was told it nowhere. One line above each kind on a
game's report, and one under each game's name on the Parlays page's By game tab, names the leg on the most of them and what
its miss costs. What these hold: the words for each case, the report before its game and not after, and in a browser
(QB_BROWSER_TESTS=1) the By game tab, counted again here from the cards it drew.

    python3 tests/test_a_leg_on_two_of_a_games_parlays_is_said_once_above_them.py
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
A, B, C, D, E = (["Al", "Al over 4.5 catches"], ["Bo", "Bo over 20.5 yards"], ["Cy", "Cy over 3.5 catches"],
                 ["Di", "Di under 7.5 points"], ["Ed", "Ed over 1.5 threes"])


def _page(expr):
    js = ("const fs = require('fs'), vm = require('vm');"
          "const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');"
          "const ctx = { console, window: {}, document: { addEventListener() {} }, escapeHtml: esc, escapeAttr: esc,"
          " slugify: (s) => String(s).toLowerCase() }; vm.createContext(ctx);"
          f"vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'report.js'))}, 'utf8'), ctx);"
          f"const R = ctx.window.QBReport; process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run([shutil.which("node") or "/opt/node22/bin/node", "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_the_words_for_each_way_three_can_share_a_leg():
    cases = [([[A, B], [A, C], [D, E]], "If you bet more than one: Al is on 2 of these 3, so one miss there loses 2 of them."),
             ([[A, B], [A, C], [A, D]], "If you bet more than one: Al is on all 3, so one miss there loses every one."),
             ([[A, B, C], [A, B, D], [C, D, E]],
              "If you bet more than one: Al, Bo, Cy and 1 more are each on 2 of these 3, so one miss there loses 2 of them."),
             ([[A, B], [B, A]], "If you bet more than one: Al and Bo are each on both of these, so one miss there loses both."),
             ([[A, B], [C, D]], "No leg is on two of these 2, so one miss costs one parlay."),
             # One man's two numbers are two legs: said by the number, and neither counts for the other.
             ([[A, B], [["Al", "Al over 60.5 yards"], C], [A, D]],
              "If you bet more than one: Al over 4.5 catches is on 2 of these 3, so one miss there loses 2 of them."),
             # A game line has nobody's name on it.
             ([[["", "Lions -3.5"], A], [["", "Lions -3.5"], B]],
              "If you bet more than one: Lions -3.5 is on both of these, so one miss there loses both."),
             ([[A, B]], ""), ([], "")]
    got = _page(f"{json.dumps([c for c, _ in cases])}.map((c) => R.sharedLegs(c))")
    for (c, want), said in zip(cases, got):
        assert said == want, (c, said, want)


def test_a_parlay_with_a_man_ruled_out_is_not_counted():
    cases = [([[A, B], [A, C], [D, E]], "is on 2 of the 3 you can still bet, so one miss there loses 2 of them."),
             ([[A, B], [A, C], [A, D]], "is on all 3 you can still bet, so one miss there loses every one."),
             ([[A, B], [A, C]], "If you bet more than one: Al is on both you can still bet, so one miss there loses both."),
             ([[A, B], [C, D]], "No leg is on two of the 2 you can still bet, so one miss costs one parlay."), ([[A, B]], "")]
    for (c, want), said in zip(cases, _page(f"{json.dumps([c for c, _ in cases])}.map((c) => R.sharedLegs(c, 1))")):
        assert said.endswith(want), (c, said, want)
    # The report itself: Daniels is on both its parlays, until Nabers is ruled out of one and a single one is left to bet.
    T = __import__("test_a_ruled_out_leg_is_said_on_its_parlay")
    both = "If you bet more than one: Jayden Daniels is on both of these, so one miss there loses both."
    assert both in T._html()["all"]
    now = T._html(updates=[T._up("Malik Nabers", "NYG", "Out", 41)])["all"]
    assert "gr-parlay-out" in now and "If you bet more than one" not in now, now[:600]


def _leg(who, line):
    return {"player": who, "team": "NYG", "market": "receptions", "market_label": "Receptions", "side": "over", "line": line,
            "odds": -200, "book": "DraftKings", "p": .7}


def test_a_report_says_it_before_its_game_and_not_after():
    two = [{"legs": [_leg("Al One", 4.5), _leg(who, 3.5)], "joint": .49, "independent": .49, "fair_words": "+104",
            "take_words": "+114"} for who in ("Bo Two", "Cy Three", "Di Four")]
    g = {"away": "WAS", "home": "NYG", "twos": two, "threes": [], "scorers": []}
    html = _page(f"[R.gameTickets({json.dumps(g)}, 'nfl'), R.gameTickets({json.dumps(dict(g, kept=True))}, 'nfl')]")
    line = "If you bet more than one: Al One is on all 3, so one miss there loses every one."
    assert html[0].count(line) == 1 and html[0].index(line) < html[0].index('<div class="gr-parlay">'), html[0][:600]
    assert "gr-parlay-both" not in html[1], "a finished game's parlays are not to be bet"
    assert html[0].count('class="gr-parlay-of"') == 3 and "gr-parlay-of" not in html[1], "nor what one miss costs"


def test_the_by_game_tab_leaves_a_ruled_out_mans_parlays_out_of_its_count():
    src = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    at = src.index("const bpSharedHTML = ")
    fn = src[at:src.index("\n};\n", at) + 3]
    rows = [{"r": {"out": out, "t": {"legs": [{"player": "Al"}, {"player": who}]}}} for out, who in ((0, "Bo"), (0, "Cy"), (1, "Di"))]
    js = (f"const window = {{}}, escapeAttr = (s) => s, bpLegText = (l) => l.player; {fn}\n"
          f"process.stdout.write(/data-bp-shared=\"(.*)\">/.exec(bpSharedHTML({json.dumps(rows)}))[1]);")
    out = subprocess.run([shutil.which("node") or "/opt/node22/bin/node", "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    assert json.loads(out.stdout) == [[[["Al", "Al"], ["Bo", "Bo"]], [["Al", "Al"], ["Cy", "Cy"]]], 1], out.stdout


def test_in_a_browser_the_by_game_tab_says_it_under_each_game():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    T = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    now = dt.datetime.now(dt.timezone.utc)
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.route("**/*", T._routes(base, json.dumps(T._board(now, now + dt.timedelta(hours=2)))))
                page.goto(f"{base}index.html?sport=nfl#bestparlays", wait_until="domcontentloaded")
                page.locator('#bestparlays-body [data-subtab="games"]').first.click(timeout=20000)
                page.wait_for_function("document.querySelector('#bestparlays-body .bp-shared') && "
                                       "document.querySelector('#bestparlays-body .bp-shared').textContent", timeout=20000)
                games = page.evaluate("""() => [...document.querySelectorAll('#bestparlays-body .bp-game-sec')].map((s) => ({
                    said: s.querySelector('.bp-shared').textContent, wide: document.documentElement.scrollWidth - innerWidth,
                    cards: [...s.querySelectorAll('.bp-card')].map((c) => [...c.querySelectorAll('.bp-leg-what > b')].map((b) => b.textContent + b.nextSibling.textContent)) }))""")
                assert games and not errors, (games, errors)
                for g in games:
                    on = collections.Counter(who for c in g["cards"] for who in set(c))
                    top = max(on.values())
                    assert top > 1 and f"on {top} of these {len(g['cards'])}, so one miss there loses {top} of them." in g["said"], (on, g)
                    # A man is named by his leg's number where the game has two legs of his, by his name alone where it has one.
                    most = [leg for leg, n in on.items() if n == top]
                    assert sum(leg in g["said"] or leg.split(" over ")[0] in g["said"] for leg in most) >= min(3, len(most)), (on, g)
                    assert g["wide"] == 0, g
                if os.environ.get("QB_SHOT"):
                    page.screenshot(path=os.environ["QB_SHOT"])
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} tests passed.")
