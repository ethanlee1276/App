"""Two NFL men with one name are two men: his numbers are his own
(engine/sources/nflverse.shared_names, engine/reset).

29 December 2026. The Vikings' receiver Justin Jefferson shares his name with
a linebacker who played two games for Cleveland. The history was keyed by the
name alone, so the board read one man: "joined MIN from CLE" in week 13, his
first twelve weeks thrown away, the linebacker's two games in his average as
two with no catches, his touchdown prop at linebacker, and with the roster in
one order his props in Cleveland's game. The Byron Youngs of the Rams and the
Eagles had the same fault. What these hold, on a small league with both pairs:

  * every prop stands on its own man's games, average, last season, snap
    share, photo, position and club, whichever way the roster is ordered;
  * a name with two clubs in one week is two men and never a move, a man who
    really changed clubs still resets, and one of two namesakes who really
    moved is found by his own games;
  * in September each of two men carries his own last season and is told his
    own summer move, never the other's;
  * a card says what the sample rule did to its own man;
  * a name one man has is read exactly as it was, ids or no ids.

Run directly: `python3 tests/test_two_men_with_one_name_are_two_men.py`
"""
import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import carry, db, ingest, reset                         # noqa: E402
from engine.sources import nflverse as nv                           # noqa: E402

WEEK = 9
ONE = ("Justin Jefferson", "Byron Young")
#: name, id, club, position, group, weeks this season, a game's receiving yards / catches / tackles
MEN = [("Justin Jefferson", "00-A", "MIN", "WR", "WR", range(1, 9), 80, 6, 0),
       ("Justin Jefferson", "00-B", "CLE", "LB", "LB", (4, 7), 0, 0, 4),
       ("Byron Young", "00-C", "LA", "LB", "LB", range(1, 9), 0, 0, 6),
       ("Byron Young", "00-D", "PHI", "DT", "DL", (1, 2, 3, 5, 6, 7), 0, 0, 2),
       ("Only One", "00-E", "MIN", "WR", "WR", range(1, 9), 50, 4, 0),
       ("Real Mover", "00-F", "LA", "WR", "WR", range(1, 9), 60, 5, 0)]
GAMES = (("MIN", "NYJ"), ("CLE", "IND"), ("LA", "TB"), ("PHI", "SF"))
OPP = {"MIN": "CHI", "CLE": "PIT", "LA": "SEA", "PHI": "DAL", "ARI": "SEA"}


def _rows(season, weeks=None, clubs=None, ids=True):
    out = []
    for name, pid, club, pos, group, played, yds, rec, tkl in MEN:
        for wk in (weeks or {}).get(pid, played):
            at = (clubs or {}).get((pid, wk), club)
            if name == "Real Mover" and season == 2026 and wk < 5:
                at = "ARI"                                  # came to the Rams for week 5
            out.append({"season": str(season), "week": str(wk), "season_type": "REG",
                        "player_display_name": name, "position": pos, "position_group": group,
                        "recent_team": at, "opponent_team": OPP[at],
                        "receiving_yards": str(yds), "receptions": str(rec), "targets": str(rec + 3 if rec else 0),
                        "receiving_tds": "1" if rec and wk == 8 else "0", "rushing_tds": "0", "carries": "0",
                        "rushing_yards": "0", "def_tackles_solo": str(tkl), "def_tackle_assists": "0",
                        "headshot_url": f"https://photos/{pid}-{season}.png"})
            if ids:
                out[-1]["player_id"] = pid
    return out


def _snaps(season):
    out = []
    for name, pid, club, pos, _g, played, yds, _r, _t in MEN:
        for wk in played:
            at = "ARI" if name == "Real Mover" and season == 2026 and wk < 5 else club
            # The receiver left week 3 early; a linebacker plays none of the offence's snaps.
            pct = 0.0 if not yds else 0.2 if wk == 3 else 0.9
            out.append({"player": name, "pfr_player_id": "pfr" + pid, "season": str(season), "game_type": "REG",
                        "week": str(wk), "team": at, "opponent": OPP[at], "position": pos, "offense_pct": str(pct)})
    return out


