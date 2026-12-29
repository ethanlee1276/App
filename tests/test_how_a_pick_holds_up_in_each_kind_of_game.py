"""How every pick and parlay on a report holds up in each kind of game: a blowout either way, a close one, a low-scoring one,
a high-scoring one (29 December 2026; engine/scriptodds, gamereport.sec_kinds, js/report.js heatHTML).

The owner sent the research they bet the Giants at Lions game with: six of its seven legs came in, and every player-prop
parlay of ours in that game lost. Each leg of theirs said what kills it. All of ours wanted points (the line said 50.5 and 27
were scored), and nothing on the report said the whole card hung on one thing. What these hold:

  * the chances are the pick's own, taken apart: over all the kinds of game they average back to it, in every league, for an
    over and an under, on either side; every bet our parlays carry has its numbers, and a parlay's average back to its own;
  * our card that night would have said it: a low-scoring game takes something off all four;
  * what ten seasons overturned: a back's best night is his side's rout, and a side that is routed throws for less, not more;
  * the section stands after who we think wins, only once the picks have posted, and a report it cannot read stands without;
  * a parlay's card, its row in the grid and Ask say one number; one already posted keeps the words it posted with, and its
    row turns round when the favorite does;
  * nothing about which parlays post moves, and one word turns it all off (QB_KINDS_OF_GAME=off);
  * the page: a cell is coloured by how far it moves for a bet of its size, and a finished game's own columns are outlined;
  * in a browser (QB_BROWSER_TESTS=1): no cell cut, over another or too faint to read, from a 320 px phone to a computer.

    python3 tests/test_how_a_pick_holds_up_in_each_kind_of_game.py
"""
from __future__ import annotations

import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import types
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gameparlays as GP                                # noqa: E402
from engine import gamereport as GR                                 # noqa: E402
from engine import scriptodds as K                                  # noqa: E402

REPORT, PARLAYS = ROOT / "web" / "js" / "report.js", ROOT / "web" / "js" / "bestparlays.js"
LIONS = {"home": "DET", "away": "NYG", "date": "2026-12-28", "spread": -7.0, "total": 50.5}
GAMES = {"nfl": LIONS, "cfb": {"home": "ORE", "away": "OSU", "spread": 4.5, "total": 52.5},
         "nba": {"home": "BOS", "away": "MIA", "spread": -6.5, "total": 228.5},
         "cbb": {"home": "DUKE", "away": "UNC", "spread": -9.5, "total": 151.5},
         "nhl": {"home": "NJD", "away": "NYR", "home_ml": -150, "away_ml": 130, "total": 6.0},
         "mlb": {"home": "CHC", "away": "PHI", "home_ml": 130, "away_ml": -150, "spread": 1.5, "total": 8.5}}
#: A role in the tables, as a leg says it.
ROLE = {"WT": {"pos": "WR"}, "DB": {"pos": "CB"}, "starter": {"minutes": 34.0}, "role": {"minutes": 19.0},
        "F": {"pos": "LW"}, "D": {"pos": "D"}, "G": {"pos": "G"}, "H": {"pos": "2B"}, "SP": {"pos": "SP"}}


def _bet(player, team, market, line, pos="", side="OVER"):
    return {"player": player, "team": team, "market": market, "side": side, "line": line, "position": pos}


#: The report's own legs that night, and what each was given.
CARD = [(_bet("Malik Nabers", "NYG", "receptions", 4.5, "WR"), .69, "Malik Nabers over 4.5 receptions"),
        (_bet("J.J. McCarthy", "NYG", "pass_yds", 189.5, "QB"), .68, "J.J. McCarthy over 189.5 passing yards"),
        (_bet("Jahmyr Gibbs", "DET", "rush_rec_yds", 129.5, "RB"), .66, "Jahmyr Gibbs over 129.5 rushing + receiving yards"),
        (_bet("Jared Goff", "DET", "pass_yds", 229.5, "QB"), .66, "Jared Goff over 229.5 passing yards")]


def _section(sport, game, picks, tickets=(), board=None, also=()):
    """`sec_kinds` on a card of these picks (and any rows in ``also``, as they are) and these parlays."""
    c = types.SimpleNamespace(sport=sport, g=game, result=dict(board or {}, games=[game]), away=game["away"], home=game["home"])
    items = [{"pick": words, "chance": p, "player": b["player"], "team": b["team"], "bet": b} for b, p, words in picks] + list(also)
    return GR.sec_kinds(c, [{"key": "card", "blocks": [{"type": "picks", "items": items}]},
                            {"key": "parlays", "blocks": [{"type": "parlays", "items": list(tickets)}]}])


def _ticket(ix, joint):
    return {"legs": [dict(CARD[i][0], p=CARD[i][1]) for i in ix], "joint": joint}


def test_a_pick_averages_back_to_its_own_chance_in_every_league():
    n = 0
    for sport, g in GAMES.items():
        sh = K.shares(sport, g)
        for axis in ("margin", "total"):
            assert abs(sum(sh[axis]) - 1.0) < 1e-9 and min(sh[axis]) > 0, (sport, sh)
        for who, market in K.STEPS[sport]:
            m, _, over = market.partition(" ")
            for side in ("OVER", "UNDER"):
                for team in (sh["fav"], sh["dog"]):
                    for p in (.12, .5, .66, .9):
                        bet = dict({"market": m, "side": side, "team": team, "line": 1.5 if over == "2+" else .5}, **ROLE.get(who, {"pos": who}))
                        got = K.pick(sport, bet, p, sh)
                        for axis in ("margin", "total"):
                            assert abs(sum(a * w for a, w in zip(got[axis], sh[axis])) - p) < 1e-6, (sport, who, market, side, p, got)
                        n += 1
    assert n > 1000, n


def test_every_bet_our_parlays_carry_has_its_numbers():
    ride = {"nfl": "receptions anytime_td pass_yds rush_rec_yds pass_td pass_int rec_yds rush_yds rush_att pass_cmp pass_att kick_pts",
            "cfb": "anytime_td receptions rush_yds pass_yds pass_int rec_yds rush_att", "cbb": "reb pts ast fg3m",
            "nba": "reb ast stl blk fg3m reb_ast pts pra pts_ast pts_reb", "nhl": "anytime_goal sog assists points goals saves blocks"}
    for sport, markets in ride.items():
        sh = K.shares(sport, GAMES[sport])
        for m in markets.split():
            assert K.pick(sport, {"market": m, "side": "YES" if "anytime" in m else "OVER", "line": .5, "team": sh["dog"]}, .6, sh), (sport, m)
    sh = K.shares("nfl", LIONS)
    # Nothing is made up for a bet with no table, a man on neither side, or a game nobody has a line on.
    assert K.pick("nfl", _bet("A", "DET", "first_td", .5), .2, sh) is None and K.pick("nfl", _bet("A", "GB", "rec_yds", 50.5), .6, sh) is None
    assert K.shares("nfl", {"home": "DET", "away": "NYG", "total": 50.5}) is None and K.shares("mlb", dict(LIONS)) is None
    assert K.shares("nhl", {"home": "NJD", "away": "NYR", "spread": -1.5, "total": 6.0}) is None, "a puck line says who gives goals, never a margin"


