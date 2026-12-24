"""A big day shows from across the page on the Record's calendar, and its day opens as a summary (24 December 2026).

The owner: "if you're just looking at the calendar real quick, you don't really know unless you're like really looking hard
and reading the numbers". Every report day past 2 units was one colour. Held here: stars and arrows by size, on the report
picks' own scale and the unit books' own; nothing on an ordinary day; the day's best hits first and what won before what
lost.

    python3 tests/test_the_record_calendar_shows_big_days.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_profit_calendar as P                                      # noqa: E402

DAYS = "[" + ",".join(f'{{date: "2026-12-{i:02d}", day_u: {u}, n: 2, w: 1, l: 1}}'
                      for i, u in enumerate((165.3, 56.7, 24.2, 9.3, -28.3, -74.3, -120), 1)) + "]"


def _marks(book):
    got = P._node(f"""return recCalMonthHTML({DAYS}, "2026-12", "", "{book}").match(/<button[\\s\\S]*?<\\/button>/g)
      .map((b) => [(b.match(/rc-mark"[^>]*>([^<]*)/) || [])[1] || "", (b.match(/aria-label="[^"]*, ([^"0-9]+)"/) || [])[1] || ""]);""")
    return got


def test_the_report_picks_days_wear_their_size():
    got = _marks("report")
    if got is None:
        return print("  SKIP node not installed")
    assert got == [["★★★", "huge day"], ["★★", "great day"], ["★", "big day"], ["", ""],
                   ["▼", "rough day"], ["▼▼", "bad day"], ["▼▼▼", "brutal day"]], got


def test_a_book_of_small_stakes_has_a_scale_of_its_own():
    got = _marks("likely")
    if got is None:
        return print("  SKIP node not installed")
    assert got[3][0] == "★★★", "9.3 units is a huge day at a unit's stake or less"
    small = P._node("""return ["likely", "report"].map((b) => [1.9, 2, -4].map((u) => recCalBig(u, b)));""")
    assert small == [[0, 1, 2], [0, 0, 0]], small


def test_the_day_opens_on_its_best_hits_and_lists_what_won_first():
    body = P._fn("recCalDayBodyHTML")
    order = [body.rindex(w) for w in ("Best hits", "Where the units came from", "Everything we posted")]
    assert order == sorted(order), order
    assert body.index('half("Won"') < body.index('half("Lost"')


if __name__ == "__main__":
    tests = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for f in tests:
        f()
    print(f"{len(tests)} tests passed.")
