"""The Sim Game: an NFL game played snap by snap TRIALS times, and the median game shown.

Ethan, 2026-12-01, with a screen recording of another site's game simulator: "I want too add a
feature starting with nfl where users can visually see a fully simulated game like this video. We
will take the median of the 10000 games we simulate and display it visually like this with
touchdowns and all that shit. Work hard on this and add is so it can be seen on the game report
page close too the top. And also dive deaper into it and add more features and ideas too it too
make it better then intended"

WHAT IS PLAYED. Every snap of a game: the kickoff (the 2025 rules' touchback at the 35), each down
and distance, run or pass called by the situation and the team's own lean, the ball carrier or the
target picked by his share of his team's work, how far the play goes (his own yards a catch or a
carry, drawn from the gamma shapes engine/playsim fits), sacks, interceptions, fumbles, penalties,
punts, field goals by distance and kicker, fourth-down calls, extra points and two-point tries, the
clock (running or stopped, the two-minute warning, timeouts, spikes, kneel-downs), the half, and
overtime under the 2025 regular-season rule (ten minutes, both teams get the ball).

WHAT IT IS ANCHORED TO, so the typical game is the board's own game and not a second opinion:
  * each team's points average the points the line implies (engine/drivesim.implied_points): one
    efficiency number a team, solved over calibration rounds (`calibrate`);
  * each player's share, his yards a catch or a carry, his team's passing volume and who scores near
    the goal line are pulled to the board's own projections and touchdown chances, where the board
    has them (`calibrate`, the same rounds);
  * the profile under it is engine/playsim's: each team's last LOOKBACK games, with the players who
    are out, doubtful or gone taken off (simgame_build.py).

WHAT IS SHOWN. TRIALS games are played, each from its own seed. The typical game is the median one:
of the games the favourite wins, the one nearest the median margin and total and then nearest every
key player's median line (`pick_game`), replayed from its seed snap by snap with a win probability
after every play (`replay`). Five more are kept — the upset, the shootout, the defensive battle, the
blowout and the nail-biter — each the median game of its own kind. Nothing here prices a pick: like
engine/drivesim, the simulation is for watching, and its counts sit beside the board's numbers.

Standard library only.
"""

from __future__ import annotations

import base64
import bisect
import hashlib
import json
import math
import random
import re
import time
from array import array

from . import losepaths as LP
from . import simfit as SFIT

#: Games a match is played, and the calibration rounds' games before them.
#:
#: HOW MANY IS ENOUGH (measured 2026-12-01; Ethan: "make sure 10000k simulated games is the right median. We don't
#: want too over saturate ... and don't want too be too far off with not enough"). Six of week 12's games, each played
#: again from six seeds at every size, and the numbers the page shows compared run to run (the spread across seeds,
#: averaged over the games; the calibration rounds' sizes beside the games'):
#:
#:     games   calibration   seconds   win %   cover %   a player's typical yards   touchdown %
#:     1,000      1,500        3.2      1.44     1.56          1.71                    1.09
#:     2,500      1,500        3.7      1.02     1.10          1.13                    0.70
#:    10,000      1,500        6.8      0.71     0.84          0.83                    0.39
#:    10,000      3,000        9.6      0.58     0.56          0.70                    0.38
#:    10,000   1,500, late     6.7      0.62     0.62          0.65                    0.37
#:    20,000      3,000       13.7      0.49     0.54          0.59                    0.32
#:    40,000      1,500       18.6      0.63     0.66          0.66                    0.26
#:
#: Ten thousand is right: below it every number wobbles by a point or more; past it the games stop being what
#: wobbles. Forty thousand cost nearly three times the time to move the win chance from 0.71 to 0.63 points,
#: because what is left is the calibration's own noise (the team strengths it sets from its last round's games),
#: not the games'. Doubling the calibration cut it (cover 0.84 -> 0.56) for half again the time, a minute a game on
#: the box; putting its games into its last round ("late": 375, 750, 1,500 and 4,500 games, the same 7,125 as before)
#: cut it nearly as far for no time at all, which is what is kept.
TRIALS = 10_000
#: The lead at the half a losing path calls big: two scores (engine/losepaths).
LEAD_BIG = 14
CAL_TRIALS = 1_500
CAL_ROUNDS = 4
#: Each calibration round's games, as parts of CAL_TRIALS: the first rounds only need to land near (each moves the
#: team strengths most of the way), the last measures them closely, and it is the last whose noise the game keeps.
CAL_SHAPE = (0.25, 0.5, 1.0, 3.0)
#: A calibration of several rounds in one call reads the slope of log points on log efficiency off its last two rounds
#: only when the efficiency moved CAL_SECANT_STEP or more between them, and keeps it within CAL_SECANT_RANGE; else the
#: slope is 2.6. (2026-12-03: off a small step the slope is mostly the two rounds' noise, -49 to 87 on 1,500 games a
#: round, and clamped to 1.2 or 6.0 it overshot the last step: four rounds of 400 landed a test's total 0.85 points
#: short with each offence's day, 1.9 for three of 300. The run plays each round as its own call, so it takes 2.6.)
CAL_SECANT_STEP, CAL_SECANT_RANGE = 0.02, (1.6, 4.0)
#: Bumped when a game plays differently, so every kept game is played again (5: the NFL's fouls, PENALTY_RATE; 6:
#: the long plays, BREAK_ALPHA, YAC_ALPHA and CATCH_SIGMA; 7: a route's depth skewed and its catch by depth,
#: `_depth_table`, simroutes.DEPTH_SKEW and CATCH_DEPTH; 8: the game's tempo narrowed, each side's game plan and
#: each receiver's part of the throws, PACE_SD, PLAN_SD and TGT_SD_LO/HI; 9: a run's body, its stuffs and the
#: better back's breaks, stopped at the line in short yardage and short of the goal near it, `run_shape`,
#: STUFF_SHARE, LINE_STOP and GOAL_STOP; 10: a throw into the end zone caught less often than one short of it, and a
#: catch short of the goal stopped short of it, EZ_ODDS, SHORT_ODDS, YAC_STOP and ODDS_GOAL; 11: the game script by
#: quarter and score, the lead back rested in a blowout and each back's part of the runs drawn each game, SCRIPT,
#: REST_LEAD and BACK_SD; 12: the tempo by the score and the hurry at the league's pace, TEMPO_SHIFT, HURRY_RO,
#: MILK_RO and RUNOFF; 13: close games end as the league's do, LATE_CALL, BOX_BRK, DRILL_CLOCK, SPIKE_RO and
#: HURRY_INT; 14: the try for two by the league's chart, TWO_FIRST and TWO_CHART; 15: overtime as the league plays it,
#: the next score's kick and OT_TWO; 16: the kicks and the clock, FG_C, KICK_RANGE, HALF_TO_OFF, OOB_RUN and PEN_RO;
#: 17: the game's scoring air and each side's day, ENV_SD and DAY_SD; 18: the soft defence late, PREVENT_YDS; 19: a
#: starter's early exit, QB_EXIT, QB_PULL and BACKUP_DAY; 21, after college's own 20: a receiver's and a back's early
#: exit, SKILL_EXIT, the second half's box and soft shell, LEAD_BOX and LEAD_SHELL, and fourth down by the score,
#: GO_SCORE; 23, after college's 22: the third and fourth down call by the distance, LATE_LEAN; 24: a run's and a
#: sack's seconds, RUN_S and SACK_S; 25: the late catch to the sticks and the drill's fewer, longer catches,
#: PREVENT_STICKS, DRILL_YDS and HURRY_ODDS; 26: a plain catch stopped at the line as the league's are and its body's
#: shape, PLAIN_STOP and PLAIN_K; 27: fourth and long in its own half, GO_LONG, and GO_SCORE refitted with it; 28:
#: both goal lines, GO_GOAL and OWN_END, the plain catch's body, PLAIN_FROM and PLAIN_K, and each offence's day,
#: DAY_SD; 29: fourth down from 30 to 40 out, GO_MID; 30: the try for two's chart refitted on 2024-26's calls,
#: TWO_CHART; 31: first down's call by the field, FIRST_ZONE, the plain throw inside the 5, ODDS_GOAL_LINE, and the
#: calls' start and a projected back's carries, DROP_START and RUN_GAP; 32: third down as the league plays it, its sack
#: and its catch by the down and its throw to the sticks, SACK_DOWN, CATCH_DOWN and STICKS3; 33: the runs the
#: projected backs leave go to the backs, not the passer, RUN_FILL_GROW).
VERSION = 33
#: A league's own VERSION where its games moved apart from the engine's: college football's 19, its own air and day
#: (CFB_ENV_SD, CFB_DAY_SD), the NFL's kept games untouched by it; 20, the starter's early exit (the NFL's 19); 22, a
#: back's early exit (SKILL_EXIT's college back, its receivers none). The NFL's 21 left college's games as they were
#: (the second half's score effects, GO_SCORE and the NFL's exits and swings are the NFL's), and its 23 and 24 too
#: (LATE_LEAN and the NFL's clock are the NFL's), and its 25 and 26 (the late game and the plain catch's stop), and its
#: 27 (GO_LONG and GO_SCORE are the NFL's) and its 28 (GO_GOAL, OWN_END, PLAIN_FROM and DAY_SD are the NFL's) and
#: its 29 (GO_MID) and its 30 (TWO_CHART) and its 31 (FIRST_ZONE, ODDS_GOAL_LINE, DROP_START and RUN_GAP) and its 32
#: (SACK_DOWN, CATCH_DOWN and STICKS3) and its 33 (RUN_FILL_GROW is the NFL's: college's passers run far more, and
#: their fill waits on its own measurement). 23, the men a book prices and the starter the board names are in the game,
#: not every man we have a row for (simgameboard.CFB_BOOKED_ONLY), so the ranges learned from the wrong passers' games
#: are not kept.
LEAGUE_VERSION = {"cfb": 23}


def league_version(league: str) -> int:
    """The VERSION a league's kept games are played by."""
    return LEAGUE_VERSION.get(league, VERSION)


SEED = 2026

# ---- the league's rates (NFL, 2023-2025 regular seasons) ---------------------------------------
#: Sacks a dropback; interceptions a throw; the share of interceptions returned for a score.
SACK_RATE = 0.066
INT_RATE = 0.022
PICK_SIX = 0.07
#: Fumbles lost: a carry, a catch, a sack.
FUMBLE_RUN = 0.0065
FUMBLE_CATCH = 0.005
FUMBLE_SACK = 0.07
#: Extra points made, two-point tries converted.
XP_MAKE = 0.95
TWO_PT = 0.47
#: FOULS THAT REPLACE THE SNAP (2026-12-03): measured on nflverse's play-by-play, 2024-2026 regular seasons, 722
#: games. The loop called 0.05 a snap, 6.4 a game; the league's scrimmage plays were wiped out (or stopped before the
#: snap) 9.1 times a game, and 1.0 more a game drew 15 yards on a play that stood, which the loop plays as a foul
#: replacing the snap: 10.1 a game in all over 122 plays, 0.077 a snap. A kick's own fouls are not counted (the loop
#: kicks without them). The mix (PENALTY_CUM, in PEN_KINDS' order) is the league's: false starts 23.7%, holding and
#: the offence's other ten-yard fouls 18.6%, offside, neutral zone and the defence's other fouls before the snap 10.8%,
#: pass interference 10.7%, the defence's holding, illegal contact and use of hands 8.2%, delay of game 5.6%, illegal
#: formations, shifts, motion and men downfield 7.8%, the offence's personal fouls 3.4%, roughing the passer 3.6%, the
#: defence's other personal fouls 7.7%: 59% on the offence. Pass interference is a spot foul: DPI_YARDS is its yards
#: off 374 fouls called 50 or more yards from the goal (a twentieth each, mean 18.1), cut at the 1 as the rule cuts it.
#: A team's own flags were measured too (held out, 2022-2026: a team's earlier games this season, shrunk to the
#: league, against the league alone): the offence's lost in three seasons of five or more at every shrink, the
#: defence's never held (z -0.5 to +1.7), so every team draws the league's. Home and road differ by a few percent.
#: College football keeps its own (CFB_PENALTY_RATE, CFB_PENALTY_CUM, CFB_DPI_YARDS): not measured here, the loop's
#: first numbers, played exactly as before.
PENALTY_RATE = 0.077
PENALTY_CUM = (0.2369, 0.4229, 0.5307, 0.6374, 0.7189, 0.7750, 0.8526, 0.8866, 0.9229, 1.0)
DPI_YARDS = (4, 5, 7, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19, 21, 23, 25, 27, 32, 37, 44)
CFB_PENALTY_RATE = 0.05
CFB_PENALTY_CUM = (0.30, 0.55, 0.72, 0.87, 1.0)
CFB_DPI_YARDS = tuple(range(10, 28))
#: A field goal's chance by its length (2026-12-03): the league's own curve over every try of the 2021-26 regular
#: seasons (6,101; nflverse), logistic in yards with a square term, so it falls fast through the 30s and early 40s and
#: flattens past 45 as the league's does (39-41 yards 88.0%, 42-44 80.9%, 45-47 76.4%, 48-50 76.7%, 51-53 71.8%,
#: 57-59 64.3%): p(30) 0.96, p(40) 0.88, p(45) 0.81, p(50) 0.73, p(55) 0.65. The old straight curve (6.6 less 0.1066
#: a yard) made 40-49 yards 86-87% (the league's 79-81%) and the sims' field goals 90% (the league's 85%).
FG_A, FG_B, FG_C = 8.8335, 0.22947, 0.001461
FG_LEAGUE = 0.845
#: THE LONG KICK (2026-12-03): on fourth down out of the late windows, not going for it, the league's teams kick from
#: 54 yards 91% of the time, from 55 84%, 56 66%, 57 42%, 58 25% and 59 5%, and punt the rest (2024-26 regular
#: seasons); the sims kicked every time to 55 and never past it, so 4% of their tries came from 55 or more (the
#: league's 10%). KICK_RANGE by the kick's yards from one short of the range (fg_max, which the wind shortens); the
#: game's last minutes and overtime keep their own calls.
KICK_RANGE = (0.91, 0.84, 0.66, 0.42, 0.25, 0.05)
#: TIMEOUTS BEFORE THE HALF (2026-12-03). After an in-bounds play in the first half's last two minutes the league's
#: side with the ball calls time by the clock and the timeouts held (2021-26 regular seasons, 7,800 plays): with 91-120
#: seconds left 3% of the time holding two or more, 13% at 61-90, 60% at 31-60 and 83% in the last 30 (holding one,
#: 0, 5, 35 and 85%; the other side out of timeouts, 17, 47, 87 and 97%), and the other side calls one 30, 28, 18 and
#: 12% of the time to save the clock for its own turn; either comes a few seconds after the whistle (the snap to the
#: timeout 9.9 seconds on average, the median 7; the play itself about 6). The sims' side with the ball called time
#: after every in-bounds play from 75 seconds on and the other side never did, the clock stopping at the whistle, so a
#: snap took 9.4 seconds where the league's take 12.8 and the half's last minute held twice the league's drives.
#: HALF_TO_OFF by the window (91-120, 61-90, 31-60, 0-30 seconds left) and (the other side out, two or more held, one
#: held); HALF_TO_DEF by the window; HALF_TO_LAG the seconds' spread (cubed draws: the median a second or two).
HALF_TO_OFF = ((0.17, 0.03, 0.0), (0.47, 0.13, 0.05), (0.87, 0.60, 0.35), (0.97, 0.83, 0.85))
HALF_TO_DEF = (0.30, 0.28, 0.18, 0.12)
HALF_TO_LAG = (15, 8)
#: OUT OF BOUNDS (2026-12-03): the league's catches end out of bounds 21.3% of the time, 27.8% in the hurry (the half's
#: last two minutes, the game's level or behind), its designed runs 5.6% and 4.6% (2021-26 regular seasons, 133,591
#: plays); the sims' catches 18% and 33%, their runs 10% and 20%, so the late windows stopped the clock too often (a
#: snap before the half 9.4 seconds, the league's 12.8). By (otherwise, in the hurry); college keeps its own.
OOB_CATCH, OOB_RUN = (0.213, 0.278), (0.056, 0.046)
#: THE REST OF THE CLOCK BETWEEN SNAPS (2026-12-03). Outside the late windows the league's next snap comes 37.9
#: seconds after an in-bounds play, 33.9 after one out of bounds (the clock restarts on the ready signal), 5.0 after an
#: incompletion and 47.2 across a foul (2021-26 regular seasons); the sims' 36.9, 37.0, 6.0 and 67.2, a foul's
#: enforcement taking a whole huddle's runoff on top of the one before it, so a side ran 60 snaps where the league's
#: run 61.6 and its offence was calibrated to more yards a play. After a foul the next snap comes PEN_RO plus up to
#: PEN_RO_SPREAD seconds after the ready signal, after an out-of-bounds play OOB_RO_CUT seconds sooner than after one
#: in bounds, and an incompletion takes INC_S plus up to two seconds. College keeps its clock.
PEN_RO, PEN_RO_SPREAD, OOB_RO_CUT, INC_S = 6, 11, 4, 4
#: A RUN'S AND A SACK'S SECONDS (7 December 2026; the audit's 2b). Out of the late windows the league's next snap comes
#: 37.4 seconds after an in-bounds run, as after a catch, and 39.8 after a sack (2024-26 regular seasons, nflverse;
#: scratch clock2/league); the sims' 36.9, 37.5 and 37.0, their runs taking a second less than their catches and
#: their sacks no longer, so with their few more incompletions and fouls a snap came 30.4 seconds after the one before
#: it (the league's 31.1) and a side fitted 61.8 snaps and 10.9 drives into its game (the league's 60.5 and 10.3), its
#: offence calibrated to fewer points a drive. An NFL run takes RUN_S plus up to RUN_S_SPREAD - 1 seconds and a sack
#: SACK_S plus up to SACK_S_SPREAD - 1: the gaps 37.4, 37.4 and 39.3, a snap 30.6 seconds (the rest is the sims' few
#: more incompletions and fouls), 61.2 snaps and 10.8 drives a side, the finals' key margins as they were (on 12,000
#: games of the suite's match at four prices, calibrated alike: margins of three 13.5% against 13.3%, of seven 8.4%
#: against 8.0%, of ten 5.1% against 5.4%, the total's spread 13.1 against 13.1). RUNOFF at 27.5 would have met the
#: league's 31.1 seconds a snap and its 60.5 snaps, but only by running a run's and a catch's gaps half a second long
#: for those extra incompletions and fouls, and a level side's snaps then stood too far from a hurrying one's (the
#: tempo by the score, TEMPO_SHIFT): kept at 27. College keeps its 4-7 and 5-7 seconds (one draw each, as before).
RUN_S, RUN_S_SPREAD = 4, 5
SACK_S, SACK_S_SPREAD = 7, 4
#: WEATHER AND THE KICKS (2026-12-02; Ethan: "make sure that type of data is being implemented into our sims and being a
#: factor"). Measured on every NFL field goal and extra point of 2016-2025 (nflverse's play-by-play, the game book's
#: kickoff wind; 10,688 field goals, 12,789 extra points), each season held out in turn: a field goal's logit moves
#: KICK_WIND times the wind (mph) past the league's usual (KICK_WIND_MEAN, a roofed game's kicks at none) times its
#: length in tens of yards over ten (better held out in 9 of 10 seasons, t 2.41); an extra point's XP_WIND times the
#: same wind over ten (8 of 10, t 2.13). The air's density (cold) after the wind was worse held out in 9 of 10 seasons,
#: and rain and snow added nothing (t 0.6 and 0.5): none is used. A coach's range shrinks with the chance
#: (`kick_weather`): he tries from as far as the make chance holds what it does at his usual longest in usual air
#: (outdoor tries from 50 yards or more: 18% of them under 10 mph, 11% at 20 or more). College kicks take the same wind.
KICK_WIND, KICK_WIND_MEAN = -0.0546, 5.63
XP_WIND, XP_WIND_MEAN = -0.2837, 5.53
#: Kickoffs: the touchback at the 35 since 2025, and the share that is one (the 2025-26 play-by-play: 0.21 and
#: 0.16 of kickoffs, onside kicks aside); a return is stopped about the 29 (p10 23, p90 37): KO_RETURN_FROM plus
#: ten times a carry's unit gamma.
KO_TOUCHBACK = 0.19
KO_SPOT = 35
KO_RETURN_FROM = 20
KO_RETURN_TD = 0.004
#: Punts: net yards (mean, spread), returned for a score.
PUNT_NET = 42.5
PUNT_RETURN_TD = 0.003
#: Who gets the ball inside the 12, against his share elsewhere (the 2025-26 charted targets and play-by-play): a
#: tight end is thrown to 1.23 times as often, a fullback 1.86, a wide receiver 0.95, a back 0.80; a passer keeps
#: twice his share of the designed runs (the sneaks; 3.3 times it inside the 2). The board's touchdown chances
#: move each man from here (_pull_td).
ZONE_REC = {"TE": 1.23, "FB": 1.86, "WR": 0.95, "RB": 0.80}
ZONE_QB_RUN = 2.0
#: WHO'S GUARDING WHO. A wide receiver meets the corners on the thirds of the field he is thrown to (the route
#: chart's: the offense's left is the defense's right corner, its right the left corner, the middle the nickel), each
#: corner with what he has allowed this season (the game report's corners, engine/gamescan.coverage_room) shrunk
#: toward the slate's corners by CB_K targets. His catch rate and yards a target move by CB_LEAN of the difference:
#: half, as the report's matchup reads measured short of the plain number (round AIK). The board's projections
#: still set a priced man's own numbers (_pull_players); the corner on him makes the stop, breakup or pick this often
#: when one is made (CB_*), the rest from the defense's own shares.
CB_K, CB_LEAN = 40.0, 0.5
CB_CMP, CB_YPT = 0.64, 7.3
SIDE_SPOT = {"L": "RCB", "R": "LCB", "M": "NB"}
#: A wide receiver's thirds before his own (the league's: 0.39 left, 0.22 middle, 0.39 right), as pseudo-targets.
SIDE_PRIOR, SIDE_K = {"L": 0.39, "M": 0.22, "R": 0.39}, 10.0
CB_TACKLE, CB_PD, CB_INT = 0.3, 0.6, 0.45
#: The pseudo-receiver's catch rate (a throw to nobody in the profile).
CATCH_PRIOR = 0.64
#: A quarterback's box-score carries hold his kneel-downs (QB_KNEELS a game, about a fifth of a starter's
#: carries) and his scrambles, dropbacks he ran out of: SCRAMBLE_PART of the rest (the 2025-26 play-by-play:
#: 0.70 kneels, 1.99 scrambles and 1.28 designed runs a team-game, the designed ones about three yards with the
#: sneaks). The sim kneels on its own and scrambles out of his dropbacks, so he is left his designed runs. A
#: scramble is a dropback's chance, held to a range, and its yards SCRAMBLE_FROM plus an exponential of mean
#: SCRAMBLE_MEAN (about seven; the league's 7.5).
QB_KNEELS = 0.7
SCRAMBLE_PART, SCRAMBLE_MIN, SCRAMBLE_MAX = 0.6, 0.015, 0.11
SCRAMBLE_FROM, SCRAMBLE_MEAN = 1.5, 6.2
#: A carry's yards, two kinds of run: most are ordinary (a gamma of shape RUN_K, shifted down by
#: RUN_SHIFT so a carry can lose yards) and BREAK_SHARE break into the open: BREAK_FROM yards and then a long
#: tail, a Lomax of scale BREAK_SCALE and shape BREAK_ALPHA (mean BREAK_MEAN). The ordinary run's mean is solved
#: from the back's yards a carry, so the two kinds together average it. Measured against the league's carries
#: (about one in ten goes ten yards or more, one in five gains nothing): a single gamma, playsim's game-total shape,
#: made every sixth carry a ten-yard run and drives that stalled into punts.
#: THE LONG ONES (2026-12-03): the break was an exponential of mean 10, which made too many runs of twenty to thirty
#: yards and a third of the league's long ones. The 2024-26 regular seasons' 34,995 designed runs (nflverse): 2.15%
#: went 20 yards or more, 0.90% 30, 0.48% 40, 0.26% 50; the exponential's sims 2.71%, 0.87%, 0.28%, 0.08%. The Lomax
#: is fitted to the league's four: conditional on a break, 12, 22, 32 and 42 yards on reached 21%, 9.0%, 4.8%, 2.6%.
#: THE BODY OF A RUN (2026-12-03). The sims' runs lost yards on 0.4% of carries and went for none on 17%, where the
#: league's designed runs (2024-26 regular seasons, nflverse; 24,952 with 3 or more to go outside the 20) lose yards
#: on 8.8% and go for none on 7.3%: the ordinary run's shift let it reach a yard behind the line at most, and its
#: rounding toward zero sent every draw between a yard lost and a yard gained to no gain. Now a STUFF_SHARE of the
#: ordinary runs are stuffed, losing a yard and then a geometric of ratio STUFF_RATIO more (the league's losses: one
#: yard 43%, two 25%, three 15%, more 17%), the rest a gamma of shape RUN_K shifted by RUN_SHIFT and rounded to the
#: nearest yard. A back's break share grows with his yards a carry (BREAK_SHARE at BREAK_REF, by its ratio to the
#: power BREAK_GAM, held to BREAK_LO-BREAK_HI): backs ranked on half their carries ran the other half's 3 to 9
#: yards alike, and the better third's extra yards came from the long ones (20 yards or more on 4.0% of carries
#: against the lesser third's 1.8%). Fitted on those held-out thirds; the old draw's misfit 1,643, this one's 113.
#: SHORT AND GOAL (2026-12-03). On third or fourth and one or two the league's runs are met at the line for no gain
#: (16% of runs at 1 to go, outside the 10): LINE_STOP of them. The league makes 1 to go 76.5% of the time and 2 to
#: go 64.0%; the old draw, its half yard more in short yardage, 84% and 70%; now 75.8% and 65.2% (the backs' draws
#: set from the whole game's yards a carry, RUN_FIELD). Near the goal the field is
#: short and the defence packed: within GOAL_REACH yards of it STUFF_NEAR of the ordinary runs are stuffed (the
#: league's runs inside the 20 lose yards 11.5% of the time, the open field's 8.8%), and a run that would score is
#: stopped short GOAL_STOP of the time, its yards drawn from his ordinary runs that end short of the goal (at the 1,
#: met at the line). The league's runs score from the 1-2, 3-5, 6-10 and 11-20 51%, 27%, 12% and 3.5% of the time;
#: the sims' had 82%, 45%, 19% and 5%, and now 46%, 30%, 13% and 3.5%, so a red-zone trip ends in a touchdown 59% of
#: the time (the league's 58.5%, the old draw's 63%; 3.3 trips a team-game, the league's 3.2; 2.0 field goals tried).
RUN_K, RUN_SHIFT = 3.5, 1.5
STUFF_SHARE, STUFF_RATIO, STUFF_MOST = 0.085, 0.6, 12
STUFF_MEAN = 1.0 / (1.0 - STUFF_RATIO)
BREAK_SHARE, BREAK_FROM = 0.10, 8.0
BREAK_SCALE, BREAK_ALPHA = 17.0, 2.55
BREAK_MEAN = BREAK_SCALE / (BREAK_ALPHA - 1.0)
BREAK_REF, BREAK_GAM, BREAK_LO, BREAK_HI = 4.8, 2.5, 0.75, 1.35
LINE_STOP = 0.12
GOAL_STOP, GOAL_REACH, STUFF_NEAR = 0.37, 20, 0.125
#: A back's yards a carry is his whole season's, short yardage and the goal line in it; his draw is the open field's,
#: so it is his over RUN_FIELD, the part of the open field's yards a carry his game's carries keep (the league's 4.25
#: on every designed run against 4.71 in the open field; the sims' 0.88-0.89 for a back, 0.80-0.84 for a passer).
RUN_FIELD = 0.885
#: AFTER THE CATCH (2026-12-03). A charted route's yards after the catch were an exponential of its mean, which
#: reached 30 yards on a mid-depth catch one time in 1,300 and on a deep one one time in 900, where the league's
#: 2024-26 completions did one time in 80 and one in 32 (nflverse's yards after the catch, 30,260 completions): a
#: catch that breaks a tackle runs on. Now a Lomax of the route's own mean, its shape by how far the ball went
#: (YAC_ALPHA: under YAC_MID yards, under YAC_DEEP, beyond), fitted to the league's: a short catch's 20, 30 and 40
#: yards on 2.1%, 0.69%, 0.35% (the Lomax 2.1%, 0.73%, 0.31%), a mid one's 3.2%, 1.25%, 0.54% (2.2%, 1.0%, 0.56%), a
#: deep one's 6.5%, 3.1%, 1.4% (4.7%, 2.3%, 1.4%). A throw behind the line (a screen, a swing) runs half an
#: exponential and half a gamma of shape 2 of its mean: the exponential alone made 40 yards twice the league's 0.68%.
YAC_ALPHA = (5.0, 2.3, 2.2)
YAC_MID, YAC_DEEP = 10, 20
#: FOURTH DOWN (2026-12-03): the league's own calls in the first three quarters of the 2024-26 regular seasons
#: (nflverse, 7,535 fourth downs run, thrown, punted or kicked), the share gone for by field (yards to the goal: 75 or
#: more, 50-74, 41-49, 30-40, under 30) and distance (1, 2, 3-4, 5-7, 8 or more). The calls it replaces were set by
#: hand and went for it on fourth and three or four near midfield one time in ten, the league's one in two; on fourth
#: and five to seven between the 30 and the 40 never, the league's one in five; on fourth and two inside the 30 one
#: time in five, the league's one in two. Late-game calls (behind with the clock short, ahead and running it out) are
#: their own, before this; college's are these times CFB_GO.
GO_TABLE = ((0.14, 0.0, 0.0, 0.01, 0.01),
            (0.61, 0.13, 0.08, 0.02, 0.01),
            (0.96, 0.72, 0.51, 0.16, 0.04),
            (0.87, 0.60, 0.41, 0.19, 0.02),
            (0.90, 0.52, 0.23, 0.03, 0.01))