def test_our_lions_card_would_have_said_it_needed_points():
    s = _section("nfl", LIONS, CARD)
    said = s["blocks"][0]["items"]
    assert s["hint"] == "the danger: a low-scoring game", s["hint"]
    assert said[0] == ("The danger: a low-scoring game. All 4 player picks land less often then, by about 10 in 100, and it happens about 22% "
                       "of the time."), said
    assert said[1] == "Holds up best: Malik Nabers over 4.5 receptions, never under 64% in any kind of game.", said
    assert said[2] == ("Swings the most: J.J. McCarthy over 189.5 passing yards, 82% in a high-scoring game, 51% with DET winning by 15 or "
                       "more."), said
    grid = s["blocks"][1]
    # The check ran on every bet we priced, a quarter of the NBA's never posted: it is not said to be "our own picks".
    assert "then checked on 7,183 bets we priced this season." in grid["note"] and "own picks" not in " ".join(K.FROM.values()), grid["note"]
    low, high = grid["head"].index("Low-scoring"), grid["head"].index("High-scoring")
    for r in grid["rows"]:
        assert int(r[low][:-1]) < int(r[1][:-1]) < int(r[high][:-1]), r
    # The five parlays we made of them: the one with both quarterbacks lands one time in four in a game like the one played.
    x = {"home": "DET", "away": "NYG", "twos": [_ticket((1, 3), .449)], "threes": [_ticket((0, 1, 3), .31)]}
    assert K.attach(x, "nfl", {"games": [LIONS]}) == 2
    assert x["twos"][0]["kinds"]["hurts"] == "What hurts it most: a low-scoring game (25% then). Its best game: a high-scoring one (65%)", x
    assert x["threes"][0]["kinds"]["hurts"] == "What hurts it most: a low-scoring game (16% then). Its best game: a high-scoring one (48%)", x
    # What the card only reads out (a man past our price limit), and a bet on the game itself, are no pick of ours to weigh.
    item = lambda b, p, words, **x: dict({"pick": words, "chance": p, "player": b["player"], "team": b["team"], "bet": b}, **x)    # noqa: E731
    more = [item(*CARD[3], read_only=True), item(dict(CARD[3][0], game=True), .6, "Lions -7")]
    five = _section("nfl", LIONS, CARD[:3], also=more)["blocks"]
    assert [r[0] for r in five[1]["rows"]] == [w for _b, _p, w in CARD[:3]]
    # …and the three it weighs are not said to be all the card's: "All 3 picks" stood under five.
    assert ". All 3 player picks land less often then, " in five[0]["items"][0], five[0]["items"]
    assert _section("nfl", LIONS, [], also=more) is None and _section("nfl", {"home": "DET", "away": "NYG"}, CARD) is None
    # …nor is a value pick under them, a bet of the Edge book's (engine/valuepick).
    from engine import valuepick as V
    c = types.SimpleNamespace(sport="nfl", g=LIONS, result={"games": [LIONS]})
    blocks = [{"type": "picks", "items": [item(*CARD[0])]}, {"type": "picks", "group": V.GROUP, "items": [item(*CARD[3])]}]
    assert [r[0] for r in GR.sec_kinds(c, [{"key": "card", "blocks": blocks}])["blocks"][1]["rows"]] == [CARD[0][2]]
    # A back whose side wins big beside a catcher's under: what hurts one leaves the other alone, and it says so.
    apart = [(_bet("Jahmyr Gibbs", "DET", "rush_yds", 79.5, "RB"), .64, "Jahmyr Gibbs over 79.5 rushing yards"),
             (_bet("Malik Nabers", "NYG", "receptions", 6.5, "WR", "UNDER"), .62, "Malik Nabers under 6.5 receptions")]
    s = _section("nfl", LIONS, apart)
    assert s["hint"] == "no one danger" and s["blocks"][0]["items"][0].startswith("No one danger: what hurts one pick here leaves"), s


def test_ten_seasons_overturned_the_old_rule_of_thumb():
    sh = K.shares("nfl", LIONS)
    top = lambda b, axis="margin": max(range(6), key=lambda i: K.pick("nfl", b, .6, sh)[axis][i])         # noqa: E731
    worst = lambda b: min(range(6), key=lambda i: K.pick("nfl", b, .6, sh)["margin"][i])                   # noqa: E731
    assert top(_bet("Jahmyr Gibbs", "DET", "rush_yds", 79.5, "RB")) == 0, "a back's best night for yards is his side's rout"
    assert top(_bet("Jahmyr Gibbs", "DET", "anytime_td", .5, "RB", "YES")) == 0 and worst(_bet("Jahmyr Gibbs", "DET", "rush_yds", 79.5, "RB")) == 5
    assert worst(_bet("Malik Nabers", "NYG", "rec_yds", 69.5, "WR")) == 0, "no garbage-time yards for the side that is routed"
    # …and the four scripts of a football report say it that way (tests/test_the_board_follows_the_nfl_bet_checking_method.py).
    assert "at risk on overs" not in Path(GR.__file__).read_text(encoding="utf-8").split("def script_blocks")[1].split('"""')[2].split("\ndef ")[0]


def test_script_d_names_the_bets_a_rout_really_hurts():
    """"Every GB over does worse" was said of a passer's interceptions and of tackles too, and those land more often behind
    by 15: what the sentence names is what the table says falls."""
    g = dict(LIONS, sim={"margin_hist": [.2, .17, .21, .2, .12, .1]})
    reads = {"NYG": [{"player": "Malik Nabers", "pos": "WR", "usage": {"tgt_share": .3}}], "DET": []}
    c = types.SimpleNamespace(g=g, home="DET", away="NYG", teams=("NYG", "DET"), reads_for=lambda t: reads[t])
    said = GR.script_blocks(c)[1]["items"][3]
    assert said.endswith(": DET’s lead back’s best kind for yards and touchdowns, while NYG’s passing, rushing and touchdown "
                         "overs do worse, and so do Malik Nabers’s catches and yards."), said
    assert "every" not in said
    reads["NYG"] = []
    assert GR.script_blocks(c)[1]["items"][3].endswith("overs do worse, and so do its receivers’.")
    behind = lambda who, m: K.FOOTBALL_STEPS[(who, m)][0][5]                                                # noqa: E731
    named = {"QB": "pass_att pass_cmp pass_yds rush_att rush_yds anytime_td", "RB": "rush_att rush_yds anytime_td",
             "WT": "receptions rec_yds anytime_td"}
    assert all(behind(who, m) < -.15 for who, ms in named.items() for m in ms.split())
    assert behind("QB", "pass_td 1+") < -.15 and behind("QB", "pass_td 2+") < -.15
    # …and what it leaves out is what does not fall.
    assert behind("QB", "pass_int") > .5 and min(behind("LB", "tackles_ast"), behind("DB", "tackles_ast")) > .1
    assert abs(behind("RB", "receptions")) < .05


