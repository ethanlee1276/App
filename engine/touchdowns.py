"""NFL anytime-touchdown model.

A touchdown is an *opportunity* event, so the model is built from how often a
player is in position to score rather than from how often he recently did:

    expected TDs = baseline TD rate
                 × (team's implied total ÷ league average)   ← game script
                 × opportunity share vs the player's own norm
                 × matchup (defence's TDs allowed to the position)
                 × weather (only where it plausibly suppresses scoring)
                 × injury/role adjustments

then ``P(scores) = 1 − e^(−expected TDs)``.

**Red-zone usage, and the note that used to sit here.** This docstring
said for a long time that true red-zone usage — goal-line carries,
carries inside the 5, end-zone targets — "lives in play-by-play data
this project doesn't ingest", called them the single best predictors of
touchdowns, and named wiring them in as the highest-value upgrade
available. That upgrade landed: the nightly ingest stores ``rz_car``,
``rz_tgt`` and ``i5_car`` from play-by-play, `engine.nflusage
.red_zone_usage` turns them into ``RedZoneUsage(measured=True)`` per
player, and `nfl_build` hands them to this model through
``build_usage_maps``.

The note is kept rather than deleted because a stale "we cannot see X"
is worse than no note at all — it tells a reader to go build something
that already exists, which is a mistake this project has made. A player
with no play-by-play rows still falls back to `infer_red_zone`, and
``measured=False`` is what the card reads to say so.

**What it still cannot see:** defensive personnel and pre-snap
alignment, which is where the remaining goal-line signal lives.

**How well it works.** Measured 2026-08-27 by `engine.tdbacktest` over
four seasons and 17,785 player-weeks, walked forward: Brier 0.1459
against an always-guess 0.1594. Its probabilities were too spread out —
it claimed 4.9% in the bottom band where 9.2% actually scored, and
65.4% at the top where 57.9% did — so the market carries a fitted
temperature now (`fit_calibration`), which brings the worst band from
7.5 points off to 1.4.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Optional

from .models import Game, Prop, Team, ANYTIME_TD, MARKET_LABELS
from .longshots import (
    LongShot, NFL_TD_ODDS, NFL_AVG_TEAM_POINTS, NFL_AVG_TEAM_OFF_TDS,
    prob_at_least_one, in_odds_window, build_pick, select,
    YES_SIDE, YES_LINE, scorer_form,
)
from .statmath import clamp

#: How fast a player's OWN touchdown record displaces the role baseline:
#: the blend weight is ``games / TD_HISTORY_GAMES``, capped.
#:
#: This was 10 — a player was two-thirds trusted after seven games —
#: until `engine.tdbacktest` could finally sweep it on 2026-08-27. Held
#: out on two different halves of four seasons:
#:
#:     games/10 (was)   0.14108   0.14876
#:     games/20         0.13925   0.14685
#:     games/30         0.13902   0.14662   <- both splits agree
#:     games/50         0.13902   0.14678
#:     w = 0            0.13961   0.14747
#:
#: It turns, which is the part worth reading: a player's own record does
#: carry signal — dropping it entirely is worse than any of the blends —
#: but far less of it than 10 assumed. Touchdowns are rare enough that
#: six games of them is mostly variance, while opportunity share and
#: role are steady week to week. Worth about 0.0021 Brier, which is more
#: than the market's own calibration correction is worth.
#:
#: This is what `formfit` fits for the yardage markets and has never
#: been able to reach here: its walk needs a LINE to form a probability
#: against and a touchdown has none. The sweep is that fit, done the one
#: way this market allows.
TD_HISTORY_GAMES = 30.0

#: Ceiling on that weight. Measured flat between 0.70 and 0.95 (a
#: divisor of 30 rarely reaches it), so it stays where it was rather
#: than moving on no evidence.
TD_HISTORY_MAX_WEIGHT = 0.7

#: Below this many TD-history games the position baseline does the
#: talking and the card says so. The slate builder's prior-season top-up
#: (engine/sources/nflverse.TD_CARRY_GAMES) keys off the SAME number, so
#: "thin" and "worth carrying for" cannot drift apart.
TD_THIN_GAMES = 4

#: How far the share is pulled toward the player's slice of his offence's
#: expected fantasy points, and what puts that slice on a share-of-team-
#: touchdowns scale.
#:
#: BOTH MEASURED, not chosen. Fitted on 2021-2023 and scored on 8,442
#: held-out player-weeks from 2024-2025, ordering a touchdown by the
#: player's own historical rate alone gives AUC 0.6788. Blending toward
#: his xFP share climbs smoothly to 0.7158 at a weight of 0.7 and falls
#: away after — an interior optimum with a flat top across 0.7-0.8, not a
#: search running out of room like the recency dial did. The scale is the
#: ratio of the two means ON THE TRAINING SEASONS ONLY (0.0827 / 0.1036),
#: so the test years never touched it.
#:
#: Worth +0.037 AUC over the input this model was leaning on. xFP also
#: beats red-zone carries badly on its own (0.696 to 0.576), which is
#: the reverse of where this model put its attention.
XFP_SHARE_WEIGHT = 0.7
XFP_SHARE_SCALE = 0.8

# Share of a team's offensive touchdowns a position group typically takes, used
# only as a fallback when a player has no touchdown history of his own.
POSITION_TD_SHARE = {
    "RB": 0.34, "WR": 0.22, "TE": 0.14, "QB": 0.10,
}

# Opportunity share a *typical starter* at each position commands. The baseline
# above describes that player, so a role is scaled against this rather than
# given a flat floor — otherwise a WR3 at an 8% target share inherits most of a
# WR1's touchdown equity, which is exactly the "lottery ticket" the strategy
# says to avoid.
POSITION_TYPICAL_SHARE = {
    "RB": 0.45, "WR": 0.22, "TE": 0.16, "QB": 0.10,
}


@dataclass
class RedZoneUsage:
    """Red-zone opportunity for a player.

    ``measured`` is False when these numbers are inferred from overall usage
    rather than read from play-by-play — the model still uses them, but the
    pick is flagged so nobody mistakes a proxy for a measurement.
    """
    carries_inside_5: float = 0.0
    carries_inside_10: float = 0.0
    targets_inside_10: float = 0.0
    rz_touch_share: float = 0.0      # 0..1 share of team red-zone touches
    measured: bool = False
    #: His team's average implied points in the games these touches were
    #: measured over (engine/nflusage.red_zone_usage), so this week's
    #: expected touches can be scaled to this week's offence — see
    #: `expected_this_week`. None when the schedule had no lines.
    team_implied: float | None = None
    games: int = 0
    #: Inside-the-10 targets a game (play-by-play `i10_tgt`). The field
    #: above named `targets_inside_10` has always held RED-ZONE targets
    #: (inside the 20); this is the receiver's goal-line work.
    targets_goal_line: float = 0.0
    #: His whole season's counts, the same four, over every game he touched
    #: the ball this season (engine/nflusage.red_zone_usage): {"games",
    #: "rz_car", "i5_car", "rz_tgt", "i10_tgt"}. None when not read.
    season_counts: dict | None = None
    #: The same counts game by game this season, {week: {"rz_car", "i5_car",
    #: "rz_tgt", "i10_tgt", "team" (the team's red-zone touches that game),
    #: "implied" (its implied points)}}, so the measure can be taken again
    #: over some of those games (`over`; engine/tdpartner, step AIE). None
    #: when not read.
    by_week: dict | None = None

    def goal_line(self) -> dict | None:
        """His goal-line work as COUNTS over the games measured — how the
        other model says it ("11 red-zone carries, 5 inside the 5"; Ethan,
        2026-09-27). None when nothing was measured. ``season``: the same
        counts over his whole season, when it is longer than the games
        measured (Ethan, 2026-11-15: "add season total beside")."""
        if not self.measured or not self.games:
            return None
        n = int(self.games)
        out = {"games": n,
               "rz_car": int(round(self.carries_inside_10 * n)),
               "i5_car": int(round(self.carries_inside_5 * n)),
               "rz_tgt": int(round(self.targets_inside_10 * n)),
               "i10_tgt": int(round(self.targets_goal_line * n))}
        sc = self.season_counts or {}
        if int(sc.get("games") or 0) > n:
            out["season"] = {k: int(sc.get(k) or 0) for k in ("games", "rz_car", "i5_car", "rz_tgt", "i10_tgt")}
        return out

    def goal_line_text(self) -> str:
        """"11 red-zone carries (5 inside the 5), 6 red-zone targets (3 inside
        the 10) in his last 2 games" — or "" with none of either."""
        g = self.goal_line()
        if not g:
            return ""
        bits = []
        if g["rz_car"]:
            bits.append(f"{g['rz_car']} red-zone carr{'y' if g['rz_car'] == 1 else 'ies'}"
                        + (f" ({g['i5_car']} inside the 5)" if g["i5_car"] else ""))
        if g["rz_tgt"]:
            bits.append(f"{g['rz_tgt']} red-zone target{'' if g['rz_tgt'] == 1 else 's'}"
                        + (f" ({g['i10_tgt']} inside the 10)" if g["i10_tgt"] else ""))
        last = f" in the last {g['games']} game{'' if g['games'] == 1 else 's'}"
        s = g.get("season") or {}
        sbits = []
        if s.get("rz_car"):
            sbits.append(f"{s['rz_car']} carr{'y' if s['rz_car'] == 1 else 'ies'}"
                         + (f" ({s['i5_car']} inside the 5)" if s.get("i5_car") else ""))
        if s.get("rz_tgt"):
            sbits.append(f"{s['rz_tgt']} target{'' if s['rz_tgt'] == 1 else 's'}"
                         + (f" ({s['i10_tgt']} inside the 10)" if s.get("i10_tgt") else ""))
        season = (f"; {' and '.join(sbits)} in {s['games']} games this season" if sbits else "")
        if not bits:
            return f"No red-zone touches{last}" + season
        return f"{', '.join(bits)}{last}" + season

    def over(self, weeks, most: int = 6) -> RedZoneUsage | None:
        """The same measure over only ``weeks``: the most recent ``most`` of
        them with red-zone rows (engine/nflusage.RZ_WEEKS), averaged the
        way `nflusage.red_zone_usage` averages them. The season's counts
        stay whole. None when none of ``weeks`` carries a row."""
        from dataclasses import replace as _replace
        bw = self.by_week or {}
        want = {int(w) for w in weeks}
        keep = sorted((w for w in bw if int(w) in want), key=int, reverse=True)[:most]
        if not keep:
            return None
        n = len(keep)

        def avg(k):
            return sum(float((bw[w] or {}).get(k) or 0.0) for w in keep) / n
        car, i5, tgt, i10, team = avg("rz_car"), avg("i5_car"), avg("rz_tgt"), avg("i10_tgt"), avg("team")
        then = [float(bw[w]["implied"]) for w in keep if (bw[w] or {}).get("implied") is not None]
        return _replace(self, carries_inside_5=round(i5, 2), carries_inside_10=round(car, 2),
                        targets_inside_10=round(tgt, 2), targets_goal_line=round(i10, 2),
                        rz_touch_share=round(min((tgt + car) / team, 1.0), 3) if team > 0 else 0.0,
                        team_implied=round(sum(then) / len(then), 2) if then else None, games=n)

    def carries_lifted(self, lift: float) -> RedZoneUsage:
        """The same measure with his red-zone carries (and the inside-the-5 ones) times ``lift``, his share of the
        team's touches taken again on them; targets as they were (engine/tdpartner.stepped_up)."""
        from dataclasses import replace as _replace
        car, tgt = self.carries_inside_10, self.targets_inside_10
        team = (car + tgt) / self.rz_touch_share if self.rz_touch_share else 0.0
        share = min(1.0, (car * lift + tgt) / team) if team > 0 else self.rz_touch_share
        return _replace(self, carries_inside_10=round(car * lift, 2), carries_inside_5=round(self.carries_inside_5 * lift, 2),
                        rz_touch_share=round(share, 3))

    @property
    def opportunities(self) -> float:
        """His red-zone chances per game, as measured over recent games."""
        return self.carries_inside_10 + self.targets_inside_10

    def expected_this_week(self, implied_now: float | None) -> float:
        """His red-zone chances THIS week: the measured per-game average,
        scaled by the points his team is expected to score now against
        what it was expected to score when those touches were measured.

        Ethan, 2026-09-26, on Cam Skattebo's "4.0 expected red-zone
        chances": "last week the starting QB for that team was announced
        out for the season so no way that number is correct now." The 4.0
        was a per-game average from games the old quarterback started,
        carried forward unchanged. The market's implied total knows the
        quarterback is gone; scaling by it carries that into the red zone.
        Clamped to RZ_SCALE_CLAMP so one strange total cannot halve or
        double a role."""
        base = self.opportunities
        if not implied_now or not self.team_implied or self.team_implied <= 0:
            return base
        lo, hi = RZ_SCALE_CLAMP
        return base * clamp(float(implied_now) / float(self.team_implied), lo, hi)


