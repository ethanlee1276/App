"""The hourly game-line fits read the prices and the games that are new, not the whole tape (29 December 2026).

engine/gamecal grades our totals, spreads and moneylines against each game's closing price, up to once an hour. It
read every price ever filed to find those closes, and fitted college basketball's ratings afresh for every morning
since November: 180.8 to 464.6 seconds of the box's one processor each time on 28 December, nearly all of it work the
hour before had done. The closes are kept now and added to (engine/keptcloses), and each morning's ratings are kept
against the games they came from (engine/hoopscal). What this holds:

  * a second refresh with nothing new asks the tape for its counts and no price, fits no morning, and answers the same;
  * through a random history of prices taken, filed late, written over and taken away, games finished, corrected and
    moved to neutral floors, every close and every fit is what reading everything gives, and most looks read the new
    rows alone;
  * a price written over or taken away, new code, an unreadable file, another history file and a new day each have the
    tape read whole again, that market or all of them, and nothing else does;
  * a morning's ratings are fitted again when anything they were made from changes, and only those mornings;
  * only the box's own history file is kept, and a read made by hand writes nothing;
  * nothing in the code changes a filed price in place, which is what the kept rows rest on.

Offline. Run directly: `python3 tests/test_the_game_line_fits_read_only_what_is_new.py`
"""
import contextlib
import datetime as dt
import json
import os
import random
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import (cbbratings as CR, db, gamebacktest as GB, gamecal as GC, hoopscal as H,   # noqa: E402
                    logcache)

NFL = ["BUF", "KC", "PHI", "DET", "DAL", "SF", "BAL", "CIN"]
MLB = ["NYY", "BOS", "LAD", "ATL", "HOU", "SEA"]
CBB = ["DUKE", "UNC", "KU", "UK", "MSU", "ALA", "CONN", "ARIZ", "GONZ", "espn:9"]
NBA = ["BOS", "NYK", "MIA", "LAL"]
SPORTS = ("nfl", "mlb", "cbb", "nba")
MARKETS = ("total", "spread", "moneyline")
#: The markets a refresh reads the tape for here: three each for football and baseball, two at two books for each
#: basketball league.
READ = 3 * 2 + 4 * 2


def _keptcloses():
    try:
        from engine import keptcloses
    except ImportError:                       # the code before it: every look reads the tape whole
        return None
    return keptcloses


def _day(first, n):
    return (first + dt.timedelta(days=n)).isoformat()