#: FOURTH DOWN AT THE GOAL (8 December 2026). GO_TABLE's last row reads every fourth down under 30 yards out alike,
#: but the league goes far more often close in: inside the 12 (a kick of 29 yards or less) on fourth and 1 93% of
#: the time and on fourth and 2 61%, from 13 to 29 out 83% and 45% (2024-26 regular seasons, GO_SCORE's exclusions,
#: 2,256 fourth downs). The sims went 87% and 41% inside the 12 and kicked the rest, so they tried 0.097 field goals
#: a team-game from 1-4 yards out (the league's 0.058) and scored 2.45 touchdowns (2.55). GO_GOAL is the NFL's row for
#: inside the 12 and its row from 13 to 29, each cell fitted so that, with GO_SCORE's shift for each of the league's
#: own fourth downs, its goes come out as they were (scratch keys2/glfit.py). College keeps GO_TABLE's row. On the
#: suite's match after (6,000 games): inside the 12, fourth and one gone for 92% of the time and two or three 45%,
#: field goals from 1-4 out 0.089 a team-game, 2.49 touchdowns. On the league's own fourth downs the shifted table
#: reads as the league went in every band of distance and shift; the suite's harder spreads leave a few more goes on
#: fourth and four or more (19% and 7%, the league's 15% and 3%), as more of its sides are far behind.
GO_GOAL = ((0.944, 0.64, 0.273, 0.055, 0.013), (0.86, 0.471, 0.205, 0.025, 0.011))
#: FOURTH DOWN BETWEEN THE 30 AND THE 40 (8 December 2026). GO_TABLE's row from 30 to 40 yards out reads them alike,
#: but the league kicks from the 30-35 (a try of 47-52 yards) and goes from the 36-40 far more on four to seven to go:
#: 9% against 24% on fourth and five to seven, 39% against 59% on three or four (2024-26 regular seasons, GO_SCORE's
#: exclusions, 1,040 fourth downs). The sims went for it 30% of the time from the 31-35 and 28% from the 36-40 (the
#: league's 26% and 38%, outside each half's last two minutes) and kicked from the 36-40 56% (48%), the first half's
#: extra field goals that left it a point apart 5.9% of the time (3.7%). GO_MID is the NFL's row for each, fitted as
#: GO_GOAL's (scratch keys2/midfit.py). College keeps GO_TABLE's row.
GO_MID = ((0.892, 0.568, 0.387, 0.087, 0.015), (0.912, 0.76, 0.59, 0.239, 0.029))
#: IN ITS OWN END (8 December 2026). From its own 10 or deeper (outside each half's last two minutes) the league's
#: offence throws less (45% of its snaps from the own 1-4, 53% from the 5-10; 2021-26 regular seasons, 4,673 snaps),
#: its passer is seldom sacked (1.6% and 4.6% of dropbacks) and a sacked passer goes down short of his own goal line:
#: 17% of the sacks from the 5-10 are safeties (15 of 87). The sims threw 59-60% there, were sacked 7.8% and 6.1% of
#: their dropbacks, and every sack that ran past the line was a safety (96% and 47% of them): 0.042 safeties a
#: team-game, the league's 0.024, the extra two points landing finals one and two and five apart. OWN_END, from the
#: own 1-4 and from the 5-10: the call's lean (log-odds, added to the pass's), the sack's chance times, and the share
#: of the sacks that would run past the line that go down short of it instead (at the 1). College keeps its own end.
#: After (the suite's match, 6,000 games): from the own 1-4 45.5% thrown and 1.2% of dropbacks sacked, from the 5-10
#: 54% and 4.6% with 19% of those sacks a safety; 0.019 safeties a team-game (the league's 0.024, about a sixth of it
#: holding in the end zone, which the sims do not call).
OWN_END = ((-0.75, 0.21, 0.35), (-0.3, 0.75, 0.63))
#: FOURTH DOWN BY THE SCORE (7 December 2026). GO_TABLE is the league's whatever the score; the league's own calls lean
#: on it hard. Gone for against the table's chance (2024-26 regular seasons, 8,765 fourth downs outside the last five
#: minutes, the fourth quarter's calls the sims force left out): behind by 17 or more 1.3 times in the first half, 2.7
#: in the third quarter and 4.4 in the fourth; ahead by 9 or more 0.69, 0.73 and 0.54. The sims' calls ran 1.1-2.1
#: and 0.83-0.98, so a side behind in the second half punted where the league's went on (its drives 5.8 snaps against
#: the league's 6.2-6.5, and the league's turnovers on downs fell to the losers), and a side ahead went for it where the
#: league's punted. The NFL's chance is now the table's shifted on the log-odds by its time (the first half, the third
#: quarter, the fourth before its last five minutes) and its lead (behind by 17 or more, 9-16, 4-8, 1-3, level, ahead
#: by 1-8, 9 or more), each fitted so the league's fourth downs are gone for as often as they were, then once more on
#: the sims' own fourth downs (their other calls, the half's last seconds and the long kick, lean a little), and
#: smoothed so it never rises with the lead (GO_FLOOR the least chance a cell takes before its shift). College keeps
#: its calls.
GO_SCORE = ((0.71, 0.06, 0.03, 0.03, -0.24, -0.24, -0.49),
            (3.00, 1.04, 0.69, 0.06, -0.58, -0.58, -0.58),
            (4.80, 3.28, 0.37, 0.37, -0.11, -0.58, -1.32))
GO_FLOOR = 0.003
#: FOURTH AND LONG IN ITS OWN HALF (8 December 2026). One shift for every cell of a time and a lead sent a side down
#: 9 or more in the fourth quarter, before its last five minutes, for it on fourth and 8 or more inside its own 25 in
#: 25% of the sims' games (57 of 224), where the league's went 1 time in 58 (2024-26), and in the third quarter 4.9%
#: against 1.4%, while the same sides went for it in the other half less than the league's did (down 9 or more in
#: the fourth, fourth and five to seven inside the 30: 64% against 94%). Fitted on the league's 8,765 fourth downs with
#: GO_SCORE again (ideas/go2/gofit3.py): a fourth and 8 or more from the side's own 26 to 50 takes GO_LONG[0] of a
#: positive shift (22 of 560 gone for), one inside its own 25 GO_LONG[1] (3 of 304, the table's own 1%); GO_SCORE is
#: that fit's, moved twice more by the sims' own calls against the table on the suite's match (their other calls lean
#: a little: each cell's shift by the log of the league's lean over the sims', 4,000 games a round, the second round
#: only where it moved a cell 0.08 or more) and smoothed so it never rises with the lead (cells pooled where it did).
#: Down 9 or more in the fourth, fourth and 8 or more inside its own 25: 0.5% of the sims' games (the league's 1.7%);
#: down 9 or more inside the other side's 30 on fourth and five to seven 78% (94%). The finals on the suite's match at
#: four prices (72,000 games each way, each price's own spread): the margins 12.48 about the price (12.45 before; the
#: league's 12.54 about the close, give or take 0.23 on its 1,538 games), the totals 13.00 (13.06; 13.08), margins of 3
#: 13.4% (13.6%; the league's about 14.4% at these prices) and of 7 8.0% (8.1%); snaps and drives a side as they were.
GO_LONG = (0.79, 0.0)
#: THE LAST FIVE MINUTES' FOURTH DOWNS (2026-12-03). The league's own calls with five minutes or less left in the
#: fourth quarter (2021-26 regular seasons, nflverse, 2,856 fourth downs): by the last two minutes or the three before
#: them, the offence's score (behind by 17 or more, 12-16, 9-11, 4-8, 1-3, level, ahead by 1-3, 4-8, 9 or more) and
#: whether a field goal is in range, the share kicked and gone for (the rest punted). The hand-set calls they replace
#: went for it on fourth down behind by 1-3 with two to five minutes left by the early-game table (the league kicks
#: 87% of the time), and level (79%), and never kicked behind by 9-11 (the league: 72-88%, to make it one score), so
#: a close game's last score was a field goal too seldom and a margin of three came 11.7% of the time (the league's
#: 15%). College keeps its calls.
LATE_CALL = ((((0.076, 0.924), (0.0, 0.789)), ((0.03, 0.97), (0.0, 1.0)), ((0.724, 0.276), (0.07, 0.907)),
              ((0.0, 1.0), (0.0, 0.981)), ((0.989, 0.011), (0.168, 0.782)), ((0.891, 0.109), (0.09, 0.067)),
              ((0.812, 0.156), (0.0, 0.119)), ((0.831, 0.138), (0.011, 0.105)), ((0.415, 0.538), (0.0, 0.085))),
             (((0.134, 0.866), (0.008, 0.685)), ((0.0, 1.0), (0.0, 0.939)), ((0.884, 0.116), (0.038, 0.923)),
              ((0.312, 0.688), (0.0, 0.49)), ((0.872, 0.128), (0.048, 0.435)), ((0.788, 0.212), (0.045, 0.136)),
              ((0.7, 0.3), (0.014, 0.043)), ((0.822, 0.164), (0.007, 0.066)), ((0.766, 0.219), (0.005, 0.073))))
#: THE LATE BOX (2026-12-03). With five minutes or less left a side ahead runs into a defence that expects it: the
#: league's designed runs outside the 10 gain 3.84 yards (4.59 in the first three quarters, 4.46 earlier in the
#: fourth), lose yards or gain none 22% of the time (17%) and go 10 yards or more 8.7% (11.5%); the sims' ran as in
#: any other quarter (4.86), so a side ahead late kept the ball, kicked field goals on 12% of its drives (the
#: league's 5-7%) and stretched its lead. Its runs there take BOX_BRK of a back's breaks, BOX_STUFF of the stuffs and
#: BOX_MU of his ordinary run's scale.
BOX_BRK, BOX_STUFF, BOX_MU = 0.72, 1.5, 0.92
#: PLAYING FOR THE KICK (2026-12-03). Level or behind by 1-3 in the last three minutes with the ball in range (a kick
#: of 50 yards or less), the league's sides run the clock down and kick at the end: half their plays one to three
#: minutes out are designed runs (the sims' 18%), and their kicks come with 9 seconds left (the median; 44% at 5 or
#: less), the sims' with 45, which left the other side time to answer. In the last DRILL_CLOCK seconds such a side
#: leans to the run by DRILL_LEAN, lets the play clock run as a side ahead does (MILK_RO) and calls no timeout; it
#: kicks with the clock all but gone (a fourth down before that: LATE_CALL).
DRILL_CLOCK, DRILL_FGD, DRILL_LEAN = 150, 50, 0.9
#: THE SPIKE (2026-12-03). With no timeout left in the last SPIKE_BY seconds a hurrying side runs to the line and
#: spikes the ball: the league's spikes come 15 seconds after the snap before (the median), the sims' waited out the
#: whole hurry (17-26) and the clock ran out on a drive that started with one to two minutes left 21% of the time (the
#: league's 6%).
SPIKE_BY, SPIKE_RO, SPIKE_SPREAD = 40, 7, 5
#: THE TWO-MINUTE DRILL'S THROWS (2026-12-03). In the last two minutes of a half a hurrying side throws into a
#: defence playing deep: the league's passers complete 61% before the half and 56-60% behind late in the game (66% in
#: the first three quarters), and behind late they are picked off on 4.6% of their throws (2.1%), and they run 13% of
#: the time (the sims' 20%). The sims' threw as at any other time, so a side behind kept the ball and the clock
#: running and its late drives ran out of time (the clock ended 18-23% of its drives from one to two minutes out, the
#: league's 6%). A catch's odds against outside the red zone are HURRY_ODDS times (the half, the game level or
#: behind; the red zone's are the league's own already, EZ_ODDS) and a pick HURRY_INT times as likely (the half,
#: the game behind); behind late a side leans HURRY_LATE_LEAN more to the throw. The game's late catches took their
#: odds down to the league's 56% only with their own length (DRILL_YDS, 7 December): alone, the sims' shorter catches
#: (10.8 yards, the league's 11.6 against a deep defence) took a side behind by 4-8 to a touchdown on 18% of its late
#: drives (the league's 31%, the sims' 24% without), and a margin of three came less often (12.2%, against 13.2%).
HURRY_ODDS, HURRY_INT, HURRY_LATE_LEAN = (1.25, 1.3), (1.2, 2.3), 0.55
#: THE SOFT DEFENCE LATE (2026-12-03). From five minutes to two in the fourth the league's side ahead by a score plays
#: soft: the side behind 4-8 gains 12.0 yards a catch and 6.83 a dropback (10.9 and 6.31 in the first three quarters)
#: and converts 41.5% of its third downs, behind 1-3 11.8, 6.58 and 42.4% (2021-26 regular seasons); the sims' side
#: behind played the first quarters' defence (10.3, 5.80 and 37%; 10.6 and 6.16), so its drives from 3-5 minutes out
#: ended in a touchdown 29% of the time (the league's 43%). A catch outside the red zone runs on PREVENT_YDS times
#: (behind 1-3, behind 4-8): 11.6 yards and 6.66-6.72 a dropback, third downs 38-40%, those drives 33% touchdowns. The
#: last two minutes keep their own drill (HURRY_ODDS; its yards a dropback are the league's already, 5.7 and 6.1).
PREVENT_YDS = (1.11, 1.17)
#: THE CATCH TO THE STICKS LATE (the audit's 2c, 7 December 2026). In the fourth quarter's last five minutes the
#: league's side behind 1-8 is caught short of the sticks on 15% of its third-down catches outside the red zone with
#: ten yards or fewer to go from 5:00 to 2:01, and 18% in the last two minutes (23% in the first three quarters;
#: 2021-26, nflverse): a defence sitting deep gives up the catch and lets it run, and the throws go past the marker.
#: The sims' were short 27% and 32% of the time, so they converted 39-40% of those third downs from 5:00 to 2:01 (the
#: league's 44% behind 1-3, 43% behind 4-8) and 35% in the last two minutes (39% and 42%). Such a catch short of the
#: sticks now runs to them PREVENT_STICKS of the time: short 15% and 17%, those third downs 46% and 39%.
PREVENT_STICKS = 0.45
#: THIRD DOWN, AS THE LEAGUE PLAYS IT (8 December 2026; the NFL's VERSION 32). The league's passers (2024-26 regular
#: seasons, regulation outside each half's last two minutes, band-weighted to the suite's prices) are sacked on
#: 4.6-4.9% of their first-down dropbacks, 5.3-5.7% of their second and, on third, 7.0% at one or two to go, 9.2% at
#: 3-6, 10.7% at 7-10 and 9.5% past ten; a first or second down's throw is caught 68-69% of the time, a third down's
#: 61%, 60%, 57% and 64% by the same distances. The sims' were sacked 5.8-6.5% and caught 63-67% on every down, and
#: their third downs converted as the league's only because their catch fell short of the sticks as often as on any
#: down. SACK_DOWN takes a dropback's sack chance by the down (third and fourth by the distance: 1-2, 3-6, 7-10, 11 or
#: more), scaled so a passer's sacks over a game stay his own; CATCH_DOWN a throw's odds against the catch the same
#: way; and STICKS3 of a third or fourth down's catch short of sticks short of the goal (15 or fewer to go) is made at
#: them, as the league's throw to the marker (a side behind by 1-8 in the last five minutes keeps PREVENT_STICKS, its
#: own: there both ran past the league's, 12% of the catches short against its 15%). The first three quarters' third
#: down catch now falls short of the sticks 23% of the time (the league's 22.9%; 31% before). On the suite's match
#: with the route chart's fixture (4,000 games) the
#: sims are sacked 4.6-5.1% on first down, 5.3-5.5% on second and 7.2%, 9.0%, 10.2% and 9.1% on third, caught 68-69%,
#: 65-68% and 62%, 61%, 59% and 65%, and their third downs convert 62.5%, 46.2%, 32.0% and 17.7% of the time (the
#: league's 63.9%, 46.9%, 32.0% and 16.9%; 63.2%, 49.4%, 34.4% and 15.7% before; scratch ideas/stall/third_fit.py).
#: On 32,000 games of it against the same games without it: sacks 2.48 a side (2.46), completions 22.5 (22.4),
#: touchdowns 2.46 (2.44), field goals tried 2.05 (2.04), punts 3.70 (3.68); finals by three 13.9% (13.8%; the
#: league's 14.4%), six 6.9% (6.7%; 6.7%), seven 8.0% (8.25%; 7.9%), overtime 5.9% (6.05%; 5.7%). College keeps its
#: calls.
SACK_DOWN = ((0.78, 0.78, 0.78, 0.78), (0.865, 0.865, 0.865, 0.865), (1.15, 1.435, 1.615, 1.455))
CATCH_DOWN = ((0.9, 0.9, 0.9, 0.9), (0.9, 0.9, 0.9, 0.9), (1.13, 1.26, 1.37, 1.1))
STICKS3 = 0.15
#: THE DRILL'S CATCHES (the audit's 2c, 7 December 2026). In the last two minutes the league's side behind 4-8
#: completes 54% of its throws for 11.6 yards a catch, behind 1-3 58% for 11.7; the sims' 63% for 10.3 and 65% for
#: 11.0: the same yards a dropback, but in more and shorter catches that kept the clock running, so the clock ended
#: 23% of a side behind 4-8's drives from one to two minutes out (the league's 9%). Its catches outside the red zone
#: run on DRILL_YDS times there (with HURRY_ODDS' fewer of them): 59% for 11.0 and 60% for 11.8.
DRILL_YDS = 1.08
#: THE SECOND HALF'S SCORE EFFECTS (the audit's 2b, 7 December 2026). In the second half the sims' side behind by 9 or
#: more converted 34.3% of its third downs (the league's 37.9%): a big deficit meets the soft shell. From the third
#: quarter a side behind by LEAD_SHELL[0] or more throws outside the red zone at LEAD_SHELL[1] of its catch's odds
#: against (35.3%, the margins' spread 12.57 about their mean against the league's 12.54 about the close, with
#: GO_SCORE). LEAD_BOX, a lead's runs into the box at its share of the carry, is measured and off: at 0.965 it took a
#: side ahead by 9 or more from 4.61 a carry to 4.53 (the league's 4.49) but the margins' spread to 12.44, and moved
#: the snaps against the margin by nothing the noise does not (GO_SCORE carried that). The NFL's (college's measured
#: nothing).
LEAD_BOX = None
LEAD_SHELL = (9, 0.92)
#: THE TRY FOR TWO (2026-12-03). The league's own calls after a touchdown (2021-26 regular seasons, 7,681 tries): for
#: two 2.2% of the time in the first half, then by the quarter (the third, the fourth before its last five minutes,
#: its last five) and the scoring side's lead after the six — behind by 5 in the third 62%, by 2 90%, ahead by 5 56%;
#: in the fourth the chart's cells nearly always, and behind by 8-9 a third to a half of the time, behind by 1 late
#: 22%; any other lead TWO_ELSE. The sims went for two at random 4% of the time in every quarter and by a hand-set
#: chart in the fourth, so a first half ended a point or two apart 9.1% of the time (the league's 6.4%). College and
#: overtime keep their calls.
#: Refitted on 8 December (the NFL's VERSION 30): the league goes for two more since 2024 (2024-26: 7.8% of the third
#: quarter's tries, 21.2% of the fourth's before its last five minutes, 23.7% in them, the sims' 7.1%, 15.7% and
#: 19.8% on the old chart). A cell holds 2024-26's share where it has 20 tries or more, else 2021-26's where that has
#: 5 or more, kept when 0.05 or more and two or more went for two (one is not a habit), so the old chart's thin cells
#: come in as the league calls them: behind by 13 in the fourth (15 of 15), by 16-18 most of the time, ahead by 4
#: late 80%, by 15 and 19 a fifth to a third of the time. On the suite's match (72,000 games on two seed blocks):
#: the fourth's windows 20.2% and 23.1%, finals by three 14.0% (13.65%; the league's 14.4%) and by six 6.65%
#: (6.15%; 6.7%). The third quarter's 9.9% (the league's 7.8%) is the sims' scores after a six (behind by 2, ahead by
#: 1, 5 or 12 more often than the league's), each cell's share the league's.
TWO_FIRST, TWO_ELSE = 0.022, 0.02
TWO_CHART = ({-25: 0.57, -18: 0.8, -12: 0.13, -11: 0.12, -10: 0.67, -9: 0.22, -8: 0.12, -5: 0.65, -2: 0.9, 1: 0.55,
              4: 0.11, 5: 0.56, 12: 0.19, 19: 0.36, 26: 0.17},
             {-29: 0.57, -23: 0.8, -20: 0.4, -19: 0.31, -18: 1.0, -17: 0.29, -16: 0.58, -13: 1.0, -12: 0.4, -11: 0.09,
              -10: 1.0, -9: 0.45, -8: 0.45, -6: 0.08, -5: 1.0, -2: 0.96, 1: 1.0, 4: 0.36, 5: 1.0, 7: 0.12, 10: 0.09,
              12: 0.91, 15: 0.21, 19: 0.33},
             {-25: 0.2, -18: 0.57, -17: 0.7, -16: 0.67, -15: 0.11, -13: 0.8, -12: 0.62, -11: 0.15, -10: 1.0, -9: 0.31,
              -8: 0.55, -5: 1.0, -2: 1.0, -1: 0.11, 1: 1.0, 4: 0.8, 5: 1.0, 10: 0.15, 12: 0.71, 15: 0.27})
#: OVERTIME (2026-12-03), under the rule since 2025 (both sides get the ball, then the next score wins; the league's
#: 27 overtime games of the 2025-26 regular seasons, nflverse). The first side's touchdown is kicked (9 of 9), and a
#: touchdown that answers it a point behind goes for two and the win OT_TWO of the time (5 of 5; one made it); level
#: after its six a side kicks for the win, two behind it goes for the tie. Once the other side has had the ball and
#: failed to score, a side kicks the winning field goal when in range (the league's overtime games ended by six 11%
#: of the time, the sims' 29%: they played on for the touchdown), and the answer to a touchdown got no try at all, so
#: the first side won 80 of the sims' 92 such games.
OT_TWO = 0.9
#: A catch's chance by where the ball is: a player's catch rate is over all his targets, so the
#: tight windows near the goal line are taken from the open field's (odds against, multiplied).
ODDS_OPEN, ODDS_RED, ODDS_GOAL, ODDS_LONG = 0.85, 1.15, 1.55, 1.08
#: The NFL's throw with no route from 5 yards and in (8 December 2026, with FIRST_ZONE; college keeps ODDS_GOAL):
#: with first down run more often near the goal the suite's plain throws there came on the league's downs (first down
#: 31% of them, the league's 28%, 40% before) and on 4,077 of them scored 49.0% of the time and were caught 53.6%,
#: where the league's (2024-26 regular seasons) score 45.4-45.8% and are caught 52%. At 1.8 they score 45.3% and are
#: caught 49.9% (4,204 throws; 1.95: 44.3% and 48.9%): the touchdown held to the league's, the catch two points
#: short of it (scratch ideas/stall/goal_line_fit.py).
ODDS_GOAL_LINE = 1.8
#: GAME SCRIPT (2026-12-03): a shift to the pass call's log-odds by the quarter (1-2, 3, 4) and the score (behind by
#: 17 or more, 9-16, 1-8, level, ahead by 1-8, 9-16, 17 or more), beside the hurry and the clock-milking of the last
#: minutes. It was set by hand (behind by 14 or more in the second half +0.8, ahead by 14 or more -0.6), and with the
#: milking a side ahead by 17 in the third quarter dropped back 27% of the time where the league's do 49%; behind by
#: 9-16 in the fourth 76% (82%), ahead by 1-8 in it 46% (50%). Fitted on the league's dropbacks (2024-26 regular
#: seasons, nflverse; the last two minutes of each half left to the hurry) by playing the suite's match at spreads of
#: 3 and 9 and moving each cell by its gap, three rounds: every cell within 0.03 of the league's. Fitted again with
#: each offence's day (VERSION 17, three rounds on 6,000 games each), where the later versions had let cells drift
#: (ahead by 17 or more in the first half 59-62% against the league's 54%, level in the fourth 64% against 59.5%):
#: every cell within 0.021 on 6,000 fresh games. (The calibration sets a side's whole pass rate from its passer's
#: attempts, so the table moves only its shape by quarter and score.) Read again at VERSION 29 (8 December, 6,000
#: games at spreads of 3 and 9; scratch script/cells.py): every cell within 0.035, most a point or two over, the first
#: half's side behind by 17 or more 0.618 (the league's 0.599), its cell moved by the gap (0.08 to 0.0: 0.609).
SCRIPT = ((0.0, -0.01, -0.11, -0.17, -0.19, -0.23, -0.38),
          (0.39, 0.13, -0.1, -0.17, -0.22, -0.37, 0.25),
          (0.4, 0.72, -0.1, -0.03, 0.04, -0.51, -0.69))
#: College keeps the table it had (the refit is the NFL's own; no college game has measured one).
SCRIPT_CFB = ((0.22, 0.16, 0.05, -0.05, -0.04, -0.07, 0.01),
              (0.61, 0.29, 0.05, 0.0, -0.06, -0.21, 0.52),
              (0.45, 0.76, -0.09, 0.19, 0.24, -0.34, -0.51))
#: THE LEAD BACK RESTED (2026-12-03). The league's lead backs (the team-season's most designed runs) take 53-61% of
#: their side's runs whatever the score until the fourth quarter, and in it 30% when either side leads by 17 or more
#: and 51% when their own side leads by 9-16 (2024-26 regular seasons, nflverse), the backups finishing the game; the
#: sims kept his share all game, so his yards rose and fell with the margin (+0.46 about the spread, the league's
#: +0.28). In the fourth quarter he keeps REST_LEAD of his share (a blowout either way, ahead by 9-16).
REST_LEAD = (0.52, 0.9)
#: EACH BACK'S GAME (2026-12-03). A back's share of his side's backs' runs moves from game to game far more than
#: chance moves it: about his own last four games the league's lead backs' moved 0.17-0.19 (2023-25 regular seasons),
#: chance and his four games' own noise 0.12; the sims' moved only by chance (0.107 a game). His share of the runs is
#: drawn each game, a log spread of BACK_SD (a passer's designed runs are his own), the whole kept.
BACK_SD = 0.25
#: A STARTER'S EARLY EXIT (2026-12-03). In the 2022-25 regular seasons (the weekly stats) a club's usual passer who
#: threw in a game threw under 20% of its throws in 1.3% of his games, under 40% in 2.6%, under 60% in 4.1% and under
#: 80% in 6.8%: in games his side lost by 17 or more 22.7%, 14.8% and 9.4% (under 80, 60 and 40%; hurt or benched),
#: won by 17 or more 3.3%, 1.2% and 0.8%, the rest 5.1%, 3.1% and 1.9%. College's (its play-by-play, FBS against FBS,
#: 2022-25): 2.3%, 4.8%, 8.6% and 17.5%; lost by 17 or more 30.5% and 17.9% (under 80 and 60%), won by 17 or more
#: 19.1% and 5.4% (rested), the rest 12.1% under 80% and 3.8% under 40%. The sims' passer never left: a bet on him
#: stands once he plays, so his overs ran long. Each side's starter now leaves with QB_EXIT's chance a game, at a time
#: drawn evenly through regulation, or sits in a game going away (QB_PULL), and the side's second passer (the one who
#: threw its other passes lately, else a stand-in) takes his throws, his runs and a day a little worse (BACKUP_DAY on
#: the side's efficiency; the board's own: a backup it calls a downgrade costs about three points a game, one as good
#: nothing). On the suite's match (4,000 games): the NFL's 1.2%, 2.6%, 4.6% and 6.2%, lost by 17 or more 20.4%, 15.0%
#: and 6.9%, won by 17 or more 2.6%, 1.4% and 0.6%, the rest 4.8%, 3.6% and 2.3%; college's 2.6%, 4.4%, 7.0% and
#: 12.5%, lost by 17 or more 24.9% and 16.0%, won by 17 or more 18.3% and 3.0%, the rest 9.3% and 4.1% under 40% (the
#: league's close games hold its two-passer sides, which no single starter's exit plays). The starter's passing yards
#: fall 3-5% on average, his median less.
QB_EXIT = {"nfl": 0.05, "cfb": 0.10}
#: A RECEIVER'S OR A BACK'S EARLY EXIT (the audit's 2k, built 7 December 2026). In the league's 2022-25 regular seasons
#: (the weekly stats, men with eight games or more) a receiver who averages four catches ended at a fifth of his
#: catches or fewer in 2.5% of his games and at a fifth of his targets in 1.5% (the sims' 1.8% and 0.8%); a back at
#: twelve carries at a fifth of his carries in 1.2% (0.3%): a man hurt early or sat. Each listed receiver and each
#: back now leaves with this chance a game (a receiver's, a back's: Match.exits, by his position), at a time drawn
#: evenly through regulation, and his teammates take his part of the throws and the runs from then on (no new man; a
#: back's runs go to the other backs, never the passer). The calibration hands each man back what his own exits cost
#: him (_exit_keep), so his mean stays the board's. College's (2022-25, the play-level player stats, men with eight
#: games or more): a four-catch receiver at a fifth of his catches 1.8% of his games, which its sims pass already (2.8%,
#: no exit: none added), and a twelve-carry back 1.5% with his carries spread 2.33 times their mean, its sims' 0.3% and
#: 1.99: a back leaves 5% of his games (1.5% and 2.34 on the suite's match at -3 to -21), its swings the shared ones.
SKILL_EXIT = {"nfl": (0.025, 0.035), "cfb": (0.0, 0.05)}
#: ... and with the exits a league's men swing less from game to game otherwise, so their spreads stay the league's:
#: (a first read's target swing, a depth man's, a back's share swing) where SKILL_EXIT holds the league, in place of
#: TGT_SD_LO, TGT_SD_HI and BACK_SD. On the suite's match at four prices (8,000 games) a four-catch receiver's catches
#: spread 1.13 times their mean (the league's 1.10, the sims' 1.11 before) and his targets 1.26 (1.20, 1.25), at a
#: fifth of his catches 2.3% of his games and of his targets 1.4%; a twelve-carry back's carries 2.05 (1.98, 1.96), at
#: a fifth of them 0.9%. (At 6% and 3.5% with the old swings, the tails' 3.4% and 1.0% spread his catches 1.28.)
SKILL_SWING = {"nfl": (0.05, 0.2, 0.18)}
#: The part of a side's snaps still to come, on average, when a man leaves (his time drawn evenly through regulation):
#: what the calibration hands back to a man whose own exit costs him, and takes from the teammates it pays (_exit_keep).
EXIT_LEFT = 0.5
BACKUP_DAY = 0.92
#: A starter sat down in a game going away, by league: (his side ahead, his side behind), each (the lead, the quarter
#: and the clock left in it from which it is asked, the chance he sits) or None, asked once at his side's first snap
#: there (rested well ahead, benched well behind).
QB_PULL = {"nfl": ((21, 4, 480, 0.2), (17, 3, 900, 0.15)), "cfb": ((17, 3, 300, 0.6), (24, 3, 300, 0.25))}
#: THE END ZONE (2026-12-03). The league's throws near the goal (2024-26 regular seasons, nflverse's air yards) are
#: caught far less often when thrown into the end zone than short of it: inside the 10 35-47% against 67-68%, from
#: 11-20 31-35% against 70-72%. The sims' charted routes took one odds-against for the whole zone and caught the
#: end-zone throws 52-60% of the time, the short ones 62-64%. Now a charted route's throw into the end zone (its air
#: yards reach the goal) takes EZ_ODDS and one short of it SHORT_ODDS, by its yards to the goal (5 and in, 6-10, 11-15,
#: 16-20, 21-30). A catch short of the goal from 6-20 ran in more often than the league's (6-10: 39% against 31%,
#: 16-20: 10% against 7.6%): YAC_STOP of those that would score are stopped short. A throw with no route (college's,
#: a receiver the chart does not know) has no air yards to split by: inside the 10 it was caught 55-58% of the time
#: where the league's are 50-55% (ODDS_GOAL 1.4 to 1.55), and caught from 6-20 it scored a sixth more often than the
#: league's catches do (YAC_STOP_PLAIN of those that would score are stopped short).
EZ_ODDS = (2.15, 2.85, 1.95, 2.4, 1.7)
SHORT_ODDS = (1.13, 1.06, 0.83, 0.83, 0.95)
YAC_STOP, YAC_STOP_PLAIN = 0.2, 0.12

