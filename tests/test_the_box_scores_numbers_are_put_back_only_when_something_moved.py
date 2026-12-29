"""College's kept box-score numbers are put back when something they are made from moved, never on an idle pass.

29 December 2026. College grades on ESPN's box score, so its numbers are kept and put onto the play file's rows again
in case one was lost (engine/boxsettle.apply_box_values). That was meant for once a day. The day it was last done was
kept in the module's memory, and every settle pass is a process of its own, so it ran on every pass, every five
minutes: 43.8 of the college pull's 48.4 seconds in the heartbeat of 28 December, with the history file's one write
lock held all that time, and nothing to put back. The note now lives in the history file (REAPPLY_KIND). What these hold:

  * a second pass with nothing moved puts nothing back, lists no provisional game and takes no write lock;
  * each thing the work is made from wakes it: a play-file row, a kept number, the code; and a history file whose
    changes cannot be counted is worked on every pass, as before;
  * the box scores a pass files itself do not wake the next one, and a copy whose official rows land still goes, a
    school the two files spell two ways included;
  * and pass by pass, over random weeks, the files are the ones a pass that does all of it every time leaves.

Run directly: `python3 tests/test_the_box_scores_numbers_are_put_back_only_when_something_moved.py`
"""
import datetime as dt
import importlib
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, ledger, logcache                              # noqa: E402

TODAY = dt.date(2026, 11, 22)
NOTE = "box_reapply"
#: Four games by ESPN's number: home, away.
GAMES = {"401858249": ("MIA", "CLEM"), "401858300": ("UGA", "TEX"), "401858301": ("OSU", "MICH"),
         "401858302": ("LSU", "PSU")}


def _module():
    """engine.boxsettle as a new settle pass has it: nothing it kept in memory from the last one."""
    import engine
    sys.modules.pop("engine.boxsettle", None)
    if hasattr(engine, "boxsettle"):
        delattr(engine, "boxsettle")
    return importlib.import_module("engine.boxsettle")


def _world():
    t = Path(tempfile.mkdtemp())
    return ledger.connect(t / "l.db"), db.connect(t / "h.db"), t / "h.db"


def _day(back):
    return (TODAY - dt.timedelta(days=back)).isoformat()


def _final(L, H, gid, back=1):
    """A game over, and a prop on it still open."""
    home, away = GAMES[gid]
    L.execute("INSERT OR IGNORE INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, "
              "stake_dollars, status, category) VALUES (?, 'cfb', ?, ?, ?, 'carries', 'OVER', 3.5, -110, 1, 10, 'open', "
              "'main')", (f"{_day(back)}T12:00:00", _day(back), _day(back), f"{home} Back"))
    H.execute("INSERT OR REPLACE INTO games (sport, season, period, game_id, date, home, away, home_score, away_score) "
              "VALUES ('cfb', 2026, ?, ?, ?, ?, ?, 24, 20)", (_day(back), gid, _day(back), home, away))
    L.commit()
    H.commit()


def _summary(gid, carries):
    home, away = GAMES[gid]
    side = lambda t: {"abbreviation": t, "id": "1", "displayName": t}      # noqa: E731
    return {"header": {"competitions": [{"status": {"type": {"state": "post", "completed": True}}}]},
            "boxscore": {"players": [
                {"team": side(home), "statistics": [
                    {"name": "rushing", "labels": ["CAR", "YDS", "AVG", "TD", "LONG"],
                     "athletes": [{"athlete": {"displayName": f"{home} Back", "position": {"abbreviation": "RB"}},
                                   "stats": [str(carries), "51", "6.2", "0", "41"]}]}]},
                {"team": side(away), "statistics": [
                    {"name": "passing", "labels": ["C/ATT", "YDS", "AVG", "TD", "INT"],
                     "athletes": [{"athlete": {"displayName": f"{away} Thrower", "position": {"abbreviation": "QB"}},
                                   "stats": ["18/30", "190", "6.3", "1", "0"]}]}]}]}}


