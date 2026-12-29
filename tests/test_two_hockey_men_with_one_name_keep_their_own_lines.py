"""Vancouver's two Elias Petterssons each keep their own lines (engine/nhlnames).

29 December 2026. A center and a defenseman with one name play for one club,
and every table files a game under the player's name. The box score lists the
defensemen after the forwards, so each night both dressed the defenseman's line
replaced the center's: all 27 of the center's games this season. The books
quote the center, and his props stood on the other man's numbers. The rosters
page also marked both men hurt when one was.

The defenseman now goes by "Elias Pettersson (D)", by the league's own player
id, wherever an id becomes a name, and the games stored before are read again
once by the night itself. A new pair is said out loud by the night's rosters.

Run directly: `python3 tests/test_two_hockey_men_with_one_name_keep_their_own_lines.py`
"""
import contextlib
import copy
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, rosters                                                    # noqa: E402
from engine.sources import espninjuries, nhldata as N, nhlpbp, nhlrink, nhlshifts  # noqa: E402

CENTER, DEFENSE, MATE = 8480012, 8483678, 8481535
HIS, OTHER = "Elias Pettersson", "Elias Pettersson (D)"
FIRST = {CENTER: ("Elias", "Pettersson"), DEFENSE: ("Elias", "Pettersson"), MATE: ("Jake", "DeBrusk")}
#: date -> (the league's id, who dressed)
NIGHTS = {"2026-12-12": (2026020501, (CENTER, DEFENSE)), "2026-12-14": (2026020516, (CENTER, DEFENSE)),
          "2026-12-20": (2026020560, (DEFENSE,)), "2026-10-08": (2026020040, (CENTER,))}


def _skater(pid, position, goals, assists, sog, blocks):
    first, last = FIRST[pid]
    return {"playerId": pid, "name": {"default": f"{first[0]}. {last}"}, "position": position, "goals": goals,
            "assists": assists, "points": goals + assists, "sog": sog, "blockedShots": blocks, "toi": "19:30"}


def _dressed(gid):
    return next(who for g, who in NIGHTS.values() if str(g) == str(gid))


def _box(gid):
    who = _dressed(gid)
    return {"homeTeam": {"abbrev": "VAN"}, "awayTeam": {"abbrev": "LAK"}, "playerByGameStats": {"homeTeam": {
        "forwards": ([_skater(CENTER, "C", 1, 2, 4, 1)] if CENTER in who else []) + [_skater(MATE, "L", 0, 1, 2, 0)],
        "defense": [_skater(DEFENSE, "D", 0, 0, 1, 3)] if DEFENSE in who else []}, "awayTeam": {}}}


def _day(date):
    return {"games": [{"id": NIGHTS[date][0], "gameType": 2, "gameState": "OFF", "startTimeUTC": f"{date}T23:00:00Z",
                       "homeTeam": {"abbrev": "VAN", "score": 3}, "awayTeam": {"abbrev": "LAK", "score": 1},
                       "periodDescriptor": {"periodType": "REG"}}]}


def _person(pid):
    first, last = FIRST[int(pid)]
    return {"firstName": {"default": first}, "lastName": {"default": last}, "headshot": f"https://img/{pid}.png"}


def _pbp(gid):
    """A shot by each of the two who dressed, then a goal by a teammate they set up."""
    who = _dressed(gid)
    spots = [{"playerId": p, "teamId": 23, "firstName": {"default": f}, "lastName": {"default": l},
              "sweaterNumber": 25, "positionCode": "D"} for p, (f, l) in FIRST.items()]
    shot = {"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "05:00", "situationCode": "1551",
            "homeTeamDefendingSide": "left", "typeDescKey": "shot-on-goal"}
    where = {"eventOwnerTeamId": 23, "xCoord": 70, "yCoord": 5}
    return {"id": int(gid), "homeTeam": {"id": 23, "abbrev": "VAN"}, "awayTeam": {"id": 26, "abbrev": "LAK"},
            "rosterSpots": spots, "plays": [
                dict(shot, eventId=n, details=dict(where, shootingPlayerId=p)) for n, p in enumerate(who, 1)]
            + [dict(shot, eventId=3, typeDescKey="goal", details=dict(
                where, scoringPlayerId=MATE, **{f"assist{n}PlayerId": p for n, p in enumerate(who, 1)}))]}


def _db():
    return db.connect(Path(tempfile.mkdtemp()) / "history.db")


def _ingest(conn, *dates):
    for d in dates:
        N.ingest_day(conn, d, fetch_day=_day, fetch_box=_box, fetch_person=_person, fetch_pbp=_pbp)
    return conn


def _line(conn, player, date):
    return {m: v for m, v in conn.execute("SELECT market, value FROM player_game_logs WHERE sport='nhl' AND player=? "
                                          "AND period=? AND market IN ('points', 'sog', 'blocks')", (player, date))}