#: How far this week's offence may scale a player's red-zone chances.
RZ_SCALE_CLAMP = (0.6, 1.4)

#: A QUARTERBACK'S TOUCHDOWN RATE, SCALED. Ethan, 2026-09-27, with the other
#: model's Chargers @ Bills card: Josh Allen "4 rushing TDs in two games, 3
#: carries inside the 5 — ~58%", the book ~55%, ours 45%. Measured on the
#: replay (tdearlyfit.py; 2,308 QB player-weeks 2021-2025, after the
#: market's own calibration): quarterbacks claimed 11.2% and scored 14.5%,
#: and in the 20-35% band — the rushing quarterbacks — 25.4% against 34.3%.
#: The chain's position baseline has a quarterback barely scoring and his
#: own history never gets past a third of the weight. A single scale on his
#: rate, fitted leave-one-season-out, came out 1.35-1.55 in every fold (1.40
#: on all five) and brings the held-out seasons to 14.6% against 14.5%,
#: every band inside 1.6 points; the ordering is unchanged (AUC 0.684).
QB_TD_RATE_SCALE = 1.40

#: A RUNNING BACK'S CHANCE, STEEPENED. Ethan, 2026-09-27, with the other
#: model's deeper Jets @ Lions and Chargers @ Bills reports, which fade
#: James Cook to 48% because "Allen takes his goal-line carries" (books
#: 62-67%, ours 59%). Measured on the replay before anything moved:
#: lead backs behind a quarterback who takes 30%+ of the team's inside-5
#: carries scored 45.8% against 42.4% claimed (n 168) — no fade; the
#: back's own red-zone share already carries the quarterback. What the
#: same table did show is the top of the running-back curve running LOW:
#: backs the calibrated chain called 45%+ claimed 51.8% and scored 55.7%
#: (n 769, z +2.2), under in all five seasons (+1.6 to +5.8), while the
#: 10-20% backs ran 2.3 points high. The curve is too flat for backs.
#: One line in log-odds, logit(p) -> ALPHA + BETA * logit(p), fitted
#: leave-one-season-out on the chain's own output: held-out log-loss
#: 0.49995 -> 0.49908, and those 45%+ backs come to 55.2% claimed against
#: 55.7% scored. Receivers (the fit made their top band worse), tight ends
#: and quarterbacks (no held-out gain) are left as they are.
RB_TD_LOGIT = (0.183, 1.165)

