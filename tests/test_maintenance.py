"""Tests for the daily self-maintenance loop (stubbed chores, temp state)."""

import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import maintenance


def _no_feeds(monkeypatch):
    """Nothing in this file is about a feed, and four chores reach one.

    `_wnba_day` was nulled at every one of these call sites for exactly
    that reason: "the WNBA day-ingest hits the network; these tests are
    about the scheduling, not the feed". The NHL blocks, the NBA block and
    the faces backfill landed in `_run_chores` later and nobody came back
    here, so one run of this file made 139 live third-party requests — 32
    NHL roster calls per `run_if_due` on any September-or-later date, plus
    statsapi's active rosters once per sport. Each is swallowed by the
    chore's own `except Exception` and logged as a warning nothing asserts
    on, which is why the file stayed green and said nothing about it.

    THAT GREEN MEANS DIFFERENT THINGS ON DIFFERENT MACHINES, which is the
    defect rather than the latency. Where there is no egress the calls
    fail instantly and the tests pass. On the laptop they are made for
    real, and `nhl_catch_up` carries a twenty-minute wall-clock budget to
    spend inside a test about scheduling.

    Stubbed rather than nulled where the chore has no module-level hook to
    null: the NHL, NBA and faces blocks import `nhldata`, `nbadata` and
    `facesfill` INSIDE `_run_chores`, so the attribute is read at call
    time and a patch on the module object is seen. `_nba_day` is nulled
    beside `_wnba_day` all the same — it is the sibling hook the open-pick
    loop reaches through, and the asymmetry would be the puzzle.
    """
    import facesfill
    from engine import ingest
    from engine.sources import nbadata, nhldata

    monkeypatch.setattr(maintenance, "_nba_day", None)
    monkeypatch.setattr(maintenance, "_wnba_day", None)
    # College basketball's day ingest (2026-11-13), ESPN's scoreboard and box
    # scores: the same hook, nulled for the same reason.
    monkeypatch.setattr(maintenance, "_cbb_day", None)
    # The NFL weekly-results pull (nflverse on github.com) runs August to
    # February, and January is the date the property test below uses. It
    # read as green only when another test in the same run had just left
    # a fresh player_stats CSV in data/cache — so the gate passed or failed
    # by test order. Found 2026-10-07; stubbed like the NHL and NBA pulls.
    monkeypatch.setattr(ingest, "ingest_nfl_results",
                        lambda conn, season: {"player_logs": 0, "skipped": []})
    # The daily NFL schedule refresh (nflverse's games.csv, on GitHub) — the
    # same trap one more time: green only when an earlier test had left the
    # CSV in data/cache. Found 2026-10-11 by running the suite with the
    # network refused; read at call time, so the module patch is seen.
    from engine.sources import nflverse
    monkeypatch.setattr(nflverse, "load_schedules", lambda force=False: [])
    monkeypatch.setattr(nhldata, "refresh_rosters",
                        lambda conn, date, **kw: {"teams": 0, "players": 0,
                                                  "faces_changed": 0,
                                                  "failed": []})
    monkeypatch.setattr(nhldata, "ingest_day",
                        lambda conn, day, **kw: {"games": 0, "player_logs": 0,
                                                 "skipped": []})
    # The clubs' season pages, read for a finished game with no row at all
    # (FINALS1, 18 November): the same feed, the same stub.
    monkeypatch.setattr(nhldata, "days_owed", lambda conn, season, today, **kw: [])
    monkeypatch.setattr(nbadata, "ingest_nba_date",
                        lambda conn, day, **kw: {"games": 0, "player_logs": 0,
                                                 "skipped": []})
    # …and ESPN's, which the NBA's nightly results read since 2026-10-14
    # (the league's CDN answers the box 403): the stub follows the feed.
    from engine.sources import nbaespn
    monkeypatch.setattr(nbaespn, "ingest_day",
                        lambda conn, day, **kw: {"games": 0, "player_logs": 0,
                                                 "skipped": []})
    monkeypatch.setattr(facesfill, "fill", lambda conn, sport: (0, 0, 0))
    # The carry chart's feeds (2026-10-13): the NGS rushing file and the
    # one-time reads of last season's play-by-play and college play file,
    # all on github.com — and the "a finished game has no chart yet" check,
    # which starts the play-by-play read on any in-season date. Read at
    # call time inside `_run_chores`, so the module patch is seen.
    from engine import carries
    monkeypatch.setattr(carries, "fetch_ngs_rushing", lambda ttl=0: [])
    monkeypatch.setattr(carries, "backfill_nfl", lambda conn, season: 0)
    monkeypatch.setattr(carries, "backfill_cfb", lambda conn, season: 0)
    monkeypatch.setattr(carries, "nfl_behind", lambda conn, season, today, table="carries": False)
    # And the route chart's (2026-10-13): the NGS receiving file, last
    # season's targets once, and the participation and FTN files the
    # play-by-play read joins its targets to.
    from engine import targets
    monkeypatch.setattr(targets, "fetch_ngs_receiving", lambda ttl=0: [])
    monkeypatch.setattr(targets, "backfill_nfl", lambda conn, season: 0)
    monkeypatch.setattr(targets, "routes_for", lambda season: {})
    monkeypatch.setattr(targets, "charting_for", lambda season: {})
    monkeypatch.setattr(targets, "nfl_behind", lambda conn, season, today: False)
    # And the passing chart's (2026-10-13): the NGS passing file, last
    # season's throws once, and the FTN file its throws are joined to.
    from engine import passes
    monkeypatch.setattr(passes, "fetch_ngs_passing", lambda ttl=0: [])
    monkeypatch.setattr(passes, "backfill_nfl", lambda conn, season: 0)
    monkeypatch.setattr(passes, "charting_for", lambda season: {})
    monkeypatch.setattr(passes, "nfl_behind", lambda conn, season, today: False)
    # And the MLB hit tracker's and pitch chart's (2026-10-13): the night's
    # finals and the season backfill read statsapi play-by-play.
    from engine.mlb import charts as mlbcharts
    monkeypatch.setattr(mlbcharts, "ingest_range",
                        lambda conn, start, end, fetch=None: {"games": 0, "pas": 0, "pitches": 0, "failed": 0})
    monkeypatch.setattr(mlbcharts, "backfill",
                        lambda conn, season, through, budget=0, fetch=None: {"games": 0, "pas": 0, "pitches": 0,
                                                                             "failed": 0, "left": 0})
    # And the NBA shot chart's (2026-10-13): the last few days' finals and
    # the backfill read the league's play-by-play.
    from engine.nba import shots as nbashots
    monkeypatch.setattr(nbashots, "ingest_recent",
                        lambda conn, today, days=3, read=None: {"games": 0, "shots": 0, "failed": 0})
    monkeypatch.setattr(nbashots, "backfill",
                        lambda conn, today, budget=0, read=None: {"games": 0, "shots": 0, "failed": 0,
                                                                  "left": 0, "last_season": ""})
    # The charts' every-cycle catch-up (2026-10-13) starts a real child when
    # a chart table is empty; the suite's sandbox already keeps it from
    # starting one, and a direct run of this file must not either.
    monkeypatch.setattr(maintenance, "fill_charts_if_owed", lambda log=print, **kw: [])
    # The inventions' Thursday re-measure (2026-10-22), likewise: a test's
    # Thursday must never start the real measurements.
    monkeypatch.setattr(maintenance, "_run_inventions", lambda log: [])
    _no_children(monkeypatch)


