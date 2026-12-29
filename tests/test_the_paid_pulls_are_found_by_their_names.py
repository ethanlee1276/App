"""What the books posted is counted off the paid pulls' own names, never by listing the whole cache
(engine/propmenu.census, engine/sources/oddsapi.event_pulls, 29 December 2026).

data/cache holds every odds file ever bought and every other page ever fetched. Each basketball board listed all of it
to find the few games its league had bought in the last twenty hours; the college board spent 33 seconds there on the
morning of 28 December, with no prop to price. Each event pull now leaves its name in data/cache/pulls/. What these
hold:

  * the cache is listed once on a box, to name the pulls bought before, and never again;
  * the count is the one a listing gives: after a new pull, a second pull of a game, a pull with other markets;
  * a pull whose name could not be left, or a folder we may not write to, is listed the old way, so none is missed;
  * and only recent pulls are looked at, by their names' own dates.

Run directly: `python3 tests/test_the_paid_pulls_are_found_by_their_names.py`
"""
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import oddsbudget as B, propmenu as PM               # noqa: E402
from engine.sources import fetch as F, oddsapi as O              # noqa: E402

#: Every folder listed while a test is watching, whoever lists it (glob, pathlib or os).
LISTED: list = []
WATCH = [False]


def _hook(event, args):
    if WATCH[0] and event in ("os.scandir", "os.listdir"):
        LISTED.append(os.fspath(args[0] if args and args[0] is not None else "."))


sys.addaudithook(_hook)


def _payload(away, home, markets, hours=5):
    tip = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + hours * 3600))
    return {"id": f"{away}{home}", "commence_time": tip, "away_team": away, "home_team": home,
            "bookmakers": [{"key": "fanduel", "title": "FanDuel", "markets": [
                {"key": m, "outcomes": [{"name": "Over", "description": "A Man", "price": -110, "point": 4.5},
                                        {"name": "Under", "description": "A Man", "price": -110, "point": 4.5}]}
                for m in markets]}]}


class _Box:
    """A fetch cache of the test's own, full of other pages, with the odds API faked."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.cache = self.dir / "cache"
        self.cache.mkdir()
        for i in range(300):
            (self.cache / f"espn_summary_{i}.json").write_text("{}")
        self.body = {}

    def __enter__(self):
        box = self

        class _Resp:
            headers = {"x-requests-remaining": "90000", "x-requests-used": "1", "x-requests-last": "1"}

            def read(self):
                return json.dumps(box.body).encode()

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        self.saved = (B.SPEND_LOG, B.DECISIONS_LOG, B.STATE_PATH, O.CACHE_DIR, F.CACHE_DIR, urllib.request.urlopen)
        B.SPEND_LOG, B.DECISIONS_LOG, B.STATE_PATH = (self.dir / "spend.jsonl", self.dir / "decisions.jsonl",
                                                      self.dir / "budget.json")
        O.CACHE_DIR = F.CACHE_DIR = self.cache
        urllib.request.urlopen = lambda req, timeout=None: _Resp()
        return self

    def __exit__(self, *a):
        (B.SPEND_LOG, B.DECISIONS_LOG, B.STATE_PATH, O.CACHE_DIR, F.CACHE_DIR, urllib.request.urlopen) = self.saved

    def before(self, name, payload, age_h):
        """A pull bought before its name was left anywhere."""
        path = self.cache / name
        path.write_text(json.dumps(payload))
        when = time.time() - age_h * 3600
        os.utime(path, (when, when))

    def buy(self, sport, event, payload, markets):
        """A paid pull, through the site's own request."""
        self.body = payload
        got, _ = O.fetch_event_odds(event, "k", markets=markets, sport=sport, ttl=0)
        assert got["home_team"] == payload["home_team"]
        time.sleep(0.02)                                       # the next pull is a later one

    def census(self, sport="cbb"):
        """(the count, how many times the paid cache itself was listed)."""
        LISTED.clear()
        WATCH[0] = True
        try:
            rows = PM.census(sport)
        finally:
            WATCH[0] = False
        return rows, sum(1 for p in LISTED if Path(p) == self.cache)

    def as_listed(self, sport="cbb"):
        """The count off a listing of the cache as it stands (a folder given by hand)."""
        return PM.census(sport, cache_dir=str(self.cache))


def _bought_before(box):
    box.before("odds_event_cbb_e1_aa.json", _payload("Duke", "Kansas", ["h2h", "player_points"]), 3)
    box.before("odds_event_cbb_e2_aa.json", _payload("Iowa", "Ohio State", ["h2h"]), 6)
    box.before("odds_event_cbb_e3_aa.json", _payload("Rider", "Siena", ["player_points"]), 40)
    box.before("odds_event_nba_e4_aa.json", _payload("Celtics", "Knicks", ["player_rebounds"]), 2)
    box.before("odds_slip_event_cbb_e5_aa.json", _payload("Slip", "Checker", ["player_points"]), 1)


def test_the_cache_is_listed_once_and_never_again():
    with _Box() as box:
        _bought_before(box)
        want = box.as_listed()
        assert [r["game"] for r in want] == ["Duke @ Kansas", "Iowa @ Ohio State"], want
        first, listed = box.census()
        assert first == want and listed <= 1, (first, listed)
        again, listed = box.census()
        assert again == want and listed == 0, (listed, "the paid cache was listed again")
        assert box.census("nba") == (box.as_listed("nba"), 0) and box.as_listed("nba")
        # A new pull is counted at once, off its name.
        box.buy("cbb", "e6", _payload("Yale", "Brown", ["h2h", "player_points", "player_assists"]),
                ["h2h", "player_points", "player_assists"])
        rows, listed = box.census()
        assert listed == 0 and rows == box.as_listed() and [r for r in rows if r["game"] == "Yale @ Brown"], rows
        # The same request made again, and the game bought with other markets: the newest pull of a game is the count.
        box.buy("cbb", "e6", _payload("Yale", "Brown", ["h2h"]), ["h2h", "player_points", "player_assists"])
        rows, listed = box.census()
        assert listed == 0 and rows == box.as_listed()
        assert next(r for r in rows if r["game"] == "Yale @ Brown")["posted"] == "no player markets"
        box.buy("cbb", "e6", _payload("Yale", "Brown", ["player_points", "player_points_alternate"]),
                ["player_points", "player_points_alternate"])
        rows, listed = box.census()
        assert listed == 0 and rows == box.as_listed()
        assert next(r for r in rows if r["game"] == "Yale @ Brown")["posted"] == "player props and ladders"