CENTERS = {"points": 3.0, "sog": 4.0, "blocks": 1.0}
DEFENDERS = {"points": 0.0, "sog": 1.0, "blocks": 3.0}


def test_both_men_dressed_and_each_line_is_kept():
    conn = _ingest(_db(), "2026-12-12", "2026-12-20", "2026-10-08")
    assert _line(conn, HIS, "2026-12-12") == CENTERS, _line(conn, HIS, "2026-12-12")
    assert _line(conn, OTHER, "2026-12-12") == DEFENDERS
    # The same name every game: on a night only the defenseman dressed, none of it is the center's.
    assert _line(conn, OTHER, "2026-12-20") == DEFENDERS and _line(conn, HIS, "2026-12-20") == {}
    assert _line(conn, HIS, "2026-10-08") == CENTERS and _line(conn, OTHER, "2026-10-08") == {}
    faces = db.player_assets(conn, "nhl")
    assert (faces[HIS]["espn_id"], faces[OTHER]["espn_id"]) == (str(CENTER), str(DEFENSE)), faces


def test_a_photo_row_the_other_man_took_does_not_name_him():
    """What the box holds today: the plain name's row carries the defenseman's id (the rosters list him last)."""
    conn = _db()
    db.upsert_player_assets(conn, [{"sport": "nhl", "player": HIS, "espn_id": str(DEFENSE), "headshot": "x",
                                    "seen": ""}])
    _ingest(conn, "2026-12-12")
    assert _line(conn, HIS, "2026-12-12") == CENTERS and _line(conn, OTHER, "2026-12-12") == DEFENDERS


def test_shots_shifts_the_live_rink_and_the_live_box_tell_them_apart():
    shots = nhlpbp.parse_shots(_pbp(2026020501), "2026-12-12", 2026)
    assert [s["shooter"] for s in shots] == [HIS, OTHER, "Jake DeBrusk"], shots
    assert (shots[2]["assist1"], shots[2]["assist2"]) == (HIS, OTHER)
    shift = {"typeCode": 517, "teamAbbrev": "VAN", "period": 1, "firstName": "Elias", "lastName": "Pettersson"}
    ice = nhlshifts.parse_shifts({"data": [dict(shift, playerId=CENTER, startTime="00:00", endTime="00:45"),
                                           dict(shift, playerId=DEFENSE, startTime="01:00", endTime="02:00")]})
    assert ice == {"VAN": {HIS: [(0, 45)], OTHER: [(60, 120)]}}, ice
    seen = nhlrink.players_of(_pbp(2026020501))
    assert (seen[str(CENTER)]["name"], seen[str(DEFENSE)]["name"]) == (HIS, OTHER)
    import livescore_build
    path = Path(tempfile.mkdtemp()) / "nhl_rosters.json"
    path.write_text(json.dumps({"teams": {"VAN": [{"pid": str(p), "name": HIS} for p in (CENTER, DEFENSE)]}}))
    assert livescore_build._nhl_names(path) == {str(CENTER): HIS, str(DEFENSE): OTHER}


def _club(team):
    def spot(p):
        return {"id": p, "firstName": {"default": FIRST[p][0]}, "lastName": {"default": FIRST[p][1]},
                "positionCode": "D" if p == DEFENSE else "C", "headshot": f"https://img/{p}.png"}
    return {"forwards": [spot(CENTER), spot(MATE)], "defensemen": [spot(DEFENSE)]} if team == "VAN" else {}


def _espn(position):
    return {"injuries": [{"displayName": "Vancouver Canucks", "injuries": [
        {"status": "Injured Reserve", "date": "2026-12-27T17:16Z", "details": {"type": "Upper Body"},
         "athlete": {"displayName": "Elias Pettersson", "position": {"abbreviation": position}}}]}]}


def test_only_the_man_who_is_hurt_is_marked_hurt():
    feed, _missed = N.fetch_league_rosters(("VAN",), fetch=_club)
    for position, hurt in (("C", HIS), ("D", OTHER)):
        board = {r["player"]: r for r in espninjuries.parse_injuries(_espn(position))}
        assert list(board) == [hurt], board
        page = rosters.feed_rosters("nhl", feed, injuries=board)["teams"]["VAN"]["players"]
        assert {p["player"]: p["unavailable"] for p in page} == {HIS: hurt == HIS, OTHER: hurt == OTHER,
                                                                 "Jake DeBrusk": False}, page


