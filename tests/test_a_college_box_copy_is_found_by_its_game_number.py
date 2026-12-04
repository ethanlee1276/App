"""A college game's box copy is found by its ESPN number, whatever code each writer gave a school (step AJP, 30 Nov).

The heartbeat's college copy census after rivalry weekend (30 November, 02:05 ET): the cleanup Ethan ran took
2026's copies from 34,326 to 3,507, and the one game of the weekend still filed twice was Air Force at New Mexico
on the 27th. The play file filed Air Force as "AF", the schedule and the box copy taken off it as "AFA": 107 rows
of "his school under another code" and 105 of "the opponent under another code", every one "401864546" beside
"401864546-box". The settle looked for the game's official rows by its two teams, so it never found them: the box
copy was never purged, and the box score's numbers, the ones a college bet grades on, never reached the play file's
rows. Both writers key the game by the same ESPN number, so the settle now asks by that number too, and moves the
kept box numbers onto the code the play file uses when one school is spelled two ways.

    python3 tests/test_a_college_box_copy_is_found_by_its_game_number.py
"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import boxsettle as B, cfbdedupe as D, db, ledger     # noqa: E402

TODAY = dt.date.today()
DAY = (TODAY - dt.timedelta(days=1)).isoformat()
EID = "401864546"


def _world():
    B._REAPPLIED.clear()
    t = Path(tempfile.mkdtemp())
    return ledger.connect(t / "l.db"), db.connect(t / "h.db")


def _row(gid, player, team, opp, market, value, home, period=DAY):
    return {"sport": "cfb", "season": TODAY.year, "period": period, "game_id": gid, "player": player,
            "team": team, "opponent": opp, "position": "WR", "home": home, "market": market, "value": float(value)}


def _box(H, af="AFA", nm="UNM"):
    """Friday night: the same-night settle filed the final box score under the schedule's codes."""
    gid = EID + B.BOX_SUFFIX
    db.upsert_player_logs(H, [
        _row(gid, "Adam Hrynciw", af, nm, "anytime_td", 1, home=0),
        _row(gid, "Adam Hrynciw", af, nm, "receptions", 3, home=0),
        _row(gid, "Bailen George", nm, af, "anytime_td", 0, home=1),
        _row(gid, "Bailen George", nm, af, "rec_yds", 41, home=1),
        # Another game that night, its play file not in yet: left alone.
        _row("401864600" + B.BOX_SUFFIX, "Someone Else", "UNLV", "SJSU", "rec_yds", 20, home=1)])
    H.commit()


def _play_file(H, af="AF", nm="UNM"):
    """Days later: the play file's rows for the same game, under ESPN's number and its own code for Air Force."""
    db.upsert_player_logs(H, [
        _row(EID, "Adam Hrynciw", af, nm, "anytime_td", 1, home=0),
        _row(EID, "Adam Hrynciw", af, nm, "receptions", 2, home=0),          # the box said 3
        _row(EID, "Bailen George", nm, af, "anytime_td", 0, home=1),
        _row(EID, "Bailen George", nm, af, "rec_yds", 41, home=1)])
    H.commit()


def _settle(L, H):
    return B.ingest_for_open(L, H, "cfb", log=lambda *a: None, fetch_rows=lambda lg: [],
                             fetch_summary=lambda lg, eid: {})


def _ids(H, player, market):
    return [(r[0], r[1], r[2]) for r in H.execute(
        "SELECT game_id, team, value FROM player_game_logs WHERE sport='cfb' AND player=? AND market=? "
        "ORDER BY game_id", (player, market))]


def test_the_copy_under_another_code_goes_and_the_box_numbers_reach_the_play_file():
    L, H = _world()
    _box(H)
    _play_file(H)
    assert D.census(H, TODAY.year)["copies"] == 4, "the game sits twice before the settle, as on the heartbeat"
    res = _settle(L, H)
    assert res["purged"] == 4, res
    assert res["box_values"] == {"kept": 4, "applied": 1, "unmatched": 0}, res
    assert _ids(H, "Adam Hrynciw", "receptions") == [(EID, "AF", 3.0)], "the box score's number, the play file's code"
    assert _ids(H, "Bailen George", "rec_yds") == [(EID, "UNM", 41.0)]
    assert not H.execute("SELECT 1 FROM player_game_logs WHERE game_id=?", (EID + B.BOX_SUFFIX,)).fetchone()
    assert _ids(H, "Someone Else", "rec_yds") == [("401864600" + B.BOX_SUFFIX, "UNLV", 20.0)], \
        "a game with no play file yet keeps its box copy"
    census = D.census(H, TODAY.year)
    assert census["copies"] == 0, census
    kept = {tuple(r) for r in H.execute("SELECT home, away, team FROM box_values WHERE sport='cfb'")}
    assert kept == {("UNM", "AF", "AF"), ("UNM", "AF", "UNM")}, kept
    again = _settle(L, H)
    assert again["purged"] == 0 and "box_values" not in again, again