#: The weekly children a chores or settle run in this file asked for
#: (`_no_children`); none of them is started.
SPAWNED: list = []


def _no_children(monkeypatch):
    """NO WEEKLY CHILD STARTS FROM THIS FILE (15 December 2026).

    A chores run here reached `_spawn_module` for real in a fresh checkout:
    the quarterbacks' re-read starts whenever data/cache/qb_lean.json is
    missing or of an older shape, and a direct run of this file has no suite
    sandbox, so the Lab (due whenever web/data/backtest.json is missing), the
    bug scan and the settle pass's board learning started too. The Lab
    replayed every sport into the checkout's backtest.json, and while it ran
    the chores held the deep refit behind it (`heavy_running`): the Wednesday
    refit test failed run beside other files in a fresh worktree and passed
    alone. Now each start is only noted (SPAWNED), and the pid files, the
    updater's notes and the jobs' outcomes are read and written in a folder
    of the test's own."""
    SPAWNED.clear()
    monkeypatch.setattr(maintenance, "_spawn_module",
                        lambda module, log, args=(): SPAWNED.append(module)
                        or [f"{module}: not started in a test"])
    child = Path(tempfile.mkdtemp(prefix="qb-maint-"))
    monkeypatch.setattr(maintenance, "_child_dir", lambda: child)


def _stub_chores(monkeypatch, calls):
    from engine import ingest, ledger, db

    def fake_ingest(conn, start, end, with_logs=True, progress=None):
        calls.append(("ingest", start, end))
        return {"games": 12, "player_logs": 300, "skipped": []}

    def fake_settle(conn, hist_conn, sport=None):
        calls.append(("settle",))
        return 2

    monkeypatch.setattr(ingest, "ingest_mlb_results", fake_ingest)
    monkeypatch.setattr(ledger, "settle_from_history", fake_settle)
    monkeypatch.setattr(ledger, "connect", lambda path=None: None)
    monkeypatch.setattr(db, "connect", lambda path=None: None)
    _no_feeds(monkeypatch)


def test_runs_once_per_day_and_catches_up(monkeypatch):
    calls, logs = [], []
    _stub_chores(monkeypatch, calls)
    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "m.json"
        today = dt.date(2026, 7, 25)

        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=state, today=today) is True
        # Fresh state: catches up a full week, through yesterday.
        assert calls[0] == ("ingest", "2026-07-18", "2026-07-24")
        assert ("settle",) in calls

        # Same day again: no-op.
        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=state, today=today) is False
        assert len([c for c in calls if c[0] == "ingest"]) == 1

        # Next day: runs again. With no database to consult (db.connect is
        # stubbed to None here) the start falls back to the full week —
        # idempotent, so re-covering costs nothing. The DB-derived resume
        # point has its own test below.
        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=state,
                                      today=today + dt.timedelta(days=1)) is True
        assert calls[-2] == ("ingest", "2026-07-19", "2026-07-25")


def test_catch_up_resumes_from_the_databases_own_last_final(monkeypatch):
    """THE EIGHT-DAY-GAP REGRESSION. Ethan's laptop was closed 8/11–8/18
    and the fixed one-week window dropped the first missing day, which
    ended in a hand-typed --from/--to backfill. The window is now derived
    from the DB's last stored final, so any gap heals itself — and a
    machine that was off for a season is capped, not ground to dust."""
    calls, logs = [], []
    from engine import db, ingest, ledger

    def fake_ingest(conn, start, end, with_logs=True, progress=None):
        calls.append(("ingest", start, end))
        return {"games": 3, "player_logs": 50, "skipped": []}

    with tempfile.TemporaryDirectory() as td:
        hconn = db.connect(Path(td) / "h.db")
        db.upsert_games(hconn, [{
            "sport": "mlb", "season": 2026, "period": "2026-07-16",
            "game_id": "BOS@NYY", "home": "NYY", "away": "BOS",
            "home_score": 5, "away_score": 2, "spread": 0.0, "total": None,
            "roof": "open", "surface": "grass", "temp": None, "wind": None,
            "extra": None,
        }])
        monkeypatch.setattr(ingest, "ingest_mlb_results", fake_ingest)
        monkeypatch.setattr(ledger, "settle_from_history",
                            lambda c, h, sport=None: 0)
        monkeypatch.setattr(ledger, "connect", lambda path=None: None)
        monkeypatch.setattr(db, "connect", lambda path=None: hconn)
        _no_feeds(monkeypatch)
        today = dt.date(2026, 7, 25)          # nine days past the last final
        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=Path(td) / "m.json",
                                      today=today) is True
    # 2026-07-16 itself is re-read (late games), then the gap through
    # yesterday — one day MORE than the old week window could reach.
    assert calls[0] == ("ingest", "2026-07-16", "2026-07-24")


