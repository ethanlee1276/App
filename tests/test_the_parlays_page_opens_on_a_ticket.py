"""The Parlays page puts its first ticket on a phone's first screen (28 December 2026).

At 390 by 844 the first ticket began 717 px down, 619 once the tabs took one line, under a six-line paragraph on how the
list is ranked. The paragraph is a fold now, "How these are built", on all four lists that carry one; the lines that say
why a list is empty stay as they were, in the open.
Standard library only."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "web/js/bestparlays.js").read_text(encoding="utf-8")
CSS = (ROOT / "web/css/bestparlays.css").read_text(encoding="utf-8")


def test_each_lists_paragraph_is_behind_one_fold():
    m = re.search(r"const bpHowHTML = \(words\) => `(.*?)`;", JS, re.S)
    assert m, "one helper draws the fold"
    assert "<summary>How these are built</summary>" in m.group(1) and '<p class="bp-lead">${words}</p></details>' in m.group(1)
    for words in ("Every kind on one list: ", "Every game’s parlays under its game, in the order", "Tier first, as on Most Likely",
                  "Our strongest picks from different games, combined, the two-leg"):
        assert f"bpHowHTML(`{words}" in JS, words


def test_why_a_list_is_empty_is_still_said_in_the_open():
    assert '`<p class="bp-lead">Every SGPX parlay posted so far has had all its games start' in JS


def test_a_redraw_keeps_the_fold_as_the_reader_left_it():
    assert '<details class="bp-how"${_bpHow ? " open" : ""}>' in JS
    assert 'host.querySelectorAll(".bp-how").forEach((f) => { f.ontoggle = () => { _bpHow = f.open; }; });' in JS


def test_the_fold_reaches_a_finger():
    m = re.search(r"\.bp-how > summary::after \{ content: \"\"; position: absolute; inset: -(\d+)px -\d+px -(\d+)px; \}", CSS)
    assert m and int(m.group(1)) + int(m.group(2)) + 30 >= 44


if __name__ == "__main__":
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(tests)} tests, {fails} failed" if fails else f"{len(tests)} tests passed.")
    sys.exit(1 if fails else 0)
