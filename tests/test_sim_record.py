"""The Sim Game's record (engine/simrecord): each game's last pregame simulation, graded against what happened.

Ethan, 2026-12-01: "we need to add in a record for the simulated games and record all that data too too see what we
get right and wrong and make sure our sims are learning too get better and more accurate".

Run directly: `python3 tests/test_sim_record.py`
"""
import gzip
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simrecord as R  # noqa: E402


def _sim(**kw):
    """A small pregame file: AWY at HOM, HOM by 3, total 44."""
    hist = [0] * 61
    hist[30 + 3] = 60      # home by 3 in 60 of 100 games
    hist[30 - 7] = 40      # away by 7 in 40
    doc = {
        "version": 2, "trials": 100, "away": "AWY", "home": "HOM", "spread": -3.0, "total": 44.0, "date": "2026-11-29",
        "points": {"away": 20.5, "home": 23.5}, "median": {"away": 20, "home": 23, "margin": 3, "total": 43},
        "p_home_win": 0.6, "p_home_cover": 0.5, "p_over": 0.45, "margin_sd": 13.0, "margin_hist": hist,
        "total_hist": [[39, 50], [42, 30], [45, 20]],
        "players": [
            {"i": 0, "name": "Hom Passer", "side": 1, "pos": "QB", "td": None,
             "lines": {"pass_yds": {"mean": 240.0, "p10": 180, "p50": 238, "p90": 300},
                       "pass_att": {"mean": 34.0, "p10": 27, "p50": 34, "p90": 41}}},
            {"i": 1, "name": "Hom Catcher Jr.", "side": 1, "pos": "WR", "td": 0.4,
             "lines": {"rec_yds": {"mean": 70.0, "p10": 30, "p50": 66, "p90": 115},
                       "receptions": {"mean": 5.5, "p10": 3, "p50": 5, "p90": 8}}},
            {"i": 2, "name": "Awy Runner", "side": 0, "pos": "RB", "td": 0.35,
             "lines": {"rush_yds": {"mean": 60.0, "p10": 25, "p50": 57, "p90": 98},
                       "rush_att": {"mean": 14.0, "p10": 9, "p50": 14, "p90": 19}}},
            {"i": 3, "name": "Awy Scratched", "side": 0, "pos": "WR", "td": 0.2,
             "lines": {"rec_yds": {"mean": 40.0, "p10": 10, "p50": 37, "p90": 75}}},
        ],
        "roster": [["Hom Passer", 1, "QB"], ["Hom Catcher Jr.", 1, "WR"], ["Awy Runner", 0, "RB"],
                   ["Awy Scratched", 0, "WR"], ["Awy Linebacker", 0, "LB"], ["Hom Safety", 1, "S"]],
        # [roster index, tackles, sacks, ints, passes defended]: each side's own defenders
        "defense": [[[4, 6.0, 0.2, 0.05, 0.3]], [[5, 5.0, 0.0, 0.1, 0.6]]],
        "props": [{"player": "Hom Catcher Jr", "market": "rec_yds", "side": "over", "line": 64.5, "hit_prob": 0.56,
                   "hit": 0.52, "push": 0.0},
                  {"player": "Awy Runner", "market": "rush_yds", "side": "under", "line": 59.5, "hit_prob": 0.55,
                   "hit": 0.51, "push": 0.0},
                  {"player": "Awy Scratched", "market": "anytime_td", "side": "over", "line": 0.5, "hit_prob": 0.2,
                   "hit": 0.2, "push": 0.0}],
        "parlays": [{"kind": "twos", "n": 1, "joint": 0.3, "hit": 0.28, "apart": 0.27,
                     "legs": [{"player": "Hom Catcher Jr.", "market": "receptions", "side": "over", "line": 5.5},
                              {"player": "Hom Passer", "market": "pass_yds", "side": "over", "line": 250.5}]},
                    {"kind": "twos", "n": 2, "joint": 0.3, "hit": 0.28, "apart": 0.27,
                     "legs": [{"player": "Hom Catcher Jr.", "market": "receptions", "side": "over", "line": 6.0},
                              {"player": "Awy Runner", "market": "rush_yds", "side": "over", "line": 50.5}]}],
        "replays": {"typical": {"plays": [[1] * 17] * 3}},
        "key": "k1", "kickoff": "13:00", "built_at": "2026-11-29T11:00:00",
    }
    doc.update(kw)
    return doc