def _roster(back=False):
    rows = [{"full_name": n, "gsis_id": pid, "team": club, "position": pos, "status": "ACT",
             "headshot_url": f"https://photos/{pid}-roster.png"} for n, pid, club, pos, *_ in MEN]
    return rows[::-1] if back else rows


def _slate(now, before, back=False, week=WEEK, report=None):
    from engine.models import Game, Weather
    games = [Game(home=h, away=a, weather=Weather(dome=True), injuries=[], date="2026-11-08", kickoff="13:00",
                  spread=-3.0, total=44.5) for h, a in GAMES]
    was = {n: getattr(nv, n) for n in ("load_weekly_stats", "load_snap_counts", "load_rosters", "load_schedules")}
    nv.load_weekly_stats = lambda s, ttl=None: now if s == 2026 else before
    nv.load_snap_counts = _snaps
    nv.load_rosters = lambda s: copy.deepcopy(_roster(back))
    nv.load_schedules = lambda: []
    try:
        return nv.build_slate(2026, week, carry=True, games=games, report={} if report is None else report)
    finally:
        for n, fn in was.items():
            setattr(nv, n, fn)


def _prop(slate, player, market, team):
    got = [p for p in slate.props if (p.player, p.market, p.team) == (player, market, team)]
    assert len(got) == 1, (player, market, team, [(p.player, p.market, p.team) for p in slate.props])
    return got[0]


def _history(rows):
    conn = db.connect(":memory:")
    logs = (ingest.nfl_player_log_rows(rows, 2026) + ingest.nfl_usage_rows(rows, 2026)
            + ingest.nfl_box_rows(rows, 2026) + ingest.snap_count_rows(_snaps(2026), 2026))
    db.upsert_player_logs(conn, logs)
    return conn


def test_every_prop_stands_on_its_own_man():
    now, before = _rows(2026), _rows(2025)
    for back in (False, True):
        slate = _slate(now, before, back)
        assert not [p for p in slate.props if p.player == "Justin Jefferson" and p.team != "MIN"
                    and p.market != "tackles_ast"], "the receiver was filed in the linebacker's game"
        for market, each in (("rec_yds", 80.0), ("receptions", 6.0)):
            p = _prop(slate, "Justin Jefferson", market, "MIN")
            assert [g.week for g in p.logs] == list(range(8, 0, -1)), [(g.week, g.opponent) for g in p.logs]
            assert {g.opponent for g in p.logs} == {"CHI"} and p.career_avg == each, (p.career_avg, each)
            assert p.form_prior == each and p.form_prior_n == 8, (p.form_prior, p.form_prior_n)
            assert p.opponent == "NYJ" and p.headshot == "https://photos/00-A-2026.png", (p.opponent, p.headshot)
            # Week 4's and week 7's shares are his 90%, not the linebacker's 0%; week 3's is the game he left.
            assert [g.week for g in p.logs if g.partial] == [3], [(g.week, g.snaps) for g in p.logs]
        td = _prop(slate, "Justin Jefferson", "anytime_td", "MIN")
        assert td.position == "WR" and len(td.logs) == 8 and sum(g.value for g in td.logs) == 1, (td.position, td.logs)
        for team, each in (("LA", 6.0), ("PHI", 2.0)):
            p = _prop(slate, "Byron Young", "tackles_ast", team)
            assert {g.value for g in p.logs} == {each} and p.career_avg == each, (team, p.logs)
            assert {g.opponent for g in p.logs} == {OPP[team]}
        assert _prop(slate, "Byron Young", "tackles_ast", "PHI").headshot == "https://photos/00-D-2026.png"


