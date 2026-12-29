"""Scalpy pipeline — minutes first, distribution, clamp, gate, discipline.

Evaluates every prop both ways against the de-vigged market, but bets
almost nothing: max 4 picks a slate (a model producing 10 qualifying plays
a night isn't selective, it's miscalibrated), max 2 tied to one game, and
when nothing clears the gate the output is "No qualifying plays at current
lines" plus the near-miss report — the 3 closest edges and exactly what
would need to change. A no-bet night is a correct output, not a failure.
"""

from __future__ import annotations

from ..hoops import NBA, LeagueTuning
from .minutes import (base_minutes, project_minutes, minutes_grade,
                      blowout_prob, role_minutes, context_norms, role_jump,
                      back_multiplier, blowout_skip, GRADE_STAKE)
from .starters import minutes as starter_minutes, note as starter_note
from .prob import (p_over, sd_for, devig, market_hold, humility_clamp,
                   approval_gate, required_edge, break_even, ev_per_unit,
                   sharp_fair, _dec, CLAMP_W_DEFAULT, HIGH_HOLD)
from .quality import (usage_stability, stability_blocks, quality_score,
                      grade_label, kelly_stake, apply_exposure_caps)

MAX_PICKS_PER_SLATE = 4
MAX_PICKS_PER_GAME = 2
THIN_SAMPLE = 10
CLAMP_W_THIN = 0.15

MARKET_LABELS = {"pts": "Points", "reb": "Rebounds", "ast": "Assists",
                 "fg3m": "3-Pointers Made", "pra": "Pts+Reb+Ast",
                 "pts_reb": "Pts+Reb", "pts_ast": "Pts+Ast", "reb_ast": "Reb+Ast",
                 "stl": "Steals", "blk": "Blocks", "tov": "Turnovers",
                 # The markets on trial (`hoops.TRIAL`, 14 December 2026).
                 "fgm": "Field Goals Made", "ftm": "Free Throws Made", "stl_blk": "Steals+Blocks"}

#: Markets held to the high-hold bar whatever their hold reads: threes,
#: and since 2026-10-14 steals, blocks and turnovers (`hoops.COUNTS`) —
#: low counts where one more decides the bet, which the books hang at a
#: heavier hold than the volume markets. The markets on trial too (14
#: December 2026): counts the books hang where they please, and none of
#: them has a record here yet.
HIGH_HOLD_MARKETS = ("fg3m", "stl", "blk", "tov", "fgm", "ftm", "stl_blk")

#: The Edge gate's words for a market on trial (engine/livebar.on_trial): never a pick until its forward record passes.
ON_TRIAL = "on trial — a new market, kept off every pick, report and parlay until its own record at real prices beats them"


def _rate_per_min(minutes: list[float], values: list[float], half_life: float | None = None) -> float | None:
    """His rate a minute over the games he played (newest first). With ``half_life`` (engine/nba/recency, step AKD)
    each game weighs ``0.5 ** (i / half_life)``, ``i`` games back among the games he played."""
    pairs = [(m, v) for m, v in zip(minutes, values) if m > 0]
    if len(pairs) < 3:
        return None
    if half_life:
        ws = [0.5 ** (i / half_life) for i in range(len(pairs))]
        tm = sum(w * m for w, (m, _) in zip(ws, pairs))
        return (sum(w * v for w, (_, v) in zip(ws, pairs)) / tm) if tm > 0 else None
    tm = sum(m for m, _ in pairs)
    return (sum(v for _, v in pairs) / tm) if tm > 0 else None


