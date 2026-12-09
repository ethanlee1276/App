"""The main record holds the game reports and the SGPX (8 December 2026).

Ethan: "make sure all the game reports records and roi and all that shit is wrapped into the main record and also
all the sgpx records is wrapped into the main record too."

The Record page led with the picks we stake, and kept the game reports' book, every game's parlays and the SGPX
tickets in sections of their own, in no headline. What these hold:

  * the game reports' own picks are the report book's rows no headline book holds at a stake (ledger.REPORT_OWN):
    a card pick is a Most Likely pick too, and that one counts once, where the board's picks count;
  * the tickets are counted as the Record page's parlay cards count them (parlayledger.ticket_totals): each game's
    set at its start, won or lost, the bench out, one unit a ticket, each on its calendar day;
  * the export ships those three parts overall and per league (ledger.everything_parts);
  * the page leads with the record it led with plus the three parts, its parts named on the tile, so it adds up;
    the record it adds to follows under its own name; a window cuts every part to its days, as the headline is;
  * the masthead's running ROI is that record's.

    python3 tests/test_the_main_record_holds_the_reports_and_sgpx.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from engine import ledger, parlayledger  # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

APP = app_js()
LEDGER = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")

_INS = ("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, hit_prob, "
        "grade, stake_units, stake_dollars, status, category, pnl_units) "
        "VALUES ('t',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


def _bet(conn, cat, player, status, *, side="OVER", stake=0.1, odds=-110, sport="nba", date="2026-12-01"):
    win = stake * (100 / abs(odds) if odds < 0 else odds / 100)
    pnl = win if status == "won" else -stake if status == "lost" else 0.0
    conn.execute(_INS, (sport, date, date, player, "points", side, 20.5, odds, 0.6, "",
                        stake, 0.0, status, cat, round(pnl, 4)))


def _ticket(conn, source, status, *, sport="nba", date="2026-12-01", at_start=1, pnl=None, ts="2026-12-01T12:00:00"):
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    pnl = (2.5 if status == "won" else -1.0 if status == "lost" else None) if pnl is None else pnl
    conn.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, status, pnl_units, "
                 "notional_units, at_start) VALUES (?,?,?,?,'same_game',3,?,?,?,1.0,?)",
                 (ts, sport, date, f"k{n}", source, status, pnl, at_start))


def _journal():
    conn = ledger.connect(":memory:")
    parlayledger.ensure_schema(conn)
    # The board holds A at a stake: the report's copy of A is the board's to count.
    _bet(conn, "likely", "Pick A", "won")
    _bet(conn, "report", "Pick A", "won")
    # Only a report posts B (lost) and D (won): its own picks.
    _bet(conn, "report", "Pick B", "lost")
    _bet(conn, "report", "Pick D", "won")
    # The board holds C at no stake (a row that was never a bet): the report's C is its own.
    _bet(conn, "likely", "Pick C", "won", stake=0.0)
    _bet(conn, "report", "Pick C", "won")
    # The other side of A is another pick.
    _bet(conn, "report", "Pick A", "lost", side="UNDER")
    # Each game's parlays: two counted, one replaced before its game (not at its start), one open.
    _ticket(conn, "game_three", "won")
    _ticket(conn, "game_two", "lost", date="2026-12-02", ts="2026-12-02T12:00:00")
    _ticket(conn, "game_three", "won", at_start=None)
    _ticket(conn, "game_three", "open")
    # An NFL ticket keyed by its week sits on the day it was journaled.
    _ticket(conn, "game_td", "won", sport="nfl", date="2026-W14", ts="2026-12-07T09:00:00", pnl=4.0)
    # The SGPX tickets, apart.
    _ticket(conn, "sgpx_props", "won", pnl=6.0)
    _ticket(conn, "sgpx_day_td", "lost")
    _ticket(conn, "sgpx2_props", "void", pnl=0.0)
    conn.commit()
    return conn


def test_the_game_reports_own_picks_are_the_ones_no_board_holds():
    conn = _journal()
    p = ledger.performance(conn, "nba", category=(ledger.REPORT_OWN,))
    # B lost, D won, C won (the board's C was staked at nothing), A's UNDER lost; A's OVER is the board's.
    assert (p["wins"], p["losses"], p["settled"]) == (2, 2, 4), p
    whole = ledger.performance(conn, "nba", category=ledger.REPORT_CATEGORY)
    assert whole["settled"] == 5, "the report book itself still holds every pick it posted"
    # With the headline's books, each pick once: A counted at the board's row.
    both = ledger.performance(conn, "nba", category=ledger.POOLED_BOOKS + (ledger.REPORT_OWN,))
    assert both["settled"] == 5 and both["wins"] == 3, both


def test_the_tickets_count_as_their_cards_do():
    conn = _journal()
    g = parlayledger.ticket_totals(conn)
    o = g["overall"]
    assert (o["settled"], o["wins"], o["losses"]) == (3, 2, 1), o
    assert o["net_units"] == 5.5 and o["units_staked"] == 3.0 and o["roi"] == round(5.5 / 3, 4)
    assert set(g["by_sport"]) == {"nba", "nfl"}
    assert g["by_sport"]["nfl"]["curve"][0]["date"] == "2026-12-07", "a week-labelled ticket sits on its day"
    days = [p["date"] for p in g["by_sport"]["nba"]["curve"]]
    assert days == ["2026-12-01", "2026-12-02"] and g["by_sport"]["nba"]["curve"][-1]["cum_u"] == 1.5
    # The cards' own count agrees, kind by kind.
    rec = parlayledger.game_parlay_record(conn)
    cards = sum(b["graded"] for kinds in rec.values() for b in kinds.values())
    assert cards == o["settled"]
    assert round(sum(b["net_units"] for kinds in rec.values() for b in kinds.values()), 2) == o["net_units"]
    x = parlayledger.ticket_totals(conn, parlayledger.SGPX_SOURCES)["overall"]
    assert (x["settled"], x["wins"], x["net_units"]) == (2, 1, 5.0), "a void ticket is neither"
    assert parlayledger.ticket_totals(conn, since="2026-12-02")["overall"]["settled"] == 2


def test_the_export_ships_the_parts_overall_and_per_league():
    conn = _journal()
    ev = ledger.everything_parts(conn, sports=("nba", "nfl", "ufc"))
    assert set(ev["overall"]) == {"report_own", "game_parlays", "sgpx"}
    assert ev["overall"]["report_own"]["settled"] == 4 and ev["overall"]["game_parlays"]["settled"] == 3
    assert ev["by_sport"]["nfl"]["sgpx"]["settled"] == 0, "a league with none says none"
    assert "ufc" not in ev["by_sport"], "a league with a book of its own keeps its record apart"
    for part in ev["overall"].values():
        assert set(part) == set(ledger.EVERYTHING_FIELDS) | {"curve"}
    assert '"everything": _everything["overall"],' in LEDGER
    assert '"everything": _everything["by_sport"].get(sp) or {}}' in LEDGER


def _fn(name):
    for head in (f"function {name}(", f"async function {name}("):
        if head in APP:
            i = APP.index(head)
            return APP[i:APP.index("\n}\n", i) + 2]
    raise AssertionError(name)


def _const(name):
    i = APP.index(f"const {name} = ")
    return APP[i:APP.index("];\n", i) + 3]


STUBS = ("const MINUS='\\u2212';const escapeHtml=(x)=>String(x==null?'':x);"
         "let _recMinGraded=30;const zenoMoney=(v)=>'$'+Number(v).toFixed(2);"
         "const pikkitBadgeHTML=()=>'[pikkit]';const trueMinus=(s)=>s;\n")


def _node(body: str, call: str, arg):
    if not shutil.which("node"):
        return None
    path = os.path.join(tempfile.mkdtemp(), "h.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(STUBS + body + "\nconst a=JSON.parse(process.argv[2]);"
                 f"process.stdout.write(JSON.stringify({call}));")
    out = subprocess.run(["node", path, json.dumps(arg)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


STAKED = {"settled": 100, "wins": 60, "losses": 40, "pushes": 0, "units_staked": 100.0, "net_units": 8.0,
          "roi": 0.08, "rule": 4, "tracked": 50}
PARTS = {"report_own": {"settled": 40, "wins": 22, "losses": 18, "pushes": 0, "units_staked": 4.0, "net_units": -0.4,
                        "roi": -0.1, "curve": []},
         "game_parlays": {"settled": 30, "wins": 10, "losses": 20, "pushes": 0, "units_staked": 30.0,
                          "net_units": 12.0, "roi": 0.4, "curve": []},
         "sgpx": {"settled": 10, "wins": 3, "losses": 7, "pushes": 0, "units_staked": 10.0, "net_units": 6.0,
                  "roi": 0.6, "curve": []}}
BODY = (_const("EVERYTHING_PARTS") + _fn("everythingTotals") + _fn("recFloor") + _fn("sameTally")
        + _fn("recordRibbonsHTML"))


def _text(html):
    return None if html is None else re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_record_adds_up_to_its_parts():
    got = _node(BODY, "everythingTotals(a.base, a.parts)", {"base": STAKED, "parts": PARTS})
    if got is None:
        return
    assert (got["settled"], got["wins"], got["losses"]) == (180, 95, 85)
    assert got["net_units"] == 25.6 and got["units_staked"] == 144.0
    assert abs(got["roi"] - 25.6 / 144.0) < 1e-9
    assert _node(BODY, "everythingTotals(a, {})", STAKED) is None, "no part graded, no second record"


def test_the_page_leads_with_the_main_record_and_names_its_parts():
    page = _text(_node(BODY, "recordRibbonsHTML(a.rec, a.ov, [], { parts: true })",
                       {"rec": {"everything": PARTS}, "ov": STAKED}))
    if page is None:
        return
    main = page.index("Our record · picks, game reports, parlays and SGPX")
    own = page.index("The picks we stake · on their own")
    assert main < own, page
    assert "180-85" not in page and "95-85" in page
    # units first since 8 December: the big number is the units, the ROI first under it
    assert "95-85 +25.6u" in page, page
    assert "% ROI · 180 graded · staked picks +8.0u · game reports’ own picks −0.4u · game parlays +12.0u" in page
    assert "SGPX +6.0u" in page
    # Without the parts the page reads as it did.
    plain = _text(_node(BODY, "recordRibbonsHTML(a.rec, a.ov, [], { parts: true })", {"rec": {}, "ov": STAKED}))
    assert "Our record · the picks we stake" in plain and "game parlays" not in plain
    # A page that leads with another record adds to that one and says so.
    lk = _text(_node(BODY, "recordRibbonsHTML(a.rec, a.ov, [], { parts: true })",
                     {"rec": {"everything": PARTS, "everything_base": {**STAKED, "rule": None},
                              "everything_word": "Most Likely picks"}, "ov": {"settled": 0}}))
    assert "Most Likely picks +8.0u" in lk


def test_a_window_cuts_every_part_to_its_days():
    rec_js = APP[APP.index("function recEverythingCut("):]
    rec_js = rec_js[:rec_js.index("\n}\n") + 2]
    body = _const("EVERYTHING_PARTS") + _fn("recRangeTotals") + rec_js
    curve = [{"date": "2026-12-01", "n": 2, "w": 1, "l": 1, "staked": 2.0, "day_u": 1.5, "cum_u": 1.5},
             {"date": "2026-12-05", "n": 1, "w": 1, "l": 0, "staked": 1.0, "day_u": 2.5, "cum_u": 4.0}]
    got = _node(body, "recEverythingCut(a, '2026-12-03')", {"game_parlays": {"settled": 3, "curve": curve},
                                                           "sgpx": {"settled": 1, "curve": curve[:1]}})
    if got is None:
        return
    assert got["game_parlays"]["settled"] == 1 and got["game_parlays"]["net_units"] == 2.5
    assert got["sgpx"]["settled"] == 0, "nothing in the window counts nothing"
    whole = _node(body, "recEverythingCut(a, '')", {"sgpx": {"settled": 1, "curve": curve}})
    assert whole["sgpx"]["settled"] == 1


def test_the_page_and_the_masthead_read_the_same_record():
    rr = APP[APP.index("async function renderRecord(") if "async function renderRecord(" in APP
             else APP.index("function renderRecord("):]
    assert "everything_base: winO || pc.o," in rr, "the record the page leads with, or its window"
    assert "everything: recEverythingCut(src.everything, winO ? from : \"\")," in rr, "the scope's own parts"
    st = _fn("renderStandingRecord")
    assert "everythingTotals(base, rec.everything)" in st



def _masthead(rec):
    """The masthead's line (renderStandingRecord) for a record, as its HTML, or None without node."""
    if not shutil.which("node"):
        return None
    body = (STUBS + "const els = { 'standing-record': { innerHTML: '' }, 'mb-rec': { textContent: '', classList: "
            "{ toggle() {} } } }; const document = { getElementById: (id) => els[id] }; let REC = null;"
            "const loadRecordOnce = async () => REC;"
            "const signedPct = (x) => trueMinus(`${x >= 0 ? '+' : ''}${(x * 100).toFixed(1)}%`);\n"
            + _const("EVERYTHING_PARTS") + _fn("everythingTotals") + _fn("recFloor") + _fn("fmtRoi")
            + "async " + _fn("renderStandingRecord"))  # _fn finds it from "function", past its "async"
    path = os.path.join(tempfile.mkdtemp(), "m.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body + f"\nREC = {json.dumps(rec)};\n"
                 "renderStandingRecord().then(() => process.stdout.write(els['standing-record'].innerHTML));")
    out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return _text(out.stdout)


