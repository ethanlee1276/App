"""The NBA's Sim Game: a basketball game played possession by possession TRIALS times, and the median game shown.
College basketball's and the WNBA's (2026-12-02) are the same game played by their own rules (Rules: NCAA, WNBA).

Ethan, 2026-12-01: "...move on to every other sport, starting with college football, then NHL, NBA, MLB ... we want
this feature added for every single sport." and "make sure we are using all of our data and shit like that for
simulated games too. Like who's guarding who and all that shit. Wveeey single data we use must be used for this too"
and "the simulation game feature should also feature a full player stat chart of the game".

WHAT IS PLAYED. Forty-eight minutes, and every overtime it takes, as a stream of possessions on a running clock: the
opening tip and each quarter's ball; every shot (from where on the floor, in or not, the assist, the block); the free
throws (a shooting foul, the and-one, the bonus from a quarter's fifth team foul and the last two minutes' second);
every turnover (the steals among them, the offensive fouls); every rebound at both ends and the put-backs off the
offensive ones; each player's personal fouls (foul trouble on the bench, six and out); the substitutions at every
dead ball and the media timeouts; the side behind fouling late and the side ahead running the clock out; garbage time
in a blowout.

WHAT EACH EVENT IS PLAYED FROM (engine/simcourtboard reads them), so every number the site keeps on an NBA game is in
it:
  * who is on the floor: each player's minutes (the board's projection, engine/nba/minutes) laid over the game the way
    his own games lay them — when in each quarter his shots come (nba_shots), a starter's or a reserve's pattern where
    he has too few — the five on the floor chosen at every dead ball, the tired and the men in foul trouble sat;
  * who shoots: the five on the floor by their own shots and trips to the line a minute; where from: his own zones (at
    the rim, the rest of the paint, mid-range, the corner three, above the break; nba_shots, shrunk toward his
    position's), at his own make rate in each and from his own spots on the floor; his free-throw percentage; how
    often he draws the foul;
  * who turns it over, who sets it up, who rebounds at each end, who steals and who blocks: each player's own rates a
    minute (player_game_logs);
  * each side's pace, ball security, offensive glass and shooting against the other's defence (the board's tape,
    engine/nba/teams: pace, turnovers committed and forced, offensive rebounding, effective field goals allowed);
  * the board's own projections for every player it prices (points, rebounds, assists, threes, steals, blocks,
    turnovers and minutes), which the calibration pulls each player to;
  * the market: the vig-free moneyline (the books' own, the board's crowd read) and the prediction markets' over where
    they quote tonight's total.

WHAT IT IS ANCHORED TO, so the typical game is the board's own game and not a second opinion: each side's shooting is
solved so the games played win as often as tonight's moneyline says and go over the total as often as the markets
say, the pace held near the two teams' own; each player the board projects is pulled to his projection.

WHAT IS SHOWN. TRIALS games, each from its own seed. The typical game is the median one (the favourite's wins nearest
the median margin and total, then each key player's median line: `pick_game`), replayed from its seed play by play
with the home side's chance after each scoring play (`replay`). More are kept: the upset, the nail-biter, the
shootout, the grinder, the blowout and the comeback, each the median game of its own kind. Nothing here prices a
pick: the counts sit beside the board's numbers, never in place of them.

Standard library only.
"""

from __future__ import annotations

import hashlib
import math
import random
import time
from array import array
from itertools import compress
from statistics import NormalDist

from . import losepaths as LP
from . import simfit as SFIT
from . import simgame as S

#: Games a match is played, and the calibration rounds' games before them.
TRIALS = S.TRIALS
#: The lead at the half a losing path calls big: double figures (engine/losepaths).
LEAD_BIG = 10
CAL_TRIALS = 1_000
CAL_ROUNDS = 4
CAL_SHAPE = (0.25, 0.5, 1.0, 3.0)
#: 2 since 2026-12-02: a man the board does not price is pulled to his own rates a minute (`_per_min`), and the game
#: shown is matched on every rotation line (`_key_players`); every kept game is played again. 3 since 2026-12-03: the
#: night's rotation swings each man's share of the floor by his role (`nightly_swing`).
VERSION = 3
#: A league's own VERSION where its games alone play differently (the NBA's and college's 4: each man's night in the
#: passing lanes, NIGHT; 5: the side behind fouls late as the league's does, LATE_FOUL; 6: each side's night from deep
#: and on the glass, SIDE_NIGHT; 7: each league's finals spread about the price as its closes do, PACE_SD, CBB_RUBBER
#: and RUBBER_CAPS; college's 8: a man the board does not price plays on his share of the club's games, PLAYS), so
#: the WNBA's kept games are not played again for nothing.
LEAGUE_VERSION = {"nba": 7, "cbb": 8}
SEED = 2026



#: The least chance a man plays the engine takes (engine/simcourtboard sends none under it): his share of the floor on
#: a night he plays is his minutes over it.
PLAYS_FLOOR = 0.05


def league_version(league: str) -> int:
    """The VERSION a league's kept games are played by."""
    return LEAGUE_VERSION.get(league, VERSION)


#: The clock: a quarter, an overtime, regulation's quarters.
QUARTER = 720.0
OT_LEN = 300.0
QUARTERS = 4
REG = QUARTER * QUARTERS

# ---- the league (NBA regular seasons 2024-25 and 2025-26, a team-game) ------------------------------------------
#: Possessions a team plays in forty-eight minutes, its points, and the effective field-goal percentage.
LEAGUE_PACE = 99.5
LEAGUE_PTS = 114.0
LEAGUE_EFG = 0.545
#: Turnovers a possession, and the share of them a steal (the rest dead balls, an offensive foul among them).
LEAGUE_TOV = 0.133
STEAL_SHARE = 0.56
OFF_FOUL = 0.27
#: The offence's share of the rebounds a player grabs off its misses; the rebounds nobody is credited with (out of
#: bounds, the end of a quarter); a missed last free throw's offensive rebound.
LEAGUE_OREB = 0.247
TEAM_REB = 0.12
FT_OREB = 0.14
#: A defensive foul away from the shot, a possession (the bonus turns these into two free throws).
NS_FOUL = 0.055
LEAGUE_FT = 0.78

#: The zones (engine/nba/shots.ZONES): at the rim, the rest of the paint, mid-range, the corner three, above the
#: break. A try's points, the league's share of tries from each and its make rate there.
ZONES = ("ra", "paint", "mid", "corner3", "above3")
RA, PAINT, MID, C3, A3 = range(5)
ZPTS = (2, 2, 2, 3, 3)
LEAGUE_ZONE = (0.305, 0.14, 0.12, 0.10, 0.335)
LEAGUE_ZFG = (0.66, 0.435, 0.415, 0.385, 0.355)
#: Each position's own mix of tries and make rates against the league's.
POS_ZONE = {"G": (0.24, 0.12, 0.13, 0.09, 0.42), "F": (0.30, 0.14, 0.12, 0.12, 0.32),
            "C": (0.52, 0.20, 0.09, 0.04, 0.15)}
POS_ZFG = {"G": (0.95, 0.97, 1.0, 1.0, 1.0), "F": (1.0, 1.0, 1.0, 1.0, 1.0), "C": (1.04, 1.02, 0.97, 0.95, 0.95)}
#: Tries in each zone shrunk toward his position's mix, and makes toward his position's rate; where a league keeps
#: no shot file (the WNBA), a player's twos and threes made, off her box scores, toward her position's by BOX_K tries.
ZONE_K = 60.0
ZFG_K = 40.0
BOX_K = 50.0
#: A try fouled in the act, by zone; how often a fouled try still goes in against an open one.
FOUL_Z = (0.16, 0.10, 0.03, 0.01, 0.01)
FOULED_MAKE = 0.45
#: A make assisted, by zone; a miss blocked, by zone.
AST_Z = (0.58, 0.45, 0.45, 0.95, 0.84)
BLK_Z = (0.29, 0.16, 0.06, 0.023, 0.023)
#: The league's free throws a field-goal try at each zone's foul rate (a player's own draws against it), and its
#: free throws a field-goal try in all (the bonus's among them): a man drawing the league's rate draws FOUL_Z.
FTR_Z = tuple(f * (2.0 + 0.5) for f in FOUL_Z)
LEAGUE_FTR = 0.243
_FTR_LEAGUE_MIX = sum(m * f for m, f in zip((0.305, 0.14, 0.12, 0.10, 0.335), FTR_Z))
#: A player's rates a minute, his position's where he has few minutes (shrunk by PRIOR_MIN).
POS_RATE = {"G": {"fga": 0.42, "fta": 0.11, "tov": 0.065, "ast": 0.165, "oreb": 0.020, "dreb": 0.105,
                  "stl": 0.034, "blk": 0.011, "pf": 0.060},
            "F": {"fga": 0.36, "fta": 0.095, "tov": 0.045, "ast": 0.080, "oreb": 0.042, "dreb": 0.150,
                  "stl": 0.028, "blk": 0.022, "pf": 0.075},
            "C": {"fga": 0.36, "fta": 0.125, "tov": 0.050, "ast": 0.070, "oreb": 0.090, "dreb": 0.210,
                  "stl": 0.024, "blk": 0.045, "pf": 0.090}}
PRIOR_MIN = 120.0
FT_K = 40.0

#: Foul trouble: the fouls that sit a man, by quarter (overtime as the fourth); six is out.
FOUL_LIMIT = (2, 3, 4, 5)
FOUL_OUT = 6
#: A man on the floor stays unless another clearly should be on; a long stint tires him.
HYST = 1.35
TIRED = ((600.0, 0.6), (840.0, 0.3))
#: A sub is looked at no oftener than this at the same side's dead balls (a foul-out and a quarter's start always).
SUB_GAP = 40.0
#: Media timeouts (the first dead ball under 7:00 and 3:00 of a quarter) and a timeout after a make.
TV_MARKS = (420.0, 180.0)
TIMEOUT_AFTER_MAKE = 0.05
#: Garbage time: the fourth quarter's last minutes with the game decided.
GARBAGE = ((300.0, 20), (150.0, 15), (720.0, 28))
#: Crunch time: the last five minutes of a game within ten (foul trouble and tiredness count for less).
CRUNCH = (300.0, 10)

#: Each player's share of the floor through the game, minute by minute (the 49th, overtime's): a starter's and a
#: reserve's pattern, for a man whose own shots are too few to say his.
def _template(segs, minutes: int = 48) -> tuple:
    out = [0.0] * (minutes + 1)
    for a, b, v in segs:
        for m in range(a, b):
            out[m] = v
    out[minutes] = out[minutes - 1]
    return tuple(out)


STARTER_CURVE = _template(((0, 7, 0.97), (7, 8, 0.85), (8, 9, 0.6), (9, 12, 0.25), (12, 15, 0.18), (15, 16, 0.4),
                           (16, 20, 0.75), (20, 24, 0.93), (24, 31, 0.97), (31, 32, 0.85), (32, 33, 0.6),
                           (33, 36, 0.28), (36, 39, 0.22), (39, 40, 0.5), (40, 48, 0.9)))
BENCH_CURVE = _template(((0, 6, 0.03), (6, 8, 0.15), (8, 9, 0.45), (9, 12, 0.75), (12, 16, 0.8), (16, 20, 0.45),
                         (20, 24, 0.15), (24, 31, 0.03), (31, 33, 0.3), (33, 36, 0.72), (36, 40, 0.75),
                         (40, 44, 0.35), (44, 48, 0.12)))
#: A man's own pattern weighs against the template by his shots in it over this.
CURVE_K = 150.0

