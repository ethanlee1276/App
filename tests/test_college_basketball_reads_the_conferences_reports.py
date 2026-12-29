"""College basketball knows who is out from the conferences' own availability reports (29 December 2026).

ESPN's college injury list named nobody at all, so the board's picks were made without knowing who was out. The
reports are the same vendor's and the same shape as football's; engine/cbbavail reads them. Everything here is a stub in
the documented shape: nothing touches the network.

Run directly: `python3 tests/test_college_basketball_reads_the_conferences_reports.py`
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import nba_build as B                                  # noqa: E402
from engine import cbbavail as A                       # noqa: E402
from engine.sources import cfbavail as CA              # noqa: E402

DAY = "2027-01-05"
NOW = CA._ts("2027-01-05T17:00:00Z")
PAGE = ('<iframe src="https://app.hdintelligence.com/?source=BE&amp;sport=Hoops%20Basketball&amp;conf=BE&amp;type=report">'
        '<script>{"u":"https:\\/\\/app.hdintelligence.com\\/?source=BE\\u0026sport=Football\\u0026conf=BE"}</script>')


def _page(url):
    """Each conference's page, holding its own report's address."""
    own = next(c for c, u in A.PAGES.items() if u == url)
    return "ok", "text/html", PAGE.replace("=BE", "=" + own).encode()


def _side(school, *men):
    return {"teamName": school, "rows": [{"name": f" #{i + 1} {n}", "status": w} for i, (n, w) in enumerate(men)]}


def _doc(day=DAY, kind="Game Day", posted="10:00:00", sides=()):
    return {"501": {"ReportType": kind, "publishDate": "2027-01-05", "postedTime": posted, "conferenceTimeZone": "ET",
                    "footer": {"date": day, "time": "19:00:00"}, "games": list(sides)}}


def _slate(*pairs):
    def info(code, loc, nick):
        return {"loc": loc, "short": loc, "name": f"{loc} {nick}"}
    return [{"home": h[0], "away": a[0], "home_info": info(*h), "away_info": info(*a)} for h, a in pairs]


SLATE = _slate((("KU", "Kansas", "Jayhawks"), ("BAY", "Baylor", "Bears")))


def _reset():
    A._LAST.clear()
    A._NEXT.clear()


def test_the_word_for_the_sport_is_read_off_a_conference_page_and_never_guessed():
    assert A.embeds(PAGE)[0] == {"source": "BE", "sport": "Hoops Basketball", "conf": "BE"}
    assert not A._basketball("Football") and not A._basketball("Women's Basketball") and A._basketball("Men's Basketball")
    assert A.asks({}) == {}, "with no word for the sport nothing is asked for"
    got = A.asks({"embeds": {"BigEast": {"source": "BE", "sport": "Hoops Basketball", "conf": "BE"}}})
    assert got["SEC"] == {"source": "SEC", "sport": "Hoops Basketball", "conf": "SEC"} and len(got) == 5


def test_one_page_that_answers_is_enough_for_the_big_four():
    """Their own pages are asked too, and a page that moved costs nothing while any one still carries the sport's word."""
    assert set(A.CONFS) <= set(A.PAGES), "each of the big four has its page"
    for only in A.PAGES:
        state = A.find({}, NOW, lambda url: ("ok", "text/html", PAGE.encode() if url == A.PAGES[only] else b""))
        got = A.asks(state)
        assert set(A.CONFS) <= set(got) and {e["sport"] for e in got.values()} == {"Hoops Basketball"}, (only, got)
        assert [c for c, w in state["pages"].items() if w == "found"] == [only], state["pages"]