def test_the_nights_rosters_say_when_there_is_a_new_pair():
    conn, out = _db(), tempfile.mkdtemp()
    got = N.refresh_rosters(conn, "2026-12-28", teams=("VAN",), fetch=_club, out_dir=out)
    assert got["shared"] == [] and got["players"] == 3, got
    faces = db.player_assets(conn, "nhl")
    assert (faces[HIS]["espn_id"], faces[OTHER]["espn_id"]) == (str(CENTER), str(DEFENSE))
    assert N.load_rosters(max_age_days=99999, path=Path(out) / N.ROSTER_FILE) == {
        HIS: "VAN", OTHER: "VAN", "Jake DeBrusk": "VAN"}
    pair = copy.deepcopy(_club("VAN"))
    pair["forwards"].append(dict(pair["forwards"][1], id=8499999))
    got = N.refresh_rosters(conn, "2026-12-28", teams=("VAN",), fetch=lambda t: pair, out_dir=out)
    assert got["shared"] == ["Jake DeBrusk"], got


def _as_it_was_stored():
    """The history as the old code left it: one name, so the last line written stands for both."""
    conn = _db()
    names = {str(p): (" ".join(FIRST[p]), "") for p in FIRST}
    for date, (gid, _who) in NIGHTS.items():
        conn.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, extra) "
                     "VALUES ('nhl', 2026, ?, 'LAK@VAN', 'VAN', 'LAK', 3, 1, ?)", (date, json.dumps({"nhl_id": gid})))
        db.upsert_player_logs(conn, N.log_rows(N.parse_boxscore(_box(gid)), names, date, 2026))
        shots = nhlpbp.parse_shots(_pbp(gid), date, 2026)
        db.upsert_nhl_shots(conn, [{k: HIS if v == OTHER else v for k, v in s.items()} for s in shots])
    conn.commit()
    return conn


def _all(conn):
    return (conn.execute("SELECT player, period, market, value, position, team, game_id FROM player_game_logs "
                         "ORDER BY 1, 2, 3").fetchall(),
            conn.execute("SELECT date, event_id, shooter, assist1, assist2 FROM nhl_shots ORDER BY 1, 2").fetchall())


def test_the_stored_games_are_put_right_once():
    from engine import nhlnames as M
    conn = _as_it_was_stored()
    assert _line(conn, HIS, "2026-12-12") == DEFENDERS, "the fixture is not the fault"
    assert [g["period"] for g in M.found(conn)] == ["2026-12-20", "2026-12-14", "2026-12-12"], M.found(conn)
    asked = []

    def box(gid):
        asked.append(gid)
        return _box(gid)
    got = M.split(conn, limit=2, fetch_box=box, fetch_pbp=_pbp, fetch_person=_person)
    assert (got["games"], got["left"], got["skipped"]) == (2, 1, []), got
    assert asked == ["2026020560", "2026020516"], "newest first"
    got = M.split(conn, fetch_box=box, fetch_pbp=_pbp, fetch_person=_person)
    assert (got["games"], got["left"]) == (1, 0), got
    want = _all(_ingest(_db(), *NIGHTS))
    assert sorted(map(tuple, _all(conn)[0])) == sorted(map(tuple, want[0])), "not what a fresh read stores"
    assert [tuple(r) for r in _all(conn)[1]] == [tuple(r) for r in want[1]]
    # Once: nothing is left to find, and nothing is read again.
    asked.clear()
    before = conn.total_changes
    got = M.split(conn, fetch_box=box, fetch_pbp=_pbp, fetch_person=_person)
    assert (got["games"], got["shots"], got["skipped"], asked) == (0, 0, [], []) and conn.total_changes == before


def test_a_box_that_will_not_load_leaves_its_game_for_the_next_night():
    from engine import nhlnames as M
    conn = _as_it_was_stored()
    was = _all(conn)[0]

    def down(_id):
        raise N.DataUnavailable("503")
    got = M.split(conn, fetch_box=down, fetch_pbp=_pbp, fetch_person=_person)
    assert got["games"] == 0 and len(got["skipped"]) == 3 and got["left"] == 3, got
    assert _all(conn)[0] == was, "a game was changed without its box score"
    # Nor half a repair: the center's full name will not load, so his line would be lost.
    got = M.split(conn, fetch_box=_box, fetch_pbp=_pbp, fetch_person=down)
    assert _all(conn)[0] == was and got["games"] == 0, got


def test_the_night_runs_it_and_the_command_only_looks():
    from engine import nhlnames as M
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert src.count("_names.split(hconn2)") == 1
    assert src.index("_starts.apply(hconn2") < src.index("_names.split(hconn2)") < src.index("nhl_catch_up(\n")
    conn, said = _as_it_was_stored(), io.StringIO()
    was, real = _all(conn), db.connect
    db.connect = lambda *a, **k: conn
    try:
        with contextlib.redirect_stdout(said):
            assert M.main([]) == 0
    finally:
        db.connect = real
    assert "3 stored game(s)" in said.getvalue() and "Nothing written" in said.getvalue(), said.getvalue()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
