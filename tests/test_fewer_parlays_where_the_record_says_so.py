"""How many parlays a game and a day post, and which ones stay off, each by its own switch (28 December 2026).

The owner: "we want to make sure ... we're not putting out too many picks or parlays every day". On every parlay
settled from 16 November to 27 December a game's second and third scorer pairs lost 251 units, its second and third
two- and three-leg parlays won no more often than its first, the day-long touchdown SGPX lost 63 and college's
touchdown parlays 57 since its regular season ended (engine/parlayplan). What these hold:

  * a rule off changes nothing: three of each, as before;
  * a rule on posts the best of what the game would have posted, and says so in numbers that agree;
  * what a game has already posted never changes when a rule comes on;
  * each rule has its own switch, and the box's word goes over the code's.

    python3 tests/test_fewer_parlays_where_the_record_says_so.py
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP, parlayplan as PP, sgpx as S  # noqa: E402

ALL_OFF = {env: "off" for env, _d, _w in PP.RULES.values()}


class _Env:
    """The switches as given, every other rule off, put back after."""

    def __init__(self, **kw):
        self.kw = dict(ALL_OFF, **kw)

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in self.kw}
        os.environ.update(self.kw)

    def __exit__(self, *_a):
        for k, v in self.was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


#: The fixtures these tests borrow. Loaded here, before any switch is set: each turns the rules off as it loads, for its
#: own tests of three of each.
SHARED = {n: __import__(n) for n in ("test_each_game_gets_its_parlays", "test_every_league_posts_three_two_leg_parlays",
                                     "test_every_game_posts_three_and_three", "test_touchdown_pairs_come_from_our_research",
                                     "test_sgpx_joins_the_best_picks_across_games")}


def _shared(name):
    return SHARED[name]


def _nfl(date="2099-11-12", **env):
    with _Env(**env):
        b = _shared("test_each_game_gets_its_parlays").board()
        return GP.build(b, "nfl")["games"][0]


def _league(sport, **env):
    # The NBA's cap of two tickets a leg off: this fixture's five legs leave its three two-leg ones no room under it.
    with _Env(QB_GAME_LEG_CAP="off", **env):
        return GP.build(_shared("test_every_league_posts_three_two_leg_parlays")._board(sport), sport)["games"][0]


def test_every_rule_off_is_three_of_each_as_before():
    with _Env():
        for sport in GP.SPORTS:
            assert [GP.places(k, sport) for k in GP.LOCK_KINDS] == [3, 3, 3], sport
        assert PP.in_force() == [] and tuple(S.day_kinds(S.KINDS, "nfl")) == S.KINDS
    g = _nfl()
    assert (len(g["threes"]), len(g["twos"]), len(g["scorers"])) == (3, 3, 3)


def test_one_scorer_pair_is_the_games_first():
    three, one = _nfl(), _nfl(QB_ONE_PAIR="on")
    assert len(one["scorers"]) == 1 and "scorers_note" not in one, one.get("scorers_note")
    assert GP.ident(one["scorers"][0]) == GP.ident(three["scorers"][0]), "the pair it would have led with"
    # …and nothing else of the game moves.
    for kind in ("threes", "twos"):
        assert [GP.ident(t) for t in one[kind]] == [GP.ident(t) for t in three[kind]], kind


def _hockey(**env):
    """A hockey game with three priced goal scorers, so three pairs."""
    rows = [{"player": n, "team": t, "opponent": o, "position": "C", "market": "anytime_goal", "side": "Yes",
             "line": 0.5, "model_prob": p, "odds": 180, "book": "FanDuel", "home": "BOS", "away": "TOR",
             "game_date": "2099-11-12", "kickoff": "2099-11-12T19:00:00-05:00"}
            for n, t, o, p in (("A One", "BOS", "TOR", 0.40), ("B Two", "BOS", "TOR", 0.35), ("C Six", "TOR", "BOS", 0.30))]
    b = {"date": "2099-11-12", "games": [{"home": "BOS", "away": "TOR", "date": "2099-11-12"}], "td_field": rows}
    with _Env(**env):
        return GP.build(b, "nhl")["games"][0]


def test_one_goal_scorer_pair_a_hockey_game_and_football_keeps_its_three():
    """Hockey's second and third pairs lost 169 units on 543 from 16 November to 28 December, its first was level. "Three
    of each" was said of touchdown parlays, so this one is hockey's alone (on since the owner's yes of 29 December)."""
    three, one = _hockey(), _hockey(QB_ONE_GOAL_PAIR="on")
    assert len(three["scorers"]) == 3 and len(one["scorers"]) == 1, (len(three["scorers"]), len(one["scorers"]))
    assert GP.ident(one["scorers"][0]) == GP.ident(three["scorers"][0]), "the pair it would have led with"
    assert "scorers_note" not in one, "a game with all it posts is not short"
    football = _nfl(QB_ONE_GOAL_PAIR="on")
    assert len(football["scorers"]) == 3, "touchdown pairs are not hockey's"
    with _Env(QB_ONE_GOAL_PAIR="on"):
        assert [GP.places("scorers", s) for s in ("nhl", "NHL", "nfl", "cfb")] == [1, 1, 3, 3]
        assert [GP.places(k, "nhl") for k in ("threes", "twos")] == [3, 3], "its player-prop parlays stand"