#: A DEPTH RECEIVER'S RATE, SCALED DOWN. Ethan, 2026-09-27: "fix the backup
#: receivers being 2 points high too". On the replay, receivers claimed
#: 21.2% and scored 19.8% (z -3.4), all of it below the starters: 10-20%
#: calls ran 15.0% against 12.7%, and 30%+ calls were already right. The
#: gap follows his slice of the offence — the share of team expected
#: fantasy points (xFP) that the live board reads from the same logs the
#: replay does. His rate is scaled by DEPTH_WR_SCALE up to FULL, ramping
#: back to 1.0 at ONE, so a starter is untouched. Leave-one-season-out:
#: the scale came out 0.70-0.80 in every fold; held-out log-loss 0.45729
#: -> 0.45660, the 10-20% band 12.7% claimed against 12.7% scored, every
#: band inside z 0.6. With no xFP measured nothing is applied.
DEPTH_WR_SCALE, DEPTH_WR_FULL, DEPTH_WR_ONE = 0.70, 0.02, 0.15


def rb_steepened(prob: float) -> float:
    """A running back's chance on the measured, steeper curve (RB_TD_LOGIT)."""
    p = clamp(prob, 1e-4, 1 - 1e-4)
    alpha, beta = RB_TD_LOGIT
    return 1.0 / (1.0 + math.exp(-(alpha + beta * math.log(p / (1.0 - p)))))


def depth_wr_scale(xfp_share) -> float:
    """The receiver's rate multiplier from his xFP share (1.0 for a starter
    or when no share is measured)."""
    if xfp_share is None:
        return 1.0
    s = float(xfp_share)
    if s <= DEPTH_WR_FULL:
        return DEPTH_WR_SCALE
    if s >= DEPTH_WR_ONE:
        return 1.0
    return DEPTH_WR_SCALE + (1.0 - DEPTH_WR_SCALE) * (s - DEPTH_WR_FULL) / (DEPTH_WR_ONE - DEPTH_WR_FULL)


def team_implied_total(game: Game, team: str) -> float:
    """Points a team is expected to score, from the spread and total.

    ``Game.spread`` is the home spread and negative when home is favoured, so
    the favourite's implied total is half the total plus half the spread margin.
    """
    half = game.total / 2.0
    if team == game.home:
        return half - game.spread / 2.0
    return half + game.spread / 2.0


#: A TEAM'S TOUCHDOWNS RISE FASTER THAN ITS EXPECTED POINTS (29 December 2026). The owner: "the touchdown game report
#: parlays should be based on the game total and ... other data too". This scaled straight: a team the lines put at 27
#: points was given 27/22.6 of an average team's touchdowns. On 5,244 regular-season team-games, 2017 to 2026 week 16
#: (nflverse rushing and receiving touchdowns on the closing total and spread), they follow the points to the power 1.34
#: (se .05), over 1 in every season (1.09 to 1.62). Fitted on 2017-2021 alone (1.27) it says 2022-2026 better than the
#: straight line does (deviance 2,269 against 2,294). A team that scores little kicks more of it:
#:     expected points   14.8   17.2   19.2   21.2   23.1   25.1   27.1   29.8
#:     touchdowns        1.33   1.67   1.88   2.12   2.40   2.70   3.09   3.32
#:     scaled straight   1.57   1.83   2.04   2.25   2.46   2.66   2.88   3.16
#: Our own settled board picks this season said the same: on teams at 26 points or more 52% scored where we said 45 (231
#: picks), on teams at 18 up to 22 32% where we said 43 (79). With this in, the chances we gave those 573 fit what
#: happened better (log loss .0033 a pick, t 2.1 by game). Only the slope moved: the fit's own level is 2% under the 2.40
#: here, and those picks scored more than we said, not less (46% against 43%), so that level fits them worse (.0025).
#: engine/tdscale fits each position's own step on top of it.
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_TD_CURVE off``.
NFL_TD_POINTS_POWER = 1.34