def _play_file(H, gid, carries=4, back=1):
    """The play file's rows for a game, days later, with its own count of the carries."""
    home, away = GAMES[gid]
    row = lambda p, t, o, h, m, v: {"sport": "cfb", "season": 2026, "period": _day(back), "game_id": gid,   # noqa: E731
                                    "player": p, "team": t, "opponent": o, "position": "RB", "home": h, "market": m,
                                    "value": float(v)}
    db.upsert_player_logs(H, [row(f"{home} Back", home, away, 1, "carries", carries),
                              row(f"{home} Back", home, away, 1, "rush_yds", 43),
                              row(f"{away} Thrower", away, home, 0, "pass_yds", 198)])


def _pass(L, H, today=TODAY, box=None):
    """One settle pass's college pull in a process of its own: (what it said, the statements it ran). ``box``: the
    carries each game's summary says, by its number."""
    B = _module()
    seen = []

    def summary(_league, eid):
        if eid not in (box or {}):
            raise RuntimeError("no summary")
        return _summary(eid, box[eid])
    H.set_trace_callback(seen.append)
    try:
        res = B.ingest_for_open(L, H, "cfb", log=lambda *a: None, fetch_rows=lambda lg: [], fetch_summary=summary,
                                today=today)
    finally:
        H.set_trace_callback(None)
    return res, seen


def _full(seen):
    """How many times every kept number was gone through."""
    return sum(1 for s in seen if s.lstrip().startswith("SELECT season, period, home, away, player, team, market, value "
                                                       "FROM box_values WHERE sport=") and " AND home=" not in s)


def _listed(seen):
    return sum(1 for s in seen if s.lstrip().startswith("SELECT DISTINCT season, period, team, opponent, home, game_id"))


def _files(H):
    return (sorted(tuple(r) for r in H.execute("SELECT * FROM player_game_logs")),
            sorted(tuple(r) for r in H.execute("SELECT * FROM box_values")))


def _carries(H, who="MIA Back"):
    return [tuple(r) for r in H.execute("SELECT game_id, value FROM player_game_logs WHERE player=? AND market='carries' "
                                        "ORDER BY game_id", (who,))]


def _settled():
    """One game whose box copy was filed on its night and whose play-file rows have landed, one pass on."""
    L, H, path = _world()
    _final(L, H, "401858249")
    res, _ = _pass(L, H, box={"401858249": 5})
    assert res["games"] == 1 and _carries(H) == [("401858249-box", 5.0)], res
    L.execute("UPDATE bets SET status='won'")
    L.commit()
    _play_file(H, "401858249")
    res, seen = _pass(L, H)
    assert res["purged"] == 9 and res["box_values"]["applied"] == 3 and _full(seen) == 1, (res, seen)
    assert _carries(H) == [("401858249", 5.0)], "the box score's number stands on the play file's row"
    return L, H, path


def test_a_second_pass_with_nothing_moved_does_none_of_it():
    L, H, path = _settled()
    was = _files(H)
    # Another process is in the middle of a long write to the history file while the next pass runs.
    other = sqlite3.connect(path, timeout=0)
    H.execute("PRAGMA busy_timeout=0")
    other.execute("BEGIN IMMEDIATE")
    res, seen = _pass(L, H)
    other.rollback()
    assert _full(seen) == 0 and _listed(seen) == 0, [s[:120] for s in seen]
    assert not [s for s in seen if s.lstrip().upper().startswith(("UPDATE", "DELETE", "INSERT", "BEGIN"))], seen
    assert res == {"games": 0, "rows": 0, "purged": 0, "skipped": []} and _files(H) == was
    # Nor the next day: the same rows and the same kept numbers end where they are.
    res, seen = _pass(L, H, today=TODAY + dt.timedelta(days=1))
    assert _full(seen) == 0 and _files(H) == was
    # What was skipped would have changed nothing.
    got = _module().apply_box_values(H, "cfb")
    assert got["applied"] == 0 and _files(H) == was, got