def project(prop: dict, tune: LeagueTuning = NBA) -> dict:
    """The projection half of `evaluate_prop` — minutes × the per-minute
    rate × tonight's context, before any price is read: ``{"projection",
    "proj_min", "base", "grade", "stability", "context", "early_exits",
    "minutes", "spread"}``, or ``{"skip": why}`` for a role the model will
    not price (a thin sample, minutes that swing).

    Split out 2026-10-13 so a slip leg this board never priced
    (engine/slipread) is projected by exactly this arithmetic — the
    humility clamp and the gate below are betting decisions about a
    price, and a slip's leg has its own."""
    stat = prop["market"]
    minutes = prop.get("minutes") or []
    values = prop.get("values") or []
    # His ROLE's minutes: an older game he left early is out of the base
    # and the stability read when his last five are clean; a recent one
    # stays (engine/nba/minutes.role_minutes, measured). The per-minute
    # rate keeps every game — what he did in the minutes he played.
    # THE SEASON'S OWN GAMES, once measured to read better (engine/nba/window):
    # ``base_games`` is how many of his newest games are this season's, set by
    # the build only when the day's measurement chose them. The per-minute
    # rate keeps all his games; only the minutes base is read from these.
    n_base = int(prop.get("base_games") or 0)
    # OVERTIME COUNTED AT REGULATION (nba_build.regulation_share, step AJS): the minutes base, the role jump and
    # the recent high read each overtime game at regulation length; the per-minute rate keeps every minute played.
    _reg = prop.get("minutes_regulation")
    mbase = [float(m) for m in _reg] if isinstance(_reg, list) and len(_reg) == len(minutes) else minutes
    base_list = mbase[:n_base] if 3 <= n_base < len(mbase) else mbase
    role, left_out = role_minutes(base_list)
    base = base_minutes(role, tune)
    # A YEAR OF GROWTH (nba_build.GROWTH, step AKA): a college player's games from last season read up in the
    # per-minute rate; the lists the page shows stay as played.
    _older = prop.get("older_games")
    _grow = float(prop.get("growth") or 1.0)
    rate_values = ([float(v) * _grow if o else v for v, o in zip(values, _older)]
                   if _grow != 1.0 and isinstance(_older, list) and len(_older) == len(values) else values)
    grow_note = (f"His games from last season read {(_grow - 1) * 100:.0f}% up in his rate "
                 f"(measured: a college player grows a year)") if rate_values is not values and any(_older) else ""
    # HIS NEWEST GAMES LEAN IN (engine/nba/recency, step AKD): the twenty weighted toward last night, as the shooting
    # and rates reads below weigh the same games.
    from . import recency as _recency
    rate = _rate_per_min(minutes, rate_values, _recency.half_life(tune.key, stat))
    if base is None or rate is None:
        return {"skip": "thin sample — under 3 usable games"}
    # A ROLE THAT JUST JUMPED (engine/nba/minutes.role_jump, measured
    # 2026-11-04): newest three games well above the seven before move the
    # base toward them. Read from every game he played, as measured.
    jumped_from = base
    base = role_jump(base, mbase, tune)

    # §5 — a volatile role is unbettable at any modeled edge. This comes
    # before the pricing on purpose: the whole projection is minutes × a
    # rate, so if the minutes are a coin flip there is nothing here to
    # price and computing an edge from it only makes the fiction look
    # numerate.
    stability = usage_stability(role)
    volatile = stability_blocks(role, tune)
    if volatile:
        return {"skip": volatile, "named": True}

    spread = float(prop.get("spread", 0.0))
    grade = minutes_grade(prop.get("is_starter", False), spread,
                          sample_games=len(minutes),
                          restriction=prop.get("restriction", False),
                          role_uncertain=prop.get("role_uncertain", False),
                          tune=tune)
    # THE MINUTES A TEAMMATE'S ABSENCE OPENS (engine/nba/vacancy): filled
    # by the build only once nbavacancy.py's held-out verdict holds; 0.0
    # otherwise, so the slot stays empty exactly as before.
    # Tonight's blowout and rest haircuts, against what his base's own games
    # carried (`context_norms`): 1.0 each where the history has no context.
    kept = [i for i in range(len(minutes)) if i not in left_out]
    b_norm, r_norm = context_norms(prop.get("margins"), prop.get("rests"), kept,
                                   prop.get("is_starter", False), tune)
    # A REGULAR'S RETURN (nba_build.return_for, measured 2026-11-04) rides
    # the vacancy slot signed negative: his teammates give some back. HIS
    # OWN RETURN (``missed_games``, ``second_game_back``) is the minutes
    # multiplier `back_multiplier` reads. Both 0 / absent leave the minutes
    # exactly as before.
    vacancy = float(prop.get("vacancy_minutes") or 0.0) - float(prop.get("return_minutes") or 0.0)
    # THE STARTING FIVE'S NEWS (engine/nba/starters, measured 2026-11-04):
    # the role tonight's news says he is moving to — the injury report on
    # his club's last five, a starter coming back, his own starts lately —
    # rides the same slot, its caps included. 0.0 with his starts unknown.
    five_min = starter_minutes(prop.get("starts"), prop.get("five_out"),
                               prop.get("five_back"), tune)
    vacancy += five_min
    proj_min = project_minutes(base, spread, prop.get("is_starter", False),
                               prop.get("is_favorite", False),
                               prop.get("rest", "1day"),
                               vacancy_minutes=vacancy,
                               recent_high=max(mbase) if mbase else None,
                               tune=tune, blowout_norm=b_norm, rest_norm=r_norm,
                               missed_games=prop.get("missed_games"),
                               second_back=bool(prop.get("second_game_back")))
    # A BIG FAVOURITE'S ASSISTS AND THREES (engine/nba/minutes.blowout_skip, step ALA): college's assists and threes
    # read his minutes without tonight's blowout cut and the norm his base's games carried; the minutes keep both.
    blow_m, blow_note = 1.0, ""
    if blowout_skip(tune.key, stat) and proj_min > 0:
        _no_cut = project_minutes(base, 0.0, prop.get("is_starter", False), prop.get("is_favorite", False),
                                  prop.get("rest", "1day"), vacancy_minutes=vacancy,
                                  recent_high=max(mbase) if mbase else None, tune=tune, blowout_norm=1.0,
                                  rest_norm=r_norm, missed_games=prop.get("missed_games"),
                                  second_back=bool(prop.get("second_game_back")))
        blow_m = round(_no_cut / proj_min, 4) if _no_cut > 0 else 1.0
        if abs(blow_m - 1.0) < 0.005:
            blow_m = 1.0
        else:
            _what = {"ast": "assists", "fg3m": "threes"}.get(stat, stat)
            blow_note = (f"Blowout read left off his {_what}: his minutes read {proj_min:.1f} with the "
                         f"{abs(spread):.1f}-point spread, but a college player's {_what} don't move with a blowout's "
                         f"minutes — {(blow_m - 1) * 100:+.0f}% on the projection (measured)")
    # Player memory (engine/playerfit.py): the record's earned correction
    # for players this model persistently misreads — same store, same
    # restraints (shrinkage, ±15% clamp, causal adoption) as every sport.
    # A ``player_mult`` on the prop stands in for the store: the fitter's
    # walk (engine/hoopsreplay.walk) passes 1.0 to measure the model
    # without memory, and each game's causal correction to measure it with.
    from ..playerfit import mult_for as pf_mult
    pmult = prop.get("player_mult")
    if pmult is None:
        pmult = pf_mult(tune.key, stat, prop["player"])
    pmult = float(pmult)
    # The WNBA script's context layer (engine/nba/context.py): tonight's
    # scoring environment scales volume (§1.2, damped — the total prices
    # pace AND efficiency), and a first game after a long team layoff
    # shades shooting efficiency (§6 — the World Cup resumption is the
    # season's premier mispriced window, and the rule keys on the GAP so
    # it prices every future break too).
    from .context import early_factor, env_factor, env_own_factor, layoff_adjustment, star_tax
    env_m, env_note = env_factor(prop.get("game_total"), tune.key, prop.get("total_norm"))
    # THE TOTAL AGAINST HIS OWN GAMES (engine/nba/context.env_own_factor, step ALB): college points and assists read
    # tonight's total against the games his rate reads, not the league's average.
    _own_env = env_own_factor(prop.get("game_total"), prop.get("totals"), minutes, tune.key, stat)
    if _own_env is not None:
        env_m, env_note = _own_env
    lay_m, lay_note = layoff_adjustment(prop.get("days_off"), stat)
    # TONIGHT'S DEFENCE (engine/hoopsdvp.projection_mult), measured on the
    # box 2026-09-27: what it allows in this stat, at the share of its lean
    # that reaches one player. 1.0 when no rating reached this prop.
    dvp_m = float(prop.get("dvp_mult") or 1.0)
    # HOME COURT (engine/nba/context.home_factor, step AJV): tonight's floor
    # against the home share of the games his rate reads. 1.0 where the
    # league or stat was not measured to carry it.
    home_m = float(prop.get("home_mult") or 1.0)
    # THE ARENA'S STAT CREW (engine/nba/arena, step AKX): college assists and rebounds, tonight's crew against the
    # crews of his recent games. 1.0 elsewhere.
    arena_m = float(prop.get("arena_mult") or 1.0)
    # A SITTING REGULAR'S POINTS (engine/nba/context.usage_factor, step AJY):
    # the per-minute share his ruled-out teammates leave. 1.0 with nobody out.
    usage_m = float(prop.get("usage_mult") or 1.0)
    # TONIGHT'S MARGIN AGAINST HIS CLUB'S USUAL (engine/nba/clubmargin): college assists and rebounds. 1.0 elsewhere,
    # and everywhere while its switch is off.
    margin_m = float(prop.get("margin_mult") or 1.0)
    # SHOOTING, LUCK TAKEN OUT (engine/nba/shooting, 2026-11-04): points and
    # threes rebuilt from his shot volume at his long-run percentages, not
    # his last twenty games' makes. Measured on two full seasons of the
    # league's play-by-play, fit on 2024-25 and judged on 2025-26: threes
    # 1.68% closer, points 0.99%, the points combos 0.6–0.9%. 1.0 when the
    # prop carries no shot read, the market holds no points or threes, or
    # the league was not measured (the WNBA).
    from .shooting import projection_mult as _shoot_mult
    from . import rates as _rates
    shoot_m, shoot_note = _shoot_mult(stat, rate, prop.get("shooting"), tune.key)
    # RATES, READ PAST HIS LAST TWENTY (engine/nba/rates, 2026-11-04): his
    # older games and his role's league rate join the twenty's for rebounds,
    # assists, steals, blocks and turnovers, and the rebounds and assists in
    # every combo. Measured on two full seasons, each held out: steals 4.5%,
    # turnovers 3.3%, blocks 2.7-4.0%, rebounds 2.0-3.2%, assists 1.6-2.4%
    # closer. 1.0 when the prop carries no read (a slip leg, the WNBA) or the
    # switch is off.
    _rread = prop.get("rates")
    rates_m, rates_note = _rates.projection_mult(stat, rate * shoot_m, _rread, tune.key)
    # A twenty that never once recorded the stat has a rate of nothing, which
    # no multiplier lifts: the read past them stands in as the rate itself.
    _lifted, _lift_note = _rates.lift_zero(stat, _rread, tune.key) if rate <= 0 else (None, "")
    if _lifted:
        rate, rates_m, rates_note = _lifted, 1.0, _lift_note
    # A SEASON'S FIRST GAMES (engine/nba/context.early_factor, step ALG): the NBA's points and assists in a man's first
    # ten games of a season, where his minutes base still reads his twenty. Not where the base reads this season's
    # games alone (engine/nba/window): measured, those already run low.
    early_m, early_note = (early_factor(tune.key, stat, prop.get("season_games")) if base_list is mbase
                           else (1.0, None))
    proj = round(rate * proj_min * pmult * env_m * lay_m * dvp_m * shoot_m * rates_m * home_m * arena_m * usage_m
                 * blow_m * early_m * margin_m, 2)
    # THE WALK FROM BASE TO FINAL (engine/chain), as the NFL's and MLB's
    # projections publish it: the pick page draws it, and the one board's
    # matchup check reads its measured Matchup step (engine/likelyboard).
    # A market the defences' lean was never measured to reach (the WNBA's
    # and college's steals, blocks, turnovers) has no Matchup step at all, so
    # the board says the model has none rather than "moved our number +0%".
    # The combos read their parts' since step AJT (engine/hoopsdvp.reads).
    from .. import chain as _chain
    from ..hoopsdvp import reads as _dvp_reads
    read_matchup = _dvp_reads(tune.key, stat) or dvp_m != 1.0
    chain = _chain.build(rate * proj_min, "rate", [
        _chain.step("player", pmult, "the record's earned correction for this player" if pmult != 1.0 else ""),
        _chain.step("environment", env_m, env_note or ""),
        _chain.step("rest", lay_m, lay_note or ""),
        _chain.step("matchup", dvp_m, prop.get("dvp_note") or "") if read_matchup else None,
        _chain.step("home", home_m, prop.get("home_note") or "") if home_m != 1.0 else None,
        _chain.step("arena", arena_m, prop.get("arena_note") or "") if arena_m != 1.0 else None,
        _chain.step("usage", usage_m, prop.get("usage_note") or "") if usage_m != 1.0 else None,
        _chain.step("shooting", shoot_m, shoot_note) if shoot_m != 1.0 else None,
        _chain.step("rates", rates_m, rates_note) if rates_m != 1.0 else None,
        _chain.step("blowout", blow_m, blow_note) if blow_m != 1.0 else None,
        _chain.step("early", early_m, early_note or "") if early_m != 1.0 else None,
        _chain.step("margin", margin_m, prop.get("margin_note") or "") if margin_m != 1.0 else None,
    ], proj, rate_per_min=round(rate, 4), minutes=proj_min)
    context_notes = [n for n in (env_note, lay_note, prop.get("dvp_note"), prop.get("home_note"),
                                 prop.get("arena_note"), prop.get("usage_note"), grow_note, shoot_note, rates_note,
                                 blow_note, early_note, prop.get("margin_note"), prop.get("lineup_note")) if n]
    # Said only where the base read this season's games alone: the overtime-adjusted list (step AJS) is a new list
    # every time, so asking after `minutes` itself said it of every prop that carried one.
    if base_list is not mbase:
        context_notes.append(f"Minutes read from the {len(base_list)} games this season, "
                             f"not last season's end (measured: they read closer)")
    # THE ROTATION'S NEWS, said where it moved his minutes (measured
    # 2026-11-04, `hoops.NBA`).
    if base != jumped_from:
        context_notes.append(
            f"Minutes just jumped ({sum(mbase[:3]) / 3:.0f} a game over the last three) — "
            f"the base reads {base:.1f}, not {jumped_from:.1f} (measured: a jump like that mostly holds)")
    _back = back_multiplier(prop.get("missed_games"), bool(prop.get("second_game_back")), tune)
    if _back != 1.0:
        _n = int(prop.get("missed_games") or 0)
        context_notes.append(
            (f"First game back after missing {_n} game{'s' if _n != 1 else ''} — minutes "
             if _n else "Second game back after time out — minutes ")
            + f"x{_back:.2f} (measured: men back from missed games play fewer)")
    if float(prop.get("return_minutes") or 0.0) > 0:
        context_notes.append(
            f"A regular is back tonight ({prop.get('return_names') or 'a teammate'}) — "
            f"{float(prop['return_minutes']):.1f} of this player's minutes given back (measured)")
    _five_note = starter_note(prop.get("starts"), prop.get("five_out"), prop.get("five_back"), five_min)
    if _five_note:
        context_notes.append(_five_note)
    from ..exitfit import exits as _exits, RECENT as _RECENT
    from .minutes import EXIT_ROLE_MINUTES
    _ex = _exits([float(m) for m in minutes], EXIT_ROLE_MINUTES)
    early_exits = {"kept": [float(minutes[i]) for i in _ex if i not in left_out],
                   "left_out": [float(minutes[i]) for i in left_out]}
    if left_out:
        context_notes.append(
            f"{len(left_out)} older game{'s' if len(left_out) > 1 else ''} left early "
            f"({', '.join(f'{minutes[i]:.0f}' for i in left_out)} min) left out of the minutes — "
            f"measured, they only dragged the base down")
    elif early_exits["kept"]:
        recent = [i for i in _ex if i < _RECENT]
        context_notes.append(
            f"Left early {'in the last game' if not recent[0] else f'{recent[0] + 1} games ago'} "
            f"({minutes[recent[0]]:.0f} min) — kept: a recent early exit predicts a "
            f"quieter game (measured)" if recent else
            "Early exits kept in the minutes")

    return {"projection": proj, "proj_min": proj_min, "base": base, "grade": grade,
            "stability": stability, "context": context_notes, "early_exits": early_exits,
            "minutes": minutes, "spread": spread, "chain": chain,
            "minutes_norms": {"blowout": b_norm, "rest": r_norm}}


