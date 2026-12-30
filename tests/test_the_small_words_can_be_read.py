"""The small words that stand on a colour can be read (30 December 2026, the access audit).

The two themes' inks are held on their own grounds (tests/test_contrast.py). These stand on something else, and were
found by measuring the painted page, screen by screen: the count on the bar's Live button (white on light red, 2.5 to 1
on every page of a phone), the count on a lit league of the Live tab (white on gold, 1.7), a league out of season (3.4 at
night, 1.6 on a game's page by day), the money on the Record's chart (4.0 and 2.9), and by day everything small on a
club's colours. The least a small word needs is 4.5 to 1. Each is worked out here from the rule that draws it.

    python3 tests/test_the_small_words_can_be_read.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import contrast as ct                                           # noqa: E402

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
WASH = (ROOT / "web" / "css" / "washfade.css").read_text(encoding="utf-8")
RECORD = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
#: A stadium's blue behind the league row at night, and paper under a third of a navy club, both read off the page.
NIGHT_BLUE, DAY_WASH = (2, 51, 75), (173, 180, 180)


def _hex(value: str) -> tuple:
    v = value.strip().lstrip("#")
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a: tuple, share: float, b: tuple) -> tuple:
    return tuple(round(x * share + y * (1 - share)) for x, y in zip(a, b))


def _dark(name: str) -> tuple:
    return _hex(re.search(r"^\s*--%s:\s*(#[0-9A-Fa-f]{6});" % re.escape(name), CSS, re.M).group(1))


LIGHT = ct.light_tokens(CSS)


def _light(name: str) -> tuple:
    return ct._light_rgb(LIGHT, name)


def _rule(css: str, start: str) -> str:
    i = css.index(start)
    return css[i:css.index("}", i) + 1]


def _least(what: str, ink: tuple, ground: tuple, least: float = 4.5) -> float:
    got = ct.wcag(ink, ground)
    assert got >= least, f"{what}: {got:.2f} to 1 ({ink} on {ground})"
    return got


def test_the_count_on_the_live_button():
    rule = _rule(CSS, "  .tb-badge { position: absolute;")
    assert "background: var(--bad);" in rule and "color: var(--brand-ink);" in rule, rule
    _least("at night", _dark("brand-ink"), _dark("bad"))
    _least("by day", _light("brand-ink"), _light("bad"))


def test_the_count_on_a_lit_league_is_the_chips_own_ink():
    assert _rule(CSS, ".lb-chip.active b {") == ".lb-chip.active b { color: inherit; }"
    assert "color: var(--brand-ink);" in _rule(CSS, ".lb-chip.active {")


def test_a_league_out_of_season_is_grey_and_still_read():
    m = re.search(r"\n\.sport-btn\.off-season \{ --text-faint: color-mix\(in srgb, var\(--text-mute\) (\d+)%, var\(--bg\)\); \}", CSS)
    assert m, "its grey"
    share = int(m.group(1)) / 100
    assert ':root[data-theme="light"] .sport-btn { --text-mute: var(--text-dim); }' in CSS, "by day the others stand darker"
    night = _mix(_dark("text-mute"), share, _dark("bg"))
    day = _mix(_light("text-dim"), share, _light("bg"))
    _least("at night", night, _dark("bg"))
    _least("on a stadium's blue", night, NIGHT_BLUE)
    _least("by day", day, _light("bg"))
    # ...and it still reads as another kind of league than the ones being played.
    assert ct.wcag(_dark("text-mute"), _dark("bg")) - ct.wcag(night, _dark("bg")) > 1.5
    assert ct.wcag(_light("text-dim"), _light("bg")) - ct.wcag(day, _light("bg")) > 1.5


def test_what_stands_on_a_clubs_colours_by_day():
    rule = _rule(WASH, '[data-theme="light"].team-wash :is(.sport-btn, .section-title')
    for name in (".sport-btn", ".section-title", ".live-refresh", ".gp-meta", ".plr-on, .gp-on", ".plr-tab"):
        assert name in rule, name
    m = re.search(r"--text-mute: color-mix\(in srgb, var\(--text\) (\d+)%, var\(--bg\)\);", rule)
    assert m and "--text-dim: var(--text);" in rule, rule
    quiet = _mix(_light("text"), int(m.group(1)) / 100, _light("bg"))
    _least("the quiet tone on a navy club's paper", quiet, DAY_WASH)
    _least("the full ink on it", _light("text"), DAY_WASH)


def test_the_words_on_the_records_charts():
    """Drawn in the page's ink at a share of its strength: 10 px, so a small word."""
    seen = 0
    for tag in re.findall(r"<text[^>]*?>", RECORD):
        m = re.search(r'fill="currentColor"\s+opacity="(0?\.\d+)"', tag)
        if not m:
            continue
        seen += 1
        share = float(m.group(1))
        for ink, ground, theme in ((_dark("text"), _dark("panel-3"), "night"), (_light("text"), _light("bg"), "day")):
            _least(f"{theme}: {tag[:60]}", _mix(ink, share, ground), ground)
    assert seen >= 8, f"only {seen} of the charts' words were read"


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
