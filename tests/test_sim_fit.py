"""The Sim Game learns from its record (engine/simfit; simgame_build.record_pass learns, the next pass's games are
played with what it learned; engine/simrecord keeps the stretch each sim was shown with; js/simgame.js says it).

Ethan, 2026-12-01: "we need to add in a record for the simulated games and record all that dtat too too see what we
get right and wrong and make sure our sims are learning too get better and more accurate".

What is held here:
  * where a real line fell in its simulated range, read on the range as the engine played it (before any stretch);
  * the stretch eight lines in ten inside need, read off many lines, and how far a few lines move it (nothing below
    MIN_N, pulled toward no change by SHRINK, inside BOUNDS, in STEPs);
  * a league's fit reads only its own stats and only its current engine's games, composes with the stretch its games
    were shown with, and reports the game's own width (never applied);
  * the stretch moves no median and no score: an engine played with it picks and replays the very same games, and
    only the ranges and what is counted on them widen; every engine stretches after its replays, before its players;
  * the record keeps the stretch each sim was shown with; the build learns after each record pass, keys the next
    games on what it learned, and skips an older engine's fit;
  * the Sim record page says what the sims learned.

Run directly: `python3 tests/test_sim_fit.py`
"""
import gzip
import json
import random
import shutil
import subprocess
import sys
import tempfile
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simfit as SF  # noqa: E402
from engine import simrecord as REC  # noqa: E402


def test_where_a_line_fell_in_its_range():
    z90 = SF.Z90
    assert SF.z_of(10, 20, 40, 40) == z90 and SF.z_of(10, 20, 40, 10) == -z90 and SF.z_of(10, 20, 40, 20) == 0.0
    # each side of the median in its own half-width (a range is seldom even about its middle)
    assert abs(SF.z_of(10, 20, 40, 30) - z90 / 2) < 1e-12 and abs(SF.z_of(10, 20, 40, 15) + z90 / 2) < 1e-12
    # read on the range as the engine played it: shown 1.25 times as wide, its half-width was 16, not 20
    assert abs(SF.z_of(10, 20, 45, 45, 1.25) - 25 / 20 * z90) < 1e-12
    assert SF.z_of(20, 20, 30, 19) is None, "no range on that side: no read"
    assert SF.z_of(0, 0, 0, 0) is None and SF.z_of(20, 20, 20, 21) is None, "a range of one number says nothing"
    assert SF.z_of(0, 0, 3, 0) == 0.0, "a line at a floor of zero is inside its range"
    assert SF.z_of(None, 20, 30, 25) is None
    assert SF.z_of(10, 20, 30, 25, 0) == SF.z_of(10, 20, 30, 25), "no stretch given is none applied"


def _rows(n_games, true_w, shown_w=1.0, stat="pts", version=1, seed=3, players=10):
    """Graded rows whose real lines spread ``true_w`` times as wide as the engine's own ranges, each range shown
    ``shown_w`` times its own width."""
    rng = random.Random(seed)
    rows = []
    for g in range(n_games):
        ps = []
        for k in range(players):
            mid, sd = 10.0 + k, 3.0 + 0.2 * k
            actual = rng.gauss(mid, sd * true_w)
            ps.append({"name": f"P{k}", "stat": stat, "p10": mid - SF.Z90 * sd * shown_w, "p50": mid,
                       "p90": mid + SF.Z90 * sd * shown_w, "mean": mid, "actual": actual})
        rows.append({"version": version, "players": ps, "fit": {stat: shown_w} if shown_w != 1.0 else {},
                     "pit": {"margin": min(0.999, max(0.001, rng.random())), "total": rng.random()}})
    return rows


def test_the_stretch_eight_in_ten_need():
    for true_w in (0.85, 1.0, 1.2):
        zs = [SF.z_of(p["p10"], p["p50"], p["p90"], p["actual"]) for r in _rows(800, true_w) for p in r["players"]]
        assert abs(SF.raw_width(zs) - true_w) < 0.04, (true_w, SF.raw_width(zs))
    assert SF.raw_width([]) is None


