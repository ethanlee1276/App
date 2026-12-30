"""The Pick of the Day: one pick per sport, priced the way a sharp prices it.

Ethan, 2026-09-15: "we'll keep working on it so we can have a model that
picks one pick for the pick of the day ... I want it to be a 50-50 money
flip, basically, either from 80% to 100% flip of your money. And we need
to look at other pro sports bettors' logic and models ... So we need to
figure out the models they're using and implement that."

THE WORD "GUARANTEED" IS NOT BUILT HERE. No bet is guaranteed, the
disagreement was raised once, and Ethan's call stands on everything else
in this module — the band, the daily cadence, the showcase framing. What
the page may not do is promise a paying reader a certainty, because the
first loss then reads as a lie rather than as variance, and this module
would be the thing that made the promise. `tests/test_potd_card.py`
holds that line, and the banned list there is why this module is named
for a pick rather than for a lock. The marketing word is Ethan's to
choose anywhere the numbers are not; the numbers stay true.

WHAT THE BAND COSTS, MEASURED BEFORE ANYTHING WAS BUILT ON IT. The
payout floor below is 0.70 units — "$100 on it, I wanna make at least
$70" — which is -142, which is the market claiming at most 58.8%. So a
main-market favourite inside this band CANNOT be a 68% pick; the price
forbids it. Replaying every stored schedule close (4,431 games with a
two-way moneyline), the best moneyline on the slate inside the band goes:

    nfl  109 picks   56 won   51.4%   the price implied 55.4%   -7.1% ROI
    cfb  242 picks  122 won   50.4%   the price implied 52.0%   -4.4% ROI

Both land within one standard deviation of what the price already said.
That is the finding this module is built on: near even money in an
efficient main market you are buying a coin flip at a small loss, and no
amount of confidence-ranking changes it. Drop the floor to 0.53 (-190)
and the same selector hits 66.1% / 62.0% — the ten to fifteen points the
payout costs, and the trade is Ethan's to make. All of it is one
constant apart (`MIN_PAYOUT`).

SO THE PICK CANNOT BE A FAVOURITE, IT HAS TO BE A DISAGREEMENT. That is
also what the professionals actually do, once the marketing is stripped
off. The public +EV method — Unabated, OddsJam, Outlier, Sharp Lines all
describe the same three steps — is: take a SHARP book's two-way price
(Pinnacle is the reference because it runs a 2-3% margin and welcomes
winners, so its number is priced by the sharpest money), REMOVE THE VIG
to get a fair probability, and bet only where a book you can actually
reach prices that outcome worse than the sharp fair. The edge is the gap
between two books, never between a model and the world.

This codebase already built that machinery for the Edge board
(`betting.sharp_anchor_for`, `gamebets.sharp_anchor_two_way`,
`odds.devig_two_way`, `odds.consensus_fair`). What it never had was a
surface that selected on it alone. That is this module now.

AND ONE RUNG ABOVE THE SHARP BOOK, added 2026-09-15: an EXCHANGE. Step
two of that method — remove the vig — is the step that needs an
assumption, and an exchange skips it. Two people take opposite sides of
a contract at a price they both chose; the mid is the probability with
no margin baked in and nothing to strip. `engine/exchangefair` hangs it
on the rows it can match, guarded on the only thing that matters (is
there a real, tight, liquid book behind that mid), and `EVIDENCE` ranks
it first.

WHY OUR OWN MODEL IS NOT ALLOWED TO BE THE EVIDENCE, which is the change
Ethan asked for in as many words ("we shouldn't use that 70%"). It is
not a style preference — it is measured. `likely.GAME_RANK_MEASURED`
against `likely.GAME_RANK_MARKET`:

    nfl moneyline   model 0.677   the market's own de-vigged number 0.722
    cfb moneyline   model 0.752   the market's own de-vigged number 0.791
    spreads, totals, team totals  0.492-0.504 — a coin flip, both leagues

The market ranks winners better than we do, and on the derived markets
we cannot rank at all. A pick chosen because OUR number disagrees with
the price is therefore a pick chosen by the weaker of the two opinions
in the room. `EVIDENCE` below ranks the tiers accordingly and
`shortfall` refuses the model-only tier outright.

THE DE-VIG METHOD BARELY MATTERS IN THIS BAND, which is worth writing
down because the literature argues about it constantly. Multiplicative,
additive, power and Shin diverge on longshots — that is the whole
favourite-longshot-bias argument — and converge on the middle of the
board. At -110/-110 they are identical; across the 0.70-1.90 payout
band they disagree by about a point at the plus-money end and well
under one everywhere else. `odds.devig_two_way` is
multiplicative and stays that way here. A power de-vig is the right
argument to have on the touchdown ladders (`engine/devig` already had
it), not on a coin flip.

WHERE THE CANDIDATES COME FROM. The Most Likely board, as before: it is
already calibrated, already priced off real books, already deduped, and
already carries `sharp_anchored` / `sharp_fair` / `implied_prob` /
`prob_source` / `rank_auc` per row. This is a selection pass over that
board, not a second model, so it cannot drift away from the numbers the
rest of the site shows.

HOW WE FIND OUT IF THIS IS REAL, in weeks rather than years. Win-loss on
one pick a day is noise for a very long time — the industry's own rule
of thumb is 500-1,000 graded plays before a record means anything, which
at one a day is three years. Closing-line value grades the DECISION at
kickoff, accrues on every pick including the losers, and is the metric
the sharp side actually keeps. The potd book flows into
`clvboard.scoreboard(conn, category="potd")` for free. If these picks do
not beat the close, this module is wrong and that page will say so.

A DAY WITH NOTHING GOOD ENOUGH SAYS SO. `build` still returns the best
in-band candidate, flagged `below_bar` with the reason, so the page is
never blank — the pattern the boards already use
(`likely.RESERVE_MIN_PROB`). It is NOT journaled: the record this
feature keeps has to answer "how do the picks that qualified do", and a
book padded with rows the selector refused would answer a different
question on exactly the thinnest days.
"""

from __future__ import annotations

#: THE BAND, in units returned on a one-unit stake — Ethan's own words
#: rather than a translation of them into American odds, because the
#: payout IS the product definition and the odds are the incidental
#: spelling. He said it twice and the second time was the clearer one:
#:
#:   2026-09-15, first   "from 80% to 100% flip of your money"
#:   2026-09-15, second  "I just wanted it to be a guaranteed for the
#:                        day like I'm putting 100 bucks on it. I wanna
#:                        make at least $70 ... I feel like my wording
#:                        is kind of fucked up a little bit"
#:
#: The reworded one is a FLOOR on the winnings, not a window, and it is
#: the better spec: $70 on $100 is 0.70 units, which is -143. A row
#: outside the band is disqualified rather than shown as a near miss —
#: "the strongest thing on the card is a -400 favourite" is not this
#: feature having a quiet day, it is a different feature.
#:
#: WHAT THE FLOOR BUYS, MEASURED, because it is the one knob that
#: matters and the arithmetic is unkind. The floor decides how much
#: favourite the pick may buy, and the market prices that almost exactly:
#:
#:     floor          price    the most it can imply    it actually hit
#:     1.00  ($100)    +100         50.0%                    —
#:     0.70  ($70)     -143         58.8%              51.4% / 50.4%
#:     0.60  ($60)     -167         62.5%              53.2% / 55.4%
#:     0.53  ($53)     -190         65.4%              66.1% / 62.0%
#:
#: (NFL / CFB, one pick per slate, every stored close — see
#: docs/PICK_OF_THE_DAY.md §2.) So his floor costs about ten points of
#: hit rate against -190, and no selector can buy them back: nobody
#: sells a 65% outcome for 70 cents.
#:
#: THAT TABLE IS ABOUT PICKING A FAVOURITE, WHICH IS NOT WHAT THIS DOES.
#: The band only says which prices may be shopped; `shortfall` still
#: demands a real disagreement with a sharp fair. A wider band is
#: therefore MORE candidates and more chances at a real edge, not a
#: weaker pick — which is why the plus-money end is left open and
#: `MIN_FAIR` does the work of keeping the pick a favourite.
#: WIDENED 2026-09-16, and this is the change that makes the feature
#: possible at all. Ethan: "I don't care about the edge a bet has when it
#: comes to the pick of the day. I care about if the pick is going to hit
#: or not … The point of the pick of the day is to give out confident
#: winning picks."
#:
#: A payout floor of 0.70 IS a price floor of -142, and -142 implies
#: 58.7%. So the old band did not merely prefer close games — it made a
#: confident pick ARITHMETICALLY IMPOSSIBLE. Every card read 55% because
#: nothing above roughly 59% was allowed to be selected. Asking for
#: confidence while banning favourites is the contradiction underneath
#: the one Ethan could see on the page.
#:
#: 0.40 is -250, which implies 71.4%. That is as far as this goes for
#: now: past it the arithmetic turns ugly fast — at -400 a single loss
#: costs four wins — and the floor belongs on measured hit rate rather
#: than on how brave the band is. `potd_backtest.py --sweep-conf` is
#: where that number comes from.
MIN_PAYOUT = 0.40
MAX_PAYOUT = 1.90

#: The same band as American odds, derived once so nothing can drift.
#: Rounded INWARD — a price must clear the payout test itself, and these
#: exist for the page to print and for the census to read. -251 pays
#: 0.398 and is OUT; -250 pays 0.400 and is in.
MIN_ODDS = -250
MAX_ODDS = 190

#: HOW GOOD THE EVIDENCE IS, highest first. This is the ranking key, and
#: it is deliberately not the edge size: a 3% gap against Pinnacle's
#: de-vigged close is worth more than a 6% gap against our own model,
#: because the measurements above say our model is the weaker witness.
#:
#:   exchange  a real two-sided order book on a regulated exchange
#:           (`engine/exchangefair`, off `sources/kalshi`). RANKED ABOVE
#:           THE SHARP BOOK, and the reason is an assumption rather than
#:           a preference: de-vigging Pinnacle means assuming HOW its
#:           margin is spread across the two sides, and the
#:           favourite-longshot literature says books do not price that
#:           way. An exchange has no margin to strip — two people took
#:           opposite sides at a price they both chose — so its mid IS
#:           the probability, with nothing assumed. It is guarded hard
#:           (two-sided book, tight, liquid) because a number from an
#:           exchange is only better than a book's if the book behind it
#:           is real.
#:   sharp   a sharp book quoted this market two ways and we de-vigged
#:           it; the fair is a number the sharpest money in the world
#:           agreed on, and the price we take is at a book Ethan can
#:           reach. This is the professional method, unmodified.
#:   market  no sharp quote, but the field is deep enough to de-vig a
#:           consensus (`odds.MIN_CONSENSUS_BOOKS`); the fair is the
#:           market's own opinion and the edge is line-shopping.
#:   model   only our number disagrees with the price. Measured weaker
#:           than the market on every market we have measured, so this
#:           tier can never be the pick — see `shortfall`.
EVIDENCE = ("exchange", "sharp", "market", "model")

#: STILL 2%, AND THE REASON IS ETHAN'S OWN TIEBREAKER.
#:
#: On 2026-09-16 they said "I don't care about the edge a bet has when it
#: comes to the pick of the day … Who cares about ev and shit", and then,
#: asked which of two conflicting specs should win: "whatever makes more
#: sense and returns the most roi and wins and money in the long run."
#:
#: THOSE TWO PULL APART, and the second is the one that decides. Hit
#: rate and money are different axes. A 71% pick at -250 breaks even at
#: exactly 71.4% — betting confident favourites at fair prices returns
#: zero minus the hold, forever, however good the record looks. The only
#: thing that makes money over a long run is taking a price better than
#: the true chance, which IS this bar. Dropping it to zero would have
#: bought a better-looking hit rate and a worse bankroll.
#:
#: SO THE TWO GOALS ARE SPLIT ACROSS TWO JOBS, and both are served:
#:   * this bar decides WHETHER there is a pick at all — money;
#:   * `rank_key` decides WHICH of the qualifying rows gets the day, and
#:     it now picks the likeliest winner rather than the biggest edge —
#:     confidence.
#: Every published pick is one worth betting, and among those the day is
#: named after the one most likely to land. That is both instructions
#: honoured where they do not conflict, and the money one honoured where
#: they do.
#:
#: WHAT IT COSTS, SAID PLAINLY: a day whose best row is priced worse than
#: fair still produces nothing, because betting it loses money. The card
#: Ethan photographed was -0.4% EV and would still be no pick.
#:
#: The 2% itself is the middle of the published retail +EV range and is
#: the number `--sweep-ev` exists to replace with a measured one.
MIN_EV = 0.02

#: THE CEILING ON A DISAGREEMENT WE WILL BET.
#:
#: Not a new number: it is `gamebets.SHARP_SUSPECT_EV`, imported so there
#: is one definition of "this gap is too big to believe". Past it,
#: `gamebets._sharpify` already sets grade Pass and stake 0.0 and writes
#: the reason onto the card — "a disagreement this big between books
#: usually means the sharp side repriced on news (scratch, injury,
#: weather) and this quote is stale, not free money".
#:
#: SO THE SITE ALREADY REFUSED TO STAKE THESE EVERYWHERE BUT HERE. The
#: edge board puts nothing on them. This feature took them at a full
#: unit and led the front page with them, which is the contradiction
#: that matters more than any backtest: one product, two answers to
#: whether the same price is trustworthy.
#:
#: AND THE MEASUREMENTS AGREE, twice, on two different samples of the
#: same data (droplet, 2026-09-16, MLB):
#:
#:   potd_backtest        under 4%  +71.4% (9)   4-7%  +47.1% (9)
#:                        7-15%      -7.2% (27)
#:   backtest_sharp_anchor  <4%     +29.3%       4-8% +17.0%
#:                        8-15%     -16.8%
#:
#: The first is one pick a day; the second is every price disagreement
#: on the board. Same direction, independently. 27 of the 45 picks in
#: that replay — sixty per cent — came from the losing bucket, because
#: `rank_key` sorts on the biggest edge and the biggest edges live here.
#:
#: A QUALITY BAR, NOT A HARD REFUSAL. The bet is real and placeable, so
#: a day whose only candidate is a suspect gap shows it as a lean with
#: this reason attached rather than going blank — the same treatment
#: every other `shortfall` row gets.
from .gamebets import SHARP_SUSPECT_EV as MAX_EV                # noqa: E402