def test_an_under_is_the_over_turned_round():
    sh = K.shares("nba", GAMES["nba"])
    bet = {"player": "Jaylen Brown", "team": "BOS", "market": "pts", "line": 24.5, "minutes": 35.0}
    over, under = (K.pick("nba", dict(bet, side=s), p, sh) for s, p in (("OVER", .6), ("UNDER", .4)))
    for axis in ("margin", "total"):
        assert all(abs(a + b - 1.0) < 1e-6 for a, b in zip(over[axis], under[axis])), (over, under)
    # A scorer's worst night is his own side being routed, whichever side is favored.
    for team, col in (("BOS", 5), ("MIA", 0)):
        got = K.pick("nba", dict(bet, side="OVER", team=team), .6, sh)["margin"]
        assert got.index(min(got)) == col, (team, got)


def test_a_parlay_is_its_legs_in_one_game():
    sh, t = K.shares("nfl", LIONS), _ticket((0, 1, 3), .31)
    got = K.ticket("nfl", t["legs"], t["joint"], sh)
    for axis in ("margin", "total"):
        assert abs(sum(a * w for a, w in zip(got[axis], sh[axis])) - .31) < 1e-6, got
    # Three that want the same thing swing far more than any one of them.
    ratio = lambda x: x["total"][2] / x["total"][0]                                                        # noqa: E731
    assert ratio(got) > 1.6 * max(ratio(K.pick("nfl", l, l["p"], sh)) for l in t["legs"]), got
    assert K.ticket("nfl", t["legs"] + [dict(_bet("A", "DET", "first_td", .5), p=.2)], .06, sh) is None, "a leg with no table: nothing said"
    assert K.ticket("nfl", [], .3, sh) is None and K.ticket("nfl", t["legs"], None, sh) is None


def test_basketball_reads_how_long_he_plays():
    sh = K.shares("nba", GAMES["nba"])
    board = {"games": [GAMES["nba"]], "scan_reads": {"MIA@BOS": {"players": [
        {"player": "Jaylen Brown", "team": "BOS", "usage": {"mpg": 35.0}}, {"player": "Sam Hauser", "team": "BOS", "usage": {"mpg": 17.0}}]}}}
    roles = K.minutes_of(board)
    leg = lambda who: K.with_role({"player": who, "team": "BOS", "market": "pts", "side": "OVER", "line": 9.5}, roles)  # noqa: E731
    assert [leg(w)["minutes"] for w in ("Jaylen Brown", "Sam Hauser", "Nobody Read")] == [35.0, 17.0, None]
    starter, bench, unknown = (K.pick("nba", leg(w), .6, sh)["margin"] for w in ("Jaylen Brown", "Sam Hauser", "Nobody Read"))
    assert starter[5] < bench[5] - .05, "a rout sits the starters, not the bench"
    assert starter[5] < unknown[5] < bench[5], (starter, unknown, bench)


def test_who_wins_big_is_our_simulations_and_the_favorite_leads():
    away = dict(LIONS, spread=3.0, sim={"margin_hist": [.10, .12, .20, .22, .16, .20]})
    sh = K.shares("nfl", away)
    assert (sh["fav"], sh["dog"]) == ("NYG", "DET") and sh["margin"] == [.20, .16, .22, .20, .12, .10], sh
    cols = K.columns("nfl", sh)
    assert [c["words"] for c in cols][:3] == ["NYG winning by 15 or more", "NYG winning by 8 to 14", "NYG winning by 1 to 7"], cols
    # Hockey: goals, off its own line, and one-goal games said as they are.
    low = [K.shares("nhl", dict(GAMES["nhl"], total=t))["total"][0] for t in (5.0, 6.0, 7.0)]
    assert low[0] > low[1] > low[2] and .2 < low[1] < .3, low
    cols = K.columns("nhl", K.shares("nhl", GAMES["nhl"]))
    assert [c["words"] for c in cols] == ["NJD winning by 3 or more", "NJD winning by 1 or 2", "NYR winning by 1 or 2",
                                          "NYR winning by 3 or more", "a game of 4 goals or fewer", "a game of 8 goals or more"], cols


def test_where_the_kinds_part_and_how_often_each_comes():
    """Five careless changes that no test noticed: the cuts moved by a point, hockey's goals left as a plain Poisson, a
    passer's 2 touchdowns read as his 1, the other meeting of the two clubs, and half a card said to be most of it."""
    from statistics import NormalDist
    sh, line = K.shares("cbb", {"home": "DUKE", "away": "UNC", "spread": -7.0, "total": 150.5}), NormalDist(7.0, K.MARGIN_SD["cbb"])
    wins = [1 - line.cdf(14.5), line.cdf(14.5) - line.cdf(7.5), line.cdf(7.5) - line.cdf(0.0)]
    assert all(abs(a - b) < 1e-9 for a, b in zip(sh["margin"], wins)), ("a win by 14 is no win by 15", sh, wins)
    # 3,410 games since October 2024: 23.4 in 100 had 4 goals or fewer and 24.9 had 8 or more; a plain Poisson says 25.9 and 28.4.
    few, _usual, many = K.shares("nhl", dict(GAMES["nhl"], total=6.2))["total"]
    assert abs(few - .233) < .002 and abs(many - .247) < .002, (few, many)
    one, two = (K.steps("nfl", "pass_td", line, "QB") for line in (.5, 1.5))
    assert one == K.FOOTBALL_STEPS[("QB", "pass_td 1+")] != two == K.FOOTBALL_STEPS[("QB", "pass_td 2+")]
    twice = {"games": [dict(LIONS, date="2026-12-28"), dict(LIONS, date="2027-01-04", spread=3.0)]}
    assert [K._game(twice, dict(home="DET", away="NYG", date=d))["spread"] for d in ("2026-12-28", "2027-01-04")] == [-7.0, 3.0]
    tackles = [(_bet(who, t, "tackles_ast", 5.5, "LB"), .62, f"{who} over 5.5 tackles") for who, t in (("A Lion", "DET"), ("A Giant", "NYG"))]
    half = _section("nfl", LIONS, [CARD[1], CARD[3], *tackles])
    assert half["hint"] == "no one danger" and half["blocks"][0]["items"][0].startswith("No one danger"), half["blocks"][0]["items"]
    most = _section("nfl", LIONS, [CARD[1], CARD[3], tackles[0]])["blocks"][0]["items"]
    assert most[0].startswith("The danger: a low-scoring game. 2 of the 3 player picks land less often then"), most