#: Seconds a possession's first part takes, against the pace's (a put-back's and a fast break's are short).
SEG_SHARE = 0.985
PUTBACK = 0.45
#: Each game's own pace about the matchup's (a spread of a few possessions, both sides alike: what makes a game's two
#: scores rise and fall together, as they do).
GAME_PACE_SD = 0.015
#: A lead shrinks: each point of a side's lead takes this much off its shooting and adds it to the other's (the side
#: behind presses, the side ahead eases off). Without it a game's margin spreads wider than the league's.
RUBBER = 0.0047
RUBBER_CAP = 25
#: EACH LEAGUE'S FINALS ABOUT THEIR CLOSING LINES (7 December 2026; Ethan, of the sims: "fix that and any other issues
#: with the sims"). Since 7 December each basketball league's sim pass reads how far its finals land from the tape's
#: last pregame prices (engine/simclose, on the heartbeat as `closes`). College's 360 games this season: the margin
#: 12.28 (kurtosis 2.81) and the total 16.2; its sims (the suite's match at p_home 0.55, 0.70 and 0.85, 3,000 games
#: each) 11.06 and 15.00, too sure of themselves both ways, so their cover and over chances leaned too far from even.
#: College's games swing in pace more than its sims' did (a game's possessions 0.33 times their mean in the league,
#: 0.21 in the sims: docs/SIM_DATA_AUDIT.md 2g) and its lead's pull held the margin in: a side's own shooting night
#: was tried first and the pull took nearly all of it back (a night of 0.065 moved the margin 11.24 to 11.61 and the
#: total 16.61 to 17.26). With its own pace (PACE_SD, possessions about 0.31 times their mean) and a lighter pull
#: (CBB_RUBBER) the margin is 12.45 (kurtosis 3.06) and the total 16.03. The NBA's 229: the margin 13.36, the total
#: 17.65; its sims' 12.76 and 18.89. Its pull stops at a 14-point lead (RUBBER_CAPS; 2f's "the 12-point cap is the
#: league's" read): the margin 13.46, kurtosis 3.28, games 31 or more apart 5.1% (2.8%; the league's box scores about
#: 6%), the total as it was, 18.88 against 17.65 (1.5 of its sample's error: re-read at 500 games, 2f). Each league's
#: Rules.wp_sd (a spread's win chance where no price says it, and the in-game win chance) is its sims' margin. The
#: WNBA's are not measured and it plays as it did.
#: A league's own game pace spread where it is not GAME_PACE_SD (the same draw, so a league left out plays as before).
PACE_SD = {"cbb": 0.042}
#: College's lead pull (each point of lead off the leader's shooting), lighter than the NBA's RUBBER.
CBB_RUBBER = 0.002
#: A league's own cap where it is not RUBBER_CAP (a league left out plays as before).
RUBBER_CAPS = {"nba": 14}
#: A MAN'S NIGHT IN THE PASSING LANES, AND HIS SIDE'S (2026-12-03; NIGHT, by league). Each man's share of his side's
#: assists is drawn each game (a log spread, NIGHT's first: the share moves among the five, the side's assists
#: untouched), and each side's assisted share of its made shots (its second: some nights the ball moves, some nights it
#: stops). Against the NBA's 2023-26 regular seasons' box scores, each about its own over the 10 games either side and
#: past a fixed share's own coin flips, a 28-minute man's share of his side's assists moves 0.203 (0.209 in all games,
#: 0.203 where the club's whole rotation played) and a side's assisted share of its made shots 0.072; the sims' 0.174
#: and 0.0. With the draws: 0.20 and 0.07, and his assists spread 1.13 times their mean (the league's 1.15-1.16, the
#: sims' 1.06-1.08; the rest is the side's own scoring, which moves with the opponent in the league's games). His
#: rebounds were measured beside it and left as they were (their share moves 0.20 in the sims and in the league), and a
#: hot hand's threes were tried and not built (a make drawing the next three spread his tries 1.31 times their mean
#: against the league's 1.02).
#: College's (2026-12-03): a 26-minute man's share of his side's assists moves 0.249 night to night in the 2023-26 box
#: scores, the sims' 0.15-0.19 (by the seeds), and 0.25-0.26 with his draw at 0.26; a college side's assisted share
#: moves 0.160 past the coin, but a home stat crew's own hand and the schedule's spread are in that number, so college
#: draws no side's night. The WNBA's are not measured and it draws none. Each league's (a man's, his side's):
NIGHT = {"nba": (0.15, 0.07), "cbb": (0.26, 0.0)}
#: EACH SIDE'S NIGHT FROM DEEP AND ON THE GLASS (2026-12-03; SIDE_NIGHT, by league): a side's share of its tries from
#: three (a log spread, the first: its two-point tries give way in proportion) and its rebounding against the other
#: side's (the second: the odds of each side's offensive rebound move by its own draw over the other's). Against the
#: box scores (the NBA's 2024-26 regular seasons, college's 2023-26), each side about its own season and the
#: opponent's, an NBA side's share of its tries from three moves 0.059 from game to game and its share of the game's
#: rebounds 0.051 (college 0.073 and 0.061, about 0.071 and 0.059 past the season averages' own error); the sims'
#: 0.052 and 0.046 (college 0.064 and 0.056), so a side's threes tried spread 0.74 times their mean (the NBA's 0.89;
#: college 0.82 and 0.98) and its rebounds 0.74 (0.88; 0.77 and 0.92). With the draws: 0.059 and 0.050, threes tried
#: 0.90 and rebounds 0.81 times their mean (college 0.070 and 0.059, 0.94 and 0.82), a side's points as they were. The
#: rebounds' rest is the other side's misses and the game's possessions, which move less in the sims than in the
#: league's games (college's most of all). The WNBA's are not measured and it draws none. Each league's (from deep, on
#: the glass):
SIDE_NIGHT = {"nba": (0.06, 0.095), "cbb": (0.08, 0.065)}
#: THE NIGHT'S WHISTLE (2026-12-08; WHISTLE, by league): one draw a game (a log spread) moves both sides' fouls alike,
#: the shooting fouls by zone and the fouls away from the shot. College's two sides' free throws run together +0.27
#: and their fouls +0.39 (2023-26), the sims' none; 0.16 gives +0.22 and +0.22. Held empty, so no league draws it
#: and every game plays as before, until college's version 8 is read (docs/SIM_DATA_AUDIT.md 2g).
WHISTLE: dict = {}
#: THE SIDE BEHIND FOULS LATE, by the lead it chases (1 point, 2, ... to the last it chases): in the last period (and
#: overtime) it fouls the side ahead's ball at once from max(the shot clock's length + its first, its second) seconds
#: left, at each possession with its third's chance (1: always). Before (every league until 2026-12-03, the WNBA's
#: still): one or two points down from the shot clock's length less 2, three from its length and 11, four to ten from
#: a minute, every time. Against the 2024-26 regular seasons' box scores (each side's free throws against its own
#: season and the opponent's), an NBA side's free throws spread 1.97 times their mean, alike however the game ended
#: (1.84-2.10), its winner shooting 3.1 more than its usual in a game decided by 4-6 and 1.3 by 7-10, and a small
#: favourite's final margins come about as often at 4-6 a point as at 1-3 and 7-10; the sims' spread 2.76, 3.41 where
#: decided by 4-10, their 7-10 winner shooting 6.5 more (8.3 on the take fouls) and a 4-6 margin coming 2.3 a point
#: against 2.9 at 1-3 (the side behind fouled away a 4-6 lead's last minute, and the ahead's free throws pushed it on).
#: College's: 2.27 (2.16-2.37), its 4-6 winner 2.9 more and 7-10 winner 2.7, 4-6 its likeliest margins; the sims'
#: 2.87, 3.8 and 5.9 (7.2 on the take fouls), 4-6 a third less likely a point than 1-3. With these: the NBA's 2.34
#: (2.24-2.41), 1.9 and 1.1, a 4-6 margin 3.3 a point against 3.2 at 1-3; college's 2.46, 1.4 and 1.1, 3.3 against 3.9.
#: The leagues foul more late than this and their margins do not drift: what follows a late foul (the side behind's
#: quick scores, a turnover against the press) is the next to measure, and needs the plays. The WNBA's are not measured.
LATE_FOUL_BEFORE = ((-2.0, 0.0, 1.0), (-2.0, 0.0, 1.0), (11.0, 0.0, 1.0)) + ((11.0, 60.0, 1.0),) * 7
LATE_FOUL = {"nba": ((-2.0, 0.0, 1.0), (-2.0, 0.0, 1.0), (4.0, 0.0, 1.0)) + ((11.0, 40.0, 0.7),) * 3
                    + ((6.0, 0.0, 0.25), (6.0, 0.0, 0.2)),
             "cbb": ((-2.0, 0.0, 1.0), (-2.0, 0.0, 1.0), (4.0, 0.0, 1.0)) + ((11.0, 40.0, 0.7),) * 3
                    + ((6.0, 0.0, 0.3), (6.0, 0.0, 0.25), (-2.0, 0.0, 0.2), (-2.0, 0.0, 0.15))}


# ---- each league's game ------------------------------------------------------------------------------------------
class Rules:
    """A league's game (2026-12-02: college basketball's and the WNBA's beside the NBA's): its clock, its fouls and its
    bonus, its media timeouts, its shot clock, its league numbers and its players' patterns through a game. The NBA's
    are the constants above, as they were; college's are its own (two twenty-minute halves, a thirty-second clock,
    five fouls and out, the one-and-one from a half's seventh team foul and two shots from its tenth, a half's fouls
    running on into overtime, the media timeouts under 16, 12, 8 and 4 minutes of each half); the WNBA's are the
    NBA's game in four ten-minute quarters (one media timeout a quarter) at its own league numbers."""

    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.reg = self.period * self.periods


NBA = Rules(league="nba", period=QUARTER, periods=QUARTERS, ot=OT_LEN, minutes=48, half=2, shot_clock=24.0,
            foul_out=FOUL_OUT, foul_limit=FOUL_LIMIT, tv_marks=TV_MARKS, tired=TIRED, bonus=4, bonus_ot=3, double=None,
            fouls_into_ot=False, last_two=True, garbage=GARBAGE, crunch=CRUNCH, pace=LEAGUE_PACE, pace_floor=70.0,
            pts=LEAGUE_PTS, eff_floor=60.0, efg=LEAGUE_EFG, tov=LEAGUE_TOV, oreb=LEAGUE_OREB, ns_foul=NS_FOUL,
            ft=LEAGUE_FT, zfg=LEAGUE_ZFG, pos_zone=POS_ZONE, pos_zfg=POS_ZFG, pos_rate=POS_RATE, foul_z=FOUL_Z,
            ast_z=AST_Z, blk_z=BLK_Z, ftr_z=FTR_Z, ftr=LEAGUE_FTR, ftr_mix=_FTR_LEAGUE_MIX, starter=STARTER_CURVE,
            bench=BENCH_CURVE, rubber=RUBBER, wp_sd=13.5, three=(22.0, 23.75), seg_share=SEG_SHARE)

#: COLLEGE (NCAA Division I men, 2024-25 and 2025-26, a team-game): about 68 possessions in forty minutes and 73
#: points; more of its tries from the rim and from mid-range and fewer from deep than the NBA's, made less often; a
#: third more free throws a try (more fouls); fewer of its makes assisted; its rates a minute against the NBA's.
#: Checked on a stand-in slate of twelve games (2026-12-02, 3,600 games counted): 72.7 points a side (73), 58.3 tries
#: (57.5) at .444 (.444), 22.4 threes tried (22.4) at .334 (.338), 18.7 free throws (18.8) at .721 (.715), 13.1
#: assists (13.4), 11.6 turnovers (11.8), 6.5 steals (6.6), 3.5 blocks (3.3), 16.9 fouls (17.3), its possessions the
#: pace it was played at, 4.6% to overtime, the margin's spread 11.3 (about 11); each game's market chances within a
#: point and a half.
NCAA_ZONE = (0.33, 0.10, 0.17, 0.09, 0.31)
NCAA_ZFG = (0.60, 0.40, 0.36, 0.36, 0.335)
NCAA_POS_ZONE = {"G": (0.28, 0.097, 0.173, 0.083, 0.367), "F": (0.352, 0.107, 0.181, 0.09, 0.27),
                 "C": (0.57, 0.155, 0.155, 0.024, 0.096)}
NCAA_FOUL_Z = tuple(round(f * 1.433, 4) for f in FOUL_Z)
NCAA_FTR_Z = tuple(f * (2.0 + 0.5) for f in NCAA_FOUL_Z)
NCAA_AST_Z = tuple(round(a * 0.886, 4) for a in AST_Z)
NCAA_RATE = {"fga": 0.78, "fta": 1.05, "tov": 0.96, "ast": 0.59, "oreb": 1.11, "dreb": 0.87, "stl": 0.95,
             "blk": 0.81, "pf": 1.13}
NCAA_POS_RATE = {pos: {k: round(v * NCAA_RATE[k], 4) for k, v in r.items()} for pos, r in POS_RATE.items()}
#: A college starter's floor through forty minutes (the first seven of each half, the half's end, a rest in its
#: middle), and a reserve's.
NCAA_STARTER = _template(((0, 7, 0.97), (7, 8, 0.8), (8, 9, 0.6), (9, 12, 0.35), (12, 14, 0.45), (14, 16, 0.75),
                          (16, 20, 0.95), (20, 27, 0.97), (27, 28, 0.8), (28, 29, 0.6), (29, 32, 0.4),
                          (32, 34, 0.6), (34, 40, 0.95)), 40)
NCAA_BENCH = _template(((0, 6, 0.03), (6, 8, 0.2), (8, 9, 0.45), (9, 12, 0.7), (12, 14, 0.65), (14, 16, 0.35),
                        (16, 20, 0.1), (20, 26, 0.03), (26, 28, 0.25), (28, 32, 0.65), (32, 34, 0.45),
                        (34, 40, 0.1)), 40)
NCAA = Rules(league="cbb", period=1200.0, periods=2, ot=OT_LEN, minutes=40, half=1, shot_clock=30.0, foul_out=5,
             foul_limit=(2, 4), tv_marks=(960.0, 720.0, 480.0, 240.0), tired=TIRED, bonus=6, bonus_ot=6, double=9,
             fouls_into_ot=True, last_two=False, garbage=((300.0, 18), (150.0, 12), (600.0, 25)),
             crunch=(300.0, 8), pace=68.5, pace_floor=48.0, pts=73.0, eff_floor=42.0, efg=0.51, tov=0.152,
             oreb=0.29, ns_foul=0.082, ft=0.715, zfg=NCAA_ZFG, pos_zone=NCAA_POS_ZONE, pos_zfg=POS_ZFG,
             pos_rate=NCAA_POS_RATE, foul_z=NCAA_FOUL_Z, ast_z=NCAA_AST_Z, blk_z=BLK_Z, ftr_z=NCAA_FTR_Z, ftr=0.33,
             ftr_mix=sum(m * f for m, f in zip(NCAA_ZONE, NCAA_FTR_Z)), starter=NCAA_STARTER, bench=NCAA_BENCH,
             rubber=CBB_RUBBER, wp_sd=12.5, three=(21.65, 22.15), seg_share=1.015)

#: THE WNBA (2026-12-02; its regular seasons 2024 and 2025, a team-game: the league's published averages): about 80
#: possessions in forty minutes and 81.5 points; more of its tries from mid-range and fewer at the rim than the NBA's,
#: a little over a third from three (.34 made), its free throws made at .80; seven makes in ten assisted; more
#: turnovers, steals and fouls a minute than the NBA's, fewer shots, rebounds and blocks. Four ten-minute quarters,
#: the NBA's twenty-four-second clock, six fouls and out, two shots from a quarter's fifth team foul (an overtime's
#: fourth) and from the second in its last two minutes, one media timeout a quarter (the first dead ball under five
#: minutes). Each position's mix is the NBA's moved to the WNBA's (each zone's share against the league's, its
#: threes a little under: a rotation's guards take more of the tries). Checked on a stand-in slate of twelve games
#: (2026-12-02, 3,600 games counted): 81.6 points a side (81.5), 67.9 tries (67) at .438 (.44), 24.3 threes tried
#: (24) at .329 (.34, the quarters' last heaves among them), 17.6 free throws (18) at .798, 20.8 assists (20.5), 13.7
#: turnovers (13.5), 7.7 steals (7.5), 4.0 blocks (3.9), 17.7 fouls (18), 80.6 possessions (80), 4.3% to overtime,
#: the margin's spread 11.9; each game's win and over chances within about a point of its market on average.
WNBA_ZONE = (0.29, 0.145, 0.21, 0.075, 0.28)
WNBA_ZFG = (0.605, 0.42, 0.39, 0.385, 0.335)
WNBA_POS_ZONE = {"G": (0.2351, 0.1281, 0.2344, 0.0649, 0.3375), "F": (0.2923, 0.1485, 0.2152, 0.0866, 0.2574),
                 "C": (0.4909, 0.2057, 0.1564, 0.0284, 0.1187)}