class _Box:
    """A small history file standing for the box's own, with its state in a folder of its own."""

    def __init__(self, seed=1):
        self.rng = random.Random(seed)

    def __enter__(self):
        from engine.sources import fetch as F
        self.dir = Path(tempfile.mkdtemp())
        self.F = F
        self.saved = (F.CACHE_DIR, os.environ.get("QB_FEEDSTATE_DIR"), db.DEFAULT_DB, GC.STATE_PATH)
        F.CACHE_DIR = self.dir / "cache"
        F.CACHE_DIR.mkdir()
        os.environ["QB_FEEDSTATE_DIR"] = str(self.dir / "state")
        GC.STATE_PATH = str(self.dir / "gamecal.json")
        self.path = db.DEFAULT_DB = str(self.dir / "h.db")
        self.conn = db.connect(self.path)
        self.games, self.clock = [], dt.datetime(2026, 12, 20, 8, 0)
        self.K = _keptcloses()
        if self.K:                                         # one day all through, whenever this runs
            self.now, self.K._now = self.K._now, lambda: dt.datetime(2026, 12, 20, 15, 0, tzinfo=dt.timezone.utc)
        self._fill()
        return self

    def __exit__(self, *exc):
        self.conn.close()
        if self.K:
            self.K._now = self.now
        self.F.CACHE_DIR, env, db.DEFAULT_DB, GC.STATE_PATH = self.saved
        if env is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = env
        self.new_process()
        shutil.rmtree(self.dir, ignore_errors=True)

    # -- the history

    def game(self, sport, season, period, date, home, away, hs=None, as_=None, **kw):
        self.games.append((sport, season, period, date, home, away))
        self.score(self.games[-1], hs, as_, **kw)

    def score(self, g, hs, as_, **kw):
        sport, season, period, date, home, away = g
        db.upsert_games(self.conn, [{"sport": sport, "season": season, "period": period, "game_id": f"{away}@{home}",
                                     "home": home, "away": away, "home_score": hs, "away_score": as_, "date": date,
                                     **kw}])
        self.conn.commit()

    def quote(self, g, taken, *, books=("best", "Pinnacle"), start="T23:00:00Z", **kw):
        """One build's prices for a game: its total, its spread and both sides of its moneyline at each book."""
        sport, _season, _period, date, home, away = g
        num = kw.get("line", self.rng.choice((-6.5, -3.0, -1.5, 2.5, 4.0)))
        base = {"sport": sport, "taken_at": taken, "event_id": f"{date}-{away}@{home}{kw.get('event', '')}",
                "home": home, "away": away, "commence_time": date + start if start else None}
        rows = []
        for book in books:
            ml = self.rng.choice((-160, -130, -110, 105, 140))
            rows += [{**base, "book": book, "player": "TOTAL", "market": "total", "over_odds": -110,
                      "line": 45.5 + self.rng.randint(-4, 4), "under_odds": kw.get("under", -110)},
                     {**base, "book": book, "player": home, "market": "spread", "line": num, "over_odds": -112,
                      "under_odds": kw.get("under", -108)},
                     {**base, "book": book, "player": home, "market": "moneyline", "line": 0.0, "over_odds": ml},
                     {**base, "book": book, "player": away, "market": "moneyline", "line": 0.0,
                      "over_odds": kw.get("away_odds", -ml + 10)}]
        db.upsert_odds_history(self.conn, rows)
        self.conn.commit()

    def _fill(self):
        r = self.rng
        for season, first in ((2025, dt.date(2025, 9, 11)), (2026, dt.date(2026, 9, 10))):
            for w in range(16):
                teams = r.sample(NFL, len(NFL))
                for i in range(0, len(teams), 2):
                    date = _day(first, 7 * w)
                    self.game("nfl", season, f"{w + 1:03d}", date, teams[i], teams[i + 1], r.randint(3, 40),
                              r.randint(3, 40), spread=r.choice((-3.0, 2.5, 7.0)), total=r.choice((41.5, 44.0, 47.5)),
                              extra=json.dumps({"ml": [-150, 130], "spread_odds": [-110, -110]}))
                    if season == 2026 and w > 2:
                        self.quote(self.games[-1], _day(first, 7 * w - 2) + "T15:00:00Z", books=("best",))
                        self.quote(self.games[-1], date + "T16:40:00Z", books=("best",))
        for n in range(24):
            teams = r.sample(MLB, len(MLB))
            for i in range(0, len(teams), 2):
                date = _day(dt.date(2026, 8, 20), n)
                self.game("mlb", 2026, date, date, teams[i], teams[i + 1], r.randint(0, 9), r.randint(0, 9))
                self.quote(self.games[-1], date + "T17:10:00Z", books=("best",))
        for sport, teams, last, first, days in (("cbb", CBB, dt.date(2026, 1, 5), dt.date(2026, 12, 1), 14),
                                                ("nba", NBA, dt.date(2026, 1, 5), dt.date(2026, 12, 1), 14)):
            for n in range(8 + days):
                pairs = r.sample(teams, len(teams))
                date = _day(last, n) if n < 8 else _day(first, n - 8)
                for i in range(0, len(pairs), 2):
                    m = r.randint(-18, 22) or 3
                    self.game(sport, 2025 if n < 8 else 2026, date, date, pairs[i], pairs[i + 1], 75 + m, 75)
                    if n >= 11 and i:                      # a game a day is quoted by no book
                        self.quote(self.games[-1], date + "T12:00:00Z")
                        self.quote(self.games[-1], date + "T22:45:00Z")
                        self.quote(self.games[-1], date + "T23:20:00Z")            # in play: never a close

    def of(self, sport, date=None, last=1):
        got = [g for g in self.games if g[0] == sport and (date is None or g[3] == date)]
        return got[-last]

    # -- the looks

    def new_process(self):
        H._LAST.clear()
        GC._cache.clear()

    @contextlib.contextmanager
    def watched(self):
        """``{"prices": the statements that read the tape's rows, "fits": the ratings fitted}``."""
        seen, real = {"prices": [], "fits": 0}, CR.adjusted

        def counted(*a, **k):
            seen["fits"] += 1
            return real(*a, **k)

        def heard(sql):
            if "odds_history" in sql and "COUNT(" not in sql:
                seen["prices"].append(" ".join(sql.split())[:160])

        CR.adjusted = counted
        self.conn.set_trace_callback(heard)
        try:
            yield seen
        finally:
            CR.adjusted = real
            self.conn.set_trace_callback(None)

    def refresh(self):
        """(what a refresh answered, less its stamps; what it read) in a process of its own."""
        self.new_process()
        with self.watched() as seen:
            out = GC.refresh(self.conn)
        for a in out["adopted"]:
            a.pop("fit_at")
        return out, seen

    def fits(self, sports=SPORTS):
        self.new_process()
        return {(s, m): [repr(getattr(f, k)) for k in f.__slots__]
                for s in sports for m in MARKETS for f in (GC.fit_one(self.conn, s, m),)}

    def closes(self, sports=SPORTS):
        """Every close the fits read, each as its own reader gives it."""
        ours = getattr(GC, "_harvested", lambda c, s, m: _whole(c, s, m))
        keep = {"keep": True} if _keptcloses() else {}
        return {(s, m): ours(self.conn, s, m) for s in sports if s in ("nfl", "mlb") for m in MARKETS} | {
            (s, "pregame"): H.pregame_closes(self.conn, s, **keep) for s in sports if s in ("cbb", "nba")}

    def truth(self, sports=SPORTS):
        """(the closes, the fits) with everything read from the history file itself."""
        real = logcache.enabled_for
        logcache.enabled_for = lambda conn: False
        try:
            return ({(s, m): _whole(self.conn, s, m) for s in sports if s in ("nfl", "mlb") for m in MARKETS} | {
                (s, "pregame"): H.pregame_closes(self.conn, s) for s in sports if s in ("cbb", "nba")},
                self.fits(sports))
        finally:
            logcache.enabled_for = real
            self.new_process()

    def look(self, sports=SPORTS):
        """What the next look reads (the markets read whole, the new rows of the others, the ratings fitted), after
        holding its closes and its fits to the truth."""
        K = _keptcloses()
        if K:
            K.LAST.clear()
        with self.watched() as seen:
            fits = self.fits(sports)
        told = dict(K.LAST) if K else {"every market": (0, "read whole, as every look was")}
        closes, right = self.truth(sports)
        assert fits == right, [(k, fits[k], right[k]) for k in fits if fits[k] != right[k]][:2]
        if K:
            K.LAST.clear()
        assert self.closes(sports) == closes, "a close is not the one the whole tape gives"
        assert not K or all(said == (0, "") for said in K.LAST.values()), ("a look straight after another", K.LAST)
        return ({k: why for k, (_n, why) in told.items() if why}, sum(n for n, why in told.values() if not why),
                seen["fits"])