# ---- what a stat line holds (one row of NS numbers a player) -----------------------------------
NS = 16
PA, PC, PY, PTD, PINT, RA, RY, RTD, TG, REC, RECY, RECTD, FGM, FGA, XPM, SK = range(NS)
STAT_NAMES = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rush_td",
              "targets", "receptions", "rec_yds", "rec_td", "fg_made", "fg_att", "xp_made", "sacked")

# ---- a recorded play ---------------------------------------------------------------------------
#: kind
RUN, PASS, INC, SACKED, INTERCEPTED, PUNT, FIELD_GOAL, KICKOFF, EXTRA_POINT, TWO_POINT, KNEEL, SPIKE, \
    PENALTY, TIMEOUT, MARK = range(15)
KIND_NAMES = ("run", "pass", "incomplete", "sack", "interception", "punt", "field_goal", "kickoff",
              "extra_point", "two_point", "kneel", "spike", "penalty", "timeout", "mark")
#: flags
F_TD, F_FIRST, F_TURN, F_FUM, F_SAFETY, F_OOB, F_TB, F_GOOD, F_DEF, F_DOWNS, F_ONSIDE, F_HAIL, F_RET, \
    F_FAIR, F_SCRAMBLE = (1 << i for i in range(15))
FLAG_NAMES = ("td", "first_down", "turnover", "fumble", "safety", "out_of_bounds", "touchback", "good",
              "defense_scores", "on_downs", "onside", "hail_mary", "returned", "fair_catch", "scramble")
#: a MARK's code (in the yards field)
M_TWO_MIN, M_QUARTER, M_HALF, M_OVERTIME, M_FINAL = 1, 2, 3, 4, 5
#: a PENALTY's code (in the second actor's field): each foul's (name, by the offence, yards (0: pass interference's
#: spot), an automatic first down, called after the snap (the play's six seconds run)); half the distance to the goal
#: where that is less. web/js/simgame.js names them in this order.
PEN_KINDS = (("False start", True, 5, False, False), ("Offensive holding", True, 10, False, True),
             ("Defensive offside", False, 5, False, False), ("Pass interference", False, 0, True, True),
             ("Defensive holding", False, 5, True, True), ("Delay of game", True, 5, False, False),
             ("Illegal formation", True, 5, False, True), ("Personal foul", True, 15, False, True),
             ("Roughing the passer", False, 15, True, True), ("Personal foul", False, 15, True, True))
PEN_NAMES = tuple(k[0] for k in PEN_KINDS)
#: The fields of a recorded play, in order.
FIELDS = ("q", "clock", "clock_after", "pos", "down", "dist", "yl", "kind", "yds", "a", "b", "flags",
          "home", "away", "wp", "t1", "t2", "rt", "air")
#: The defenders a replayed play credits (credit_defense), by its kind: a run or a catch, its tackler (``t2`` beside
#: him when the tackle was shared, an assist each); a sack, its sacker; an interception, its taker; an incompletion,
#: the man who broke it up (``t1``) and a hit on the passer (``t2``). -1 for none.
T1, T2 = 15, 16
#: A throw's route (an index into engine/simroutes.ROUTES, -1 for none or a play that is no throw) and how far the
#: ball travelled past the line (air yards), for the field to draw the receiver running it (replay).
RT, AIR = 17, 18
#: A Hail Mary is a go route (engine/simroutes.ROUTES).
ROUTE_GO = 2
#: The share of a team's throws aimed at a receiver: the rest are thrown away, spiked or batted down. Measured in
#: the record's backtest (2026-12-01): a receiver out of the profile used to take his share with him, to nobody, so a
#: team's receivers saw 78% of its throws and its passer completed 48% where real ones complete 64%.
RECV_SHARE = 0.955
#: Seconds off a running clock between snaps (the huddle and the play clock), RUNOFF to RUNOFF + RUNOFF_SPREAD, times
#: the game's own tempo (a spread of PACE_SD, the same for both teams).
#:
#: LEARNED FROM THE RECORD'S BACKTEST (2026-12-01: 279 games of 2025 and 2026, each played from the logs before it at
#: its closing line, engine/simrecord grading it). At 25 seconds the games ran 67.7 runs and passes a team where the
#: league ran 59-60, a starter threw 37.8 times where he threw 31.9, and with the points held to the line the extra
#: drives spread the margin too wide (13.4 a game about the line; 13.2 over 28 seasons, 12.2 over the last five) and
#: the total too narrow (12.3; 13.4 and 13.1), the two teams' points pulling apart (-0.09; the league's -0.04 to 0).
#: At 34 seconds: 59.5 a team, 32.7 throws. A game's own tempo, the same for both teams, then puts the two scores
#: together: at a spread of 0.2 the margin 12.9, the total 13.2, the two scores +0.02. 0.3 is too wide (14.2).
#:
#: THE SECOND PASS (the same day, held against the 2025-26 play-by-play a team-game, weeks 6 on): with the throws
#: reaching receivers (RECV_SHARE) completions ran the clock and the games fell to 56.6 snaps a team (the league
#: 60.6-61.4); the sim knelt 1.7 times a team-game (0.8), took a fifth of its quarterback's carries twice (as his
#: box line's kneels and its own) and scrambled half as often as he does. With the kneels and scrambles read out of
#: his carries (QB_KNEELS, SCRAMBLE_PART), kneels where the league kneels (HALF_KNEEL, the two-minute warning) and 30
#: seconds: 60.7 snaps, 36.7 dropbacks (36.2-36.6), a 0.605 dropback share (0.597), 12.9 third downs converted 0.385
#: (12.5, 0.397), 2.1 field goals tried (2.0-2.2).
#:
#: THE THIRD PASS (2026-12-03, with the league's fouls, PENALTY_RATE): ten fouls a game where the loop had called six
#: took their snaps from the plays, 59.4 a team at 30 seconds. At 28.5 (the test teams, 3,000 games): 60.8 a team,
#: 37.4 dropbacks, a 0.615 share, 12.5 third downs converted 0.404, 2.04 field goals tried, 10.1 fouls a game.
#:
#: THE FOURTH PASS (2026-12-03, after the long plays, the fourth-down table and the routes' depths). Against the
#: 2024-26 play-by-play a game's pace ran too loose: a side's snaps moved 9.9 a game (the league's 8.3) and the two
#: sides' drives 3.7 (3.1), so the two scores rose and fell together (+0.10; the 2021-25 closing lines' margins
#: 12.6 and totals 13.1 put the league's at +0.03) and the margin ran narrow (12.0). And it was the pace alone that
#: moved a passer's throws as much as the league's do (his attempts' variance 1.6 of his average once the games he
#: left early are set aside): a narrower pace left them 1.4. So the game's tempo is narrowed to PACE_SD 0.1 and
#: each side's game plan swings its lean to the pass by PLAN_SD each game: snaps 8.2 a game, drives 3.1, margin
#: 12.3, total 12.9, scores +0.05, attempts 1.57 of the average (the league's 1.5-1.8), passing yards 16-17
#: (17-21), the lead back's carries 1.8-1.9 (1.7-1.9). (2,000 games of the suite's match at each setting.)
#:
#: THE FIFTH PASS (2026-12-03, with the tempo by the score, TEMPO_SHIFT): the hurry at the league's pace and a
#: side behind by a score huddling until the last two minutes left the games 58.5 snaps a team at 28.5 seconds;
#: at 26 (the test teams, 1,500 games at 27, 26.5 and 26): 60.8, the level first half's gap 37 (the league's 38.3).
#: With a foul's, an incompletion's and an out-of-bounds play's clock the league's (PEN_RO, 2026-12-03) the snaps came
#: 63 a side at 26; at 27 the gap after an in-bounds play is the league's 37.9 and a side runs the league's snaps.
#:
#: THE SIXTH PASS (2026-12-07, with a run's and a sack's own seconds, RUN_S and SACK_S): kept at 27 (27.5 met the
#: league's snaps a side only by running the in-bounds gaps long; RUN_S above).
RUNOFF, RUNOFF_SPREAD = 27.0, 11
#: THE THIRD AND FOURTH DOWN CALL BY THE DISTANCE (7 December 2026; the audit's 2b, and Ethan of the sims: "fix that
#: and any other issues"). In the league's 2024-26 regular seasons (nflverse, regulation) a side throws on third down
#: 24% of the time at a yard to go, 67% at two or three, 91% at four to six, 94% at seven to ten and 89% past ten (a
#: draw or a screen, the down given up); on fourth down 25%, 89%, 97%, 96% and 97%. The sims' lean grew a straight
#: line with the distance (0.35 a yard past three), so they threw 43% at a yard and ran a quarter of their third and
#: fours-to-sixes: play by play they converted as the league does (a throw on third and four to six 48.6% against
#: 48.2%, a run 38.2% against 37.3%) but called the wrong plays, and fourth and four to six converted 43.8% against
#: 49.7%. LATE_LEAN is the NFL's lean (log-odds) on third and fourth down by the distance (a yard, 2-3, 4-6, 7-10 and
#: 11 or more); college keeps the straight line.
LATE_LEAN = ((-1.56, 0.37, 2.02, 2.6, 1.87), (-1.6, 1.54, 2.84, 2.6, 2.8))
PACE_SD = 0.1
#: THE GAME'S SCORING AIR AND EACH SIDE'S DAY (2026-12-03). The league's games land 13.08 points (standard deviation)
#: from their closing total and 12.54 from their closing spread (2021-26 regular seasons, 1,538 games): a side's points
#: spread 9.06 about the market and the two sides' run together +0.04 (their yards a play +0.13 against their own
#: seasons). The sims' sides spread 8.8 and ran together +0.02 (yards a play +0.09), so the total spread 12.6 and the
#: margin 12.3: each game had its pace and each side its plan, but no offence had a day of its own and nothing was
#: both offences' alike (the officials, the field, the forecast's misses, both defences' form). ENV_SD is that air,
#: drawn once a game for both offences, and DAY_SD each offence's own day, both entering as the team's efficiency
#: does (the catch's odds and yards, the run's, the sack and the pick): a side 9.07, together +0.04 (yards a play
#: +0.12), the total 13.06 and the margin 12.61 (the suite's match at four prices, 24,000 games landed on the price;
#: the air alone at 0.045 tied the sides +0.09 and spread the total 13.4). College keeps its own game.
#: Read again on 8 December 2026 (the NFL's VERSION 28) as a real game is played, with the route chart every NFL
#: game's file carries (72,000 games of the suite's match each way; scratch go2/big.sh): the margins had come to 12.35
#: about the price, the totals 13.00 (the league's 12.54 and 13.08, give or take 0.23 on its 1,538 games). Each
#: offence's day at 0.04 and both goal lines (GO_GOAL, OWN_END): the margins 12.46, the totals 13.10, margins of 3
#: 13.4% and of 7 8.2% as they were. Without the chart (the suite's own read, the plain body in) 12.48 and 13.05,
#: margins of 3 13.8% (13.4% before; the league's about 14.4% at these prices) and of 7 8.2% (8.0%).
ENV_SD = 0.025
DAY_SD = 0.04
#: COLLEGE'S OWN AIR AND DAY (2026-12-03). College's games had neither (they drew none of the NFL's). Without its
#: closing lines, college's spread about the market is read as the NFL's was found: each season's games fitted by
#: least squares (each side's attack and defence in points, a home edge, neutral sites none) and the misses' spread
#: taken past the fit's own parameters. Fitted so, the NFL's 2021-26 games miss by 12.20 (margin) and 13.08 (total)
#: where the closing lines miss by 12.54 and 13.08; college's 2022-25 games between two FBS sides (2,998) miss by
#: 14.08 and 14.97, so its market's are about 14.5 and 15.0: a side 10.4, the two sides together +0.03. The sims'
#: college games (the suite's match at six prices, 3,000 games each, landed on the price) spread a side 10.14, the
#: total 14.51 and the margin 14.16 (+0.02 together); with CFB_ENV_SD and CFB_DAY_SD at 0.03 a side 10.32, the total
#: 14.75, the margin 14.44 (+0.02). A college passer's yards a throw do swing more from game to game than the sims'
#: (0.25 of their average against 0.21, a side throwing more than it runs, the NFL's 0.23 to its sims' 0.22), but a
#: day of the passer's own large enough to reach it (0.12) spread a side 11.2 and the margin 16.0: the league's extra
#: swing is mostly yards that move no score, and a passer's in-season changes no single game plays.
CFB_ENV_SD = 0.03
CFB_DAY_SD = 0.03
PLAN_SD = 0.25
#: TEMPO BY THE SCORE (2026-12-03). The seconds from one snap to the next, the first a run or a completed pass that
#: stayed in bounds and kept the ball with nothing between them, against the 2024-26 regular seasons (nflverse): a
#: side behind by 17 or more snaps 1.7 seconds sooner than a level one in the third quarter and 6 sooner early in the
#: fourth (32 against 38); behind by 9-16 with five to ten minutes left 32; ahead by 17 or more 41-43. The sims took
#: the same 39 seconds at every score until the last minutes, then hurried every snap in 16 (the league's hurry takes
#: 19-23, its two-minute drill before the half 26), a side behind by a score with two to five minutes left too (the
#: league's huddle: 36). The winners' extra plays (plays and the margin +0.20, the league's +0.07) did not move with
#: the tempo: a sim winner holds the ball longer (docs/SIM_DATA_AUDIT.md, item 2b).
#: TEMPO_SHIFT adds the league's seconds to the running clock's runoff by the window (the first half to its last two
#: minutes, the third quarter, the fourth with more than ten minutes left, five to ten, two to five) and the score
#: (as SCRIPT's bins): the league's gap less a level first half's (38.3), moved once by the suite's match (spreads of
#: 3 and 9, 3,000 games) so the sims' gaps sit on the league's (each cell within 0.6). The hurry proper (the last
#: two minutes of the half, of the game behind or level, the last five behind by 9 or more) takes HURRY_RO to
#: HURRY_RO + HURRY_SPREAD, HURRY_TO more with two timeouts or more left (the league's: 21-22 seconds a snap with
#: one or none, 27-28 with two or three) but in the game's last two minutes, where a side behind hurries whatever
#: it holds (19-23); a side ahead in the last five minutes runs the play clock down (MILK_RO: 42-44 a snap).
#: College football keeps its clock (it has no play file here to measure).
TEMPO_SHIFT = ((-0.3, 0.1, 0.0, 0.0, 0.6, 1.1, 2.2),
               (-1.4, -0.1, 0.2, 0.6, 0.4, 0.7, 1.6),
               (-5.7, -1.7, 0.0, 0.7, 0.9, 1.9, 3.4),
               (-5.2, -5.4, -0.1, 1.4, 2.0, 3.8, 5.2),
               (-7.6, -12.3, -3.1, 2.2, 4.1, 5.5, 5.1))
HURRY_RO, HURRY_SPREAD, HURRY_TO = 12, 10, 5
MILK_RO, MILK_SPREAD = 36, 5
#: A RECEIVER'S PART OF THE THROWS, GAME TO GAME (2026-12-03). Against his own last six games (2023-25, nflverse's
#: player stats, the six games' own noise taken off) a receiver's targets move 1.18-1.31 times their average a game
#: (1.31 at three a game, 1.23 at five, 1.18 at seven, 1.19 at nine); with the pace and the plans in, the sims' moved
#: 1.04-1.16. Each man's part of his side's throws is now drawn each game by `target_swing`: TGT_SD_LO at a part of
#: TGT_FULL and over, TGT_SD_HI at TGT_FULL - TGT_RANGE and under, the listed receivers' whole part kept. On the suite's
#: game (2,000 games) 1.17-1.28 (0.12/0.35: 1.22-1.40), and his receiving yards follow (the first read's 20.2 times
#: his average, the league's 19.5).
TGT_SD_LO, TGT_SD_HI = 0.1, 0.3
TGT_FULL, TGT_RANGE = 0.26, 0.2
#: A play call's lean to the pass, against the team's own dropback share: the game's situations (third and long,
#: trailing late) lean it back up, and the calibration steers each team's to its own box-score share.
DROP_LEAN = 0.35
#: THE NFL'S CALLS START WHERE THEY SETTLE (8 December 2026, with FIRST_ZONE; college keeps DROP_LEAN). Where an NFL
#: side's lean settles (ten calibration rounds of 600 games on the suite's match at four prices) against its dropback
#: share's log-odds moved with the game's script: the favourite, ahead late and running, settles higher, by about
#: 0.0255 a point of its expected margin, from -0.046 at level; DROP_LEAN's 0.35 started each side 0.39 short on
#: average (0.22 before FIRST_ZONE ran first down more), and a calibration of three or four rounds stopped short of
#: it: its last round's games ran more than the board's, so a lead back's share solved from them came out short (a
#: projected 19 carries 16.6). An NFL side's lean starts at its dropback share's log-odds less DROP_START[0], plus
#: DROP_START[1] a point of its expected margin (scratch ideas/stall/lean_fit.py).
DROP_START = (-0.046, 0.0255)
#: A PROJECTED BACK'S CARRIES (8 December 2026, the NFL's VERSION 31; college's solve stays). A back's share was solved
#: from his side's runs as if his games gave him his share of them; they give a lead back less (REST_LEAD late in a
#: blowout, BACK_SD's swing each game) and the backs behind him more. A lead back projected 19 of 26 carries got 18.2 a
#: game (production's calibration; 16.6, his second back 5.25 against 5, when the second back was projected too). Each
#: round the share is solved past what his games gave him against what it promised them, the ratio held to RUN_GAP.
RUN_GAP = (0.8, 1.25)
#: FIRST DOWN, BY THE FIELD (8 December 2026; the NFL's VERSION 31). The league throws on 46.1% of its first downs from
#: its own half, 45.2% from 31-50 yards out, 41.6% from 21-30, 39.9% from 13-20, 33.1% from 6-12 and 26.6% from 1-5
#: (2024-26 regular seasons, outside each half's last two minutes, weighted to the suite's prices); the sims threw
#: 50.4-50.8% everywhere to the 6 and 42.3% inside it, and second down was the league's already. FIRST_ZONE moves a
#: first down's log-odds to throw by the yards to the goal (over 50, 31-50, 21-30, 13-20, 6-12, 1-5); the calibration
#: holds each passer's attempts to his projection (`lean`), so the throws go where the league's go. On the suite's match
#: the first down's share then falls from 49% to 37% (6-12) and 29% (1-5), each zone and second down's the same few
#: points from the league's (the suite's passers throw a little more than the league's), as the league's falls
#: (scratch ideas/stall/early.py). On 32,000 games of the suite's match against the same games without it (and without
#: ODDS_GOAL_LINE and DROP_START, built with it) the scoring and the finals' key numbers hold: a side scores 2.44
#: touchdowns (2.46; the league's 2.55; the calibration holds the points to the prices, and a point is 0.109-0.110 of
#: a touchdown either way) and tries 2.04 field goals (2.04); by three 13.8%, 13.9% without, the league's 14.4%; six
#: 6.7%, 6.75%, 6.7%; seven 8.25%, 8.2%; overtime 6.05%, 6.2%, 5.7%. College keeps its calls.
FIRST_ZONE = (-0.24, -0.28, -0.43, -0.49, -0.79, -0.85)
#: With the half all but gone and the ball on its own side, a team kneels this often (else it runs a play): the
#: league kneels out 0.3 halves a game.
HALF_KNEEL = 0.35
#: Who makes the stop (the 2025-26 play-by-play): two bring a run down (an assist each) 38 times in 100, a catch
#: 18; a returned kick or punt is stopped by the kicking side's cover, two of them 31 times in 100, and COVER_TACKLE
#: of those stops land on the box lines the logs keep (a team's logged tackles read 0.97 of its play-by-play
#: tackles on scrimmage plays and 0.70 of its cover's). The sim's defenses then carry 1.35 combined tackles a run
#: or catch, solo about 55 in 100 of them (the logs: 1.35-1.36, 54 in 100). A throw that falls incomplete is
#: broken up by a defender about one time in four; the passer is hit, beyond his sacks, on about one incompletion
#: in seven.
SHARED_RUN, SHARED_CATCH, SHARED_KICK = 0.38, 0.18, 0.31
COVER_TACKLE = 0.7
PD_SHARE, HIT_SHARE = 0.27, 0.14
#: The combined tackles (solo and assists) a defense's box lines carry for each run or catch the other side
#: makes: the league's own count, sacks and kick cover in it (2025: 1.346, 2026: 1.364). A defender's expected
#: tackles are his share of his side's, times this, times the runs and catches the sims expect, times
#: LISTED_TACKLES, the part of a side's tackles the men the sim seats make (the record's backtest, 279 games: 0.955;
#: the rest go to men it seats none for, new arrivals and cover men). The page's Defense table and the record's
#: grade read the product off the sim (``tackle_rate``).
TACKLES_PER_PLAY = 1.35
LISTED_TACKLES = 0.955
#: A defender's box line (credit_defense): solo tackles, assists, sacks, tackles for loss, passes defended, hits
#: on the passer, interceptions, forced fumbles, touchdowns.
DEF_STATS = ("solo", "ast", "sacks", "tfl", "pd", "qb_hits", "int", "ff", "td")

# ---- COLLEGE FOOTBALL (2026-12-02; Ethan: "after you're all done with the NFL simulation games ... move on to every
# other sport, starting with college football") ----------------------------------------------------------------------
#: A game's ``league`` ("nfl", the default, or "cfb") picks the rules the loop plays (rules()). College football's
#: differ where its rulebook does, its numbers measured on the 2025 play file (cfbfastR's player_stats, FBS against FBS:
#: CFB_* below):
#:   * A SACK IS A CARRY: the college box score, and the books that grade on it, count a sack as the passer's run and
#:     its yards lost as his rushing yards, so the sim's box does too (and reads the logs' carries that way);
#:   * OVERTIME: each side takes the ball at the other's 25 in turn, no clock and no punts, until one leads after a
#:     pair of possessions; from the second overtime a touchdown's try must be for two, and from the third each side
#:     gets a single try for two from the 3 instead of a possession (since 2021). A score by the defense ends it;
#:   * KICKOFFS from the 35, a touchback (or a fair catch inside the 25) at the 25;
#:   * THE TRY is kicked from the 3, field goals are made less often from every length, and tried from less far;
#:   * THE CLOCK stops for the chains on a first down in the last two minutes of each half, and the teams snap faster,
#:     each at its own pace: a side's seconds between snaps are the league's over its own snaps a game against the
#:     league's (``tempo``, the build's read of its logs), held to CFB_TEMPO.
#:
#: THE 2025 PLAY FILE, a team-game (805 games): 63.8 snaps (32.1 runs, 29.9 throws, 1.76 sacks), sacks 0.056 of
#: dropbacks, picks 0.023 of throws, 0.609 caught, 7.05 yards a throw, 4.96 a carry, 1.56 field goals tried and 0.767
#: made (17-29 yards 0.92, 30-39 0.83, 40-49 0.66, 50-59 0.49; the logistic fit 4.73 - 0.0908 a yard), 2.0 fourth
#: downs gone for, 13.0 third downs; after a score the next drive starts at the 25 0.58 of the time, the rest a return
#: (median the 28). Not in the file (it names no punter): punts, so their net yards are the league's published ~39.
CFB_SACK_RATE = 0.057
CFB_INT_RATE = 0.023
CFB_XP_MAKE = 0.975
CFB_FG_A, CFB_FG_B = 4.73, 0.0908
CFB_FG_LEAGUE = 0.767
CFB_FG_MAX, CFB_FG_LATE = 52, 57
CFB_KO_TOUCHBACK = 0.58
CFB_KO_TB_SPOT = 25
CFB_KO_RETURN_FROM = 18
CFB_PUNT_NET = 39.0
CFB_RUNOFF, CFB_RUNOFF_SPREAD = 29.5, 10
CFB_TEMPO = (0.85, 1.2)
#: College goes for it on fourth down more (2.0 tries a team-game against the NFL's 1.5): each of the NFL's go chances
#: (GO_TABLE) times CFB_GO, and fourth and five or less between the other side's 30 and 55 at least 0.3 times it. It
#: was 1.6 over the NFL's hand-set calls; over the league's own table 1.3 keeps college's two tries (2.0 in 2,000
#: sims where 1.6 made 2.2).
CFB_GO = 1.3
#: The share of a college team's throws that name a receiver (the 2025 play file: 85,379 of about 94,000; the rest
#: thrown away, batted down or not charted), its RECV_SHARE.
CFB_RECV_SHARE = 0.908
#: The share of a college passer's carries (sacks and kneels out) that are scrambles: college offenses call their
#: passers' runs (the zone read, the option), so fewer of his carries are dropbacks he ran out of than an NFL
#: passer's (SCRAMBLE_PART). Not measurable from the play file (it marks no scramble); the middle of the two kinds.
CFB_SCRAMBLE_PART = 0.45
#: The leagues' snaps a team-game, the tempo's yardstick (the NFL's for symmetry; its games carry no tempo).
SNAPS = {"nfl": 61.0, "cfb": 63.8}


def rules(league: str | None) -> dict:
    """What the loop plays a league by: the module's numbers read when asked, so a backtest's ``--set`` moves them."""
    g = globals()
    if league == "cfb":
        return {"league": "cfb", "sacks_rush": True, "ot": "cfb", "sack": g["CFB_SACK_RATE"], "int": g["CFB_INT_RATE"],
                "xp": g["CFB_XP_MAKE"], "fg": (g["CFB_FG_A"], g["CFB_FG_B"], 0.0), "fg_league": g["CFB_FG_LEAGUE"],
                "fg_max": g["CFB_FG_MAX"], "fg_late": g["CFB_FG_LATE"], "ko_tb": g["CFB_KO_TOUCHBACK"],
                "ko_tb_spot": g["CFB_KO_TB_SPOT"], "ko_from": g["CFB_KO_RETURN_FROM"], "punt_net": g["CFB_PUNT_NET"],
                "runoff": (g["CFB_RUNOFF"], g["CFB_RUNOFF_SPREAD"]), "scramble_part": g["CFB_SCRAMBLE_PART"],
                "fd_stop": True, "go": g["CFB_GO"], "recv": g["CFB_RECV_SHARE"],
                "pen": (g["CFB_PENALTY_RATE"], g["CFB_PENALTY_CUM"], g["CFB_DPI_YARDS"], False)}
    return {"league": "nfl", "sacks_rush": False, "ot": "nfl", "sack": g["SACK_RATE"], "int": g["INT_RATE"],
            "xp": g["XP_MAKE"], "fg": (g["FG_A"], g["FG_B"], g["FG_C"]), "fg_league": g["FG_LEAGUE"], "fg_max": 55,
            "fg_late": 59, "ko_tb": g["KO_TOUCHBACK"], "ko_tb_spot": g["KO_SPOT"], "ko_from": g["KO_RETURN_FROM"],
            "punt_net": g["PUNT_NET"], "runoff": (g["RUNOFF"], g["RUNOFF_SPREAD"]),
            "scramble_part": g["SCRAMBLE_PART"], "fd_stop": False, "go": 1.0, "recv": g["RECV_SHARE"],
            "pen": (g["PENALTY_RATE"], g["PENALTY_CUM"], g["DPI_YARDS"], True)}


def weather_of(w) -> dict | None:
    """A game's weather as the sims play it and the page draws it (engine/simgameboard.weather_input): ``{"dome":
    True}`` under a roof, else ``{temp_f, wind_mph, precip_chance, rain, snow}``; None with no forecast."""
    if not isinstance(w, dict):
        return None
    if w.get("dome"):
        return {"dome": True}
    try:
        out = {"temp_f": float(w["temp_f"]), "wind_mph": max(0.0, float(w["wind_mph"]))}
    except (KeyError, TypeError, ValueError):
        return None
    out["precip_chance"] = min(max(float(w.get("precip_chance") or 0.0), 0.0), 1.0)
    out["snow"] = bool(w.get("snow"))
    out["rain"] = bool(w.get("rain")) and not out["snow"]
    return out


def kick_weather(lg: dict, wind) -> tuple:
    """(the extra point's make chance, the longest try, the longest try in the last seconds of a half, a field goal's
    logit a yard of its length) in this wind (mph; None: the league's usual air). The range shrinks with the chance and
    never grows past the league's."""
    if wind is None:
        return lg["xp"], lg["fg_max"], lg["fg_late"], 0.0
    w = max(0.0, float(wind))
    per_yard = KICK_WIND * (w - KICK_WIND_MEAN) / 100.0
    xp = lg["xp"]
    z = math.log(xp / (1.0 - xp)) + XP_WIND * (w - XP_WIND_MEAN) / 10.0
    xp = 1.0 / (1.0 + math.exp(-z))
    a, b, c = lg["fg"]

    def longest(d0: int) -> int:
        want, d = a - b * d0 + c * d0 * d0, int(d0)
        while d > 30 and a - b * d + c * d * d + per_yard * d < want:
            d -= 1
        return d
    if per_yard >= 0:
        return xp, lg["fg_max"], lg["fg_late"], per_yard
    return xp, longest(lg["fg_max"]), longest(lg["fg_late"]), per_yard


#: THE REST OF THE WEATHER, AS THE BOARD MEASURED IT (2026-12-02; Ethan: "high rain, heavy rain, it could be a low
#: scoring, higher run type of game"). The sims take the board's own weather step (engine/weather.evaluate_weather: ten
#: seasons 2016-2025, each condition at the forecast's own chance, nothing below a 30% chance of rain) where the game is
#: played, not only through the projections they pull toward: every throw is caught at the passer's completions factor
#: (rain x0.917, 123 starts, all ten seasons under; a forecast's wind its range's measured cut, x0.954 at 13+ mph) and
#: the designed runs move by the backs' carries factor (rain x1.069: teams run more in rain), in for throws, the snaps
#: the same: 2016-2025, a team's plays in rain ran x1.00 of its own season's (242 team-games against its other games,
#: dry ones the base), its carries x1.05 and its throws x0.96 (scratchpad wxk/mix.py). Snow moves neither on the board
#: (a passer's 22 snow starts are too few to measure): it plays in its wind, its line and its receivers' projections.
#: The score stays the line's: the sims are calibrated to the points it implies, whatever the weather does to the way
#: they are scored.
def board_weather(wx) -> tuple[float, float]:
    """(a catch's factor, the designed runs' factor) the board's weather step gives this game's weather (weather_of,
    a forecast); (1.0, 1.0) under a roof or with no forecast."""
    if not wx or wx.get("dome"):
        return 1.0, 1.0
    from .models import PASS_CMP, RUSH_ATT, Weather
    from .weather import evaluate_weather
    w = Weather(temp_f=float(wx["temp_f"]), wind_mph=float(wx["wind_mph"]), precip_chance=float(wx["precip_chance"]),
                rain=bool(wx["rain"]), snow=bool(wx["snow"]), measured=True, forecast=True)
    return (float(evaluate_weather(w, "QB").multipliers.get(PASS_CMP, 1.0)),
            float(evaluate_weather(w, "RB").multipliers.get(RUSH_ATT, 1.0)))