def test_a_season_long_gap_is_capped_not_ground_through(monkeypatch):
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, period TEXT, "
                 "home_score INT)")
    conn.execute("INSERT INTO games VALUES ('mlb', '2026-04-01', 4)")
    yesterday = dt.date(2026, 7, 24)
    start = maintenance._catch_up_start(conn, "mlb", yesterday)
    assert (yesterday - start).days == maintenance.MAX_CATCH_UP_DAYS - 1
    # And a sport the DB has never seen falls back to the one-week floor.
    start = maintenance._catch_up_start(conn, "nba", yesterday)
    assert (yesterday - start).days == maintenance.CATCH_UP_DAYS - 1


def test_the_settle_clock_is_five_minutes(monkeypatch):
    """Ethan, 2026-08-18: "it should be automatic like every 5 mins scan
    if props have been won or lost". The pass is a throttled no-op when
    nothing recent is open, so the clock is the promise."""
    assert maintenance.SETTLE_EVERY_S == 300


def test_failed_ingest_retries_next_cycle(monkeypatch):
    calls, logs = [], []
    from engine import ingest, ledger, db

    def boom(conn, start, end, with_logs=True, progress=None):
        calls.append("boom")
        raise RuntimeError("feed down")

    monkeypatch.setattr(ingest, "ingest_mlb_results", boom)
    monkeypatch.setattr(ledger, "settle_from_history", lambda c, h, sport=None: 0)
    monkeypatch.setattr(ledger, "connect", lambda path=None: None)
    monkeypatch.setattr(db, "connect", lambda path=None: None)
    _no_feeds(monkeypatch)

    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "m.json"
        today = dt.date(2026, 7, 25)
        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=state, today=today) is True
        # The day was NOT marked done, so the next cycle tries again.
        assert maintenance.run_if_due(harvest=False, log=logs.append,
                                      state_path=state, today=today) is True
        assert calls == ["boom", "boom"]
        assert any("failed" in l for l in logs)



def test_weekly_backup_zips_and_prunes(monkeypatch):
    """Weekly backup: sqlite-safe copies, irreplaceable files included,
    old archives pruned, and a same-week rerun is a no-op."""
    import sqlite3
    import zipfile
    tmp = Path(tempfile.mkdtemp())
    (tmp / "data" / "cache").mkdir(parents=True)
    db = sqlite3.connect(str(tmp / "data" / "ledger.db"))
    db.execute("CREATE TABLE t (x)"); db.execute("INSERT INTO t VALUES (42)")
    db.commit(); db.close()
    # history.db is the nightly's since 2026-11-03 (BACKUP_FILES says why):
    # present on disk, and not in the weekly zip.
    sqlite3.connect(str(tmp / "data" / "history.db")).close()
    (tmp / "data" / "cache" / "line_history.jsonl").write_text('{"ts": 1}\n')

    backups = tmp / "data" / "backups"
    state: dict = {}
    logs: list = []
    today = dt.date(2026, 7, 26)
    maintenance._maybe_backup(state, today, logs.append, root=tmp,
                              backup_dir=backups)
    zips = list(backups.glob("backup_*.zip"))
    assert len(zips) == 1 and state["last_backup"] == "2026-07-26"
    names = zipfile.ZipFile(zips[0]).namelist()
    assert "data/ledger.db" in names
    assert "data/history.db" not in names, "the nightly copies history.db"
    assert "data/cache/line_history.jsonl" in names
    # The zipped DB is a valid sqlite copy, not a torn file.
    import io
    raw = zipfile.ZipFile(zips[0]).read("data/ledger.db")
    probe = tmp / "probe.db"; probe.write_bytes(raw)
    assert sqlite3.connect(str(probe)).execute("SELECT x FROM t").fetchone()[0] == 42

    # Three days later: still inside the week, nothing new.
    maintenance._maybe_backup(state, dt.date(2026, 7, 29), logs.append,
                              root=tmp, backup_dir=backups)
    assert len(list(backups.glob("backup_*.zip"))) == 1

    # Simulate months of weekly backups: only the newest 6 survive.
    for wk in range(8):
        state.pop("last_backup", None)
        maintenance._maybe_backup(state, dt.date(2026, 8, 1) + dt.timedelta(days=7 * wk),
                                  logs.append, root=tmp, backup_dir=backups)
    assert len(list(backups.glob("backup_*.zip"))) == maintenance.BACKUP_KEEP


def test_weekly_backup_covers_other_peoples_data(_mp=None):
    """accounts.db and the pre-account profiles are in the weekly zip.

    They were not, for the whole first day accounts existed: BACKUP_FILES
    was written before the file did, and nothing re-read it. Everything
    else on that list costs us a re-ingest if it burns. This one costs
    other people their accounts, their synced bet logs and the customer_id
    that says who is paying us — none of which we can reconstruct from any
    source we hold. It is the only entry on the list that is not ours.
    """
    import sqlite3
    import zipfile
    tmp = Path(tempfile.mkdtemp())
    (tmp / "data" / "profiles").mkdir(parents=True)
    acc = sqlite3.connect(str(tmp / "data" / "accounts.db"))
    acc.execute("CREATE TABLE users (id, email)")
    acc.execute("INSERT INTO users VALUES (1, 'ethan@example.com')")
    acc.commit(); acc.close()
    (tmp / "data" / "profiles" / "ethans-mac.json").write_text('{"mybets": []}')

    backups = tmp / "data" / "backups"
    maintenance._maybe_backup({}, dt.date(2026, 8, 15), lambda _m: None,
                              root=tmp, backup_dir=backups)
    names = zipfile.ZipFile(next(backups.glob("backup_*.zip"))).namelist()
    assert "data/accounts.db" in names
    assert "data/profiles/ethans-mac.json" in names

    # And it went through the sqlite backup API like the others, so a
    # backup taken mid-write is a readable database rather than a torn file.
    raw = zipfile.ZipFile(next(backups.glob("backup_*.zip"))).read("data/accounts.db")
    probe = tmp / "probe.db"; probe.write_bytes(raw)
    assert sqlite3.connect(str(probe)).execute(
        "SELECT email FROM users").fetchone()[0] == "ethan@example.com"


