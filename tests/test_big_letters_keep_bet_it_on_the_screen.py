"""With the letters twice as big, a pick's "Bet it" and a result's units stay on the screen (30 December 2026, the access audit).

On a phone with its text at 200% the pick card's price pill could not fold: "take at -167 or better" and "Record: picks like
it hit 68% of 161" held one line each, the card's column grew past the screen and took "Bet it" with it, on Home, Most
Likely and every game report (3, 5 and 5 of the cards looked at). On a 320-pixel phone at ordinary size the pill ran under the
"Top pick" beside it. On the Record the last letter of "-0.10u" was cut: its column was 72 pixels whatever stood in it.
At ordinary size nothing moves from 360 pixels up (every box on Home, Most Likely, a game report and the Record measured).

    python3 tests/test_big_letters_keep_bet_it_on_the_screen.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WEB = ROOT / "web"
CSS = (WEB / "css" / "styles.css").read_text(encoding="utf-8")
REC = (WEB / "css" / "record.css").read_text(encoding="utf-8")


def test_the_words_beside_bet_it_may_fold():
    i = CSS.index(".ob-check, .ob-odds > small { white-space: normal; }")
    at = CSS.rindex("@media", 0, i)
    assert CSS[at:].startswith("@media (max-width: 760px) {"), "a computer's card keeps its one line"
    assert max(CSS.index(".ob-check { display: inline-flex"), CSS.index(".ob-fair { font-family")) < i, "after the rules it answers"
    assert "grid-template-columns: 20px auto auto minmax(0, 1fr) minmax(72px, max-content);" in REC


DRAW = """async () => {
  await loadRoom('js/record.js', 'css/record.css').catch(() => 0);
  const v = document.querySelector('.view.active');
  const r = { sport: 'nfl', player: 'Nate Boerkircher', team: 'JAX', opponent: 'DAL', market: 'receptions', side: 'over', line: .5,
              odds: -230, prob: .63, our_prob: .63, tier: 'top', tier_rate: .625, book: 'FanDuel',
              notes: { record: 'Record: picks like it hit 68% of 161' } };
  v.innerHTML = '<div class="ob-cards" id="t-card"></div><div class="card rec-list"><div class="rl-row" id="t-row"><span class="rl-icon">x</span>'
    + '<span class="rl-main"><b>Brenton Strange</b> UNDER 29.5 Receiving Yards</span><span class="rl-date">Sun, Dec 27</span>'
    + '<span class="rl-odds">-113</span><span class="rl-proc"></span><span class="rl-pnl neg">-0.10u</span></div></div>';
  document.getElementById('t-card').innerHTML = obCardHTML(r, 1);
  const c = document.querySelector('.ob-checks'); if (c) c.innerHTML += '<span class="ob-check yes">Record: picks like it hit 68% of 161</span>';
  const o = document.querySelector('#t-card .ob-odds');
  if (!o.querySelector('.ob-fair')) o.querySelector('b').insertAdjacentHTML('afterend', '<small class="ob-fair wait">take at -167 or better</small>');
  if (!o.querySelector('.betit')) o.insertAdjacentHTML('beforeend', '<span class="betit-box mini"><button class="betit">Bet it</button></span>');
}"""
ENDS = """() => { const q = (s) => { const e = document.querySelector(s), g = document.createRange(); g.selectNodeContents(e);
  return Math.round(g.getBoundingClientRect().right); };
  const card = document.querySelector('#t-card .ob-card').getBoundingClientRect().right, row = document.getElementById('t-row').getBoundingClientRect().right;
  return { card: Math.round(card), row: Math.round(row), bet: q('#t-card .betit'), tick: q('#t-card .ob-check:last-child'), won: q('#t-row .rl-pnl') }; }"""


def test_in_a_browser_bet_it_and_the_units_stay_in_their_card():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.goto(f"http://127.0.0.1:{port}/index.html#record", wait_until="load")
                page.wait_for_function("() => typeof loadRoom === 'function' && document.querySelector('.view.active')", timeout=20000)
                page.wait_for_timeout(1200)
                page.evaluate(DRAW)
                page.wait_for_timeout(200)
                small = page.evaluate(ENDS)
                page.evaluate(rendercheck.SWEEP_TEXT_ZOOM, 2)
                page.wait_for_timeout(300)
                big = page.evaluate(ENDS)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for name, got in (("ordinary", small), ("twice as big", big)):
        assert got["card"] <= 390 and got["bet"] <= got["card"] and got["tick"] <= got["card"], (name, got)
        assert got["won"] <= got["row"], (name, got)


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