#: THE CONFIDENCE FLOOR — and since 2026-09-16 the bar that defines this
#: feature rather than a footnote to it.
#:
#: 0.50, AND IT WENT TO 0.55 AND BACK IN ONE AFTERNOON. Both moves were
#: Ethan's and both were made off the same `--sweep-conf` table, over 66
#: days of settled MLB closes:
#:
#:   floor  days  % of days  bets    W-L    hit    units     ROI   dogs
#:    50%     44       67%     44   29-15  65.9%   +8.13  +18.5%   8, 5-3 +2.20u
#:    55%     25       38%     25    18-7  72.0%   +5.43  +21.7%   none
#:    58%     21       32%     21    16-5  76.2%   +5.84  +27.8%   none
#:    60%     17       26%     17    12-5  70.6%   +2.78  +16.4%   none
#:    62%      8       12%      8     5-3  62.5%   -0.33   -4.2%   none
#:    65%      5        8%      5     3-2  60.0%   -0.58  -11.7%   none
#:
#: WHAT CHANGED WAS THE QUESTION, NOT THE DATA. He picked 55% when the
#: only column on the table was hit rate. Then they added two more
#: requirements, and 50% is the only floor that satisfies all three:
#:
#:   "i lowkey want bets shown more then not"   — 67% of days vs 38%
#:   "whatever ... returns the most roi and wins and money"
#:                                              — +8.13u vs +5.43u
#:   "we should know when an underdog has a serious chance to win"
#:                                              — 8 dogs vs none
#:
#: The price is six points of hit rate, 65.9% against 72.0%. Roughly one
#: pick in three loses instead of one in four; both are winning records.
#:
#: WHY A FLOOR ABOVE EVEN MONEY KILLS THE UNDERDOGS, which is the part
#: that is not obvious and is why this constant carries the note. A dog
#: our fair likes is BY DEFINITION a large disagreement with the market
#: — the price says 43%, we say 52% — and `MAX_EV` refuses a gap over 7%
#: as a probably-stale quote. So the dog dies at the ceiling before the
#: floor is ever asked, and the floor only decides whether the ceiling
#: gets the chance. `effective_max_odds` is where the two meet: +114 at
#: this floor, -106 at 0.55, which is the whole plus side gone.
#:
#: DO NOT RAISE THIS BY JUDGEMENT. A pass at it set 0.60 and the
#: arithmetic said no:
#:
#:   price   most confident fair it can carry under MAX_EV
#:   -110    56.0%
#:   -130    60.5%
#:   -150    64.2%
#:   -250    76.4%
#:
#: `MAX_EV` refuses a gap bigger than 7% as a stale quote, so a fair far
#: above the price's own number is not admissible AT that price. A floor
#: over ~56% therefore makes every -110 row ineligible outright — and
#: most of the board is -110. Raising this on instinct makes the feature
#: BLANKER, which is the opposite of what was asked for every time it
#: has been asked.
#:
#: 58% IS THE BEST CELL ON BOTH MEASURED COLUMNS and is still not the
#: answer: it is the peak on a 21-bet sample, which is the shape most
#: likely to be noise. This file has already withdrawn one claim made
#: from about a dozen bets (see `MAX_EV`). Read the shape.
MIN_FAIR = 0.50

#: A market has to have shown it can rank this outcome better than a
#: coin flip before one pick a day rides on it. `likely.rank_auc` is the
#: measured figure per sport and market; the markets measured at 0.49
#: (see `likely.GAME_RANK_MEASURED`) are exactly the ones a showcase
#: pick must never come from, and an unmeasured market is not a pass by
#: default — it is the same unknown wearing a blank.
MIN_RANK_AUC = 0.55

#: WHAT A READER IS ACTUALLY BEING TOLD TO DO. One unit, flat, on the
#: day's pick and nothing on any other day.
#:
#: Ethan, 2026-09-15: the card "should say whether to bet". It did not.
#: It said a percentage, a fair, an edge and a payout, and left the one
#: question a reader came with — do I put money on this? — to be
#: inferred from which colour the border was. A lean and a pick were
#: told apart by a warning stripe and a sentence six lines down.
#:
#: FLAT, AND NOT A KELLY FRACTION, on purpose. This feature publishes
#: ONE pick a day chosen on the strength of the witness rather than the
#: size of the edge (`rank_key`), and the edges it clears are small by
#: construction — 2% to maybe 6%. Sizing those by Kelly would swing the
#: stake by a factor of three on differences this module has already
#: said it will not treat as ranked (`rank_key` rounds the edge to whole
#: points before sorting). A flat unit is also the shape the record
#: below the card is kept in, so the two agree.
STAKE_UNITS = 1.0

#: Every reason `disqualify` can give. A row refused for one of these is
#: never shown, not even as a near miss: it is missing something the
#: page needs, or it is outside the product's own definition, or it is a
#: bet nobody could still place.
#:
#: `STARTED` IS NAMED BECAUSE TWO PLACES COUNT IT. `build` subtracts it
#: from the candidate count to work out how much of the slate was still
#: open when a judgement was made, and `carry` compares that number
#: between builds. A census key spelled out by hand in one of them and
#: changed in the other is a silent zero — which in `carry` means "no
#: slate was open", the answer that loses the day's pick.
STARTED = "the game has already started"

#: A PRICE PAST THE FRESHNESS BAR IS SHOWN, NEVER RECOMMENDED — the odds
#: pull's rule (`oddsapi.MAX_GAME_PRICE_AGE`, six hours; a payload between
#: that and the show ceiling is marked `price_stale`), and this is the
#: strongest recommendation on the site. The selector never asked
#: (review, 2026-10-14): a game row priced off a cached payload up to two
#: days old could have been named the day's pick.
STALE_PRICE = "the price is older than the freshness bar"

HARD_REASONS = (
    "no fair probability to price against",
    "no real market price",
    "price a book could not have posted",
    "the payout is outside the even-money band",
    "the player is carrying an injury designation",
    STARTED,
    STALE_PRICE,
)


def _price_is_stale(row: dict) -> bool:
    """Is this row's price past the freshness bar? Its own mark, or its
    age read by the same rule the odds pull marks with. No age is a price
    the build just fetched, as `oddsapi.price_is_current` reads it."""
    if row.get("price_stale"):
        return True
    age = row.get("price_age_s")
    if age is None:
        return False
    from .sources.oddsapi import price_is_current
    try:
        return not price_is_current(float(age))
    except (TypeError, ValueError):
        return False


def implied(odds) -> float | None:
    """The break-even probability an American price implies, with the
    book's margin still in it. None on anything unreadable.

    `odds.american_to_prob` DOES THE ARITHMETIC, and this is a guard
    around it rather than a second copy of it. The first draft of this
    module carried its own one-liner and had the plus-money case
    inverted — +190 came back 65.5% instead of 34.5%, which would have
    made every underdog on the board look like the safest bet of the
    day. The converter that four other modules already agree on has
    been right the whole time.
    """
    from .odds import implied_or_none
    return implied_or_none(odds)


def effective_max_odds(min_fair=None, max_ev=None) -> int:
    """The highest price a qualifying pick can actually carry.

    `MAX_ODDS` (+190) is the band's stated top and has not been reachable
    since `MAX_EV` shipped. Two bars cross: a pick must be at least
    `MIN_FAIR` to win, and its edge must be at most `MAX_EV` or the
    quote is treated as stale. Write the second at the first’s boundary
    — EV = f*b - (1 - f) = max_ev, so b = (1 + max_ev)/f - 1 — and the
    top of the usable band falls out:

        floor 50%   b = 1.140   +114
        floor 55%   b = 0.945   -106
        floor 58%   b = 0.845   -118

    THE SIGN FLIPS AT AN EVEN-MONEY FLOOR, and getting it wrong is easy
    — I told Ethan "+94" for the 55% floor on 2026-09-16 by reading
    b = 0.945 as a plus price. Net odds below 1.0 are a FAVOURITE:
    -100/0.945 is -106. So a 55% floor does not trim the plus side, it
    closes it entirely, and the usable band is -250 to -106.

    WHY THE CARD NEEDS THIS RATHER THAN THE CONSTANT. The card prints
    "one pick a day, priced between -250 and +190", and a reader who
    goes looking for a +150 Pick of the Day will never see one. That is
    the same shape of untruth as the NO BET card naming a bet: a stated
    range that the machinery cannot produce. `MAX_ODDS` still bounds the
    CANDIDATE pool, which is a real job — this is only what gets said.

    Returned as American odds, rounded DOWN to the whole point, because
    rounding the other way would advertise a price that misses the bar.
    """
    f = float(MIN_FAIR if min_fair is None else min_fair)
    cap = float(MAX_EV if max_ev is None else max_ev)
    if f <= 0:
        return int(MAX_ODDS)
    b = (1.0 + cap) / f - 1.0
    if b <= 0:
        return int(MIN_ODDS)
    # Decimal net odds to American, the same two cases everywhere else
    # in this codebase spells them.
    top = int(b * 100) if b >= 1.0 else -int(round(100.0 / b))
    return min(int(MAX_ODDS), top)


def payout(odds) -> float | None:
    """Units returned on a one-unit stake, the winnings alone — the
    number the band is written in. Decimal odds minus the stake, off the
    same converter, for the reason `implied` gives."""
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if o == 0:
        return None
    from .odds import american_to_decimal
    return american_to_decimal(o) - 1.0


def in_band(odds) -> bool:
    """Does this price pay between 80% and 100% of the stake?

    THE PAYOUT IS THE TEST, not the American number, so the two spellings
    can never disagree — `MIN_ODDS`/`MAX_ODDS` are for printing. A price
    between -100 and +100 does not exist on an American board; anything
    claiming to be there is a broken quote, not a coin flip.
    """
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return False
    if -100 < o < 100:
        return False
    pay = payout(o)
    if pay is None:
        return False
    return MIN_PAYOUT - 1e-9 <= pay <= MAX_PAYOUT + 1e-9


def evidence(row: dict) -> str:
    """Which witness is telling us this price is wrong: "sharp",
    "market" or "model".

    Read off the fields the Most Likely board already sets, rather than
    recomputed here, so this can never disagree with what the card shows
    the reader. `sharp_anchored` is set by `betting.sharp_anchor_for`
    when a sharp book quoted the same market two ways at the same line;
    `prob_source` is set by `likely.ranking_number` and reads "market"
    when the board ranked on the book's de-vigged number because that
    number measures better than ours.
    """
    # ASKED FIRST because it is the fair with nothing assumed in it.
    # `exchangefair.attach` only sets this on a market it could match to
    # a real, tight, liquid two-sided book, so its presence IS the
    # quality check — the guards live where the data is, not here.
    if row.get("exchange_fair") is not None:
        return "exchange"
    if row.get("sharp_anchored") and row.get("sharp_fair") is not None:
        return "sharp"
    if row.get("prob_source") in ("sharp", "anchored"):
        return "sharp"
    if row.get("prob_source") == "market" and row.get("implied_prob") is not None:
        return "market"
    return "model"


def fair_prob(row: dict) -> float | None:
    """The probability this pick is priced against — the best witness
    available, matching `evidence` exactly.

    NOT THE MODEL'S NUMBER unless the model is all there is, and a row
    that gets there is refused by `shortfall` anyway. The pairing is
    kept in one function so a future edit cannot leave `evidence`
    saying "sharp" while the EV is computed off something else.
    """
    tier = evidence(row)
    if tier == "exchange":
        val = row.get("exchange_fair")
    elif tier == "sharp":
        val = row.get("sharp_fair")
        if val is None:
            val = row.get("win_prob")
        if val is None:
            val = row.get("model_prob")
    elif tier == "market":
        val = row.get("implied_prob")
    else:
        val = row.get("model_prob")
    try:
        p = float(val)
    except (TypeError, ValueError):
        return None
    return p if 0.0 < p < 1.0 else None


def edge(row: dict) -> float | None:
    """Expected value of a one-unit stake, in units. The professional
    number: fair probability times what the price pays, minus the stake.

    Positive means the book is charging less than the fair says it
    should. `odds.expected_value` does exactly this arithmetic and is
    reused rather than restated.
    """
    fair = fair_prob(row)
    odds = row.get("odds")
    if fair is None or implied(odds) is None:
        return None
    # ON AN EXCHANGE THE VENUE KEEPS A FEE (audit 2026-09-30, B7-1): the
    # quote is a contract price, and the EV is what a unit buys after the
    # fee. A sportsbook's price already has its margin in it.
    from . import exchangefees
    if exchangefees.is_exchange(row.get("book")):
        return exchangefees.net_expected_value(fair, implied(odds), row.get("book"))
    from .odds import expected_value
    return expected_value(fair, int(float(odds)))


#: The clock this card's "today" is measured on.
#:
#: Eastern, because that is already the site's convention — a bare
#: "HH:MM" kickoff on a game row is read as an Eastern clock by
#: `fatigue.kickoff_instant`, and a second timezone for the same
#: question would put the card and the schedule a day apart on every
#: late game.
POTD_TZ = "America/New_York"

#: Passed as `today` by a caller that is NOT choosing today's pick.
#:
#: `price_gap` asks "how many of these rows could an alternate-line
#: purchase have rescued" — a question about prices, over whatever board
#: it is handed, including a replayed one. Letting the day gate answer
#: first would report every row as "not today" and the purchase question
#: would go unanswered. Spelled as a constant rather than passed as None
#: so the exemption is deliberate and greppable; None still means "work
#: out today from the clock".
ANY_DAY = "*any*"


#: THE DAYS A LEAGUE NAMES A PICK, by weekday (Monday = 0). Ethan,
#: 2026-09-29, with Monday night's pick still on the page on Tuesday:
#: "we should only be showing pick of the days for NFL. Only on Mondays
#: Thursdays and Sundays." A league not listed picks any day it plays.
#: A late-season NFL Saturday is not a pick day under this rule — his
#: call, one tuple to change.
PICK_WEEKDAYS = {"nfl": (0, 3, 6)}
_WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                  "Saturday", "Sunday")