def test_a_hockey_game_that_posted_three_pairs_keeps_them_when_the_rule_comes_on():
    posted = _hockey()
    mine = {"scorers": [[list(x) for x in GP.ident(t)] for t in posted["scorers"]],
            GP.POSTED_TICKETS: {"scorers": copy.deepcopy(posted["scorers"])}}
    now = _hockey(QB_ONE_GOAL_PAIR="on")
    with _Env(QB_ONE_GOAL_PAIR="on"):
        GP._rechoose_scorers(now, mine, list(posted["scorers"]), False, "nhl")
        GP.hold_posted(now, mine, sport="nhl")
    assert [GP.ident(t) for t in now["scorers"]] == [GP.ident(t) for t in posted["scorers"]], "as posted, all three"


def test_one_two_leg_and_one_three_leg_a_game_in_every_league():
    nba, nhl = _league("nba", QB_FEWER_PARLAYS="on"), _league("nhl", QB_FEWER_PARLAYS="on")
    assert (len(nba["threes"]), len(nba["twos"])) == (1, 1), (nba.get("threes_note"), nba.get("twos_note"))
    assert (len(nhl["threes"]), len(nhl["twos"])) == (1, 1), (nhl.get("threes_note"), nhl.get("twos_note"))
    for g, sport in ((nba, "nba"), (nhl, "nhl")):
        full = _league(sport)
        for kind in ("threes", "twos"):
            assert GP.ident(g[kind][0]) == GP.ident(full[kind][0]), (sport, kind)
            assert f"{kind}_note" not in g, "a game with all it posts is not short"


def test_a_filled_parlay_says_the_number_its_game_posts():
    ZR = _shared("test_every_game_posts_three_and_three")
    picks = [ZR._leg("A One", "receptions", 0.72)]
    props = [ZR._leg("E Five", "rush_att", 0.62, pos="RB"), ZR._leg("F Six", "rec_yds", 0.60, team="WAS", pos="TE")]
    mine = {GP._leg_id(l) for l in picks}
    with _Env(QB_FEWER_PARLAYS="on"):
        made = GP.tickets_of("nfl", ZR.GAME, picks, extra=props, picks=mine)
        said = " ".join(c for t in made["threes"] for c in t["caveats"])
        assert len(made["threes"]) == 1 and "added so the game has a three-leg parlay" in said, said
        assert "3 three-leg parlays" not in said and "make up its 1" not in said, said
        none = GP._report_note(1, 4, dict(made, threes=[], wider=2))
    assert none.startswith("a three-leg parlay takes three legs"), none


def test_what_a_game_posted_stands_when_a_rule_comes_on():
    posted = _nfl()
    with _Env(QB_ONE_PAIR="on", QB_FEWER_PARLAYS="on"):
        now = _nfl(QB_ONE_PAIR="on", QB_FEWER_PARLAYS="on")
        assert (len(now["threes"]), len(now["twos"]), len(now["scorers"])) == (1, 1, 1)
        mine = {k: [[list(x) for x in GP.ident(t)] for t in posted[k]] for k in GP.LOCK_KINDS}
        mine[GP.POSTED_TICKETS] = {k: copy.deepcopy(posted[k]) for k in GP.LOCK_KINDS}
        GP._rechoose_scorers(now, mine, list(posted["scorers"]), True, "nfl")
        GP.hold_posted(now, mine, sport="nfl")
    for k in GP.LOCK_KINDS:
        assert [GP.ident(t) for t in now[k]] == [GP.ident(t) for t in posted[k]], (k, "as posted, all three")


def test_a_game_that_posted_one_is_never_filled_to_three():
    full = _nfl()                                            # what a build with every rule off would add
    one = {k: full[k][:1] for k in GP.LOCK_KINDS}
    for env, want in (({}, [3, 3, 3]), ({"QB_ONE_PAIR": "on", "QB_FEWER_PARLAYS": "on"}, [1, 1, 1])):
        x = copy.deepcopy(full)
        with _Env(**env):
            GP.hold_posted(x, {GP.POSTED_TICKETS: copy.deepcopy(one)}, sport="nfl")
        assert [len(x[k]) for k in GP.LOCK_KINDS] == want, env


