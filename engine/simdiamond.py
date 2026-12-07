"""MLB's Sim Game: a baseball game played plate appearance by plate appearance TRIALS times, and the median game shown.

Ethan, 2026-12-01: "...after you're all done with the NFL simulation games and perfected that and added everything we've
talked about, then I want you to move on to every other sport, starting with college football, then NHL, NBA, MLB.
Obviously leave sports that have not started yet or not currently going till last ... But we want this feature added
for every single sport." and "make sure we are using all of our data and shit like that for simulated games too ...
Wveeey single data we use must be used for this too".

WHAT IS PLAYED. Nine innings (and as many more as it takes, each extra half starting with the automatic runner on
second) as a stream of plate appearances: the count of pitches each one takes, its result (a strikeout, a walk or a hit
by pitch, a single, double, triple or home run, a ground out, fly out, line out or pop out), and what the runners do on
it (a single scores the runner from second more often with two out, a ground ball with a man on first and fewer than
two out is a double play or a force, a fly ball scores the runner from third, a line drive doubles a runner off); the
stolen base tried and the runner caught, the wild pitch, the error; the starter's pitch count and the hook (his own
length, sooner after a bad inning), the bullpen behind him (the middle men, the set-up man in the eighth, the closer
for a save), the times through the order, the walk-off, the home half not played when the home side leads.

WHAT EACH PLATE APPEARANCE IS PLAYED FROM, so every number the site keeps on a baseball game is in it
(simdiamondboard reads them):
  * the hitter's own plate appearances (mlb_pa: what each one came to, by the pitcher's hand), his runs and steals
    (mlb_bat_games), the batted balls he hits and where they land (the hit tracker's coordinates, launch speed and
    angle, distance and trajectory) — a pull hitter's singles go where his do;
  * the pitcher's own batters faced (mlb_pa: what he allows, by the hitter's side), his pitches to a batter and his
    length (mlb_pa's pitch counts), his mix (mlb_pitches: each pitch type's share and speed);
  * the matchup of the two by the odds ratio against the league's own plate appearances (log5), the platoon edge
    where a hitter has too few against a hand to say (engine/mlb/platoon's league norms);
  * the park (its home-run, run and strikeout factors; its walls for the page), tonight's weather (warmth and wind
    carry fly balls), the plate umpire's strikeout tilt, each bullpen's rank and workload (engine/mlb/bullpen).

WHAT IT IS ANCHORED TO, so the typical game is the board's own game and not a second opinion: each team's hitting is
solved so the games played win as often as tonight's moneyline says (vig-free) and score the total; each hitter the
board projects (hits, total bases, home runs) and each starter (strikeouts, outs) is pulled to his projection over the
calibration rounds.

WHAT IS SHOWN. TRIALS games, each from its own seed. The typical game is the median one: of the games the favourite
wins, the one nearest the median margin and total and then each key player's median line (`pick_game`), replayed from
its seed plate appearance by plate appearance, every pitch drawn for the page (`decorate`, its own generator: the game
is the same with or without the drawing). Five more are kept — the upset, the slugfest, the pitchers' duel, the
blowout and the extra-inning (or walk-off) game. Nothing here prices a pick: the counts sit beside the board's numbers,
never in place of them.

Standard library only.
"""

from __future__ import annotations

import hashlib
import math
import random
import time
from array import array

from . import simfit as SFIT
from . import simgame as S

#: Games a match is played (engine/simgame's count, measured there as where the page's numbers stop wobbling) and the
#: calibration rounds' games before them, most of them in the last round.
TRIALS = S.TRIALS
CAL_TRIALS = 1_500
CAL_ROUNDS = 4
CAL_SHAPE = (0.25, 0.5, 1.0, 3.0)
VERSION = 1
SEED = 2026

# ---- a plate appearance's results ---------------------------------------------------------------------------------
K, BB, HBP, S1, S2, S3, HR, GO, FO, LO, PO = range(11)
NC = 11
CAT_NAMES = ("strikeout", "walk", "hit_by_pitch", "single", "double", "triple", "home_run", "ground_out", "fly_out",
             "line_out", "pop_out")
REACH = (BB, HBP, S1, S2, S3, HR)
HIT_CATS = (S1, S2, S3, HR)
OUT_CATS = (GO, FO, LO, PO)
#: The league's plate appearance (MLB regular seasons 2024 and 2025): each result's share. The board's reader measures
#: the league's own off mlb_pa where the history is there (simdiamondboard.league_rates) and this is what it falls back
#: on: 22.4% strikeouts, 8.2% walks, 1.1% hit by a pitch, a .243 average (singles 13.9%, doubles 4.3%, triples 0.35%,
#: home runs 3.0% of plate appearances), the balls in play caught split ground, fly, line and pop-up.
LEAGUE_PA = (0.224, 0.082, 0.011, 0.139, 0.043, 0.0035, 0.030, 0.215, 0.145, 0.047, 0.0605)
#: A hitter facing a starter the third time through the order reaches base more (the league's times-through penalty),
#: and the fourth time more again; a reliever is always the first time.
TTO_REACH = (1.0, 1.0, 1.05, 1.08)

# ---- the runners ---------------------------------------------------------------------------------------------------
#: A single: the runner from first to third (else second) and the runner from second home (else third); with two out
#: (running on contact) each more often. A double: the runner from first home (else third).
S1_1TO3 = (0.27, 0.36)
S1_2HOME = (0.58, 0.86)
S2_1HOME = (0.38, 0.62)
#: A ground out with a man on first and fewer than two out: the double play, else the force at second; with no force,
#: the runner from second to third and the runner from third home (the infield back).
GO_DP = 0.50
GO_FORCE = 0.36
GO_2TO3 = 0.52
GO_3HOME = 0.48
#: A fly out with fewer than two out: the runner from third tags and scores, the runner from second to third.
FO_3HOME = 0.78
FO_2TO3 = 0.28
#: A line out with a man on first and fewer than two out: doubled off; a deep one scores the runner from third.
LO_DOUBLED = 0.04
LO_3HOME = 0.18
#: A ball in play misplayed (the batter safe at first, every runner a base), and a wild pitch or passed ball before a
#: plate appearance with men on (every runner a base).
ERROR_BIP = 0.02
WILD = 0.006
#: A stolen base: the league's tries a chance (a man on first, second open) and how often they are safe; a runner's own
#: replace them (simdiamondboard). Second to third far rarer.
SB_TRY = 0.09
SB_SAFE = 0.79
SB3_SHARE = 0.12

# ---- the pitchers --------------------------------------------------------------------------------------------------
#: Pitches in a plate appearance by its result: the fewest it can take and the chance of each one more (a strikeout
#: about 4.8 pitches, a walk 5.6, a ball in play 3.3; a pitcher's own pitches a batter scale the extra ones).
PITCH_BASE = {K: 3, BB: 4, HBP: 1}
PITCH_MORE = {K: 0.643, BB: 0.615, HBP: 0.643}
PITCH_BASE_BIP = 1
PITCH_MORE_BIP = 0.697
LEAGUE_PPA = 3.9
#: A starter's pitch limit about his own (its spread), the most and least; the early hook (runs allowed before he has
#: finished five) and its chance a batter.
LIMIT_SD = 9.0
LIMIT_RANGE = (55.0, 118.0)
HOOK_RUNS = 5
HOOK_P = 0.45
HOOK_ALWAYS = 7
#: A reliever's pitches and outs before he comes out (a closer finishes his inning).
RELIEF_LIMIT = (21.0, 7.0)
RELIEF_OUTS = 6

#: What a player's game is kept as: NS numbers, the hitter's and then the pitcher's.
NS = 29
(PA, AB, H, B1, B2, B3, HRS, R, RBI, BBS, HBPS, SO, SB, CS, TB, GIDP, SF,
 BF, OUTS, HA, RA, ER, BBA, SOA, HRA, NP, W, L, SV) = range(NS)
STAT_NAMES = ("pa", "ab", "hits", "singles", "doubles", "triples", "home_runs", "runs", "rbis", "walks", "hbp",
              "strikeouts", "stolen_bases", "caught_stealing", "total_bases", "gidp", "sac_flies",
              "batters_faced", "outs", "hits_allowed", "runs_allowed", "earned_runs", "walks_allowed",
              "strikeouts_pitched", "home_runs_allowed", "pitches", "win", "loss", "save")
BAT_TRACK = (PA, H, HRS, R, RBI, BBS, SO, SB, TB, B1, B2)
PIT_TRACK = (OUTS, SOA, HA, ER, BBA, NP, W, SV)

#: What a recorded event holds (`play` with ``rec``): its number, the inning and half (0 the top, 1 the bottom), its
#: kind, the batting side, the batter and the pitcher (-1 none), the result (a PA's category; a steal's base), the runs
#: batted in, the outs and the bases after (a bit a base: 1 first, 2 second, 4 third), the score after, the pitches it
#: took, its flags, and who scored on it.
FIELDS = ("n", "inning", "half", "kind", "side", "a", "b", "cat", "rbi", "outs", "bases", "away", "home", "pitches",
          "flag", "scored")