def td_points_power() -> float:
    """The power a team's touchdowns follow its expected points by; 1.0 (straight) with QB_TD_CURVE=off."""
    off = os.environ.get("QB_TD_CURVE", "on").strip().lower() in ("off", "0", "no", "false")
    return 1.0 if off else NFL_TD_POINTS_POWER


def expected_team_tds(implied_total: float) -> float:
    """Offensive touchdowns a team scoring ``implied_total`` points is worth."""
    return NFL_AVG_TEAM_OFF_TDS * (max(0.0, implied_total) / NFL_AVG_TEAM_POINTS) ** td_points_power()


def infer_red_zone(prop: Prop, opportunity_share: float) -> RedZoneUsage:
    """Approximate red-zone usage from overall workload.

    A genuine proxy, not a measurement: a player's share of red-zone work
    correlates with his share of overall work, but goal-line roles are often
    concentrated in a specific back, which this cannot see.
    """
    pos = (prop.position or "").upper()
    share = clamp(opportunity_share, 0.0, 1.0)
    if pos == "RB":
        return RedZoneUsage(carries_inside_5=share * 1.1, carries_inside_10=share * 2.0,
                            targets_inside_10=share * 0.4, rz_touch_share=share,
                            measured=False)
    if pos in ("WR", "TE"):
        return RedZoneUsage(carries_inside_10=share * 0.1,
                            targets_inside_10=share * 1.6, rz_touch_share=share,
                            measured=False)
    return RedZoneUsage(carries_inside_10=share * 0.8, rz_touch_share=share, measured=False)


def historical_td_rate(prop: Prop) -> tuple[float, int]:
    """Touchdowns per game from the player's logs, and the sample size.

    Game logs carry the market's stat (yards/receptions), so a dedicated
    ``anytime_td`` log is used when present; otherwise the position baseline
    fills in and the caller discounts confidence for the weak sample.
    """
    if prop.market == ANYTIME_TD and prop.logs:
        vals = [g.value for g in prop.logs]
        return (sum(vals) / len(vals)), len(vals)
    return 0.0, 0


def weather_td_multiplier(game: Game, position: str) -> tuple[float, list[str]]:
    """The measured table (engine/weather.td_multiplier, engine/wxfit.py):
    touchdowns per point of the book's implied total, since the rate here
    starts from that total and the total already carries part of the
    weather. Until 2026-09-23 a hand-set 20 mph cut applied to quarterbacks
    too — whose anytime touchdown is a rushing one, which wind does not
    measurably touch."""
    from .weather import td_multiplier
    return td_multiplier(game.weather, position)


def script_td_multiplier(game: Game, team: str,
                         position: str) -> tuple[float, list[str]]:
    """Game script as arithmetic, not adjective.

    The model always SAID "Favoured — positive game script" on favourites'
    cards, but the sentence carried no number — the reason list mentioned
    a factor the rate never contained (Ethan, 2026-08-25: "we should be
    using the game script... to determine who will score a touchdown").

    The mechanism, per position:

      * RBs ride the script hardest. A team expected to lead runs at the
        goal line and runs out the clock — about +1% TD equity per point
        of spread, capped near a two-score game because a 20-point
        favourite doesn't run twice as hot as a 10-point one.
      * Pass catchers move gently the OTHER way. Trailing teams throw
        more, but between the 20s and against soft shells — volume up,
        red-zone quality down — so the drag on a heavy favourite's WRs
        is real and small.
      * QBs sit out: rushing QB touchdowns follow designed red-zone
        packages, which the role share already carries.

    The implied-total factor upstream already prices HOW MUCH a team
    scores; this prices HOW — which is why the caps are tight. Doubling
    up on the total would count the same points twice.

    CHECKED AGAINST THE LOGS AND LEFT ALONE, 2026-08-29. The college
    version of this was refitted the same day because its monotone shape
    was badly wrong there — a lead back's share of his team's touchdowns
    peaks near a two-touchdown favourite and falls away after, as
    starters come out. The obvious next move is to "harmonise" the two.
    Do not.

    Leave-one-season-out over 2021-25, chi-square of band means against
    realised share, summed across five held-out seasons:

        RB1   current 7.75    no script term 8.79    fitted quadratic 8.26
        WR1   current 21.76   no script term 24.69   fitted quadratic 24.00

    The form already here wins both, and its residual bias is small in
    absolute terms. The reason is the RANGE, not the shape: NFL spreads
    live inside about 14 points, where a straight line and the college
    curve are the same line. College runs to 45, and that is where the
    curve bends. Fitting a bend on data that has no bend in it is how a
    working model gets replaced by a worse one.
    """
    lead = -game.spread if team == game.home else game.spread
    pos = (position or "").upper()
    reasons: list[str] = []
    if pos == "RB":
        mult = clamp(1.0 + 0.010 * lead, 0.88, 1.12)
    elif pos in ("WR", "TE"):
        mult = clamp(1.0 - 0.004 * lead, 0.95, 1.05)
    else:
        return 1.0, reasons
    if abs(lead) >= 3.0 and abs(mult - 1.0) >= 0.02:
        side = "favored" if lead > 0 else "underdog"
        reasons.append(
            f"Game script: {side} by {abs(lead):.0f} — "
            f"{(mult - 1) * 100:+.0f}% TD equity for a {pos}")
    return mult, reasons