def test_no_touchdown_parlay_across_a_whole_day():
    SG = _shared("test_sgpx_joins_the_best_picks_across_games")

    def day(**env):
        was = SG._stub_pairs()
        try:
            with _Env(**env):
                r = SG._result()
                r[GP.HELD_KEY] = {}
                games = r["game_parlays"]["games"]
                for x in games:                              # every game has posted: the kinds are the test's
                    x.pop("post_at", None)
                d = S.days(S.slots(games))[0]
                return S.build_day("nfl", d, r), S.build_slot("nfl", S.slots(games)[0], r["games"])
        finally:
            GP.ticket = was
    before, _ = day()
    after, window = day(QB_NO_DAY_TD="on")
    assert before["tds"] and before["tds2"], "a day of three windows made both kinds"
    assert after["tds"] == [] and after["tds2"] == [], after["tds"]
    assert [GP.ident(t) for t in after["props"]] == [GP.ident(t) for t in before["props"]], "its player props stand"
    assert window["tds2"], "a window's own touchdown parlays stand"
    with _Env(QB_NO_DAY_TD="on"):
        assert tuple(S.day_kinds(S.KINDS, "nhl")) == S.KINDS, "hockey's goal scorers are not touchdowns"


def test_no_college_touchdown_parlay_in_the_bowls():
    TD = _shared("test_touchdown_pairs_come_from_our_research")

    def game(date, **env):
        reads = [TD.SKATTEBO, TD.LIKELY]
        scorers = [TD._td(x["player"], x["team"], x["pos"], x["td"]["model_prob"]) for x in reads]
        with _Env(**env):
            made = {}
            legs = [dict(s, p=0.45, research=6) for s in scorers]
            g = dict(TD._game(), date=date)
            return GP.build_game("cfb", g, [], legs, pairs_out=made)
    assert game("2026-12-29")["scorers"], "off, a bowl posts its pair as before"
    bowl = game("2026-12-29", QB_NO_BOWL_TD="on")
    assert bowl["scorers"] == [] and bowl["scorers_note"] == PP.BOWL_NOTE, bowl["scorers_note"]
    assert game("2026-11-21", QB_NO_BOWL_TD="on")["scorers"], "the regular season posts its own"
    assert [PP.in_the_bowls(d) for d in ("2026-12-05", "2026-12-10", "2027-01-19", "2027-09-04", "", None)] == \
        [False, True, True, False, False, False]
    with _Env(QB_NO_BOWL_TD="on"):
        assert not PP.scorers_off("nfl", "2026-12-29"), "the NFL's December is its regular season"


class _Owner:
    """The switches with no word from the box: each rule as the owner said, put back after."""

    def __enter__(self):
        self.was = {env: os.environ.pop(env, None) for env, _d, _w in PP.RULES.values()}

    def __exit__(self, *_a):
        os.environ.update({k: v for k, v in self.was.items() if v is not None})


def test_the_owners_word_of_28_december_three_of_each_from_the_likeliest_legs():
    """Asked each rule by number: "Yes to everything if it makes shit better". Then, that evening, on a report with one
    of each: "there should always be 3 2leg td parlays and 3 3leg td parlays and 3 3leg player prop parlays and 3 2leg
    player prop parlays in the game reports". So no rule posts fewer; the ones that choose the legs stay on.

    AND ONE GOAL-SCORER PAIR IN HOCKEY since 29 December: shown that a game's second and third lost 169 units on 543,
    and asked whether to post just one from now on, "Yes too all"."""
    with _Owner():
        assert set(PP.RULES) == {"one_pair", "fewer", "no_day_td", "no_bowl_td", "likeliest", "no_argued",
                                 # asked of the owner on 29 December, each off until the answer:
                                 "league_links", "late_cap", "catch_any",
                                 # asked the same day, and yes:
                                 "one_goal_pair",
                                 # the owner's "always 3" of 28 December again: one parlay shown twice is not two
                                 "same_once"}
        assert {k for k in PP.RULES if PP.on(k)} == {"no_day_td", "likeliest", "no_argued", "one_goal_pair", "same_once"}, \
            PP.in_force()
        for sport in GP.SPORTS:
            want = {"threes": 3, "twos": 3, "scorers": 1 if sport == "nhl" else 3}
            assert {k: GP.places(k, sport) for k in GP.LOCK_KINDS} == want, sport
        assert GP.TD3_PER_GAME == 3
        assert not PP.scorers_off("cfb", "2026-12-29"), "a bowl's report has its touchdown parlays"


def _report_board(posted=None, picks=None):
    """The NFL fixture's game taken through its report, as a build does: built, its report's picks, then the lock."""
    EG, TP = _shared("test_each_game_gets_its_parlays"), __import__("test_the_parlays_are_made_of_the_reports_picks")
    b = EG.board()
    b["game_parlays"] = GP.build(b, "nfl")
    if posted is not None:
        b[GP.POSTED_KEY] = posted
    GP.from_report(b, "nfl", EG.GAME, picks or TP.PICKS)
    GP.report_only(b)
    return b, GP.for_game(b, "NYG", "WAS")


