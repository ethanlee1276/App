"""The Record page leads with the last settled day (29 December 2026).

"How did we do last night?" is what most people open the page for in the morning, and its first screen said only the
whole record: the day itself stood 1,422 px down a phone, behind a tap, on whichever calendar was showing. The last
day leads now, a tile for each book the calendars keep (the game reports with their parlays, Most Likely, Edge), and
a tile opens that day where every bet of it is listed.

CONTROL: on the page before it every test fails (no such function). Broken by hand, yesterday taken by the UTC date,
a day from a fortnight ago still led with, and a book with no bet that day given a tile each fail the test that names
them."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(src, name):
    at = src.index(f"function {name}(")
    return src[at:src.index("\n}\n", at) + 3]


def _draw(edge, likely, report, now):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = "const escapeHtml = String, toneOf = (u) => (u > 0 ? 'pos' : u < 0 ? 'neg' : '');\n" + _fn(APP, "etToday") \
        + _fn(REC, "recCalBooks") + _fn(REC, "recLastDayHTML") + f"""
console.log(JSON.stringify(recLastDayHTML({{ curve: {json.dumps(edge)} }}, {json.dumps(likely)}, {json.dumps(report)},
  Date.parse({json.dumps(now)}))));"""
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def day(date, u, w, l, **more):
    return dict({"date": date, "day_u": u, "n": w + l, "w": w, "l": l}, **more)


REPORT = {"days": [day("2026-12-26", 4, 9, 9), day("2026-12-27", 9.314, 122, 155, parts={"parlays": {"n": 137}})]}
LIKELY = {"days": [day("2026-12-27", -0.26, 139, 78)]}
EDGE = [day("2026-12-26", 5.72, 15, 6)]
MORNING = "2026-12-28T13:30:00Z"


def test_the_morning_after_says_last_night_a_tile_a_book():
    got = _draw(EDGE, LIKELY, REPORT, MORNING)
    if got is None:
        return
    assert "<h3>Last night<span>Sun, Dec 27 · parlays at our take price</span>" in got, got
    tiles = re.findall(r'data-rc-last="(\w+)" data-date="([\d-]+)"><i>([^<]+)</i><b class="(\w*)">([^<]+)</b><i>([^<]+)<', got)
    assert tiles == [("report", "2026-12-27", "Game reports", "pos", "+9.31u", "122-155"),
                     ("likely", "2026-12-27", "Most Likely", "neg", "−0.26u", "139-78")], tiles
    # Edge had no bet that day: no tile, and never the day before's numbers beside last night's
    assert "Edge" not in got


def test_the_day_is_the_easts():
    # 9 PM on the 27th in New York is already the 28th in UTC: the 27th is today there, not last night
    got = _draw(EDGE, LIKELY, REPORT, "2026-12-28T02:00:00Z")
    if got is not None:
        assert "<h3>Today so far<" in got, got
    evening = _draw(EDGE, LIKELY, REPORT, "2026-12-29T01:00:00Z")      # 8 PM on the 28th there
    if evening is not None:
        assert "<h3>Last night<" in evening, evening
    later = _draw(EDGE, LIKELY, REPORT, "2026-12-30T15:00:00Z")
    if later is not None:
        assert "<h3>The last day settled<" in later, later


def test_a_day_that_has_not_come_is_not_the_last_one_and_sgpx_alone_says_its_price():
    """A bowl game's bet settled under a date still to come must not lead the page; SGPX tickets are parlays, priced as such."""
    early = {"days": REPORT["days"] + [day("2026-12-31", 1, 1, 0)]}
    got = _draw(EDGE, LIKELY, early, MORNING)
    if got is None:
        return
    assert "Sun, Dec 27" in got and "Dec 31" not in got, got
    cross = {"days": [day("2026-12-27", 1, 2, 1, parts={"parlays": {"n": 0}, "sgpx": {"n": 3}})]}
    assert "parlays at our take price" in _draw([], None, cross, MORNING)
    own = {"days": [day("2026-12-27", 1, 2, 1, parts={"picks": {"n": 3}})]}
    assert "take price" not in _draw([], None, own, MORNING)


def test_an_old_day_or_none_leads_with_nothing():
    if _draw(EDGE, LIKELY, REPORT, "2027-01-10T15:00:00Z") is not None:
        assert _draw(EDGE, LIKELY, REPORT, "2027-01-10T15:00:00Z") == ""
        assert _draw([], None, None, MORNING) == ""


def test_the_page_draws_it_over_the_record_and_a_tile_opens_the_day():
    # …and the year's card, from New Year's Eve to 10 January and only with its switch on, stands right under it.
    assert re.search(r"scopeBar \+ winBar\s*\+ recLastDayHTML\(src, likelyCal, reportCal\)\s*"
                     r"\+ \(scoped \? \"\" : recYearHTML\(year\)\)\s*\+ \(ribbons", REC)
    at = REC.index('querySelectorAll("[data-rc-last]")')
    tap = REC[at:at + 500]
    for said in ("_recCalBook = b.dataset.rcLast", "_recCalDay = b.dataset.date", '_subtab.record = "receipts"', "renderRecord()"):
        assert said in tap, said
    assert '["receipts", "Overview"' in REC, "the tab the calendar is on"


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