def test_as_many_football_games_are_close_as_really_are():
    from statistics import NormalDist
    # (the favorite by, games, how many of a hundred ended 1 to 7 apart): the NFL's closing lines and scores, 2015 to 2026.
    was = ((1.0, 210, 49.0), (2.2, 536, 53.7), (3.0, 475, 54.1), (4.2, 811, 53.1), (6.5, 488, 46.5), (8.1, 344, 43.9), (11.2, 286, 36.4),
           (15.4, 105, 24.8))
    off = 0.0
    for by, n, close in was:
        sh = K.shares("nfl", {"home": "DET", "away": "NYG", "spread": -by, "total": 45.5})
        assert abs(sum(sh["margin"]) - 1) < 1e-9 and sh["fav"] == "DET", sh
        assert abs(sum(sh["margin"][:3]) - NormalDist(by, K.MARGIN_SD["nfl"]).cdf(1e9) + NormalDist(by, K.MARGIN_SD["nfl"]).cdf(0)) < 1e-9, \
            "how often each side wins is the line's own"
        off += n * abs(100 * (sh["margin"][2] + sh["margin"][3]) - close)
    assert off / sum(n for _b, n, _c in was) < 3.0, "the plain curve was 10 in 100 short"
    away = K.shares("cfb", {"home": "DET", "away": "NYG", "spread": 7.0, "total": 55.5})
    home = K.shares("cfb", {"home": "NYG", "away": "DET", "spread": -7.0, "total": 55.5})
    assert away["fav"] == home["fav"] == "NYG" and all(abs(a - b) < 1e-9 for a, b in zip(away["margin"], home["margin"])), "the same from either side"
    # College football's own: 4,582 closing spreads of 2021 to 2025. The NFL's three numbers said 1.7 in 100 too many of them.
    was, gap, off = ((1.9, 585, 43.9), (3.4, 586, 48.1), (5.7, 563, 42.1), (7.6, 467, 38.3), (11.4, 682, 37.5), (16.0, 543, 27.4),
                     (22.8, 585, 17.3), (36.9, 571, 4.7)), 0.0, 0.0
    for by, n, close in was:
        sh = K.shares("cfb", {"home": "DET", "away": "NYG", "spread": -by, "total": 53.5})["margin"]
        gap, off = gap + n * (100 * (sh[2] + sh[3]) - close), off + n * abs(100 * (sh[2] + sh[3]) - close)
    n = sum(x[1] for x in was)
    assert abs(gap / n) < 0.8 and off / n < 2.5, ("as many as there were, in all and at each size of spread", gap / n, off / n)
    # A game our own simulation has played keeps its margins.
    sim = [.2, .17, .21, .2, .12, .1]
    assert K.shares("nfl", dict(LIONS, sim={"margin_hist": sim}))["margin"] == [x / sum(sim) for x in sim]


def test_an_nba_favorite_runs_away_with_it_as_often_as_one_really_does():
    """The curve said 27.7 of a hundred favorites win by 15 or more and 24.7 did: a big lead comes down once the starters sit."""
    from statistics import NormalDist
    # (the favorite by, games, how many of a hundred it won by 15 or more, and by 8 to 14): closing lines, October 2022 to 7 January 2026.
    was = ((1.5, 602, 14.8, 16.1), (3.5, 1199, 17.7, 19.3), (6.0, 942, 21.5, 21.4), (8.4, 767, 29.7, 24.9), (11.1, 567, 32.5, 27.9),
           (14.9, 347, 51.0, 23.9))
    n, over, off, mid = sum(x[1] for x in was), 0.0, 0.0, 0.0
    for by, games, rout, middling in was:
        sh = K.shares("nba", {"home": "BOS", "away": "WAS", "spread": -by, "total": 230.5})
        assert sh["fav"] == "BOS" and abs(sum(sh["margin"]) - 1) < 1e-9, sh
        assert abs(sum(sh["margin"][:3]) - NormalDist(by, K.MARGIN_SD["nba"]).cdf(1e9) + NormalDist(by, K.MARGIN_SD["nba"]).cdf(0)) < 1e-9, \
            "how often each side wins is the line's own"
        over, off = over + games * (100 * sh["margin"][0] - rout), off + games * abs(100 * sh["margin"][0] - rout)
        mid += games * (100 * sh["margin"][1] - middling)
    assert abs(over / n) < 1.7 and off / n < 2.2 and abs(mid / n) < 1.2, ("the curve was 3.0 over, 3.0 off and 2.6 under", over / n, off / n, mid / n)
    away = K.shares("nba", {"home": "WAS", "away": "BOS", "spread": 11.0, "total": 230.5})
    home = K.shares("nba", {"home": "BOS", "away": "WAS", "spread": -11.0, "total": 230.5})
    assert away["fav"] == home["fav"] == "BOS" and all(abs(a - b) < 1e-9 for a, b in zip(away["margin"], home["margin"])), "the same from either side"


def test_how_far_it_moves_is_read_for_a_bet_of_its_size():
    assert K.falls(.62, .66) and not K.falls(.645, .66)
    # A touchdown parlay at 5% that falls to 3% has lost two fifths of itself, and says so; 5% to 4.5% has not.
    assert K.falls(.03, .05) and not K.falls(.045, .05)
    assert [K.tone(p, .60) for p in (.40, .55, .59, .60, .64, .70)] == [-2, -1, 0, 0, 1, 2]
    assert [K.tone(p, .05) for p in (.01, .03, .05, .08, .12)] == [-2, -1, 0, 1, 2]
    cols = K.columns("nfl", K.shares("nfl", LIONS))
    assert K.hurts_words([.59, .60, .60, .61, .60, .60, .59, .61], .60, cols) == "Holds up in every kind of game: never under 59%"
    # A kind of game that hardly happens here is not what we warn of.
    sh = K.shares("nfl", dict(LIONS, spread=-13.5))
    cols = K.columns("nfl", sh)
    assert cols[5]["share"] < K.RARE and "NYG winning by 15" not in K.hurts_words([.7, .65, .6, .5, .4, .1, .55, .62], .62, cols)


