"""The probability layer — the math that makes it a model.

A point projection is worthless without a distribution. Every prop gets
P(cross the line), computed from the right shape for the stat:

* points / PRA — normal, CV from the spec's table (a 25-ppg scorer has an
  SD near 7.5; combos are tighter, which is why they're safer); a skewed
  count curve for the NBA's (`SKEWED`, step AKK) is held off, measured;
* rebounds / assists — NEGATIVE BINOMIAL, exact CDF. NBA counting stats
  are overdispersed (variance > mean); Poisson systematically understates
  the tails, and on a .5 line the difference IS the edge;
* threes — wide (CV ~0.5) and computed exactly for low counts;
* steals, blocks, turnovers — the same exact count, never tighter than
  Poisson (`hoops.COUNTS`, 2026-10-14), and so the markets on trial: field
  goals made, free throws made, steals + blocks (`hoops.TRIAL`, 2026-12-14);
* every count curve at the narrower spread measured around our number
  (`COUNT_SPREAD`, step AKN), and the NBA's points and combos and college's
  points on that count curve too (step AKO), once a league's refit has
  fitted on it.

Then the two pieces of discipline that keep the model honest:

* the HUMILITY CLAMP — never bet a raw model number. p_final shrinks
  toward the de-vigged market (default w = 0.28), and any 12+ point
  disagreement with a liquid market kills the bet outright: that means an
  input is wrong, not that we found a goldmine;
* the APPROVAL GATE — p_final must beat break-even by 3 points (5 on
  high-hold markets), EV ≥ 3.5%, price no worse than −250, hold ≤ 10%,
  and a minutes grade better than D. Nothing clears? "No qualifying
  plays" is a correct output, not a failure.

De-vig offers both methods: multiplicative for balanced two-ways, POWER
for skewed markets (alt lines, longshots) — multiplicative mis-prices
longshots by the 2-3 points that flip a bet.
"""

from __future__ import annotations

import math
import os

from ..hoops import NBA, LeagueTuning

SD_CV = {"pts": 0.30, "reb": 0.40, "ast": 0.43, "pra": 0.24,
         "pts_reb": 0.26, "pts_ast": 0.27, "reb_ast": 0.32,    # hoops.COMBOS
         "fg3m": 0.50, "stl": 0.90, "blk": 0.90, "tov": 0.60,
         # The markets on trial (hoops.TRIAL, 14 December 2026): hoops.LeagueTuning's starting values.
         "fgm": 0.38, "ftm": 0.55, "stl_blk": 0.55}
DISCRETE = {"reb", "ast", "fg3m", "stl", "blk", "tov", "fgm", "ftm", "stl_blk"}

#: A NIGHT'S POINTS ARE SKEWED (step AKK, 1 December 2026). Points and the combos holding them were priced on a
#: normal curve (sd = CV x mean), which is symmetric: it gives a 12-point scorer's 5-point night and his 19-point night
#: the same chance. A night's points run right-skewed (a scorer's big nights reach further above his mean than his
#: quiet ones fall below it). Priced instead on the count curve rebounds and assists already read (a negative binomial
#: with the same mean and the same spread, never tighter than Poisson), every NBA player-game of five seasons walked
#: through the board's own projection (engine/hoopsreplay), each curve with its own calibration fitted on the other
#: seasons: the chance at the main line read closer in every season (points 0.26% to 0.49% of the Brier score, the
#: combos 0.15% to 0.57%), and at the ladder's rungs by 0.8% to 5.2%, every rung in every season. College's points
#: read the main line a hair worse in every season on the skewed curve and the WNBA's were mixed, so both keep the
#: normal.
#:
#: HELD (step AKM, 1 December 2026), before it reached the board. That measurement priced both curves at the spreads
#: in engine/hoops.py (points 0.30 x the mean). The live build does not price with those: every build swaps in the
#: spreads it fits from the league's own logs (engine/hoops_fit: each player's game-to-game spread over his mean, the
#: median player), the NBA's points 0.80, PRA 0.66 and the two-stat combos 0.69 to 0.74. At those spreads the count
#: curve leans far harder than a night's points do, and on the same five seasons, each curve with its own calibration
#: fitted on the other seasons, it read the main line worse in every season (points 0.21% to 0.30% of the Brier score,
#: the combos 0.17% to 0.28%) and almost every rung worse. So the NBA keeps the normal. On again without a deploy:
#: ``sudo ./deploy/setenv.sh NBA_SKEWED_POINTS on``.
SKEWED = {"nba": ("pts", "pra", "pts_reb", "pts_ast", "reb_ast")}
SKEWED_ENV = "NBA_SKEWED_POINTS"


