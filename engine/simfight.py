"""The UFC's Sim Game: one bout played 10,000 times, five seconds at a time (engine/simfight).

Ethan, 2026-12-01: "...move on to every other sport ... we want this feature added for every single sport." and
"the simulation game feature should also feature a full player stat chart of the game". A fight's stat chart is the
one every broadcast shows: knockdowns, significant strikes (landed of thrown, to the head, body and legs), takedowns
(landed of tried), submission attempts, reversals and control time, round by round.

A FIGHT, FIVE SECONDS AT A TIME. Each round starts with both men standing at range. Every five seconds:

  * standing, each lands significant strikes at the rate his own numbers and the other's say (his strikes landed a
    minute against the other's absorbed a minute, the geometric mean of the two), to the head, the body or the legs,
    and his misses are counted too (the other's striking defence is the share that miss);
  * a strike to the head can drop the other man: the striker's knockdowns per hundred landed against the other's
    chin (the knockouts he has suffered, the last three fights' most, his age past 32); a knockdown is stopped there
    as often as a referee stops one, else the man who dropped him follows him to the mat or lets him up, rocked;
  * the damage builds: every strike landed adds to it, a round's break takes part of it away, and the hazard of a
    stoppage grows with it (the TKO that comes from a beating rather than one shot);
  * a man shoots for a takedown as often as his takedowns and their accuracy say, landing it against the other's
    takedown defence (the two read together around the league's rate); a stuffed shot sometimes ends in the clinch;
  * in the clinch the strikes are shorter and fewer, the takedowns come more often, and the man pressing banks
    control; it breaks after about half a minute;
  * on the ground the man on top banks control, lands ground and pound (a TKO's road too) and hunts submissions as
    often as his attempts say; the man underneath strikes little, may threaten from his back and now and then
    sweeps; he gets up as fast as the top man's control a takedown and his own takedown defence say;
  * the third round taxes a man who fades (his own third-round drop), and the fourth and fifth more.

THE JUDGES. Three of them score each round off what judges score: significant strikes (the head most), knockdowns,
takedowns, control and submission attempts, each with his own read of it and a shared read of the round all three
see; 10-9 to the man ahead, 10-8 for a round one-sided enough. A fight that goes the distance is won on the cards:
unanimous, split or majority, and a draw where they fall even.

ANCHORED TO THE MARKET AND OUR METHOD MODEL. Each man's chance to win is the vig-free moneyline; how he wins (by
knockout, by submission, on the cards) is the board's own method model (engine/ufc/model.joint_method: the division's
finishes and each man's), scaled to that chance. Before the 10,000 count, the calibration plays a few thousand
fights and moves each man's power (his knockdown and TKO hazard), his submission finishing and his striking volume
until the fights play to those six chances. The rest of what happens in them — how many strikes, when, which round —
is the fighters' own numbers.

Standard library only.
"""

from __future__ import annotations

import hashlib
import math
import random
import time
from array import array

from . import simgame as S

TRIALS = S.TRIALS
CAL_TRIALS = 1_500
CAL_ROUNDS = 5
CAL_SHAPE = (0.25, 0.5, 1.0, 1.5, 3.0)
VERSION = 1
SEED = 20261203

TICK = 5.0
ROUND_S = 300.0
TICKS = int(ROUND_S / TICK)
#: Ticks in fifteen minutes (the dossiers' rates are a fifteen's).
PER15 = 900.0 / TICK

# ---- the league's man (UFC, 2023-2025), the prior every fighter's own numbers are shrunk toward ----------------------
SLPM = 3.6           # significant strikes landed a minute
SAPM = 3.6           # absorbed
STR_DEF = 0.56       # the share of the other's significant strikes he makes miss
KD100 = 1.0          # knockdowns per hundred significant strikes landed
TD15 = 1.3           # takedowns landed a fifteen
TD_ACC = 0.38        # of those tried
TDD = 0.62           # takedown defence (the league's takedown success is its complement, about)
CTRL15 = 2.2         # minutes of control a fifteen
SUB15 = 0.45         # submission attempts a fifteen
#: A man's own numbers count as this many fights of his against the league's (a debutant reads near the league).
K_FIGHTS = 3.0