#: What happened: HOM 27, AWY 20; each player's real line (the scratched receiver did not play).
LINES = {R.name_key("Hom Passer"): {"pass_yds": 262.0, "pass_att": 36.0, "pass_td": 2.0},
         R.name_key("Hom Catcher"): {"rec_yds": 81.0, "receptions": 6.0, "targets": 9.0, "rec_td": 1.0},
         R.name_key("Awy Runner"): {"rush_yds": 44.0, "rush_att": 15.0, "rush_td": 0.0},
         R.name_key("Awy Linebacker"): {"tackles_ast": 8.0},
         R.name_key("Hom Safety"): {"tackles_ast": 4.0}}


def test_where_the_final_fell_in_the_sim_s_own_spread():
    sim = _sim()
    # home by 7: past every simulated margin (home by 3 at most) -> 1.0; away by 7: half of those level, none below
    assert R.margin_pit(sim, 7) == 1.0
    assert R.margin_pit(sim, -7) == 0.2
    assert R.margin_pit(sim, 3) == round(0.4 + 0.3, 4)
    assert R.margin_pit({"margin_hist": []}, 3) is None
    # totals: three-point buckets, a bucket's games spread across it
    assert R.total_pit(sim, 38) == 0.0
    assert R.total_pit(sim, 48) == 1.0
    assert R.total_pit(sim, 42) == round(0.5 + 0.3 * 0.5 / 3, 4)


def test_a_pick_or_a_leg_is_graded_on_its_own_line_and_side():
    leg = {"player": "Hom Catcher Jr.", "market": "rec_yds", "side": "over", "line": 64.5}
    assert R.grade_leg(leg, LINES) == 1.0
    assert R.grade_leg(dict(leg, side="under"), LINES) == 0.0
    assert R.grade_leg(dict(leg, line=81.0), LINES) == 0.5
    # summed markets, touchdowns, a player who did not play, a market the logs do not carry
    assert R.grade_leg({"player": "Hom Catcher", "market": "anytime_td", "side": "over", "line": 0.5}, LINES) == 1.0
    assert R.grade_leg({"player": "Awy Runner", "market": "anytime_td", "side": "over"}, LINES) == 0.0
    assert R.grade_leg({"player": "Awy Runner", "market": "rush_rec_yds", "side": "over", "line": 40.5}, LINES) == 1.0
    assert R.grade_leg({"player": "Awy Scratched", "market": "rec_yds", "side": "over", "line": 9.5}, LINES) is None
    assert R.grade_leg({"player": "Hom Passer", "market": "longest_pass", "side": "over", "line": 9.5}, LINES) is None


def test_a_finished_game_is_graded_on_the_score_and_every_line():
    row = R.grade_game(_sim(), {"away": 20, "home": 27}, LINES, key="2026-11-29_AWY_HOM")
    assert row["final"] == {"away": 20, "home": 27} and row["winner"] is True
    assert row["brier"]["win"] == round(0.4 ** 2, 4)          # 60% on the home side, and the home side won
    assert row["brier"]["cover"] == 0.25                      # won by 7 on a 3-point spread: covered at 50%
    assert row["brier"]["over"] == round(0.55 ** 2, 4)        # 47 points: over, at 45%
    assert row["err"]["margin"] == -4.0 and row["err"]["total"] == -3.0
    assert row["err"]["typical_margin"] == -4 and row["err"]["typical_total"] == -4
    assert row["pit"]["margin"] == 1.0
    # every played player's lines, the scratched receiver left out
    got = {(p["name"], p["stat"]): p["actual"] for p in row["players"]}
    assert got == {("Hom Passer", "pass_yds"): 262.0, ("Hom Passer", "pass_att"): 36.0,
                   ("Hom Catcher Jr.", "rec_yds"): 81.0, ("Hom Catcher Jr.", "receptions"): 6.0,
                   ("Awy Runner", "rush_yds"): 44.0, ("Awy Runner", "rush_att"): 15.0}
    # the touchdown chances beside who scored (never the passer's own)
    assert sorted((t["name"], t["hit"]) for t in row["tds"]) == [("Awy Runner", 0.0), ("Hom Catcher Jr.", 1.0)]
    # the picks the file counted, graded; the scratched receiver's pick has no result
    assert [(p["player"], p["result"]) for p in row["props"]] == [("Hom Catcher Jr", 1.0), ("Awy Runner", 1.0)]
    # a parlay: both legs in -> won; a pushed leg drops out and the other decides it
    assert [t["result"] for t in row["parlays"]] == [1.0, 0.0]
    # each defender's expected tackles beside his real ones
    d = {x["name"]: x for x in row["defense"]}
    assert d["Awy Linebacker"]["actual"] == 8.0 and d["Hom Safety"]["actual"] == 4.0
    assert d["Hom Safety"]["expect"] > 0