WNBA_FOUL_Z = tuple(round(f * 1.2, 4) for f in FOUL_Z)
WNBA_FTR_Z = tuple(f * (2.0 + 0.5) for f in WNBA_FOUL_Z)
WNBA_AST_Z = (0.76, 0.62, 0.62, 0.98, 0.93)
WNBA_RATE = {"fga": 0.89, "fta": 0.96, "tov": 1.15, "ast": 0.92, "oreb": 0.91, "dreb": 0.94, "stl": 1.11,
             "blk": 0.94, "pf": 1.11}
WNBA_POS_RATE = {pos: {k: round(v * WNBA_RATE[k], 4) for k, v in r.items()} for pos, r in POS_RATE.items()}
#: A WNBA starter's floor through four ten-minute quarters (about thirty minutes: each quarter's first six or seven,
#: a rest across the first and second quarters' turn and the third and fourth's, the close), and a reserve's.
WNBA_STARTER = _template(((0, 6, 0.97), (6, 7, 0.85), (7, 8, 0.6), (8, 10, 0.3), (10, 13, 0.25), (13, 14, 0.45),
                          (14, 16, 0.8), (16, 20, 0.95), (20, 26, 0.97), (26, 27, 0.85), (27, 28, 0.6),
                          (28, 30, 0.35), (30, 32, 0.35), (32, 33, 0.6), (33, 40, 0.93)), 40)
WNBA_BENCH = _template(((0, 6, 0.03), (6, 7, 0.15), (7, 8, 0.45), (8, 10, 0.7), (10, 13, 0.75), (13, 14, 0.55),
                        (14, 16, 0.2), (16, 20, 0.05), (20, 26, 0.03), (26, 27, 0.15), (27, 28, 0.4),
                        (28, 30, 0.65), (30, 32, 0.65), (32, 33, 0.4), (33, 36, 0.12), (36, 40, 0.07)), 40)
#: A WNBA stint tires sooner: a quarter is ten minutes and each period starts a stint, so the NBA's (ten and fourteen
#: minutes) never came, and the starter with the night's best share stayed on with the reserves all game (on the
#: stand-in slate a starter played 39 minutes or more of forty in 9.8% of her games; at seven and nine, 0.2%, each
#: player's minutes still her own on average and their spread from game to game 4.6 minutes, from 5.6).
WNBA_TIRED = ((420.0, 0.6), (540.0, 0.3))
WNBA = Rules(league="wnba", period=600.0, periods=4, ot=OT_LEN, minutes=40, half=2, shot_clock=24.0, foul_out=6,
             foul_limit=FOUL_LIMIT, tv_marks=(300.0,), tired=WNBA_TIRED, bonus=4, bonus_ot=3, double=None,
             fouls_into_ot=False, last_two=True, garbage=((300.0, 17), (150.0, 12), (600.0, 24)), crunch=(300.0, 8),
             pace=80.0, pace_floor=56.0, pts=81.5, eff_floor=48.0, efg=0.50, tov=0.155, oreb=0.255, ns_foul=0.085,
             ft=0.80,
             zfg=WNBA_ZFG, pos_zone=WNBA_POS_ZONE, pos_zfg=POS_ZFG, pos_rate=WNBA_POS_RATE, foul_z=WNBA_FOUL_Z,
             ast_z=WNBA_AST_Z, blk_z=BLK_Z, ftr_z=WNBA_FTR_Z, ftr=0.27,
             ftr_mix=sum(m * f for m, f in zip(WNBA_ZONE, WNBA_FTR_Z)), starter=WNBA_STARTER, bench=WNBA_BENCH,
             rubber=RUBBER, wp_sd=11.0, three=(21.65, 22.15), seg_share=1.02)
RULES = {"nba": NBA, "cbb": NCAA, "wnba": WNBA}

#: What a player's game is kept as (one row of NS numbers a player).
NS = 17
MIN, PTS, FGM, FGA, TPM, TPA, FTM, FTA, OREB, DREB, REB, AST, STL, BLK, TOV, PF, PM = range(NS)
STAT_NAMES = ("min", "pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk",
              "tov", "pf", "plus_minus")

#: What a recorded event holds (`play` with ``rec``): the game second, the period, its kind, the side, two players
#: (the shooter and the assist or the block, the man who lost it and the man who stole it, the fouler and the man
#: fouled; -1 none), the zone (a free throw: its number; a rebound: 1 offensive; a foul or a turnover: its type), made
#: or not, the points it scored, the spot (filled when the game is replayed), the score after it, its flags, and an
#: extra number (a free-throw trip's length, a substitution's five).
FIELDS = ("t", "period", "kind", "side", "a", "b", "zone", "made", "pts", "x", "y", "away", "home", "flag", "extra")
SHOT, FT, REBOUND, TURNOVER, FOUL, CHANGE, START, END, JUMP, TIMEOUT = range(10)
KIND_NAMES = ("shot", "ft", "rebound", "turnover", "foul", "change", "start", "end", "jump", "timeout")
#: Flags: a fouled try (an and-one when made), a put-back, a fast break, the buzzer, a heave, an intentional foul.
F_FOULED, F_PUTBACK, F_BREAK, F_BUZZER, F_HEAVE, F_TAKE = 1, 2, 4, 8, 16, 32
#: A foul's type and a turnover's.
FOUL_TYPES = ("Shooting Foul", "Personal Foul", "Offensive Foul", "Personal Take Foul", "Loose Ball Foul")
SHOOTING_F, PERSONAL_F, OFFENSIVE_F, TAKE_F, LOOSE_F = range(5)
TOV_TYPES = ("Bad Pass Turnover", "Lost Ball Turnover", "Traveling", "Offensive Foul Turnover",
             "Out of Bounds Turnover", "Shot Clock Turnover")
BAD_PASS, LOST_BALL, TRAVEL, OFF_FOUL_TOV, OUT_OF_BOUNDS, SHOT_CLOCK = range(6)

INF = 1e18
_N = NormalDist()


#: THE NIGHT'S ROTATION (2026-12-03). Each man's share of the floor is moved by a draw of his own each game, so a
#: coach's night (a hot hand ridden, a matchup sat, a slow start benched) moves his minutes. It was one flat draw for
#: every man, a uniform of about a tenth either way, and it left the bench steadier than the league's: against his own
#: last ten games a real man's minutes move by 5.7 a game at 35 a night and by 7.7 at 13 (the 2024-26 regular seasons'
#: box scores, 58,000 player-games), the sims' by 4.5 and by 2.4. The draw's spread now grows as his minutes shrink,
#: from JIT_SD_LO at JIT_FULL minutes to JIT_SD_HI at JIT_FULL - JIT_RANGE; the calibration still brings every man to
#: his own minutes on average (_pull_players). Fitted on the suite's NBA game against the same box scores' spread of
#: each man's points about his last ten games (a tenth taken off for the ten games' own noise): a 20-point starter
#: 0.36 of his points either way (the league's 0.37), a 12-point forward 0.47 (0.49), an 8-point reserve 0.61 (0.64), a
#: 7-point reserve big 0.67 (0.69), where the flat draw played them 0.35, 0.44, 0.54 and 0.55. College and the WNBA
#: (40 minutes) swing by the same share of the game: a 16-minute college reserve as a 19-minute NBA one.
JIT_SD_LO, JIT_SD_HI = 0.2, 0.6
JIT_FULL, JIT_RANGE = 34.0, 20.0


def nightly_swing(minutes: float, length: float = 48.0) -> float:
    """The spread of a man's draw on his share of the floor, by the minutes he plays a game of `length` minutes: in
    college's and the WNBA's 40 a man swings as the NBA's man playing the same share of his game."""
    m = minutes * 48.0 / length
    return JIT_SD_LO + (JIT_SD_HI - JIT_SD_LO) * _clamp((JIT_FULL - m) / JIT_RANGE, 0.0, 1.0)


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _phi(x: float) -> float:
    return _N.cdf(x)


def _phi_inv(p: float) -> float:
    return _N.inv_cdf(_clamp(p, 1e-4, 1 - 1e-4))


def _vig_free(ml_home, ml_away):
    def imp(ml):
        ml = float(ml)
        return 100.0 / (ml + 100.0) if ml > 0 else -ml / (-ml + 100.0)
    try:
        h, a = imp(ml_home), imp(ml_away)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return h / (h + a) if h + a > 0 else None


def _pos(p) -> str:
    """G, F or C off whatever the board or the roster says ("PG", "G-F", "F-C" ...: the first letter that names one)."""
    s = str(p or "").upper()
    for ch in s:
        if ch in "GFC":
            return ch
    return "F"


#: The league's spots for a try from each zone with no shots of his own: (distance band in feet, angle band in degrees
#: from the baseline's line through the basket), drawn in the CDN's units (tenths of a foot from the basket).
ZONE_SPOT = {RA: ((0.0, 4.0), (0.0, 180.0)), PAINT: ((4.0, 14.0), (20.0, 160.0)), MID: ((14.0, 22.0), (0.0, 180.0)),
             C3: ((22.0, 23.0), (0.0, 12.0)), A3: ((23.75, 27.0), (14.0, 166.0))}


def zone_spot(z: int, rng, three: tuple = (22.0, 23.75)) -> tuple:
    """A spot on the floor for a try from zone ``z`` (the CDN's frame: x across, y out from the basket, tenths).
    ``three``: the line's distance in the corner and on the arc, in feet (the NBA's; college's is shorter)."""
    (d0, d1), (a0, a1) = ZONE_SPOT[z]
    if z == C3:
        x = (three[0] * 10.0 + 10.0 * rng.random()) * (1 if rng.random() < 0.5 else -1)
        return round(x, 1), round(-40.0 + 120.0 * rng.random(), 1)
    if z == MID:
        d1 = three[0]
    elif z == A3:
        d0, d1 = three[1], three[1] + 3.25
        # from where the arc meets the corner's straight line (the NBA's 22 degrees, college's 12): from 14 a deep one
        # landed past the sideline
        a0 = max(a0, math.degrees(math.acos(min(1.0, three[0] / three[1]))))
        a1 = 180.0 - a0
    dist = d0 + (d1 - d0) * rng.random()
    ang = math.radians(a0 + (a1 - a0) * rng.random())
    x, y = dist * 10.0 * math.cos(ang), dist * 10.0 * math.sin(ang)
    if z == PAINT:
        x = _clamp(x, -78.0, 78.0)
    elif z == A3:
        x = _clamp(x, -249.0, 249.0)
    return round(x, 1), round(max(-45.0, y), 1)


# ---- the match ---------------------------------------------------------------------------------------------------