def test_a_read_asks_each_conference_once_and_keeps_what_the_schools_said():
    _reset()
    asked = []

    def post(url, body):
        asked.append(body)
        if body["conference"] == "ACC":
            return "HTTP 500", "", b""
        doc = _doc(sides=[_side("Kansas", ("A Guard", "Out"), ("B Wing", "Available")), _side("Baylor")])
        return "ok", "application/json", json.dumps(doc if body["conference"] == "B12" else {}).encode()

    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.json"
        assert A.read_once(NOW, post, _page, out) == A.IDLE_S
        first = len(asked)
        assert first == len(set(A.PAGES) | set(A.CONFS)) == 7 and {b["sport"] for b in asked} == {"Hoops Basketball"}
        A.read_once(NOW + 60, post, lambda url: ("ok", "", b""), out)
        assert len(asked) == first, "a minute later nothing is due"
        state = A.load(out)
        assert state["read"]["ACC"]["status"] == "HTTP 500" and state["read"]["B12"]["men"] == 2
        assert sorted(r["school"] for r in state["reports"]) == ["Baylor", "Kansas"], "a report naming nobody counts"
        assert state["reports"][0]["filed_at"] == "2027-01-05T15:00:00Z", "dated by its own posting time"


def test_nothing_is_read_out_of_season_and_a_dead_source_never_raises():
    _reset()

    def never(*a):
        raise AssertionError("asked out of season")
    assert A.read_once(CA._ts("2027-07-01T12:00:00Z"), never, never, "/nonexistent/x") > 3600
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.json"
        A.read_once(NOW, lambda *a: ("URLError", "", b""), lambda u: ("URLError", "", b""), out)
        assert A.load(out)["pages"]["MVC"].startswith("no report address") and not A.load(out)["reports"]


def test_a_failed_read_is_asked_again_soon_and_a_good_one_is_left_alone():
    _reset()
    asked, ok = [], {"on": False}

    def post(url, body):
        asked.append(body["conference"])
        if body["conference"] == "SEC" and not ok["on"]:
            return "URLError", "", b""
        return "ok", "application/json", json.dumps(_doc()).encode()
    pages = []

    def page(url):
        pages.append(url)
        return _page(url) if ok["on"] else ("ok", "text/html", b"")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.json"
        A.read_once(NOW, post, page, out)
        assert not asked and len(pages) == len(A.PAGES), "no page gave the word, so nobody is asked"
        A.read_once(NOW + 1800, post, page, out)
        assert len(pages) == len(A.PAGES)
        ok["on"] = True
        A.read_once(NOW + 3660, post, page, out)
        assert len(pages) == 2 * len(A.PAGES) and "SEC" in asked, "an hour later the pages are asked again, not a day"
        ok["on"] = False
        _reset()
        asked.clear()
        t = NOW + 7200
        A.read_once(t, post, page, out)
        n = len(asked)
        A.read_once(t + 600, post, page, out)
        assert len(asked) == n, "never closer than a quarter of an hour"
        A.read_once(t + 1860, post, page, out)
        assert asked[n:] == ["SEC"], asked[n:]
        A._NEXT["SEC"] = [t + 1900]
        A.read_once(t + 1960, post, page, out)
        assert asked[n:] == ["SEC"], "a clock time minutes after the last ask waits its quarter of an hour"


def _state(*docs):
    state = {}
    for conf, doc in docs:
        state = A._R.merge(state, A._R.filings(doc, conf, NOW), NOW)
    return state


def test_tonights_words_reach_the_board_and_another_games_do_not():
    state = _state(("B12", _doc(sides=[_side("Kansas", ("A Guard", "Out"), ("B Wing", "Questionable"),
                                             ("C Big", "Available"), ("D Four", "Game Time Decision"))])),
                   ("B12", _doc(day="2027-01-09", sides=[_side("Baylor", ("E Later", "Out"))])))
    espn = {"c big": {"player": "C Big", "status": "Questionable", "injury": "Knee"},
            "z other": {"player": "Z Other", "status": "Out", "injury": ""}}
    got, note = A.overlay(espn, SLATE, DAY, state, NOW)
    assert got["a guard"]["status"] == "Out" and got["a guard"]["team"] == "KU"
    assert got["b wing"]["status"] == "Questionable" and got["d four"]["status"] == "Day-To-Day"
    assert "c big" not in got and got["z other"]["status"] == "Out" and "e later" not in got
    word = _state(("B12", _doc(sides=[_side("Kansas", ("Z Other", "Questionable"))])))
    assert A.overlay(espn, SLATE, DAY, word, NOW)[0]["z other"]["status"] == "Out", "a man ESPN calls out stays out"
    assert A.overlay({}, SLATE, DAY, state, NOW - 86400)[1]["schools"] == 0, "a filing from later than now is not read"
    assert note == {"schools": 1, "listed": 3, "out": 1, "cleared": 1} and "c big" in espn, "the caller's list is not touched"
    hist = {"A Guard": {"team": "KU", "by_week": {"2027-01-02": {}}, "minutes": [31.0, 33.0]}}
    assert B.absences(hist, got) == {"KU": [("A Guard", 32.0)]}, "the build reads him as out"


