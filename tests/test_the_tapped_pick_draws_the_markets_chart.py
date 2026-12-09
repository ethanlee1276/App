"""The pick a tap opened draws the markets' chart, with a line the reader moves (9 December 2026).

Ethan, over a player's page: "some player pages are stil using the old charts with no line too move so fix that ...
we should not still have old shit on the site that's been replaced with new shit already". The pick heading the page
(js/detail.js pickOnPlayerHTML) drew the old `propAnalysis` block while every market card under it drew the new one
(app.js pricedProfileHTML: form tiles, the bars at the line, js/playerpage.js's slider under them). The pick and the
standalone pick page (renderPropPage) draw the same now, at the pick's own line and side:
  * form tiles, from the row's own form or, where it carries none, off its games as a history card reads them;
  * the bars, marked `data-pick`, its row kept in window._pickRows;
  * the slider, attached by playerpage.js (plrTappedInto; the pick page loads that room for it), which finds a pick's
    row there and keys its moved line apart (lineAdjKey's "pick|"), so the same market's card below, often at the
    book's main number, moves on its own.

    python3 tests/test_the_tapped_pick_draws_the_markets_chart.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
PAGE = (ROOT / "web" / "js" / "playerpage.js").read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 2]


def test_the_pick_chart_is_the_markets_chart_marked_as_the_picks():
    # the pick page hands its row to the chart every prop card draws (app.js pickChart, 9 December 2026)
    assert "pickChart({ ...v, logs })" in _fn(DETAIL, "pickChartHTML")
    chart = _fn(APP, "pickChart")
    assert "propAnalysis" not in chart
    assert "formTiles([" in chart and "gamelogBars(vals, {" in chart and "side: row.side" in chart
    assert 'data-pick="1"' in chart and "window._pickRows" in chart
    assert "row.form && row.form.last5 != null ? row.form : { last1: meanOf(vals.slice(0, 1))" in chart
    # the slider comes with the meters, for the pick page and every board alike
    assert "fillMeters(host)" in _fn(DETAIL, "renderPropPage")
    meters = _fn(APP, "fillMeters")
    assert 'loadRoom("js/playerpage.js", "css/playerpage.css")' in meters and "lineAdjFill(host)" in meters


def test_the_slider_finds_a_picks_row_and_keys_it_apart():
    assert "const lineAdjKey = (r) => `${r.pick ? \"pick|\" : \"\"}${r.player}|${r.market_label || r.market}`;" in PAGE
    row = _fn(PAGE, "lineAdjRowOf")
    assert "if (pick) return (window._pickRows && window._pickRows.get(`${player}|${mkt}`)) || null;" in row
    assert "!!spark.dataset.pick" in _fn(PAGE, "lineAdjFill")
    assert "!!box.dataset.pick" in _fn(PAGE, "lineAdjSet") and '.closest(".profile, .pk-chart")' in _fn(PAGE, "lineAdjSet")
    assert 'box.closest(".profile, .pk-chart")' in _fn(PAGE, "lineAdjDraw")
    assert "${r.pick ? ' data-pick=\"1\"' : \"\"}" in _fn(PAGE, "lineAdjHTML")
    assert "lineAdjFill(slot);" in _fn(PAGE, "plrTappedInto")


def test_in_a_browser_the_picks_line_moves_and_the_markets_card_stays():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    import rendercheck
    harness = importlib.import_module("test_a_tapped_pick_opens_the_player_page")
    board = harness.CARD._board()
    row = board["most_likely"][0]
    logs = [{"week": w, "opponent": "NO", "home": True, "value": v} for w, v in ((9, 3), (8, 2), (7, 4), (6, 1), (5, 3))]
    row["logs"], row["recent_values"] = logs, [g["value"] for g in logs]
    body = json.dumps(board)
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
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                     "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); "
                                     "localStorage.setItem('qb_welcome_v1', '1'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#likely", wait_until="load")
                page.wait_for_selector("#view-likely .ob-card .ob-ring", timeout=20000)
                page.locator("#view-likely .ob-card .ob-ring").first.click()
                page.wait_for_selector(".plr-tapped .pk-chart .line-adj", timeout=20000)
                read = "(s) => document.querySelector(s).innerText"
                got = {"pick0": page.evaluate(read, ".plr-tapped .la-read"),
                       "tiles": page.locator(".plr-tapped .pk-chart .form-tile").count(),
                       "old": page.locator(".plr-tapped .pa-tile").count()}
                page.locator(".plr-tapped .pk-chart .la-step[data-d='1']").first.click()
                page.wait_for_timeout(300)
                got["pick1"] = page.evaluate(read, ".plr-tapped .la-read")
                got["market"] = page.evaluate("() => [...document.querySelectorAll('.plr-tonight .la-read')]"
                                              ".map((e) => e.innerText)")
                got["errs"] = errs
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert got["tiles"] == 5 and got["old"] == 0, got
    assert got["pick0"].startswith("Over 1.5") and got["pick1"].startswith("Over 2.5"), got
    assert got["market"] and all(m.startswith("Over 1.5") for m in got["market"]), "the market's card moved too"
    assert not got["errs"], got["errs"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"{len(tests)} tests passed.")