def test_weekly_backup_survives_a_missing_profiles_directory(_mp=None):
    """Nobody has synced a profile yet: glob a directory that isn't there."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "data").mkdir(parents=True)
    backups = tmp / "data" / "backups"
    maintenance._maybe_backup({}, dt.date(2026, 8, 15), lambda _m: None,
                              root=tmp, backup_dir=backups)
    assert len(list(backups.glob("backup_*.zip"))) == 1


def test_check_says_when_the_newest_backup_has_no_accounts(_mp=None):
    """--check reads the archive, not the list of files we meant to zip.

    The bug this guards was invisible from inside the code: BACKUP_FILES
    looked complete, the log said "3 file(s)", and the zip was missing the
    one that mattered. So the check opens the newest archive and looks.
    Four states, because a health check that only handles the happy path
    is the kind that goes quiet exactly when it is needed.
    """
    import io
    import contextlib
    import sqlite3
    import zipfile
    import launch
    tmp = Path(tempfile.mkdtemp())
    (tmp / "data" / "backups").mkdir(parents=True)

    def run(backups):
        buf = io.StringIO()
        was, launch.ROOT = launch.ROOT, tmp
        try:
            with contextlib.redirect_stdout(buf):
                launch._check_backup_covers_accounts(backups, "OK", "WARN")
        finally:
            launch.ROOT = was
        return buf.getvalue()

    # No accounts database at all: silent. Nobody has signed up, there is
    # nothing to lose, and a warning here would be noise on every run.
    old = tmp / "data" / "backups" / "backup_2026-08-01.zip"
    with zipfile.ZipFile(old, "w") as z:
        z.writestr("data/ledger.db", b"x")
    assert run([old]) == ""

    c = sqlite3.connect(str(tmp / "data" / "accounts.db"))
    c.execute("CREATE TABLE users (id, email)")
    c.execute("INSERT INTO users VALUES (1, 'a@b.c')")
    c.commit(); c.close()

    # Accounts, but the newest archive predates the fix — the state every
    # existing install was in the moment accounts shipped.
    out = run([old])
    assert "WARN" in out and "1 account(s)" in out and "backup_2026-08-01" in out

    # Accounts and no archive at all.
    assert "WARN" in run([])

    new = tmp / "data" / "backups" / "backup_2026-08-15.zip"
    with zipfile.ZipFile(new, "w") as z:
        z.writestr("data/accounts.db", b"x")
    assert "OK" in run([old, new])

    # A truncated or half-written zip reports itself rather than throwing
    # and taking the rest of --check down with it.
    junk = tmp / "data" / "backups" / "backup_2026-08-16.zip"
    junk.write_bytes(b"not a zip")
    assert "WARN" in run([junk])


# --- Intraday auto-settle ---------------------------------------------------
def _ledger_with(open_days, settled=3):
    """An in-memory journal holding one open pick per given slate date."""
    from engine import ledger
    conn = ledger.connect(":memory:")
    for d in open_days:
        conn.execute(
            "INSERT INTO bets (sport, date, player, market, status, category) "
            "VALUES ('mlb', ?, ?, 'total_bases', 'open', 'main')", (d, "P" + d))
    conn.commit()
    return conn


def _stub_settle(monkeypatch, calls, lconn, settled=3):
    from engine import ingest, ledger, db
    # Board learning starts on the settle pass's own clock (`_no_children`).
    _no_children(monkeypatch)
    monkeypatch.setattr(ledger, "connect", lambda path=None: lconn)
    monkeypatch.setattr(db, "connect", lambda path=None: None)

    def fake_ingest(conn, start, end, with_logs=True, progress=None):
        calls.append(("ingest", start, end))
        return {"games": 4, "player_logs": 90, "skipped": []}

    def fake_settle(conn, hist_conn, sport=None):
        calls.append(("settle",))
        return settled

    monkeypatch.setattr(ingest, "ingest_mlb_results", fake_ingest)
    monkeypatch.setattr(ledger, "settle_from_history", fake_settle)
    monkeypatch.setattr(ledger, "export_json", lambda c, p: calls.append(("export",)))


def test_autosettle_grades_tonights_open_picks(monkeypatch):
    """The whole point: a pick placed today gets graded today, without
    anyone running --settle."""
    calls, logs = [], []
    today = dt.date(2026, 7, 27)
    lconn = _ledger_with([today.isoformat()])
    _stub_settle(monkeypatch, calls, lconn)
    with tempfile.TemporaryDirectory() as td:
        n = maintenance.settle_open(log=logs.append, state_path=Path(td) / "m.json",
                                    today=today, now=1000.0)
    assert n == 3
    # It ingests TODAY, which the daily chores never do.
    assert ("ingest", "2026-07-27", "2026-07-27") in calls
    assert ("settle",) in calls and ("export",) in calls


def test_autosettle_throttles_between_passes(monkeypatch):
    calls, logs = [], []
    today = dt.date(2026, 7, 27)
    lconn = _ledger_with([today.isoformat()])
    _stub_settle(monkeypatch, calls, lconn)
    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "m.json"
        maintenance.settle_open(log=logs.append, state_path=state,
                                today=today, now=1000.0)
        before = len(calls)
        # A minute later — inside the window, so nothing happens.
        assert maintenance.settle_open(log=logs.append, state_path=state,
                                       today=today, now=1060.0) == 0
        assert len(calls) == before
        # Past the window, it runs again.
        maintenance.settle_open(log=logs.append, state_path=state, today=today,
                                now=1000.0 + maintenance.SETTLE_EVERY_S + 1)
        assert len(calls) > before


def test_autosettle_startup_ignores_the_throttle(monkeypatch):
    """Launching the site is an explicit 'catch me up'."""
    calls, logs = [], []
    today = dt.date(2026, 7, 27)
    lconn = _ledger_with([today.isoformat()])
    _stub_settle(monkeypatch, calls, lconn)
    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "m.json"
        maintenance.settle_open(log=logs.append, state_path=state,
                                today=today, now=1000.0)
        before = len(calls)
        maintenance.settle_open(log=logs.append, state_path=state, today=today,
                                now=1001.0, force=True)
        assert len(calls) > before


def test_autosettle_does_nothing_when_nothing_is_open(monkeypatch):
    calls, logs = [], []
    today = dt.date(2026, 7, 27)
    _stub_settle(monkeypatch, calls, _ledger_with([]))
    with tempfile.TemporaryDirectory() as td:
        assert maintenance.settle_open(log=logs.append,
                                       state_path=Path(td) / "m.json",
                                       today=today, now=1000.0) == 0
    assert not [c for c in calls if c[0] == "ingest"]


def test_autosettle_ignores_picks_older_than_the_lookback(monkeypatch):
    """Stale open picks are the daily job's problem — an intraday pass must
    not quietly re-ingest a month of history on every cycle."""
    calls, logs = [], []
    today = dt.date(2026, 7, 27)
    lconn = _ledger_with(["2026-06-01", today.isoformat()])
    _stub_settle(monkeypatch, calls, lconn)
    with tempfile.TemporaryDirectory() as td:
        maintenance.settle_open(log=logs.append, state_path=Path(td) / "m.json",
                                today=today, now=1000.0)
    start, end = [c for c in calls if c[0] == "ingest"][0][1:]
    floor = (today - dt.timedelta(days=maintenance.SETTLE_LOOKBACK_DAYS - 1)).isoformat()
    assert start >= floor, f"reached back to {start}, past the {floor} floor"
    assert end == today.isoformat()
    # And it spans only days that actually hold open picks — the June entry
    # is excluded outright rather than dragging the range back with it.
    assert start == today.isoformat()


def test_autosettle_never_raises(monkeypatch):
    """A chore that can crash the launcher is worse than one that skips."""
    calls, logs = [], []
    from engine import ledger

    def boom(path=None):
        raise RuntimeError("journal is locked")

    monkeypatch.setattr(ledger, "connect", boom)
    with tempfile.TemporaryDirectory() as td:
        assert maintenance.settle_open(log=logs.append,
                                       state_path=Path(td) / "m.json",
                                       today=dt.date(2026, 7, 27), now=1.0) == 0
    assert any("auto-settle failed" in m for m in logs)



def test_prune_cache_never_touches_irreplaceable_state(_mp=None):
    """The cache directory holds BOTH refetchable per-game files and state
    that cannot be recovered: line_history.jsonl (CLV's line-movement
    record), depth_snapshots.json (camp watch's daily depth charts),
    odds_budget.json (credit accounting), and pbp_*.csv (~100MB). The
    pruner works from an allowlist, so age alone can never delete them."""
    import os, tempfile, time
    from pathlib import Path
    from engine.maintenance import prune_cache

    root = Path(tempfile.mkdtemp())
    old = time.time() - 90 * 86400
    everything = [
        # prunable, old -> should go
        "mlb_box_777.json", "mlb_line_777.json", "mlb_schedule_2026-01-02.json",
        "mlb_log_hitting_1_2026.json", "nba_box_x.json", "espn_mma_ath_9.json",
        "meteo_coors.json", "mlb_results_2026-01-01_2026-01-07.json",
        # prunable but RECENT -> must stay
        "mlb_box_recent.json",
        # never prunable at any age -> must stay
        "line_history.jsonl", "depth_snapshots.json", "odds_budget.json",
        "pbp_2025.csv", "games.csv", "sleeper_players_nfl.json",
        "calibration.json",
    ]
    for name in everything:
        p = root / name
        p.write_text("{}")
        if name != "mlb_box_recent.json":
            os.utime(p, (old, old))          # age everything but the recent one

    n, freed = prune_cache(max_age_days=30, cache_dir=root)
    left = {f.name for f in root.iterdir()}
    assert n == 8, f"pruned {n}, expected 8"
    # Irreplaceable state and expensive downloads survive despite being old.
    for keep in ("line_history.jsonl", "depth_snapshots.json",
                 "odds_budget.json", "pbp_2025.csv", "games.csv",
                 "sleeper_players_nfl.json", "calibration.json"):
        assert keep in left, f"pruner destroyed {keep}"
    # A recent per-game file is kept too.
    assert "mlb_box_recent.json" in left
    assert "mlb_box_777.json" not in left
    # Missing directory is a no-op, not a crash.
    assert prune_cache(cache_dir=root / "nope") == (0, 0)



def test_prune_can_never_reach_stats_journal_or_models(_mp=None):
    """The structural guarantee behind "we never delete stats": every
    permanent store lives OUTSIDE the cache directory, so the pruner —
    which only iterates that one directory — cannot see them at any age.
    A refactor that moved a DB under data/cache/ would fail here."""
    from pathlib import Path
    from engine import db, ledger, calibrate
    from engine.sources.fetch import CACHE_DIR
    from engine import maintenance

    cache = Path(CACHE_DIR).resolve()
    for label, p in (("history DB", db.DEFAULT_DB),
                     ("ledger DB", ledger.DEFAULT_DB),
                     ("calibration", calibrate.DEFAULT_PATH)):
        assert cache not in Path(p).resolve().parents, \
            f"{label} sits inside the prunable cache directory"

    # And even if a stats-shaped file WERE dropped in the cache, no
    # prunable prefix matches a database or model file.
    for name in ("history.db", "ledger.db", "calibration.json",
                 "line_history.jsonl", "depth_snapshots.json",
                 "odds_budget.json", "pbp_2025.csv"):
        assert not name.startswith(maintenance.PRUNABLE_CACHE_PREFIXES), \
            f"{name} would be deleted by the pruner"


def test_the_season_boundary_backfill_is_guarded_and_september_only(_mp=None):
    """Ethan circled the card's confession (2026-08-26): "Red-zone usage
    inferred … play-by-play not ingested". The chores now backfill the
    PRIOR season once per box in Aug-Sep — weekly stats, usage, TD rows,
    snaps and pbp in one guarded pull — so measured red-zone roles and
    carried TD histories exist on a droplet nobody ever SSH'd into to
    run the ingest by hand. Pinned structurally: the guard queries for
    existing rz rows (run once, not nightly), the month gate exists, and
    a failure logs a warning instead of taking the chores down."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "engine", "maintenance.py"),
              encoding="utf-8") as fh:
        src = fh.read()
    i = src.index("The season-boundary backfill")
    block = src[i:i + 2400]
    assert "today.month in (8, 9)" in block
    assert "market='rz_tgt'" in block, "the run-once guard left"
    assert "ingest_nfl(_bconn, [prior])" in block
    assert "backfill failed" in block, "a failed backfill would crash the chores"
    assert "prior = today.year - 1" in block


