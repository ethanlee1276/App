"""The "By market" bars on a player's page can be seen on the dark page, whatever his club's colour.

28 December 2026: with no line at a book tonight the bars were filled with his club's own colour, so a Jaguar's were black
and a Cowboy's navy on a near-black page: ten bars nobody could see. The club's colour is mixed into the page's quiet
text colour now. The check below works the mix out for black, the worst any club can bring.
CONTROL: on the code before it the fill is the bare club colour and the test fails."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")
CSS = (WEB / "css" / "styles.css").read_text(encoding="utf-8")


def _lin(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]


def _lum(rgb):
    return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]


def test_the_bars_stand_off_the_page_for_the_darkest_club():
    fn = APP[APP.index("function historyProfileHTML("):]
    fn = fn[:fn.index("\n}\n")]
    m = re.search(r"stroke: `color-mix\(in oklab, \$\{teamPrimaryIn\(r0\.sport, r0\.team\)\} (\d+)%, var\(--text-dim\)\)`", fn)
    assert m, "the bars wear the club's bare colour"
    share = 1 - int(m.group(1)) / 100
    root = CSS[:CSS.index(':root[data-theme="light"]')]
    dim, bg = (re.search(r"--%s: (#[0-9A-Fa-f]{6});" % k, root).group(1) for k in ("text-dim", "bg"))
    # Mixing with black in oklab scales the other colour's lightness by its share, and a grey's light by its cube.
    bar = _lum(_lin(dim)) * share ** 3
    contrast = (bar + .05) / (_lum(_lin(bg)) + .05)
    assert contrast >= 2.4, round(contrast, 2)


if __name__ == "__main__":
    try:
        test_the_bars_stand_off_the_page_for_the_darkest_club()
        print("1 tests passed.")
    except AssertionError as e:
        print("FAIL", str(e)[:200])
        raise SystemExit(1) from None