PA_EV, SB_EV, CS_EV, WP_EV, SUB_EV, START_EV, END_EV, FINAL_EV = range(8)
KIND_NAMES = ("pa", "steal", "caught", "wild_pitch", "pitching_change", "start", "end", "final")
#: A plate appearance's flags: a double play, a sacrifice fly, an error, a force at second, a runner thrown out at
#: the plate or third, a walk-off.
F_DP, F_SF, F_ERR, F_FORCE, F_OUT_ADV, F_WALKOFF = 1, 2, 4, 8, 16, 32

INF = 1e18


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _vig_free(ml_home, ml_away):
    def imp(ml):
        ml = float(ml)
        return 100.0 / (ml + 100.0) if ml > 0 else -ml / (-ml + 100.0)
    try:
        a, h = imp(ml_away), imp(ml_home)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return h / (a + h) if a + h > 0 else None


def _norm(rates) -> list:
    rates = [max(float(x), 1e-6) for x in rates]
    t = sum(rates)
    return [x / t for x in rates]


def matchup(bat, pit, league, env=None, reach=1.0) -> list:
    """One plate appearance's result shares: the hitter's and the pitcher's against the league's (the odds ratio,
    log5), then the park, the weather and the umpire (``env``: a multiplier a result), then ``reach`` on every result
    that puts him on base (the team's lever, a starter's times through the order)."""
    out = [b * p / max(lg, 1e-6) for b, p, lg in zip(bat, pit, league)]
    if env is not None:
        out = [x * e for x, e in zip(out, env)]
    if reach != 1.0:
        for c in REACH:
            out[c] *= reach
    return _norm(out)


def _cum(ps) -> tuple:
    acc, out = 0.0, []
    for x in ps:
        acc += x
        out.append(acc)
    out[-1] = 1.0
    return tuple(out)


def env_factors(park: dict | None, weather: dict | None, ump_k: float | None) -> list:
    """A multiplier a result for tonight's park, weather and umpire: the park's home runs, its runs on the other hits
    (half of it: its run factor holds the home runs too) and its strikeouts; warm air and a wind blowing out carry fly
    balls (home runs up, fly outs down a little); the plate umpire's strikeout tilt, its walks the other way."""
    park, weather = park or {}, weather or {}
    env = [1.0] * NC
    hr = float(park.get("hr") or 1.0)
    run = float(park.get("run") or 1.0)
    kf = float(park.get("k") or 1.0)
    env[HR] *= _clamp(hr, 0.6, 1.6)
    for c in (S1, S2, S3):
        env[c] *= _clamp(1.0 + 0.5 * (run - 1.0), 0.8, 1.25)
    env[K] *= _clamp(kf, 0.85, 1.15)
    if not weather.get("dome"):
        temp = weather.get("temp_f")
        if temp is not None:
            # about 1% more home runs a degree over seventy, in the league's measured warmth effect
            env[HR] *= _clamp(1.0 + 0.009 * (float(temp) - 70.0), 0.75, 1.3)
        mph = float(weather.get("wind_mph") or 0.0)
        d = str(weather.get("wind_dir") or "")
        if mph and d in ("out", "in"):
            sgn = 1.0 if d == "out" else -1.0
            env[HR] *= _clamp(1.0 + sgn * 0.018 * mph, 0.65, 1.45)
            env[FO] *= _clamp(1.0 - sgn * 0.004 * mph, 0.9, 1.1)
            env[S2] *= _clamp(1.0 + sgn * 0.004 * mph, 0.9, 1.1)
    if ump_k:
        u = _clamp(float(ump_k), 0.9, 1.1)
        env[K] *= u
        env[BB] *= 1.0 / u
    return env


class Match:
    """Two teams ready to play. ``codes[0]`` is the away team, ``codes[1]`` the home team.

    ``inputs`` (engine/simdiamondboard.game_inputs): {"home", "away", "date", "total", "home_ml", "away_ml",
    "run_line", "market": {"p_home", "p_over"}, "park": {...}, "weather": {...}, "ump_k", "league_pa": [11],
    "teams": {code: {"lineup": [hitter x9], "starter": pitcher, "pen": [pitcher ...], "pen_mult"}}}. A hitter: {"name",
    "bats", "pos", "num", "vsL": [11], "vsR": [11], "sb_try", "sb_safe", "speed", "proj": {"hits", "total_bases",
    "home_runs"}}; a pitcher: {"name", "throws", "vsL": [11], "vsR": [11], "ppa", "limit", "proj": {"strikeouts",
    "outs"}, "role"}."""

    def __init__(self, inputs: dict):
        self.inputs = inputs
        self.home, self.away = inputs["home"], inputs["away"]
        self.codes = (self.away, self.home)
        self.total = float(inputs.get("total") or 8.5)
        self.run_line = float(inputs.get("run_line") if inputs.get("run_line") is not None else -1.5)
        mk = inputs.get("market") or {}
        p = mk.get("p_home")
        if p is None:
            p = _vig_free(inputs.get("home_ml"), inputs.get("away_ml"))
        self.p_home_target = _clamp(float(p if p is not None else 0.54), 0.05, 0.95)
        po = mk.get("p_over")
        self.p_over_target = _clamp(float(po if po is not None else 0.5), 0.1, 0.9)
        self.league = list(inputs.get("league_pa") or LEAGUE_PA)
        self.env = env_factors(inputs.get("park"), inputs.get("weather"), inputs.get("ump_k"))
        self.players = []                    # (name, side, role "B"/"P", pos, num)
        self.index = {}
        self.bat = []                        # per hitter player index: (vsL, vsR)
        self.pit = []
        self.lineups = [[], []]
        self.starters = [0, 0]
        self.pens = [[], []]
        self.proj = [{}, {}]
        self.sb = {}
        self.speed = {}
        self.ppa = {}
        self.limit = {}
        self.throws = {}
        self.bats = {}
        self.pen_mult = [1.0, 1.0]
        self.spray = {}
        self.mix = {}
        teams = inputs.get("teams") or {}
        for o, code in enumerate(self.codes):
            t = teams.get(code) or {}
            for h in (t.get("lineup") or [])[:9]:
                p = self._add(h, o, "B")
                self.lineups[o].append(p)
                self.bats[p] = str(h.get("bats") or "R").upper()[:1]
                self.sb[p] = (_clamp(float(h.get("sb_try") if h.get("sb_try") is not None else SB_TRY), 0.0, 0.6),
                              _clamp(float(h.get("sb_safe") if h.get("sb_safe") is not None else SB_SAFE), 0.4, 0.97))
                self.speed[p] = _clamp(float(h.get("speed") if h.get("speed") is not None else 0.5), 0.0, 1.0)
                if h.get("spray"):
                    self.spray[p] = h["spray"]
                if h.get("proj"):
                    self.proj[o][h["name"]] = dict(h["proj"])
            st = t.get("starter")
            if st:
                self.starters[o] = self._add(st, o, "P")
                if st.get("proj"):
                    self.proj[o][st["name"]] = dict(st["proj"])
            for rp in (t.get("pen") or [])[:8]:
                self.pens[o].append(self._add(rp, o, "P"))
            self.pen_mult[o] = _clamp(float(t.get("pen_mult") or 1.0), 0.85, 1.2)
        # the levers the calibration sets: each side's hitting, each hitter's contact and power, each starter's
        # strikeouts and length
        self.off = [1.0, 1.0]
        self.contact = {p: 1.0 for p in range(len(self.players)) if self.players[p][2] == "B"}
        self.power = {p: 1.0 for p in range(len(self.players)) if self.players[p][2] == "B"}
        self.kmul = {p: 1.0 for p in range(len(self.players)) if self.players[p][2] == "P"}
        self.mu = self._implied()

    def _add(self, d: dict, o: int, role: str) -> int:
        p = len(self.players)
        self.players.append((str(d.get("name") or f"{self.codes[o]} {role}{p}"), o, role, str(d.get("pos") or ""),
                             str(d.get("num") or "")))
        self.index[(o, self.players[p][0])] = p
        vl = _norm(d.get("vsL") or self.league)
        vr = _norm(d.get("vsR") or self.league)
        if role == "B":
            self.bat.append(None)
            self.pit.append(None)
            self.bat[p] = (vl, vr)
        else:
            self.bat.append(None)
            self.pit.append((vl, vr))
            self.throws[p] = str(d.get("throws") or "R").upper()[:1]
            self.ppa[p] = _clamp(float(d.get("ppa") or LEAGUE_PPA), 3.4, 4.6)
            lim = d.get("limit")
            if lim is None:
                lim = 88.0 if d.get("role") != "RP" else RELIEF_LIMIT[0]
            self.limit[p] = float(lim)
            if d.get("mix"):
                self.mix[p] = d["mix"]
        return p

    def _implied(self) -> list:
        """The runs each side scores in the market's game: the total split by the moneyline (a run of margin worth about
        nine points of win chance about an even game)."""
        tilt = (self.p_home_target - 0.5) / 0.09
        h = self.total / 2.0 + tilt / 2.0
        a = self.total - h
        return [max(1.5, a), max(1.5, h)]

    def pack(self) -> tuple:
        """Everything a game reads, precomputed: each hitter's cumulative result shares against each pitcher who can
        face him (the starter by his times through the order), each pitcher's extra-pitch chance, the runners'."""
        n = len(self.players)
        tables = {}
        for o in (0, 1):
            d = 1 - o
            pitchers = [self.starters[d]] + self.pens[d]
            for b in self.lineups[o]:
                bats = self.bats.get(b, "R")
                for p in pitchers:
                    if self.pit[p] is None:
                        continue
                    hand = self.throws.get(p, "R")
                    side = ("L" if hand == "R" else "R") if bats == "S" else bats
                    bt = self.bat[b][0 if hand == "L" else 1]
                    pt = self.pit[p][0 if side == "L" else 1]
                    bt = list(bt)
                    c = self.contact.get(b, 1.0)
                    for cat in (S1, S2, S3):
                        bt[cat] *= c
                    bt[HR] *= self.power.get(b, 1.0)
                    pt = list(pt)
                    pt[K] *= self.kmul.get(p, 1.0)
                    rel = p != self.starters[d]
                    reach = self.off[o] * (self.pen_mult[d] if rel else 1.0)
                    if rel:
                        tables[(b, p)] = (_cum(matchup(bt, pt, self.league, self.env, reach)),) * 4
                    else:
                        tables[(b, p)] = tuple(_cum(matchup(bt, pt, self.league, self.env, reach * TTO_REACH[k]))
                                               for k in range(4))
        more = {p: _clamp(PITCH_MORE_BIP * (self.ppa.get(p, LEAGUE_PPA) / LEAGUE_PPA) ** 1.5, 0.5, 0.8)
                for p in range(n) if self.pit[p] is not None}
        return (tables, [list(x) for x in self.lineups], list(self.starters), [list(x) for x in self.pens], more,
                dict(self.sb), dict(self.speed), dict(self.limit), n)