def evaluate_prop(prop: dict, tune: LeagueTuning = NBA) -> dict:
    """One prop → a pick card, a near-miss, or a skip (with the reason)."""
    stat = prop["market"]
    label = MARKET_LABELS.get(stat, stat)
    pj = project(prop, tune)
    if "skip" in pj:
        # ``stat``: which market it was, for the skips' census by market (`_skips_by_market`); never shown per prop.
        out = {"kind": "skip", "why": pj["skip"], "stat": stat}
        if pj.get("named"):
            out.update(player=prop["player"], market=label)
        return out
    minutes, spread, grade = pj["minutes"], pj["spread"], pj["grade"]
    stability, proj, context_notes = pj["stability"], pj["projection"], pj["context"]
    proj_min, base, early_exits = pj["proj_min"], pj["base"], pj["early_exits"]
    from .context import star_tax

    over_odds, under_odds = int(prop["over_odds"]), int(prop["under_odds"])
    line = float(prop["line"])
    # Temperature (engine/calibrate.py), applied BEFORE the side is chosen
    # — an uncalibrated probability would still decide OVER vs UNDER (see
    # engine/mlb/betting.py, the same doctrine). Keyed by tune.key, so the
    # WNBA's fit never leaks onto the NBA or the reverse.
    # `calibrated` applies whatever form won this market's bake-off; the
    # temperature alone silently discards a stored isotonic curve. See
    # engine/longshots.build_pick for what that cost.
    from ..calibrate import calibrated
    p_model_over = calibrated(tune.key, stat, p_over(stat, proj, line, tune))
    mkt_over, mkt_under = devig(over_odds, under_odds)
    hold = market_hold(over_odds, under_odds)
    # THE SHARP BOOK'S PRICE IS THE MARKET when it quoted the prop
    # (`prob.sharp_fair`, 2026-10-29): the side, the clamp and the edge are
    # all read against it; the price we would take is still the shop's.
    books_over, anchor_note, sharp = mkt_over, "", sharp_fair(stat, line, prop.get("sharp_lines"), tune)
    if sharp is not None:
        mkt_over, sharp_line, sharp_book = sharp
        mkt_under = 1.0 - mkt_over
        anchor_note = (f"Market: {sharp_book}'s price, vig out"
                       + (f", read across from its {sharp_line:g}" if sharp_line != line else "")
                       + f" — {mkt_over:.0%} over (the other books' best prices say {books_over:.0%})")

    # Take the side where the model sees more than the market does.
    if p_model_over - mkt_over >= (1 - p_model_over) - mkt_under:
        side, p_model, p_market, odds = "OVER", p_model_over, mkt_over, over_odds
    else:
        side, p_model, p_market, odds = ("UNDER", 1 - p_model_over,
                                         mkt_under, under_odds)
    # The book quoting this side's price (nba_build.best_two_way names each side's).
    book = (prop.get("under_book") if side == "UNDER" else "") or prop.get("book", "")

    # A count read off fewer stored games than his minutes (`hoops.carried`)
    # is a thin sample on the count's own evidence, whatever his minutes say.
    n_games = min(len(minutes), len(prop.get("values") or minutes))
    w = CLAMP_W_THIN if n_games < tune.thin_sample else \
        float(prop.get("clamp_w", CLAMP_W_DEFAULT))
    p_final, clamp_note = humility_clamp(p_model, p_market, w)
    if p_final is None:
        # ``gap_over``: our over less the market's, for the census by market (`_skips_by_market`): which way the
        # model leans where the gap kills it. Counted, never shown per prop.
        return {"kind": "skip", "why": clamp_note, "player": prop["player"],
                "market": label, "stat": stat, "gap_over": round(p_model_over - mkt_over, 4)}
    # THE SELECTION HAIRCUT (engine/selectionfit; 2026-11-14): what our own
    # settled picks in this league have landed against what we said, the
    # correction every other board's pricer applies after its market shrink
    # (engine/betting.apply_selection). Never applied here, and the record
    # showed the cost: the NBA's Edge picks claimed 51.9% and landed 44.9%
    # over 227 settled. After the side is chosen, so it can never flip one,
    # and before the gate, the edge, the grade and the stake, so each reads
    # the corrected number. No store, or a league under its floor with
    # nothing to borrow: the number comes back untouched.
    from ..selectionfit import apply_haircut
    p_final = round(apply_haircut(tune.key, p_final), 4)

    fails = approval_gate(p_final, odds, hold, grade,
                          high_hold_market=stat in HIGH_HOLD_MARKETS,
                          stat=stat, tune=tune)
    # The other two self-tuning gates, in parity with every engine: a
    # market whose calibration fit ran to its boundary closed itself, and
    # the loss-pattern miner's closed slices veto matching picks.
    from ..calibrate import is_reliable
    from ..losspatterns import veto as lp_veto
    if not is_reliable(tune.key, stat):
        fails = fails + ["this market's calibration fit hit the edge of its "
                         "search range — closed by its own fit"]
    from ..losspatterns import minutes_until
    # THE PRE-GAME MODEL MUST NOT PRICE AN IN-PLAY MARKET, and this board
    # was the one place that rule was never written down.
    #
    # `engine/pipeline.py` refuses a started game through
    # `config.block_live_games`, and `engine/mlb/pipeline.py` has its own
    # copy. Scalpy had neither. On 2026-08-09 the WNBA slate tipped at
    # 12:30, 3:00 and 3:30 and the board was still offering recommended
    # picks on all three at 8pm, priced off pre-game numbers for games
    # that were over. Nothing in the payload even said they had started —
    # see `_live_block` in nba_build.py for the other half of that.
    #
    # Blocked rather than warned. A warning on a card is advice; a bet
    # placed on a finished game is a loss with no story, and every other
    # engine here treats it as a refusal.
    _lead = minutes_until(prop.get("kickoff") or prop.get("commence_time"))
    if _lead is not None and _lead <= 0:
        fails = fails + ["game already started — this is a pre-game model "
                         "and cannot price an in-play market"]
    _block = lp_veto(tune.key, stat, side=side, odds=odds, prob=p_final,
                     book=book, horizon_days=0,
                     lead_min=_lead, rest_days=prop.get("rest_days"),
                     proj_minutes=proj_min)
    if _block:
        fails = fails + [_block]
    # THE INJURY BOARD (nba_build.hoops_injuries, 2026-10-13). Ruled out
    # is also a grade-D restriction above; this line is the card saying
    # why in words. Listed and playable is the NFL's and the NHL's hold:
    # the number stands, the bet waits for the lineup.
    _status = str(prop.get("injury_status") or "").strip()
    if _status:
        fails = fails + ([f"listed {_status} — not expected to play"]
                         if prop.get("restriction") else
                         [f"listed {_status} — held until the lineup confirms"])
    # FANDUEL OR DRAFTKINGS (engine/odds.MAIN_BOOKS, 8 December 2026): a price neither posts is not a bet Ethan
    # can take, whatever its edge.
    from ..odds import takes_main, NOT_MAIN
    if not takes_main(book):
        fails = fails + [f"{NOT_MAIN} — {book}'s price"]
    # A MARKET ON TRIAL IS NEVER A PICK (engine/livebar.TRIAL, 14 December 2026): the owner's "make sure we are still
    # selecting winning bets". Its row may clear every bar above; it waits for its own record at real prices.
    from ..livebar import on_trial
    if on_trial(tune.key, stat):
        fails = fails + [ON_TRIAL]
    need = required_edge(stat, hold, tune, high_hold_market=stat in HIGH_HOLD_MARKETS)
    # §7 — the star tax. Marquee overs must clear an extra point of
    # required edge (the public's shade is already in the price); a
    # marquee under says the subsidy out loud on its card.
    tax, tax_note = star_tax(stat, side, proj, tune.key)
    if tax_note:
        context_notes.append(tax_note)
    if tax:
        need = round(need + tax, 4)
        if p_final - break_even(odds) < need:
            fails = fails + ["star tax — a marquee over must beat the "
                             "public's shade, and this edge doesn't cover "
                             "the extra point it costs"]
    tier = (tune.market_tier or {}).get(stat, 2)
    # §8 — the five context components, each a restatement of something
    # measured. Freshness is what the build could actually confirm about
    # availability; movement and matchup score half when the feed that
    # would answer them is absent, rather than assuming the best case.
    score = quality_score(
        edge=p_final - break_even(odds), required=need, minutes_grade=grade,
        stability=stability["score"],
        freshness=float(prop.get("freshness", 0.5)),
        movement=float(prop.get("movement_fit", 0.5)),
        matchup=float(prop.get("matchup_fit", 0.5)),
        schedule=float(prop.get("schedule_fit", 0.5)),
        tune=tune)
    card = {
        "player": prop["player"], "team": prop.get("team", ""),
        "opponent": prop.get("opponent", ""),
        "market": stat, "market_label": label, "line": line,
        "side": side, "odds": odds, "book": book,
        "p_model": round(p_model, 4), "p_market": round(p_market, 4),
        "p_final": p_final, "w": w,
        "break_even": break_even(odds),
        "edge": round(p_final - break_even(odds), 4),
        "ev": ev_per_unit(p_final, odds), "hold": hold,
        "minutes_grade": grade, "stake_mult": GRADE_STAKE[grade],
        "proj_minutes": proj_min, "base_minutes": base,
        "early_exits": early_exits,
        "projection": proj, "sd": round(sd_for(stat, proj, tune), 2),
        "blowout_prob": blowout_prob(spread, tune=tune),
        "league": tune.key,
        "required_edge": need,
        "market_tier": tier,
        "grade_score": score,
        "grade_label": grade_label(score, tune),
        "stability": stability,
        "kill_if": ("late scratch, minutes restriction, or lineup change "
                    "touching this player → automatic void"),
        "clamp_note": clamp_note,
        # Which market the clamp trusted, and what the other books said.
        "market_source": "sharp" if sharp is not None else "books",
        "anchor_note": anchor_note,
        "books_over": round(books_over, 4),
        # The sharp book's own chance of the over AT THIS NUMBER (never one
        # read across from another), for `engine.sharpvalue`.
        "sharp_over": (round(mkt_over, 4) if sharp is not None and abs(sharp[1] - line) < 1e-9
                       else None),
        "sharp_book": sharp[2] if sharp is not None else "",
        # The field's fair for the over at this number (engine/odds
        # .consensus_fair, nba_build), journaled with the pick so its CLV
        # can be read field against field (ledger._bet_clv_matched).
        "fair_consensus": prop.get("fair_consensus"),
        "consensus_books": prop.get("consensus_books") or 0,
        # The days since his team's last game (1: the second night of a
        # back-to-back), journaled so the record can be sliced by it.
        "rest_days": prop.get("rest_days"),
        "context": context_notes,
        "chain": pj.get("chain"),
    }
    # "Below 70: no bet, no leans" — but only where a league's tuning says
    # the grade is the authority. The NBA board predates this grade and is
    # calibrated; bolting a new bar onto it because another league's spec
    # asked for one would be a silent re-tune of a working model.
    if tune.min_grade is not None and score < tune.min_grade:
        fails = fails + [f"grade {score} below the {tune.min_grade} bar — "
                         f"no bet, no leans"]
    if fails:
        # The record's refusal ALONE (losspatterns.veto, the only gate this
        # prop failed): journaled on paper, never posted — engine/paperhold.
        hold = _block if _block and fails == [_block] else None
        return {"kind": "near_miss", **card, "fails": fails, "record_hold": hold}
    if tune.grade_weights:
        frac = kelly_stake(p_final, odds, score, tier, tune)
    else:
        stake = 0.25 * max(0.0, (p_final * (_dec(odds) - 1.0) - (1 - p_final))
                           / (_dec(odds) - 1.0))
        frac = min(stake, tune.cap_per_play)
    card["stake_fraction"] = frac
    from ..staking import to_units
    card["stake_units"] = to_units(frac, odds, mult=GRADE_STAKE[grade])
    return {"kind": "pick", **card}