def defense_td_multiplier(opponent: Team, position: str) -> tuple[float, list[str]]:
    """How generous the defence is to this position, from its profile.

    With per-game ratings (engine/defensevs), the MEASURED version: a back
    against touchdowns allowed to backs, at the measured strength; a
    receiver or tight end against nothing, because no defensive number
    predicted their touchdowns over four seasons (defensefit.py). This used
    to lend them the YARDS rating at full strength."""
    d = opponent.defense
    if d.ratings:
        from . import defensevs as DV
        mult, reason, _card = DV.effect(d.team, d.ratings, position, "anytime_td")
        return mult, [reason] if reason else []
    reasons: list[str] = []
    if position == "RB":
        val = d.vs_rb_rush
        label = "run defense"
    elif position == "TE":
        val = d.vs_te
        label = "coverage vs tight ends"
    elif position == "QB":
        val = d.vs_qb
        label = "defense vs quarterbacks"
    else:
        val = d.vs_wr1
        label = "coverage vs top receivers"
    mult = clamp(val, 0.80, 1.25)
    if mult >= 1.06:
        reasons.append(f"Soft {label} — {(mult - 1) * 100:+.0f}% vs average")
    elif mult <= 0.94:
        reasons.append(f"Tough {label} — {(mult - 1) * 100:+.0f}% vs average")
    return mult, reasons


def td_probability(prop: Prop, game: Game, opponent: Team,
                   opportunity_share: float,
                   red_zone: Optional[RedZoneUsage] = None,
                   xfp: Optional[dict] = None,
                   shown_red_zone: Optional[RedZoneUsage] = None) -> tuple[float, dict]:
    """Model P(player scores a touchdown), plus the reasoning behind it.

    ``shown_red_zone``: his red-zone work as it happened, for the counts the row says ("11 red-zone carries ... in
    the last 6 games", his share of the team's), when ``red_zone`` is the measure read again for the chance (a
    back's games with the backfield partner, engine/tdpartner): the chance reads the one, the words the other."""
    pos = (prop.position or "").upper()
    team = prop.team
    implied = team_implied_total(game, team)
    team_tds = expected_team_tds(implied)

    rz = red_zone or infer_red_zone(prop, opportunity_share)
    shown = shown_red_zone or rz

    # Player's share of his team's touchdowns. History and the role baseline are
    # *blended* by sample size rather than chosen between: a player with six
    # scoreless games is evidence of a low rate, not missing data, so falling
    # back to the position baseline there would badly overrate a backup.
    hist_rate, samples = historical_td_rate(prop)
    baseline = POSITION_TD_SHARE.get(pos, 0.15)
    typical = POSITION_TYPICAL_SHARE.get(pos, 0.20)
    role_share = clamp(baseline * clamp(opportunity_share / typical, 0.15, 2.2),
                       0.01, 0.60)
    if samples:
        w = clamp(samples / TD_HISTORY_GAMES, 0.0, TD_HISTORY_MAX_WEIGHT)
        hist_share = clamp(hist_rate / max(NFL_AVG_TEAM_OFF_TDS, 0.1), 0.0, 0.60)
        base_share = clamp(w * hist_share + (1 - w) * role_share, 0.01, 0.55)
        share_src = (f"{hist_rate:.2f} TD/game over {samples} games, "
                     f"blended with the {pos or 'role'} baseline")
    else:
        base_share = role_share
        share_src = f"{pos or 'role'} baseline scaled by {opportunity_share:.0%} opportunity share"

    # HIS SLICE OF THE OFFENCE'S SCORING OPPORTUNITY. Everything above is
    # built from touches and from touchdowns he has already scored; xFP
    # measures the QUALITY of the looks he gets — depth, situation,
    # red-zone context — and on held-out seasons it orders a touchdown
    # better than any of them, this model's own historical rate included.
    #
    # The share rather than the level, because a workhorse on a poor
    # offence and a complementary back on a great one carry the same xFP
    # and do not score at the same rate.
    xfp_share = float((xfp or {}).get("xfp_share") or 0.0)
    if xfp_share > 0:
        from_xfp = clamp(xfp_share * XFP_SHARE_SCALE, 0.0, 0.60)
        base_share = clamp(
            (1.0 - XFP_SHARE_WEIGHT) * base_share + XFP_SHARE_WEIGHT * from_xfp,
            0.01, 0.55)
        share_src += (f", pulled toward a {xfp_share:.0%} share of the "
                      f"offense's expected points")

    # Red-zone work converts opportunity into touchdowns — but the share above
    # already reflects the player's role, so this is a gentle nudge, not a
    # second full helping of the same signal.
    rz_mult = clamp(0.90 + 0.4 * (rz.rz_touch_share - 0.25), 0.85, 1.15) \
        if rz.rz_touch_share else 1.0

    def_mult, def_reasons = defense_td_multiplier(opponent, pos)
    wx_mult, wx_reasons = weather_td_multiplier(game, pos)
    script_mult, script_reasons = script_td_multiplier(game, team, pos)

    # Ceiling reflects reality: even a bell-cow goal-line back on a big favourite
    # tops out near a 2-in-3 chance to find the end zone.
    rate = team_tds * base_share * rz_mult * def_mult * wx_mult * script_mult
    if pos == "QB":
        rate *= QB_TD_RATE_SCALE
    rate = clamp(rate, 0.005, 1.15)
    depth = depth_wr_scale((xfp or {}).get("xfp_share")) if pos == "WR" else 1.0
    rate *= depth
    prob = prob_at_least_one(rate)
    if pos == "RB":
        prob = rb_steepened(prob)
    # HOW HARD HIS CHANCE FOLLOWS HIS TEAM'S EXPECTED POINTS (engine/tdscale):
    # the record had low-total teams' scorers far under what we claimed and
    # high-total teams' over it; an exponent per position, adopted only if
    # it ordered scorers better on held-out seasons. 0 where none passed.
    from .tdscale import adjust as _td_adjust, gamma_for as _td_gamma
    td_gamma = _td_gamma(pos)
    if td_gamma:
        prob = _td_adjust(prob, implied, td_gamma)

    reasons = [
        f"Team implied total {implied:.1f} → {team_tds:.2f} expected offensive TDs",
        f"Share of team TDs from {share_src}",
    ]
    rz_now = rz.expected_this_week(implied)
    # GOAL-LINE WORK AS COUNTS, first — the evidence a bettor reads (the
    # other model's every scorer starts here). Measured 2026-09-27 on
    # 22,099 graded player-weeks: inside-5 carries and inside-10 targets
    # add nothing on top of this chain (AUC 0.7212 -> 0.7214), because xFP
    # and the red-zone share already carry them — so it is said, not
    # re-counted.
    gl_text = shown.goal_line_text()
    if gl_text:
        reasons.append(f"Goal-line work: {gl_text}")
    if rz.rz_touch_share:
        scaled = rz.team_implied and abs(rz_now - rz.opportunities) >= 0.05
        reasons.append(f"Red-zone touch share ~{rz.rz_touch_share:.0%} "
                       f"({rz_now:.1f} expected chances"
                       + (f" this week — {rz.opportunities:.1f} a game before, scaled to "
                          f"{implied:.1f} expected points from {rz.team_implied:.1f})" if scaled else ")"))
    # Script replaces the old adjective ("Favoured — positive game
    # script"): that sentence appeared on every favourite's card while
    # the rate contained no such factor — a reason describing math that
    # was not being done.
    reasons += def_reasons + wx_reasons + script_reasons
    if depth < 1.0:
        reasons.append(f"Depth receiver: scoring rate ×{depth:.2f} — {float(xfp['xfp_share']):.0%} of the "
                       f"offense's expected points; over 2021-2025 receivers this far down the "
                       f"depth chart scored less than the model said")
    if pos == "RB":
        reasons.append("Running back: read on the measured back curve — over 2021-2025 the backs "
                       "the model called 45%+ scored 56% against 52% claimed; fitted on seasons it "
                       "was not tested on")
    if td_gamma:
        from .longshots import NFL_AVG_TEAM_POINTS as _avg_pts
        reasons.append(f"Team total: {pos or 'scorer'} touchdown chances follow the team's expected points more "
                       f"steeply than the base model ({implied:.1f} against a {_avg_pts:.1f} average) — "
                       f"measured on 2021+ seasons it was not fitted on" if td_gamma > 0 else
                       f"Team total: {pos or 'scorer'} touchdown chances follow the team's expected points less "
                       f"steeply than the base model — measured on 2021+ seasons it was not fitted on")
    if pos == "QB":
        reasons.append(f"Quarterback: scoring rate ×{QB_TD_RATE_SCALE:.2f} — over 2021-2025 the model "
                       f"under-called quarterbacks' touchdowns (25% claimed, 34% scored among the "
                       f"rushers); measured on seasons it was not fitted on")

    caveats = []
    if not rz.measured:
        caveats.append("Red-zone usage inferred from overall opportunity share "
                       "(play-by-play not ingested) — the biggest source of error here")
    if samples < TD_THIN_GAMES:
        caveats.append(f"Thin touchdown history ({samples} games) — position baseline used")
    # A STARTER'S FIRST GAME BACK after missing two or more of the club's games hurt (engine/firstback, step AJK):
    # about a fifth fewer touchdowns than an ordinary game, 2017-2026, too noisy to price, so said and not priced.
    from .firstback import td_note as _back_note
    back_note = _back_note(prop, game)
    if back_note:
        caveats.append(back_note)

    card = None
    if opponent.defense.ratings:
        from . import defensevs as DV
        card = DV.effect(opponent.defense.team, opponent.defense.ratings, pos, "anytime_td")[2]
    # His starting quarterback out: shown on the touchdown row, never priced
    # (touchdowns behind a new quarterback measured as noise — engine/qbfit).
    from .qbchange import effect as _qb_effect
    from .teammates import effect as _mate_effect
    qb_card = _qb_effect(prop, game)[2]
    # A teammate out, on the touchdown row: SHOWN, not priced — touchdowns
    # behind an absence measured bigger than yards and too noisy to clear
    # the bar (engine/matefit; RB above_new ×1.74 ± .40).
    mate_card = _mate_effect(prop, game)[2]
    if mate_card:
        mate_card = {**mate_card, "applied": 1.0,
                     "note": "Shown for you. Touchdowns behind an absence measured too noisy to price"}
    return prob, {
        "matchup_card": card,
        "qb_card": qb_card,
        "mate_card": mate_card,
        "reasons": reasons, "caveats": caveats,
        "opportunities": rz.opportunities,
        # THIS WEEK'S red-zone chances (RedZoneUsage.expected_this_week),
        # beside the measured average, for the card and the scenarios.
        # `opportunities` stays the measured figure the value board's
        # grade has always read.
        "rz_expected": round(rz_now, 2),
        "rz_before": round(rz.opportunities, 2),
        # His real share of his team's carries and targets inside the 20 over
        # the same games (nflusage.red_zone_usage), for the report's counts.
        "rz_share": round(shown.rz_touch_share, 3) if shown.measured and shown.rz_touch_share else None,
        "rz_then_implied": rz.team_implied,
        "goal_line": shown.goal_line(),
        "goal_line_text": gl_text,
        "primary_reason": reasons[0] if not def_reasons else def_reasons[0],
        "data_quality": 0.85 if not rz.measured else 1.0,
        "implied_total": implied,
    }