class Match:
    """Two teams ready to play. ``codes[0]`` is the away team, ``codes[1]`` the home team.

    ``inputs`` (engine/simcourtboard.game_inputs): {"home", "away", "date", "spread", "total", "home_ml", "away_ml",
    "market": {"p_home", "p_over", "p_cover"}, "league_pace", "teams": {code: {"players": {name: {...}}, "pace",
    "efg", "opp_efg", "tov_pct", "opp_tov_pct", "oreb_pct", "b2b", "proj": {name: {market: value}}}}}. A player:
    {"pos", "num", "min" (minutes tonight), "starter", "minutes" (his minutes on file), "fga", "fta", "tov", "ast",
    "oreb", "dreb", "stl", "blk" (a minute, his own, unshrunk), "fg3a" (a minute), "ftm", "ftas" (his free throws
    made and tried), "zones": [tries in each zone], "zmade": [makes in each], "spots": [[x, y, zone, made], ...],
    "curve": [48 shares of the floor by minute] or None, "curve_n" (the shots it is read from)}."""

    def __init__(self, inputs: dict):
        self.home, self.away = inputs["home"], inputs["away"]
        self.codes = (self.away, self.home)
        # the league's game: the NBA's, or college's (its halves, its fouls, its numbers)
        self.rules = ru = RULES.get(str(inputs.get("league") or "nba"), NBA)
        self.league = ru.league
        self.date = str(inputs.get("date") or "")
        self.spread = float(inputs.get("spread") if inputs.get("spread") is not None else -2.5)
        self.total = float(inputs.get("total") or 2 * ru.pts)
        mk = inputs.get("market") or {}
        ph = mk.get("p_home")
        if ph is None:
            ph = _vig_free(inputs.get("home_ml"), inputs.get("away_ml"))
        if ph is None:
            ph = _phi(-self.spread / ru.wp_sd)
        self.p_home_target = _clamp(float(ph), 0.02, 0.98)
        self.p_over_target = _clamp(float(mk.get("p_over") if mk.get("p_over") is not None else 0.5), 0.1, 0.9)
        self.p_cover_market = mk.get("p_cover")
        # the points the market implies a side (the spread and the total), the yardstick the calibration starts from
        self.mu = ((self.total + self.spread) / 2.0, (self.total - self.spread) / 2.0)
        self.league_pace = float(inputs.get("league_pace") or ru.pace)
        self.players: list = []                    # [name, side, pos, num]
        self.index: dict = {}
        self.side_players = ([], [])
        self.use, self.tovw, self.astw, self.orw, self.drw, self.stlw, self.blkw, self.pfw = ([] for _ in range(8))
        self.ftp, self.fd, self.zmix, self.zfg, self.curve, self.level, self.garb = ([] for _ in range(7))
        self.target_min, self.starter, self.spots = [], [], []
        # each man's chance he plays tonight (PLAYS; 1 for a man the board prices, and every man where his league
        # draws none: engine/simcourtboard.SIT_LEAGUES)
        self.plays = []
        self.proj = [{}, {}]
        self.ptov = [ru.tov, ru.tov]
        self.poreb = [ru.oreb, ru.oreb]
        self.deff = [1.0, 1.0]                     # the other side's defence on this side's shooting
        self.eff = [1.0, 1.0]                      # the calibration's shooting factor
        self.vol = 1.0                             # the calibration's pace factor
        self.afac = [1.0, 1.0]
        self.nsf = [ru.ns_foul, ru.ns_foul]
        teams = inputs.get("teams") or {}
        paces = []
        for o, code in enumerate(self.codes):
            t = teams.get(code) or {}
            pl = t.get("players") or {}
            for name, p in sorted(pl.items(), key=lambda kv: -float(kv[1].get("min") or 0.0)):
                self._player(name, o, p)
            self.proj[o] = {k: dict(v) for k, v in (t.get("proj") or {}).items()}
            paces.append(float(t.get("pace") or self.league_pace))
        lg = self.league_pace
        # the game's pace: the two sides' own against the league's (the common possessions estimate)
        self.pace = paces[0] * paces[1] / lg if len(paces) == 2 else lg
        for o, code in enumerate(self.codes):
            t = teams.get(code) or {}
            other = teams.get(self.codes[1 - o]) or {}
            tov = float(t.get("tov_pct") or ru.tov)
            forced = float(other.get("opp_tov_pct") or ru.tov)
            self.ptov[o] = _clamp(ru.tov * (tov / ru.tov) ** 0.85 * (forced / ru.tov) ** 0.85, 0.07, 0.22)
            oreb = float(t.get("oreb_pct") or ru.oreb)
            self.poreb[o] = _clamp(ru.oreb * (oreb / ru.oreb) ** 0.85, 0.12, 0.42)
            allowed = float(other.get("opp_efg") or ru.efg)
            self.deff[o] = _clamp((allowed / ru.efg) ** 0.8, 0.85, 1.15)
            if t.get("b2b"):
                self.deff[o] *= 0.99
        # THE DEFENCE BY ZONE (engine/courtfit, 2026-12-02; Ethan: "make sure we're using all the data"): where the
        # box's held-out measurement holds, the other club's defence carries its makes allowed in each zone over what
        # its shooters' own rates expected, and its tries allowed over what their own mixes expected ("dzone", each
        # with its measured power), and this side's shooters take them. The calibration then sets each side's level
        # to the market, so it moves where the points come from and who scores them, not how many.
        for o in (0, 1):
            dz = (teams.get(self.codes[1 - o]) or {}).get("dzone") or {}
            fm, fx = dz.get("make"), dz.get("mix")
            wm, wx = float(dz.get("w_make") or 1.0), float(dz.get("w_mix") or 1.0)
            for p in (self.side_players[o] if (fm or fx) else ()):
                if fm:
                    self.zfg[p] = [_clamp(self.zfg[p][z] * float(fm[z]) ** wm, 0.15, 0.85) for z in range(5)]
                if fx:
                    mix = [self.zmix[p][z] * float(fx[z]) ** wx for z in range(5)]
                    tot = sum(mix)
                    if tot > 0:
                        self.zmix[p] = [x / tot for x in mix]
        self._fill_minutes()
        # A PLAYER THE BOARD DOES NOT PRICE (2026-12-02; Ethan: "a lot of the final scores and shit we come up with for
        # nba isn't even bettable"): his own rates a minute ("_per_min", engine/simcourtboard.team_inputs) at his
        # minutes tonight are his projection, so the calibration pulls him to his own game as it pulls a priced man
        # to the board's (the engine's share-out alone flattened a rotation: a 19-point scorer played to 10)
        for o in (0, 1):
            for name, mk in self.proj[o].items():
                per = mk.pop("_per_min", None) if isinstance(mk, dict) else None
                p = self.index.get((o, name))
                if per and p is not None and self.target_min[p] > 0:
                    for k, v in per.items():
                        mk.setdefault(k, round(float(v) * self.target_min[p], 3))
        self.eff = [_clamp(self.mu[o] / ru.pts * lg / max(ru.eff_floor, self.pace), 0.75, 1.35) ** 0.9
                    for o in (0, 1)]

    # -- players --
    def _player(self, name, o, p) -> int:
        key = (o, name)
        if key in self.index:
            return self.index[key]
        pos = _pos(p.get("pos"))
        i = len(self.players)
        self.players.append([name, o, pos, p.get("num")])
        self.index[key] = i
        self.side_players[o].append(i)
        mins = max(0.0, float(p.get("minutes") or 0.0))
        ru = self.rules
        lg = ru.pos_rate[pos]

        def rate(k):
            return (float(p.get(k) or 0.0) * mins + PRIOR_MIN * lg[k]) / (mins + PRIOR_MIN)
        fga, fta = rate("fga"), rate("fta")
        # a try: a field-goal try, or a try fouled into free throws (the league's two and a half a fouled try)
        self.use.append(max(0.02, fga + fta / 2.5 * 0.55))
        self.tovw.append(max(0.004, rate("tov")))
        self.astw.append(max(0.004, rate("ast")))
        self.orw.append(max(0.002, rate("oreb")))
        self.drw.append(max(0.005, rate("dreb")))
        self.stlw.append(max(0.003, rate("stl")))
        self.blkw.append(max(0.001, rate("blk")))
        self.pfw.append(lg["pf"])
        ftm, ftas = float(p.get("ftm") or 0.0), float(p.get("ftas") or 0.0)
        self.ftp.append(_clamp((ftm + FT_K * ru.ft) / (ftas + FT_K), 0.4, 0.95))
        # his zones: his own tries shrunk toward his position's mix; each zone's makes toward his position's rate
        zt = [float(x or 0.0) for x in (p.get("zones") or [0.0] * 5)][:5]
        zm = [float(x or 0.0) for x in (p.get("zmade") or [0.0] * 5)][:5]
        while len(zt) < 5:
            zt.append(0.0)
        while len(zm) < 5:
            zm.append(0.0)
        n = sum(zt)
        mix = [(zt[z] + ZONE_K * ru.pos_zone[pos][z]) / (n + ZONE_K) for z in range(5)]
        # his threes a minute (the box score's) keep the share his own box says where the shot file is thin
        if p.get("fg3a") is not None and fga > 0 and n < 80:
            share3 = _clamp(float(p.get("fg3a") or 0.0) * mins / max(1.0, fga * mins + 0.0), 0.0, 0.85)
            cur3 = mix[C3] + mix[A3]
            w = n / (n + 80.0)
            want = w * cur3 + (1 - w) * share3
            # a player with no shot file who never tries a three (want 0) tries none (2026-12-02: she had kept her
            # position's share)
            if cur3 > 0 and 0 <= want < 1:
                k3, k2 = want / cur3, (1 - want) / (1 - cur3)
                mix = [mix[z] * (k3 if z >= C3 else k2) for z in range(5)]
        tot = sum(mix)
        mix = [m / tot for m in mix]
        self.zmix.append(mix)
        zfg = [_clamp((zm[z] + ZFG_K * ru.zfg[z] * ru.pos_zfg[pos][z]) / (zt[z] + ZFG_K), 0.15, 0.85)
               for z in range(5)]
        box = p.get("box_fg")
        if n <= 0 and box and len(box) == 4:
            # NO SHOT FILE (the WNBA's, 2026-12-02): her twos and her threes made as often as her box scores say,
            # each shrunk toward her position's by BOX_K tries, and spread over the zones as her position's makes
            m2, a2, m3, a3 = (max(0.0, float(x or 0.0)) for x in box)
            for zs, made, tried in (((RA, PAINT, MID), m2, a2), ((C3, A3), m3, a3)):
                share = sum(mix[z] for z in zs)
                if share <= 0:
                    continue
                pos_rate = sum(mix[z] * zfg[z] for z in zs) / share
                own = (min(made, tried) + BOX_K * pos_rate) / (tried + BOX_K)
                for z in zs:
                    zfg[z] = _clamp(zfg[z] * own / pos_rate, 0.15, 0.85)
        self.zfg.append(zfg)
        # how often he draws the foul on a try, against the league's at his zones
        exp_ftr = sum(mix[z] * ru.ftr_z[z] for z in range(5))
        own_ftr = (fta / fga) if fga > 0 else ru.ftr * exp_ftr / ru.ftr_mix
        self.fd.append(_clamp(own_ftr / max(0.02, exp_ftr) * ru.ftr_mix / ru.ftr, 0.35, 2.6))
        self.target_min.append(max(0.0, float(p.get("min") or 0.0)))
        self.plays.append(_clamp(float(p["plays"]), PLAYS_FLOOR, 1.0) if p.get("plays") is not None else 1.0)
        self.starter.append(bool(p.get("starter")))
        curve = p.get("curve")
        tmpl = ru.starter if p.get("starter") else ru.bench
        nm = ru.minutes
        if curve and len(curve) >= nm:
            w = float(p.get("curve_n") or 0.0) / (float(p.get("curve_n") or 0.0) + CURVE_K)
            own = [_clamp(float(c or 0.0), 0.0, 1.0) for c in curve[:nm]]
            cv = [w * own[m] + (1 - w) * tmpl[m] for m in range(nm)]
            cv.append(cv[nm - 1])
        else:
            cv = list(tmpl)
        self.curve.append(cv)
        self.level.append(1.0)
        self.garb.append(0.0)
        self.spots.append([s for s in (p.get("spots") or []) if isinstance(s, (list, tuple)) and len(s) >= 3])
        return i

    def _fill_minutes(self) -> None:
        """Each side's minutes to its 240: the board's for the men it projects, the rest's own shared out; each man's
        pattern scaled to his minutes; garbage time's order (the least used play most)."""
        for o in (0, 1):
            ids = self.side_players[o]
            if not ids:
                continue
            proj = self.proj[o]
            fixed = {i for i in ids if (proj.get(self.players[i][0]) or {}).get("min")}
            for i in fixed:
                self.target_min[i] = float(proj[self.players[i][0]]["min"])
            free = [i for i in ids if i not in fixed]
            have = sum(self.target_min[i] for i in fixed)
            rest = sum(self.target_min[i] for i in free)
            if free and rest > 0:
                k = max(0.0, 5.0 * self.rules.minutes - have) / rest
                for i in free:
                    self.target_min[i] *= k
            order = sorted(ids, key=lambda i: -self.target_min[i])
            n = len(order)
            for r, i in enumerate(order):
                self.garb[i] = 0.15 + 0.85 * (r / max(1, n - 1))
                area = sum(self.curve[i][:self.rules.minutes])
                if area > 0 and self.target_min[i] > 0:
                    # his share of the floor on a night he plays (his minutes tonight over his chance he plays)
                    self.level[i] = _clamp(self.target_min[i] / self.plays[i] / area, 0.05, 3.0)
                else:
                    self.level[i] = 0.02

    def pack(self) -> tuple:
        """Everything `play` reads, flat."""
        zc = []
        for mix in self.zmix:
            acc, c = 0.0, []
            for m in mix:
                acc += m
                c.append(acc)
            c[-1] = 1.0
            zc.append(tuple(c))
        th = [mix[C3] / max(1e-9, mix[C3] + mix[A3]) for mix in self.zmix]
        eff = (self.eff[0] * self.deff[0], self.eff[1] * self.deff[1])
        ru = self.rules
        seg = ru.reg / (2.0 * max(ru.pace_floor, self.pace * self.vol)) * ru.seg_share
        return (tuple(tuple(s) for s in self.side_players), tuple(self.use), tuple(self.tovw), tuple(self.astw),
                tuple(self.orw), tuple(self.drw), tuple(self.stlw), tuple(self.blkw), tuple(self.pfw),
                tuple(self.ftp), tuple(self.fd), tuple(zc), tuple(tuple(z) for z in self.zfg), tuple(th),
                tuple(tuple(c) for c in self.curve), tuple(self.level), tuple(self.garb), tuple(self.ptov),
                tuple(self.poreb), eff, tuple(self.afac), tuple(self.nsf), seg, ru,
                tuple(nightly_swing(m / pl, self.rules.minutes) for m, pl in zip(self.target_min, self.plays)),
                tuple(self.plays))


# ---- one game ----------------------------------------------------------------------------------------------------