# ---- one game -----------------------------------------------------------------------------------------------------
def play(rand, M, st, rec=None):
    """One game. ``st`` (NS numbers a player) is added to; ``rec``, when given, gets every event (FIELDS). Returns
    (away runs, home runs, innings played, away runs after five, home runs after five, away first inning, home first
    inning, away hits, home hits, away errors, home errors, the winner's deepest hole)."""
    tables, lineups, starters, pens, more, sbr, speed, limits, n = M
    score = [0, 0]
    hits = [0, 0]
    errs = [0, 0]
    f5 = [0, 0]
    i1 = [0, 0]
    up = [0, 0]                              # each side's place in its order
    mound = [starters[0], starters[1]]       # each side's pitcher on the mound
    used = [[], []]                          # each side's relievers in the order they came in
    pen_left = [list(pens[0]), list(pens[1])]
    np = [0] * n                             # pitches thrown
    bf = [0] * n                             # batters faced
    ra = [0] * n                             # runs allowed (to the hook)
    outs_by = [0] * n
    lim = [0.0] * n
    deep = [0, 0]
    ev = 0
    # each starter's limit tonight, about his own
    for q in (0, 1):
        s = starters[q]
        g = (rand() + rand() + rand() + rand() - 2.0) * 1.732  # near normal, sd 1
        lim[s] = _clamp(limits.get(s, 88.0) + LIMIT_SD * g, *LIMIT_RANGE)
    er_log = []                              # each run of the play in hand: earned or not
    lead_taker = [-1, -1]                    # the pitcher of record when each side last took the lead
    allowed_lead = [-1, -1]                  # ... and the pitcher who gave it up
    entered = {}                             # a reliever's lead when he came in

    def pick_reliever(q, inning, lead):
        """Side ``q``'s next arm: the closer for a save in the ninth or later, the set-up man in the eighth with a
        lead or a tie, else the next middle man (the last one left keeps going)."""
        left = pen_left[q]
        if not left:
            return mound[q]
        order = pens[q]
        closer = order[0] if order else -1
        setup = order[1] if len(order) > 1 else -1
        if inning >= 9 and 1 <= lead <= 3 and closer in left:
            p = closer
        elif inning >= 8 and 0 <= lead <= 3 and setup in left:
            p = setup
        else:
            mid = [x for x in left if x not in (closer, setup)]
            p = mid[0] if mid else left[0]
        left.remove(p)
        lim[p] = _clamp(RELIEF_LIMIT[0] + RELIEF_LIMIT[1] * (rand() + rand() - 1.0) * 1.7, 9.0, 40.0)
        entered[p] = lead
        return p

    def change(q, inning, half, outs, bases_mask):
        nonlocal ev
        lead = score[q] - score[1 - q]
        p = pick_reliever(q, inning, lead)
        if p == mound[q]:
            return
        mound[q] = p
        used[q].append(p)
        if rec is not None:
            ev += 1
            rec.append([ev, inning, half, SUB_EV, 1 - q, -1, p, 0, 0, outs, bases_mask, score[0], score[1], 0, 0,
                        []])

    def score_run(o, runner, pitcher, earned=True):
        score[o] += 1
        if runner >= 0:
            st[runner * NS + R] += 1
        if pitcher >= 0:
            st[pitcher * NS + RA] += 1
            ra[pitcher] += 1
            if earned:
                st[pitcher * NS + ER] += 1
        er_log.append(bool(earned))

    inning = 0
    walkoff = False
    while True:
        inning += 1
        for half in (0, 1):
            o, d = half, 1 - half
            if half == 1 and inning >= 9 and score[1] > score[0]:
                break                        # the home side leads: the bottom half is not played
            bases = [-1, -1, -1]             # the runner on each base (a player index, or -1)
            unearned = set()
            outs = 0
            if inning >= 10:
                ghost = lineups[o][(up[o] - 1) % 9]
                bases[1] = ghost
                unearned.add(ghost)
            if rec is not None:
                ev += 1
                rec.append([ev, inning, half, START_EV, o, -1, mound[d], 0, 0, 0,
                            (2 if bases[1] >= 0 else 0), score[0], score[1], 0, 0, []])
            # the pitching change between innings: a starter past his limit, a reliever done with his innings
            p = mound[d]
            if (p == starters[d] and np[p] >= lim[p] - 6.0) or (p != starters[d] and (
                    np[p] >= lim[p] or outs_by[p] >= RELIEF_OUTS or (outs_by[p] >= 3 and p not in pens[d][:1]))):
                change(d, inning, half, outs, 2 if bases[1] >= 0 else 0)
            elif inning >= 9 and p not in pens[d][:1] and 1 <= score[d] - score[o] <= 3 and pens[d] and \
                    pens[d][0] in pen_left[d]:
                change(d, inning, half, outs, 2 if bases[1] >= 0 else 0)
            runs_inning = 0
            while outs < 3:
                p = mound[d]
                mask = (1 if bases[0] >= 0 else 0) | (2 if bases[1] >= 0 else 0) | (4 if bases[2] >= 0 else 0)
                # ---- before the pitch: a wild pitch, a stolen base ----
                if mask and rand() < WILD:
                    scored = []
                    if bases[2] >= 0:
                        r_ = bases[2]
                        score_run(o, r_, p, r_ not in unearned)
                        scored.append(r_)
                        runs_inning += 1
                        if score[o] - score[d] > deep[d]:
                            deep[d] = score[o] - score[d]
                        if score[o] == score[d] + 1:
                            lead_taker[o] = mound[o]
                            allowed_lead[o] = p
                    bases = [-1, bases[0], bases[1]]
                    mask = (2 if bases[1] >= 0 else 0) | (4 if bases[2] >= 0 else 0)
                    if rec is not None:
                        ev += 1
                        rec.append([ev, inning, half, WP_EV, o, -1, p, 0, 0, outs, mask, score[0], score[1], 0, 0,
                                    scored])
                    if half == 1 and inning >= 9 and score[1] > score[0]:
                        walkoff = True
                        break
                if bases[0] >= 0 and bases[1] < 0:
                    r_ = bases[0]
                    try_, safe = sbr.get(r_, (SB_TRY, SB_SAFE))
                    if rand() < try_ * (0.8 if outs == 2 else 1.0):
                        if rand() < safe:
                            bases[1], bases[0] = r_, -1
                            st[r_ * NS + SB] += 1
                            kind = SB_EV
                        else:
                            bases[0] = -1
                            st[r_ * NS + CS] += 1
                            outs += 1
                            st[p * NS + OUTS] += 1
                            outs_by[p] += 1
                            kind = CS_EV
                        mask = (1 if bases[0] >= 0 else 0) | (2 if bases[1] >= 0 else 0) | (4 if bases[2] >= 0 else 0)
                        if rec is not None:
                            ev += 1
                            rec.append([ev, inning, half, kind, o, r_, p, 2, 0, outs, mask, score[0], score[1], 0,
                                        0, []])
                        if outs >= 3:
                            break
                elif bases[1] >= 0 and bases[2] < 0 and outs < 2:
                    r_ = bases[1]
                    try_, safe = sbr.get(r_, (SB_TRY, SB_SAFE))
                    if rand() < try_ * SB3_SHARE:
                        if rand() < safe:
                            bases[2], bases[1] = r_, -1
                            st[r_ * NS + SB] += 1
                            kind = SB_EV
                        else:
                            bases[1] = -1
                            st[r_ * NS + CS] += 1
                            outs += 1
                            st[p * NS + OUTS] += 1
                            outs_by[p] += 1
                            kind = CS_EV
                        mask = (1 if bases[0] >= 0 else 0) | (2 if bases[1] >= 0 else 0) | (4 if bases[2] >= 0 else 0)
                        if rec is not None:
                            ev += 1
                            rec.append([ev, inning, half, kind, o, r_, p, 3, 0, outs, mask, score[0], score[1], 0,
                                        0, []])
                        if outs >= 3:
                            break
                # ---- the plate appearance ----
                b = lineups[o][up[o] % 9]
                up[o] += 1
                tt = tables.get((b, p))
                if tt is None:
                    cum = _cum(_norm(LEAGUE_PA))
                else:
                    k = 0 if p != starters[d] else min(3, bf[p] // 9)
                    cum = tt[k]
                x = rand()
                cat = 0
                while cat < NC - 1 and cum[cat] < x:
                    cat += 1
                # the pitches it took
                if cat in PITCH_BASE:
                    npitch = PITCH_BASE[cat]
                    q_ = PITCH_MORE[cat]
                else:
                    npitch = PITCH_BASE_BIP
                    q_ = more.get(p, PITCH_MORE_BIP)
                while rand() < q_ and npitch < 13:
                    npitch += 1
                np[p] += npitch
                bf[p] += 1
                st[p * NS + NP] += npitch
                st[p * NS + BF] += 1
                st[b * NS + PA] += 1
                flag = 0
                rbi = 0
                scored = []
                before = score[o]
                er_log.clear()
                spd = speed.get
                two = 1 if outs == 2 else 0
                if cat == K:
                    st[b * NS + AB] += 1
                    st[b * NS + SO] += 1
                    st[p * NS + SOA] += 1
                    st[p * NS + OUTS] += 1
                    outs += 1
                    outs_by[p] += 1
                elif cat == BB or cat == HBP:
                    st[b * NS + (BBS if cat == BB else HBPS)] += 1
                    if cat == BB:
                        st[p * NS + BBA] += 1
                    # forced runners only
                    if bases[0] >= 0:
                        if bases[1] >= 0:
                            if bases[2] >= 0:
                                r_ = bases[2]
                                score_run(o, r_, p, r_ not in unearned)
                                scored.append(r_)
                                rbi += 1
                            bases[2] = bases[1]
                        bases[1] = bases[0]
                    bases[0] = b
                elif cat in HIT_CATS:
                    st[b * NS + AB] += 1
                    st[b * NS + H] += 1
                    st[p * NS + HA] += 1
                    hits[o] += 1
                    if cat == HR:
                        st[b * NS + HRS] += 1
                        st[b * NS + TB] += 4
                        st[p * NS + HRA] += 1
                        for r_ in (bases[2], bases[1], bases[0]):
                            if r_ >= 0:
                                score_run(o, r_, p, r_ not in unearned)
                                scored.append(r_)
                                rbi += 1
                        score_run(o, b, p)
                        scored.append(b)
                        rbi += 1
                        bases = [-1, -1, -1]
                    elif cat == S3:
                        st[b * NS + B3] += 1
                        st[b * NS + TB] += 3
                        for r_ in (bases[2], bases[1], bases[0]):
                            if r_ >= 0:
                                score_run(o, r_, p, r_ not in unearned)
                                scored.append(r_)
                                rbi += 1
                        bases = [-1, -1, b]
                    elif cat == S2:
                        st[b * NS + B2] += 1
                        st[b * NS + TB] += 2
                        r3, r2, r1 = bases[2], bases[1], bases[0]
                        for r_ in (r3, r2):
                            if r_ >= 0:
                                score_run(o, r_, p, r_ not in unearned)
                                scored.append(r_)
                                rbi += 1
                        nb3 = -1
                        if r1 >= 0:
                            if rand() < _clamp(S2_1HOME[two] * (0.6 + 0.8 * spd(r1, 0.5)), 0.05, 0.95):
                                score_run(o, r1, p, r1 not in unearned)
                                scored.append(r1)
                                rbi += 1
                            else:
                                nb3 = r1
                        bases = [-1, b, nb3]
                    else:
                        st[b * NS + B1] += 1
                        st[b * NS + TB] += 1
                        r3, r2, r1 = bases[2], bases[1], bases[0]
                        nb = [b, -1, -1]
                        if r3 >= 0:
                            score_run(o, r3, p, r3 not in unearned)
                            scored.append(r3)
                            rbi += 1
                        if r2 >= 0:
                            if rand() < _clamp(S1_2HOME[two] * (0.6 + 0.8 * spd(r2, 0.5)), 0.05, 0.97):
                                score_run(o, r2, p, r2 not in unearned)
                                scored.append(r2)
                                rbi += 1
                            else:
                                nb[2] = r2
                        if r1 >= 0:
                            if nb[2] < 0 and rand() < _clamp(S1_1TO3[two] * (0.6 + 0.8 * spd(r1, 0.5)), 0.02, 0.9):
                                nb[2] = r1
                            else:
                                nb[1] = r1
                        bases = nb
                else:
                    # a ball in play caught (or misplayed)
                    st[b * NS + AB] += 1
                    if rand() < ERROR_BIP:
                        flag |= F_ERR
                        errs[d] += 1
                        r3, r2, r1 = bases[2], bases[1], bases[0]
                        if r3 >= 0:
                            score_run(o, r3, p, False)
                            scored.append(r3)
                        bases = [b, r1, r2]
                        unearned.add(b)
                    elif cat == GO:
                        r3, r2, r1 = bases[2], bases[1], bases[0]
                        if r1 >= 0 and outs < 2:
                            y = rand()
                            if y < GO_DP:
                                flag |= F_DP
                                st[b * NS + GIDP] += 1
                                outs += 2
                                st[p * NS + OUTS] += 2
                                outs_by[p] += 2
                                bases = [-1, -1, -1]
                                if outs < 3:
                                    if r3 >= 0:
                                        score_run(o, r3, p, r3 not in unearned)
                                        scored.append(r3)
                                    bases[2] = r2
                            elif y < GO_DP + GO_FORCE:
                                flag |= F_FORCE
                                outs += 1
                                st[p * NS + OUTS] += 1
                                outs_by[p] += 1
                                nb = [b, -1, -1]
                                if r2 >= 0:
                                    nb[2] = r2
                                if r3 >= 0:
                                    if r2 >= 0 or rand() < GO_3HOME:
                                        if outs < 3:
                                            score_run(o, r3, p, r3 not in unearned)
                                            scored.append(r3)
                                            rbi += 1
                                    else:
                                        nb[2] = r3
                                if r2 >= 0 and nb[2] != r2:
                                    nb[1] = r2
                                bases = nb
                            else:
                                outs += 1
                                st[p * NS + OUTS] += 1
                                outs_by[p] += 1
                                nb = [-1, r1, -1]
                                if r2 >= 0:
                                    nb[2] = r2
                                if r3 >= 0:
                                    if outs < 3:
                                        score_run(o, r3, p, r3 not in unearned)
                                        scored.append(r3)
                                        rbi += 1
                                bases = nb
                        else:
                            outs += 1
                            st[p * NS + OUTS] += 1
                            outs_by[p] += 1
                            if outs < 3:
                                nb = [r1, r2, r3]
                                if r3 >= 0 and rand() < GO_3HOME:
                                    score_run(o, r3, p, r3 not in unearned)
                                    scored.append(r3)
                                    rbi += 1
                                    nb[2] = -1
                                if r2 >= 0 and nb[2] < 0 and rand() < GO_2TO3:
                                    nb[2], nb[1] = r2, -1
                                bases = nb
                    elif cat == FO:
                        outs += 1
                        st[p * NS + OUTS] += 1
                        outs_by[p] += 1
                        if outs < 3:
                            r3, r2 = bases[2], bases[1]
                            if r3 >= 0 and rand() < _clamp(FO_3HOME * (0.6 + 0.8 * spd(r3, 0.5)), 0.2, 0.97):
                                flag |= F_SF
                                st[b * NS + SF] += 1
                                st[b * NS + AB] -= 1
                                score_run(o, r3, p, r3 not in unearned)
                                scored.append(r3)
                                rbi += 1
                                bases[2] = -1
                            if r2 >= 0 and bases[2] < 0 and rand() < FO_2TO3:
                                bases[2], bases[1] = r2, -1
                    elif cat == LO:
                        outs += 1
                        st[p * NS + OUTS] += 1
                        outs_by[p] += 1
                        if outs < 3 and bases[0] >= 0 and rand() < LO_DOUBLED:
                            flag |= F_DP
                            bases[0] = -1
                            outs += 1
                            st[p * NS + OUTS] += 1
                            outs_by[p] += 1
                        elif outs < 3 and bases[2] >= 0 and rand() < LO_3HOME:
                            r3 = bases[2]
                            flag |= F_SF
                            st[b * NS + SF] += 1
                            st[b * NS + AB] -= 1
                            score_run(o, r3, p, r3 not in unearned)
                            scored.append(r3)
                            rbi += 1
                            bases[2] = -1
                    else:
                        outs += 1
                        st[p * NS + OUTS] += 1
                        outs_by[p] += 1
                if half == 1 and inning >= 9 and score[1] > score[0]:
                    flag |= F_WALKOFF
                    walkoff = True
                    extra = score[1] - score[0] - 1
                    if extra > 0 and cat != HR:
                        # the game ends when the winning run scores: the runners behind it do not count
                        for _ in range(extra):
                            r_ = scored.pop()
                            earned = er_log.pop()
                            score[1] -= 1
                            st[r_ * NS + R] -= 1
                            st[p * NS + RA] -= 1
                            ra[p] -= 1
                            if earned:
                                st[p * NS + ER] -= 1
                            if rbi:
                                rbi -= 1
                runs_now = score[o] - before
                runs_inning += runs_now
                if rbi:
                    st[b * NS + RBI] += rbi
                if runs_now:
                    if score[o] - score[d] > deep[d]:
                        deep[d] = score[o] - score[d]
                    # the lead taken: who gets the decisions
                    if score[o] > score[d] and score[o] - runs_now <= score[d]:
                        lead_taker[o] = mound[o]
                        allowed_lead[o] = p
                mask = (1 if bases[0] >= 0 else 0) | (2 if bases[1] >= 0 else 0) | (4 if bases[2] >= 0 else 0)
                if rec is not None:
                    ev += 1
                    rec.append([ev, inning, half, PA_EV, o, b, p, cat, rbi, outs, mask, score[0], score[1], npitch,
                                flag, scored])
                if walkoff:
                    break
                # ---- the hook, between batters ----
                if outs < 3:
                    s = starters[d]
                    if p == s:
                        if np[p] >= lim[p] + 8.0 or ra[p] >= HOOK_ALWAYS or (
                                ra[p] >= HOOK_RUNS and outs_by[p] < 15 and rand() < HOOK_P):
                            change(d, inning, half, outs, mask)
                    elif np[p] >= lim[p] + 10.0 or (runs_inning >= 3 and np[p] >= lim[p] * 0.6):
                        change(d, inning, half, outs, mask)
            if inning == 1:
                i1[o] = score[o]
            if rec is not None and not walkoff:
                ev += 1
                rec.append([ev, inning, half, END_EV, o, -1, mound[d], 0, 0, 3, 0, score[0], score[1], 0, 0, []])
            if walkoff:
                break
        if inning == 5:
            f5[0], f5[1] = score[0], score[1]
        if walkoff:
            break
        if inning >= 9 and score[0] != score[1]:
            break
        if inning >= 30:
            break
    if inning < 5:
        f5[0], f5[1] = score[0], score[1]
    # the decisions: the winner's pitcher of record when it took the lead for good, the loser's who gave it up; the
    # save to the winner's last arm when he came in with three or fewer to spare
    win = 1 if score[1] > score[0] else 0
    wp = lead_taker[win]
    if wp == starters[win] and st[wp * NS + OUTS] < 15:
        wp = used[win][0] if used[win] else wp
    if wp >= 0:
        st[wp * NS + W] += 1
    lp = allowed_lead[win]
    if lp >= 0:
        st[lp * NS + L] += 1
    last = mound[win]
    if last != wp and last != starters[win] and 0 < entered.get(last, 99) <= 3:
        st[last * NS + SV] += 1
    if rec is not None:
        ev += 1
        rec.append([ev, inning, 1, FINAL_EV, win, -1, -1, 0, 0, 3, 0, score[0], score[1], 0, 0, []])
    return (score[0], score[1], inning, f5[0], f5[1], i1[0], i1[1], hits[0], hits[1], errs[0], errs[1],
            deep[win])


# ---- many games ---------------------------------------------------------------------------------------------------
def _rng_for(base: int, i: int) -> random.Random:
    return random.Random(base * 1_000_003 + i)


def base_seed(home: str, away: str, date: str = "") -> int:
    """A match's seed: the same game from the same inputs on every run and machine."""
    h = hashlib.sha256(f"simdiamond|{SEED}|{date}|{away}|{home}".encode()).hexdigest()
    return int(h[:12], 16)


class Runs:
    """TRIALS games' results: the score, the innings, the first five and the first inning, the hits and errors, the
    winner's deepest hole, and every player's lines."""

    def __init__(self, n_players: int):
        self.away = array("h")
        self.home = array("h")
        self.inn = array("b")
        self.f5 = (array("h"), array("h"))
        self.i1 = (array("h"), array("h"))
        self.hits = (array("h"), array("h"))
        self.errs = (array("b"), array("b"))
        self.deep = array("b")
        self.lines = {}
        self.n_players = n_players
        self.start = 0

    def track(self, pairs) -> None:
        for p in pairs:
            self.lines.setdefault(p, array("h"))

    def add(self, res, st: list) -> None:
        a, h, inn, f5a, f5h, i1a, i1h, ha, hh, ea, eh, deep = res
        self.away.append(a)
        self.home.append(h)
        self.inn.append(min(inn, 120))
        self.f5[0].append(f5a)
        self.f5[1].append(f5h)
        self.i1[0].append(i1a)
        self.i1[1].append(i1h)
        self.hits[0].append(ha)
        self.hits[1].append(hh)
        self.errs[0].append(min(ea, 120))
        self.errs[1].append(min(eh, 120))
        self.deep.append(min(deep, 120))
        for (p, s_), arr in self.lines.items():
            arr.append(int(st[p * NS + s_]))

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
        track = [(p, s_) for p in range(n) for s_ in (BAT_TRACK if match.players[p][2] == "B" else PIT_TRACK)]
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


def _avg(runs: Runs, p: int, s_: int) -> float | None:
    arr = runs.lines.get((p, s_))
    return _mean(arr) if arr is not None and len(arr) else None


def measure(runs: Runs, total: float) -> tuple:
    """(home wins, over the total, away runs, home runs) across ``runs``."""
    n = len(runs) or 1
    hw = sum(1 for a, h in zip(runs.away, runs.home) if h > a)
    over = sum(1 for a, h in zip(runs.away, runs.home) if a + h > total)
    return hw / n, over / n, _mean(runs.away), _mean(runs.home)


def _nb_shape(mu_a: float, mu_h: float, total: float, size: float = 4.0) -> tuple:
    """(home wins, over the total) of two negative binomial run counts (baseball's runs spread wider than a Poisson's)
    with extra innings split by each side's rate: the yardstick the calibration reads the games against."""
    def pmf(mu):
        p = size / (size + mu)
        out, term = [], p ** size
        for k in range(40):
            out.append(term)
            term *= (k + size) / (k + 1) * (1.0 - p)
        return out
    pa, ph = pmf(max(mu_a, 0.05)), pmf(max(mu_h, 0.05))
    win = tie = over = 0.0
    for i, x in enumerate(pa):
        for j, y in enumerate(ph):
            w = x * y
            if j > i:
                win += w
            elif j == i:
                tie += w
            if i + j > total:
                over += w
    share = mu_h / (mu_a + mu_h) if mu_a + mu_h > 0 else 0.5
    return win + tie * _clamp(0.5 + 1.2 * (share - 0.5), 0.2, 0.8), over


def _solve_mu(p_home: float, p_over: float, total: float, guess=(4.2, 4.4)) -> tuple:
    """The (away, home) means that win and go over as given (`_nb_shape`), by Newton steps on their logs."""
    la, lh = math.log(max(guess[0], 0.5)), math.log(max(guess[1], 0.5))
    tw, to = S._logit(_clamp(p_home, 0.02, 0.98)), S._logit(_clamp(p_over, 0.02, 0.98))

    def lg(x):
        return S._logit(_clamp(x, 1e-4, 1 - 1e-4))
    for _ in range(30):
        w, o = _nb_shape(math.exp(la), math.exp(lh), total)
        fw, fo = lg(w) - tw, lg(o) - to
        if abs(fw) < 1e-5 and abs(fo) < 1e-5:
            break
        e = 1e-4
        w1, o1 = _nb_shape(math.exp(la + e), math.exp(lh), total)
        w2, o2 = _nb_shape(math.exp(la), math.exp(lh + e), total)
        j11, j12 = (lg(w1) - lg(w)) / e, (lg(w2) - lg(w)) / e
        j21, j22 = (lg(o1) - lg(o)) / e, (lg(o2) - lg(o)) / e
        det = j11 * j22 - j12 * j21
        if abs(det) < 1e-9:
            break
        da = (j22 * fw - j12 * fo) / det
        dh = (-j21 * fw + j11 * fo) / det
        la = _clamp(la - _clamp(da, -0.5, 0.5), math.log(0.5), math.log(14.0))
        lh = _clamp(lh - _clamp(dh, -0.5, 0.5), math.log(0.5), math.log(14.0))
    return math.exp(la), math.exp(lh)


def calibrate(match: Match, base: int, rounds: int = CAL_ROUNDS, trials: int = CAL_TRIALS, first: int = 0) -> list:
    """Each side's hitting to the market's win and total, and every hitter and starter the board projects to his
    projection. Each round plays `trials` games (seeds apart from the main run's) and moves every number part of the
    way; returns what each round measured. The market's two numbers are solved through a yardstick (`_solve_mu`): the
    means that would win and go over as the games played did, beside the means that win and go over as the market
    says; each side's hitting moves by their ratio, so the yardstick's own error cancels."""
    notes = []
    want = _solve_mu(match.p_home_target, match.p_over_target, match.total, guess=match.mu)
    match.mu = [round(want[0], 4), round(want[1], 4)]
    for rnd in range(rounds):
        runs = simulate(match, trials, base, start=10_000_000 + (first + rnd) * 100_000)
        pw, po, ma, mh = measure(runs, match.total)
        notes.append({"round": rnd + 1, "p_home": round(pw, 4), "p_over": round(po, 4), "away": round(ma, 3),
                      "home": round(mh, 3), "off": [round(x, 4) for x in match.off]})
        seen = _solve_mu(_clamp(pw, 0.03, 0.97), _clamp(po, 0.03, 0.97), match.total, guess=(ma, mh))
        for o in (0, 1):
            match.off[o] = _clamp(match.off[o] * (want[o] / max(0.3, seen[o])) ** 0.75, 0.45, 2.2)
            _pull_players(match, o, runs)
    return notes


#: How far a player's own numbers move toward the board's projection in one round, and their bounds.
PULL_DAMP = 0.7
PULL_BOUNDS = (0.55, 1.8)


def _pull_players(match: Match, o: int, runs: Runs) -> None:
    """Every hitter the board projects pulled toward his hits (his contact) and home runs (his power), every starter
    toward his strikeouts and his outs (his length); each by the ratio of the board's number to the games', part of
    the way."""
    proj = match.proj[o]
    if not proj:
        return
    for name, mk in proj.items():
        p = match.index.get((o, name))
        if p is None:
            continue
        if match.players[p][2] == "B":
            for market, s_, lever in (("hits", H, match.contact), ("home_runs", HRS, match.power)):
                want, got = mk.get(market), _avg(runs, p, s_)
                if want is None or got is None or float(want) <= 0.01 or got <= 0.01:
                    continue
                k = _clamp((float(want) / got) ** PULL_DAMP, 0.75, 1.33)
                lever[p] = _clamp(lever[p] * k, *PULL_BOUNDS)
        else:
            want, got = mk.get("strikeouts"), _avg(runs, p, SOA)
            if want is not None and got and float(want) > 0.1 and got > 0.1:
                k = _clamp((float(want) / got) ** PULL_DAMP, 0.75, 1.33)
                match.kmul[p] = _clamp(match.kmul[p] * k, *PULL_BOUNDS)
            want, got = mk.get("outs"), _avg(runs, p, OUTS)
            if want is not None and got and float(want) > 1.0 and got > 1.0:
                k = _clamp((float(want) / got) ** PULL_DAMP, 0.8, 1.25)
                match.limit[p] = _clamp(match.limit[p] * k, LIMIT_RANGE[0], LIMIT_RANGE[1])


def _key_players(match: Match, runs: Runs) -> list:
    """The lines the median game is matched on: each side's two leading hitters' total bases and each starter's
    strikeouts."""
    out = []
    for o in (0, 1):
        bats = list(match.lineups[o])
        bats.sort(key=lambda p: -(_avg(runs, p, TB) or 0.0))
        out += [(p, TB) for p in bats[:2]]
        out.append((match.starters[o], SOA))
    return [k for k in out if k in runs.lines]


def pick_game(runs: Runs, keys: list, members: list, around: list | None = None, ending: bool = False,
              aim: dict | None = None) -> int | None:
    """Of the games in ``members``, the median one: nearest the median margin and total, then nearest each key
    line's median (engine/simgame.pick_game's rule). ``ending``: a game that went to extra innings is a step further
    from a typical game most of which end in nine, and the other way. ``aim``: a tail kind's score to sit nearest
    (simgame.tail_cut), the rest matched to the games nearest it."""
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
        extra = 1 if sum(1 for i in pool if runs.inn[i] > 9) * 2 > len(pool) else 0
    best, best_d = None, None
    for i in members:
        m, tt = runs.home[i] - runs.away[i], runs.home[i] + runs.away[i]
        dd = ((m - mm) / sm) ** 2 + ((tt - mt) / stt) ** 2
        if ending and (runs.inn[i] > 9) != bool(extra):
            dd += 0.3
        if best_d is not None and dd > best_d:
            continue
        if cols:
            dd += 0.35 * sum(((arr[i] - med) / sd) ** 2 for arr, med, sd in cols) / len(cols)
        if best_d is None or dd < best_d:
            best, best_d = i, dd
    return best


#: Baseball's words, each tail kind's own reach (simgame.tail_cut): a slugfest is 13 runs or more, a pitchers' duel
#: 4 or fewer, a blowout the favourite by 5 or more, however much the outer fifth allows.
FEST_RUNS = 13
DUEL_RUNS = 4
BLOWOUT_BY = 5


def kinds(runs: Runs, fav: int) -> dict:
    """The games each replay is chosen from: ``{kind: (indexes, share, aim)}`` — the typical game (the favourite's
    wins), the upset, the slugfest and the pitchers' duel (the top and bottom fifth of runs, at least 13 and at most
    4), the blowout (five runs or more), the extra-inning game and the comeback (a win from three down or more);
    ``aim``, a tail kind's cut and the score its game shown sits nearest (simgame.tail_kinds)."""
    n = len(runs)
    idx = range(n)
    fav_wins = [i for i in idx if (runs.home[i] > runs.away[i]) == bool(fav)]
    dog_wins = [i for i in idx if (runs.home[i] > runs.away[i]) != bool(fav)]

    def share(xs):
        return len(xs) / n if n else 0.0
    out = {"typical": (fav_wins, share(fav_wins), None), "upset": (dog_wins, share(dog_wins), None)}
    tails = S.tail_kinds(runs, fav, FEST_RUNS, DUEL_RUNS, BLOWOUT_BY)
    extras = [i for i in idx if runs.inn[i] > 9]
    back = [i for i in idx if runs.deep[i] >= 3]
    for kind, tail in (("slugfest", "fest"), ("duel", "low"), ("blowout", "blow")):
        members, aim = tails[tail]
        out[kind] = (members, share(members), aim)
    out["extras"] = (extras, share(extras), None)
    out["comeback"] = (back, share(back), None)
    return out


# ---- the game shown -----------------------------------------------------------------------------------------------
#: Runs still to come in a half inning from each base-out state (the league's, 2023-2025): [outs][bases], the bases
#: a bit each (1 first, 2 second, 4 third).
RE24 = ((0.50, 0.87, 1.10, 1.45, 1.35, 1.76, 1.95, 2.29),
        (0.27, 0.52, 0.66, 0.89, 0.94, 1.13, 1.38, 1.53),
        (0.10, 0.22, 0.32, 0.43, 0.36, 0.48, 0.58, 0.75))


def _nb_pmf(mu: float, size: float = 3.0, top: int = 30) -> list:
    p = size / (size + mu)
    out, term = [], p ** size
    for k in range(top):
        out.append(term)
        term *= (k + size) / (k + 1) * (1.0 - p)
    return out


def win_prob(inning: int, half: int, outs: int, bases: int, away: int, home: int, mu_a: float, mu_h: float) -> float:
    """The home side's chance from the score, the inning, the outs and the bases: each side's runs still to come a
    negative binomial at its rate a half inning (the half under way its base-out state's, RE24, scaled to the side's
    rate), a tie after nine the home side's a shade more than half (it bats last)."""
    if inning >= 9 and half == 1 and home > away:
        return 1.0
    pa, ph = mu_a / 9.0, mu_h / 9.0
    # the half innings each side has still to bat in regulation, after the one under way
    later = max(0, 9 - inning)
    ma = pa * later
    mh = ph * (later + (1 if half == 0 else 0))
    if outs < 3:
        re = RE24[min(outs, 2)][bases & 7] / 0.48
        if half == 0:
            ma += re * pa
        else:
            mh += re * ph
    lead = home - away
    if ma <= 1e-6 and mh <= 1e-6:
        return 1.0 if lead > 0 else 0.0 if lead < 0 else 0.53
    fa, fh = _nb_pmf(max(ma, 0.02)), _nb_pmf(max(mh, 0.02))
    win = tie = 0.0
    for i, x in enumerate(fa):
        for j, y in enumerate(fh):
            d_ = lead + j - i
            if d_ > 0:
                win += x * y
            elif d_ == 0:
                tie += x * y
    return _clamp(win + 0.53 * tie, 0.0, 1.0)


#: A pitch's call on the page: a ball, a called strike, a swinging strike, a foul, in play, a hit batter.
CALLS = ("B", "C", "S", "F", "X", "H")
#: The league's pitch mix where a pitcher's own is not on file: [type, share, speed].
LEAGUE_MIX = (("FF", 0.34, 94.2), ("SI", 0.15, 93.4), ("SL", 0.17, 85.6), ("CH", 0.11, 86.1), ("CU", 0.08, 79.6),
              ("FC", 0.08, 89.0), ("ST", 0.07, 82.0))
#: Each batted-ball result's spot where a hitter's own is not on file: the distance (feet, low and high), the
#: trajectory, the launch speed and angle.
BIP_SHAPE = {S1: (140, 260, "line_drive", (88, 100), (5, 18)), S2: (270, 380, "line_drive", (96, 108), (12, 24)),
             S3: (330, 410, "line_drive", (98, 108), (14, 26)), HR: (370, 450, "fly_ball", (101, 113), (24, 34)),
             GO: (70, 140, "ground_ball", (72, 98), (-18, 5)), FO: (250, 380, "fly_ball", (88, 100), (28, 45)),
             LO: (150, 290, "line_drive", (90, 104), (8, 20)), PO: (100, 200, "popup", (70, 88), (50, 70))}
TRAJ = ("ground_ball", "line_drive", "fly_ball", "popup")


def _pitches(cat: int, n: int, mix, rnd) -> list:
    """A plate appearance's ``n`` pitches for the page, ending the way it did: [type, speed, x, height, call] each
    (x feet across the plate, height feet over it). Its own generator: the game played is the same without it."""
    def ball():
        return "B"

    def strike():
        return "S" if rnd() < 0.55 else "C"
    seq = []
    if cat == K:
        extra = n - 3
        balls = min(3, extra, int(rnd() * (extra + 1)))
        fouls = extra - balls
        pre = [strike() if rnd() < 0.7 else "F" for _ in range(2)] + [ball() for _ in range(balls)]
        _shuffle(pre, rnd)
        seq = pre + ["F"] * fouls + [strike()]
    elif cat == BB:
        extra = n - 4
        strikes = min(2, extra)
        fouls = extra - strikes
        pre = [ball() for _ in range(3)] + [strike() if rnd() < 0.6 else "F" for _ in range(strikes)]
        _shuffle(pre, rnd)
        seq = pre + ["F"] * fouls + ["B"]
    else:
        extra = n - 1
        balls = min(3, int(rnd() * (extra + 1)))
        strikes = min(2, extra - balls)
        fouls = max(0, extra - balls - strikes)
        pre = [ball() for _ in range(balls)] + [strike() if rnd() < 0.55 else "F" for _ in range(strikes)]
        _shuffle(pre, rnd)
        seq = pre + ["F"] * fouls + (["H"] if cat == HBP else ["X"])
    mix = mix or LEAGUE_MIX
    tot = sum(m[1] for m in mix) or 1.0
    out = []
    for call in seq:
        x = rnd() * tot
        kind = mix[-1]
        for m in mix:
            x -= m[1]
            if x <= 0:
                kind = m
                break
        mph = float(kind[2] or 90.0) + (rnd() - 0.5) * 2.4
        if call == "B":
            # out of the zone: off the plate or below or above it
            if rnd() < 0.6:
                px = (0.95 + 0.7 * rnd()) * (1 if rnd() < 0.5 else -1)
                pz = 1.3 + 2.6 * rnd()
            else:
                px = (rnd() - 0.5) * 2.2
                pz = 0.6 + 0.9 * rnd() if rnd() < 0.65 else 3.6 + 0.8 * rnd()
        elif call == "H":
            px, pz = (1.5 + 0.4 * rnd()) * (1 if rnd() < 0.5 else -1), 1.0 + 2.5 * rnd()
        else:
            px = (rnd() - 0.5) * (1.7 if call in ("C", "X") else 2.3)
            pz = 1.6 + 1.9 * rnd()
        out.append([kind[0], round(mph, 1), round(px, 2), round(pz, 2), call])
    return out


def _shuffle(xs: list, rnd) -> None:
    for i in range(len(xs) - 1, 0, -1):
        j = int(rnd() * (i + 1))
        xs[i], xs[j] = xs[j], xs[i]


def _batted(match: Match, b: int, cat: int, rnd) -> list | None:
    """Where a ball in play went, for the page: one of the hitter's own of that result where the hit tracker has
    them (the feed's coordinates, distance, trajectory, launch speed and angle), else the league's shape for it
    toward his pull side. [x, y, feet, trajectory, launch speed, launch angle]."""
    if cat not in BIP_SHAPE:
        return None
    own = (match.spray.get(b) or {}).get(CAT_NAMES[cat])
    if own:
        x, y, ft, traj, ev, la = own[int(rnd() * len(own)) % len(own)]
        return [x, y, ft, traj, ev, la]
    lo, hi, traj, evr, lar = BIP_SHAPE[cat]
    ft = lo + (hi - lo) * rnd()
    bats = match.bats.get(b, "R")
    pull = -1.0 if bats == "R" else 1.0 if bats == "L" else (-1.0 if rnd() < 0.5 else 1.0)
    phi = math.radians(_clamp(pull * 18.0 + (rnd() - 0.5) * 70.0, -44.0, 44.0))
    if cat == GO:
        phi = math.radians(_clamp(pull * 12.0 + (rnd() - 0.5) * 80.0, -44.0, 44.0))
    x = 125.42 + ft / 2.5 * math.sin(phi)
    y = 198.27 - ft / 2.5 * math.cos(phi)
    ev = evr[0] + (evr[1] - evr[0]) * rnd()
    la = lar[0] + (lar[1] - lar[0]) * rnd()
    return [round(x, 1), round(y, 1), round(ft), traj, round(ev, 1), round(la)]


def decorate(match: Match, plays: list, rand) -> list:
    """Every plate appearance's pitches and its ball in play, drawn for the page off its own generator."""
    for r in plays:
        if r[3] == PA_EV:
            r.append(_pitches(r[7], max(1, int(r[13] or 1)), match.mix.get(r[6]), rand))
            r.append(_batted(match, r[5], r[7], rand))
    return plays


def replay(match: Match, base: int, i: int) -> dict:
    """Game ``i`` again, every plate appearance recorded with its pitches and its ball in play, the home side's chance
    after each, the line score and both box scores."""
    M = match.pack()
    st = [0] * (len(match.players) * NS)
    rec: list = []
    res = play(_rng_for(base, i).random, M, st, rec)
    a, h = res[0], res[1]
    plays = decorate(match, rec, random.Random(base * 7919 + i).random)
    mu_a, mu_h = match.mu
    wp = []
    # the line score: each side's runs an inning, read off the score at each half's start
    line = [[], []]
    start = [0, 0]
    for r in plays:
        inn, half, k_ = r[1], r[2], r[3]
        if k_ in (PA_EV, SB_EV, CS_EV, WP_EV, END_EV, FINAL_EV):
            if k_ == FINAL_EV:
                w = 1.0 if h > a else 0.0
            else:
                w = win_prob(inn, half, r[9] if k_ != END_EV else 3, r[10], r[11], r[12], mu_a, mu_h)
            wp.append([r[0], int(round(w * 1000))])
        o = r[4]
        if k_ == START_EV:
            while len(line[o]) < inn:
                line[o].append(0)
            start[o] = r[11] if o == 0 else r[12]
        elif k_ in (PA_EV, WP_EV) and len(line[o]) >= inn:
            line[o][inn - 1] = (r[11] if o == 0 else r[12]) - start[o]
    box = {}
    for p in range(len(match.players)):
        row = st[p * NS:(p + 1) * NS]
        if any(row):
            box[str(p)] = [int(v) for v in row]
    return {"seed": i, "away": a, "home": h, "innings": res[2], "plays": plays, "box": box, "wp": wp,
            "line": line, "hits": [res[7], res[8]], "errors": [res[9], res[10]]}


# ---- the board's picks counted ------------------------------------------------------------------------------------
#: A board market as the lines a game keeps: the sum of these stats.
PROP_STATS = {"hits": (H,), "total_bases": (TB,), "home_runs": (HRS,), "rbis": (RBI,), "runs": (R,),
              "hits_runs_rbis": (H, R, RBI), "singles": (B1,), "doubles": (B2,), "walks": (BBS,),
              "stolen_bases": (SB,), "batter_strikeouts": (SO,), "strikeouts": (SOA,), "outs": (OUTS,),
              "pitcher_outs": (OUTS,), "earned_runs": (ER,), "hits_allowed": (HA,), "walks_allowed": (BBA,)}
#: The markets a pitcher's line answers (the board's "strikeouts" is the pitcher's).
PITCHER_PROPS = {"strikeouts", "outs", "pitcher_outs", "earned_runs", "hits_allowed", "walks_allowed"}


def name_key(name) -> str:
    return S.name_key(name)


def _player(match: Match, name, sides, role=None):
    want = name_key(name)
    if not want:
        return None
    for p, pl in enumerate(match.players):
        if pl[1] in sides and (role is None or pl[2] == role) and name_key(pl[0]) == want:
            return p
    return None


def leg_outcomes(match: Match, runs: Runs, leg: dict):
    """Each game played, its verdict on one pick or parlay leg (``{player, team, market, side, line}``): 1 where it
    came in, 0 where it missed, 2 where it pushed. None where the game does not play the leg's player or market."""
    market = str(leg.get("market") or "")
    stats = PROP_STATS.get(market)
    if not stats:
        return None
    sides = [0, 1] if leg.get("team") not in match.codes else [match.codes.index(leg.get("team"))]
    p = _player(match, leg.get("player"), sides, "P" if market in PITCHER_PROPS else "B")
    if p is None:
        return None
    arrs = [a for a in (runs.lines.get((p, s_)) for s_ in stats) if a is not None]
    if len(arrs) != len(stats):
        return None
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
                    "hit": round(res.count(1) / n, 4), "push": round(res.count(2) / n, 4)})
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


