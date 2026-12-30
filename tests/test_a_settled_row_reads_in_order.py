"""A settled bet's second line on a phone says the day, the price, then how it did (28 December 2026).

At 390 px the price stood after the row's flexible track: "2026-W16 ·        · -111", two dots with nothing between
them. The month's arrows on the profit calendar fell to a line of their own under the section's title.
Standard library only."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "web/css/record.css").read_text(encoding="utf-8"), flags=re.S)
JS = (ROOT / "web/js/record.js").read_text(encoding="utf-8")


def _phone_row():
    m = re.search(r"\.rl-row, \.pm-rows \.rl-row \{([^}]*)\}", CSS)
    assert m, "the phone's row is one rule for every settled table"
    return m.group(1)


def test_the_price_follows_the_day_and_the_flexible_track_is_last():
    body = _phone_row()
    rows = re.findall(r'"([^"]+)"', body)
    assert [r.split() for r in rows] == [["icon", "main", "main", "main", "pnl"], [".", "date", "odds", "proc", "proc"]], rows
    # The verdict runs on under the units: in its own 70 px "beat close" took a second line on every lost row (29 December).
    cols = re.search(r"grid-template-columns: ([^;]+);", body).group(1)
    assert cols == "20px auto auto minmax(0, 1fr) minmax(72px, max-content)", cols      # wider only for bigger letters


def test_a_dot_is_drawn_only_before_something():
    assert ".rl-odds::before" not in CSS, "the price needs no dot of its own: the day carries one"
    # …and it rides in the first chip: as a piece of its own in a row that wraps, it stood on a line alone (29 December).
    assert '.rl-row > .rl-proc:not(:empty)::before, .rl-chips > .rl-proc:first-child::before { content: "· ";' in CSS
    assert ".rl-chips:not(:empty)::before" not in CSS


def test_a_row_with_no_price_draws_one_dot_not_two():
    """A tier's row ("Top pick · 3 open") has no price: the day's dot and the count's stood apart with a hole between them."""
    both = CSS.index(".rl-row > .rl-proc:not(:empty)::before")
    none = CSS.find(".rl-row.rl-cal > .rl-proc:not(:empty)::before { content: none; }")
    assert none > both, "after the rule it takes back, and as heavy"
    cut = [m for m in re.split(r'(?=<div class="rl-row)', JS) if m.startswith('<div class="rl-row rl-cal')]
    assert cut and not any("rl-odds" in m.split("</div>")[0] for m in cut), "a row of this kind with a price wants its dot"


def test_the_months_arrows_stand_in_the_calendars_card():
    body = JS[JS.index("function recCalendarHTML("):]
    body = body[:body.index("\n}\n")]
    title, card = body[body.index('<div class="section-title">'):].split('<div class="card rc-card rec-cal">')
    assert "${nav}" not in title and card.startswith("${nav}${recCalMonthHTML"), card[:60]
    assert ".rec-cal > .ra-ranges { position: absolute;" in CSS


if __name__ == "__main__":
    import sys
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