def _whole(conn, sport, market):
    return GB.moneyline_closes(conn, sport) if market == "moneyline" else GB.game_line_closes(conn, sport, market)


def test_a_second_refresh_reads_no_price_and_fits_no_morning_again():
    with _Box() as b:
        first, _seen = b.refresh()
        assert {m["key"] for m in first["measured"]} >= {"nfl:total", "nfl:spread", "nfl:moneyline", "mlb:total",
                                                         "cbb:spread", "cbb:moneyline", "nba:spread"}, first
        again, seen = b.refresh()
        assert again == first, "nothing was new and the answer moved"
        assert not seen["prices"], f"nothing was new, and the tape's prices were read again: {seen['prices'][:2]}"
        assert not seen["fits"], f"nothing was new, and {seen['fits']} mornings' ratings were fitted again"
        assert GC.LAST["tape"] == {"kept": READ, "new_rows": 0}, GC.LAST
        assert GC.LAST["mornings"] == {"kept": 12}, "eleven mornings with a quoted game, and last season's ratings"
        assert {"basketball closes", "basketball ratings", "harvested closes"} <= set(GC.LAST["parts"])
        _closes, right = b.truth()
        assert b.fits() == right, "a fit is not the one the whole tape gives"


def test_a_random_history_gives_what_reading_everything_gives():
    alone = looks = 0
    for seed in range(5):
        with _Box(seed) as b:
            r, taken = b.rng, []
            b.look()
            for step in range(14):
                for _ in range(r.randint(1, 3)):
                    b.clock += dt.timedelta(minutes=r.randint(1, 400))
                    g, now = r.choice(b.games), b.clock.strftime("%Y-%m-%dT%H:%M:00Z")
                    what = r.random()
                    if what < 0.35:                                        # a build's prices, some for a game long over
                        b.quote(g, now, line=r.choice((-8.0, 1.0, 9.5)))
                        taken.append((g, now))
                    elif what < 0.5:                                       # an old day's, filed late
                        b.quote(g, f"{g[3]}T{r.randint(10, 23)}:{r.randint(10, 59)}:00Z", line=12.5)
                    elif what < 0.6 and taken:                             # the same minute's, written over
                        b.quote(*r.choice(taken), line=-20.0, under=r.choice((None, -105)))
                    elif what < 0.65 and taken:                            # taken away
                        _g, at = taken.pop(r.randrange(len(taken)))
                        b.conn.execute("DELETE FROM odds_history WHERE taken_at=? AND rowid < "
                                       "(SELECT MAX(rowid) FROM odds_history)", (at,))
                        b.conn.commit()
                    elif what < 0.85:                                      # a final, or a corrected one
                        b.score(g, r.randint(60, 90), r.randint(91, 99))
                    elif g[0] == "cbb":                                    # the race's day file, a neutral floor in it
                        _day_file(b, g[3], neutral=r.random() < 0.6)
                    else:                                                  # a new game, finished
                        date = b.clock.date().isoformat()
                        sport, teams = r.choice((("cbb", CBB), ("nba", NBA), ("mlb", MLB)))
                        h, a = r.sample(teams, 2)
                        b.game(sport, 2026, date, date, h, a, 80, r.randint(60, 79))
                        b.quote(b.games[-1], date + "T01:00:00Z")
                whole, _new, _fits = b.look(SPORTS if step % 5 == 4 else (r.choice(SPORTS),))
                looks += 1
                alone += not whole
    assert alone > looks / 2, f"{alone} of {looks} looks read the new prices alone"


