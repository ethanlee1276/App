"""HOW A PICK HOLDS UP IN EACH KIND OF GAME: a blowout either way, a close one, a low-scoring one, a high-scoring one
(29 December 2026).

The owner sent the research they bet the Giants at Lions game with; six of its seven legs came in and every
player-prop parlay of ours in that game lost: "use this example as a way to learn and build and grow and do better for
our game reports." It said of each leg what kills it. Ours never did. All four of our legs that night (Nabers catches,
McCarthy and Goff passing yards, Gibbs rushing and receiving yards) needed points, the line said 50.5, and 27 were
scored: nothing on the report said the whole card hung on one thing. This module says it, for every pick and parlay.

WHERE THE NUMBERS COME FROM. Every player-game on file: each man's over at 60, 75, 90 and 105% of his own recent form,
in each kind of game against all his games, as a step on the log-odds scale. Ten NFL seasons (2015 to 2026), five NBA
seasons (108,747 player-games), this college basketball season (26,070), three NHL seasons (115,967) and twelve of
baseball (464,755 hitters' games and 51,553 starts, each against what he should do that night).

DO THEY HOLD? The steps from the seasons before were tried on THIS season's graded bets (every one we priced, the near
misses that never posted among them) at the prices they were taken at, told only what kind of game it turned out to be
(the lower the log loss, the better the chances):

    NFL     7,183 picks    as priced .6704    with the steps .6510
    NBA    12,442 picks    as priced .6719    with the steps .6619
    NHL     8,295 picks    as priced .6516    with the steps .6162
    MLB     9,358 picks    as priced .5764    with the steps .5615  (last season's, 25 July to 27 September)

NFL backs' rushing overs landed 40.3% of the time when their team lost by 15 or more, where the price said 56.6 and the
steps say 35.3. NBA starters' overs landed 42.2% when theirs did, where the price said 57.4 and the steps say 43.0.
Hockey points overs landed 33.2% in games of four goals or fewer, where the price said 56.3 and the steps say 37.8.
Baseball hitters' overs landed 51.3% when their side lost by five or more, where the price said 60.4 and the steps 50.7.

CHECKED BY ANOTHER HAND the same day, each distinct bet once, its game read off the box scores: NFL 10,521 bets .6547 to
.6323, NBA 15,848 .6717 to .6614 (the 8,383 we posted .6601 to .6498), NHL 9,279 .6445 to .6079, college basketball 824
.6826 to .6763 (its table was measured on these same games). With the spread and the total already in a man's chance the
steps are as large as these (NFL 1.03 times, NBA the same or a little more), so a big favorite's back is not counted
twice. And 3,416 of our own graded parlays moved as their rows say: 1.19 times as far by the margin (+-.21), .99 by the
scoring (+-.20).

WHAT IT IS NOT. Nobody knows before a game which kind it will be, and the average over all of them is the pick's own
chance, as it was: no pick, price, stake or parlay moves for this. It is what a reader wants to know before betting two
or three of them together.

Off without a deploy: ``sudo ./deploy/setenv.sh QB_KINDS_OF_GAME off``."""
from __future__ import annotations

import math
import os
from statistics import NormalDist

SWITCH = "QB_KINDS_OF_GAME"

FOOTBALL = ("nfl", "cfb")
HOOPS = ("nba", "cbb")
#: The leagues with a measured table. (UFC has no such games.)
SPORTS = FOOTBALL + HOOPS + ("nhl", "mlb")
#: Hockey's and baseball's spread is a fixed line, never a margin, and their low- and high-scoring games are a count.
COUNTED = ("nhl", "mlb")

#: Where the winning margins are cut, from a rout to a close one.
MARGIN_CUTS = {**{s: (15, 8, 1) for s in FOOTBALL + HOOPS}, "nhl": (3, 1), "mlb": (5, 2, 1)}
#: How far under or over the line a total has to land to be a low- or a high-scoring game; hockey's are goals.
TOTAL_CUT = {"nfl": 10, "cfb": 10, "nba": 14, "cbb": 14}
GOALS_LOW, GOALS_HIGH = 4, 8
RUNS_LOW, RUNS_HIGH = 5, 12
#: (low, high, what is counted) of each such league.
COUNTS = {"nhl": (GOALS_LOW, GOALS_HIGH, "goals"), "mlb": (RUNS_LOW, RUNS_HIGH, "runs")}
#: How often each happens (low, high). NFL: of 3,267 games since 2015, 21.9% landed 10 or more under the closing total
#: and 22.7% 10 or more over, and the same at a low, a middling and a high total. College football: its totals land
#: 15.75 points off their closing total: of 4,590 games of 2021 to 2025, 26.1% landed 10 or more under and 26.1% 10 or
#: more over, and which way goes with the total itself (CFB_TOTALS). Basketball: 23.9% and 21.5% of 5,341
#: NBA games landed 14 or more off what the two teams usually score.
TOTAL_SHARES = {"nfl": (0.219, 0.227), "cfb": (0.261, 0.261), "nba": (0.225, 0.225), "cbb": (0.225, 0.225)}
#: College football's by where its total is put: (under this total, (low, high)). 687, 1,227, 1,424 and 1,252 games. A
#: total of 58 or more lands low far oftener than high, and 2021 to 2023 and 2024 to 2025 each say so (31.4% and 32.5%
#: low, 23.1% and 23.0% high); under 46 both say the opposite (20.7% and 20.6% low).
CFB_TOTALS = ((46, (0.207, 0.255)), (52, (0.243, 0.295)), (58, (0.254, 0.262)), (999, (0.317, 0.231)))
#: Hockey's go with its line. 3,188 games: 23.3% had four goals or fewer and 24.8% eight or more, a little less at each
#: end than goals falling at random would give at their average of 6.2 (25.9% and 28.4%): those two ratios.
GOALS_TIGHTER = (0.90, 0.87)
#: Baseball's runs come in bunches: they vary 2.15 times as much as their average (27,622 games, 2015 to 2026: 24.2% had
#: five runs or fewer and 25.7% twelve or more; this says 24.1% and 25.7% at their average of 9.0, 10.4% and 45.3% for
#: Colorado's games, where it was 11.9% and 45.8%). A total's line is the middle game, and the average is .45 above it.
RUNS_WIDE, RUNS_SKEW, RUNS_LOW_FIT = 2.15, 0.45, 1.07
#: How far a margin lands from its line, for a game our own simulation has not played (the NFL's is gamebets', college
#: football's 15.3 off the closing spread in 4,590 games of 2021 to 2025, 15.0 to 15.6 a season; our own ratings miss by
#: 16.5). Hockey's is what gives an even game a three-goal margin 39.5% of the time, as 3,188
#: games had. Baseball's gives an even game 28% one-run finals and 28% by five or more: 28.0% and 27.9% of 27,622. The NBA's
#: goes with its SHAPE below: with it 13.4 fits the last four seasons (they land 13.3 off their closing line).
MARGIN_SD = {"nfl": 13.5, "cfb": 15.3, "nba": 13.4, "cbb": 12.0, "nhl": 2.94, "mlb": 4.2}