def test_a_game_that_posted_one_of_each_is_filled_to_three_and_keeps_what_it_posted():
    """The Lions game, 28 December: it posted one of each at 7:19pm, and its next build has to make it three."""
    from engine.reportlog import game_key
    EG = _shared("test_each_game_gets_its_parlays")
    one_each = dict(QB_ONE_PAIR="on", QB_FEWER_PARLAYS="on", QB_LIKELIEST_LEGS="on", QB_NO_ARGUED_LEGS="on")
    with _Env(**one_each):
        _b, first = _report_board()
    assert [len(first[k]) for k in GP.LOCK_KINDS] == [1, 1, 1], "as it posted"
    mine = {k: [[list(l) for l in GP.ident(t)] for t in first[k]] for k in GP.LOCK_KINDS}
    mine[GP.POSTED_TICKETS] = {k: copy.deepcopy(first[k]) for k in GP.LOCK_KINDS}
    with _Env(**one_each):
        _b, same = _report_board({game_key(EG.GAME): copy.deepcopy(mine)})
    assert [len(same[k]) for k in GP.LOCK_KINDS] == [1, 1, 1], "under one of each it stayed one"
    with _Owner():
        _b, now = _report_board({game_key(EG.GAME): copy.deepcopy(mine)})
    assert [len(now[k]) for k in GP.LOCK_KINDS] == [3, 3, 3], [now.get(f"{k}_note") for k in GP.LOCK_KINDS]
    for k in GP.LOCK_KINDS:
        assert GP.ident(now[k][0]) == GP.ident(first[k][0]), (k, "what it posted stays, first")
        assert [l.get("line") for l in now[k][0]["legs"]] == [l.get("line") for l in first[k][0]["legs"]], k
        assert len({GP.ident(t) for t in now[k]}) == 3, (k, "three different tickets")
        assert f"{k}_note" not in now, "a full game is not short"


def test_the_likeliest_legs_never_leave_a_game_with_fewer_than_it_had():
    """Where the likeliest tickets fill fewer places than the game's own set had, its own next one takes the place."""
    EG = _shared("test_each_game_gets_its_parlays")
    with _Env(QB_LIKELIEST_LEGS="on"):
        legs = GP.legs_for(EG.board(), "nfl")
        made3, made2 = (GP.tickets_of("nfl", EG.GAME, legs, size=n) for n in (3, 2))
        had = {k: [GP.ident(t) for t in m[k]] for m, k in ((made3, "threes"), (made2, "twos"))}
        assert [len(v) for v in had.values()] == [3, 3]
        was = GP.choose
        GP.choose = lambda ts, n, **kw: was(ts, n, **kw)[:1]            # the likeliest fit one place only
        try:
            GP.likeliest_first("nfl", EG.GAME, made3, made2, legs, {GP._leg_id(l) for l in legs})
        finally:
            GP.choose = was
    assert (len(made3["threes"]), len(made2["twos"])) == (3, 3), (len(made3["threes"]), len(made2["twos"]))


def test_an_nba_leg_still_rides_two_of_a_games_parlays_at_most():
    """The NBA's cap across a game's lists (step ABG) holds for the likeliest legs' tickets too, three of each."""
    b = _shared("test_every_league_posts_three_two_leg_parlays")._board("nba")
    with _Env(QB_LIKELIEST_LEGS="on", QB_ALWAYS_THREE="off"):           # (a short game's last step gives one more)
        legs = GP.legs_for(b, "nba")
        g = b["games"][0]
        made3 = GP.tickets_of("nba", g, legs)
        made2 = GP.tickets_of("nba", g, legs, size=2, prior_uses=GP.game_uses(made3["threes"]))
        GP.likeliest_first("nba", g, made3, made2, legs, {GP._leg_id(l) for l in legs})
        uses = GP.game_uses(made3["threes"], made2["twos"])
    assert made3["threes"] and max(uses.values()) <= GP.GAME_CAP_USES, uses


def test_each_rule_has_its_own_switch_and_the_boxs_word_wins():
    assert len({env for env, _d, _w in PP.RULES.values()}) == len(PP.RULES)
    for key, (env, default, words) in PP.RULES.items():
        assert env.startswith("QB_") and isinstance(default, bool) and words, key
        with _Env(**{env: "on"}):
            assert PP.on(key) and PP.in_force() == [words], key
        with _Env(**{env: "off"}):
            assert not PP.on(key), key
        was = os.environ.pop(env, None)
        try:
            assert PP.on(key) is default, "no word from the box: the owner's own"
        finally:
            if was is not None:
                os.environ[env] = was


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