def off_day(sport: str, today: str, games=()) -> dict | None:
    """``None`` on a day this league names a pick, else what the card
    says instead: ``{"note", "next_day"}``.

    ``games``: the board's own game days, where the caller has them. The next pick is on a pick day with a GAME, and a pick
    day without one is an off day too: week 18 has no Thursday and the playoffs are mostly Sundays, and on Tuesday
    19 January 2027 the card would have promised a pick for a Thursday nobody plays (30 December 2026)."""
    days = PICK_WEEKDAYS.get(str(sport or "").lower())
    if not days:
        return None
    import datetime as _dt
    try:
        d = _dt.date.fromisoformat(str(today)[:10])
    except ValueError:
        return None
    played = set()
    for g in games or ():
        try:
            played.add(_dt.datetime.strptime(str(g)[:10], "%Y-%m-%d").date())      # a week label ("2026-W17") is not a day
        except ValueError:
            continue
    if d.weekday() in days and (not played or d in played):
        return None
    if played:
        nxt = min((g for g in played if g > d and g.weekday() in days), default=None)
    else:
        nxt = d + _dt.timedelta(days=min((w - d.weekday()) % 7 for w in days))
    league = str(sport).upper()
    note = (f"No {league} game today." if d.weekday() in days else
            f"No {league} Pick of the Day on a {_WEEKDAY_NAMES[d.weekday()]} — the {league}’s picks are Thursday, Sunday and "
            "Monday.")
    if nxt:
        note += (f" Next{' pick' if d.weekday() in days else ''}: {_WEEKDAY_NAMES[nxt.weekday()]}"
                 + (f", {nxt.strftime('%B')} {nxt.day}" if (nxt - d).days > 6 else "") + ".")
    return {"note": note, "next_day": nxt.isoformat() if nxt else ""}


