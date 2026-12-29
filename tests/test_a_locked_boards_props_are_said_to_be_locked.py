"""A locked board's props are said to be locked, not missing (9 December 2026).

A reader without the subscription gets each league's board with its props taken out (`locked.recommendations` holds
their count). Every game page's Edge picks section then said "No prop prices for this game yet" and "Books usually
post them on game day" beside props that were priced, on every league's board: rendered on the live college board
of 9 December (1:25 PM ET), Michigan State at Maryland, a bought game with priced props, read exactly that. The game
plan, the report and the scan reads already say they are part of the subscription; the props section now does too.
A college game the pull does not buy keeps its own words (tests/test_an_unbought_college_game_says_so.py), which are
true for every reader; a board with props, or none locked, keeps the words it had.

    python3 tests/test_a_locked_boards_props_are_said_to_be_locked.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _props_block() -> str:
    i = DETAIL.index('<div id="gp-sec-props">')
    return DETAIL[i:DETAIL.index("</div>`}</div>", i)]


def test_the_lock_is_read_off_the_boards_own_count():
    assert ("const propsLocked = !props.length && !unbought && !!((state.data || {}).locked || {}).recommendations;"
            in DETAIL)
    # Read after the unbought count, which it defers to.
    assert DETAIL.index("const unbought = props.length ? 0 : unboughtCollege(g);") < DETAIL.index("const propsLocked")


def test_the_section_says_what_the_other_locked_sections_say():
    block = _props_block()
    lock = block.index(": propsLocked ? `<div class=\"card ms-locked\"><b>Edge picks</b>")
    assert "our chance on each and the ones that clear the edge bar, are part of the subscription.</div>`" in block
    # The order of the answers: props shown, then the lock, then the empty slate (no prices yet, or not bought).
    assert block.index("shown.length ? `") < lock < block.index('<div class="empty-slate es-part">')
    assert "${isFinal && !shown.length ? \"\" : shown.length ? `" in block, "a finished game still says nothing"


def test_the_other_locked_sections_use_the_same_card():
    for words in ('<div class="card ms-locked"><b>The game plan</b>',
                  '<div class="card ms-locked"><b>Who could shine and who could struggle</b>'):
        assert words in DETAIL, words


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
