"""Each product page leads with its own line in the Record's language, and says so when it is losing.

9 December 2026, the December audit's section 11 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Every product's page leads with
its own line in the Record's language ('hit X% · we said Y% · the price said Z%'), plus units", "Parlay and SGPX
units carry the 'graded at our take price' label", and "When a product is losing over a meaningful sample, its page
says so plainly and points to what is working". What is held here:
  * the ledger's product summary carries what we said (`said`, the mean chance on the decided bets), and the Long
    Shots' league rows carry it with the price's break-even;
  * the export writes `product_lines` from the Record page's own blocks (Most Likely, the Edge board alone, the report
    picks, Over/Under, the Pick of the Day, the Long Shots, and the Record page's two parlay families at our take
    price), in the slim copy the product pages read;
  * js/prodline.js draws a league's line on each of those pages, Best Parlays carrying the game parlays and the SGPX,
    and a product down over its sample says so and names what is up at real prices (a take-price family is not);
  * it is loaded only when a product page opens (app.js prodLine on a view switch and a redraw), never on the first
    visit, and the installed app and the server's trimmed copies keep it.

Run directly: `python3 tests/test_each_product_page_leads_with_its_record_line.py`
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

from engine import ledger  # noqa: E402

JS = (ROOT / "web" / "js" / "prodline.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

#: The record's own blocks for the NHL, as the export holds them.
RAW = {
    "likely_by_sport": {"nhl": {"settled": 3875, "win_rate": 0.649, "said": 0.638, "breakeven": 0.660,
                                "net_units": -5.70, "recent": []}},
    "report_by_sport": {"nhl": {"settled": 772, "win_rate": 0.670, "said": 0.66, "breakeven": 0.673,
                                "net_units": 2.10}},
    "overunder_by_sport": {"nhl": {"settled": 0, "open": 4, "net_units": 0}},
    "by_sport": {"nhl": {"pooled": {"edge": {"settled": 40, "win_rate": 0.5, "said": 0.55, "breakeven": 0.52,
                                             "net_units": -1.0}}},
                 "ufc": {"overall": {"settled": 46, "wins": 18, "win_rate": 0.391304347826087,
                                     "breakeven": 0.355965940537596, "said": 0.4272, "units_staked": 11.31,
                                     "net_units": 2.03}}},
    "longshots": {"by_sport": {"nhl": {"n": 410, "w": 50, "net_u": 12.5, "said": 0.131, "breakeven": 0.118}}},
    "game_parlay_record": {"nhl": {"two": {"graded": 393, "wins": 185, "chance": 0.471, "net_units": 23.45},
                                   "three": {"graded": 424, "wins": 147, "chance": 0.316, "net_units": 61.96},
                                   "scorers": {"graded": 410, "wins": 42, "chance": 0.111, "net_units": -8.45},
                                   "sgpx_props": {"graded": 46, "wins": 14, "chance": 0.258, "net_units": 6.16},
                                   "sgpx_td": {"graded": 51, "wins": 14, "chance": 0.102, "net_units": 65.74},
                                   "sgpx_day_props": {"graded": 0, "wins": 0, "chance": None, "net_units": 0}}},
}


def _node(rec: dict, expr: str) -> str:
    node = shutil.which("node") or "/opt/node22/bin/node"
    prog = ("const window = {}; const state = { sport: 'nhl', view: 'likely' };"
            "const escapeHtml = (s) => String(s); const lgCode = (s) => String(s).toUpperCase();\n" + JS
            + f"\nconst REC = {json.dumps(rec)};\nprocess.stdout.write({expr});")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(prog)
    try:
        got = subprocess.run([node, f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    assert got.returncode == 0, got.stderr[-1200:]
    return got.stdout


def _bet(conn, cat, status, p, odds, pnl, player):
    conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
                 "stake_units, status, pnl_units, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 ("2026-12-07T12:00", "nhl", "2026-12-07", "2026-12-07", player, "sog", "OVER", 2.5, "FanDuel",
                  odds, p, 1.0, status, pnl, cat))


def test_the_ledger_says_what_we_said():
    with tempfile.TemporaryDirectory() as d:
        conn = ledger.connect(os.path.join(d, "ledger.db"))
        for i, (status, p) in enumerate((("won", 0.6), ("lost", 0.7), ("push", 0.9))):
            _bet(conn, "main", status, p, -150, 0.0, f"P{i}")
        _bet(conn, "longshot", "won", 0.2, 400, 4.0, "L1")
        _bet(conn, "longshot", "lost", 0.1, 900, -1.0, "L2")
        conn.commit()
        assert abs(ledger.performance(conn, "nhl")["said"] - 0.65) < 1e-9, \
            "the decided bets' chances only (a push is neither)"
        ls = ledger.longshot_report(conn)["by_sport"]["nhl"]
        assert ls["n"] == 2 and abs(ls["said"] - 0.15) < 1e-9 and abs(ls["breakeven"] - 0.15) < 1e-9, ls
        conn.close()


def test_the_lines_are_the_records_own_numbers():
    pl = ledger.product_lines(RAW)
    assert pl["likely"]["nhl"] == {"settled": 3875, "win_rate": 0.649, "said": 0.638, "breakeven": 0.66,
                                   "net_units": -5.7}
    assert pl["edge"]["nhl"]["settled"] == 40, "the Edge board alone, the Record's Edge row"
    assert pl["longshots"]["nhl"] == {"settled": 410, "win_rate": 0.122, "said": 0.131, "breakeven": 0.118,
                                      "net_units": 12.5}
    assert "nhl" not in pl.get("overunder", {}), "nothing settled, no line"
    gp = pl["parlays"]["nhl"]
    assert gp["settled"] == 1227 and gp["net_units"] == 76.96 and gp["take"] is True, \
        "the Record page's game-parlay family: two, three and the scorers"
    assert abs(gp["said"] - (393 * .471 + 424 * .316 + 410 * .111) / 1227) < 1e-4
    sg = pl["sgpx"]["nhl"]
    assert sg["settled"] == 97 and sg["net_units"] == 71.9 and sg["take"] is True
    assert "product_lines" not in ledger.RECORD_PAGE_ONLY, "the product pages read the slim copy"


def test_the_export_writes_them_into_the_slim_copy():
    with tempfile.TemporaryDirectory() as d:
        conn = ledger.connect(os.path.join(d, "ledger.db"))
        _bet(conn, "likely", "won", 0.7, -200, 0.5, "A")
        _bet(conn, "likely", "lost", 0.6, -150, -1.0, "B")
        conn.commit()
        ledger.export_json(conn, os.path.join(d, "record.json"))
        head = json.load(open(os.path.join(d, "record_head.json")))
        line = head["product_lines"]["likely"]["nhl"]
        assert line["settled"] == 2 and line["said"] == 0.65 and line["net_units"] == -0.5, line
        conn.close()


def test_the_line_in_the_records_language_and_the_losing_note():
    rec = {"product_lines": ledger.product_lines(RAW)}
    likely = _node(rec, "window.QBProdLine.lineHTML(REC, 'likely', 'nhl')")
    assert likely.startswith("<b>Most Likely, NHL:</b> hit 64.9% · we said 63.8% · the price said 66.0% · "
                             "−5.70u on 3,875 settled."), likely
    assert '<span style="color:var(--bad)">Losing over this sample.</span>' in likely
    assert likely.endswith(" Up in the NHL: Game report picks +2.10u, Long shots +12.50u."), \
        "it points to what is up at real prices; a take-price family is not named"
    parlays = _node(rec, "window.QBProdLine.lineHTML(REC, 'parlays', 'nhl')")
    assert parlays == ("<b>Game parlays, NHL:</b> hit 30.5% · we said 29.7% · +76.96u at our take price "
                       "on 1,227 settled."), parlays
    sgpx = _node(rec, "window.QBProdLine.lineHTML(REC, 'sgpx', 'nhl')")
    assert sgpx.startswith("<b>SGPX parlays, NHL:</b> hit 28.9% · we said 17.6% · +71.90u at our take price"), sgpx
    edge = _node(rec, "window.QBProdLine.lineHTML(REC, 'edge', 'nhl')")
    assert "Losing" not in edge, "40 settled is under the sample a verdict needs"
    assert edge.endswith(" Not proven yet: on 40 settled, one standard error is ±6.08u."), \
        "a small sample's units with their swing: sqrt(40 x .5 x .5) / .52"
    assert "Not proven yet" not in likely and "Not proven yet" not in parlays, \
        "past the sample, and a take-price family has no price to swing at"
    assert _node(rec, "window.QBProdLine.lineHTML(REC, 'overunder', 'nhl')") == ""
    views = json.loads(_node(rec, "JSON.stringify(window.QBProdLine.PL_VIEWS)"))
    assert views["bestparlays"] == ["parlays", "sgpx"] and views["potd"] == ["potd"] \
        and views["longshots"] == ["longshots"] and views["ufc"] == ["ufc"]


def test_the_ufc_page_says_how_few_fights_and_how_far_they_swing():
    # docs/MODEL_AUDIT_UFC.md fix 3: 46 fights at +181 cannot tell skill from luck, and the page says so in numbers.
    pl = ledger.product_lines(RAW)
    assert pl["ufc"]["ufc"] == {"settled": 46, "win_rate": 0.3913, "said": 0.4272, "breakeven": 0.356,
                                "net_units": 2.03, "staked": 11.31}, pl["ufc"]
    rec = {"product_lines": pl}
    ufc = _node(rec, "window.QBProdLine.lineHTML(REC, 'ufc', 'ufc')")
    assert ufc == ("<b>Fight picks, UFC:</b> hit 39.1% · we said 42.7% · the price said 35.6% · +2.03u on 46 settled. "
                   "Not proven yet: on 46 settled, one standard error is ±2.29u."), ufc
    assert 'p === "ufc" ? "ufc" : state.sport' in JS, "the UFC page reads the UFC whatever league is picked"


def test_it_loads_only_when_a_product_page_opens_and_the_app_keeps_it():
    body = APP[APP.index("function prodLine() {"):APP.index("function roomCall(")]
    assert 'loadRoom("js/prodline.js")' in body
    assert ('["likely", "edge", "reportpicks", "props", "bestparlays", "potd", "longshots", "ufc"].includes(state.view)'
            in body)
    sw = APP[APP.index("function _switchViewNow("):]
    assert "setTimeout(prodLine, 0);" in sw[:sw.index("\n}\n")]
    ra = APP[APP.index("function renderAll() {"):]
    assert "  prodLine();\n" in ra[:ra.index("\n}\n")]
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert "prodline.js" not in html, "never on the first visit"
    assert '"/js/prodline.js",' in (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
    from engine import shrink
    assert "js/prodline.js" in shrink.FILES
    assert "/js/prodline.js" in (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