def test_the_score_is_graded_before_the_box_score_lands():
    row = R.grade_game(_sim(), {"away": 20, "home": 20}, None)
    assert row["winner"] is None and row["brier"]["win"] == round(0.1 ** 2, 4)
    assert "players" not in row and "props" not in row


def test_the_roll_up_counts_what_the_sim_got_right():
    rows = [R.grade_game(_sim(), {"away": 20, "home": 27}, LINES),
            R.grade_game(_sim(), {"away": 24, "home": 17}, LINES)]
    s = R.summary(rows)
    assert s["games"] == 2 and s["winner"] == {"right": 1, "of": 2}
    assert s["brier"]["win"] == round((0.16 + 0.36) / 2, 4)
    assert s["pit"]["margin"]["n"] == 2 and sum(s["pit"]["margin"]["deciles"]) == 2
    # the players' 10th-90th bands: the passer's yards inside, the receiver's yards inside, the runner's inside
    assert s["players"]["pass_yds"]["inside"] == 1.0 and s["players"]["rush_yds"]["n"] == 2
    assert s["tds"]["n"] == 4 and s["props"]["n"] == 4 and s["parlays"]["n"] == 4
    assert s["defense"]["n"] == 4
    # the sims and our number scored on the same picks: both picks came in, in both games
    a, b = (0.52 - 1.0) ** 2, (0.51 - 1.0) ** 2
    assert s["props"]["scored"] == 4 and s["props"]["brier_sim"] == round((a + b + a + b) / 4, 4)
    a, b = (0.56 - 1.0) ** 2, (0.55 - 1.0) ** 2
    assert s["props"]["brier_ours"] == round((a + b + a + b) / 4, 4)
    # the posted tickets: the first won and the second lost in each game; the sims (28%), our chance (30%) and the
    # legs apart (27%) each scored on all four
    P = s["parlays"]
    assert P["scored"] == 4 and P["won"] == 0.5
    assert abs(P["brier_sim"] - (0.72 ** 2 + 0.28 ** 2) / 2) < 1e-4
    assert abs(P["brier_ours"] - (0.7 ** 2 + 0.3 ** 2) / 2) < 1e-4
    assert abs(P["brier_apart"] - (0.73 ** 2 + 0.27 ** 2) / 2) < 1e-4


