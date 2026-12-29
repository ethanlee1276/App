"""Basketball reads who every sportsbook took down (engine/hoopsdown).

The odds reader has marked a man priced in one look and by nobody in the next since September; football's and hockey's
builds read the mark and basketball's never did, and college basketball has no other word on who sits. These hold:

  * the odds reader leaves the newest look's names and its time on the basketball game;
  * only a man who really plays, on no injury list, whose team-mates still have prices, is said to be down, and only
    from a look taken before the tip;
  * the report says it, nobody is told he "could shine", and the changes log carries it, and calls him back only when a
    book prices him again;
  * the board counts him as out only when switched on, and off is the default;
  * what is kept can be graded, in the state a man held at a given time before the tip.

Run directly: `python3 tests/test_basketball_reads_who_the_books_took_down.py`
"""
import datetime as dt
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TMP = tempfile.mkdtemp()
os.environ["QB_FEEDSTATE_DIR"] = _TMP
os.environ["QB_MODELS_DIR"] = _TMP      # who each pull priced is kept here: a second run inside two hours read the first's
from engine import feedstate, hoopsdown as HD                # noqa: E402
os.environ[feedstate.ENV_VAR] = _TMP
from engine import gamereport as GR, leaguereport as L, reportlog as RL  # noqa: E402
from engine.nba.arena import ARENA_LEAGUES                    # noqa: E402,F401  (the package loads)

MEN = ["Star Man", "Second Man", "Third Man", "Fourth Man", "Fifth Man"]


class _G:
    def __init__(self, **k):
        self.home, self.away, self.kickoff = "NYK", "IND", "2030-01-10T00:30:00Z"
        self.__dict__.update(k)


KICK = dt.datetime(2030, 1, 10, 0, 30, tzinfo=dt.timezone.utc).timestamp()


def _hist():
    h = {n: {"team": "IND", "dates": ["2030-01-07", "2030-01-05"], "minutes": [34 - i, 30], "pts": [20, 18],
             "by_week": {"2030-01-07": 20}}
         for i, n in enumerate(MEN)}
    h["Bench Man"] = {"team": "IND", "dates": ["2030-01-07"], "minutes": [6]}
    h["Hurt Man"] = {"team": "IND", "dates": ["2029-12-20"], "minutes": [33]}
    h["Home Man"] = {"team": "NYK", "dates": ["2030-01-08"], "minutes": [33]}
    return h


def _found(pulled=("Star Man", "Bench Man", "Hurt Man"), priced=MEN[1:], at=KICK - 3600, listed=()):
    g = _G(pulled_players=list(pulled), priced_players=list(priced), priced_at=at)
    return HD.tonight([g], _hist(), {n: {} for n in listed})


def test_only_a_regular_with_no_word_on_him_is_said_to_be_down():
    row = _found()["IND@NYK"]
    assert set(row["down"]) == {"Star Man"}, row
    assert set(row["priced"]) == set(MEN[1:]) and row["bare"] == {}, "one home man, no home prices: no word on him"
    assert _found(listed=["Star Man"])["IND@NYK"]["down"] == {}, "a report already names him"
    assert _found(priced=MEN[1:4])["IND@NYK"]["down"] == {}, "the team is not up yet"
    assert _found(at=KICK + 60) == {}, "a look after the tip says nothing"
    assert set(_found(pulled=())["IND@NYK"]["bare"]) == {"Star Man"}, "never priced is the other state"


def test_the_odds_reader_leaves_the_names_and_the_time():
    from engine.sources import oddsapi as oa
    import nba_build as NB

    def book(names):
        return {"key": "draftkings", "title": "DraftKings", "markets": [{"key": "player_points", "outcomes": [
            {"name": s, "description": n, "price": -110, "point": 15.5} for n in names for s in ("Over", "Under")]}]}

    def pull(names, age):
        ev = {"id": "e1", "home_team": "New York Knicks", "away_team": "Indiana Pacers",
              "commence_time": "2030-01-10T00:30:00Z", "bookmakers": [book(names)]}
        g = NB._Game("NYK", "IND", "2030-01-10T00:30:00Z", "New York Knicks", "Indiana Pacers")
        was = (oa.list_events, oa.fetch_event_odds, oa.event_cache_age)
        oa.list_events = lambda *a, **k: [ev]
        oa.fetch_event_odds = lambda *a, **k: (ev, oa.Quota("491", "9"))
        oa.event_cache_age = lambda *a, **k: age
        try:
            oa.apply_odds_to_slate(NB._Slate([g], []), api_key="k", sport="nba")
        finally:
            oa.list_events, oa.fetch_event_odds, oa.event_cache_age = was
        return g
    pull(MEN, 7200.0)
    g = pull(MEN[1:], 60.0)
    assert g.pulled_players == ["Star Man"]
    assert g.priced_players == sorted(MEN[1:]) and abs(time.time() - 60 - g.priced_at) < 30


def _text(sec):
    return " ".join(str(b.get("text") or "") for b in (sec or {}).get("blocks") or [])