#: THE TABLES. {(who, market): (margins, totals)}. Margins from his own team's side: won by 15 or more, by 8 to 14, by
#: 1 to 7, lost by 1 to 7, by 8 to 14, by 15 or more. Totals: low-scoring, the usual, high-scoring. Each number is what
#: that kind of game adds to the log-odds of his over, the average over all his games being nothing: +0.40 takes a 60%
#: over to 69%, -0.40 to 50%. The error on each is .03 to .08 for football's backs and catchers, .02 to .05 for the
#: NBA's starters and .03 to .06 for hockey's forwards.
#:
#: FOOTBALL (2015 to 2026, 1,827 to 13,358 player-games a line; RB backs, WT receivers and tight ends, QB passers with 22
#: attempts or more a game, K kickers, LB and DB tacklers). College football has its own (CFB_STEPS).
#: What it overturned: a rout does NOT send garbage-time catches to the team behind (its receivers' yards fall most of
#: all then), and the back of the team that wins big has his BEST night for yards and touchdowns, not a risky one.
FOOTBALL_STEPS = {
    ("RB", "rush_att"): ((+0.66, +0.78, +0.37, -0.20, -0.56, -1.03), (+0.04, -0.02, +0.02)),
    ("RB", "rush_yds"): ((+0.77, +0.50, +0.22, -0.25, -0.43, -0.91), (-0.13, -0.02, +0.17)),
    ("RB", "receptions"): ((-0.35, -0.21, -0.03, +0.25, +0.24, -0.01), (-0.02, -0.02, +0.07)),
    ("RB", "rec_yds"): ((-0.09, -0.29, +0.05, +0.13, +0.15, -0.09), (-0.09, -0.02, +0.15)),
    ("RB", "rush_rec_yds"): ((+0.56, +0.39, +0.23, -0.15, -0.29, -0.85), (-0.17, -0.03, +0.22)),
    ("RB", "anytime_td"): ((+0.74, +0.41, +0.15, -0.12, -0.61, -1.07), (-0.64, 0.0, +0.51)),
    ("WT", "receptions"): ((-0.08, -0.07, +0.07, +0.09, +0.06, -0.19), (-0.24, -0.01, +0.26)),
    ("WT", "rec_yds"): ((+0.07, -0.02, +0.08, +0.07, +0.01, -0.36), (-0.37, 0.0, +0.36)),
    ("WT", "anytime_td"): ((+0.54, +0.10, +0.09, -0.05, -0.27, -0.75), (-0.69, -0.02, +0.53)),
    ("QB", "pass_att"): ((-0.62, -0.34, +0.20, +0.53, +0.41, -0.31), (-0.22, 0.0, +0.21)),
    ("QB", "pass_cmp"): ((-0.14, -0.24, +0.20, +0.31, +0.16, -0.51), (-0.36, -0.01, +0.41)),
    ("QB", "pass_yds"): ((+0.11, -0.12, +0.23, +0.29, +0.02, -0.84), (-0.69, +0.01, +0.76)),
    ("QB", "pass_td 1+"): ((+0.90, +0.32, +0.37, -0.03, -0.27, -1.16), (-0.90, +0.09, +1.15)),
    ("QB", "pass_td 2+"): ((+0.90, +0.20, +0.13, -0.03, -0.39, -1.42), (-1.31, -0.02, +1.14)),
    ("QB", "rush_att"): ((-0.20, +0.62, +0.57, -0.10, -0.39, -0.74), (-0.11, +0.02, +0.05)),
    ("QB", "rush_yds"): ((-0.11, +0.02, +0.05, +0.14, +0.12, -0.33), (-0.19, +0.01, +0.18)),
    ("QB", "anytime_td"): ((+0.22, +0.37, +0.08, -0.12, -0.34, -0.39), (-0.81, +0.03, +0.47)),
    # …and the rest: a passer's interceptions (5,768), a kicker's points and field goals (5,920), tackles (12,723 and
    # 16,202 player-games).
    ("QB", "pass_int"): ((-0.93, -0.54, -0.19, +0.29, +0.67, +0.79), (+0.12, -0.04, -0.03)),
    ("K", "kick_pts"): ((+1.03, +0.64, +0.62, -0.15, -0.88, -1.53), (-0.53, +0.03, +0.44)),
    ("K", "fg_made"): ((+0.30, +0.38, +0.54, -0.05, -0.59, -1.10), (-0.09, +0.07, -0.08)),
    ("LB", "tackles_ast"): ((-0.37, -0.16, +0.02, +0.12, +0.13, +0.12), (0.0, 0.0, 0.0)),
    ("DB", "tackles_ast"): ((-0.38, -0.08, +0.01, +0.17, +0.04, +0.13), (-0.10, -0.01, +0.11)),
}
#: COLLEGE FOOTBALL (29 December 2026; 2021 to 2026, 3,820 to 19,685 player-games a line, measured the NFL's way, the
#: errors .03 to .12). Each half of a line, the margins and the totals, was fitted on 2021 to 2023 and checked on the
#: seasons since, then the other way round, and replaces the NFL's only where it beat it both times: 18 of the 36 halves.
#: The rest keep the NFL's, and so do kickers and tacklers, never measured here. On 6,909 of our own graded college props
#: this season, each at the kind of game it turned out to be, the college numbers say more than the NFL's (log loss .6458
#: against .6485, the price alone .6512), before 25 November and since; fitted again without a game of 2026, .6462.
#: THE DIFFERENCE THAT MATTERS: a college sack counts as the quarterback's own run, so his runs rise in a loss and his
#: yards fall, where the NFL's do the opposite; and a college back sits once a rout is won.
_N = FOOTBALL_STEPS
CFB_STEPS = {
    **FOOTBALL_STEPS,
    ("RB", "rush_att"): ((+0.22, +0.66, +0.39, -0.06, -0.33, -0.67), _N[("RB", "rush_att")][1]),
    ("RB", "rush_yds"): ((+0.51, +0.50, +0.21, -0.20, -0.37, -0.76), _N[("RB", "rush_yds")][1]),
    ("RB", "rec_yds"): (_N[("RB", "rec_yds")][0], (-0.25, -0.02, +0.26)),
    ("RB", "rush_rec_yds"): ((+0.46, +0.47, +0.22, -0.15, -0.30, -0.75), (-0.21, 0.0, +0.21)),
    ("RB", "anytime_td"): ((+0.68, +0.26, +0.11, -0.17, -0.45, -0.93), _N[("RB", "anytime_td")][1]),
    ("WT", "rec_yds"): (_N[("WT", "rec_yds")][0], (-0.30, -0.02, +0.32)),
    ("WT", "anytime_td"): ((+0.39, +0.14, +0.08, -0.05, -0.33, -0.58), (-0.48, 0.0, +0.40)),
    ("QB", "pass_td 1+"): ((+0.85, +0.42, +0.21, +0.12, -0.19, -0.97), (-0.63, +0.02, +0.89)),
    ("QB", "pass_td 2+"): (_N[("QB", "pass_td 2+")][0], (-0.92, -0.03, +0.91)),
    ("QB", "rush_att"): ((-0.52, +0.24, +0.32, +0.39, +0.23, -0.21), (+0.08, -0.07, +0.05)),
    ("QB", "rush_yds"): ((+0.28, +0.29, +0.24, +0.06, -0.28, -0.72), _N[("QB", "rush_yds")][1]),
    ("QB", "anytime_td"): ((+0.38, +0.32, +0.23, -0.07, -0.36, -0.87), (-0.46, +0.01, +0.39)),
    ("QB", "pass_int"): ((-0.76, -0.49, -0.17, +0.39, +0.71, +0.63), _N[("QB", "pass_int")][1]),
}
#: THE NBA (2022-23 to this season). A starter is a man at STARTER_MIN minutes or more over his recent games. His overs die
#: when his team loses by 15 or more (he sits: .911 of his usual minutes) and hardly move when it wins by that much.
#: Rebounds go the other way from points in a low-scoring game: more misses.
NBA_STEPS = {
    ("starter", "pts"): ((+0.12, +0.26, +0.25, +0.13, -0.12, -0.68), (-0.36, +0.01, +0.40)),
    ("starter", "reb"): ((-0.06, +0.23, +0.25, +0.13, -0.06, -0.54), (+0.16, -0.02, -0.12)),
    ("starter", "ast"): ((+0.16, +0.22, +0.10, +0.08, -0.06, -0.55), (-0.26, +0.02, +0.26)),
    ("starter", "fg3m"): ((+0.23, +0.14, +0.11, +0.06, -0.12, -0.48), (-0.24, -0.01, +0.29)),
    ("starter", "stl"): ((+0.06, +0.13, +0.09, +0.05, -0.08, -0.29), (+0.02, +0.01, -0.04)),
    ("starter", "blk"): ((+0.04, +0.13, +0.18, +0.02, -0.12, -0.35), (+0.10, -0.02, -0.05)),
    ("starter", "pra"): ((+0.15, +0.37, +0.33, +0.16, -0.13, -0.85), (-0.29, 0.0, +0.34)),
    ("starter", "reb_ast"): ((+0.07, +0.29, +0.25, +0.16, -0.08, -0.71), (-0.02, -0.02, +0.07)),
    ("starter", "pts_reb"): ((+0.10, +0.33, +0.31, +0.16, -0.12, -0.78), (-0.25, 0.0, +0.30)),
    ("starter", "pts_ast"): ((+0.18, +0.33, +0.27, +0.13, -0.12, -0.77), (-0.39, +0.02, +0.44)),
    ("starter", "tov"): ((-0.33, -0.04, +0.08, +0.09, +0.14, +0.06), (+0.10, 0.0, -0.10)),
    ("role", "pts"): ((+0.28, +0.10, +0.02, -0.06, -0.10, -0.21), (-0.27, +0.01, +0.27)),
    ("role", "reb"): ((+0.12, +0.12, +0.08, +0.03, -0.10, -0.23), (+0.13, -0.03, -0.07)),
    ("role", "ast"): ((+0.29, +0.06, +0.02, -0.05, -0.13, -0.16), (-0.27, +0.01, +0.27)),
    ("role", "fg3m"): ((+0.27, +0.06, +0.01, -0.03, -0.09, -0.22), (-0.23, +0.01, +0.23)),
    ("role", "stl"): ((+0.16, +0.06, -0.01, -0.05, -0.01, -0.14), (+0.03, 0.0, -0.04)),
    ("role", "blk"): ((+0.10, +0.10, +0.08, +0.04, -0.06, -0.26), (+0.08, -0.02, -0.03)),
    ("role", "pra"): ((+0.34, +0.14, +0.07, -0.05, -0.14, -0.30), (-0.20, 0.0, +0.22)),
    ("role", "reb_ast"): ((+0.25, +0.15, +0.06, 0.0, -0.13, -0.28), (0.0, -0.02, +0.06)),
    ("role", "pts_reb"): ((+0.28, +0.11, +0.06, -0.05, -0.11, -0.26), (-0.17, 0.0, +0.19)),
    ("role", "pts_ast"): ((+0.34, +0.12, +0.03, -0.07, -0.10, -0.26), (-0.31, +0.01, +0.31)),
    ("role", "tov"): ((-0.07, -0.06, -0.04, -0.01, +0.04, +0.12), (+0.08, 0.0, -0.07)),
}
#: COLLEGE BASKETBALL (this season only, 1,398 games, so its errors are twice the NBA's): the same shape, a little stronger.
CBB_STEPS = {
    ("starter", "pts"): ((+0.28, +0.31, +0.33, +0.05, -0.13, -0.67), (-0.49, +0.04, +0.67)),
    ("starter", "reb"): ((+0.16, +0.20, +0.23, +0.15, +0.02, -0.62), (+0.12, -0.07, +0.06)),
    ("starter", "ast"): ((+0.62, +0.16, +0.05, -0.16, -0.15, -0.62), (-0.22, -0.02, +0.43)),
    ("starter", "fg3m"): ((+0.28, +0.19, +0.15, -0.04, -0.17, -0.41), (-0.31, +0.03, +0.37)),
    ("starter", "stl"): ((+0.28, +0.01, +0.06, -0.02, -0.05, -0.31), (+0.03, +0.03, -0.16)),
    ("starter", "blk"): ((+0.13, +0.03, +0.24, +0.02, -0.42, -0.14), (+0.02, +0.02, -0.11)),
    ("starter", "pra"): ((+0.45, +0.37, +0.33, +0.09, -0.13, -0.87), (-0.43, +0.02, +0.64)),
    ("starter", "reb_ast"): ((+0.47, +0.29, +0.20, +0.04, -0.07, -0.77), (-0.07, -0.02, +0.19)),
    ("starter", "pts_reb"): ((+0.29, +0.38, +0.35, +0.14, -0.11, -0.80), (-0.39, +0.02, +0.59)),
    ("starter", "pts_ast"): ((+0.45, +0.33, +0.32, +0.03, -0.14, -0.81), (-0.53, +0.04, +0.73)),
    ("starter", "tov"): ((-0.36, +0.15, +0.07, +0.05, +0.06, +0.13), (+0.05, 0.0, -0.07)),
    ("role", "pts"): ((+0.32, +0.23, +0.09, -0.11, -0.21, -0.36), (-0.34, +0.04, +0.38)),
    ("role", "reb"): ((+0.23, +0.24, +0.08, +0.04, -0.09, -0.46), (+0.11, -0.03, -0.07)),
    ("role", "ast"): ((+0.28, +0.21, -0.03, +0.02, -0.24, -0.35), (-0.34, +0.04, +0.35)),
    ("role", "fg3m"): ((+0.32, +0.07, -0.17, +0.02, -0.10, -0.20), (-0.28, +0.04, +0.28)),
    ("role", "stl"): ((+0.16, +0.11, +0.07, -0.04, 0.0, -0.28), (+0.01, +0.01, -0.05)),
    ("role", "blk"): ((+0.20, +0.21, +0.10, -0.14, -0.17, -0.27), (+0.16, -0.05, -0.08)),
    ("role", "pra"): ((+0.36, +0.33, +0.11, -0.05, -0.24, -0.55), (-0.26, +0.01, +0.35)),
    ("role", "reb_ast"): ((+0.30, +0.28, +0.08, -0.02, -0.19, -0.52), (+0.01, -0.02, +0.04)),
    ("role", "pts_reb"): ((+0.36, +0.27, +0.09, -0.05, -0.24, -0.46), (-0.22, 0.0, +0.32)),
    ("role", "pts_ast"): ((+0.35, +0.21, +0.11, -0.07, -0.24, -0.45), (-0.40, +0.04, +0.45)),
    ("role", "tov"): ((-0.22, 0.0, -0.11, +0.08, 0.0, +0.24), (+0.06, 0.0, -0.08)),
}
#: HOCKEY (three seasons; F forwards, D defensemen, G goalies). Margins: won by 3 or more, by 1 or 2, lost by 1 or 2, by 3
#: or more. Points, assists and goals swing with the score; shots on goal hardly move; saves go the other way.
NHL_STEPS = {
    ("F", "sog"): ((+0.11, +0.04, -0.02, -0.13), (-0.10, -0.01, +0.12)),
    ("F", "points"): ((+0.86, +0.27, -0.36, -0.84), (-0.78, +0.01, +0.61)),
    ("F", "assists"): ((+0.70, +0.20, -0.33, -0.76), (-0.72, -0.01, +0.51)),
    ("F", "goals"): ((+0.65, +0.23, -0.39, -0.76), (-0.71, -0.03, +0.50)),
    ("F", "blocks"): ((+0.07, +0.13, -0.07, -0.14), (+0.10, -0.03, -0.02)),
    ("D", "sog"): ((-0.11, -0.04, +0.08, +0.07), (-0.07, +0.02, +0.01)),
    ("D", "points"): ((+0.57, +0.26, -0.29, -0.74), (-0.82, +0.03, +0.50)),
    ("D", "assists"): ((+0.51, +0.24, -0.27, -0.74), (-0.78, 0.0, +0.51)),
    ("D", "goals"): ((+0.55, +0.18, -0.37, -0.74), (-0.81, -0.01, +0.44)),
    ("D", "blocks"): ((+0.07, +0.13, -0.06, -0.16), (+0.02, +0.02, -0.06)),
    ("G", "saves"): ((+0.41, +0.34, -0.06, -0.60), (+0.23, +0.10, -0.35)),
}
#: BASEBALL (Retrosheet's play-by-play box scores through the Chadwick Bureau, 2015 to 2026). H every hitter in the starting
#: lineup, SP the starting pitcher. Margins: won by 5 or more, by 2 to 4, by 1, lost by 1, by 2 to 4, by 5 or more. Totals:
#: five runs or fewer, six to eleven, twelve or more. Against what each man should do that night (his own last seasons, his
#: spot in the order, the starter, the bullpen and the park he meets). Hitters' numbers are 2015 to 2023's (333,000
#: man-games), starters' 2021 to 2023's (13,500 starts, both his usual line and one under it: starters go shorter now).
#: On 2024 to 2026, which they never saw, every hitters' number came out within .06 of these, and knowing the kind of game
#: made the chance better every time (a hit .6607 to .6449, two total bases .6442 to .6254, a homer .3509 to .3429, a
#: starter's strikeouts .6646 to .6531, his outs .5771 to .5443; lower is better). At home or away, high or low in the
#: order: the same steps to .1. What stands out: a starter's outs die in his own side's rout (-1.30), and a hitter's bases
#: want his side to win big far more than they want runs from both.
MLB_STEPS = {
    ("H", "hits 1+"): ((+0.78, +0.20, -0.01, -0.18, -0.32, -0.42), (-0.46, -0.02, +0.46)),
    ("H", "hits 2+"): ((+0.86, +0.21, 0.0, -0.18, -0.35, -0.47), (-0.60, -0.02, +0.58)),
    ("H", "total_bases 1+"): ((+0.78, +0.20, -0.01, -0.18, -0.31, -0.41), (-0.46, -0.02, +0.46)),
    ("H", "total_bases 2+"): ((+0.80, +0.22, -0.01, -0.17, -0.33, -0.45), (-0.55, 0.0, +0.51)),
    ("H", "total_bases 3+"): ((+0.84, +0.26, +0.02, -0.19, -0.36, -0.52), (-0.66, +0.01, +0.59)),
    ("H", "home_runs"): ((+0.72, +0.28, +0.03, -0.18, -0.32, -0.51), (-0.69, +0.05, +0.54)),
    ("H", "rbis"): ((+0.98, +0.34, +0.06, -0.23, -0.45, -0.65), (-0.78, +0.03, +0.65)),
    ("H", "runs"): ((+1.30, +0.42, 0.0, -0.31, -0.55, -0.79), (-0.95, +0.03, +0.81)),
    ("SP", "strikeouts"): ((+0.35, +0.24, +0.20, +0.07, -0.21, -0.70), (+0.38, +0.03, -0.42)),
    ("SP", "outs"): ((+0.62, +0.49, +0.31, +0.07, -0.34, -1.30), (+0.82, +0.01, -0.82)),
}
STEPS = {"nfl": FOOTBALL_STEPS, "cfb": CFB_STEPS, "nba": NBA_STEPS, "cbb": CBB_STEPS, "nhl": NHL_STEPS, "mlb": MLB_STEPS}
STARTER_MIN = 28.0