def _day_file(b, day, neutral):
    rows = []
    for home, away, hs, as_ in b.conn.execute("SELECT home, away, home_score, away_score FROM games WHERE "
                                              "sport='cbb' AND season=2026 AND period=? ORDER BY game_id", (day,)):
        rows.append({"id": "x", "date": day, "home": home, "away": away, "home_score": hs, "away_score": as_,
                     "neutral": neutral})
    (b.F.CACHE_DIR / f"cbb_slate_{day.replace('-', '')}.json").write_text(json.dumps({"rows": rows}))


def test_the_tape_is_read_whole_when_a_kept_price_can_no_longer_be_trusted_and_not_before():
    with _Box() as b:
        whole, _new, _fits = b.look()
        assert set(whole.values()) == {"nothing kept yet"} and len(whole) == READ, (
            "the first look keeps what it read", whole)
        assert b.look() == ({}, 0, 0), "nothing new"
        # A later price for a finished game moves its close: the new rows alone are read, and the close is the new one.
        g = b.of("nfl")
        was = b.closes()[("nfl", "total")][(g[3], g[4], g[5])]
        b.quote(g, g[3] + "T16:55:00Z", books=("best",))
        assert b.look() == ({}, 4, 0), "a total, a spread and two moneylines"
        assert b.closes()[("nfl", "total")][(g[3], g[4], g[5])] != was
        # One filed late, for a morning already past, moves nothing: the later one stands.
        now = b.closes()
        b.quote(g, g[3] + "T09:00:00Z", books=("best",))
        assert b.look() == ({}, 4, 0) and b.closes() == now
        # A quote with a side missing is not a close, and a price taken in play is not one either.
        b.quote(g, g[3] + "T16:58:00Z", books=("best",), under=None, away_odds=None)
        hoops = b.of("cbb")
        b.quote(hoops, hoops[3] + "T23:00:00Z")
        b.quote(hoops, hoops[3] + "T22:50:00Z", start=None)
        assert b.look()[0] == {}
        assert b.closes()[("nfl", "total")] == now[("nfl", "total")]
        assert b.closes()[("cbb", "pregame")] == now[("cbb", "pregame")]
        # A game filed under a second event is closed by the later of the two in the events' own order.
        for event, line in (("-2", -9.0), ("-1", -5.0)):
            b.quote(hoops, hoops[3] + "T21:00:00Z", event=event, line=line)
        assert b.look()[0] == {}
        assert b.closes()[("cbb", "pregame")][(hoops[3], hoops[4], hoops[5])]["spread"] == -9.0
        # Written over in its own minute, whatever was kept: those markets are read whole, and no other.
        b.quote(g, g[3] + "T16:55:00Z", books=("best",), under=None)
        over = "a kept price was written over or taken away"
        assert b.look()[0] == {f"nfl {m} best": over for m in MARKETS}
        assert b.look() == ({}, 0, 0)
        b.conn.execute("DELETE FROM odds_history WHERE sport='mlb' AND market='total' AND taken_at LIKE '2026-08-29%'")
        b.conn.commit()
        assert b.look()[0] == {"mlb total best": over}


