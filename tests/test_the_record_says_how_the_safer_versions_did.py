"""The Record says how the safer versions of our parlays did (web/js/record.js gpBlockHTML, 29 December 2026).

Under each two- and three-leg parlay a report draws the same players at easier numbers and says "we count it apart from
our record" (engine/saferlines.NOTE). The journal has graded them since 29 December (parlayledger.safer_record) and no
page said how they did, so nobody could tell whether the easier numbers are worth taking. What these hold:

  * a kind's card says how many of them hit beside how many of the same parlays did as posted, and what each side came to
    at its legs' prices multiplied;
  * one graded reads as a sentence about it; none graded, no line; a scorer pair, which has none, has no line;
  * it moves nothing else on the card, and says so;
  * the numbers are the ones the journal writes, off a real night's tickets.

CONTROL: on the code before it all but the third fail; broken by hand, the two sides swapped, the posted money said as the
safer's, a line with none graded, and the card's own tiles read from it each fail the test that names them.

    python3 tests/test_the_record_says_how_the_safer_versions_did.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

BLOCK = {"graded": 40, "wins": 14, "losses": 26, "net_units": 3.5, "chance": .37, "legs": {}}
SAFER = {"graded": 17, "won": 9, "chance": .524, "net": -.72, "posted_won": 6, "posted_net": -4.1}


def _card(safer, kind="three", block=BLOCK):
    """The card's words, tags out and spaces as a reader sees them; None without node."""
    node = __import__("test_the_record_can_say_the_books_own_prices")._node
    b = dict(block, **({"safer": safer} if safer is not None else {}))
    html = node(f"return gpBlockHTML({json.dumps(b)}, {json.dumps(kind)}, 'nba', {{}});")
    if html is None:
        print("      (skipped: node is not installed here)")
        return None
    html = re.sub(r'<tile k="([^"]*)" v="([^"]*)">', r"\1 \2 ", html)                    # (a tile's own words, off the harness's stand-in)
    line = re.search(r"<p[^>]*data-rec-safer>(.*?)</p>", html, re.S)
    words = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h)).strip()                                            # noqa: E731
    return words(line.group(1)) if line else "", words(html.replace(line.group(0), "") if line else html)


def test_it_stands_beside_the_same_parlays_as_posted_with_what_each_came_to():
    got = _card(SAFER)
    if got is None:
        return
    assert got[0] == ("Their safer versions (the same players at easier numbers): 9 of 17 hit (we gave 52%), where 6 of the same 17 did "
                      "as posted. A unit on each at its legs\u2019 prices multiplied: \u22120.72u safer, \u22124.10u as posted. A book usually "
                      "pays less than that for legs of one game. None of it is in the numbers above."), got[0]


def test_one_graded_reads_as_a_sentence_about_it():
    one = lambda won, posted: (_card({"graded": 1, "won": won, "net": .4, "posted_won": posted, "posted_net": -1.0}) or [None])[0]   # noqa: E731
    if one(1, 0) is None:
        return
    head = "One of them has had its safer version (the same players at easier numbers) graded: "
    assert one(1, 0).startswith(head + "it hit, and as posted it missed. A unit on each"), one(1, 0)
    assert one(1, 1).startswith(head + "it hit, and as posted it hit too.") and one(0, 0).startswith(head + "it missed, and as posted it missed too.")
    assert "+0.40u safer, \u22121.00u as posted" in one(1, 0)


def test_none_graded_no_line_and_the_rest_of_the_card_is_the_same_either_way():
    bare, none, full = _card(None), _card({"graded": 0, "won": 0, "net": 0.0, "posted_won": 0, "posted_net": 0.0}), _card(SAFER)
    if bare is None:
        return
    assert bare[0] == none[0] == "" and bare[1] == none[1] == full[1], "it moves nothing else"
    assert "14 of 40" in bare[1] and "+3.50u" in bare[1], bare[1]


def test_it_reads_what_the_journal_writes_off_a_real_nights_tickets():
    J = __import__("test_a_parlay_has_a_safer_version")
    from engine import parlayledger as PL
    _b, x = J._built()
    conn = J._conn()
    PL.log_game_parlays(conn, {"games": [x]}, "nfl", "2099-W10")
    easy = {l["player"]: l for t in x["threes"] + x["twos"] for l in t["legs"]}
    J._grade(conn, {p: l["line"] - 0.5 if l["market"] in ("receptions", "rush_att", "pass_cmp") else l["line"] - 4.5 for p, l in easy.items()})
    rec = PL.game_parlay_record(conn)["nfl"]
    got = _card(rec["three"]["safer"], block={k: v for k, v in rec["three"].items() if k != "safer"})
    if got is None:
        return
    assert "3 of 3 hit" in got[0] and "where 0 of the same 3 did as posted" in got[0] and "\u22123.00u as posted" in got[0], got[0]
    assert (_card(None, "scorers", rec["scorers"]) or [""])[0] == "" and "safer" not in rec["scorers"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
