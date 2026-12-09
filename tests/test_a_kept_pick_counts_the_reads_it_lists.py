"""A pick the Over/Under page keeps on its side counts the reads it lists, on its own side (engine/overunder.carry).

9 December 2026. A card on the page read "6 of 5 reads on the over". A pick the last file posted stays on its side
until its game starts, at today's chance; its count of agreeing reads was this pass's, but the reads listed under it
were the ones it was posted with, so the count could run past the list. What is held here:
  * the kept card's count, its share, its list of reads and its reasons come off the same reads, today's;
  * every read is marked against the side the pick holds, and the count never runs past the reads with a side;
  * our number is the held side's chance, and the full list of lines shows the pick on that side;
  * a card posted fresh this pass reads as it always did.

Run directly: `python3 tests/test_a_kept_pick_counts_the_reads_it_lists.py`
"""
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)



class _Lazy:
    """The Over/Under page's own fixtures (tests/test_the_over_under_page.py), imported on first use: a test file is
    not imported at module scope (tests/test_doctor.py)."""
    def __getattr__(self, name):
        import importlib
        return getattr(importlib.import_module("test_the_over_under_page"), name)


T = _Lazy()


def _sided(card):
    return [s for s in card["signals"] if s.get("side")]


def _turned():
    """The next pass: Josh Hart's number and his form have turned over, against the under he was posted on."""
    first = T._page()
    board = T._board()
    hart = next(r for r in board["recommendations"] if r["player"] == "Josh Hart")
    hart.update(side="OVER", hit_prob=.56, recent_values=[10, 9, 11, 8, 10, 9, 12, 9, 10, 7])
    again = T._page(board, prev=json.loads(json.dumps(first)), now=T.NOW + dt.timedelta(hours=1))
    return T._pick(first, "Josh Hart"), T._pick(again, "Josh Hart"), again


def test_the_kept_card_counts_the_reads_it_lists():
    posted, kept, _ = _turned()
    assert kept["locked"] is True and kept["side"] == "under", kept
    assert kept["signals"] != posted["signals"], "today's reads are not the ones it was posted with"
    agree = [s for s in kept["signals"] if s["agrees"]]
    assert kept["for"] == len(agree), (kept["for"], kept["signals"])
    assert kept["for"] + kept["against"] == len(_sided(kept)), kept
    assert kept["for"] <= len(_sided(kept)), "never more reads on a side than the reads with a side"
    assert kept["why"] == [s["text"] for s in sorted(agree, key=lambda s: -T.OU.WEIGHT[s["key"]] * abs(s["lean"]))][:3]


def test_each_read_is_marked_against_the_side_the_pick_holds():
    _, kept, _ = _turned()
    for s in kept["signals"]:
        assert s["agrees"] == (s.get("side") == "under"), s
    assert any(s.get("side") == "over" for s in kept["signals"]), "the turned reads show as against it"


def test_our_number_and_the_line_list_are_the_held_side():
    _, kept, page = _turned()
    assert kept["p"] == .44, kept["p"]
    line = T._line(page, "Josh Hart", "reb")
    assert line["status"] == "pick" and line["side"] == "under" and line["for"] == kept["for"], line


def test_a_fresh_card_reads_as_it_always_did():
    page = T._page()
    for card in page["picks"]:
        assert not card.get("locked")
        assert card["for"] == sum(1 for s in card["signals"] if s["agrees"]), card
        assert card["for"] + card["against"] == len(_sided(card)), card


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