def test_a_game_bought_again_after_a_day_is_counted_again():
    """The same request writes the same file, so its name is there already, dated the first time."""
    with _Box() as box:
        asked = ["h2h", "player_points"]
        name = O.event_cache_name("e3", asked, O.DEFAULT_BOOKS, "cbb")
        box.before(name, _payload("Rider", "Siena", ["h2h"]), 30)
        assert box.census()[0] == [] == box.as_listed(), "a pull of yesterday morning says nothing now"
        box.buy("cbb", "e3", _payload("Rider", "Siena", asked), asked)
        rows, listed = box.census()
        assert listed == 0 and rows == box.as_listed() and rows[0]["posted"] == "player props", rows


def test_a_pull_whose_name_could_not_be_left_is_still_counted():
    with _Box() as box:
        _bought_before(box)
        box.census()
        touch = Path.touch

        def full(self, *a, **k):
            if self.parent.name == O.PULLS_DIR and self.name.startswith("odds_event_"):
                raise OSError(28, "No space left on device")
            return touch(self, *a, **k)
        Path.touch = full
        try:
            box.buy("cbb", "e7", _payload("Yale", "Brown", ["player_points"]), ["player_points"])
        finally:
            Path.touch = touch
        rows, listed = box.census()
        assert listed == 1 and rows == box.as_listed() and [r for r in rows if r["game"] == "Yale @ Brown"], rows
        assert box.census() == (rows, 0), "named by that listing, so the next one is not needed"


def test_a_folder_we_may_not_write_to_is_not_believed():
    """Made by another user, say: this one's pulls could leave no name in it."""
    with _Box() as box:
        _bought_before(box)
        box.census()
        box.before("odds_event_cbb_e8_aa.json", _payload("Penn", "Cornell", ["player_points"]), 0)
        assert not [r for r in box.census()[0] if r["game"] == "Penn @ Cornell"], "no name was left for it"
        access = O.os.access
        O.os.access = lambda p, mode: False if Path(p).name == O.PULLS_DIR else access(p, mode)
        try:
            rows, listed = box.census()
            assert listed >= 1 and [r for r in rows if r["game"] == "Penn @ Cornell"], (listed, rows)
        finally:
            O.os.access = access


def test_the_names_are_dated_as_the_pulls_and_only_event_pulls_have_one():
    with _Box() as box:
        _bought_before(box)
        # A pull that landed while an older one was being named keeps its own, newer, name.
        (box.cache / O.PULLS_DIR).mkdir()
        (box.cache / O.PULLS_DIR / "odds_event_cbb_e2_aa.json").touch()
        box.census()
        names = {p.name: p.stat().st_mtime for p in (box.cache / O.PULLS_DIR).iterdir() if p.name != O.PULLS_NAMED}
        assert sorted(names) == ["odds_event_cbb_e1_aa.json", "odds_event_cbb_e2_aa.json", "odds_event_cbb_e3_aa.json",
                                 "odds_event_nba_e4_aa.json"]
        for name in ("odds_event_cbb_e1_aa.json", "odds_event_cbb_e3_aa.json"):
            assert abs(names[name] - (box.cache / name).stat().st_mtime) < 1e-3
        assert time.time() - names["odds_event_cbb_e2_aa.json"] < 60
        day = time.time() - 86400
        assert sorted(p.name for p in O.event_pulls("cbb", since=day)) == ["odds_event_cbb_e1_aa.json",
                                                                          "odds_event_cbb_e2_aa.json"]
        assert len(O.event_pulls("cbb")) == 3, "every pull has its name, however old"
        assert all(p.parent == box.cache for p in O.event_pulls("cbb"))
        # The slate's pull and the slip checker's own leave none.
        O._name_pull("odds_board_cbb.json")
        O._name_pull("odds_slip_event_cbb_e9_aa.json")
        assert len(list((box.cache / O.PULLS_DIR).iterdir())) == 5


def test_every_event_pull_is_written_by_the_one_request_that_names_it():
    src = (ROOT / "engine" / "sources" / "oddsapi.py").read_text(encoding="utf-8")
    assert src.count("path.write_text(body)") == 1 and "path.write_text(body)\n    _name_pull(cache_name)\n" in src
    for p in list(ROOT.glob("*.py")) + list((ROOT / "engine").rglob("*.py")):
        text = p.read_text(encoding="utf-8")
        for line in text.splitlines():
            assert not ("odds_event_" in line and ("write_text" in line or '"w"' in line)), (p.name, line)


def test_a_cache_that_is_not_there_is_empty_and_is_not_made():
    keep = O.CACHE_DIR, F.CACHE_DIR
    O.CACHE_DIR = F.CACHE_DIR = Path(tempfile.mkdtemp()) / "none"
    try:
        assert PM.census("cbb") == [] and O.event_pulls("cbb") == [] and not O.CACHE_DIR.exists()
    finally:
        O.CACHE_DIR, F.CACHE_DIR = keep


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
