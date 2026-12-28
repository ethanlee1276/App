"""On a touch screen "Bet it" is a thumb's size, and a link drawn as a button is drawn as one.

28 December 2026, measured at 390 px: "Bet it" on the Parlays page, on a report's tickets and in the Simple view was
52 x 23 px, on a site where every other button is 44 tall. It is 68 x 44 now, and the small chip on a list's row keeps
its 22 px and answers a tap over 44. A link drawn as a pill ("Every league's pick", "Full game report") kept a link's
underline and stood 8 px above the middle of its own pill.
CONTROL: both tests fail on the code before it."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def _touch():
    i = CSS.index("/* A THUMB'S TARGET ON A TOUCH SCREEN")
    i = CSS.index("@media (pointer: coarse) {", i)
    return CSS[i:CSS.index("\n}\n", i)]


def test_bet_it_is_44_tall_where_it_is_the_pages_button():
    rule = re.search(r"html \.betit-box:not\(\.btn, \.mini\) \.betit \{([^}]*)\}", _touch()).group(1)
    assert "min-height: 44px" in rule, rule
    reach = re.search(r"\n  \.betit-box\.mini \.betit::after \{([^}]*)\}", _touch()).group(1)
    up = int(re.search(r"inset: -(\d+)px", reach).group(1))
    assert 'content: ""' in reach and 22 + 2 * up >= 44, "the row's small chip answers a thumb"


def test_a_link_drawn_as_a_button_centres_its_words():
    rule = re.search(r"\na\.btn \{([^}]*)\}", CSS).group(1)
    for want in ("display: inline-flex", "align-items: center", "justify-content: center", "text-decoration: none"):
        assert want in rule, (want, rule)
    assert "\na.btn[hidden] { display: none; }" in CSS, "a hidden one stays hidden"


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, AttributeError) as e:
                fails += 1
                print("FAIL", name, str(e)[:160])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