def play(rand, M, st, rec=None):
    """One game. ``st`` (NS numbers a player) is added to; ``rec``, when given, gets every event (FIELDS). Returns
    (away points, home points, overtimes, first side to score (-1 none), regulation away, regulation home, half-time
    away, half-time home, first-quarter away, first-quarter home, the winner's deepest hole)."""
    (SIDES, USE, TOVW, ASTW, ORW, DRW, STLW, BLKW, PFW, FTP, FD, ZC, ZF, TH, CURVE, LEVEL, GARB, PTOV, POREB, EFF,
     AFAC, NSF, SEG, RU, JSD, PLAYS) = M
    # the league's game (Rules): its periods, its fouls, its clock
    NPER, FOUL_OUT_, FOUL_LIM, TVM, GARB_T, CRUNCH_T = RU.periods, RU.foul_out, RU.foul_limit, RU.tv_marks, \
        RU.garbage, RU.crunch
    TIRED_ = RU.tired
    FZ, AZ, BZ, RUB, SC, NMIN = RU.foul_z, RU.ast_z, RU.blk_z, RU.rubber, RU.shot_clock, RU.minutes
    CAP = RUBBER_CAPS.get(RU.league, RUBBER_CAP)
    n_all = len(USE)
    score = [0, 0]
    pf = [0] * n_all
    fo = [0, 0]                              # each side's men on the floor fouled out (a short bench keeps them)
    onflag = bytearray(n_all)
    since = [0.0] * n_all                    # the minutes credited to here
    enter = [0.0] * n_all                    # this stint's start (a quarter's break is a rest: each period starts one)
    jit = [math.exp(JSD[p] * 2.0 * (rand() + rand() + rand() - 1.5)) for p in range(n_all)]
    # WHO SITS TONIGHT (PLAYS): a man drawn out is never sent in, garbage time too; a side keeps five who play
    # (a man sat is sent in only when fewer than five are left). One draw a man with a chance under 1, so a league
    # that draws none plays to the bit as before.
    for p in range(n_all):
        if PLAYS[p] < 1.0 and rand() >= PLAYS[p]:
            jit[p] = 0.0
    # BOUND ONCE A GAME (2026-12-02, the lane's college slate: a game was 2.8 ms of the CPU, two fifths of it the
    # substitution step): each man's numbers the step reads every dead ball, and the eight weights the five's picks
    # read; the same numbers in the same order, so every game plays as it did.
    rost = [[(p, CURVE[p], LEVEL[p], GARB[p], jit[p]) for p in SIDES[q]] for q in (0, 1)]
    pws = [(USE[p], TOVW[p], ASTW[p], ORW[p], DRW[p], STLW[p], BLKW[p], PFW[p]) for p in range(n_all)]
    # each man's night in the passing lanes, and each side's (NIGHT: the league's own)
    afac = AFAC
    n_ast, n_side = NIGHT.get(RU.league, (0.0, 0.0))
    lfoul = LATE_FOUL.get(RU.league, LATE_FOUL_BEFORE)
    if n_ast:
        for p in range(n_all):
            w = pws[p]
            pws[p] = (w[0], w[1], w[2] * math.exp(n_ast * 2.0 * (rand() + rand() + rand() - 1.5)), w[3], w[4], w[5],
                      w[6], w[7])
    if n_side:
        afac = tuple(AFAC[o] * math.exp(n_side * 2.0 * (rand() + rand() + rand() - 1.5)) for o in (0, 1))
    # each side's night from deep and on the glass (SIDE_NIGHT: the league's own)
    zcs, poreb = ZC, POREB
    n_deep, n_glass = SIDE_NIGHT.get(RU.league, (0.0, 0.0))
    if n_deep:
        zcs = list(ZC)
        for o in (0, 1):
            t = math.exp(n_deep * 2.0 * (rand() + rand() + rand() - 1.5))
            for p in SIDES[o]:
                zc = ZC[p]
                two = zc[2]                  # his tries inside the arc (at the rim, in the paint, from midrange)
                if 0.0 < two < 1.0:
                    deep = min(0.95, (1.0 - two) * t)
                    k, kd = (1.0 - deep) / two, deep / (1.0 - two)
                    zcs[p] = (zc[0] * k, zc[1] * k, 1.0 - deep, 1.0 - deep + (zc[3] - two) * kd, 1.0)
    if n_glass:
        g = [math.exp(n_glass * 2.0 * (rand() + rand() + rand() - 1.5)) for o in (0, 1)]
        poreb = tuple(POREB[o] * g[o] / (POREB[o] * g[o] + (1.0 - POREB[o]) * g[1 - o]) for o in (0, 1))
    # the night's whistle (WHISTLE: the league's own): both sides' fouls by one draw
    wh = WHISTLE.get(RU.league, 0.0)
    if wh:
        f = math.exp(wh * 2.0 * (rand() + rand() + rand() - 1.5))
        FZ = tuple(z * f for z in FZ)
        NSF = (NSF[0] * f, NSF[1] * f)
    hyst = HYST
    # this game's own pace (three uniforms: near normal), both sides alike
    SEG = SEG * math.exp(-PACE_SD.get(RU.league, GAME_PACE_SD) * 2.0 * (rand() + rand() + rand() - 1.5))
    on = [[], []]
    W = [[None] * 8, [None] * 8]             # the five's weights: use, tov, ast, oreb, dreb, stl, blk, pf
    WT = [[0.0] * 8, [0.0] * 8]
    last_sub = [-INF, -INF]
    first = -1
    deep = [0, 0]
    per = 0
    base = 0.0
    tipw = 0
    ra = rh = h1a = h1h = q1a = q1h = 0
    plen = RU.period
    clock = RU.period
    tf = [0, 0]                              # team fouls this period
    tf2 = [0, 0]                             # ... in its last two minutes

    def now():
        return base + plen - clock

    def setw(q):
        wq, tq = W[q], WT[q]
        for k, w in enumerate(zip(*[pws[p] for p in on[q]])):
            wq[k] = w
            tq[k] = sum(w)

    def pick(q, k, skip=-1):
        w = W[q][k]
        f = on[q]
        if skip < 0:
            x = rand() * WT[q][k]
            p = -1
            for p, wj in zip(f, w):
                x -= wj
                if x <= 0.0:
                    return p
            return p
        tot = WT[q][k]
        for p, wj in zip(f, w):
            if p == skip:
                tot -= wj
        x = rand() * tot
        last = -1
        for p, wj in zip(f, w):
            if p == skip:
                continue
            last = p
            x -= wj
            if x <= 0.0:
                return p
        return last

    def credit(q, t):
        for p in on[q]:
            if t > since[p]:
                st[p * NS + MIN] += t - since[p]
            since[p] = t

    def subs(q, force=False):
        """Side ``q``'s five for this moment: each man's share of the floor at this minute, his minutes, a tired
        man and a man in foul trouble sat, garbage time the reserves'."""
        t = base + plen - clock
        if not force and fo[q]:
            force = True
        if not force and t - last_sub[q] < SUB_GAP:
            return
        last_sub[q] = t
        mb = NMIN if per > NPER else min(NMIN - 1, int(t // 60.0))
        margin = score[q] - score[1 - q]
        am = margin if margin >= 0 else -margin
        late = per >= NPER
        garbage = late and any(clock <= c and am >= m for c, m in GARB_T)
        crunch = late and clock <= CRUNCH_T[0] and am <= CRUNCH_T[1]
        lim = FOUL_LIM[min(per, NPER) - 1]
        cand = []
        for p, cv, lv, gv, jt in rost[q]:
            fp = pf[p]
            if fp >= FOUL_OUT_:
                continue
            s = (gv if garbage else cv[mb] * lv) * jt
            if onflag[p]:
                s *= hyst
                if not crunch:
                    stint = t - enter[p]
                    for cut, k in TIRED_:
                        if stint > cut:
                            s *= k
            if fp >= lim and not (crunch and fp < FOUL_OUT_ - 1):
                s *= 0.12
            cand.append((s, p))
        if len(cand) < 5:
            # fewer than five left: the last men fouled out stay (the rule)
            out = sorted((p for p in SIDES[q] if pf[p] >= FOUL_OUT_), key=lambda p: pf[p])
            cand += [(0.0, p) for p in out[:5 - len(cand)]]
        cand.sort(reverse=True)
        five = [p for _s, p in cand[:5]]
        if set(five) == set(on[q]):
            return
        credit(q, t)
        for p in on[q]:
            onflag[p] = 0
        keep = [p for p in on[q] if p in five]
        new = keep + [p for p in five if p not in keep]
        for p in new:
            if not onflag[p] and p not in keep:
                since[p] = t
                enter[p] = t
            onflag[p] = 1
        on[q] = new
        fo[q] = sum(1 for p in new if pf[p] >= FOUL_OUT_)
        setw(q)
        if rec is not None:
            rec.append([t, per, CHANGE, q, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, list(new)])

    def scored(o, pts):
        nonlocal first
        score[o] += pts
        if first < 0:
            first = o
        for p in on[o]:
            st[p * NS + PM] += pts
        for p in on[1 - o]:
            st[p * NS + PM] -= pts
        hole = score[1] - score[0]                   # side 0's hole; side 1's is its negative
        if hole > deep[0]:
            deep[0] = hole
        if -hole > deep[1]:
            deep[1] = -hole

    def foul(q, p, drawn, kind, flag=0):
        """A personal foul on ``p`` of side ``q`` (a team foul too, but an offensive one)."""
        if p >= 0:
            pf[p] += 1
            st[p * NS + PF] += 1
            if pf[p] == FOUL_OUT_:
                fo[q] += 1
        if kind != OFFENSIVE_F:
            tf[q] += 1
            if clock <= 120.0:
                tf2[q] += 1
        if rec is not None:
            rec.append([now(), per, FOUL, q, p, drawn, kind, 0, 0, 0, 0, score[0], score[1], flag, 0])

    def bonus(q) -> int:
        """The shots side ``q``'s next defensive foul away from a shot gives: 2 (two shots), 1 (the one-and-one: a
        second only if the first goes in) or 0 (the ball out of bounds). The NBA: two from a quarter's fifth team
        foul (an overtime's fourth) or the last two minutes' second. College: the one-and-one from a half's seventh,
        two from its tenth (a half's fouls run on into overtime). Read before the foul is counted."""
        if RU.double is None:
            lim = RU.bonus if per <= NPER else RU.bonus_ot
            return 2 if tf[q] >= lim or (RU.last_two and clock <= 120.0 and tf2[q] >= 1) else 0
        return 2 if tf[q] >= RU.double else 1 if tf[q] >= RU.bonus else 0

    # ---- the possessions ----
    o = 0
    while True:
        per += 1
        plen = RU.period if per <= NPER else RU.ot
        clock = plen
        if per <= NPER or not RU.fouls_into_ot:
            tf[0] = tf[1] = tf2[0] = tf2[1] = 0
        if per == 1 or per > NPER:
            o = 0 if rand() < 0.5 else 1
            if per == 1:
                tipw = o
        else:
            o = (1 - tipw) if per in (2, 3) else tipw
        last_sub[0] = last_sub[1] = -INF
        if per == 1:
            for q in (0, 1):
                cand = sorted(((CURVE[p][0] * LEVEL[p] * jit[p], p) for p in SIDES[q]), reverse=True)
                on[q] = [p for _s, p in cand[:5]]
                for p in on[q]:
                    onflag[p] = 1
                    since[p] = 0.0
                setw(q)
        else:
            subs(0, True)
            subs(1, True)
            for q in (0, 1):
                for p in on[q]:
                    enter[p] = base
        if rec is not None:
            rec.append([base, per, START, -1, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, 0])
            for q in (0, 1):
                rec.append([base, per, CHANGE, q, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, list(on[q])])
            if per == 1 or per > NPER:
                rec.append([base, per, JUMP, o, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, 0])
        dead = False
        tv = [True] * len(TVM)
        trans = False
        cont = False
        sideout = False
        while clock > 0.0:
            d = 1 - o
            if dead:
                dead = False
                timeout = False
                for k in range(len(TVM)):
                    if tv[k] and clock <= TVM[k] and per <= NPER:
                        tv[k] = False
                        timeout = True
                if timeout and rec is not None:
                    rec.append([now(), per, TIMEOUT, -1, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, 0])
                subs(0, timeout)
                subs(1, timeout)
            lead = score[o] - score[d]
            late = per >= NPER
            # THE SIDE BEHIND FOULS LATE (the side ahead would run the clock out): by the lead it chases, from a time
            # off the shot clock or a set time, at each possession with its chance (LATE_FOUL: the league's own)
            if late and not cont and 1 <= lead <= len(lfoul) and clock <= max(SC + lfoul[lead - 1][0],
                                                                                lfoul[lead - 1][1]) and (
                    lfoul[lead - 1][2] >= 1.0 or rand() < lfoul[lead - 1][2]):
                used = 1.0 + 3.0 * rand()
                if used >= clock:
                    clock = 0.0
                    break
                clock -= used
                fouler = pick(d, 7)
                fouled = pick(o, 0)
                in_bonus = bonus(d)
                foul(d, fouler, fouled, TAKE_F, F_TAKE)
                dead = True
                sideout = False
                if in_bonus:
                    o, cont, trans = _free_throws(o, fouled, 2, rand, st, rec, FTP, scored, now, per, score, pick,
                                                  poreb, in_bonus == 1, RU.oreb)
                else:
                    sideout = True
                continue
            # how long the possession runs
            if cont:
                dur = 2.0 + 6.0 * rand()
            elif sideout:
                dur = SEG * (0.25 + 0.5 * rand())
            elif trans:
                dur = SEG * (0.2 + 0.45 * rand())
            else:
                # a half-court possession: most near the pace's own length, none past the shot clock
                dur = SEG * (0.35 + 0.65 * (rand() + rand()))
            if late and lead > 0 and clock <= 2.0 * SC:
                dur = max(dur, min(SC - 2.0, clock - 0.5))
            elif late and -3 <= lead < 0 and clock <= SC and not cont:
                # a basket behind with the shot clock off: the last shot, for the tie or the lead
                dur = max(0.3, clock - 0.8 - 2.0 * rand())
            elif late and lead < 0 and clock <= 60.0:
                dur = min(dur, 3.0 + 6.0 * rand())
            buzzer = heave = False
            if dur >= clock:
                if late and lead > 0 and clock <= SC:
                    clock = 0.0                      # the side ahead holds it to the end
                    break
                if clock < 1.5:
                    if rand() < 0.6:
                        clock = 0.0
                        break
                    heave = True
                    dur = clock
                else:
                    dur = clock - 0.3 - min(0.9, 0.3 * clock) * rand()
                buzzer = True
            clock -= dur
            was_cont, was_trans = cont, trans
            cont = trans = sideout = False
            x = rand()
            ptov = PTOV[o] * (0.4 if was_cont else 1.0)
            if not heave and x < ptov:
                # A TURNOVER (a steal, or a dead ball: an offensive foul among them)
                who = pick(o, 1)
                st[who * NS + TOV] += 1
                if rand() < STEAL_SHARE:
                    thief = pick(d, 5)
                    st[thief * NS + STL] += 1
                    trans = True
                    # drawn whether or not the game is recorded: a replay must draw what the game it replays drew
                    kind = BAD_PASS if rand() < 0.55 else LOST_BALL
                    if rec is not None:
                        rec.append([now(), per, TURNOVER, o, who, thief, kind, 0, 0, 0, 0, score[0], score[1], 0, 0])
                else:
                    dead = True
                    if rand() < OFF_FOUL:
                        foul(o, who, pick(d, 4), OFFENSIVE_F)
                        kind = OFF_FOUL_TOV
                    else:
                        kind = TRAVEL if rand() < 0.4 else OUT_OF_BOUNDS
                    if rec is not None:
                        rec.append([now(), per, TURNOVER, o, who, -1, kind, 0, 0, 0, 0, score[0], score[1], 0, 0])
                o = d
                continue
            if not heave and not buzzer and x < ptov + NSF[o]:
                # A DEFENSIVE FOUL AWAY FROM THE SHOT: two shots in the bonus, else the ball back on the side
                fouler = pick(d, 7)
                fouled = pick(o, 0)
                in_bonus = bonus(d)
                foul(d, fouler, fouled, PERSONAL_F if rand() < 0.8 else LOOSE_F)
                dead = True
                if in_bonus:
                    o, cont, trans = _free_throws(o, fouled, 2, rand, st, rec, FTP, scored, now, per, score, pick,
                                                  poreb, in_bonus == 1, RU.oreb)
                else:
                    sideout = True                   # the same possession goes on from the side
                continue
            # A TRY
            p = pick(o, 0)
            if heave:
                z = A3
            elif was_cont and rand() < PUTBACK:
                z = RA
            elif late and lead == -3 and clock <= 25.0 or late and lead <= -4 and clock <= 45.0 and rand() < 0.7:
                z = C3 if rand() < TH[p] else A3
            else:
                y = rand()
                zc = zcs[p]
                z = 0
                while z < 4 and zc[z] < y:
                    z += 1
            three = z >= C3
            fouled = not heave and rand() < FZ[z] * FD[p]
            if heave:
                pm = 0.04
            else:
                pm = ZF[p][z] * EFF[o] * (1.0 - RUB * (lead if -CAP <= lead <= CAP else CAP if lead > 0 else -CAP))
                if fouled:
                    pm *= FOULED_MAKE
                elif buzzer:
                    pm *= 0.85
                if pm > 0.92:
                    pm = 0.92
            made = rand() < pm
            flag = (F_FOULED if fouled else 0) | (F_PUTBACK if was_cont and z == RA else 0) | \
                (F_BREAK if was_trans else 0) | (F_BUZZER if buzzer else 0) | (F_HEAVE if heave else 0)
            if fouled:
                fouler = pick(d, 7)
                foul(d, fouler, p, SHOOTING_F)
                dead = True
            if made:
                pts = 3 if three else 2
                st[p * NS + FGM] += 1
                st[p * NS + FGA] += 1
                st[p * NS + PTS] += pts
                if three:
                    st[p * NS + TPM] += 1
                    st[p * NS + TPA] += 1
                helper = -1
                if not (was_cont and z == RA) and rand() < AZ[z] * afac[o]:
                    helper = pick(o, 2, p)
                    if helper >= 0:
                        st[helper * NS + AST] += 1
                scored(o, pts)
                if rec is not None:
                    rec.append([now(), per, SHOT, o, p, helper, z, 1, pts, 0, 0, score[0], score[1], flag, 0])
                if fouled:
                    o, cont, trans = _free_throws(o, p, 1, rand, st, rec, FTP, scored, now, per, score, pick,
                                                  poreb, False, RU.oreb)
                else:
                    o = d
                    if rand() < TIMEOUT_AFTER_MAKE:
                        dead = True
                continue
            if fouled:
                # missed while fouled: no field-goal try, two shots (three from deep)
                o, cont, trans = _free_throws(o, p, 3 if three else 2, rand, st, rec, FTP, scored, now, per, score,
                                              pick, poreb, False, RU.oreb)
                continue
            st[p * NS + FGA] += 1
            if three:
                st[p * NS + TPA] += 1
            blocker = -1
            if not heave and rand() < BZ[z]:
                blocker = pick(d, 6)
                st[blocker * NS + BLK] += 1
            if rec is not None:
                rec.append([now(), per, SHOT, o, p, blocker, z, 0, 0, 0, 0, score[0], score[1], flag, 0])
            if clock <= 0.0:
                break
            # THE REBOUND
            off = rand() < poreb[o]
            if rand() < TEAM_REB:
                rb = -1
            else:
                rb = pick(o, 3) if off else pick(d, 4)
                st[rb * NS + (OREB if off else DREB)] += 1
                st[rb * NS + REB] += 1
            if rec is not None:
                rec.append([now(), per, REBOUND, o if off else d, rb, -1, 1 if off else 0, 0, 0, 0, 0, score[0],
                            score[1], 0, 0])
            if off:
                cont = True
            else:
                o = d
        # the period is over: every man's minutes to its end
        t_end = base + plen
        clock = 0.0
        for q in (0, 1):
            credit(q, t_end)
        if rec is not None:
            rec.append([t_end, per, END, -1, -1, -1, 0, 0, 0, 0, 0, score[0], score[1], 0, 0])
        if per == 1:
            q1a, q1h = score[0], score[1]
        if per == RU.half:
            h1a, h1h = score[0], score[1]
        if per == NPER:
            ra, rh = score[0], score[1]
        base += plen
        if per >= NPER and score[0] != score[1]:
            break
        if per >= NPER + 8:
            # eight overtimes level (never in either game): a coin decides
            scored(0 if rand() < 0.5 else 1, 1)
            break
    w = 1 if score[1] > score[0] else 0
    return (score[0], score[1], max(0, per - NPER), first, ra, rh, h1a, h1h, q1a, q1h, deep[w])


def _free_throws(o, p, n, rand, st, rec, FTP, scored, now, per, score, pick, POREB, oneone=False,
                 lg_oreb=LEAGUE_OREB):
    """A trip of ``n`` shots for ``p`` of side ``o``; returns (the side with the ball after it, an offensive rebound's
    put-back to come, a fast break). ``oneone``: college's one-and-one, the second only if the first goes in (the
    record carries the trip's size as it turned out: 2, or 1 after a missed front end)."""
    made = False
    fp = FTP[p]
    k = 0
    while k < n:
        k += 1
        made = rand() < fp
        st[p * NS + FTA] += 1
        if made:
            st[p * NS + FTM] += 1
            st[p * NS + PTS] += 1
            scored(o, 1)
        if rec is not None:
            rec.append([now(), per, FT, o, p, -1, k, 1 if made else 0, 1 if made else 0, 0, 0, score[0], score[1], 0,
                        n if not oneone else 2 if k == 2 or made else 1])
        if oneone and not made:
            break
    d = 1 - o
    if made:
        return d, False, False
    # the last one missed: a scramble for it
    off = rand() < FT_OREB * POREB[o] / lg_oreb
    if rand() < TEAM_REB:
        rb = -1
    else:
        rb = pick(o, 3) if off else pick(d, 4)
        st[rb * NS + (OREB if off else DREB)] += 1
        st[rb * NS + REB] += 1
    if rec is not None:
        rec.append([now(), per, REBOUND, o if off else d, rb, -1, 1 if off else 0, 0, 0, 0, 0, score[0], score[1], 0,
                    0])
    return (o, True, False) if off else (d, False, False)


# ---- many games --------------------------------------------------------------------------------------------------

def _rng_for(base: int, i: int) -> random.Random:
    return random.Random(base * 1_000_003 + i)


def base_seed(home: str, away: str, date: str = "") -> int:
    """A match's seed: the same game from the same inputs on every run and machine."""
    h = hashlib.sha256(f"simcourt|{SEED}|{date}|{away}|{home}".encode()).hexdigest()
    return int(h[:12], 16)


#: A player's lines kept from every game.
TRACK = (MIN, PTS, REB, AST, TPM, STL, BLK, TOV, FGA, FTA, OREB, PF, PM)


class Runs:
    """TRIALS games' results: the score, how it ended, who scored first, and every player's lines."""

    def __init__(self, n_players: int):
        self.away = array("h")
        self.home = array("h")
        self.ot = array("b")
        self.first = array("b")
        self.reg = (array("h"), array("h"))
        self.h1 = (array("h"), array("h"))
        self.q1 = (array("h"), array("h"))
        self.deep = array("b")
        self.lines = {}
        self.n_players = n_players

    def track(self, pairs) -> None:
        for p in pairs:
            self.lines.setdefault(p, array("h"))

    def add(self, res, st: list) -> None:
        a, h, ot, first, ra, rh, ha, hh, qa, qh, deep = res
        self.away.append(a)
        self.home.append(h)
        self.ot.append(min(ot, 120))
        self.first.append(first)
        self.reg[0].append(ra)
        self.reg[1].append(rh)
        self.h1[0].append(ha)
        self.h1[1].append(hh)
        self.q1[0].append(qa)
        self.q1[1].append(qh)
        self.deep.append(min(deep, 120))
        for (p, s), arr in self.lines.items():
            v = st[p * NS + s]
            arr.append(int(round(v)) if s == MIN else int(v))

    def __len__(self):
        return len(self.home)


def simulate(match: Match, trials: int, base: int, start: int = 0, track=None, budget: float | None = None) -> Runs:
    """`trials` games from seeds base+start.., each from its own generator so any one can be played again
    (`replay`). ``track``: the (player, stat) lines to keep; None keeps every player's."""
    M = match.pack()
    n = len(match.players)
    runs = Runs(n)
    runs.start = start
    if track is None:
        track = [(p, s) for p in range(n) for s in TRACK]
    runs.track(track)
    zero = [0] * (n * NS)
    st = list(zero)
    t0 = time.monotonic()
    for i in range(start, start + trials):
        st[:] = zero
        runs.add(play(_rng_for(base, i).random, M, st), st)
        if budget is not None and (i - start) % 250 == 249 and time.monotonic() - t0 > budget:
            break
    return runs


_mean = S._mean
_quantile = S._quantile


def _avg(runs: Runs, p: int, s: int) -> float | None:
    arr = runs.lines.get((p, s))
    return _mean(arr) if arr is not None and len(arr) else None


def measure(runs: Runs, total: float) -> tuple:
    """(home wins, over the total, away points, home points) across ``runs``."""
    n = len(runs) or 1
    hw = sum(1 for a, h in zip(runs.away, runs.home) if h > a)
    over = sum(1 for a, h in zip(runs.away, runs.home) if a + h > total)
    return hw / n, over / n, _mean(runs.away), _mean(runs.home)


def calibrate(match: Match, base: int, rounds: int = CAL_ROUNDS, trials: int = CAL_TRIALS, first: int = 0) -> list:
    """Each side's shooting and the game's pace to the market's win and total, and every player the board projects to
    his projection (his minutes too). Each round plays `trials` games (seeds apart from the main run's) and moves every
    number part of the way; returns what each round measured.

    THE MARKET THROUGH ITS OWN YARDSTICK: the games played give a margin and a total with their own spread; the means
    that would win and go over as the market says (`_phi_inv` of its chances on those spreads) are set beside the
    means that win and go over as the games did; each side's points move by the difference, three parts of it by its
    shooting and one by the pace."""
    notes = []
    for rnd in range(rounds):
        runs = simulate(match, trials, base, start=10_000_000 + (first + rnd) * 100_000)
        n = len(runs)
        pw, po, ma, mh = measure(runs, match.total)
        marg = [runs.home[i] - runs.away[i] for i in range(n)]
        tot = [runs.home[i] + runs.away[i] for i in range(n)]
        sd_m, sd_t = max(6.0, S._spread(marg)), max(8.0, S._spread(tot))
        notes.append({"round": rnd + 1, "p_home": round(pw, 4), "p_over": round(po, 4), "away": round(ma, 2),
                      "home": round(mh, 2), "eff": [round(e, 4) for e in match.eff], "vol": round(match.vol, 4)})
        dm = sd_m * (_phi_inv(match.p_home_target) - _phi_inv(_clamp(pw, 0.01, 0.99)))
        dt = sd_t * (_phi_inv(match.p_over_target) - _phi_inv(_clamp(po, 0.01, 0.99)))
        t_got = max(1.0, ma + mh)
        # the total: a quarter of its move by the pace, the rest by both sides' shooting
        r_tot = _clamp((t_got + dt) / t_got, 0.7, 1.4)
        match.vol = _clamp(match.vol * r_tot ** 0.25, 0.8, 1.25)
        k_tot = r_tot ** 0.65
        # the margin: half its move each way through the shooting, at a gain past a lead's pull back (RUBBER)
        half = _clamp(MARGIN_GAIN * dm / t_got, -0.25, 0.25)
        match.eff[1] = _clamp(match.eff[1] * k_tot * math.exp(half), 0.6, 1.6)
        match.eff[0] = _clamp(match.eff[0] * k_tot * math.exp(-half), 0.6, 1.6)
        for o in (0, 1):
            _pull_players(match, o, runs, first + rnd)
    return notes


#: How much a side's shooting moves for a point of margin wanted, against its share of the total (a side shooting
#: better builds a lead that a lead's pull back then trims: the step is larger than the points alone say).
MARGIN_GAIN = 1.5
#: How far a player's own numbers move toward the board's projection in one round, and their bounds.
PULL_DAMP = 0.8
#: A man's minutes answer his share of the floor steeply where two men want one place in the rotation (the tenth
#: man's place goes whole to whichever is ahead that night), so his share moves a step that shrinks round by round
#: (a quarter, an eighth, a twelfth ...): a fixed step swung the place between the two from round to round (10th and
#: 11th men wanting 8 and 4 minutes played 14 and 1, then 3 and 8).
MIN_PULL = 0.4
MIN_STEP = 0.25


def _pull_players(match: Match, o: int, runs: Runs, rnd: int = 0) -> None:
    """Every player the board projects pulled toward his minutes (his share of the floor), his points (his tries),
    his rebounds at both ends, assists, threes (his tries' mix), steals, blocks and turnovers, part of the way.
    ``rnd``: the calibration's round (the minutes' step shrinks with it)."""
    proj = match.proj[o]
    step = MIN_STEP / (1.0 + max(0, rnd))
    for p in match.side_players[o]:
        want = match.target_min[p]
        got = _avg(runs, p, MIN)
        if want > 0.5 and got:
            k = _clamp((want * 60.0 / max(30.0, got)) ** MIN_PULL, 1.0 / (1.0 + step), 1.0 + step)
            match.level[p] = _clamp(match.level[p] * k, 0.02, 6.0)
    if not proj:
        return
    for name, mk in proj.items():
        p = match.index.get((o, name))
        if p is None:
            continue
        for market, s, arrs in (("pts", PTS, (match.use,)), ("reb", REB, (match.orw, match.drw)),
                                ("ast", AST, (match.astw,)), ("stl", STL, (match.stlw,)),
                                ("blk", BLK, (match.blkw,)), ("tov", TOV, (match.tovw,))):
            want = mk.get(market)
            got = _avg(runs, p, s)
            if want is None or got is None or float(want) <= 0.05 or got <= 0.05:
                continue
            k = _clamp((float(want) / got) ** PULL_DAMP, 0.7, 1.4)
            for arr in arrs:
                arr[p] = _clamp(arr[p] * k, 0.001, 5.0)
        want = mk.get("fg3m")
        got = _avg(runs, p, TPM)
        if want is not None and got and float(want) > 0.05 and got > 0.05:
            # his threes by the share of his tries from deep (the twos give way)
            k = _clamp((float(want) / got) ** PULL_DAMP, 0.7, 1.4)
            mix = match.zmix[p]
            three = mix[C3] + mix[A3]
            new3 = _clamp(three * k, 0.0, 0.9)
            if 0 < three < 1:
                k3, k2 = new3 / three, (1 - new3) / (1 - three)
                match.zmix[p] = [mix[z] * (k3 if z >= C3 else k2) for z in range(5)]


#: THE GAME SHOWN READS LIKE THE TYPICAL LINES (2026-12-02; Ethan: the NBA's final scores "isn't even bettable bc it's
#: so wonky"): every man with KEY_MIN minutes a game is matched on his points, and on his rebounds and assists where he
#: gets KEY_REB and KEY_AST. Matched on six lines (each side's two leading scorers and its leading rebounder), the
#: rotation's other men sat 4.0 points from their typical lines in the game shown and one in eight was 8 or more off
#: (eleven real 2025-26 games, rosters as of that morning); on every rotation line 3.2, one in thirteen, the final as
#: near its median as before.
KEY_MIN = 12.0
KEY_REB = 4.0
KEY_AST = 3.0


def _key_players(match: Match, runs: Runs) -> list:
    """The lines the median game is matched on: every rotation man's points, and his rebounds and assists where they
    are a part of his game (KEY_MIN, KEY_REB, KEY_AST)."""
    out = []
    for o in (0, 1):
        for p in match.side_players[o]:
            if (_avg(runs, p, MIN) or 0.0) / 60.0 < KEY_MIN:
                continue
            out.append((p, PTS))
            if (_avg(runs, p, REB) or 0.0) >= KEY_REB:
                out.append((p, REB))
            if (_avg(runs, p, AST) or 0.0) >= KEY_AST:
                out.append((p, AST))
    return [k for k in out if k in runs.lines]


def pick_game(runs: Runs, keys: list, members: list, around: list | None = None, ending: bool = False,
              aim: dict | None = None) -> int | None:
    """Of the games in ``members``, the median one: nearest the median margin and total, then nearest each key
    line's median (engine/simgame.pick_game's rule). ``ending``: the way most of them end counts too (an overtime game
    is a step further from a typical game most of which end in regulation). ``aim``: a tail kind's score to sit
    nearest (simgame.tail_cut), the rest matched to the games nearest it."""
    if not members:
        return None
    pool = S.aim_pool(runs, members, aim) if aim else members if around is None else around
    pm = [runs.home[i] - runs.away[i] for i in pool]
    pt = [runs.home[i] + runs.away[i] for i in pool]
    mm, mt = _quantile(sorted(pm), 0.5), _quantile(sorted(pt), 0.5)
    if aim:
        mm, mt = aim.get("margin", mm), aim.get("total", mt)
    sm, stt = S._spread(pm), S._spread(pt)
    cols = []
    for k in keys:
        arr = runs.lines[k]
        vals = [arr[i] for i in pool]
        cols.append((arr, _quantile(sorted(vals), 0.5), S._spread(vals)))
    extra = 0
    if ending:
        extra = 1 if sum(1 for i in pool if runs.ot[i]) * 2 > len(pool) else 0
    best, best_d = None, None
    for i in members:
        m, tt = runs.home[i] - runs.away[i], runs.home[i] + runs.away[i]
        dd = ((m - mm) / sm) ** 2 + ((tt - mt) / stt) ** 2
        if ending and bool(runs.ot[i]) != bool(extra):
            dd += 0.3
        if best_d is not None and dd > best_d:
            continue
        if cols:
            dd += 0.35 * sum(((arr[i] - med) / sd) ** 2 for arr, med, sd in cols) / len(cols)
        if best_d is None or dd < best_d:
            best, best_d = i, dd
    return best


#: A basketball blowout: the favourite by 15 or more, however much the edge allows (simgame.tail_cut). It was 20: on
#: a near pick'em that is a one-in-twenty margin no alternate spread lists; 15 is a one-in-ten.
BLOWOUT_BY = 15


def kinds(runs: Runs, fav: int) -> dict:
    """The games each replay is chosen from: ``{kind: (indexes, share, aim)}`` — the typical game (the favourite's
    wins), the upset, the nail-biter (three points or fewer, or overtime), the shootout and the grinder (the top and
    bottom fifth of points), the blowout (the favourite's biggest fifth of wins, 15 or more) and the comeback (a win
    from fifteen down); ``aim``, a tail kind's cut and the score its game shown sits nearest (simgame.tail_kinds)."""
    n = len(runs)
    idx = range(n)
    fav_wins = [i for i in idx if (runs.home[i] > runs.away[i]) == bool(fav)]
    dog_wins = [i for i in idx if (runs.home[i] > runs.away[i]) != bool(fav)]
    share = (lambda xs: len(xs) / n if n else 0.0)
    close = [i for i in idx if abs(runs.home[i] - runs.away[i]) <= 3 or runs.ot[i]]
    tails = S.tail_kinds(runs, fav, blow_word=BLOWOUT_BY)
    back = [i for i in idx if runs.deep[i] >= 15]
    out = {"typical": (fav_wins, share(fav_wins), None), "upset": (dog_wins, share(dog_wins), None),
           "thriller": (close, share(close), None)}
    for kind, tail in (("shootout", "fest"), ("grinder", "low"), ("blowout", "blow")):
        members, aim = tails[tail]
        out[kind] = (members, share(members), aim)
    out["comeback"] = (back, share(back), None)
    return out


# ---- the game shown ----------------------------------------------------------------------------------------------

def win_prob(elapsed: float, away: int, home: int, mu_a: float, mu_h: float, sd: float = 12.5,
             reg: float = REG) -> float:
    """The home side's chance from the score and the clock: the points still to come at each side's rate over the
    minutes left, their margin's spread shrinking with the time (a tie going to overtime at even odds). ``reg``: the
    game's regulation seconds (2880 in the NBA, 2400 in college)."""
    left = max(0.0, reg - elapsed) / reg
    m = home - away
    if left <= 0.0:
        return 1.0 if m > 0 else 0.0 if m < 0 else 0.5
    mean = m + (mu_h - mu_a) * left
    s = sd * math.sqrt(left)
    return _clamp(_phi((mean) / max(0.6, s)), 0.0, 1.0)


#: A try's words on the page (the feed's own labels, js/hoopscast reads them), by zone; a few by who takes it.
SHOT_WORDS = ("Layup Shot", "Driving Layup Shot", "Dunk Shot", "Alley Oop Dunk Shot", "Tip Shot",
              "Putback Layup Shot", "Driving Finger Roll Layup Shot", "Floating Jump Shot", "Hook Shot",
              "Turnaround Hook Shot", "Jump Shot", "Pullup Jump Shot", "Fadeaway Jump Shot", "Step Back Jump Shot",
              "Turnaround Jump Shot", "Running Pull-Up Jump Shot", "Driving Floating Jump Shot", "Jump Bank Shot")
_WORDS_BY = {
    RA: {"G": ((1, 0.4), (0, 0.25), (6, 0.2), (2, 0.15)), "F": ((2, 0.35), (1, 0.3), (0, 0.25), (6, 0.1)),
         "C": ((2, 0.5), (0, 0.3), (8, 0.1), (1, 0.1))},
    PAINT: {"G": ((7, 0.45), (16, 0.3), (1, 0.25)), "F": ((7, 0.3), (14, 0.3), (8, 0.2), (1, 0.2)),
            "C": ((8, 0.45), (9, 0.3), (14, 0.25))},
    MID: {"G": ((11, 0.4), (10, 0.25), (13, 0.2), (12, 0.15)), "F": ((10, 0.35), (12, 0.25), (14, 0.25),
                                                                       (11, 0.15)),
          "C": ((14, 0.4), (10, 0.35), (12, 0.25))},
    C3: {"G": ((10, 0.8), (11, 0.2)), "F": ((10, 0.9), (11, 0.1)), "C": ((10, 1.0),)},
    A3: {"G": ((10, 0.4), (11, 0.3), (13, 0.2), (15, 0.1)), "F": ((10, 0.65), (11, 0.2), (13, 0.15)),
         "C": ((10, 0.85), (11, 0.15))},
}
#: Hits nobody counts are not drawn; the page's game clock reads these moments.
DESC_PUTBACK = (4, 5)


def _choose_word(rng, z, pos, flag, helped) -> int:
    if flag & F_PUTBACK:
        return DESC_PUTBACK[0 if rng.random() < 0.45 else 1]
    if z == RA and helped and pos != "G" and rng.random() < 0.12:
        return 3
    pairs = _WORDS_BY[z].get(pos) or _WORDS_BY[z]["F"]
    x, acc = rng.random() * sum(w for _k, w in pairs), 0.0
    for k, w in pairs:
        acc += w
        if x <= acc:
            return k
    return pairs[-1][0]


def decorate(match: Match, plays: list, rand_obj) -> list:
    """Each try's spot on the floor (one of his own from the zone, else the zone's) and its words; drawn after the
    game from its own generator, so they never move the score."""
    by_zone: dict = {}
    for p, spots in enumerate(match.spots):
        for s in spots:
            try:
                z = int(s[2]) if not isinstance(s[2], str) else ZONES.index(s[2])
            except (ValueError, TypeError):
                continue
            by_zone.setdefault((p, z), []).append((float(s[0]), float(s[1])))
    for r in plays:
        if r[2] != SHOT:
            continue
        p, z = r[4], r[6]
        own = by_zone.get((p, z))
        if own and not r[13] & F_HEAVE:
            x, y = own[int(rand_obj.random() * len(own))]
            x += (rand_obj.random() - 0.5) * 8.0
            y += (rand_obj.random() - 0.5) * 8.0
        elif r[13] & F_HEAVE:
            x, y = (rand_obj.random() - 0.5) * 300.0, 380.0 + 300.0 * rand_obj.random()
        else:
            x, y = zone_spot(z, rand_obj, match.rules.three)
        r[9], r[10] = round(x, 1), round(y, 1)
        r[14] = _choose_word(rand_obj, z, match.players[p][2], r[13], r[5] >= 0 and r[7] == 1)
    return plays


def replay(match: Match, base: int, i: int) -> dict:
    """Game ``i`` again, every event recorded and each try placed on the floor, with the home side's chance after
    every scoring play and both box scores."""
    M = match.pack()
    st = [0] * (len(match.players) * NS)
    rec: list = []
    res = play(_rng_for(base, i).random, M, st, rec)
    a, h, ot, first = res[0], res[1], res[2], res[3]
    decorate(match, rec, random.Random(base * 7919 + i))
    mu_a, mu_h = match.mu
    ru = match.rules
    wp = []
    last_min = -1
    for r in rec:
        t_, k_ = r[0], r[2]
        if k_ in (START, END) or (k_ in (SHOT, FT) and r[8]) or int(t_ // 60) != last_min:
            if r[1] <= ru.periods:
                w = win_prob(t_, r[11], r[12], mu_a, mu_h, ru.wp_sd, ru.reg)
            else:
                w = 1.0 if r[12] > r[11] else 0.0 if r[11] > r[12] else 0.5
            if k_ == END and r is rec[-1]:
                w = 1.0 if h > a else 0.0
            wp.append([round(t_, 1), int(round(w * 1000))])
            last_min = int(t_ // 60)
    rows = []
    for r in rec:
        k_ = r[2]
        r[0] = round(r[0], 1)
        if k_ == CHANGE:
            rows.append([r[0], r[1], k_, r[3], r[14]])
        elif k_ in (START, END, JUMP, TIMEOUT):
            rows.append([r[0], r[1], k_, r[3], r[11], r[12]])
        else:
            rows.append(r[:15])
    box = {}
    for p in range(len(match.players)):
        line = [int(round(v)) for v in st[p * NS:(p + 1) * NS]]
        if any(line):
            box[str(p)] = line
    return {"seed": i, "away": a, "home": h, "ot": int(ot), "first": first, "plays": rows, "box": box, "wp": wp,
            "starters": [[p for p in match.side_players[o] if any(r[2] == CHANGE and r[3] == o and p in r[4]
                                                                   for r in rows[:4])] for o in (0, 1)]}


# ---- the board's picks counted -----------------------------------------------------------------------------------

#: A board market as the lines a game keeps: the sum of these stats.
PROP_STATS = {"pts": (PTS,), "points": (PTS,), "reb": (REB,), "rebounds": (REB,), "ast": (AST,), "assists": (AST,),
              "fg3m": (TPM,), "threes": (TPM,), "pra": (PTS, REB, AST), "pts_reb_ast": (PTS, REB, AST),
              "pts_reb": (PTS, REB), "pts_ast": (PTS, AST), "reb_ast": (REB, AST), "stl": (STL,), "blk": (BLK,),
              "tov": (TOV,), "stl_blk": (STL, BLK)}


#: A DOUBLE OR A TRIPLE (engine/nbadoubles, 7 December 2026: the NBA's second Long Shots market): ten or more in two
#: (three) of these five, as the box score counts it (ledger.COUNTED_MARKETS). Never a push.
COUNTED = {"double_double": 2, "triple_double": 3}
COUNTED_STATS = (PTS, REB, AST, STL, BLK)


def name_key(name) -> str:
    return S.name_key(name)


def _player(match: Match, name, sides):
    return S._player(match, name, sides)


def leg_outcomes(match: Match, runs: Runs, leg: dict):
    """Each game played, its verdict on one pick or parlay leg (``{player, team, market, side, line}``): 1 where it
    came in, 0 where it missed, 2 where it pushed. None where the game does not play the leg's player or market."""
    need = COUNTED.get(str(leg.get("market") or ""))
    stats = COUNTED_STATS if need else PROP_STATS.get(str(leg.get("market") or ""))
    if not stats:
        return None
    sides = [0, 1] if leg.get("team") not in match.codes else [match.codes.index(leg.get("team"))]
    p = _player(match, leg.get("player"), sides)
    if p is None:
        return None
    arrs = [a for a in (runs.lines.get((p, s)) for s in stats) if a is not None]
    if len(arrs) != len(stats):
        return None
    if need:
        no = str(leg.get("side") or "over").lower() in ("under", "no")
        return bytearray((sum(1 for v in vs if v >= 10) >= need) != no for vs in zip(*arrs))
    try:
        line = float(leg.get("line")) if leg.get("line") is not None else 0.5
    except (TypeError, ValueError):
        return None
    under = str(leg.get("side") or "over").lower() in ("under", "no")
    vals = arrs[0] if len(arrs) == 1 else [sum(v) for v in zip(*arrs)]
    out = bytearray(len(runs))
    for i, v in enumerate(vals):
        out[i] = 2 if v == line else 1 if (v < line if under else v > line) else 0
    return out


def prop_shares(match: Match, runs: Runs, props) -> list:
    """How often each of the board's picks on this game came in across the games played (engine/simgame's rule)."""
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
                    **LP.paths(res, getattr(runs, "scripts", None))})
    return out


def parlay_shares(match: Match, runs: Runs, tickets) -> list:
    """How often each of the game's posted parlays came in across the games played (engine/simgame's rule)."""
    out = []
    n = len(runs)
    if not n:
        return out
    for t in tickets or []:
        legs = [leg for leg in (t.get("legs") or []) if isinstance(leg, dict)] if isinstance(t, dict) else []
        if len(legs) < 2:
            continue
        res = [leg_outcomes(match, runs, leg) for leg in legs]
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
                    "legs": [{k: leg.get(k) for k in S.PARLAY_LEG_KEYS if leg.get(k) is not None} for leg in legs],
                    "hit": round(won / n, 4), "void": round(void / n, 4), "apart": round(apart, 4)})
    return out