def test_a_few_lines_move_nothing_and_many_move_a_step_at_a_time():
    assert SF.shrunk(1.3, SF.MIN_N - 1) == 1.0 and SF.shrunk(None, 10_000) == 1.0
    w = SF.shrunk(1.3, 400)
    assert w == round(round((1 + 0.3 * 400 / (400 + SF.SHRINK)) / SF.STEP) * SF.STEP, 4) and 1.0 < w < 1.3
    assert abs(w / SF.STEP - round(w / SF.STEP)) < 1e-9, "in steps"
    assert SF.shrunk(3.0, 10 ** 7) == SF.BOUNDS[1] and SF.shrunk(0.2, 10 ** 7) == SF.BOUNDS[0]
    assert SF.shrunk(1.01, 10 ** 7) == 1.0, "a hair's change is no step"



def test_a_stat_no_price_reads_goes_as_far_as_its_record_asks():
    """Hockey's ice time (8 December 2026): 1,332 real lines, 54% outside the range at the 1.25 cap. No price reads
    it, so its width may go to SHOWN_BOUNDS; every priced stat keeps BOUNDS."""
    assert SF.SHOWN_ONLY == frozenset({"toi"}) and SF.SHOWN_BOUNDS == (0.85, 2.5) and SF.BOUNDS == (0.85, 1.25)
    assert SF.bounds_of("toi") == SF.SHOWN_BOUNDS
    for st in ("sog", "saves", "shots_against", "blocks", "pts", "min", "rec_yds", "outs"):
        assert SF.bounds_of(st) == SF.BOUNDS, st
    # the default is the priced stats' bounds: nothing that passes no bounds moves further than it did
    assert SF.shrunk(3.0, 10 ** 7) == SF.BOUNDS[1]
    assert SF.shrunk(3.0, 10 ** 7, bounds=SF.SHOWN_BOUNDS) == SF.SHOWN_BOUNDS[1]
    # a record like the heartbeat's: hockey's ice time spread about twice its range's own width
    fit = SF.fit_league(_rows(140, 2.1, stat="toi", players=10), "nhl", version=1)
    st = fit["stats"]["toi"]
    assert st["n"] == 1400 and abs(st["raw"] - 2.1) < 0.12, st
    assert 1.75 <= st["width"] <= 2.0 and st["width"] > SF.BOUNDS[1], st
    assert abs(st["width"] / SF.STEP - round(st["width"] / SF.STEP)) < 1e-9, "in steps"
    # the same record on a priced stat stops at the cap
    fit = SF.fit_league(_rows(140, 2.1, stat="sog", players=10), "nhl", version=1)
    assert fit["stats"]["sog"]["width"] == SF.BOUNDS[1], fit["stats"]["sog"]
    # and the stretch moves no median: a line's middle stays, its tails go out
    arr = array("h", [900, 1000, 1100, 1200, 1300])
    SF.widen({("P", 0): arr}, ("toi",), {"toi": 2.0})
    assert list(arr) == [700, 900, 1100, 1300, 1500]


def test_basketballs_starters_and_bench_are_read_apart_and_reported_never_applied():
    """College basketball's graded lines ran over their ranges (8 December 2026): the fit reads starters (half the
    game or more by the minutes the sims gave them) and the bench apart, with the middle of each group's misses."""
    rows = _rows(60, 1.0, stat="min", players=10)
    for r in rows:
        for k, p in enumerate(r["players"]):
            p["target_min"] = 32.0 if k < 5 else 12.0
            if k < 5:
                p["actual"] += 2.0                      # the starters play two minutes more than the sims say
    fit = SF.fit_league(rows, "cbb", version=1)
    ro = fit["roles"]["min"]
    assert set(ro) == {"starter", "bench"} and ro["starter"][0] == ro["bench"][0] == 300, ro
    assert 1.6 < ro["starter"][3] < 2.4 and abs(ro["bench"][3]) < 0.5, ro
    assert ro["starter"][2] > ro["starter"][1], "the starters run over the range"
    assert SF.note(fit)["roles"] == fit["roles"]
    assert SF.widths(fit) == SF.widths({k: v for k, v in fit.items() if k != "roles"}), "reported, never applied"
    # the NBA's half a game is 24 minutes, college's 20; football and hockey have no roles
    assert SF.GAME_MINUTES == {"nba": 48.0, "wnba": 40.0, "cbb": 40.0}
    for r in rows:
        for p in r["players"]:
            p["target_min"] = 22.0
    assert set(SF.fit_league(rows, "cbb", version=1)["roles"]["min"]) == {"starter"}
    assert set(SF.fit_league(rows, "nba", version=1)["roles"]["min"]) == {"bench"}
    assert "roles" not in SF.fit_league(_rows(60, 1.0, stat="sog"), "nhl", version=1)
    assert "roles" not in SF.note(SF.fit_league(_rows(60, 1.0, stat="sog"), "nhl", version=1))
    # rows from before the record carried the minutes are left out of the split
    old = _rows(10, 1.0, stat="pts")
    assert "roles" not in SF.fit_league(old, "cbb", version=1)