def test_never_under_is_only_said_of_the_games_it_is_true_of():
    """The words skip a kind of game that hardly happens here (K.RARE); its cell stands in the grid all the same, so with a
    big favorite "never under 64% in any of them" stood beside a 58%."""
    heavy = {"nfl": {"spread": -13.5}, "cfb": {"spread": 24.5}, "nba": {"spread": -12.5}, "cbb": {"spread": -17.5},
             "nhl": {"home_ml": -320, "away_ml": 260}}
    said, hurt = {"all": 0, "likely": 0, "a pick": 0, "a likely pick": 0}, {"plain": 0, "worst": 0, "top": 0}
    for sport, line in heavy.items():
        g = dict(GAMES[sport], **line)
        sh = K.shares(sport, g)
        cols, bets = K.columns(sport, sh), []
        for who, market in K.STEPS[sport]:
            m, _, over = market.partition(" ")
            for i, (team, side) in enumerate(((sh["fav"], "OVER"), (sh["dog"], "UNDER"), (sh["dog"], "OVER"))):
                bets.append((dict({"player": "A", "market": m, "side": side, "team": team, "line": 1.5 if over == "2+" else .5},
                                  **ROLE.get(who, {"pos": who})), .6 + .02 * i, f"{len(bets)}. {who} {market} {side} {team}"))
        for one, two in zip(bets, bets[1:]):
            s = _section(sport, g, [one, two])
            words, = [x for x in s["blocks"][0]["items"] if x.startswith("Holds up best")]
            name, low = re.match(r"Holds up best: (.+), never under (\d+)% in any kind of game", words).groups()
            cells = [int(c[:-1]) for r in s["blocks"][1]["rows"] if r[0] == name for c in r[2:]]
            likely = words.endswith("in any kind of game that is likely here.")
            assert likely == (min(cells) < int(low)) and int(low) in cells, (sport, words, cells)
            said["likely" if likely else "all"] += 1
        for bet, p, _w in bets:
            cells = K.cells(K.pick(sport, bet, p, sh))
            words = K.hurts_words(cells, p, cols)
            if words.startswith("Holds up in every kind of game"):
                low, likely = int(re.search(r"never under (\d+)%", words).group(1)), "that is likely here" in words
                assert likely == (int(f"{100 * min(cells):.0f}") < low), (sport, words, cells)
                said["a likely pick" if likely else "a pick"] += 1
            else:
                # …and "What hurts it most" is the lowest number of its own row, or says it is of the games likely here.
                worst, low, top, high = re.match(r"What hurts it most( of the games likely here)?: .+ \((\d+)% then\)\. "
                                                 r"Its best game( likely here)?: .+ \((\d+)%\)$", words).groups()
                ends = [int(f"{100 * end(cells):.0f}") for end in (min, max)]
                assert (bool(worst), bool(top)) == (ends[0] < int(low), ends[1] > int(high)), (sport, words, cells)
                hurt["worst" if worst else "plain"] += 1
                hurt["top"] += bool(top)
    assert all(v >= 5 for v in said.values()) and all(v >= 5 for v in hurt.values()), (said, hurt)


# --- the whole report ------------------------------------------------------------------------------

def _td(player, team, pos, p, odds):
    return {"player": player, "team": team, "opponent": "GB" if team == "DET" else "DET", "home": "DET", "away": "GB", "position": pos,
            "market": "anytime_td", "side": "YES", "line": .5, "odds": odds, "book": "FanDuel", "hit_prob": p, "prob": p, "model_prob": p,
            "has_market": True, "recommended": False, "game_date": "2099-10-25", "kickoff": "2099-10-25T13:00:00-04:00",
            "reasons": ["Leads his side near the goal line"]}


def _night(post="off", **env):
    """(report, the game's parlays, board): Packers at Lions, five picks and their parlays, by the site's own builders."""
    T = __import__("test_the_parlays_are_made_of_the_reports_picks")
    was = {k: os.environ.get(k) for k in ("QB_PARLAY_POST_LATE", "QB_REPORT_PICKS_POST", *env)}
    os.environ.update({"QB_PARLAY_POST_LATE": "off", "QB_REPORT_PICKS_POST": post}, **env)
    try:
        r, _ = T._nfl_result()
        r["touchdowns"] = [_td("Jahmyr Gibbs", "DET", "RB", .58, -150), _td("Josh Jacobs", "GB", "RB", .55, -130),
                           _td("Amon-Ra St. Brown", "DET", "WR", .44, 125), _td("Christian Watson", "GB", "WR", .40, 150)]
        r["game_parlays"] = GP.build(r, "nfl")
        rep = GR.build(T.NFL_GAME, r, sport="nfl", names={"GB": "Packers", "DET": "Lions"})
        return rep, GP.for_game(r, "DET", "GB"), r
    finally:
        for k, v in was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


NIGHT: dict = {}


def _once():
    if not NIGHT:
        NIGHT["rep"], NIGHT["x"], NIGHT["board"] = _night()
    return NIGHT["rep"], NIGHT["x"], NIGHT["board"]


def _kinds(rep):
    return next((s for s in rep["sections"] if s["key"] == "kinds"), None)


def test_it_stands_after_who_we_think_wins_and_only_once_the_picks_have_posted():
    rep, x, _ = _once()
    keys = [s["key"] for s in rep["sections"]]
    assert keys.index("kinds") == keys.index("verdict") + 1 and keys.count("kinds") == 1, keys
    card = next(s for s in rep["sections"] if s["key"] == "card")
    picks = [it["pick"] for b in card["blocks"] if b["type"] == "picks" for it in b["items"] if not it.get("read_only")]
    s = _kinds(rep)
    assert picks and [r[0] for r in s["blocks"][1]["rows"]] == picks, "the report's picks, in its order"
    n = sum(len(x.get(k) or []) for k in K.KINDS)
    assert n >= 5 and len(s["blocks"][2]["rows"]) == n and s["blocks"][2]["fold"] is True, "every parlay, one tap under"
    # Hours before kickoff the card says when its picks post, and nothing else on the report names one early.
    early, _, _ = _night(post="on")
    assert next(s for s in early["sections"] if s["key"] == "card")["blocks"][0].get("post_at"), "the fixture's game is far off"
    assert _kinds(early) is None and "holds up" not in GR.to_text(early).lower()


def test_a_card_its_row_in_the_grid_and_ask_say_one_number():
    from engine import askbot as A
    rep, x, _ = _once()
    by = {}
    for r in _kinds(rep)["blocks"][2]["rows"]:
        by.setdefault(r[1], []).append(r[2:])
    n = 0
    for k in K.KINDS:
        for t in x.get(k) or []:
            words = t["kinds"]["hurts"]
            lo, hi = re.findall(r"\((\d+%)", words)
            assert any(lo in cells and hi in cells for cells in by[f"{100 * t['joint']:.0f}%"]), (words, by)
            assert GP.card(t, 1, "two", "nfl")["script"] == words, "the report's card says it in place of the old line"
            told = A._game_ticket(t, "nfl", k, {"away": "GB", "home": "DET"})
            assert told["what_each_kind_of_game_does_to_it"] == words and "needs" not in told
            os.environ[K.SWITCH] = "off"
            try:                                             # off: Ask is told what it was told before there were any
                told = A._game_ticket(t, "nfl", k, {"away": "GB", "home": "DET"})
            finally:
                os.environ.pop(K.SWITCH)
            assert told.get("needs") == (t.get("script") or None) and not any("kind_of_game" in x for x in told), told
            n += 1
    assert n >= 5
    # A parlay whose kinds were not read keeps the older line, off the game its legs lean on.
    old = {"legs": [], "script": "a close game", "script_chance": .412, "kinds": {}}
    assert K.needs_words(old) == "What it needs: a close game — about 41% likely by the lines" and K.needs_words({"kinds": {}}) == ""


def test_the_copied_report_says_a_line_a_pick_not_ten_columns():
    rep, _x, _ = _once()
    text = GR.to_text(rep)
    at = text.upper().index("HOW EACH PICK HOLDS UP")
    part = text[at:].split("\n\n")[0:3]
    said = _kinds(rep)["blocks"][1]["heat"]["said"]
    assert all(x in text[at:] for x in said) and re.match(r".+, \d+%: \d+% (in|with) .+, \d+% (in|with) .+$", said[0]), said
    assert "Low-scoring\t" not in text and "DET by 15+" not in text, part