def test_the_closes_harvest_follows_the_journal_not_a_hardcode(monkeypatch):
    """The season-readiness audit's finding (2026-08-25): the nightly
    harvest ran `harvest_odds.py mlb --markets total_bases,h2h` whatever
    had been bet, so every NFL bet of the coming season would have
    settled with no closing line — no CLV, no process grade, none of the
    learning the ladder feeds on. Targets now come from the journal:
    each sport that bet that day, exactly the markets it bet, with the
    game-bet vocabulary translated to the API's."""
    import engine.ledger as ledger
    d = tempfile.mkdtemp()
    path = os.path.join(d, "l.db")
    conn = ledger.connect(path)
    day = dt.date(2026, 9, 13)
    rows = [("nfl", "rec_yds"), ("nfl", "moneyline"), ("nfl", "spread"),
            ("mlb", "total_bases"),
            ("cfb", "moneyline"),          # harvests once the map exists
            ("nfl", "rush_yds")]
    for sport, market in rows:
        conn.execute(
            "INSERT INTO bets (ts, sport, date, player, market, side, line,"
            " book, odds, stake_units, stake_dollars, status, category)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-09-13T09:00:00", sport, day.isoformat(), "X", market,
             "OVER", 1.5, "DK", -110, 1.0, 0.0, "open", "props"))
    conn.commit(); conn.close()
    monkeypatch.setattr(ledger, "DEFAULT_DB", path)
    got = dict(maintenance._harvest_targets(day))
    assert got["mlb"] == "total_bases"
    assert got["nfl"] == "h2h,rec_yds,rush_yds,spreads", got["nfl"]
    # CFB JOINED 2026-08-26, behind a gate rather than a hardcode: its
    # team map is learned from our own builds (engine/cfbteams), and an
    # EMPTY map means harvested rows would not join to bets — which is
    # the same waste the old "cfb is absent" rule prevented. No map, no
    # spend; a map, and the day's CFB markets are harvested like any
    # other sport's. Both halves pinned here, since a gate that is never
    # asked is the way this reverts silently.
    assert "cfb" in maintenance._HARVEST_SPORTS
    from engine import cfbteams as _ct
    _saved = _ct.STATE_PATH
    try:
        _ct.STATE_PATH = os.path.join(tempfile.mkdtemp(), "cfb_teams.json")
        assert not maintenance._cfb_map_ready()
        assert "cfb" not in dict(maintenance._harvest_targets(day)), \
            "an empty team map still spent credits"
        _ct.remember({"Ohio State Buckeyes": "OSU"})
        assert dict(maintenance._harvest_targets(day)).get("cfb") == "h2h", \
            "with a map, CFB must harvest the markets it actually bet"
    finally:
        _ct.STATE_PATH = _saved
    # A day nobody bet owes no credits.
    assert maintenance._harvest_targets(dt.date(2026, 9, 14)) == []