def test_the_record_keeps_the_minutes_each_man_was_given():
    sim = {"league": "cbb", "players": [
        {"name": "A Starter", "side": "home", "pos": "G", "target_min": 33.5,
         "lines": {"min": {"p10": 28, "p50": 33, "p90": 37, "mean": 32.8}, "pts": {"p10": 9, "p50": 15, "p90": 22}}},
        {"name": "No Minutes", "side": "away", "pos": "F",
         "lines": {"pts": {"p10": 2, "p50": 6, "p90": 11}}}]}
    lines = {REC.name_key("A Starter"): {"min": 36, "pts": 18}, REC.name_key("No Minutes"): {"pts": 4}}
    rows, _tds = REC.grade_players(sim, lines)
    by = {(r["name"], r["stat"]): r for r in rows}
    assert by[("A Starter", "min")]["target_min"] == 33.5 and by[("A Starter", "pts")]["target_min"] == 33.5
    assert "target_min" not in by[("No Minutes", "pts")]

def test_a_goalie_the_sims_did_not_start_is_not_graded_on_his_lines():
    """A backup plays a sim game only when the starter is pulled: his range is a reliever's, and a real night in
    relief (or a start the sims did not expect) read far over it, widening every starter's saves at 150 lines
    (engine/simrecord GOALIE_STARTS_MIN, simfit; 8 December 2026). A pulled starter is still graded: a book's saves
    bet on him stands."""
    sim = {"league": "nhl", "players": [
        {"name": "Starter", "side": "home", "pos": "G", "starts": 0.97,
         "lines": {"saves": {"p10": 19, "p50": 25, "p90": 31}, "toi": {"p10": 60, "p50": 60, "p90": 60}}},
        {"name": "Backup", "side": "home", "pos": "G", "starts": 0.04,
         "lines": {"saves": {"p10": 0, "p50": 0, "p90": 0}, "toi": {"p10": 0, "p50": 0, "p90": 0}}},
        {"name": "Skater", "side": "home", "pos": "C", "lines": {"sog": {"p10": 1, "p50": 3, "p90": 5}}}]}
    lines = {REC.name_key("Starter"): {"saves": 14, "toi": 38}, REC.name_key("Backup"): {"saves": 9, "toi": 22},
             REC.name_key("Skater"): {"sog": 4}}
    rows, _tds = REC.grade_players(sim, lines)
    assert sorted({r["name"] for r in rows}) == ["Skater", "Starter"], rows
    assert REC.GOALIE_STARTS_MIN == 0.5
    # rows graded before it: the fit leaves out a goalie whose median game is one he sat
    old = [{"version": 3, "fit": {}, "players": [
        {"name": "Backup", "pos": "G", "stat": "saves", "p10": 0, "p50": 0, "p90": 0, "actual": 9.0},
        {"name": "Starter", "pos": "G", "stat": "saves", "p10": 19, "p50": 25, "p90": 31, "actual": 26.0}]}]
    fit = SF.fit_league(old, "nhl", 3)
    assert fit["stats"]["saves"]["n"] == 1 and fit["stats"]["saves"]["above"] == 0.0, fit["stats"]["saves"]