# ---- one match, start to finish ----------------------------------------------------------------------------------

def run(inputs: dict, trials: int = TRIALS, date: str = "", cal_rounds: int = CAL_ROUNDS,
        cal_trials: int = CAL_TRIALS, props=None, parlays=None, fit=None, legs=None) -> dict:
    """Calibrate, play ``trials`` games, pick the median game and its kin, and replay them: the payload one game page
    reads (see `payload`); ``legs``, every priced prop on the game as the games played it (simgame.leg_bits)."""
    t0 = time.monotonic()
    match = Match(inputs)
    base = base_seed(match.home, match.away, date)
    notes = []
    for rnd in range(cal_rounds):
        part = CAL_SHAPE[rnd] if rnd < len(CAL_SHAPE) else CAL_SHAPE[-1]
        notes += calibrate(match, base, rounds=1, trials=max(100, int(cal_trials * part)), first=rnd)
    t1 = time.monotonic()
    runs = simulate(match, trials, base)
    t2 = time.monotonic()
    out = payload(match, runs, base, fit)
    out["fit"] = dict(fit or {})
    # each game's script, for how each pick loses (engine/losepaths)
    runs.scripts = LP.label(runs.away, runs.home, runs.h1, match.codes, LEAD_BIG, "at the half", inputs.get("total"))
    out["script"] = LP.likeliest(runs.scripts)
    out["props"] = prop_shares(match, runs, props)
    out["parlays"] = parlay_shares(match, runs, parlays)
    out["legs"] = S.leg_bits(lambda leg: leg_outcomes(match, runs, leg), legs)
    # the one-story tickets (the audit's 5.7): kept and graded in shadow, never on the page (simgame_build drops
    # them from the page file; engine/losepaths.story)
    out["story"] = LP.story(lambda leg: leg_outcomes(match, runs, leg), runs.scripts, legs)
    shown = getattr(runs, "shown", None)
    S.mark_shown(out, shown, lambda leg: leg_outcomes(match, shown, leg), legs)
    out["pairs"] = S.leg_pairs(out["legs"], len(runs))
    out["game_legs"] = S.game_leg_bits(runs.away, runs.home, match.home, inputs.get("spread"), inputs.get("total"))
    out["calibration"] = notes
    out["seconds"] = {"calibrate": round(t1 - t0, 2), "play": round(t2 - t1, 2),
                      "replay": round(time.monotonic() - t2, 2)}
    return out


