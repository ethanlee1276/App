"""Matchup analyzer.

Compares the prop's player against the specific defensive strength he'll face
and against game script (spread/total). Produces a multiplier and reasons.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import (
    DefenseProfile, Prop, Game,
    PASS_YDS, RUSH_YDS, REC_YDS, RECEPTIONS,
)
from .statmath import clamp


# Game-script tilt from the spread, per point rather than a cliff: a
# 7-point underdog was projected to trail and throw (+2.8% pass volume) and
# to shelve the run (-4.2%), a touchdown favourite the other way. Neither is
# applied any more; what a big spread really does is engine/gamescript's note.
#: Game script from the spread, per point.
#:
#: The RUSH side failed its measurement first (the note in
#: `evaluate_matchup`). The PASS side passed one, once: receptions against
#: a player's own prior form climbed from 0.979 for a big favourite to
#: 1.027 for a big underdog.
#:
#: MEASURED AGAIN 2026-10-12 AND RETIRED (`qbscriptfit.py`), on the base
#: the board has now: his form, from week 4 pulled toward his own last
#: season (engine/carry.SEASON_PRIOR_GAMES), times the measured defence
#: step (engine/defensevs — what this opponent allows, which already
#: carries the script: a strong offence's opponents trail and throw).
#: On that base the spread has nothing left to add. Squared error cut by
#: dropping the tilt, each season scored on its own:
#:
#:                  2022   2023   2024   2025 |  2017   2018   2019   2020   2021
#:   QB pass_yds   +1.57  +0.59  +1.34  +1.34 | +0.54  +0.71  +1.98  +1.25  +0.63
#:   receptions    +0.19  +0.13  +0.02  +0.14 | +0.66  +0.03  +0.17  +0.70  +0.29
#:   rec_yds       +0.08  +0.21  +0.04  +0.12 | +0.48  −0.11  +0.24  +0.64  +0.20
#:
#: The rule, set before the run: the tilt stays unless dropping it
#: improves every season 2022-2025, and the five older seasons, never
#: looked at, must not disagree in three or more.
#:
#: THE QUARTERBACK'S SIDE, asked the same day (Ethan's Bills @ Rams
#: reports: "the market's extra attempts come from Buffalo being an
#: underdog"). His attempts and completions × (1 + b × spread), b fitted
#: on three seasons and scored on the fourth. Attempts got worse in 2023
#: and 2025. Completions passed 2022-2025 at b = −0.002 — a big underdog
#: completes FEWER — then failed 2018 among the unseen seasons. An
#: underdog quarterback does not throw for more than his form, his last
#: season and the defence already say. Nothing is applied.
#:
#: SCRIPT_COEF_PASS and SCRIPT_COEF_RUSH are kept so the measurement has
#: something to name (engine/cfb/defensefit replays them), and putting a
#: market back in SCRIPT_MARKETS is a one-line change if a season
#: disagrees.
SCRIPT_COEF_PASS = 0.004
SCRIPT_COEF_RUSH = 0.006
SCRIPT_CLAMP = (0.95, 1.05)
#: The markets the spread tilt reaches. None since 2026-10-12, above.
SCRIPT_MARKETS: frozenset = frozenset()

#: The league's mean game total over the five ingested seasons — the
#: point at which the pace term does nothing.
TOTAL_BASELINE = 44.6

#: Per point of total, per market. Only rush_yds is applied: it is the
#: one market whose buckets fall at EVERY step rather than only at the
#: ends. See the long note in `evaluate_matchup` for why pass_yds is
#: measured here and deliberately left at zero.
TOTAL_COEF = {RUSH_YDS: -0.0098}

#: Bounded like the script term. At the measured slope this binds only
#: past a total of about 50, which is where the sample thins anyway.
TOTAL_CLAMP = (0.95, 1.05)


@dataclass
class MatchupEffect:
    multiplier: float
    reasons: list[str] = field(default_factory=list)
    #: What goes under the pick: the defence, what it gives up to this
    #: position and where that ranks, and what the model did with it
    #: (engine/defensevs.matchup_card). None where nothing was measured.
    card: dict | None = None


#: How much of a defence's own yards-allowed rating actually reaches an
#: individual player.
#:
#: `DefenseProfile` stores "yards allowed versus league average", and
#: this module used to apply it whole: a defence giving up 20% more
#: rushing multiplied the projection by 1.20. But a defence is not a
#: dial on one player. Part of its rating is the schedule it has faced,
#: part is game script, part is noise on a handful of games — and only
#: the remainder is a real effect on the back lining up against it.
#:
#: Measured by regressing a player's production against his own prior
#: form on that defence's walk-forward rating, five seasons:
#:
#:     rush_yds    n= 9,387   slope 0.48
#:     receptions  n=13,196   slope 0.30
#:     rec_yds     n=16,803   slope 0.24
#:     pass_yds    n= 2,035   slope -0.06
#:
#: The slope IS the coefficient that minimises squared error, so
#: applying the raw rating is using 1.0 where the data says 0.24 to
#: 0.48. A defence rated 20% generous moves a runner 10%, a receiver 5%.
#:
#: pass_yds gets nothing. Its slope is negative and smaller than its own
#: standard error, so the honest reading is that a defence's passing
#: rating does not predict an individual quarterback's yardage — his own
#: team's pass rate and the game script drive it, and a good defence
#: forcing an opponent to throw cuts the other way.
DEFENSE_TRANSFER = {
    RUSH_YDS: 0.48,
    RECEPTIONS: 0.30,
    REC_YDS: 0.24,
    PASS_YDS: 0.0,
}

#: For a market with no measurement of its own — the middle of the three
#: that have one, rather than the most generous.
DEFENSE_TRANSFER_DEFAULT = 0.30


def _defense_factor(defense: DefenseProfile, prop: Prop) -> tuple[float, str]:
    """Pick the relevant 'vs position' multiplier for this prop."""
    if prop.market == PASS_YDS:
        return defense.vs_qb, "pass defense"
    if prop.market == RUSH_YDS:
        rank = defense.rush_rank
        note = f"ranked {rank}{_ord(rank)} vs the run"
        return defense.vs_rb_rush, note
    if prop.market in {REC_YDS, RECEPTIONS}:
        role = prop.usage_role
        if role in {"wr1"}:
            return defense.vs_wr1, "vs WR1"
        if role in {"wr2"}:
            return defense.vs_wr2, "vs WR2"
        if role in {"slot"}:
            return defense.vs_slot, "vs slot receivers"
        if role in {"te"}:
            return defense.vs_te, "vs tight ends"
        # A third receiver by volume (sources/nflverse.role_for, since
        # 2026-09-23 — every receiver used to be "wr1"). Box scores carry
        # no alignment, so it reads the same receiver rating as the others.
        if role.startswith("wr") or prop.position == "WR":
            return defense.vs_wr2, "vs receivers"
        return defense.vs_rb_recv, "vs pass-catching backs"
    return 1.0, ""


def _ord(n: int) -> str:
    if 11 <= n % 100 <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def evaluate_matchup(prop: Prop, defense: DefenseProfile, game: Game,
                     measured_context: bool = False, sport: str = "nfl") -> MatchupEffect:
    """``measured_context`` says the caller is ALSO pricing engine.teamcontext
    (NFL Phase 2). Two of the adjustments below are hand-tuned stand-ins for
    exactly what that layer measures — the spread-derived game script
    approximates the team's pass rate, and the total-derived play bump
    approximates its pace — so running both stacks a measurement on top of a
    guess at the same effect. When the measured version is present these
    stand down; the DEFENSIVE factor always stays, because nothing in
    teamcontext prices the opponent."""
    mult = 1.0
    reasons: list[str] = []
    card = None

    if defense.ratings:
        # Ethan, 2026-09-23: top and bottom defences against each position
        # were winning them bets. The measured version of that, card and all
        # (engine/defensevs.effect; defensefit.py for the numbers).
        from . import defensevs as DV
        factor, reason, card = DV.effect(defense.team, defense.ratings, prop.position, prop.market,
                                         sport=sport, label=getattr(defense, "label", ""))
        # THE DEFENCES BEHIND HIS NUMBERS (engine/defensevs.schedule, steps ALC and ALD): his form already played
        # against his games' defences, so the matchup reads tonight's against theirs, not the league's. Only where
        # tonight's defence is rated, as measured.
        sched = ((getattr(prop, "aux", None) or {}).get("schedule") or {}) if sport in ("nfl", "cfb") else {}
        stat = DV.model_stat(prop.position, prop.market, sport) if sched else None
        sched_note = ""
        if stat and (defense.ratings or {}).get(stat) and float(sched.get("mult") or 1.0) != 1.0:
            lo, hi = DV.FACTOR_BOUNDS.get(sport, DV.FACTOR_BOUNDS["nfl"])
            before = factor
            factor = DV._clamp(factor / float(sched["mult"]), lo, hi)
            if card and card.get("model"):
                card["model"]["applied"] = round(factor, 3)
                card["model"]["schedule"] = dict(sched)
            if abs(factor / before - 1.0) >= 0.005:
                rating = float(sched["rating"])
                sched_note = (f"His {sched['games']} games this season came against defences that allow "
                              f"{abs(rating - 1) * 100:.0f}% {'more' if rating > 1 else 'fewer'} "
                              f"{DV.STATS[stat][2]} than average, so tonight's matchup reads against them "
                              f"({(factor / before - 1) * 100:+.0f}% on it; measured)")
        mult *= factor
        if reason:
            reasons.append(reason)
        if sched_note:
            reasons.append(sched_note)
    else:
        # No per-game ratings (a hand-built slate, college): the old
        # yards-allowed numbers at the old measured transfer.
        factor, note = _defense_factor(defense, prop)
        # Shrunk to the share that actually transfers before the clamp sees
        # it — see DEFENSE_TRANSFER. The clamp stays where it was and now
        # almost never binds, which is the point: it was catching an
        # over-applied factor rather than bounding a reasonable one.
        transfer = DEFENSE_TRANSFER.get(prop.market, DEFENSE_TRANSFER_DEFAULT)
        factor = 1.0 + transfer * (factor - 1.0)
        factor = clamp(factor, 0.80, 1.25)
        mult *= factor
        if factor >= 1.06:
            reasons.append(f"Favorable defensive matchup — opponent {note} ({factor - 1:+.0%} vs avg)")
        elif factor <= 0.94:
            reasons.append(f"Tough defensive matchup — opponent {note} ({factor - 1:+.0%} vs avg)")

    # Game script from the spread: measured, and applied to nothing (below).
    is_home = prop.team == game.home
    team_spread = game.spread if is_home else -game.spread   # negative = favored

    if measured_context:
        # PROE and pace are being priced for real; stop guessing at them.
        return MatchupEffect(multiplier=mult, reasons=reasons, card=card)
    if sport == "cfb":
        # THE SCRIPT AND TOTAL RULES BELOW WERE FITTED ON THE NFL, and
        # college ran them since the college board first priced props.
        # Measured on college 2022-2025 (engine/cfb/defensefit, each
        # season held out) they made the numbers WORSE: passing yards
        # −1.13% of squared error removed (worse in all four seasons),
        # WR yards −0.45% and catches −0.42% (all four), TE yards −0.56%
        # and catches −0.80%. College totals sit near 53 against the
        # NFL's 44.6 baseline, so the total rule was a flat ×0.95 on
        # nearly every college rushing line. A college-fitted script term
        # adds nothing on the same rows (passing +0.36%, mixed; WR yards
        # −0.02%). The one place the rule looked helpful — quarterback
        # rushing, +0.83% — is a flat ×0.95, and a flat level beats it
        # (college production runs 7-9% under season-to-date form in
        # every market): that is a calibration question, not the total.
        #
        # LEFT OPEN 2026-12-29: A COLLEGE BACK'S RUSHING IS NOT THE NFL'S.
        # On 11,591 back-games of 2021-2025, his form and the defence
        # counted, the spread still adds +0.65% ±0.09 a point up to ten
        # points, and a slope fitted on the other seasons made every one
        # of the five better (squared error +0.27%): backs of underdogs of
        # 14 and more came in 12% under, favourites' of 6.5 and more 5%
        # over. Carries say half as much (+0.25% ±0.06). To be built behind
        # a switch and read on the board's own numbers before a college
        # season uses it (docs/NEXT.md).
        return MatchupEffect(multiplier=mult, reasons=reasons, card=card)

    if prop.market == RUSH_YDS:
        # MEASURED AND NOT APPLIED. The idea is sound football — a
        # favourite leads late and runs the clock — but five seasons do
        # not show it. Production against the player's own prior form,
        # bucketed by his team's spread, reads 1.103, 1.219, 1.184,
        # 1.104, 1.167, 1.340 from big favourite to big underdog: the
        # ends differ by 21% and nothing in between agrees, and the ends
        # are the thinnest buckets. An end-to-end number on a series that
        # doubles back is not an effect size, and this one pointed the
        # opposite way to the rule anyway — the big UNDERDOGS ran for
        # most.
        #
        # MEASURED AGAIN 2026-12-29, the series above being an average of
        # ratios, which a back's thin weeks pull anywhere. On 6,731
        # back-games of 2015-2026, sums over sums: against his form alone
        # a big favourite's back gains +6% and a big underdog's −5%; with
        # the defence he meets counted as well, what the spread still adds
        # is +0.07% ±0.13 a point, and a slope fitted on the other seasons
        # makes a season worse (−0.03% of squared error, better in 4 of
        # 12). A side the books favour by a touchdown meets a defence that
        # has been run on: the defence step already says it.
        #
        # SCRIPT_COEF_RUSH is kept so the measurement has something to
        # name, and so re-enabling it is a one-line change if a season
        # with cleaner data disagrees.
        script = 1.0
    elif prop.market in SCRIPT_MARKETS:
        # Empty since 2026-10-12: the pass side measured and retired too
        # (the note on SCRIPT_COEF_PASS).
        script = clamp(1.0 + SCRIPT_COEF_PASS * team_spread, *SCRIPT_CLAMP)
    else:
        script = 1.0
    mult *= script
    if abs(script - 1.0) >= 0.02:
        role = "underdog" if team_spread > 0 else "favorite"
        vol = "run volume" if prop.market == RUSH_YDS else "pass volume"
        reasons.append(
            f"Game script: {abs(team_spread):.1f}-pt {role} — projected "
            f"{'trailing' if team_spread > 0 else 'leading'} script leans "
            f"{vol} {'up' if script > 1.0 else 'down'} (×{script:.2f})")

    # THE GAME TOTAL, AND IT DOES NOT MEAN WHAT THIS ASSUMED.
    #
    # The rule here was "high total => more plays, more production for
    # everyone": +3% at 48 and above, -3% at 39 and below, every market.
    # Regressed against five seasons of production versus a player's own
    # prior form, no market has a positive relationship with the total:
    #
    #     rush_yds    -0.0098 per point   t=-1.8    buckets fall every step
    #     pass_yds    -0.0224 per point   t=-2.5    n=2,035
    #     rec_yds     -0.0052 per point   t=-1.5    buckets wander
    #     receptions  +0.0015 per point   t=+1.0    buckets wander
    #
    # A high total is not primarily more plays. It is two offences
    # expected to score efficiently, and often a wide spread with a
    # leader shortening the game. The old bump had the sign backwards
    # for rushing and applied a boost to three markets that show none.
    #
    # Applied only where the bucket series is MONOTONE, which is rush_yds
    # alone. pass_yds carries the larger t but its buckets wander, its
    # sample is a fifth the size, and four markets were tested — a t of
    # 2.5 is not a finding at that width, and a counter-intuitive sign is
    # exactly where a marginal number should be trusted least.
    coef = TOTAL_COEF.get(prop.market, 0.0)
    # MEASURED, NOT TRUTHY. `Game.total` defaults to 44.0 and
    # TOTAL_BASELINE is 44.6, so an unposted game did not fall through
    # neutral — it applied a silent x1.006 to every rushing projection,
    # under the 2% bar that would have printed a reason admitting it.
    if coef and getattr(game, "total_is_posted", False):
        pace = clamp(1.0 + coef * (game.total - TOTAL_BASELINE), *TOTAL_CLAMP)
        mult *= pace
        if abs(pace - 1.0) >= 0.02:
            reasons.append(
                f"Game total {game.total:.0f} — measured, a higher total "
                f"means FEWER rushing yards, not more (×{pace:.2f})")

    return MatchupEffect(multiplier=mult, reasons=reasons, card=card)