def run_nba_slate(props: list[dict], meta: dict | None = None,
                  tune: LeagueTuning = NBA) -> dict:
    picks, misses, skips = [], [], []
    for prop in props:
        r = evaluate_prop(prop, tune)
        if r["kind"] == "pick":
            picks.append(r)
        elif r["kind"] == "near_miss":
            misses.append(r)
        else:
            skips.append(r)

    # Rank by the grade where a league has one — the grade already contains
    # the edge at 40% plus everything EV alone can't see, so ordering by raw
    # EV would put a volatile-role play with a fat number above a settled
    # one with a slightly smaller edge.
    picks.sort(key=lambda p: (-p.get("grade_score", 0), -p["ev"])
               if tune.grade_weights else (-p["ev"], 0))
    # Discipline: 4 per slate, 2 per game — selectivity is the model.
    chosen, per_game = [], {}
    for p in picks:
        gkey = tuple(sorted((p["team"], p["opponent"])))
        if len(chosen) >= tune.max_picks_per_slate:
            break
        if per_game.get(gkey, 0) >= tune.max_picks_per_game:
            continue
        per_game[gkey] = per_game.get(gkey, 0) + 1
        chosen.append(p)

    _why: list[str] = []
    # §8 bankroll caps: 2% a play, 5% a game, 12% a slate. The count limits
    # above cap the NUMBER of positions; these cap the MONEY, and in a
    # low-limit league where a moved line is hard to re-bet, that is the
    # constraint that actually binds.
    if tune.grade_weights:
        chosen = apply_exposure_caps(chosen, tune)
        from ..staking import to_units
        for p in chosen:
            p["stake_units"] = to_units(p.get("stake_fraction", 0.0),
                                        p.get("odds", -110),
                                        mult=GRADE_STAKE[p["minutes_grade"]])
        chosen = [p for p in chosen if p["stake_units"] > 0]

    # PROBATION, ENFORCED — the same gap the CFB board had. The return
    # value below has always carried `"probation": tune.probation` with
    # the comment "An uncalibrated league grades but does not bet", and
    # the page has always drawn the banner. Nothing read the flag: the
    # Kelly sizes above were written whatever it said, so WNBA (which is
    # `calibrated=False`, inheriting the NBA's fitted numbers) published
    # staked picks underneath a banner promising it did not stake.
    #
    # After the caps and the zero-stake drop, so a withheld size cannot
    # be mistaken for a cap trim and the picks keep their grades — the
    # grades being the entire point of a probation board.
    if tune.probation:
        from ..probation import unstake as _unstake
        _why = [getattr(tune, "probation_why", "") or
                (f"this league's fitted numbers are the "
                 f"{tune.inherited_from.upper()} model's, not its own — "
                 f"borrowed numbers do not get to size a bet"
                 if tune.inherited_from else
                 "this league's numbers have not been fitted to its own "
                 "results, so any stake would be Kelly on a borrowed spread")]
        # BOTH size fields in one pass — the bankroll fraction and the
        # unit count. Two calls would have the second overwrite the
        # first's record of what the size would have been.
        chosen = _unstake(chosen, _why,
                          stake_keys=("stake_fraction", "stake_units"))

    # Near-miss report: the 3 closest, with what would need to change.
    misses.sort(key=lambda m: -(m["ev"]))
    near = []
    for m in misses[:3]:
        near.append({**m, "what_would_change":
                     "; ".join(m["fails"][:2]) or "—"})
    # …and EVERY gate miss, compact, for the looser-gates book (ledger.log_prop_near_misses, step AJN): the props this
    # board priced and did not post, in the shape the journal reads. Not a player listed on the injury report (the
    # lineup, not the bar, decides those), not a price in play, not one the record alone held (paper already).
    _not_bar = ("listed ", "in-play", "not expected to play")
    near_rows = [{"player": m.get("player"), "team": m.get("team", ""), "opponent": m.get("opponent", ""),
                  "market": m.get("market"), "side": m.get("side"), "line": m.get("line"),
                  "book": m.get("book", ""), "odds": m.get("odds"), "projection": m.get("projection"),
                  "hit_prob": m.get("p_final"), "edge": m.get("edge"), "recommended": False}
                 for m in misses
                 if not m.get("record_hold")
                 and not any(t in str(f) for f in (m.get("fails") or []) for t in _not_bar)]

    return {
        "sport": tune.key,
        # An uncalibrated league grades but does not bet: its tuning was
        # fitted somewhere else, and borrowed numbers have to earn the
        # right to stake money the same way every other sampler here does.
        "probation": tune.probation,
        "probation_reasons": _why,
        "tuning": {"inherited_from": tune.inherited_from,
                   "calibrated": tune.calibrated, "note": tune.note},
        "picks": chosen,
        "no_qualifying": not chosen,
        "near_misses": near,
        "near_miss_rows": near_rows,
        "counts": {"props_analyzed": len(props), "picks": len(chosen),
                   "near_misses": len(misses), "skipped": len(skips)},
        # WHY each prop died, tallied. The counts above say how many were
        # analyzed and how many survived; the difference was a number with
        # no story attached, which on an empty board is the only thing
        # anybody wants to know. Skips carry their own reason already and
        # near-misses carry the gate they failed — both were computed and
        # then thrown away.
        "gate_census": _census(skips, misses),
        # …and the skips by market (14 December 2026): on the NBA board of that day the books quoted 114 players'
        # threes on both sides and 15 reached Most Likely, every other market keeping most of its quotes, while all
        # 187 of the board's skips were "model and market disagree". Counts and one mean, never a prop.
        "skips_by_market": _skips_by_market(skips),
        "meta": meta or {},
    }