#: The same bet under another name.
SAME = {"goals": "goals", "anytime_goal": "goals", "rec": "receptions", "threes": "fg3m", "shots": "sog"}
#: Who has a bet when no position came with it.
_USUAL_ROLE = {"rush_att": "RB", "rush_yds": "RB", "rush_rec_yds": "RB", "receptions": "WT", "rec_yds": "WT",
               "anytime_td": "WT", "pass_att": "QB", "pass_cmp": "QB", "pass_yds": "QB", "pass_td": "QB",
               "pass_int": "QB", "kick_pts": "K", "fg_made": "K", "tackles_ast": "LB"}
_ROLES = {"RB": "RB", "FB": "RB", "HB": "RB", "TB": "RB", "WR": "WT", "TE": "WT", "QB": "QB", "K": "K", "PK": "K",
          "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB", "S": "DB", "SS": "DB", "FS": "DB", "SAF": "DB", "CB": "DB",
          "DB": "DB"}

#: A cell this far from the pick's own chance is coloured, and this far coloured strongly: for a chance near a half. A
#: long shot has less room to move, so a touchdown parlay of 5 in 100 that falls to 3 is coloured too (`_room`).
SAID, STRONG = 0.03, 0.08
#: A kind of game rarer than this is never named as what a bet hangs on: a rout by the underdog 2 games in 100 is no
#: reason to pass.
RARE = 0.07