def test_the_wednesday_deep_refit_reads_the_today_it_was_given(monkeypatch):
    """The deep refit gate read the WALL CLOCK while every other weekday
    gate in run_if_due read the `today` parameter. On a real Wednesday
    (2026-09-02) the suite's fake July Saturdays therefore spawned the
    real fitters against data/history.db and hung for 15 minutes — a
    test reading the box it runs on, which test_preservation forbids."""
    from engine import db, ingest, ledger
    ran = []
    # The refit runs OUT OF PROCESS now (2026-09-02); the runner is the
    # seam, and stubbing it is what keeps this test off the box.
    monkeypatch.setattr(maintenance, "_run_deep_refit",
                        lambda log: ran.append("data/history.db") or [])
    monkeypatch.setattr(ingest, "ingest_mlb_results",
                        lambda conn, start, end, with_logs=True, progress=None:
                        {"games": 0, "player_logs": 0, "skipped": []})
    monkeypatch.setattr(ledger, "settle_from_history", lambda c, h, sport=None: 0)
    monkeypatch.setattr(ledger, "connect", lambda path=None: None)
    monkeypatch.setattr(db, "connect", lambda path=None: None)
    _no_feeds(monkeypatch)
    with tempfile.TemporaryDirectory() as td:
        # Thursday 2026-07-23: no refit, whatever day it really is.
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=Path(td) / "a.json",
                               today=dt.date(2026, 7, 23))
        assert ran == []
        # Wednesday 2026-07-22: the refit runs, whatever day it really is.
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=Path(td) / "b.json",
                               today=dt.date(2026, 7, 22))
        assert ran == ["data/history.db"]


def _quiet(monkeypatch):
    from engine import db, ingest, ledger
    monkeypatch.setattr(ingest, "ingest_mlb_results",
                        lambda conn, start, end, with_logs=True, progress=None:
                        {"games": 0, "player_logs": 0, "skipped": []})
    monkeypatch.setattr(ledger, "settle_from_history", lambda c, h, sport=None: 0)
    monkeypatch.setattr(ledger, "connect", lambda path=None: None)
    monkeypatch.setattr(db, "connect", lambda path=None: None)
    _no_feeds(monkeypatch)


def test_the_deep_refit_is_attempted_once_a_day_even_if_it_dies(monkeypatch):
    """2026-09-02, a Wednesday. The refit ran in the server process, the
    OOM killer took it, `last_done` had not been written, and every
    restart ran it again: 223 kills. The attempt is recorded BEFORE the
    work now, so a job that dies takes one day off, not every cycle."""
    _quiet(monkeypatch)
    # The refit is held while the Lab runs or the box's updater waits
    # (`heavy_running`, `updater_waiting`). This test is about the day's one
    # attempt, so neither may hold it, whatever else is running beside it.
    monkeypatch.setattr(maintenance, "heavy_running", lambda but="": "")
    monkeypatch.setattr(maintenance, "updater_waiting", lambda now=None: "")
    calls = []

    def dies(log):
        calls.append("run")
        raise MemoryError("the kernel took the child")

    monkeypatch.setattr(maintenance, "_run_deep_refit", dies)
    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "m.json"
        wed = dt.date(2026, 9, 2)
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=state, today=wed)
        assert calls == ["run"]
        assert json.loads(state.read_text())["deep_attempted"] == "2026-09-02"
        # The same day again, with the day NOT marked done (force the
        # chores to re-run the way a restart does): no second attempt.
        maintenance.run_if_due(force=True, harvest=False, log=lambda *_: None,
                               state_path=state, today=wed)
        assert calls == ["run"]
        # Next Wednesday it is due again.
        maintenance.run_if_due(force=True, harvest=False, log=lambda *_: None,
                               state_path=state, today=wed + dt.timedelta(days=7))
        assert calls == ["run", "run"]