def implied_points(spread: float, total: float) -> tuple[float, float]:
    """(home, away) points the line implies; the spread is the home line (negative: home favoured).
    The same arithmetic as engine/drivesim.implied_points, so the two simulations agree on a game."""
    return total / 2.0 - spread / 2.0, total / 2.0 + spread / 2.0


def _gamma_table(k: float, n: int = 2048, seed: int = 7) -> tuple:
    """A unit-mean gamma(k)'s n quantiles, each the mean of its slice of a sorted draw: a uniform
    pick from the table is that gamma to within its last slice. Drawn once, the same every run."""
    rng = random.Random(f"simgame|gamma|{k:.4f}|{seed}")
    m = 64 * n
    xs = sorted(rng.gammavariate(k, 1.0 / k) for _ in range(m))
    return tuple(sum(xs[i * 64:(i + 1) * 64]) / 64.0 for i in range(n))


def _lognormal_table(sigma: float, n: int = 2048) -> tuple:
    """A unit-mean lognormal's n slices, each its slice's own mean (exact: the partial expectation), so the table
    averages one and its last slice carries the tail's mean."""
    from statistics import NormalDist
    nd = NormalDist()
    cuts = [0.0] + [nd.cdf(nd.inv_cdf(i / n) - sigma) for i in range(1, n)] + [1.0]
    return tuple(n * (cuts[i + 1] - cuts[i]) for i in range(n))


#: A CATCH WITH NO CHARTED ROUTE (2026-12-03: college football's, and a receiver the route chart does not know) is
#: his yards a catch times a draw of unit mean: a gamma of shape k_rec (1.6) up to its CATCH_SPLICE quantile and a
#: lognormal of spread CATCH_SIGMA above it. The 2024-26 regular seasons' catches, each over its receiver's own yards
#: a catch (21,103, receivers with 30 or more in a season), reached twice, three, four and five times it 10.3%,
#: 3.3%, 1.1% and 0.40% of the time; the gamma alone 10.8%, 2.6%, 0.59% and 0.15% (its body was right, its long
#: catches half and a third of the league's), the splice 10.4%, 2.8%, 1.1% and 0.44%.
CATCH_SIGMA, CATCH_SPLICE = 0.72, 0.95
#: A CATCH STOPPED AT THE LINE (7 December 2026). The plain draw (no charted route: every college catch, an NFL
#: receiver off the chart) stopped 1.1% of catches at or behind the line and left 18.0% at one to three yards, where the
#: league's 2024-26 regular seasons stopped 4.6% and left 11.2% (nflverse, receivers with 30 or more catches in a
#: season); a back's screens and flats most of all (yards a catch under 8: 10.9% stopped, 19.5% at one to three; 13 or
#: more: 1.9%, 5.9%). Now a catch is stopped with PLAIN_STOP's chance by the receiver's own yards a catch (between its
#: knots, a straight line; outside them, the end's), for PLAIN_STOP_YDS (the league's stopped catches: a third at the
#: line, a quarter a yard behind it, the mean 1.8 behind), and otherwise runs his yards a catch over the catches not
#: stopped, the body a gamma of shape PLAIN_K (2.2: the shape that put each receiver group's catches nearest the
#: league's, band by band). The NFL's only: college's catches are their own and its margins spread as its market's
#: with the old draw (14.5), so its fit waits on its own play-level stats. None: the plain draw as before.
PLAIN_STOP = ((6.74, 0.109), (9.38, 0.051), (11.70, 0.025), (14.62, 0.0195))
PLAIN_STOP_YDS = (0, 0, 0, 0, 0, -1, -1, -1, -1, -2, -2, -3, -3, -4, -5, -7)
PLAIN_STOP_MEAN = sum(PLAIN_STOP_YDS) / len(PLAIN_STOP_YDS)
PLAIN_K = 1.6
#: THE PLAIN CATCH'S BODY (8 December 2026, the NFL's VERSION 28). Over the league's own receivers (418 receiver-
#: seasons with 30 or more catches, 21,695 catches, each at his own yards a catch; scratch drives/plainmix.py) the body
#: of shape 2.2 from the line put 36.0% of catches at four to nine yards (the league's 40.3%) and 34.2% at ten to
#: nineteen (31.0%). A body starting PLAIN_FROM past the line (never more than 0.6 of his yards a catch), of shape
#: PLAIN_K 1.6, fits the bands far better (their error 11.3 against 20.6 on 2024-25, 22.2 against 30.5 on 2026 held
#: out; plainfit4.py, plainfit5.py): on the suite's match a throw's yards land 1-3 6.4% (the league's 6.9%, 7.3%
#: before), 4-9 24.3% (24.8%, 22.7%), 10-19 20.1% (18.0%, 21.0%). It waited for the finals (it took the suite's margins
#: down about 0.09) and comes with each offence's day a little wider (DAY_SD, below). College keeps its draw.
PLAIN_FROM = 1.5


def plain_stop(ypc: float) -> float:
    """A plain catch's chance to be stopped at or behind the line, by the receiver's yards a catch (PLAIN_STOP)."""
    knots = PLAIN_STOP
    if not knots:
        return 0.0
    if ypc <= knots[0][0]:
        return knots[0][1]
    for (x0, y0), (x1, y1) in zip(knots, knots[1:]):
        if ypc <= x1:
            return y0 + (y1 - y0) * (ypc - x0) / (x1 - x0)
    return knots[-1][1]


def _catch_table(k: float, n: int = 2048) -> tuple:
    """A catch's unit-mean draw: the gamma(k) table's slices below CATCH_SPLICE, the lognormal's above, rescaled to
    average one."""
    g, ln = _gamma_table(k, n), _lognormal_table(CATCH_SIGMA, n)
    j = int(CATCH_SPLICE * n)
    t = g[:j] + ln[j:]
    m = sum(t) / n
    return tuple(v / m for v in t)


#: THE THROW'S DEPTH ON A CHARTED ROUTE (2026-12-03): the route's air yards mean plus its spread times a draw of mean
#: 0 and spread 1 skewed as the league's throws on that route are (engine/simroutes DEPTH_SKEW): DEPTH_N equal-chance
#: slices of a gamma of that skew (Wilson-Hilferty), the normal's where a route has none. It replaces a bell curve
#: cut at three spreads, which on the 2025 league's own route table threw 40 yards in the air on 0.90% of charted
#: targets and 50 on 0.05%, where the league's 2025 targets went 1.64% and 0.21%. A skew past DEPTH_SKEW_CAP (a
#: swing's 2.42) is drawn at it, where the approximation still holds. Where the route chart carries the route's own
#: shape (simroutes SHAPE_P) the game draws that instead (`_shape_table`); the gamma is for a route without one.
DEPTH_N, DEPTH_SKEW_CAP = 1024, 2.0
#: A deep route's longest charted throws sit 3.5 spreads past its mean (a go's 64 yards, a post's 61): the gamma's far
#: slices, which reach 5 spreads at a post's skew (78 yards), are held to DEPTH_Z_MAX.
DEPTH_Z_MAX = 4.0
_DEPTH: dict = {}


def _depth_table(skew: float) -> tuple:
    """DEPTH_N slices of a standardized draw (mean 0, spread 1) of the given skew, each its slice's middle."""
    key = round(min(max(float(skew or 0.0), 0.0), DEPTH_SKEW_CAP), 2)
    if key not in _DEPTH:
        from statistics import NormalDist
        nd = NormalDist()
        xs = [nd.inv_cdf((i + 0.5) / DEPTH_N) for i in range(DEPTH_N)]
        if key > 0.05:
            a = 4.0 / (key * key)
            c = 1.0 / (9.0 * a)
            xs = [a * max(0.0, 1.0 - c + z * math.sqrt(c)) ** 3 for z in xs]
        for _ in range(2):                    # the far slices held to DEPTH_Z_MAX spreads, then set back to 0 and 1
            mu = sum(xs) / DEPTH_N
            sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / DEPTH_N)
            xs = [min((x - mu) / sd, DEPTH_Z_MAX) for x in xs]
        mu = sum(xs) / DEPTH_N
        sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / DEPTH_N)
        _DEPTH[key] = tuple((x - mu) / sd for x in xs)
    return _DEPTH[key]


def _shape_table(qs) -> tuple:
    """DEPTH_N slices of a route's own standardized depth (engine/simroutes._shape: its quantiles at SHAPE_P), read
    between them, held at the ends, and set back to mean 0 and spread 1."""
    from . import simroutes
    key = ("shape",) + tuple(round(float(x), 3) for x in qs)
    if key not in _DEPTH:
        ps, zs = simroutes.SHAPE_P, key[1:]
        xs = []
        j = 0
        for i in range(DEPTH_N):
            u = (i + 0.5) / DEPTH_N
            if u <= ps[0]:
                xs.append(zs[0])
                continue
            if u >= ps[-1]:
                xs.append(zs[-1])
                continue
            while ps[j + 1] < u:
                j += 1
            xs.append(zs[j] + (zs[j + 1] - zs[j]) * (u - ps[j]) / (ps[j + 1] - ps[j]))
        mu = sum(xs) / DEPTH_N
        sd = math.sqrt(max(1e-12, sum((x - mu) ** 2 for x in xs) / DEPTH_N))
        _DEPTH[key] = tuple((x - mu) / sd for x in xs)
    return _DEPTH[key]


_TABLES: dict = {}


def tables(k_rec: float, k_rush: float = RUN_K) -> tuple:
    """(a catch's yards, a carry's ordinary yards): unit-mean quantile tables (`_catch_table`, a gamma's)."""
    key = (round(k_rec, 4), round(k_rush, 4))
    if key not in _TABLES:
        _TABLES[key] = (_catch_table(key[0]), _gamma_table(key[1]))
    return _TABLES[key]


def _rested(us: list, players: list, keep: float) -> tuple:
    """(cumulative shares of the runs, and of the runs near the goal) with the lead back (the most runs, not a
    passer) keeping ``keep`` of his share and the others taking the rest in their own proportion."""
    backs = [i for i, u in enumerate(us) if players[u[0]][2] != "QB"] or list(range(len(us)))
    lead = max(backs, key=lambda i: us[i][1])
    out = []
    for w in ([u[1] for u in us], [u[1] * u[3] for u in us]):
        tot = sum(w)
        if tot <= 0 or len(us) < 2:
            out.append(tuple(1.0 for _ in us))
            continue
        share = [x / tot for x in w]
        mine = share[lead]
        others = 1.0 - mine
        new = [mine * keep if i == lead else (x * (1.0 - mine * keep) / others if others > 0 else x)
               for i, x in enumerate(share)]
        acc, c = 0.0, []
        for x in new:
            acc += x
            c.append(acc)
        c[-1] = 1.0
        out.append(tuple(c))
    return tuple(out)


def run_shape(ypr: float) -> tuple:
    """(his break share, his ordinary run's gamma mean before the shift) for a back of ``ypr`` yards a carry: the
    break share by his yards against the league's (BREAK_REF, BREAK_GAM), and the ordinary run's mean solved so the
    breaks, the stuffs and the rest average ypr: (1 - b) * ((1 - s) * (m - shift) - s * loss) + b * (from + mean)."""
    b = BREAK_SHARE * min(max(ypr / BREAK_REF, BREAK_LO), BREAK_HI) ** BREAK_GAM
    ordinary = (ypr - b * (BREAK_FROM + BREAK_MEAN)) / (1.0 - b)
    return b, max(0.6, (ordinary + STUFF_SHARE * STUFF_MEAN) / (1.0 - STUFF_SHARE)) + RUN_SHIFT


def _logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _probit(p: float) -> float:
    """The normal quantile, by bisection on `_phi` (called a few times a match)."""
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if _phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# ---- a match: two teams' players and the numbers the calibration moves ---------------------------

#: The positions that carry and catch. A carry in the logs by anyone else (a lineman's goal-line
#: plunge, a backup quarterback's from the weeks he started) is not a role the game hands him.
SKILL = frozenset(("RB", "FB", "HB", "WR", "TE"))
BACKS = frozenset(("RB", "FB", "HB"))


def _plays_skill(position: str | None) -> bool:
    return not position or position in SKILL

class Match:
    """Two teams ready to play. ``teams[0]`` is the away team, ``teams[1]`` the home team.

    ``inputs``: {"home", "away", "spread", "total", "teams": {code: team}, "proj": {code: {player:
    {market: value}}}, "td": {code: {player: chance}}}, where a team is engine/playsim's profile
    ({"qb", "pass_att", "rush_att", "receivers": {name: {share, catch, ypc}}, "rushers": {name:
    {share, ypr}}}) with "kicker", "kick_rate" and "positions" beside it."""

    def __init__(self, inputs: dict, k_rec: float | None = None, k_rush: float = RUN_K):
        self.home, self.away = inputs["home"], inputs["away"]
        self.codes = (self.away, self.home)
        # the league's rules (rules(): the NFL's unless the inputs say college football)
        self.league = "cfb" if inputs.get("league") == "cfb" else "nfl"
        self.rules = rules(self.league)
        lg = self.rules
        # the game's weather (weather_of): the kicks play in its wind; under a roof or with no forecast, the usual air
        self.weather = weather_of(inputs.get("weather"))
        self.wind = (None if not self.weather or self.weather.get("dome") else self.weather["wind_mph"])
        # the rest of it, as the board measured it (board_weather): a catch's factor, the designed runs' factor, and
        # each side's throws the runs take (the passer's projected attempts are pulled toward that much of themselves)
        self.catch_wx, self.run_wx = board_weather(self.weather)
        self.pass_wx = [1.0, 1.0]
        self.spread, self.total = float(inputs["spread"]), float(inputs["total"])
        hm, am = implied_points(self.spread, self.total)
        self.target = [am, hm]
        # the plain catch's body: the NFL's own shape since its plain stop (PLAIN_STOP), college's as it was
        k_rec = k_rec if k_rec is not None else (PLAIN_K if PLAIN_STOP and self.league != "cfb" else 1.6)
        self.k_rec, self.k_rush = k_rec, k_rush
        self.players: list = []                    # [name, side, position]
        self.index: dict = {}
        self.qb = [0, 0]
        self.qb2 = [0, 0]                         # each side's second passer (a starter's early exit, QB_EXIT)
        self.kicker = [0, 0]
        self.kick_shift = [0.0, 0.0]
        self.rec = [[], []]                        # [player index, share, catch, ypc, rz]
        self.rush = [[], []]                       # [player index, share, ypr, rz]
        # each carrier's own share of the runs, as the team was first read (`_fill_runs`)
        self.rush_own: list = [{}, {}]
        self.lean = [0.0, 0.0]
        self.eff = [1.0, 1.0]
        self.int_rate = [lg["int"], lg["int"]]
        self.sack_rate = [lg["sack"], lg["sack"]]
        self.scramble = [SCRAMBLE_MIN, SCRAMBLE_MIN]
        # each side's seconds between snaps against the league's (college football: its own pace, SNAPS)
        self.tempo = [1.0, 1.0]
        self.drop_target = [0.6, 0.6]
        self.box_target = [0.57, 0.57]
        self.proj = [{}, {}]
        self.td = [{}, {}]
        # each side's defenders (engine/simgameboard.defenders), seated on the roster once the games are played
        self.def_src = [dict(((inputs.get("teams") or {}).get(c) or {}).get("defenders") or {}) for c in self.codes]
        # each throw's route (engine/simroutes): the league's routes, each receiver's own and each defense's
        self.routes = inputs.get("routes") or None
        # who's guarding who (_seat_coverage): {receiver: [(corner, spot, share)]} and the page's rows, a side each
        self.cover: list = [{}, {}]
        self.cover_rows: list = [[], []]
        self.defense: list = [[], []]
        for o, code in enumerate(self.codes):
            t = (inputs.get("teams") or {}).get(code) or {}
            pos = t.get("positions") or {}
            qb_name = t.get("qb") or f"{code} QB"
            self.qb[o] = self._player(qb_name, o, "QB")
            for name, v in sorted((t.get("rushers") or {}).items(), key=lambda kv: -kv[1]["share"]):
                if name != qb_name and not _plays_skill(pos.get(name)):
                    continue
                i = self._player(name, o, "QB" if name == qb_name else (pos.get(name) or "RB"))
                self.rush[o].append([i, float(v["share"]), float(v["ypr"]), ZONE_QB_RUN if name == qb_name else 1.0])
            for name, v in sorted((t.get("receivers") or {}).items(), key=lambda kv: -kv[1]["share"]):
                if name == qb_name or not _plays_skill(pos.get(name)):
                    continue
                i = self._player(name, o, pos.get(name) or "WR")
                self.rec[o].append([i, float(v["share"]), float(v["catch"]), float(v["ypc"]),
                                    ZONE_REC.get(pos.get(name) or "WR", 1.0)])
            self.kicker[o] = self._player(t.get("kicker") or f"{code} kicker", o, "K")
            kr = t.get("kick_rate")
            if kr:
                self.kick_shift[o] = _logit(float(kr)) - _logit(lg["fg_league"])
            pa, ra = float(t.get("pass_att") or 34.0), float(t.get("rush_att") or 26.0)
            if t.get("tempo"):
                self.tempo[o] = _clamp(float(t["tempo"]), *CFB_TEMPO)
            # his carries less his kneel-downs: his scrambles go into his dropbacks, the rest are designed runs. A
            # college box counts his sacks among his carries too (rules: sacks_rush): those come out first.
            sk_rate = lg["sack"]
            qrow = next((u for u in self.rush[o] if u[0] == self.qb[o]), None)
            qcar = qrow[1] * ra if qrow else 0.0
            sacks = min(pa * sk_rate, 0.8 * qcar) if lg["sacks_rush"] else 0.0
            qrun = qcar - sacks
            kneels = min(QB_KNEELS, 0.5 * qrun)
            scr = lg["scramble_part"] * (qrun - kneels)
            drops = pa * (1.0 + sk_rate) + scr
            runs = max(1.0, ra - sacks - kneels - scr)
            if qrow:
                self.scramble[o] = _clamp(scr / max(drops, 1.0), SCRAMBLE_MIN, SCRAMBLE_MAX)
                designed = qrun - kneels - scr
                # a designed run's yards: his carries' less the scrambles' (about seven each), the kneels' (-1) and,
                # in a college box, the sacks' (about seven lost each)
                if designed > 0.05:
                    qrow[2] = max(1.0, (qrow[2] * qcar - scr * (SCRAMBLE_FROM + SCRAMBLE_MEAN) + kneels
                                        + 7.0 * sacks) / designed)
                qrow[1] = designed / runs
            # THE WEATHER'S RUNS (board_weather): a wet day's extra designed runs go to the backs and come in for
            # dropbacks, the snaps the same (at most a quarter of the dropbacks)
            if self.run_wx != 1.0:
                moved = min(runs * (self.run_wx - 1.0), 0.25 * drops)
                if qrow:
                    qrow[1] *= runs / (runs + moved)
                runs, drops = runs + moved, drops - moved
                self.pass_wx[o] = drops / (drops + moved)
                pa, ra = pa * self.pass_wx[o], ra + moved
            self.drop_target[o] = drops / (drops + runs)
            if DROP_START and self.league != "cfb":
                # the NFL's start where its calls settle, by the side's expected margin (DROP_START)
                self.lean[o] = (_logit(self.drop_target[o]) - DROP_START[0]
                                + DROP_START[1] * (self.target[o] - self.target[1 - o]))
            else:
                self.lean[o] = _logit(self.drop_target[o]) - DROP_LEAN
            # what the box score reads: his throws and sacks against every carry, scrambles and kneels in them (in a
            # college box the sacks are among the carries already)
            self.box_target[o] = (pa / (pa + ra) if lg["sacks_rush"]
                                  else pa * (1.0 + sk_rate) / (pa * (1.0 + sk_rate) + ra))
            # this passer's sacks and picks against this defense's (engine/simroutes.rates, the passing table)
            press = (self.routes or {}).get("pressure")
            if press:
                from . import simroutes
                self.sack_rate[o], self.int_rate[o] = simroutes.rates(press, code, self.codes[1 - o], qb_name,
                                                                      SACK_RATE, INT_RATE)
            self.proj[o] = {k: dict(v) for k, v in ((inputs.get("proj") or {}).get(code) or {}).items()}
            self.td[o] = dict(((inputs.get("td") or {}).get(code) or {}))
            for name, mk in self.proj[o].items():
                if (o, name) in self.index:
                    continue
                # A player the board prices that the profile does not hold (back from an injury, new to the
                # club): he plays at the share his projection asks for, and the calibration sets it.
                if mk.get("receptions") or mk.get("rec_yds"):
                    i = self._player(name, o, pos.get(name) or "WR")
                    n = float(mk.get("receptions") or (float(mk.get("rec_yds")) / 11.0))
                    ypc = float(mk.get("rec_yds") or n * 10.5) / max(n, 0.5)
                    self.rec[o].append([i, max(0.01, n / (pa * CATCH_PRIOR)), CATCH_PRIOR, ypc, 1.0])
                if mk.get("rush_att") or mk.get("rush_yds"):
                    i = self._player(name, o, pos.get(name) or "RB")
                    n = float(mk.get("rush_att") or (float(mk.get("rush_yds")) / 4.2))
                    ypr = float(mk.get("rush_yds") or n * 4.2) / max(n, 0.5)
                    self.rush[o].append([i, max(0.01, n / ra), ypr, 1.0])
            if not self.rush[o]:
                self.rush[o].append([self._player(f"{code} RB", o, "RB"), 1.0, 4.2, 1.0])
            if not self.rec[o]:
                self.rec[o].append([self._player(f"{code} WR", o, "WR"), 0.9, CATCH_PRIOR, 11.0, 1.0])
            self._normalise(o, grow=True)
            self.rush_own[o] = {u[0]: u[1] for u in self.rush[o]}
        self._seat_coverage(inputs)
        # each side's second passer (a starter's early exit, QB_EXIT): the depth chart's, else a stand-in, seated last
        for o, code in enumerate(self.codes):
            t = (inputs.get("teams") or {}).get(code) or {}
            name = t.get("qb2")
            if not name or self.index.get((o, name)) == self.qb[o]:
                name = f"{code} backup QB"
            self.qb2[o] = self._player(name, o, "QB")
        # A first guess at each team's efficiency: points move about with its square.
        for o in (0, 1):
            self.eff[o] = min(1.5, max(0.65, (self.target[o] / 22.5) ** 0.5))
        self.k = tables(k_rec, k_rush)

    def _seat_coverage(self, inputs: dict) -> None:
        """Each wide receiver's corners, by the thirds of the field he is thrown to, and his catch rate and yards a
        target moved by theirs (CB_LEAN of the shrunk difference). Nothing without the board's corners."""
        cov = inputs.get("coverage") or {}
        if not cov:
            return
        base = inputs.get("cb_base") or None
        if base and float(base[0] or 0) >= 50:
            b_cmp, b_ypt = float(base[1]) / float(base[0]), float(base[2]) / float(base[0])
        else:
            b_cmp, b_ypt = CB_CMP, CB_YPT
        b_cmp = _clamp(b_cmp, 0.4, 0.85)
        b_ypt = max(3.0, b_ypt)
        players = (self.routes or {}).get("players") or {}
        for o in (0, 1):
            corners = {}
            for c in cov.get(self.codes[1 - o]) or []:
                try:
                    name, spot, tg, cm, yd = str(c[0]), str(c[1]), float(c[2] or 0), float(c[3] or 0), float(c[4] or 0)
                except (IndexError, TypeError, ValueError):
                    continue
                if spot in ("LCB", "RCB", "NB") and spot not in corners:
                    corners[spot] = (name, (cm + CB_K * b_cmp) / (tg + CB_K), (yd + CB_K * b_ypt) / (tg + CB_K), tg,
                                     cm / tg if tg else None, yd / tg if tg else None)
            if not corners:
                continue
            outside = [x for x in ("LCB", "RCB") if x in corners] or list(corners)
            mine = players.get(self.codes[o]) or {}
            for r in self.rec[o]:
                name, _side, pos = self.players[r[0]]
                if (pos or "WR") != "WR":
                    continue
                sides = (mine.get(name) or {}).get("sides") or {}
                tot = float(sum(sides.values()))
                by: dict = {}
                for third, prior in SIDE_PRIOR.items():
                    w = (float(sides.get(third, 0)) + SIDE_K * prior) / (tot + SIDE_K)
                    spot = SIDE_SPOT[third]
                    # a defense with no nickel listed: the middle goes to its outside men
                    for sp in ([spot] if spot in corners else outside):
                        by[sp] = by.get(sp, 0.0) + w / (1 if spot in corners else len(outside))
                total = sum(by.values()) or 1.0
                picks = [(corners[sp][0], sp, wt / total) for sp, wt in sorted(by.items(), key=lambda kv: -kv[1])]
                shift = CB_LEAN * sum(wt * (_logit(corners[sp][1]) - _logit(b_cmp)) for _n, sp, wt in picks)
                lift = math.exp(CB_LEAN * sum(wt * math.log(corners[sp][2] / b_ypt) for _n, sp, wt in picks))
                c0 = min(max(r[2], 0.05), 0.95)
                c1 = 1.0 / (1.0 + math.exp(-(_logit(c0) + shift)))
                r[2] = c1
                r[3] = r[3] * lift * c0 / c1          # his yards a target move by the lift
                self.cover[o][r[0]] = picks
                top = corners[picks[0][1]]
                self.cover_rows[o].append({"r": r[0], "cb": top[0], "spot": picks[0][1], "share": round(picks[0][2], 2),
                                           "tg": int(top[3]), "cmp": None if top[4] is None else round(top[4], 3),
                                           "ypt": None if top[5] is None else round(top[5], 1),
                                           "lift": round(lift - 1.0, 3)})

    def _player(self, name: str, side: int, position: str) -> int:
        key = (side, name)
        if key not in self.index:
            self.index[key] = len(self.players)
            self.players.append([name, side, position])
        return self.index[key]

    def seat_defense(self) -> None:
        """The defenders take their places on the roster: after the games are played, which they change nothing
        in. Each is (player index, tackles, sacks, interceptions, passes defended, hits on the passer) a game."""
        if self.defense[0] or self.defense[1]:
            return
        for o in (0, 1):
            for name, v in sorted(self.def_src[o].items(), key=lambda kv: -float(kv[1].get("tk") or 0.0)):
                i = self._player(name, o, "DEF")
                self.defense[o].append((i, float(v.get("tk") or 0.0), float(v.get("sk") or 0.0),
                                        float(v.get("int") or 0.0), float(v.get("pd") or 0.0),
                                        float(v.get("qbh") or 0.0)))

    def _normalise(self, o: int, grow: bool = False) -> None:
        """Receivers' shares sum to at most RECV_SHARE of the throws (the rest are thrown away or spiked); the
        carriers' to one. ``grow`` (the team as first read): a room short of it, because a man in the profile is
        out, takes his throws between them (up to twice their own), as a team's receivers do."""
        s, recv = sum(r[1] for r in self.rec[o]), self.rules["recv"]
        if s > recv:
            for r in self.rec[o]:
                r[1] *= recv / s
        elif grow and 0 < s < recv:
            f = min(recv / s, 2.0)
            for r in self.rec[o]:
                r[1] *= f
        # the passer keeps his own share of the designed runs; a back who is out leaves his to the other backs
        qb = self.qb[o]
        mine = min(0.9, sum(r[1] for r in self.rush[o] if r[0] == qb))
        s = sum(r[1] for r in self.rush[o] if r[0] != qb)
        for r in self.rush[o]:
            if r[0] == qb:
                r[1] = mine if s > 0 else 1.0
            elif s > 0:
                r[1] *= (1.0 - mine) / s

    def pack(self) -> tuple:
        """The numbers one game reads, laid out for the game loop."""
        logit, sack, intr, qbi, ridx, rcum, rcumz, rodd, rypc, scr = [], [], [], [], [], [], [], [], [], []
        lk = "cfb" if self.rules["ot"] == "cfb" else "nfl"
        sw = SKILL_SWING.get(lk) if SKILL_SWING and _skill_on(lk) else None
        bsd = sw[2] if sw else BACK_SD                     # a back's share swing: the league's own beside its exits
        uidx, ucum, ucumz, uypr, ubrk, urest, uswing, kidx, ksh = [], [], [], [], [], [], [], [], []
        for o in (0, 1):
            e = self.eff[o]
            logit.append(self.lean[o])
            sack.append(self.sack_rate[o] / e ** 1.5)
            intr.append(self.int_rate[o] / e ** 1.2)
            scr.append(self.scramble[o])
            qbi.append(self.qb[o])
            rs = self.rec[o]
            ridx.append(tuple(r[0] for r in rs) + (-1,))
            c, cz, tot, totz = [], [], sum(r[1] for r in rs), sum(r[1] * r[4] for r in rs)
            acc = accz = 0.0
            for r in rs:
                acc += r[1]
                accz += r[1] * r[4] * (tot / totz if totz else 1.0)
                c.append(acc)
                cz.append(accz)
            rcum.append(tuple(c) + (1.0,))
            rcumz.append(tuple(cz) + (1.0,))
            # A catch's chance as its odds against, eased by the team's day: c = 1 / (1 + odds / e).
            # (the weather's catch factor on each: board_weather)
            rodd.append(tuple((1.0 / min(max(r[2] * self.catch_wx, 0.2), 0.95) - 1.0) / e ** 1.2 for r in rs) + (99.0,))
            rypc.append(tuple(r[3] * e for r in rs) + (0.0,))
            us = self.rush[o]
            uidx.append(tuple(u[0] for u in us))
            tot, totz = sum(u[1] for u in us), sum(u[1] * u[3] for u in us)
            c, cz, acc, accz = [], [], 0.0, 0.0
            for u in us:
                acc += u[1] / tot
                accz += u[1] * u[3] / totz
                c.append(acc)
                cz.append(accz)
            c[-1] = cz[-1] = 1.0
            ucum.append(tuple(c))
            ucumz.append(tuple(cz))
            urest.append(tuple(_rested(us, self.players, k) for k in REST_LEAD))
            uswing.append(tuple(0.0 if self.players[u[0]][2] == "QB" else bsd for u in us))
            # each back's break share and ordinary run's mean, so his runs average his yards a carry (run_shape)
            shapes = [run_shape(u[2] * e / RUN_FIELD) for u in us]
            ubrk.append(tuple(b for b, _m in shapes))
            uypr.append(tuple(m for _b, m in shapes))
            kidx.append(self.kicker[o])
            ksh.append(self.kick_shift[o])
        lg = self.rules
        xp, fg_max, fg_late, kwind = kick_weather(lg, self.wind)
        game = (lg["ot"] == "cfb", lg["ko_tb_spot"], lg["ko_tb"], lg["ko_from"], xp, *lg["fg"], fg_max, fg_late,
                lg["runoff"][0], lg["runoff"][1], tuple(self.tempo), lg["punt_net"],
                lg["sacks_rush"], lg["fd_stop"], lg["go"], kwind, *lg["pen"])
        qbi.extend(self.qb2)                       # the second passers ride behind the starters (QB_EXIT)
        return (logit, sack, intr, qbi, ridx, rcum, rcumz, rodd, rypc, uidx, ucum, ucumz, uypr, ubrk, urest, uswing,
                kidx, ksh,
                self.k[0], self.k[1], scr, self.route_tables(), self.exits(), game)

    def exits(self) -> tuple:
        """Each side's men who may leave a game early (SKILL_EXIT): ((player, his chance a game), ...) a side, in the
        order the game draws them. Every listed receiver and every runner but the passers, a back (BACKS) at the
        back's chance and anyone else at the receiver's, where a teammate is left to take his part (a side's one
        listed runner or catcher stays). () for a league SKILL_EXIT does not hold, so its games draw as before."""
        sk = SKILL_EXIT.get("cfb" if self.rules["ot"] == "cfb" else "nfl") if SKILL_EXIT else None
        if not sk:
            return ()
        out = []
        for o in (0, 1):
            qbs = {self.qb[o], self.qb2[o]}
            runners = [u[0] for u in self.rush[o] if u[0] not in qbs]
            catchers = [r[0] for r in self.rec[o] if r[0] not in qbs]
            men = []
            for p in dict.fromkeys(runners + catchers):
                if (p in runners and len(runners) < 2) or (p in catchers and len(catchers) < 2):
                    continue
                h = sk[1] if self.players[p][2] in BACKS else sk[0]
                if h > 0.0:                                  # a chance of nothing draws nothing: the game as before
                    men.append((p, h))
            out.append(tuple(men))
        return tuple(out)

    def route_tables(self):
        """Each receiver's routes as the game draws them (engine/simroutes.table), the team's day in them: (route,
        cumulative chance, air yards mean, its spread, odds against the catch, yards after the catch mean,
        interception factor, the route's depth draw (`_depth_table`), the odds against the catch's factor a spread
        deeper). None for a match played without the route chart's data."""
        if not self.routes:
            return None
        from . import simroutes
        shapes = self.routes.get("shape") or {}
        depth = [_shape_table(shapes[r]) if len(shapes.get(r) or ()) == len(simroutes.SHAPE_P)
                 else _depth_table(simroutes.DEPTH_SKEW.get(r, 0.0)) for r in simroutes.ROUTES]
        deeper = [math.exp(-simroutes.CATCH_DEPTH.get(r, simroutes.CATCH_DEPTH_ELSE)) for r in simroutes.ROUTES]
        out = []
        for o in (0, 1):
            e = self.eff[o]
            side = []
            for r in self.rec[o]:
                name, _s, pos = self.players[r[0]]
                tab = simroutes.table(self.routes, self.codes[o], self.codes[1 - o], name, pos, r[2], r[3])
                if tab is None:
                    side.append(None)
                    continue
                # the team's day moves a catch's yards as it moves them without routes: both its parts alike
                side.append(tuple((k, cum, air * e, sd, (1.0 / min(max(c * self.catch_wx, 0.05), 0.97) - 1.0)
                                   / e ** 1.2, yac * e, f, depth[k], deeper[k]) for k, cum, air, sd, c, yac, f in tab))
            out.append(tuple(side) + (None,))
        return tuple(out)


