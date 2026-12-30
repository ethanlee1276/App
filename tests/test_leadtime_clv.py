"""Does betting EARLY beat the close? The book now measures it.

Ethan, 2026-08-31: "make the model better… making more money and
winning more." The models rank well and show no edge over the CLOSING
price — but nobody has to bet the close. Every journaled pick carries
`lead_min` and, settled, the closing price beside the price taken; if
picks made days out consistently beat the close while same-day picks do
not, "bet Tuesday, not Sunday" becomes the book's own measured
instruction — the one kind of edge a small operation can keep, because
it comes from WHEN, not from out-modelling the market.

Run directly: `python3 tests/test_leadtime_clv.py`
"""

import os
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger
from engine.clvboard import leadtime, leadtime_lines, LEAD_BUCKETS


def _conn(rows):
    c = ledger.connect(":memory:")
    for i, r in enumerate(rows):
        # `[{...}] * 45` is 45 references to ONE dict — copy before
        # naming, or every row shares player P0 and the unique key balks.
        r = dict(r)
        r.setdefault("player", f"P{i}")
        c.execute(
            "INSERT INTO bets (sport, date, player, market, side, line, "
            "book, odds, closing_odds, lead_min, status, category, "
            "stake_units) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("nfl", "2026-09-13", r.get("player", "P"), "anytime_td",
             "over", 0.5, "dk", r["odds"], r.get("closing_odds"),
             r["lead_min"], r.get("status", "won"),
             r.get("category", "main"), 1.0))
    c.commit()
    return c


def test_early_winners_and_late_losers_land_in_their_buckets():
    """+150 closing at +120 is positive CLV (the market came to us);
    +150 closing at +180 is negative. 2+ days out gets the good ones,
    under-2h the bad — the exact split the instrument exists to see."""
    rows = ([{"odds": 150, "closing_odds": 120, "lead_min": 4000}] * 45
            + [{"odds": 150, "closing_odds": 180, "lead_min": 60}] * 45)
    got = leadtime(_conn(rows))
    by = {b["label"]: b for b in got["buckets"]}
    early, late = by["2+ days out"], by["under 2 hours"]
    assert early["settled"] == 45 and late["settled"] == 45
    assert early["avg_clv"] > 0 and early["verdict"] == "beats the close"
    assert late["avg_clv"] < 0 and late["verdict"] == "loses to the close"


def test_below_the_floor_the_counts_print_and_the_call_is_refused():
    rows = [{"odds": 150, "closing_odds": 120, "lead_min": 4000}] * 10
    got = leadtime(_conn(rows))
    early = [b for b in got["buckets"] if b["label"] == "2+ days out"][0]
    assert early["with_close"] == 10 and early["avg_clv"] is not None
    assert early["verdict"] is None, "a 10-close verdict is noise spoken aloud"


def test_a_pick_with_no_close_counts_as_settled_but_not_graded():
    rows = [{"odds": 150, "closing_odds": None, "lead_min": 4000}] * 5
    got = leadtime(_conn(rows))
    early = [b for b in got["buckets"] if b["label"] == "2+ days out"][0]
    assert early["settled"] == 5 and early["with_close"] == 0
    assert early["avg_clv"] is None


def test_the_likely_book_is_graded_apart_from_the_staked_one():
    rows = ([{"odds": 150, "closing_odds": 120, "lead_min": 4000}] * 3
            + [{"odds": 150, "closing_odds": 120, "lead_min": 4000,
                "category": "likely"}] * 7)
    c = _conn(rows)
    assert leadtime(c, "main")["buckets"][0]["settled"] == 3
    assert leadtime(c, "likely")["buckets"][0]["settled"] == 7


def test_the_buckets_tile_the_whole_timeline():
    """No lead time may fall between buckets — a pick that vanishes from
    every row is the silent-census bug in a new coat."""
    edges = sorted((lo, hi) for lo, hi, _ in LEAD_BUCKETS)
    assert edges[0][0] == 0
    for (lo1, hi1), (lo2, _) in zip(edges, edges[1:]):
        assert hi1 == lo2, (hi1, lo2)
    assert edges[-1][1] is None


def test_the_log_lines_name_both_books():
    c = _conn([{"odds": 150, "closing_odds": 120, "lead_min": 4000}])
    lines = "\n".join(leadtime_lines(c))
    assert "staked book" in lines and "likely book" in lines


def test_the_export_and_the_page_carry_it():
    with open(os.path.join(ROOT, "engine", "ledger.py"),
              encoding="utf-8") as f:
        led = f.read()
    assert '"clv_leadtime": _clv_leadtime(conn, since),' in led
    app = app_js()
    assert "function recLeadtimeSection(lt)" in app
    assert "recLeadtimeSection(d.clv_leadtime)" in app
    with open(os.path.join(ROOT, "engine", "maintenance.py"),
              encoding="utf-8") as f:
        mnt = f.read()
    assert "leadtime_lines" in mnt


def test_the_printed_unit_is_probability_points_like_the_record_tool():
    """Ethan's droplet run, 2026-09-02: this view and engine/mlbrecord
    "print the same number a hundred times apart" — +0.02pt here,
    +2.17pts there. Both print points now; the fraction stays in
    `avg_clv` for callers, `avg_clv_pts` is what renders."""
    rows = [{"odds": 150, "closing_odds": 120, "lead_min": 4000}] * 45
    c = _conn(rows)
    early = leadtime(c)["buckets"][0]
    # +150 → .4000, +120 → .4545: +5.45 points
    assert abs(early["avg_clv"] - 0.0545) < 1e-3
    assert abs(early["avg_clv_pts"] - 5.45) < 0.01
    text = "\n".join(leadtime_lines(c))
    assert "+5.45pts" in text and "+0.05pt" not in text


def test_the_page_prints_points_and_says_how_many_closed_level():
    """30 December 2026: the Record printed the fraction under words that call it probability points ("+0.02" for the
    +1.61 points of bets placed two days out), and "43%" of bets beating the close beside "beats the close", with
    nothing said of the ones that closed at the very price we took. The page's own function runs here in node.
    CONTROL: before it nothing counts the bets that closed level; with that alone, the page prints "+0.02" for +2.1."""
    import json
    import shutil
    import subprocess
    rows = ([{"odds": 150, "closing_odds": 120, "lead_min": 90}] * 20      # +5.45 points each
            + [{"odds": 150, "closing_odds": 150, "lead_min": 90}] * 24 + [{"odds": 150, "closing_odds": 155, "lead_min": 90}] * 6)
    got = leadtime(_conn(rows))
    b = [x for x in got["buckets"] if x["settled"]][0]
    assert (b["beat_close"], b.get("level_close"), b["verdict"]) == (0.4, 0.48, "beats the close"), b
    node = shutil.which("node")
    if not node:
        return
    rec = open(os.path.join(ROOT, "web", "js", "record.js"), encoding="utf-8").read()
    at = rec.index("function recLeadtimeSection(")
    fn = rec[at:rec.index("\n}\n", at) + 3]
    out = subprocess.run([node, "-"], text=True, capture_output=True, timeout=60, input=
                         "const escapeHtml=(s)=>String(s);" + fn + "console.log(recLeadtimeSection(" + json.dumps({"main": got}) + "))")
    assert out.returncode == 0, out.stderr[-800:]
    assert ">+2.1</td>" in out.stdout, out.stdout
    assert '40% <span class="mini">48% level</span>' in out.stdout, out.stdout


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
