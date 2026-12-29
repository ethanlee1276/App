"""Projection assembly.

Combines the base form mean with the multiplicative adjustments from the
matchup, weather and injury modules to produce a final projected mean and a
standard deviation for the prop's market. Every contributing factor is kept so
the explanation and the UI can show the full chain of reasoning.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Prop, Game, Team, PASS_INT, PASS_ATT, SportsbookLine
from . import chain
from .form import compute_form, FormResult, WINDOW_WEIGHTS
from .weather import evaluate_weather, WeatherEffect
from .injuries import evaluate_injuries, InjuryEffect
from .matchup import evaluate_matchup, MatchupEffect
from .statmath import clamp

# Realistic game-to-game variance floors, expressed as a coefficient of
# variation (std / mean) per market. Player game logs are often too smooth to
# capture true prop variance, so we never let the estimated std fall below
# these market-typical levels — this is what keeps hit probabilities honest.
#: Coefficient-of-variation floor under the projection's own spread, per
#: market: `std = max(form std, CV x mean)`.
#:
#: MEASURED, AND THE FLOOR IS NOT THE PROBLEM — `engine.yardagefit`,
#: 2026-08-30. Two things came out of walking 9,177 rushing and 16,557
#: receiving player-weeks forward with the shipped blend.
#:
#: First, this floor almost never binds: `form.std` is above it in every
#: projection band of both markets, so the number below is close to
#: decorative. Raising it would be the obvious fix and the wrong one.
#:
#: Second, and this is what actually shuts those two markets: the FAMILY
#: is wrong. `statmath.prob_over` is a normal, and rushing yards are a
#: spike at zero with a long right tail — 29.0% of outcomes are exactly
#: zero (21.2% receiving, 12.4% receptions, 2.3% passing). The normal's
#: negative tail stands in for that spike and misses in both directions:
#:
#:     projection    P(zero)   normal's mass below zero
#:       1-8          61.9%          36.0%
#:      15-30         11.9%          18.4%
#:      30-50          3.5%           9.1%
#:      50-75          0.9%           3.8%
#:
#: Mass wrongly placed below zero comes straight off the over, by an
#: amount that changes sign across the board — which is what an AUC of
#: 0.47 looks like from the inside, and why the fitted temperature for
#: these markets ran to the edge of its grid. A monotone squeeze cannot
#: move mass from one end of a distribution to the other.
#:
#: `engine.yardagefit` has the replacement measured, and it is
#: deliberately NOT wired in here — ASKED AND ANSWERED, 2026-08-30.
#: Against real closing prices, walked forward and split by week, the
#: replacement halves the calibration miss in both markets big enough to
#: score (rec_yds 0.1137 -> 0.0709, receptions 0.0610 -> 0.0285) and does
#: not make money the normal was not already making (-6.9% -> -7.9% and
#: +4.5% -> +4.2% ROI). It is a better PROBABILITY and not a better
#: BOARD, and at 300-360 flat stakes the ROI column cannot separate them
#: anyway — every one of those numbers carries about five points of
#: standard error.
#:
#: So the shape error described above is real and this constant is still
#: the wrong shape; what is NOT established is that fixing it changes a
#: single bet. Read the module docstring before reopening it.
CV_FLOOR = {
    "pass_yds": 0.16,
    "rush_yds": 0.42,
    "rec_yds": 0.48,
    "receptions": 0.34,
}

# Usage bridge: how many games of outcome logs it takes for observed form
# to carry as much weight as the measured volume role. At zero logs the
# measured role IS the baseline; by a full season, form outweighs it ~4:1.
# (The game-script tilt lives in engine.matchup, which already owned the
# spread and stands down when teamcontext measures pass rate for real.)
USAGE_PRIOR_GAMES = 4


@dataclass
class Projection:
    mean: float
    std: float
    form: FormResult
    matchup: MatchupEffect
    weather: WeatherEffect
    injury: InjuryEffect
    reasons: list[str] = field(default_factory=list)
    #: The arithmetic that produced `mean`, kept rather than discarded —
    #: base × a series of named multipliers. See engine/chain.py for why
    #: this is a checkable structure and not another sentence.
    chain: dict = field(default_factory=dict)


#: The bound on matchup × weather × injuries, per sport (see build_projection).
CAP_BOUNDS = {"nfl": (0.85, 1.18), "cfb": (0.70, 1.40)}

#: A HOME GAME'S PASSING AND RECEIVING YARDS (step AKT, 1 December 2026). The NFL number read no venue at all. On five
#: seasons (2022-2026) walked the way the live slate builds a prop, a quarterback at home passed for 7% more against
#: our number than on the road (every season, 4% to 11%), a receiver gained 4% more (four seasons of five), catches 3%
#: and rushing nothing steady. A step of home x f and road / f, f fitted on the other seasons, read closer in every
#: season at the board's line and a book-like line, on priced games and regulars, with the squared error closer,
#: at every size from a quarter to three quarters of the fitted step for passing yards and a quarter for receiving
#: yards. The league's home edge has shrunk (passing 10-11% in 2022-2023, 4-5% since), so the sizes are those fitted
#: on the three newest seasons: half the step for passing yards (x1.011) and a quarter for receiving yards (x1.004),
#: each closer in every season on every check above. Catches missed at the book-like line by a hair and rushing read
#: worse, so they read no venue. A neutral site reads none either. NFL_HOME_STEP=off undoes it.
HOME_STEP = {"pass_yds": 1.011, "rec_yds": 1.004}
HOME_STEP_ENV = "NFL_HOME_STEP"

#: COLLEGE'S VENUE (step AKU, 1 December 2026). College props read no venue either: the NFL-fitted script and total
#: rules were switched off for college (engine/matchup), and nothing else reads home or road. On 2023-2025 walked the
#: way the college board builds a prop (engine/cfb/props, its last twenty games, neutral sites and bowls left out), a
#: back at home ran for 10% more against our number than on the road (7% to 19% each season), and a quarterback at
#: home threw 6% FEWER passes (4% to 10%): the home side leads and runs, the road side trails and throws. With f fitted
#: on the other seasons, rushing yards at half the step (x1.026) and pass attempts at the whole step (x0.967 at home,
#: so x1.034 on the road) read closer in every season at the board's line and a book-like line, on priced games and
#: regulars, with the squared error closer. Receiving, catches, passing yards, completions and carries missed in a
#: season and read none. CFB_HOME_STEP=off undoes it.
HOME_STEP_CFB = {"rush_yds": 1.026, "pass_att": 0.967}
HOME_STEP_CFB_ENV = "CFB_HOME_STEP"

#: Each league's table and its switch.
_HOME_TABLES = {"nfl": (HOME_STEP, HOME_STEP_ENV), "cfb": (HOME_STEP_CFB, HOME_STEP_CFB_ENV)}

#: How the reason names a market (the NFL's two kept as they were written).
_HOME_WORDS = {"pass_att": "pass attempts"}


def home_step(market: str, game, team, sport: str = "nfl") -> tuple[float, str]:
    """``(multiplier, why)`` for tonight's venue (HOME_STEP, HOME_STEP_CFB): home x f, road / f, 1.0 at a neutral
    site, for a market not in the league's table, in a league with none, with the league's switch off, or for the
    walks' stand-in game ("HOME" against "AWAY", engine/logwalk), which has no venue."""
    import os
    table, env = _HOME_TABLES.get(str(sport or "").lower(), ({}, ""))
    f = table.get(market)
    if (not f or game is None or not team
            or os.environ.get(env, "on").strip().lower() in ("off", "0", "no", "false")):
        return 1.0, ""
    home, away = getattr(game, "home", None), getattr(game, "away", None)
    if getattr(game, "neutral_site", False) or home == "HOME":
        return 1.0, ""
    words = _HOME_WORDS.get(market, market.replace("_", " "))
    if team == home:
        return f, (f"At home: {words} run {'higher' if f > 1.0 else 'lower'} at home than on the road (measured) "
                   f"— ×{f:.3f}")
    if team == away:
        side = "lower away than at home" if f > 1.0 else "higher on the road than at home"
        return 1.0 / f, f"On the road: {words} run {side} (measured) — ×{1.0 / f:.3f}"
    return 1.0, ""