#: The watchlist's own price sanity: shorter than -400 the book is
#: calling it near-certain and there is nothing left to say about it;
#: past +1500 the quote is stale or mis-lined (nobody is 15/1 to score
#: whom a book bothered to price). Deliberately WIDER than NFL_TD_ODDS
#: on the juiced side — that is the whole point of the list.
TD_WATCH_ODDS = (-400, 1500)

#: How many most-likely scorers ride below the value picks.
TD_WATCH_LIMIT = 5


def prop_depth(prop) -> dict:
    """The four page fields a scorer row carries, off its own `Prop`.

    `logs`, `form`, `all_lines` and `recent_values` — the keys
    `pipeline._rec_to_dict` publishes for an ordinary prop, spelled the
    same way, because the prop page is one page and must not need a
    second shape to read.

    Shared by the watch list and the value picks. It was written on the
    watch alone first, which left the value picks with an empty page and
    no door at all — `propOpenable` needs three games before it will open
    a card, so a pick with no log fell through `likelyDoor` to the PLAYER
    page. Ethan, 2026-09-10: "it pulls up the search page with the player
    on there." One helper so the two lists cannot drift apart again.

    `logs` carries no wind or park keys — `pipeline._log_wind` adds those
    and importing it here would close a cycle (pipeline imports this
    module). `propLogRows` reads weather defensively and prints none,
    which is right for a market that never showed it.
    """
    logs = list(getattr(prop, "logs", None) or ())
    vals = [g.value for g in logs]
    return {
        "logs": [{"week": g.week, "opponent": g.opponent,
                  "value": g.value, "home": g.home} for g in logs],
        "form": scorer_form(vals),
        "all_lines": [
            {"book": ln.book, "line": ln.line,
             "over_odds": ln.over_odds, "under_odds": ln.under_odds}
            for ln in (getattr(prop, "lines", None) or ())],
        # TDs per game, most recent first — the spark at line 0.5.
        "recent_values": vals[:12],
    }