def test_each_thing_it_is_made_from_wakes_it():
    L, H, _ = _settled()
    assert _full(_pass(L, H)[1]) == 0
    # A play-file row: the re-pull wrote its own count again.
    _play_file(H, "401858249")
    assert _carries(H) == [("401858249", 4.0)]
    res, seen = _pass(L, H)
    assert _full(seen) == 1 and res["box_values"]["applied"] == 3 and _carries(H) == [("401858249", 5.0)], res
    assert _full(_pass(L, H)[1]) == 0
    # A kept number.
    H.execute("INSERT OR REPLACE INTO box_values (sport, season, period, home, away, player, team, market, value) "
              "VALUES ('cfb', 2026, ?, 'MIA', 'CLEM', 'MIA Back', 'MIA', 'carries', 6)", (_day(1),))
    H.commit()
    assert _full(_pass(L, H)[1]) == 1 and _carries(H) == [("401858249", 6.0)]
    assert _full(_pass(L, H)[1]) == 0
    # A row taken away, and one changed in place.
    H.execute("DELETE FROM player_game_logs WHERE player='CLEM Thrower'")
    H.commit()
    assert _full(_pass(L, H)[1]) == 1 and _full(_pass(L, H)[1]) == 0
    H.execute("UPDATE player_game_logs SET value=1 WHERE market='carries'")
    H.commit()
    assert _full(_pass(L, H)[1]) == 1 and _carries(H) == [("401858249", 6.0)]
    # The code.
    real = logcache.code_hash
    logcache.code_hash = lambda path: "new code"
    try:
        assert _full(_pass(L, H)[1]) == 1 and _full(_pass(L, H)[1]) == 0
    finally:
        logcache.code_hash = real
    assert _full(_pass(L, H)[1]) == 1, "and back again"
    # A pass asked about an earlier day looks further back than the note speaks for.
    assert _full(_pass(L, H, today=TODAY - dt.timedelta(days=3))[1]) == 1
    # A note nobody can read is no note.
    H.execute("UPDATE ingest_log SET detail='{' WHERE kind=?", (NOTE,))
    H.commit()
    assert _full(_pass(L, H)[1]) == 1 and _full(_pass(L, H)[1]) == 0
    assert H.execute("SELECT COUNT(*) FROM ingest_log WHERE kind=?", (NOTE,)).fetchone()[0] == 1, "one note, replaced"


def test_a_history_file_whose_changes_cannot_be_counted_is_worked_on_every_pass():
    L, H, _ = _settled()
    H.execute("DROP TRIGGER log_generations_update")
    H.commit()
    assert _full(_pass(L, H)[1]) == 1 and _full(_pass(L, H)[1]) == 1


def test_the_box_scores_a_pass_files_do_not_wake_the_next():
    L, H, _ = _settled()
    # Two more games end, and their props wait: a pass files both copies.
    for gid in ("401858300", "401858301"):
        _final(L, H, gid, back=0)
    res, seen = _pass(L, H, box={"401858300": 3, "401858301": 7})
    assert res["games"] == 2 and _full(seen) == 0, (res, "nothing had moved before it filed them")
    # Another league's rows land beside them.
    db.upsert_player_logs(H, [{"sport": "nba", "season": 2026, "period": _day(0), "game_id": "0022", "player": "NBA Man",
                               "team": "BOS", "opponent": "NYK", "position": "G", "home": 1, "market": "pts", "value": 20}])
    res, seen = _pass(L, H, box={"401858300": 3, "401858301": 7})
    assert _full(seen) == 0 and _listed(seen) == 0 and res["unchanged"] == 2, res
    # A corrected box score is written again, by the pass itself.
    res, seen = _pass(L, H, box={"401858300": 3, "401858301": 8})
    assert res["games"] == 1 and _full(seen) == 0 and _carries(H, "OSU Back") == [("401858301-box", 8.0)], res
    assert _full(_pass(L, H, box={"401858300": 3, "401858301": 8})[1]) == 0
    was = _files(H)
    assert _module().apply_box_values(H, "cfb")["applied"] == 0 and _files(H) == was
    # The play file lands for one of them: its copy goes and the box score's number is put on the official row.
    _play_file(H, "401858301", back=0)
    res, seen = _pass(L, H, box={"401858300": 3})
    assert _full(seen) == 1 and res["purged"] == 9 and _carries(H, "OSU Back") == [("401858301", 8.0)], res
    assert _carries(H, "UGA Back") == [("401858300-box", 3.0)], "a game with no play file yet keeps its copy"