def test_the_report_says_it_and_reads_him_as_out():
    g = {"home": "NYK", "away": "IND", "date": "2030-01-09", "kickoff": "2030-01-10T00:30:00Z",
         "nba_tape": {"sides": {}, "pulled": ["Star Man"]}}
    c = GR.Ctx(g, {"date": "2030-01-09", "games": [g]}, sport="cbb", names={}, meta={"injuries_read": True})
    said = _text(L.nba_injuries(c))
    assert "Star Man" in said and "taken its bets" in said and "injury report" in said, said
    from engine.availability import OUT, _key, statuses
    assert statuses(c)[_key("Star Man")] == OUT
    assert L.nba_more(g, {"injuries_read": True, "priced": []})["pulled"] == ["Star Man"], "the changes log sees him"
    c.meta["injuries_read"] = False
    unread = _text(L.nba_injuries(c))
    assert "could not read the injury report" in unread and "no injury report" not in unread, unread
    del g["nba_tape"]["pulled"]
    assert L.nba_injuries(c) is None and HD.words([]) == ""


def _snap(pulled, priced, injuries=None):
    """The changes log's facts for one build; ``priced`` None: no fresh look at the prices."""
    g = {"home": "NYK", "away": "IND", "date": "2030-01-09", "nba_tape": {"pulled": pulled}}
    meta = {"injuries_read": True, "injuries": [{"player": p, "team": "IND", "status": s} for p, s in (injuries or {}).items()]}
    if priced is not None:
        meta["priced"] = priced
    return RL.facts(g, {}, more=L.nba_more(g, meta))


def test_the_changes_log_says_he_is_back_only_when_a_book_prices_him():
    def run(*snaps):
        path = os.path.join(tempfile.mkdtemp(), "log.json")
        for i, s in enumerate(snaps):
            got = RL.update(path, {"IND@NYK|2030-01-09": (s, "NYK", "IND")}, f"2030-01-09T1{i}:00:00")
        return [x for e in got["IND@NYK|2030-01-09"]["entries"] for x in e["changes"]]
    up, down = _snap([], ["Star Man"]), _snap(["Star Man"], [])
    took, back = "Every book took down its props on Star Man", "The books have props on Star Man again"
    assert run(up, down) == [took]
    said = run(up, down, _snap([], [], {"Star Man": "Questionable"}), _snap([], [], {"Star Man": "Questionable"}))
    assert said[0] == took and not any("have props on" in x for x in said), said              # a report named him; no book has
    assert run(up, down, _snap([], None), down) == [took], "a build with no fresh price says nothing either way"
    assert run(up, down, up, up) == [took, back], "said once"
    q = _snap([], [], {"Star Man": "Questionable"})
    assert run(up, down, q, _snap([], ["Star Man"], {"Star Man": "Questionable"}))[-1] == \
        "The books have props on Star Man (IND) again"
    # football's facts carry no `priced`: they read as they did
    assert RL.diff({"pulled": ["A"]}, {"pulled": []}, "H", "V") == ["The books have props on A again"]


def test_the_board_counts_him_out_only_when_switched_on():
    was = os.environ.pop(HD.ENV, None)
    try:
        assert not HD.on(), "off is the default"
        os.environ[HD.ENV] = "on"
        assert HD.on()
    finally:
        os.environ.pop(HD.ENV, None)
        if was is not None:
            os.environ[HD.ENV] = was
    import nba_build as NB
    from engine.sources.oddsapi import normalize_name as nn
    listed = HD.overlay({nn("Hurt Man"): {"player": "Hurt Man", "status": "Questionable"}}, _found())
    assert listed[nn("Hurt Man")]["status"] == "Questionable", "a report's word stands"
    named = HD.overlay({nn("Star Man"): {"player": "Star Man", "status": "Questionable"}}, _found())
    assert named[nn("Star Man")]["status"] == "Questionable", "even on the man they took down"
    assert [n for n, _m in NB.absences(_hist(), listed)["IND"]] == ["Star Man"], "his minutes are open, as any man's ruled out"
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "if _hd.on() and any(" in src
    assert '["priced"] = sorted(_dw["priced"])' in src, "the changes log is told who has a price"


def test_what_is_kept_is_graded_in_the_state_he_held():
    if os.path.exists(HD.path()):
        os.remove(HD.path())
    now = KICK - 3600
    HD.note("cbb", "2030-01-09", _found(pulled=(), priced=MEN, at=KICK - 6 * 3600), now)
    HD.note("cbb", "2030-01-09", _found(at=KICK - 3600), now)
    data = json.load(open(HD.path()))
    played = {("2030-01-09", "IND"): {HD._same(n): 30.0 for n in MEN[1:]}}
    assert HD.grade(data, played, "cbb") == {"down": [1, 1], "bare": [0, 0], "priced": [4, 0]}
    assert HD.grade(data, played, "cbb", 2 * 3600) == {"down": [0, 0], "bare": [0, 0], "priced": [5, 1]}
    assert HD.grade(data, {}, "cbb")["down"] == [0, 0], "no box yet: no verdict"
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport, team, period, player, market, value)")
    conn.executemany("INSERT INTO player_game_logs VALUES ('cbb','IND','2030-01-09',?,'min',30)", [(n,) for n in MEN[1:]])
    lines = HD.read(conn, "cbb")
    assert "at the tip: taken down 1 men, 1 did not play (100 in 100)" in lines[1], lines
    assert HD.read(conn, "nba") == ["NBA: nothing kept yet"]
    HD.note("cbb", "2030-07-09", _found(), KICK + 200 * 86400)
    assert list(json.load(open(HD.path()))["cbb"]) == ["2030-07-09"], "old days are let go"


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, f in tests:
        try:
            f()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