# ---- one game ----------------------------------------------------------------------------------

def target_swing(share: float, lo: float | None = None, hi: float | None = None) -> float:
    """The spread of a receiver's draw on his part of the throws a game, by his part of them over the season (a
    league's own ``lo``/``hi`` where it has them: SKILL_SWING)."""
    lo = TGT_SD_LO if lo is None else lo
    hi = TGT_SD_HI if hi is None else hi
    return lo + (hi - lo) * _clamp((TGT_FULL - share) / TGT_RANGE, 0.0, 1.0)


def _swing_targets(rcum, rcumz, rand, lo=None, hi=None) -> tuple:
    """Each side's receivers' cumulative parts of the throws (and of the throws near the goal), each man's part moved
    by a draw of his own (target_swing), the listed receivers' whole part kept."""
    out, outz = [], []
    for c, cz in zip(rcum, rcumz):
        k = len(c) - 1                                   # the last slot: the throws to no one listed
        sh = [c[i] - (c[i - 1] if i else 0.0) for i in range(k)]
        shz = [cz[i] - (cz[i - 1] if i else 0.0) for i in range(k)]
        mult = [math.exp(target_swing(x, lo, hi) * 2.0 * (rand() + rand() + rand() - 1.5)) for x in sh]
        a = sum(x * y for x, y in zip(sh, mult))
        az = sum(x * y for x, y in zip(shz, mult))
        f = (c[k - 1] / a) if k and a > 0 else 1.0
        fz = (cz[k - 1] / az) if k and az > 0 else 1.0
        n, nz, acc, accz = [], [], 0.0, 0.0
        for x, xz, y in zip(sh, shz, mult):
            acc += x * y * f
            accz += xz * y * fz
            n.append(acc)
            nz.append(accz)
        out.append(tuple(n) + (1.0,))
        outz.append(tuple(nz) + (1.0,))
    return tuple(out), tuple(outz)


def _swing_backs(cums, swing, rand) -> tuple:
    """A side's backs' cumulative shares of its runs (every table of them: the open field's, near the goal's, the
    rested ones'), each back's share moved by one draw of his own (``swing``, a log spread; a passer's 0), the whole
    kept."""
    mult = [math.exp(sd * 2.0 * (rand() + rand() + rand() - 1.5)) if sd else 1.0 for sd in swing]
    out = []
    for c in cums:
        sh = [c[i] - (c[i - 1] if i else 0.0) for i in range(len(c))]
        a = sum(x * y for x, y in zip(sh, mult))
        acc, n = 0.0, []
        for x, y in zip(sh, mult):
            acc += x * y / a if a > 0 else x
            n.append(acc)
        if n:
            n[-1] = 1.0
        out.append(tuple(n))
    return out


def _drop(c, idx, pid, keep=()) -> tuple:
    """A cumulative table (``c``, its first len(idx) slots ``idx``'s men, any slot after them kept) without ``pid``'s
    part, given to the others but ``keep`` (a passer's runs stay his) in proportion to theirs, the whole the same:
    the man has left the game (SKILL_EXIT). Unchanged when he holds no part or no one else can take it (a side's
    last back stays in)."""
    k = len(idx)
    if pid not in idx or k == 0:
        return c
    sh = [c[i] - (c[i - 1] if i else 0.0) for i in range(k)]
    gone = sum(x for x, p in zip(sh, idx) if p == pid)
    pool = sum(x for x, p in zip(sh, idx) if p != pid and p not in keep)
    if gone <= 0.0 or pool <= 0.0:
        return c
    f = 1.0 + gone / pool
    acc, out = 0.0, []
    for x, p in zip(sh, idx):
        acc += 0.0 if p == pid else (x if p in keep else x * f)
        out.append(acc)
    out[-1] = c[k - 1]
    return tuple(out) + tuple(c[k:])