def _stamp_day(stamp) -> str:
    """The Eastern calendar day of a card's UTC stamp ("…Z"), or ""."""
    import datetime as _dt
    try:
        t = _dt.datetime.fromisoformat(str(stamp or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    return slate_day(t)


def slate_day(now=None) -> str:
    """Today, on the clock the schedule is written in."""
    import datetime as _dt
    n = now or _dt.datetime.now(_dt.timezone.utc)
    if getattr(n, "tzinfo", None) is None:
        n = n.replace(tzinfo=_dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return n.astimezone(ZoneInfo(POTD_TZ)).strftime("%Y-%m-%d")
    except Exception:                                         # noqa: BLE001
        return n.strftime("%Y-%m-%d")


def _row_day(row: dict) -> str:
    """The calendar day this row's GAME is played on.

    Same fallback `_started` uses, so the two questions a card has to
    answer about a game — has it started, and is it even today — are
    asked of the same field.
    """
    return str(row.get("game_date") or row.get("date") or "").strip()[:10]


def _started(row: dict, now=None) -> bool:
    """Has this row's game kicked off? The SAME rule the journal refuses
    on (`rules.game_has_started`, and `clock_says_started` under it), so
    a pick the page is still showing cannot be one the journal would
    refuse to record."""
    if row.get("live") or row.get("started"):
        return True
    from .rules import clock_says_started
    return clock_says_started(row.get("game_date") or row.get("date") or "",
                              row.get("kickoff") or "", now=now)


#: The book a replayed row names (`potdbacktest._row`): the harvest's shopped-best price across books, as
#: `gamebacktest.moneyline_closes(book="best")` stores it.
SHOPPED_BEST = "best"


def disqualify(row: dict, now=None, today=None) -> str:
    """"" if this row could be the pick, else why it can never be today.

    THE FIRST REFUSAL IS THE DAY, added 2026-09-19. Ethan: *"the NFL page
    will throw out picks of the day on days that we do not have NFL games
    going on. And it will be different picks every time. So I feel like
    we are giving misleading information."*

    He is right, and the cause was that this function had seven refusals
    and not one of them was "that game is not today". The Most Likely
    board legitimately carries the whole upcoming week — that is what a
    board is for — and the DAY'S pick was drawn from it with no date
    filter, so on a Wednesday it crowned a Sunday game. It changed
    between builds because the candidate pool was the whole week and the
    ordering moved under it, which reads as a fresh call on a real game.

    Split from `shortfall` below on purpose. These are the refusals that
    make a row unshowable — no price, no number, not in the band, not
    placeable any more — and `build` will not fall back to one of them
    on a quiet day. The quality bars live in `shortfall`, and a row that
    fails only those is worth showing with the reason attached.
    """
    # GAME MARKETS ONLY, and it is asked first because no other bar can
    # rescue a row this one turns away.
    #
    # Ethan, 2026-09-15: "i do want the pick of the day to be moneylines
    # and spreads only for all sports ... feels like relying on one
    # player is more volitole and risky instead of relying on a whole
    # team." Half right, and the other half is the stronger argument. A
    # single bet's variance is p(1-p) whatever it is about, so a 60%
    # player prop and a 60% moneyline are equally bumpy. What a player
    # really carries is ESTIMATION error we cannot see — ejected, pulled
    # after four innings, rested, a hamstring in the first.
    #
    # THE DECIDING REASON IS THE EVIDENCE LADDER. `exchangefair.MARKETS`
    # is moneyline and nothing else, because the exchange lists game
    # winners; and a sharp book's player-prop coverage is thin to absent.
    # So a player prop is structurally stuck near the bottom of
    # `EVIDENCE` — and `shortfall` refuses a model-only row outright.
    # The selector was choosing the day's headline from a pool most of
    # which could never meet the standard it holds them to. On the MLB
    # board of 2026-09-15: 52 rows, 0 sharp, 0 market, 0 exchange.
    #
    # Props keep their own boards — Most Likely, Long Shots, the props
    # scanner. They stop being eligible for the day's name.
    when = str(today if today is not None else slate_day(now)).strip()
    day = _row_day(row)
    if when == ANY_DAY:
        day = when                     # the caller is not asking about a day
    if not day:
        # CANNOT PROVE IT IS TODAY. For the most prominent claim on the
        # site that is a refusal rather than a shrug — the failure this
        # gate exists for looked exactly like a normal card.
        return "no game date — cannot show it is today’s game"
    if day != when:
        return "the game is not today"
    from .ledger import is_game_row
    if not is_game_row(row):
        return "a player prop — the day’s pick is game markets only"
    if fair_prob(row) is None:
        return "no fair probability to price against"
    book = str(row.get("book") or "").strip().lower()
    if not book or book == "proxy":
        return "no real market price"
    # A sharp book is the reference, never the ticket: Pinnacle does not
    # take US action, so a price quoted there is not a bet Ethan can
    # place. `odds.is_sharp_book` is the same check the ladder makes.
    from .odds import is_sharp_book, takes_main, NOT_MAIN
    if is_sharp_book(book):
        return "no real market price"
    # …and the day's one bet is FanDuel's or DraftKings' (odds.MAIN_BOOKS, 8 December 2026). The backtest's
    # replayed price is the harvest's best across books (SHOPPED_BEST), with no one book to name.
    if book != SHOPPED_BEST and not takes_main(book):
        return NOT_MAIN
    if _price_is_stale(row):
        return STALE_PRICE
    odds = row.get("odds")
    if implied(odds) is None:
        return "price a book could not have posted"
    if not in_band(odds):
        return "the payout is outside the even-money band"
    # Asked again here although `likely.admissible` already refuses any
    # designation: a rule enforced in one place is not a rule, which is
    # this codebase's most-repeated lesson and is written into
    # `likely.admissible`'s own docstring.
    if str(row.get("injury_status") or "").strip():
        return "the player is carrying an injury designation"
    if _started(row, now):
        return STARTED
    return ""


def shortfall(row: dict, min_ev=None, min_fair=None) -> str:
    """"" if this row clears the quality bars, else which one it missed.

    A row failing only these is still a real, placeable bet at a real
    price in the band — it just is not good enough to be the one pick
    the day is named after. `build` shows the best of them when nothing
    qualifies, and journals none of them.
    """
    # THE FIRST BAR IS WHOSE OPINION THIS IS, and it comes first because
    # it is the one Ethan changed. Our model measures 0.677 where the
    # market measures 0.722 (NFL moneylines) and 0.752 against 0.791
    # (CFB); on spreads and totals it measures nothing at all. A price
    # only our model disputes is not evidence of a mispriced game, it is
    # evidence of a model that is behind the market.
    # THE RESERVE, ADMITTED ON A DIFFERENT BASIS THAN IT WAS REFUSED.
    #
    # `likely` ships rows from below its own 55% floor, labelled, so its
    # page is never blank (`likely.RESERVE_MIN_PROB`). Until 2026-09-15
    # this module refused every one of them outright — "the board itself
    # says this did not clear its bar" — and that was answering the
    # wrong question. `likely.MIN_PROB` asks "is this MOST LIKELY?"; a
    # 53% sharp-anchored price at +100 is not, and is +6% EV, which is
    # precisely this feature's product. Selecting on another board's
    # product bar starved this one exactly where the band bites: no
    # in-band price can imply more than 58.8%, so the rows nearest the
    # band are the rows `likely` is likeliest to have cut.
    #
    # WHAT IS NOT WAIVED, and it is the whole safety of this. A reserve
    # row reaches the pick ONLY with a sharp or market witness — the
    # model tier is refused one line above, and the reserve band is
    # measured AT A LOSS on the model's own ranking (45-60% went -7.68%
    # over 184 settled rows, `likely.RESERVE_MIN_PROB`). That figure is
    # why this is not a general loosening: it admits these rows on a
    # sharper book's disagreement, never on our number, and the card
    # says `from_reserve` so a reader is told which they are looking at.
    # Whether that basis pays is untested here and the potd book's own
    # CLV is what will answer it (docs/PICK_OF_THE_DAY.md §7).
    #
    # ASKED BEFORE THE MODEL BAR, AND THAT ORDER IS LOAD-BEARING. The
    # first draft asked it after, where `evidence(row) == "model"` had
    # already returned — so the branch was unreachable and the widening
    # was resting on a line that could never run. Caught by
    # `test_a_reserve_row_needs_a_sharper_witness_than_us`. Asking first
    # also names the more specific truth: this row was cut upstream, and
    # our own number is not the thing that could put it back.
    if row.get("reserve") and evidence(row) == "model":
        return "the board itself says this did not clear its bar"
    if evidence(row) == "model":
        return "only our own model disputes this price"
    # THE CONFIDENCE FLOOR IS ASKED FIRST, because since 2026-09-16 it
    # is what this feature IS. A row can fail this and the price test at
    # once — a 52% pick at -110 is both under-confident and badly priced
    # — and the reason the card prints should be the one the product is
    # about. Before the reorder it said "the price is not far enough off
    # the fair", which is an answer to a question Ethan had just told us
    # they do not care about.
    fair = fair_prob(row)
    if fair is not None and fair < (MIN_FAIR if min_fair is None
                                    else float(min_fair)):
        # THE WORDING FOLLOWS THE BAR. While `MIN_FAIR` was 0.50 this
        # could honestly say "more likely to lose than to win"; as a
        # confidence floor it cannot — a 64% pick under a 65% floor is
        # not a coin flip, it is simply not confident enough to be the
        # one bet the day is named after.
        return (f"not confident enough — the day's pick has to be at least "
                f"{(MIN_FAIR if min_fair is None else float(min_fair)):.0%} "
                f"to win")
    ev = edge(row)
    if ev is None:
        return "no fair probability to price against"
    # THE EV FLOOR IS THE ONE BAR A CALLER MAY MOVE, and only a caller
    # that says so. `MIN_EV` is the live product's bar; `min_ev` is the
    # seam the backtest sweeps it on (`potd_backtest.py --sweep-ev`), so
    # "where should the floor sit" can be answered with settled results
    # instead of an opinion. Ethan, 2026-09-16, on a day the card led
    # with NO BET: "we need to be confident in our pick, and if that's a
    # good pick, then we need to say to bet it."
    #
    # NOTHING ELSE IS OVERRIDABLE. The other bars are refusals about
    # whether a number means anything — no fair to price against, a
    # market nobody sharp is quoting, a payout outside the band. A floor
    # on HOW MUCH edge is enough is the only one of them that is a
    # product judgement, and so the only one worth sweeping.
    if ev < (MIN_EV if min_ev is None else float(min_ev)):
        return "the price is not far enough off the fair to be worth it"
    if ev > MAX_EV:
        return "the gap is too big to trust — the sharp side has probably moved"
    # THE RANKING BAR IS A STATEMENT ABOUT OUR MODEL, so it is asked of
    # the rows our model is the witness for.
    #
    # Ethan, 2026-09-16: "do what's best to make this pick of the day
    # feature the best it can be", on learning that his spreads-and-
    # totals decision was in practice moneylines only.
    #
    # `MIN_RANK_AUC` is `likely.rank_auc` — measured by replaying OUR
    # pricer over stored closes. On spreads and totals it reads 0.49 to
    # 0.50 in both football leagues, so it refused every one of them.
    # But this module never selects on our model's ranking: `shortfall`
    # refuses a model-only row outright two checks above, and what
    # reaches here is a row priced against an exchange's mid or a sharp
    # book's de-vigged pair. "Our spread model cannot rank covers" is
    # true and says nothing whatever about Pinnacle's number.
    #
    # AND RANKING IS THE WRONG QUESTION FOR THIS FEATURE. A board that
    # sorts by probability needs to know a market can be ordered. This
    # selector buys a PRICE DISAGREEMENT: a 50/50 outcome bought at +100
    # is +EV whether or not anybody can say which side lands. A spread
    # sits near 50% by construction — the book moves the number until
    # the money splits — which is precisely why nothing ranks it and
    # precisely why it can still be mispriced.
    #
    # WHAT STILL HOLDS, and it is most of the bar: the model tier is
    # refused above; `MIN_EV` wants 2% against the sharp fair; `MIN_FAIR`
    # wants the pick likelier to win than lose by that fair, which on a
    # spread is a real cut since half of them sit under it; and the
    # `market` tier below keeps the ranking bar, because a de-vigged
    # consensus is a number WE compute from a field WE choose, so our own
    # measurement does speak to it.
    #
    # NOT MEASURED, AND SAID PLAINLY: the sharp-anchor method has been
    # replayed on moneylines (docs/PICK_OF_THE_DAY.md §8) and never on
    # spreads or totals, because no sharp spread pair is stored to replay.
    # `potd_backtest.py` inherits that gap. This opens the markets on the
    # method's logic, not on a measurement of these markets.
    if evidence(row) not in ("exchange", "sharp"):
        auc = row.get("rank_auc")
        if auc is None:
            return "this market has never been measured"
        if float(auc) < MIN_RANK_AUC:
            return "this market ranks no better than a coin flip"
    # THE FIGHT CARD'S OWN READ ON THIS FIGHTER (`fight_lines`, 2026-10-14).
    # Never the evidence: the fair is Pinnacle's. But a page that leads with
    # one fighter while the card under it picks his opponent, or refuses him
    # on a red flag, says two things at once, so the card's read can only
    # take a fighter away, never put one forward.
    if row.get("card_veto"):
        return str(row["card_veto"])
    # `bettable` is `calibrate.is_reliable` — whether this market's
    # probabilities have earned the right to be bet rather than read.
    # A showcase pick is a bet.
    if not row.get("bettable"):
        return "this market's probabilities are not reliable enough to bet"
    return ""


def refuse(row: dict, now=None, today=None) -> str:
    """Why this row is not the pick, hard reasons first. "" if it is a
    candidate."""
    return disqualify(row, now, today) or shortfall(row)


def rank_key(row: dict) -> tuple:
    """Sort key, best first: HOW LIKELY THE PICK IS TO HIT, then the
    strength of the witness saying so, then the better price.

    REWRITTEN 2026-09-16 ON ETHAN'S CALL. It used to sort on the size of
    the EDGE — how far the price sat from fair — which is the right key
    for a +EV board and the wrong one for this feature:

        "I don't care about the edge a bet has when it comes to the pick
        of the day. I care about if the pick is going to hit or not. The
        point of the pick of the day is to give out confident winning
        picks."

    That is a product decision and it is his to make. The old key handed
    the day to the loudest disagreement; the new one hands it to the
    likeliest winner. They are different products and the old one was
    never the one advertised — the card is called the Pick of the Day and
    it sits above a hit-rate record.

    THE WITNESS STILL RANKS FIRST, AND THAT IS NOT A HEDGE ON THE
    ABOVE. A first draft of this change put probability first and
    `test_the_better_witness_wins_across_leagues_not_the_bigger_edge`
    caught it, correctly: a model-only "70%" is not a 70%. The MLB model
    ranks winners at 0.5596 — a coin flip with opinions — so the number
    it prints is not a probability anyone should bet on being right. A
    sharp book's de-vigged 60% is measured at 0.6727 and IS.
    "Most likely to hit" therefore has to mean "most likely among the
    numbers measured to be right", or the feature hands the day to
    whichever witness is loudest and least reliable — which is the exact
    failure the old edge-ranking had, arriving by a new road.

    So: whose number (tier), then what the number says (probability),
    then the price. Within a tier — which is where the choice actually
    happens most days, because a day's candidates usually share one —
    the likeliest winner wins, and that is Ethan's rule doing the work.

    PROBABILITY IS ROUNDED TO WHOLE POINTS BEFORE IT SORTS, for the
    reason the edge used to be: 71.4% and 71.2% are the same claim about
    the world made twice, and treating them as ranked would hand the day
    to whichever row happened to round up while a materially better price
    sat one line below. Equal chance, better payout.
    """
    tier = evidence(row)
    rank = EVIDENCE.index(tier) if tier in EVIDENCE else len(EVIDENCE)
    p = round(float(fair_prob(row) or 0.0), 2)
    return (rank, -p, -(payout(row.get("odds")) or 0.0))


def choose(rows, now=None, min_ev=None, min_fair=None, today=None) -> tuple:
    """``(pick, best_below_bar, census)`` over a board's rows.

    ``pick`` is the best row clearing every bar, or None. ``best_below``
    is the best row that cleared the hard refusals and missed only a
    quality bar, or None. ``census`` counts every refusal by reason, so
    a day with no pick can say which gate was binding rather than
    shrugging — the funnel `likely.build` keeps, for the same reason.
    """
    census: dict = {}
    good, near = [], []
    for row in rows or []:
        hard = disqualify(row, now, today)
        if hard:
            census[hard] = census.get(hard, 0) + 1
            continue
        soft = shortfall(row, min_ev, min_fair)
        if soft:
            census[soft] = census.get(soft, 0) + 1
            near.append(row)
            continue
        good.append(row)
    good.sort(key=rank_key)
    near.sort(key=rank_key)
    return (good[0] if good else None,
            near[0] if near else None,
            census)


#: The game markets an exchange or book actually lists ALTERNATE numbers
#: for. Spreads and totals have a ladder of lines; a moneyline does not —
#: there is one number and it is the price. That asymmetry is the whole
#: finding this function exists to surface, so it is named rather than
#: assumed: a price refusal on a moneyline CANNOT be rescued by buying
#: `alternate_spreads`/`alternate_totals`, however many of them there are.
ALT_MARKETS = ("spread", "total")


def price_gap(rows, now=None) -> dict:
    """How much of this board an alternate-line purchase could address.

    #253 IS A PURCHASE DECISION, NOT A WIRING JOB. `likely.rungs` /
    `_best_rung` can already walk a ladder; `oddsapi` buys h2h, spreads
    and totals — MAIN LINES — and never `alternate_spreads` or
    `alternate_totals`, so the machinery has an empty source. Before
    spending credits on a fortnight of alternates, count what they could
    possibly have bought.

    WHAT THIS DOES NOT CLAIM, and the reason it counts rather than
    estimates. An alternate line changes BOTH the price and the true
    probability of the side — a team at -1.5 is a different bet from the
    same team at -2.5, not the same bet at a better number. So nothing
    here re-prices a row at a hypothetical alternate and asks whether it
    would clear; that would be inventing the answer the purchase is
    supposed to provide. It reports the SIZE and the SHAPE of the pool a
    purchase could address, and leaves the verdict to the data.

    THE SHAPE IS THE POINT. Returns the price refusals split by market,
    because `ALT_MARKETS` is spreads and totals: a moneyline refused on
    price is not addressable by this purchase at any budget. A board
    whose price refusals are all moneylines is a board that says "do not
    buy" — and that is a sentence this can produce today, for free, from
    a board already on disk.

    Returns a dict; `potd_report` prints it. Never raises.
    """
    out = {"game_rows": 0, "refused_on_price": 0, "addressable": 0,
           "by_market": {}, "prices": [], "other_bars_too": 0}
    band_reason = "the payout is outside the even-money band"
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        try:
            from .ledger import is_game_row
            if not is_game_row(row):
                continue
            out["game_rows"] += 1
            # ASKED AS IF THIS ROW'S OWN DAY WERE TODAY, so the day gate
            # cannot shadow the answer. This function is not choosing a
            # pick — it is counting how many rows an alternate-line
            # purchase could have rescued, and a row refused because its
            # game is tomorrow tells us nothing about that either way.
            if disqualify(row, now, today=ANY_DAY) != band_reason:
                continue
            out["refused_on_price"] += 1
            market = str(row.get("market") or "?")
            b = out["by_market"].setdefault(
                market, {"n": 0, "addressable": 0})
            b["n"] += 1
            if market in ALT_MARKETS:
                out["addressable"] += 1
                b["addressable"] += 1
                odds = row.get("odds")
                try:
                    out["prices"].append(int(odds))
                except (TypeError, ValueError):
                    pass
            # WOULD A BETTER PRICE HAVE BEEN ENOUGH? Asked with the price
            # bar removed and every OTHER bar still standing, so a row
            # that also fails on evidence or fair probability is not
            # counted as something a purchase would have rescued.
            if shortfall(row):
                out["other_bars_too"] += 1
        except Exception:                                     # noqa: BLE001
            continue
    return out


def price_gap_lines(gap: dict) -> list:
    """`price_gap` as the sentences that decide the purchase."""
    n, addr = gap.get("refused_on_price", 0), gap.get("addressable", 0)
    out = [f"  Alternate lines  {gap.get('game_rows', 0)} game row(s), "
           f"{n} refused on price, {addr} in a market that HAS alternates "
           f"({', '.join(ALT_MARKETS)})"]
    for market, b in sorted(gap.get("by_market", {}).items(),
                            key=lambda kv: -kv[1]["n"]):
        word = "addressable" if market in ALT_MARKETS else "NO alternates exist"
        out.append(f"      {market:<12} {b['n']:>3} refused on price  "
                   f"— {word}")
    prices = gap.get("prices") or []
    if prices:
        out.append(f"      the addressable prices: "
                   f"{', '.join(f'{p:+d}' for p in sorted(prices)[:12])}")
    if not n:
        out.append("      VERDICT: nothing was refused on price today, so an "
                   "alternate-line purchase would have bought nothing here.")
    elif not addr:
        out.append("      VERDICT: every price refusal is in a market with no "
                   "alternate line to buy. DO NOT BUY on this evidence.")
    else:
        other = gap.get("other_bars_too", 0)
        out.append(f"      {addr - min(other, addr)} of the {addr} clear every "
                   f"OTHER bar, so a better number is the only thing between "
                   f"them and the pick. That is the number to watch over a "
                   f"fortnight before spending anything.")
    return out


def _card(row: dict, below: str = "") -> dict:
    """The row as the page draws it: the board's own fields, plus the
    numbers this feature exists to show together."""
    from . import exchangefees
    fair = fair_prob(row)
    ev = edge(row)
    imp = implied(row.get("odds"))
    out = dict(row)
    # What the venue keeps, when the book is an exchange (audit B7-1);
    # absent on a sportsbook, whose margin is already in its price.
    if imp is not None and exchangefees.is_exchange(row.get("book")):
        out["fee_bps"] = exchangefees.fee_bps(row.get("book"), imp)
    out.update({
        # THE FAIR IS THE HEADLINE NUMBER, not the model's. Which
        # witness it came from is on the card beside it, because a
        # reader is entitled to know whether "56%" is Pinnacle's opinion
        # or ours.
        "fair_prob": None if fair is None else round(fair, 4),
        "evidence": evidence(row),
        # THE PRICE'S OWN BREAK-EVEN, under its own name. This used to
        # overwrite `implied_prob`, which on a `likely` row is the
        # DE-VIGGED fair (`likely._row_from`) and is what `fair_prob`
        # reads for the market tier — so the card was stomping the
        # number the selection had just been made on with a different
        # quantity that happens to look like it. Both now travel.
        "price_implied": None if imp is None else round(imp, 4),
        "from_reserve": bool(row.get("reserve")),
        # The model's own read still travels, clearly labelled as
        # context rather than as the reason — the policy every
        # sharp-anchored card on the site already follows.
        "model_prob": (None if row.get("model_prob") is None
                       else round(float(row["model_prob"]), 4)),
        # What a unit returns if it lands. The reason the band exists.
        "payout_units": round(payout(row.get("odds")) or 0.0, 3),
        # The edge, in units per unit staked, and in probability points
        # against the price. Small on purpose: a large one here would
        # mean the sharp fair and the shopped price had drifted apart
        # further than any real market allows, which is a bug.
        "ev_units": None if ev is None else round(ev, 4),

        "edge_points": (None if (fair is None or imp is None)
                        else round((fair - imp) * 100.0, 1)),
        # EMPTY ON A QUALIFYING PICK, and the reason on every other.
        # The page reads this one field to decide whether it is showing
        # the day's pick or the day's best available.
        "below_bar": below,
    })
    return out


#: Where a build leaves the rows `likely.build`'s display caps dropped,
#: for `attach` to select over and then remove. Underscored because it is
#: a hand-off between two steps of one build and never a published field.
POOL_KEY = "_potd_pool"


def _same_row(row: dict, card: dict) -> bool:
    """Is this board row the one `_card` was built from?

    `_card` copies the row and adds fields, so identity is lost by the
    time `attach` wants to seat it. The journal's own key is the right
    comparison — it is what `relock` will look this pick up by, so a
    match here is exactly a match there.
    """
    from .ledger import potd_row_key
    a, b = potd_row_key(row), potd_row_key(card)
    return a is not None and b is not None and tuple(a) == tuple(b)


def verdict(payload: dict) -> dict:
    """The call, in the one shape both the page and the log read.

    ``{"call": "bet"|"no bet", "stake": units, "why": reason}`` — and on
    a bet, the book and price it is at.

    THE CARD LEADS WITH THIS. Everything else this module publishes is
    the working: the fair, whose fair it is, what the price implies, the
    edge, the payout, the record. A reader who reads none of it is still
    entitled to the answer, and until 2026-09-16 the card did not state
    one — it showed a lean and the day’s pick in the same furniture and
    distinguished them with a border colour and a sentence below the
    fold.

    A LEAN IS "NO BET", WITHOUT SOFTENING. `build` shows the best row on
    the board when nothing cleared, because a blank page tells a paying
    reader nothing; `ledger.log_pick_of_the_day` refuses to journal it.
    Those two facts already say the product does not stand behind it, so
    the call it gets here is the same call an empty board gets. The
    reason travels in `why` and the page prints it.

    PURE, AND OVER THE PUBLISHED PAYLOAD rather than over a row, so the
    answer cannot disagree with what was published: `relock` re-points
    the card at a pick chosen hours earlier, and a verdict derived from
    the board’s live rows could then say "bet" about a row the card is
    no longer showing.
    """
    pick = (payload or {}).get("pick")
    if not isinstance(pick, dict) or not pick:
        why = str((payload or {}).get("note") or "").strip()
        return {"call": "no bet", "stake": 0.0,
                "why": why or "no pick today"}
    below = str(pick.get("below_bar") or "").strip()
    if below:
        return {"call": "no bet", "stake": 0.0, "why": below}
    return {"call": "bet", "stake": STAKE_UNITS, "why": "",
            "book": str(pick.get("book") or ""),
            "odds": pick.get("odds")}


def relock(payload: dict, most_likely, locked_key, journal_pick=None) -> dict:
    """`_repoint` below, with the call recomputed over what it landed on.

    THE VERDICT IS DERIVED LAST, ALWAYS. Re-pointing can turn a card
    that led with "BET" into one showing nothing at all (the locked row
    left the board and the journal could not be read), and a verdict
    carried over from `build` would then still say bet. One line, here,
    rather than five inside `_repoint`’s branches.
    """
    out = _repoint(payload, most_likely, locked_key, journal_pick)
    # A LIKELY PICK RE-POINTED IS STILL ONE (engine/likelypotd): `_repoint` rebuilds the card from the board's row or
    # the journal's, neither of which knows whose rule chose it; the card does. EXCEPT A LOCK FROM BEFORE THE SWITCH
    # (16 December 2026): a league that journaled its game-line pick that day before the switch reached the box keeps
    # it for the day, and the card is that pick's own (its band, no Likely mark), not a Likely card wearing it. The
    # journal's grade says which (ledger.LIKELY_POTD_GRADE).
    if out.get("source") == LIKELY_SOURCE and isinstance(out.get("pick"), dict):
        from .ledger import LIKELY_POTD_GRADE
        grade = str((journal_pick or {}).get("locked_grade") or "")
        if grade and grade != LIKELY_POTD_GRADE:
            out.pop("source", None)
            out["band"] = [MIN_ODDS, effective_max_odds()]
            out["pick"] = {k: v for k, v in out["pick"].items() if k not in ("source", "tier_label")}
        else:
            out["pick"] = {**out["pick"], "source": LIKELY_SOURCE}
    if isinstance(out.get("pick"), dict):
        out["pick"] = _why_dear(_posted(out["pick"], journal_pick))
    out["verdict"] = verdict(out)
    # The board's best bet is for a day this sport names no pick
    # (`board_best`); a card re-pointed at today's lock has one.
    if has_pick(out) or out.get("relocked"):
        out.pop("board_best", None)
        out.pop("board_staked", None)
    return out


def _posted(pick: dict, journal_pick) -> dict:
    """A locked card with the price it was POSTED at, and a line saying so where the price has moved since.

    29 December 2026: the hockey pick of the day stood on the page at -225, past the rule's own -200 limit, and nothing
    said the record holds the morning's price. The card carries today's price on purpose (`_repoint`); the claim is the
    morning's. ``posted_odds`` is what the shared picture prints, which says it was journaled at that price.
    ``posted_now`` stands apart, because once the game starts nobody can have today's price and the page drops it. No
    "today": a pick is locked for its game's day, which is not always the day it was posted."""
    was, now = (journal_pick or {}).get("odds"), pick.get("odds")
    if not pick.get("locked") or pick.get("off_board") or was is None or now is None:
        return pick
    out = {**pick, "posted_odds": int(was), "posted_book": str((journal_pick or {}).get("book") or "")}
    if int(was) != int(now):
        said = lambda o: f"{int(o):+d}".replace("-", "\u2212")                                     # noqa: E731
        out["posted_note"] = (f"Posted at {said(was)}{' at ' + out['posted_book'] if out['posted_book'] else ''}, and the "
                              "record counts that price.")
        out["posted_now"] = f" It is {said(now)} now, a {'better' if payout(now) > payout(was) else 'worse'} price."
    return out


def _why_dear(pick: dict) -> dict:
    """``price_why`` on a Likely pick whose price asks for more than our chance: why it is the day's pick all the same.

    30 December 2026: 24 of the 27 picks since 20 December cost more than our own number, and the card said "63% our
    chance, this price implies 66%" under BET 1 unit with nothing between the two. The rule takes the likeliest bet in
    its price range (`shadowbook.likely_pick`), and it stands: replayed on the graded Most Likely picks of 20 October to
    28 December, 241 league-days, its pick won 68.0% where the prices needed 61.5%, and 70.9% against 62.7% on the 79
    days it cost more than our number; the likeliest pick that did not won 66.0% against 60.0%. So the card says which
    kind of pick it is. Whole points, as the card prints them, at the price it shows."""
    from .likelyboard import price_needs
    out = {k: v for k, v in pick.items() if k != "price_why"}
    needs, ours = price_needs(out.get("odds")), out.get("model_prob")
    if out.get("source") != LIKELY_SOURCE or needs is None or ours is None:
        return out
    needs, ours = int(100 * needs + .5), int(100 * float(ours) + .5)
    if needs > ours:
        said = f"{int(out['odds']):+d}".replace("-", "\u2212")
        out["price_why"] = (f"Picked because it is likely to hit, not because it is cheap: at {said} it has to hit {needs} "
                            f"times in 100 to break even, and we say {ours}.")
    return out


def _repoint(payload: dict, most_likely, locked_key, journal_pick=None) -> dict:
    """The published card, re-pointed at the pick this sport ALREADY
    LOCKED today. A new dict; ``payload`` is not touched.

    Ethan, 2026-09-15, looking at the MLB page: "the mlb is still showing
    the angles +1.5 as the pick of the day. idk if thats right or it
    should have been replaced."

    It was not right. The journal had locked Spencer Jones OVER 0.5 total
    bases that morning. By the evening his price had run from inside the
    band out to -180, `choose` refused him on price like any other row,
    and `build` fell through to its best-available lean — LAA +1.5. So
    the page showed one pick and the record held another, and nothing
    anywhere connected the two. A reader who saw the morning's pick had
    no way to find out what happened to it.

    THE LOCK WAS A VETO AND NOT A MEMORY, which is half a lock. It could
    refuse the board's new favourite; it could not produce the old one.
    `day_top_pick` had the same hole from the other side: it correctly
    declined a league whose board had moved on, then handed the day to a
    below-bar lean, which is exempt from locking precisely because
    nothing journals it. An unrecorded lean displacing a recorded claim
    is the exact churn `log_pick_of_the_day` was given a lock to stop.

    WHY THE BOARD ROW IS PREFERRED over the journaled one. The journal
    stores what a bet needs to settle — player, market, side, line, book,
    price. It does not store which witness stood behind the fair, and
    a card that has to say "model" because the tier was never written
    down would understate a pick that qualified on a sharp one. The row
    on the board carries all of it and carries TODAY'S price, so when the
    locked pick is still on the board — it usually is, refused on price
    rather than gone — the card is rebuilt from it in full. The journal
    is the fallback for the day the row really does leave.

    THE PRICE IS ALLOWED TO BE OUTSIDE THE BAND HERE, and that is the
    point rather than a leak. The bars choose the pick; once chosen, the
    claim stands at whatever the market does to it afterwards. `_card`
    computes, it does not refuse — `choose` is the only gate, and it has
    already run. What the card gains is `locked`, so the page can say
    the price has moved since the pick was made instead of pretending
    this is a fresh recommendation at -180.
    """
    out = dict(payload or {})
    if not locked_key:
        return out
    want = tuple(locked_key)
    from .ledger import potd_row_key
    current = out.get("pick")
    if isinstance(current, dict) and not current.get("below_bar"):
        got = potd_row_key(current)
        if got is not None and tuple(got) == want:
            # Already the locked pick. Say so on the card rather than
            # leaving the reader to infer it from the record page.
            out["pick"] = {**current, "locked": True}
            return out
    # The board has moved on. Find the locked row where it still lives.
    for row in (most_likely or []):
        if not isinstance(row, dict):
            continue
        got = potd_row_key(row)
        if got is not None and tuple(got) == want:
            card = _card(row)
            card["locked"] = True
            out["pick"] = card
            out["relocked"] = ("the board moved on; this is the pick this "
                               "sport locked earlier today")
            return out
    if isinstance(journal_pick, dict) and journal_pick:
        out["pick"] = {**journal_pick, "locked": True, "off_board": True}
        out["relocked"] = ("the board no longer carries this row; shown from "
                           "the journal at the price it was locked at")
        return out
    # LOCKED, AND NOWHERE TO BE FOUND. Not a case to paper over with the
    # lean that happened to be underneath it: the sport has a claim on
    # the record for today, and a card showing something else would make
    # the page and the record disagree silently, which is the bug this
    # function exists for.
    out["pick"] = None
    out["relocked"] = ("this sport locked a pick today that is no longer on "
                       "the board and could not be read back from the journal")
    return out


def build(most_likely, sport: str, date: str, now=None) -> dict:
    """The day's pick for one sport, in the shape the board publishes.

    Never raises on a missing board: no rows is a day with no pick and
    a census that says the board was empty, which is a true statement
    about what we know rather than an exception a caller has to guard.
    """
    import datetime as _dt
    rows = [r for r in (most_likely or []) if isinstance(r, dict)]
    # NOT `date`. For the NFL that argument is a WEEK LABEL ("2026-W03"),
    # so comparing a game's calendar day against it would refuse every
    # row in the league this gate was written for.
    today = slate_day(now)
    # NOT A PICK DAY FOR THIS LEAGUE (PICK_WEEKDAYS): no candidate is even
    # considered, so nothing can be shown, carried or journaled.
    closed = off_day(sport, today)
    pick, near, census = (None, None, {}) if closed else choose(rows, now, today=today)
    # THE CLOCK THIS CARD WAS JUDGED ON, read once and taken from `now`
    # when a caller supplied one — the same shape `top_pick` below
    # already uses.
    #
    # `now` decides the two things that make this card what it is: which
    # day it is for (`slate_day` above) and which games have already
    # kicked off (`choose`). Stamping it off the wall clock instead put
    # the card's own timestamp on a different day from the slate it
    # judged, for any caller that injects a clock — and `carry` compares
    # two cards BY that stamp's calendar day, so a replay or a test
    # would silently never carry and the rule would look broken while
    # being right. Read once, so the two stamps cannot land a second
    # apart across a tick.
    stamp = (now or _dt.datetime.now(_dt.timezone.utc)).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    out = {
        "sport": sport,
        "date": date,
        "generated_at": stamp,
        "considered": len(rows),
        "census": census,
        # THE BAND AS STATED TO A READER — see `effective_max_odds`.
        # `MAX_ODDS` still bounds the candidate pool; it has not been
        # a reachable PRICE since `MAX_EV` shipped, and the card
        # prints this pair verbatim.
        "band": [MIN_ODDS, effective_max_odds()],
        "payout_band": [MIN_PAYOUT, MAX_PAYOUT],
        "min_ev": MIN_EV,
        # WHEN THIS JUDGEMENT WAS MADE, AND AGAINST HOW MUCH OF THE DAY.
        #
        # The day's pick was re-decided from scratch on every build, and
        # a board rebuilt at two in the afternoon is not the same board:
        # every game that has kicked off since the morning is gone from
        # the pool. On the college slate of 2026-09-19 that was EIGHT of
        # the twelve game rows by the first afternoon build, so the card
        # a reader met in the evening was the last and worst reading of
        # the day rather than the day's call.
        #
        # `open_candidates` is what makes two readings comparable: the
        # rows that were still placeable when each was taken. `carry`
        # below refuses to let a smaller reading overwrite a larger one.
        "decided_at": stamp,
        "open_candidates": max(0, len(rows) - int(census.get(STARTED, 0))),
    }
    if closed:
        out["pick"] = None
        out["off_day"] = True
        out["next_day"] = closed["next_day"]
        out["note"] = closed["note"]
    elif pick is not None:
        out["pick"] = _card(pick)
    elif near is not None:
        out["pick"] = _card(near, below=shortfall(near))
    else:
        # NO GAME LINE AT ALL IS ITS OWN REASON. The basketball and hockey
        # boards hand this nothing but player props, and "nothing in the
        # band at a real price" described a board that had no candidate of
        # the only kind this pick takes (Ethan, 2026-10-14, asking why no
        # league but the NFL and MLB had a record).
        from .ledger import is_game_row
        out["pick"] = None
        out["note"] = ("No pick today: " + (
            "nothing is on the board yet" if not rows
            else "no game line on this board — the day’s pick is a "
                 "moneyline, spread or total" if not any(map(is_game_row, rows))
            else "nothing on the board is in the band at a real price"))
    # ONE EXIT, so the call cannot be attached to two of the three
    # outcomes and forgotten on the third — which is how a page ends up
    # leading with "BET" on a day the engine declined.
    out["verdict"] = verdict(out)
    return out


#: What a card from the Likely Pick of the Day says it is (engine/likelypotd), on the card and on its pick, so the
#: page can say whose pick it is and `relock` can keep saying it.
LIKELY_SOURCE = "likely"


def build_likely(result: dict, sport: str, date: str, now=None) -> dict:
    """The day's card from the Likely Pick of the Day's rule, in `build`'s own shape (engine/likelypotd; S1).

    THE RULE IS THE SHADOW BOOK'S, CALLED, NOT COPIED (`shadowbook.likely_pick`): each league's first row on the one
    board, in the board's own order, priced -200 to +120 at FanDuel or DraftKings, before its game, for a game on the
    day it is chosen, on a day the league names a pick. So the pick a reader is shown is the pick whose record made
    the case for it, and it cannot drift from the log it is measured against.

    ITS CHANCE IS OURS, AND THE CARD SAYS SO. These are player props the one board ranks; few have a sharp book's two-way
    quote, so the number on the card is the board's own chance (`model_prob`) with the price's beside it. It is a bet
    because the rule passed its test (or the owner switched it on), not because a sharp book disagrees with the price,
    and the page words it that way (js/app.js, js/potd.js: "our chance").

    A DAY WITH NOTHING IN THE BAND SAYS WHY, as `build` does, and names no lean: the rule picks a row or it does not.
    """
    from . import shadowbook
    rows = [r for r in ((result or {}).get("likely_board") or {}).get("rows") or [] if isinstance(r, dict)]
    # ONE CLOCK, THE RULE'S OWN: naive UTC, as `shadowbook.likely_pick` reads it, so the day, the starts counted
    # here and the row it chooses are judged at the same moment.
    clock = shadowbook._clock(now)
    today = slate_day(clock)
    closed = off_day(sport, today, [g.get("date") for g in (result or {}).get("games") or [] if isinstance(g, dict)])
    stamp = clock.strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "sport": sport,
        "date": date,
        "generated_at": stamp,
        "considered": len(rows),
        "census": {},
        "band": [shadowbook.POTD_MIN_ODDS, shadowbook.POTD_MAX_ODDS],
        "payout_band": [round(payout(shadowbook.POTD_MIN_ODDS) or 0.0, 3),
                        round(payout(shadowbook.POTD_MAX_ODDS) or 0.0, 3)],
        "min_ev": None,
        "decided_at": stamp,
        "open_candidates": sum(1 for r in rows if not _started(r, clock)),
        "source": LIKELY_SOURCE,
    }
    if closed:
        out.update({"pick": None, "off_day": True, "next_day": closed["next_day"], "note": closed["note"]})
    else:
        row, why = shadowbook.likely_pick(result, sport, clock)
        if row is not None:
            card = _card(row)
            card["source"] = LIKELY_SOURCE
            from .likelyboard import TIER_LABEL
            card["tier_label"] = row.get("tier_label") or TIER_LABEL.get(row.get("tier"), "")
            out["pick"] = _why_dear(card)
        else:
            out["pick"] = None
            out["note"] = "No pick today: " + (why or "nothing on the one board in the band")
    out["verdict"] = verdict(out)
    return out


def has_pick(card) -> bool:
    """Does this card name a bet, rather than the nearest thing to one?

    `build` puts the near-miss in `pick` too, with `below_bar` on it, so
    the presence of `pick` is NOT the question. One helper because three
    callers ask it and a fourth will.
    """
    pick = (card or {}).get("pick")
    return bool(pick) and not str(pick.get("below_bar") or "").strip()


def carry(card: dict, prev: dict | None) -> dict:
    """Today's judgement, or the earlier one it must not overwrite.

    THE DAY'S PICK WAS BEING RE-DECIDED EVERY BUILD, against a board that
    shrinks all day. Ethan, 2026-09-19: *"we haven't been getting any
    college football pick of the days"* — and the census said why: of
    twelve college game rows, EIGHT had already kicked off by the first
    afternoon build. The reader meets the last reading of the day, taken
    from whatever the slate had not yet swallowed, and a pick the morning
    board would have named is gone without ever being shown.

    It is also the churn they reported on the NFL four days earlier —
    *"it will be different picks every time"* — from the same cause: a
    pool that moves under the selector between builds.

    THE RULE, IN ORDER:

      1. a real pick beats anything — a build that FINDS one is always an
         upgrade, and must be able to overturn an earlier decline;
      2. an earlier real pick is never replaced by a later decline —
         that is the day's call, made when it could still be placed, and
         `relock` keeps the price with it;
      3. two declines: keep the one taken when more of the slate was
         still open, because it judged more of the day. Ties go to the
         earlier, which is the one a reader has already seen.

    NOT A LOCK, and deliberately weaker than one. `ledger.relock_potd`
    holds a pick that was JOURNALED — money moved, the row is in the
    book. This holds a JUDGEMENT, including a refusal, and only against
    a strictly worse reading of the same day. A new day, a board that
    finds something, or a build with more of the slate open all move it.
    """
    if not isinstance(prev, dict) or not prev:
        return card
    if card.get("off_day"):
        return card
    # A different day is not this day's judgement at all. `date` is a
    # week label for football, so the comparison is `decided_at`'s
    # calendar day — on the EASTERN clock the day's pick is named on.
    # It compared the UTC dates until 2026-09-29, and a Monday-night NFL
    # pick decided at 00:06 UTC counted as TUESDAY's: every Tuesday build
    # that found nothing carried Monday's finished game forward ("decided
    # 00:06 UTC … this is still the best read we have").
    if _stamp_day(prev.get("decided_at")) != _stamp_day(card.get("decided_at")):
        return card
    # …AND ANOTHER SLATE'S JUDGEMENT IS NOT THIS SLATE'S. Basketball, hockey
    # and baseball roll their slate at 5 AM Eastern (launch._slate_date), so
    # a build just after midnight is still judging LAST night's slate on
    # what is already today's Eastern day. Both cards name their slate.
    if (str(prev.get("date") or "") and str(card.get("date") or "")
            and str(prev.get("date")) != str(card.get("date"))):
        return card
    if str(prev.get("sport") or "") != str(card.get("sport") or ""):
        return card
    if has_pick(card):
        return card
    # A REFUSAL THAT SAW NOTHING HOLDS NOTHING (2026-10-20, NBA opening
    # night). The tie rule below keeps the earlier of two equal readings,
    # which is right for two readings of one board and wrong when both read
    # zero: a decline made at 12:17 AM Eastern, before a line was posted,
    # stood all day as "decided 04:17 UTC, when 0 of the slate had not
    # started … still the best read we have". Zero open candidates judged
    # nothing, so the newer reading stands.
    if not has_pick(prev) and int(prev.get("open_candidates") or 0) <= 0:
        return card
    # `>=`, NOT `>`. Two readings of an unchanged board must not churn
    # the card — Ethan, 2026-09-15: "it will be different picks every
    # time." A tie keeps the one a reader has already seen.
    if has_pick(prev) or int(prev.get("open_candidates") or 0) >= int(
            card.get("open_candidates") or 0):
        out = dict(prev)
        # WHY THE READER IS SEEING AN OLDER CARD, on the card. A stale
        # judgement presented as a fresh one is the failure this repo
        # keeps paying for; `generated_at` stays honest about the build.
        out["generated_at"] = card.get("generated_at") or out.get("generated_at")
        out["carried"] = (
            f"decided {str(prev.get('decided_at') or '')[11:16]} UTC, when "
            f"{int(prev.get('open_candidates') or 0)} of the slate had not "
            f"started — since then the day has moved on and this is still "
            f"the best read we have")
        return out
    return card


#: Boards that name a Pick of the Day but are not league boards the player
#: routes search (`routes.BOARD_FILES`): the fight card, since 2026-10-14.
CARD_FILES = {"ufc": "ufc.json"}


def previous_card(sport: str, built_dir=None) -> dict | None:
    """The card this sport published last build, or None.

    `data/built/<board>.json` is the UNREDACTED board — `web/data`'s copy
    has `pick_of_the_day` stripped, because it is a paid key, so reading
    the published one would see `{}` and carry nothing forward.

    NEVER RAISES. A missing file is the first build of a session, an
    unreadable one is a disk problem, and neither is a reason to fail a
    board that has already priced everything else — the rule the whole of
    `attach` follows.
    """
    import json
    import os
    from .routes import BOARD_FILES, ROOT
    name = (BOARD_FILES.get(str(sport or "").lower())
            or CARD_FILES.get(str(sport or "").lower()))
    if not name:
        return None
    path = os.path.join(str(built_dir or os.path.join(str(ROOT), "data",
                                                      "built")), name)
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
        card = (got or {}).get("pick_of_the_day")
        return card if isinstance(card, dict) and card else None
    except Exception:                                         # noqa: BLE001
        return None


#: The leagues whose builds hand `attach` their game lines (`game_lines`):
#: the ones whose Most Likely board carries no game market at all.
LINE_LEAGUES = ("nba", "wnba", "nhl", "cbb")


def _field(game, key, default=None):
    """One field of a slate game, whether it is an object or a dict."""
    if isinstance(game, dict):
        return game.get(key, default)
    return getattr(game, key, default)


def game_lines(games, date: str, board_games=None) -> list:
    """THE GAME LINES PINNACLE QUOTED, as rows the selector can name — for
    a league whose Most Likely board carries no game market.

    Ethan, 2026-10-14: "we only show the pick of the day record for nfl
    and mlb but no other sport. Fix that". The basketball and hockey
    boards hand `attach` player props only: no game market is measured for
    either league, so `likely.from_game_bet` keeps every game line off
    their Most Likely boards (by Ethan's own rule, 2026-09-02: a market
    with no figure stays off), and the day's pick is game markets only
    (§3f). Two leagues that could never name a pick, whatever the prices.

    THE BOARD'S RULE IS ABOUT RANKING; THIS PICK DOES NOT RANK ON OUR
    MODEL. `shortfall` asks a row priced against an exchange or a sharp
    book for no ranking figure at all — its fair is Pinnacle's, not ours —
    so the measurement the board waits for says nothing about these rows.
    And Ethan, 2026-09-16: "the selector should see the full game list so
    no prop or game is left unscanned."

    WHAT A ROW IS: one side of one game market Pinnacle quoted two ways AT
    THE LINE the soft book posts (a fair at 221.5 says nothing about a bet
    at 222), at the best soft price for that side and the book posting it,
    against Pinnacle's de-vigged fair — the slate's own fields, which the
    odds pull already sets on every game (`oddsapi.apply_odds_to_slate`),
    so no request of its own. NOTHING IS WAIVED: today's game, not under
    way, a real book, the band, the 50% floor, 2% EV and the ceiling on a
    gap too big to trust all hold. Nothing here is our model's opinion, so
    `model_prob` is empty and the card prints no "our number".

    ``board_games`` is the board's own games list, whose `live` block is
    where a game's state lives once the build has read the scoreboard.

    THE PRICE'S AGE RIDES ALONG (review, 2026-10-14). The odds pull marks a
    game priced off a payload past its freshness bar `price_stale` — shown,
    never recommended — and the first cut of this read the prices and not
    the mark, so the day's pick could have been named at a number up to two
    days old. The rows carry `price_age_s` and `price_stale`, and
    `disqualify` refuses a stale one. And THE GAME'S OWN DATE, where the
    slate game has one: the build's date is right for a one-day slate and
    proves nothing about a game from another day.
    """
    from .odds import devig_two_way
    states = {}
    for gd in board_games or []:
        if isinstance(gd, dict) and isinstance(gd.get("live"), dict):
            states[(gd.get("home"), gd.get("away"))] = gd["live"].get("state") or ""
    day = str(date or "")[:10]
    out: list = []
    for g in games or []:
        home, away = _field(g, "home") or "", _field(g, "away") or ""
        if not home or not away:
            continue
        own = _field(g, "live")
        state = states.get((home, away)) or (
            own.get("state") if isinstance(own, dict) else getattr(own, "state", "")) or ""
        played = str(_field(g, "date") or "")[:10] or day
        base = {"kind": "game", "home": home, "away": away, "matchup": f"{away} @ {home}",
                "game_date": played, "date": played, "kickoff": _field(g, "kickoff") or "",
                "live": state == "live", "started": state in ("live", "final"),
                "sharp_anchored": True, "prob_source": "sharp", "model_prob": None,
                "implied_prob": None, "bettable": True, "injury_status": "",
                "price_age_s": _field(g, "price_age_s"),
                "price_stale": bool(_field(g, "price_stale", False)),
                "from_game_lines": True}

        def side(market, label, player, team, opp, side_, line, odds, book, fair):
            try:
                odds = int(odds)
            except (TypeError, ValueError):
                return
            if not odds or not str(book or "").strip():
                return
            out.append({**base, "market": market, "bet_type": market,
                        "market_label": label, "player": player, "pick_label": player,
                        "headline": player, "team": team, "opponent": opp, "pick": team,
                        "side": side_, "line": line, "odds": odds, "book": str(book),
                        "sharp_fair": round(fair, 4)})

        def pair(a, b):
            try:
                a, b = int(a or 0), int(b or 0)
            except (TypeError, ValueError):
                return None
            return devig_two_way(a, b) if a and b else None

        fair = pair(_field(g, "sharp_home_ml"), _field(g, "sharp_away_ml"))
        if fair:
            side("moneyline", "Moneyline", f"{home} ML", home, away, "", None,
                 _field(g, "home_ml"), _field(g, "home_ml_book"), fair[0])
            side("moneyline", "Moneyline", f"{away} ML", away, home, "", None,
                 _field(g, "away_ml"), _field(g, "away_ml_book"), fair[1])
        spread, sharp = _field(g, "spread"), _field(g, "sharp_spread")
        fair = pair(_field(g, "sharp_spread_home_odds"), _field(g, "sharp_spread_away_odds"))
        if fair and spread is not None and sharp is not None and float(spread) == float(sharp):
            line = float(spread)
            side("spread", "Spread", f"{home} {line:+g}", home, away, f"{line:+g}", line,
                 _field(g, "spread_home_odds"), _field(g, "home_spread_book"), fair[0])
            side("spread", "Spread", f"{away} {-line:+g}", away, home, f"{-line:+g}", -line,
                 _field(g, "spread_away_odds"), _field(g, "away_spread_book"), fair[1])
        total, sharp = _field(g, "total"), _field(g, "sharp_total")
        fair = pair(_field(g, "sharp_total_over_odds"), _field(g, "sharp_total_under_odds"))
        if fair and total is not None and sharp is not None and float(total) == float(sharp):
            line = float(total)
            side("total", "Total", f"Over {line:g}", home, away, "Over", line,
                 _field(g, "total_over_odds"), _field(g, "total_over_book"), fair[0])
            side("total", "Total", f"Under {line:g}", home, away, "Under", line,
                 _field(g, "total_under_odds"), _field(g, "total_under_book"), fair[1])
    return out


def _american(price) -> int:
    """An American price as an int, or 0 for a missing or unreadable one."""
    try:
        return int(float(price))
    except (TypeError, ValueError):
        return 0


def fight_lines(bouts, now=None) -> list:
    """THE FIGHTS PINNACLE PRICED, as rows the selector can name: the UFC
    card's Pick of the Day. Ethan, 2026-10-14, "do 1-11", to "A Pick of the
    Day for the UFC card? Every other league that names one now records it;
    UFC names none": yes.

    ``bouts`` is the build's own list, one per bout on the card: ``{"a",
    "b", "commence", "books": {book: (a_odds, b_odds)}, "price_age_s",
    "card_pick", "a_flags", "b_flags"}``. The books are every book's pair
    off the payload the build already bought (`ufc_build.all_h2h`), so this
    makes no request of its own.

    `game_lines`' RULE, ON THE ONE MARKET A FIGHT HAS. Each fighter's
    moneyline where Pinnacle quoted the fight two ways, at the best price a
    book you can bet is posting and the book posting it, against Pinnacle's
    de-vigged fair. Nothing is waived: the bout is today, not started,
    priced at a real book inside the freshness bar, in the band, at least
    the confidence floor by Pinnacle's fair and 2% EV against it.

    THE BOUT'S DAY IS ITS START ON THE EASTERN CLOCK, as every league's
    day is: the odds feed dates a bout by its UTC start, and a main card at
    10 PM Eastern is the next day in UTC. STARTED IS THE LISTED START: once
    it has passed, the fighter is never the pick, however late the walkout.

    THE CARD'S OWN MODEL IS NEVER THE EVIDENCE — `model_prob` is empty and
    the card prints no "our number" — but it can take a fighter away. A
    fighter the card's model picks against (``card_pick`` is his opponent),
    or one carrying a red flag the card's gate will not bet through, gets
    ``card_veto``, which `shortfall` refuses on.
    """
    import datetime as _dt
    from .odds import devig_two_way, is_sharp_book
    from .sources.oddsapi import price_is_current
    when = now or _dt.datetime.now(_dt.timezone.utc)
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    out: list = []
    for bout in bouts or []:
        if not isinstance(bout, dict):
            continue
        a, b = str(bout.get("a") or "").strip(), str(bout.get("b") or "").strip()
        try:
            start = _dt.datetime.fromisoformat(
                str(bout.get("commence") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if not a or not b:
            continue
        if start.tzinfo is None:
            start = start.replace(tzinfo=_dt.timezone.utc)
        fair, best = None, {}
        for book, pair in (bout.get("books") or {}).items():
            prices = list(pair or ()) + [None, None]
            ao, bo = _american(prices[0]), _american(prices[1])
            if is_sharp_book(str(book)):
                if fair is None and ao and bo:
                    fair = devig_two_way(ao, bo)
                continue
            for me, price in ((a, ao), (b, bo)):
                if price and (me not in best or price > best[me][0]):
                    best[me] = (price, str(book))
        if not fair:
            continue
        age = bout.get("price_age_s")
        day = slate_day(start)
        base = {"kind": "game", "home": a, "away": b, "matchup": f"{a} vs {b}",
                "fight": f"{a} vs {b}", "game_date": day, "date": day,
                "kickoff": start.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "live": False, "started": start <= when,
                "sharp_anchored": True, "prob_source": "sharp", "model_prob": None,
                "implied_prob": None, "bettable": True, "injury_status": "",
                "price_age_s": age,
                "price_stale": age is not None and not price_is_current(age),
                "from_fight_lines": True}
        card = str(bout.get("card_pick") or "").strip()
        for me, them, flags, p in ((a, b, bout.get("a_flags"), fair[0]),
                                   (b, a, bout.get("b_flags"), fair[1])):
            if me not in best:
                continue
            odds, book = best[me]
            flags = [str(f) for f in (flags or []) if str(f).strip()]
            veto = (f"the card’s own model picks {them}" if card == them
                    else f"a red flag on {me}: {flags[0]}" if flags else "")
            out.append({**base, "market": "moneyline", "bet_type": "moneyline",
                        "market_label": "Moneyline", "player": f"{me} ML",
                        "pick_label": f"{me} ML", "headline": f"{me} ML",
                        "team": me, "opponent": them, "pick": me, "side": "",
                        "line": None, "odds": odds, "book": book,
                        "sharp_fair": round(p, 4), "card_veto": veto})
    return out


def _board_date(result: dict) -> str:
    """The board's own date: `date`, or the fight card's `event_date`."""
    return str(result.get("date") or result.get("event_date") or "")


#: What the card prints of the board's best bet on a day it names no pick.
BOARD_BEST_FIELDS = ("player", "team", "market", "market_label", "side",
                     "line", "odds", "book", "stake_units", "ev_per_unit",
                     "game_date", "kickoff",
                     # HIS FACE AND THE OTHER SIDE (2026-11-14): the Pick of
                     # the Day page draws the best bet's photo or its team's
                     # logo beside it, and names the game it is in.
                     "headshot", "opponent")

#: A TEAM'S MARK, ON THE CARD (Ethan, 2026-11-14, a screenshot of the Pick of
#: the Day page: "missing logos and shit"). The Rice pick wore a "RIC" text
#: badge and read "RICE vs TULN": that page holds every league's card and
#: loads no league's board, and college's schools ride only in their own
#: board file (761 of them, five megabytes public). So each card carries
#: what it draws — its teams' ESPN ids, names and colours, off the board's
#: own team table (`team_marks`). The pick's go on the card (the public copy
#: keeps them exactly when it keeps the pick, gate.free_potd); the board's
#: best bet's ride inside `board_best`, members' only like the rest of it.
MARK_FIELDS = ("id", "name", "nick", "short", "loc", "primary", "secondary", "logo")


def team_marks(result: dict, *teams) -> dict:
    """{abbr: {id, name, nick, colours, logo}} for each of ``teams`` the
    board's team table knows; {} when it knows none. College football's
    table calls its second colour ``alt``; the page reads ``secondary``."""
    table = (result or {}).get("teams") if isinstance(result, dict) else None
    out: dict = {}
    if not isinstance(table, dict):
        return out
    for t in teams:
        row = table.get(t) if t else None
        if not isinstance(row, dict) or t in out:
            continue
        m = {k: row[k] for k in MARK_FIELDS if row.get(k) not in (None, "")}
        if "secondary" not in m and row.get("alt"):
            m["secondary"] = row["alt"]
        if m:
            out[t] = m
    return out


def _bet_words(row: dict) -> str:
    """The bet in words, once: "DAL +3.5 Spread", "Over 221.5 · BOS @ NYK",
    "Jalen Brunson Over 26.5 Points". A spread row carries its signed number
    as `side` and again as `line` (the card's 2026-09-15 "LAA +1.5 1.5"), so
    a side that is already the number is the number."""
    m = str(row.get("market") or "")
    team = str(row.get("team") or row.get("pick") or "")
    side = str(row.get("side") or "").strip()
    line = row.get("line")
    num = f"{float(line):g}" if isinstance(line, (int, float)) else ""
    if m == "moneyline":
        return f"{team} Moneyline"
    if m == "spread":
        signed = side if side.startswith(("+", "-")) else (f"{float(line):+g}" if num else "")
        return f"{team} {signed} Spread".replace("  ", " ")
    if m == "total":
        where = f" · {row.get('away')} @ {row.get('home')}" if row.get("home") else ""
        return f"{side.title()} {num}{where}"
    if m == "team_total":
        return f"{team} {side.title()} {num} Team Total"
    return str(row.get("headline") or " ".join(
        str(x) for x in (row.get("player"), side, num, row.get("market_label") or m) if x))


def board_best(result: dict, now=None) -> tuple:
    """(the board's strongest staked bet still to play, or None; how many
    staked bets it has still to play).

    Ethan, 2026-10-29, to "on NO BET days, show the best on the board
    tonight for members": "do all 3". His screenshots that day were the
    NBA card reading NO BET over a board that staked 66 bets — so the card
    told a member there was nothing to bet when the board was full of them.

    NOT THE LEAN, and that difference is why this may sit under a card that
    names no pick. The lean `build` keeps is a row the day's bar refused,
    which the product does not stand behind (`ledger.log_pick_of_the_day`
    will not journal it; a named lean under NO BET was the page arguing
    with itself, 2026-09-16). These are bets the board itself STAKES —
    `recommended`, sized above zero, journaled as money — under the
    board's own bar, which is looser than the day's on purpose: the day's
    pick is one game line against a sharp fair, the board is every edge it
    prices. A day the stricter bar sits out is not a day without a bet.

    STAKED THE WAY THE HEARTBEAT COUNTS (launch._board_counts), with a real
    price, and still to play by the journal's own clock (`_started`).
    STRONGEST BY THE BOARD'S OWN MEASURE: today's games first, then the
    stake it sized, then the edge a unit.
    """
    today = slate_day(now)
    staked = []
    # The bench as the record left it, read once (gameparlays.stake_plan): a bench the record has lifted
    # (stakeplan.MARKET_RELEASE_N graded since, making money; the NBA's points on 10 December) lifts here too.
    from .gameparlays import stake_plan
    plan = stake_plan()
    for key in ("recommendations", "game_bets"):
        for r in result.get(key) or []:
            if not isinstance(r, dict) or not r.get("recommended") \
                    or r.get("has_market") is False \
                    or str(r.get("book") or "").lower() == "proxy":
                continue
            try:
                stake, odds = float(r.get("stake_units") or 0), int(r.get("odds") or 0)
            except (TypeError, ValueError):
                continue
            # Past the stake rule's price cap (engine/stakeplan
            # EDGE_MAX_ODDS, +130) a pick is tracked on paper, not staked.
            from .stakeplan import market_benched, priced_out
            # Nor in a benched market (stakeplan.MARKET_BENCH): tracked, not
            # staked. The NFL's board is the one that names no league.
            if stake > 0 and abs(odds) >= 100 and not priced_out("edge", odds) \
                    and not (key == "recommendations"
                             and market_benched(result.get("sport") or "nfl", r.get("market"), plan)) \
                    and not _started(r, now):
                staked.append(r)
    if not staked:
        return None, 0

    def strength(r):
        ev = r.get("ev_per_unit")
        return (_row_day(r) == today, float(r.get("stake_units") or 0),
                float(ev) if isinstance(ev, (int, float)) else 0.0)
    best = max(staked, key=strength)
    out = {k: best[k] for k in BOARD_BEST_FIELDS if best.get(k) not in (None, "")}
    out["label"] = _bet_words(best)
    # The card says "tonight" only of tonight: an NFL Thursday's best can be
    # Sunday's game.
    out["tonight"] = _row_day(best) == today
    return out, len(staked)


def attach(result: dict, sport: str, now=None, cut=None,
           prev: dict | None = None, built_dir=None, lines=None) -> str:
    """Put the day's pick on a finished board. Returns a build-log line.

    ONE HOOK, CALLED FROM EVERY BUILD, for the reason
    `livepicks.attach_tracker` exists: five builds each assembling this
    inline is five chances for one of them to drift, and the drift shows
    up as a sport whose Pick of the Day quietly uses a different bar.

    NEVER RAISES. A board that cannot produce a pick is a day without
    one, which is a fact the page can render; an exception here would
    take down a build that had already priced everything else. The
    failure lands in the JSON as `pick_of_the_day_error`, where the page
    can see it, rather than only in a log the launcher swallows.

    ``cut`` IS THE REST OF THE BOARD — the rows `likely.build` refused a
    SEAT rather than refusing on the merits (`likely.build`'s own `cut`
    argument). Ethan, 2026-09-16: "I think the selector should see the
    full game list so no prop or game is left unscanned."

    WHY THE SEAT WAS THE WRONG GATE FOR THIS. `GAME_LIMIT` keeps the
    twenty LIKELIEST game rows, and this module's band exists to throw
    the likeliest rows away — no in-band price can imply more than 58.8%.
    So the cap was discarding, by construction, the part of the board
    this feature shops in: a sharp-anchored +130 dog with a real edge
    sits at position 21 on a probability ranking and was never
    considered. The two rankings answer different questions and the cap
    only ever meant to answer the page's.

    NOTHING IS WAIVED. Every row in `cut` already cleared `likely
    .admissible` and every refusal in `from_prop` / `from_game_bet`, and
    it still has to clear `disqualify` and `shortfall` here. The pool
    grew; the bars did not move. Props in it are refused on the first
    line of `disqualify` (game markets only), which is why this takes
    the whole cut rather than a filtered one — the market policy lives
    in one place and the pool does not need to know it.
    """
    # WHERE THE CUT ROWS COME FROM, and why they arrive on the result.
    #
    # `cut` is the explicit door and is what tests use. The builds use
    # the key: NFL assembles its board inside `engine.pipeline` and calls
    # this from `nfl_build`, so there is no local variable to hand over —
    # the two are a dict apart. One mechanism for all five leagues beats
    # four explicit arguments and one smuggled key.
    #
    # POPPED, NOT READ. These rows are deliberately NOT on the published
    # board (`GAME_LIMIT` is a real page-weight decision and the MLB
    # payload is already 8 MB), so the key must not survive to
    # `gate.publish`. Popping here makes that structural rather than a
    # thing five builds each have to remember — see
    # `test_the_pool_never_reaches_the_published_board`.
    pool_key = result.pop(POOL_KEY, None)
    if cut is None:
        cut = pool_key
    try:
        seated = result.get("most_likely") or []
        # THE LIKELY PICK OF THE DAY, ONCE IT IS ON (engine/likelypotd: its registered test passed, or the owner
        # switched it on; 16 December 2026). Every league with a one board takes its pick from the one board's rule
        # (`build_likely`) instead of the pool below; the fight card keeps its own. Off, nothing changes here.
        from . import likelypotd
        likely = likelypotd.on(sport)
        pool = [] if likely else list(seated) + [r for r in (cut or []) if isinstance(r, dict)]
        # THE GAME LINES (`game_lines`), for a league whose board carries
        # none. Selected over and NEVER SEATED on the Most Likely board —
        # the seating below walks `cut` only — because that board holds
        # measured markets and these are not; the build hands them to the
        # relock beside it instead. A line the board already holds is the
        # board's row.
        if lines and not likely:
            from .ledger import potd_row_key
            held = {potd_row_key(r) for r in pool}
            pool += [r for r in lines
                     if isinstance(r, dict) and potd_row_key(r) not in held]
        # THE DAY'S JUDGEMENT, NOT THE LAST BUILD'S. `carry` refuses to
        # let a pool that has lost its started games overwrite a reading
        # taken when more of the slate was open — see its docstring for
        # the college Saturday that prompted it.
        result["pick_of_the_day"] = carry(
            build_likely(result, sport, _board_date(result), now=now) if likely
            else build(pool, sport, _board_date(result), now=now),
            prev if prev is not None else previous_card(sport, built_dir))
    except Exception as exc:                                  # noqa: BLE001
        result["pick_of_the_day_error"] = str(exc)
        # AND A CARD REGARDLESS, which this did not do until 2026-09-16.
        #
        # The docstring above promises the failure "lands in the JSON as
        # `pick_of_the_day_error`, where the page can see it". The page
        # could not: `renderPickOfTheDay` bails on a MISSING
        # `pick_of_the_day` before it ever looks at the error key, so the
        # single state that branch was written for was the one state it
        # could never draw. The zone went blank and nothing anywhere said
        # why — on the most valuable slot on the page.
        #
        # THE SHAPE IS `build`'s OWN, AND IT IS OBTAINED FROM `build`.
        #
        # Writing the fields out by hand here is how this drifts: a real
        # card carries `band`, `considered`, `min_ev`, `payout_band` and
        # `generated_at` as well as the obvious four, and a reader that
        # meets a card without them either crashes or silently skips. So
        # the empty-pool card IS the template — one call, the simplest
        # path `build` has, and the error is laid over it.
        day = _board_date(result)
        try:
            card = build([], sport, day, now=now)
        except Exception:                                     # noqa: BLE001
            # `build` itself is broken, not just this board. A minimal
            # card still beats a missing key: the page can render "no
            # pick, here is why" from these four and nothing else needs
            # to be true for that.
            card = {"sport": sport, "date": day, "pick": None, "census": {}}
        card["note"] = f"the selector could not run on this board — {exc}"
        card["error"] = str(exc)
        try:
            card["verdict"] = verdict(card)
        except Exception:                                     # noqa: BLE001
            card["verdict"] = {"bet": False, "say": card["note"]}
        result["pick_of_the_day"] = card
        return f"pick of the day: error — {exc}"
    got = result["pick_of_the_day"]
    pick = got.get("pick")
    # A PICK FROM BEYOND THE CAP IS SEATED ON THE BOARD.
    #
    # Everything downstream finds the day's pick by looking for its row
    # among `most_likely`: `ledger.relock_potd` re-points the card at it
    # every build, the card's door opens the row's page, and the Live
    # tab maps the journal row back through the board. A pick that is
    # not there still works — `relock` falls back to the journal and
    # says `off_board` — but that fallback exists to DESCRIBE a rare
    # accident, and left alone this change would have made it the
    # normal state of every widened pick: a card reading "shown from the
    # journal at the price it was locked at" every night, with a price
    # that never refreshes.
    #
    # One row, appended rather than inserted, so the board's own
    # probability order is untouched for every reader that assumes it.
    # NEVER RAISES, like everything else in this function. A board whose
    # `most_likely` is not a list is not a reason to take down a build
    # that has already priced everything else — and the cost of failing
    # here is small and already handled: `relock` falls back to the
    # journal row and says `off_board`, which is precisely the case that
    # fallback was written for.
    try:
        if isinstance(pick, dict) and isinstance(seated, list) \
                and not any(r is pick for r in seated):
            for row in (cut or []):
                if row is pick or (isinstance(row, dict)
                                   and _same_row(row, pick)):
                    seated.append(row)
                    result["most_likely"] = seated
                    got["from_beyond_the_cap"] = True
                    break
    except Exception:                                         # noqa: BLE001
        pass
    # A DAY THE PICK SITS OUT, AND THE BOARD STILL BETS (`board_best`).
    # Recomputed every build and dropped when gone: a card carried from an
    # earlier build must not name a bet that has since started. Inside the
    # card, so it is paid exactly as the card is (gate.PAID_KEYS).
    got.pop("board_best", None)
    got.pop("board_staked", None)
    try:
        if not got.get("off_day") and not has_pick(got):
            best, n = board_best(result, now=now)
            if best:
                got["board_best"], got["board_staked"] = best, n
    except Exception:                                         # noqa: BLE001
        pass
    # THE CARD'S TEAMS, AS THE PAGE DRAWS THEM (`team_marks`), stamped
    # every build like the best bet above, so a carried card wears today's.
    got.pop("marks", None)
    try:
        if isinstance(got.get("pick"), dict):
            marks = team_marks(result, got["pick"].get("team"), got["pick"].get("opponent"))
            if marks:
                got["marks"] = marks
        if isinstance(got.get("board_best"), dict):
            marks = team_marks(result, got["board_best"].get("team"), got["board_best"].get("opponent"))
            if marks:
                got["board_best"]["marks"] = marks
    except Exception:                                         # noqa: BLE001
        pass
    if pick is None:
        return f"pick of the day: NO BET ({got.get('note', 'no candidate')})"
    where = f"{pick.get('player', '')} {pick.get('market_label') or pick.get('market', '')}".strip()
    if pick.get("below_bar"):
        return (f"pick of the day: NO BET — below the bar: {where} "
                f"({pick['below_bar']}); shown, not recorded")
    # THE LOG LEADS WITH THE CALL for the same reason the card does: the
    # operator reading `journalctl` is asking the same question the
    # reader is, and "pick of the day: TOR Moneyline at -118" does not
    # answer it on a day the engine declined.
    #
    # AND IT IS GUARDED, because since `carry` this line can be handed a
    # card THIS BUILD DID NOT MAKE. Every field below came from `_card`
    # a moment earlier and was guaranteed; a card carried from an
    # earlier build is only as complete as that build was, and one
    # missing number formatted here would raise out of a function whose
    # docstring promises it never does — taking down a board that had
    # already priced everything else, to garnish a log line.
    if got.get("source") == LIKELY_SOURCE:
        try:
            return (f"pick of the day: BET {STAKE_UNITS:g}u on {where} at {pick.get('odds')} — the Likely Pick of "
                    f"the Day ({pick.get('tier_label') or 'one board'}, our chance "
                    f"{round(float(pick.get('model_prob') or 0) * 100)}%)")
        except Exception:                                     # noqa: BLE001
            return f"pick of the day: BET {where} at {pick.get('odds')} (the Likely Pick of the Day)"
    try:
        return (f"pick of the day: BET "
                f"{got.get('verdict', {}).get('stake', STAKE_UNITS):g}u on "
                f"{where} at {pick.get('odds')} — "
                f"{pick.get('evidence')} fair "
                f"{round(float(pick.get('fair_prob') or 0) * 100)}%, "
                f"{pick.get('ev_units'):+.3f}u EV, pays "
                f"{pick.get('payout_units')}u")
    except Exception:                                         # noqa: BLE001
        return f"pick of the day: BET {where} at {pick.get('odds')}"


#: Leagues the cross-board top pick considers, in the order a tie is broken.
#: NOT a ranking of how good each league's picks are — that would be an
#: assertion of exactly the kind this module refuses. It is a stable
#: order so that two picks identical on every measured quantity resolve
#: the same way on every run, instead of the answer depending on which
#: board finished writing first.
TOP_PICK_LEAGUES = ("nfl", "cfb", "mlb", "nba", "wnba", "nhl", "ufc", "cbb")
# HOCKEY AND THE FIGHT CARD JOINED ON 2026-10-30. Both have named a Pick of
# the Day since October (`nhl_build`, `ufc_build` call `attach`), and the
# day's top pick — "across every league" — had never looked at either: the
# list was written on 2026-09-15, before either board existed.


def _pick_is_today(pick_of_the_day: dict, today: str) -> bool:
    """Is this board's pick for the day we are actually in?

    THE FAILURE THIS EXISTS FOR. Every board publishes its own file on
    its own schedule, and a league out of season — or one whose build
    threw — leaves a perfectly well-formed `pick_of_the_day` on disk
    from whenever it last ran. A cross-board chooser with no date check
    would happily crown a pick from a game that finished on Saturday and
    present it as today's, and nothing about the card would look wrong. This is the same shape as the stale price ceiling
    (`oddsapi.price_is_showable`) one layer up.
    """
    got = card_day(pick_of_the_day)
    return bool(got) and got == str(today or "").strip()


def card_day(card: dict) -> str:
    """The calendar day a card is for.

    Its `date` when that IS a day — and the day it was judged on when the
    board is dated by WEEK. The NFL's board carries "2026-W08", so the
    plain comparison above refused every NFL card: from 2026-09-15 to
    2026-10-30 the day's top pick, "across every league", could not come
    from the NFL on any day (found in the 2026-10-30 audit). `decided_at`
    is the reading `carry` keeps, stamped when it was taken."""
    card = card or {}
    got = str(card.get("date") or "").strip()
    if len(got) == 10 and got[4] == "-" and got[7] == "-":
        return got
    return _stamp_day(card.get("decided_at") or card.get("generated_at"))


def day_top_pick(boards: dict, today: str, now=None, locked=None) -> dict:
    """The one pick across EVERY league, or the reason there is not one.

    Ethan, 2026-09-15: "a model that picks one pick for the pick of the
    day, which is a guaranteed lock for the day." Singular, and for the
    DAY rather than for a league — `build` above produces one per sport,
    so a reader on the MLB page and a reader on the NFL page were being
    shown different "picks of the day" and neither was the day's.

    NOT NAMED FOR THE WORD HE USED, and the reason is at the top of this
    module: no bet is guaranteed, and "lock of the day" is on the banned
    list `tests/test_potd_card.py` keeps precisely so the page cannot
    promise a paying reader a certainty. The first draft of this feature
    was called `lock_of_the_day` end to end and would have put those
    four words on the card — the banned-list test did not catch it only
    because it scoped itself to the one renderer that existed when it
    was written. That gap is closed there; this is the same decision
    applied to the thing it was made about. What this IS is a
    comparative — the highest-ranked pick on the whole site today —
    which is a claim the ranking can actually support.

    WHY THIS IS A COMPARISON AND NOT A NEW MODEL. `rank_key` already
    orders picks on three quantities that know nothing about which sport
    they came from: which witness stands behind the fair, how big the
    edge is in points, and what the price pays. Nothing in it needs a
    per-league calibration, so the cross-board answer is the same
    comparator applied to a longer list. A separate cross-sport bar
    would be a second set of numbers to keep honest, measured on
    nothing.

    ``boards`` is ``{sport: published board dict}``. Returns the card
    plus the league it came from, the runners-up, and a census of every
    league that offered nothing and why.

    A QUALIFYING PICK ALWAYS BEATS A BELOW-BAR ONE, whatever the tiers
    say. `build` publishes its best available when nothing clears, so a
    below-bar row is on the board by design; letting one outrank a pick
    that cleared every gate would quietly undo the gates.

    ``locked`` IS THE CLAIM EACH LEAGUE ALREADY MADE — `ledger.
    locked_potd_keys`, the first qualifying pick journaled for each sport
    today. Pass it and a qualifying pick is considered ONLY if it is that
    pick.

    WHY THAT IS NOT OPTIONAL POLISH. The boards rebuild all day. Without
    it this function ranks whatever is on them at the moment it runs, so
    the day’s top pick could be an MLB bet at noon and, after that bet
    lost, an NFL one at eight — with nothing anywhere recording the first
    claim. That is choosing after seeing how the day is going, and it is
    the precise failure `ledger.log_pick_of_the_day` was given a lock to
    prevent one level down. Re-deriving a second lock here would be worse
    than none: two locks that disagree disagree invisibly.

    BELOW-BAR LEANS ARE EXEMPT, because they are not claims. Nothing
    journals them (`log_pick_of_the_day` refuses a `below_bar` row) and
    nothing records them, so there is no lock for them to match and the
    page still shows the strongest thing available on a day when no
    league cleared its bar.
    """
    import datetime as _dt
    clear: list = []
    below: list = []
    census: dict = {}

    def _tally(why: str) -> None:
        census[why] = census.get(why, 0) + 1

    order = {s: i for i, s in enumerate(TOP_PICK_LEAGUES)}
    seen = sorted((boards or {}).items(),
                  key=lambda kv: (order.get(kv[0], len(order)), kv[0]))
    for sport, board in seen:
        if not isinstance(board, dict):
            _tally(f"{sport}: no board")
            continue
        if board.get("pick_of_the_day_error"):
            _tally(f"{sport}: the board could not choose a pick")
            continue
        potd = board.get("pick_of_the_day") or {}
        pick = potd.get("pick")
        if not isinstance(pick, dict):
            _tally(f"{sport}: {potd.get('note') or 'no pick on the board'}")
            continue
        if not _pick_is_today(potd, today):
            _tally(f"{sport}: the board has not rebuilt today "
                   f"(its pick is dated {potd.get('date') or 'nothing'})")
            continue
        entry = dict(pick)
        entry["sport"] = sport
        if pick.get("below_bar"):
            below.append(entry)
            continue
        if locked is not None:
            from .ledger import potd_row_key
            want = locked.get(sport)
            got = potd_row_key(pick)
            if want is None:
                _tally(f"{sport}: nothing locked for today yet")
                continue
            if got is None or tuple(got) != tuple(want):
                # THE BOARD HAS MOVED ON AND THE CLAIM HAS NOT. The
                # league is showing a different pick than the one it
                # journaled this morning; the journaled one is what we
                # said, so the board's current favourite does not get to
                # stand in for it.
                _tally(f"{sport}: the board has changed its pick since "
                       f"the one it locked today")
                continue
        clear.append(entry)

    clear.sort(key=lambda p: (rank_key(p), order.get(p["sport"], len(order))))
    below.sort(key=lambda p: (rank_key(p), order.get(p["sport"], len(order))))

    out = {
        "date": str(today or ""),
        "generated_at": (now or _dt.datetime.now(_dt.timezone.utc))
        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "leagues_seen": len(seen),
        # HOW MANY THERE WERE SUPPOSED TO BE. `leagues_seen` alone
        # cannot tell a complete answer from a partial one, and the
        # page's "nothing cleared in ANY league" is only true of a
        # complete one. A caller that drops a league before it gets here
        # shows up as a gap between these two numbers.
        "leagues_expected": len(TOP_PICK_LEAGUES),
        "candidates": len(clear) + len(below),
        "census": census,
        # THE BAND AS STATED TO A READER — see `effective_max_odds`.
        # `MAX_ODDS` still bounds the candidate pool; it has not been
        # a reachable PRICE since `MAX_EV` shipped, and the card
        # prints this pair verbatim.
        "band": [MIN_ODDS, effective_max_odds()],
        "min_ev": MIN_EV,
    }
    # EVERY LEAGUE'S OWN CARD, BESIDE THE ONE THAT WON (2026-10-30, the
    # day the pick went free): the Pick of the Day page draws them all from
    # this one small file rather than fetching seven boards. A card is in
    # when it is for today or a day to come — the fight card's is dated for
    # its event — and a league out of season, whose card is from whenever
    # it last ran, is left out rather than shown as today's.
    out["leagues"] = {s: b["pick_of_the_day"] for s, b in seen
                      if isinstance(b, dict) and isinstance(b.get("pick_of_the_day"), dict)
                      and b["pick_of_the_day"] and card_day(b["pick_of_the_day"]) >= str(today or "")}
    winner = clear[0] if clear else (below[0] if below else None)
    if winner is None:
        out["pick"] = None
        out["sport"] = ""
        out["note"] = ("No top pick today: " + (
            "no league published a board" if not seen
            else "no league had a pick in the band"))
        out["verdict"] = verdict(out)
        return out
    out["pick"] = winner
    out["sport"] = winner.get("sport", "")
    # THE SAME CALL THE PER-LEAGUE CARD MAKES, over the row that won the
    # cross-board comparison. Derived here rather than copied off the
    # league board, because a below-bar lean can win this comparison on
    # a day no league cleared — and the league it came from published
    # "no bet" about that very row.
    out["verdict"] = verdict(out)
    # THE ONES IT BEAT, so the choice can be argued with. A single card
    # with nothing beside it is indistinguishable from a card chosen at
    # random, and this feature's entire claim is that the ORDER means
    # something.
    out["runners_up"] = [p for p in (clear + below) if p is not winner][:4]
    if winner.get("below_bar"):
        out["note"] = ("Nothing cleared the bar in any league today — this "
                       "is the best available, shown and not recorded.")
    return out


def top_pick_line(top: dict) -> str:
    """The build-log sentence. Never raises, never returns "".

    A cross-board step that prints nothing on a day it chose nothing is
    the failure `lineledger.record_note` and the rankings section were
    both dragged out of. The empty case gets the census.
    """
    try:
        pick = (top or {}).get("pick")
        if not pick:
            why = ", ".join(f"{k}" for k in sorted((top or {})
                                                   .get("census") or {}))
            return ("top pick: none — "
                    + (why or (top or {}).get("note", "no candidates")))
        where = (f"{pick.get('player', '')} "
                 f"{pick.get('market_label') or pick.get('market', '')}").strip()
        head = (f"top pick: {(top.get('sport') or '').upper()} "
                f"{where} at {pick.get('odds')}")
        if pick.get("below_bar"):
            return f"{head} — BELOW THE BAR ({pick['below_bar']}); shown, not recorded"
        # THE TIER IS RECOMPUTED IF THE CARD DID NOT CARRY IT. `_card`
        # always sets `evidence`, so this only fires on a card assembled
        # somewhere else — and "None fair 60%" in a build log is worse
        # than useless, because it reads like a measured absence.
        tier = pick.get("evidence") or evidence(pick)
        return (f"{head} — {tier} fair "
                f"{round(float(pick.get('fair_prob') or 0) * 100)}%, "
                f"beat {len(top.get('runners_up') or [])} other league pick(s)")
    except Exception as exc:                                  # noqa: BLE001
        return f"top pick: could not be described — {type(exc).__name__}: {exc}"