def test_the_minutes_the_sims_gave_men_who_sat_are_counted_by_side():
    """The graded lines are the men who played: minutes the sims spread to a man who sat run every graded line
    low, so the record counts them by side and the fit reports them a team-game (8 December 2026)."""
    sim = {"league": "cbb", "players": [
        {"name": "Starter", "side": "home", "lines": {"min": {"p10": 28, "p50": 33, "p90": 37, "mean": 32.8}}},
        {"name": "Walk On", "side": "home", "lines": {"min": {"p10": 0, "p50": 3, "p90": 7, "mean": 3.4}}},
        {"name": "Sat Out", "side": "home", "lines": {"min": {"p10": 1, "p50": 5, "p90": 9}}},
        {"name": "Guard", "side": "away", "lines": {"min": {"p10": 25, "p50": 30, "p90": 35, "mean": 30.1}}},
        {"name": "Kicker", "side": "away", "lines": {"pass_yds": {"p10": 0, "p50": 0, "p90": 0}}}]}
    lines = {REC.name_key("Starter"): {"min": 36}, REC.name_key("Guard"): {"min": 31}}
    assert REC.unplayed_minutes(sim, lines) == {"home": [2, 8.4], "away": [0, 0.0]}
    row = REC.grade_game(dict(sim, spread=-3.0, total=140.0), {"away": 60, "home": 70}, lines)
    assert row["unplayed"] == {"home": [2, 8.4], "away": [0, 0.0]}
    assert "unplayed" not in REC.grade_game(dict(sim, players=sim["players"][-1:]), {"away": 1, "home": 2},
                                            {REC.name_key("Kicker"): {"pass_yds": 0}}), "no minutes, no count"
    rows = _rows(4, 1.0, stat="min")
    for r, gone in zip(rows, ({"home": [2, 8.4], "away": [0, 0.0]}, {"home": [1, 2.0], "away": [1, 6.0]})):
        r["unplayed"] = gone
    fit = SF.fit_league(rows, "cbb", version=1)
    assert fit["unplayed"] == [4, 1.0, 4.1] and SF.note(fit)["unplayed"] == [4, 1.0, 4.1]
    assert SF.widths(fit) == SF.widths({k: v for k, v in fit.items() if k != "unplayed"}), "reported, never applied"
    assert "unplayed" not in SF.fit_league(_rows(4, 1.0, stat="min"), "cbb", version=1)
    # a right sim gives such men minutes too: where the sims kept who gets on, his minutes times the share he sits out
    for i, p in enumerate(sim["players"]):
        p["i"] = i
    kept = dict(sim, on_floor={"1": [0.6, {"min": [5.7, 2.0]}], "2": [0.7, {"min": [7.0, 2.0]}]})
    assert REC.unplayed_minutes(kept, lines) == {"home": [2, 8.4, 2.9], "away": [0, 0.0, 0.0]}
    rows[0]["unplayed"] = {"home": [2, 8.4, 2.9], "away": [0, 0.0, 0.5]}
    fit = SF.fit_league(rows, "cbb", version=1)
    assert fit["unplayed"] == [4, 1.0, 4.1, 1.7] and SF.note(fit)["unplayed"] == [4, 1.0, 4.1, 1.7], fit["unplayed"]


def test_a_league_s_fit_reads_its_own_stats_and_its_current_engine():
    rows = _rows(80, 1.2, version=2) + _rows(80, 0.8, version=1, seed=9)
    rows[0]["players"].append({"name": "X", "stat": "pass_yds", "p10": 100, "p50": 200, "p90": 300, "actual": 900})
    fit = SF.fit_league(rows, "nba", version=2)
    assert fit["games"] == 80 and set(fit["stats"]) == {"pts"}, "basketball's stats, the current engine's games"
    st = fit["stats"]["pts"]
    assert st["n"] == 800 and abs(st["raw"] - 1.2) < 0.05 and 1.0 < st["width"] <= 1.2
    assert st["inside"] < 0.75, "shown too narrow: fewer than eight in ten inside"
    # the misses' sides: these lines spread both ways about their middles, so each side gets about half the misses
    assert abs(st["inside"] + st["below"] + st["above"] - 1.0) < 1e-3 and st["below"] > 0.05 and st["above"] > 0.05
    # composes: games already shown 1.2 times as wide, the lines as wide as that, keep asking for 1.2
    shown = SF.fit_league(_rows(80, 1.2, shown_w=1.2, version=2), "nba", version=2)["stats"]["pts"]
    assert abs(shown["raw"] - 1.2) < 0.05 and abs(shown["inside"] - 0.8) < 0.04
    # the game's own width read and reported (never in the widths applied)
    assert set(fit["game"]) == {"margin", "total"} and fit["game"]["margin"]["n"] == 80
    assert SF.widths(fit) == {"pts": st["width"]} and "margin" not in SF.widths(fit)
    assert SF.fit_league(rows, "ufc", version=2)["stats"] == {}, "the UFC learns on its own record"
    assert SF.stats_for("wnba") == SF.stats_for("nba") == ("min", "pts", "reb", "ast")
    assert SF.stats_for("cfb") == SF.STATS["football"] and SF.stats_for("mlb") == SF.STATS["baseball"]
    assert SF.key({}) == "" and SF.key({"reb": 1.1, "pts": 0.95}) == "pts=0.95,reb=1.1"


