"""Fantasy names the quarterback who starts, whoever threw most this season.

30 December 2026, week 17: the prop board knows each club's two busiest passers of the season and Fantasy is made of
the board, so three clubs of 32 had no quarterback on the page (Atlanta's Daniel Jones, Philadelphia's Tanner McKee,
Pittsburgh's Drew Allar) and nobody stood behind the Jets' questionable starter. engine/fantasyqb adds them, from the
depth chart, at a measured number; no pick reads it.

Run directly: `python3 tests/test_every_club_has_its_quarterback_in_fantasy.py`
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasyqb as Q             # noqa: E402
from engine import fantasyweek as FW          # noqa: E402

BUILD = open(os.path.join(ROOT, "nfl_build.py"), encoding="utf-8").read()
GAME = {"opponent": "NO", "home": True, "date": "2027-01-03", "kickoff": "13:00"}


def _qb(name, team, play=1.0, ppr=15.0):
    return {"player": name, "team": team, "position": "QB", "ppr": ppr, "expected": round(ppr * play, 2), "play": play}


def _doc(players=(), listed=None, teams=("ATL",)):
    return {"players": [dict(p) for p in players], "listed": listed or {}, "teams": {t: dict(GAME) for t in teams}}


def _none(_name):
    return 0, {}


def _names(doc):
    return [(p["player"], p["play"]) for p in doc["players"] if p["position"] == "QB"]


def test_the_third_man_who_starts_now_is_on_the_page():
    doc = _doc(listed={"Michael Penix Jr.": {"team": "ATL", "status": "Ir"}})
    new = Q.add(doc, {"ATL": ["Michael Penix Jr.", "Daniel Jones", "Andy Dalton"]}, {}, _none)
    assert [r["player"] for r in new] == ["Daniel Jones"] and _names(doc) == [("Daniel Jones", 1.0)], _names(doc)
    row = doc["players"][0]
    assert row["ppr"] == row["expected"] == 13.16, "no start of his: what fill-ins usually score"
    assert row["game"] == {"date": "2027-01-03", "kickoff": "13:00", "home": "ATL", "away": "NO"}
    assert row["range"][0] < row["ppr"] < row["range"][1], "the page's own range for a quarterback"
    # Penix is above him on the chart, on injured reserve: he is not "first on the depth chart".
    why = row["reasons"][0]["why"]
    assert why.startswith("Expected to start this week. ") and "First on the depth chart" not in why, why


def test_his_own_starts_pull_the_number():
    """Twelve poor starts leave him well under the usual fill-in, and two good ones only a little over."""
    poor = {k: 12 * v * 0.5 for k, v in Q.USUAL.items()}
    good = {k: 2 * v * 1.5 for k, v in Q.USUAL.items()}
    usual = FW.points(Q.line(0, {}))
    low, high = FW.points(Q.line(12, poor)), FW.points(Q.line(2, good))
    assert abs(usual - 13.16) < 0.02
    assert abs(low - usual * (12 * 0.5 + Q.PULL) / (12 + Q.PULL)) < 0.05 and low < usual - 4, low
    assert usual < high < usual + 2.2, high


def test_a_doubtful_starter_has_his_backup_behind_him():
    doc = _doc([_qb("Geno Smith", "NYJ", 0.65, 12.6)], teams=("NYJ",))
    Q.add(doc, {"NYJ": ["Geno Smith", "Cade Klubnik"]}, {}, _none)
    assert _names(doc) == [("Geno Smith", 0.65), ("Cade Klubnik", 0.35)], _names(doc)
    back = next(p for p in doc["players"] if p["player"] == "Cade Klubnik")
    assert back["status"] == "Backup to Geno Smith" and abs(back["expected"] - back["ppr"] * 0.35) < 0.02
    assert back["play_source"] == "chance Geno Smith sits out"


def test_a_starter_ruled_out_hands_it_to_the_next_man_who_can_play():
    listed = {"One Man": {"team": "PIT", "status": "Out"}, "Two Man": {"team": "PIT", "status": "Doubtful"}}
    doc = _doc([_qb("One Man", "PIT", 0.0)], listed, ("PIT",))
    Q.add(doc, {"PIT": ["One Man", "Two Man", "Three Man"]}, {}, _none)
    assert ("Three Man", 1.0) in _names(doc) and "Two Man" not in dict(_names(doc)), _names(doc)


def test_the_builds_own_quarterback_watch_is_heard_before_the_chart():
    """engine/qbchange reads the reporters too: a man they name starts, though the chart still has another first."""
    doc = _doc(teams=("NYG",))
    Q.add(doc, {"NYG": ["Old First", "New Starter"]}, {"NYG": {"replacement": "New Starter"}}, _none)
    assert _names(doc) == [("New Starter", 1.0)], _names(doc)


def test_a_club_whose_quarterback_is_on_the_page_is_left_alone():
    doc = _doc([_qb("Josh Dobbs", "ATL")])
    before = [dict(p) for p in doc["players"]]
    assert Q.add(doc, {"ATL": ["Joshua Dobbs", "Andy Dalton"]}, {}, _none) == [] and doc["players"] == before
    # The same man under the chart's spelling is not a second one when he may not play, either.
    doc = _doc([_qb("Josh Dobbs", "ATL", 0.5)])
    Q.add(doc, {"ATL": ["Joshua Dobbs", "Andy Dalton"]}, {}, _none)
    assert _names(doc) == [("Josh Dobbs", 0.5), ("Andy Dalton", 0.5)], _names(doc)
    assert Q.add(_doc(), {}, {}, _none) == [], "no chart, nobody guessed"


def test_only_his_starts_count_and_the_chart_may_spell_him_its_own_way():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INT, period TEXT, player TEXT, market TEXT, value REAL)")
    def game(week, att, yds, td, season=2026):
        for m, v in (("pass_att", att), ("pass_yds", yds), ("pass_td", td)):
            c.execute("INSERT INTO player_game_logs VALUES ('nfl',?,?,?,?,?)",
                      (season, f"{season}-W{week:02d}", "Anthony Richardson", m, v))
    game(3, 4, 20, 0)                       # came in late: not a start
    game(10, 30, 240, 2)
    game(11, 15, 100, 1)
    game(9, 40, 400, 5, season=2025)        # last season's
    n, totals = Q.starts(c, 2026, "Anthony Richardson Sr.")
    assert n == 2 and totals["pass_yds"] == 340 and totals["pass_td"] == 3 and totals["rush_yds"] == 0, (n, totals)
    assert Q.starts(c, 2026, "Nobody Else") == (0, {k: 0 for k in Q.USUAL})


def test_the_chart_is_read_in_its_own_order():
    rows = [{"dt": "2026-12-28T07:01:06Z", "team": "PHI", "player_name": n, "pos_abb": p, "pos_rank": k}
            for n, p, k in (("Third", "QB", "3"), ("First", "QB", "1"), ("Second", "QB", "2"), ("A Back", "RB", "1"))]
    assert Q.order(rows, 17) == {"PHI": ["First", "Second", "Third"]}
    assert Q.order(None, 17) == {}


def _kicker(name, team, ppr, **more):
    return {"player": name, "team": team, "position": "K", "ppr": ppr, "expected": ppr, "play": 1.0, "status": "", **more}


def test_one_kicker_a_club_the_man_who_kicks_now():
    """29 December 2026: Kansas City's Harrison Butker and two men each for Washington and Atlanta, off the season's kicks."""
    doc = _doc([_kicker("Drew Stevens", "WAS", 7.6), _kicker("Riley Patterson", "WAS", 6.5), _kicker("Jake Bates", "DET", 7.3),
                _kicker("Harrison Butker", "KC", 6.4, play=0.5, expected=3.2, status="Questionable")],
               listed={"Out Man": {"team": "DET", "status": "Out"}}, teams=("WAS", "KC", "DET"))
    charts = {"WAS": ["Riley Patterson", "Drew Stevens"], "KC": ["Justin Tucker", "Harrison Butker"],
              "DET": ["Out Man", "Jake Bates"], "SEA": ["Nobody Here"]}
    assert Q.kick(doc, charts, lambda n: "photo of " + n) == [("KC", "Justin Tucker"), ("WAS", "Riley Patterson")]
    got = {p["team"]: p for p in doc["players"]}
    assert len(doc["players"]) == 3 and [got[t]["player"] for t in ("WAS", "KC", "DET")] == \
        ["Riley Patterson", "Justin Tucker", "Jake Bates"], doc["players"]
    assert (got["KC"]["expected"], got["KC"]["play"], got["KC"]["status"]) == (6.4, 1.0, ""), "the hurt man's listing is not his"
    assert got["KC"]["headshot"] == "photo of Justin Tucker" and got["WAS"]["ppr"] == 6.5
    before = [dict(p) for p in doc["players"]]
    assert Q.kick(doc, charts) == [] and doc["players"] == before, "right already: left alone"
    rows = [{"dt": "2026-12-28T07:01:06Z", "team": "KC", "player_name": n, "pos_abb": "PK", "pos_rank": k}
            for n, k in (("Harrison Butker", "2"), ("Justin Tucker", "1"))]
    assert Q.order(rows, 17, Q.KICKS) == {"KC": ["Justin Tucker", "Harrison Butker"]} and Q.order(rows, 17) == {}


def test_the_build_adds_them_before_the_week_is_published_and_no_pick_reads_them():
    hook = BUILD[BUILD.index("from engine import fantasyweek as _fw"):BUILD.index('_mem("fantasy week"')]
    assert hook.index("_fw.from_board(") < hook.index("_fqb.add(_fw_doc") < hook.index("_fw.publish("), "in that order"
    assert "scan_depth_rows, args.week), qb_changes" in hook
    assert "_fqb.kick(_fw_doc, _fqb.order(scan_depth_rows, args.week, _fqb.KICKS)" in hook
    engine = os.path.join(ROOT, "engine")
    for folder, _dirs, files in os.walk(engine):
        for f in files:
            if f.endswith(".py") and f != "fantasyqb.py":
                assert "fantasyqb" not in open(os.path.join(folder, f), encoding="utf-8").read(), f"{f} reads it"


def test_the_words_say_what_was_counted_and_no_more():
    """29 December 2026, off the game logs and the snap counts: Cade Klubnik threw 20 and 27 passes in two games he came
    into off the bench, and the page said "his 2 starts this season". And a man is first on the chart only when he is."""
    said = lambda n: Q._row("One Man", "ATL", GAME, n, {k: n * v for k, v in Q.USUAL.items()}, play=1.0, source="",      # noqa: E731
                            status="", why="W")["reasons"][0]["why"]
    assert "the 2 games he threw 15 passes or more in this season" in said(2) and "the one game he threw" in said(1), said(2)
    assert said(0).startswith("W. He has not thrown 15 passes in a game this season"), said(0)
    assert not [n for n in range(4) if "start" in said(n)], [said(n) for n in range(4)]
    chart, hurt = ["First Man", "Next Man"], {"First Man": {"team": "ATL", "status": "Out"}}
    for charts, listed, watch, want in ((chart, {}, {}, "First on the depth chart this week"),
                                        (chart, hurt, {}, "Expected to start this week"),
                                        (chart, {}, {"ATL": {"replacement": "Next Man"}}, "Expected to start this week")):
        doc = _doc(listed=listed)
        why = Q.add(doc, {"ATL": charts}, watch, _none)[0]["reasons"][0]["why"]
        assert why.startswith(want + ". "), (want, why)
    foot = {"player": "Old Foot", "team": "ATL", "position": "K", "ppr": 7.0, "expected": 7.0, "play": 1.0}
    for listed, want in (({}, "Kicks for the club now: first on its depth chart"),
                         ({"First Man": {"team": "ATL", "status": "Out"}}, "Kicks for the club now")):
        doc = _doc([foot], listed)
        Q.kick(doc, {"ATL": chart})
        assert doc["players"][0]["reasons"][0]["why"] == want, doc["players"][0]


if __name__ == "__main__":
    ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            ran += 1
    print(f"{ran} tests passed.")