def test_a_re_pull_of_the_play_file_takes_the_box_numbers_again():
    L, H = _world()
    _box(H)
    _play_file(H)
    _settle(L, H)
    _play_file(H)                                   # the backfill writes 2 again
    assert _ids(H, "Adam Hrynciw", "receptions") == [(EID, "AF", 2.0)]
    got = B.apply_box_values(H, "cfb", seasons=[TODAY.year])
    assert got == {"applied": 1, "unmatched": 0}, got
    assert _ids(H, "Adam Hrynciw", "receptions") == [(EID, "AF", 3.0)]


def test_the_schedules_row_finds_the_game_by_its_number():
    """A finished game with an open prop is a games row: away@home, its ESPN number kept in extra."""
    _, H = _world()
    _play_file(H)
    g = {"season": TODAY.year, "period": DAY, "game_id": "AFA@UNM", "home": "UNM", "away": "AFA",
         "extra": json.dumps({"espn_game_id": EID})}
    assert B.has_official_rows(H, "cfb", g)
    assert not B.has_official_rows(H, "cfb", dict(g, extra=None)), "no number and no team in common: not found"
    assert not B.has_official_rows(H, "cfb", dict(g, period=(TODAY - dt.timedelta(days=5)).isoformat())), \
        "the number is asked over the game's days only"
    assert B.has_official_rows(H, "cfb", dict(g, home="UNM", away="AF", extra=None)), "the two teams, as before"


def test_a_number_with_no_school_in_common_settles_nothing():
    """Both schools spelled two ways, or a schedule row carrying another game's number: no school in common, so
    the game is not taken for this one. Its copy waits, as before; nothing is removed on a number alone."""
    L, H = _world()
    _box(H, af="AFA", nm="UNM")
    _play_file(H, af="AF", nm="NM")
    res = _settle(L, H)
    assert res["purged"] == 0 and "box_values" not in res, res
    assert len(_ids(H, "Adam Hrynciw", "receptions")) == 2, "both rows stay"
    assert not B.has_official_rows(H, "cfb", {"season": TODAY.year, "period": DAY, "home": "UNM", "away": "AFA",
                                              "box_ids": [EID + B.BOX_SUFFIX]})
    assert B._official_codes(H, "cfb", {"season": TODAY.year, "period": DAY, "home": "UNM", "away": "AFA",
                                        "box_ids": [EID + B.BOX_SUFFIX]})["away"] == "AFA", "no code is moved"


def test_the_number_lookups_search_the_primary_key():
    _, H = _world()
    _box(H)
    _play_file(H)
    seen = []

    class _Seen:
        def execute(self, sql, args=()):
            seen.append((sql, tuple(args)))
            return H.execute(sql, args)

    g = {"season": TODAY.year, "period": DAY, "home": "UNM", "away": "AFA", "box_ids": [EID + B.BOX_SUFFIX]}
    assert B.has_official_rows(_Seen(), "cfb", g)
    B.purge_provisional(_Seen(), "cfb", g)
    by_number = [(s, a) for s, a in seen if "game_id IN" in s]
    assert len(by_number) == 2, seen
    for sql, args in by_number:
        plan = " | ".join(str(r[-1]) for r in H.execute("EXPLAIN QUERY PLAN " + sql, args).fetchall())
        assert "SCAN" not in plan and "sqlite_autoindex_player_game_logs_1" in plan, (sql, plan)
        assert "(sport=? AND season=? AND period=? AND game_id=?)" in plan, (sql, plan)