def skewed(stat: str, tune: LeagueTuning = NBA) -> bool:
    """Does this league price this stat on the skewed count curve (`SKEWED`; held off, its switch turns it on)?"""
    if os.environ.get(SKEWED_ENV, "off").strip().lower() not in ("on", "1", "yes", "true"):
        return False
    return stat in SKEWED.get(str(getattr(tune, "key", "") or "").lower(), ())

#: THE COUNT CURVE AROUND OUR NUMBER (step AKN, 1 December 2026). Rebounds, assists, threes, steals, blocks and
#: turnovers ride a negative binomial whose spread is the league's fitted CV (engine/hoops_fit: each player's
#: game-to-game spread over his AVERAGE, the median player -- the NBA's rebounds 0.77, assists 0.98, threes 1.07).
#: A pick needs the spread of his night around OUR NUMBER, which already knows his minutes and role, and that is far
#: narrower. Every player-game of five seasons walked through the board's own projection (engine/hoopsreplay), each
#: curve with its own calibration fitted on the other seasons, at the practice line: at a share of the fitted spread
#: (chosen on the other seasons, the same share nearly every time) the main line read closer in every season, on every
#: priced player-game and on the regulars (20+ minutes) alike -- the NBA's rebounds at 0.4 (0.37% to 0.78% of the Brier
#: score), assists at 0.3, their Poisson floor for nearly every projection (0.90% to 1.36%), threes (0.85% to 1.31%),
#: steals (0.34% to 0.54%), blocks (0.32% to 0.55%) and turnovers (0.92% to 1.24%) at 0.5; college's assists at 0.5
#: (0.52% to 0.69%) and threes at 0.6 (0.64% to 0.82%), and the alternate rungs closer too. College's rebounds moved
#: a hair and read the regulars' line worse in two seasons, so they keep the fitted spread.
#:
#: POINTS AND THE COMBOS RIDE IT TOO (step AKO, 1 December 2026). AKK's count curve for points lost at the fitted
#: spread (far too lopsided there) but the bell curve is not the answer either: the same walk, at a share of the fitted
#: spread, read the main line closer than the board's bell curve in every season, on every priced player-game and on
#: the regulars alike -- the NBA's points at 0.2 (0.58% to 1.03% of the Brier score; regulars 0.59% to 0.84%), PRA,
#: points-rebounds and rebounds-assists at 0.25 and points-assists at 0.2 (0.32% to 0.81%; 0.32% to 0.77%), college's
#: points and PRA at 0.25 (0.09% to 0.29%; 0.05% to 0.22%), the rungs by 0.3% to 4.6%. That is the count curve's
#: Poisson floor for nearly every projection (any share at or below it read the same), and the gain is its shape: a
#: bell curve that narrow read far worse. ``QB_NBA_COUNT_SPREAD`` / ``QB_CBB_COUNT_SPREAD`` (0 or 1) decide outright
#: on the box.
COUNT_SPREAD = {"nba": {"reb": 0.4, "ast": 0.3, "fg3m": 0.5, "stl": 0.5, "blk": 0.5, "tov": 0.5,
                        "pts": 0.2, "pra": 0.25, "pts_reb": 0.25, "pts_ast": 0.2, "reb_ast": 0.25},
                "cbb": {"ast": 0.5, "fg3m": 0.6, "pts": 0.25, "pra": 0.25}}
#: Each league's switch (engine/nba/switches): on only after that league's weekly refit has fitted its calibration on
#: the narrower curve -- the narrow curve through a calibration fitted on the wide one read worse than today's board.
COUNT_SWITCH = {"nba": "count", "cbb": "count_cbb"}