def _lines_of(runs: Runs, p: int) -> dict:
    lines = {}
    for s in TRACK:
        arr = runs.lines.get((p, s))
        if arr is None or not any(arr):
            continue
        xs = sorted(arr)
        if s == MIN:
            lines["min"] = {"mean": round(_mean(arr) / 60.0, 2), "p10": round(_quantile(xs, 0.1) / 60.0, 1),
                            "p50": round(_quantile(xs, 0.5) / 60.0, 1), "p90": round(_quantile(xs, 0.9) / 60.0, 1)}
            continue
        lines[STAT_NAMES[s]] = {"mean": round(_mean(arr), 3), "p10": _quantile(xs, 0.1), "p50": _quantile(xs, 0.5),
                                "p90": _quantile(xs, 0.9)}
    return lines


#: A man who gets on in fewer of the games than this has his line over the ones he does kept beside the one over all
#: of them (`on_floor`): his real night is graded only when he played it.
ON_FLOOR_UNDER = 0.98


def on_floor(match: Match, runs: Runs) -> dict:
    """``{player: [share, {stat: [average, spread]}]}`` for each man who sits some of the games out: the share of them
    he gets on in, and over those games his average and spread of the stats the record judges him by. Kept with the
    pre-game sim for its grade (engine/simrecord.as_played), never in the page's file. Read before the learned stretch
    (engine/simfit.widen), which gives a man who sat a few minutes."""
    out: dict = {}
    n = len(runs)
    for p in range(len(match.players)):
        clock = runs.lines.get((p, MIN))
        on = n - clock.count(0) if clock is not None else 0
        if not on or on >= ON_FLOOR_UNDER * n:
            continue
        row = {}
        for s in (MIN, PTS, REB, AST):
            xs = list(compress(runs.lines[(p, s)], clock)) if (p, s) in runs.lines else []
            if xs:
                unit, m = 60.0 if s == MIN else 1.0, _mean(xs)
                sd = max(0.0, _mean([x * x for x in xs]) - m * m) ** 0.5
                row[STAT_NAMES[s]] = [round(m / unit, 2), round(sd / unit, 2)]
        out[str(p)] = [round(on / n, 3), row]
    return out


