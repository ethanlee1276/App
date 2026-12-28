"""Five small layout faults a phone showed, each measured on the page at 390 px (28 December 2026).

  * a report pick's number stood alone on a line above a long name (22 px higher than the name; now level with it);
  * Injuries' third number stood 19 px right of the first (label edges 12, 219, 31, 219; now 12, 219, 12, 219);
  * a player's "Recent games" opened on an empty block: "PASSING" was centred over a table wider than the screen, so its
    word was off to the right; it starts at the left now;
  * the coin page's two folds had no arrow, so nothing said they open;
  * on Picks, the line about Zeno's bets was cut by the card above it (6 px under it; now 10 below).
CONTROL: all five tests fail on the code before it."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "web" / "css"


def _css(name):
    return re.sub(r"/\*.*?\*/", "", (CSS / f"{name}.css").read_text(encoding="utf-8"), flags=re.S)


def test_a_report_picks_number_stands_beside_its_name():
    c = _css("report")
    assert ".gr-pick-head > .gr-pick-n { flex: none; align-self: flex-start; }" in c
    assert ".gr-pick-head > .gr-pick-what { flex: 1 1 calc(100% - 40px); min-width: 0; }" in c


def test_four_numbers_in_two_columns_line_up():
    c = _css("styles")
    rule = "@media (max-width: 760px) { .stats:not(#stats) > .tile:nth-child(odd) { border-left: 0; padding-left: 0; } }"
    assert rule in c and c.index(rule) > c.index(".stats > .tile:first-child {")


def test_a_wide_tables_group_names_start_at_the_left():
    assert re.search(r"\.gl-groups th \{ text-align: left;", _css("gamelog"))


def test_a_coins_folds_say_they_open():
    c = _css("crypto")
    assert ':is(.cx-rec, .cx-tech-more) > summary::after { content: "▾"; margin-left: auto;' in c
    assert ":is(.cx-rec, .cx-tech-more)[open] > summary::after { transform: rotate(180deg); }" in c


def test_the_line_about_zeno_clears_the_card_above_it():
    assert ".hd-stats:not(.rec-ribbons) + .hd-who { margin-top: 10px; }" in _css("styles")


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:120])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
