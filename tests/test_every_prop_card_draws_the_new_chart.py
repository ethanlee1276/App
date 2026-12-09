"""Every prop card on the boards draws the chart the player page's market cards draw, with its line to move
(js/app.js pickChart, cardHTML, longShotCard, fillMeters; js/detail.js pickChartHTML).

The owner, 9 December 2026, over a pick's page: "some player pages are stil using the old charts with no line too move
so fix that. This is what I'm talking about when I say everything need to match, we should not still have old shit on
the site that's been replaced with new shit already". The pick heading the player's page took the new chart that
morning; the Edge board's prop cards and the Long Shots cards still drew the old `propAnalysis` block ("LAST 10 GAMES
vs PROP LINE", its LINE pill and hit-rate tiles). What is held here:

  * the Edge card and the Long Shots card draw `pickChart`, the pick page hands its row to the same function, and the
    old block is drawn only by the game-bet card, from the team-log series it alone has (CONTROL);
  * the chart is the form tiles and the games as bars at the pick's own line and side, marked as the pick's
    (data-pick) with its row kept apart for the slider; an anytime market is drawn at half a unit; a row with no games
    draws nothing; a row with only its values still draws its bars;
  * the meters' pass (fillMeters) brings in the slider wherever a pick's chart is on the page;
  * in a browser the Edge board's card draws the chart, its slider arrives and moves the line, and no prop card on it
    draws the old block.

Run directly: `python3 tests/test_every_prop_card_draws_the_new_chart.py`
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
VIS = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 2]


def test_the_prop_cards_draw_the_new_chart_and_only_the_game_bet_keeps_the_old():
    assert "${pickChart(r)}" in _fn(APP, "cardHTML") and "propAnalysis" not in _fn(APP, "cardHTML")
    assert "${pickChart(r)}" in _fn(APP, "longShotCard") and "propAnalysis" not in _fn(APP, "longShotCard")
    assert "pickChart({ ...v, logs })" in _fn(DETAIL, "pickChartHTML")
    # CONTROL: the game bet's chart is built from its club's own results, a margin or a total, and keeps the block
    assert "return propAnalysis({" in _fn(APP, "gameBetChart")
    callers = [n for n in ("cardHTML", "longShotCard", "gameBetChart") if "propAnalysis(" in _fn(APP, n)]
    assert callers == ["gameBetChart"], callers
    meters = _fn(APP, "fillMeters")
    assert 'host.querySelector(".pk-chart [data-pick]")' in meters and "lineAdjFill(host)" in meters


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def _render(rows: list) -> list:
    """`pickChart` on each row, in node, with the shared drawing it calls (gamelogBars) and the board's helpers."""
    node = _node()
    if not node:
        return None
    pieces = [VIS[VIS.index("function gamelogBars("):VIS.index("\n}\n", VIS.index("function gamelogBars(")) + 2]]
    for name in ("tileNum", "formTiles", "meanOf"):
        i = APP.index(f"const {name} = ")
        pieces.append(APP[i:APP.index("\n", APP.index("`;", i) if name == "formTiles" else i)])
    pieces.append(_fn(APP, "pickChart"))
    prog = ("global.window = global; global.state = { sport: 'nfl' };\n"
            "global.escapeAttr = (s) => String(s).replace(/\"/g, '&quot;');\n"
            "global.escapeHtml = (s) => String(s);\n"
            "global.teamPrimary = () => '#123456';\n"
            "global.formatGameDate = (d) => d;\n"
            "global.nflWeekWord = (w) => 'Wk ' + w;\n"
            + "\n".join(pieces) + "\n"
            "const rows = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify({ html: rows.map(pickChart),"
            " kept: [...(window._pickRows || new Map()).entries()].map(([k, v]) => [k, v.pick, v.logs.length]) }));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "chart.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(rows), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _logs(*vals):
    return [{"week": 10 - i, "opponent": "NO", "home": i % 2 == 0, "value": v} for i, v in enumerate(vals)]


def test_the_chart_is_the_form_tiles_and_the_games_at_the_picks_line():
    rows = [{"player": "Chuba Hubbard", "team": "CAR", "market": "rec", "market_label": "Receptions", "side": "OVER",
             "line": 2.5, "logs": _logs(3, 2, 4, 1, 3)},
            {"player": "A Scorer", "team": "CAR", "market": "anytime_td", "market_label": "Anytime TD",
             "logs": _logs(1, 0, 1)},
            {"player": "No Games", "team": "CAR", "market": "rec", "line": 2.5, "logs": []},
            {"player": "Values Only", "team": "CAR", "market": "rec", "market_label": "Receptions", "line": 2.5,
             "side": "OVER", "recent_values": [3, 1, 4]}]
    got = _render(rows)
    if got is None:
        print("      (skipped: no node)")
        return
    a, td, none, vals = got["html"]
    assert a.startswith('<div class="pk-chart">') and a.count('class="form-tile"') == 5, a[:300]
    assert 'data-player="Chuba Hubbard" data-mkt="Receptions" data-pick="1"' in a
    assert "<svg" in a and "Wk 10 vs NO" in a, "the games as bars, each named by its game"
    assert "<svg" in td, "an anytime market draws its bars, at half a unit"
    assert none == "", "a row with no games draws nothing"
    assert "<svg" in vals and 'data-pick="1"' in vals, "a row with only its values still draws its bars"
    assert ["Chuba Hubbard|Receptions", True, 5] in got["kept"], "the slider reads the pick's own row"


def test_in_a_browser_the_edge_card_draws_the_chart_and_its_line_moves():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import importlib
    import rendercheck
    card = importlib.import_module("test_the_whole_pick_card_opens_its_pick")
    board = card._board()
    row = board["recommendations"][0]
    row.update(logs=_logs(3, 2, 4, 1, 3), recent_values=[3, 2, 4, 1, 3], edge=0.06, ev_per_unit=0.08,
               has_market=True, side="OVER")
    body = json.dumps(board)
    srv, port = rendercheck._serve()
    got = {}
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
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); "
                                     "localStorage.setItem('qb_welcome_v1', '1'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#edge", wait_until="load")
                page.wait_for_selector("#view-edge article.card .pk-chart .line-adj", timeout=25000)
                read = "(s) => document.querySelector(s).innerText"
                got["tiles"] = page.locator("#view-edge article.card .pk-chart .form-tile").count()
                got["old"] = page.locator("#view-edge article.card:not(.game-bet) .prop-analysis").count()
                got["line0"] = page.evaluate(read, "#view-edge article.card .la-read")
                page.locator("#view-edge article.card .la-step[data-d='1']").first.click()
                page.wait_for_timeout(300)
                got["line1"] = page.evaluate(read, "#view-edge article.card .la-read")
                got["errs"] = errs
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["tiles"] >= 5 and got["old"] == 0, got
    assert got["line0"].startswith("Over 1.5") and got["line1"].startswith("Over 2.5"), got
    assert not got["errs"], got["errs"]


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