def play(rand, M, st, rec=None, rx=None, half=None):
    """One game. ``rand`` is a generator's ``random``; ``M`` a packed match; ``st`` a zeroed list of
    NS numbers a player, filled with every player's line. ``rec``, when a list, gets every play
    (FIELDS, with "wp" left None for `replay` to fill). ``half``, when a list, gets the score at the half
    (away, home), read once and drawing nothing, so a game plays the same with or without it. Returns
    (away points, home points, overtime, first team to score or -1)."""
    (logit, sack, intr, qbi, ridx, rcum, rcumz, rodd, rypc, uidx, ucum, ucumz, uypr, ubrk, urest, uswing, kidx, ksh,
     gr, gu, scr, rtab, xit, game) = M
    # the league's rules (Match.pack, rules()): college football's overtime, kicks, clock and box, or the NFL's
    (cfb, tb_spot, ko_tb, ko_from, xp_make, fg_a, fg_b, fg_c, fg_max, fg_late, ro_base, ro_spread, tempo, punt_net,
     sacks_rush, fd_stop, go_k, kwind, pen_rate, pen_cum, dpi_yds, pen_keep) = game
    n_dpi = len(dpi_yds)
    ng = len(gr)
    exp, log, floor = math.exp, math.log, math.floor
    script = SCRIPT_CFB if cfb else SCRIPT
    tshift = TEMPO_SHIFT
    hurry_ro, hurry_spread, hurry_to, milk_ro, milk_spread = HURRY_RO, HURRY_SPREAD, HURRY_TO, MILK_RO, MILK_SPREAD
    bis = bisect.bisect_right
    log_stuff = math.log(STUFF_RATIO)
    score = [0, 0]
    to = [3, 3]
    q, clock = 1, 900
    # the game's own tempo: some games are quick and some drag, for both teams at once
    pace = exp(PACE_SD * (rand() + rand() + rand() - 1.5) * 2.0) if PACE_SD else 1.0
    # the game's scoring air (ENV_SD): both offences' day alike, as the team's efficiency enters (pack); college's
    # its own (CFB_ENV_SD, CFB_DAY_SD)
    env_sd, day_sd = (CFB_ENV_SD, CFB_DAY_SD) if cfb else (ENV_SD, DAY_SD)
    env = exp(env_sd * (rand() + rand() + rand() - 1.5) * 2.0) if env_sd else 1.0
    # and each offence's own day (DAY_SD), drawn apart for the two
    env = ((env * exp(day_sd * (rand() + rand() + rand() - 1.5) * 2.0),
            env * exp(day_sd * (rand() + rand() + rand() - 1.5) * 2.0)) if day_sd else (env, env))
    env_c, env_s, env_b = ((env[0] ** 1.2, env[1] ** 1.2), (env[0] ** 1.5, env[1] ** 1.5),
                           (env[0] ** BREAK_GAM, env[1] ** BREAK_GAM))
    # each side's game plan: this week it leans to the pass, or to the run, more than its season does
    plan = ((PLAN_SD * (rand() + rand() + rand() - 1.5) * 2.0, PLAN_SD * (rand() + rand() + rand() - 1.5) * 2.0)
            if PLAN_SD else (0.0, 0.0))
    # each receiver's part of the throws this game: the plan's first reads and its depth men (target_swing)
    lg_key = "cfb" if cfb else "nfl"
    sw = SKILL_SWING.get(lg_key) if SKILL_SWING and _skill_on(lg_key) else None
    if TGT_SD_HI:
        rcum, rcumz = _swing_targets(rcum, rcumz, rand, *(sw[:2] if sw else ()))
    # each back's part of his side's runs this game (the coaches' plan, the hot hand, a knock): a passer's stays
    if BACK_SD:
        ucum, ucumz, urest = list(ucum), list(ucumz), list(urest)
        for o_ in (0, 1):
            t = _swing_backs([ucum[o_], ucumz[o_]] + [x for r in urest[o_] for x in r], uswing[o_], rand)
            ucum[o_], ucumz[o_] = t[0], t[1]
            urest[o_] = tuple((t[2 + 2 * k], t[3 + 2 * k]) for k in range(len(urest[o_])))
    # a starter's early exit (QB_EXIT: the quarter and the clock each side's starter leaves at, or none) and his rest
    # late in a game decided either way (QB_PULL: asked once, at his side's first snap there), the league's own
    h_exit = QB_EXIT.get(lg_key, 0.0) if len(qbi) > 2 else 0.0
    pull = QB_PULL.get(lg_key) if len(qbi) > 2 else None
    gone = [None, None]
    if h_exit:
        for o_ in (0, 1):
            if rand() < h_exit:
                t_ = rand() * 3600.0
                gone[o_] = (1 + int(t_ // 900.0), 900.0 - t_ % 900.0)
    watch = [gone[0] is not None or pull is not None, gone[1] is not None or pull is not None]
    # a receiver's or a back's early exit (SKILL_EXIT, Match.exits): each side's leaving men, soonest first,
    # (quarter, clock, man)
    leave_k = [[], []]
    for o_, men_ in enumerate(xit):
        for p_, h_ in men_:
            if rand() < h_:
                t_ = rand() * 3600.0
                leave_k[o_].append((1 + int(t_ // 900.0), 900.0 - t_ % 900.0, p_))
        leave_k[o_].sort(key=lambda x: (x[0], -x[1]))
    asked = [[False, False], [False, False]]          # a side's (ahead, behind) asked
    recv1 = 1 if rand() < 0.5 else 0
    kick, safety_kick = 1 - recv1, False
    pos, yl, down, dist = recv1, 25, 1, 10
    running = warned = False
    after = 0                                  # the play before the snap: 1 a foul, 2 out of bounds (the ready signal)
    ot_had = [0, 0]
    first = -1
    overtime = False
    # college overtime: the side whose possession just ended (-1 for none) and the side that has the ball first in
    # this period
    ot_next, ot_first = -1, 0
    while True:
        # ---- college overtime: a possession is over -----------------------------------------------
        # The other side's turn; after a pair, the end when one leads, else a new period, its first possession the
        # side that went second; from the third period a single try for two each instead, until one leads.
        if ot_next >= 0:
            had, ot_next = ot_next, -1
            ot_had[had] += 1
            running = False
            if ot_had[0] == ot_had[1]:
                if score[0] != score[1]:
                    break
                q, clock, to, ot_had = q + 1, 900, [1, 1], [0, 0]
                ot_first = 1 - ot_first
                if rec is not None:
                    rec.append([q, clock, clock, ot_first, 0, 0, 75, MARK, M_OVERTIME, -1, -1, 0, score[1], score[0],
                                None])
                if q >= 7:
                    while score[0] == score[1]:
                        for side in (ot_first, 1 - ot_first):
                            good = rand() < TWO_PT
                            if good:
                                score[side] += 2
                            if rec is not None:
                                rec.append([q, clock, clock, side, 0, 2, 97, TWO_POINT, 2 if good else 0, qbi[side],
                                            -1, F_GOOD if good else 0, score[1], score[0], None])
                        if score[0] == score[1]:
                            q, ot_first = q + 1, 1 - ot_first
                            if rec is not None:
                                rec.append([q, clock, clock, ot_first, 0, 0, 75, MARK, M_OVERTIME, -1, -1, 0,
                                            score[1], score[0], None])
                    break
                pos = ot_first
            else:
                pos = 1 - had
            yl, down, dist = 75, 1, 10
            continue
        # ---- the end of a period ----------------------------------------------------------------
        if clock <= 0:
            clock = 0
            if q in (1, 3):
                if rec is not None:
                    rec.append([q, 0, 0, pos, down, dist, yl, MARK, M_QUARTER, -1, -1, 0, score[1], score[0], None])
                q += 1
                clock, running = 900, False
                continue
            if q == 2:
                if rec is not None:
                    rec.append([q, 0, 0, pos, down, dist, yl, MARK, M_HALF, -1, -1, 0, score[1], score[0], None])
                if half is not None:
                    half[0], half[1] = score[0], score[1]
                q, clock, to, warned, running = 3, 900, [3, 3], False, False
                kick, safety_kick = recv1, False
                continue
            if q == 4 and score[0] == score[1]:
                if rec is not None:
                    rec.append([q, 0, 0, pos, down, dist, yl, MARK, M_OVERTIME, -1, -1, 0, score[1], score[0], None])
                if cfb:
                    # college: the toss's winner defends first, so either side may have the ball first, at the 25
                    q, clock, to, warned, running, overtime = 5, 900, [1, 1], False, False, True
                    ot_first = 1 if rand() < 0.5 else 0
                    ot_had = [0, 0]
                    pos, yl, down, dist = ot_first, 75, 1, 10
                    kick, safety_kick = -1, False                  # a score as the clock ran out leaves no kickoff
                    continue
                q, clock, to, warned, running, overtime = 5, 600, [2, 2], False, False, True
                kick, safety_kick = (1 if rand() < 0.5 else 0), False
                ot_had = [0, 0]
                continue
            break
        # ---- a kick ---------------------------------------------------------------------------
        if kick >= 0:
            k, r = kick, 1 - kick
            kick = -1
            diff = score[k] - score[r]
            flags = 0
            clk = clock
            if safety_kick:
                safety_kick = False
                spot, gross = 30 + int(20 * rand()), 50
                flags = F_RET
                clock -= 5
                newpos, newyl = r, spot
            elif q >= 4 and diff < 0 and -diff <= 16 and clock <= 150:
                flags = F_ONSIDE
                gross = 10 + int(3 * rand())
                clock -= 3
                if rand() < 0.12:
                    newpos, newyl = k, KO_SPOT + gross
                else:
                    newpos, newyl = r, 100 - KO_SPOT - gross
            else:
                gross = 60 + int(8 * rand())
                if rand() < ko_tb:
                    flags = F_TB
                    newpos, newyl = r, tb_spot
                else:
                    flags = F_RET
                    clock -= 5 + int(3 * rand())
                    newpos, newyl = r, min(99, ko_from + int(10.0 * gu[int(rand() * ng)]))
                    if rand() < KO_RETURN_TD:
                        newyl = 100
            if clock < 1:
                clock = 1
            if rec is not None:
                rec.append([q, clk, clock, k, 0, 0, KO_SPOT, KICKOFF, gross, kidx[k], -1,
                            flags | (F_TD | F_DEF if newyl >= 100 else 0), score[1], score[0], None])
            if newyl >= 100:                                   # returned all the way
                score[r] += 6
                if first < 0:
                    first = r
                if rec is not None:
                    rec[-1][12], rec[-1][13] = score[1], score[0]
                pos = r
                if q == 5:
                    break
                # the try
                if rand() < xp_make:
                    score[r] += 1
                    st[kidx[r] * NS + XPM] += 1
                    if rec is not None:
                        rec.append([q, clock, clock, r, 0, 0, 85, EXTRA_POINT, 33, kidx[r], -1, F_GOOD,
                                    score[1], score[0], None])
                elif rec is not None:
                    rec.append([q, clock, clock, r, 0, 0, 85, EXTRA_POINT, 33, kidx[r], -1, 0, score[1], score[0],
                                None])
                kick = r
                running = False
                continue
            pos, yl, down, dist = newpos, newyl, 1, min(10, 100 - newyl)
            if q == 5 and pos == k:
                pass
            running = False
            continue
        # ---- the clock before the snap ----------------------------------------------------------
        o, d = pos, 1 - pos
        diff = score[o] - score[d]
        # college overtime has no clock: nothing hurries, milks or calls time
        cot = cfb and q >= 5
        late = q >= 4 and not cot
        hurry = not cot and ((q == 2 and clock <= 120)
                             or (q == 4 and ((diff < 0 and clock <= 300) or (diff <= 0 and clock <= 120)
                                             or (diff < -8 and clock <= 480)))
                             or (q == 5 and clock <= 120 and diff <= 0))
        milk = not cot and ((q == 4 and diff > 0 and clock <= 600) or (q >= 3 and diff >= 17))
        # playing for the kick (DRILL_CLOCK): level or a field goal behind, in range, the clock short
        drill = not cfb and q == 4 and -3 <= diff <= 0 and clock <= DRILL_CLOCK and 117 - yl <= DRILL_FGD
        if drill:
            hurry = False
        # the two-minute drill's throws (HURRY_ODDS): 0 none, 1 the half's, 2 the game's, level or behind
        rush = 0 if cfb or not hurry or clock > 120 else 1 if q == 2 else 2 if q == 4 and diff <= 0 else 0
        if running:
            if cfb:
                # college's clock as it was (its first downs stop it; no college play file to measure its tempo)
                if hurry:
                    ro = 6 + int(8 * rand())
                elif milk:
                    ro = 33 + int(6 * rand())
                else:
                    ro = int((ro_base + ro_spread * rand()) * pace * tempo[o])
            elif hurry and (q != 4 or clock <= 120 or diff <= -9):
                if to[o] == 0 and clock <= SPIKE_BY and down <= 2:
                    ro = SPIKE_RO + int(SPIKE_SPREAD * rand())     # no timeout left: up to the line to spike it
                else:
                    # the hurry proper (TEMPO_SHIFT): a side with two timeouts or more huddles a little, but not
                    # in the game's last two minutes
                    ro = hurry_ro + int(hurry_spread * rand()) + (hurry_to if to[o] >= 2 and (q == 2 or clock > 120)
                                                                  else 0)
            elif milk and q == 4 and clock <= 300:
                ro = milk_ro + int(milk_spread * rand())
            elif drill:
                # the play clock run down, the kick kept: stopped (a timeout, a spike) with a few seconds left
                ro = min(milk_ro + int(milk_spread * rand()), max(0, clock - 2 - int(8 * rand())))
            else:
                # the league's tempo by the window and the score (TEMPO_SHIFT); overtime at the ordinary pace; the
                # ready signal after a foul (PEN_RO) or a play out of bounds (OOB_RO_CUT)
                if after == 1:
                    ro = PEN_RO + int(PEN_RO_SPREAD * rand())
                else:
                    ro = max(0, int((ro_base + ro_spread * rand()) * pace * tempo[o]
                                    + (tshift[0 if q <= 2 else 1 if q == 3 else 2 if clock > 600 else 3 if clock > 300
                                              else 4][
                                        0 if diff <= -17 else 1 if diff <= -9 else 2 if diff < 0 else 3 if diff == 0
                                        else 4 if diff <= 8 else 5 if diff <= 16 else 6] if q <= 4 else 0.0))
                             - (OOB_RO_CUT if after == 2 else 0))
            if (q == 2 or q == 4) and not warned and clock > 120 >= clock - ro:
                clock, warned, running = 120, True, False
                if rec is not None:
                    rec.append([q, 120, 120, pos, down, dist, yl, MARK, M_TWO_MIN, -1, -1, 0, score[1], score[0], None])
                continue
            clock -= ro
            if clock <= 0:
                continue
        if (q == 2 or q == 4) and not warned and clock <= 120:
            warned = True
        clk = clock
        ytg = 100 - yl
        fgd = ytg + 17
        if watch[o]:
            g_ = gone[o]
            leave = g_ is not None and (q > g_[0] or q == g_[0] and clock <= g_[1])
            if not leave and pull is not None and q <= 4:
                for w_, rule in enumerate(pull):
                    if rule is not None and not asked[o][w_] and (diff >= rule[0] if w_ == 0 else diff <= -rule[0]) \
                            and (q > rule[1] or q == rule[1] and clock <= rule[2]):
                        asked[o][w_] = True
                        leave = rand() < rule[3]
                        break
        else:
            leave = False
        if leave:
            # the starter has left: his second passer takes the throws, the passer's runs and a day a little worse
            watch[o] = False
            first_, second_ = qbi[o], qbi[2 + o]
            qbi = list(qbi)
            qbi[o] = second_
            uidx = list(uidx)
            uidx[o] = tuple(second_ if i == first_ else i for i in uidx[o])
            env, env_c, env_s, env_b = list(env), list(env_c), list(env_s), list(env_b)
            env[o] *= BACKUP_DAY
            env_c[o], env_s[o], env_b[o] = env[o] ** 1.2, env[o] ** 1.5, env[o] ** BREAK_GAM
        if leave_k[o]:
            # a receiver or a back who has left (SKILL_EXIT): his teammates take his part of the throws and the runs
            while leave_k[o] and (q > leave_k[o][0][0] or q == leave_k[o][0][0] and clock <= leave_k[o][0][1]):
                gone_p = leave_k[o].pop(0)[2]
                keep_ = (qbi[o], qbi[2 + o]) if len(qbi) > 2 else (qbi[o],)
                rcum, rcumz, ucum, ucumz, urest = (list(rcum), list(rcumz), list(ucum), list(ucumz), list(urest))
                rcum[o] = _drop(rcum[o], ridx[o][:-1], gone_p)
                rcumz[o] = _drop(rcumz[o], ridx[o][:-1], gone_p)
                ucum[o] = _drop(ucum[o], uidx[o], gone_p, keep_)
                ucumz[o] = _drop(ucumz[o], uidx[o], gone_p, keep_)
                urest[o] = tuple(tuple(_drop(c_, uidx[o], gone_p, keep_) for c_ in r_) for r_ in urest[o])
        qb = qbi[o]
        # ---- what is called ---------------------------------------------------------------------
        call = 0           # 0 play, 1 kneel, 2 field goal, 3 punt, 4 hail mary, 5 spike
        # College overtime: no punting. On fourth down the side with the ball second kicks when three points tie or
        # win it; the side with it first kicks when in range, now and then going for it on fourth and a yard.
        if cot:
            if down == 4:
                behind = score[d] - score[o]
                if ot_had[d] > ot_had[o]:
                    call = 2 if fgd <= fg_max and 0 <= behind <= 3 else 0
                elif fgd <= fg_max and not (dist <= 1 and ytg <= 3 and rand() < 0.4):
                    call = 2
        # Victory formation when the kneels can run the clock out: the two-minute warning, still to come, stops it
        # as a timeout would. Before the half, one kneel with the clock all but gone (the league: 0.3 a game).
        elif diff > 0 and q == 4 and down <= 3 and clock <= (4 - down) * 42 - (to[d] + (clock > 120)) * 40:
            call = 1
        elif (q == 2 and ((clock <= 20 and ytg >= 50) or (clock <= 45 and ytg >= 75 and to[o] == 0))
              and rand() < HALF_KNEEL) or (q == 4 and diff == 0 and clock <= 30 and ytg >= 60):
            call = 1
        elif clock <= 12 and fgd <= fg_late - 1 and (q == 2 or (late and -3 <= diff <= 0)):
            call = 2
        elif q == 5 and ot_had[d] and diff == 0 and fgd <= 48 and down >= 3:
            call = 2                   # level once the other side has had the ball: the next score wins
        elif clock <= 6 and 30 <= ytg <= 65 and (q == 2 or (late and -8 <= diff < 0)):
            call = 4
        elif hurry and running and clock <= 35 and to[o] == 0 and down <= 2:
            call = 5
        elif down == 4 and not cfb and q == 4 and clock <= 300:
            # the league's own calls in the last five minutes (LATE_CALL)
            pk, pgo = LATE_CALL[0 if clock <= 120 else 1][
                0 if diff <= -17 else 1 if diff <= -12 else 2 if diff <= -9 else 3 if diff <= -4 else 4 if diff < 0 else
                5 if diff == 0 else 6 if diff <= 3 else 7 if diff <= 8 else 8][0 if fgd <= fg_max else 1]
            u = rand()
            call = (2 if fgd <= fg_late else 0) if u < pk else 0 if u < pk + pgo else 3
        elif down == 4:
            in_range = fgd <= fg_max or (fgd <= fg_late and (q == 2 or late) and clock <= 30)
            go = False
            conservative = late and diff > 0 and clock <= 240
            if late and diff < 0:
                need = -diff
                if q == 5 or clock <= 120:
                    go = not (need <= 3 and in_range)
                elif clock <= 360 and need > 3:
                    go = ytg <= 65 or dist <= 3 or clock <= 200
                elif need > 8 and clock <= 600:
                    go = dist <= 4 and ytg <= 60
            elif q == 5 and diff == 0 and ot_had[d] and not ot_had[o]:
                go = not in_range
            # the league's own calls by distance and field (GO_TABLE), a team far behind late more often
            if not go and not conservative:
                gc = 0 if dist <= 1 else 1 if dist <= 2 else 2 if dist <= 4 else 3 if dist <= 7 else 4
                # the NFL's regulation close in (GO_GOAL) and from 30 to 40 out (GO_MID); fitted on regulation's
                # fourth downs only, so overtime keeps the table as college does
                if ytg < 30 and GO_GOAL and not cfb and q <= 4:
                    pg = GO_GOAL[0 if ytg <= 12 else 1][gc]
                elif ytg <= 40 and GO_MID and not cfb and q <= 4:
                    pg = GO_MID[0 if ytg <= 35 else 1][gc]
                else:
                    pg = GO_TABLE[0 if ytg >= 75 else 1 if ytg >= 50 else 2 if ytg >= 41 else 3 if ytg >= 30 else 4][gc]
                if cfb or q >= 5 or not GO_SCORE:
                    if q >= 3 and diff <= -17 and dist <= 5 and ytg <= 60:
                        pg = max(pg, 0.5)
                    if go_k > 1.0 and dist <= 5 and 30 <= ytg <= 55:
                        pg = max(pg, 0.3)                      # college, in the other side's end
                else:
                    # the league's calls by the score (GO_SCORE): the table's log-odds shifted by time and lead
                    sh = GO_SCORE[0 if q <= 2 else 1 if q == 3 else 2][
                        0 if diff <= -17 else 1 if diff <= -9 else 2 if diff <= -4 else 3 if diff < 0 else
                        4 if diff == 0 else 5 if diff <= 8 else 6]
                    if sh > 0.0 and dist >= 8 and ytg >= 50:
                        sh *= GO_LONG[1 if ytg >= 75 else 0]           # fourth and long in its own half
                    pg = max(pg, GO_FLOOR)
                    pg = pg / (pg + (1.0 - pg) * exp(-sh)) if pg < 1.0 else pg
                go = rand() < min(0.98, pg * go_k)
            if not go:
                if (not cfb and q <= 4 and fg_max - 2 < fgd <= fg_max + 4
                        and not (fgd <= fg_late and (q == 2 or late) and clock <= 30)):
                    in_range = rand() < KICK_RANGE[fgd - fg_max + 1]         # the league's long kick, or the punt
                call = 2 if in_range else 3
        flags = 0
        a = b = -1
        if call == 1:                                          # ---- kneel
            st[qb * NS + RA] += 1
            st[qb * NS + RY] -= 1
            clock -= 2
            if rec is not None:
                rec.append([q, clk, max(clock, 0), o, down, dist, yl, KNEEL, -1, qb, -1, 0, score[1], score[0], None])
            yl -= 1
            if yl < 1:
                yl = 1
            down += 1
            dist += 1
            running = True
            if down > 4:
                if q == 5:
                    ot_had[o] += 1
                pos, yl, down, dist = d, 100 - yl, 1, 10
                running = False
            elif to[d] and late and score[d] < score[o] and clock > 3:
                to[d] -= 1
                running = False
                if rec is not None:
                    rec.append([q, clock, clock, d, 0, 0, 0, TIMEOUT, to[d], -1, -1, 0, score[1], score[0], None])
            continue
        if call == 5:                                          # ---- spike
            st[qb * NS + PA] += 1
            clock -= 2
            if rec is not None:
                rec.append([q, clk, max(clock, 0), o, down, dist, yl, SPIKE, 0, qb, -1, 0, score[1], score[0], None])
            down += 1
            running = False
            continue
        if call == 2:                                          # ---- field goal
            kk = kidx[o]
            st[kk * NS + FGA] += 1
            clock -= 5
            p = 1.0 / (1.0 + exp(-(fg_a - fg_b * fgd + fg_c * fgd * fgd + ksh[o] + kwind * fgd)))
            good = rand() < p
            if good:
                score[o] += 3
                st[kk * NS + FGM] += 1
                if first < 0:
                    first = o
            if rec is not None:
                rec.append([q, clk, max(clock, 0), o, down, dist, yl, FIELD_GOAL, fgd, kk, -1, F_GOOD if good else 0,
                            score[1], score[0], None])
            running = False
            if cot:
                ot_next = o
                continue
            if q == 5:
                ot_had[o] += 1
                if ot_had[0] and ot_had[1] and score[0] != score[1]:
                    break
            if good:
                kick = o
            else:
                pos, yl, down, dist = d, max(20, 107 - yl), 1, 10
                if yl > 90:
                    dist = 100 - yl
            continue
        if call == 3:                                          # ---- punt
            clock -= 8 + int(4 * rand())
            if ytg >= 52:
                net = int(punt_net + 14 * (rand() + rand() + rand() - 1.5))
            else:
                net = ytg - 6 - int(12 * rand())
                if rand() < 0.2:
                    net = ytg
            land = yl + net
            pflags = 0
            if land >= 100:
                pflags = F_TB
                newyl = 20
            elif land >= 90:
                pflags = F_FAIR
                newyl = 100 - land
            else:
                if rand() < 0.45:
                    pflags = F_FAIR
                    newyl = 100 - land
                else:
                    pflags = F_RET
                    newyl = 100 - land + max(0, int(16 * rand() * rand() - 1))
                    if rand() < PUNT_RETURN_TD:
                        newyl = 100
            if newyl < 1:
                newyl = 1
            if rec is not None:
                rec.append([q, clk, max(clock, 0), o, down, dist, yl, PUNT, min(net, ytg + 10), -1, -1,
                            pflags | (F_TD | F_DEF if newyl >= 100 else 0), score[1], score[0], None])
            if q == 5:
                ot_had[o] += 1
            running = False
            if newyl >= 100:
                score[d] += 6
                if first < 0:
                    first = d
                if rec is not None:
                    rec[-1][12], rec[-1][13] = score[1], score[0]
                if q == 5:
                    break
                if rand() < xp_make:
                    score[d] += 1
                    st[kidx[d] * NS + XPM] += 1
                    if rec is not None:
                        rec.append([q, clock, clock, d, 0, 0, 85, EXTRA_POINT, 33, kidx[d], -1, F_GOOD,
                                    score[1], score[0], None])
                kick = d
                continue
            pos, yl, down, dist = d, newyl, 1, min(10, 100 - newyl)
            continue
        # ---- a play from scrimmage (or a penalty before it) --------------------------------------
        late_window = (q == 2 and clock <= 120) or (q >= 4 and clock <= 300)
        if call == 0 and rand() < pen_rate:
            d0, t0 = down, dist
            r0 = rand()
            kind_p = 0
            while r0 >= pen_cum[kind_p]:
                kind_p += 1
            _n, by_off, size, auto, snapped = PEN_KINDS[kind_p]
            if by_off:
                pen = -min(size, yl // 2)
            elif size:
                pen = min(size, ytg // 2)
            else:
                pen = min(dpi_yds[int(rand() * n_dpi)], ytg - 1)
            if snapped:
                clock -= 6
            if pen == 0:
                pen = -1 if by_off else 1
            yl += pen
            if yl < 1:
                yl = 1
            if yl > 99:
                yl = 99
            pflags = 0
            if auto or pen >= dist:
                pflags = F_FIRST
                down, dist = 1, min(10, 100 - yl)
            else:
                dist -= pen
                if dist < 1:
                    down, dist = 1, min(10, 100 - yl)
                    pflags = F_FIRST
            if rec is not None:
                rec.append([q, clk, max(clock, 0), o, d0, t0, yl - pen, PENALTY, pen, -1, kind_p, pflags,
                            score[1], score[0], None])
            # the clock restarts on the ready signal after a foul (on the snap late in a half); one called before
            # the snap with the clock stopped leaves it stopped (the NFL's rule: pen_keep; college's loop as it was)
            running = not late_window and (running or snapped or not pen_keep)
            after = 1
            continue
        # run or pass
        hail = call == 4
        if hail:
            passing = True
        else:
            x = x0 = logit[o] + plan[o]
            if down == 1:
                x += -0.15 if dist <= 10 else 0.6
            elif down == 2:
                x += 0.08 * (dist - 7)
            elif cfb:
                x += 0.35 * (dist - 3)
            else:
                x += LATE_LEAN[down - 3][0 if dist <= 1 else 1 if dist <= 3 else 2 if dist <= 6 else 3 if dist <= 10
                                         else 4]
            if x > x0 + 2.8:
                x = x0 + 2.8
            if down == 1 and FIRST_ZONE and not cfb:
                x += FIRST_ZONE[0 if ytg > 50 else 1 if ytg > 30 else 2 if ytg > 20 else 3 if ytg > 12 else 4 if ytg > 5
                                else 5]                                     # first down, by the field (FIRST_ZONE)
            if ytg <= 3:
                x -= 0.5
            if yl <= 10 and OWN_END and not cfb and not hurry:
                x += OWN_END[0 if yl <= 4 else 1][0]                     # in its own end (OWN_END)
            if hurry:
                x += 1.4 + (HURRY_LATE_LEAN if rush == 2 and diff < 0 else 0.0)
            elif milk:
                x -= 0.9
            elif drill:
                x -= DRILL_LEAN
            if q <= 4:
                x += script[0 if q <= 2 else q - 2][0 if diff <= -17 else 1 if diff <= -9 else 2 if diff < 0 else
                                                     3 if diff == 0 else 4 if diff <= 8 else 5 if diff <= 16 else 6]
            passing = rand() < 1.0 / (1.0 + exp(-x))
        oob = False
        gained = 0
        stop = False
        turnover = False
        td = False
        safety = False
        kind = RUN
        if passing:
            r0 = rand()
            sk = sack[o] / env_s[o]
            if SACK_DOWN and not cfb:
                sk *= SACK_DOWN[min(down, 3) - 1][0 if dist <= 2 else 1 if dist <= 6 else 2 if dist <= 10 else 3]
            own = OWN_END[0 if yl <= 4 else 1] if yl <= 10 and OWN_END and not cfb else None
            if own is not None:
                sk *= own[1]                                          # the passer in his own end (OWN_END)
            if not hail and r0 < sk:
                kind = SACKED
                gained = -(3 + int(9 * rand()))
                a = qb
                st[qb * NS + SK] += 1
                clock -= (5 + int(3 * rand())) if cfb else (SACK_S + int(SACK_S_SPREAD * rand()))
                if yl + gained <= 0 and own is not None and rand() < own[2]:
                    gained = 1 - yl                                   # down short of his own goal line, at the 1
                elif yl + gained <= 0:
                    safety = True
                    gained = -yl
                elif rand() < FUMBLE_SACK:
                    flags |= F_FUM
                    turnover = True
            elif not hail and r0 < sk + scr[o]:
                kind, a = RUN, qb                              # he runs out of it
                flags |= F_SCRAMBLE
                gained = int(SCRAMBLE_FROM - SCRAMBLE_MEAN * log(1.0 - rand()))
                if gained >= ytg:
                    gained, td = ytg, True
                clock -= 5 + int(3 * rand())
                oob = rand() < 0.35
            else:
                st[qb * NS + PA] += 1
                a = qb
                zone = rcumz[o] if ytg <= 12 else rcum[o]
                ix = bis(zone, rand() * zone[-1] if hail else rand())
                if ix >= len(zone):
                    ix = len(zone) - 1
                b = ridx[o][ix]
                if b >= 0:
                    st[b * NS + TG] += 1
                # the route he runs (engine/simroutes): its depth, its catch and the yards after it
                tab = rtab[o][ix] if rtab is not None and b >= 0 and not hail else None
                rt, air = -1, 0
                if tab is not None:
                    u, j = rand(), 0
                    while j < len(tab) - 1 and tab[j][1] < u:
                        j += 1
                    rte = tab[j]
                    rt = rte[0]
                    zq = rte[7][int(rand() * DEPTH_N)]
                    air = int(rte[2] * env[o] + rte[3] * zq + 0.5)
                    if air < rte[2] - 1.5 * rte[3]:
                        air = int(rte[2] * env[o] - 1.5 * rte[3])     # a deep route is not thrown at the line
                    if air < -6:
                        air = -6
                    elif air > ytg + 9:
                        air = ytg + 9                          # no deeper than the back of the end zone
                if hail:
                    flags |= F_HAIL
                    clock -= 8
                    rt, air = ROUTE_GO, ytg
                    r1 = rand()
                    if r1 < 0.065 and b >= 0:
                        kind, gained, td = PASS, ytg, True
                    elif r1 < 0.18:
                        kind, gained, turnover = INTERCEPTED, ytg, True
                    else:
                        kind, gained = INC, 0
                        stop = True
                elif rand() < intr[o] / env_c[o] * (rte[6] if tab is not None else 1.0) * (
                        HURRY_INT[rush - 1] if rush and (rush == 1 or diff < 0) else 1.0):
                    kind = INTERCEPTED
                    gained = (min(ytg - 1, max(1, air)) if tab is not None else min(ytg - 1, 4 + int(14 * rand())))
                    air = gained
                    turnover = True
                    clock -= 6
                else:
                    odd = (rodd[o][ix] if tab is None else rte[4] * rte[8] ** zq) / env_c[o]     # deeper, less often
                    if tab is not None and ytg <= 30:
                        k = 0 if ytg <= 5 else 1 if ytg <= 10 else 2 if ytg <= 15 else 3 if ytg <= 20 else 4
                        odd *= EZ_ODDS[k] if air >= ytg else SHORT_ODDS[k]               # into the end zone or not
                    elif ytg <= 10:
                        odd *= ODDS_GOAL_LINE if ytg <= 5 and not cfb else ODDS_GOAL     # inside the 5 (the NFL's)
                    elif ytg <= 20:
                        odd *= ODDS_RED
                    else:
                        odd *= ODDS_OPEN
                    if dist >= 8 and down >= 3:
                        odd *= ODDS_LONG
                    if CATCH_DOWN and not cfb:
                        odd *= CATCH_DOWN[min(down, 3) - 1][0 if dist <= 2 else 1 if dist <= 6 else 2 if dist <= 10
                                                             else 3]
                    if LEAD_SHELL and not cfb and q >= 3 and diff <= -LEAD_SHELL[0] and ytg > 20:
                        odd *= LEAD_SHELL[1]                 # the soft shell against a big deficit (LEAD_SHELL)
                    if rush and ytg > 20:
                        odd *= HURRY_ODDS[rush - 1]     # the two-minute drill into deep coverage (the red zone's own)
                    if b >= 0 and rand() * (1.0 + odd) < 1.0:
                        kind = PASS
                        if tab is None:
                            ym = rypc[o][ix] * env[o]
                            p0 = plain_stop(rypc[o][ix]) if PLAIN_STOP and not cfb else 0.0
                            if p0 and rand() < p0:
                                # a screen or a flat stopped at or behind the line (PLAIN_STOP)
                                gained = PLAIN_STOP_YDS[int(rand() * len(PLAIN_STOP_YDS))]
                            else:
                                m_ = (ym - p0 * PLAIN_STOP_MEAN) / (1.0 - p0)
                                s_ = min(PLAIN_FROM, 0.6 * m_) if PLAIN_FROM and not cfb else 0.0
                                gained = int(s_ + (m_ - s_) * gr[int(rand() * ng)] + 0.5)
                        elif air >= ytg:
                            gained = ytg
                        elif air < 0:
                            ym = rte[5] * env[o]                  # behind the line: half exponential, half gamma 2
                            gained = int(air - (ym * log(1.0 - rand()) if rand() < 0.5 else
                                                0.5 * ym * (log(1.0 - rand()) + log(1.0 - rand()))) + 0.5)
                        else:
                            al = YAC_ALPHA[0] if air < YAC_MID else (YAC_ALPHA[1] if air < YAC_DEEP else YAC_ALPHA[2])
                            gained = int(air + rte[5] * env[o] * (al - 1.0)
                                         * ((1.0 - rand()) ** (-1.0 / al) - 1.0) + 0.5)
                        if PREVENT_YDS and not cfb and q == 4 and 120 < clk <= 300 and -8 <= diff <= -1 and ytg > 20 \
                                and gained > 0:
                            # a side ahead by a score from five minutes to two plays soft: the catch runs on
                            gained = int(gained * PREVENT_YDS[0 if diff >= -3 else 1] + 0.5)
                        elif DRILL_YDS != 1.0 and not cfb and q == 4 and clk <= 120 and -8 <= diff <= -1 and ytg > 20 \
                                and gained > 0:
                            # the last two minutes' catch against the deep defence runs on (DRILL_YDS)
                            gained = int(gained * DRILL_YDS + 0.5)
                        if PREVENT_STICKS and not cfb and q == 4 and clk <= 300 and -8 <= diff <= -1 and ytg > 20 \
                                and down >= 3 and 0 < gained < dist <= 10 and rand() < PREVENT_STICKS:
                            gained = dist                    # third or fourth down: run to the sticks
                        elif STICKS3 and not cfb and down >= 3 and 0 < gained < dist <= 15 and dist < ytg \
                                and not (q == 4 and clk <= 300 and -8 <= diff <= -1) and rand() < STICKS3:
                            gained = dist                    # third down's throw to the marker (STICKS3)
                        if gained >= ytg and 6 <= ytg <= 20 and air < ytg:
                            # caught short of the goal and stopped short of it
                            if tab is not None and rand() < YAC_STOP:
                                gained = air + int(rand() * (ytg - air))
                            elif tab is None and rand() < YAC_STOP_PLAIN:
                                gained = 1 + int(rand() * (ytg - 1))
                        if gained >= ytg:
                            gained, td = ytg, True
                        elif yl + gained <= 0:
                            safety = True                      # a screen caught and stopped in his own end zone
                            gained = -yl
                        clock -= 5 + int(4 * rand())
                        oob = rand() < ((0.33 if hurry else 0.18) if cfb else OOB_CATCH[hurry])
                        if not td and rand() < FUMBLE_CATCH:
                            flags |= F_FUM
                            turnover = True
                    else:
                        kind = INC
                        stop = True
                        clock -= (5 if cfb else INC_S) + int(3 * rand())
                if rx is not None:
                    rx.append((rt, air))
        else:
            if q == 4 and (diff >= 9 or diff <= -17):
                rest = urest[o][0 if diff >= 17 or diff <= -17 else 1]     # the lead back rested in a blowout
                zone = rest[1] if ytg <= 12 else rest[0]
            else:
                zone = ucumz[o] if ytg <= 12 else ucum[o]
            ix = bis(zone, rand())
            if ix >= len(zone):
                ix = len(zone) - 1
            a = uidx[o][ix]
            brk, mu = ubrk[o][ix] * env_b[o], uypr[o][ix] * env[o]
            near = ytg <= GOAL_REACH
            stuff = STUFF_NEAR if near else STUFF_SHARE
            if not cfb and q == 4 and clock <= 300 and diff > 0 and ytg > 10:
                brk, mu, stuff = brk * BOX_BRK, mu * BOX_MU, stuff * BOX_STUFF      # the late box (BOX_BRK)
            elif LEAD_BOX and not cfb and q >= 3 and diff >= LEAD_BOX[0]:
                mu *= LEAD_BOX[1]                            # a lead's box in the second half (LEAD_BOX)
            x = rand()
            if dist <= 2 and ytg > dist and rand() < LINE_STOP:
                gained = 0                                 # third (fourth) and short: met at the line
            elif x < brk:
                gained = int(BREAK_FROM + BREAK_SCALE * ((1.0 - rand()) ** (-1.0 / BREAK_ALPHA) - 1.0))
            elif x < brk + (1.0 - brk) * stuff:
                gained = -1 - min(int(log(1.0 - rand()) / log_stuff), STUFF_MOST)      # stuffed behind the line
            else:
                gained = floor(mu * gu[int(rand() * ng)] - RUN_SHIFT + 0.5)
            if gained >= ytg and near and rand() < GOAL_STOP:
                # stopped short of the goal: his yards drawn from his ordinary runs that end short of it (j of the
                # table's ng); at the 1, met at the line
                j = bis(gu, (ytg - 0.5 + RUN_SHIFT) / mu)
                gained = min(floor(mu * gu[int(rand() * j)] - RUN_SHIFT + 0.5), ytg - 1) if j else 0
            if gained >= ytg:
                gained, td = ytg, True
            elif yl + gained <= 0:
                safety = True
                gained = -yl
            elif rand() < FUMBLE_RUN:
                flags |= F_FUM
                turnover = True
            clock -= (4 + int(4 * rand())) if cfb else (RUN_S + int(RUN_S_SPREAD * rand()))
            oob = rand() < ((0.2 if hurry else 0.1) if cfb else OOB_RUN[hurry])
        # ---- the stat lines ---------------------------------------------------------------------
        if kind == RUN:
            st[a * NS + RA] += 1
            st[a * NS + RY] += gained
            if td:
                st[a * NS + RTD] += 1
        elif kind == PASS:
            st[qb * NS + PC] += 1
            st[qb * NS + PY] += gained
            st[b * NS + REC] += 1
            st[b * NS + RECY] += gained
            if td:
                st[qb * NS + PTD] += 1
                st[b * NS + RECTD] += 1
        elif kind == INTERCEPTED:
            st[qb * NS + PINT] += 1
        elif kind == SACKED and sacks_rush:
            # a college box counts the sack as his carry and its yards lost as his rushing yards
            st[qb * NS + RA] += 1
            st[qb * NS + RY] += gained
        if clock < 0:
            clock = 0
        # ---- where the ball is now --------------------------------------------------------------
        if td:
            flags |= F_TD
        if safety:
            flags |= F_SAFETY
        if oob:
            flags |= F_OOB
        if rec is not None:
            rec.append([q, clk, clock, o, down, dist, yl, kind, gained, a, b, flags, score[1], score[0], None])
        if td:
            score[o] += 6
            if first < 0:
                first = o
            if rec is not None:
                rec[-1][12], rec[-1][13] = score[1], score[0]
            if q == 5 and not cfb:
                ot_had[o] += 1
                if ot_had[d] and score[o] > score[d]:
                    break                      # ahead once the other side has had the ball: over, with no try
            # the try: two when the score asks for it late, now and then earlier
            lead = score[o] - score[d]
            skip = False
            if cot:
                # college overtime: for two from the second period; none once the touchdown has won it (the side with
                # the ball second, ahead); a side a point behind after its touchdown now and then goes for the win
                skip = ot_had[d] > ot_had[o] and lead > 0
                go2 = q >= 6 or (ot_had[d] > ot_had[o] and lead == -1 and rand() < 0.15)
            elif not cfb and q <= 4:
                # the league's own chart (TWO_CHART): by the quarter and the lead after the six
                go2 = rand() < (TWO_FIRST if q <= 2 else
                                TWO_CHART[0 if q == 3 else 1 if clock > 300 else 2].get(lead, TWO_ELSE))
            elif not cfb:
                # overtime (OT_TWO): the first side kicks; the answer a point behind goes for the win, two for the tie
                go2 = (lead <= -2 or (lead == -1 and rand() < OT_TWO)) if ot_had[d] else rand() < TWO_ELSE
            else:
                go2 = (q >= 4 and lead in (-10, -5, -2, 1, 5, 12)) or rand() < 0.04
            if skip:
                pass
            elif go2:
                good = rand() < TWO_PT
                if good:
                    score[o] += 2
                if rec is not None:
                    rec.append([q, clock, clock, o, 0, 2, 98, TWO_POINT, 2 if good else 0, qb, -1,
                                F_GOOD if good else 0, score[1], score[0], None])
            else:
                good = rand() < xp_make
                if good:
                    score[o] += 1
                    st[kidx[o] * NS + XPM] += 1
                if rec is not None:
                    rec.append([q, clock, clock, o, 0, 0, 85, EXTRA_POINT, 33, kidx[o], -1, F_GOOD if good else 0,
                                score[1], score[0], None])
            if q == 5 and not cfb and ot_had[d] and score[o] != score[d]:
                break                                      # the answer's try settled it
            if cot:
                ot_next = o
            else:
                kick = o
            running = False
            continue
        if safety:
            score[d] += 2
            if first < 0:
                first = d
            if rec is not None:
                rec[-1][12], rec[-1][13] = score[1], score[0]
            if q == 5 or cot:
                break
            kick, safety_kick = o, True
            running = False
            continue
        if turnover:
            if q == 5 and not cfb:
                ot_had[o] += 1
            spot = yl + gained
            if kind == INTERCEPTED:
                ret = int(12 * rand() * rand() * 2)
                if rand() < PICK_SIX:
                    ret = spot
                newyl = 100 - spot + ret
            else:
                newyl = 100 - spot + (int(30 * rand()) if rand() < 0.1 else 0)
                if rand() < 0.04:
                    newyl = 100
            if newyl >= 100:                                   # returned for a score
                score[d] += 6
                if first < 0:
                    first = d
                if rec is not None:
                    rec[-1][11] |= F_TURN | F_DEF | F_TD
                    rec[-1][12], rec[-1][13] = score[1], score[0]
                if q == 5 or cot:
                    break
                if rand() < xp_make:
                    score[d] += 1
                    st[kidx[d] * NS + XPM] += 1
                    if rec is not None:
                        rec.append([q, clock, clock, d, 0, 0, 85, EXTRA_POINT, 33, kidx[d], -1, F_GOOD,
                                    score[1], score[0], None])
                kick = d
                running = False
                continue
            if rec is not None:
                rec[-1][11] |= F_TURN
            if cot:
                ot_next = o
                running = False
                continue
            pos, yl, down, dist = d, max(1, newyl), 1, min(10, 100 - max(1, newyl))
            running = False
            continue
        yl += gained
        fd = gained >= dist
        if fd:
            down, dist = 1, min(10, 100 - yl)
            if rec is not None:
                rec[-1][11] |= F_FIRST
        else:
            down += 1
            dist -= gained
            if down > 4:                                       # turnover on downs
                if rec is not None:
                    rec[-1][11] |= F_TURN | F_DOWNS
                if cot:
                    ot_next = o
                    running = False
                    continue
                if q == 5:
                    ot_had[o] += 1
                    if ot_had[0] and ot_had[1] and score[0] != score[1]:
                        break
                pos, yl, down, dist = d, 100 - yl, 1, min(10, yl)
                running = False
                continue
        # (college: the clock stops for the chains on a first down in the last two minutes of each half)
        running = not (stop or (oob and late_window) or (fd and fd_stop and (q == 2 or q == 4) and clock <= 120))
        after = 2 if oob and not cfb else 0
        if hail:
            running = False
        # ---- timeouts ---------------------------------------------------------------------------
        if running and clock > 2 and not cot:
            if not cfb and q == 2 and clock <= 120:
                # the league's calls before the half (HALF_TO_OFF, HALF_TO_DEF), a few seconds after the whistle
                w = 0 if clock > 90 else 1 if clock > 60 else 2 if clock > 30 else 3
                if to[o] and rand() < HALF_TO_OFF[w][0 if not to[d] else 1 if to[o] >= 2 else 2]:
                    clock = max(1, clock - int(HALF_TO_LAG[0] * rand() ** 3))
                    to[o] -= 1
                    running = False
                    if rec is not None:
                        rec.append([q, clock, clock, o, 0, 0, 0, TIMEOUT, to[o], -1, -1, 0, score[1], score[0], None])
                elif to[d] and rand() < HALF_TO_DEF[w]:
                    clock = max(1, clock - int(HALF_TO_LAG[1] * rand() ** 3))
                    to[d] -= 1
                    running = False
                    if rec is not None:
                        rec.append([q, clock, clock, d, 0, 0, 0, TIMEOUT, to[d], -1, -1, 0, score[1], score[0], None])
            elif to[d] and late and score[d] < score[o] and clock <= 150:
                to[d] -= 1
                running = False
                if rec is not None:
                    rec.append([q, clock, clock, d, 0, 0, 0, TIMEOUT, to[d], -1, -1, 0, score[1], score[0], None])
            elif to[o] and hurry and ((q == 2 and clock <= 75) or (q >= 4 and clock <= 100 and diff <= 0)):
                to[o] -= 1
                running = False
                if rec is not None:
                    rec.append([q, clock, clock, o, 0, 0, 0, TIMEOUT, to[o], -1, -1, 0, score[1], score[0], None])
    if rec is not None:
        rec.append([q, 0, 0, pos, 0, 0, yl, MARK, M_FINAL, -1, -1, 0, score[1], score[0], None])
    return score[0], score[1], overtime, first


# ---- many games --------------------------------------------------------------------------------

def _rng_for(base: int, i: int) -> random.Random:
    return random.Random(base * 1_000_003 + i)


def base_seed(home: str, away: str, date: str = "") -> int:
    """A match's seed: the same game from the same inputs on every run and machine."""
    h = hashlib.sha256(f"simgame|{SEED}|{date}|{away}|{home}".encode()).hexdigest()
    return int(h[:12], 16)


#: The lines kept from every game: (stat, roles) — a player's line only where his role makes it.
TRACK = (PA, PC, PY, PTD, PINT, RA, RY, RTD, TG, REC, RECY, RECTD, FGM, XPM)


class Runs:
    """TRIALS games' results: points, overtime, first scorer, and every tracked player's lines."""

    def __init__(self, n_players: int):
        self.away = array("h")
        self.home = array("h")
        self.tds = (array("b"), array("b"))                 # each team's offensive touchdowns
        self.fgs = (array("b"), array("b"))                 # and its field goals made
        self.ot = array("b")
        self.first = array("b")
        self.h1 = (array("h"), array("h"))                  # each team's points at the half
        self.lines = {}                      # (player, stat) -> array('h')
        self.n_players = n_players

    def track(self, pairs) -> None:
        for p in pairs:
            self.lines.setdefault(p, array("h"))

    def add(self, a: int, h: int, ot: bool, first: int, st: list, sides=None) -> None:
        self.away.append(a)
        self.home.append(h)
        if sides is not None:
            for o in (0, 1):
                self.tds[o].append(sum(st[p * NS + RTD] + st[p * NS + RECTD] for p in sides[o]))
                self.fgs[o].append(sum(st[p * NS + FGM] for p in sides[o]))
        self.ot.append(1 if ot else 0)
        self.first.append(first)
        for (p, s), arr in self.lines.items():
            arr.append(int(st[p * NS + s]))

    def __len__(self):
        return len(self.home)


def first_half(runs) -> dict:
    """Who leads at the half and how often (each side's share of the games, a tie neither), and the half's
    average points: basketball's ``first_half``, from each game's score at the half (Runs.h1)."""
    a, h = runs.h1
    n = len(a)
    if not n:
        return {}
    return {"away": round(sum(1 for i in range(n) if a[i] > h[i]) / n, 4),
            "home": round(sum(1 for i in range(n) if h[i] > a[i]) / n, 4),
            "points": round(sum(a[i] + h[i] for i in range(n)) / n, 2)}


def simulate(match: Match, trials: int, base: int, start: int = 0, track=None, budget: float | None = None) -> Runs:
    """`trials` games from seeds base+start.., each from its own generator so any one can be played
    again (`replay`). ``track``: the (player, stat) lines to keep; None keeps every player's."""
    M = match.pack()
    n = len(match.players)
    runs = Runs(n)
    runs.start = start
    if track is None:
        track = [(p, s) for p in range(n) for s in TRACK if _role_has(match.players[p][2], s)]
    runs.track(track)
    zero = [0] * (n * NS)
    st = list(zero)
    sides = ([p for p in range(n) if match.players[p][1] == 0], [p for p in range(n) if match.players[p][1] == 1])
    t0 = time.monotonic()
    half = [0, 0]
    for i in range(start, start + trials):
        st[:] = zero
        half[0] = half[1] = 0
        a, h, ot, first = play(_rng_for(base, i).random, M, st, half=half)
        runs.add(a, h, ot, first, st, sides)
        runs.h1[0].append(half[0])
        runs.h1[1].append(half[1])
        if budget is not None and (i - start) % 250 == 249 and time.monotonic() - t0 > budget:
            break
    return runs


def _role_has(position: str, stat: int) -> bool:
    if position == "K":
        return stat in (FGM, XPM)
    if position == "QB":
        return stat in (PA, PC, PY, PTD, PINT, RA, RY, RTD)
    return stat in (RA, RY, RTD, TG, REC, RECY, RECTD)


def _mean(xs) -> float:
    return sum(xs) / len(xs) if len(xs) else 0.0


def _quantile(sorted_xs, p: float) -> float:
    if not sorted_xs:
        return 0.0
    i = min(len(sorted_xs) - 1, max(0, int(round(p * (len(sorted_xs) - 1)))))
    return sorted_xs[i]


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def calibrate(match: Match, base: int, rounds: int = CAL_ROUNDS, trials: int = CAL_TRIALS, first: int = 0) -> list:
    """Each team's efficiency to its implied points, and every player the board projects to his
    projection: shares, yards a catch and a carry, the team's passing volume, interceptions, and who
    scores near the goal line. Each round plays `trials` games (seeds apart from the main run's) and
    moves every number part of the way; returns what each round measured."""
    notes = []
    prev = [None, None]
    for rnd in range(rounds):
        runs = simulate(match, trials, base, start=10_000_000 + (first + rnd) * 100_000)
        pts = [_mean(runs.away), _mean(runs.home)]
        if any(match.td[o] for o in (0, 1)):
            match._td_seen = _td_seen(match, runs)
        notes.append({"round": rnd + 1, "away": round(pts[0], 2), "home": round(pts[1], 2),
                      "eff": [round(e, 4) for e in match.eff]})
        for o in (0, 1):
            tgt = match.target[o]
            got = max(pts[o], 1.0)
            le, lg = math.log(match.eff[o]), math.log(got)
            if prev[o] is not None and abs(le - prev[o][0]) >= CAL_SECANT_STEP:
                slope = _clamp((lg - prev[o][1]) / (le - prev[o][0]), *CAL_SECANT_RANGE)
            else:
                slope = 2.6
            prev[o] = (le, lg)
            match.eff[o] = _clamp(math.exp(le + (math.log(max(tgt, 3.0)) - lg) / slope), 0.45, 2.2)
            _pull_players(match, o, runs)
    return notes


def _avg(runs: Runs, p: int, s: int) -> float | None:
    arr = runs.lines.get((p, s))
    return _mean(arr) if arr is not None and len(arr) else None


def _skill_on(league: str) -> bool:
    """Whether a league's receivers and backs leave games early (SKILL_EXIT, a chance above nothing): its own swings
    (SKILL_SWING) ride with them; at nothing its games play as before, to the bit."""
    sk = SKILL_EXIT.get(league) if SKILL_EXIT else None
    return bool(sk and any(h > 0.0 for h in sk))


def _exit_keep(match: Match, o: int) -> tuple:
    """({receiver: the part of his set share of the throws he plays to over a game}, {back: the same of the runs})
    under SKILL_EXIT, to the first order: his own exit takes EXIT_LEFT of his chance away, a teammate's brings him
    that man's part over the rest of the pool's. The share a man is solved to is his projection over this, so his
    mean stays the board's though he leaves now and then. Both {} where the league has no exits."""
    xs = match.exits()
    if not xs:
        return {}, {}
    h = dict(xs[o])
    qbs = {match.qb[o], match.qb2[o]}
    out = []
    for rows in (match.rec[o], [u for u in match.rush[o] if u[0] not in qbs]):
        pool = sum(r[1] for r in rows)
        give = {r[0]: h.get(r[0], 0.0) * EXIT_LEFT * r[1] / max(pool - r[1], 1e-9) for r in rows}
        tot = sum(give.values())
        out.append({r[0]: 1.0 - h.get(r[0], 0.0) * EXIT_LEFT + tot - give[r[0]] for r in rows})
    return out[0], out[1]


def _pull_players(match: Match, o: int, runs: Runs, damp: float = 0.9) -> None:
    """One team's players toward the board: its passing volume (the quarterback's attempts, else the
    profile's lean), interceptions, each projected receiver's share of the throws and yards a catch,
    each projected back's share of the runs and yards a carry, and who scores near the goal line.

    A SHARE IS SOLVED, NOT NUDGED: the team's throws (and runs) in these games are read off the
    players already in them (their targets over their shares), so a projected man's share is his
    projection over that volume, and the men the board does not price fill what is left. A nudge
    that the renormalising then undid left a lead back at 12 carries against a projected 17."""
    proj = match.proj[o]
    qb = match.qb[o]
    qname = match.players[qb][0]
    qp = proj.get(qname) or {}
    sim_att = _avg(runs, qb, PA) or 0.0
    plays = sim_att + sum(_avg(runs, u[0], RA) or 0.0 for u in match.rush[o])
    if qp.get("pass_att") and sim_att:
        # (his attempts less the throws the weather's runs take: board_weather)
        want = float(qp["pass_att"]) * match.pass_wx[o]
        match.lean[o] += _clamp(math.log(want / sim_att), -0.25, 0.25) * 1.6 * damp
    elif plays:
        # box against box: the games' throws and sacks against every carry they logged (scrambles, kneels; a
        # college box's sacks are among its carries already)
        sk = 0.0 if match.rules["sacks_rush"] else SACK_RATE
        got = (sim_att * (1 + sk)) / (sim_att * (1 + sk) + plays - sim_att)
        match.lean[o] += _clamp(_logit(match.box_target[o]) - _logit(got), -0.4, 0.4) * damp
    if qp.get("pass_int") and qp.get("pass_att"):
        match.int_rate[o] = _clamp(float(qp["pass_int"]) / float(qp["pass_att"]), 0.008, 0.045)
    # ---- receivers: the throws a share point buys, then each projected man's share
    tg = sum(_avg(runs, r[0], TG) or 0.0 for r in match.rec[o])
    sh = sum(r[1] for r in match.rec[o])
    throws = tg / sh if sh else 0.0
    keep_rec, keep_run = _exit_keep(match, o)
    fixed = set()
    for r in match.rec[o]:
        mk = proj.get(match.players[r[0]][0]) or {}
        n_tg, n_rec, n_yds = _avg(runs, r[0], TG), _avg(runs, r[0], REC), _avg(runs, r[0], RECY)
        if throws and mk.get("receptions") and n_tg and n_rec:
            want = float(mk["receptions"]) / (n_rec / n_tg) / throws / keep_rec.get(r[0], 1.0)
            r[1] = _clamp(r[1] ** (1 - damp) * max(want, 0.002) ** damp, 0.002, 0.6)
            fixed.add(r[0])
            if mk.get("rec_yds"):
                r[3] *= _clamp((float(mk["rec_yds"]) / float(mk["receptions"])) / (n_yds / n_rec), 0.7, 1.4) ** damp
        elif mk.get("rec_yds") and n_yds:
            f = _clamp(float(mk["rec_yds"]) / n_yds, 0.7, 1.4) ** (damp / 2)
            r[1] *= f
            r[3] *= f
            fixed.add(r[0])
        _pull_td(match, o, r, 4)
    _fill(match.rec[o], fixed, match.rules["recv"], grow=2.0)
    # ---- backs: the runs a share point buys, then each projected man's share
    ra = sum(_avg(runs, u[0], RA) or 0.0 for u in match.rush[o] if u[0] != qb)
    sh = sum(u[1] for u in match.rush[o] if u[0] != qb)
    runs_called = ra / sh if sh else 0.0
    fixed = set()
    for u in match.rush[o]:
        mk = proj.get(match.players[u[0]][0]) or {}
        n_att, n_yds = _avg(runs, u[0], RA), _avg(runs, u[0], RY)
        if runs_called and mk.get("rush_att") and u[0] != qb:
            want = float(mk["rush_att"]) / runs_called / keep_run.get(u[0], 1.0)
            if RUN_GAP and n_att and match.league != "cfb":
                # what his games gave him against what his share promised them (the lead back's rest in a blowout,
                # each game's swing between the backs): the share is solved past it (RUN_GAP)
                want /= _clamp(n_att / (u[1] * runs_called * keep_run.get(u[0], 1.0)), *RUN_GAP)
            u[1] = _clamp(u[1] ** (1 - damp) * max(want, 0.005) ** damp, 0.005, 0.95)
            fixed.add(u[0])
        elif mk.get("rush_att") and n_att:
            u[1] *= _clamp(float(mk["rush_att"]) / n_att, 0.7, 1.4) ** damp
            fixed.add(u[0])
        if mk.get("rush_yds") and n_att and n_yds and n_yds > 0 and mk.get("rush_att"):
            have = n_yds / n_att
            if have > 0.3:
                u[2] *= _clamp((float(mk["rush_yds"]) / float(mk["rush_att"])) / have, 0.7, 1.4) ** damp
        elif mk.get("rush_yds") and n_yds and n_yds > 0 and not mk.get("rush_att"):
            f = _clamp(float(mk["rush_yds"]) / n_yds, 0.7, 1.4) ** (damp / 2)
            u[1] *= f
            u[2] *= f
            fixed.add(u[0])
        _pull_td(match, o, u, 3)
    _fill_runs(match, o, fixed)
    match._normalise(o)


#: THE RUNS THE PROJECTED BACKS LEAVE GO TO THE BACKS, NOT THE PASSER (14 December 2026; the NFL's VERSION 33;
#: college's fill stays `_fill` until it is measured on its own passers, who run far more). The owner: "there's been
#: multiple Lions sim games where it's had Jared Goff at like 6 rush attempts with like 30 rushing yards. But if you
#: look at any of his games, he's not running like that." When the board projects fewer carries for a side's backs
#: than it runs, the room they leave was handed to every man it does not price, the passer's designed runs among them,
#: with no ceiling (`_fill` at a total of one). Played on the fixture's Lions (a passer of 2.0 carries and 1.8 yards a
#: carry; 33 throws and 27 runs; 1,500 games at -6.5), backs projected for 15.5 and 9.5 carries left him 2.63 carries a
#: game (6 or more in 6.7% of games); for 12.5 and 6.5, his share of the designed runs went from 0.024 to 0.098 and he
#: carried 4.68 times a game, 6 or more in 34.7% of games, and with a profile's 3.5 yards a carry, 25 yards or more in
#: 13.3% of them. A passer's designed runs are his own (`Match._normalise`); a back the board does not price takes at
#: most RUN_FILL_GROW times his own share (the team as first read, Match.rush_own), as a receiving room's unpriced men
#: take at most twice theirs (`_fill`, `_normalise`); what is left goes to the projected backs by their shares. Under
#: it the same games gave him 2.59 carries (6 or more in 6.3%) and 4.69 yards, and the backs 14.7 and 7.8. None plays
#: as before.
RUN_FILL_GROW = 2.0


def _fill_runs(match: "Match", o: int, fixed: set) -> None:
    """The runs the board's projected backs leave (`_pull_players`), filled as RUN_FILL_GROW says."""
    rows = match.rush[o]
    if RUN_FILL_GROW is None or match.league == "cfb":
        _fill(rows, fixed, 1.0)
        return
    passers = {match.qb[o], match.qb2[o]}
    own = match.rush_own[o] or {}
    # the passers' designed runs, unpriced, are their own: counted with the fixed, never scaled up
    held = fixed | {r[0] for r in rows if r[0] in passers}
    have = sum(r[1] for r in rows if r[0] in held)
    if have >= 0.95:
        f = 0.95 / have
        for r in rows:
            if r[0] in held:
                r[1] *= f
        have = 0.95
    room = 1.0 - have
    rest = [r for r in rows if r[0] not in held]
    s = sum(r[1] for r in rest)
    if s > 0:
        f = room / s
        for r in rest:
            # down when they overfill the room; up to RUN_FILL_GROW times his own share when they leave it short
            r[1] = r[1] * f if f <= 1.0 else min(r[1] * f, max(r[1], RUN_FILL_GROW * own.get(r[0], r[1])))
    # what the ceilings leave goes to the projected backs by their shares, here, so `_normalise` (which moves every
    # back alike) has nothing left to move and no unpriced man creeps past his ceiling round by round
    left = 1.0 - sum(r[1] for r in rows)
    backs = [r for r in rows if r[0] in fixed and r[0] not in passers]
    sb = sum(r[1] for r in backs)
    if left > 1e-9 and sb > 0:
        for r in backs:
            r[1] *= (sb + left) / sb


def _fill(rows: list, fixed: set, total: float, grow: float = 1.0) -> None:
    """The shares of the men the board prices stay as solved; the rest are scaled to fill what is
    left of ``total``: down when they overfill it, and up to ``grow`` times their own sum when they leave it short
    (a receiving room the board prices only part of: the throws the priced men are not projected to catch go to
    the men beside them, never to nobody)."""
    have = sum(r[1] for r in rows if r[0] in fixed)
    rest = sum(r[1] for r in rows if r[0] not in fixed)
    if have >= total * 0.95:
        f = total * 0.95 / have
        for r in rows:
            if r[0] in fixed:
                r[1] *= f
        have = total * 0.95
    room = total - have
    if rest > 0 and (rest > room or total == 1.0 or grow > 1.0):
        f = room / rest
        if total != 1.0 and f > grow:
            f = grow
        for r in rows:
            if r[0] not in fixed:
                r[1] *= f


def _pull_td(match: Match, o: int, row: list, slot: int) -> None:
    """Who scores near the goal line: a player's red-zone weight toward the board's touchdown chance."""
    name = match.players[row[0]][0]
    want = match.td[o].get(name)
    if not want:
        return
    got = match._td_seen.get(row[0]) if hasattr(match, "_td_seen") else None
    if got is None:
        return
    got = max(got, 0.005)
    row[slot] = _clamp(row[slot] * _clamp(float(want) / got, 0.4, 2.5), 0.1, 6.0)


def _td_seen(match: Match, runs: Runs) -> dict:
    out = {}
    for p in range(len(match.players)):
        a1, a2 = runs.lines.get((p, RTD)), runs.lines.get((p, RECTD))
        if a1 is None and a2 is None:
            continue
        n = len(runs)
        hit = 0
        for i in range(n):
            if (a1 is not None and a1[i]) or (a2 is not None and a2[i]):
                hit += 1
        out[p] = hit / n if n else 0.0
    return out


# ---- the median game, and its kin --------------------------------------------------------------

def _key_players(match: Match, runs: Runs) -> list:
    """The lines the median game is matched on: each quarterback's passing yards, each team's lead
    back's rushing yards and its two leading receivers' receiving yards."""
    out = []
    for o in (0, 1):
        out.append((match.qb[o], PY))
        if match.rush[o]:
            lead = max(match.rush[o], key=lambda u: _avg(runs, u[0], RA) or 0.0)
            out.append((lead[0], RY))
        recs = sorted(match.rec[o], key=lambda r: -(_avg(runs, r[0], RECY) or 0.0))[:2]
        out += [(r[0], RECY) for r in recs]
    return [k for k in out if k in runs.lines]


def _spread(xs) -> float:
    m = _mean(xs)
    v = _mean([(x - m) ** 2 for x in xs])
    return max(v ** 0.5, 1.0)


#: THE GAMES SHOWN ARE ONES A BOOK LISTS (2026-12-02; Ethan: "some of the final scores I'm not even able to bet, as in
#: they're locked, as in they probably won't happen"). A tail kind's game was the middle of its tail: the shootout and
#: the defensive battle the middle of the top and bottom tenth of totals, the blowout the middle of the favourite's
#: wins by 17 or more. That middle sits about 1.6 spreads from the median, a one-in-twenty score: on the test games
#: the NBA's 261 and 197 on a 228.5 total, football's 69 and 25 on a 46.5, baseball's 16 and 3 runs on an 8.5, every
#: one past the alternate lines books list (they stop at about a one-in-ten price; the engines' own spreads are the
#: real games': football's totals 13.3 about the line against the 2015-2025 closes' 13.2, the NBA's 20.0 against
#: 19.2 about a rating in 2025-26). A tail kind is now the outer KIND_EDGE of the games (never short of its word's
#: own reach: a goal fest's 8 goals) and its game is the one nearest KIND_SHOW deep: about a spread out, the
#: likeliest game of its kind an alternate line prices at about +450 (`tail_cut`).
KIND_EDGE = 0.20
KIND_SHOW = 0.15
#: A football blowout: the favourite by 17 or more (three scores), however much the edge allows.
BLOWOUT_BY = 17


def tail_cut(xs, up: bool, word=None) -> tuple:
    """A tail kind's ``(edge, show)`` over the games' sorted values ``xs`` (totals, or the favourite's margins): its
    games reach ``edge``, the value whose share of games at it or beyond (``up``: at or above; else at or below) is
    nearest KIND_EDGE, never short of the word's own reach ``word``; its game shown sits nearest ``show``, the value
    furthest past the edge that KIND_SHOW of the games still reach, or the edge itself. A whole goal or run is a big
    step (hockey's 9 goals are a fifth of its games, 10 a tenth): the shown score stays the one a fifth reach."""
    n = len(xs)
    if not n:
        return None, None

    def deep(v):
        return (n - bisect.bisect_left(xs, v)) / n if up else bisect.bisect_right(xs, v) / n
    vals = sorted(set(xs), reverse=not up)
    edge = min(vals, key=lambda v: (abs(deep(v) - KIND_EDGE), deep(v)))
    if word is not None:
        edge = max(edge, word) if up else min(edge, word)
    past = [v for v in vals if (v >= edge if up else v <= edge) and deep(v) >= KIND_SHOW]
    show = (max(past) if up else min(past)) if past else edge
    return edge, show


def aim_pool(runs, members: list, aim: dict) -> list:
    """The games of a tail kind nearest its aimed score (`tail_cut`'s show): the middle the game shown is matched to,
    so its touchdowns and lines go with its score, not with the far end of the tail."""
    if "total" in aim:
        near = sorted(members, key=lambda i: abs(runs.home[i] + runs.away[i] - aim["total"]))
    else:
        near = sorted(members, key=lambda i: abs(runs.home[i] - runs.away[i] - aim["margin"]))
    return near[:max(40, len(near) // 3)]


#: THE TYPICAL GAME ENDS ON A SCORE THE SIMS OFTEN END ON (7 December 2026; Ethan: "the typical score we say we
#: recommended is different from the typical score the sim produces"). Matched on the margin, the total and the way
#: the points came all at once, a typical NFL game drawn could end 20-21 where the middle margin was 3, or a college
#: one 25-32: finals 17 and 2 of 10,000 games ended on, where the commonest ended 91 and 72 times. The typical game is
#: now drawn in two steps. Its final first (`typical_final`): of the finals the favourite's wins end on at least
#: TYPICAL_COMMON as often as their commonest, the one nearest the middle margin and total of every game, so the score
#: said agrees with the sims' own spread and total. (The final the most games end close to was tried too: it said a
#: 13.5-point favourite's typical game was a 7-point win.) Then, of the games ending on it, the one that scores the way
#: the typical game does, as before. Football only: a basketball final is a one-in-a-thousand thing whichever it is,
#: and a hockey or baseball game nearest the middle margin and total already ends on one of the commonest scores.
TYPICAL_COMMON = 0.5
#: EVERY KIND'S GAME ENDS ON A SCORE GAMES END ON (7 December 2026; Ethan: "Specifically nfl I've noticed they are
#: weird final scores that doesn't make sense or would take a lot of random stuff to happen"). The typical game ended
#: on a common final; the upset, the shootout, the low-scoring game, the blowout and the thriller were still each the
#: one game nearest their kind's middle, whatever it ended on. Seven prices of the suite's match showed 11-20, 12-41,
#: 20-41, 14-13 and 32-33 among them: finals the league's 2,575 regular-season games of 2017-2026 ended on once or
#: never (6 of the 42 shown on two or fewer). Each kind's final is now drawn as the typical game's is
#: (`typical_final`): of the finals its games end on at least KIND_COMMON as often as their commonest, the one nearest
#: the kind's own middle; a tail kind's (the shootout's, the low-scoring game's, the blowout's) counted over the games
#: nearest its aimed score (`aim_pool`), so the score shown stays where the page says the kind's games go.
KIND_COMMON = TYPICAL_COMMON


def typical_final(runs, members: list, common: float, mid: tuple, among: list | None = None) -> list:
    """The games of ``members`` (indexes into ``runs``) ending on the typical final (TYPICAL_COMMON): of the finals at
    least ``common`` as common among them as their commonest, the one nearest the middle margin and total (``mid``:
    margin, total and their spreads), the commoner where two are as near. ``among`` (a tail kind's games nearest its
    aim, KIND_COMMON): the finals are counted over those games instead."""
    n_of: dict = {}
    for i in (members if among is None else among):
        k = (runs.away[i], runs.home[i])
        n_of[k] = n_of.get(k, 0) + 1
    if not n_of:
        return members
    mm, mt, sm, st = mid
    cut = common * max(n_of.values())
    best = min((k for k, c in n_of.items() if c >= cut),
               key=lambda k: (round(((k[1] - k[0] - mm) / sm) ** 2 + ((k[1] + k[0] - mt) / st) ** 2, 9), -n_of[k], k))
    return [i for i in members if (runs.away[i], runs.home[i]) == best]


def pick_game(runs: Runs, keys: list, members: list, around: list | None = None, aim: dict | None = None,
              common: float | None = None) -> int | None:
    """Of the games in ``members`` (indexes into ``runs``), the median one: nearest the median margin
    and total, then nearest each key line's median. The medians are taken over ``around`` (default:
    the members themselves) — the typical game is chosen from the games the median's winner wins, but
    matched to the medians of every game played. ``aim`` (a tail kind's, `kinds`): the game nearest its
    ``total`` or home ``margin`` instead, the rest matched to the games nearest it (`aim_pool`). ``common`` (the
    typical game's, TYPICAL_COMMON; every other kind's, KIND_COMMON): drawn from the games ending on the kind's
    typical final (`typical_final`; a tail kind's counted over the games nearest its aim)."""
    if not members:
        return None
    pool = aim_pool(runs, members, aim) if aim else members if around is None else around
    pm = [runs.home[i] - runs.away[i] for i in pool]
    pt = [runs.home[i] + runs.away[i] for i in pool]
    mm, mt = _quantile(sorted(pm), 0.5), _quantile(sorted(pt), 0.5)
    if aim:
        mm, mt = aim.get("margin", mm), aim.get("total", mt)
    sm, stt = _spread(pm), _spread(pt)
    if common:
        members = typical_final(runs, members, common, (mm, mt, sm, stt), among=pool if aim else None)
    marg = [runs.home[i] - runs.away[i] for i in members]
    tot = [runs.home[i] + runs.away[i] for i in members]
    # AND THE WAY THE POINTS CAME (2026-12-01): matched on margin and total alone, the first typical
    # game drawn was 26-19 on eight field goals. Each team's touchdowns are matched to their median
    # too, so the typical game scores the way the typical game does; and (2026-12-03, a typical game of
    # five touchdowns and five field goals) each team's field goals made.
    tdm = []
    for counts in (runs.tds, runs.fgs):
        if len(counts[0]) == len(runs):
            for o in (0, 1):
                vals = [counts[o][i] for i in pool]
                tdm.append((counts[o], _quantile(sorted(vals), 0.5), max(_spread(vals) * 0.6, 0.6)))
    cols = []
    for k in keys:
        arr = runs.lines[k]
        vals = [arr[i] for i in pool]
        cols.append((arr, _quantile(sorted(vals), 0.5), _spread(vals)))
    best, best_d = None, None
    for j, i in enumerate(members):
        dd = ((marg[j] - mm) / sm) ** 2 + ((tot[j] - mt) / stt) ** 2
        for arr, med, sd in tdm:
            dd += ((arr[i] - med) / sd) ** 2
        if best_d is not None and dd > best_d:
            continue
        if cols:
            dd += 0.35 * sum(((arr[i] - med) / sd) ** 2 for arr, med, sd in cols) / len(cols)
        if best_d is None or dd < best_d:
            best, best_d = i, dd
    return best


#: EACH KIND'S OWN AVERAGE (2026-12-03; Ethan, with a screenshot of an NBA Sim Game's upset: "If we should be using
#: the average outcome of each of theses sims for each one or just 1 of 10,000 for all of them like it is already").
#: Both: a game played out to watch is one game (an average has no plays), and each kind's game is already the middle
#: of its own games (`pick_game`); beside it each kind now carries those games' average — how many there were, each
#: side's points, each player's lines — so the page says how that kind of game goes (`kind_average`). The typical
#: game's is every game's. A line averaging under KIND_AVG_MIN over every game is left out (a man who barely plays
#: moves nothing).
KIND_AVG_MIN = 0.3


def kind_avg_keys(runs, wanted) -> list:
    """The ``(player, stat, name)`` lines of ``wanted`` the runs keep and that average KIND_AVG_MIN or more over every
    game: the lines a kind's average is read for (`kind_average`)."""
    total = len(runs)
    out = []
    for p, s, name in wanted:
        arr = runs.lines.get((p, s))
        if arr is not None and total and sum(arr) >= KIND_AVG_MIN * total:
            out.append((p, s, name))
    return out


def kind_average(runs, members, keys) -> dict:
    """``{"n", "away", "home", "lines": {player: {stat: average}}}`` over the games in ``members`` (indexes into
    ``runs``): how many, each side's points and each line of ``keys`` (`kind_avg_keys`), to one decimal."""
    n = len(members)
    if not n:
        return {}
    out = {"n": n, "away": round(sum(map(runs.away.__getitem__, members)) / n, 1),
           "home": round(sum(map(runs.home.__getitem__, members)) / n, 1)}
    lines: dict = {}
    for p, s, name in keys:
        arr = runs.lines[(p, s)]
        lines.setdefault(str(p), {})[name] = round(sum(map(arr.__getitem__, members)) / n, 1)
    out["lines"] = lines
    return out


def tail_kinds(runs, fav: int, fest_word=None, low_word=None, blow_word=None) -> dict:
    """The three tail kinds every engine shares, by `tail_cut`: ``{"fest": .., "low": .., "blow": ..}``, each
    ``(indexes, aim)`` — the high and low totals and the favourite's big wins, ``aim`` the kind's own ``cut`` (its
    edge, said on the page) and the score its game shown sits nearest (``total``, or the home ``margin``)."""
    n = len(runs)
    idx = range(n)
    sgn = 1 if fav else -1
    tots = sorted(runs.home[i] + runs.away[i] for i in idx)
    fms = sorted((runs.home[i] - runs.away[i]) * sgn for i in idx)
    hi, hi_show = tail_cut(tots, True, fest_word)
    lo, lo_show = tail_cut(tots, False, low_word)
    big, big_show = tail_cut(fms, True, blow_word)
    if hi is None:
        return {"fest": ([], None), "low": ([], None), "blow": ([], None)}
    big = max(big, 1)
    return {"fest": ([i for i in idx if runs.home[i] + runs.away[i] >= hi], {"cut": hi, "total": hi_show}),
            "low": ([i for i in idx if runs.home[i] + runs.away[i] <= lo], {"cut": lo, "total": lo_show}),
            "blow": ([i for i in idx if (runs.home[i] - runs.away[i]) * sgn >= big],
                     {"cut": big, "margin": max(big_show, big) * sgn})}


#: A final "close" to a score shown, both sides within this many of it, a league (the record's final score tracker
#: grades by it: engine/simrecord.score_track): a field goal in football, a basket and a half in basketball, a goal or
#: a run.
SCORE_CLOSE = {"nfl": 3, "cfb": 3, "nba": 5, "cbb": 4, "wnba": 4, "nhl": 1, "mlb": 1}


def score_odds(away, home, shown: dict, league: str) -> dict:
    """THE SIMS' OWN ODDS ON EVERY SCORE THEY SHOW (7 December 2026; Ethan, of the final score tracker: "these are
    not making much sense"). ``{kind: [exact, close]}``: of every game played (``away``, ``home``: each one's points),
    the share ending on each shown game's score (``shown``: ``{kind: [away, home]}``) and the share with both sides
    within the league's SCORE_CLOSE of it. What the record's counts should come to if the sims are right: an exact
    NFL final is about a one-in-a-hundred thing even for the likeliest score, so "0 of 13" can be the sims being
    right."""
    n = len(away)
    w = SCORE_CLOSE.get(league, 3)
    out = {}
    if not n:
        return out
    for kind, (a, h) in sorted(shown.items()):
        ex = cl = 0
        for x, y in zip(away, home):
            dx, dy = abs(x - a), abs(y - h)
            if dx <= w and dy <= w:
                cl += 1
                if not dx and not dy:
                    ex += 1
        out[kind] = [round(ex / n, 4), round(cl / n, 4)]
    return out


def score_expect(away, home, shown: dict, league: str) -> dict:
    """WHAT THE TRACKER'S OTHER TILES SHOULD COME TO (7 December 2026; Ethan, of the tracker: "these are not making
    much sense"). Of every game played: ``any``, the share ending on one of the scores shown and the share with both
    sides within SCORE_CLOSE of one of them (counted game by game: two shown scores a point apart are close to the
    same finals, so their odds do not add), and ``miss``, the typical game's average miss on a side's score (the
    tile "average miss on a team's score": a side's points swing about the typical score as a real side's swing
    about any forecast). Empty without games or scores shown; ``miss`` only beside a typical game."""
    n = len(away)
    pts = sorted({(int(a), int(h)) for a, h in (shown or {}).values()})
    if not n or not pts:
        return {}
    w = SCORE_CLOSE.get(league, 3)
    ex = cl = 0
    for x, y in zip(away, home):
        hit = near = False
        for a, h in pts:
            dx, dy = abs(x - a), abs(y - h)
            if dx <= w and dy <= w:
                near = True
                if not dx and not dy:
                    hit = True
                    break
        ex += hit
        cl += near
    out = {"any": [round(ex / n, 4), round(cl / n, 4)]}
    t = shown.get("typical")
    if t:
        ta, th = int(t[0]), int(t[1])
        out["miss"] = round(sum(abs(x - ta) + abs(y - th) for x, y in zip(away, home)) / (2 * n), 2)
    return out


def shown_scores(replays: dict) -> dict:
    """Each game a page plays and its final, ``{kind: [away, home]}`` (the typical game's is THE typical score: the
    list's card, the game's page and the record all say that one)."""
    out = {}
    for kind, g in (replays or {}).items():
        try:
            out[kind] = [int(g["away"]), int(g["home"])]
        except (KeyError, TypeError, ValueError):
            continue
    return out


def kinds(runs: Runs, fav: int) -> dict:
    """The games each replay is chosen from: ``{kind: (indexes, share, aim)}``. ``fav`` is 1 when the home
    team is the simulation's favourite (the side the median margin falls on); ``aim`` is a tail kind's (the
    shootout's, the defensive battle's, the blowout's: `tail_kinds`), None for the rest."""
    n = len(runs)
    idx = range(n)
    fav_wins = [i for i in idx if (runs.home[i] > runs.away[i]) == bool(fav) and runs.home[i] != runs.away[i]]
    dog_wins = [i for i in idx if (runs.home[i] < runs.away[i]) == bool(fav) and runs.home[i] != runs.away[i]]
    share = (lambda xs: len(xs) / n if n else 0.0)
    tails = tail_kinds(runs, fav, blow_word=BLOWOUT_BY)
    close = [i for i in idx if abs(runs.home[i] - runs.away[i]) <= 3 or runs.ot[i]]
    out = {"typical": (fav_wins, share(fav_wins), None), "upset": (dog_wins, share(dog_wins), None)}
    for kind, tail in (("shootout", "fest"), ("defense", "low"), ("blowout", "blow")):
        members, aim = tails[tail]
        out[kind] = (members, share(members), aim)
    out["thriller"] = (close, share(close), None)
    return out


# ---- win probability ---------------------------------------------------------------------------

def _ep(yl: int, down: int, dist: int) -> float:
    """A possession's expected points from its spot and down (a plain fit to the league's curve)."""
    ep = -1.0 + 0.062 * yl
    if down == 2:
        ep -= 0.3 + 0.03 * max(0, dist - 5)
    elif down == 3:
        ep -= 0.8 + 0.06 * dist
    elif down == 4:
        ep -= 1.3
    return max(ep, -2.0)


def win_prob(q: int, clock: int, home: int, away: int, pos: int, yl: int, down: int, dist: int,
             mu: float, sd: float, kick_by: int = -1) -> float:
    """The home team's chance after a play: the score, the ball, and the rest of the game at the
    simulation's own margin and spread, shrinking with the clock."""
    m = home - away
    if q <= 4:
        left = (4 - q) * 900 + clock
        if left <= 0:
            return 1.0 if m > 0 else 0.0 if m < 0 else 0.5
        frac = left / 3600.0
        s = sd * frac ** 0.5 + 1.5
    else:
        if clock <= 0:
            return 1.0 if m > 0 else 0.0 if m < 0 else 0.5
        frac = 0.0
        s = 4.0
    if kick_by >= 0:
        ep = -0.6 if kick_by == 1 else 0.6
    else:
        e = _ep(yl, down, dist)
        ep = e if pos == 1 else -e
    return _clamp(_phi((m + ep + mu * frac) / s), 0.001, 0.999)


def _pick(rand, cands: list, *slots: int, skip: int = -1) -> int:
    """A defender drawn in proportion to the first of ``slots`` any of them has (the next when none has it)."""
    for k in slots:
        tot = sum(c[k] for c in cands if c[0] != skip)
        if tot > 0:
            x = rand() * tot
            for c in cands:
                if c[0] == skip:
                    continue
                x -= c[k]
                if x <= 0:
                    return c[0]
            return next(c[0] for c in reversed(cands) if c[0] != skip)
    return -1


_NAME_SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b")


def _name_key(name: str) -> str:
    """A player's name for matching across sources: lower case, letters only, no Jr. or III."""
    s = re.sub(r"[^a-z ]", "", str(name or "").lower().replace("-", " "))
    return " ".join(_NAME_SUFFIX.sub("", s).split())


def credit_defense(match: Match, plays: list, rand) -> dict:
    """Who made each stop, sack, interception and breakup in a replayed game, the kick cover's stops too: two
    fields on each play (T1, T2) and the defenders' box lines, ``{player index: DEF_STATS}``. Drawn after the game
    is played, from each defender's own share of his team's tackles, sacks, interceptions and passes defended
    (engine/simgameboard.defenders), so the game itself is the same with or without them."""
    TK, SK, IN, PD, QH = 1, 2, 3, 4, 5
    box: dict = {}

    def add(i: int, *stats: str) -> None:
        line = box.setdefault(i, [0] * len(DEF_STATS))
        for st_ in stats:
            line[DEF_STATS.index(st_)] += 1

    # WHO'S GUARDING WHO: the corner on a throw, drawn from the thirds its receiver is thrown to (match.cover)
    keys: list = [{}, {}]
    for side in (0, 1):
        for c in match.defense[side]:
            keys[side][_name_key(match.players[c[0]][0])] = c[0]

    def corner(o: int, b: int) -> int:
        picks = match.cover[o].get(b) if o in (0, 1) else None
        if not picks:
            return -1
        x, name = rand(), picks[-1][0]
        for nm, _sp, wt in picks:
            x -= wt
            if x <= 0:
                name = nm
                break
        k = _name_key(name)
        i = keys[1 - o].get(k)
        if i is None:
            # the depth chart and the logs spell him differently: his last name, when one defender has it
            hits = [v for kk, v in keys[1 - o].items() if k and kk.split(" ")[-1] == k.split(" ")[-1]]
            i = hits[0] if len(hits) == 1 else -1
        return i

    for r in plays:
        t1 = t2 = -1
        kind, fl, o = r[7], r[11], r[3]
        cands = match.defense[1 - o] if o in (0, 1) else []
        cover = match.defense[o] if o in (0, 1) else []
        if kind in (KICKOFF, PUNT) and fl & F_RET and not fl & F_TD:
            # the kicking side's cover stops the return (o kicked)
            if cover and rand() < COVER_TACKLE:
                t1 = _pick(rand, cover, TK)
                if rand() < SHARED_KICK and len(cover) > 1:
                    t2 = _pick(rand, cover, TK, skip=t1)
                    add(t1, "ast")
                    add(t2, "ast")
                else:
                    add(t1, "solo")
        elif cands:
            if kind in (RUN, PASS) and not fl & F_TD and r[9] >= 0:
                cb = corner(o, r[10]) if kind == PASS else -1
                t1 = cb if cb >= 0 and rand() < CB_TACKLE else _pick(rand, cands, TK)
                if rand() < (SHARED_RUN if kind == RUN else SHARED_CATCH) and len(cands) > 1:
                    t2 = _pick(rand, cands, TK, skip=t1)
                    add(t1, "ast")
                    add(t2, "ast")
                else:
                    add(t1, "solo")
                if kind == RUN and r[8] < 0:
                    add(t1, "tfl")
                if fl & F_FUM:
                    add(t1, "ff")
            elif kind == SACKED:
                t1 = _pick(rand, cands, SK, QH, TK)
                add(t1, "sacks", "solo", "tfl", "qb_hits")
                if fl & F_FUM:
                    add(t1, "ff")
            elif kind == INTERCEPTED:
                cb = corner(o, r[10])
                t1 = cb if cb >= 0 and rand() < CB_INT else _pick(rand, cands, IN, PD, TK)
                add(t1, "int")
                if fl & F_DEF:
                    add(t1, "td")
            elif kind == INC:
                if rand() < PD_SHARE:
                    cb = corner(o, r[10])
                    t1 = cb if cb >= 0 and rand() < CB_PD else _pick(rand, cands, PD, IN, TK)
                    add(t1, "pd")
                if rand() < HIT_SHARE:
                    t2 = _pick(rand, cands, QH, SK, TK)
                    add(t2, "qb_hits")
        r.extend([t1, t2])
    return box


def replay(match: Match, base: int, i: int, mu: float, sd: float) -> dict:
    """Game ``i`` again, every play recorded, with the home team's chance after each."""
    M = match.pack()
    st = [0] * (len(match.players) * NS)
    rec: list = []
    rx: list = []
    a, h, ot, first = play(_rng_for(base, i).random, M, st, rec, rx)
    plays = [r for r in rec]
    dbox = credit_defense(match, plays, random.Random(base * 7919 + i).random)
    # each throw's route and air yards, in the order the throws were made (one a pass, incompletion or pick)
    throws = iter(rx)
    for r in plays:
        r.extend(next(throws, (-1, 0)) if r[7] in (PASS, INC, INTERCEPTED) else (-1, 0))
    # A TIMEOUT OR A MARK IS NOT A STATE OF THE GAME: its row holds the caller and no spot. A play's
    # chance reads the next real snap past them, and the row itself keeps the chance before it.
    real = [j for j, r in enumerate(plays) if r[7] not in (TIMEOUT, MARK)]
    nxt_real = {}
    for a_, b_ in zip(real, real[1:]):
        nxt_real[a_] = b_
    prev_w = None
    for j, r in enumerate(plays):
        sh, sa = r[12], r[13]
        if r[7] in (TIMEOUT, MARK) and not (r[7] == MARK and r[8] == M_FINAL):
            r[14] = prev_w if prev_w is not None else None
            continue
        nxt = plays[nxt_real[j]] if j in nxt_real else None
        if nxt is None or r[7] == MARK and r[8] == M_FINAL:
            w = 1.0 if sh > sa else 0.0 if sh < sa else 0.5
        elif nxt[7] in (EXTRA_POINT, TWO_POINT, KICKOFF):
            w = win_prob(r[0], r[2], sh, sa, 0, 0, 0, 0, mu, sd, kick_by=(nxt[3] if nxt[7] != KICKOFF else nxt[3]))
        else:
            w = win_prob(nxt[0], nxt[1], sh, sa, nxt[3], nxt[6], max(1, nxt[4]), max(1, nxt[5]), mu, sd)
        r[14] = prev_w = int(round(w * 1000))
    for r in plays:
        if r[14] is None:
            r[14] = prev_w if prev_w is not None else 500
    box = {}
    for p in range(len(match.players)):
        line = st[p * NS:(p + 1) * NS]
        if any(line):
            box[p] = line
    return {"seed": i, "away": a, "home": h, "ot": bool(ot), "first": first, "plays": plays,
            "box": {str(p): v for p, v in box.items()}, "dbox": {str(p): v for p, v in dbox.items()}}


# ---- one match, start to finish ----------------------------------------------------------------

#: A board market as the lines a game keeps: the sum of these stats.
PROP_STATS = {"pass_yds": (PY,), "pass_att": (PA,), "pass_cmp": (PC,), "pass_td": (PTD,), "pass_int": (PINT,),
              "receptions": (REC,), "rec_yds": (RECY,), "rush_att": (RA,), "rush_yds": (RY,),
              "rush_rec_yds": (RY, RECY), "pass_rush_yds": (PY, RY), "anytime_td": (RTD, RECTD)}


_SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def name_key(name) -> str:
    """A pick's player matched to the game's own (simgameboard._norm's rule): lower case, letters and
    digits, a trailing Jr./III dropped, so the board's "Kenneth Walker III" finds the logs' "Kenneth
    Walker" and "A.J. Brown" finds "AJ Brown"."""
    words = re.sub(r"[^a-z0-9 ]", "", str(name or "").lower().replace(".", " ")).split()
    while len(words) > 1 and words[-1] in _SUFFIX:
        words.pop()
    return "".join(words)


def _player(match: Match, name, sides):
    """The game's own index for a pick's player: his name as given, else as `name_key` reads it."""
    p = next((match.index[(o, name)] for o in sides if (o, name) in match.index), None)
    if p is not None:
        return p
    keyed = getattr(match, "_by_key", None)
    if keyed is None:
        keyed = {}
        for (o, n), i in match.index.items():
            keyed.setdefault((o, name_key(n)), i)
        match._by_key = keyed
    k = name_key(name)
    return next((keyed[(o, k)] for o in sides if (o, k) in keyed), None)


def leg_outcomes(match: Match, runs: Runs, leg: dict):
    """Each game played, its verdict on one pick or parlay leg (``{player, team, market, side, line}``):
    1 where it came in, 0 where it missed, 2 where it pushed. None where the game does not play the
    leg's player or market."""
    stats = PROP_STATS.get(str(leg.get("market") or ""))
    if not stats:
        return None
    sides = [0, 1] if leg.get("team") not in match.codes else [match.codes.index(leg.get("team"))]
    p = _player(match, leg.get("player"), sides)
    if p is None:
        return None
    arrs = [a for a in (runs.lines.get((p, s)) for s in stats) if a is not None]
    if not arrs:
        return None
    try:
        line = float(leg.get("line")) if leg.get("line") is not None else 0.5
    except (TypeError, ValueError):
        return None
    under = str(leg.get("side") or "over").lower() in ("under", "no")
    td = leg.get("market") == "anytime_td"
    vals = arrs[0] if len(arrs) == 1 else [sum(v) for v in zip(*arrs)]
    out = bytearray(len(runs))
    for i, v in enumerate(vals):
        if td:
            v = 1 if v > 0 else 0
        out[i] = 2 if v == line else 1 if (v < line if under else v > line) else 0
    return out


def prop_shares(match: Match, runs: Runs, props) -> list:
    """How often each of the board's picks on this game came in across the games played: ``props`` is
    ``[{player, team, market, side, line, ...}]``; each comes back with ``hit`` and ``push`` (shares of
    the games) beside what it carried. A pick whose player or market the game does not play is left
    out. Counted, never priced: the page sets them beside the board's own chance."""
    out = []
    n = len(runs)
    if not n:
        return out
    for pr in props or []:
        res = leg_outcomes(match, runs, pr)
        if res is None:
            continue
        out.append({**{k: pr.get(k) for k in ("player", "team", "market", "side", "line", "hit_prob", "kind", "odds")
                       if pr.get(k) is not None},
                    "hit": round(res.count(1) / n, 4), "push": round(res.count(2) / n, 4),
                    # how it loses: its likeliest losing scripts among the same games (engine/losepaths)
                    **LP.paths(res, getattr(runs, "scripts", None))})
    return out


#: A posted ticket's leg as the page reads it.
PARLAY_LEG_KEYS = ("player", "team", "market", "side", "line", "p")


def parlay_shares(match: Match, runs: Runs, tickets) -> list:
    """How often each of the game's posted parlays came in across the games played: every leg in the same
    game, a pushed leg dropping out as a book settles it (a ticket whose every leg pushed is no result,
    ``void``). Beside it ``apart``, the legs' own shares multiplied: the same legs as if one said nothing
    of another, so the page can show what playing them in one game does to the chance. ``tickets`` is
    ``[{kind, n, joint, legs: [{player, team, market, side, line, p}]}]`` (simgameboard.game_parlays); a
    ticket with a leg the game does not play is left out. Counted, never priced."""
    out = []
    n = len(runs)
    if not n:
        return out
    for t in tickets or []:
        legs = [l for l in (t.get("legs") or []) if isinstance(l, dict)] if isinstance(t, dict) else []
        if len(legs) < 2:
            continue
        res = [leg_outcomes(match, runs, l) for l in legs]
        if any(r is None for r in res):
            continue
        won = void = 0
        for got in zip(*res):
            if 0 in got:
                continue
            if 1 in got:
                won += 1
            else:
                void += 1
        apart = 1.0
        for r in res:
            apart *= r.count(1) / n
        out.append({"kind": t.get("kind"), "n": t.get("n"), "joint": t.get("joint"),
                    "legs": [{k: l.get(k) for k in PARLAY_LEG_KEYS if l.get(k) is not None} for l in legs],
                    "hit": round(won / n, 4), "void": round(void / n, 4), "apart": round(apart, 4)})
    return out


# ---- the page's parlay builder ---------------------------------------------------------------------------------------
#: BUILD YOUR OWN PARLAY (2026-12-02). Every priced prop on the game as the games played it, so the Sim Game page can
#: count any legs a reader picks across every one of them: a bit a game for the over and one for a push.
_BIT_TABLES: dict = {}


def bits(out, want: int) -> str | None:
    """A bit a game played, set where ``out`` (a verdict a game: 1 in, 0 missed, 2 pushed) is ``want``, the first
    game the lowest bit of the first byte, in base64; None when no game is."""
    n = len(out)
    if not n:
        return None
    tbl = _BIT_TABLES.get(want)
    if tbl is None:
        tbl = _BIT_TABLES.setdefault(want, bytes(49 if i == want else 48 for i in range(256)))
    flags = bytes(out).translate(tbl)                     # b"0"/b"1" a game
    if 49 not in flags:
        return None
    v = int(flags[::-1].decode("ascii"), 2)               # game i is bit i
    return base64.b64encode(v.to_bytes((n + 7) // 8, "little")).decode("ascii")


def leg_bits(outcomes_of, legs) -> list:
    """Each priced prop on the game as the games played it, for the page's parlay builder: ``[player, team, market,
    line, over, push]``, ``over`` the games in which it went over (a scorer's: he scored) and ``push`` the games it
    pushed, each `bits` (None: no game). ``outcomes_of(leg)`` is the engine's own leg_outcomes; a prop whose player
    or market the game does not play is left out. Counted, never priced: the side is the reader's to pick."""
    out = []
    for leg in legs or []:
        if not isinstance(leg, dict):
            continue
        res = outcomes_of({**leg, "side": "over"})
        if res is None:
            continue
        out.append([leg.get("player"), leg.get("team"), leg.get("market"), leg.get("line"), bits(res, 1),
                    bits(res, 2)])
    return out


class ShownLines:
    """WATCH IT COME IN (2026-12-02): a Runs stand-in holding only the shown games' own lines, kept before
    simfit.widen stretches the rest (``seeds``: each shown game's index among those played). An engine's
    leg_outcomes reads nothing of a Runs but ``lines`` and its length, so it reads these as it reads the 10,000."""

    def __init__(self, lines: dict, seeds):
        self.seeds = sorted({int(i) for i in seeds})
        self.lines = {k: [arr[i] for i in self.seeds] for k, arr in lines.items()}

    def __len__(self) -> int:
        return len(self.seeds)


def mark_shown(out: dict, shown, outcomes_of, legs) -> int:
    """Each shown game's own verdict on every prop the page's builder lists, kept on its replay as ``legs``: a
    character a prop in ``out["legs"]``'s order, "1" over (a scorer: he scored), "0" under, "2" a push.
    ``outcomes_of(leg)`` is the engine's leg_outcomes over a ShownLines (``shown``). The builder counts the 10,000
    games off bits read after the learned ranges stretch each player's lines; a shown game is played as it was, so
    whether a slip came in during it is read here, never off the bits. Returns the replays marked: none when a row
    would not line up with ``out["legs"]``."""
    if shown is None or not len(shown):
        return 0
    rows: list = [[] for _ in shown.seeds]
    for leg in legs or []:
        if not isinstance(leg, dict):
            continue
        res = outcomes_of({**leg, "side": "over"})
        if res is None:
            continue
        for j, row in enumerate(rows):
            row.append("012"[res[j]] if res[j] in (0, 1, 2) else "0")
    if any(len(row) != len(out.get("legs") or []) for row in rows):
        return 0
    at = {seed: j for j, seed in enumerate(shown.seeds)}
    marked = 0
    for g in (out.get("replays") or {}).values():
        j = at.get(g.get("seed")) if isinstance(g, dict) else None
        if j is not None:
            g["legs"] = "".join(rows[j])
            marked += 1
    return marked


def _line_of(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def game_leg_bits(away_pts, home_pts, home: str, spread=None, total=None) -> list:
    """THE GAME'S OWN LINES AS LEGS (2026-12-02), for the page's parlay builder beside the props: counted off the same
    games, so a side or a total rides with a player's line as the games really went. Rows as `leg_bits`' (``["",
    team, market, line, a bit a game in, a bit a game pushed]``): the home side to win (a tie pushes, as a book settles
    a two-way moneyline), the home side to cover ``spread`` (the board's line, the home side's number) and the total's
    over; the builder's other side of each is the away side or the under. A line the game was not given is left out,
    and every line where no game was played. Counted, never priced."""
    n = len(home_pts)
    if not n or len(away_pts) != n:
        return []
    marg = [home_pts[i] - away_pts[i] for i in range(n)]
    win = bytearray(1 if m > 0 else 2 if m == 0 else 0 for m in marg)
    out = [["", home, "moneyline", 0, bits(win, 1), bits(win, 2)]]
    sp = _line_of(spread)
    if sp is not None:
        cover = bytearray(1 if m + sp > 0 else 2 if m + sp == 0 else 0 for m in marg)
        out.append(["", home, "spread", sp, bits(cover, 1), bits(cover, 2)])
    tt = _line_of(total)
    if tt is not None:
        over = bytearray(1 if s > tt else 2 if s == tt else 0 for s in (home_pts[i] + away_pts[i] for i in range(n)))
        out.append(["", "", "total", tt, bits(over, 1), bits(over, 2)])
    return out


#: THE PAIRS THE BUILDER OFFERS FIRST: two legs of different players, each in at least PAIR_MIN_SHARE of the games,
#: together at least PAIR_MIN_LIFT times as often as their shares multiplied; the most games gained first, a leg in
#: at most two of the PAIR_TOP.
PAIR_MIN_SHARE = 0.35
PAIR_MIN_LIFT = 1.15
PAIR_TOP = 6


def _ones(x: int) -> int:
    return x.bit_count() if hasattr(x, "bit_count") else bin(x).count("1")


def _books_refuse(ma, sa, mb, sb) -> bool:
    """Two of the builder's legs (market, side: 0 over, 1 under) no book takes on one ticket (parlays.books_refuse)."""
    from .parlays import books_refuse
    word = lambda s: "under" if s else "over"  # noqa: E731
    return books_refuse({"market": ma, "side": word(sa)}, {"market": mb, "side": word(sb)})


def leg_pairs(rows: list, n: int, top: int = PAIR_TOP) -> list:
    """The two-leg pairs on the game that came in together most beyond their shares multiplied, for the builder's
    first list: ``[[i, side, j, side, together, apart]]``, ``i`` and ``j`` indexing `leg_bits`' rows, a side 0 for the
    over and 1 for the under. Counted, never priced."""
    if not rows or not n:
        return []
    full = (1 << n) - 1
    items = []
    for i, row in enumerate(rows):
        over = int.from_bytes(base64.b64decode(row[4]), "little") if row[4] else 0
        push = int.from_bytes(base64.b64decode(row[5]), "little") if row[5] else 0
        for side, hits in ((0, over & full), (1, full & ~(over | push))):
            share = _ones(hits) / n
            if share >= PAIR_MIN_SHARE:
                items.append((i, side, hits, share))
    found = []
    for a in range(len(items)):
        i, si, hi, pi = items[a]
        for b in range(a + 1, len(items)):
            j, sj, hj, pj = items[b]
            if rows[i][0] == rows[j][0]:
                continue                                  # one player's own props: another stat of the same game
            if _books_refuse(rows[i][2], si, rows[j][2], sj):
                continue                                  # a steals under beside a blocks under: no book takes it
            together, apart = _ones(hi & hj) / n, pi * pj
            if together >= apart * PAIR_MIN_LIFT:
                found.append((together - apart, i, si, j, sj, together, apart))
    out, used = [], {}
    for _gain, i, si, j, sj, together, apart in sorted(found, key=lambda x: -x[0]):
        if used.get((i, si), 0) >= 2 or used.get((j, sj), 0) >= 2:
            continue
        used[(i, si)] = used.get((i, si), 0) + 1
        used[(j, sj)] = used.get((j, sj), 0) + 1
        out.append([i, si, j, sj, round(together, 4), round(apart, 4)])
        if len(out) >= top:
            break
    return out


def pair_legs(rows: list, pairs: list) -> list:
    """The builder's pairs with their legs spelled out, for the record to grade (engine/simrecord): ``[{"a": leg,
    "b": leg, "together", "apart"}]``, each leg ``{player, team, market, line, side}``."""
    out = []
    for p in pairs or []:
        try:
            i, si, j, sj, together, apart = p
            a, b = rows[i], rows[j]
        except (TypeError, ValueError, IndexError):
            continue
        leg = lambda r, side: {"player": r[0], "team": r[1], "market": r[2], "line": r[3],  # noqa: E731
                               "side": "under" if side else "over"}
        out.append({"a": leg(a, si), "b": leg(b, sj), "together": together, "apart": apart})
    return out


def run(inputs: dict, trials: int = TRIALS, date: str = "", k_rec: float | None = None, k_rush: float = RUN_K,
        cal_rounds: int = CAL_ROUNDS, cal_trials: int = CAL_TRIALS, props=None, parlays=None,
        fit=None, legs=None) -> dict:
    """Calibrate, play ``trials`` games, pick the median game and its kin, and replay them: the
    payload one game page reads (see `payload`). ``props``: the board's picks on this game, each
    counted across the games played (`prop_shares`); ``parlays``: its posted tickets, the same
    (`parlay_shares`); ``legs``: every priced prop on it, as the games played it (`leg_bits`)."""
    t0 = time.monotonic()
    match = Match(inputs, k_rec, k_rush)
    base = base_seed(match.home, match.away, date)
    match._td_seen = {}
    notes = []
    # each round more games than the last: the first rounds move far, the last measures closely
    for rnd in range(cal_rounds):
        part = CAL_SHAPE[rnd] if rnd < len(CAL_SHAPE) else CAL_SHAPE[-1]
        notes += calibrate(match, base, rounds=1, trials=max(100, int(cal_trials * part)), first=rnd)
    t1 = time.monotonic()
    runs = simulate(match, trials, base)
    t2 = time.monotonic()
    out = payload(match, runs, base, fit)
    out["fit"] = dict(fit or {})
    # each game's script (who leads at the half by how much, over or under the total), for how each pick loses
    runs.scripts = LP.label(runs.away, runs.home, runs.h1, match.codes, LEAD_BIG, "at the half", inputs.get("total"))
    out["script"] = LP.likeliest(runs.scripts)
    out["props"] = prop_shares(match, runs, props)
    out["parlays"] = parlay_shares(match, runs, parlays)
    out["legs"] = leg_bits(lambda leg: leg_outcomes(match, runs, leg), legs)
    # the one-story tickets (the audit's 5.7): kept and graded in shadow, never on the page (simgame_build drops
    # them from the page file; engine/losepaths.story)
    out["story"] = LP.story(lambda leg: leg_outcomes(match, runs, leg), runs.scripts, legs)
    shown = getattr(runs, "shown", None)
    mark_shown(out, shown, lambda leg: leg_outcomes(match, shown, leg), legs)
    out["pairs"] = leg_pairs(out["legs"], len(runs))
    out["game_legs"] = game_leg_bits(runs.away, runs.home, match.home, inputs.get("spread"), inputs.get("total"))
    out["calibration"] = notes
    out["seconds"] = {"calibrate": round(t1 - t0, 2), "play": round(t2 - t1, 2),
                      "replay": round(time.monotonic() - t2, 2)}
    return out


def payload(match: Match, runs: Runs, base: int, fit=None) -> dict:
    n = len(runs)
    marg = [runs.home[i] - runs.away[i] for i in range(n)]
    tot = [runs.home[i] + runs.away[i] for i in range(n)]
    mu, sd = _mean(marg), _spread(marg)
    hw = sum(1 for m in marg if m > 0)
    ties = sum(1 for m in marg if m == 0)
    p_home = (hw + 0.5 * ties) / n if n else 0.5
    # the win-probability curve starts at the simulation's own chance: its margin is set so that,
    # before the opening kick, the normal curve reads exactly the share of games the home team won
    s0 = sd + 1.5
    mu_wp = s0 * _probit(_clamp(p_home, 0.002, 0.998))
    med_margin = _quantile(sorted(marg), 0.5)
    fav = 1 if med_margin > 0 or (med_margin == 0 and p_home >= 0.5) else 0
    keys = _key_players(match, runs)
    groups = kinds(runs, fav)
    match.seat_defense()
    replays = {}
    every = list(range(n))
    avg_keys = kind_avg_keys(runs, [(p, s, STAT_NAMES[s]) for p in range(len(match.players))
                                    for s in (PY, RY, RECY, REC)])
    for kind_name, (members, share, aim) in groups.items():
        if kind_name != "typical" and (share < 0.02 or len(members) < 40):
            continue
        i = pick_game(runs, keys, members, around=every if kind_name == "typical" else None, aim=aim,
                      common=TYPICAL_COMMON if kind_name == "typical" else KIND_COMMON)
        if i is None:
            continue
        g = replay(match, base, i, mu_wp, sd)
        g["share"] = round(share, 4)
        if aim:
            g["cut"] = aim["cut"]
        g["avg"] = kind_average(runs, every if kind_name == "typical" else members, avg_keys)
        replays[kind_name] = g
    # what every game said, counted
    cover = sum(1 for m in marg if m + match.spread > 0)
    push = sum(1 for m in marg if m + match.spread == 0)
    over = sum(1 for t in tot if t > match.total)
    finals: dict = {}
    for i in range(n):
        k = (runs.away[i], runs.home[i])
        finals[k] = finals.get(k, 0) + 1
    common = sorted(finals.items(), key=lambda kv: -kv[1])[:8]
    margin_hist = [0] * 61
    for m in marg:
        margin_hist[_clamp(m, -30, 30) + 30] += 1
    total_hist: dict = {}
    for t in tot:
        b = min(t // 3 * 3, 90)
        total_hist[b] = total_hist.get(b, 0) + 1
    # THE LEARNED RANGES (engine/simfit, 2026-12-02): each player's lines of a stat the record has fitted stretched
    # about their own median, after the games shown are picked and replayed, before his range and the props and
    # parlays counted on him are read
    # WATCH IT COME IN (2026-12-02): the shown games' own lines, kept before the stretch (mark_shown)
    runs.shown = ShownLines(runs.lines, [g["seed"] for g in replays.values()])
    SFIT.widen(runs.lines, STAT_NAMES, fit)
    players = []
    for p, (name, side, position) in enumerate(match.players):
        lines = {}
        for s in TRACK:
            arr = runs.lines.get((p, s))
            if arr is None or not any(arr):
                continue
            xs = sorted(arr)
            lines[STAT_NAMES[s]] = {"mean": round(_mean(arr), 2), "p10": _quantile(xs, 0.1),
                                    "p50": _quantile(xs, 0.5), "p90": _quantile(xs, 0.9)}
        if not lines:
            continue
        a1, a2 = runs.lines.get((p, RTD)), runs.lines.get((p, RECTD))
        td = None
        if position != "K" and (a1 is not None or a2 is not None):
            td = round(sum(1 for i in range(n) if (a1 is not None and a1[i]) or (a2 is not None and a2[i])) / n, 4)
        players.append({"i": p, "name": name, "side": side, "pos": position, "lines": lines, "td": td})
    return {
        "version": league_version(match.league), "trials": n, "away": match.away, "home": match.home,
        "spread": match.spread, "total": match.total,
        "implied": {"away": round(match.target[0], 2), "home": round(match.target[1], 2)},
        "points": {"away": round(_mean(runs.away), 2), "home": round(_mean(runs.home), 2)},
        "median": {"away": _quantile(sorted(runs.away), 0.5), "home": _quantile(sorted(runs.home), 0.5),
                   "margin": _quantile(sorted(marg), 0.5), "total": _quantile(sorted(tot), 0.5)},
        "p_home_win": round(p_home, 4), "p_tie": round(ties / n, 4) if n else 0.0,
        "p_ot": round(sum(runs.ot) / n, 4) if n else 0.0,
        "p_home_cover": round(cover / n, 4) if n else 0.0, "p_push": round(push / n, 4) if n else 0.0,
        "p_over": round(over / n, 4) if n else 0.0,
        "p_first": {"away": round(sum(1 for f in runs.first if f == 0) / n, 4) if n else 0.0,
                    "home": round(sum(1 for f in runs.first if f == 1) / n, 4) if n else 0.0},
        # WHO LEADS AT THE HALF (7 December 2026: every league's page says it; basketball's always has)
        **({"first_half": first_half(runs)} if len(runs.h1[0]) == n and n else {}),
        "margin_mean": round(mu, 2), "margin_sd": round(sd, 2),
        "margin_hist": margin_hist,
        "total_hist": sorted([k, v] for k, v in total_hist.items()),
        "finals": [[a, h, c] for (a, h), c in common],
        "players": players,
        "roster": [[name, side, position] for name, side, position in match.players],
        # each side's defenders and a game's tackles, sacks, interceptions, passes defended and hits from his logs
        "defense": [[[d[0]] + [round(x, 3) for x in d[1:]] for d in match.defense[o]] for o in (0, 1)],
        # who's guarding who: each side's wide receivers and the corner they meet most (_seat_coverage)
        "coverage": match.cover_rows if (match.cover_rows[0] or match.cover_rows[1]) else None,
        # the combined tackles a defense's box lines carry for each run or catch (his share of it is his line)
        "tackle_rate": round(TACKLES_PER_PLAY * LISTED_TACKLES, 4),
        "eff": [round(e, 4) for e in match.eff],
        # the weather it was played in (weather_of; the page draws it on the field), None with no forecast, and what the
        # board's weather step did to its throws and runs (board_weather: a catch's factor, the designed runs')
        "weather": match.weather,
        "weather_play": ([round(match.catch_wx, 3), round(match.run_wx, 3)]
                         if (match.catch_wx, match.run_wx) != (1.0, 1.0) else None),
        "replays": replays,
        # the sims' own odds on each score they show (score_odds): what the record's tracker should come to
        "score_odds": score_odds(runs.away, runs.home, shown_scores(replays), match.league),
        # and what its other tiles should come to: one of the scores shown hit or close, the typical game's miss
        "score_exp": score_expect(runs.away, runs.home, shown_scores(replays), match.league),
    }