def test_the_builder_s_linked_pairs_are_graded_on_whether_they_came_in_together():
    pairs = [{"a": {"player": "Hom Passer", "team": "HOM", "market": "pass_yds", "line": 250.5, "side": "over"},
              "b": {"player": "Hom Catcher Jr.", "team": "HOM", "market": "rec_yds", "line": 64.5, "side": "over"},
              "together": 0.4, "apart": 0.3},
             {"a": {"player": "Awy Runner", "team": "AWY", "market": "rush_yds", "line": 50.5, "side": "over"},
              "b": {"player": "Hom Passer", "team": "HOM", "market": "pass_yds", "line": 250.5, "side": "under"},
              "together": 0.3, "apart": 0.25},
             # a pushed leg (six catches on a line of six) and a player with no line: no result
             {"a": {"player": "Hom Catcher Jr.", "team": "HOM", "market": "receptions", "line": 6.0, "side": "over"},
              "b": {"player": "Hom Passer", "team": "HOM", "market": "pass_yds", "line": 250.5, "side": "over"},
              "together": 0.35, "apart": 0.3},
             {"a": {"player": "Nobody", "team": "HOM", "market": "rec_yds", "line": 10.5, "side": "over"},
              "b": {"player": "Hom Passer", "team": "HOM", "market": "pass_yds", "line": 250.5, "side": "over"},
              "together": 0.5, "apart": 0.4}]
    row = R.grade_game(_sim(pair_legs=pairs), {"away": 20, "home": 27}, LINES)
    assert [x["result"] for x in row["linked"]] == [1.0, 0.0]
    s = R.summary([row])["linked"]
    assert s["n"] == 2 and s["both"] == 0.5 and s["together"] == 0.35 and s["apart"] == 0.275
    assert s["brier_together"] == round((0.6 ** 2 + 0.3 ** 2) / 2, 4)
    assert s["brier_apart"] == round((0.7 ** 2 + 0.25 ** 2) / 2, 4)
    assert "pair_legs" in R.KEEP_KEYS, "the record keeps the pairs it grades"
    # graded on the score alone (no box score yet): nothing to say of the pairs
    assert "linked" not in R.grade_game(_sim(pair_legs=pairs), {"away": 20, "home": 27}, None)


def test_the_sims_and_our_number_are_scored_on_the_same_picks():
    """A pick our number never priced is counted among the picks but scored by neither side, so the two scores are
    always read on the same picks."""
    props = [{"player": "Hom Catcher Jr", "market": "rec_yds", "side": "over", "line": 64.5, "hit_prob": 0.56,
              "hit": 0.52, "push": 0.0},
             {"player": "Awy Runner", "market": "rush_yds", "side": "under", "line": 59.5, "hit_prob": None,
              "hit": 0.9, "push": 0.0}]
    tickets = [{"kind": "twos", "n": 1, "joint": None, "hit": 0.28, "apart": 0.27,
                "legs": [{"player": "Hom Catcher Jr.", "market": "receptions", "side": "over", "line": 5.5},
                         {"player": "Hom Passer", "market": "pass_yds", "side": "over", "line": 250.5}]},
               {"kind": "twos", "n": 2, "joint": 0.4, "hit": 0.35, "apart": 0.3,
                "legs": [{"player": "Hom Catcher Jr.", "market": "receptions", "side": "over", "line": 5.5},
                         {"player": "Hom Passer", "market": "pass_att", "side": "over", "line": 30.5}]}]
    s = R.summary([R.grade_game(_sim(props=props, parlays=tickets), {"away": 20, "home": 27}, LINES)])
    assert s["props"]["n"] == 2 and s["props"]["scored"] == 1
    assert s["props"]["brier_sim"] == round(0.48 ** 2, 4) and s["props"]["brier_ours"] == round(0.44 ** 2, 4)
    assert s["parlays"]["n"] == 2 and s["parlays"]["scored"] == 1
    assert s["parlays"]["brier_sim"] == round(0.65 ** 2, 4) and s["parlays"]["brier_ours"] == round(0.6 ** 2, 4)
    assert s["parlays"]["brier_apart"] == round(0.7 ** 2, 4)
    # stat by stat and side by side, on the same scored picks (the unpriced one is in neither)
    assert s["props"]["by_market"] == {"rec_yds": {"n": 1, "won": 1.0, "brier_sim": round(0.48 ** 2, 4),
                                                   "brier_ours": round(0.44 ** 2, 4)}}
    assert s["props"]["by_side"] == {"over": {"n": 1, "won": 1.0, "brier_sim": round(0.48 ** 2, 4),
                                              "brier_ours": round(0.44 ** 2, 4)}}