#: Reasons are written as prose for the card ("thin sample — under 3 usable
#: games"), which makes a poor tally key. Collapse to the part before the
#: dash, which is the category.
def _reason_key(text: str) -> str:
    """Shared with CFB, which needs the identical bucketing — the body
    moved to engine/census.reason_key rather than being copied. See it
    for why the digits come out."""
    from ..census import reason_key
    return reason_key(text)


def _skips_by_market(skips: list) -> dict:
    """``{stat: {"skipped", "disagree", "over_gap"}}``: each market's skipped props, how many of them the model and
    market gap killed (`humility_clamp`), and that gap's mean on the over (our over's chance less the market's), so
    a market the board loses to one way of being wrong says which way. ``over_gap`` is None with none killed so."""
    out: dict = {}
    for r in skips:
        st = r.get("stat")
        if not st:
            continue
        e = out.setdefault(st, {"skipped": 0, "disagree": 0, "over_gap": 0.0})
        e["skipped"] += 1
        g = r.get("gap_over")
        if g is not None:
            e["disagree"] += 1
            e["over_gap"] += float(g)
    for e in out.values():
        e["over_gap"] = round(e["over_gap"] / e["disagree"], 3) if e["disagree"] else None
    return dict(sorted(out.items()))


def _census(skips: list, misses: list) -> dict:
    out: dict = {}
    for r in skips:
        k = _reason_key(r.get("why"))
        out[k] = out.get(k, 0) + 1
    for m in misses:
        # The FIRST failure is the one to report: a prop that fails three
        # gates is not three findings, and counting it three times would
        # make the census sum to more than the props analyzed.
        fails = m.get("fails") or ["failed a gate"]
        k = _reason_key(fails[0])
        out[k] = out.get(k, 0) + 1
    return out