def test_new_code_a_new_day_another_file_and_an_unreadable_one_read_the_tape_whole():
    K = _keptcloses()
    assert K, "every look reads the tape whole"
    assert abs((K._now() - dt.datetime.now(dt.timezone.utc)).total_seconds()) < 60, "its clock is the real one, in UTC"
    with _Box() as b:
        b.look()
        real, now = logcache.code_hash, K._now
        try:
            logcache.code_hash = lambda p: real(p) + ("new" if p == K.__file__ else "")
            assert set(b.look()[0].values()) == {"new code"}
        finally:
            logcache.code_hash = real
        assert set(b.look()[0].values()) == {"new code"} and b.look() == ({}, 0, 0)
        # The day turns at ten in the morning, UTC: never in the middle of a night's games.
        assert K._today() == "2026-12-20"
        today = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        try:
            for hours, whole in ((10, False), (33.9, False), (34, True), (57, False)):
                K._now = lambda h=hours: today + dt.timedelta(hours=h)
                assert set(b.look()[0].values()) == ({"a new day"} if whole else set()), hours
        finally:
            K._now = now
        b.look()
        # A file cut short, one that holds something else, one with a part missing and one that is gone are read as none.
        folder = Path(os.environ["QB_FEEDSTATE_DIR"]) / K.DIRNAME
        files = sorted(folder.glob("*.json"))
        assert len(files) == READ, files
        texts = [files[0].read_text()[:90], "[1, 2]"] + [
            json.dumps({k: v for k, v in json.loads(f.read_text()).items() if k != part})
            for f, part in zip(files[2:], ("rows", "top", "count"))] + [None]
        for f, text in zip(files, texts):
            f.unlink() if text is None else f.write_text(text)
            whole = b.look()[0]
            assert list(whole.values()) == ["the kept file could not be read" if text else "nothing kept yet"], whole
        assert b.look() == ({}, 0, 0) and not list(folder.glob("*.tmp"))
        # Another history file with the same rows is not the one these were kept from.
        b.conn.close()
        shutil.copy(b.path, b.dir / "other.db")
        b.path = db.DEFAULT_DB = str(b.dir / "other.db")
        b.conn = db.connect(b.path)
        assert set(b.look()[0].values()) == {"another history file"}