def test_a_schools_newest_report_speaks_and_part_of_a_name_is_not_a_school():
    state = _state(("B12", _doc(posted="09:00:00", sides=[_side("Kansas", ("A Guard", "Questionable"))])),
                   ("B12", _doc(posted="11:30:00", sides=[_side("Kansas", ("A Guard", "Available"))])),
                   ("B12", _doc(posted="11:45:00", sides=[_side("Kansas State", ("K Man", "Out"))])))
    got, note = A.overlay({}, SLATE, DAY, state, NOW)
    assert got == {} and note["schools"] == 1, "Kansas State's man is not Kansas's, and the later word stands"


def test_the_build_moves_only_when_the_switch_is_on():
    real, A.load = A.load, lambda p=None: _state(("B12", _doc(sides=[_side("Kansas", ("A Guard", "Out"))])))
    clock, A.time = A.time, type("T", (), {"time": staticmethod(lambda: NOW)})
    was = os.environ.pop(A.ENV, None)
    try:
        assert A.mode() == "off" and B.college_reports({}, SLATE, DAY) == {}
        os.environ[A.ENV] = "look"
        assert A.mode() == "look" and B.college_reports({}, SLATE, DAY) == {}, "looking changes nothing"
        os.environ[A.ENV] = "on"
        assert "a guard" in B.college_reports({}, SLATE, DAY)
        A.load = lambda p=None: {"reports": [7]}
        assert B.college_reports({"x": 1}, SLATE, DAY) == {"x": 1}, "a broken file costs the build nothing"
    finally:
        A.load, A.time = real, clock
        os.environ.pop(A.ENV, None)
        if was is not None:
            os.environ[A.ENV] = was


def test_the_injuries_page_names_whose_report_it_is():
    state = _state(("BigEast", _doc(sides=[_side("Butler", ("A Guard", "Out"), ("B Wing", "Available"))])))
    rows = A.page_rows([{"team": "Kansas Jayhawks", "player": "X", "status": "Out"}], state, NOW)
    assert len(rows) == 2 and rows[1]["player"] == "A Guard" and rows[1]["status"] == "Out"
    assert rows[1]["comment"] == "Big East availability report" and rows[1]["team"] == "Butler"
    assert A.page_rows([], state, NOW + 3 * 86400) == [], "gone after two days"
    src = (ROOT / "injuries_build.py").read_text(encoding="utf-8")
    assert '_bb.mode() == "on":\n            sports["cbb"] = _bb.page_rows(' in src, "the page waits for the switch too"


def test_the_reports_are_checked_against_who_played():
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport, player, period, market, value)")
    conn.executemany("INSERT INTO player_game_logs VALUES ('cbb', ?, ?, 'min', ?)",
                     [("B Wing", DAY, 30), ("A Guard", DAY, 0), ("C Big", DAY, 12)])
    state = _state(("B12", _doc(sides=[_side("Kansas", ("A Guard", "Out"), ("C Big", "Out"), ("B Wing", "Available"))])))
    assert A.check(conn, state) == {"filings": 1, "out": 2, "out_played": 1, "available": 1, "available_played": 1}


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