def test_the_number_is_the_games_own_and_never_the_nfls():
    g = {"season": 2026, "period": DAY, "home": "UNM", "away": "AFA",
         "box_ids": [EID + B.BOX_SUFFIX, "AFA@UNM" + B.BOX_SUFFIX]}
    assert B._espn_ids("cfb", g) == [EID], "an away@home copy carries no number"
    assert B._espn_ids("cfb", {"season": 2026, "period": DAY, "home": "UNM", "away": "AFA",
                               "game_id": EID}) == [EID]
    assert B._espn_ids("nfl", {"season": 2026, "period": "013", "home": "BUF", "away": "MIA",
                               "game_id": EID}) == []



def test_the_nightly_count_says_the_weeks_copies_and_which_sit_under_one_number():
    """`latest` showed one example a kind, and rivalry weekend's "other" was AJ Johnson of UAB and of FAU: two
    players. The count now says the last week's games apart, and which copies name one game under both ids."""
    _, H = _world()
    _box(H)
    _play_file(H)
    old = (TODAY - dt.timedelta(days=20)).isoformat()
    db.upsert_player_logs(H, [
        _row("401862843", "AJ Johnson", "UAB", "UNT", "anytime_td", 0, home=1),
        _row("401862837", "AJ Johnson", "FAU", "ECU", "anytime_td", 1, home=0),
        _row("401856751", "Austin Simmons", "MIZ", "UK", "anytime_td", 0, home=0, period=old),
        _row("401856751", "Austin Simmons", "UK", "MIZ", "anytime_td", 0, home=1,
             period=(TODAY - dt.timedelta(days=19)).isoformat())])
    H.commit()
    got = D.census(H, TODAY.year, today=TODAY)
    assert got["copies"] == 6, got
    wk = got["week"]
    assert wk["from"] == (TODAY - dt.timedelta(days=D.WEEK_DAYS)).isoformat()
    assert wk["copies"] == 5 and wk["kinds"] == {"his school under another code": 2,
                                                 "the opponent under another code": 2, "other": 1}, wk
    assert wk["one_number"] == {"his school under another code": 2, "the opponent under another code": 2}, wk
    assert wk["ids"]["other"] == {"espn+espn": 1}
    assert any("AJ Johnson" in e for e in wk["examples"]["other"])
    assert got["one_number"]["the other side"] == 1, "the same game a day apart, the schools swapped: one player"
    assert "other" not in got["one_number"], "two games: perhaps two players of one name"
    launch = (ROOT / "launch.py").read_text(encoding="utf-8")
    i = launch.index("def _cfb_copies_public(")
    assert '"one_number", "week")' in launch[i:launch.index("\ndef ", i + 10)]
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert "cfbdedupe.census(conn, season, today=today)" in src



def test_the_nightly_run_settles_the_copies_once_the_play_file_is_in_open_props_or_not():
    """The settle pass reads college box scores only while a college prop is open on a recent day, and a college
    game's props settle the night it ends: in a week with no college game, a copy sat until the next prop opened.
    The nightly chores settle the copies right after the play file is pulled, before the count."""
    from engine import maintenance as M
    B._REAPPLIED.clear()
    path = Path(tempfile.mkdtemp()) / "h.db"
    H = db.connect(path)
    _box(H)
    _play_file(H)
    H.close()
    lines = []
    got = M.run_cfb_box_copies(lines.append, today=TODAY, path=path)
    assert got == {"purged": 4, "kept": 4, "applied": 1, "unmatched": 0}, got
    assert lines == ["  cfb box copies: 4 provisional row(s) gone, 1 play-file row(s) took the box score's number "
                     "(step AJP)"], lines
    H = db.connect(path)
    assert _ids(H, "Adam Hrynciw", "receptions") == [(EID, "AF", 3.0)]
    assert D.census(H, TODAY.year, today=TODAY)["copies"] == 0
    H.close()
    assert M.run_cfb_box_copies(lines.append, today=TODAY, path=path) == {
        "purged": 0, "kept": 0, "applied": 0, "unmatched": 0}
    assert len(lines) == 1, "a night with nothing to settle says nothing"
    assert M.run_cfb_box_copies(lines.append, path=Path(tempfile.mkdtemp()) / "none.db") == {}
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    i = src.index("def _run_chores(")
    body = src[i:src.find("\ndef ", i + 10)]
    assert body.index('log(f"  ⚠️  cfb player backfill failed: {exc}")') < body.index(
        "run_cfb_box_copies(log, today)") < body.index("_run_cfb_census(log, today)"), \
        "after the play file is pulled and before the copies are counted"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
