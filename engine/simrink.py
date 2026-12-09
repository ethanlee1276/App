"""The NHL's Sim Game: a hockey game played shift by shift and shot by shot TRIALS times, and the median game shown.

Ethan, 2026-12-01: "...after you're all done with the NFL simulation games and perfected that ... move on to every
other sport, starting with college football, then NHL, NBA, MLB. ... we want this feature added for every single
sport." and "make sure we are using all of our data and shit like that for simulated games too. Like who's guarding
who and all that shit. Wveeey single data we use must be used for this too".

WHAT IS PLAYED. Sixty minutes of hockey as a stream of events in continuous time: every shot attempt (blocked,
missed, on goal or in), the rebound off a save, every penalty (minors, double minors, majors, coincidental minors,
fights) and the power play and penalty kill it makes, the 4-on-4, the 5-on-3, the line changes (four forward lines and
three defence pairs on their own shift clocks, each line's ice time its share of the team's), the power-play and
penalty-kill units, the goalie pulled for an extra attacker late in a one- or two-goal game (and the empty-net goals
that follow), a starter pulled after a bad night, three-on-three overtime and the shootout (the playoffs' sudden-death
twenty-minute periods when the game says so).

WHAT EACH EVENT IS PLAYED FROM, so every number the site keeps on a hockey game is in it (simrinkboard reads them):
  * who shoots: the five (or six) skaters on the ice, each by his own attempts per sixty — at even strength, and on
    the power play by his power-play attempts (engine/nhl/xg.power_play: who is on the first and second units);
  * where from and how good: the shot is one of his own, drawn from his last attempts in the league's play-by-play
    (nhl_shots: x and y, the shot type, a rebound or a rush), worth what our expected-goals model says
    (engine/nhl/xg) — a slot shooter's goals come from the slot and a point man's from the point; how often his
    attempts are blocked and miss the net are his own too;
  * who stops it: the goalie in net by his goals saved above expected (the board's tape), the blocker by his own
    blocks per sixty;
  * who sets it up: the assists go to the skaters on the ice by their own assists per sixty (power-play assists on
    the power play);
  * the lines and pairs on the ice together (engine/nhl/lines off the shift charts, the board's `lines`), so a line's
    goals are its own players';
  * who takes a penalty: by his own penalty minutes;
  * how many shots: each team's shots on goal for and the other team's against (the board's tape), the board's own
    shots projections for its players and its saves projection for the goalie in net.

WHAT IT IS ANCHORED TO, so the typical game is the board's own game and not a second opinion: each team's finishing is
solved so the games played win as often as tonight's moneyline says (vig-free) and go over the total as often as the
prediction markets say; each team's shots to what its tape and our projections say; each player the board projects
(shots on goal, goals, assists, blocks, saves) is pulled to his projection over the calibration rounds.

WHAT IS SHOWN. TRIALS games, each from its own seed. The typical game is the median one: of the games the favourite
wins, the one nearest the median margin and total and then each key player's median line (`pick_game`), replayed from
its seed event by event with the home team's chance after each (`replay`). Five more are kept — the upset, the
nail-biter (one goal or extra time), the goal fest, the goalie duel and the blowout — each the median game of its own
kind. Nothing here prices a pick: the counts sit beside the board's numbers, never in place of them.

Standard library only.
"""

from __future__ import annotations

import hashlib
import math
import random
import time
from array import array

from . import losepaths as LP
from . import simfit as SFIT
from . import simgame as S

#: Games a match is played, and the calibration rounds' games before them (the NFL's count: engine/simgame
#: measured ten thousand as where the page's numbers stop wobbling; a hockey game's win chance and goal lines are
#: counts of the same size).
TRIALS = S.TRIALS
#: The lead after the first period a losing path calls big: two goals (engine/losepaths).
LEAD_BIG = 2
CAL_TRIALS = 1_200
CAL_ROUNDS = 4
CAL_SHAPE = (0.25, 0.5, 1.0, 3.0)
#: Bumped when a game plays differently, so every kept game is played again (2: the night's run of play, TERR_SD;
#: 3: the bench by the score, BENCH_CLOSE, BENCH_AHEAD, BENCH_BEHIND).
VERSION = 3
SEED = 2026

#: A period, regular-season overtime (three on three) and the playoffs' overtime, in seconds.
PERIOD = 1200
OT_LEN = 300
PLAYOFF_OT = 1200

# ---- THE LEAGUE'S SHAPE (NHL regular seasons 2023-24 and 2024-25, a team's game) ---------------------------------
#: Shots on goal and goals a team-game; the tape's own average replaces the first when the board carries it.
LEAGUE_SOG = 28.5
LEAGUE_GOALS = 3.05
#: A first guess at the share of attempts that reach the net (the rest are blocked or miss).
ON_NET = 0.53
#: A skater's own attempts blocked, by position (shrunk toward these over BLOCK_K attempts), and his unblocked
#: attempts that miss the net (MISS_K).
BLOCKED = {"F": 0.23, "D": 0.38}
BLOCK_K = 60.0
MISS = 0.29
MISS_K = 80.0
#: A shooter's finishing (goals over expected goals) is shrunk toward 1 by this many expected goals.
FIN_K = 12.0
FIN_BOUNDS = (0.75, 1.3)
#: A goalie's goals against over expected (1 - GSAx / (xGA + GK_K)), within GK_BOUNDS.
GK_K = 30.0
GK_BOUNDS = (0.8, 1.2)
LEAGUE_XGA_GAME = 2.9
#: Unassisted goals, and a second assist given a first.
UNASSISTED = 0.065
SECOND_ASSIST = 0.73
#: A saved shot that comes back for another try at once.
REBOUND = 0.07
#: Penalties a team-game (a penalty event: a minor, a double minor, a major, a coincidental pair or a fight), and how
#: they split. 3.2 events give the league's 2.9 power plays a team-game.
PENALTIES = 3.3
PEN_FIGHT, PEN_COINC, PEN_DOUBLE, PEN_MAJOR = 0.03, 0.07, 0.03, 0.01
#: A penalty's name, by how often it is called.
PEN_TYPES = (("tripping", 0.16), ("hooking", 0.13), ("slashing", 0.12), ("interference", 0.11), ("holding", 0.10),
             ("roughing", 0.10), ("high-sticking", 0.08), ("cross-checking", 0.07), ("delay-of-game", 0.05),
             ("holding-the-stick", 0.03), ("unsportsmanlike-conduct", 0.03), ("too-many-men-on-the-ice", 0.02))
PEN_NAMES = tuple(n for n, _w in PEN_TYPES) + ("fighting", "high-sticking-double-minor", "major")
FIGHT_CODE, DOUBLE_CODE, MAJOR_CODE = len(PEN_TYPES), len(PEN_TYPES) + 1, len(PEN_TYPES) + 2
_PEN_CUM = []
_acc = 0.0
for _n, _w in PEN_TYPES:
    _acc += _w
    _PEN_CUM.append(_acc)
_PEN_CUM = tuple(x / _acc for x in _PEN_CUM)
BENCH = len(PEN_TYPES) - 1                     # too many men: a bench minor, nobody's own

#: Attempts a second, by strength, against the team's even-strength rate: (own skaters, their skaters) with neither
#: goalie pulled. A power play shoots about 1.75 times its five-on-five rate and the penalty kill a third of its.
ATT_STRENGTH = {(5, 5): 1.0, (4, 4): 1.08, (3, 3): 1.7, (5, 4): 1.75, (4, 5): 0.30, (5, 3): 2.4, (3, 5): 0.20,
                (4, 3): 1.9, (3, 4): 0.35}
#: Three on three (overtime) at 1.7 and 1.7: two overtimes in three end before the shootout, as the league's do.
#: Goals an unblocked attempt against the even-strength rate where the shot table has no power-play cell (the
#: shooting side's view): odd-man rushes shorthanded, open ice four on four and three on three.
XG_STRENGTH = {(5, 5): 1.0, (4, 4): 1.08, (3, 3): 1.7, (5, 4): 1.0, (4, 5): 1.3, (5, 3): 1.2, (3, 5): 1.1,
               (4, 3): 1.1, (3, 4): 1.1}
#: The extra attacker: a side with its goalie pulled shoots this many times its rate (and a bit more for traffic);
#: the side with the empty net to shoot at shoots EN_ATT of its rate, and an attempt at an empty net is blocked
#: EN_BLOCK of the time, misses EN_MISS of the rest and goes in nearly always.
#:
#: SET AGAINST THE PUCK LINE (2026-12-02). With the goalie out at 1:00-3:00 left down one and an empty net shot at
#: 0.42 of a side's rate, a sixth of the games had an empty-netter and the favourite won by two or more four to five
#: points less often than the prediction markets' puck lines said, on every one of the night's nine games. Pulled a
#: little earlier (the league's coaches have moved earlier every season) and the empty net shot at 0.68: about three
#: games in ten carry an empty-netter, and the nine games' puck lines land within about a point of the markets'.
EA_ATT, EA_XG = 2.0, 1.05
EN_ATT, EN_BLOCK, EN_MISS, EN_GOAL = 0.68, 0.18, 0.42, 0.95
#: When a trailing side pulls its goalie (seconds left in the third): down one, down two, down three (and how often).
PULL_DOWN1 = (85.0, 130.0)
PULL_DOWN2 = (160.0, 190.0)
PULL_DOWN3 = (60.0, 120.0, 0.45)
#: A game level late in the third: both sides' chances shrink (each is happy with the point overtime brings), the
#: last TIED_LATE[0] seconds, by TIED_LATE[1].
TIED_LATE = (600.0, 0.85)
#: Five-on-five score effects (attempts): the side down two or more, down one, level, up one, up two or more. The
#: side ahead's chances are a little better (it counters), the side behind's a little worse.
SCORE_ATT = (1.16, 1.15, 1.09, 1.0, 0.92, 0.88, 0.87)
#: THE BENCH BY THE SCORE (2026-12-03). A coach rides his top lines and pairs through a close third period and rolls
#: his fourth line once the game is decided. Each line's (pair's) even-strength time is charged against its share at
#: 1/x of the clock while the score stands so, so its share there is its own times x (the rest of the bench's shares
#: shrink to fit) and nothing is made up after: BENCH_CLOSE in the third period (and a playoff overtime) from a goal
#: down to two up, BENCH_AHEAD three goals up and BENCH_BEHIND three down from the second period, each (forward lines
#: top to fourth, defence pairs top to third). Against the 2023-26 regular seasons' box scores (each skater's ice time
#: against his own over the 10 games either side, by his line and his club's final margin in skaters' goals) the top
#: line plays 1.02-1.10 of its own in games settled by a goal or in a shootout and 0.93 in wins by three or more, the
#: fourth line 0.95-0.96 and 1.06; the sims' top line read 0.99-1.06 and 0.97 and their fourth 0.99-1.01 and 1.01 (the
#: extra attacker and overtime's units were all that moved them). Fitted on 9,000 of the suite's games at three prices,
#: the table's shape (each line's row less its own mean) misses the league's by 0.008 where it missed by 0.021 (0.0079
#: against 0.0219 on 12,000 others), and a top-six forward's points fall off in a rout a little more as the league's do.
BENCH_CLOSE = ((1.18, 1.06, 0.97, 0.68), (1.12, 1.02, 0.78))
BENCH_AHEAD = ((0.75, 0.97, 1.08, 1.25), (0.90, 1.02, 1.12))
BENCH_BEHIND = ((0.97, 0.98, 1.10, 1.14), (0.92, 0.95, 1.12))
#: The leads that make a game close in the third (from, to) and decided (either way, from the second).
BENCH_LEADS = (-1, 2, 3)
#: THE NIGHT'S RUN OF PLAY (2026-12-03). One side has the puck more than its season says and the other the less: each
#: game draws a swing of spread TERR_SD that lifts one side's attempts by exp(swing) and cuts the other's by as much.
#: Against the 2024-26 regular seasons' box scores (7,872 team-games, each side's shots on goal with its own
#: team-season's shooting and the opponent's allowing taken out) a matchup's shots move 5.96 a night and the two
#: sides' nights run against each other (correlation -0.125); a starter's saves move 6.84. Over six blocks of 1,500
#: of the suite's games the sims moved 5.70, -0.045 and 6.28; with the swing 5.93, -0.123 and 6.44. The score
#: effects (SCORE_ATT) were already in; goals, margins and overtimes stay the league's.
TERR_SD = 0.09
SCORE_XG = (0.96, 0.96, 0.97, 1.0, 1.04, 1.05, 1.05)
#: Each period's attempts and chances against the game's (the second's long change).
PER_ATT = (0.97, 1.0, 1.02)
PER_XG = (0.96, 1.05, 1.0)
#: Shifts (seconds): forwards, defence, a power-play unit, a penalty-kill unit, overtime's three on three.
F_SHIFT = (44.0, 16.0)
D_SHIFT = (48.0, 16.0)
PP_SHIFT = (60.0, 18.0)
PK_SHIFT = (40.0, 12.0)
OT_SHIFT = (38.0, 12.0)
#: The seconds a faceoff at centre and the rush out of it take (after a goal and at a period's start) before the next
#: chance can come: without it, a goal came off the next faceoff four seconds later.
FACEOFF_GAP = 5.0
#: A starter pulled after a bad night: goals against, and how often the coach does it.
HOOK = 0.5
#: The shootout: a try scores this often against a league goalie, and the shooters a side sends first.
SO_GOAL = 0.32
SO_ROUNDS = 3
#: Home ice: the home team's attempts against the tape's season average (the road team's the inverse).
HOME_ATT = 1.02
#: A back-to-back: the tired side's attempts, and the other side's.
B2B_ATT = (0.97, 1.02)