def test_a_finished_game_carries_our_picks_and_parlays_beside_the_sims():
    import datetime as dt
    row = R.grade_game(_sim(), {"away": 20, "home": 27}, LINES, key="2026-11-29_AWY_HOM")
    row["props"][0]["kind"] = "edge"
    keep = R.rows
    R.rows = lambda where, league="nfl": [row]
    try:
        g = R.record_doc("/nowhere", today=dt.date(2026, 12, 1))["games"][0]
        old = R.record_doc("/nowhere", today=dt.date(2026, 12, 10))["games"][0]
    finally:
        R.rows = keep
    # [player, market, side, line, ours, sims, result, kind]; the scratched receiver's pick has no result
    assert g["picks"] == [["Hom Catcher Jr", "rec_yds", "over", 64.5, 0.56, 0.52, 1.0, "edge"],
                          ["Awy Runner", "rush_yds", "under", 59.5, 0.55, 0.51, 1.0, None]]
    # [kind, n, ours, sims, apart, result]
    assert g["parlays"] == [["twos", 1, 0.3, 0.28, 0.27, 1.0], ["twos", 2, 0.3, 0.28, 0.27, 0.0]]
    assert "picks" not in old and "parlays" not in old, "only while the game's own page is kept"
    # a graded pick keeps its kind from the file
    sim = _sim()
    sim["props"][0]["kind"] = "edge"
    assert R.grade_game(sim, {"away": 20, "home": 27}, LINES)["props"][0]["kind"] == "edge"


def _db():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
              "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
              "wind REAL, extra TEXT, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    return c


def test_a_pregame_sim_it_cannot_keep_is_said_with_the_mark_the_bug_scan_reads():
    """9 December 2026, the December audit's section 3 (silent failures): save_pregame swallowed every failure and its
    callers never read the False, so a game the box could not keep left every read on the kept sims (the record, H13,
    H20, H21) one game short with nothing said. It still never raises; it says so, with the build log's warning mark,
    and the bug scan now reads the sim build's log."""
    import contextlib
    import io
    from engine import bugscan, simfightrecord as FR
    with tempfile.TemporaryDirectory() as d:
        blocker = os.path.join(d, "file")
        open(blocker, "w").write("x")                     # a file where the store's folder should go
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert R.save_pregame(blocker, _sim()) is False
            assert R.save_pregame(d, dict(_sim(), date="")) is False
            assert FR.save_pregame(blocker, {"date": "2026-12-06", "a": "Ann", "b": "Bea"}) is False
        said = out.getvalue()
        assert said.count("⚠️ simrecord:") == 3, said
        assert "nfl pregame sim for AWY at HOM (2026-11-29) was not kept" in said
        assert "no date or club to file it under" in said and "ufc pregame sim for Ann at Bea" in said
        with contextlib.redirect_stdout(io.StringIO()) as quiet:
            assert R.save_pregame(d, _sim())
        assert quiet.getvalue() == "", "a game kept says nothing"
    assert "simgame_build" in bugscan.BUILD_LOGS


