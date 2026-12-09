# Pick of the Day: the audit (December 2026)

The audit's section 6 (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/record.json,
8 December, 17:36 UTC: `potd`, `potd_by_sport`, `potd_days`) and the code's at the commit that adds this file.

## What it is

`engine/potd` names one pick a league a day, built on a sharp book's two-way price: a side whose price at a soft
book is better than the sharp book's fair, near even money (the payout floor, `MIN_PAYOUT`, is 0.70 units: -142).
The module's own docstring measured, before it was built, that the best favourite inside that band on stored closes
was a coin flip at a small loss (NFL 51.4% against 55.4% implied, college 50.4% against 52.0%), so the pick is a
disagreement with the market, not a favourite.

## The record

| | Picks | W-L | Hit | Break-even (the price) | Units | ROI |
|---|---|---|---|---|---|---|
| Every league | 76 | 37-39 | 48.7% | 54.1% | -6.64 | -8.7% |
| NBA | 23 | 10-13 | 43.5% | 54.1% | -4.28 | -18.6% |
| College football | 17 | 8-9 | 47.1% | 53.9% | -1.30 | -7.7% |
| NFL | 13 | 8-5 | 61.5% | 54.7% | +1.66 | +12.8% |
| MLB | 11 | 7-4 | 63.6% | 53.5% | +1.73 | +15.7% |
| College basketball | 7 | 3-4 | 42.9% | 53.3% | -1.19 | -17.0% |
| NHL | 5 | 1-4 | 20.0% | 56.4% | -3.26 | -65.2% |

| By market | W-L | Units |
|---|---|---|
| Moneyline | 15-25 | -14.0 |
| Spread | 9-9 | -0.2 |
| Total | 12-5 | +7.0 |

CLV in line points: -0.36 on 21 picks with a close (the close moved against the pick). The process grades: 15 flat,
6 bad, 4 lucky wins, none good.

**How often it names one:** 20 of the last 28 days had a pick in some league; by league, the NBA 12 of 27 slates,
college basketball 7 of 18, college football 6 of 17, the NFL 2 of 12, the NHL 1 of 26. A day it sits out, the card
says why in one line and shows the board's best bet below its bar (`potd.build`'s note and lean).

**What it says.** The Pick of the Day does what its docstring said near-even prices do in efficient main markets: it
hits under its price and the close moves against it. Its moneylines lose (15-25); its totals win (12-5) on too few to
act on. It is the model's weakest skill priced by a sharp book's fair, as the brief says.

## The shadow: the Likely Pick of the Day (S1, built in session 1)

Each league's first row on the one Most Likely board, in the board's order, priced -200 to +120 at FanDuel or
DraftKings, before its game, one a league a day, logged to the shadow book (engine/shadowbook, `potd_likely`) and
graded beside the real one; pre-registered in docs/AUDIT_2026-12_PLAN.md (S1, H2). Its replay on the journal's Most
Likely history is `homecheck.py shadow` (RUN_NEXT 00v), read before any forward row is.

Section 4's finding bears on it: the Most Likely picks priced above our own chance lose in every league
(docs/MODEL_AUDIT_<SPORT>.md); a Likely Pick of the Day inside -200..+120 takes the board's first row whatever its
price says. H8's read (`homecheck.py withinfirst`) and S1's are read together: if H8 holds, the Likely Pick of the Day
should take the first row whose price is within our chance.

## A pick every day

The Likely Pick of the Day picks on every slate whose board has a priced row in the band; the current one sits out
most NHL and NFL slates. The switch is the owner's call once S1 earns it (pooled WAP above zero, units no fewer than
the current pick's on the same league-days).

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Read S1's replay (RUN_NEXT 00v) and its first 120 forward picks; switch the Pick of the Day to the Likely rule if it earns it | a pick that wins above its price, every day | the current one: -8.7% on 76, CLV negative | owner's call |
| 2 | If H8 holds, the Likely rule takes the first row priced within our chance | the priced-above picks' loss, kept off the day's one pick | section 4 | low |
| 3 | Moneylines: no rule from this record alone (15-25 on 40 picks across six leagues, too few to split by league); read with S1 | — | 15-25 | none now |