def test_the_stretch_moves_no_median_and_only_the_learned_stats():
    rng = random.Random(1)
    a = array("h", sorted(rng.randint(20, 60) for _ in range(5001)))
    b = array("h", list(a))
    keep = array("h", list(a))
    lines = {(0, 1): a, (0, 2): b}
    done = SF.widen(lines, ("min", "pts", "reb"), {"pts": 1.5})
    assert done == 1 and list(b) == list(keep), "only the learned stat"
    xs = sorted(a)
    q = lambda v, p: v[int(p * (len(v) - 1))]  # noqa: E731
    assert q(xs, 0.5) == q(sorted(keep), 0.5), "the median does not move"
    assert abs((q(xs, 0.9) - q(xs, 0.1)) - 1.5 * (q(sorted(keep), 0.9) - q(sorted(keep), 0.1))) <= 2
    low = array("h", [0, 1, 2, 3, 30, 31, 32])
    SF.widen({(0, 1): low}, ("min", "pts"), {"pts": 1.25})
    assert low[0] == 0 and min(low) >= 0 and low[3] == 3, "never below zero, the median where it was"
    assert SF.widen(lines, ("min", "pts"), {}) == 0 and SF.widen(lines, ("min", "pts"), None) == 0


def test_an_engine_plays_the_same_games_and_widens_only_the_ranges():
    from engine import simcourt as C
    sys.path.insert(0, str(ROOT / "tests"))
    import test_sim_wnba as W
    plain = C.run(W._inputs(), trials=800, date="2026-07-06", cal_trials=200)
    wide = C.run(W._inputs(), trials=800, date="2026-07-06", cal_trials=200, fit={"pts": 1.3})
    assert plain["fit"] == {} and wide["fit"] == {"pts": 1.3}
    assert wide["replays"]["typical"]["plays"] == plain["replays"]["typical"]["plays"], "the games shown are the same"
    assert (wide["p_home_win"], wide["points"]) == (plain["p_home_win"], plain["points"]), "no score moves"
    got = 0
    for pw, pp in zip(wide["players"], plain["players"]):
        a, b = pw["lines"].get("pts"), pp["lines"].get("pts")
        if not a or not b or b["p90"] - b["p10"] < 4:
            continue
        assert abs(a["p50"] - b["p50"]) <= 1, (pw["name"], a, b)
        assert (a["p90"] - a["p10"]) > (b["p90"] - b["p10"]), (pw["name"], a, b)
        assert pw["lines"]["reb"] == pp["lines"]["reb"], "a stat not learned is untouched"
        got += 1
    assert got >= 8


def test_every_engine_stretches_after_its_replays_and_before_its_players():
    for name in ("simgame", "simcourt", "simrink", "simdiamond"):
        src = (ROOT / "engine" / f"{name}.py").read_text()
        assert "from . import simfit as SFIT" in src, name
        pay = src[src.index("def payload(match: Match, runs: Runs, base: int, fit=None) -> dict:"):]
        pay = pay[:pay.index("\ndef ")] if "\ndef " in pay else pay
        at = pay.index("SFIT.widen(runs.lines, STAT_NAMES, fit)")
        assert pay.rindex("replay(match, base, i") < at < pay.index("players = []"), name
        run = src[src.index("\ndef run("):]
        run = run[:run.index("\ndef ", 1)] if "\ndef " in run[1:] else run
        assert "fit=None" in run and "out = payload(match, runs, base, fit)" in run, name
        assert 'out["fit"] = dict(fit or {})' in run, name
        assert run.index("payload(match, runs, base, fit)") < run.index("prop_shares(") if "prop_shares(" in run \
            else True, name


def test_the_record_keeps_the_stretch_each_sim_was_shown_with():
    assert "fit" in REC.KEEP_KEYS
    sim = {"date": "2026-12-06", "home": "HOM", "away": "AWY", "spread": -3.5, "total": 160.5, "p_home_win": 0.6,
           "points": {"home": 82, "away": 79}, "median": {}, "fit": {"pts": 1.1}}
    row = REC.grade_game(sim, {"away": 75, "home": 80})
    assert row["fit"] == {"pts": 1.1}
    assert REC.grade_game(dict(sim, fit=None), {"away": 75, "home": 80})["fit"] == {}