def count_share(stat: str, tune: LeagueTuning = NBA) -> float | None:
    """The share of the fitted spread this league's count curve prices ``stat`` at (`COUNT_SPREAD`), or None: the
    fitted spread itself (an unmeasured league or stat, its switch not yet thrown by a refit, or corrections loaded
    in this process that were not fitted on it). A setting on the box -- or the refit's own, which fits on it --
    decides outright."""
    league = str(getattr(tune, "key", "") or "").lower()
    k = COUNT_SPREAD.get(league, {}).get(stat)
    if not k:
        return None
    from .switches import env_says, is_on
    said = env_says(COUNT_SWITCH[league])
    if said is not None:
        return float(k) if said else None
    if not is_on(COUNT_SWITCH[league]):
        return None
    from .. import calibrate
    return float(k) if abs(calibrate.count_share_for(league, stat) - float(k)) < 1e-9 else None


# RE-TUNED 2026-07-29 (same audit as the NFL/MLB tier re-tune): the old
# pairing (w=0.28, gate 3.0pts over break-even) was mathematically closed —
# the largest clamped edge the model could EVER produce was
# 0.28 × 0.12 = 3.36pts vs fair, which is ~0.9pts over a −110 break-even
# against a 3.0pt requirement. No combination of line and price could
# yield a pick at standard juice; verified by grid search. w=0.45 keeps
# the market dominant (most of any disagreement is still assumed to be
# our error) and 2.0pts over break-even still demands the model beat the
# price by nearly a full vig — but the door now physically opens.
CLAMP_W_DEFAULT = 0.45
CLAMP_KILL_DIFF = 0.12
GATE_EDGE_PTS = 0.02
GATE_EDGE_PTS_HIGH_HOLD = 0.04
GATE_MIN_EV = 0.035
GATE_WORST_PRICE = -250
GATE_MAX_HOLD = 0.10
HIGH_HOLD = 0.08


def _phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2)))


def _dec(odds: int) -> float:
    return 1.0 + (100.0 / abs(odds) if odds < 0 else odds / 100.0)


def break_even(odds: int) -> float:
    return round(1.0 / _dec(odds), 4)


def spread_on() -> bool:
    """The projection-following spread (`hoops.LeagueTuning.sd_power`): the
    stored calibration curves were fit on the one-CV spread, so it goes on
    with an NBA refit. ``QB_NBA_SPREAD`` decides when the box sets it; else
    the box's own check and refit do (engine/nba/switches)."""
    from .switches import is_on
    return is_on("spread")


def _power_sd(stat: str, mean: float, tune: LeagueTuning):
    """The projection-following SD, sqrt(a × mean^c), or None for the CV."""
    ac = (getattr(tune, "sd_power", None) or {}).get(stat)
    if not ac or not spread_on() or mean <= 0:
        return None
    a, c = ac
    return math.sqrt(float(a) * float(mean) ** float(c))


def sd_for(stat: str, mean: float, tune: LeagueTuning = NBA) -> float:
    sd = _power_sd(stat, mean, tune)
    if sd is not None:
        return max(0.1, sd)
    return max(0.1, tune.sd_cv.get(stat, 0.35) * mean)


def p_over_normal(proj: float, line: float, sd: float) -> float:
    return 1.0 - _phi((line - proj) / sd)


def _negbin_pmf(k: int, r: float, p: float) -> float:
    # P(X = k) for NB(r successes, prob p), mean r(1-p)/p.
    return math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)
                    + r * math.log(p) + k * math.log(1.0 - p))


def p_over_negbin(mean: float, line: float, cv: float) -> float:
    """Exact P(X > line) under negative binomial with SD = cv × mean.
    Falls back to Poisson-like shape when the target variance ≤ mean.

    A mean of zero is a man who recorded none of the stat in any game
    his window holds — a guard's blocks over the few games whose box
    carried them, a centre's threes — and no count above zero is possible
    under it. The arithmetic below divides by zero there, and nothing
    above `evaluate_prop` catches it, so one such prop would have stopped
    the whole slate (found 2026-10-14 by the fitters' walk, before any
    did). Zero is the limit the formula runs to; the humility clamp then
    refuses the disagreement."""
    if mean <= 0:
        return 0.0
    var = (cv * mean) ** 2
    if var <= mean + 1e-9:
        var = mean * 1.0001
    r = mean * mean / (var - mean)
    p = r / (r + mean)
    k_line = int(math.floor(line))          # P(X ≥ k_line+1) for .5 lines
    cdf = 0.0
    for k in range(0, k_line + 1):
        cdf += _negbin_pmf(k, r, p)
    return max(0.0, min(1.0, 1.0 - cdf))


