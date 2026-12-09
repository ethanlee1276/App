# Parlays and SGPX: the audit (December 2026)

The audit's section 5 (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/record.json,
8 December, 17:36 UTC: `game_parlay_record`), and the code's at the commit that adds this file. **Every unit below is
graded at our own take price** (the legs' prices multiplied, less our assumed same-game cut), not at a price a book
quoted: those units are not money, and the ROI they show is high by construction. **The hit rates are real.** The
brief's measure for parlays is hits first, then units at real or estimated prices; the real prices are what S3 (the
desk's Ticket prices card) and the slip harvest below exist to collect.

## 5.1 Making the units real

| Brief item | State |
|---|---|
| An owner control to log a book's price on a posted ticket | Built (S3): the desk's Ticket prices card, POST /api/owner/quote → `parlayledger.record_quote`; a quoted ticket is reopened and graded at the book's price |
| Harvest SGP and SGPX prices from slips users upload | Built (engine/slipquote, 0eb5d13c): an upload with exactly a posted ticket's legs records the slip's printed price on that ticket (basis "slip"), inside a band around the legs' own prices multiplied; nothing about the member is kept; QB_SLIP_QUOTES=off turns it off |
| The by-book tax table | Declared (`parlayledger._tax_by_book`), empty until quotes arrive: it divides by `quoted_dec` |
| Label units "graded at our take price" until a product has real quotes | The scoreboard keeps them apart (`homecheck.py scoreboard`: "at a book's quote" vs "at our take price (not money)"); the Record's own wording is section 11's |

## 5.2 The record by kind: at the start, and every version posted

A game's tickets are rebuilt as lines and news move; the record counts the set each game's report carried at its
start (`at_start`, the owner's rule of 19 November), and keeps every earlier version apart ("every version posted",
step ABB). The difference is the finding of this section.

| League | Kind | At start: tickets | hit | we said | units* | Replaced before the start: tickets | hit | units* | Legs hit / we said |
|---|---|---|---|---|---|---|---|---|---|
| NHL | three | 424 | 34.7% | 31.6% | +62.0 | 397 | 37.5% | +66.0 | 68.7% / 67.9% |
| NHL | two | 393 | 47.1% | 47.1% | +23.4 | 78 | 50.0% | +8.2 | 66.7% / 68.6% |
| NHL | scorers | 410 | 10.2% | 11.1% | -8.4 | 149 | 22.1% | +61.1 | 31.7% / 33.0% |
| NBA | three | 366 | 31.1% | 26.3% | +84.4 | 323 | **17.0%** | **-134.1** | 67.7% / 64.0% |
| NBA | two | 343 | 46.4% | 40.8% | +71.2 | 71 | 35.2% | -13.8 | 67.1% / 63.8% |
| CFB | three | 96 | 29.2% | 24.3% | +21.8 | 292 | 26.7% | -52.1 | 62.3% / 62.4% |
| CFB | two | 165 | 40.6% | 39.1% | +16.0 | 46 | 41.3% | +7.4 | 61.8% / 62.5% |
| CFB | scorers | 248 | 18.5% | 17.6% | +38.0 | 72 | 19.4% | +13.0 | 44.6% / 41.7% |
| CBB | three | 28 | 21.4% | 21.7% | +5.8 | 0 | | | 64.3% / 59.9% |
| CBB | two | 61 | 41.0% | 35.6% | +13.3 | 0 | | | 64.8% / 59.7% |
| NFL | three | 97 | 24.7% | 24.4% | +2.1 | 400 | **20.5%** | **-119.2** | 64.6% / 62.4% |
| NFL | two | 112 | 39.3% | 39.9% | +3.0 | 70 | 58.6% | +37.9 | 63.8% / 63.1% |
| NFL | scorers | 119 | 21.8% | 19.0% | +24.9 | 70 | 14.3% | -18.7 | 45.4% / 43.6% |

\* at our take price, not money.

**Three-leg tickets replaced before their game lost 239 units on 1,412 (the NBA, NFL and college football's lost 305
on 1,015; hockey's won 66 on 397); the ones standing at the start won 176 on 1,011.** In the NBA the replaced
three-leg versions hit 17.0% where we said about 29.5% (323 tickets, about five standard errors under); the NFL's
posted a week early hit 20.5%. Hockey's replaced versions did as well as its kept ones.

**These are, almost all, the weeks before the lock.** Since the evening of 21 November a posted ticket is posted
again exactly as posted until its game starts (gameparlays.hold_posted, step ABB: Ethan, that evening, "You can't
keep changing shit ... I put in a bet that is no longer being recorded"), and the Record's own line says so ("since
then a posted parlay stays as it was posted"). So the losing versions were the ones a reader could bet before 21
November and see replaced; the lock is the fix, already live. What this audit adds is the check that it holds (H10,
`homecheck.py tickets`: replaced versions before and since the lock, and forward) and a line on Best Parlays saying
a posted ticket stays as posted (fix #2).

## 5.3 Fewer, stronger, shorter

On hits, two-leg tickets beat three-leg ones by construction (41% to 47% against 25% to 35%). On units at real
prices nothing can be said yet: no product has enough quoted tickets (S3). What the record does say:

* **Two-leg against three-leg at our take price:** NBA +20.8% against +23.1% ROI; NHL +6.0% against +14.6%; NFL +2.6%
  against +2.2%; CFB +9.7% against +22.7%. A book's same-game cut grows with the legs, so at real prices the three-leg
  tickets give back more of their margin than the two-leg ones; the size of that is S3's to measure.
* **SGPX (the day's strongest legs across games) against single-game tickets:** small samples (CFB 46 and 31 props
  tickets, NFL 14 and 13). The SGPX props legs hit 55% to 83% by kind against 62% to 69% for single-game legs, on
  too few tickets to rank them; SGPX touchdown tickets hit far over what we said (CFB 27.5% against 10.2% on 51), so
  their joint is under-claimed.
* **Singles against parlays:** the scoreboard prints "the same legs as singles" beside each kind
  (`homecheck.py scoreboard`, the box).

H7 (docs/AUDIT_2026-12_PLAN.md) stays registered; its bar needs real prices.

## 5.4 Joint calibration

Do tickets hit as often as we say, and as often as their legs' own hit rates would make them independent?

| League | Kind | Hit | We said | Independent at the legs' real rate | Read |
|---|---|---|---|---|---|
| NBA | three | 31.1% | 26.3% | 31.0% (67.7%³) | the legs are under-claimed (64.0% said, 67.7% hit); no correlation beyond them |
| NBA | two | 46.4% | 40.8% | 45.0% (67.1%²) | the same |
| NHL | three | 34.7% | 31.6% | 32.4% | about two points over independent (n 424, one standard error is 2.3) |
| NHL | two | 47.1% | 47.1% | 44.5% | the same |
| NFL | three | 24.7% | 24.4% | 27.0% | slightly under independent |
| CFB | three | 29.2% | 24.3% | 24.2% | five points over (n 96, one standard error is 4.6) |

Tickets hit at about the rate their legs' own hit rates give independently. The NBA's tickets beat what we said
because its legs are under-claimed (the NBA model audit's 4.8), not because the correlation priors found links. No
league shows a correlation credit the record can see; `corrfit`'s priors are not refitted on this (fix #6 is the
box's held-out read).

## 5.5 The Best Parlays page's tiers

The page ranks each league's tickets by checks (`gameparlays.rank_checks`): its class (a two-leg ticket Safe or
Balanced), one book with every leg, every leg the report's own pick, a price that can pay, and no conflict with the
game's other tickets. Top: every check agrees.

| Two-leg tickets | Top | Strong | Worth a look |
|---|---|---|---|
| NBA | 6 of 27 (22%), said 48.5% | 94 of 170 (55%), said 42.5% | 53 of 134 (40%), said 37.4% |
| NHL | 24 of 48 (50%), said 54% | 80 of 167 (48%), said 48% | 81 of 178 (46%), said 44% |
| CFB | 8 of 24 (33%), said 43% | 14 of 36 (39%), said 42% | 42 of 101 (42%), said 37% |
| NFL | 11 of 28 (39%), said 43% | 17 of 41 (41%), said 42% | 16 of 43 (37%), said 36% |
| All five leagues | **50 of 131 (38%), said 48%** | 206 of 416 (50%), said 45% | 215 of 510 (42%), said 39% |

**The Top tier is the page's worst: it claims the most and hits ten points under it,** while Strong and Worth a look
hit above what they claim. The Top tier's class check asks for every leg at 60% or more and the pair at 36%: the
likeliest legs, which are the heaviest-priced ones, where the model's chance is most often above the book's (the
same over-claim section 4 found on Most Likely's priced-above picks, docs/MODEL_AUDIT_<SPORT>.md). The three-leg Top
tier is the same in the NBA (2 of 17, said 30%) and the opposite in hockey (18 of 37, said 39%).

This was read off the whole record after the fact, so it is registered as H9 and read forward (fix #1).

## 5.6 Leg killers

Legs by market, the ones that lose tickets (hit against what we said, at start):

* NBA: rebounds and assists win (68% and 74% on two-leg tickets against 63% said); steals hit what we said (66%); the
  rebounds-and-assists combo lost (3 of 11).
* NHL: assists legs on two-leg tickets hit 66% against 71% said; saves 53% against 64% (15).
* NFL: passing touchdowns 5 of 12 against 62% said; passing yards win (77%).
* CBB: threes 6 of 16 against 61% said.
* CFB: rushing yards 57% to 60% against 64% said.

The scoreboard's "lost most to" line names the legs that sank the most tickets on the box's whole journal
(`homecheck.py scoreboard`); no leg kind is barred on this public read alone (the samples are small).

## 5.7 One-story tickets

**Built 9 December, in shadow (H21).** Each game's sim now labels every one of its games with a script (who leads at the half, or after the first period, and by how much; over or under the total: engine/losepaths, the same labels idea 1's "How it loses" reads), and builds a two-leg and a three-leg ticket from the game's priced props: the legs that come in most often in the likeliest script, one a player, each leg's own chance 50% to 85%, joined into the tickets that come in together there most often (`losepaths.story`). They are kept with the pre-game sim, never on the page, and graded as a book settles a parlay beside the game's posted tickets (simrecord.grade_game). `homecheck.py stories` reads them against the posted tickets of their length on the same games, by hit rate (no price, so no units), at 150 graded a length.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | H9: read the Best Parlays tiers forward; if Top keeps hitting under what it claims, its class check stops asking for the likeliest legs (shadow first) | the Top tier's ten points of over-claim on the tickets members bet first | 50 of 131 Top two-leg tickets against 48% said | low |
| 2 | Say on Best Parlays that a posted ticket stays as posted until its game starts (done, with the correction of a first draft that said the opposite) | a reader knows the ticket they bet is the one graded | the lock since 21 November | done |
| 3 | H10: check the lock holds (replaced versions under 5% of tickets, forward) | no reader bets a version that disappears | 1,412 replaced three-leg versions before the lock, -239u at take price | low |
| 4 | The SGPX touchdown joint: under-claimed (27.5% hit against 10.2% said, CFB 51) | honest chances on the SGPX TD tickets | 5.3 | low |
| 5 | Harvest the book's printed price from uploaded slips that match a posted ticket into `quoted_dec` (built, 0eb5d13c) | real units, and the by-book tax table starts filling | 5.1 | done |
| 6 | The box's held-out joint calibration by kind and league (the scoreboard's independent-legs line), before any `corrfit` refit | whether any correlation credit is real | 5.4 | low |
| 7 | H22: college basketball's and hockey's SGPX tickets land far under their claim (2 of 17 against 31%, 4 of 16 against 42%; 9 December); read forward at 60 decided tickets, then their joint as independent legs in shadow first | honest chances on two leagues' SGPX | the public record, 33 tickets, in-sample | low |
