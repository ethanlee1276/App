"""The Record page's receipts room reads in one order, calendar first.

Ethan, 2026-09-08: "re organize all the record pages for every sport as
everything's is just scattered around and unorganized. Maybe we put the
profit calendars at the top of the pages."

The room ran verdict, book sections, the process row with its long
disclosure, two notes, the curve, the calendar, the splits, the settled
rows, the edge panel — and on "All bets" the Most Likely record led and
the pooled book sections trailed after everything, so the two scopes
read in different orders. Every one of those panels earned its place on
some day; nobody ever set them in a row.

THE SPINE, on every scope: the profit calendar; the Most Likely record
on "All bets"; the verdict and its two caveats; records by book; the
running curve; the splits; the settled picks; how this is measured (the
process grade, the era, what counts as a tracked bet); and last the
working, is there an edge at all. Built once in renderRecord; the rooms
add nothing around it.

THE TABS (8 December 2026): the spine is the Overview tab's (the week,
the calendar, its caveats, the running P&L, the settled picks), and every
other record has a tab of its own in one order on every scope: Game
reports, Parlays, Picks, Sim Games, and More, whose first chip is the
verdict with how it is measured and, last, the edge test.

Run directly: `python3 tests/test_record_spine.py`
"""

import os
import sys
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = app_js()


def _render_body():
    i = APP.index("async function renderRecord(")
    return APP[i:APP.index("\nfunction _recordRooms(", i)]


def _rooms():
    i = APP.index("function _recordRooms(")
    return APP[i:APP.index("\n}\n", i)]


def _overview():
    body = _render_body()
    i = body.index("  const overview = ")
    return body[i:body.index(";\n", i)]


# THE TABS (8 December 2026; Ethan: "add more pages and all that shit to make it more organized and neat, so a user
# can go through and clearly see the record for anything they want"). The spine is the Overview's now, and every
# other record has a tab of its own, the same tabs in the same order on every scope.
OVERVIEW = [
    "weekRecapHTML(d.weekly_recap, scope)",
    "+ calendar",
    "+ ridingNote + unstaked + small + monthCard",
    "recAnalytics(pc.curve",
    "recRecentSection(src.recent || [], o.settled)",
]
TABS = ['["receipts", "Overview",', '["reports", "Game reports",', '["parlays", "Parlays",', '["picks", "Picks",',
        '["sims", "Sim Games",', '["more", "More",']
CHIPS = ['["verdict", "The verdict",', '["books", "By book",', '["calibration", "Calibration",',
         '["learning", "What it learned",', '["market", "Model vs market",', '["products", "Side books",',
         '["zeno", "Zeno’s record",']


def test_the_overview_reads_in_one_order_on_every_scope():
    body = _overview()
    at = [body.index(m) for m in OVERVIEW]
    assert at == sorted(at), [m for m, a in zip(OVERVIEW, at)]
    assert "const calendar = recCalendarsHTML(src, likelyCal, reportCal);" in APP


def test_the_calendar_is_the_first_record_in_the_first_room():
    """The week's summary, then the calendar: nothing else draws before it."""
    body = _overview()
    assert body.startswith("  const overview = weekRecapHTML(d.weekly_recap, scope)\n    + calendar\n"), body[:200]
    rooms = _rooms()
    assert rooms.index('["receipts", "Overview",') < rooms.index("rooms.overview") < rooms.index('["reports",')


def test_every_record_has_its_tab_in_one_order():
    rooms = _rooms()
    at = [rooms.index(t) for t in TABS]
    assert at == sorted(at), [t for t, a in zip(TABS, at)]
    more = rooms[rooms.index("const more = recMoreHTML(["):rooms.index('return subtabbedHTML("record", [')]
    at = [more.index(c) for c in CHIPS]
    assert at == sorted(at), [c for c, a in zip(CHIPS, at)]


def test_the_rooms_add_nothing_around_the_strings():
    """Prefixing the Most Likely record and appending the pooled book
    sections in `_recordRooms` is how the two scopes came to read in two
    orders. One call each, built in renderRecord."""
    rooms = _rooms()
    assert "recLikelySection(" not in rooms and "recBookSections(" not in rooms
    assert APP.count("recLikelySection(scoped ?") == 1
    assert APP.count("recBookSections(d.book_records, scope)") == 1
    for k in ("overview", "reports", "parlays", "picks", "verdict", "books", "zeno"):
        assert f"rooms.{k}" in rooms, k


def test_the_notes_qualify_the_record_under_the_calendar():
    """The riding note, the unstaked-picks note and the small-sample note
    are caveats on the headline; they sit under the calendar, the first
    numbers in the first room, once each."""
    body = _overview()
    assert body.index("+ calendar") < body.index("+ ridingNote + unstaked + small") < body.index("recAnalytics(")
    assert "${unstaked}" not in _render_body() and "${small}" not in _render_body(), "a note is drawn twice"


def test_the_measurement_block_has_a_heading_and_sits_before_the_working():
    body = _render_body()
    i = body.index("const measured = `")
    m = body[i:body.index("`;", i)]
    j = m.index("How this is measured")
    assert 'icon("scale", 15)' in m[max(0, j - 120):j]
    assert "what counts as a tracked bet" in m[j:j + 300]
    assert j < m.index('<div class="rec-process-row">') < m.index("recEpochHTML(d, src)") \
        < m.index('recDisclosure("What counts as a tracked bet"') < m.index("${edgePanel}")
    assert "verdict: verdict + measured," in body, "the verdict, then how it is measured: the More tab's first chip"


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in fns:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(fns)} tests passed.")