def test_a_school_spelled_two_ways_still_loses_its_copy_on_the_next_pass():
    """Air Force at New Mexico, 27 November 2026: "AF" in the play file, "AFA" on the schedule, whose row carries no
    ESPN number. With the play file in and a prop on the game still open, a pass files the box copy beside it. The pass
    after it takes the copy away and puts the box score's number on the official row, as it did before the note."""
    L, H, _ = _world()
    eid, day = "401864546", _day(1)
    L.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, stake_dollars, "
              "status, category) VALUES (?, 'cfb', ?, ?, 'Not Found Yet', 'carries', 'OVER', 3.5, -110, 1, 10, 'open', "
              "'main')", (f"{day}T12:00:00", day, day))
    L.commit()
    H.execute("INSERT INTO games (sport, season, period, game_id, date, home, away, home_score, away_score) "
              "VALUES ('cfb', 2026, ?, 'AFA@UNM', ?, 'UNM', 'AFA', 24, 20)", (day, day))
    row = lambda p, t, o, h, v: {"sport": "cfb", "season": 2026, "period": day, "game_id": eid, "player": p,   # noqa: E731
                                 "team": t, "opponent": o, "position": "RB", "home": h, "market": "carries",
                                 "value": float(v)}
    db.upsert_player_logs(H, [row("UNM Back", "UNM", "AF", 1, 4), row("AFA Runner", "AF", "UNM", 0, 2)])
    H.commit()
    line = lambda t, who, n: {"team": {"abbreviation": t, "id": t, "displayName": t}, "statistics": [          # noqa: E731
        {"name": "rushing", "labels": ["CAR", "YDS", "AVG", "TD", "LONG"],
         "athletes": [{"athlete": {"displayName": who, "position": {"abbreviation": "RB"}},
                       "stats": [str(n), "51", "6.2", "0", "41"]}]}]}
    summary = {"header": {"competitions": [{"status": {"type": {"state": "post", "completed": True}}}]},
               "boxscore": {"players": [line("UNM", "UNM Back", 4), line("AFA", "AFA Runner", 3)]}}

    def once():
        res = _module().ingest_for_open(L, H, "cfb", log=lambda *a: None, today=TODAY, fetch_summary=lambda lg, e: summary,
                                        fetch_rows=lambda lg: [{"away": "AFA", "home": "UNM", "event_id": eid}])
        return res, _carries(H, "AFA Runner")
    res, his = once()
    assert res["games"] == 1 and his == [(eid, 2.0), (f"{eid}-box", 3.0)], (res, his)
    L.execute("UPDATE bets SET status='won'")
    L.commit()
    res, his = once()
    assert res["purged"] == 10 and his == [(eid, 3.0)], ("one row for his game, with the box score's number", res, his)
    assert once() == ({"games": 0, "rows": 0, "purged": 0, "skipped": []}, his), "and then nothing is left to do"


def test_a_play_file_row_landing_beside_the_copies_wakes_it():
    """The pass is filing a night's copies when another process writes play-file rows: the note is not carried over
    them, so the next pass puts every number back."""
    L, H, path = _settled()
    _final(L, H, "401858300", back=0)
    B = _module()

    def summary(_league, eid):
        other = db.connect(path)                               # between the pass's own look and its write
        _play_file(other, "401858249")
        other.close()
        return _summary(eid, 3)
    res = B.ingest_for_open(L, H, "cfb", log=lambda *a: None, fetch_rows=lambda lg: [], fetch_summary=summary,
                            today=TODAY)
    assert res["games"] == 1 and _carries(H) == [("401858249", 4.0)], res
    assert _full(_pass(L, H, box={"401858300": 3})[1]) == 1 and _carries(H) == [("401858249", 5.0)]


