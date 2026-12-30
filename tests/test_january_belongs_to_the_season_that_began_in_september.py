"""A January day belongs to the season that began in the autumn, where nothing else says which season it is.

    python3 tests/test_january_belongs_to_the_season_that_began_in_september.py

Three places took the calendar's year: the football report of a board that carries no date (engine/gamereport), the
college row of the data page when nothing is rated yet (engine/coverage), and the season the owner's research box starts
on (web/js/more.js). From 1 January all three would have asked for 2027, a season that starts in August.
"""
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import coverage, db, gamereport, teamrates             # noqa: E402


def _on(*ymd):
    """The clock on this day."""
    class Day(dt.date):
        @classmethod
        def today(cls):
            return cls(*ymd)
    return mock.patch("datetime.date", Day)


DAYS = {(2026, 12, 31): 2026, (2027, 1, 1): 2026, (2027, 2, 14): 2026, (2027, 9, 9): 2027}


def test_a_football_report_with_no_date_on_its_board():
    for day, season in DAYS.items():
        with _on(*day), mock.patch.object(gamereport, "_dt", dt):
            assert gamereport._season_of({}) == season, day
            assert gamereport._season_of({"date": "2026-W18"}) == 2026
            assert gamereport._season_of({}, {"date": "2027-01-10"}) == 2026


def test_the_data_pages_college_row_when_nothing_is_rated():
    for day, season in DAYS.items():
        asked = []
        with _on(*day), mock.patch.object(teamrates, "compute_team_ratings",
                                          side_effect=lambda *a, **k: asked.append(k.get("seasons")) or {}):
            coverage.cfb(db.connect(":memory:"))
        assert asked[:2] == [None, [season]], (day, asked)


def test_the_research_box_starts_on_this_season():
    if not shutil.which("node"):
        print("  SKIP node not installed")
        return
    src = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    at = src.index("function researchBoxHTML() {")
    fn = src[at:src.index("\n}\n", at) + 2]
    js = """const icon = () => "", D = Date;
        const at = (iso) => { globalThis.Date = class extends D { constructor(...a) { a.length ? super(...a) : super(iso); }
          static now() { return new D(iso).getTime(); } };
          return (/name="season"[^>]*value="(\\d+)"/.exec(researchBoxHTML()) || [])[1]; };
        """ + fn + """
        console.log(JSON.stringify(["2026-12-31T12:00", "2027-01-01T00:10", "2027-02-14T18:00", "2027-09-09T12:00"].map(at)));"""
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == ["2026", "2026", "2026", "2027"], out.stdout


if __name__ == "__main__":
    n = 0
    for _name, _fn in sorted(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            _fn()
            print("  ok  " + _name)
            n += 1
    print(f"\n{n} tests passed.")
