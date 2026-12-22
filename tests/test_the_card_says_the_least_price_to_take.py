"""The least price to take a parlay at stands on its card in a box of its own (web/js/report.js takeSays).

22 December 2026. The graded game tickets of the season (read 01h, docs/GAME_REPORTS_2026-12-16.md) made money at our
take price in all four leagues; at the legs' own prices multiplied the NFL's and the NBA's lost, and a book pays less
than that. The card said the price mid-line in small grey words. Held here, with the page's own code in node:
  * the box says the price and to pass on less, once: the price line and the caveat leave it out;
  * it says whether a book is likely to pay it, by the legs' prices now and the cuts engine/parlays holds;
  * no word on that where it cannot be known (a leg no book lists now) or where no same-game cut applies (SGPX);
  * a finished game's card has no box.

Run directly: `python3 tests/test_the_card_says_the_least_price_to_take.py`
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import parlays as P  # noqa: E402

JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
CAVEAT = ("The legs' own prices multiplied pay +203, short of the +206 this needs once a book takes its same-game "
          "cut \u2014 pass, or play the legs as singles, unless your book pays +206 or better")


def _cards(tickets, kept=False):
    node = shutil.which("node") or "/opt/node22/bin/node"
    g = {"away": "WAS", "home": "NYG", "threes": tickets, "scorers": [], **({"kept": True} if kept else {})}
    js = ("const vm = require('vm'); const fs = require('fs'); const esc = (s) => String(s == null ? '' : s);"
          "const ctx = { window: {}, escapeHtml: esc, escapeAttr: esc, slugify: (s) => s, teamName: (t) => t,"
          " playerAvatar: () => '' }; vm.createContext(ctx);"
          f"vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'report.js'))}, 'utf8'), ctx);"
          f"process.stdout.write(ctx.window.QBReport.gameTickets({json.dumps(g)}, 'nfl'));")
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return " ".join(out.stdout.split()).split('<div class="gr-parlay">')[1:]


def _ticket(odds, take, caveats=(), **leg):
    legs = [{"player": f"P {i}", "team": "NYG", "market": "receptions", "side": "over", "line": 3.5, "odds": o,
             "book": "DraftKings", "p": 0.7, **leg} for i, o in enumerate(odds)]
    return {"legs": legs, "joint": 0.34, "independent": 0.34, "fair_words": "+191", "take_words": take,
            "naive_words": "+203", "caveats": list(caveats)}


def test_the_box_says_the_price_once_and_whether_a_book_will_pay_it():
    # three legs at -200 multiply to 3.375, +238: 2.97 after the least cut, 2.36 after the largest
    short, close, clears = _cards([_ticket([-200] * 3, "+206", [CAVEAT, "P 0 is listed questionable"]),
                                   _ticket([-200] * 3, "+180"), _ticket([-200] * 3, "+130")])
    for card, tone, take in ((short, "short", "+206"), (close, "close", "+180"), (clears, "clears", "+130")):
        assert f'<div class="gr-parlay-take {tone}"><b>Only at {take} or better</b>' in card, card[:900]
        assert card.count(f"{take} or better") == 1, "said once"
        assert card.count("Pass if your book pays less for the whole parlay.") == 1
        assert card.count("multipl") == 1 and "The legs multiply to +238 now" in card, card[:900]
    assert "likely a pass" in short and "P 0 is listed questionable" in short, "the other caveats stay"
    assert "check first" in close and "enough even after a big same-game cut" in clears


def test_it_reads_the_price_now_and_says_nothing_it_cannot_know():
    moved = _ticket([-200] * 3, "+206", now_listed=True, now_odds=-110, now_book="FanDuel")
    gone = _ticket([-200] * 3, "+206", [CAVEAT], now_listed=False)
    a, b = _cards([moved, gone])
    assert 'gr-parlay-take clears"' in a and "multiply to +596 now" in a, a[:900]
    assert '<div class="gr-parlay-take"><b>Only at +206 or better</b>' in b and "multiply to" not in b, b[:900]
    assert "own prices multiplied pay +203" in b, "the caveat stays where the box cannot say it"
    assert "gr-parlay-take" not in _cards([_ticket([-200] * 3, "+206")], kept=True)[0], "over: nothing to take"


def test_the_cuts_are_the_engines_and_an_sgpx_ticket_takes_none():
    for n, best, worst in ((2, 0.96, 0.85), (3, 0.88, 0.70)):
        assert abs(1 - P.BEST_CASE_SGP_TAX[n] - best) < 1e-9 and abs(1 - P.WORST_CASE_SGP_TAX[n] - worst) < 1e-9
    assert "pays * (two ? 0.96 : 0.88), worst = pays * (two ? 0.85 : 0.70)" in JS
    assert "if (cross || ![2, 3].includes(legs.length)" in JS
    for f in ("bestparlays.js", "simple.js"):
        text = (ROOT / "web" / "js" / f).read_text(encoding="utf-8")
        assert "or better: pass if your book pays less`" in text and "`Take it at <b>" not in text, f


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