#: What a player's game is kept as (one row of NS numbers a player).
NS = 15
G, A, SOG, BLK, TOI, PIM, PM, PPG, PPA, SHG, ATT, SA, SV, GA, HIT = range(NS)
STAT_NAMES = ("goals", "assists", "sog", "blocks", "toi", "pim", "plus_minus", "ppg", "pp_assists", "sh_goals",
              "attempts", "shots_against", "saves", "goals_against", "hits")

#: What a recorded event holds (`play` with ``rec``): the game second, the period, its kind, the side (0 away,
#: 1 home), two players (the shooter and the goalie, the blocker, the one who drew it ...; -1 none), where on the ice
#: (feet from centre ice, the home team attacking the right-hand net), the shot type or penalty code, its expected
#: goals (thousandths), the assists, the score after it, the skaters a side and whether its net is empty, and an extra
#: number (a penalty's minutes, a line change's unit).
FIELDS = ("t", "period", "kind", "side", "a", "b", "x", "y", "code", "xg", "a1", "a2", "away", "home", "sa", "sh",
          "extra")
SHOT_ON, MISSED, BLOCKED_K, GOAL, PENALTY, FIGHT, CHANGE, PULL, BACK, HOOKED, START, END, SO_TRY, HIT_K, FACEOFF, \
    STOP, TAKE, GIVE, PP_END = range(19)
KIND_NAMES = ("sog", "miss", "block", "goal", "penalty", "fight", "change", "pull", "back", "goalie_change",
              "start", "end", "shootout", "hit", "faceoff", "stoppage", "takeaway", "giveaway", "pp_end")
SHOT_TYPES = ("wrist", "snap", "slap", "backhand", "tip-in", "deflected", "wrap-around")
#: A line change's unit (CHANGE's ``extra``): even strength (forward line * 3 + pair), the power play, the penalty
#: kill, overtime, the extra attacker.
U_EV, U_EV4, U_PP, U_PK, U_PK3, U_OT, U_EA = 0, 100, 200, 300, 400, 500, 600

INF = 1e18


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


# ---- shot quality ------------------------------------------------------------------------------------------------

def fallback_xg(dist: float, angle: float, kind: str = "wrist", rebound: bool = False, rush: bool = False,
                pp: bool = False) -> float:
    """An unblocked attempt's goal chance by distance (feet) and angle (degrees) when no fitted model is at hand:
    the shape public expected-goals models share (a fifth from the crease, a twelfth from the slot's top, one in
    forty from the point), the shot type, a rebound or rush, the power play."""
    p = 0.36 * math.exp(-dist / 11.5) + 0.03 * math.exp(-dist / 45.0)
    p *= 1.0 - 0.55 * min(1.0, angle / 90.0) ** 1.5
    p *= {"tip-in": 1.15, "deflected": 1.15, "backhand": 0.85, "slap": 1.1, "wrap-around": 0.6}.get(kind, 1.0)
    if rebound:
        p *= 2.0
    elif rush:
        p *= 1.25
    if pp:
        p *= 1.2
    return _clamp(p, 0.004, 0.5)


def _place(dist: float, angle: float, side: float) -> tuple:
    """(x, y) in feet from centre ice for a shot at the right-hand net (x = 89), `side` +1 or -1."""
    a = math.radians(angle)
    x = 89.0 - dist * math.cos(a)
    y = side * dist * math.sin(a)
    return _clamp(x, 26.0, 99.0), _clamp(y, -41.0, 41.0)


#: The shots a skater with no play-by-play of his own takes, by position: (share, distance range, angle range).
POOL_F = ((0.17, (4, 12), (0, 40)), (0.38, (12, 30), (0, 45)), (0.30, (30, 45), (5, 55)), (0.15, (45, 64), (5, 50)))
POOL_D = ((0.08, (10, 30), (0, 45)), (0.25, (30, 50), (5, 45)), (0.67, (50, 66), (0, 35)))
TYPES_F = (("wrist", 0.55), ("snap", 0.2), ("backhand", 0.08), ("tip-in", 0.1), ("slap", 0.05), ("wrap-around", 0.02))
TYPES_D = (("wrist", 0.45), ("slap", 0.35), ("snap", 0.15), ("tip-in", 0.03), ("backhand", 0.02))
TEMPLATES = 40
#: A defence map (engine/rinkfit) draws each template this many times over in proportion to its band's factor, so a
#: shooter's spots move by a quarter of a template at a time rather than by whole templates.
MAP_RES = 4


def _pick_w(rng, pairs):
    x, acc = rng.random() * sum(w for _k, w in pairs), 0.0
    for k, w in pairs:
        acc += w
        if x <= acc:
            return k
    return pairs[-1][0]


def pool_shots(pos: str, n: int, seed: int) -> list:
    """`n` shots the league's skaters at a position take: [x, y, type, rebound, rush] (the shooter attacking +x)."""
    rng = random.Random(seed)
    zones = POOL_D if pos == "D" else POOL_F
    types = TYPES_D if pos == "D" else TYPES_F
    out = []
    for _ in range(n):
        _share, (d0, d1), (a0, a1) = _pick_w(rng, [(z, z[0]) for z in zones])
        dist = d0 + (d1 - d0) * rng.random()
        ang = a0 + (a1 - a0) * rng.random() ** 1.3
        x, y = _place(dist, ang, 1.0 if rng.random() < 0.5 else -1.0)
        out.append([round(x, 1), round(y, 1), _pick_w(rng, types), rng.random() < 0.03, rng.random() < 0.09])
    return out


def shot_geometry(x: float, y: float) -> tuple:
    """(distance, angle) of a shot at the right-hand net from (x, y)."""
    dx, dy = 89.0 - x, abs(y)
    return math.hypot(dx, dy), math.degrees(math.atan2(dy, max(dx, 0.1)))


def templates(shots: list, pos: str, seed: int, xg_fn=None) -> list:
    """A skater's TEMPLATES shots, each (x, y, type code, xG at even strength, xG on the power play, rush): his own
    newest attempts where he has them (``shots``: [x, y, type, rebound, rush] or with the two xG at the end), drawn
    again in turn, topped up from his position's pool when he has few. ``xg_fn(shot dict) -> (ev, pp)`` is the
    fitted model (engine/nhl/xg via simrinkboard); without it, `fallback_xg`."""
    own = [s for s in (shots or []) if isinstance(s, (list, tuple)) and len(s) >= 3]
    need = max(0, 12 - len(own))
    rows = own + pool_shots(pos, need + (0 if own else TEMPLATES - need), seed)
    out = []
    for k in range(TEMPLATES):
        s = rows[k % len(rows)]
        x, y, kind = float(s[0]), float(s[1]), str(s[2] or "wrist")
        reb = bool(s[3]) if len(s) > 3 else False
        rush = bool(s[4]) if len(s) > 4 else False
        if len(s) >= 7:
            xe, xp = float(s[5]), float(s[6])
        else:
            dist, ang = shot_geometry(x, y)
            if xg_fn is not None:
                xe, xp = xg_fn({"dist": dist, "angle": ang, "shot_type": kind, "rebound": reb, "rush": rush})
            else:
                xe = fallback_xg(dist, ang, kind, reb, rush)
                xp = fallback_xg(dist, ang, kind, reb, rush, pp=True)
        code = SHOT_TYPES.index(kind) if kind in SHOT_TYPES else 0
        out.append((x, y, code, xe, xp, rush))
    return out


def rebound_templates(seed: int, xg_fn=None) -> list:
    """Second tries at the crease after a save."""
    rng = random.Random(seed)
    out = []
    for _ in range(24):
        dist, ang = 4.0 + 9.0 * rng.random(), 50.0 * rng.random() ** 1.4
        x, y = _place(dist, ang, 1.0 if rng.random() < 0.5 else -1.0)
        kind = _pick_w(rng, (("wrist", 0.45), ("backhand", 0.3), ("tip-in", 0.15), ("snap", 0.1)))
        if xg_fn is not None:
            xe, xp = xg_fn({"dist": dist, "angle": ang, "shot_type": kind, "rebound": True, "rush": False})
        else:
            xe = fallback_xg(dist, ang, kind, rebound=True)
            xp = fallback_xg(dist, ang, kind, rebound=True, pp=True)
        out.append((round(x, 1), round(y, 1), SHOT_TYPES.index(kind), xe, xp, False))
    return out


# ---- the match ---------------------------------------------------------------------------------------------------

def _vig_free(ml_home, ml_away):
    def imp(ml):
        ml = float(ml)
        return 100.0 / (ml + 100.0) if ml > 0 else -ml / (-ml + 100.0)
    try:
        h, a = imp(ml_home), imp(ml_away)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return h / (h + a) if h + a > 0 else None


def _pois(k: int, lam: float) -> float:
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam > 0 else (1.0 if k == 0 else 0.0)


def poisson_shape(mu_a: float, mu_h: float, total: float, ot_home: float = 0.52) -> tuple:
    """(home wins, over the total) when each side's sixty minutes score Poisson goals and a tie is decided by one
    more goal, home ``ot_home`` of the time. The calibration's yardstick (`_solve_mu`)."""
    pa = [_pois(k, mu_a) for k in range(16)]
    ph = [_pois(k, mu_h) for k in range(16)]
    win = tie = over = 0.0
    for i, x in enumerate(pa):
        for j, y in enumerate(ph):
            p = x * y
            if j > i:
                win += p
            elif i == j:
                tie += p
            tot = i + j + (1 if i == j else 0)
            if tot > total:
                over += p
    return win + ot_home * tie, over


def _solve_mu(p_home: float, p_over: float, total: float, guess=(2.9, 3.1)) -> tuple:
    """The (away, home) Poisson means that win and go over as given (`poisson_shape`), by Newton steps on their logs."""
    la, lh = math.log(max(guess[0], 0.3)), math.log(max(guess[1], 0.3))
    tw, to = S._logit(_clamp(p_home, 0.02, 0.98)), S._logit(_clamp(p_over, 0.02, 0.98))
    for _ in range(30):
        w, o = poisson_shape(math.exp(la), math.exp(lh), total)
        fw, fo = S._logit(_clamp(w, 1e-4, 1 - 1e-4)) - tw, S._logit(_clamp(o, 1e-4, 1 - 1e-4)) - to
        if abs(fw) < 1e-5 and abs(fo) < 1e-5:
            break
        e = 1e-4
        w1, o1 = poisson_shape(math.exp(la + e), math.exp(lh), total)
        w2, o2 = poisson_shape(math.exp(la), math.exp(lh + e), total)
        j11 = (S._logit(_clamp(w1, 1e-4, 1 - 1e-4)) - S._logit(_clamp(w, 1e-4, 1 - 1e-4))) / e
        j12 = (S._logit(_clamp(w2, 1e-4, 1 - 1e-4)) - S._logit(_clamp(w, 1e-4, 1 - 1e-4))) / e
        j21 = (S._logit(_clamp(o1, 1e-4, 1 - 1e-4)) - S._logit(_clamp(o, 1e-4, 1 - 1e-4))) / e
        j22 = (S._logit(_clamp(o2, 1e-4, 1 - 1e-4)) - S._logit(_clamp(o, 1e-4, 1 - 1e-4))) / e
        det = j11 * j22 - j12 * j21
        if abs(det) < 1e-9:
            break
        da = (j22 * fw - j12 * fo) / det
        dh = (-j21 * fw + j11 * fo) / det
        la = _clamp(la - _clamp(da, -0.5, 0.5), math.log(0.3), math.log(9.0))
        lh = _clamp(lh - _clamp(dh, -0.5, 0.5), math.log(0.3), math.log(9.0))
    return math.exp(la), math.exp(lh)


def _cum(ws) -> tuple:
    out, acc = [], 0.0
    for w in ws:
        acc += max(w, 1e-9)
        out.append(acc)
    return tuple(out)


