"""The pages show a posted pick's and a posted leg's price now, the price it posted at beside it (16 December 2026).

The owner, with the Parlays page beside a book's screen: "We state 1 line the books offer the other so we need to
be showing the updated book prices. We will take the picks at the price we get them then never remove the picks
and just update the prices for the user." The engine writes each posted pick's and leg's best price in the latest
pull at its own number (gamereport.price_card_now, gameparlays.price_legs). What these hold:

  * the Parlays page (js/bestparlays.js): a leg shows the price now, "posted" and its own price under it where they
    differ, and a number the books moved off is said under the leg, which keeps its own price; the game tickets
    and the SGPX tickets alike;
  * the game report (js/report.js): a card pick shows the price now and "Posted at ..." under it, a card pick "the
    price it is graded at" and a value pick (an Edge pick, graded in the Edge book) not; a ticket's leg shows the
    price now with its posted price beside it; a game under way or over shows the price it posted at alone;
  * the tickets the page draws from the board (Report Picks) say the price now in the engine's own words.

    python3 tests/test_a_posted_pick_shows_the_books_price_now_on_the_page.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP  # noqa: E402

BP_JS = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
REPORT_JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
MINUS = "−"


def _fn(src, head, end):
    at = src.index(head)
    return src[at:src.index(end, at) + len(end)]


def _node(js):
    node = shutil.which("node") or "/opt/node22/bin/node"
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _bp(calls):
    js = ("const MINUS = '−'; const escapeHtml = (s) => String(s == null ? '' : s);\n"
          + _fn(BP_JS, "const bpOdds = ", "};\n") + _fn(BP_JS, "function bpLegPriceHTML(l) {", "\n}\n")
          + _fn(BP_JS, "function bpLegGoneHTML(l) {", "\n}\n") + f"\nprocess.stdout.write(JSON.stringify({calls}));")
    return _node(js)


def _rep(calls, closed=False):
    js = ("const escapeHtml = (s) => String(s == null ? '' : s);\n" + f"let CLOSED = {json.dumps(closed)};\n"
          + _fn(REPORT_JS, "  function oddsWords(o) {", "\n  }\n") + _fn(REPORT_JS, "  function pickWas(v, group) {", "\n  }\n")
          + _fn(REPORT_JS, "  function nowWords(l) {", "\n  }\n") + f"\nprocess.stdout.write(JSON.stringify({calls}));")
    return _node(js)


HARDEN = {"player": "James Harden", "market": "player_rebounds", "side": "OVER", "line": 3.5, "odds": -230,
          "book": "FanDuel", "now_odds": -220, "now_book": "FanDuel", "now_listed": True}
MITCHELL = {"player": "Donovan Mitchell", "market": "player_assists", "side": "OVER", "line": 3.5, "odds": -250,
            "book": "DraftKings", "now_listed": False, "now_near": [4.5, "DraftKings", -125]}


def test_the_parlays_page_shows_a_legs_price_now_and_the_one_it_posted_at():
    same = dict(HARDEN, now_odds=-230)
    never = {k: v for k, v in HARDEN.items() if not k.startswith("now_")}
    scorer = {"player": "A Scorer", "market": "anytime_td", "side": "YES", "odds": 120, "book": "FanDuel",
              "now_listed": False}
    got = _bp("[bpLegPriceHTML(%s), bpLegPriceHTML(%s), bpLegPriceHTML(%s), bpLegPriceHTML(%s), bpLegGoneHTML(%s), "
              "bpLegGoneHTML(%s), bpLegGoneHTML(%s)]" % tuple(json.dumps(x) for x in (
                  HARDEN, same, never, MITCHELL, MITCHELL, HARDEN, scorer)))
    assert got[0] == (f'<span class="bp-leg-price">{MINUS}220 FanDuel<small class="bp-leg-was">posted {MINUS}230 '
                      'FanDuel</small></span>'), got[0]
    assert got[1] == f'<span class="bp-leg-price">{MINUS}230 FanDuel</span>', "the same price is said once"
    assert got[2] == f'<span class="bp-leg-price">{MINUS}230 FanDuel</span>', "a leg no build priced: its own"
    assert got[3] == f'<span class="bp-leg-price">{MINUS}250 DraftKings</span>', "a moved number keeps its own price"
    assert got[4] == ('<span class="bp-leg-gone">No book in our latest pull lists 3.5 now (the nearest number a book '
                      f'has is 4.5, DraftKings {MINUS}125)</span>'), got[4]
    assert got[5] == "" and got[6] == '<span class="bp-leg-gone">No book in our latest pull lists it now</span>'


def test_both_kinds_of_ticket_on_the_parlays_page_use_them():
    for head in ("function bpCardHTML(row, n, kind, sport) {", "function bpSgpxCardHTML(row, n) {"):
        body = _fn(BP_JS, head, "\n}\n")
        assert "${bpLegPriceHTML(l)}" in body and "${bpLegGoneHTML(l)}" in body, head
        assert "bpOdds(l.odds), l.book" not in body, head


def test_the_reports_card_says_the_price_now_and_the_one_it_posted_at():
    pick = {"price": f"FanDuel {MINUS}230", "now_price": f"FanDuel {MINUS}220"}
    gone = {"price": f"DraftKings {MINUS}250", "now_gone": "No book in our latest pull lists 3.5 now"}
    got = _rep("[pickWas(%s), pickWas(%s, 'value'), pickWas(%s), pickWas(%s), pickWas(%s)]" % (
        json.dumps(pick), json.dumps(pick), json.dumps(gone), json.dumps(dict(pick, now_price=pick["price"])),
        json.dumps({"price": pick["price"]})))
    assert got[0] == f'<p class="gr-pick-was">Posted at FanDuel {MINUS}230, the price it is graded at</p>', got[0]
    assert got[1] == f'<p class="gr-pick-was">Posted at FanDuel {MINUS}230</p>', "a value pick is the Edge book's"
    assert got[2] == ('<p class="gr-pick-was gone">No book in our latest pull lists 3.5 now. Posted at DraftKings '
                      f'{MINUS}250, the price it is graded at</p>'), got[2]
    assert got[3] == "" and got[4] == ""
    assert _rep("[pickWas(%s)]" % json.dumps(pick), closed=True) == [""], "a game under way: its posted price alone"
    picks = _fn(REPORT_JS, '    if (b.type === "picks") {', "\n    }\n")
    assert "escapeHtml(!CLOSED && v.now_price ? v.now_price : v.price)" in picks and "${pickWas(v, b.group)}" in picks


def test_a_tickets_leg_on_the_report_says_the_price_now_in_the_engines_words():
    got = _rep("[nowWords(%s), nowWords(%s), nowWords(%s)]" % (
        json.dumps(HARDEN), json.dumps(MITCHELL), json.dumps({k: v for k, v in HARDEN.items() if k[:4] != "now_"})))
    assert got[0] == GP.now_words(HARDEN) == {"now": "-220 FanDuel"}, got[0]
    assert got[1] == GP.now_words(MITCHELL), (got[1], GP.now_words(MITCHELL))
    assert got[2] == {} == GP.now_words({k: v for k, v in HARDEN.items() if k[:4] != "now_"})
    card = _fn(REPORT_JS, "  function card(t, n, kind, sport) {", "\n  }\n")
    assert "...nowWords(l)" in card
    tickets = _fn(REPORT_JS, '    if (b.type === "parlays") {', "\n    }\n")
    assert "escapeHtml(!CLOSED && l.now ? l.now : l.price)" in tickets
    assert "!CLOSED && l.now_gone ?" in tickets


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