# ---- one match, start to finish -----------------------------------------------------------------------------------
def run(inputs: dict, trials: int = TRIALS, date: str = "", cal_rounds: int = CAL_ROUNDS,
        cal_trials: int = CAL_TRIALS, props=None, parlays=None, fit=None, legs=None) -> dict:
    """Calibrate, play ``trials`` games, pick the median game and its kin, and replay them: the payload one game
    page reads (see `payload`); ``legs``, every priced prop on the game as the games played it (simgame.leg_bits)."""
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
    out["props"] = prop_shares(match, runs, props)
    out["parlays"] = parlay_shares(match, runs, parlays)
    out["legs"] = S.leg_bits(lambda leg: leg_outcomes(match, runs, leg), legs)
    shown = getattr(runs, "shown", None)
    S.mark_shown(out, shown, lambda leg: leg_outcomes(match, shown, leg), legs)
    out["pairs"] = S.leg_pairs(out["legs"], len(runs))
    # baseball's spread is its run line
    out["game_legs"] = S.game_leg_bits(runs.away, runs.home, match.home, inputs.get("run_line"), inputs.get("total"))
    out["calibration"] = notes
    out["seconds"] = {"calibrate": round(t1 - t0, 2), "play": round(t2 - t1, 2),
                      "replay": round(time.monotonic() - t2, 2)}
    return out