def partner_row(c: dict) -> dict | None:
    """What a scorer row keeps of its backfield partner read (engine/tdpartner): {"partner", "games" (the games
    both played that the chance is read over), "missed", "window"}; None without one."""
    pb = (c or {}).get("partner_back") or None
    if not pb:
        return None
    if pb.get("kind") == "out":
        # The back ahead out a while (engine/tdpartner.stepped_up): the measured carries lift, and the games.
        return {"kind": "out", "partner": pb.get("partner"), "lift": round(float(pb.get("lift") or 1.0), 3),
                "with": pb.get("with"), "window": pb.get("window")}
    return {"partner": pb.get("partner"), "games": len(pb.get("shared") or []), "missed": pb.get("missed"),
            "window": pb.get("window")}


def td_watchlist(candidates: list[dict], limit: int = TD_WATCH_LIMIT
                 ) -> list[dict]:
    """The week's most likely scorers, ranked by model probability —
    REGARDLESS of the value window.

    Ethan, 2026-08-26: "there is players more guaranteed to get
    touchdowns with lines at -200 and shit but if those players are
    gonna get a touchdown in that specific game no matter what their
    line is, we should be showing it" — his example a bell-cow back at
    -260 whose game script screams goal-line volume. He is right, and
    the fix is NOT loosening the value bar: a -260 the model has at 74%
    is a fair price, not an edge, and journaling it as a pick would be
    betting juice for the thrill. It is the same split the MLB board
    already carries (hr_watchlist): the VALUE list answers "what is
    mispriced", this list answers "who is most likely", and each says
    which it is. Price and EV are shown honestly, so a likely scorer at
    a fair or losing price reads as exactly that — insight, never a
    journaled bet.
    """
    from .odds import american_to_decimal, american_to_prob
    from .longshots import calibrated_prob
    rows: list[dict] = []
    for c in candidates:
        odds = c.get("odds")
        try:
            odds = int(odds)
        except (TypeError, ValueError):
            continue
        if not odds or not in_odds_window(odds, TD_WATCH_ODDS):
            continue
        if (c.get("book") or "").lower() == "proxy":
            continue
        prop, game, opp = c["prop"], c["game"], c["opponent"]
        # THE OWN-PLAYER HOLD, which this list never applied. The value
        # picks go through `rules.apply_rules` and a Questionable /
        # Doubtful / Out listing holds them; the watch was built straight
        # from the prop menu, so a ruled-out back could be the week's
        # "most likely scorer" with a live price beside him. The status
        # rides on the row and `likely.admissible` refuses it, the same
        # gate the prop board answers to.
        from .injuries import player_injury_status
        status = player_injury_status(prop, getattr(game, "injuries", None) or [])
        raw_prob, info = td_probability(c.get("chance_prop") or prop, game, opp,
                                        c.get("opportunity_share", 0.15),
                                        c.get("red_zone"), c.get("xfp"), shown_red_zone=c.get("red_zone_shown"))
        if c.get("partner_back"):
            # The backfield partner back (engine/tdpartner): said first, as the reason the number moved.
            info["reasons"] = [c["partner_back"]["reason"], *(info.get("reasons") or [])]
        # The SAME tempering + market shrink the value picks get — the
        # MLB watchlist once used raw probabilities and inflated EV past
        # the broken-price guard, silently emptying itself.
        # The same measured hold the value picks get. Pricing the two
        # lists against different books is how they start disagreeing
        # about the same player.
        prob, implied = calibrated_prob("nfl", ANYTIME_TD, raw_prob, odds,
                                        c.get("under_odds"),
                                        hold_override=c.get("hold"))
        from .longshots import vig_of
        vig, vig_source, vig_listed = vig_of(c.get("hold"), "nfl", ANYTIME_TD,
                                             c.get("under_odds"))
        if prob * american_to_decimal(odds) - 1.0 > 0.60:
            continue                   # a broken price, not an edge
        rows.append({
            "player": prop.player, "team": prop.team,
            "opponent": prop.opponent, "book": c.get("book", ""),
            "odds": odds,
            # WHAT BET THIS IS, which the row never said. A watchlist
            # row carried a player, a price and a probability and no
            # market, side or line at all — so `propId`
            # (player|market|side|line) could not build an id for it,
            # `findProp` could not find it, and every surface that
            # resolves a row by its bet fell through to a player-page
            # fallback. Ethan hit it as the Most Likely touchdown
            # scorers opening the search page, twice, after two fixes
            # aimed at the wrong fields.
            #
            # Stamped to match the VALUE PICK's own row (`_rec_to_dict`
            # reads `rec.side`/`rec.line`), so a player who is on both
            # lists has ONE id rather than two descriptions of one bet.
            # OVER 0.5 is also how the journal writes it and how
            # `settle_from_history` grades it — and it is now written in
            # ONE place, `longshots.YES_SIDE`, because three watch
            # builders were each spelling it separately.
            "market": ANYTIME_TD,
            "market_label": MARKET_LABELS.get(ANYTIME_TD, "Anytime TD"),
            "side": YES_SIDE, "line": YES_LINE,
            "model_prob": round(prob, 4),
            "implied_prob": round(implied, 4),
            "book_prob": round(american_to_prob(odds), 4),
            # THE SCENARIO'S TWO NUMBERS (engine/tdscenarios): the points
            # the lines expect from his team, and the red-zone chances the
            # model expects him to get.
            "implied_total": info.get("implied_total"),
            "rz_chances": info.get("rz_expected"),
            "rz_before": info.get("rz_before"),
            "rz_then_implied": info.get("rz_then_implied"),
            "rz_share": info.get("rz_share"),
            "goal_line": info.get("goal_line"),
            "goal_line_text": info.get("goal_line_text") or "",
            "vig": round(vig, 4), "vig_source": vig_source,
            "vig_listed": vig_listed,
            "ev_per_unit": round(prob * american_to_decimal(odds) - 1.0, 4),
            "primary_reason": info["primary_reason"],
            "matchup_card": info.get("matchup_card"),
            "qb_card": info.get("qb_card"),
            "mate_card": info.get("mate_card"),
            "partner_back": partner_row(c),
            # THE WHOLE CHAIN, not one line of it. This list answers "who
            # is most likely to score", which is the question the model is
            # measurably GOOD at — it ranks a scorer above a non-scorer
            # 72% of the time over 22,099 graded player-weeks, stable
            # across five seasons — while the edge it claims against the
            # market tests as noise. So this is the honest product, and
            # shipping it with a single sentence of reasoning while the
            # value picks carried the full chain had it exactly backwards.
            "reasons": info["reasons"],
            # THE FOUR SECTIONS THE PROP PAGE COULD NOT DRAW. Ethan,
            # 2026-09-10, once the touchdown rows finally opened their
            # page: "it's not showing the last five games. or the shop
            # the price. for the form or how the line is moving today."
            # Every one was a missing FIELD rather than a broken
            # renderer — see `prop_depth`, which the value picks now
            # read too.
            **prop_depth(prop),
            "caveats": (list(info["caveats"]) + (
                [f"{prop.player} listed {status} — hold until inactives "
                 f"confirm status"] if status else [])),
            "injury_status": status,
            "game_date": getattr(game, "date", ""),
            "kickoff": getattr(game, "kickoff", ""),
            "headshot": getattr(prop, "headshot", "") or "",
        })
    rows.sort(key=lambda r: -r["model_prob"])
    return rows[:limit] if limit else rows