def test_the_store_keeps_the_pregame_game_and_grades_it_once_the_final_is_in():
    import datetime as dt
    with tempfile.TemporaryDirectory() as d:
        sim = _sim()
        assert R.save_pregame(d, sim, {"home": "HOM"})
        p = R.path_for(d, "2026-11-29", "AWY", "HOM")
        doc = json.loads(gzip.open(p, "rt").read())
        assert "replays" not in doc["sim"] and doc["sim"]["players"] and doc["inputs"] == {"home": "HOM"}
        assert doc["graded"] is None
        # a name that could be anything but a game is never a path
        assert R.path_for(d, "../x", "AWY", "HOM") is None and R.path_for(d, "2026-11-29", "A/B", "HOM") is None
        today = dt.date(2026, 11, 30)
        c = _db()
        # no final yet
        assert R.grade_pass(c, d, today) == {"graded": 0, "players": 0, "waiting": 1}
        # the final lands (a football row may carry no date): graded on the score
        c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
                  "VALUES ('nfl', 2026, '13', 'HOM-13', 'HOM', 'AWY', 27, 20)")
        assert R.grade_pass(c, d, today)["graded"] == 1
        g = json.loads(gzip.open(p, "rt").read())["graded"]
        assert g["final"] == {"away": 20, "home": 27} and "players" not in g
        # nothing new: not graded again
        assert R.grade_pass(c, d, today)["graded"] == 0
        # the box score lands (provisional first): graded again with the players
        rows = [("nfl", 2026, "13", "HOM-13-box", "Hom Passer", "HOM", "AWY", "QB", 1, "pass_yds", 250.0),
                ("nfl", 2026, "13", "AWY-13-box", "Awy Runner", "AWY", "HOM", "RB", 0, "rush_yds", 44.0),
                # the box carries attempts and carries (others' lines here): 15 December 2026, a stat no line in the
                # game carries is not graded (test_a_stat_the_box_score_never_carries_is_not_a_zero)
                ("nfl", 2026, "13", "AWY-13-box", "Awy Thrower", "AWY", "HOM", "QB", 0, "pass_att", 31.0),
                ("nfl", 2026, "13", "HOM-13-box", "Hom Back", "HOM", "AWY", "RB", 1, "rush_att", 14.0)]
        c.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
        assert R.grade_pass(c, d, today) == {"graded": 1, "players": 1, "waiting": 0}
        g = json.loads(gzip.open(p, "rt").read())["graded"]
        # a played player's stat the box score files no row for is a zero (no carries, no attempts)
        assert {(x["name"], x["stat"]): x["actual"] for x in g["players"]} == {
            ("Hom Passer", "pass_yds"): 250.0, ("Hom Passer", "pass_att"): 0.0, ("Awy Runner", "rush_yds"): 44.0,
            ("Awy Runner", "rush_att"): 0.0}
        assert R.grade_pass(c, d, today)["graded"] == 0
        # the official rows win over the provisional ones when both are read
        c.execute("INSERT INTO player_game_logs VALUES ('nfl', 2026, '13', 'HOM-13', 'Hom Passer', 'HOM', 'AWY', 'QB', "
                  "1, 'pass_yds', 262.0)")
        assert R.lines_for(c, {"season": 2026, "period": "13"}, "HOM", "AWY") == {R.name_key("Hom Passer"):
                                                                                   {"pass_yds": 262.0}}
        # the page's record
        rec = R.record_doc(d)
        assert rec["summary"]["games"] == 1 and rec["games"][0]["final"] == {"away": 20, "home": 27}
        assert rec["games"][0]["inside"] == [2, 4]       # the passer's 250 and the runner's 44 inside their bands
        assert "players" not in rec["games"][0]
        # while the game's own page is kept (LINE_DAYS), each graded player's real line rides along beside his range
        lines = R.record_doc(d, today=dt.date(2026, 12, 2))["games"][0]["lines"]
        assert sorted(lines) == sorted([["Hom Passer", 1, "pass_yds", 180, 238, 300, 250],
                                        ["Hom Passer", 1, "pass_att", 27, 34, 41, 0],
                                        ["Awy Runner", 0, "rush_yds", 25, 57, 98, 44],
                                        ["Awy Runner", 0, "rush_att", 9, 14, 19, 0]]), lines
        assert "lines" not in R.record_doc(d, today=dt.date(2026, 12, 10))["games"][0]
        import simgame_build
        assert R.LINE_DAYS == simgame_build.KEEP_DAYS, "the lines last as long as the game's page"
        assert R._num(26.0) == 26 and isinstance(R._num(26.0), int) and R._num(18.25) == 18.2


def test_a_final_is_matched_on_its_clubs_and_its_day():
    c = _db()
    c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, date) "
              "VALUES ('nfl', 2026, '5', 'x', 'HOM', 'AWY', 10, 13, '2026-10-04')")
    assert R.final_for(c, {"home": "HOM", "away": "AWY", "date": "2026-11-29"}) is None
    c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, date) "
              "VALUES ('nfl', 2026, '13', 'y', 'HOM', 'AWY', 27, 20, '2026-11-30')")
    assert R.final_for(c, {"home": "HOM", "away": "AWY", "date": "2026-11-29"})["period"] == "13"
    # a January game is last season's
    c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, date) "
              "VALUES ('nfl', 2026, '18', 'z', 'HOM', 'AWY', 3, 6, '2027-01-03')")
    assert R.final_for(c, {"home": "HOM", "away": "AWY", "date": "2027-01-03"})["home"] == 3


