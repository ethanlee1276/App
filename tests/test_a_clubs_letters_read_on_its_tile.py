"""A club's letters can be read on its colour, on the dark look and the light one (29 December 2026).

Where a logo does not load, the club stands as a tile of its own colour with its letters on it (visuals.js teamMark). The
drawing gives the letters white or ink, whichever reads on that colour, and a rule in styles.css put the page's own ink
over it: near-white on the dark look, near-black on the light one. On the light look 117 of the 145 clubs' letters stood
under 3 to 1 (Baltimore's at 1.01), and on the dark one 21 did (Boston's gold at 1.36).

    python3 tests/test_a_clubs_letters_read_on_its_tile.py
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DICTS = {"teams.js": "TEAMS", "teams_mlb.js": "MLB_TEAMS", "teams_nba.js": "NBA_TEAMS", "teams_nhl.js": "NHL_TEAMS",
         "teams_wnba.js": "WNBA_TEAMS"}


def _tiles():
    """{club: (its letters' colour, the tile's two ends)} for every club the page has colours for."""
    visuals = (WEB / "js" / "visuals.js").read_text(encoding="utf-8")
    fns = "\n".join(re.search(rf"^function {n}\(.*?^}}", visuals, re.S | re.M)[0] for n in ("idealText", "shade"))
    assert 'fill="${idealText(t.primary)}"' in visuals and "shade(t.primary, 20)" in visuals and "shade(t.primary, -24)" in visuals
    out = {}
    for name, var in DICTS.items():
        js = (WEB / "js" / name).read_text(encoding="utf-8") + f"""\n{fns}
          console.log(JSON.stringify(Object.fromEntries(Object.entries({var}).map(([k, t]) =>
            [k, [idealText(t.primary), shade(t.primary, 20), shade(t.primary, -24)]]))));"""
        got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
        assert got.returncode == 0, got.stderr[-800:]
        out.update({f"{var} {k}": v for k, v in json.loads(got.stdout).items()})
    return out


def _lum(colour):
    part = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in part)
    return .2126 * r + .7152 * g + .0722 * b


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def test_every_clubs_letters_read_across_the_whole_of_its_tile():
    tiles = _tiles()
    assert len(tiles) >= 140, len(tiles)
    reads = {k: min(_contrast(ink, a), _contrast(ink, b)) for k, (ink, a, b) in tiles.items()}
    low = {k: round(v, 2) for k, v in reads.items() if v < 3}
    assert not low, low
    # Neither white nor ink reaches 4.5 on a mid colour (Carolina's blue, Atlanta's red); on every other one it does.
    for k, (ink, a, b) in tiles.items():
        other = {"#ffffff": "#10152a", "#10152a": "#ffffff"}[ink]
        assert reads[k] >= min(_contrast(other, a), _contrast(other, b)) - .35, (k, ink, round(reads[k], 2))


def test_no_rule_puts_the_pages_own_ink_over_the_drawings():
    for path in sorted((WEB / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"([^{}]*\.team-mark text[^{}]*)\{([^}]*)\}", css):
            assert not re.search(r"(?:^|[;\s])(?:fill|color)\s*:", m[2]), (path.name, m[0].strip())


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(fns)} tests passed.")