#: How many of the value board's nearest misses the census names.
CENSUS_NEAREST = 10


def value_board_census(candidates: list, graded: list, picked: list, outside: int) -> dict:
    """WHY THE VALUE BOARD IS THE SIZE IT IS — per scorer. It sat empty all
    of 2026-09-25 with no record of which bar turned each man away
    (Ethan: "I only see minus 100 and minus 200 bets"). Counts by refusal,
    and the CENSUS_NEAREST refused scorers with the most EV, each with the
    numbers the bar read: his calibrated chance, the price's implied
    chance, the edge after the market shrink, the EV and the grade."""
    took = {(p.player, p.team) for p in picked}
    why: dict = {}
    rows = []
    for p in graded:
        if (p.player, p.team) in took:
            continue
        far = any("too large to trust" in str(c) for c in (p.caveats or []))
        reason = ("model too far from the price" if far
                  else "no edge after the market shrink" if p.ev_per_unit <= 0
                  else "under the grade bar" if p.grade == "Pass"
                  else "concentration cap")
        why[reason] = why.get(reason, 0) + 1
        rows.append({"player": p.player, "team": p.team, "odds": p.odds, "book": p.book,
                     "model_prob": round(float(p.model_prob), 4),
                     "book_prob": round(float(p.book_prob), 4),
                     "edge": round(float(p.edge), 4), "ev": round(float(p.ev_per_unit), 4),
                     "grade": p.grade, "why": reason})
    rows.sort(key=lambda r: -r["ev"])
    if outside:
        why["outside the odds window"] = outside
    return {"priced": len(candidates), "graded": len(graded), "picked": len(picked),
            "refused": why, "nearest": rows[:CENSUS_NEAREST]}


def build_td_longshots(candidates: list[dict], limit: int = 6,
                       per_game: int = 2,
                       require_edge: bool = True,
                       census: dict | None = None) -> list[LongShot]:
    """Rank anytime-touchdown picks.

    ``candidates`` = ``[{prop, game, opponent, opportunity_share, odds, book,
    under_odds?, red_zone?}]``. Applies the strategy's odds window and the
    1–2-per-game concentration cap. ``require_edge=False`` returns the
    ranked pool with the Pass rows still in it — what a caller that wants
    the reasoning on every priced man (a watch row, a test) asks for.
    ``census`` is filled with `value_board_census` when given.
    """
    picks: list[LongShot] = []
    outside = 0
    for c in candidates:
        odds = int(c["odds"])
        if not in_odds_window(odds, NFL_TD_ODDS):
            outside += 1
            continue
        prop, game, opp = c["prop"], c["game"], c["opponent"]
        prob, info = td_probability(c.get("chance_prop") or prop, game, opp,
                                    c.get("opportunity_share", 0.15),
                                    c.get("red_zone"), c.get("xfp"), shown_red_zone=c.get("red_zone_shown"))
        if c.get("partner_back"):
            info["reasons"] = [c["partner_back"]["reason"], *(info.get("reasons") or [])]
        pick = build_pick(
            player=prop.player, team=prop.team, opponent=prop.opponent,
            market=ANYTIME_TD, label=MARKET_LABELS[ANYTIME_TD],
            book=c.get("book", ""), odds=odds, model_prob=prob,
            under_odds=c.get("under_odds"),
            opportunities=info["opportunities"], opp_target=2.0,
            primary_reason=info["primary_reason"], reasons=info["reasons"],
            caveats=info["caveats"], sport="nfl", data_quality=info["data_quality"],
            # The same photo the prop board shows for this player. Read off
            # the prop with getattr rather than attribute access: a Prop
            # built by an older path (or a test fixture) has no headshot,
            # and a long-shot board is not worth crashing over a picture.
            headshot=getattr(prop, "headshot", "") or "",
            hold_override=c.get("hold"),
        )
        if pick:
            pick.matchup_card = info.get("matchup_card")
            pick.qb_card = info.get("qb_card")
            pick.mate_card = info.get("mate_card")
            pick.partner_back = partner_row(c)
            pick.game_date = getattr(game, "date", "")
            pick.game_kickoff = getattr(game, "kickoff", "")
            # THE PAGE, on the value picks too. `build_pick` prices; it
            # has never seen a game log, and `LongShot` carried none — so
            # a scorer the board actually RECOMMENDS had no chart, no
            # form, no shop strip, and (because `propOpenable` wants
            # three games before it opens a card) no door: the Most
            # Likely row for him fell through to the search page. The
            # watch rows were given this on 2026-09-10 and the picks were
            # not, which is the same defect one list over.
            for k, v in prop_depth(prop).items():
                setattr(pick, k, v)
            pick.live = bool(getattr(game, "live", None) and game.live.state == "live")
            snap = c.get("snap_share")
            if snap is not None:
                pick.reasons.append(
                    f"On the field for {snap:.0%} of offensive snaps "
                    f"(measured, recent weeks)")
            picks.append(pick)

    chosen = select(picks, per_key_cap=per_game,
                    key=lambda p: tuple(sorted((p.team, p.opponent))), limit=limit,
                    require_edge=require_edge)
    if census is not None:
        census["value_board"] = value_board_census(candidates, picks, chosen, outside)
    return chosen
