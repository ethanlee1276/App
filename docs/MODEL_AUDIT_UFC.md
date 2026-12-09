# Model audit: UFC (December 2026)

The audit's section 4 for the UFC (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/
record.json, 8 December, `by_sport.ufc`) and the code's at the commit that adds this file. Ethan's rule set is
docs/UFC_MODEL.md.

## 4.1 The map

`ufc_build.py` → `engine/ufc/` (fighters, history, model, fightpath (the paths a fight can take), rounds, triangle,
camp, weighin and weighin_feed, environment, markets, moves, grade, report, live, fighterpage) → the UFC book (staked),
the fight reports, the live page. `ufcbooks.py` and `ufcvoids.py` handle prices and voided fights.

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| UFC book (staked, moneylines) | 46 | 39.1% | 35.6% | +3.5 | +2.03u (18.0%) |

Every pick has been a moneyline at an average price of +181 (all underdogs or near it).

| Our chance | n | We said | Hit |
|---|---|---|---|
| 30 to 35% | 3 | 31.7% | 100% |
| 35 to 40% | 11 | 37.9% | 27.3% |
| 40 to 45% | 18 | 42.3% | 50.0% |
| 45 to 50% | 10 | 47.9% | 20.0% |
| 50 to 55% | 3 | 51.1% | 0% |
| 55 to 60% | 1 | 58.6% | 100% |

Brier, model against the book we bet: all time 0.2553 against 0.2547 (no better); since 13 August (the current
model) 0.2589 against 0.2624 (0.0035 better, on 44). ECE 0.20. Price CLV +0.05 on the 11 picks with a close.

By book: DraftKings 0-7 (−1.80u), FanDuel 2-0 (+1.01u), Caesars 7-6 (+1.68u), BetMGM 4-1 (+1.79u).

**What it says.** At +181 a pick wins about one time in three, so 46 picks cannot tell skill from luck: the ROI's
standard error is about 20 points, so +18% is within one standard error of zero. The current model beats the book's price on Brier by a hair on 44 fights. The
by-book split is noise at this size, not a finding.

## 4.3 Rule ablation

Not possible at 46 fights, and there is no switch per rule to turn off. `engine/ufc/history` holds past cards; a
replay with one rule off at a time needs each rule in docs/UFC_MODEL.md behind a switch first.

## 4.4 Distribution shape

Paths, not a curve: `fightpath` and `rounds` simulate where a fight goes (docs/UFC_MODEL.md, 5.1). Method-of-victory and
round markets come from the same paths and are not graded yet.

## 4.5 Opportunity first

The fight-week layer: weigh-ins (`weighin_feed`), late replacements (`ufcvoids`), camp changes (`camp`).

## 4.6 The gap test

Not meaningful at 46.

## 4.7 The unmeasured markets

Method of victory, rounds, goes the distance: priced, not posted, not graded.

## 4.8 Systematic errors

Only underdogs are posted. That is a choice of the edge threshold at long prices, and it makes the record swing.
The 45 to 50% band hit 2 of 10.

## 4.9 Extras

Judging and venue (`environment`), short notice (`camp`), the weigh-in's miss.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Record the closing price on every pick (11 of 46 have one) | CLV is the only fast read on a book this small | price_clv_n 11 | low |
| 2 | Grade method and round picks in shadow | a second market to learn from | priced already | low |
| 3 | Say on the UFC page how few fights the record holds and what its swing is | honesty | one standard error is 20 points of ROI | low |