def test_a_morning_is_fitted_again_when_what_it_was_made_from_changes_and_not_before():
    with _Box() as b:
        assert b.look(("cbb",))[2] == 12, "eleven mornings and last season's"
        assert b.look(("cbb",))[2] == 0, "nothing was new, and mornings were fitted again"
        today, yesterday = b.of("cbb")[3], "2026-12-13"
        assert (today, _day(dt.date(2026, 12, 1), 12)) == ("2026-12-14", yesterday)
        # Tonight's final is graded on this morning's ratings: a game more, and nothing to fit.
        before = b.fits(("cbb",))[("cbb", "spread")][2]
        b.game("cbb", 2026, today, today, "DUKE", "KU", 81, 77)
        b.quote(b.games[-1], today + "T20:00:00Z")
        assert b.look(("cbb",))[2] == 0 and int(b.fits(("cbb",))[("cbb", "spread")][2]) == int(before) + 1
        # Yesterday's late final, and a score of four days ago put right: the mornings after each, no more.
        b.game("cbb", 2026, yesterday, yesterday, "UNC", "MSU", 70, 77)
        assert b.look(("cbb",))[2] == 1
        b.score(b.of("cbb", "2026-12-10"), 99, 61)
        assert b.look(("cbb",))[2] == 4
        # A neutral floor in the race's day file, and the first quote on a day that had none.
        _day_file(b, "2026-12-11", neutral=False)
        fits = b.look(("cbb",))[2]
        assert fits in (0, 3), "the same games, in the day file's order"
        _day_file(b, "2026-12-11", neutral=True)
        assert b.look(("cbb",))[2] == 3
        b.quote(b.of("cbb", "2026-12-02"), "2026-12-02T20:00:00Z")
        assert b.look(("cbb",))[2] == 12, "a new first morning, and each after it starts from the one before"
        # Last season's score put right is behind every morning.
        b.score(b.of("cbb", "2026-01-06"), 60, 99)
        assert b.look(("cbb",))[2] == 13
        assert b.look(("cbb",))[2] == 0
        kept = Path(os.environ["QB_FEEDSTATE_DIR"]) / H.MORNINGS_FILE
        assert len(json.loads(kept.read_text())["fits"]) == 13, "the mornings the last walk read, and no other"
        # Every morning again when the code that fits them changes, or the kept file cannot be read.
        real = logcache.code_hash
        for name in ("cbbratings.py", "ncaarace.py", "hoopscal.py"):
            def hashed(p, name=name):
                return real(p) + ("new" if isinstance(p, tuple) and any(str(f).endswith(name) for f in p) else "")
            files = []
            logcache.code_hash = lambda p: (files.append(p), hashed(p))[1]
            try:
                assert b.look(("cbb",))[2] == 13, name
                assert any(isinstance(p, tuple) for p in files)
            finally:
                logcache.code_hash = real
            assert b.look(("cbb",))[2] == 13 and b.look(("cbb",))[2] == 0
        for text in (kept.read_text()[:200], "[]", '{"code": 1}'):
            kept.write_text(text)
            assert b.look(("cbb",))[2] == 13 and b.look(("cbb",))[2] == 0


def test_only_the_boxs_own_file_is_kept_and_a_read_by_hand_writes_nothing():
    with _Box() as b:
        state = Path(os.environ["QB_FEEDSTATE_DIR"])
        H.pregame_closes(b.conn, "cbb")
        assert not state.exists(), "a read made by hand wrote a file"
        db.DEFAULT_DB = str(b.dir / "the_real_one.db")
        out, seen = b.refresh()
        again, more = b.refresh()
        assert out == again and seen == more and seen["prices"] and seen["fits"], "a test's file is read every time"
        assert not state.exists() and "tape" not in GC.LAST, "a file that is not the box's was kept"
        # A history file from before the tape's index is read the old way, and nothing of it is kept.
        db.DEFAULT_DB = b.path
        b.conn.execute("DROP INDEX idx_odds_hist_lookup")
        b.conn.commit()
        assert b.look()[:2] == ({}, 0) and not (state / "keptcloses").exists()


def test_nothing_changes_a_filed_price_in_place():
    """The kept rows rest on it: a price is filed, or written over by INSERT OR REPLACE under a new number."""
    assert "INSERT OR REPLACE INTO {table}" in (ROOT / "engine" / "db.py").read_text(encoding="utf-8")
    changes = re.compile(r"(UPDATE\s+odds_history|DELETE\s+FROM\s+odds_history|INTO\s+odds_history|[\"']\s*VACUUM)", re.I)
    for f in [*ROOT.glob("*.py"), *(ROOT / "engine").rglob("*.py")]:
        got = changes.findall(f.read_text(encoding="utf-8", errors="replace"))
        assert not got, f"{f.name} changes the tape ({got[0]}): engine/keptcloses has to forget what it kept"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