# --- shared-schema adapter --------------------------------------------------
# The seven shared pages (Recommended, Edge Board, Scanner, Trending,
# Players, Record) all read one slate shape. This maps Scalpy's cards into
# it WITHOUT changing Scalpy's identity: kind=pick → recommended, grade
# Play; near-miss → Pass with its gate failures as the warnings; skips
# (thin samples) carry no numbers and are dropped. "edge" keeps the shared
# meaning (model probability minus the de-vigged fair), and the humility
# clamp's note rides in the reasons.

def this_season(league: str, vals, dates, today: str | None = None) -> list:
    """The values of the season being played, by each game's date (``dates``
    beside ``vals``, newest first). THE SEASON TILE IS THIS SEASON'S (step AFI,
    2026-11-25): a card read twenty games across two seasons, so in late
    November its "Season" tile held last April's games. A value with no date
    is no season's."""
    import datetime as _dt
    from engine.seasons import season_of
    cur = season_of(league, today or _dt.date.today().isoformat())
    out = []
    for i, v in enumerate(vals):
        d = str(dates[i] if i < len(dates or []) else "")[:10]
        try:
            if d and season_of(league, d) == cur:
                out.append(v)
        except (ValueError, IndexError):
            continue
    return out


def _avg(vals, n=None):
    xs = vals[:n] if n else vals
    return round(sum(xs) / len(xs), 2) if xs else None


#: How many faces the last `shared_recommendations` call actually joined,
#: and how many it looked for. Read by nba_build so a board that quietly
#: stops showing photos says so in the build output instead of being
#: noticed by eye three weeks later.
FACE_JOIN = {"want": 0, "got": 0}


def _norm(name: str) -> str:
    from ..sources.oddsapi import normalize_name
    return normalize_name(name or "")


#: id(assets) → normalised index. Built once per board rather than
#: re-normalising a hundred names for every prop on the slate.
_NORM_CACHE: dict = {}


def _norm_index(assets: dict) -> dict:
    key = id(assets)
    hit = _NORM_CACHE.get(key)
    if hit is None or hit[0] is not len(assets):
        hit = (len(assets), {_norm(n): row for n, row in assets.items()})
        _NORM_CACHE.clear()          # one board at a time; never grows
        _NORM_CACHE[key] = hit
    return hit[1]