def test_the_build_keeps_each_pregame_game_and_writes_the_record():
    build = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    # three record passes: a pass that played, a board with no priced games, and a night with no board at all
    # (tests/test_a_night_off_still_grades_last_nights_sims.py, 9 December 2026)
    assert build.count("SR.save_pregame(full_dir,") == 2 and build.count("rec = record_pass(full_dir, league)") == 3
    assert 'pregame = g["state"] in ("pre", "")' in build
    from engine import simgameboard as SB
    assert {"graded", "record"} <= set(SB.STATE_KEYS)
    assert not R.RECORD_NAME.startswith(SB.PREFIX)


def test_a_finished_game_s_page_lists_each_player_against_the_range():
    import shutil
    import subprocess
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    game = {"away": "AWY", "home": "HOM", "lines": [["Hom Passer", 1, "pass_yds", 180, 238, 300, 250],
                                                    ["Hom Passer", 1, "pass_att", 27, 34, 41, 0],
                                                    ["Awy Runner", 0, "rush_yds", 25, 57, 98, 120]]}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const G = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify({html: window.QBSim._test.gradedPlayersHTML(G),"
            " none: window.QBSim._test.gradedPlayersHTML({away: 'A', home: 'H'})}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(game), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    html = got["html"]
    assert got["none"] == "", "a game with no graded lines shows no table"
    assert "1 of 3" in html and "Passing yards" in html and "Rushing yards" in html and "Pass attempts" in html
    # the away side's players first, then the home side's; each mark says where the real line fell
    assert html.index("Awy Runner") < html.index("Hom Passer")
    assert html.count('class="sgr-hit"') == 1 and html.count('class="sgr-miss"') == 2
    assert "above the range" in html and "below the range" in html and "238 <small>(180–300)</small>" in html


def test_the_record_page_says_whether_the_sims_price_our_picks_better():
    import shutil
    import subprocess
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    rec = {"league": "nba", "games": [], "summary": {
        "games": 3, "winner": {"right": 2, "of": 3}, "abs_err": {"margin": 9.1, "total": 12.3},
        "props": {"n": 41, "scored": 40, "won": 0.6, "sim": 0.62, "ours": 0.64, "brier_sim": 0.231,
                  "brier_ours": 0.2364, "by_market": {
                      "reb": {"n": 12, "won": 0.5, "brier_sim": 0.241, "brier_ours": 0.2502},
                      "pts": {"n": 20, "won": 0.65, "brier_sim": 0.228, "brier_ours": 0.2201},
                      "fg3m": {"n": 4, "won": 0.75, "brier_sim": 0.2, "brier_ours": 0.21}}},
        "parlays": {"n": 12, "scored": 12, "won": 0.25, "sim": 0.21, "ours": 0.27, "apart": 0.18, "brier_sim": 0.181,
                    "brier_ours": 0.1902, "brier_apart": 0.1795},
        "linked": {"n": 30, "both": 0.4, "together": 0.37, "apart": 0.29, "brier_together": 0.24, "brier_apart": 0.25}}}
    bare = json.loads(json.dumps(rec))
    bare["summary"]["props"] = {"n": 5, "won": 0.6, "sim": 0.62}
    bare["summary"]["parlays"] = {"n": 2, "won": 0.5}
    bare["summary"].pop("linked")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const [R, B] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify({html: window.QBSim._test.recordHTML(R),"
            " bare: window.QBSim._test.recordHTML(B)}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps([rec, bare]), capture_output=True, text=True,
                             timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert "60%" in got["html"] and "the sims said 62%, our number 64%" in got["html"]
    assert "0.231 vs 0.236" in got["html"] and "on our 40 graded picks" in got["html"]
    assert "the sims ahead" in got["html"]
    # a roll-up without our number or the two scores says only what it has (never "our number 0%")
    assert "our number" not in got["bare"] and " vs " not in got["bare"] and "the sims said 62%)" in got["bare"]
    # our posted parlays: how many won beside the sims, our chance and the legs apart, and the three scores' order
    html = got["html"]
    assert "of our 12 posted parlays won (the sims said 21%, our chance 27%, the legs taken apart 18%)" in html
    assert "0.181 vs 0.190" in html and "on our 12 graded parlays" in html and "the legs apart ahead" in html
    assert "of our 2 posted parlays won</span>" in got["bare"]
    assert "our chance" not in got["bare"]
    # the builder's linked pairs: how often both came in, against what the sims and the legs apart said
    assert "of the builder’s 30 linked pairs came in together (the sims said 37%" in html
    assert "the legs apart 29%; the sims’ count closer)" in html and "linked pairs" not in got["bare"]
    # our picks stat by stat, the most picks first, a stat with fewer than five left out
    assert "Our picks stat by stat: the sims’ score against our" in html and "stat by stat" not in got["bare"]
    assert html.index("<b>Points</b>") < html.index("<b>Rebounds</b>") and "<b>Threes</b>" not in html
    assert "20 picks, 65% won · 0.228 vs 0.220, our number ahead" in html
    assert "12 picks, 50% won · 0.241 vs 0.250, the sims ahead" in html


def test_a_finished_game_s_page_lists_our_picks_and_parlays_against_the_sims():
    import shutil
    import subprocess
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    game = {"away": "AWY", "home": "HOM",
            "picks": [["Hom Catcher Jr", "rec_yds", "over", 64.5, 0.56, 0.52, 1.0, "edge"],
                      ["Awy Runner", "rush_yds", "under", 59.5, 0.55, 0.51, 0.0, None],
                      ["Awy Back", "anytime_td", "over", 0.5, 0.31, 0.29, 0.5, "likely"]],
            "parlays": [["twos", 1, 0.3, 0.28, 0.27, 1.0], ["scorers", 2, None, 0.12, 0.1, 0.0]]}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const G = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify({html: window.QBSim._test.gradedPicksHTML(G),"
            " none: window.QBSim._test.gradedPicksHTML({away: 'A', home: 'H'})}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(game), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    html = got["html"]
    assert got["none"] == "", "a game with no graded picks or parlays shows no table"
    assert "1 of 3 picks won · 1 of 2 parlays won" in html
    assert "Over 64.5 Rec Yds · Edge" in html and "Under 59.5 Rush Yds<" in html and "Anytime TD · Most likely" in html
    assert "Two-leg parlay 1" in html and "Touchdown pair 2" in html
    # each row: our chance, the sims' share, and how it went (won, lost, pushed); no chance of ours reads "—"
    assert "<td class=\"num\">56%</td><td class=\"num\">52%</td>" in html
    assert html.count('title="won"') == 2 and html.count('title="lost"') == 2 and html.count('title="pushed"') == 1
    assert "<td class=\"num\">—</td><td class=\"num\">12%</td>" in html


def test_the_heartbeat_carries_the_record_s_headline_scores():
    from engine import simgameboard as SB
    assert R.scores({}) == {} and R.scores({"games": 0}) == {} and R.scores(None) == {}
    s = {"games": 3, "props": {"n": 41, "scored": 40, "brier_sim": 0.231, "brier_ours": 0.2364},
         "parlays": {"n": 12, "scored": 12, "brier_sim": 0.181, "brier_ours": 0.1902, "brier_apart": 0.1795},
         "linked": {"n": 30, "both": 0.4, "brier_together": 0.24, "brier_apart": 0.25}}
    assert R.scores(s) == {"games": 3, "props": [40, 0.231, 0.2364], "parlays": [12, 0.181, 0.1902, 0.1795],
                           "linked": [30, 0.24, 0.25]}, R.scores(s)
    # a roll-up without both scores says only how many games it graded
    assert R.scores({"games": 2, "props": {"n": 5, "won": 0.6}}) == {"games": 2}
    assert "score" in SB.STATE_KEYS
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    # noted by all three record passes: a pass that played, no priced games, and no board at all (9 December 2026)
    assert src.count('score=rec.get("score")') == 3 and 'counts["score"] = SR.scores(doc["summary"])' in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
