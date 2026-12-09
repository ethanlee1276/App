# Model audit: NBA (December 2026)

The audit's section 4 for the NBA (docs/QELLYS_FULL_AUDIT_PROMPT.md). Every number below is read from the public record
(web/data/record.json, 8 December, 17:36 UTC) or from the code at the commit that adds this file. What only the box
can answer is named with its `homecheck.py` command; the full scoreboard by market and product, with wins above the
de-vigged price (WAP), is `homecheck.py scoreboard` (docs/RUN_NEXT.md 00v, step 1106).

**The break-even below is the price's own** (its American odds, margin included), so "hit − price" is what a
reader's money saw. WAP, against the price with its margin taken out, runs about two points kinder; the scoreboard
reads it.

## 4.1 The map

The pipeline: `nba_build.py` (it also builds the WNBA's and college basketball's boards) → `engine/nba/` (25 modules:
`pipeline.project` minutes × per-minute rate; `minutes`, `vacancy` (who inherits a sitting regular's minutes),
`rates` (rates read past twenty games), `shooting` (points and threes from volume at long-run percentages),
`prob` (the shapes), `onoff`, `stints`, `quality`, `switches`, `coherence`) → `engine/hoopsdvp` (what each defence
allows, by stat) → `engine/likely` and `engine/likelyboard` (Most Likely), `engine/gameparlays` and `engine/sgpx`
(the report's parlays and SGPX), `engine/potd`, `engine/longshots` (double-doubles since 7 December).

Ethan's NBA set (Scalpy 3.0) is held against the NFL's toolset in docs/NBA_PARITY.md, rule by rule: every pick
product is **built** and journaled; the projection's parts are measured in docs/NBA_LAB.md on two seasons of the
league's play-by-play, each idea fitted on one season and judged on the next. **Not built, on the evidence**: a
teammate's own with/without history (noisier than it helps), officials (the crew's free-throw rate moved nothing
held out), back-to-backs and home/away on the rate (nothing beyond the rate), last five over last twenty (nothing),
rebound chances (nothing beyond the defence step). **Not yet**: tonight's confirmed five (worth 5.5 to 6% on minutes
in the lab's oracle; needs a lineup source the lab cannot reach), player tracking (measured before anything reads it).

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Edge (staked) | 4738 | 62.2% | 61.8% | +0.3 | +41.34u (3.0%) |
| Most Likely | 4524 | 64.9% | 63.8% | +1.1 | +18.95u (1.7%) |
| Report picks | 936 | 67.0% | 66.6% | +0.3 | +0.31u (0.3%) |
| Pick of the Day | 23 | 43.5% | 54.1% | -10.6 | -4.28u (-18.6%) |
| Long Shots: first basket (added 9 December; the 8 December scorecard left the Long Shots out) | 261 | 5.7% (we said 11.2%) | 8.6% | -2.8 | -8.51u (-32.6%) |
| Game parlays, two legs | 343 | 46.4% (we said 40.8%) | graded at our take price | legs 67.1% vs said 63.8% | +71.18u (20.8%) |
| Game parlays, three legs | 366 | 31.1% (we said 26.3%) | graded at our take price | legs 67.7% vs said 64.0% | +84.40u (23.1%) |

The parlays' units are graded at our own take price (fair plus 5%), not a book's quote, so their ROI is high by
construction; their hit rates are real, and they beat what we said by about five points a ticket.

Most Likely's bands:

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 1871 | 57.1% | 61.5% | 3.6% |
| 0.60 to 0.75 | 2653 | 65.0% | 67.3% | 0.3% |

Most Likely by market and side, the units lost first (the fix list's order):

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| reb | over | 943 | 62.6% | 66.9% | +4.3 | -1.2% | -11.0 |
| reb_ast | under | 602 | 57.6% | 56.3% | -1.2 | -1.6% | -9.8 |
| fg3m | over | 370 | 62.0% | 64.6% | +2.6 | -0.8% | -3.1 |
| stl | over | 37 | 61.0% | 62.2% | +1.2 | -2.7% | -1.0 |
| reb | under | 323 | 59.0% | 58.2% | -0.8 | 0.0% | +0.1 |
| stl | under | 505 | 67.0% | 68.3% | +1.4 | 1.4% | +6.9 |
| blk | over | 42 | 58.7% | 73.8% | +15.1 | 21.0% | +8.8 |
| ast | over | 579 | 61.5% | 67.5% | +6.0 | 2.3% | +13.3 |
| reb_ast | over | 138 | 56.8% | 63.8% | +7.0 | 10.2% | +14.1 |
| fg3m | under | 362 | 61.8% | 65.2% | +3.4 | 4.1% | +14.9 |
| blk | under | 334 | 65.5% | 70.1% | +4.5 | 5.7% | +19.1 |
| ast | under | 289 | 59.9% | 66.1% | +6.2 | 8.2% | +23.6 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 3134 | 61.6% | 65.3% | 66.3% | 1.4% |
| within our chance | 1390 | 62.1% | 60.5% | 61.8% | 2.4% |

**What it says.** The NBA's Most Likely is the one board in the house that our own number undersells: what hit runs
2 to 7 points above what we said in ten of twelve market-sides, 4.4 points in the lower band. Rebound overs are the
one large leak: they hit 4.3 points more than we said and still lose 1.2%, because the board takes them at heavy
prices (the price, not the chance, is wrong for us there). The price-above-our-chance mark (step AIW) misleads in
this league alone: those picks hit 66.3% against the 65.3% they need, because our chance is the low number.
Points and the points combos do not appear: no points row passed the board's checks in this sample (section 4.7).

## 4.3 Rule ablation

Each adjustment's held-out effect was measured in docs/NBA_LAB.md on two seasons, each fitted on one and judged on
the other; the verdicts stand:

| Adjustment | Verdict | Evidence |
|---|---|---|
| Minutes from the role, rest and the spread (game script) | keep | the minutes model's own section; the spread's blowout pull earns |
| Vacancy (a regular out: who gets his minutes) | keep, refit weekly | `nbavacancy.py --heldout --save`; the switch follows the verdict (`engine/nba/switches`) |
| Rates read past twenty games | keep | steals 4.5% closer, turnovers 3.3%, blocks 2.7-4.0%, rebounds 2.0-3.2%, assists 1.6-2.4% |
| Shooting luck taken out | keep | threes 1.68% closer, points 0.99% |
| Defence by stat (`hoopsdvp`) | keep | per game reads as well as per possession; threes' attempts allowed a candidate (+0.1%) |
| Officials' whistle | retired before it began | nothing held out |
| Back-to-back and home/away on the rate | not built | nothing beyond the rate |
| Form blend (last five over twenty) | not built | nothing |

What is not re-measured here: the board's corrections after the projection (the calibration, the selection
haircut). That is the NBA's lever (fix 1).

## 4.4 Distribution shape

Now: points on a normal (a right-skewed count curve is built behind a switch, held off because it read the main
line a hair worse in every season), rebounds, assists and the rest on a negative binomial, each with a width from
the league's measured coefficient of variation (`engine/nba/prob`). EXP-008 (`research/exp8_nba_shape_box.py`)
tests a compound shape built from his minutes against it, scored by CRPS on the box's box scores; its run is
`homecheck`-side (the box's history.db). **Whole-number lines**: the lab found the stored corrections fitted where
half the lines were whole numbers, where a count pushes and the chance never counted the push; the alternate rungs
now carry their own correction (11-04).

## 4.5 Opportunity first

Built: minutes are projected separately (`engine/nba/minutes`: the role's base, rest, the spread's blowout risk,
vacancy, who starts tonight), then the per-minute rate. Open: minute restrictions on a return from injury are read
only through the role's recent minutes; the confirmed five (above).

## 4.6 The gap test

Built (`homecheck.py gaptest`, engine/gaptest.py): Most Likely's history bucketed by our chance less the price's
fair, by market and its measured ranking AUC, the earlier half picking and the later half judging. Waiting on the
paste (docs/RUN_NEXT.md 00v). The public record's price split above is its rough first read, and in the NBA it says
the gap the board refuses (our chance under the price) is not where the losses are, because our chance is low.

## 4.7 The unmeasured markets

The census now tells a market never measured from one measured under the bar (1d063f19); `homecheck.py ranks` prints
each market's ranking AUC beside tonight's funnel. The NBA's ranked markets (engine/rankfit.MARKETS): points,
rebounds, assists, threes, steals, blocks, turnovers and the four combos. The 95 of 177 rows refused on 8 December
"for no measured ranking" are the ones the ranks paste names.

## 4.8 Systematic errors

Over and under: both win (unders +13.7u on 2,415, overs +5.2u on 2,109); overs carry the better CLV (0.89 against
0.31). The systematic error is the level: our stated chance is low almost everywhere (4.2). Stars against role
players, national TV, early and late season, rest spots: need the journal's rows (the scoreboard's splits).

## 4.9 Extras

Minutes under blowout and foul risk: the spread's pull is in the minutes model; foul trouble is not modelled.
Vacancy: built and refit weekly. Pace and possessions: per game reads as well as per possession (the lab). Back-to-
backs: in the minutes model, nothing on the rate. The referee crew: measured, nothing.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Refit the NBA's selection haircut and calibration on the graded board (our chance is 2 to 7 points low) | ranking and the price mark read right; the board's stated chances honest | 4,524 graded: hit − said +3.3 points overall, +4.4 in the lower band | low: the weekly refit with the NBA's own fit, held out by date |
| 2 | Rebound overs at heavy prices: rank by the edge at the price, not the chance alone | the −11u leak on 943 | they hit 4.3 points over what we said and still lose 1.2% | low; shadow first |
| 3 | The points markets on Most Likely: find which check refuses them | a bigger pool for the top picks | no points row in 4,524 | the ranks paste |
| 4 | Pick of the Day | small n | 10-13 on 23 | wait for n; the Likely POTD shadow (S1) is the test |
| 5 | First basket on the Long Shots: our claim is twice what lands (11.2% said, 5.7% landed over 261, 2.8 standard errors), the picks being the candidates our chance puts furthest above the price, and the Long Shots never pass through the selection haircut | an honest claim, and the picks that are not clear of the price dropped | the record's Long Shots by sport and market, 9 December (15 won of 261, -8.50u) | the box read first: `homecheck.py longshots` (H19, engine/longshotread); the haircut runs in the pricing only on a hold, shadowed first. The double-doubles already pull toward the market's chance |