def p_over(stat: str, proj: float, line: float,
           tune: LeagueTuning = NBA) -> float:
    """P(stat crosses the line), exact for low-count discrete stats —
    normal approximation there is off by the 2-4 points that ARE the edge."""
    psd = _power_sd(stat, proj, tune)
    cv = psd / proj if psd is not None else tune.sd_cv.get(stat, 0.35)
    share = count_share(stat, tune) if psd is None else None
    if share:
        # The count curve at its measured share of the fitted spread (steps AKN, AKO): the counts, and the NBA's
        # points and combos too, whatever the line.
        return round(p_over_negbin(proj, line, cv * share), 4)
    if (stat in DISCRETE and line < 25) or skewed(stat, tune):
        return round(p_over_negbin(proj, line, cv), 4)
    return round(p_over_normal(proj, line, sd_for(stat, proj, tune)), 4)


def implied_mean(stat: str, line: float, q_over: float,
                 tune: LeagueTuning = NBA) -> float | None:
    """The mean at which this stat's curve (`p_over`) gives the over
    ``q_over`` at ``line``: a market's price read as a projection on our own
    scale. None when the price sits outside what the curve can reach."""
    if not (0.02 < q_over < 0.98) or line <= 0:
        return None
    lo, hi = 0.01, max(3.0 * line, line + 15.0)
    if p_over(stat, hi, line, tune) < q_over or p_over(stat, lo, line, tune) > q_over:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if p_over(stat, mid, line, tune) < q_over:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --- market math ------------------------------------------------------------
def devig_multiplicative(odds_a: int, odds_b: int) -> tuple[float, float]:
    qa, qb = 1.0 / _dec(odds_a), 1.0 / _dec(odds_b)
    return qa / (qa + qb), qb / (qa + qb)


def devig_power(odds_a: int, odds_b: int) -> tuple[float, float]:
    """Power-method de-vig: solve q_a^k + q_b^k = 1. The right method for
    skewed markets — multiplicative shortchanges the longshot side."""
    qa, qb = 1.0 / _dec(odds_a), 1.0 / _dec(odds_b)
    lo, hi = 0.5, 10.0
    for _ in range(80):
        k = (lo + hi) / 2.0
        s = qa ** k + qb ** k
        if s > 1.0:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2.0
    return qa ** k, qb ** k


def market_hold(odds_a: int, odds_b: int) -> float:
    return round(1.0 / _dec(odds_a) + 1.0 / _dec(odds_b) - 1.0, 4)


def devig(odds_a: int, odds_b: int) -> tuple[float, float]:
    """Method chosen by shape: balanced → multiplicative, skewed → power."""
    if abs(abs(odds_a) - abs(odds_b)) >= 60 or odds_a > 130 or odds_b > 130:
        return devig_power(odds_a, odds_b)
    return devig_multiplicative(odds_a, odds_b)


# --- the sharp book ----------------------------------------------------------
#: How far a sharp quote at ANOTHER number may sit from ours, in the stat's
#: own units, and still be read across through the curve (`sharp_fair`): a
#: point or two on a scorer's line, a point on a count. Past that, the
#: books' own pair, as before.
SHARP_SHIFT_MAX = {"pts": 2.0, "pra": 2.0, "pts_reb": 2.0, "pts_ast": 2.0}
SHARP_SHIFT_DEFAULT = 1.0


