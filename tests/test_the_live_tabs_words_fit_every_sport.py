"""The Live tab's own words fit the sport on the screen.

Seen on 29 December 2026 on the college basketball tab, a game in its second half: "Pick of the Day: the one pick
today is named after, tracked from first pitch to final". The tab is every league's, and a first pitch is baseball's.

    python3 tests/test_the_live_tabs_words_fit_every_sport.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name):
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\n}\n", i) + 3]


def _drawn(src):
    """What a function can print: its source without its comments."""
    return re.sub(r"(?m)^\s*//.*$", "", re.sub(r"/\*[\s\S]*?\*/", "", src))


def test_the_bets_panels_name_no_sports_start():
    src = _drawn(_fn("renderLivePicks"))
    for word in ("first pitch", "kickoff", "tip-off", "puck drop"):
        # (`r.game.kickoff` is a field's name, never printed.)
        assert not re.search(r"(?<![.\w])" + word, src), f"every league's bets are drawn here, and {word!r} is one sport's"
    assert "today’s one pick, tracked from the start to the final" in src


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