# ---- the fight's mechanics --------------------------------------------------------------------------------------
DIST, CLINCH, GROUND = 0, 1, 2
POS_NAMES = ("distance", "clinch", "ground")
#: A man's striking a minute in each spot against his overall rate (standing most, the clinch shorter, ground and
#: pound from the top, little from his back).
POS_RATE = {DIST: 1.17, CLINCH: 0.62, GROUND: 1.05}
BOTTOM_RATE = 0.14
#: Where a landed significant strike goes: head, body, legs.
TARGETS = {DIST: (0.55, 0.21, 0.24), CLINCH: (0.48, 0.38, 0.14), GROUND: (0.82, 0.18, 0.0)}
BOTTOM_TARGETS = (0.66, 0.34, 0.0)
HEAD, BODY, LEG = 0, 1, 2
#: Knockdowns: a head strike's chance at the league's power against the league's chin; a knockdown stopped there.
KD_BASE = 0.0175
KD_STOP = 0.45
KD_FOLLOW = 0.45
#: The beating's TKO: a landed head strike's hazard, growing with the damage he has taken (DMG_REF's worth doubles
#: it twice over), heavier from the top.
TKO_BASE = 0.00062
DMG_REF = 28.0
GNP_TKO = 1.7
DMG = (1.0, 0.55, 0.35)
DMG_KD = 9.0
#: Power by round: a fresh man's shots carry most (the first round is where a fight is most often finished), a
#: tired man's least.
ROUND_POWER = (1.2, 0.95, 0.8, 0.72, 0.68)
#: A round's break: the share of the damage that stays.
DMG_KEEP = 0.62
#: Takedowns: tries a tick standing are the man's tries a fifteen spread over it, the clinch's more; a stuffed shot
#: ends in the clinch this often.
TD_CLINCH = 2.6
STUFF_CLINCH = 0.3
#: The clinch: entered a standing tick, broken a clinch tick; the cage's size moves the first (a 25-foot cage, fewer
#: places to go).
CLINCH_IN = 0.013
#: The league's takedown tries and control a takedown, against what the dossiers' rates alone give (a round's bell
#: stands everyone up, cutting control short, and a man on top is swept or scrambled off).
TD_K = 1.1
CTRL_K = 1.3
#: The league's submission attempts against the dossiers' rates spread over its time on the mat (fewer tries, each
#: finished a little more often).
SUB_K = 0.8
CLINCH_OUT = 0.17
SMALL_CAGE = 1.15
#: The ground: the top man's control a takedown is his control a fifteen over his takedowns a fifteen (bounded),
#: sweeps a tick, the submissions' shares from the top, the bottom and standing (the league's attempts' homes).
CTRL_MIN_S, CTRL_MAX_S = 50.0, 220.0
SWEEP = 0.0042
SUB_TOP, SUB_BOTTOM, SUB_STAND = 0.74, 0.16, 0.10
#: The league's time in each spot (the shares the submission rates are spread over).
TIME_TOP = 0.085
TIME_STAND = 0.75
SUB_FIN = 0.26
#: An average man against an average man, three rounds (2026-12-02, 4,000 fights): 31.9% by KO/TKO, 17.7% by
#: submission, 49.4% on the cards, 0.9% drawn (the UFC's 2020s: about 31, 18, 50 and 1); the finishes 46%, 31% and
#: 22% by round (about 48, 31, 21); 3.5 significant strikes landed a minute at 44%, 1.2 takedowns, 2.0 minutes of
#: control, 0.46 submission attempts and 0.44 knockdowns a fifteen.
#: A knockdown rocks the man who went down: his output this many ticks, cut so much.
ROCKED_TICKS = 4
ROCKED_CUT = 0.6

# ---- the judges ------------------------------------------------------------------------------------------------
#: What a judge sees in a round, each man: strikes landed by where they landed, knockdowns, takedowns, control
#: seconds and submission attempts.
J_HEAD, J_BODY, J_LEG, J_KD, J_TD, J_CTRL, J_SUB = 1.0, 0.8, 0.55, 7.0, 3.0, 1.0 / 22.0, 1.8
J_SHARED_SD = 3.2
J_OWN_SD = 2.6
J_TEN_EIGHT = 34.0

# ---- what a fight records --------------------------------------------------------------------------------------
#: A recorded event: [t (fight seconds), round, kind, side, a, b, c, d, sig landed by the red corner so far, by the
#: blue so far]. START/END: a round; STRIKES: a, b, c the head, body and leg strikes landed, d the thrown (a step
#: with all missed: a, b, c 0); KD; TD: a 1 landed, 0 stuffed; SUB: a the hold (SUB_HOLDS), b 1 when it finished;
#: POS: a the spot, b the top man (-1); FINISH: a the method (METHODS), b the detail (a strike's or a hold's index),
#: c the round's seconds; SWEEP. Every change of spot is a row (a stuffed takedown's clinch too), so the page can
#: tell where the fight is at every step.
START, END, STRIKES, KD, TD, SUB, POS, FINISH, SWEEP_K = range(9)
FIELDS = ("t", "round", "kind", "side", "a", "b", "c", "d", "sig_red", "sig_blue")
KO, SUBM, DEC_U, DEC_S, DEC_M, DRAW = range(6)
METHODS = ("KO/TKO", "Submission", "Decision (unanimous)", "Decision (split)", "Decision (majority)", "Draw")
SUB_HOLDS = ("Rear-naked choke", "Guillotine choke", "Arm-triangle choke", "Triangle choke", "Armbar", "Kimura",
             "D'Arce choke", "Anaconda choke", "Heel hook", "Americana")
#: Which holds come from where (index into SUB_HOLDS, weight).
_HOLDS = {"top": ((0, 0.36), (2, 0.2), (5, 0.12), (6, 0.1), (7, 0.06), (9, 0.06), (1, 0.1)),
          "bottom": ((3, 0.34), (4, 0.3), (1, 0.18), (8, 0.18)),
          "stand": ((1, 0.8), (0, 0.2))}
KO_WORDS = ("Punches", "Punch", "Elbows", "Head kick", "Knee", "Body kick", "Punches (ground and pound)")
KIND_NAMES = ("typical", "upset", "knockout", "submission", "decision", "war", "early")