def _lines_of(runs: Runs, p: int, stats) -> dict:
    lines = {}
    for s_ in stats:
        arr = runs.lines.get((p, s_))
        if arr is None or not any(arr):
            continue
        xs = sorted(arr)
        lines[STAT_NAMES[s_]] = {"mean": round(_mean(arr), 3), "p10": _quantile(xs, 0.1), "p50": _quantile(xs, 0.5),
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
                                      for s in (H, TB, HRS, RBI, SOA, OUTS)])
    for kind_name, (members, share, aim) in groups.items():
        if kind_name != "typical" and (share < 0.02 or len(members) < 40):
            continue
        i = pick_game(runs, keys, members, around=every if kind_name == "typical" else None,
                      ending=kind_name in ("typical", "upset", "blowout", "slugfest", "duel"), aim=aim)
        if i is None:
            continue
        g = replay(match, base, i)
        g["share"] = round(share, 4)
        if aim:
            g["cut"] = aim["cut"]
        g["avg"] = S.kind_average(runs, every if kind_name == "typical" else members, avg_keys)
        replays[kind_name] = g
    rl = match.run_line
    cover = sum(1 for m in marg if m + rl > 0)
    push = sum(1 for m in marg if m + rl == 0)
    over = sum(1 for t in tot if t > match.total)
    under = sum(1 for t in tot if t < match.total)
    finals: dict = {}
    for i in range(n):
        k = (runs.away[i], runs.home[i])
        finals[k] = finals.get(k, 0) + 1
    common = sorted(finals.items(), key=lambda kv: -kv[1])[:8]
    margin_hist = [0] * 17
    for m in marg:
        margin_hist[_clamp(m, -8, 8) + 8] += 1
    total_hist = [0] * 21
    for t in tot:
        total_hist[min(t, 20)] += 1
    # THE LEARNED RANGES (engine/simfit, 2026-12-02): each player's lines of a stat the record has fitted stretched
    # about their own median, after the games shown are picked and replayed, before his range and the props and
    # parlays counted on him are read
    # WATCH IT COME IN (2026-12-02): the shown games' own lines, kept before the stretch (simgame.mark_shown)
    runs.shown = S.ShownLines(runs.lines, [g["seed"] for g in replays.values()])
    SFIT.widen(runs.lines, STAT_NAMES, fit)
    players = []
    for p, (name, side, role, pos, _num) in enumerate(match.players):
        lines = _lines_of(runs, p, BAT_TRACK if role == "B" else PIT_TRACK)
        if not lines and role == "B":
            continue
        row = {"i": p, "name": name, "side": side, "role": role, "pos": pos, "lines": lines}
        if role == "B":
            hh, hr, r_, rb = (runs.lines.get((p, s_)) for s_ in (H, HRS, R, RBI))
            if hh is not None:
                row["hit"] = round(sum(1 for v in hh if v > 0) / n, 4) if n else 0.0
            if hr is not None:
                row["homer"] = round(sum(1 for v in hr if v > 0) / n, 4) if n else 0.0
            if hh is not None and r_ is not None and rb is not None:
                hrr = sorted(x + y + z for x, y, z in zip(hh, r_, rb))
                row["lines"]["hits_runs_rbis"] = {"mean": round(_mean(hrr), 3), "p10": _quantile(hrr, 0.1),
                                                  "p50": _quantile(hrr, 0.5), "p90": _quantile(hrr, 0.9)}
            row["spot"] = match.lineups[side].index(p) + 1 if p in match.lineups[side] else None
            row["bats"] = match.bats.get(p, "")
        else:
            outs_, er_, w_ = (runs.lines.get((p, s_)) for s_ in (OUTS, ER, W))
            if outs_ is not None:
                pitched = [k for k in range(n) if outs_[k] > 0]
                row["pitched"] = round(len(pitched) / n, 4) if n else 0.0
                if er_ is not None:
                    row["quality_start"] = round(sum(1 for k in range(n) if outs_[k] >= 18 and er_[k] <= 3) / n, 4)
            if w_ is not None:
                row["win"] = round(sum(1 for v in w_ if v > 0) / n, 4) if n else 0.0
            row["throws"] = match.throws.get(p, "")
            row["role_p"] = "SP" if p in match.starters else "RP"
        players.append(row)
    i1 = [runs.i1[0][i] + runs.i1[1][i] for i in range(n)]
    f5m = [runs.f5[1][i] - runs.f5[0][i] for i in range(n)]
    out = {
        "version": VERSION, "league": "mlb", "trials": n, "away": match.away, "home": match.home,
        "spread": match.run_line, "run_line": match.run_line, "total": match.total,
        "market": {"p_home": round(match.p_home_target, 4), "p_over": round(match.p_over_target, 4)},
        "implied": {"away": round(match.mu[0], 3), "home": round(match.mu[1], 3)},
        "points": {"away": round(_mean(runs.away), 3), "home": round(_mean(runs.home), 3)},
        "median": {"away": _quantile(sorted(runs.away), 0.5), "home": _quantile(sorted(runs.home), 0.5),
                   "margin": med_margin, "total": _quantile(sorted(tot), 0.5)},
        "p_home_win": round(p_home, 4), "p_tie": 0.0,
        "p_extras": round(sum(1 for x in runs.inn if x > 9) / n, 4) if n else 0.0,
        "p_home_cover": round(cover / n, 4) if n else 0.0, "p_push": round(push / n, 4) if n else 0.0,
        "p_over": round(over / n, 4) if n else 0.0, "p_under": round(under / n, 4) if n else 0.0,
        "p_nrfi": round(sum(1 for x in i1 if x == 0) / n, 4) if n else 0.0,
        "first_five": {"home": round(sum(1 for m in f5m if m > 0) / n, 4) if n else 0.0,
                       "away": round(sum(1 for m in f5m if m < 0) / n, 4) if n else 0.0,
                       "tie": round(sum(1 for m in f5m if m == 0) / n, 4) if n else 0.0,
                       "runs": round(_mean([runs.f5[0][i] + runs.f5[1][i] for i in range(n)]), 3) if n else 0.0},
        "hits": {"away": round(_mean(runs.hits[0]), 2), "home": round(_mean(runs.hits[1]), 2)},
        "p_comeback": round(sum(1 for x in runs.deep if x >= 3) / n, 4) if n else 0.0,
        "margin_mean": round(_mean(marg), 3), "margin_sd": round(S._spread(marg), 3),
        "margin_hist": margin_hist, "total_hist": total_hist,
        "finals": [[a, h, c] for (a, h), c in common],
        "players": players,
        "roster": [[name, side, role, pos, num] for name, side, role, pos, num in match.players],
        "lineups": [list(x) for x in match.lineups], "starters": list(match.starters),
        "pens": [list(x) for x in match.pens],
        "park": dict(match.inputs.get("park") or {}), "weather": dict(match.inputs.get("weather") or {}),
        "ump_k": match.inputs.get("ump_k"),
        "off": [round(x, 4) for x in match.off],
        "replays": replays,
        "score_odds": S.score_odds(runs.away, runs.home, S.shown_scores(replays), "mlb"),
        "score_exp": S.score_expect(runs.away, runs.home, S.shown_scores(replays), "mlb"),
        "fields": list(FIELDS), "kinds": list(KIND_NAMES), "cats": list(CAT_NAMES), "stats": list(STAT_NAMES),
        "calls": list(CALLS), "trajectories": list(TRAJ),
    }
    return out