def build_projection(prop: Prop, game: Game, opponent_team: Team, model=None,
                     context: dict | None = None, sport: str = "nfl",
                     form_weights: dict | None = None,
                     player_mult: float | None = None,
                     usage: dict | None = None) -> Projection:
    """``context`` (NFL Phase 2) carries measured team tendency:
    ``{"profiles": {team: profile}, "league": {...}}`` from
    engine.teamcontext. Absent = the model prices exactly as before, which
    is what makes the whole layer A/B-testable against the backtest
    baseline instead of shipped on faith.

    ``sport`` keys the self-tuning stores. ``form_weights`` /
    ``player_mult`` are the fitters' explicit candidates and always beat
    the stores — a fitter must never read the store it is refitting
    (see engine/mlb/projection.py, the same contract).

    ``usage`` is this player's measured volume role for this market
    (engine.nflusage.volume_roles): recent opportunities per game and
    season per-opportunity efficiency. Live boards pass it; the backtest
    never does, so the fitted temperatures keep meaning what they meant
    and journalfit audits the live drift."""
    if form_weights is None:
        from .formfit import weights_for
        form_weights = weights_for(sport, prop.market)
    form = compute_form(prop.logs, prop.career_avg, prop.vs_opponent_avg,
                        weights=form_weights, prior=prop.form_prior,
                        prior_n=prop.form_prior_n, prior_games=prop.form_prior_games)

    matchup = evaluate_matchup(prop, opponent_team.defense, game,
                               # The read was measured ON TOP of the line's game script, so the script stays.
                               measured_context=bool(context) and context.get("mode") != "read", sport=sport)
    weather = evaluate_weather(game.weather, prop.position)
    injury = evaluate_injuries(prop, game.injuries)
    # WHO PLAYS AROUND HIM, measured (Ethan, 2026-09-23: "we also need our
    # model to adjust accordingly to all the data"): his starting
    # quarterback out (engine/qbchange) and a teammate at his position out
    # (engine/teammates). Its own step, OUTSIDE the hand-tuned cap below —
    # a back whose starter was just ruled out measured ×1.65, and a cap
    # built to stop guesses compounding would have thrown most of it away.
    from .qbchange import effect as _qb_effect
    from .teammates import effect as _mate_effect
    _qb_mult, _qb_why, injury.qb_card = _qb_effect(prop, game)

    def _form_mean(logs, career):
        """The form above, on other logs — the teammate-back step's ratio."""
        return compute_form(logs, career, prop.vs_opponent_avg, weights=form_weights,
                            prior=prop.form_prior, prior_n=prop.form_prior_n,
                            prior_games=prop.form_prior_games).mean
    _mate_mult, _mate_why, injury.mate_card = _mate_effect(prop, game, form_mean=_form_mean)
    # HIS OWN QUESTIONABLE TAG, measured (engine/playinghurt, step AJE): a receiver or back who plays through one
    # came in under his form in every season 2017-2026. Here, beside the other measured lineup steps.
    from .playinghurt import effect as _hurt_effect
    _hurt_mult, _hurt_why = _hurt_effect(prop, game, sport)
    # A STARTER'S FIRST GAME BACK after missing two or more of the club's games hurt, measured (engine/firstback,
    # step AJK): under form in a back's carries and a quarterback's passing, 2017-2026.
    from .firstback import effect as _back_effect
    _back_mult, _back_why = _back_effect(prop, game, sport, form=form.mean)
    # A PLAYOFF TEAM'S SECOND BACK, measured (engine/playoffbacks; QB_PLAYOFF_BACKS, off until the owner says).
    from .playoffbacks import effect as _second_effect
    _second_mult, _second_why = _second_effect(prop, sport)
    lineup_mult = _qb_mult * _mate_mult * _hurt_mult * _back_mult * _second_mult
    lineup_why = [w for w in (_qb_why, _mate_why, _hurt_why, _back_why, _second_why) if w]

    weather_mult = weather.multipliers.get(prop.market, 1.0)

    # Hand-tuned total multiplier, bounded so no single factor runs away with
    # the projection. Kept tight because sportsbook lines are efficient.
    #
    # WIDER FOR COLLEGE, 2026-09-23. College's matchup is MEASURED
    # (engine/cfb/defensefit) and college defences spread far wider than
    # the NFL's — the best pass defence gives up half what the worst does.
    # At ×0.85-×1.18 this bound bit on a quarter of college passing rows
    # and threw away most of what the rating measured: held-out 2025 +7.50%
    # of squared error removed unbounded, +5.35% under this cap; 2023
    # +1.75% against +0.89%. At ×0.70-×1.40 it keeps it (+7.43%, +1.63%),
    # and rushing is the same either way.
    #
    # WEATHER SITS OUTSIDE IT SINCE 2026-09-23, measured (engine/wxfit.py,
    # ten seasons) the way the lineup step is: the cap exists to stop
    # hand-tuned dials compounding, and it was clipping a measured 18 mph
    # cut on a receiver facing a good pass defence back to ×0.85.
    cap_lo, cap_hi = CAP_BOUNDS.get(sport, CAP_BOUNDS["nfl"])
    rule_mult = clamp(
        matchup.multiplier * injury.multiplier,
        cap_lo, cap_hi,
    ) * weather_mult

    # Measured team tendency — pace, pass rate, offensive efficiency. Kept
    # OUTSIDE rule_mult's clamp on purpose: that clamp exists to stop the
    # hand-tuned factors compounding, and this is a different kind of
    # input with its own bound. Folding it in would make a fast, pass-heavy
    # offence indistinguishable from a merely favourable matchup.
    ctx_mult, ctx_reasons = 1.0, []
    if context:
        from .teamcontext import context_multiplier, drift_multiplier
        team = prop.team
        if context.get("mode") == "drift":
            ctx_mult, ctx_reasons = drift_multiplier(
                (context.get("profiles") or {}).get(team),
                (context.get("baseline") or {}).get(team), prop.market)
        elif context.get("mode") == "read":
            from .teamcontext import read_multiplier
            ctx_mult, ctx_reasons = read_multiplier((context.get("reads") or {}).get(team), prop.market,
                                                    getattr(prop, "position", ""))
        else:
            ctx_mult, ctx_reasons = context_multiplier(
                (context.get("profiles") or {}).get(team),
                context.get("league") or {}, prop.market)

    reasons: list[str] = []

    # Usage bridge: blend the form mean against "recent volume × season
    # efficiency" by sample size — thin outcome logs lean on the measured
    # role, a full season of outcomes speaks for itself. Absent usage
    # (backtests, other sports, un-ingested players) leaves the baseline
    # exactly form.mean.
    mean_base = form.mean
    usage_why = ""
    # INTERCEPTIONS ARE A RATE, NOT A FORM BLEND (engine/passint,
    # 2026-10-05). His picks per attempt, shrunk toward the league's,
    # times the attempts THIS chain projects for him — the attempts
    # market walked through the same steps with its own stores — is the
    # base; the opponent's takeaway rate then reaches it through the
    # matchup step like every other defence on this board. A prop
    # without its attempts log prices as a plain count, as passing
    # touchdowns do.
    rate_base = None
    att_logs = (prop.aux or {}).get("pass_att") if prop.market == PASS_INT else None
    if att_logs:
        from . import passint as _pi
        from dataclasses import replace as _replace
        _att_vals = [float(g.value) for g in att_logs]
        _league = (prop.aux or {}).get("league_int_rate")
        if _league is None:
            _league = _pi.FALLBACK_LEAGUE_RATE.get(sport, _pi.FALLBACK_LEAGUE_RATE["nfl"])
        att_prop = _replace(prop, market=PASS_ATT, logs=list(att_logs),
                            career_avg=sum(_att_vals) / len(_att_vals),
                            lines=[SportsbookLine(book="proxy", line=max(0.5, round(sum(_att_vals) / len(_att_vals)) - 0.5))],
                            sharp_lines=[], alt_lines=[], alt_sharp_lines=[], aux={})
        att_proj = build_projection(att_prop, game, opponent_team, model=model, context=context,
                                    sport=sport, usage=(prop.aux or {}).get("att_usage"))
        _rate = _pi.rate_per_attempt(_att_vals, [float(g.value) for g in prop.logs], float(_league))
        rate_base = _pi.expected(_rate, att_proj.mean)
        mean_base = rate_base
        reasons.append(_pi.words(_rate, float(_league), att_proj.mean, rate_base))
    if rate_base is None and usage and usage.get("opp_per_game") and usage.get("eff"):
        est = role = float(usage["opp_per_game"]) * float(usage["eff"])
        if est > 0:
            # HIS OWN LAST SEASON IN THE BRIDGE TOO (engine/carry
            # .BRIDGE_SEASON_MARKETS, measured 2026-10-12): the role is
            # pulled toward the same number by the same n/(n+k) the form
            # was, and only where the form itself was pulled.
            from .carry import BRIDGE_SEASON_MARKETS
            pulled = bool(form.shrunk_to is not None and prop.market in BRIDGE_SEASON_MARKETS
                          and getattr(prop, "form_prior_kind", "") == "season" and prop.form_prior_games)
            if pulled:
                s = form.sample_games / (form.sample_games + float(prop.form_prior_games))
                est = s * est + (1.0 - s) * float(form.shrunk_to)
            w = form.sample_games / (form.sample_games + USAGE_PRIOR_GAMES)
            mean_base = w * form.mean + (1.0 - w) * est
            if form.mean > 0 and abs(mean_base / form.mean - 1.0) >= 0.02:
                per, unit = {
                    "targets": ("targets/gm", "per target"),
                    "carries": ("carries/gm", "per carry"),
                    "pass_att": ("att/gm", "per attempt"),
                }.get(usage.get("opp_market"), ("touches/gm", "per touch"))
                # His own rate pulled toward his position's (engine/nflusage.EFF_PRIOR_OPPS, step AKS), said.
                own = (f" (his own {float(usage['eff_raw']):.2f}, pulled toward the {usage.get('eff_pos') or 'position'}"
                       f"s' {float(usage['eff_prior']):.2f})"
                       if usage.get("eff_raw") is not None and usage.get("eff_prior") is not None else "")
                usage_why = (
                    f"{float(usage['opp_per_game']):.1f} {per} "
                    f"× {float(usage['eff']):.2f} {unit}{own} — measured role says {role:.1f}"
                    + (f", pulled {1.0 - s:.0%} toward the player's {float(form.shrunk_to):.1f} last season "
                       f"to {est:.1f}" if pulled else "")
                    + f", weighted {1.0 - w:.0%} against form")
                reasons.append(f"Usage bridge: {usage_why}")

    if model is not None and model.has(prop.market):
        # Learned magnitude replaces the hand-tuned matchup/weather multipliers
        # (including the matchup module's game-script tilt — the feature
        # vector already carries the spread); injuries stay on top (they're a
        # separate, sparse signal the model isn't trained on). The rule
        # modules still supply the reasons below.
        from .ml.features import extract_features, vectorize
        feat = vectorize(extract_features(prop, game, opponent_team.defense))
        learned = model.predict_multiplier(feat, prop.market)
        raw_mult = learned * injury.multiplier
        total_mult = clamp(raw_mult, 0.70, 1.40)
        mult_steps = [
            chain.step("learned", learned,
                       "Magnitude learned from settled results, which "
                       "replaces the hand-tuned matchup and weather dials."),
            chain.step("injury", injury.multiplier,
                       "; ".join(injury.reasons)),
            chain.cap_step(raw_mult, total_mult, 0.70, 1.40),
        ]
        reasons.append(f"Learned model adjustment ×{learned:.2f} (trained on historical data)")
    else:
        total_mult = rule_mult
        raw_mult = matchup.multiplier * injury.multiplier
        mult_steps = [
            chain.step("matchup", matchup.multiplier, "; ".join(matchup.reasons)),
            chain.step("weather", weather_mult, "; ".join(weather.reasons)),
            chain.step("injury", injury.multiplier, "; ".join(injury.reasons)),
            chain.cap_step(raw_mult, clamp(raw_mult, cap_lo, cap_hi), cap_lo, cap_hi),
        ]

    # THE RECENCY SHADE IS OBSERVED AND NO LONGER APPLIED — MEASURED
    # 2026-09-03, engine/formcheck, walked forward over 2021-2025.
    #
    # `form.trend_mult` shaded the projection toward recent form, bounded
    # in form.py to [0.90, 1.0]: asymmetric on purpose, since books price
    # hot streaks fast and chasing them is a bettor trap. Sound
    # reasoning, never once checked — `formcheck.predictors` scored the
    # blend WITHOUT the shade, so the one hand-set factor between the
    # measured window curve and the number on the card had never been
    # scored against an outcome in any configuration.
    #
    # Scored now, as its own candidate, on every eligible player-week:
    #
    #     market        rank form   rank shaded    weeks form wins
    #     pass_yds        0.3261       0.3113            68%
    #     receptions      0.5518       0.5460            83%
    #     rush_yds        0.6491       0.6430            73%
    #     rec_yds         0.5501       0.5456            73%
    #
    # It loses the ORDERING in all four, loses RMSE in all four, and the
    # paired per-week margins run t = 2.7 to 6.4. MAE is the only place
    # it ever wins and it wins there by hundredths — the exact signature
    # `_mean_week_rank`'s docstring warns about: "a predictor that shades
    # every player toward the league mean wins on average error while
    # ordering nobody, and ordering is the whole job".
    #
    # On passing yards it is worse than that. The shaded blend ranks
    # 0.3113 against a plain season average's 0.3114 — the shade spends
    # the entire measured advantage of the fitted window curve.
    #
    # WHAT MADE IT VISIBLE was the live board of 2026-09-03: 152 of 277
    # props shaded down and NONE up, the only asymmetric factor on the
    # board, and passing yards 14.1 yards under the book on average. A
    # mean shift moves P(over) in proportion to 1/std, and pass_yds has
    # the tightest distribution here by a factor of three (CV_FLOOR 0.16
    # against rec_yds' 0.48), so the same 4% shade that washes out in
    # receiving yards showed up there as a systematic bias.
    #
    # The OBSERVATION is kept — `form.trend` still labels a player hot or
    # cold, the card still says so, and `betting._trend_alignment` still
    # earns a confidence bonus from it. What is retired is multiplying
    # the projection by an unmeasured constant that lost every time it
    # was finally asked.
    #
    # MLB IS UNTOUCHED. engine/mlb/projection.py applies its own
    # `trend_mult` and this measurement is NFL logs only; baseball needs
    # the same run against its own history before anyone moves it.
    #
    # Player memory (engine/playerfit.py): the record's earned correction
    # for players the blend persistently misreads.
    if player_mult is None:
        from .playerfit import mult_for
        player_mult = mult_for(sport, prop.market, prop.player)
    # THE AIR A KICK FLIES THROUGH (engine/kickphysics via engine/ideagate):
    # a kicker's field goals scale with tonight's air density, only once the
    # density term beat distance and wind alone on held-out kicks. Measured,
    # so outside the cap like the lineup step; 1.0 (and no step) otherwise.
    from .ideagate import kick_factor as _kick_factor
    air_mult, air_why = _kick_factor(prop.market, game, sport, getattr(prop, "team", None))
    # TONIGHT'S VENUE (HOME_STEP, step AKT): measured, so outside the cap like the steps beside it.
    venue_mult, venue_why = home_step(prop.market, game, getattr(prop, "team", None), sport)
    mean = mean_base * total_mult * ctx_mult * player_mult * lineup_mult * air_mult * venue_mult

    # Uncertainty: never below the market-typical variance floor, and it grows
    # as we push further from the player's own baseline.
    cv_floor = CV_FLOOR.get(prop.market, 0.35) * max(mean_base, 1.0)
    base_std = max(form.std, cv_floor)
    adj_std = base_std * (1.0 + 0.5 * abs(total_mult - 1.0)
                          + 0.5 * abs(ctx_mult - 1.0))
    if form.sample_games < 4:
        adj_std *= 1.20
    # A role that grew grows its spread with it: a backup's own games are
    # a small man's variance, and ×1.65 on the mean with his old spread
    # would claim a certainty nothing measured.
    adj_std *= lineup_mult
    # HOW WIDE THIS POSITION'S GAMES REALLY ARE (engine/posspread): the
    # CV floor is per market, the same for a tight end as for a WR1, and the
    # 2026-10-04 record had tight ends over-claiming on BOTH sides — too
    # sure, not wrong-way. A width measured on 2021+ seasons and adopted
    # only if it predicted held-out seasons better; 1.0 everywhere else.
    # College (2026-10-09) reads widths measured on college games only.
    if sport in ("nfl", "cfb"):
        from .posspread import width_mult
        _w = width_mult(prop.position, prop.market, sport)
        if _w != 1.0:
            adj_std *= _w
            reasons.append(f"Spread: {prop.position} {prop.market} outcomes run ×{_w:.2f} wider than the "
                           f"market's typical range in 2021+ games — measured, so the chance is less sure")

    if abs(player_mult - 1.0) >= 0.02:
        direction = "high" if player_mult < 1.0 else "low"
        reasons.append(f"Player memory: the record shows the blend runs "
                       f"{direction} on this player — corrected ×{player_mult:.2f}")
    reasons += ctx_reasons
    reasons += matchup.reasons
    reasons += weather.reasons
    reasons += injury.reasons
    reasons += lineup_why
    if air_why:
        reasons.append(f"Air: {air_why}")
    if venue_why:
        reasons.append(venue_why)

    # Recent-form narrative. Both directions read the same way now: a
    # note about the player, not a claim about the number. The cool-off
    # line used to end "(projection shaded -7%)" and that sentence would
    # be a lie the moment the shade stopped being applied above.
    left = [g for g in prop.logs[:3] if getattr(g, "partial", False)]
    early = (f" (one of them a game left early, {round(100 * left[0].snaps)}% of the snaps)"
             if left and left[0].snaps is not None else " (one of them a game left early)" if left else "")
    if form.trend == "up":
        reasons.append(f"Trending up — last 3 games {form.trend_delta:+.0f} vs prior form{early}")
    elif form.trend == "down":
        reasons.append(f"Cooling off — last 3 games {form.trend_delta:+.0f} vs prior form{early}")

    # THE CHAIN, in the order the code multiplied it. The usage bridge is
    # recorded as a step rather than folded into the base so the reader can
    # see the form mean the player's own games earned before the measured
    # role pulled on it.
    steps = []
    if rate_base is not None:
        # The rate model IS the base: nothing multiplied a form mean into
        # it, so the chain starts where the arithmetic started.
        base_val, base_src = rate_base, "rate"
    elif form.mean > 0:
        base_val, base_src = form.mean, "form"
        if abs(mean_base / form.mean - 1.0) > 1e-9:
            steps.append(chain.step("usage", mean_base / form.mean, usage_why))
    else:
        # A form mean of zero cannot be multiplied INTO anything, so the
        # blended number becomes the base and says so. Rare, but a chain
        # that silently starts from zero would claim the model projected
        # nothing and then arrive somewhere else.
        base_val = mean_base
        base_src = "usage" if mean_base != form.mean else "form"
    steps += mult_steps
    steps += [
        # KEPT AT 1.0, not deleted. A flat step is a real finding (see
        # engine/chain's docstring) and this one says something the
        # reader should see: the model looked at his recent form, and
        # recent form does not move the projection because measuring it
        # said it should not.
        chain.step("trend", 1.0,
                   f"Last 3 games {form.trend_delta:+.1f} against prior "
                   f"form — noted, and not applied to the number: "
                   f"shading for it measured worse at ordering players "
                   f"in all four markets."
                   if form.trend != "flat" else
                   "Recent games sit where the longer sample does."),
        chain.step("context", ctx_mult, "; ".join(ctx_reasons)),
        chain.step("player", player_mult,
                   "The record's own correction for players this blend "
                   "persistently misreads." if abs(player_mult - 1.0) >= 0.005
                   else "Nothing in the record says this blend misreads the player."),
        chain.step("lineup", lineup_mult, "; ".join(lineup_why)),
    ]
    if air_mult != 1.0:
        steps.append(chain.step("air", air_mult, air_why))
    if venue_mult != 1.0:
        steps.append(chain.step("venue", venue_mult, venue_why))
    return Projection(
        mean=mean,
        std=adj_std,
        form=form,
        matchup=matchup,
        weather=weather,
        injury=injury,
        reasons=reasons,
        chain=chain.build(base_val, base_src, steps, mean,
                          weights=dict(form_weights or WINDOW_WEIGHTS),
                          sample_games=form.sample_games,
                          shrunk_to=form.shrunk_to,
                          # How hard: the k in n/(n+k), so the pick page
                          # can say "pulled 33% toward the typical WR" for
                          # a thin sample (engine/carry.thin_for).
                          shrink_k=(prop.form_prior_games or None) if form.shrunk_to is not None else None,
                          # "thin" (toward the position) or "season" (toward
                          # his own last season, week 4 on — engine/carry).
                          shrink_kind=(getattr(prop, "form_prior_kind", "") or "thin")
                          if form.shrunk_to is not None else None),
    )