def on() -> bool:
    return os.environ.get(SWITCH, "on").strip().lower() not in ("off", "0", "no", "false")


def _f(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _sg(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _over(side) -> bool | None:
    s = str(side or "").strip().upper()
    return True if s in ("OVER", "YES") else False if s in ("UNDER", "NO") else None


# --- how often each kind of game happens -----------------------------------------------------------

def home_chance(sport: str, game: dict) -> float | None:
    """The home side's chance to win: the moneyline with the book's cut out, else our simulation's, else the spread's."""
    from .twoleg import _dec
    h, a = _dec((game or {}).get("home_ml")), _dec((game or {}).get("away_ml"))
    if h and a:
        return (1.0 / h) / (1.0 / h + 1.0 / a)
    p = _f(((game or {}).get("sim") or {}).get("p_home_win"))
    if p is not None and 0.0 < p < 1.0:
        return p
    sp = _f((game or {}).get("spread"))
    if sp is None or sport in COUNTED:                       # (a puck line or a run line is a fixed line, never a margin)
        return None
    return NormalDist().cdf(-sp / MARGIN_SD[sport])


#: FOOTBALL COMES IN THREES AND SEVENS, SO MORE OF IT IS CLOSE THAN A CURVE SAYS. Of 3,267 NFL games since 2015 with a closing
#: line 48.6% ended 1 to 7 points apart, where the curve about the line says 38.5%, and 21.7% by 8 to 14, where it says
#: 28.5%. Each side's rout, middling and close wins are taken this many times and put back to its own chance to win. Fitted
#: on 2015 to 2020 they told the 1,657 games since better than the curve did (log loss 1.6158 against 1.6432).
#: COLLEGE FOOTBALL'S OWN, off its 4,591 closing spreads of 2021 to 2025: 32.5% ended 1 to 7 apart, where the curve says 26.4%
#: and the NFL's three numbers 34.4%. Fitted on half the seasons and read on the others they do as well as the NFL's (1.3392
#: and 1.4014 against 1.3395 and 1.3997; the bare curve 1.3504 and 1.4120), and they come out at what happened.
#: THE NBA'S BIG LEADS COME DOWN AT THE END, when the starters sit: of 4,424 games from October 2022 to 7 January 2026 with a
#: closing line the favorite won 24.7% by 15 or more and 21.8% by 8 to 14, where the curve said 27.7% and 19.2%. Its two numbers were
#: fitted on 18,950 games of 2007-08 to 2021-22 and told those 4,424 better than the curve did (log loss 1.6662 against
#: 1.6693, 3.4 standard errors). It said 39.8% for a favorite by 10 to 12.5, says 37.3% now, and 32.5% of 567 did. (Until
#: 29 December 2026 this said the NBA gains nothing by a shape: that was read off two seasons.) College basketball was
#: never measured, and keeps the curve.
SHAPE = {"nfl": (1.0, 0.88, 1.47), "cfb": (1.0, 0.86, 1.33), "nba": (0.92, 1.11, 1.0)}


def _shaped(side: list, sport: str) -> list:
    """One side's wins, the widest first, in its league's own shape: how often it wins at all is not touched."""
    got = [x * k for x, k in zip(side, SHAPE[sport])]
    return [x * sum(side) / sum(got) for x in got] if sum(got) > 0 else side


def _curve(sport: str, mean: float, sd: float) -> list:
    """The margin shares off a normal curve, from the home side winning by the most to the away side doing so."""
    cuts, cdf = MARGIN_CUTS[sport], NormalDist(mean, sd).cdf
    edges = [math.inf] + [c - 0.5 for c in cuts[:-1]] + [0.0] + [-(c - 0.5) for c in reversed(cuts[:-1])] + [-math.inf]
    at = [1.0 if e == math.inf else 0.0 if e == -math.inf else cdf(e) for e in edges]
    m = [max(0.0, a - b) for a, b in zip(at, at[1:])]
    return _shaped(m[:3], sport) + _shaped(m[:2:-1], sport)[::-1] if sport in SHAPE else m


def shares(sport, game: dict | None) -> dict | None:
    """How often each kind of game happens here: ``{"fav", "dog", "margin": [the favorite by the most … the underdog by the
    most], "total": [low, usual, high]}``, or None where nothing says who is likelier to win. The margins are our own
    simulated games' where there are any (football), else a curve around the line."""
    sport, g = str(sport or "").lower(), game or {}
    home, away = g.get("home"), g.get("away")
    if sport not in SPORTS or not home or not away:
        return None
    hist = (g.get("sim") or {}).get("margin_hist") if sport in FOOTBALL else None
    m = None
    if isinstance(hist, (list, tuple)) and len(hist) == 6:
        m = [_f(x) or 0.0 for x in hist]
    if not m or sum(m) < 0.5:
        p, sd = home_chance(sport, g), MARGIN_SD[sport]
        if p is None:
            return None
        ours = _f((g.get("sim") or {}).get("margin_sd"))
        if sport not in COUNTED and ours and 8.0 <= ours <= 20.0:
            sd = ours
        sp = _f(g.get("spread"))
        mean = -sp if sp is not None and sport not in COUNTED else sd * NormalDist().inv_cdf(min(max(p, 0.02), 0.98))
        m = _curve(sport, mean, sd)
    n = sum(m)
    m = [x / n for x in m]
    half = len(m) // 2
    at_home = sum(m[:half]) >= sum(m[half:])
    if sport == "nhl":
        t = _goals(_f(g.get("total")))
    elif sport == "mlb":
        t = _runs(_f(g.get("total")))
    else:
        t = TOTAL_SHARES[sport]
        line = _f(g.get("total"))
        if sport == "cfb" and line and line >= 25:
            t = next(share for under, share in CFB_TOTALS if line < under)
    return {"fav": home if at_home else away, "dog": away if at_home else home, "margin": m if at_home else m[::-1],
            "total": [t[0], 1.0 - t[0] - t[1], t[1]]}


def _goals(total: float | None) -> tuple:
    """How often a hockey game has GOALS_LOW goals or fewer, and GOALS_HIGH or more, at this line."""
    mean = total if total and 4.0 <= total <= 9.0 else 6.2
    at = [math.exp(-mean) * mean ** k / math.factorial(k) for k in range(GOALS_HIGH)]
    return (GOALS_TIGHTER[0] * sum(at[:GOALS_LOW + 1]), GOALS_TIGHTER[1] * (1.0 - sum(at)))


def _runs(total: float | None) -> tuple:
    """How often a baseball game has RUNS_LOW runs or fewer, and RUNS_HIGH or more, at this line: a negative binomial."""
    mean = (total if total and 5.0 <= total <= 16.0 else 8.5) + RUNS_SKEW
    size, q = mean / (RUNS_WIDE - 1.0), 1.0 - 1.0 / RUNS_WIDE
    at = [math.exp(math.lgamma(size + k) - math.lgamma(size) - math.lgamma(k + 1) + k * math.log(q) + size * math.log(1.0 - q))
          for k in range(RUNS_HIGH)]
    return (RUNS_LOW_FIT * sum(at[:RUNS_LOW + 1]), 1.0 - sum(at))


# --- one pick --------------------------------------------------------------------------------------

def steps(sport, market, line=None, pos=None, minutes=None) -> tuple | None:
    """(margins, totals) for an over on this market by a man in this role, or None where it was never measured."""
    sport, m = str(sport or "").lower(), SAME.get(str(market or ""), str(market or ""))
    table = STEPS.get(sport)
    if not table:
        return None
    pos = str(pos or "").strip().upper()
    if sport in FOOTBALL:
        who = _ROLES.get(pos) or _USUAL_ROLE.get(m)
        if m == "pass_td":
            m = "pass_td 1+" if (_f(line) if line is not None else 0.5) < 1.0 else "pass_td 2+"
        return table.get((who, m)) or table.get((_USUAL_ROLE.get(m), m))
    if sport == "nhl":
        return table.get(("G" if m == "saves" else "D" if pos in ("D", "LD", "RD") else "F", m))
    if sport == "mlb":
        if m in ("hits", "total_bases"):
            m = f"{m} {min(int(_f(line) or 0.0) + 1, 3 if m == 'total_bases' else 2)}+"
        return table.get(("SP" if m in ("strikeouts", "outs") else "H", m))
    mins = _f(minutes)
    if mins is not None:
        return table.get(("starter" if mins >= STARTER_MIN else "role", m))
    a, b = table.get(("starter", m)), table.get(("role", m))   # his minutes unknown: halfway between the two
    return tuple(tuple((x + y) / 2.0 for x, y in zip(i, j)) for i, j in zip(a, b)) if a and b else None


def _spread_out(p: float, moves, weights) -> list:
    """The chance in each kind of game, their average (weighted by how often each happens) being ``p``."""
    lo, hi = -12.0, 12.0
    for _ in range(50):
        mid = (lo + hi) / 2.0
        if sum(w * _sg(mid + s) for s, w in zip(moves, weights)) < p:
            lo = mid
        else:
            hi = mid
    return [_sg(lo + s) for s in moves]


def pick(sport, bet: dict, p, sh: dict | None) -> dict | None:
    """``{"margin": [...], "total": [...]}``: this pick's chance in each kind of game, in the order of ``shares`` (the
    favorite's rout first), or None for a bet with no table. ``bet``: market, side, line, team, and pos and minutes
    where known."""
    p, up = _f(p), _over((bet or {}).get("side"))
    if not sh or p is None or not 0.01 < p < 0.99 or up is None:
        return None
    team = (bet or {}).get("team")
    if team not in (sh["fav"], sh["dog"]):
        return None
    st = steps(sport, bet.get("market"), bet.get("line"), bet.get("pos") or bet.get("position"), bet.get("minutes"))
    if not st:
        return None
    mv = [x if up else -x for x in (st[0] if team == sh["fav"] else st[0][::-1])]
    tv = [x if up else -x for x in st[1]]
    return {"margin": _spread_out(p, mv, sh["margin"]), "total": _spread_out(p, tv, sh["total"])}


# --- a parlay --------------------------------------------------------------------------------------

def ticket(sport, legs, joint, sh: dict | None) -> dict | None:
    """The same for a parlay: its legs' chances in each kind of game multiplied, scaled so that their average is the
    parlay's own chance. None where a leg has no table."""
    joint = _f(joint)
    if not sh or not joint or not 0.0 < joint < 1.0 or not legs:
        return None
    each = [pick(sport, l, l.get("p"), sh) for l in legs]
    if not all(each):
        return None
    out = {}
    for axis in ("margin", "total"):
        raw = [math.prod(e[axis][i] for e in each) for i in range(len(sh[axis]))]
        mean = sum(r * w for r, w in zip(raw, sh[axis]))
        out[axis] = [min(0.99, joint * r / mean) for r in raw]
    return out


# --- in words -------------------------------------------------------------------------------------

def columns(sport, sh: dict) -> list:
    """The kinds of game a page shows, left to right: ``{"key", "group", "short", "words", "share"}``. The favorite's rout
    on the left to the underdog's on the right, then low-scoring and high-scoring (the usual game is no column: it is
    what the pick's own chance is about)."""
    sport = str(sport or "").lower()
    cuts, fav, dog = MARGIN_CUTS[sport], sh["fav"], sh["dog"]
    spans = [(c, None if i == 0 else cuts[i - 1] - 1) for i, c in enumerate(cuts)]
    out = []
    for team, order in ((fav, spans), (dog, spans[::-1])):
        for lo, hi in order:
            far = hi is None
            out.append({"key": f"{'fav' if team == fav else 'dog'}{lo}", "group": f"{team} by",
                        "short": f"{lo}+" if far else f"{lo}–{hi}" if hi > lo else f"{lo}",
                        "words": f"{team} winning by " + (f"{lo} or more" if far else f"{lo}" if hi == lo
                                                          else f"{lo} {'or' if hi == lo + 1 else 'to'} {hi}")})
    for c, w in zip(out, sh["margin"]):
        c["share"] = w
    few, many, what = COUNTS.get(sport) or (0, 0, "")
    low = (f"a game of {few} {what} or fewer", f"a game of {many} {what} or more") if what else (
        "a low-scoring game", "a high-scoring game")
    out.append({"key": "low", "group": what.capitalize() or "Scoring",
                "short": f"0–{few}" if what else "Low", "words": low[0], "share": sh["total"][0]})
    out.append({"key": "high", "group": what.capitalize() or "Scoring",
                "short": f"{many}+" if what else "High", "words": low[1], "share": sh["total"][2]})
    return out


def cells(got: dict) -> list:
    """A pick's or a parlay's chances in the order of ``columns``."""
    return list(got["margin"]) + [got["total"][0], got["total"][2]]


def turned(p: list, fav, sh: dict) -> list:
    """A posted parlay's kept chances in the columns of ``sh``. They stand with the favorite of the hour it posted
    first, and a close game's line can cross before the start: their margins are turned round then."""
    m = len(sh["margin"])
    return list(p[:m][::-1]) + list(p[m:]) if fav and fav != sh["fav"] else list(p)


def _room(base: float) -> float:
    """How much a chance can move: 1 at a half, .92 at 30 or 70 in 100, .44 at 5."""
    return 2.0 * math.sqrt(max(0.0, base * (1.0 - base)))


def falls(p: float, base: float) -> bool:
    """Whether a kind of game takes enough off a bet to say so."""
    return base - p >= SAID * _room(base)


def tone(p: float, base: float) -> int:
    """How a cell is coloured: 2 or 1 above the bet's own chance, 0 about it, -1 or -2 below."""
    d, k = p - base, _room(base)
    return 0 if abs(d) < SAID * k else (1 if abs(d) < STRONG * k else 2) * (1 if d > 0 else -1)


def low_and_high(chances: list, cols: list) -> tuple:
    """((worst chance, its column), (best chance, its column)) among the kinds that are not RARE."""
    seen = [(p, c) for p, c in zip(chances, cols) if c["share"] >= RARE] or list(zip(chances, cols))
    return min(seen, key=lambda x: x[0]), max(seen, key=lambda x: x[0])


def likely_words(chances: list, lo: float) -> str:
    """What "never under ``lo``" has to add where a RARE kind of game is lower still: its cell stands in the same row, and
    without this the words were false beside it for one report in ten in the NFL and one in three in college basketball."""
    return " that is likely here" if _pc(min(chances)) != _pc(lo) else ""


def _pc(p: float) -> str:
    """Rounded as the report's grid rounds it (gamereport._pct), so a card and its row in the grid say one number."""
    return f"{100.0 * p:.0f}%"


def hurts_words(chances: list, base: float, cols: list) -> str:
    """"What hurts it most: a low-scoring game (24% then). Its best game: a high-scoring one (46%)", or that it holds up
    whatever happens. Where a RARE kind of game is lower still, or higher, it says "of the games likely here": that cell
    stands in the parlay's own row (23% of 576 made-up college basketball parlays, 15% of the NFL's)."""
    (lo, a), (hi, b) = low_and_high(chances, cols)
    if not falls(lo, base):
        return f"Holds up in every kind of game{likely_words(chances, lo)}: never under {_pc(lo)}"
    best = b["words"].replace(" game", " one") if a["words"].endswith("-scoring game") and b["words"].endswith("-scoring game") \
        else b["words"]
    worst = " of the games likely here" if _pc(min(chances)) != _pc(lo) else ""
    top = " likely here" if _pc(max(chances)) != _pc(hi) else ""
    return f"What hurts it most{worst}: {a['words']} ({_pc(lo)} then). Its best game{top}: {best} ({_pc(hi)})"


# --- a card of picks ------------------------------------------------------------------------------

#: Where each league's numbers come from, under every grid of them. (Checked on every bet we priced, not only the ones we
#: posted: 26 in 100 of the NBA's, 20 of hockey's and 5 of the NFL's were near misses that never went up.)
FROM = {"nfl": "Measured on ten NFL seasons, then checked on 7,183 bets we priced this season",
        "cfb": "Measured on six college seasons, with ten NFL ones where college’s said no more, then checked on 6,909 bets we priced this season",
        "nba": "Measured on five NBA seasons, then checked on 12,442 bets we priced this season",
        "cbb": "Measured on the 1,398 college games played so far this season",
        "nhl": "Measured on three NHL seasons, then checked on 8,295 bets we priced this season",
        "mlb": "Measured on the 2015 to 2023 baseball seasons, then checked on the three after and on 9,358 bets we priced last season"}


def then(w: str) -> str:
    """"in a low-scoring game", "with DET winning by 15 or more"."""
    return f"in {w}" if w.startswith("a ") else f"with {w}"


def usual(cols: list) -> list:
    """The columns worth naming a worst and a best from: the kinds that happen here at all."""
    return [i for i, x in enumerate(cols) if x["share"] >= RARE] or list(range(len(cols)))


def swing(cells_: list, cols: list) -> str:
    """"78% with DET winning by 15 or more, 49% in a low-scoring game"."""
    keep = usual(cols)
    lo, hi = min(keep, key=lambda i: cells_[i]), max(keep, key=lambda i: cells_[i])
    return f"{_pc(cells_[hi])} {then(cols[hi]['words'])}, {_pc(cells_[lo])} {then(cols[lo]['words'])}"


def lines(rows: list, cols: list) -> tuple:
    """What a card of picks shares, in sentences, and the same in a few words: ``rows`` are (the pick in words, its
    chance, its ``cells``). First the one kind of game that takes something off most of them: our three picks on NYG at DET
    all wanted points, on four tickets of five, and the report never said so (17-10, all of them lost)."""
    n, keep = len(rows), usual(cols)
    if not n:
        return [], ""
    if n == 1:
        name, p, got = rows[0]
        lo = min(keep, key=lambda i: got[i])
        return ([f"{name}: {swing(got, cols)}"],
                f"worst {then(cols[lo]['words'])}" if falls(got[lo], p) else "")
    out, hint = [], "no one danger"
    hurt = {i: [r for r in rows if falls(r[2][i], r[1])] for i in keep}
    # The kind that hurts the most of them; between two that hurt as many, the one that costs more over a season.
    worst = max(keep, key=lambda i: (len(hurt[i]), cols[i]["share"] * sum(r[1] - r[2][i] for r in hurt[i])))
    k = len(hurt[worst])
    if k > 1 and k * 2 > n:
        off = sum(r[1] - r[2][worst] for r in hurt[worst]) / k
        hint = f"the danger: {cols[worst]['words']}"
        out.append(f"The danger: {cols[worst]['words']}. {'Both' if k == n == 2 else f'All {k}' if k == n else f'{k} of the {n}'} "
                   f"player picks land less often then, by about {max(1, round(100 * off))} in 100, and it happens about "
                   f"{_pc(cols[worst]['share'])} of the time")
    else:
        out.append("No one danger: what hurts one pick here leaves most of the others alone")
    calm = min(rows, key=lambda r: r[1] - min(r[2][i] for i in keep))
    least = min(calm[2][i] for i in keep)
    out.append(f"Holds up best: {calm[0]}, never under {_pc(least)} in any kind of game{likely_words(calm[2], least)}")
    wild = max(rows, key=lambda r: max(r[2][i] for i in keep) - min(r[2][i] for i in keep))
    if wild is not calm:
        out.append(f"Swings the most: {wild[0]}, {swing(wild[2], cols)}")
    return out, hint


def head(sport, game: dict, sh: dict, cols: list) -> dict:
    """A grid's own half (js/report.js heatHTML): whose wins each part is about, what each column is, how often that kind
    of game happens here, and where the kinds part, so that a finished game's page can mark the one it was (heatWas)."""
    sport, m = str(sport or "").lower(), len(sh["margin"])
    total, cut = _f((game or {}).get("total")), TOTAL_CUT.get(sport)
    return {"groups": [[sh["fav"], m // 2], [sh["dog"], m // 2], [cols[m]["group"], len(cols) - m]],
            "sub": [x["short"] for x in cols], "often": [round(x["share"], 3) for x in cols],
            "fav": sh["fav"], "dog": sh["dog"], "cuts": list(MARGIN_CUTS[sport]),
            "low": COUNTS[sport][0] if cut is None else total - cut if total is not None else None,
            "high": COUNTS[sport][1] if cut is None else total + cut if total is not None else None}


#: What a game that stays close is called in each league: its last column of the favorite's wins and first of the underdog's.
CLOSE = {"nfl": "a one-score game", "cfb": "a one-score game", "nba": "a game decided by 7 or fewer",
         "cbb": "a game decided by 7 or fewer", "nhl": "a game decided by 1 or 2", "mlb": "a one-run game"}


def could(sport, sh: dict) -> str:
    """"How this game could go: DET by 8 or more 49%, a one-score game 37%, NYG by 8 or more 14%; low-scoring 22%,
    high-scoring 23%". The owner, 4 October 2026: "we never show if it could be a back and forth game"."""
    sport = str(sport or "").lower()
    m, k, cut, t = sh["margin"], len(sh["margin"]) // 2, MARGIN_CUTS[sport][-2], sh["total"]
    few, many, what = COUNTS.get(sport) or (0, 0, "")
    low, high = (f"{few} {what} or fewer", f"{many} or more") if what else ("low-scoring", "high-scoring")
    return (f"How this game could go: {sh['fav']} by {cut} or more {_pc(sum(m[:k - 1]))}, {CLOSE[sport]} {_pc(m[k - 1] + m[k])}, "
            f"{sh['dog']} by {cut} or more {_pc(sum(m[k + 1:]))}; {low} {_pc(t[0])}, {high} {_pc(t[2])}")


def note(sport) -> str:
    """What the numbers under a grid are, in a line."""
    sport = str(sport or "").lower()
    cut = TOTAL_CUT.get(sport)
    return ". ".join(x for x in (
        "How often each lands in each kind of game, and under each heading how often that game happens here",
        f"Low-scoring is {cut} points or more under the total, high-scoring {cut} or more over" if cut else "",
        FROM.get(sport)) if x) + "."


# --- on the board's tickets -----------------------------------------------------------------------

#: How much more often a leg must land with one side winning than with the other before it is said to want that result:
#: twice `SAID`, the least a grid colours, once for each side.
WANTS = 2 * SAID
#: A game's lists of parlays (gameparlays.LOCK_KINDS).
KINDS = ("threes", "twos", "scorers")


def apart_words(sport, legs: list, sh: dict) -> str:
    """Two legs that want opposite results, by the numbers: "Cam Skattebo does best with NYG winning and Jahmyr Gibbs with DET
    winning, so no one result suits every leg". "" where none do. The rule of thumb it takes the place of on a measured parlay
    (gameparlays.pulled_apart) says a receiver "needs GB chasing or trading scores"; ten seasons say he does not, and the line
    above it on the same card said what hurts the parlay most is a low-scoring game (29 December 2026)."""
    from .gameparlays import _join_names
    k, want = len(sh["margin"]) // 2, {sh["fav"]: [], sh["dog"]: []}
    for l in legs or []:
        got = pick(sport, l, l.get("p"), sh)
        if not got:
            continue
        ahead, behind = (sum(p * w for p, w in zip(got["margin"][a:b], sh["margin"][a:b])) / max(sum(sh["margin"][a:b]), 1e-9)
                         for a, b in ((0, k), (k, 2 * k)))
        name = str(l.get("player") or l.get("team") or "")
        if name and abs(ahead - behind) >= WANTS:
            want[sh["fav"] if ahead > behind else sh["dog"]].append(name)
    first, second = sorted(want, key=lambda t: t != sh["dog"])
    if not (want[first] and want[second]):
        return ""
    does = lambda names: "does" if len(names) == 1 else "do"                                     # noqa: E731
    return (f"{_join_names(want[first])} {does(want[first])} best with {first} winning and {_join_names(want[second])} "
            f"with {second} winning, so no one result suits every leg")


def minutes_of(board: dict | None) -> dict:
    """{(player key, team): (minutes a game, position)} off the board's matchup reads: a leg says neither in basketball."""
    from .gameparlays import reads_by_player
    out = {}
    for k, x in reads_by_player(board or {}).items():
        out[k] = (_f((x.get("usage") or {}).get("mpg")), str(x.get("pos") or x.get("position") or ""))
    return out


def with_role(leg: dict, roles: dict | None) -> dict:
    """The leg with his position and minutes from the reads where it carries none."""
    from .gameparlays import _key
    mins, pos = (roles or {}).get((_key(leg.get("player")), leg.get("team") or "")) or (None, "")
    return dict(leg, pos=leg.get("position") or leg.get("pos") or pos, minutes=leg.get("minutes") or mins)


def attach(x: dict | None, sport, board: dict | None) -> int:
    """Each of a game's parlays with what each kind of game does to it, under ``kinds`` (``{}`` where that was not measured):
    ``{"p": [chance in each column], "fav": whose rout is the first of them, "hurts": words}``; how many have one. Called
    where the tickets get their labels (gameparlays.label_tickets). A posted parlay keeps the one it posted with: the lock
    copies it back whole. Shown, never chosen by. Never raises."""
    n, sh, roles = 0, None, None
    sport = str(sport or "").lower()
    for kind in KINDS:
        for t in (x or {}).get(kind) or []:
            if not isinstance(t, dict):
                continue
            if not on():
                t.pop("kinds", None)
                continue
            if "kinds" not in t:
                try:
                    if sh is None:
                        sh = shares(sport, _game(board, x)) or {}
                        roles = minutes_of(board)
                    legs = [with_role(l, roles) for l in t.get("legs") or []]
                    got = ticket(sport, legs, t.get("joint"), sh) if sh else None
                    p = [round(v, 4) for v in cells(got)] if got else []
                    t["kinds"] = {"p": p, "fav": sh["fav"],
                                  "hurts": hurts_words(p, float(t["joint"]), columns(sport, sh))} if got else {}
                    if got:
                        from .gameparlays import PULL_APART
                        # Scorers from opposite teams land together as often as chance (29,000 pairs): nothing to warn of.
                        said = apart_words(sport, legs, sh) if kind != "scorers" else ""
                        t["caveats"] = [said] * bool(said) + [c for c in t.get("caveats") or [] if PULL_APART not in str(c)]
                except Exception as exc:                     # noqa: BLE001
                    print(f"  ⚠️ a parlay's kinds of game not read ({type(exc).__name__}: {exc})")
                    t["kinds"] = {}
            n += bool(t.get("kinds"))
    return n


def _whole(p: float) -> int:
    """A chance as the pages print it (Math.round), so a cell that does not move reads as the pick's own number."""
    return int(100.0 * p + 0.5)


def stamp(board: dict | None, sport) -> int:
    """WHAT EACH KIND OF GAME DOES TO THE PICKS OUTSIDE A REPORT (29 December 2026): the Most Likely list, the NFL's one
    board and the Edge board's own picks, for the grid on the Most Likely page and a game's page and the line on a pick's
    own page. Those pages went by a rule of thumb ("a trailing team throws more, so a catch over needs his side behind; the
    game that cashes one is the game that sinks the other") and ten seasons say otherwise: men on a side beaten by 15 or
    more pass their usual receiving line in 31% of games, 40% in all, and two picks that lean the same way land together no
    more often than chance.

    On each game not begun, ``kinds``: the grid's `head` and its columns in words, how the game `could` go, and what its Most
    Likely picks share (`lines`). On each pick
    ``kinds``: ``{"p": [whole percents, a column each], "t": [how each is coloured]}``. ``kinds_note``: what they are. All
    of a member's (gate). Shown, never chosen by. Once for every board (gate.publish, which says so when it fails); how many picks."""
    b, n = board if isinstance(board, dict) else {}, 0
    sport = str(sport or "").lower()
    if sport not in SPORTS or not b.get("games"):
        return 0
    if not on():
        return 0
    import datetime as _dt

    from .gameparlays import pick_words
    from .reportkeep import started
    now, roles, read = _dt.datetime.now(_dt.timezone.utc).isoformat(), minutes_of(b), {}
    for g in b["games"]:
        sh = shares(sport, g) if isinstance(g, dict) and not started(g, now) else None
        if sh:
            read[frozenset((g["home"], g["away"]))] = (g, sh, columns(sport, sh), [])

    def one(r, listed: bool) -> bool:
        if not isinstance(r, dict) or r.get("kind") == "game" or r.get("started"):
            return False
        found = read.get(frozenset((r.get("home"), r.get("away")))) or read.get(frozenset((r.get("team"), r.get("opponent"))))
        p = _f(r.get("model_prob") if listed or r.get("hit_prob") is None else r.get("hit_prob"))
        if not found or p is None:
            return False
        _g, sh, _cols, rows = found
        got = pick(sport, with_role(r, roles), p, sh)
        if not got:
            return False
        c = cells(got)
        r["kinds"] = {"p": [_whole(v) for v in c], "t": [tone(v, p) for v in c]}
        # The list's own picks, less one whose chance has since dropped (app.js likelyDropped): what the page shows.
        if listed and not (r.get("locked") and p < 0.55):
            rows.append((pick_words(r), p, c))
        return True

    def key(r) -> tuple:
        return tuple(str((r or {}).get(k) or "").lower() for k in ("player", "market", "side", "line"))
    mine = [r for r in b.get("most_likely") or [] if isinstance(r, dict)]
    n += sum(one(r, True) for r in mine)
    # A pick's page finds its row on the list first (app.js findLikelyProp), so the one board's own copy needs none.
    have = {key(r) for r in mine if r.get("kinds")}
    n += sum(one(r, False) for r in (b.get("likely_board") or {}).get("rows") or []
             if isinstance(r, dict) and key(r) not in have)
    n += sum(one(r, False) for r in b.get("recommendations") or [] if isinstance(r, dict) and r.get("recommended"))
    for g, sh, cols, rows in read.values():
        said, hint = lines(rows, cols) if len(rows) > 1 else ([], "")
        g["kinds"] = {**head(sport, g, sh, cols), "words": [x["words"] for x in cols], "close": CLOSE[sport],
                      "lines": [could(sport, sh)] + said, "hint": hint}
    if n:
        b["kinds_note"] = note(sport)
    return n


def _game(board: dict | None, x: dict | None) -> dict | None:
    """The board's own game for a parlay entry: its lines and our simulation of it."""
    for g in (board or {}).get("games") or []:
        if isinstance(g, dict) and g.get("home") == (x or {}).get("home") and g.get("away") == (x or {}).get("away") \
                and (not x.get("date") or not g.get("date") or str(g["date"])[:10] == str(x["date"])[:10]):
            return g
    return None


def needs_words(t: dict | None) -> str:
    """What a parlay's card says of the game it wants: its ``kinds`` where they were read, else the older line, off the
    script its legs lean on and how likely the lines call it."""
    k = (t or {}).get("kinds")
    if on() and isinstance(k, dict) and k.get("hurts"):
        return str(k["hurts"])
    if not (t or {}).get("script"):
        return ""
    out = f"What it needs: {t['script']}"
    if t.get("script_chance") is not None:
        out += f" — about {float(t['script_chance']):.0%} likely by the lines"
    return out
