"""Betting model.

Turns a projection into a bettable recommendation: it shops for the best line,
computes the model's hit probability, measures the edge against the book's
de-vigged price, sizes a stake with a fractional-Kelly rule, and rolls
everything into a 0–10 confidence score.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Prop, PASS_TD, PASS_INT, RECEPTIONS, FG_MADE, KICK_PTS, TACKLES_AST
from .projection import Projection
from .odds import (BestLine, best_over_line, best_under_line, consensus_fair,
                   devig_two_way, expected_value, is_quotable)
from .statmath import prob_over, prob_over_discrete, clamp
from .calibrate import apply_temperature, calibrated

# --- calibration guards -----------------------------------------------------
# The prop model is not yet calibrated to real outcomes, and live feeds
# sometimes attach a mismatched/one-sided line. Two guards keep the output
# honest:
#   1. shrink the model's probability toward the market price, so a raw edge is
#      damped to a realistic size while the model is still uncalibrated, and
#   2. treat a raw edge beyond MAX_CREDIBLE_EDGE (or a placeholder "proxy" line)
#      as a data error, not alpha — in an efficient prop market a 20%+ edge is
#      always bad data. Those are graded Pass instead of shown as strong plays.
MARKET_SHRINK = 0.5
MAX_CREDIBLE_EDGE = 0.10


def temper_edge(hit_raw: float, fair: float, book: str,
                allow_synthetic_line: bool = False,
                shrink: float | None = None) -> tuple[float, float, bool]:
    """Shrink the model probability toward the market and judge credibility.

    Returns ``(hit, edge, credible)`` where ``hit`` is the tempered win
    probability, ``edge = hit - fair``, and ``credible`` is False when the line
    is a placeholder or the raw disagreement is implausibly large.

    ``shrink`` is the §3 haircut — how much of a raw disagreement with the
    market we trust. It scales by market tier (see engine.quality): Tier 1
    keeps half, Tier 3 keeps under a third, because most of a big raw edge in
    a noisy market is model error. Defaults to the flat MARKET_SHRINK for
    callers that don't tier (the backtest harness, older tests).

    ``allow_synthetic_line`` is for the backtest harness, which deliberately
    prices against a naive baseline line rather than a real book — there a
    "proxy" line is the point of the exercise, not a data error.
    """
    if shrink is None:
        shrink = MARKET_SHRINK
    hit = clamp(fair + shrink * (hit_raw - fair), 1e-6, 1.0 - 1e-6)
    real_line = allow_synthetic_line or (book or "").lower() != "proxy"
    credible = real_line and abs(hit_raw - fair) <= MAX_CREDIBLE_EDGE
    return hit, hit - fair, credible


@dataclass
class Recommendation:
    player: str
    team: str
    opponent: str
    market: str
    side: str                 # "OVER" or "UNDER" — whichever side has the edge
    book: str
    line: float
    odds: int
    projection: float
    proj_low: float
    proj_high: float
    hit_prob: float
    fair_prob: float          # book's de-vigged implied probability
    edge: float               # hit_prob - fair_prob
    ev_per_unit: float
    confidence: float         # quality / 10 — one score, two displays
    stake_units: float
    grade: str                # "A+" / "A" / "B+" / "Pass" — no Leans (§10)
    reasons: list[str] = field(default_factory=list)
    trend: str = "flat"
    #: Model probability minus the break-even implied by the PRICE WE CAN
    #: ACTUALLY GET — the number Kelly sizes on, and the one that decides
    #: whether a bet makes money. `edge` above is measured against the
    #: de-vigged fair, so it is systematically larger: the gap between
    #: them is the juice. A board showing only `edge` advertises +4.3%
    #: on a bet whose real margin over the offered price is 0.6 points,
    #: which is exactly why the stakes beside it looked arbitrary
    #: (Ethan, 2026-08-12: "It doesn't make any sense and feels random").
    net_edge: float = 0.0
    #: WHICH RULE SET THE STAKE — "quarter-Kelly on the price offered",
    #: a price-band cap, a grade cap, the floor, or the slate's exposure
    #: scaling appended downstream. When a cap binds, the stake stops
    #: carrying information about the edge, and the board has to say so.
    stake_basis: str = ""
    quality: int = 0          # the unified 0–100 grade (engine.quality)
    tier: int = 2             # §8 market tier
    volatility: str = "HIGH"  # LOW / MEDIUM / HIGH / EXTREME
    # False when no real book line was available and the "line" is the engine's
    # own proxy. There is nothing to have an edge *against* in that case, so the
    # edge is reported as zero rather than as a number that looks like alpha.
    has_market: bool = True
    #: The model's UNTEMPERED probability for ``side``, before temper_edge
    #: shrinks it toward the market. ``hit_prob`` above is what we BET on
    #: and is the right number everywhere a price is involved; this is the
    #: number the calibration fitter has to learn on, because the fitted
    #: correction is applied to the raw probability inside the evaluator.
    #: Fitting the tempered one and correcting the raw one is fitting a
    #: different quantity than you correct — see engine/backtest.py.
    #:
    #: ON A SHARP-ANCHORED CARD this is still the MODEL's number for the
    #: side, while ``hit_prob`` is the sharp book's fair. It is the only
    #: model opinion the card carries as a number, and the Most Likely
    #: board reads it (`likely.from_prop`).
    raw_prob: float = 0.0
    #: The FIELD's de-vigged fair for the over, and how many books it is,
    #: at pick time. Evidence only — nothing prices from it.
    #:
    #: `fair_prob` above is de-vigged from the book being bet, so the
    #: benchmark moves with the outlier: shopping selects the price
    #: furthest from the field, and that same price defines what "fair"
    #: means. Whether that costs anything is a question for the record,
    #: and the record can only answer it if the field is captured at the
    #: moment the pick was made — reconstructing it afterwards from
    #: snapshots is a different, looser number. See bookcheck.py.
    fair_consensus: float | None = None
    consensus_books: int = 0
    #: PRICED FROM THE SHARP BOOK'S PAIR, NOT FROM THE MODEL. When the
    #: sharp reference book quotes this prop two ways at the same line as
    #: the shopped soft quote, `hit_prob` is the sharp book's de-vigged
    #: probability for `side`, `fair_prob` is the soft price's implied
    #: probability, and the edge between them is one book disagreeing
    #: with a sharper one — the policy every game market on the football
    #: and baseball boards already stakes on. The model's number rides
    #: along as context. See `sharp_anchor_for`.
    sharp_anchored: bool = False
    sharp_fair: float | None = None
    #: ON PAPER, NOT POSTED (engine/paperhold; Ethan, 2026-11-15: "we should
    #: only be recording paper bets and not posting the bets so we can still
    #: learn"). The record's own refusal (losspatterns.veto: a slice the
    #: journal convicted, a stopped shelf, a confirmed hypothesis) when it is
    #: the ONLY gate the pick failed — the bet we would otherwise have posted.
    #: It is journaled on paper (ledger.log_recommendations, category
    #: ``edge_held``) and graded, so the slice keeps a record to come back on.
    record_hold: str | None = None


#: THE TWO REASONS THAT REFUSE THE BET, named rather than inlined.
#:
#: They used to be string literals at their insert sites, which made them
#: invisible to anything that wanted to ask "is this reason a refusal or a
#: point in the pick's favour". The front end has to answer exactly that —
#: `NEG_REASON` in web/js/app.js decides whether a bullet renders as a
#: green tick or a struck-through negative — and it answered by matching
#: a hand-kept list of keywords that neither of these strings contained.
#:
#: So a card told a reader FOUR TIMES that nothing here was bettable, with
#: two of those four wearing the same green tick as "Dome game — no
#: weather impact". Reported 2026-08-30 from a live Puka Nacua card.
#:
#: Named constants make them referenceable, and `tests/test_refusals.py`
#: asserts every one of them is classified as a refusal — so the next
#: string added here fails the suite instead of shipping as an
#: endorsement.
UNRELIABLE_CALIBRATION_REASON = (
    "This market's calibration fit hit the edge of its search range — the "
    "model can't price it reliably, so nothing here is bettable until it's "
    "fixed")
NO_CREDIBLE_EDGE_REASON = (
    "No credible market edge — no real book line to price against")
#: THE OTHER WAY `credible` IS FALSE, and it wore the sentence above for a
#: month. Ethan, 2026-09-02, from an Amon-Ra St. Brown card quoted at
#: FanDuel −114 with the line and the price on the card: "No credible
#: market edge — line unavailable or price looks off". The line was
#: available and the price was fine; what had happened was the model's
#: raw read disagreeing with the market by more than MAX_CREDIBLE_EDGE,
#: which §2.5 treats as OUR error rather than found money. A refusal that
#: names the wrong cause sends the reader hunting for a bug in the feed.
IMPLAUSIBLE_EDGE_REASON = (
    "Model disagrees with the market by more than 10 points — treated as a "
    "modelling or data error, not an edge, so this is not staked")

#: A price that cannot belong to the number beside it. Deliberately NOT
#: NO_CREDIBLE_EDGE_REASON ("line unavailable"), which this board spent
#: 2026-09-02 learning not to say about a line that is plainly there, and
#: deliberately not IMPLAUSIBLE_EDGE_REASON either: that one blames our
#: model, and here the arithmetic points at the quote.
MISPOSTED_QUOTE_REASON = (
    "The price posted beside this number cannot be a price for it — treated "
    "as a bad quote, not an edge, so this is not staked or ranked")

#: THE SAME GAP WHEN THE MARKET AGREES ON THE NUMBER. Quinshon Judkins,
#: 2026-09-25: five sportsbooks at 58.5–59.5, our projection 31.5, and the
#: card said "the price posted beside this number cannot be a price for
#: it". Five books do not mis-post the same number; the arithmetic points
#: at us. Said with both numbers so a reader can judge which is wrong.
MODEL_OFF_MARKET_REASON = (
    "Our number ({ours:g}) is far from the market's ({theirs:g}, {n} books "
    "agree) — the gap is ours to explain, not an edge, so this is not staked "
    "or ranked")
#: How many sportsbooks must hang the number before the gap is ours.
MARKET_AGREES_BOOKS = 2

#: Every reason string that means "we are not betting this". Anything
#: added above belongs here, and the suite checks that it is.
REFUSAL_REASONS = (UNRELIABLE_CALIBRATION_REASON, NO_CREDIBLE_EDGE_REASON,
                   IMPLAUSIBLE_EDGE_REASON, MISPOSTED_QUOTE_REASON,
                   MODEL_OFF_MARKET_REASON)


def market_agreement(lines) -> tuple[int, float | None]:
    """(sportsbooks hanging the market's number, that number) — the
    exchanges' ladders left out, as in `odds.market_field`."""
    from .odds import is_exchange, market_centre, market_field
    field = [ln for ln in market_field(lines) if not is_exchange(ln.book)]
    return len({ln.book for ln in field}), market_centre(field)


#: How far a book's de-vigged price may sit from the model's own
#: probability FOR THE NUMBER IT IS POSTED AGAINST before the quote stops
#: being a price for that number at all.
#:
#: Ethan, 2026-09-02, from a phone: "How is a under 4.5 bases -200".
#: theScore Bet showed Zack Gelof UNDER 4.5 Total Bases at -200 against a
#: 1.7 projection and a log reading 0/10 cleared 4.5. Our ingest is
#: faithful — `sources.oddsapi.parse_event_lines` keys the over and the
#: under on the same `(player, point)` outcome, `best_under_line` carries
#: `ln.line` and `ln.under_odds` off one row, and nothing downstream
#: rewrites either — so the number came off the book that way. The pair
#: de-vigs to 37/63 at a 5.8% hold, which is a real quote for a line near
#: 2.5, printed against 4.5. P(under 4.5) on that projection is ~96%.
#:
#: THIS IS A DIFFERENT QUESTION FROM MAX_CREDIBLE_EDGE, which is why it
#: is a second constant and not a wider first one. That bar asks "do we
#: disagree with this price too much to bet it?" and answers Pass — the
#: price is real and our number may be the wrong one, so the card still
#: shows the market. This bar asks "is this a price for this line at
#: all?", and past it the answer is no: no book prices a 96% event at
#: -200, so the number beside the line is not the market's opinion about
#: that line and must not be published as one.
#:
#: 0.25 sits well clear of MAX_CREDIBLE_EDGE (0.10) on purpose. Nothing
#: bettable is lost — everything past 10 points is already refused — so
#: the only rows this can reach are ones already ungraded, and the width
#: keeps an honest-but-badly-modelled market from being called corrupt.
IMPLAUSIBLE_QUOTE_GAP = 0.25


def quote_prices_its_line(side: str, best, p_over_at,
                          gap: float = IMPLAUSIBLE_QUOTE_GAP) -> bool:
    """Is this quote a price for the number it is posted against?

    ``best`` is a :class:`odds.BestLine`, whose ``fair_prob`` is already
    the de-vigged probability of ``side`` at ``best.line`` — so the
    comparison is the book's own opinion about this line against ours.

    The shop is what makes this necessary rather than merely tidy.
    ``best_under_line`` prefers the HIGHEST line on the board and calls it
    more cushion; a book that posts 4.5 while carrying a 2.5 price is
    therefore SELECTED, exactly the way a dead-zone -97 used to win on
    "highest odds" until `is_quotable` stopped shopping it. A mis-posted
    number does not sit quietly at the bottom of the board — it goes
    straight to the top.
    """
    p_over = clamp(p_over_at(best.line), 1e-6, 1.0 - 1e-6)
    model = p_over if side == "OVER" else 1.0 - p_over
    return abs(model - best.fair_prob) <= gap


def _confidence_score(edge: float, hit_prob: float, proj: Projection,
                      trend_align: float = 0.0) -> float:
    """How much do we trust THIS EDGE ESTIMATE, on a 0–10 scale?

    Note what is deliberately absent: the absolute win probability. An
    earlier version paid up to 2.5 points simply for a high hit
    probability, which no plus-money bet can ever earn — a ~2.5-point
    handicap applied to every underdog before a shred of evidence was
    weighed. That is a category error (confidence in an estimate is not
    the same thing as the estimate being large), and it pointed exactly
    the wrong way: this journal measured favourites at 45.7% against a
    66.9% break-even while underdogs came in ahead of theirs.

    So the score is now built only from things that actually bear on
    whether the edge is real: its size, the sample and variance behind
    the projection, and whether it runs with or against recent form.
    ``hit_prob`` is kept in the signature for callers and future use.

    PROVISIONAL weighting — the August backtest should re-fit it."""
    # Edges are tempered toward the market (see temper_edge), so the credible
    # range is a few percent — a 4.5% tempered edge earns full weight here.
    edge_component = clamp(edge / 0.045, 0.0, 1.0) * 6.5          # up to 6.5

    # Data-quality discount: thin samples and high relative variance cost points.
    games = proj.form.sample_games
    sample_q = clamp(games / 8.0, 0.3, 1.0)
    rel_var = proj.std / proj.mean if proj.mean > 0 else 1.0
    var_q = clamp(1.0 - (rel_var - 0.30), 0.4, 1.0)
    quality = 2.5 * sample_q * var_q                              # up to 2.5

    total = edge_component + quality + trend_align
    return round(clamp(total, 0.0, 10.0), 1)


def _trend_alignment(side: str, trend: str) -> float:
    """Confidence nudge for betting with — or against — the player's trend.

    Backing an OVER on a cooling player (or an UNDER on a heating one) fights
    the direction of recent form and takes a real haircut; riding the trend
    earns a small bonus. This is the piece that makes the model stop
    recommending a name that has stopped producing."""
    if trend == "flat":
        return 0.0
    with_trend = (side == "OVER" and trend == "up") or (side == "UNDER" and trend == "down")
    against_trend = (side == "OVER" and trend == "down") or (side == "UNDER" and trend == "up")
    if with_trend:
        return 0.5
    if against_trend:
        return -1.2
    return 0.0


def pick_side(lines, p_over_at, hold: float | None = None,
              allow_under: bool = True):
    """Shop both sides and return the one with the larger edge.

    ``p_over_at(line) -> P(stat > line)`` is supplied by the caller so each
    sport prices with its own distribution (normal, discrete, Poisson…).
    Returns ``(side, best_line, win_prob, fair_prob, edge)`` where ``win_prob``
    is the probability the chosen bet cashes.

    ``hold`` is the MEASURED one-sided hold for this market, passed down
    to the de-vig. It matters only on a market quoted one side — every
    scorer prop — where the fair price is an assumption until something
    measures it. Without this the long-shot board priced those props off
    `holdwatch`'s measurement and this board could not see it, so the
    same prop carried two different fair prices depending on the page."""
    from .odds import devig_two_way

    def _prices_its_line(ln, side: str) -> bool:
        """``quote_prices_its_line`` for a raw quote, before it is shopped."""
        fair_over, fair_under = devig_two_way(ln.over_odds, ln.under_odds, hold)
        p = clamp(p_over_at(ln.line), 1e-6, 1.0 - 1e-6)
        model = p if side == "OVER" else 1.0 - p
        fair = fair_over if side == "OVER" else fair_under
        return abs(model - fair) <= IMPLAUSIBLE_QUOTE_GAP

    # THE MARKET'S NUMBER FIRST, judged on every quote. Filtering by our
    # model before this left only the exchange rung that agreed with a
    # model far off the market (odds.market_field).
    from .odds import market_field
    lines = market_field(lines)

    # A quote that cannot be a price for its own number does not get to win
    # the shop. Same shape as `best_over_line`'s dead-zone filter: prefer the
    # quotes that are real, and fall back to the full field when none are, so
    # a market where every book looks wrong still returns a line to display —
    # the caller's `has_market` is what refuses to price it.
    real_over = [ln for ln in lines if _prices_its_line(ln, "OVER")]
    over = best_over_line(real_over or lines, hold)

    # A market quoted Over-only (home runs, most scorer props) has no under
    # to bet: never price the side that doesn't exist. A pair that fails
    # the sanity check is the same case wearing a fake price — the
    # backtests and the longshot board both filtered these and this path
    # did not, which is how a placeholder -110 "no homer" beat a real
    # +850 over on its own fabricated edge. ``allow_under=False`` is for
    # markets whose under is not a product at all (a rare-event ladder's
    # "won't happen" side), whatever the feed recorded.
    from .odds import pair_is_sane
    two_sided = [ln for ln in lines if ln.under_odds
                 and pair_is_sane(ln.over_odds, ln.under_odds)]
    if not two_sided or not allow_under:
        return choose_side(over, None, p_over_at)
    real_under = [ln for ln in two_sided if _prices_its_line(ln, "UNDER")]
    under = best_under_line(real_under or two_sided, hold)
    return choose_side(over, under, p_over_at)


def choose_side(over, under, p_over_at):
    """`pick_side`'s last step: the shopped over and under (None: the
    market has no under to bet) priced by ``p_over_at``, and the side with
    the larger edge, as ``(side, best_line, win_prob, fair_prob, edge)``."""
    p_over_at_over = clamp(p_over_at(over.line), 1e-6, 1.0 - 1e-6)
    over_edge = p_over_at_over - over.fair_prob
    if under is None:
        return "OVER", over, p_over_at_over, over.fair_prob, over_edge

    p_over_at_under = clamp(p_over_at(under.line), 1e-6, 1.0 - 1e-6)
    under_win = 1.0 - p_over_at_under
    under_edge = under_win - under.fair_prob

    if over_edge >= under_edge:
        return "OVER", over, p_over_at_over, over.fair_prob, over_edge
    return "UNDER", under, under_win, under.fair_prob, under_edge


def shop_one(lines, hold: float | None = None, allow_under: bool = True):
    """`pick_side`'s shop for a field of ONE quote, as ``(over, under or
    None)`` for `choose_side`. With one quote the model cannot change what is
    shopped — the implausible-quote filter keeps that quote or falls back to
    the field, which is that quote — so the shop is done once, whatever the
    model says. The fitters' walk prices every game against one proxy quote,
    and the recency dial asks its side 21 times a game (`logwalk.walk_pairs`).
    Raises ValueError for any other field: `pick_side` is the shop there."""
    from .odds import market_field, pair_is_sane
    lines = market_field(lines)
    if len(lines) != 1:
        raise ValueError(f"shop_one shops one quote, not {len(lines)}")
    over = best_over_line(lines, hold)
    two_sided = [ln for ln in lines if ln.under_odds
                 and pair_is_sane(ln.over_odds, ln.under_odds)]
    if not two_sided or not allow_under:
        return over, None
    return over, best_under_line(two_sided, hold)


def apply_selection(hit: float, edge: float, sport: str) -> tuple[float, float]:
    """Apply the measured selection haircut to a claim and its edge.

    See engine/selectionfit.py for what is being corrected and why the
    per-market calibrators could not see it. Two properties matter here:

    * It runs AFTER ``pick_side``. The haircut can shrink a bet out of
      existence but never turn an OVER into an UNDER — changing sides on
      a bias correction would be a different model, not a corrected one.
    * ``edge`` moves by exactly the same amount as ``hit``, because edge
      is ``hit − fair`` and the haircut does not touch the market's fair.
      Re-deriving it any other way is how a board ends up advertising a
      headline edge its own stake no longer agrees with.

    No store on disk (fresh clone, CI, a journal under the floor) → the
    shift is 0.0 and both numbers come back untouched.
    """
    from .selectionfit import apply_haircut
    cut = apply_haircut(sport, hit)
    return cut, edge + (cut - hit)


def net_edge(hit: float, odds: int) -> float:
    """Model probability minus the break-even implied by the REAL price.

    This is the number that decides whether a bet makes money. Beating
    the de-vigged "fair" probability is not the same thing: at standard
    −110/−110 prop juice, break-even sits ~2.4 points ABOVE fair, so a
    +1.2-point edge over fair is a 1.2-point LOSS against the price."""
    from .odds import american_to_prob
    return hit - american_to_prob(odds)


# --- the favourite-overconfidence surcharge --------------------------------
# Measured, not assumed: the journal's first 46 favourite bets hit 45.7%
# against a 66.9% break-even (z = −3.07, one-tailed p = 0.001), while
# underdogs came in slightly ahead. The model's probabilities inflate as
# the price shortens — a known failure mode, since selecting the biggest
# edges out of noisy estimates preferentially selects the overestimates,
# and that bias bites hardest where the true probability is already high.
#
# So: demand progressively more proven edge the shorter the price. Below
# a 55% break-even nothing changes; from there the requirement climbs,
# which makes heavy chalk effectively unreachable (at −235 even a maximum
# credible edge falls short) without banning any price outright.
# PROVISIONAL — the August backtest recalibrates the tail on thousands of
# samples instead of 46, and this surcharge should be re-fit then.
FAV_GUARD_FROM = 0.55
FAV_GUARD_SLOPE = 0.18

# No "Lean" tier — §10: a lean is a bet that failed the filter published
# anyway. Below these floors the answer is Pass, not a softer yes.
BASE_THRESHOLDS = (("Strong Play", 8.0, 0.020),
                   ("Play", 6.5, 0.010))


def favourite_surcharge(odds: int) -> float:
    """Extra net edge required at this price, in probability points."""
    from .odds import american_to_prob
    return FAV_GUARD_SLOPE * max(0.0, american_to_prob(odds) - FAV_GUARD_FROM)


def _grade(confidence: float, net: float, odds: int | None = None) -> str:
    """Grade on net edge — what's left after the vig, not before it.

    The old thresholds compared edge-vs-fair (1.2 / 2.5 / 4.0 points) and
    so graded bets the juice had already eaten: every "Lean" was −1.2
    points at the price, and a threshold "Play" was +0.1 — which is why
    Kelly sized them at 0.00 units. Grading on what actually clears the
    price means every graded bet is one Kelly will size for real.

    ``odds`` adds the favourite surcharge above; omit it only where the
    price isn't known (nothing in the live path does)."""
    extra = favourite_surcharge(odds) if odds is not None else 0.0
    for name, conf_min, net_min in BASE_THRESHOLDS:
        if confidence >= conf_min and net >= net_min + extra:
            return name
    return "Pass"


# The smallest stake worth showing. Below this, Kelly is telling us the
# edge is indistinguishable from noise — and a "bet 0.00 units"
# recommendation is not a recommendation, it's a rounding artifact.
MIN_STAKE_UNITS = 0.1


def _zone_for(sport, game, prop):
    """§6's coverage tell for the veto — the opposing defence's zone rate.

    A helper rather than eight lines at the call site, because
    `tests/test_fatigue.py` asserts that `_fatigue_state` sits within 500
    characters of the `lp_veto(` call: the two have to be read together,
    and a block wedged between them is exactly the drift that guard
    exists to catch. The same guard already made this repo extract
    `_velo_for` and `_tto_for` on the MLB side.

    NOT A PRICE. The veto only ever ENFORCES a slice the journal already
    convicted, which is a different act from letting a new signal move a
    number — see docs/THE_INFORMATION_TEST.md.
    """
    if sport != "nfl" or game is None:
        return None
    try:
        from .pipeline import _opp_zone_rate
        return _opp_zone_rate(game, {"opponent": getattr(prop, "opponent", "")})
    except Exception:                                         # noqa: BLE001
        return None


def _kelly_stake(model_prob: float, odds: int, fraction: float = 0.25,
                 cap_units: float = 1.0) -> float:
    """Fractional-Kelly stake in units (0 = no bet).

    §10: quarter Kelly is the default; half Kelly only for A+ plays in
    Tier 1 markets. The input is the POST-haircut probability — feeding raw
    model edge into Kelly would compound the same optimism twice.
    ``cap_units`` is the per-grade cap (2u max on any single play).

    The arithmetic lives in engine/staking.py — one scale (1u = 1% of
    bankroll) and one set of price-band ceilings for every sport, because
    this function's old private twenty-unit ruler is how a solid -110 play
    and a home-run dime both displayed as pocket change.

    Zero has one meaning here: Kelly says this price is not beatable at
    our estimated probability."""
    from .staking import kelly_units
    return kelly_units(model_prob, odds, fraction)


def under_reason(mean: float, line: float, places: int = 1) -> str:
    """Why the model took the under, in words that survive a right skew.

    THE CARD THAT CONTRADICTED ITSELF. Ethan found a pick siding UNDER
    58.5 on a player the same card projected for 71.6, and the reason
    string read "projects 71.6038 under the 58.5 line" — a sentence whose
    two halves disagree, printed at full float precision beside a
    projection field rounded to a tenth.

    Both halves were honest separately. `pick_side` chooses from the
    empirical distribution, not from the mean, and §8 is explicit that
    averages lie on right-skewed stats: a receiver with three quiet games
    and one 180-yard afternoon has a mean above his median, so the under
    can be the better side while the mean sits above the line. The text
    was the only thing claiming otherwise.

    ONE COPY, because there were two and they drifted. `engine/mlb`
    corrected its version on 2026-08-22 and this one kept the single
    branch for six days, over a stretch where the NFL calibrations were
    also fitting one-sided — which is what put a whole board's worth of
    unders on screen with an impossible sentence under each one.

    `places` follows the caller's stored `projection` field: MLB rounds
    to 2, NFL to 1. Two numbers on the same card describing the same
    quantity have to agree, which `:g` could not promise.
    """
    if mean <= line:
        return (f"Model sides UNDER — projects {mean:.{places}f} under "
                f"the {line:g} line")
    return (f"Model sides UNDER — the mean is {mean:.{places}f} but a few "
            f"big games inflate it; the game log clears {line:g} less "
            f"often than the price implies")


def sharp_anchor_for(lines, sharp_lines, line: float):
    """The sharp book's two-sided quote at ``line``, priced against the
    best soft quote on each side at that same line.

    Returns ``(side, book, odds, sharp_fair, ev)`` for the side that
    clears `gamebets.SHARP_MIN_EV` (the better of the two when both do),
    or ``None``: no sharp pair at this line, no soft quote to take, or
    a gap past `SHARP_MAX_EV`, which at a close is a broken price and not
    a bet. Everything above `SHARP_SUSPECT_EV` is the caller's to show
    and refuse. Same bands, same arithmetic, as the game cards
    (`gamebets.sharp_anchor_two_way`); written out here because a prop
    market can be quoted one side only, and the two-way helper cannot
    price a side that has no soft quote.

    THE LINE HAS TO MATCH. A fair at 75.5 says nothing about a bet at
    76.5 — the same rule the totals and spreads keep — so the sharp pair
    is looked up at the shopped line and nowhere else.
    """
    from .gamebets import SHARP_MIN_EV, SHARP_MAX_EV
    from .odds import american_to_decimal, devig_two_way, shoppable
    pair = next((ln for ln in sharp_lines or []
                 if float(ln.line) == float(line) and ln.over_odds and ln.under_odds), None)
    if pair is None:
        return None
    fair_over, fair_under = devig_two_way(int(pair.over_odds), int(pair.under_odds))
    at_line = [ln for ln in lines or [] if float(ln.line) == float(line)]
    overs = [ln for ln in at_line if ln.over_odds and shoppable(ln.over_odds)]
    unders = [ln for ln in at_line if ln.under_odds and shoppable(ln.under_odds)]
    best = None
    for side, fair, quotes, attr in (("OVER", fair_over, overs, "over_odds"),
                                     ("UNDER", fair_under, unders, "under_odds")):
        if not quotes:
            continue
        ln = max(quotes, key=lambda q: int(getattr(q, attr)))
        odds = int(getattr(ln, attr))
        ev = fair * american_to_decimal(odds) - 1.0
        if SHARP_MIN_EV <= ev <= SHARP_MAX_EV and (best is None or ev > best[4]):
            best = (side, ln.book, odds, fair, ev)
    return best


def prop_p_over(prop: Prop, proj: Projection, line: float, sport: str = "nfl") -> float:
    """P(stat > ``line``) under ``proj``, calibrated: the chance every prop
    priced through `evaluate_prop` carries, and the one the fitters' walk
    scores (`logwalk.walk_pairs`), so the two cannot price a game apart."""
    if prop.market in (PASS_TD, PASS_INT, FG_MADE):
        # POISSON, NOT A NORMAL TAIL. A quarterback throws between
        # zero and about five touchdowns; a normal fitted to a count
        # that small is visibly wrong at exactly the half-points the
        # market hangs (0.5, 1.5, 2.5), and `prob_over_discrete` is
        # a continuity note on the same normal rather than a
        # different distribution. `engine/passtd.at_least` is the
        # closed form, and it is the same shape of decision
        # `longshots.prob_at_least_one` makes for scorers.
        # Interceptions (engine/passint, 2026-10-05) are the same
        # kind of count at the same kind of half-number, and so are a
        # kicker's field goals (2026-10-10: 0 to 4 a game, hung at 1.5).
        from .passtd import at_least
        raw = at_least(proj.mean, line)
    elif prop.market in (RECEPTIONS, KICK_PTS, TACKLES_AST):
        # Whole numbers a game, hung at the half — catches, a kicker's
        # points, a defender's tackles + assists.
        raw = prob_over_discrete(line, proj.mean, proj.std)
    else:
        raw = prob_over(line, proj.mean, proj.std)
    # Calibrate before the side is chosen — see engine/mlb/betting.py.
    return calibrated(sport, prop.market, raw)


def evaluate_prop(prop: Prop, proj: Projection,
                  allow_synthetic_line: bool = False,
                  game=None, sport: str = "nfl") -> Recommendation:
    """§3's procedure end to end: shop the line, devig, price the
    distribution, haircut by tier, gate on the tier minimum, grade 0–100,
    size with fractional Kelly. ``game`` supplies the spread for the
    game-script component of the grade (None → neutral).

    ``sport`` keys every self-tuning store. It was once hardcoded "nfl"
    here — harmless while only NFL priced through this path and nothing
    else had a fitted correction, and a silent cross-sport leak the day
    either stopped being true."""
    from .quality import (tier_shrink, tier_min_edge, market_tier,
                          volatility as market_volatility, quality_score,
                          letter as quality_letter)
    from .calibrate import is_reliable
    from .losspatterns import veto as lp_veto

    def p_over_at(line: float) -> float:
        return prop_p_over(prop, proj, line, sport)

    # THE MEASURED HOLD, NOT THE ASSUMPTION, when one exists for this
    # market. `one_sided_hold` answers the fitted value from
    # engine/holdwatch or falls back to the shared constant, so this is
    # the same number the long-shot board prices against rather than a
    # second opinion about the same market.
    from .longshots import one_sided_hold
    _hold, _hold_n = one_sided_hold(sport, prop.market)
    side, best, hit_raw, fair, edge_raw = pick_side(prop.lines, p_over_at,
                                                    hold=_hold)
    # SHARP FIRST, MODEL SECOND — the policy the game markets run on,
    # for a prop the sharp book quoted two ways at the shopped line.
    # The card's probability is then the sharp book's fair and its edge
    # is the soft price's distance from it; no model opinion is in the
    # number, so nothing that haircuts or corrects a model opinion
    # (`temper_edge`, `apply_selection`, the calibration gate, the
    # mis-posted-quote check against our own distribution) applies.
    # The model's read is kept as context on the card.
    from .odds import american_to_prob as _implied
    _model_side_p = None
    anchor = (sharp_anchor_for(prop.lines, prop.sharp_lines, best.line)
              if getattr(prop, "sharp_lines", None) else None)
    anchored = anchor is not None
    sharp_ev = 0.0
    if anchored:
        side, _abook, _aodds, _afair, sharp_ev = anchor
        _p = clamp(p_over_at(best.line), 1e-6, 1.0 - 1e-6)
        _model_side_p = _p if side == "OVER" else 1.0 - _p
        best = BestLine(book=_abook, line=best.line, odds=_aodds,
                        fair_prob=_implied(_aodds))
        hit_raw = hit = _afair
        fair = best.fair_prob
        edge = hit - fair
        credible = True
        # THE MODEL'S READ TRAVELS AS `raw_prob`, not the sharp fair.
        # `hit_raw` is the sharp book's number here, and until 2026-09-07
        # the card wrote it into `raw_prob` too — so the field documented
        # as "the model's untempered probability" carried no model
        # opinion at all on an anchored card. Two readers broke on that:
        # the calibration fitter (engine/backtest.py) learned the sharp
        # book's calibration as though it were ours, and the Most Likely
        # board, which asks the MODEL who is likely to hit, read a fair
        # that sits at ~50% by construction — a sharp line is set where
        # the sharp book thinks the coin is fair — and refused every prop
        # the sharp book quoted under its 55% floor. The board then
        # showed only the props the sharp book did NOT quote, which on
        # Week 1's menu was two tight-end receptions rows.
        raw_out = _model_side_p if _model_side_p is not None else hit_raw
    else:
        hit, edge, credible = temper_edge(hit_raw, fair, best.book,
                                          allow_synthetic_line,
                                          shrink=tier_shrink(prop.market))
        hit, edge = apply_selection(hit, edge, sport)      # see apply_selection
        # THE SIDE'S OWN PULL TOWARD EVEN (engine/sidepull, step AJB), on the side just chosen, as the selection
        # haircut is: NFL yardage unders and college passing yards, where the record says our number runs high.
        # The edge moves with the hit, the fair is untouched.
        from .sidepull import pulled as _side_pulled
        _cut = _side_pulled(sport, prop.market, side, hit)
        hit, edge = _cut, edge + (_cut - hit)
        raw_out = hit_raw
    # A price no book could have posted is not a market, the same way a
    # proxy is not. `is_quotable` also answers False for 0, which is the
    # unquoted-side sentinel: if the side we chose is the side nobody
    # quotes, there is nothing here to bet.
    has_market = ((allow_synthetic_line or (best.book or "").lower() != "proxy")
                  and is_quotable(best.odds))
    # …and separately: is the price one this LINE could carry? `has_market`
    # stays "there is a real number on the screen", because that is what its
    # refusal sentence tells the reader, and this line IS on the screen.
    # Skipped on a synthetic line, where pricing against a deliberately naive
    # baseline is the exercise rather than a fault.
    #
    # AND SKIPPED ON A PROXY, which is the same thing wearing the live
    # board's clothes. A proxy is our own trailing-average placeholder at
    # -110, not a quote a book posted; when it sits far under a receiver
    # who just went +2 catches a game, the gap is the placeholder being
    # stale, and the sentence "the price posted beside this number cannot
    # be a price for it" names a book that posted nothing. Ethan's
    # Blackburn card, 2026-09-05: a proxy OVER 1.5 receptions refused as a
    # bad quote. The proxy row's cause is `has_market`, one branch down.
    prices_line = (allow_synthetic_line
                   or (best.book or "").lower() == "proxy"
                   or anchored
                   or quote_prices_its_line(side, best, p_over_at))
    ev = expected_value(hit, best.odds)
    net = net_edge(hit, best.odds)
    if not has_market:
        # No real price to beat — don't report a number that reads as an
        # edge. THAT USED TO MEAN `edge` ALONE, and the other two are
        # computed from `best.odds`, which on a proxy row is the engine's
        # own invented price. So a card whose Edge cell correctly read
        # "—" printed "EV / unit +13%" one cell to its right, off a price
        # no book had posted. Bigger than the +9% that got this looked at.
        #
        # Zeroed rather than blanked, matching what `edge` has always
        # done: `ev_per_unit` is sorted and ranked on in three places and
        # a None there is a NaN in the sort. The card blanks it on
        # `has_market`, the same way it already blanks the edge.
        edge = 0.0
        ev = 0.0
        # `net_edge` is the exception, and deliberately: its one render
        # site is already guarded on null, and "+0.0% over the price you
        # get" is a claim about a price that does not exist. None makes
        # the sentence disappear, which is the right amount to say.
        net = None

    # Game-script inputs: who's favored, by how much (None when no spread).
    favored, spread_abs = None, 0.0
    spread = getattr(game, "spread", None) if game is not None else None
    if spread:
        home_fav = spread < 0
        is_home = prop.team == getattr(game, "home", None)
        favored = home_fav == is_home
        spread_abs = abs(spread)

    # The unified §10 grade — one score, the spec's exact weights.
    form_cv = (proj.form.std / proj.form.mean) if proj.form.mean > 0 else 1.0
    from .projection import CV_FLOOR
    quality, quality_notes = quality_score(
        edge=edge, market=prop.market, side=side,
        favored=favored, spread_abs=spread_abs,
        matchup_mult=proj.matchup.multiplier,
        weather_mult=proj.weather.multipliers.get(prop.market, 1.0),
        cv=form_cv, cv_typical=CV_FLOOR.get(prop.market, 0.35),
        sample_games=proj.form.sample_games)
    confidence = round(quality / 10.0, 1)

    # The gates, in order of what they mean:
    #  credible  — a >10% raw disagreement is bad data, not alpha (§2.5)
    #  tier edge — the §3 minimum post-haircut edge for this market's tier
    #  net       — the REAL price must still clear break-even (plus the
    #              measured favourite surcharge). NOT a second edge bar:
    #              requiring a full extra point here (the old +0.010) sat
    #              ABOVE the tier minimums at standard juice and silently
    #              overrode the §3 bars — the same double-charging disease
    #              as the old quality scaling, one layer down.
    #  quality   — below 70 is no bet, not a lean (§10)
    # Two more gates, in parity with the MLB engine:
    #  calibration — a fit at its search boundary closed this market
    #  pattern     — the loss-pattern miner closed this SLICE (a side, a
    #                price band) under false-discovery control
    calibration_ok = anchored or is_reliable(sport, prop.market)
    from .losspatterns import minutes_until
    # Football's environment, handed to the veto live: a closed "howling
    # wind" slice must refuse the NEXT windy-night pass-yards over, not
    # just explain the last one. Indoor = no wind dimension, honestly.
    _env = {}
    _w = getattr(game, "weather", None)
    if sport in ("nfl", "cfb") and _w is not None:
        # Unmeasured weather is NO wind dimension rather than a mild
        # one: nflverse fills a schedule row's wind from the played
        # game, so a forward board's 6 mph is the prior, not a forecast.
        _env = {"roofed": bool(_w.dome),
                "wind_out": None if _w.dome or not getattr(_w, "measured", False)
                else round(float(_w.wind_mph or 0), 1)}
    _rest_days = _body_clock = None
    if sport in ("nfl", "cfb") and game is not None:
        from .fatigue import state_for as _fatigue_state
        _st = _fatigue_state(game, getattr(prop, "team", ""))
        _rest_days, _body_clock = _st.get("rest_days"), _st.get("body_clock")
    _zone = _zone_for(sport, game, prop)
    pattern_block = lp_veto(sport, prop.market, side=side, odds=best.odds,
                            prob=hit, book=best.book, horizon_days=0,
                            lead_min=minutes_until(
                                getattr(game, "kickoff", None)),
                            # Schedule fatigue: the same bands the board
                            # shows, so a convicted "short week" pocket
                            # refuses the next matching pick.
                            rest_days=_rest_days, body_clock=_body_clock,
                            opp_zone_rate=_zone,
                            **_env)
    tier = market_tier(prop.market)
    min_edge = tier_min_edge(prop.market)
    # A sharp gap past the suspect cap is shown and refused, as on a
    # game card: a disagreement that size at a close is a stale or
    # broken price, not a bet.
    from .gamebets import SHARP_SUSPECT_EV, _SUSPECT_NOTE
    suspect = anchored and sharp_ev > SHARP_SUSPECT_EV
    gate_but_record = (credible and has_market and prices_line
                       and calibration_ok
                       and not suspect
                       and edge >= min_edge
                       and net > favourite_surcharge(best.odds))
    gate_ok = gate_but_record and pattern_block is None
    record_hold = pattern_block if gate_but_record and pattern_block else None
    grade = quality_letter(quality) if gate_ok else "Pass"
    fraction = 0.5 if (grade == "A+" and tier == 1) else 0.25
    if grade == "Pass":
        stake, stake_basis = 0.0, "no bet — did not clear the gate"
    else:
        # The grade decides WHETHER (above); the price decides HOW MUCH.
        # STAKE_CAP_U no longer participates — see engine/staking.py.
        from .staking import kelly_fraction, units_with_reason
        stake, stake_basis = units_with_reason(
            kelly_fraction(hit, best.odds) * fraction, best.odds)

    reasons = list(proj.reasons)
    if anchored:
        _lead = (_SUSPECT_NOTE.format(ev=sharp_ev) if suspect else
                 f"Sharp anchor: this price implies {fair:.0%} but the sharp "
                 f"book prices the {side.lower()} at {hit:.0%} fair — "
                 f"{sharp_ev:+.1%} EV on the price alone")
        reasons.insert(0, _lead)
        if _model_side_p is not None:
            reasons.insert(1, f"Model context: rates the {side.lower()} at "
                              f"{_model_side_p:.0%}")
    # WHAT THE GRADE ABOUT TO GO ON THIS CARD HAS ACTUALLY DONE. The
    # ladder's order is hard-coded; whether it holds up is measured
    # (`engine.ladder`), and until now the measurement reached a terminal
    # report and stopped there while the board went on presenting A above
    # B+. Same shape as the market haircut's note, for the same reason.
    from .ladder import note_for as _ladder_note
    _ladder = _ladder_note(sport) if grade in ("A+", "A") else None
    if _ladder:
        reasons.insert(0, _ladder)
    if pattern_block:
        reasons.insert(0, pattern_block)
    if not calibration_ok:
        reasons.insert(0, UNRELIABLE_CALIBRATION_REASON)
    # Most specific cause first. A mis-posted quote also fails `credible`
    # — 25 points is past 10 — so without this branch the card would blame
    # the model for a gap the arithmetic pins on the price.
    if not prices_line:
        n_books, centre = market_agreement(prop.lines)
        if n_books >= MARKET_AGREES_BOOKS and centre is not None:
            reasons.insert(0, MODEL_OFF_MARKET_REASON.format(
                ours=round(float(proj.mean), 1), theirs=centre, n=n_books))
        else:
            reasons.insert(0, MISPOSTED_QUOTE_REASON)
    elif not credible and not has_market:
        reasons.insert(0, NO_CREDIBLE_EDGE_REASON)
    elif not credible:
        reasons.insert(0, IMPLAUSIBLE_EDGE_REASON)
    elif side == "UNDER":
        reasons.insert(0, under_reason(proj.mean, best.line, 1))
    # `calibration_ok` here too: without it a pick blocked by an
    # unreliable calibration ALSO gets told its edge missed the tier bar,
    # which names the wrong cause and quotes an edge the same card has
    # just said cannot be priced. engine/mlb had the guard; this did not.
    if credible and calibration_ok and has_market and 0 < edge < min_edge:
        reasons.append(f"Edge {edge:+.1%} is under the Tier {tier} bar "
                       f"({min_edge:.1%} post-haircut) — pass, not a lean")
    # THE SCRIPT BULLET, SIGNED BY THE SIDE. The matchup layer writes
    # "leans pass volume down (×0.97)" without knowing which side of the
    # number this card took, and the page decides tick-or-cross from the
    # words alone — so a 7-point favourite's receiver OVER wore a green
    # tick beside the sentence arguing against it (Ethan, 2026-09-02,
    # St. Brown card). The side is known here; say which way it cuts.
    for i, r in enumerate(reasons):
        if r.startswith("Game script:") and ("volume up" in r or "volume down" in r):
            helps = ("volume up" in r) == (side == "OVER")
            reasons[i] = r + (" — with this side" if helps else " — against this side")
        # The weather bullet, the same way (2026-09-23): a measured wind or
        # rain cut helps an UNDER and argues against an OVER, and the words
        # "receiving yards −8%" cannot tell the page which.
        # BY THIS PICK'S OWN MARKET since 2026-11-12 (Ethan: "I feel like we
        # are not putting weather as a factor for the picks"). The sentence
        # is written for the position, so a minus sign in it said nothing
        # about this market: a back's carries OVER in rain — carries +7% —
        # wore "against this side" for his catches' −16%, and a
        # quarterback's rushing yards, which no weather moves, wore the
        # passing cut. Now the condition's own factor on this market signs
        # it (engine/weather.sign_for), and a market it left alone says so.
        # In words since 2026-11-15 ("in rainy games (2016-2025), catches ran
        # 16% lower"), so a measured line is known by its years too.
        elif (r.startswith(("Wind ", "Rain ", "Snow ")) and ("measured" in r or "(2016-2025)" in r)
              and "left alone" not in r):
            from .weather import sign_for, label as wx_label
            s = sign_for(getattr(proj, "weather", None), prop.market, r)
            if s is None:
                s = -1 if ("−" in r or " lower" in r) else 0
            if s:
                helps = (s > 0) == (side == "OVER")
                reasons[i] = r + (" — with this side" if helps else " — against this side")
            elif getattr(getattr(proj, "weather", None), "by_kind", None):
                reasons[i] = r + f" — the {wx_label(prop.market)} left alone"
    # And the grade's own script note said the same thing a second time
    # in different words, under a green tick. One sentence per fact: the
    # numbered bullet above carries it; the note only runs when there is
    # no numbered bullet to carry it.
    has_script_bullet = any(r.startswith("Game script:") for r in reasons)
    reasons.extend(n for n in quality_notes
                   if not (has_script_bullet and n.startswith("Game script leans")))

    # The field's opinion at pick time, captured beside the book we
    # shopped to. Restricted to books quoting the SAME number, since
    # a fair at 1.5 and a fair at 2.5 are opinions about different
    # events. Evidence only — see Recommendation.fair_consensus.
    _field = consensus_fair(prop.lines, best.line)

    return Recommendation(
        player=prop.player,
        team=prop.team,
        opponent=prop.opponent,
        market=prop.market,
        side=side,
        book=best.book,
        line=best.line,
        odds=best.odds,
        projection=round(proj.mean, 1),
        proj_low=round(proj.mean - proj.std, 1),
        proj_high=round(proj.mean + proj.std, 1),
        hit_prob=round(hit, 4), raw_prob=round(raw_out, 6),
        fair_prob=round(fair, 4),
        fair_consensus=(round(_field[0], 4) if _field else None),
        consensus_books=(_field[1] if _field else 0),
        edge=round(edge, 4),
        ev_per_unit=round(ev, 4),
        net_edge=(None if net is None else round(net, 4)),
        stake_basis=stake_basis,
        confidence=confidence,
        stake_units=round(stake, 2),
        grade=grade,
        reasons=reasons,
        trend=proj.form.trend,
        has_market=has_market,
        quality=quality,
        tier=tier,
        volatility=market_volatility(prop.market),
        sharp_anchored=anchored,
        sharp_fair=(round(hit, 4) if anchored else None),
        record_hold=record_hold,
    )