def test_the_roster_alone_can_say_the_name_is_two_mens():
    """The other man has never played: only the roster knows him, and its first line under the name is his."""
    now = [r for r in _rows(2026) if r["player_id"] != "00-B"]
    before = [r for r in _rows(2025) if r["player_id"] != "00-B"]
    for back in (False, True):
        slate = _slate(now, before, back)
        assert _prop(slate, "Justin Jefferson", "rec_yds", "MIN").opponent == "NYJ"
        assert _prop(slate, "Justin Jefferson", "anytime_td", "MIN").position == "WR"


def test_two_clubs_in_one_week_are_two_men_and_no_move():
    now, before = _rows(2026), _rows(2025)
    conn, slate = _history(now), _slate(now, before)
    moves = reset.player_moves(conn, 2026)
    assert moves == {"Real Mover": (5, "ARI", "LA")}, moves
    rep = reset.apply_to_slate(slate, conn, 2026, [])
    assert list(rep["reset"]) == ["Real Mover"] and not rep["held"], rep
    assert rep["reset"]["Real Mover"]["kept"] == 4 and rep["reset"]["Real Mover"]["dropped"] == 4
    assert len(_prop(slate, "Justin Jefferson", "rec_yds", "MIN").logs) == 8, "his season was thrown away"


def test_namesakes_who_never_share_a_week_are_told_apart_by_their_ids():
    """Weeks 1 and 2 for the linebacker, 3 on for the receiver: the clubs alone read as a trade."""
    weeks = {"00-A": range(3, 9), "00-B": (1, 2)}
    now, before = _rows(2026, weeks), _rows(2025)
    conn, slate = _history(now), _slate(now, before)
    rep = reset.apply_to_slate(slate, conn, 2026, [])
    assert "Justin Jefferson" not in rep["reset"], rep["reset"]
    assert len(_prop(slate, "Justin Jefferson", "rec_yds", "MIN").logs) == 6


def test_one_of_two_namesakes_who_really_moved_still_resets():
    """The Rams' Byron Young came from Arizona in week 6; the Eagles' never moved."""
    now = _rows(2026, clubs={("00-C", wk): "ARI" for wk in range(1, 6)})
    conn, slate = _history(now), _slate(now, _rows(2025))
    rep = reset.apply_to_slate(slate, conn, 2026, [])
    e = rep["reset"]["Byron Young (LA)"]
    assert sorted(rep["reset"]) == ["Byron Young (LA)", "Real Mover"], sorted(rep["reset"])
    assert (e["week"], e["detail"], e["kept"], e["dropped"]) == (6, "joined LA from ARI", 3, 5), e
    assert len(_prop(slate, "Byron Young", "tackles_ast", "LA").logs) == 3
    assert len(_prop(slate, "Byron Young", "tackles_ast", "PHI").logs) == 6, "the other man was reset with him"
    cards = [{"player": "Byron Young", "team": t, "reasons": [], "warnings": []} for t in ("PHI", "LA")]
    assert reset.decorate(cards, rep) == 1
    assert not cards[0]["reasons"] and "joined LA from ARI" in cards[1]["reasons"][0], cards
    # The page reads such a map by the bare name: it finds neither man there, never the other one.
    assert carry.entry_for(rep["reset"], "Byron Young", "PHI") is None


def test_the_reset_man_is_marked_for_the_teammate_rule_and_his_namesake_is_not():
    """A sample that begins at the new club already carries the men who were out there, so a reset prop takes no rise
    for them (engine/teammates.effect). The Rams' man is filed as "Byron Young (LA)": his props are marked all the same,
    and the Eagles' man's are not."""
    from engine import teammates
    now = _rows(2026, clubs={("00-C", wk): "ARI" for wk in range(1, 6)})
    conn, slate = _history(now), _slate(now, _rows(2025))
    rep = reset.apply_to_slate(slate, conn, 2026, [])
    teammates.stamp(slate, {}, [], reset_players=list(rep["reset"]))
    marked = {(p.player, p.team) for p in slate.props if getattr(p, "reset_applied", False)}
    assert marked == {("Byron Young", "LA"), ("Real Mover", "LA")}, marked