def test_the_marker_is_written_before_the_refit_starts(monkeypatch):
    _quiet(monkeypatch)
    seen = []
    holder = {}

    def peek(log):
        seen.append(json.loads(holder["state"].read_text()).get("deep_attempted"))
        return []

    monkeypatch.setattr(maintenance, "_run_deep_refit", peek)
    with tempfile.TemporaryDirectory() as td:
        holder["state"] = Path(td) / "m.json"
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=holder["state"], today=dt.date(2026, 9, 2))
    assert seen == ["2026-09-02"]


def test_the_inventions_are_remeasured_on_thursdays_once(monkeypatch):
    """Ethan, 2026-10-22: "Are all of our new data and changes being pushed
    to the most likely bets too ... And the edge bets." The inventions join
    them when a saved verdict holds (engine/ideagate); the verdicts were
    saved by hand once. Thursdays they are measured again, out of process,
    the attempt marked before the work."""
    _quiet(monkeypatch)
    monkeypatch.setattr(maintenance, "_run_deep_refit", lambda log: [])
    calls, seen = [], []
    holder = {}

    def runs(log):
        calls.append("run")
        seen.append(json.loads(holder["state"].read_text()).get("inventions_attempted"))
        return ["engine.inventionfit: started in the background"]

    monkeypatch.setattr(maintenance, "_run_inventions", runs)
    with tempfile.TemporaryDirectory() as td:
        holder["state"] = Path(td) / "m.json"
        thu = dt.date(2026, 10, 22)
        maintenance.run_if_due(harvest=False, log=lambda *_: None, state_path=holder["state"],
                               today=thu - dt.timedelta(days=1))
        assert calls == [], "Wednesday is the deep refit's"
        maintenance.run_if_due(harvest=False, log=lambda *_: None, state_path=holder["state"], today=thu)
        assert calls == ["run"] and seen == ["2026-10-22"], "marked before it starts"
        maintenance.run_if_due(force=True, harvest=False, log=lambda *_: None,
                               state_path=holder["state"], today=thu)
        assert calls == ["run"], "once a Thursday, even when the chores run again"
        maintenance.run_if_due(force=True, harvest=False, log=lambda *_: None,
                               state_path=holder["state"], today=thu + dt.timedelta(days=7))
        assert calls == ["run", "run"]
    src = open(maintenance.__file__, encoding="utf-8").read()
    body = src[src.index("def _run_inventions("):src.index("\n\n\n", src.index("def _run_inventions("))]
    assert '_spawn_module("engine.inventionfit", log)' in body and "modelstate.ENV_VAR" in body


def test_the_weekly_fitters_run_out_of_process_and_detached(monkeypatch):
    """Everything a fitter loads is freed when the child exits, and if the
    box cannot afford it the child is what the kernel takes. DETACHED,
    because the refresh loop runs the chores before any board: a child
    the loop waited on froze every board for the length of the fit."""
    import inspect
    import re
    # The code, not the docstring that explains why the old way was wrong.
    src = re.sub(r'""".*?"""', "", inspect.getsource(maintenance._spawn_module),
                 flags=re.S)
    assert "subprocess.Popen" in src and '"-m", module' in src
    assert "subprocess.run" not in src and ".wait(" not in src
    assert "engine.deepfit" in inspect.getsource(maintenance._run_deep_refit)
    assert "engine.lab" in inspect.getsource(maintenance._run_lab)
    body = inspect.getsource(maintenance.run_if_due)
    assert "refit_all()" not in body and "lab.run_if_due(" not in body
    # reaped every cycle, ahead of the once-a-day gate
    assert body.index("reap_children(log)") < body.index('state.get("last_done")')


class _FakeProc:
    def __init__(self, code=None):
        self.code, self.pid, self.killed = code, 4242, False

    def poll(self):
        return self.code

    def kill(self):
        self.killed = True
        self.code = -9

    def wait(self):
        return self.code


def test_a_finished_child_is_logged_once_with_its_tail(monkeypatch):
    import io
    with tempfile.TemporaryDirectory() as td:
        # The outcome record (weekly_jobs.json) goes beside the pid files;
        # never into this checkout's data/cache.
        monkeypatch.setattr(maintenance, "_child_dir", lambda: Path(td))
        logp = Path(td) / "weekly_x.log"
        logp.write_text("line one\nline two\n")
        maintenance._CHILDREN.clear()
        maintenance._CHILDREN["engine.x"] = {"proc": _FakeProc(0), "started": 0.0,
                                             "log": logp, "fh": io.StringIO()}
        got = maintenance.reap_children(lambda *_: None, now=600.0)
        assert got[0].startswith("engine.x: finished in 10 min with exit 0")
        assert "  line two" in got
        assert "engine.x" not in maintenance._CHILDREN
        assert maintenance.reap_children(lambda *_: None, now=601.0) == []


def test_a_child_past_its_ceiling_is_cut_off(monkeypatch):
    import io
    with tempfile.TemporaryDirectory() as td:
        monkeypatch.setattr(maintenance, "_child_dir", lambda: Path(td))
        logp = Path(td) / "weekly_y.log"
        logp.write_text("")
        maintenance._CHILDREN.clear()
        proc = _FakeProc(None)
        maintenance._CHILDREN["engine.y"] = {"proc": proc, "started": 0.0,
                                             "log": logp, "fh": io.StringIO()}
        got = maintenance.reap_children(lambda *_: None,
                                        now=maintenance.WEEKLY_JOB_TIMEOUT_S + 1)
        assert proc.killed and any("cut off" in g for g in got)
        assert "engine.y" not in maintenance._CHILDREN