def test_nothing_that_posts_moves_and_one_word_turns_it_off():
    _rep, on, _ = _once()
    rep, off, _ = _night(QB_KINDS_OF_GAME="off")
    legs = lambda x: {k: [([(l["player"], l["market"], l["side"], l["line"], l["p"]) for l in t["legs"]], t["joint"],                # noqa: E731
                           t.get("script"), t.get("take_words")) for t in x.get(k) or []] for k in K.KINDS}
    assert legs(on) == legs(off) and sum(map(len, legs(on).values())) >= 5
    assert _kinds(rep) is None and not any("kinds" in t for k in K.KINDS for t in off.get(k) or [])
    assert all("What hurts it most" not in str(b) for s in rep["sections"] for b in s["blocks"])


def test_a_parlay_already_posted_keeps_the_words_it_posted_with():
    PC, EG = __import__("test_a_posted_parlay_never_changes"), __import__("test_each_game_gets_its_parlays")
    _b, x = PC._build(EG.board())
    first = [t["kinds"] for k in ("threes", "twos") for t in x.get(k) or []]
    assert first and all(k.get("hurts") for k in first), first
    posted = PC._posted(x)
    later = EG.board()
    for g in later["games"]:
        g["spread"], g["total"] = (-1 * g["spread"] if g.get("spread") else 9.5), (g.get("total") or 44.0) - 9
    _b2, y = PC._build(later, posted=posted)
    assert [t["kinds"] for k in ("threes", "twos") for t in y.get(k) or []] == first, "the line moved; what it said has not"


def test_a_posted_parlays_row_turns_round_with_the_favorite():
    """A close game's line crosses after its parlays posted: the kept chances were in the order of the hour they posted, and
    the grid's columns in today's, so a Lions back's parlay read best with the Giants winning by 15."""
    back = [(_bet("Jahmyr Gibbs", "DET", "rush_yds", 79.5, "RB"), .64, "Jahmyr Gibbs over 79.5 rushing yards"),
            (_bet("Jahmyr Gibbs", "DET", "rush_att", 15.5, "RB"), .60, "Jahmyr Gibbs over 15.5 carries")]
    for sport, legs, before, after in (
            ("nfl", back, {"spread": -1.5}, {"spread": 1.5}),
            ("nhl", [(_bet("Jack Hughes", "NJD", "points", .5, "C"), .62, "a"), (_bet("Nico Hischier", "NJD", "assists", .5, "C"), .5, "b")],
             {"home_ml": -115, "away_ml": -105}, {"home_ml": 105, "away_ml": -125})):
        g = GAMES[sport]
        t = {"legs": [dict(b, p=p) for b, p, _w in legs], "joint": .42, "independent": .384}
        assert K.attach({"home": g["home"], "away": g["away"], "twos": [t]}, sport, {"games": [dict(g, **before)]}) == 1
        rows = []
        for moved in (before, after):
            s = _section(sport, dict(g, **moved), legs, [GP.card(t, 1, "two", sport)])
            grid = s["blocks"][2]
            rows.append(dict(zip(grid["head"], grid["rows"][0])))
        assert rows[0] == rows[1], (sport, "each kind of game says the chance it said when the parlay posted", rows)
        mine, theirs = (max(int(v[:-1]) for k, v in rows[1].items() if k.startswith(f"{x} by")) for x in (g["home"], g["away"]))
        assert mine > theirs, (sport, "his side's wins are his parlay's best games", rows[1])
    # One kept before the favorite was: left as it stands.
    assert K.turned([1, 2, 3, 4, 5, 6], None, {"fav": "A", "margin": [0] * 4}) == [1, 2, 3, 4, 5, 6]
    assert K.turned([1, 2, 3, 4, 5, 6], "B", {"fav": "A", "margin": [0] * 4}) == [4, 3, 2, 1, 5, 6]


def test_a_report_it_cannot_read_stands_without_one():
    rep, x, board = _once()
    was, out = K.columns, io.StringIO()
    K.columns = lambda *a: 1 / 0
    try:
        with redirect_stdout(out):
            broken, _x, _ = _night()
            t = _ticket((0, 1), .4)
            K.attach({"home": "DET", "away": "NYG", "twos": [t]}, "nfl", {"games": [LIONS]})
    finally:
        K.columns = was
    assert _kinds(broken) is None and t["kinds"] == {}, "no words rather than wrong ones"
    assert [s["key"] for s in broken["sections"]] == [s["key"] for s in rep["sections"] if s["key"] != "kinds"]
    assert "how its picks hold up not written for GB@DET" in out.getvalue() and "kinds of game not read" in out.getvalue()


# --- the page ---------------------------------------------------------------------------------------

BEFORE = """
const window = {}, esc = (s) => String(s == null ? "" : s), escapeHtml = esc, escapeAttr = esc, slugify = esc;
const teamName = (t) => ({ DET: "Lions", GB: "Packers", NYG: "Giants", NJD: "Devils", NYR: "Rangers" }[t] || t), teamMarkIn = (s, t) => `[${s} ${t}]`;
const playerAvatar = () => "", betMark = () => "", american = (o) => String(o), chanceRing = () => "", icon = (n) => `[${n}]`;
const team = (t) => ({ id: t, primary: "#224466" }), teamsForSport = () => ({}), teamMark = () => "";
"""


