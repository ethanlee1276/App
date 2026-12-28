"""The Pick of the Day card's words are clear of its stadium picture, in both themes.

28 December 2026, measured line by line against the picture behind it at 390 px in the light theme: "-193 at DraftKings"
2.1 to 1, "locked earlier today" 2.5, the record line 2.2 (4.5 is the bar for small text), and at 1000 px words ran onto
the stands and vanished. The picture stood behind every line, and on a phone it stopped 15 px short of the card's edge.
It is the card's right half now, faded out before the words; on a phone a band across the top, edge to edge, that ends
above the pick; by daylight it is a third as strong; and the BET pill has solid ground.
CONTROL: all three tests fail on the code before it."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "web" / "css" / "styles.css").read_text(encoding="utf-8")
NC = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
PHONE = NC[NC.index("  .qt-brand-art { display: none; }"):]
PHONE = PHONE[:PHONE.index("\n}\n")]


def test_the_picture_takes_the_right_half_and_fades_before_the_words():
    assert ".potd-ball { position: absolute; inset: 0 0 0 auto; width: 48%; pointer-events: none; }" in NC
    assert "--grad-potd-mask: linear-gradient(90deg, transparent, black 70%);" in NC
    assert ':root[data-theme="light"] .potd-ball { opacity: .3; }' in NC


def test_on_a_phone_it_is_a_band_across_the_top_edge_to_edge():
    rule = re.search(r"\.potd-hero > \.potd-ball \{([^}]*)\}", PHONE).group(1)
    assert "inset: 0 0 auto;" in rule and "width: auto;" in rule
    assert int(re.search(r"height: (\d+)px", rule).group(1)) <= 160, "it ends above the pick"
    assert "grid-column: auto;" in rule, "a grid area stops at the padding: the picture ended 15 px short of the edge"
    assert "mask-image: var(--grad-potd-top);" in rule
    assert ':root[data-theme="light"] .potd-ball { opacity: .22; }' in PHONE


def test_the_bet_pill_has_solid_ground():
    rule = re.search(r"\.potd-call\.is-bet \{([^}]*)\}", NC).group(1)
    assert "var(--good) 11%, var(--panel))" in rule


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, AttributeError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:160])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