def test_a_child_still_running_is_left_alone_and_not_started_twice(monkeypatch):
    import io
    monkeypatch.setattr(maintenance, "_child_dir", lambda: Path(tempfile.mkdtemp()))
    maintenance._CHILDREN.clear()
    maintenance._CHILDREN["engine.deepfit"] = {"proc": _FakeProc(None), "started": 0.0,
                                               "log": Path("/nonexistent"), "fh": io.StringIO()}
    assert maintenance.reap_children(lambda *_: None, now=5.0) == []
    got = maintenance._spawn_module("engine.deepfit", lambda *_: None)
    assert "not started again" in got[0]
    maintenance._CHILDREN.clear()


def test_the_unit_lets_the_server_outlive_a_killed_child(monkeypatch):
    unit = (Path(__file__).resolve().parent.parent / "deploy" / "qellys.service").read_text()
    assert "\nOOMPolicy=continue" in unit
    assert "\nMemoryMax=1600M" in unit


def test_the_chores_in_this_file_reach_no_feed(monkeypatch):
    """The fourth recurrence, pinned.

    Three times a test in this repo has had a verdict that depended on the
    machine under it — test_prose.py fell through to a paid API call,
    test_doctor_learning.py read the live learning stores, and the chores
    here made 139 requests to api-web.nhle.com and statsapi.mlb.com that
    only this box's missing egress turned into no-ops. Each time the fix
    was a stub, and each time the next chore to land went unstubbed,
    because nothing was watching the property itself.

    So watch the property. `_no_feeds` is only as complete as the chore
    list in `_run_chores`, and a new chore that reaches a feed fails here
    rather than quietly costing the laptop a round trip per run. January
    is deliberate: it is inside both NHL windows and a Wednesday, so the
    deep-refit gate opens too — the widest set of chores one call can
    reach."""
    import http.client

    reached = []
    monkeypatch.setattr(
        http.client.HTTPConnection, "connect",
        lambda self: reached.append(getattr(self, "_tunnel_host", None)
                                    or self.host))
    _quiet(monkeypatch)
    monkeypatch.setattr(maintenance, "_run_deep_refit", lambda log: [])
    with tempfile.TemporaryDirectory() as td:
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=Path(td) / "m.json",
                               today=dt.date(2026, 1, 14))
    assert reached == [], \
        f"a chore reached {sorted(set(reached))} — stub it in _no_feeds"


def test_the_chores_in_this_file_start_no_process(monkeypatch):
    """The fifth recurrence, pinned like the fourth (15 December 2026).

    A chores run here started the real weekly children in a fresh checkout
    (the quarterbacks' re-read in any run, the Lab and the bug scan in a
    direct run of this file), and the Lab's pid file then held the deep
    refit in the next test. `_no_feeds` now notes each start and makes none;
    a chore that reaches `subprocess.Popen` for an engine module any other
    way fails here. The quarterbacks' doc reads as an older shape, as in any
    fresh checkout, so its re-read is asked for whatever this checkout
    holds, and the date is the one above: a Wednesday, the refit's fitters
    asked for too."""
    from engine import qblean

    started = _watch_popen(monkeypatch)
    _quiet(monkeypatch)
    monkeypatch.setattr(qblean, "on", lambda: True)
    monkeypatch.setattr(qblean, "load", lambda path=None: {})
    maintenance._CHILDREN.clear()
    with tempfile.TemporaryDirectory() as td:
        maintenance.run_if_due(harvest=False, log=lambda *_: None,
                               state_path=Path(td) / "m.json",
                               today=dt.date(2026, 1, 14))
    assert started == [], f"a chore started {started} — stub it in _no_feeds"
    assert "engine.qblean" in SPAWNED and "engine.deepfit" in SPAWNED, SPAWNED
    assert not maintenance._CHILDREN
    # …and the running jobs' pid files and the updater's notes are this test's own, never the checkout's.
    assert maintenance._child_dir() != maintenance.ROOT / "data" / "cache"


def test_the_settle_pass_in_this_file_starts_no_process(monkeypatch):
    """The settle pass's board learning (`_run_board_learning`, at most every
    BOARDLEARN_EVERY_S) starts a child as well outside the suite's sandbox,
    and the settle tests set up apart from the chores': `_stub_settle` keeps
    it from starting one too."""
    started = _watch_popen(monkeypatch)
    today = dt.date(2026, 7, 27)
    _stub_settle(monkeypatch, [], _ledger_with([today.isoformat()]))
    with tempfile.TemporaryDirectory() as td:
        maintenance.settle_open(log=lambda *_: None, state_path=Path(td) / "m.json",
                                today=today, now=1000.0)
    assert started == [], f"the settle pass started {started} — stub it in _stub_settle"
    assert maintenance._child_dir() != maintenance.ROOT / "data" / "cache"


def _watch_popen(monkeypatch) -> list:
    """`subprocess.Popen`, watched: an engine module started as a process is
    noted in the list returned and refused; anything else starts as before."""
    import subprocess
    started = []
    real = subprocess.Popen

    def popen(args, *a, **kw):
        argv = [str(x) for x in (args if isinstance(args, (list, tuple)) else [args])]
        if "-m" in argv and any(x.startswith("engine.") for x in argv):
            started.append(argv[argv.index("-m") + 1])
            raise OSError("no weekly child may start in a test")
        return real(args, *a, **kw)

    monkeypatch.setattr(subprocess, "Popen", popen)
    return started


if __name__ == "__main__":
    class MP:
        def __init__(self): self._undo = []
        def setattr(self, obj, name, val):
            self._undo.append((obj, name, getattr(obj, name))); setattr(obj, name, val)
        def undo(self):
            for obj, name, val in reversed(self._undo): setattr(obj, name, val)

    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    for name, fn in fns:
        mp = MP()
        try:
            fn(mp); print(f"  ok  {name}")
        finally:
            mp.undo()
    print(f"\n{len(fns)} tests passed.")
