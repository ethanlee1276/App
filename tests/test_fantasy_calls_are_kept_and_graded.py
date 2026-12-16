"""What the fantasy page told people each week is kept, frozen at each kickoff, and graded on what was scored.

The owner, 2026-12-15: "we want to make sure that's all been recorded and we've been making the correct selections."
Until this file nothing kept the weekly projections: fantasy_week.json is written over by every NFL build, so weeks 7
to 14 of 2026 could only be replayed with today's code, never graded as shown. engine/fantasyrecord keeps every
player's last projection before HIS kickoff in history.db (backed up nightly) and grades the kept rows with the same
statistic the page quotes for its backtest.
"""
import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasyrecord as R          # noqa: E402

THU = {"date": "2026-12-17", "kickoff": "20:15"}      # 01:15Z on the 18th
SUN = {"date": "2026-12-20", "kickoff": "13:00"}      # 18:00Z on the 20th
POS = ("QB", "RB", "WR", "TE")


def _doc(bump=0.0, drop=(), n=60, built="2026-12-16T12:00:00"):
    players = []
    for team in ("BUF", "KC"):
        for i in range(n):
            name = f"{team} Player {i}"
            if name in drop:
                continue
            ppr = 5.0 + (i % 20) + bump
            players.append({"player": name, "team": team, "position": POS[i % 4],
                            "opponent": "KC" if team == "BUF" else "BUF",
                            "ppr": ppr, "expected": round(ppr * (0.2 if i == 7 else 1.0), 2),
                            "play": 0.2 if i == 7 else 1.0, "status": "Doubtful" if i == 7 else "",
                            "half": ppr - 1, "standard": ppr - 2, "range": [ppr * 0.5, ppr * 1.6],
                            "td_prob": 0.3})
    players.append({"player": "Bills D/ST", "team": "BUF", "position": "DEF", "ppr": 7.0, "expected": 7.0})
    return {"season": 2026, "week": 15, "built_at": built, "players": players,
            "teams": {"BUF": dict(THU, opponent="KC"), "KC": dict(SUN, opponent="BUF")}}


def _conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL, "
              "PRIMARY KEY (sport, season, period, game_id, player, market))")
    return c


def _calls(c, team):
    return {r[0]: r[1] for r in c.execute(
        "SELECT player, ppr FROM fantasy_calls WHERE season=2026 AND week=15 AND team=?", (team,))}


def test_a_week_is_kept_and_each_team_freezes_at_its_own_kickoff():
    c = _conn()
    got = R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    assert got["written"] == 121 and got["open"] == 2 and got["frozen"] == 0, got
    assert _calls(c, "BUF")["BUF Player 1"] == 6.0
    # Thursday's game is under way: Buffalo's rows stay as they were before kickoff, Kansas City's take the
    # new build, and a Kansas City player the page no longer lists is no longer kept.
    later = R.record(c, _doc(bump=5.0, drop=("KC Player 3",)), now=dt.datetime(2026, 12, 18, 6, 0))
    assert later["open"] == 1 and later["frozen"] == 1, later
    assert _calls(c, "BUF")["BUF Player 1"] == 6.0, "a started team's rows are frozen"
    kc = _calls(c, "KC")
    assert kc["KC Player 1"] == 11.0 and "KC Player 3" not in kc, "an open team's rows are this build's"
    # One minute before Thursday's kickoff Buffalo is still open; at kickoff it is frozen.
    assert R.kicked_off(THU, dt.datetime(2026, 12, 18, 1, 14)) is False
    assert R.kicked_off(THU, dt.datetime(2026, 12, 18, 1, 15)) is True
    assert R.kicked_off({"date": "2026-12-17"}, dt.datetime(2026, 12, 17, 4, 59)) is False, "no clock: its day"
    assert R.kicked_off({"date": "2026-12-17"}, dt.datetime(2026, 12, 17, 5, 0)) is True


def test_every_column_the_grade_needs_is_kept():
    c = _conn()
    R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    c.row_factory = sqlite3.Row
    r = dict(c.execute("SELECT * FROM fantasy_calls WHERE player='KC Player 7'").fetchone())
    assert r["play"] == 0.2 and r["status"] == "Doubtful" and r["expected"] == round(12.0 * 0.2, 2)
    assert (r["lo"], r["hi"]) == (6.0, 12.0 * 1.6) and r["kickoff"] == "13:00" and r["game_date"] == "2026-12-20"
    assert r["position"] == "TE" and r["opponent"] == "BUF" and r["built_at"] == "2026-12-16T12:00:00"


def test_a_broken_build_or_the_switch_writes_nothing():
    c = _conn()
    R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    thin = R.record(c, _doc(bump=9.0, n=10), now=dt.datetime(2026, 12, 16, 13, 0))
    assert thin["written"] == 0 and "only 20 skill players" in thin["skipped"], thin
    assert _calls(c, "KC")["KC Player 1"] == 6.0, "a broken build cannot replace good rows"
    os.environ[R.SWITCH] = "off"
    try:
        assert R.record(c, _doc(bump=9.0), now=dt.datetime(2026, 12, 16, 14, 0))["skipped"]
    finally:
        del os.environ[R.SWITCH]
    assert _calls(c, "KC")["KC Player 1"] == 6.0
    assert R.record(c, {"players": []})["skipped"] == "the file names no season or week"


