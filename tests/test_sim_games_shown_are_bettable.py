"""Every Sim Game's kinds show a score a book lists (engine/simgame.tail_cut, in every league's engine).

Ethan, 2026-12-02: "make sure you do our fix on the final scores for every single simulation, for every sport and
every variation of simulation we have for the typical game and defensive battle ... some of the final scores I'm not
even able to bet, as in they're locked, as in they probably won't happen".

A tail kind's game was the middle of its tail, about 1.6 spreads from the median: one game in twenty, past the
alternate lines books list (on the test games the NBA's 261 and 197 on a 228.5 total, football's 69 and 25 on a 46.5,
baseball's 16 and 3 runs on an 8.5). The engines' own spreads are the real games' (football's totals 13.3 about the
line against the 2015-2025 closes' 13.2), so the fault was the game chosen, not the games played. What is held here:
  * a tail kind is the outer fifth of the games, never short of its word's own reach (a goal fest's 8 goals), and its
    game sits where about a sixth of the games still reach (`tail_cut`), whole goals and runs landing on the side a
    fifth reach;
  * in every league's engine every shown game of a tail kind is one at least a tenth of the games reach on its side
    (a line books list), inside its kind, and the file carries the kind's cut; where the word itself sets the cut
    (hockey's 4-goal blowout on a near pick'em is one game in twelve), the game shown is the word's own reach, the
    likeliest game the word allows;
  * the page says each tail kind's cut ("249 or more points"), and a file played before it keeps its words;
  * every kept file is played once more from the same seeds (SHOWN_KEY), the engines' VERSIONs untouched, so the
    learned ranges and the record stand.

Run directly: `python3 tests/test_sim_games_shown_are_bettable.py`
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

#: a shown tail game no fewer of the games reach on its side than this: an alternate line books list (WORDED where the
#: kind's own word sets its cut)
LISTED = 0.10
WORDED = 0.05
UP = {"shootout", "goalfest", "slugfest"}
DOWN = {"defense", "grinder", "duel"}


def _sim():
    from engine import simgame as S
    return S


def test_a_smooth_spread_cuts_at_the_fifth_and_shows_the_sixth():
    S = _sim()
    rng = random.Random(7)
    xs = sorted(round(rng.gauss(228.0, 19.0)) for _ in range(10000))
    n = len(xs)
    for up in (True, False):
        edge, show = S.tail_cut(xs, up)
        reach = (lambda v: sum(1 for x in xs if (x >= v if up else x <= v)) / n)
        assert abs(reach(edge) - S.KIND_EDGE) < 0.02, (up, edge, reach(edge))
        assert S.KIND_SHOW <= reach(show) < S.KIND_SHOW + 0.02, (up, show, reach(show))
        assert (show >= edge) if up else (show <= edge)
        assert 14 <= abs(show - 228.0) <= 23, "about a spread out, not the 31 of the tail's middle"


def test_whole_goals_land_on_the_side_a_fifth_reach():
    S = _sim()
    rng = random.Random(3)

    def goals():
        # a Poisson-like game total about 6.2 (the NHL's), by its own steps
        k, p = 0, 1.0
        lim = 2.718281828 ** -6.2
        while True:
            p *= rng.random()
            if p < lim:
                return k
            k += 1
    xs = sorted(goals() for _ in range(20000))
    n = len(xs)
    edge, show = S.tail_cut(xs, True, 8)
    assert edge == show == 9, (edge, show, sum(1 for x in xs if x >= 9) / n)
    edge, show = S.tail_cut(xs, False, 3)
    assert edge == show == 3, "a goalie duel is 3 goals or fewer, and its game is the likeliest of them"
    assert S.tail_cut(xs, True, 12) == (12, 12), "the word's own reach holds where the fifth falls short of it"


def _words(lg):
    """Each tail kind's own word (its reach) in a league's engine."""
    from engine import simcourt as C, simdiamond as Dm, simrink as R
    S = _sim()
    return {"nba": {"blowout": C.BLOWOUT_BY},
            "nhl": {"goalfest": R.FEST_GOALS, "duel": R.DUEL_GOALS, "blowout": R.BLOWOUT_BY},
            "mlb": {"slugfest": Dm.FEST_RUNS, "duel": Dm.DUEL_RUNS, "blowout": Dm.BLOWOUT_BY},
            "nfl": {"blowout": S.BLOWOUT_BY}}[lg]


def _played(lg):
    """One league's test game played through its engine: (inputs, the run's payload, every game's totals and home
    margins)."""
    import importlib
    eng, fixture, trials = {"nba": ("engine.simcourt", "test_sim_basketball", 2000),
                            "nhl": ("engine.simrink", "test_sim_hockey", 3000),
                            "mlb": ("engine.simdiamond", "test_sim_baseball", 2000),
                            "nfl": ("engine.simgame", "test_sim_game", 2000)}[lg]
    M, T = importlib.import_module(eng), importlib.import_module(fixture)
    got = {}
    real = M.payload

    def grab(match, runs, base, fit=None):
        got["tot"] = [runs.home[i] + runs.away[i] for i in range(len(runs))]
        got["marg"] = [runs.home[i] - runs.away[i] for i in range(len(runs))]
        return real(match, runs, base, fit)
    M.payload = grab
    try:
        inputs = T._inputs()
        out = M.run(inputs, trials=trials, date="2099-01-01", cal_rounds=2, cal_trials=400)
    finally:
        M.payload = real
    return inputs, out, got["tot"], got["marg"]


def test_every_league_shows_a_score_a_book_lists():
    for lg in ("nba", "nhl", "mlb", "nfl"):
        _inputs, out, tot, marg = _played(lg)
        n = len(tot)
        med = sorted(marg)[n // 2]
        sgn = 1 if med > 0 or (med == 0 and sum(1 for m in marg if m > 0) * 2 >= n) else -1
        seen, words = set(), _words(lg)
        for kind, g in out["replays"].items():
            t, m = g["away"] + g["home"], (g["home"] - g["away"]) * sgn
            if kind in UP or kind in DOWN:
                up = kind in UP
                reach = sum(1 for x in tot if (x >= t if up else x <= t)) / n
                assert (t >= g["cut"]) if up else (t <= g["cut"]), (lg, kind, t, g["cut"])
            elif kind == "blowout":
                reach = sum(1 for x in marg if x * sgn >= m) / n
                assert m >= g["cut"], (lg, kind, m, g["cut"])
            else:
                assert "cut" not in g, (lg, kind)
                continue
            seen.add(kind)
            bar = WORDED if g["cut"] == words.get(kind) else LISTED
            assert reach >= bar, f"{lg} {kind}: {g['away']}-{g['home']} is reached by {reach:.3f} of the games"
            assert reach <= 0.3, f"{lg} {kind}: {g['away']}-{g['home']} is no tail at {reach:.3f}"
        assert len(seen) == 3, (lg, sorted(out["replays"]))


def test_the_page_says_each_kinds_cut():
    js = ROOT / "web" / "js"
    for name, kinds_ in (("simgame.js", ("shootout", "defense")), ("simcourt.js", ("shootout", "grinder")),
                         ("simrink.js", ("goalfest", "duel")), ("simdiamond.js", ("slugfest", "duel"))):
        src = (js / name).read_text()
        assert "const kindCut = (k, more, fewer, old) => {" in src, name
        for k in kinds_:
            assert f'kindCut("{k}", ' in src, (name, k)
        assert "(sim.replays.blowout || {}).cut ??" in src, name
    assert "${(sim.replays.blowout || {}).cut ?? 5} or more" in (js / "simdiamond.js").read_text(), \
        "baseball's blowout was said as 6 while its engine counted 5"


def test_every_file_is_played_once_more_from_the_same_seeds():
    import simgame_build as B
    from engine import simcourt as C, simdiamond as Dm, simrink as R
    S = _sim()
    src = (ROOT / "simgame_build.py").read_text()
    assert B.SHOWN_KEY and "+ LEGS_KEY + SHOWN_KEY" in src
    have = {"key": "a" * 40 + "-legs1", "version": 4, "trials": 400}
    assert B.need(have, "a" * 40 + "-legs1" + B.SHOWN_KEY, "a" * 40, {}, [], 4, 400, {}) == "posted"
    assert B.tier_of("posted", None) == 0, "played again soonest first, like a game with no file"
    # the same 10,000 games: no engine moved, so the ranges learned off the graded games still apply (football's
    # moved on its own a day later, VERSION 5 for the NFL's fouls: tests/test_the_nfl_sims_call_the_leagues_fouls,
    # and 6 for the long plays and the league's fourth-down calls:
    # tests/test_the_nfl_sims_break_long_plays_and_go_for_it, 7 for a route's depth:
    # tests/test_the_nfl_sims_throw_deep_like_the_league, 8 for the game's pace and plan:
    # tests/test_the_nfl_sims_keep_the_leagues_pace, 9 for a run's body and the goal line:
    # tests/test_the_nfl_sims_run_like_the_league, 10 for the end zone's throws:
    # tests/test_the_nfl_sims_score_near_the_goal_like_the_league, 11 for the game script and the backs' parts:
    # tests/test_the_nfl_sims_tie_their_players_like_the_league, 12 for the tempo by the score:
    # tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_score, 13 for close games' endings and 14 for the try
    # for two: tests/test_the_nfl_sims_end_close_games_like_the_league, 15 for overtime:
    # tests/test_the_nfl_sims_play_overtime_like_the_league, 16 for the kicks and the half's clock:
    # tests/test_the_nfl_sims_kick_and_keep_the_clock_like_the_league, 17 for the game's scoring air:
    # tests/test_the_nfl_sims_share_the_games_scoring_air, 18 for the soft defence late:
    # tests/test_the_nfl_sims_meet_the_soft_defence_late; basketball's 3 for the night's rotation:
    # tests/test_basketball_sims_rotate_like_a_real_night; hockey's 2 for the night's run of play:
    # tests/test_hockey_sims_carry_the_nights_run_of_play, 3 for the bench by the score:
    # tests/test_hockey_sims_ride_the_bench_by_the_score; the NBA's and college basketball's own 4 for a man's night
    # in the passing lanes, the WNBA at basketball's 3: tests/test_basketball_sims_pass_like_a_real_night, their 5
    # for the side behind's late fouls: tests/test_basketball_sims_foul_late_like_the_league, and their 6 for each
    # side's night from deep and on the glass: tests/test_basketball_sims_draw_each_sides_night, and their 7 for each
    # league's finals about the price: tests/test_basketball_sims_spread_like_their_closes; college football's own
    # 19 for its air and day, the NFL at football's 18: tests/test_college_football_sims_draw_their_own_air_and_day;
    # football's 19 and college's 20 for a starter's early exit: tests/test_football_sims_lose_a_starter_now_and_then;
    # the NFL's 21 for a receiver's and a back's exit, the second half's score effects and fourth down by the score,
    # college's 22 for its backs' early exit: tests/test_football_sims_lose_a_receiver_now_and_then and
    # tests/test_the_nfl_sims_go_for_it_by_the_score; the NFL's 23 for the third and fourth down call by the distance:
    # tests/test_the_nfl_sims_call_third_and_fourth_down_like_the_league; its 24 for a run's and a sack's seconds:
    # tests/test_the_nfl_sims_take_the_leagues_time_between_snaps; its 25 for the late catch to the sticks and the
    # two-minute drill: tests/test_the_nfl_sims_late_drives_reach_the_sticks; its 26 for a plain catch stopped at the
    # line: tests/test_football_sims_stop_a_catch_at_the_line; its 27 for fourth and long in its own half:
    # tests/test_the_nfl_sims_go_for_it_by_the_score; its 28 for both goal lines, the plain catch's body and each
    # offence's day: tests/test_the_nfl_sims_play_both_goal_lines_like_the_league; its 29 for fourth down from 30 to
    # 40 out: the same; its 30 for the try for two's chart refitted on 2024-26's calls:
    # tests/test_the_nfl_sims_end_close_games_like_the_league; its 31 for first down's call by the field and a back's
    # projected carries: tests/test_the_nfl_sims_run_more_near_the_goal_on_first_down and
    # tests/test_the_nfl_sims_give_each_back_his_projected_carries; its 32 for third down's sack, catch and throw to
    # the sticks: tests/test_the_nfl_sims_play_third_down_like_the_league; its 33 for a passer's designed runs his
    # own: tests/test_the_nfl_sims_keep_a_passers_designed_runs_his_own)
    assert (S.VERSION, C.VERSION, R.VERSION, Dm.VERSION) == (33, 3, 3, 1)
    # college's 8: who sits tonight (tests/test_college_sims_draw_who_sits)
    assert C.league_version("nba") == 7 and C.league_version("cbb") == 8 and C.league_version("wnba") == 3
    assert S.league_version("cfb") == 23 and S.league_version("nfl") == 33


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