# ---- a fighter's numbers, per tick ----------------------------------------------------------------------------
#: The tracked lines, a man: significant strikes landed and thrown, to the head, body and legs, knockdowns,
#: takedowns landed and tried, control seconds, submission attempts, sweeps.
SIG_L, SIG_A, HEAD_L, BODY_L, LEG_L, KD_N, TD_L, TD_A, CTRL, SUB_A, REV = range(11)
NS = 11
STAT_NAMES = ("sig", "sig_att", "head", "body", "leg", "kd", "td", "td_att", "ctrl", "sub_att", "rev")


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _f(x, d=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _vig_free(ml_a, ml_b):
    def imp(ml):
        ml = float(ml)
        return 100.0 / (ml + 100.0) if ml > 0 else -ml / (-ml + 100.0)
    try:
        a, b = imp(ml_a), imp(ml_b)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return a / (a + b) if a + b > 0 else None


def _shrink(own, n, lg):
    v = _f(own)
    if v is None:
        return lg
    return (v * n + lg * K_FIGHTS) / (n + K_FIGHTS)


def _log5(a: float, b: float, lg: float) -> float:
    """``a``'s success against ``b``'s allowance, both read against the league's ``lg`` (odds ratios)."""
    a, b, lg = _clamp(a, 0.02, 0.98), _clamp(b, 0.02, 0.98), _clamp(lg, 0.02, 0.98)
    o = (a / (1 - a)) * (b / (1 - b)) / (lg / (1 - lg))
    return o / (1 + o)


class Fighter:
    """One man's numbers, shrunk toward the league's by his UFC fights."""

    def __init__(self, name: str, d: dict | None):
        d = d or {}
        self.name = name
        n = max(0.0, _f(d.get("ufc_fights"), 0.0) or 0.0)
        self.n = n
        self.slpm = max(0.6, _shrink(d.get("slpm"), n, SLPM))
        self.sapm = max(0.6, _shrink(d.get("sapm"), n, SAPM))
        self.str_def = _clamp(_shrink(d.get("str_def"), n, STR_DEF), 0.3, 0.8)
        self.kd100 = max(0.1, _shrink(d.get("kd_per100"), n, KD100))
        self.td15 = max(0.0, _shrink(d.get("td_per15"), n, TD15))
        self.td_acc = _clamp(_shrink(d.get("td_acc"), n, TD_ACC), 0.05, 0.9)
        self.tdd = _clamp(_shrink(d.get("tdd"), n, TDD), 0.1, 0.98)
        self.ctrl15 = max(0.0, _shrink(d.get("ctrl_per15"), n, CTRL15))
        self.sub15 = max(0.0, _shrink(d.get("sub_att_per15"), n, SUB15))
        ko_l = max(0.0, _f(d.get("ko_losses"), 0.0) or 0.0)
        ko3 = max(0.0, _f(d.get("ko_losses_last3"), 0.0) or 0.0)
        fin = max(0.0, _f(d.get("times_finished"), 0.0) or 0.0)
        age = _f(d.get("age"))
        # his chin: the knockouts he has suffered (the newest most), his age past 32
        self.chin = _clamp((1.0 + 0.1 * ko_l + 0.28 * ko3) * (1.0 + 0.025 * max(0.0, (age or 30) - 32.0)), 0.7, 2.2)
        # submissions suffered: the finishes that were not knockouts
        self.sub_def = _clamp(1.0 + 0.14 * max(0.0, fin - ko_l), 0.8, 1.9)
        self.fade = _clamp(_f(d.get("r3_decay"), 0.06) or 0.0, 0.0, 0.4)
        arch = str(d.get("archetype") or "").lower()
        self.pressure = 1.35 if arch in ("pressure", "wrestler", "wild_aggressor") else \
            0.8 if arch in ("counter", "point_striker") else 1.0
        self.wrestler = 1.3 if arch == "wrestler" else 1.0
        self.face = str(d.get("face") or "")
        self.record = str(d.get("record") or "")


# ---- the bout ---------------------------------------------------------------------------------------------------

class Bout:
    """Two men ready to fight. ``fighters[0]`` is the red corner (listed first on the card), ``fighters[1]`` the blue.

    ``inputs`` (engine/simfightboard.fight_inputs): {"a", "b", "date", "rounds", "division", "title", "cage_ft",
    "market": {"p_a"}, "method": {"a_ko", "a_sub", "a_dec", "b_ko", "b_sub", "b_dec"} (the board's model, or None),
    "fighters": {name: dossier}}."""

    def __init__(self, inputs: dict):
        self.a, self.b = str(inputs["a"]), str(inputs["b"])
        self.names = (self.a, self.b)
        self.date = str(inputs.get("date") or "")
        self.rounds = 5 if int(_f(inputs.get("rounds"), 3) or 3) >= 5 else 3
        self.division = str(inputs.get("division") or "")
        self.title = bool(inputs.get("title"))
        self.cage = SMALL_CAGE if (_f(inputs.get("cage_ft"), 30.0) or 30.0) <= 26.0 else 1.0
        fd = inputs.get("fighters") or {}
        self.f = (Fighter(self.a, fd.get(self.a)), Fighter(self.b, fd.get(self.b)))
        mk = inputs.get("market") or {}
        pa = _f(mk.get("p_a"))
        if pa is None:
            pa = _vig_free(inputs.get("a_odds"), inputs.get("b_odds"))
        self.p_a = _clamp(pa if pa is not None else 0.5, 0.03, 0.97)
        self.target = self._targets(inputs.get("method"))
        # the calibration's levers, each man: his striking volume, his power, his submission finishing
        self.eff = [1.0, 1.0]
        self.pow = [1.0, 1.0]
        self.subk = [1.0, 1.0]

    def _targets(self, method) -> dict:
        """The six ways the fight ends (a or b by KO/TKO, submission or decision), the board's method model's mix
        scaled so each man's total is the market's chance; the division's mix where the model has none."""
        from .ufc import model as UM
        m = method if isinstance(method, dict) else {}
        parts = [_f(m.get(k)) for k in ("a_ko", "a_sub", "a_dec", "b_ko", "b_sub", "b_dec")]
        if any(p is None or p < 0 for p in parts) or sum(parts) <= 0:
            ko, sub, dec = UM.DIVISION_RATES.get(self.division, UM.DEFAULT_RATES)
            tot = ko + sub + dec
            parts = [ko / tot, sub / tot, dec / tot] * 2
            parts = [x * 0.5 for x in parts]
        sa, sb = sum(parts[:3]), sum(parts[3:])
        a = [x * self.p_a / sa for x in parts[:3]] if sa > 0 else [self.p_a / 3] * 3
        b = [x * (1 - self.p_a) / sb for x in parts[3:]] if sb > 0 else [(1 - self.p_a) / 3] * 3
        return {"a_ko": a[0], "a_sub": a[1], "a_dec": a[2], "b_ko": b[0], "b_sub": b[1], "b_dec": b[2]}

    def pack(self) -> tuple:
        """Everything a fight reads, as plain tuples (the hot loop's own)."""
        out = []
        for i in (0, 1):
            me, op = self.f[i], self.f[1 - i]
            land = math.sqrt(me.slpm * op.sapm) * self.eff[i] / 60.0 * TICK      # landed a tick, standing
            acc = _clamp(1.0 - op.str_def, 0.22, 0.72)
            td_try = me.td15 / max(0.15, me.td_acc) / PER15 * me.wrestler * self.cage * TD_K
            td_win = _log5(me.td_acc, 1.0 - op.tdd, TD_ACC)
            ctrl_s = _clamp(me.ctrl15 * 60.0 / max(0.25, me.td15) * CTRL_K, CTRL_MIN_S, CTRL_MAX_S)
            up = TICK / ctrl_s * _clamp(op.tdd / TDD, 0.6, 1.5)                   # op gets up from under me
            sub_rate = me.sub15 / PER15
            sub_top = sub_rate * SUB_TOP / TIME_TOP * SUB_K
            sub_bot = sub_rate * SUB_BOTTOM / TIME_TOP * SUB_K
            sub_st = sub_rate * SUB_STAND / TIME_STAND * SUB_K
            fin = SUB_FIN * self.subk[i] * op.sub_def
            kd = KD_BASE * (me.kd100 / KD100) * op.chin * self.pow[i]
            tko = TKO_BASE * (me.kd100 / KD100) ** 0.5 * op.chin * self.pow[i]
            out.append((land, acc, td_try, td_win, up, sub_top, sub_bot, sub_st, fin, kd, tko, me.fade,
                        me.pressure))
        return tuple(out), self.rounds, CLINCH_IN * self.cage


def _poisson(m, rand):
    if m <= 0.0:
        return 0
    k, p = 0, math.exp(-m)
    s, u = p, rand()
    while u > s and k < 12:
        k += 1
        p *= m / k
        s += p
    return k


def _hold(rand, where: str) -> int:
    x, acc = rand(), 0.0
    for k, w in _HOLDS[where]:
        acc += w
        if x <= acc:
            return k
    return _HOLDS[where][-1][0]


def fight(rand, P, st, rec=None, snaps=None):
    """One fight. ``st`` gathers both men's lines (NS a man); ``snaps``, when given, a copy of them at each round's
    end (the page's round-by-round stats; no draw of its own, so a replay fights the same fight). Returns (winner 0/1,
    or -1 a draw; method; round; seconds into it; the judges' cards [[a, b] a judge] or None)."""
    F, rounds, clinch_in = P
    dmg = [0.0, 0.0]
    rocked = [0, 0]
    pos, top = DIST, -1
    sig = [0, 0]
    cards = [[0, 0], [0, 0], [0, 0]]
    t0 = 0.0
    for rnd in range(1, rounds + 1):
        if rec is not None:
            rec.append([t0, rnd, START, -1, 0, 0, 0, 0, sig[0], sig[1]])
        pos, top = DIST, -1
        # what the judges see this round, each man
        rs = [[0.0] * 7, [0.0] * 7]
        fade = [max(0.55, 1.0 - F[i][11] * max(0, rnd - 2) * 0.6) for i in (0, 1)]
        rp = ROUND_POWER[min(rnd, len(ROUND_POWER)) - 1]
        for k in range(TICKS):
            t = t0 + (k + 1) * TICK
            # -- the spot changes first: the clinch, a takedown, the ground's exits
            if pos == DIST:
                if rand() < clinch_in * (F[0][12] + F[1][12]) * 0.5:
                    pos = CLINCH
                    if rec is not None:
                        rec.append([t, rnd, POS, -1, CLINCH, -1, 0, 0, sig[0], sig[1]])
            elif pos == CLINCH:
                if rand() < CLINCH_OUT:
                    pos = DIST
                    if rec is not None:
                        rec.append([t, rnd, POS, -1, DIST, -1, 0, 0, sig[0], sig[1]])
            elif pos == GROUND:
                u = 1 - top
                if rand() < F[top][4]:
                    pos, top = DIST, -1
                    if rec is not None:
                        rec.append([t, rnd, POS, -1, DIST, -1, 0, 0, sig[0], sig[1]])
                elif rand() < SWEEP:
                    st[u * NS + REV] += 1
                    top = u
                    if rec is not None:
                        rec.append([t, rnd, SWEEP_K, u, 0, 0, 0, 0, sig[0], sig[1]])
            if pos != GROUND:
                for i in (0, 1):
                    tries = F[i][2] * fade[i] * (TD_CLINCH if pos == CLINCH else 1.0)
                    if rand() < tries:
                        st[i * NS + TD_A] += 1
                        if rand() < F[i][3]:
                            st[i * NS + TD_L] += 1
                            rs[i][4] += 1
                            pos, top = GROUND, i
                            if rec is not None:
                                rec.append([t, rnd, TD, i, 1, 0, 0, 0, sig[0], sig[1]])
                            break
                        if rec is not None:
                            rec.append([t, rnd, TD, i, 0, 0, 0, 0, sig[0], sig[1]])
                        if pos == DIST and rand() < STUFF_CLINCH:
                            pos = CLINCH
                            if rec is not None:
                                rec.append([t, rnd, POS, -1, CLINCH, -1, 0, 0, sig[0], sig[1]])
            # -- the strikes, each man
            for i in (0, 1):
                j = 1 - i
                me = F[i]
                if pos == GROUND:
                    rate = me[0] * (POS_RATE[GROUND] if top == i else BOTTOM_RATE)
                else:
                    rate = me[0] * POS_RATE[pos]
                rate *= fade[i] * (ROCKED_CUT if rocked[i] else 1.0)
                landed = _poisson(rate, rand)
                missed = _poisson(rate * (1.0 - me[1]) / me[1], rand)
                if landed == 0:
                    if missed:
                        st[i * NS + SIG_A] += missed
                        # thrown and missed: the page's strikes thrown count every one (a replay's row only)
                        if rec is not None:
                            rec.append([t, rnd, STRIKES, i, 0, 0, 0, missed, sig[0], sig[1]])
                    continue
                tg = TARGETS[pos] if pos != GROUND or top == i else BOTTOM_TARGETS
                h = b_ = l_ = 0
                for _n in range(landed):
                    x = rand()
                    if x < tg[0]:
                        h += 1
                    elif x < tg[0] + tg[1]:
                        b_ += 1
                    else:
                        l_ += 1
                st[i * NS + SIG_L] += landed
                st[i * NS + SIG_A] += landed + missed
                st[i * NS + HEAD_L] += h
                st[i * NS + BODY_L] += b_
                st[i * NS + LEG_L] += l_
                sig[i] += landed
                rs[i][0] += h
                rs[i][1] += b_
                rs[i][2] += l_
                dmg[j] += h * DMG[0] + b_ * DMG[1] + l_ * DMG[2]
                if rec is not None:
                    rec.append([t, rnd, STRIKES, i, h, b_, l_, landed + missed, sig[0], sig[1]])
                gnp = pos == GROUND and top == i
                for _n in range(h):
                    # a knockdown (standing), else the beating's stoppage
                    if not gnp and pos != GROUND and rand() < me[9] * rp:
                        st[i * NS + KD_N] += 1
                        rs[i][3] += 1
                        dmg[j] += DMG_KD
                        rocked[j] = ROCKED_TICKS
                        if rec is not None:
                            rec.append([t, rnd, KD, i, 0, 0, 0, 0, sig[0], sig[1]])
                        if rand() < KD_STOP:
                            # drawn whether or not the fight is recorded: a replay must draw what its fight drew
                            how = 0 if rand() < 0.62 else 1 if rand() < 0.6 else 3
                            if rec is not None:
                                rec.append([t, rnd, FINISH, i, KO, how, t - t0, 0, sig[0], sig[1]])
                            return i, KO, rnd, t - t0, None
                        if rand() < KD_FOLLOW:
                            pos, top = GROUND, i
                            if rec is not None:
                                rec.append([t, rnd, POS, i, GROUND, i, 0, 0, sig[0], sig[1]])
                        break
                    x = dmg[j] / DMG_REF
                    if rand() < me[10] * rp * (1.0 + x * x) * (GNP_TKO if gnp else 1.0):
                        how = 6 if gnp else 0 if rand() < 0.7 else 2
                        if rec is not None:
                            rec.append([t, rnd, FINISH, i, KO, how, t - t0, 0, sig[0], sig[1]])
                        return i, KO, rnd, t - t0, None
            # -- control and the submissions
            if pos == GROUND:
                st[top * NS + CTRL] += TICK
                rs[top][5] += TICK
                u = 1 - top
                for who, p_try, where in ((top, F[top][5], "top"), (u, F[u][6], "bottom")):
                    if rand() < p_try * fade[who]:
                        st[who * NS + SUB_A] += 1
                        rs[who][6] += 1
                        hold = _hold(rand, where)
                        done = rand() < F[who][8]
                        if rec is not None:
                            rec.append([t, rnd, SUB, who, hold, 1 if done else 0, 0, 0, sig[0], sig[1]])
                        if done:
                            if rec is not None:
                                rec.append([t, rnd, FINISH, who, SUBM, hold, t - t0, 0, sig[0], sig[1]])
                            return who, SUBM, rnd, t - t0, None
                        break
            else:
                if pos == CLINCH:
                    # the man pressing banks the clinch's control
                    pr = 0 if rand() < F[0][12] / (F[0][12] + F[1][12]) else 1
                    st[pr * NS + CTRL] += TICK * 0.5
                    rs[pr][5] += TICK * 0.5
                for who in (0, 1):
                    if rand() < F[who][7]:
                        st[who * NS + SUB_A] += 1
                        rs[who][6] += 1
                        hold = _hold(rand, "stand")
                        done = rand() < F[who][8] * 0.6
                        if rec is not None:
                            rec.append([t, rnd, SUB, who, hold, 1 if done else 0, 0, 0, sig[0], sig[1]])
                        if done:
                            if rec is not None:
                                rec.append([t, rnd, FINISH, who, SUBM, hold, t - t0, 0, sig[0], sig[1]])
                            return who, SUBM, rnd, t - t0, None
            for i in (0, 1):
                if rocked[i]:
                    rocked[i] -= 1
        # the round is over: the judges score it, the break takes part of the damage
        t0 += ROUND_S
        if rec is not None:
            rec.append([t0, rnd, END, -1, 0, 0, 0, 0, sig[0], sig[1]])
        if snaps is not None:
            snaps.append(list(st))
        d = 0.0
        for i, sgn in ((0, 1.0), (1, -1.0)):
            r_ = rs[i]
            d += sgn * (J_HEAD * r_[0] + J_BODY * r_[1] + J_LEG * r_[2] + J_KD * r_[3] + J_TD * r_[4]
                        + J_CTRL * r_[5] + J_SUB * r_[6])
        shared = (rand() + rand() + rand() - 1.5) * 2.0 * J_SHARED_SD
        for card in cards:
            own = (rand() + rand() + rand() - 1.5) * 2.0 * J_OWN_SD
            x = d + shared + own
            lo = 8 if abs(x) >= J_TEN_EIGHT else 9
            if x >= 0:
                card[0] += 10
                card[1] += lo
            else:
                card[0] += lo
                card[1] += 10
        dmg[0] *= DMG_KEEP
        dmg[1] *= DMG_KEEP
        rocked[0] = rocked[1] = 0
    # the distance: the cards
    a_w = sum(1 for c in cards if c[0] > c[1])
    b_w = sum(1 for c in cards if c[1] > c[0])
    if a_w >= 2 or b_w >= 2:
        w = 0 if a_w > b_w else 1
        n_w, n_l = (a_w, b_w) if w == 0 else (b_w, a_w)
        method = DEC_U if n_w == 3 else DEC_S if n_l == 1 else DEC_M
    else:
        w, method = -1, DRAW
    if rec is not None:
        rec.append([t0, rounds, FINISH, w, method, 0, ROUND_S, 0, sig[0], sig[1]])
    return w, method, rounds, ROUND_S, cards


# ---- many fights ------------------------------------------------------------------------------------------------

def _rng_for(base: int, i: int) -> random.Random:
    return random.Random(base * 1_000_003 + i)


def base_seed(a: str, b: str, date: str = "") -> int:
    h = hashlib.sha256(f"simfight|{SEED}|{date}|{a}|{b}".encode()).hexdigest()
    return int(h[:12], 16)


class Runs:
    """The fights' results: the winner, how and when, and each man's lines."""

    def __init__(self):
        self.win = array("b")
        self.method = array("b")
        self.rnd = array("b")
        self.secs = array("h")
        self.lines = {(i, s): array("h") for i in (0, 1) for s in range(NS)}

    def add(self, res, st):
        w, m, r, s, _cards = res
        self.win.append(w)
        self.method.append(m)
        self.rnd.append(r)
        self.secs.append(int(s))
        for i in (0, 1):
            for k in range(NS):
                self.lines[(i, k)].append(int(st[i * NS + k]))

    def __len__(self):
        return len(self.win)


def simulate(bout: Bout, trials: int, base: int, start: int = 0) -> Runs:
    P = bout.pack()
    runs = Runs()
    for i in range(start, start + trials):
        st = [0] * (2 * NS)
        runs.add(fight(_rng_for(base, i).random, P, st), st)
    return runs


def shares(runs: Runs) -> dict:
    """The six ways it ended (and the draw), a share each."""
    n = len(runs) or 1
    c = {"a_ko": 0, "a_sub": 0, "a_dec": 0, "b_ko": 0, "b_sub": 0, "b_dec": 0, "draw": 0}
    for w, m in zip(runs.win, runs.method):
        if w < 0:
            c["draw"] += 1
            continue
        side = "a" if w == 0 else "b"
        c[f"{side}_{'ko' if m == KO else 'sub' if m == SUBM else 'dec'}"] += 1
    return {k: v / n for k, v in c.items()}


def calibrate(bout: Bout, base: int, rounds: int = CAL_ROUNDS, trials: int = CAL_TRIALS) -> list:
    """Move each man's power, submission finishing and striking volume until the fights play to the six targets
    (the calibration's own seeds, far from the 10,000's)."""
    notes = []
    tg = bout.target
    for rnd in range(rounds):
        part = CAL_SHAPE[rnd] if rnd < len(CAL_SHAPE) else CAL_SHAPE[-1]
        n = max(150, int(trials * part))
        runs = simulate(bout, n, base, start=90_000_000 + rnd * 1_000_000)
        g = shares(runs)
        sm = lambda k: (g[k] * n + 0.5) / (n + 3.0)  # noqa: E731
        for i, side in ((0, "a"), (1, "b")):
            bout.pow[i] *= _clamp((tg[f"{side}_ko"] / sm(f"{side}_ko")) ** 0.8, 0.5, 2.0)
            bout.subk[i] *= _clamp((tg[f"{side}_sub"] / sm(f"{side}_sub")) ** 0.8, 0.5, 2.0)
            bout.pow[i] = _clamp(bout.pow[i], 0.05, 12.0)
            bout.subk[i] = _clamp(bout.subk[i], 0.05, 12.0)
        rt = tg["a_dec"] / max(1e-6, tg["a_dec"] + tg["b_dec"])
        rg = sm("a_dec") / (sm("a_dec") + sm("b_dec"))
        k = ((rt / (1 - rt)) / (rg / (1 - rg))) ** 0.22 if 0 < rt < 1 else 1.0
        k = _clamp(k, 0.8, 1.25)
        bout.eff[0] = _clamp(bout.eff[0] * k, 0.4, 2.5)
        bout.eff[1] = _clamp(bout.eff[1] / k, 0.4, 2.5)
        notes.append({"round": rnd + 1, "n": n, "got": {k_: round(v, 4) for k_, v in g.items()},
                      "pow": [round(x, 3) for x in bout.pow], "subk": [round(x, 3) for x in bout.subk],
                      "eff": [round(x, 3) for x in bout.eff]})
    return notes


# ---- the fight shown --------------------------------------------------------------------------------------------

def kinds(runs: Runs, fav: int) -> dict:
    """{kind: (members, share)}: the typical fight (the favourite winning his likeliest way), the upset, a knockout,
    a submission, a decision, a war (the distance, split or with both men landing a lot) and an early finish."""
    n = len(runs)
    idx = range(n)
    share = (lambda xs: len(xs) / n if n else 0.0)
    fav_w = [i for i in idx if runs.win[i] == fav]
    by = {}
    for i in fav_w:
        m = runs.method[i]
        key = KO if m == KO else SUBM if m == SUBM else DEC_U
        by.setdefault(key, []).append(i)
    likely = max(by, key=lambda k_: len(by[k_])) if by else DEC_U
    typical = by.get(likely, fav_w)
    dog = [i for i in idx if runs.win[i] == 1 - fav]
    ko = [i for i in idx if runs.method[i] == KO]
    sub = [i for i in idx if runs.method[i] == SUBM]
    dec = [i for i in idx if runs.method[i] in (DEC_U, DEC_S, DEC_M)]
    tot = [runs.lines[(0, SIG_L)][i] + runs.lines[(1, SIG_L)][i] for i in idx]
    hi = sorted(tot)[int(0.75 * n)] if n else 0
    war = [i for i in dec if runs.method[i] == DEC_S or tot[i] >= hi]
    early = [i for i in idx if runs.rnd[i] == 1 and runs.method[i] in (KO, SUBM)]
    return {"typical": (typical, share(typical)), "upset": (dog, share(dog)), "knockout": (ko, share(ko)),
            "submission": (sub, share(sub)), "decision": (dec, share(dec)), "war": (war, share(war)),
            "early": (early, share(early))}


def pick_fight(runs: Runs, members: list) -> int | None:
    """The member nearest the members' own middle: its end, its strikes landed and its takedowns."""
    if not members:
        return None
    def mid(xs):
        s = sorted(xs)
        return s[len(s) // 2]
    end = [(runs.rnd[i] - 1) * ROUND_S + runs.secs[i] for i in members]
    sg = [runs.lines[(0, SIG_L)][i] + runs.lines[(1, SIG_L)][i] for i in members]
    td = [runs.lines[(0, TD_L)][i] + runs.lines[(1, TD_L)][i] for i in members]
    m_end, m_sg, m_td = mid(end), mid(sg), mid(td)
    sd_end = max(30.0, (max(end) - min(end)) / 4.0)
    sd_sg = max(4.0, (max(sg) - min(sg)) / 4.0)
    best, best_d = None, None
    for k, i in enumerate(members):
        dd = ((end[k] - m_end) / sd_end) ** 2 + ((sg[k] - m_sg) / sd_sg) ** 2 + 0.5 * (td[k] - m_td) ** 2
        if best_d is None or dd < best_d:
            best, best_d = i, dd
    return best


def win_prob(t: float, sig: tuple, p_a: float, rounds: int) -> float:
    """The red corner's chance through the fight, off the time left and the strikes landed so far against what his
    chance said: a plain read for the page's line, never a price."""
    left = max(0.0, rounds * ROUND_S - t) / (rounds * ROUND_S)
    base = math.log(p_a / (1 - p_a))
    edge = (sig[0] - sig[1]) / 12.0
    x = base * (0.35 + 0.65 * left) + edge * (1.0 - left * 0.6)
    return _clamp(1.0 / (1.0 + math.exp(-x)), 0.01, 0.99)


def replay(bout: Bout, base: int, i: int) -> dict:
    """Fight ``i`` again, every event recorded, with the red corner's chance through it and both men's lines."""
    P = bout.pack()
    st = [0] * (2 * NS)
    rec: list = []
    snaps: list = []
    res = fight(_rng_for(base, i).random, P, st, rec, snaps)
    w, method, rnd, secs, cards = res
    rows = [[round(r[0], 1)] + r[1:] for r in rec]
    # each round's own numbers, each man (the round a finish ends is the lines at the bell that never came)
    while len(snaps) < rnd:
        snaps.append(list(st))
    by_round, prev = [], [0] * (2 * NS)
    for snap in snaps[:rnd]:
        by_round.append([[snap[k * NS + x] - prev[k * NS + x] for x in range(NS)] for k in (0, 1)])
        prev = snap
    wp = []
    for r in rows:
        if r[2] in (START, END, KD, FINISH) or (r[2] == STRIKES and int(r[0]) % 30 == 0):
            wp.append([r[0], int(round(win_prob(r[0], (r[8], r[9]), bout.p_a, bout.rounds) * 1000))])
    if wp:
        wp[-1][1] = 1000 if w == 0 else 0 if w == 1 else 500
    return {"seed": i, "winner": w, "method": method, "round": rnd, "secs": round(secs, 1), "cards": cards,
            "plays": rows, "wp": wp, "lines": [st[k * NS:(k + 1) * NS] for k in (0, 1)], "by_round": by_round}


def _quantile(xs, q):
    if not xs:
        return 0
    s = sorted(xs)
    return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def payload(bout: Bout, runs: Runs, base: int) -> dict:
    n = len(runs)
    sh = shares(runs)
    p_a = sh["a_ko"] + sh["a_sub"] + sh["a_dec"]
    p_b = sh["b_ko"] + sh["b_sub"] + sh["b_dec"]
    fav = 0 if p_a >= p_b else 1
    groups = kinds(runs, fav)
    replays, used = {}, set()
    for name, (members, share) in groups.items():
        if name != "typical" and (share < 0.03 or len(members) < 60):
            continue
        # a kind whose fight is one already shown (the typical fight a knockout, say) is shown once
        i = pick_fight(runs, [x for x in members if x not in used] if name != "typical" else members)
        if i is None:
            continue
        used.add(i)
        g = replay(bout, base, i)
        g["share"] = round(share, 4)
        replays[name] = g
    # when it ends: a finish's round, each man's
    fin = [[r, 0, 0] for r in range(1, bout.rounds + 1)]
    for w, m, r in zip(runs.win, runs.method, runs.rnd):
        if m in (KO, SUBM) and w >= 0:
            fin[r - 1][1 + w] += 1
    ends = [(r - 1) * ROUND_S + s for r, s in zip(runs.rnd, runs.secs)]
    rounds_ou = {}
    for line in [x + 0.5 for x in range(1, bout.rounds)]:
        cut = line * ROUND_S                         # 2.5 rounds: the bell's 2:30 into the third
        rounds_ou[f"{line:.1f}"] = round(sum(1 for e in ends if e > cut) / n, 4) if n else 0.0
    dec_kind = {"unanimous": 0, "split": 0, "majority": 0}
    for m in runs.method:
        if m == DEC_U:
            dec_kind["unanimous"] += 1
        elif m == DEC_S:
            dec_kind["split"] += 1
        elif m == DEC_M:
            dec_kind["majority"] += 1
    fighters = []
    for i in (0, 1):
        lines = {}
        for k, nm in enumerate(STAT_NAMES):
            xs = runs.lines[(i, k)]
            lines[nm] = {"mean": round(_mean(xs), 2), "p10": _quantile(xs, 0.1), "p50": _quantile(xs, 0.5),
                         "p90": _quantile(xs, 0.9)}
        f = bout.f[i]
        fighters.append({"name": f.name, "side": i, "corner": ("red", "blue")[i], "lines": lines,
                         "record": f.record, "numbers": {"slpm": round(f.slpm, 2), "sapm": round(f.sapm, 2),
                                                         "str_def": round(f.str_def, 3), "td15": round(f.td15, 2),
                                                         "td_acc": round(f.td_acc, 3), "tdd": round(f.tdd, 3),
                                                         "sub15": round(f.sub15, 2), "kd100": round(f.kd100, 2)}})
    med_end = _quantile(ends, 0.5)
    return {
        "version": VERSION, "league": "ufc", "trials": n, "a": bout.a, "b": bout.b, "rounds": bout.rounds,
        "division": bout.division, "title": bout.title, "date": bout.date,
        "market": {"p_a": round(bout.p_a, 4)}, "target": {k: round(v, 4) for k, v in bout.target.items()},
        "p_a_win": round(p_a, 4), "p_b_win": round(p_b, 4), "p_draw": round(sh["draw"], 4),
        "method": {k: round(v, 4) for k, v in sh.items()},
        "p_distance": round(sum(1 for m in runs.method if m in (DEC_U, DEC_S, DEC_M, DRAW)) / n, 4) if n else 0.0,
        "dec_kind": {k: round(v / n, 4) for k, v in dec_kind.items()} if n else dec_kind,
        "finish_round": [[r, round(a_ / n, 4), round(b_ / n, 4)] for r, a_, b_ in fin] if n else [],
        "rounds_ou": rounds_ou, "median_end": med_end,
        "fighters": fighters, "levers": {"eff": [round(x, 3) for x in bout.eff],
                                         "pow": [round(x, 3) for x in bout.pow],
                                         "subk": [round(x, 3) for x in bout.subk]},
        "replays": replays,
        "fields": list(FIELDS), "kinds": list(KIND_NAMES), "methods": list(METHODS), "holds": list(SUB_HOLDS),
        "ko_words": list(KO_WORDS), "positions": list(POS_NAMES), "stats": list(STAT_NAMES),
    }


#: The board's markets a fight's own outcomes answer (engine/ufc/markets: the moneyline, the distance, a man's
#: method and his finish), counted across the fights.
def leg_outcome(runs: Runs, i: int, leg: dict, names: tuple):
    """1, 0 or None (a draw on a moneyline, or a market the fights do not answer) for one board pick on fight ``i``:
    ``leg`` carries the board's own market and selection ("Name by KO/TKO", "Goes the distance", ...)."""
    mk = str(leg.get("market") or "").lower()
    sel = str(leg.get("selection") or "")
    w, m = runs.win[i], runs.method[i]
    went = m in (DEC_U, DEC_S, DEC_M, DRAW)
    if mk == "distance":
        return 1 if went == (not sel.lower().startswith("doesn")) else 0
    side = 0 if sel.startswith(names[0]) else 1 if sel.startswith(names[1]) else None
    if side is None:
        return None
    if mk == "moneyline":
        return None if w < 0 else 1 if w == side else 0
    if mk == "method":
        how = sel[len(names[side]):].strip().lower()
        want = (KO,) if "ko" in how else (SUBM,) if "submission" in how else (DEC_U, DEC_S, DEC_M)
        return 1 if w == side and m in want else 0
    if mk == "fighter_finish":
        return 1 if w == side and m in (KO, SUBM) else 0
    return None


def prop_shares(runs: Runs, props, names: tuple) -> list:
    out = []
    for p in props or []:
        hits = n = 0
        for i in range(len(runs)):
            o = leg_outcome(runs, i, p, names)
            if o is None:
                continue
            n += 1
            hits += o
        row = dict(p)
        row["hit"] = round(hits / n, 4) if n else None
        out.append(row)
    return out


def run(inputs: dict, trials: int = TRIALS, date: str = "", cal_rounds: int = CAL_ROUNDS,
        cal_trials: int = CAL_TRIALS, props=None) -> dict:
    """Calibrate, fight ``trials`` times, pick the typical fight and its kin, and replay them: one fight page's
    payload."""
    t0 = time.monotonic()
    bout = Bout(inputs)
    base = base_seed(bout.a, bout.b, date)
    notes = calibrate(bout, base, rounds=cal_rounds, trials=cal_trials)
    t1 = time.monotonic()
    runs = simulate(bout, trials, base)
    t2 = time.monotonic()
    out = payload(bout, runs, base)
    out["props"] = prop_shares(runs, props, bout.names)
    out["parlays"] = []
    out["calibration"] = notes
    out["seconds"] = {"calibrate": round(t1 - t0, 2), "play": round(t2 - t1, 2),
                      "replay": round(time.monotonic() - t2, 2)}
    return out