def test_a_role_change_is_each_mans_own():
    """Two receivers with one name: one's snaps jump, the other's never do."""
    def row(team, wk, share):
        return {"sport": "nfl", "season": 2026, "period": f"{wk:03d}", "game_id": f"{team}-{wk:03d}",
                "player": "Same Name", "team": team, "opponent": "X", "position": "WR", "home": 1,
                "market": "snap_pct", "value": share}
    conn = db.connect(":memory:")
    db.upsert_player_logs(conn, [row("BUF", w, 0.2 if w < 5 else 0.85) for w in range(1, 9)]
                          + [row("KC", w, 0.8) for w in range(1, 9)])
    index = reset.build(conn, 2026, [])
    assert index["moves"] == {}, index["moves"]
    assert reset.reset_for(index, "Same Name", "BUF")[:2] == (5, reset.ROLE)
    assert reset.reset_for(index, "Same Name", "KC") is None


def test_in_september_each_man_carries_his_own_last_season():
    """Week 2, one game in: last season stands in. The receiver was a Viking then; the Rams' man was a Cardinal."""
    first = {pid: (1,) for _n, pid, *_ in MEN}
    now = _rows(2026, first)
    before = _rows(2025, clubs={("00-C", wk): "ARI" for wk in range(1, 9)})
    for back in (False, True):
        rep = {}
        slate = _slate(now, before, back, week=2, report=rep)
        p = _prop(slate, "Justin Jefferson", "rec_yds", "MIN")
        assert len(p.logs) == 9 and {g.value for g in p.logs} == {80.0} and p.career_avg == 80.0, p.logs
        mine = carry.entry_for(rep["carried"], "Justin Jefferson", "MIN")
        assert mine["games"] == 8 and mine["position"] == "WR" and mine["reset"] is None, mine
        la = carry.entry_for(rep["carried"], "Byron Young", "LA")
        phi = carry.entry_for(rep["carried"], "Byron Young", "PHI")
        assert la["reset"] == (carry.TRADE, "joined LA from ARI") and la["games"] == 8, la
        assert phi["reset"] is None and phi["games"] == 6 and phi["own_mean"] == 2.0, phi
        cards = [{"player": "Byron Young", "team": t, "recommended": True} for t in ("LA", "PHI")]
        carry.decorate(cards, rep)
        assert "joined LA from ARI" in " ".join(cards[0]["warnings"]) and not cards[0]["recommended"]
        assert "joined" not in " ".join(cards[1]["warnings"]) and cards[1]["recommended"], cards[1]


def test_a_name_one_man_has_is_read_as_it_was():
    now, before = _rows(2026), _rows(2025)
    p = _prop(_slate(now, before), "Only One", "rec_yds", "MIN")
    q = _prop(_slate(_rows(2026, ids=False), _rows(2025, ids=False)), "Only One", "rec_yds", "MIN")
    assert vars(p) == vars(q) and len(p.logs) == 8 and p.career_avg == 50.0
    by = nv._rows_by_player(now)
    assert nv.shared_names(by) == set(ONE) and nv.shared_names(by, nv._rows_by_player(before)) == set(ONE)
    assert nv.shared_names(nv._rows_by_player(_rows(2026, ids=False))) == set()
    was, nv.load_snap_counts = nv.load_snap_counts, _snaps
    try:
        table = nv.snap_table(2026)
    finally:
        nv.load_snap_counts = was
    assert table[("only one", 2026, 4)] == 0.9 and ("justin jefferson", 2026, 4) not in table
    assert table[("justin jefferson", 2026, 4, "CHI")] == 0.9 and table[("justin jefferson", 2026, 4, "PIT")] == 0.0


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
