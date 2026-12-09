# Model audit: MLB (December 2026)

The audit's section 4 for baseball (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/
record.json, 8 December, 17:36 UTC) and the code's at the commit that adds this file; what only the box can answer is
named with its `homecheck.py` command. The season ended in the autumn: nothing below can be measured on new games
until spring training, so every fix here is due before opening day.

## 4.1 The map

`mlb_build.py` → `engine/mlb/` (pipeline, projection, opportunity (lineup spot and plate appearances first), parks,
umpires, bullpen, platoon, statcast, arsenal, velocity, csw, lineuptimes, homeruns, gamesim, simjoint, rules) →
the Edge book (staked), `engine/likely`, `engine/potd`, the Sim Games. Ethan's rule set is docs/MLB_MODEL.md (the
rulebook the code follows: grading, the opportunity-first projection, environment models); `engine/mlb/rules.py` is
where each rule is checked.

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Edge (staked) | 619 | 52.5% | 51.6% | +0.9 | +8.51u (3.2%) |
| Most Likely | 1900 | 64.2% | 64.0% | +0.2 | +0.23u (0.1%) |
| Pick of the Day | 11 | 63.6% | 53.5% | +10.2 | +1.73u (15.7%) |
| Long Shots: home runs (added 9 December; the 8 December scorecard left the Long Shots out) | 395 | 14.7% (we said 19.8%) | 17.3% | -2.6 | -5.07u (-12.8%) |

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 804 | 57.3% | 57.1% | -5.7% |
| 0.60 to 0.75 | 1016 | 64.8% | 68.9% | 3.2% |
| 0.75 to 1.00 | 67 | 86.1% | 77.6% | -12.0% |

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| hits | over | 666 | 60.6% | 62.8% | +2.2 | -1.0% | -6.7 |
| spread | over | 63 | 62.0% | 55.6% | -6.5 | -10.2% | -6.5 |
| total_bases | over | 545 | 61.8% | 62.9% | +1.1 | -1.1% | -5.7 |
| team_total | over | 44 | 55.2% | 47.7% | -7.5 | -8.9% | -3.9 |
| home_runs | under | 11 | 94.0% | 90.9% | -3.1 | -6.9% | -0.8 |
| hits | under | 118 | 68.9% | 68.6% | -0.2 | 3.5% | +4.1 |
| moneyline | over | 50 | 60.5% | 66.0% | +5.5 | 7.8% | +3.9 |
| total_bases | under | 298 | 66.2% | 72.5% | +6.2 | 4.1% | +12.1 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 1236 | 62.2% | 66.2% | 65.6% | -2.3% |
| within our chance | 651 | 62.7% | 59.9% | 61.4% | 4.5% |

| Side | W-L | Units | Avg CLV |
|---|---|---|---|
| under | 316-123 | +2.6 | 0.707 |
| over | 895-553 | -2.4 | 0.248 |

The replay (every stored prop priced by the model, `replay.mlb`): 454,734 props, Brier 0.2437, skill +0.019 over the
line, **ECE 0.078, the worst calibration of any league** (the NBA's is 0.020, the NHL's 0.008).

**What it says.** The staked Edge book wins (+3.2% on 619). Most Likely breaks even, and the same split as every
league explains it: the 65% priced above our chance lose 2.3%, the 35% within it win 4.5%. The top band is
over-confident (said 86%, hit 78%) and the bottom band loses at its prices; the middle band is under-confident and
wins. Overs at heavy prices (hits, total bases) give back what the unders win; total-bases unders hit 6 points over
what we said.

## 4.3 Rule ablation

Not possible yet. `engine/mlb/rules.apply_mlb_rules` applies docs/MLB_MODEL.md's rules in one pass with no switch per
rule, and `mlb_backtest.py --from-db` replays a season's calibration and ROI as a whole, not one rule at a time. The
brief's ablation (one rule off at a time, last season's second half held out) needs each rule behind a switch first:
fix #6, an off-season job for the box, which holds 2026's games.

## 4.4 Distribution shape

Hits, total bases and strikeouts are priced from the plate-appearance simulation (`gamesim`, `simjoint`), not a fixed
curve. The replay's ECE (0.078) says the shape is off at the ends: the top band over-claims by 8.5 points. The fix is a
calibration map fitted on 2026's held-out second half, by market (fix #2).

## 4.5 Opportunity first

Built: plate appearances from the lineup spot (`opportunity`, `lineuptimes`), the starter's expected outs and the
bullpen's share (`bullpen`, `openers`). The posted lineup lands late; picks before lineups use the projected spot.

## 4.6 The gap test

`homecheck.py gaptest` on the MLB Most Likely book (1,900 graded). The public split is its first read: the rows the
check lets through below our chance lose.

## 4.7 The unmeasured markets

Hits, total bases, strikeouts and home runs are ranked; team totals and run lines (spread) are not, and they lose
(−3.9u and −6.5u, hit 7 points under what we said).

## 4.8 Systematic errors

Overs: 895-553, −2.4u, CLV +0.25; unders: 316-123, +2.6u, CLV +0.71. The unders beat the close by three times as much.
Spreads and team totals over-claim by 6.5 to 7.5 points.

## 4.9 Extras

Umpires (the ABS era), parks, weather and travel are in the projection (docs/MLB_MODEL.md, section 7). Not built:
catcher framing beyond the umpire's zone; the lineup's posted time against when picks post.

## The fix list (due before opening day)

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Most Likely ranks picks within our chance first; picks priced above it drop a tier (shadow first) | the split: −2.3% vs +4.5% | 1,236 above, 651 within | low |
| 2 | Refit the calibration by market on 2026's held-out second half (the box) | the top band's −12% and ECE 0.078 | said 86% hit 78%; replay ECE | medium |
| 3 | Run lines and team totals off Most Likely until ranked | −10.4u on 107 | hit 6.5 to 7.5 under what we said | low |
| 4 | Total-bases unders up a tier, overs at heavy prices down | +12.1u on 298 vs −5.7u on 545 | hit 6.2 over what we said | low |
| 5 | Post hitter props after the lineup is posted (or price the spot's uncertainty) | the overs' leak | lineup timing | medium |
| 6 | Put each rule in `engine/mlb/rules.py` behind a switch and ablate them on 2026's held-out half | which rules earn their place | no switch per rule today | medium |
| 7 | Home runs on the Long Shots: our claim is above what lands (19.8% said, 14.7% landed over 395) and the picks lose to the price | an honest claim, the picks not clear of the price dropped | the record's Long Shots by sport, 9 December (-5.07u) | the box read first: `homecheck.py longshots` (H19); the off season leaves time |
