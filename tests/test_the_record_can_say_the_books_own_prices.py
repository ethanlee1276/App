"""The Record can say what its game parlays came to at the books' own prices (web/js/record.js gpAtBookHTML,
15 December 2026), and keeps it off until the owner says (GP_AT_BOOK).

The units on the Record's game-parlay cards are at our take price: our fair price for the whole ticket plus 5%. In
the NFL, college football and the NBA a leg's chance there is never more than the book's own fair chance
(gameparlays.book_capped), so the take price stands above what a book pays for the same legs. On the record of 15
December (14:43 ET) it stood above the legs' own quotes multiplied on 3,856 of 4,318 tickets, 253 were on offer at it or
better after a book's usual cut for legs from one game, and the same tickets came to -122 units at each leg's own book
quote where the take price says +662. The record already carries those numbers (parlayledger at_book); whether the
page shows them is the owner's call. What these hold:

  * as shipped, the switch is off and no card or list says a word of it;
  * switched on, a kind's card says the units at each leg's book quote multiplied, after the smallest cut a book takes
    on a same-game parlay where that differs, against the take price, and how many tickets were on offer at the take
    price or better (or that none was) with what they came to after that cut, and a list's note on the take price adds
    every kind's together.

16 December 2026: the cut at_book takes off is parlays.BEST_CASE_SGP_TAX, the generous end of the band (4% on two
legs, 12% on three, where the other end is 15% and 30%), and the card called it "a book's usual cut". It says the
smallest now, and the tickets on offer at the take price read after that cut (the playable cell's after_cut), the price
a book pays them, where the card read them before it (at_legs).

Run directly: python3 tests/test_the_record_can_say_the_books_own_prices.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RECORD = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")

# Two kinds as the record carries them: three-leg tickets, mostly never offered at the take price, and SGPX, which
# carry no same-game cut and of which none was offered at it (16 December, later: an SGPX ticket's legs of one game
# take that game's cut; these hold none).
THREE = {"graded": 489, "wins": 137, "net_units": 52.49, "legs": {}, "at_book": {
    "all": {"graded": 489, "wins": 137, "at_take": 52.49, "at_legs": -44.19, "after_cut": -96.70},
    "playable": {"graded": 13, "wins": 4, "at_take": -1.2, "at_legs": -9.30, "after_cut": -9.75},
    "take_above_legs": 463, "unpriced": 0}}
SGPX = {"graded": 41, "wins": 10, "net_units": -6.04, "legs": {}, "at_book": {
    "all": {"graded": 41, "wins": 10, "at_take": -6.04, "at_legs": -12.08, "after_cut": -12.08},
    "playable": {"graded": 0, "wins": 0, "at_take": 0.0, "at_legs": 0.0, "after_cut": 0.0},
    "take_above_legs": 41, "unpriced": 0}}


def _node(body, on=False):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    start = RECORD.index("const tlAmerican = ")
    code = RECORD[start:RECORD.index("/* The Most Likely paper record.")]
    if on:
        assert code.count("const GP_AT_BOOK = false;") == 1
        code = code.replace("const GP_AT_BOOK = false;", "const GP_AT_BOOK = true;")
    js = ("const esc = (s) => String(s == null ? '' : s).replace(/[&<>\"']/g, (c) => '&#' + c.charCodeAt(0) + ';');"
          "const escapeHtml = esc; const icon = (n) => `[${n}]`; const PARLAY_RATE_FLOOR = 10;"
          "const marketWord = (m) => m; const toneOf = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');"
          "const trueMinus = (s) => String(s).replace('-', '\\u2212'); const american = (o) => (o > 0 ? `+${o}` : `${o}`);"
          "const formatGameDate = (d) => `day ${d}`; const lgCode = (s) => s.toUpperCase();"
          "const plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + 's')}`;"
          "const SPORT_META = { nfl: {}, nba: {}, nhl: {} };"
          "function recTile(k, v, sub, o) { return `<tile k=\"${k}\" v=\"${v}\">${sub || ''}</tile>`; }\n"
          + code + f"\nprocess.stdout.write(JSON.stringify((() => {{ {body} }})()));")
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


CALLS = (f"const three = {json.dumps(THREE)}, sgpx = {json.dumps(SGPX)};"
         "return { three: gpBlockHTML(three, 'three', 'nba', {}), sgpx: gpBlockHTML(sgpx, 'sgpx_props', 'nba', {}),"
         "  bare: gpBlockHTML({ graded: 5, wins: 2, net_units: 1, legs: {} }, 'two', 'nba', {}),"
         "  list: gpKindsHTML('nba', [['Game parlays', null, [['nba', 'three', three]]], ['SGPX parlays', null, [['nba', 'sgpx_props', sgpx]]]]) };")


def test_the_switch_ships_off_and_says_nothing():
    assert "\nconst GP_AT_BOOK = false;\n" in RECORD, "the books' own prices show only once the owner says"
    got = _node(CALLS)
    if got is None:
        print("      (skipped: no node)")
        return
    for k in ("three", "sgpx", "bare", "list"):
        assert "book quote" not in got[k] and "rec-gp-book" not in got[k], (k, got[k][:300])
    assert "Units here are at our take price" in got["list"]


def test_switched_on_a_card_says_the_books_own_prices():
    got = _node(CALLS, on=True)
    if got is None:
        print("      (skipped: no node)")
        return
    three, sgpx = got["three"], got["sgpx"]
    assert ('At each leg’s own book quote, multiplied: <b class="neg">−44.2u</b> (−96.7u after the smallest cut a '
            'book takes on a same-game parlay), against +52.5u at our take price.') in three, three[:600]
    assert ("13 of the 489 tickets were on offer at our take price or better: −9.7u at the books’ prices after that "
            "cut.") in three, three[:900]
    # SGPX: no cut to speak of, and none on offer at the take price.
    assert 'multiplied: <b class="neg">−12.1u</b>, against −6.0u at our take price.' in sgpx, sgpx[:600]
    assert "smallest cut" not in sgpx and "None was on offer at our take price." in sgpx
    assert "book quote" not in got["bare"]                     # a kind the record has no at-book numbers for
    # The list's note adds every kind's together: -44.19 - 12.08 = -56.3, -96.70 - 12.08 = -108.8.
    assert ('At each leg’s own book quote the same tickets came to <b class="neg">−56.3u</b>, −108.8u after '
            'the smallest cut a book takes on a same-game parlay.') in got["list"], got["list"][-700:]


def test_the_card_never_calls_the_smallest_cut_usual():
    # The cut at_book takes off is the best case of the band (parlays.BEST_CASE_SGP_TAX), not a book's usual one.
    assert "usual cut" not in RECORD, "the Record calls the smallest same-game cut a book's usual one"


def test_the_tickets_on_offer_read_after_the_cut():
    # A ticket on offer at the take price is one whose legs' product, less the cut, reached it: a book pays it that.
    got = _node(CALLS, on=True)
    if got is None:
        print("      (skipped: no node)")
        return
    assert "−9.7u at the books’ prices after that cut" in got["three"], got["three"][:900]
    assert "−9.3u" not in got["three"], "the tickets on offer read before the cut"
    # No cut to speak of (the SGPX's legs come from different games): no "after that cut" either.
    one = dict(SGPX, at_book=dict(SGPX["at_book"], playable={"graded": 2, "wins": 1, "at_take": 1.0,
                                                                "at_legs": 1.5, "after_cut": 1.5}))
    alone = _node(f"const sgpx = {json.dumps(one)}; return gpBlockHTML(sgpx, 'sgpx_props', 'nba', {{}});", on=True)
    assert "2 of the 41 tickets were on offer at our take price or better: +1.5u at the books’ prices." in alone, \
        alone[:900]


def test_switched_on_a_card_says_the_whole_band_and_the_tickets_that_mix_books():
    """16 December 2026: the smallest cut is one end of a band nobody has measured. Where the record carries the
    largest (after_worst) the card says both ends, and how many tickets took their legs from more than one book."""
    three = dict(THREE, at_book=dict(THREE["at_book"], mixed_books=446,
                                     all=dict(THREE["at_book"]["all"], after_worst=-177.77, mixed=446),
                                     playable=dict(THREE["at_book"]["playable"], after_worst=-10.41, mixed=5)))
    sgpx = dict(SGPX, at_book=dict(SGPX["at_book"], all=dict(SGPX["at_book"]["all"], after_worst=-12.08)))
    got = _node(f"const three = {json.dumps(three)}, sgpx = {json.dumps(sgpx)};"
                "return { three: gpBlockHTML(three, 'three', 'nba', {}), sgpx: gpBlockHTML(sgpx, 'sgpx_props', 'nba', {}),"
                "  list: gpKindsHTML('nba', [['Game parlays', null, [['nba', 'three', three]]],"
                "                           ['SGPX parlays', null, [['nba', 'sgpx_props', sgpx]]]]) };", on=True)
    if got is None:
        print("      (skipped: no node)")
        return
    assert ('multiplied: <b class="neg">−44.2u</b> (−96.7u after the smallest cut a book takes on a same-game parlay, '
            '−177.8u after the largest), against +52.5u at our take price.') in got["three"], got["three"][:700]
    # A ticket's legs each at their best book is a price no one book is known to have offered (16 December, later:
    # "no one book offered that ticket" said more than the journal knows).
    assert ("On 446 of them the legs’ best prices came from more than one book, so no one book offered those tickets "
            "at that price.") in got["three"], got["three"][:900]
    # And the tickets "on offer" say how many of them were on offer only leg by leg.
    assert ("13 of the 489 tickets were on offer at our take price or better (5 of them only with each leg at its own "
            "best book): −9.7u at the books’ prices after that cut (−10.4u after the largest).") in got["three"], \
        got["three"][:1100]
    # No cut to speak of on the SGPX here: no band, and no tickets across books named.
    assert "after the largest" not in got["sgpx"] and "more than one book" not in got["sgpx"], got["sgpx"][:700]
    # The list adds both ends: -96.70 - 12.08 = -108.8, -177.77 - 12.08 = -189.9.
    assert ("−108.8u after the smallest cut a book takes on a same-game parlay, −189.9u after the largest."
            ) in got["list"], got["list"][-700:]
    # A record from before the band: as it read, with no largest end to name.
    old = _node(CALLS, on=True)
    assert "after the largest" not in old["three"] + old["list"], old["three"][:700]


def test_the_tickets_are_said_in_the_number_they_count():
    """16 December, 15:00Z (a review): one ticket of mixed books is "that ticket", one ticket on offer "was", and when
    every ticket on offer was on offer only leg by leg the card says so, not "13 of them"."""
    def card(mixed_books, graded, mixed):
        three = dict(THREE, at_book=dict(THREE["at_book"], mixed_books=mixed_books,
                                         all=dict(THREE["at_book"]["all"], mixed=mixed_books),
                                         playable=dict(THREE["at_book"]["playable"], graded=graded, mixed=mixed)))
        got = _node(f"const three = {json.dumps(three)}; return gpBlockHTML(three, 'three', 'nba', {{}});", on=True)
        return None if got is None else got
    one = card(1, 1, 1)
    if one is None:
        print("      (skipped: no node)")
        return
    assert "On 1 of them the legs’ best prices came from more than one book, so no one book offered that ticket " \
           "at that price." in one, one[:900]
    assert "1 of the 489 tickets was on offer at our take price or better (only with each leg at its own best " \
           "book): −9.7u" in one, one[:1100]
    every = card(446, 13, 13)
    assert "no one book offered those tickets at that price." in every, every[:900]
    assert "13 of the 489 tickets were on offer at our take price or better (all of them only with each leg at its " \
           "own best book): −9.7u" in every, every[:1100]
    some = card(446, 13, 5)
    assert "(5 of them only with each leg at its own best book)" in some, some[:1100]
    none = card(0, 13, 0)
    assert "more than one book" not in none and "best book" not in none, none[:1100]
    assert "13 of the 489 tickets were on offer at our take price or better: −9.7u" in none, none[:1100]


def test_its_units_wear_their_colours():
    # The site colours units per component; in the card's notes nothing did, so -3.8u read in the notes' grey.
    import re
    css = (ROOT / "web" / "css" / "record.css").read_text(encoding="utf-8")
    for tone, token in (("pos", "--good"), ("neg", "--bad")):
        assert re.search(r"\.rec-gp-close b\." + tone + r"\s*\{[^}]*color:\s*var\(" + token + r"\)", css), tone


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("  ok ", t.__name__)
    print(f"\n{len(tests)} tests passed.")