class Match:
    """Two teams ready to play. ``codes[0]`` is the away team, ``codes[1]`` the home team.

    ``inputs`` (engine/simrinkboard.game_inputs): {"home", "away", "spread", "total", "home_ml", "away_ml", "market":
    {"p_home", "p_over", "p_cover"}, "playoff", "league_sog", "teams": {code: {"skaters": {name: {...}}, "goalies":
    {name: {...}}, "starter", "backup", "lines": {"forwards", "defence"}, "pp_units", "pk_units", "sog_for",
    "sog_against", "pen", "b2b", "proj": {name: {market: value}}}}}. A skater: {"pos", "toi", "att60", "pp_att60",
    "blk_own", "miss", "fin", "a60", "pp_a60", "blk60", "hit60", "pim60", "shots", "num"}; a goalie: {"sv", "gsax",
    "xga", "games"}."""

    def __init__(self, inputs: dict, xg_fn=None):
        self.home, self.away = inputs["home"], inputs["away"]
        self.codes = (self.away, self.home)
        self.league = "nhl"
        self.date = str(inputs.get("date") or "")
        self.playoff = bool(inputs.get("playoff"))
        self.spread = float(inputs.get("spread") if inputs.get("spread") is not None else -1.5)
        self.total = float(inputs.get("total") or 6.0)
        mk = inputs.get("market") or {}
        ph = mk.get("p_home")
        if ph is None:
            ph = _vig_free(inputs.get("home_ml"), inputs.get("away_ml"))
        self.p_home_target = _clamp(float(ph if ph is not None else 0.54), 0.05, 0.95)
        self.p_over_target = _clamp(float(mk.get("p_over") if mk.get("p_over") is not None else 0.5), 0.1, 0.9)
        self.p_cover_market = mk.get("p_cover")
        self.mu = _solve_mu(self.p_home_target, self.p_over_target, self.total)
        self.league_sog = float(inputs.get("league_sog") or LEAGUE_SOG)
        self.players: list = []                    # [name, side, pos, num]
        self.index: dict = {}
        self.goalies = [[-1, -1], [-1, -1]]        # [starter, backup] a side
        self.F = [[], []]                          # forward lines (three player indexes each)
        self.D = [[], []]                          # defence pairs
        self.Fw = [[], []]
        self.Dw = [[], []]
        self.PPu = [[], []]                        # power-play units (five)
        self.PKu = [[], []]                        # penalty-kill units (four)
        self.OTu = [[], []]                        # three-on-three units
        self.EAu = [None, None]                    # the extra attacker's six
        self.eff = [1.0, 1.0]
        self.vol = [1.0, 1.0]
        self.sog_target = [self.league_sog, self.league_sog]
        self.pen = [PENALTIES, PENALTIES]
        self.proj = [{}, {}]
        self.att, self.att_pp, self.blk_own, self.miss, self.fin = [], [], [], [], []
        self.ast, self.ast_pp, self.blk, self.pim, self.hit, self.gkf, self.so = [], [], [], [], [], [], []
        self.tmpl: list = []
        self.side_mult = [1.0, 1.0]
        teams = inputs.get("teams") or {}
        seed = int(hashlib.sha256(f"{self.away}|{self.home}".encode()).hexdigest()[:8], 16)
        for o, code in enumerate(self.codes):
            t = teams.get(code) or {}
            sk = t.get("skaters") or {}
            for name, p in sorted(sk.items(), key=lambda kv: -float(kv[1].get("toi") or 0)):
                self._skater(name, o, p, seed, xg_fn)
            gl = t.get("goalies") or {}
            starter = t.get("starter") if t.get("starter") in gl else next(iter(gl), None)
            backup = t.get("backup") if t.get("backup") in gl and t.get("backup") != starter else \
                next((n for n in gl if n != starter), None)
            for slot, name in enumerate((starter, backup)):
                if name is None:
                    if slot == 0:
                        self.goalies[o][0] = self._goalie(f"{code} goalie", o, {})
                    continue
                self.goalies[o][slot] = self._goalie(name, o, gl[name])
            self._units(o, t)
            self.proj[o] = {k: dict(v) for k, v in (t.get("proj") or {}).items()}
            # shots on goal: this side's for and the other side's against, as a share of the league's
            other = teams.get(self.codes[1 - o]) or {}
            sf, sa = t.get("sog_for"), other.get("sog_against")
            lg = self.league_sog
            if sf and sa:
                tgt = lg * (0.9 * float(sf) / lg + 0.1) * (0.9 * float(sa) / lg + 0.1)
            elif sf:
                tgt = 0.9 * float(sf) + 0.1 * lg
            else:
                tgt = lg
            tgt *= HOME_ATT if o == 1 else 1.0 / HOME_ATT
            if t.get("b2b"):
                tgt *= B2B_ATT[0]
            if other.get("b2b"):
                tgt *= B2B_ATT[1]
            self.sog_target[o] = tgt
            if t.get("pen"):
                self.pen[o] = _clamp(0.5 * float(t["pen"]) + 0.5 * PENALTIES, 2.0, 5.0)
        self._project_volume(teams)
        # THE DEFENCE MAP (engine/rinkfit, 2026-12-02): where the other club lets its opponents shoot from, over what
        # their own spots expected, measured held out before it plays (the board hands a club its own only once the
        # box's reading holds); each shooter's spots are still his own, drawn as often as the map says
        for o in (0, 1):
            dm = (teams.get(self.codes[1 - o]) or {}).get("rmap") or {}
            if dm.get("mix"):
                self._map_spots(o, dm["mix"], float(dm.get("w") or 1.0))
        # the opening guess at each side's finishing: its goals as the market's against the league's
        for o in (0, 1):
            self.eff[o] = _clamp(self.mu[o] / LEAGUE_GOALS, 0.6, 1.6)
            self.vol[o] = self.sog_target[o] / self.league_sog
        self.reb = rebound_templates(seed + 7, xg_fn)

    # -- players --
    def _new(self, name, side, pos, num=None) -> int:
        key = (side, name)
        if key in self.index:
            return self.index[key]
        i = len(self.players)
        self.players.append([name, side, pos, num])
        self.index[key] = i
        for arr in (self.att, self.att_pp, self.blk_own, self.miss, self.fin, self.ast, self.ast_pp, self.blk,
                    self.pim, self.hit, self.gkf, self.so):
            arr.append(0.0)
        self.tmpl.append(())
        return i

    def _skater(self, name, o, p, seed, xg_fn) -> int:
        pos = str(p.get("pos") or "C").upper()[:1]
        pos = "D" if pos == "D" else ("C" if pos == "C" else ("L" if pos == "L" else ("R" if pos == "R" else "C")))
        i = self._new(name, o, pos, p.get("num"))
        grp = "D" if pos == "D" else "F"
        self.att[i] = max(0.5, float(p.get("att60") or (11.0 if grp == "D" else 13.0)))
        self.att_pp[i] = max(0.5, float(p.get("pp_att60") or self.att[i] * 1.6))
        self.blk_own[i] = _clamp(float(p.get("blk_own") if p.get("blk_own") is not None else BLOCKED[grp]), 0.08, 0.55)
        self.miss[i] = _clamp(float(p.get("miss") if p.get("miss") is not None else MISS), 0.12, 0.5)
        self.fin[i] = _clamp(float(p.get("fin") or 1.0), *FIN_BOUNDS)
        self.ast[i] = max(0.05, float(p.get("a60") or (0.9 if grp == "D" else 1.1)))
        self.ast_pp[i] = max(0.05, float(p.get("pp_a60") or self.ast[i] * 2.2))
        self.blk[i] = max(0.05, float(p.get("blk60") or (3.2 if grp == "D" else 1.2)))
        self.pim[i] = max(0.05, float(p.get("pim60") or 1.2))
        self.hit[i] = max(0.05, float(p.get("hit60") or 3.0))
        self.so[i] = _clamp(float(p.get("so") or 1.0), 0.6, 1.5)
        self.tmpl[i] = tuple(templates(p.get("shots") or [], grp, seed + 31 * i, xg_fn))
        return i

    def _map_spots(self, o: int, fx, w: float) -> None:
        """Side ``o``'s shooters' spots re-weighted by the defence's map (engine/rinkfit: a factor a band, the crease
        to the point): each of his templates appears MAP_RES times over in proportion to its band's factor raised to
        ``w``, so a shot is still one of his own and a map of ones changes nothing."""
        from .rinkfit import band_of
        for i, (_name, side, pos, _num) in enumerate(self.players):
            tl = self.tmpl[i]
            if side != o or pos == "G" or not tl:
                continue
            wts = [max(1e-6, float(fx[band_of(shot_geometry(tp[0], tp[1])[0])])) ** w for tp in tl]
            tot, n = sum(wts), MAP_RES * len(tl)
            out, k, acc = [], 0, wts[0] / tot
            for j in range(n):
                u = (j + 0.5) / n
                while acc < u and k < len(tl) - 1:
                    k += 1
                    acc += wts[k] / tot
                out.append(tl[k])
            self.tmpl[i] = tuple(out)

    def _stand_in(self, o: int, code: str, pos: str, k: int, n: int) -> int:
        """A skater the club's file does not hold (a roster with no one left at the spot): a league-average player."""
        j = self._new(f"{code} {'defenceman' if pos == 'D' else 'forward'} {k + 1}{'ab'[n % 2]}", o, pos)
        d = pos == "D"
        self.att[j], self.att_pp[j], self.fin[j] = (8.0 if d else 9.0), 13.0, 0.9
        self.blk_own[j], self.miss[j] = BLOCKED["D" if d else "F"], MISS
        self.ast[j], self.ast_pp[j], self.blk[j] = 0.75, 1.6, (3.0 if d else 1.0)
        self.pim[j], self.hit[j], self.so[j] = 1.0, 3.0, 0.75
        self.tmpl[j] = tuple(templates([], "D" if d else "F", 99 + j))
        return j

    def _goalie(self, name, o, g) -> int:
        i = self._new(name, o, "G")
        gsax, xga = g.get("gsax"), g.get("xga")
        if gsax is not None:
            xga = float(xga) if xga else LEAGUE_XGA_GAME * max(1.0, float(g.get("games") or 20))
            f = 1.0 - float(gsax) / (xga + GK_K)
        elif g.get("sv"):
            # a save rate alone: its goals against the league's (.900), shrunk by thirty games of shots
            ga, lg = 1.0 - float(g["sv"]), 1.0 - 0.9
            n = 28.0 * max(1.0, float(g.get("games") or 10))
            f = (ga * n + lg * 30 * 28.0) / (n + 30 * 28.0) / lg
        else:
            f = 1.0
        self.gkf[i] = _clamp(f, *GK_BOUNDS)
        return i

    def _units(self, o: int, t: dict) -> None:
        """Lines, pairs and the special-teams units off the board's lines and the power-play read, every hole
        (a player out, a short line) filled by the next skater by ice time."""
        code = self.codes[o]
        mine = [i for i, p in enumerate(self.players) if p[1] == o and p[2] != "G"]
        fwd = [i for i in mine if self.players[i][2] != "D"]
        dmen = [i for i in mine if self.players[i][2] == "D"]
        name_of = {self.players[i][0]: i for i in mine}
        used = set()
        lines = t.get("lines") or {}

        def take(names, pool, size):
            got = [name_of[n] for n in (names or []) if n in name_of and name_of[n] not in used][:size]
            for i in pool:
                if len(got) >= size:
                    break
                if i not in used and i not in got:
                    got.append(i)
            used.update(got)
            return got

        # THE PAIRS FIRST, THEN THE LINES (2026-12-02: a club a forward short put a defenceman on its fourth line as
        # well as on its top pair, and he played both shifts at once — 37 minutes a night). A defenceman is never on
        # a forward line and a pair at once: a line short takes a spare defenceman (the seventh), then a top-six forward
        # doubling a shift, as a club dressing eleven forwards does; a pair short takes a defenceman doubling a shift.
        for k in range(3):
            names = (lines.get("defence") or [])[k] if k < len(lines.get("defence") or []) else []
            names = names.get("players") if isinstance(names, dict) else names
            got = take(names, dmen, 2)
            for i in [p for pr in self.D[o] for p in pr]:
                if len(got) >= 2:
                    break
                if i not in got:
                    got.append(i)
            while len(got) < 2:
                got.append(self._stand_in(o, code, "D", k, len(got)))
            self.D[o].append(tuple(got))
        in_pairs = {i for pr in self.D[o] for i in pr}
        for k in range(4):
            src = lines.get("forwards") or []
            names = src[k] if k < len(src) else []
            names = names.get("players") if isinstance(names, dict) else names
            got = take(names, fwd, 3)
            for i in [d for d in dmen if d not in in_pairs and d not in used]:
                if len(got) >= 3:
                    break
                got.append(i)
                used.add(i)
            for i in [p for ln in self.F[o][:2] for p in ln]:
                if len(got) >= 3:
                    break
                if i not in got:
                    got.append(i)
            while len(got) < 3:
                got.append(self._stand_in(o, code, "C", k, len(got)))
            self.F[o].append(tuple(got))
        sk = t.get("skaters") or {}

        def toi(i):
            return float((sk.get(self.players[i][0]) or {}).get("toi") or 0.0)
        # each line's share of the even-strength minutes: its players' ice time (the top line plays most)
        fsh = [sum(toi(i) for i in ln) / 3.0 for ln in self.F[o]]
        dsh = [sum(toi(i) for i in pr) / 2.0 for pr in self.D[o]]
        fdef, ddef = (0.32, 0.28, 0.23, 0.17), (0.38, 0.34, 0.28)
        if sum(fsh) > 0 and all(x > 0 for x in fsh):
            fsh = [max(0.08, x - 2.5 * (k == 0)) for k, x in enumerate(fsh)]      # less the power play's minutes
            tot = sum(fsh)
            self.Fw[o] = [0.5 * x / tot + 0.5 * d for x, d in zip(fsh, fdef)]
        else:
            self.Fw[o] = list(fdef)
        if sum(dsh) > 0 and all(x > 0 for x in dsh):
            tot = sum(dsh)
            self.Dw[o] = [0.5 * x / tot + 0.5 * d for x, d in zip(dsh, ddef)]
        else:
            self.Dw[o] = list(ddef)
        # the power play: the board's units, else the top six forwards and the top two defencemen by ice time
        pp = [u for u in (t.get("pp_units") or []) if u]
        fl = [i for ln in self.F[o] for i in ln if self.players[i][2] != "D"]
        dl = [i for pr in self.D[o] for i in pr]
        for k in range(2):
            names = pp[k] if k < len(pp) else []
            got = [name_of[n] for n in names if n in name_of][:5]
            pool = (fl[:3] + dl[:1] + fl[3:4]) if k == 0 else (fl[4:7] + dl[1:2] + fl[7:8] + dl[2:3])
            for i in pool + fl + dl:
                if len(got) >= 5:
                    break
                if i not in got:
                    got.append(i)
            self.PPu[o].append(tuple(got[:5]))
        # the penalty kill: two forwards (the second and third lines' centres and their best defensive wingers)
        # and two defencemen a unit, the top pairs
        pk = [u for u in (t.get("pk_units") or []) if u]
        for k in range(2):
            names = pk[k] if k < len(pk) else []
            got = [name_of[n] for n in names if n in name_of][:4]
            if len(got) < 4:
                fw2 = [self.F[o][1 + k][0], self.F[o][1 + k][1]] if len(self.F[o]) > 1 + k else fl[:2]
                dd = list(self.D[o][k]) if len(self.D[o]) > k else dl[:2]
                for i in fw2 + dd + fl + dl:
                    if len(got) >= 4:
                        break
                    if i not in got:
                        got.append(i)
            self.PKu[o].append(tuple(got[:4]))
        # three on three: the top two centres and wingers with a defenceman each, and a third unit
        F1, F2 = self.F[o][0], self.F[o][1]
        D1, D2 = self.D[o][0], self.D[o][1]
        self.OTu[o] = [(F1[0], F1[1], D1[0]), (F2[0], F2[1], D1[1]), (F1[2], F2[2], D2[0])]
        # the extra attacker: the first power-play unit and the top line's best other forward
        ea = list(self.PPu[o][0])
        for i in list(F1) + list(F2) + fl:
            if len(ea) >= 6:
                break
            if i not in ea:
                ea.append(i)
        self.EAu[o] = tuple(ea[:6])

    def _project_volume(self, teams: dict) -> None:
        """Each side's shots-on-goal target moved toward the board's own: its skaters' shots projections (where
        they cover most of the side) and the other side's goalie's saves projection."""
        for o in (0, 1):
            code = self.codes[o]
            proj = (teams.get(code) or {}).get("proj") or {}
            sk = (teams.get(code) or {}).get("skaters") or {}
            have = [(n, float(v["sog"])) for n, v in proj.items() if v.get("sog") and n in sk]
            reads = [self.sog_target[o]]
            if len(have) >= 8:
                tot = sum(v for _n, v in have)
                # the share of the side's attempts the projected skaters take, by their own rates and ice time
                mine = [i for i, p in enumerate(self.players) if p[1] == o and p[2] != "G"]
                rate = {self.players[i][0]: self.att[i] * float((sk.get(self.players[i][0]) or {}).get("toi") or 10.0)
                        for i in mine}
                cover = sum(rate.get(n, 0.0) for n, _v in have) / max(1e-9, sum(rate.values()))
                if cover > 0.6:
                    reads.append(tot / cover)
            other = teams.get(self.codes[1 - o]) or {}
            g = other.get("starter")
            gp = ((other.get("proj") or {}).get(g) or {}) if g else {}
            if gp.get("saves"):
                gk = self.goalies[1 - o][0]
                f = self.gkf[gk] if gk >= 0 else 1.0
                reads.append(float(gp["saves"]) / max(0.8, 1.0 - 0.098 * f))
            self.sog_target[o] = sum(reads) / len(reads)

    # -- the game loop's numbers --
    def unit(self, o: int, players, pp: bool = False, rate: float = 1.0) -> tuple:
        w = [(self.att_pp[i] if pp else self.att[i]) for i in players]
        cum = _cum(w)
        return (tuple(players), cum, cum[-1], rate)

    def pack(self) -> tuple:
        """The numbers one game reads, laid out for the game loop."""
        ev5, ev4, ppu, pp4, pku, pk3, otu, eau = [], [], [], [], [], [], [], []
        for o in (0, 1):
            # a line's attempts against the side's: its players' own rates, damped (a fourth line still shoots)
            fr = [sum(self.att[i] for i in ln) for ln in self.F[o]]
            dr = [sum(self.att[i] for i in pr) for pr in self.D[o]]
            fm, dm = sum(f * w for f, w in zip(fr, self.Fw[o])), sum(d * w for d, w in zip(dr, self.Dw[o]))
            e5, e4 = [], []
            for f, ln in enumerate(self.F[o]):
                for d, pr in enumerate(self.D[o]):
                    r = (fr[f] / fm) ** 0.5 * (dr[d] / dm) ** 0.25
                    e5.append(self.unit(o, ln + pr, rate=r))
                    e4.append(self.unit(o, ln[:2] + pr, rate=r))
            ev5.append(tuple(e5))
            ev4.append(tuple(e4))
            ppu.append(tuple(self.unit(o, u, pp=True) for u in self.PPu[o]))
            pp4.append(tuple(self.unit(o, u[:4], pp=True) for u in self.PPu[o]))
            pku.append(tuple(self.unit(o, u) for u in self.PKu[o]))
            pk3.append(self.unit(o, (self.PKu[o][0][0],) + tuple(self.PKu[o][0][2:4])))
            otu.append(tuple(self.unit(o, u) for u in self.OTu[o]))
            eau.append(self.unit(o, self.EAu[o], pp=True))
        # attempts a second at five on five: the side's shots target over the share that reaches the net
        base = []
        for o in (0, 1):
            mine = [i for i, p in enumerate(self.players) if p[1] == o and p[2] != "G"]
            tot = sum(self.att[i] for i in mine) or 1.0
            net = sum(self.att[i] / tot * (1.0 - self.blk_own[i]) * (1.0 - self.miss[i]) for i in mine)
            base.append(self.sog_target[o] / max(0.3, net) / 3600.0 * self.vol[o] / max(0.3, self.vol_seed(o)))
        pen = tuple(p / 3600.0 for p in self.pen)
        so_order = []
        for o in (0, 1):
            mine = [i for i, p in enumerate(self.players) if p[1] == o and p[2] != "G"]
            so_order.append(tuple(sorted(mine, key=lambda i: -self.so[i])[:8]))
        return (tuple(ev5), tuple(ev4), tuple(ppu), tuple(pku), tuple(pk3), tuple(otu), tuple(eau),
                tuple(tuple(w) for w in self.Fw), tuple(tuple(w) for w in self.Dw), tuple(base), pen,
                tuple(self.eff), tuple(self.gkf), tuple(tuple(g) for g in self.goalies), tuple(self.blk_own),
                tuple(self.miss), tuple(self.fin), tuple(self.tmpl), tuple(self.reb), tuple(self.ast),
                tuple(self.ast_pp), tuple(self.blk), tuple(self.pim), tuple(so_order), tuple(self.so), self.playoff,
                tuple(pp4))

    def vol_seed(self, o: int) -> float:
        """The volume the side's target was set at (vol moves the rate from it)."""
        return self.sog_target[o] / self.league_sog