def test_a_failure_lets_go_of_the_file_and_the_next_pass_does_it():
    L, H, path = _settled()
    _play_file(H, "401858249")
    B = _module()

    def broken(*a, **k):
        H.execute("UPDATE player_game_logs SET value=99 WHERE market='carries'")
        raise RuntimeError("the disk went away")
    B.apply_box_values = broken
    try:
        B.ingest_for_open(L, H, "cfb", log=lambda *a: None, fetch_rows=lambda lg: [], fetch_summary=lambda lg, e: {},
                          today=TODAY)
        raise AssertionError("the failure was swallowed")
    except RuntimeError:
        pass
    assert not H.in_transaction, "the write lock went with it"
    other = sqlite3.connect(path, timeout=0)
    other.execute("BEGIN IMMEDIATE")
    other.rollback()
    assert _carries(H) == [("401858249", 4.0)], "nothing half done"
    assert _full(_pass(L, H)[1]) == 1 and _carries(H) == [("401858249", 5.0)]


def test_pass_by_pass_the_files_are_the_ones_every_pass_would_have_left():
    """The same weeks of events on two files: one keeps its note, one loses it before every pass, so all of the work is
    done every time (what every pass did until now)."""
    ids = sorted(GAMES)
    skipped = passes = 0
    for seed in range(10):
        rnd = random.Random(seed)
        La, A, _ = _world()
        Lb, C, _ = _world()
        box: dict = {}
        for step in range(16):
            gid, n, back = rnd.choice(ids), rnd.randint(1, 9), rnd.choice((0, 1, 2))
            what = rnd.choice(("nothing", "nothing", "final", "final", "corrected", "play", "play", "other side", "gone"))
            if what in ("final", "corrected"):
                box[gid] = n
            for L, H in ((La, A), (Lb, C)):
                if what == "final":
                    _final(L, H, gid, back)
                elif what == "play":
                    _play_file(H, gid, n, back)
                elif what == "other side":
                    home, away = GAMES[gid]
                    H.execute("UPDATE player_game_logs SET team=?, opponent=? WHERE game_id=? AND player=?",
                              (away, home, gid, f"{home} Back"))
                elif what == "gone":
                    H.execute("DELETE FROM player_game_logs WHERE game_id=? AND market='rush_yds'", (gid,))
                H.commit()
            C.execute("DELETE FROM ingest_log WHERE kind=?", (NOTE,))
            C.commit()
            a, seen = _pass(La, A, box=box)
            c, every = _pass(Lb, C, box=box)
            assert _full(every) == 1
            skipped += _full(seen) == 0
            passes += 1
            assert _files(A) == _files(C), (seed, step, what)
            assert {k: a.get(k) for k in ("games", "rows", "purged", "skipped", "unchanged")} == {
                k: c.get(k) for k in ("games", "rows", "purged", "skipped", "unchanged")}, (seed, step, what, a, c)
        for conn in (La, A, Lb, C):
            conn.close()
    assert skipped >= passes / 3, (skipped, passes)


def test_the_look_since_the_note_walks_only_the_new_rows():
    _, H, _ = _world()
    src = (ROOT / "engine" / "boxsettle.py").read_text(encoding="utf-8")
    assert 'f"WHERE rowid > ? AND +sport=?"' in src
    plan = " | ".join(str(r[-1]) for r in H.execute(
        "EXPLAIN QUERY PLAN SELECT COUNT(*), COALESCE(SUM(game_id LIKE '%-box'), 0) FROM player_game_logs "
        "WHERE rowid > ? AND +sport=?", (0, "cfb")))
    assert plan == "SEARCH player_game_logs USING INTEGER PRIMARY KEY (rowid>?)", plan


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
