"""Three small faults of the light theme and the game page (28 December 2026).

"Copy link" on a player's page was the light theme's dark words on the club's dark band: 2.3:1. A league out of season
wore the faint grey, 2.1:1 on ivory, and MLB and WNBA all but vanished from the league row. A game's report began at
0 px from the card above it.
Standard library only."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _css(name):
    return re.sub(r"/\*.*?\*/", "", (ROOT / "web/css" / name).read_text(encoding="utf-8"), flags=re.S)


CSS = _css("styles.css")


def _lum(h):
    out = []
    for i in (1, 3, 5):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
    return .2126 * out[0] + .7152 * out[1] + .0722 * out[2]


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def _light(token):
    block = CSS[CSS.index(':root[data-theme="light"] {'):]
    return re.search(r"--%s: (#[0-9A-Fa-f]{6});" % token, block).group(1)


def test_a_league_out_of_season_can_be_read_in_the_light_theme():
    """One grey for both themes since 30 December 2026, off the row's own middle tier: by day that is a step darker, so a
    league in season and one out of it still stand apart."""
    m = re.search(r'\n\.sport-btn\.off-season \{ --text-faint: color-mix\(in srgb, var\(--text-mute\) (\d+)%, var\(--bg\)\); \}', CSS)
    assert m and ':root[data-theme="light"] .sport-btn { --text-mute: var(--text-dim); }' in CSS, \
        "the light theme's league row wears the page's faint grey"
    mute, bg, share = _light("text-dim"), _light("bg"), int(m.group(1)) / 100
    grey = "#" + "".join("%02X" % round(int(mute[i:i + 2], 16) * share + int(bg[i:i + 2], 16) * (1 - share)) for i in (1, 3, 5))
    assert 4.5 <= _contrast(grey, bg) < _contrast(mute, bg) - 1, (grey, "read, and still the quieter one")


def test_copy_link_is_the_nights_on_the_clubs_dark_band():
    css = _css("playerpage.css")
    m = re.search(r"\.plr-hero \.btn\.ghost, \.plr-hero \.btn\.ghost:hover \{([^}]*)\}", css)
    assert m and "color: var(--night-text);" in m.group(1) and "var(--night-3)" in m.group(1), m and m.group(1)


def test_the_game_report_stands_clear_of_the_card_above_it():
    assert "#gp-sec-report { margin-top: 22px; }" in _css("report.css")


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