def sharp_fair(stat: str, line: float, sharp_lines,
               tune: LeagueTuning = NBA) -> tuple[float, float, str] | None:
    """``(p_over, sharp_line, book)``: the sharp book's chance of the over
    at ``line``, vig out, or None.

    THE MARKET A PRO TRUSTS (2026-10-29, Ethan: "think like a pro sports
    better ... use the data and resources we have"). The football boards
    price a prop against the sharp book first (`betting.sharp_anchor_for`);
    the NBA board pulled the same book's quotes (`oddsapi.SHARP_BOOKS`)
    and never read them, so its humility clamp leaned on the retail books'
    best two prices, a pair no single book offers and the one most moved
    by whichever book is slowest. Off the sharp book's two-way quote at
    ``line`` when it has one; else its nearest two-way number within
    SHARP_SHIFT_MAX, read as a mean on this stat's own curve
    (`implied_mean`) and priced at ``line``. A pair holding more than
    GATE_MAX_HOLD, or less than nothing, is no market and is not read."""
    best = None
    for ln in sharp_lines or []:
        try:
            if isinstance(ln, dict):
                at, over, under, book = ln.get("line"), ln.get("over_odds"), ln.get("under_odds"), ln.get("book")
            else:
                at, over, under, book = ln.line, ln.over_odds, ln.under_odds, getattr(ln, "book", "")
            at, over, under = float(at), int(over or 0), int(under or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if abs(over) < 100 or abs(under) < 100:
            continue
        if not (0.0 < market_hold(over, under) <= GATE_MAX_HOLD):
            continue
        gap = abs(at - float(line))
        if gap > SHARP_SHIFT_MAX.get(stat, SHARP_SHIFT_DEFAULT) + 1e-9:
            continue
        if best is None or gap < best[0]:
            best = (gap, at, over, under, str(book or "the sharp book"))
    if best is None:
        return None
    gap, at, over, under, book = best
    p, _ = devig(over, under)
    if gap > 1e-9:
        mean = implied_mean(stat, at, p, tune)
        if mean is None:
            return None
        p = p_over(stat, mean, float(line), tune)
    return round(float(p), 4), at, book


# --- the discipline ---------------------------------------------------------
def humility_clamp(p_model: float, p_market: float,
                   w: float = CLAMP_W_DEFAULT) -> tuple[float | None, str]:
    """(p_final, note) — or (None, why) when the disagreement kills it."""
    diff = abs(p_model - p_market)
    if diff > CLAMP_KILL_DIFF:
        return None, (f"model and market disagree by {diff:.0%} — that means "
                      f"an input is wrong, not a goldmine. No bet; re-audit.")
    return (round(w * p_model + (1.0 - w) * p_market, 4),
            f"clamped toward market (w={w:g})")


def required_edge(stat: str, hold: float, tune: LeagueTuning = NBA,
                  high_hold_market: bool = False) -> float:
    """The post-clamp edge this market has to clear.

    A league that declares market tiers uses them; one that doesn't keeps
    the original points-based bar. That split is deliberate — the WNBA spec
    raised its own minimums, and applying its numbers to the calibrated NBA
    board would be re-tuning a working model on another league's say-so.
    """
    tier = (tune.market_tier or {}).get(stat)
    if tier is not None and tune.tier_min_edge:
        return tune.tier_min_edge.get(tier, max(tune.tier_min_edge.values()))
    return (GATE_EDGE_PTS_HIGH_HOLD if (high_hold_market or hold > HIGH_HOLD)
            else GATE_EDGE_PTS)


def approval_gate(p_final: float, odds: int, hold: float,
                  minutes_grade: str, high_hold_market: bool = False,
                  stat: str = "", tune: LeagueTuning = NBA) -> list[str]:
    """Every reason this bet fails the gate; empty list = approved."""
    fails: list[str] = []
    be = break_even(odds)
    need = required_edge(stat, hold, tune, high_hold_market)
    if p_final - be < need:
        # .1%, not .0% — the tier bars are 3.0/4.5/6.5, and rounding to
        # whole percent printed the 6.5% bar as "6%".
        fails.append(f"edge {p_final - be:+.1%} < required {need:.1%} over "
                     f"break-even {be:.1%}")
    ev = p_final * (_dec(odds) - 1.0) - (1.0 - p_final)
    if ev < GATE_MIN_EV:
        fails.append(f"EV {ev:+.1%} < +3.5%")
    if odds < GATE_WORST_PRICE:
        fails.append(f"price {odds} worse than −250")
    if hold > GATE_MAX_HOLD:
        fails.append(f"hold {hold:.1%} > 10%")
    if minutes_grade == "D":
        fails.append("minutes grade D — no bet, full stop")
    return fails


def ev_per_unit(p: float, odds: int) -> float:
    return round(p * (_dec(odds) - 1.0) - (1.0 - p), 4)