# ---- one game ----------------------------------------------------------------------------------------------------

def _choose(rand, players, weights, skip=-1, skip2=-1):
    """One of ``players`` by ``weights`` (global, by player index), never ``skip`` or ``skip2``; -1 when none."""
    tot = 0.0
    for p in players:
        if p != skip and p != skip2:
            tot += weights[p]
    if tot <= 0.0:
        return -1
    x = rand() * tot
    for p in players:
        if p != skip and p != skip2:
            x -= weights[p]
            if x <= 0.0:
                return p
    for p in reversed(players):
        if p != skip and p != skip2:
            return p
    return -1


def play(rand, M, st, rec=None):
    """One game. ``st`` (NS numbers a player) is added to; ``rec``, when given, gets every event (FIELDS). Returns
    (away goals, home goals, extra (0 regulation, 1 overtime, 2 shootout), first side to score (-1 none), regulation
    away, regulation home, first-period away, first-period home, the winner's deepest hole, empty-net goals)."""
    (EV5, EV4, PPU, PKU, PK3, OTU, EAU, FW, DW, BASE, PEN, EFF, GKF, GOALIES, BLK_OWN, MISSR, FIN, TMPL, REB, AST,
     AST_PP, BLKW, PIMW, SO_ORDER, SOK, PLAYOFF, PP4) = M
    log = math.log
    score = [0, 0]
    pens = [[], []]                       # active penalties: [end second, minor, next part's seconds]
    queue = [[], []]                      # penalties waiting (two already in the box): [seconds, minor, next]
    g_in = [GOALIES[0][0], GOALIES[1][0]]
    g_since = [0.0, 0.0]
    pulled_for = [-1, -1]                 # the goalie a side pulled for an extra attacker
    hooked = [False, False]
    cf, cd = [0, 0], [0, 0]
    usedF = [[0.0] * len(FW[0]), [0.0] * len(FW[1])]
    usedD = [[0.0] * len(DW[0]), [0.0] * len(DW[1])]
    evF, evD = [0.0, 0.0], [0.0, 0.0]
    sF, sD = [0.0, 0.0], [0.0, 0.0]       # when the line (pair) now on came on
    nF, nD = [INF, INF], [INF, INF]       # next change
    mode = [0, 0]                         # 0 even, 1 power play, 2 penalty kill, 3 three on three, 4 extra attacker
    ppk = [0, 0]                          # which power-play / penalty-kill / overtime unit is on
    U = [EV5[0][0], EV5[1][0]]
    on_since = [0.0, 0.0]
    pull_at = [INF, INF]
    first = -1
    deep = [0, 0]                         # each side's deepest hole
    en_goals = 0
    reg_a = reg_h = p1a = p1h = 0
    ra = rh = R = 0.0
    pa, ph = PEN[0], PEN[1]
    xgm = [1.0, 1.0]
    # the night's run of play: one side has the puck more than the season says, the other the less (TERR_SD)
    tau = TERR_SD * 2.0 * (rand() + rand() + rand() - 1.5)
    terr = (math.exp(tau), math.exp(-tau))
    amult = [1.0, 1.0]                    # a side's attempts for the strength, the score and the period
    sk = [5, 5]                           # skaters a side (the extra attacker not counted)
    usepp = [False, False]
    en_vs = [False, False]                # the side shoots at an empty net
    per = 1
    base_abs = 0.0
    t = 0.0
    tend = float(PERIOD)
    ot3 = False

    def T():
        return base_abs + t

    def credit(o, now):
        u = U[o][0]
        dt_ = now - on_since[o]
        if dt_ > 0:
            for p in u:
                st[p * NS + TOI] += dt_
        on_since[o] = now

    def g_credit(o, now):
        g = g_in[o]
        if g >= 0 and now > g_since[o]:
            st[g * NS + TOI] += now - g_since[o]
        g_since[o] = now

    def strength():
        """Skaters a side (the extra attacker counted) and each side's unit for the strength."""
        k0, k1 = len(pens[0]), len(pens[1])
        if ot3:
            n0 = 3 + max(0, min(2, k1 - k0))
            n1 = 3 + max(0, min(2, k0 - k1))
        else:
            n0, n1 = 5 - min(k0, 2), 5 - min(k1, 2)
        return [n0, n1]

    def set_units(now, force=False):
        """Each side's unit for the strength now (a change of strength puts a new unit out)."""
        nonlocal ra, rh, R
        n = strength()
        for o in (0, 1):
            d = 1 - o
            e_o, e_d = n[o], n[d]
            if g_in[o] < 0:
                m = 4
            elif e_o == e_d:
                m = 3 if e_o == 3 else 0
            elif e_o > e_d:
                m = 1
            else:
                m = 2
            if m != mode[o] or force:
                credit(o, now)
                if mode[o] == 0:
                    charge(o, now)
                mode[o] = m
                ppk[o] = 0
                if m == 0:
                    sF[o] = sD[o] = now
                    nF[o] = now + F_SHIFT[0] + F_SHIFT[1] * (rand() - 0.5) * 2
                    nD[o] = now + D_SHIFT[0] + D_SHIFT[1] * (rand() - 0.5) * 2
                elif m == 4:
                    nF[o] = nD[o] = INF
                else:
                    sh = PP_SHIFT if m == 1 else PK_SHIFT if m == 2 else OT_SHIFT
                    nF[o] = now + sh[0] + sh[1] * (rand() - 0.5) * 2
                    nD[o] = INF
            # the unit itself (the time on the ice so far goes to the unit going off)
            if m == 0:
                nu = (EV5 if e_o == 5 else EV4)[o][cf[o] * len(DW[o]) + cd[o]]
            elif m == 1:
                nu = (PPU if e_o >= 5 else PP4)[o][ppk[o] % 2]
            elif m == 2:
                nu = PKU[o][ppk[o] % 2] if e_o >= 4 else PK3[o]
            elif m == 3:
                nu = OTU[o][ppk[o] % 3]
            else:
                # the extra attacker: six from five, five (the first power-play unit) from four, four from three
                nu = EAU[o] if e_o >= 5 else PPU[o][0] if e_o == 4 else PKU[o][0]
            if nu is not U[o]:
                credit(o, now)
                U[o] = nu
                if rec is not None:
                    rec.append([now, per, CHANGE, o, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0,
                                list(nu[0])])
            usepp[o] = m == 1 or (m == 4 and e_o > e_d)
        # the rates
        for o in (0, 1):
            d = 1 - o
            e_o, e_d = n[o], n[d]
            if g_in[o] < 0:
                a = EA_ATT * (1.3 if e_o > e_d else 1.0)
                xg = EA_XG
            elif g_in[d] < 0:
                a, xg = EN_ATT, 1.0
            else:
                key = (min(e_o, 5), min(e_d, 5))
                a = ATT_STRENGTH.get(key, 1.0)
                xg = XG_STRENGTH.get(key, 1.0)
                if e_o == e_d:
                    diff = score[o] - score[d]
                    j = 3 + (3 if diff > 3 else -3 if diff < -3 else diff)
                    a *= SCORE_ATT[j]
                    xg *= SCORE_XG[j]
            pi = per - 1 if per <= 3 else 2
            a *= PER_ATT[pi]
            xg *= PER_XG[pi]
            amult[o] = a
            sk[o] = e_o
            r = BASE[o] * U[o][3] * a
            xgm[o] = xg * EFF[o]
            en_vs[o] = g_in[d] < 0
            if o == 0:
                ra = r
            else:
                rh = r
        R = ra + rh + pa + ph

    def charge(o, now, f=True, d=True):
        """The forward line's (f) and the pair's (d) even-strength time since they came on, against their shares: the
        bench by the score (BENCH_*) charges it at 1/x while the coach rides (x > 1) or rests (x < 1) the unit."""
        lead = score[o] - score[1 - o]
        bt = (BENCH_CLOSE if per >= 3 and BENCH_LEADS[0] <= lead <= BENCH_LEADS[1]
              else BENCH_AHEAD if per >= 2 and lead >= BENCH_LEADS[2]
              else BENCH_BEHIND if per >= 2 and lead <= -BENCH_LEADS[2] else None)
        if f:
            k = cf[o]
            x = now - sF[o]
            if bt is not None:
                x /= bt[0][min(k, len(bt[0]) - 1)]
            usedF[o][k] += x
            evF[o] += x
        if d:
            k = cd[o]
            x = now - sD[o]
            if bt is not None:
                x /= bt[1][min(k, len(bt[1]) - 1)]
            usedD[o][k] += x
            evD[o] += x

    def change(o, which, now):
        """A side's shift ends: a new forward line (which 0) or pair (1) at even strength, the line or pair owed the
        most ice time against its share; the next unit on a power play, a penalty kill or three on three."""
        nonlocal ra, rh, R
        m = mode[o]
        if m == 0:
            if which == 0:
                charge(o, now, d=False)
                used, w, cur = usedF[o], FW[o], cf[o]
                tot = evF[o] + 40.0
                best, bv = cur, -INF
                for k, (wk, uk) in enumerate(zip(w, used)):
                    if k != cur:
                        v = wk * tot - uk
                        if v > bv:
                            bv, best = v, k
                cf[o] = best
                sF[o] = now
                nF[o] = now + F_SHIFT[0] + F_SHIFT[1] * (2.0 * rand() - 1.0)
            else:
                charge(o, now, f=False)
                used, w, cur = usedD[o], DW[o], cd[o]
                tot = evD[o] + 45.0
                best, bv = cur, -INF
                for k, (wk, uk) in enumerate(zip(w, used)):
                    if k != cur:
                        v = wk * tot - uk
                        if v > bv:
                            bv, best = v, k
                cd[o] = best
                sD[o] = now
                nD[o] = now + D_SHIFT[0] + D_SHIFT[1] * (2.0 * rand() - 1.0)
            nu = (EV5 if sk[o] >= 5 else EV4)[o][cf[o] * len(DW[o]) + cd[o]]
        elif m == 1 or m == 2 or m == 3:
            ppk[o] += 1
            sh = PP_SHIFT if m == 1 else PK_SHIFT if m == 2 else OT_SHIFT
            nF[o] = now + sh[0] + sh[1] * (2.0 * rand() - 1.0)
            if m == 1:
                nu = (PPU if sk[o] >= 5 else PP4)[o][ppk[o] % 2]
            elif m == 2:
                nu = PKU[o][ppk[o] % 2] if sk[o] >= 4 else PK3[o]
            else:
                nu = OTU[o][ppk[o] % 3]
        else:
            nF[o] = nD[o] = INF
            return
        if nu is not U[o]:
            credit(o, now)
            U[o] = nu
            if rec is not None:
                rec.append([now, per, CHANGE, o, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, list(nu[0])])
        r = BASE[o] * nu[3] * amult[o] * terr[o]
        if o == 0:
            ra = r
        else:
            rh = r
        R = ra + rh + pa + ph

    def plan_pull(o, now):
        d = 1 - o
        down = score[d] - score[o]
        if per != 3 or PLAYOFF and per > 3 or down <= 0 or g_in[o] < 0:
            pull_at[o] = INF
            return
        if down == 1:
            left = PULL_DOWN1[0] + PULL_DOWN1[1] * rand()
        elif down == 2:
            left = PULL_DOWN2[0] + PULL_DOWN2[1] * rand()
        elif down == 3 and rand() < PULL_DOWN3[2]:
            left = PULL_DOWN3[0] + PULL_DOWN3[1] * rand()
        else:
            pull_at[o] = INF
            return
        pull_at[o] = max(PERIOD - left, t + 4.0)

    def end_penalty(o, j, now):
        """Penalty ``j`` of side ``o`` is over (served or ended by a goal): its next part or the queue's next."""
        p = pens[o].pop(j)
        if p[2]:
            pens[o].insert(j, [now + p[2], True, 0])
        elif queue[o]:
            q = queue[o].pop(0)
            pens[o].append([now + q[0], q[1], q[2]])

    def pen_next():
        m = INF
        for o in (0, 1):
            for p in pens[o]:
                if p[0] < m:
                    m = p[0]
        return m - base_abs

    def goal(o, s, a1, a2, x, y, code, xg, reb, en):
        """Side ``o`` scores: the score, the shooter's and the helpers' lines, the power play it ends, the goalie
        it beat, plus-minus, the pulled goalie back in, and the next pull."""
        nonlocal first, en_goals
        d = 1 - o
        now = T()
        n = strength()
        e_o = n[o]
        e_d = n[d]
        pp = e_o > e_d
        sh = e_o < e_d
        score[o] += 1
        if first < 0:
            first = o
        if en:
            en_goals += 1
        st[s * NS + G] += 1
        if pp:
            st[s * NS + PPG] += 1
        elif sh:
            st[s * NS + SHG] += 1
        for h in (a1, a2):
            if h >= 0:
                st[h * NS + A] += 1
                if pp:
                    st[h * NS + PPA] += 1
        if not pp:
            for p in U[o][0]:
                st[p * NS + PM] += 1
            for p in U[d][0]:
                st[p * NS + PM] -= 1
        g = g_in[d]
        if g >= 0:
            st[g * NS + GA] += 1
        for q in (0, 1):
            hole = score[1 - q] - score[q]
            if hole > deep[q]:
                deep[q] = hole
        if rec is not None:
            sc_a = (0 if g_in[0] < 0 else 1, n[0] + (g_in[0] < 0))
            sc_h = (0 if g_in[1] < 0 else 1, n[1] + (g_in[1] < 0))
            rec.append([now, per, GOAL, o, s, g, x, y, code, int(xg * 1000), a1, a2, score[0], score[1],
                        sc_a[1] * 10 + sc_a[0], sc_h[1] * 10 + sc_h[0], (1 if reb else 0) | (2 if pp else 0)
                        | (4 if sh else 0) | (8 if en else 0)])
        # a power-play goal ends the minor it was scored on
        if pp:
            j = -1
            for k, p in enumerate(pens[d]):
                if p[1] and (j < 0 or p[0] < pens[d][j][0]):
                    j = k
            if j >= 0:
                end_penalty(d, j, now)
        # the goalie pulled for an extra attacker goes back in at the faceoff; the next pull is planned again
        for q in (0, 1):
            if g_in[q] < 0:
                credit(q, now)
                g_in[q] = pulled_for[q]
                g_since[q] = now
                if rec is not None:
                    rec.append([now, per, BACK, q, g_in[q], -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
        # a starter hooked after a bad night
        if g >= 0 and not hooked[d] and g == GOALIES[d][0] and GOALIES[d][1] >= 0:
            ga = st[g * NS + GA]
            down = score[o] - score[d]
            if (ga >= 5 and (per <= 2 or per == 3 and t < 900)) or (ga >= 4 and per <= 2 and down >= 3):
                if rand() < HOOK:
                    hooked[d] = True
                    g_credit(d, now)
                    g_in[d] = GOALIES[d][1]
                    g_since[d] = now
                    if rec is not None:
                        rec.append([now, per, HOOKED, d, g_in[d], g, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
        plan_pull(0, now)
        plan_pull(1, now)
        # new lines out for the faceoff at centre
        for q in (0, 1):
            if mode[q] == 0:
                change(q, 0, now)
                change(q, 1, now)
            elif mode[q] in (1, 2, 3):
                set_units(now)
        set_units(now)

    def attempt(o, reb_of=-1):
        """Side ``o`` shoots: who, from where, and what comes of it."""
        d = 1 - o
        u = U[o]
        now = T()
        x_ = rand() * u[2]
        cum = u[1]
        j = 0
        while j < len(cum) - 1 and cum[j] < x_:
            j += 1
        s = u[0][j]
        if reb_of >= 0:
            tp = REB[int(rand() * len(REB))]
        else:
            tl = TMPL[s]
            tp = tl[int(rand() * len(tl))]
        st[s * NS + ATT] += 1
        x, y, code = tp[0], tp[1], tp[2]
        if en_vs[o]:
            # at an open net, mostly from his own end or the neutral zone
            x = -55.0 + 110.0 * rand()
            if rand() < EN_BLOCK:
                b = _choose(rand, U[d][0], BLKW)
                if b >= 0:
                    st[b * NS + BLK] += 1
                if rec is not None:
                    rec.append([now, per, BLOCKED_K, o, s, b, x, y, code, 0, -1, -1, score[0], score[1], 0, 0, 8])
                return
            if rand() < EN_MISS:
                if rec is not None:
                    rec.append([now, per, MISSED, o, s, -1, x, y, code, 0, -1, -1, score[0], score[1], 0, 0, 8])
                return
            if rand() < EN_GOAL:
                st[s * NS + SOG] += 1
                a1 = _choose(rand, u[0], AST, s) if rand() > UNASSISTED else -1
                a2 = _choose(rand, u[0], AST, s, a1) if a1 >= 0 and rand() < SECOND_ASSIST else -1
                goal(o, s, a1, a2, x, y, code, 0.9, False, True)
                return
            # off the post or rolling wide: a shot on goal at an open net is a goal, so the rest are misses
            if rec is not None:
                rec.append([now, per, MISSED, o, s, -1, x, y, code, 0, -1, -1, score[0], score[1], 0, 0, 8])
            return
        bo = BLK_OWN[s] * (0.75 if usepp[o] else 1.0) * (0.4 if reb_of >= 0 else 1.0)
        if rand() < bo:
            b = _choose(rand, U[d][0], BLKW)
            if b >= 0:
                st[b * NS + BLK] += 1
            if rec is not None:
                rec.append([now, per, BLOCKED_K, o, s, b, x, y, code, 0, -1, -1, score[0], score[1], 0, 0, 0])
            return
        xg = tp[4] if usepp[o] else tp[3]
        mi = MISSR[s]
        g = g_in[d]
        pg = xg * FIN[s] * xgm[o] * GKF[g] / (1.0 - mi)
        if per == 3 and t > PERIOD - TIED_LATE[0] and score[0] == score[1]:
            pg *= TIED_LATE[1]
        if pg > 0.85:
            pg = 0.85
        if rand() < mi:
            if rec is not None:
                rec.append([now, per, MISSED, o, s, -1, x, y, code, int(xg * 1000), -1, -1, score[0], score[1], 0, 0,
                            1 if reb_of >= 0 else 0])
            return
        st[s * NS + SOG] += 1
        if g >= 0:
            st[g * NS + SA] += 1
        if rand() < pg:
            ap = AST_PP if usepp[o] else AST
            a1 = _choose(rand, u[0], ap, s) if rand() > UNASSISTED else -1
            a2 = _choose(rand, u[0], ap, s, a1) if a1 >= 0 and rand() < SECOND_ASSIST else -1
            goal(o, s, a1, a2, x, y, code, xg, reb_of >= 0, False)
            return
        if g >= 0:
            st[g * NS + SV] += 1
        if rec is not None:
            rec.append([now, per, SHOT_ON, o, s, g, x, y, code, int(xg * 1000), -1, -1, score[0], score[1], 0, 0,
                        1 if reb_of >= 0 else 0])
        if reb_of < 0 and rand() < REBOUND:
            attempt(o, reb_of=s)

    def penalty(o):
        """A penalty on side ``o`` (or both: a fight, a coincidental pair)."""
        d = 1 - o
        now = T()
        x = rand()
        u = U[o][0]
        if x < PEN_FIGHT:
            a_ = _choose(rand, u, PIMW)
            b_ = _choose(rand, U[d][0], PIMW)
            for q, p in ((o, a_), (d, b_)):
                if p >= 0:
                    st[p * NS + PIM] += 5
            if rec is not None:
                rec.append([now, per, FIGHT, o, a_, b_, 0, 0, FIGHT_CODE, 0, -1, -1, score[0], score[1], 0, 0, 5])
            return
        if x < PEN_FIGHT + PEN_COINC:
            a_ = _choose(rand, u, PIMW)
            b_ = _choose(rand, U[d][0], PIMW)
            code = 0
            for q, p in ((o, a_), (d, b_)):
                if p >= 0:
                    st[p * NS + PIM] += 2
                if len(pens[q]) < 2:
                    pens[q].append([now + 120.0, False, 0])
                else:
                    queue[q].append([120.0, False, 0])
            if rec is not None:
                rec.append([now, per, PENALTY, o, a_, b_, 0, 0, 5, 1, -1, -1, score[0], score[1], 0, 0, 2])
                rec.append([now, per, PENALTY, d, b_, a_, 0, 0, 5, 1, -1, -1, score[0], score[1], 0, 0, 2])
            set_units(now)
            return
        y_ = rand()
        j = 0
        while j < len(_PEN_CUM) - 1 and _PEN_CUM[j] < y_:
            j += 1
        mins, nxt, code, minor = 2, 0, j, True
        if x < PEN_FIGHT + PEN_COINC + PEN_DOUBLE:
            mins, nxt, code = 4, 120.0, DOUBLE_CODE
        elif x < PEN_FIGHT + PEN_COINC + PEN_DOUBLE + PEN_MAJOR:
            mins, code, minor = 5, MAJOR_CODE, False
        p = -1 if code == BENCH else _choose(rand, u, PIMW)
        drew = _choose(rand, U[d][0], AST)
        if p >= 0:
            st[p * NS + PIM] += mins
        first_part = 300.0 if not minor else 120.0
        if len(pens[o]) < 2:
            pens[o].append([now + first_part, minor, nxt])
        else:
            queue[o].append([first_part, minor, nxt])
        # a side with its goalie out for an extra attacker puts him back on a penalty against it
        back = g_in[o] < 0
        if back:
            credit(o, now)
            g_in[o] = pulled_for[o]
            g_since[o] = now
            pull_at[o] = max(pull_at[o], t + 6.0) if pull_at[o] < INF else INF
            plan_pull(o, now)
        if rec is not None:
            rec.append([now, per, PENALTY, o, p, drew, 0, 0, code, 0, -1, -1, score[0], score[1], 0, 0, mins])
            if back:
                rec.append([now, per, BACK, o, g_in[o], -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
        set_units(now)

    # ---- the periods ----
    out_ot = 0
    while True:
        if per > 3:
            if PLAYOFF:
                tend = float(PLAYOFF_OT)
            else:
                tend = float(OT_LEN)
                ot3 = True
        t = 0.0
        # the period opens with the first line and pair (the extra attacker's goalie back in net)
        for o in (0, 1):
            if g_in[o] < 0:
                g_in[o] = pulled_for[o]
            g_since[o] = base_abs
            cf[o] = 0 if per == 1 else cf[o]
            cd[o] = 0 if per == 1 else cd[o]
            pull_at[o] = INF
        set_units(base_abs, force=True)
        for o in (0, 1):
            on_since[o] = base_abs
            sF[o] = sD[o] = base_abs
        if rec is not None:
            rec.append([base_abs, per, START, -1, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
            for o in (0, 1):
                rec.append([base_abs, per, CHANGE, o, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0,
                            list(U[o][0])])
        if per == 3:
            plan_pull(0, base_abs)
            plan_pull(1, base_abs)
        pn = pen_next()
        decided = False
        gap = FACEOFF_GAP
        while True:
            dt = -log(1.0 - rand()) / R + gap
            gap = 0.0
            tn = t + dt
            ts, what = tend, 0
            # the next thing on the clock: a shift, a penalty served, a goalie pulled, the period's end
            v = nF[0] - base_abs
            if v < ts:
                ts, what = v, 1
            v = nF[1] - base_abs
            if v < ts:
                ts, what = v, 2
            v = nD[0] - base_abs
            if v < ts:
                ts, what = v, 3
            v = nD[1] - base_abs
            if v < ts:
                ts, what = v, 4
            if pn < ts:
                ts, what = pn, 5
            if pull_at[0] < ts:
                ts, what = pull_at[0], 6
            if pull_at[1] < ts:
                ts, what = pull_at[1], 7
            if tn < ts:
                t = tn
                x = rand() * R
                if x < ra + rh:
                    g0 = score[0] + score[1]
                    attempt(0 if x < ra else 1)
                    if score[0] + score[1] != g0:
                        pn = pen_next()
                        if per > 3:
                            decided = True
                            break
                        # the faceoff at centre and the next rush up the ice: no chance comes in the first seconds
                        gap = FACEOFF_GAP
                else:
                    penalty(0 if x < ra + rh + pa else 1)
                    pn = pen_next()
                continue
            t = ts
            now = base_abs + t
            if what == 0:
                break
            if what <= 2:
                change(what - 1, 0, now)
            elif what <= 4:
                change(what - 3, 1, now)
            elif what == 5:
                for o in (0, 1):
                    for j in range(len(pens[o]) - 1, -1, -1):
                        if pens[o][j][0] <= now + 1e-6:
                            end_penalty(o, j, now)
                            if rec is not None:
                                rec.append([now, per, PP_END, o, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0,
                                            0, 0])
                set_units(now)
                pn = pen_next()
            else:
                o = what - 6
                pull_at[o] = INF
                n = strength()
                if score[1 - o] - score[o] > 0 and g_in[o] >= 0:
                    if n[o] < n[1 - o] and t < PERIOD - 30:
                        pull_at[o] = min(pen_next(), PERIOD - 30.0)
                    else:
                        g_credit(o, now)
                        pulled_for[o] = g_in[o]
                        credit(o, now)
                        g_in[o] = -1
                        # the goalie heads for the bench, then the extra attacker's unit comes out
                        if rec is not None:
                            rec.append([now, per, PULL, o, pulled_for[o], -1, 0, 0, 0, 0, -1, -1, score[0], score[1],
                                        0, 0, 0])
                        set_units(now)
        # the period is over: every skater's and goalie's time to its end
        now = base_abs + t
        for o in (0, 1):
            credit(o, now)
            if mode[o] == 0:
                charge(o, now)
                sF[o] = sD[o] = now
            if g_in[o] < 0:
                g_in[o] = pulled_for[o]
                g_since[o] = now
            g_credit(o, now)
        if rec is not None:
            rec.append([now, per, END, -1, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
        if per == 1:
            p1a, p1h = score[0], score[1]
        if per == 3:
            reg_a, reg_h = score[0], score[1]
        base_abs += t
        if decided:
            out_ot = 1
            break
        if per >= 3 and score[0] != score[1]:
            break
        if per >= 3 and not PLAYOFF and per == 4:
            out_ot = 2
            break
        if PLAYOFF and per >= 8:
            out_ot = 1
            score[0 if rand() < 0.5 else 1] += 1
            break
        per += 1
        # minors carry over into the next period (the clock is the game's)
        mode[0] = mode[1] = -1
        pn = pen_next()
    if out_ot == 2:
        # THE SHOOTOUT: three rounds, a side out of reach stopping it early, then a round at a time
        made, tries = [0, 0], [0, 0]
        per = 5
        k = 0
        done = False
        while not done:
            for o in (0, 1):
                d = 1 - o
                order = SO_ORDER[o]
                s = order[k % len(order)] if order else -1
                g = g_in[d]
                p = SO_GOAL * (SOK[s] if s >= 0 else 1.0) / (2.0 - GKF[g] if g >= 0 else 1.0)
                p = _clamp(p, 0.1, 0.6)
                ok = rand() < p
                made[o] += ok
                tries[o] += 1
                if rec is not None:
                    rec.append([base_abs, 5, SO_TRY, o, s, g, 0, 0, 0, int(p * 1000), -1, -1, made[0], made[1], 0, 0,
                                1 if ok else 0])
                if k < SO_ROUNDS:
                    left0, left1 = SO_ROUNDS - tries[0], SO_ROUNDS - tries[1]
                    if made[0] > made[1] + left1 or made[1] > made[0] + left0:
                        done = True
                        break
            k += 1
            if not done and k >= SO_ROUNDS and made[0] != made[1]:
                done = True
            if not done and k > 40:
                made[0 if rand() < 0.5 else 1] += 1
                done = True
        w = 0 if made[0] > made[1] else 1
        score[w] += 1
        if rec is not None:
            rec.append([base_abs, 5, END, -1, -1, -1, 0, 0, 0, 0, -1, -1, score[0], score[1], 0, 0, 0])
    w = 1 if score[1] > score[0] else 0
    return (score[0], score[1], out_ot, first, reg_a, reg_h, p1a, p1h, deep[w], en_goals)


# ---- many games --------------------------------------------------------------------------------------------------

def _rng_for(base: int, i: int) -> random.Random:
    return random.Random(base * 1_000_003 + i)


def base_seed(home: str, away: str, date: str = "") -> int:
    """A match's seed: the same game from the same inputs on every run and machine."""
    h = hashlib.sha256(f"simrink|{SEED}|{date}|{away}|{home}".encode()).hexdigest()
    return int(h[:12], 16)


#: A skater's lines kept from every game, and a goalie's.
SKATER_TRACK = (G, A, SOG, BLK, TOI, PPG, PPA, PIM)
GOALIE_TRACK = (SA, SV, GA, TOI)


class Runs:
    """TRIALS games' results: the score, how it ended, who scored first, and every tracked player's lines."""

    def __init__(self, n_players: int):
        self.away = array("h")
        self.home = array("h")
        self.ot = array("b")                 # 0 regulation, 1 overtime, 2 shootout
        self.first = array("b")
        self.reg = (array("h"), array("h"))  # the score after sixty minutes
        self.p1 = (array("b"), array("b"))   # the first period's goals
        self.deep = array("b")               # the winner's deepest hole
        self.en = array("b")                 # empty-net goals
        self.lines = {}                      # (player, stat) -> array('h')
        self.n_players = n_players

    def track(self, pairs) -> None:
        for p in pairs:
            self.lines.setdefault(p, array("h"))

    def add(self, res, st: list) -> None:
        a, h, ot, first, ra, rh, pa, ph, deep, en = res
        self.away.append(a)
        self.home.append(h)
        self.ot.append(ot)
        self.first.append(first)
        self.reg[0].append(ra)
        self.reg[1].append(rh)
        self.p1[0].append(min(pa, 120))
        self.p1[1].append(min(ph, 120))
        self.deep.append(min(deep, 120))
        self.en.append(min(en, 120))
        for (p, s), arr in self.lines.items():
            v = st[p * NS + s]
            arr.append(int(v) if s != TOI else int(min(v, 30000)))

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
        track = [(p, s) for p in range(n)
                 for s in (GOALIE_TRACK if match.players[p][2] == "G" else SKATER_TRACK)]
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
    """(home wins, over the total, away goals, home goals) across ``runs``."""
    n = len(runs) or 1
    hw = sum(1 for a, h in zip(runs.away, runs.home) if h > a)
    over = sum(1 for a, h in zip(runs.away, runs.home) if a + h > total)
    return hw / n, over / n, _mean(runs.away), _mean(runs.home)


def team_sog(match: Match, runs: Runs, o: int) -> float:
    return sum(_avg(runs, p, SOG) or 0.0 for p, pl in enumerate(match.players) if pl[1] == o and pl[2] != "G")


def calibrate(match: Match, base: int, rounds: int = CAL_ROUNDS, trials: int = CAL_TRIALS, first: int = 0) -> list:
    """Each side's finishing to the market's win and total, its shots to its target, and every skater and goalie
    the board projects to his projection. Each round plays `trials` games (seeds apart from the main run's) and
    moves every number part of the way; returns what each round measured.

    THE TWO MARKET NUMBERS ARE SOLVED THROUGH A YARDSTICK: the Poisson means that would win and go over as the
    games played did (`_solve_mu`) are set beside the means that win and go over as the market says; each side's
    finishing moves by their ratio. The yardstick's own error (a pulled goalie's empty-netters, the shootout's
    one goal) is the same on both sides of the ratio, so it cancels."""
    notes = []
    for rnd in range(rounds):
        runs = simulate(match, trials, base, start=10_000_000 + (first + rnd) * 100_000)
        pw, po, ma, mh = measure(runs, match.total)
        sog = [team_sog(match, runs, 0), team_sog(match, runs, 1)]
        notes.append({"round": rnd + 1, "p_home": round(pw, 4), "p_over": round(po, 4), "away": round(ma, 3),
                      "home": round(mh, 3), "sog": [round(x, 2) for x in sog],
                      "eff": [round(e, 4) for e in match.eff], "vol": [round(v, 4) for v in match.vol]})
        seen = _solve_mu(_clamp(pw, 0.03, 0.97), _clamp(po, 0.03, 0.97), match.total, guess=(ma, mh))
        for o in (0, 1):
            match.eff[o] = _clamp(match.eff[o] * (match.mu[o] / max(0.2, seen[o])) ** 0.9, 0.35, 3.0)
            if sog[o] > 1.0:
                match.vol[o] = _clamp(match.vol[o] * (match.sog_target[o] / sog[o]) ** 0.9, 0.4, 2.5)
            _pull_players(match, o, runs)
    return notes


#: How far a skater's own numbers move toward the board's projection in one round, and their bounds.
PULL_DAMP = 0.8
PULL_BOUNDS = (0.4, 2.5)


def _pull_players(match: Match, o: int, runs: Runs) -> None:
    """Every skater the board projects pulled toward his shots on goal (his attempts), goals (his finishing),
    assists and blocks; each by the ratio of the board's number to the games', part of the way."""
    proj = match.proj[o]
    if not proj:
        return
    for name, mk in proj.items():
        p = match.index.get((o, name))
        if p is None or match.players[p][2] == "G":
            continue
        for market, s, arr in (("sog", SOG, match.att), ("blocks", BLK, match.blk), ("assists", A, match.ast)):
            want = mk.get(market)
            got = _avg(runs, p, s)
            if want is None or got is None:
                continue
            want = float(want)
            if want <= 0.02 or got <= 0.02:
                continue
            k = _clamp((want / got) ** PULL_DAMP, 0.7, 1.4)
            if s == A:
                match.ast_pp[p] = _clamp(match.ast_pp[p] * k, 0.02, 40.0)
            if s == SOG:
                match.att_pp[p] = _clamp(match.att_pp[p] * k, 0.2, 120.0)
            arr[p] = _clamp(arr[p] * k, 0.02, 60.0)
        want = mk.get("goals")
        got = _avg(runs, p, G)
        if want is not None and got and float(want) > 0.01 and got > 0.01:
            match.fin[p] = _clamp(match.fin[p] * _clamp((float(want) / got) ** PULL_DAMP, 0.75, 1.33), 0.45, 2.2)


def _key_players(match: Match, runs: Runs) -> list:
    """The lines the median game is matched on: each side's two leading shooters' shots on goal and each starter's
    saves."""
    out = []
    for o in (0, 1):
        sk = [p for p, pl in enumerate(match.players) if pl[1] == o and pl[2] != "G"]
        sk.sort(key=lambda p: -(_avg(runs, p, SOG) or 0.0))
        out += [(p, SOG) for p in sk[:2]]
        g = match.goalies[o][0]
        if g >= 0:
            out.append((g, SV))
    return [k for k in out if k in runs.lines]


def pick_game(runs: Runs, keys: list, members: list, around: list | None = None, ending: bool = False,
              aim: dict | None = None) -> int | None:
    """Of the games in ``members``, the median one: nearest the median margin and total, then nearest each key
    line's median (engine/simgame.pick_game's rule). ``ending``: the way most of them end counts too (a game that
    went to extra time is a step further from a typical game most of which end in regulation, and the other way).
    ``aim``: a tail kind's score to sit nearest (simgame.tail_cut), the rest matched to the games nearest it."""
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


#: Hockey's words, each tail kind's own reach (simgame.tail_cut): a goal fest is 8 goals or more, a goalie duel 3 or
#: fewer, a blowout the favourite by 4 or more, however much the outer fifth allows.
FEST_GOALS = 8
DUEL_GOALS = 3
BLOWOUT_BY = 4


def kinds(runs: Runs, fav: int) -> dict:
    """The games each replay is chosen from: ``{kind: (indexes, share, aim)}`` — the typical game (the favourite's
    wins), the upset, the nail-biter (one goal or extra time), the goal fest and the goalie duel (the top and bottom
    fifth of goals, at least 8 and at most 3), the blowout (four goals or more) and the comeback (a win from two down
    or more); ``aim``, a tail kind's cut and the score its game shown sits nearest (simgame.tail_kinds)."""
    n = len(runs)
    idx = range(n)
    fav_wins = [i for i in idx if (runs.home[i] > runs.away[i]) == bool(fav)]
    dog_wins = [i for i in idx if (runs.home[i] > runs.away[i]) != bool(fav)]
    share = (lambda xs: len(xs) / n if n else 0.0)
    out = {"typical": (fav_wins, share(fav_wins), None), "upset": (dog_wins, share(dog_wins), None)}
    close = [i for i in idx if abs(runs.home[i] - runs.away[i]) <= 1 or runs.ot[i]]
    tails = S.tail_kinds(runs, fav, FEST_GOALS, DUEL_GOALS, BLOWOUT_BY)
    back = [i for i in idx if runs.deep[i] >= 2]
    out["thriller"] = (close, share(close), None)
    for kind, tail in (("goalfest", "fest"), ("duel", "low"), ("blowout", "blow")):
        members, aim = tails[tail]
        out[kind] = (members, share(members), aim)
    out["comeback"] = (back, share(back), None)
    return out


# ---- the game shown ----------------------------------------------------------------------------------------------

def win_prob(elapsed: float, away: int, home: int, mu_a: float, mu_h: float, playoff: bool = False) -> float:
    """The home side's chance from the score and the clock: each side's goals still to come Poisson at its rate
    over the minutes left, a tie going to extra time at even odds (a touch to home)."""
    left = max(0.0, 3600.0 - elapsed)
    if elapsed >= 3600.0:
        return 1.0 if home > away else 0.0 if away > home else 0.52
    la, lh = mu_a * left / 3600.0, mu_h * left / 3600.0
    pa = [_pois(k, la) for k in range(12)]
    ph = [_pois(k, lh) for k in range(12)]
    win = tie = 0.0
    d0 = home - away
    for i, x in enumerate(pa):
        for j, y in enumerate(ph):
            dd = d0 + j - i
            if dd > 0:
                win += x * y
            elif dd == 0:
                tie += x * y
    return _clamp(win + 0.52 * tie, 0.0, 1.0)


#: The dots a faceoff is taken on: centre ice, the four neutral-zone dots and the four end-zone dots.
DOTS = ((0.0, 0.0), (20.0, 22.0), (20.0, -22.0), (-20.0, 22.0), (-20.0, -22.0), (69.0, 22.0), (69.0, -22.0),
        (-69.0, 22.0), (-69.0, -22.0))
STOP_REASONS = ("icing", "offside", "puck-in-netting", "goalie-stopped-after-sog", "puck-in-benches", "high-stick",
                "puck-frozen", "tv-timeout")
#: A game's hits, takeaways and giveaways a team (the league's), and the whistles between faceoffs.
HITS_GAME, TAKES_GAME, GIVES_GAME = 21.0, 7.0, 9.0
WHISTLES_GAME = 26.0


def decorate(match: Match, plays: list, rand) -> tuple:
    """The game's faceoffs, whistles, hits, takeaways and giveaways, laid over its events (none of them moves the
    score: they are drawn after the game from their own generator, by who was on the ice and his own rates). Returns
    (every event in order, each player's [hits, takeaways, giveaways, faceoffs won, faceoffs lost])."""
    extra: dict = {}

    def bump(p, k):
        if p >= 0:
            extra.setdefault(p, [0, 0, 0, 0, 0])[k] += 1
    on = [[], []]
    out = []
    hits = {p: match.hit[p] for p in range(len(match.players))}

    def centre(o):
        return next((p for p in on[o] if match.players[p][2] == "C"),
                    next((p for p in on[o] if match.players[p][2] != "D"), on[o][0] if on[o] else -1))

    def faceoff(t, per, x, y):
        a, h = centre(0), centre(1)
        win = 1 if rand() < 0.5 else 0
        w, l_ = (h, a) if win else (a, h)
        bump(w, 3)
        bump(l_, 4)
        out.append([t, per, FACEOFF, win, w, l_, x, y, 0, 0, -1, -1, None, None, 0, 0, 0])

    def fill(t0, t1, per):
        """Hits, takeaways and giveaways between two moments, by who was on."""
        span = t1 - t0
        if span <= 0:
            return
        for o in (0, 1):
            if not on[o]:
                continue
            for kind, rate in ((HIT_K, HITS_GAME), (TAKE, TAKES_GAME), (GIVE, GIVES_GAME)):
                lam = rate * span / 3600.0
                k, u, pk = 0, rand(), math.exp(-lam)
                cum = pk
                while u > cum and k < 6:
                    k += 1
                    pk *= lam / k
                    cum += pk
                for _ in range(k):
                    tt = t0 + span * rand()
                    if kind == HIT_K:
                        who = _choose(rand, on[o], hits)
                        them = on[1 - o][int(rand() * len(on[1 - o]))] if on[1 - o] else -1
                        bump(who, 0)
                        y = (1 if rand() < 0.5 else -1) * (30.0 + 10.0 * rand())
                    else:
                        who = on[o][int(rand() * len(on[o]))]
                        them = -1
                        bump(who, 1 if kind == TAKE else 2)
                        y = (rand() * 2 - 1) * 38.0
                    x = (rand() * 2 - 1) * 85.0
                    out.append([tt, per, kind, o, who, them, round(x, 1), round(y, 1), 0, 0, -1, -1, None, None, 0,
                                0, 0])
    pending = None                       # a faceoff waiting for the lines that come out for it
    prev_t = None
    quiet = (CHANGE, BACK, PULL, HOOKED, PP_END)
    for r in plays:
        t, per, kind = r[0], r[1], r[2]
        if pending is not None and (kind not in quiet or t > pending[0]):
            faceoff(*pending)
            pending = None
        if kind == CHANGE:
            on[r[3]] = [p for p in r[16] if p >= 0]
            out.append(r)
            continue
        if kind == START:
            out.append(r)
            prev_t = t
            if per <= 4:
                pending = (t + 0.1, per, 0.0, 0.0)
            continue
        if per <= 4 and prev_t is not None:
            fill(prev_t, t, per)
        prev_t = t
        out.append(r)
        if kind == GOAL:
            pending = (t + 0.5, per, 0.0, 0.0)
        elif kind == PENALTY and r[3] >= 0:
            pending = (t + 0.5, per, -69.0 if r[3] == 1 else 69.0, 22.0 if rand() < 0.5 else -22.0)
        elif kind == SHOT_ON and rand() < 0.45:
            out.append([t + 0.3, per, STOP, -1, -1, -1, 0, 0, STOP_REASONS.index("goalie-stopped-after-sog"), 0, -1,
                        -1, None, None, 0, 0, 0])
            pending = (t + 0.6, per, 69.0 if r[3] == 1 else -69.0, 22.0 if rand() < 0.5 else -22.0)
        elif kind in (MISSED, BLOCKED_K) and rand() < 0.22:
            out.append([t + 0.4, per, STOP, -1, -1, -1, 0, 0, int(rand() * 3), 0, -1, -1, None, None, 0, 0, 0])
            dot = DOTS[1 + int(rand() * (len(DOTS) - 1))]
            pending = (t + 0.7, per, dot[0], dot[1])
    if pending is not None:
        faceoff(*pending)
    out.sort(key=lambda r: r[0])
    return out, extra


def replay(match: Match, base: int, i: int) -> dict:
    """Game ``i`` again, every event recorded and the game's faceoffs, whistles, hits, takeaways and giveaways laid
    over it, with the home team's chance after each event and both box scores."""
    M = match.pack()
    st = [0] * (len(match.players) * NS)
    rec: list = []
    res = play(_rng_for(base, i).random, M, st, rec)
    a, h, ot, first = res[0], res[1], res[2], res[3]
    for r in rec:
        if r[2] in (SHOT_ON, MISSED, BLOCKED_K, GOAL):
            x, y = r[6], r[7]
            if r[2] == BLOCKED_K:
                x, y = x + 0.25 * (89.0 - x), 0.75 * y
            if r[3] == 0:
                x, y = -x, -y
            r[6], r[7] = round(x, 1), round(y, 1)
    plays, extra = decorate(match, rec, random.Random(base * 7919 + i).random)
    # running score through the decorations; the home side's chance at each period's start, each minute and after
    # every goal and penalty (`wp`: [second, chance in thousandths])
    sa = sh = 0
    mu_a, mu_h = match.mu
    wp = []
    next_min = 0.0
    for r in plays:
        if r[12] is None:
            r[12], r[13] = sa, sh
        else:
            sa, sh = r[12], r[13]
        t_, per_, k_ = r[0], r[1], r[2]
        if k_ in (START, GOAL, PENALTY, END, SO_TRY) or (per_ <= 3 and t_ >= next_min):
            if per_ <= 3:
                w = win_prob(t_, sa, sh, mu_a, mu_h, match.playoff)
            elif k_ == END and per_ >= 4 or per_ >= 5:
                w = (1.0 if h > a else 0.0) if k_ == END else (1.0 if sh > sa else 0.0 if sa > sh else 0.52)
            else:
                w = 1.0 if sh > sa else 0.0 if sa > sh else 0.52
            wp.append([round(t_, 1), int(round(w * 1000))])
            if per_ <= 3:
                next_min = (int(t_ // 60) + 1) * 60.0
    # each row as short as its kind allows: a line change its side and skaters, a hit, a takeaway, a giveaway or a
    # faceoff its side, its two players and the spot, a whistle its reason, a moment its side and players
    rows = []
    for r in plays:
        k_ = r[2]
        r[0] = round(r[0], 1)
        if k_ == CHANGE:
            rows.append([r[0], r[1], k_, r[3], r[16]])
        elif k_ in (HIT_K, TAKE, GIVE, FACEOFF):
            rows.append(r[:8])
        elif k_ == STOP:
            rows.append([r[0], r[1], k_, -1, r[8]])
        elif k_ in (START, END, PP_END, PULL, BACK, HOOKED):
            rows.append(r[:6] + [r[12], r[13]])
        else:
            rows.append(r[:17])
    plays = rows
    box = {}
    for p in range(len(match.players)):
        line = [int(round(v)) if k != TOI else int(round(v)) for k, v in enumerate(st[p * NS:(p + 1) * NS])]
        ex = extra.get(p)
        if ex:
            line[HIT] = ex[0]
        if any(line) or ex:
            box[str(p)] = line + (list(ex[1:]) if ex else [0, 0, 0, 0])
    # the goalies' decisions: the winner's goalie of record and the loser's (an overtime or shootout loss its own)
    dec = {}
    win_side = 1 if h > a else 0
    for o in (0, 1):
        gs = [g for g in match.goalies[o] if g >= 0 and str(g) in box]
        if not gs:
            continue
        g = max(gs, key=lambda q: box[str(q)][TOI])
        dec[str(g)] = "W" if o == win_side else ("OTL" if ot else "L")
    # the game-winning goal: the winner's goal that put it one past the loser's final
    gwg = None
    lose_final = min(a, h)
    n_w = 0
    for r in plays:
        if r[2] == GOAL and r[3] == win_side:
            n_w += 1
            if n_w == lose_final + 1:
                gwg = r[4]
                break
    return {"seed": i, "away": a, "home": h, "ot": int(ot), "first": first, "plays": plays, "box": box,
            "decision": dec, "gwg": gwg, "wp": wp}


# ---- the board's picks counted -----------------------------------------------------------------------------------

#: A board market as the lines a game keeps: the sum of these stats (an anytime goal: one or more).
PROP_STATS = {"sog": (SOG,), "goals": (G,), "assists": (A,), "points": (G, A), "blocks": (BLK,), "saves": (SV,),
              "anytime_goal": (G,), "pp_points": (PPG, PPA), "goals_against": (GA,), "shots_against": (SA,)}


def name_key(name) -> str:
    return S.name_key(name)


def _player(match: Match, name, sides):
    return S._player(match, name, sides)


def leg_outcomes(match: Match, runs: Runs, leg: dict):
    """Each game played, its verdict on one pick or parlay leg (``{player, team, market, side, line}``): 1 where it
    came in, 0 where it missed, 2 where it pushed. None where the game does not play the leg's player or market."""
    stats = PROP_STATS.get(str(leg.get("market") or ""))
    if not stats:
        return None
    sides = [0, 1] if leg.get("team") not in match.codes else [match.codes.index(leg.get("team"))]
    p = _player(match, leg.get("player"), sides)
    if p is None:
        return None
    arrs = [a for a in (runs.lines.get((p, s)) for s in stats) if a is not None]
    if len(arrs) != len(stats):
        return None
    try:
        line = float(leg.get("line")) if leg.get("line") is not None else 0.5
    except (TypeError, ValueError):
        return None
    under = str(leg.get("side") or "over").lower() in ("under", "no")
    anytime = leg.get("market") == "anytime_goal"
    vals = arrs[0] if len(arrs) == 1 else [sum(v) for v in zip(*arrs)]
    out = bytearray(len(runs))
    for i, v in enumerate(vals):
        if anytime:
            v = 1 if v > 0 else 0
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
                    "legs": [{k: l.get(k) for k in S.PARLAY_LEG_KEYS if l.get(k) is not None} for l in legs],
                    "hit": round(won / n, 4), "void": round(void / n, 4), "apart": round(apart, 4)})
    return out


# ---- one match, start to finish ----------------------------------------------------------------------------------

def run(inputs: dict, trials: int = TRIALS, date: str = "", cal_rounds: int = CAL_ROUNDS,
        cal_trials: int = CAL_TRIALS, props=None, parlays=None, xg_fn=None, fit=None, legs=None) -> dict:
    """Calibrate, play ``trials`` games, pick the median game and its kin, and replay them: the payload one game
    page reads (see `payload`); ``legs``, every priced prop on the game as the games played it (simgame.leg_bits)."""
    t0 = time.monotonic()
    match = Match(inputs, xg_fn)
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
    runs.scripts = LP.label(runs.away, runs.home, runs.p1, match.codes, LEAD_BIG, "after the first period",
                            inputs.get("total"))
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


def _lines_of(runs: Runs, p: int, stats) -> dict:
    lines = {}
    for s in stats:
        arr = runs.lines.get((p, s))
        if arr is None:
            continue
        xs = sorted(arr)
        if s == TOI:
            lines["toi"] = {"mean": round(_mean(arr) / 60.0, 2), "p10": round(_quantile(xs, 0.1) / 60.0, 1),
                            "p50": round(_quantile(xs, 0.5) / 60.0, 1), "p90": round(_quantile(xs, 0.9) / 60.0, 1)}
            continue
        if not any(arr):
            continue
        lines[STAT_NAMES[s]] = {"mean": round(_mean(arr), 3), "p10": _quantile(xs, 0.1), "p50": _quantile(xs, 0.5),
                                "p90": _quantile(xs, 0.9)}
    return lines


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
                                      for s in (G, A, SOG, SV)])
    for kind_name, (members, share, aim) in groups.items():
        if kind_name != "typical" and (share < 0.02 or len(members) < 40):
            continue
        i = pick_game(runs, keys, members, around=every if kind_name == "typical" else None,
                      ending=kind_name in ("typical", "upset", "blowout", "goalfest", "duel"), aim=aim)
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
    over = sum(1 for t in tot if t > match.total)
    finals: dict = {}
    for i in range(n):
        k = (runs.away[i], runs.home[i])
        finals[k] = finals.get(k, 0) + 1
    common = sorted(finals.items(), key=lambda kv: -kv[1])[:8]
    margin_hist = [0] * 13
    for m in marg:
        margin_hist[_clamp(m, -6, 6) + 6] += 1
    total_hist = [0] * 13
    for t in tot:
        total_hist[min(t, 12)] += 1
    # THE LEARNED RANGES (engine/simfit, 2026-12-02): each player's lines of a stat the record has fitted stretched
    # about their own median, after the games shown are picked and replayed, before his range and the props and
    # parlays counted on him are read
    # WATCH IT COME IN (2026-12-02): the shown games' own lines, kept before the stretch (simgame.mark_shown)
    runs.shown = S.ShownLines(runs.lines, [g["seed"] for g in replays.values()])
    SFIT.widen(runs.lines, STAT_NAMES, fit)
    players = []
    for p, (name, side, position, _num) in enumerate(match.players):
        lines = _lines_of(runs, p, GOALIE_TRACK if position == "G" else SKATER_TRACK)
        if not lines:
            continue
        row = {"i": p, "name": name, "side": side, "pos": position, "lines": lines}
        if position == "G":
            ga = runs.lines.get((p, GA))
            sa = runs.lines.get((p, SA))
            if ga is not None and sa is not None:
                played = [k for k in range(n) if sa[k] > 0]
                row["shutout"] = round(sum(1 for k in played if ga[k] == 0) / n, 4) if n else 0.0
                row["starts"] = round(len(played) / n, 4) if n else 0.0
        else:
            g = runs.lines.get((p, G))
            a = runs.lines.get((p, A))
            if g is not None:
                row["goal"] = round(sum(1 for v in g if v > 0) / n, 4)
            if g is not None and a is not None:
                pts = sorted(x + y for x, y in zip(g, a))
                row["lines"]["points"] = {"mean": round(_mean(pts), 3), "p10": _quantile(pts, 0.1),
                                          "p50": _quantile(pts, 0.5), "p90": _quantile(pts, 0.9)}
                row["point"] = round(sum(1 for v in pts if v > 0) / n, 4)
        players.append(row)
    # who scores first (the board's first-goal market): each skater's share of the games he scored the first goal in
    # is not kept game by game; the side is
    regs = [runs.reg[1][i] - runs.reg[0][i] for i in range(n)]
    out = {
        "version": VERSION, "league": "nhl", "trials": n, "away": match.away, "home": match.home,
        "spread": match.spread, "total": match.total,
        "market": {"p_home": round(match.p_home_target, 4), "p_over": round(match.p_over_target, 4),
                   "p_cover": match.p_cover_market},
        "implied": {"away": round(match.mu[0], 3), "home": round(match.mu[1], 3)},
        "points": {"away": round(_mean(runs.away), 3), "home": round(_mean(runs.home), 3)},
        "median": {"away": _quantile(sorted(runs.away), 0.5), "home": _quantile(sorted(runs.home), 0.5),
                   "margin": med_margin, "total": _quantile(sorted(tot), 0.5)},
        "p_home_win": round(p_home, 4), "p_tie": 0.0,
        "p_ot": round(sum(1 for x in runs.ot if x) / n, 4) if n else 0.0,
        "p_so": round(sum(1 for x in runs.ot if x == 2) / n, 4) if n else 0.0,
        "p_home_cover": round(cover / n, 4) if n else 0.0, "p_push": 0.0,
        "p_over": round(over / n, 4) if n else 0.0,
        "p_reg": {"away": round(sum(1 for d in regs if d < 0) / n, 4) if n else 0.0,
                  "home": round(sum(1 for d in regs if d > 0) / n, 4) if n else 0.0,
                  "tie": round(sum(1 for d in regs if d == 0) / n, 4) if n else 0.0},
        "p_first": {"away": round(sum(1 for f in runs.first if f == 0) / n, 4) if n else 0.0,
                    "home": round(sum(1 for f in runs.first if f == 1) / n, 4) if n else 0.0},
        "p_first_period": {"away": round(sum(1 for i in range(n) if runs.p1[0][i] > runs.p1[1][i]) / n, 4),
                           "home": round(sum(1 for i in range(n) if runs.p1[1][i] > runs.p1[0][i]) / n, 4),
                           "goals": round(_mean([runs.p1[0][i] + runs.p1[1][i] for i in range(n)]), 3)}
        if n else {},
        "p_en": round(sum(1 for x in runs.en if x) / n, 4) if n else 0.0,
        "p_comeback": round(sum(1 for x in runs.deep if x >= 2) / n, 4) if n else 0.0,
        "margin_mean": round(_mean(marg), 3), "margin_sd": round(S._spread(marg), 3),
        "margin_hist": margin_hist, "total_hist": total_hist,
        "finals": [[a, h, c] for (a, h), c in common],
        "players": players,
        "roster": [[name, side, position, num] for name, side, position, num in match.players],
        "units": {"forwards": [[list(ln) for ln in match.F[o]] for o in (0, 1)],
                  "defence": [[list(pr) for pr in match.D[o]] for o in (0, 1)],
                  "pp": [[list(u) for u in match.PPu[o]] for o in (0, 1)],
                  "pk": [[list(u) for u in match.PKu[o]] for o in (0, 1)],
                  "goalies": [list(match.goalies[o]) for o in (0, 1)],
                  "f_share": [[round(w, 3) for w in match.Fw[o]] for o in (0, 1)],
                  "d_share": [[round(w, 3) for w in match.Dw[o]] for o in (0, 1)]},
        "goalie_factor": {str(g): round(match.gkf[g], 3) for o in (0, 1) for g in match.goalies[o] if g >= 0},
        "playoff": match.playoff,
        "eff": [round(e, 4) for e in match.eff], "vol": [round(v, 4) for v in match.vol],
        "sog_target": [round(x, 2) for x in match.sog_target],
        "replays": replays,
        "score_odds": S.score_odds(runs.away, runs.home, S.shown_scores(replays), "nhl"),
        "score_exp": S.score_expect(runs.away, runs.home, S.shown_scores(replays), "nhl"),
        "fields": list(FIELDS), "kinds": list(KIND_NAMES), "shot_types": list(SHOT_TYPES),
        "penalties": list(PEN_NAMES), "stops": list(STOP_REASONS), "stats": list(STAT_NAMES),
    }
    return out