def test_the_build_learns_after_its_record_pass_and_keys_the_next_games_on_it():
    import simgame_build as B
    from engine import simcourt as C, simgameboard as SB
    build = (ROOT / "simgame_build.py").read_text()
    # every engine's games played with it, and the NFL's if-he-sits versions too (simgameboard.sits_inputs)
    assert "fit=learned" in build and build.count("fit=learned") == 5, "every engine's games played with it"
    assert "S.run(s_inputs, trials=trials, date=g[\"date\"], props=SB.game_props(board, g), fit=learned)" in build
    assert '"-fit:" + SF.key(learned) if learned else ""' in build, "a game is keyed on what it is played with"
    # the league's own engine version (basketball's NBA plays its own:
    # tests/test_basketball_sims_pass_like_a_real_night)
    assert 'learned_fit.get("version") == ver' in build and "ver = engine_version(league)" in build, \
        "an older engine's fit is never applied"
    assert B.engine_version("wnba") == C.VERSION and B.engine_version("nfl") is not None
    with tempfile.TemporaryDirectory() as d:
        saved = SF.DIR
        SF.DIR = d
        try:
            full = Path(d) / "built"
            base = full / REC.DIR / "nba"
            base.mkdir(parents=True)
            for i, r in enumerate(_rows(60, 1.25, version=C.league_version("nba"))):
                r.update({"date": f"2026-11-{1 + i % 28:02d}", "away": "AWY", "home": f"H{i}", "final": {"away": 1,
                          "home": 2}, "winner": True, "brier": {}, "err": {}})
                with gzip.open(base / f"2026-11-01_AWY_H{i}.json.gz", "wt") as fh:
                    json.dump({"graded": r}, fh)
            import engine.db as D
            real = D.connect
            D.connect = lambda path=None: real(str(Path(d) / "empty.db"))
            try:
                counts = B.record_pass(full, "nba")
            finally:
                D.connect = real
            assert counts.get("record") == 60, counts
            fit = SF.load("nba")
            assert fit["version"] == C.league_version("nba") and fit["stats"]["pts"]["n"] == 600 \
                and fit["stats"]["pts"]["width"] > 1
            doc = json.loads((full / REC.record_name("nba")).read_text())
            assert doc["learned"]["stats"]["pts"]["width"] == fit["stats"]["pts"]["width"]
            assert doc["learned"]["min_n"] == SF.MIN_N and "margin" in doc["learned"]["game"]
            # the heartbeat's note: the games and lines read and each width off 1, beside the pass's other counts
            assert counts["learned"] == SF.note(fit) and counts["learned"]["games"] == 60, counts
            assert counts["learned"]["lines"] >= 600
            assert counts["learned"]["widths"]["pts"] == fit["stats"]["pts"]["width"]
            # and each stat's misses by side: [lines, under the range, over it]
            tails = counts["learned"]["tails"]["pts"]
            assert tails == [600, fit["stats"]["pts"]["below"], fit["stats"]["pts"]["above"]], tails
            assert doc["learned"]["stats"]["pts"]["below"] == fit["stats"]["pts"]["below"]
            # noted by all three record passes: a pass that played, no priced games, and no board at all (9 December 2026)
            assert "learned" in SB.STATE_KEYS and build.count('learned=rec.get("learned")') == 3
            assert SF.note({}) == {} and SF.note(None) == {}
        finally:
            SF.DIR = saved


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_the_record_page_says_what_the_sims_learned():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    learned = {"games": 60, "min_n": 150, "stats": {"pts": {"n": 600, "inside": 0.7, "below": 0.08, "above": 0.22,
                                                            "width": 1.1},
                                                    "reb": {"n": 600, "inside": 0.86, "width": 0.95},
                                                    "ast": {"n": 90, "inside": 0.8, "width": 1.0},
                                                    "min": {"n": 600, "inside": 0.8, "width": 1.0}}}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const L = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify({html: window.QBSim._test.learnedHTML(L),"
            " none: window.QBSim._test.learnedHTML({stats: {}})}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog)
        r = subprocess.run([node, str(pf)], input=json.dumps(learned), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    html = got["html"]
    assert "What the sims learned" in html and got["none"] == ""
    assert "Points" in html and "70% of real lines inside the range" in html and "ranges 10% wider from here" in html
    # the misses' sides where the fit says them, and nothing where it does not
    assert "(8 in 10 is right; 8% under it, 22% over it)" in html and html.count("under it") == 1
    assert "ranges 5% narrower from here" in html and "still learning (90 of 150 lines in)" in html
    assert "ranges right as they are" in html


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            import traceback
            failed += 1
            print(f"FAIL  {fn.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{len(fns) - failed} tests passed." if not failed else f"{failed} test(s) failed.")
    sys.exit(1 if failed else 0)