def _node(js):
    # (On its standard input: the page's script and a report are longer together than one argument may be.)
    out = subprocess.run([shutil.which("node") or "/opt/node22/bin/node", "-"], input=BEFORE + js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def _draw(section, results=None):
    rep = {"title": "T", "sport": "nfl", "sections": [section]}
    return _node(REPORT.read_text(encoding="utf-8") + "\nconst R = %s; if (R) { R.grade = () => ({}); R.ticket = () => ({}); R.words = () => ''; }"
                 "process.stdout.write(JSON.stringify([window.QBReport.html(%s, { sport: 'nfl', parlays: null, results: R }), window.QBReport.toText(%s, '')]));"
                 % (json.dumps(results), json.dumps(rep, default=str), json.dumps(rep, default=str)))


CELL = re.compile(r'<span class="gr-heat-c ([^"]*)" role="cell">([^<]*)</span>')


def test_the_grid_colours_each_cell_by_how_far_it_moves():
    s = _section("nfl", LIONS, CARD)
    html, text = _draw(s)
    grid = s["blocks"][1]
    cls = {2: "u2", 1: "u1", 0: "", -1: "d1", -2: "d2"}
    want = [(cls[t], c) for row, tone in zip(grid["rows"], grid["heat"]["tone"]) for c, t in zip(row[2:], tone)]
    got = [(a.strip(), b) for a, b in CELL.findall(html)]
    assert got == want and len({a for a, _ in got}) == 5, (got, want)
    assert re.findall(r'role="columnheader" aria-colspan="(\d)"[^>]*>([^<]*)<', html) == [
        ("3", "[nfl DET]DET wins by"), ("3", "[nfl NYG]NYG wins by"), ("2", "Scoring")], html[:1500]
    bars = [int(x) for x in re.findall(r'<i style="height:(\d+)%"></i>', html)]
    often = grid["heat"]["often"]
    assert len(bars) == 8 and max(bars) == 100 and bars.index(100) == often.index(max(often)), (bars, often)
    assert "gr-heat-was" not in html and " was" not in " ".join(a for a, _ in got), "nothing has happened yet"
    # The copied text: a line a pick, the engine's own words.
    assert all(x in text for x in grid["heat"]["said"]) and "82%\t" not in text and "15+" not in text.replace("15 or more", ""), text


def test_a_finished_game_outlines_the_kind_it_was():
    s = _section("nfl", LIONS, CARD[:1])

    def was(home, away):
        html = _draw(s, {"sport": "nfl", "home": "DET", "away": "NYG", "date": "2026-12-28", "final": {"home": home, "away": away}})[0]
        words = re.search(r'<p class="gr-heat-was">([^<]*)</p>', html)
        return [i for i, (a, _) in enumerate(CELL.findall(html)) if "was" in a.split()], words.group(1) if words else ""
    # 28 December: Lions 17, Giants 10, 50.5 expected.
    assert was(17, 10) == ([2, 6], "What it turned out to be: Lions by 7 and low-scoring, 27 in all. The outlined columns are that kind of game.")
    assert was(14, 45) == ([5], "What it turned out to be: Giants by 31. The outlined columns are that kind of game.")
    assert was(41, 30) == ([1, 7], "What it turned out to be: Lions by 11 and high-scoring, 71 in all. The outlined columns are that kind of game.")
    assert was(24, 24) == ([], ""), "a tie at the usual total was none of them"
    assert was(20, 20)[0] == [6] and was(None, None) == ([], "")
    assert [was(*x)[0] for x in ((30, 15), (29, 15), (31, 23), (30, 23), (24, 23))] == [[0], [1], [1], [2], [2]], "each cut's own margin"
    # Hockey counts goals.
    nhl = [({"player": "Jesper Bratt", "team": "NJD", "market": "points", "side": "OVER", "line": .5, "position": "LW"}, .62, "Bratt over .5")]
    html = _draw(_section("nhl", GAMES["nhl"], nhl), {"sport": "nhl", "home": "NJD", "away": "NYR", "final": {"home": 1, "away": 3}})[0]
    assert [i for i, (a, _) in enumerate(CELL.findall(html)) if "was" in a.split()] == [2, 4] and "Rangers by 2" in html, html[-600:]


def test_a_measured_parlay_names_one_best_game_not_two():
    """And who wants whose win comes from the numbers. A card read "What hurts it most: a low-scoring game" and, four lines
    down, "Tucker Kraft needs GB chasing or trading scores", which ten seasons say he does not."""
    from engine import gameparlays as GP
    legs = [dict(CARD[1][0], p=.66), dict(_bet("Cam Skattebo", "NYG", "rush_yds", 54.5, "RB"), p=.64), dict(_bet("Jahmyr Gibbs", "DET", "rush_yds", 64.5, "RB"), p=.66)]
    old = "Cam Skattebo needs NYG ahead, and Jahmyr Gibbs needs DET ahead: the scripts pull apart, so a close game suits this ticket best"
    assert GP.pulled_apart(legs, [GP.script_need(l, LIONS) for l in legs]) == old, GP.pulled_apart(legs, [GP.script_need(l, LIONS) for l in legs])
    mine = lambda **x: dict({"legs": legs, "joint": .3, "caveats": [old, "Both need yards."]}, **x)             # noqa: E731
    entry = {"home": "DET", "away": "NYG", "threes": [mine()], "twos": [mine(kinds={})]}
    assert K.attach(entry, "nfl", {"games": [LIONS]}) == 1
    said = entry["threes"][0]
    assert "Its best game: a high-scoring one" in said["kinds"]["hurts"], said["kinds"]
    # The passer too: a beaten side's passer goes under more often than over (44 in 100 for one we put at 62).
    both = "J.J. McCarthy and Cam Skattebo do best with NYG winning and Jahmyr Gibbs with DET winning, so no one result suits every leg"
    assert said["caveats"] == [both, "Both need yards."], said["caveats"]
    # One posted before it was measured, one nothing is known of, and all of them with the part off, keep their words.
    assert entry["twos"][0]["caveats"][0] == old
    blind = {"home": "DET", "away": "NYG", "threes": [mine()]}
    assert K.attach(blind, "nfl", {"games": [dict(LIONS, spread=None)]}) == 0 and blind["threes"][0]["caveats"][0] == old
    was = os.environ.pop(K.SWITCH, None)
    os.environ[K.SWITCH] = "off"
    try:
        off = {"home": "DET", "away": "NYG", "threes": [mine()]}
        assert K.attach(off, "nfl", {"games": [LIONS]}) == 0 and off["threes"][0]["caveats"][0] == old
    finally:
        os.environ.pop(K.SWITCH)
        if was is not None:
            os.environ[K.SWITCH] = was


def test_only_legs_the_numbers_set_against_each_other_are_said_to_want_opposite_results():
    from engine import gameparlays as GP
    sh, cut = K.shares("nfl", LIONS), K.WANTS
    leg = lambda n, t, m, l, pos, p=.64, side="OVER": dict(_bet(n, t, m, l, pos), p=p, side=side)                 # noqa: E731
    skat, gibbs = leg("Cam Skattebo", "NYG", "rush_yds", 54.5, "RB"), leg("Jahmyr Gibbs", "DET", "rush_yds", 64.5, "RB")
    nab, brown = leg("Malik Nabers", "NYG", "receptions", 4.5, "WR"), leg("Amon-Ra St. Brown", "DET", "receptions", 5.5, "WR")
    # Two catchers from opposite sides: the rule of thumb set them against each other, the numbers do not.
    assert "chasing or trading scores" in GP.pulled_apart([nab, brown], [GP.script_need(x, LIONS) for x in (nab, brown)])
    assert K.apart_words("nfl", [nab, brown], sh) == "" == K.apart_words("nfl", [nab, gibbs], sh) == K.apart_words("nfl", [skat], sh)
    # Two backs do want opposite results; an under wants what its over does not; two on one side are said together.
    assert K.apart_words("nfl", [gibbs, nab, skat], sh).startswith("Cam Skattebo does best with NYG winning and Jahmyr Gibbs with DET winning, so")
    tracy, under = leg("Tyrone Tracy Jr.", "NYG", "rush_att", 7.5, "RB"), leg("Jahmyr Gibbs", "DET", "rush_yds", 84.5, "RB", side="UNDER")
    assert K.apart_words("nfl", [under, skat], sh) == ""
    assert K.apart_words("nfl", [skat, tracy, gibbs], sh).startswith("Cam Skattebo and Tyrone Tracy Jr. do best with NYG winning and Jahmyr Gibbs with")
    for one in (skat, gibbs, nab, brown):
        got, k = K.pick("nfl", one, one["p"], sh)["margin"], 3
        won = [sum(p * w for p, w in zip(got[a:b], sh["margin"][a:b])) / sum(sh["margin"][a:b]) for a, b in ((0, k), (k, 6))]
        assert (abs(won[0] - won[1]) >= cut) == (one in (skat, gibbs)), (one["player"], won)
    # On the board: the old line goes, nothing is put in its place where nothing was measured, scorers are left alone.
    old = "Malik Nabers needs NYG chasing or trading scores, and Amon-Ra St. Brown needs DET chasing or trading scores: " + GP.PULL_APART
    td = [leg("Cam Skattebo", "NYG", "anytime_td", .5, "RB", .45), leg("Jahmyr Gibbs", "DET", "anytime_td", .5, "RB", .6)]
    assert K.apart_words("nfl", td, sh), "each scores more when his side wins"
    entry = {"home": "DET", "away": "NYG", "twos": [{"legs": [nab, brown], "joint": .41, "caveats": [old]}, {"legs": [nab, brown], "joint": .41}],
             "scorers": [{"legs": td, "joint": .27, "caveats": ["Both need a score."]}]}
    assert K.attach(entry, "nfl", {"games": [LIONS]}) == 3
    assert [t["caveats"] for t in entry["twos"]] == [[], []] and entry["scorers"][0]["caveats"] == ["Both need a score."], entry


def test_a_parlays_card_says_it_once_on_every_page():
    t = {"legs": [dict(CARD[i][0], p=CARD[i][1], why=["He is thrown to."]) for i in (1, 3)], "joint": .449, "independent": .449,
         "script": "a close game", "script_chance": .41, "naive_words": "+110", "naive_dec": 2.1, "take_words": "+150", "fair_words": "+138",
         "caveats": ["Both need yards."]}
    K.attach({"home": "DET", "away": "NYG", "twos": [t]}, "nfl", {"games": [LIONS]})
    hurts, old = t["kinds"]["hurts"], dict(t, kinds={})
    page = REPORT.read_text(encoding="utf-8")
    card = lambda x: _node(page + "process.stdout.write(JSON.stringify(window.QBReport.gameTickets(%s, 'nfl', {})));" % json.dumps(      # noqa: E731
        {"away": "NYG", "home": "DET", "twos": [x], "threes": [], "scorers": []}))
    new, was = card(t), card(old)
    assert new.count(hurts) == 1 and "What it needs" not in new, new
    assert was.count("What it needs: a close game — about 41% likely by the lines") == 1 and "What hurts it most" not in was, was
    src = PARLAYS.read_text(encoding="utf-8")
    at, to = src.index("function bpTogetherWords(t)"), src.index("//: The same players at easier numbers")
    why = lambda x: _node("const MINUS = '−', _bpWhyOpen = new Set(), bpPct = (v) => `${Math.round(100 * v)}%`, bpLegGames = () => ['g'],"          # noqa: E731
                          " bpLegWords = (l) => l.player;" + src[at:to] + "process.stdout.write(JSON.stringify(bpWhyHTML(%s)));" % json.dumps(x))
    new, was = why(t), why(old)
    risks = new[new.index("What could go wrong"):]
    assert risks.index(hurts) < risks.index("Both need yards.") and new.count(hurts) == 1 and "The game it needs" not in new, new
    assert "The game it needs: a close game, about 41% likely by the lines." in was and "What hurts it most" not in was, was


def test_in_a_browser_no_cell_is_cut_faint_or_over_another():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    look = __import__("test_the_pages_show_a_parlays_safer_version").LOOK.replace("'.gr-safer, .bp-safer'", "'.gr-heat-wrap'")
    assert ".gr-heat-wrap" in look
    rep, x, _ = _once()
    rep = json.loads(json.dumps(rep, default=str))
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}/"

    def route(q):
        if not q.request.url.startswith(base):
            return q.abort()
        if "/api/billing/status" in q.request.url:
            return q.fulfill(status=200, content_type="application/json", body='{"paywall": false, "account_wall": false, "entitled": true}')
        return q.continue_()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                # A small phone, a phone, the owner's phone opened upright and on its side, a computer.
                for (w, h), theme in (((320, 700), "dark"), ((390, 844), "light"), ((669, 825), "dark"), ((951, 543), "light"), ((1280, 900), "dark")):
                    touch = w < 1000
                    page = browser.new_context(viewport={"width": w, "height": h}, service_workers="block", is_mobile=touch, has_touch=touch,
                                               device_scale_factor=2 if touch else 1).new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.route("**/*", route)
                    page.add_init_script(f"try {{ localStorage.setItem('ge-theme', '{theme}'); localStorage.setItem('qb_intro_v1', '1'); "
                                         "localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.goto(f"{base}index.html?sport=nfl#edge", wait_until="load")
                    page.evaluate("loadReport().then(() => null)")
                    page.evaluate("document.fonts.ready.then(() => null)")
                    got = page.evaluate("""([rep, x]) => {
                      const R = { sport: 'nfl', home: 'DET', away: 'GB', final: { home: 13, away: 17 }, date: '2099-10-25', grade: () => ({}), ticket: () => ({}), words: () => '' };
                      const v = document.querySelector('main .view.active') || document.querySelector('main');
                      v.innerHTML = '<div id="zz">' + QBReport.html(rep, { sport: 'nfl', parlays: x, results: R }) + '</div>';
                      v.querySelectorAll('#gr-kinds details').forEach((d) => { d.open = true; });
                      const root = v.querySelector('#gr-kinds');
                      return { cells: root.querySelectorAll('.gr-heat-c').length, outlined: root.querySelectorAll('.gr-heat-c.was').length,
                        tight: [...root.querySelectorAll('.gr-heat-c, .gr-heat-s, .gr-heat-g, .gr-heat-name')].filter((e) => e.scrollWidth > e.clientWidth + 1)
                          .map((e) => e.innerText.trim()), wide: document.documentElement.scrollWidth - innerWidth }; }""", [rep, x])
                    page.wait_for_timeout(400)
                    got.update(page.locator("#gr-kinds").evaluate(look))
                    rows = len(_kinds(rep)["blocks"][1]["rows"]) + len(_kinds(rep)["blocks"][2]["rows"])
                    assert got["cells"] == 8 * rows and got["outlined"] == rows * 2 and got["words"] > 9 * rows, (w, theme, got)
                    assert not (got["cut"] or got["over"] or got["faint"] or got["tight"]) and got["wide"] <= 0, (w, theme, got)
                    if os.environ.get("QB_SHOT"):
                        page.locator("#gr-kinds").screenshot(path=f"{os.environ['QB_SHOT']}{w}_{theme}.png")
                    assert not errors, errors
                    page.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