def _logs(c, week, scored):
    for (name, team), v in scored.items():
        c.execute("INSERT INTO player_game_logs VALUES ('nfl', 2026, ?, ?, ?, ?, '', '', 1, 'fp_ppr', ?)",
                  (f"{week:03d}", f"{team}-{week:03d}", name, team, v))


def _season(c, with_kc=True):
    """Weeks 13 and 14 for the season averages; week 15 as scored. Player 7 of each team sat out week 15."""
    for wk in (13, 14):
        _logs(c, wk, {(f"{t} Player {i}", t): 6.0 + ((i * 7 + wk) % 13) for t in ("BUF", "KC") for i in range(60)})
    _logs(c, 15, {(f"{t} Player {i}", t): 4.0 + (i % 20) * 1.1 + (i % 3)
                  for t in (("BUF", "KC") if with_kc else ("BUF",)) for i in range(60) if i != 7})


def test_a_week_waits_for_every_teams_box_scores_then_grades():
    c = _conn()
    R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    _season(c, with_kc=False)
    wait = R.grade_week(c, 2026, 15, now=dt.datetime(2026, 12, 21, 12, 0))
    assert wait["ready"] is False and wait["teams_missing"] == ["KC"], wait
    late = R.grade_week(c, 2026, 15, now=dt.datetime(2026, 12, 23, 17, 0))
    assert late["ready"] is True and late["teams_missing"] == ["KC"], "three days after its last game it grades"
    assert {r[3].split()[0] for r in late["rows"]} == {"BUF"}
    assert R.grade_week(c, 2026, 16) is None, "nothing kept, nothing to grade"


def test_the_grade_is_the_backtests_own_statistic():
    import fantasyweekfit
    c = _conn()
    R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    _season(c)
    g = R.grade_week(c, 2026, 15, now=dt.datetime(2026, 12, 22, 17, 0))
    assert g["ready"] and g["kept"] == 120 and g["scored"] == 118, (g["kept"], g["scored"])
    assert R.score(g["rows"]) == fantasyweekfit.score(g["rows"]), "the live line and the backtest's are one number"
    row = next(r for r in g["rows"] if r[3] == "KC Player 1")
    assert row[4] == 6.0 and row[5] == (6.0 + (7 + 13) % 13 + 6.0 + (7 + 14) % 13) / 2 and row[6] == 4.0 + 1.1 + 1
    # The players we gave a 20% chance (player 7 of each team) sat; everyone else played.
    assert g["availability"]["under_half"] == [2, 0] and g["availability"]["ninety_plus"] == [118, 118]
    cover = g["range"]
    assert sum(sum(v) for v in cover.values()) == 118


def test_the_season_is_graded_saved_and_shown_once_it_rests_on_enough_weeks():
    c = _conn()
    R.record(c, _doc(), now=dt.datetime(2026, 12, 16, 12, 0))
    _season(c)
    path = os.path.join(tempfile.mkdtemp(), "fantasy_record.json")
    res = R.run(c, 2026, now=dt.datetime(2026, 12, 22, 17, 0), path=path)
    assert list(res["weeks"]) == ["15"] and res["season_to_date"]["weeks"] == "15"
    assert json.load(open(path, encoding="utf-8"))["season"] == 2026
    assert "fantasy record 2026: weeks 15, 118 player-weeks" in R.summary(res)
    assert R.measured_live(2026, path) is None, f"under {R.MIN_SHOWN} player-weeks the page shows nothing"
    keep = R.MIN_SHOWN
    R.MIN_SHOWN = 100
    try:
        live = R.measured_live(2026, path)
        assert live["weeks"] == "15" and live["score"]["ALL"]["n"] == 118 and live["season"] == 2026
        assert R.measured_live(2025, path) is None, "another season's grade is not this one's"
    finally:
        R.MIN_SHOWN = keep
    assert any("inside the range" in ln for ln in R.report(res))


def test_the_build_keeps_the_week_and_the_chores_grade_it():
    nb = open(os.path.join(ROOT, "nfl_build.py"), encoding="utf-8").read()
    i = nb.index("_fw.publish(_fw_doc, args.out)")
    j = nb.index("_fr.record(_fr_conn, _fw_doc)")
    assert i < j < nb.index('_lap("fantasy week", "record", _fw_t)'), "kept after it is published, timed"
    mt = open(os.path.join(ROOT, "engine", "maintenance.py"), encoding="utf-8").read()
    assert mt.index("ingest_nfl_results(_rdb.connect(), season)") < mt.index("_frec.run(_fconn, season)"), \
        "graded after the night's box scores are in"
    fw = open(os.path.join(ROOT, "engine", "fantasyweek.py"), encoding="utf-8").read()
    assert '"measured_live": _measured_live(season)' in fw
    js = open(os.path.join(ROOT, "web", "js", "fantasyweek.js"), encoding="utf-8").read()
    assert "measuredHTML(w.measured, w.measured_live)" in js and "Graded live" in js


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1
                print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