def payload(match: Match, runs: Runs, base: int, fit=None) -> dict:
    n = len(runs)
    marg = [runs.home[i] - runs.away[i] for i in range(n)]
    tot = [runs.home[i] + runs.away[i] for i in range(n)]
    hw = sum(1 for m in marg if m > 0)
    p_home = hw / n if n else 0.5
    med_margin = _quantile(sorted(marg), 0.5)
    fav = 1 if med_margin > 0 or (med_margin == 0 and p_home >= 0.5) else 0
    keys = _key_players(match, runs)
    groups = kinds(runs, fav)
    replays = {}
    every = list(range(n))
    # each kind's own average beside its game (simgame.kind_average)
    avg_keys = S.kind_avg_keys(runs, [(p, s, STAT_NAMES[s]) for p in range(len(match.players))
                                      for s in (PTS, REB, AST, TPM)])
    for kind_name, (members, share, aim) in groups.items():
        if kind_name != "typical" and (share < 0.02 or len(members) < 40):
            continue
        i = pick_game(runs, keys, members, around=every if kind_name == "typical" else None,
                      ending=kind_name in ("typical", "upset", "blowout", "shootout", "grinder"), aim=aim)
        if i is None:
            continue
        g = replay(match, base, i)
        g["share"] = round(share, 4)
        if aim:
            g["cut"] = aim["cut"]
        g["avg"] = S.kind_average(runs, every if kind_name == "typical" else members, avg_keys)
        replays[kind_name] = g
    sp = match.spread
    cover = sum(1 for m in marg if m + sp > 0)
    push = sum(1 for m in marg if m + sp == 0)
    over = sum(1 for t in tot if t > match.total)
    # THE COMMONEST FINALS (7 December 2026): every league's page lists them now, as hockey's, baseball's and
    # football's files carry them; a basketball final is a rare thing, each one game in a few hundred.
    finals: dict = {}
    for i in range(n):
        k = (runs.away[i], runs.home[i])
        finals[k] = finals.get(k, 0) + 1
    common = sorted(finals.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    margin_hist = [0] * 61
    for m in marg:
        margin_hist[_clamp(m, -30, 30) + 30] += 1
    total_hist: dict = {}
    for t in tot:
        b = t // 3 * 3
        total_hist[b] = total_hist.get(b, 0) + 1
    # THE LEARNED RANGES (engine/simfit, 2026-12-02): each player's lines of a stat the record has fitted stretched
    # about their own median, after the games shown are picked and replayed, before his range and the props and
    # parlays counted on him are read
    # WATCH IT COME IN (2026-12-02): the shown games' own lines, kept before the stretch (simgame.mark_shown)
    runs.shown = S.ShownLines(runs.lines, [g["seed"] for g in replays.values()])
    floor = on_floor(match, runs)
    SFIT.widen(runs.lines, STAT_NAMES, fit)
    players = []
    for p, (name, side, position, _num) in enumerate(match.players):
        lines = _lines_of(runs, p)
        if not lines:
            continue
        row = {"i": p, "name": name, "side": side, "pos": position, "lines": lines,
               "target_min": round(match.target_min[p], 1)}
        pts, reb, ast = runs.lines.get((p, PTS)), runs.lines.get((p, REB)), runs.lines.get((p, AST))
        if pts is not None and reb is not None and ast is not None:
            pra = sorted(x + y + z for x, y, z in zip(pts, reb, ast))
            row["lines"]["pra"] = {"mean": round(_mean(pra), 3), "p10": _quantile(pra, 0.1),
                                   "p50": _quantile(pra, 0.5), "p90": _quantile(pra, 0.9)}
            # a double (triple): ten or more in two (three) of the five, as the box score and the books count it
            # (COUNTED; steals and blocks too since 8 December 2026)
            stl, blk = runs.lines.get((p, STL)) or [0] * n, runs.lines.get((p, BLK)) or [0] * n
            dd = td = 0
            for x, y, z, u, v in zip(pts, reb, ast, stl, blk):
                k = (x >= 10) + (y >= 10) + (z >= 10) + (u >= 10) + (v >= 10)
                dd += k >= 2
                td += k >= 3
            row["dd"] = round(dd / n, 4) if n else 0.0
            row["td"] = round(td / n, 4) if n else 0.0
        players.append(row)
    regs = [runs.reg[1][i] - runs.reg[0][i] for i in range(n)]
    h1 = [runs.h1[1][i] - runs.h1[0][i] for i in range(n)]
    q1 = [runs.q1[1][i] - runs.q1[0][i] for i in range(n)]
    out = {
        "version": league_version(match.league), "league": match.league, "trials": n, "away": match.away,
        "home": match.home,
        "spread": match.spread, "total": match.total,
        "market": {"p_home": round(match.p_home_target, 4), "p_over": round(match.p_over_target, 4),
                   "p_cover": match.p_cover_market},
        "implied": {"away": round(match.mu[0], 2), "home": round(match.mu[1], 2)},
        "points": {"away": round(_mean(runs.away), 2), "home": round(_mean(runs.home), 2)},
        "median": {"away": _quantile(sorted(runs.away), 0.5), "home": _quantile(sorted(runs.home), 0.5),
                   "margin": med_margin, "total": _quantile(sorted(tot), 0.5)},
        "p_home_win": round(p_home, 4), "p_tie": 0.0,
        "p_ot": round(sum(1 for x in runs.ot if x) / n, 4) if n else 0.0,
        "p_home_cover": round(cover / n, 4) if n else 0.0, "p_push": round(push / n, 4) if n else 0.0,
        "p_over": round(over / n, 4) if n else 0.0,
        "p_first": {"away": round(sum(1 for f in runs.first if f == 0) / n, 4) if n else 0.0,
                    "home": round(sum(1 for f in runs.first if f == 1) / n, 4) if n else 0.0},
        "p_reg_tie": round(sum(1 for d in regs if d == 0) / n, 4) if n else 0.0,
        "first_half": {"away": round(sum(1 for d in h1 if d < 0) / n, 4) if n else 0.0,
                       "home": round(sum(1 for d in h1 if d > 0) / n, 4) if n else 0.0,
                       "points": round(_mean([runs.h1[0][i] + runs.h1[1][i] for i in range(n)]), 2) if n else 0.0},
        "p_comeback": round(sum(1 for x in runs.deep if x >= 15) / n, 4) if n else 0.0,
        "margin_mean": round(_mean(marg), 3), "margin_sd": round(S._spread(marg), 3),
        "margin_hist": margin_hist, "total_hist": sorted([k, v] for k, v in total_hist.items()),
        "finals": [[a, h, c] for (a, h), c in common],
        "players": players,
        "roster": [[name, side, position, num] for name, side, position, num in match.players],
        "pace": round(match.pace * match.vol, 2),
        "eff": [round(e, 4) for e in match.eff], "vol": round(match.vol, 4),
        "replays": replays,
        "score_odds": S.score_odds(runs.away, runs.home, S.shown_scores(replays), match.league),
        "score_exp": S.score_expect(runs.away, runs.home, S.shown_scores(replays), match.league),
        "fields": list(FIELDS), "kinds": list(KIND_NAMES), "zones": list(ZONES), "shot_words": list(SHOT_WORDS),
        "fouls": list(FOUL_TYPES), "turnovers": list(TOV_TYPES), "stats": list(STAT_NAMES),
        "rules": {"periods": match.rules.periods, "period": match.rules.period, "ot": match.rules.ot,
                  "foul_out": match.rules.foul_out, "bonus": match.rules.bonus, "double": match.rules.double},
    }
    if match.rules.periods == 4:
        # quarters (college plays halves): the first quarter's own line
        out["first_quarter"] = {
            "away": round(sum(1 for d in q1 if d < 0) / n, 4) if n else 0.0,
            "home": round(sum(1 for d in q1 if d > 0) / n, 4) if n else 0.0,
            "points": round(_mean([runs.q1[0][i] + runs.q1[1][i] for i in range(n)]), 2) if n else 0.0}
    if floor:
        out["on_floor"] = floor
    return out