def _face(assets, player: str) -> str:
    """This player's headshot URL, or "" — joined on a NORMALISED name.

    THE EXACT LOOKUP FAILED SILENTLY. `player_assets` is keyed by the name
    in ESPN's box score and a recommendation carries the name from the
    odds feed, and the two disagree about apostrophes, accents, periods
    and suffixes — "A'ja Wilson" against "Aja Wilson", "Nneka Ogwumike"
    against "Nneka Ogwumike Jr.". Ethan ingested 100 of 105 WNBA photos on
    2026-08-10 and every card still drew initials.

    `normalize_name` is the join key the rest of this repo already uses
    for exactly this (`records_from_ledger`, `_bet_team`, the settle
    path). It folds case, accents, punctuation and suffixes and nothing
    else — it does NOT fuzzy match, so two different players can never
    collide into one face.
    """
    FACE_JOIN["want"] += 1
    if not assets:
        return ""
    a = assets.get(player)
    if a is None:
        a = _norm_index(assets).get(_norm(player or ""))
    url = (a or {}).get("headshot", "")
    if url:
        FACE_JOIN["got"] += 1
    return url


def _same_line(ln, line: float) -> bool:
    try:
        return abs(float(ln.get("line") if isinstance(ln, dict) else ln.line) - line) < 1e-9
    except (TypeError, ValueError, AttributeError):
        return False


def rung_probs(stat: str, proj: float, alts: list, w: float,
               tune: LeagueTuning = NBA, main_line=None, main_over=None,
               sharp_alts=None) -> dict:
    """``{"14.5": 0.71, ...}`` — the board's number at every distinct rung
    of a prop's alternate ladder, priced EXACTLY as the main line is:
    the model's curve at the rung (`p_over`, negative binomial for the
    low-count stats), the market's live correction, then the humility
    clamp toward the rung's own de-vigged price at the weight the main
    line was clamped at. A rung quoted one-sided is clamped toward the
    main line's market instead (below); a rung the clamp KILLS (model and
    market apart by more than CLAMP_KILL_DIFF) is left out, so
    `likely._best_rung` cannot price it from a football curve instead.
    Keyed the way `_best_rung` looks them up (``f"{line:g}"``).

    A ONE-SIDED RUNG IS CLAMPED TOO (2026-10-29, "think like a pro"). The
    alternate ladders are often quoted one way only ("15+ points"), and
    such a rung used to carry the model's raw number while a two-sided one
    beside it was pulled toward its price. On a board ranked by chance the
    raw numbers took the seats; the credibility bar (`likely._credible`)
    only refuses one past ten points from the rung's own price, and never
    pulls it. Now the main line's de-vigged price (``main_line``,
    ``main_over``: its chance of the over) is read as a mean on this stat's
    own curve (`implied_mean`), and that mean prices the rung: the market's
    number there, clamped toward at the same weight, killed past the same
    gap. The main line, not the rung's own one-way price: a one-way rung
    carries a hold nobody quotes, the main line the thinnest on the board.
    A number some book quotes both ways is read off that quote, whichever
    book came first. With no main price to read, the model's number, as
    before.

    THE SHARP BOOK'S RUNG FIRST (``sharp_alts``, its own ladder): where it
    quotes a number both ways, that quote is the market the rung is clamped
    toward, whatever the other books hang there (`prob.sharp_fair`, the
    same rule as the main line).
    """
    from ..calibrate import calibrated, ladder_key
    from .prob import implied_mean
    # THE LADDER'S OWN TEMPERATURE (2026-11-04): a rung is priced through
    # `<stat>@ladder` when the walk has fitted one, the stat's own key
    # otherwise — see `calibrate.LADDER`. The main line keeps the stat's.
    rung_market = ladder_key(tune.key, stat)
    quotes: dict = {}                                       # key -> (line, over, under)
    for ln in alts or []:
        try:
            line = float(ln.get("line") if isinstance(ln, dict) else ln.line)
        except (TypeError, ValueError, AttributeError):
            continue
        over = ln.get("over_odds") if isinstance(ln, dict) else getattr(ln, "over_odds", 0)
        under = ln.get("under_odds") if isinstance(ln, dict) else getattr(ln, "under_odds", 0)
        try:
            over, under = int(over or 0), int(under or 0)
        except (TypeError, ValueError):
            over, under = 0, 0
        key = f"{line:g}"
        had = quotes.get(key)
        if had is None or (not (had[1] and had[2]) and over and under):
            quotes[key] = (line, over, under)
    mkt_mean = None
    if main_line is not None and main_over is not None and \
            any(not (o and u) for _l, o, u in quotes.values()):
        try:
            mkt_mean = implied_mean(stat, float(main_line), float(main_over), tune)
        except (TypeError, ValueError):
            mkt_mean = None
    out: dict = {}
    for key, (line, over, under) in quotes.items():
        p_model = calibrated(tune.key, rung_market, p_over(stat, proj, line, tune))
        sharp = sharp_fair(stat, line, [s_ for s_ in sharp_alts or []
                                        if _same_line(s_, line)], tune) if sharp_alts else None
        if sharp is not None:
            mkt_over = sharp[0]
        elif over and under:
            mkt_over, _ = devig(over, under)
        elif mkt_mean is not None:
            mkt_over = p_over(stat, mkt_mean, line, tune)
        else:
            out[key] = round(float(p_model), 4)
            continue
        p_final, _note = humility_clamp(p_model, mkt_over, w)
        if p_final is None:
            continue
        out[key] = round(float(p_final), 4)
    return out