def test_its_parlays_and_sgpx_say_they_are_at_our_take_price():
    """The December audit's section 11 (9 December 2026): "Parlay and SGPX units carry the 'graded at our take price'
    label until real quotes back them." Their units are our fair price plus 5%, not a book's, so the total holding
    them says so on its tile, and the masthead's promise ("every pick journaled at its real book price") says which
    part is not. A total with no parlay or SGPX in it says nothing of the kind."""
    page = _text(_node(BODY, "recordRibbonsHTML(a.rec, a.ov, [], { parts: true })",
                       {"rec": {"everything": PARTS}, "ov": STAKED}))
    if page is None:
        return
    assert "SGPX +6.0u · parlays and SGPX at our take price" in page, page
    own = {"report_own": PARTS["report_own"]}
    plain = _text(_node(BODY, "recordRibbonsHTML(a.rec, a.ov, [], { parts: true })",
                        {"rec": {"everything": own}, "ov": STAKED}))
    assert "take price" not in plain, plain
    top = _masthead({"overall": STAKED, "everything": PARTS})
    assert ("Every pick journaled at its real book price and graded in public; the parlays and SGPX at our take "
            "price.") in top, top
    assert "+25.60u on 144.0u staked" in top, "the same total as the Record's"
    assert "graded in public." in _masthead({"overall": STAKED, "everything": own})
    assert "graded in public." in _masthead({"overall": STAKED}), "no parts, the promise as it was"

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
