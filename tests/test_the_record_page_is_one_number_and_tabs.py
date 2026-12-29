"""The Record page is one number and its table, then a tab a record (8 December 2026).

Ethan, circling every tile's ROI on the Record page: "do we really need all of those shown? Like 18 different goddamn
record things. Like I feel like that could just be organized differently to where it doesn't look so cluttered and
gross ... figure out a better way to visualize and map that out and fix it." And before it: "add more pages and all
that shit to make it more organized and neat, so a user can go through and clearly see the record for anything they
want. I feel like you have to scroll a lot to see like the same game parlay records, any of that shit on any sport."

Seven ringed tiles became one hero (the record the page leads with, its units big) over one table of the records it
adds up; the records kept beside it fold under one line. The page under it is six tabs, and the parlays' eleven kinds
(37,000 px of the NFL's page on a phone) are one list where a tap opens a kind.

Run directly: `python3 tests/test_the_record_page_is_one_number_and_tabs.py`
"""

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
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
RCSS = (ROOT / "web" / "css" / "record.css").read_text(encoding="utf-8")
VIS = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _const(src, name):
    i = src.index(f"const {name} = ")
    return src[i:src.index(";\n", i) + 2]


def _node(body, call):
    if not shutil.which("node"):
        return None
    path = os.path.join(tempfile.mkdtemp(), "h.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body + f"\nprocess.stdout.write(JSON.stringify({call}));")
    out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


STUBS = ("const MINUS = '\\u2212'; const escapeHtml = (x) => String(x == null ? '' : x); let _recMinGraded = 30;"
         "const zenoMoney = (v) => '$' + Number(v).toFixed(2); const pikkitBadgeHTML = (t) => `[pikkit ${t}]`;"
         "const trueMinus = (s) => s; const toneOf = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');\n")
STAKED = {"settled": 120, "wins": 66, "losses": 54, "roi": 0.05, "net_units": 8.0, "units_staked": 160.0,
          "rule": "v4", "tracked": 1520}
PARTS = {"report_own": {"settled": 20, "wins": 9, "losses": 11, "roi": -0.2, "net_units": -0.4, "units_staked": 2.0},
         "game_parlays": {"settled": 30, "wins": 15, "losses": 15, "roi": 0.4, "net_units": 12.0, "units_staked": 30},
         "sgpx": {"settled": 10, "wins": 5, "losses": 5, "roi": 0.6, "net_units": 6.0, "units_staked": 10}}
REC_FIX = {"everything": PARTS, "min_graded": 30,
           "edge_board": {"settled": 90, "wins": 50, "losses": 40, "roi": 0.04, "net_units": 3.5},
           "likely_overall": {"settled": 520, "wins": 300, "losses": 220, "roi": -0.031, "net_units": -3.1,
                              "breakeven": 0.62, "avg_price": -162},
           "pooled_overall": {"settled": 612, "wins": 350, "losses": 262, "roi": 0.012, "net_units": 1.7},
           "zeno": {"overall": {"settled": 40, "wins": 12, "losses": 28, "roi": 0.2, "net_units": 30.0,
                                "profit": 300.0, "staked": 1500.0}, "unit_dollars": 10}}


def _summary(rec, ov, table=True):
    app = (_const(APP, "EVERYTHING_PARTS") + _fn(APP, "everythingTotals") + _fn(APP, "recFloor")
           + _fn(APP, "sameTally") + _fn(APP, "recordRibbonsHTML"))
    rec_js = "let _recAlsoOpen = false;\n" + _fn(REC, "recTableRow") + _fn(REC, "recordTableHTML")
    opts = "{ parts: true, table: true }" if table else "{ parts: true }"
    return _node(STUBS + app + rec_js + f"\nconst a = {json.dumps({'rec': rec, 'ov': ov})};",
                 f"recordRibbonsHTML(a.rec, a.ov, [], {opts})")


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def test_one_hero_over_one_table_and_the_rest_folded():
    got = _summary(REC_FIX, STAKED)
    if got is None:
        print("  SKIP node not installed")
        return
    assert got.count('class="rec-hero"') == 1, "one number leads"
    assert "hd-ring" not in got and "hd-ribbon" not in got, "no rings, no tiles"
    i = got.index('<div class="rec-hero"')
    hero = _text(got[i:got.index("</div>", i)])
    assert hero.startswith("Our record +25.6u"), hero
    assert "95-85" in hero and "% ROI" in hero and "180 graded" in hero, hero
    main = got[got.index("In our record"):got.index('<details class="rec-also"')]
    order = [main.index(w) for w in ("Staked picks", "Game reports’ own picks", "Game parlays", "SGPX")]
    assert order == sorted(order), "the record the hero adds up, then its parts in their order"
    assert "1,520 more tracked, not staked" in main
    assert "+12.0u" in main and "−0.4u" in main, "units first, signed with a true minus"
    also = got[got.index('<details class="rec-also"'):]
    assert '<details class="rec-also">' in got, "folded until a reader opens it"
    assert "4 more records kept beside it" in _text(also), _text(also)
    for name in ("Edge picks", "Most Likely", "As placed", "Zeno’s own bets"):
        assert name in also, name
    assert "57.7% hit" in also, "Most Likely is judged on its hit rate"
    assert "the site owner’s own tickets at real books" in also, "who Zeno is, on Zeno's own row"
    assert "+30.0u" in also and "$300.00 (1u = $10)" in also


def test_a_league_led_by_its_most_likely_picks_adds_them_up_once():
    """A league staking nothing yet leads with its Most Likely picks (recPageCurve): the table's first row in our
    record is them, the parts under it add up to the hero, and the Most Likely record is not said again beside it."""
    lo = {"settled": 520, "wins": 300, "losses": 220, "roi": 0.031, "net_units": 3.1, "units_staked": 100.0}
    rec = {"everything": PARTS, "everything_base": lo, "everything_word": "Most Likely picks", "min_graded": 30,
           "likely_overall": lo}
    got = _summary(rec, {"settled": 0})
    if got is None:
        return
    main = _text(got[got.index("In our record"):got.index("</table>", got.index("In our record"))])
    order = [main.index(w) for w in ("Most Likely picks", "Game reports’ own picks", "Game parlays", "SGPX")]
    assert order == sorted(order), main
    assert "Also tracked" not in got and got.count("300-220") == 1, "said once, in the record it adds up to"


def test_the_parts_are_rows_never_tiles():
    """Only the Record page asks for the parts, and it draws them as rows: no tile is built for them."""
    fn = _fn(APP, "recordRibbonsHTML")
    for gone in ('"Edge picks · on the price ladder"', '"Most Likely · tracked for its hit rate"',
                 '"Most Likely · every pick once"', '"As placed · before the Oct 31 stake rule"'):
        assert gone not in fn, gone
    assert 'return (opts || {}).table && typeof recordTableHTML === "function" ? recordTableHTML(rows)' in fn
    assert "function recordTableHTML(" not in APP and "function recordTableHTML(" in REC, \
        "the table is drawn by the page that asks for it"
    rr = _fn(REC, "renderRecord")
    assert rr.count("{ parts: true, table: true }") == 2, "both of the page's calls, the window's and the whole record's"


def test_the_tabs_and_the_chips():
    rooms = REC[REC.index("function _recordRooms("):]
    rooms = rooms[:rooms.index("\n}\n")]
    tabs = re.findall(r'\["(\w+)", "([^"]+)",\n', rooms)
    assert [t for t, _ in tabs][-6:] == ["receipts", "reports", "parlays", "picks", "sims", "more"], tabs
    more = _fn(REC, "recMoreHTML")
    assert 'role="tablist"' in more and 'role="tab"' in more and 'role="tabpanel"' in more
    assert "parts.filter((p) => String(p[2] || \"\").trim())" in more, "a chip with nothing to show is not drawn"
    assert "data-rec-more" in REC and 'if (typeof document !== "undefined") document.addEventListener("click"' in REC
    # A chart in a chip opened now is drawn then (mountEChartsAnalytics skips a hidden one).
    assert '"[data-subtab], [data-rec-more], .nav-btn, .sport-btn, .tb-item"' in VIS
    got = _node("const escapeHtml = (s) => String(s); let _recMore = '';\n" + _fn(REC, "recMoreHTML"),
                "recMoreHTML([['a', 'A', 'one'], ['b', 'B', '  '], ['c', 'C', 'three']])")
    if got is None:
        return
    assert got.count('data-rec-more="') == 2 and 'data-rec-more="b"' not in got
    assert 'data-rec-more-panel="a" role="tabpanel">' in got and 'data-rec-more-panel="c" role="tabpanel" hidden>' in got


def test_the_first_rows_and_the_rest_behind_a_button():
    got = _node(_fn(REC, "recShowFirst"),
                "[recShowFirst(['1', '2', '3', '4', '5'], 3, ['ticket', 'tickets']), recShowFirst(['1', '2'], 3, ['x', 'xs']),"
                " recShowFirst(['1', '2', '3', '4'], 3, ['ticket', 'tickets'])]")
    if got is None:
        return
    five, two, four = got
    assert five.startswith("123<div class=\"rec-hidden-rows\" hidden>45</div>") and "Show 2 more tickets" in five
    assert two == "12", "nothing to hide, no button"
    assert "Show 1 more ticket<" in four
    assert "const recent = recShowFirst(tix, GP_TIX_SHOWN, [\"ticket\", \"tickets\"]);" in REC
    assert "const markets = recShowFirst(marketRows, 8, [\"row\", \"rows\"]);" in REC


def test_a_kinds_card_is_written_when_its_row_is_tapped():
    """29 December 2026: the closed cards on All were 15,000 of the page's 20,600 elements."""
    i = REC.index("const _recKindOpen = {};")
    j = REC.index("\n});\n", REC.index("/* A tap on a kind opens its card")) + 5
    r = subprocess.run(["node", "-"], input="""
let BUILT = [], TAP; const document = { addEventListener: (ev, fn) => { TAP = fn; } }, window = { scrollBy() {} };
const gpBlockHTML = (b, k, sp) => { BUILT.push(`${sp}:${k}`); return `<p>${b.wins} of ${b.graded}</p>`; };
const escapeHtml = String, plural = (n, w) => `${n} ${w}`, gpDay = String, gpUnits1 = String, gpShare = (a, b) => `${a} of ${b}`,
  toneOf = () => "", gpKindWord = (k) => k, gpAtBookSum = () => "";
""" + REC[i:j] + """
const rows = [["nfl", "three", { wins: 1, graded: 3 }], ["nfl", "scorers", { wins: 2, graded: 9 }]];
const html = gpKindsHTML("all", [["NFL", null, rows]]), out = { closed: BUILT.length, empty: html.split('hidden></div>').length - 1 };
const cards = rows.map(([sp, k]) => ({ dataset: { gpCard: `${sp}:${k}` }, hidden: true, innerHTML: "", get firstChild() { return this.innerHTML || null; } }));
const row = (key) => ({ dataset: { gpKind: key }, on: "false", getAttribute() { return this.on; }, setAttribute(n, v) { this.on = v; },
  classList: { toggle() {} }, getBoundingClientRect: () => ({ top: 0 }), closest: () => box });
const btns = rows.map(([sp, k]) => row(`${sp}:${k}`));
const box = { dataset: { gpList: "all" }, querySelectorAll: (q) => (q.includes("card") ? cards : btns) };
const tap = (n) => { TAP({ target: { closest: (q) => (q.includes("gp-kind") ? btns[n] : null) } }); return cards.map((c) => [c.hidden, c.innerHTML]); };
out.one = tap(0); out.two = tap(1); out.back = tap(0); out.shut = tap(0); out.built = BUILT.slice();
out.redrawn = (tap(1), gpKindsHTML("all", [["NFL", null, rows]]).includes("<p>2 of 9</p>"));
console.log(JSON.stringify(out));""", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    got = json.loads(r.stdout)
    assert got["closed"] == 0 and got["empty"] == 2, (got, "every closed card was written with the page")
    assert got["one"] == [[False, "<p>1 of 3</p>"], [True, ""]] and got["two"] == [[True, "<p>1 of 3</p>"], [False, "<p>2 of 9</p>"]], got
    assert got["back"][0] == [False, "<p>1 of 3</p>"] and all(h for h, _ in got["shut"]), got
    assert got["built"] == ["nfl:three", "nfl:scorers"], (got, "a card is written once")
    assert got["redrawn"], "the one left open is there when the page is drawn again"


def test_a_kind_opens_under_its_row_one_at_a_time():
    row = _fn(REC, "gpKindRowHTML")
    assert 'class="gp-kind${on ? " on" : ""}" data-gp-kind="${key}" aria-expanded="${on}"' in row
    assert '<div class="gp-kind-card" data-gp-card="${key}"${on ? "" : " hidden"}>' in row
    assert "gpBlockHTML(b, k, sp, { inList: true })" in row, "the card under its row says no name twice"
    i = REC.index("/* A tap on a kind opens its card")
    listener = REC[i:REC.index("\n});\n", i)]
    assert "_recKindOpen[box.dataset.gpList] = was ? \"\" : key;" in listener, "kept open across a re-render"
    assert "c.hidden = was || c.dataset.gpCard !== key;" in listener, "one card open at a time"
    assert "window.scrollBy(0, dy)" in listener, "the row stays under the finger"
    for sel in (".gp-kinds {", ".gp-kind {", ".gp-kind.on {", ".gp-kind-card {", ".rec-show-btn {", ".rec-hero {",
                ".rec-also > summary {", ".rec-more-chips {"):
        assert sel in RCSS, sel


def test_the_changelog_says_it():
    log = json.loads((ROOT / "web" / "changelog.json").read_text(encoding="utf-8"))
    titles = [e["title"] for e in log["entries"][:6]]
    assert "The Record page in tabs, one number on top" in titles, titles



def test_the_parlays_and_sgpx_say_they_are_at_our_take_price():
    """The December audit's section 11 (9 December 2026): "Parlay and SGPX units carry the 'graded at our take price'
    label until real quotes back them." The hero's line says it once, and the two parts say it on their own rows."""
    got = _summary(REC_FIX, STAKED)
    if got is None:
        print("  SKIP node not installed")
        return
    i = got.index('<div class="rec-hero"')
    assert "parlays and SGPX at our take price" in _text(got[i:got.index("</div>", i)])
    main = _text(got[got.index("In our record"):got.index('<details class="rec-also"')])
    assert main.count("at our take price, not a book\u2019s") == 2, main

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