def shared_recommendations(props: list[dict],
                           lines_map: dict | None = None,
                           dates_map: dict | None = None,
                           tune: LeagueTuning = NBA,
                           assets: dict | None = None,
                           alt_map: dict | None = None,
                           alt_sharp_map: dict | None = None) -> list[dict]:
    """Every evaluable prop as a shared-schema recommendation dict.

    ``lines_map``: {(player, market): [line dicts]} — the multi-book quotes
    the Scanner needs (Scalpy itself only keeps the best two-way price).
    ``dates_map``: {player: [ISO dates, newest first]} for real log labels.

    ``alt_map`` / ``alt_sharp_map``: {(player, market): [line dicts]} — the
    alternate ladders (2026-09-15) and the sharp books' rungs, carried on
    the row beside `rung_probs`, the board's number at each rung.

    ``assets``: {player: {espn_id, headshot}} from `db.player_assets`, so a
    prop can carry the player's photo. ESPN's box score ships the URL
    beside the athlete and the hoops ingest now stores it; this is only the
    lookup. Absent, every face falls back to the initials avatar — which is
    what the board did before, so an old database is not a broken one.

    ``tune`` is NOT optional in practice. This layer is what the seven
    shared pages actually render, and it used to call ``evaluate_prop``
    with the default — so the WNBA board displayed every prop graded
    against NBA tuning: a 48-minute game, the NBA's gate, no tier bars.
    Scalpy's own ``picks`` were right and the page beside them was not.
    """
    out = []
    for prop in props:
        r = evaluate_prop(prop, tune)
        if r["kind"] == "skip":
            continue
        vals = [float(v) for v in (prop.get("values") or [])]
        dates = (dates_map or {}).get(prop["player"]) or []
        recent3, prior = _avg(vals, 3), _avg(vals[3:]) if len(vals) > 3 else None
        trend, delta = "flat", 0.0
        if recent3 is not None and prior:
            delta = round(recent3 - prior, 2)
            rel = delta / prior if prior else 0.0
            trend = "up" if rel > 0.10 else "down" if rel < -0.10 else "flat"
        pick = r["kind"] == "pick"
        edge = r["p_final"] - r["p_market"]
        grade = "Play" if pick else "Pass"
        warnings = [] if pick else [f"Approval gate: {f}" for f in r.get("fails", [])]
        reasons = [f"Projected {r['proj_minutes']} min × per-minute rate → "
                   f"{r['projection']} {r['market_label'].lower()}",
                   f"Minutes grade {r['minutes_grade']} · blowout risk "
                   f"{r['blowout_prob']:.0%}"]
        if r.get("anchor_note"):
            reasons.append(r["anchor_note"])
        # A BOOK PAYING MORE THAN THE SHARP BOOK'S FAIR (engine/sharpvalue,
        # 2026-10-29): the market's own value at this number, no model in it.
        from ..sharpvalue import note as _sv_note, sharp_value as _sharp_value
        sv = (_sharp_value(r["sharp_over"], (lines_map or {}).get((r["player"], r["market"]), []), r["line"])
              if r.get("sharp_over") is not None else None)
        if sv:
            reasons.append(_sv_note(sv, r.get("sharp_book") or ""))
        if r.get("clamp_note"):
            reasons.append(r["clamp_note"])
        # A teammate ruled out tonight, and what the logs show when he sat
        # (nba_build.lineup_card): the teammate card every league's pick
        # draws, said once — a bullet only where no card came with it.
        if prop.get("lineup_note") and not prop.get("mate_card"):
            reasons.append(prop["lineup_note"])
        opps = list(prop.get("opps") or [])
        homes = list(prop.get("homes") or [])
        # THE SCOUT'S READ (engine/nba/scout): the spots measured to still go
        # wrong after our number, for this card's side. Moves nothing.
        from .scout import read as _scout_read
        scout_flags, scout_notes = _scout_read(prop.get("scout_ctx"), r["market"], r["side"], r["line"])
        # On the Edge card as reasons, "Scout: ..." (Most Likely drops these and
        # reads its own for the side it takes: likely.from_prop).
        reasons += [f"Scout: {t}" for t in scout_notes]
        out.append({
            "player": r["player"], "team": r.get("team", ""),
            "opponent": r.get("opponent", ""),
            "market": r["market"], "market_label": r["market_label"],
            # The designation rides to Most Likely, whose hold reads it
            # (`likely.admissible`); "" for a man nobody listed.
            "injury_status": str(prop.get("injury_status") or ""),
            "position": "", "usage_role": f"minutes {r['minutes_grade']}",
            # Was hardcoded "". The field has been on this record all along
            # and nothing ever filled it, so every NBA and WNBA prop drew
            # the initials avatar while ESPN was handing us the photo URL
            # in the same payload the stat line came from.
            "headshot": _face(assets, r["player"]),
            "side": r["side"], "book": r.get("book", ""),
            "line": r["line"], "odds": r["odds"],
            "projection": r["projection"],
            "proj_low": round(r["projection"] - r["sd"], 1),
            "proj_high": round(r["projection"] + r["sd"], 1),
            "hit_prob": r["p_final"], "fair_prob": r["p_market"],
            # the model's own chance before the humility clamp toward the market, for the Sim Games alone: they read
            # it beside hit_prob to play a man to his posted number (engine/simgameboard.posted). NOT `raw_prob`:
            # Most Likely reads that name as the engine's claim and bars a row on it
            # (tests/test_basketball_most_likely_reaches_the_page.py), and the NBA's rows never carried one.
            "sim_raw_prob": r.get("p_model"),
            "market_source": r.get("market_source", "books"),
            "sharp_value": sv,
            "books_fair": round(r["books_over"] if r["side"] == "OVER" else 1.0 - r["books_over"], 4),
            "edge": round(r["p_final"] - r["p_market"], 4),
            "ev_per_unit": r["ev"],
            # Confidence feeds the site's min-confidence slider (default
            # 6.0). A raw p_final x 10 put real PICKS at 5.5-6.5 — hidden by
            # the default slider on the page that exists to show them. Picks
            # scale 7-9 with edge; passes keep the raw scale (below 7).
            "confidence": (round(7.0 + min(max(edge, 0.0), 0.05) * 40, 1)
                           if pick else
                           round(min(6.9, r["p_final"] * 10), 1)),
            "stake_units": r.get("stake_units", 0.0),
            "grade": grade, "has_market": True,
            "recent_values": vals[:12],
            "trend": trend, "trend_delta": delta,
            "recommended": pick, "warnings": warnings,
            "record_hold": r.get("record_hold"),
            "headline": f"{r['player']} {r['side']} {r['line']:g} {r['market_label']}",
            "summary": (f"Model {r['p_final']:.0%} vs market {r['p_market']:.0%} "
                        f"after the humility clamp — needs {r['break_even']:.0%} "
                        f"to break even at {r['odds']:+d}."),
            "reasons": reasons,
            "all_lines": (lines_map or {}).get((r["player"], r["market"]), []),
            # THE ALTERNATE LADDER (2026-09-15), with the board's number at
            # every rung — see `rung_probs`. Every hoops line is hung at
            # the median, so without a ladder the Most Likely floor refused
            # the whole slate on all five markets.
            "alt_lines": (alt_map or {}).get((r["player"], r["market"]), []),
            "alt_sharp_lines": (alt_sharp_map or {}).get((r["player"], r["market"]), []),
            "rung_probs": rung_probs(
                r["market"], float(r["projection"]),
                (alt_map or {}).get((r["player"], r["market"]), []),
                float(r.get("w", 0.0) or 0.0), tune,
                main_line=r["line"],
                main_over=(r["p_market"] if r["side"] == "OVER" else 1.0 - r["p_market"]),
                sharp_alts=(alt_sharp_map or {}).get((r["player"], r["market"]), [])),
            "logs": [{"week": i + 1,
                      "date": dates[i] if i < len(dates) else "",
                      "opponent": opps[i] if i < len(opps) else "", "value": v,
                      "home": homes[i] if i < len(homes) else 1}
                     for i, v in enumerate(vals[:20])],
            "form": {"last1": _avg(vals, 1), "last3": _avg(vals, 3),
                     "last5": _avg(vals, 5), "last10": _avg(vals, 10),
                     # This season's games only (step AFI): the twenty read
                     # run back into last season's spring for most players.
                     "season": (prop["season_mean"] if prop.get("season_mean") is not None
                                else _avg(this_season(tune.key, vals, dates))), "career": _avg(vals),
                     "vs_opponent": None},
            "mate_card": prop.get("mate_card"),
            "chain": r.get("chain"),
            # The side-free facts rides along, so Most Likely reads the
            # flags for the side and rung it takes (likelyboard).
            "scout_ctx": prop.get("scout_ctx"),
            "scout_flags": scout_flags, "scout_notes": scout_notes,
        })
    # Shared ordering: recommended first, then confidence, then edge.
    out.sort(key=lambda x: (x["recommended"], x["confidence"], x["edge"]),
             reverse=True)
    return out
