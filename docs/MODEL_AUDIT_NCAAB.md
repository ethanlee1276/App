# Model audit: college basketball (December 2026)

The audit's section 4 for college basketball (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's
(web/data/record.json, 8 December, 17:36 UTC) and the code's at the commit that adds this file; what only the box can
answer is named with its `homecheck.py` command. College is the basketball build's third league
(`nba_build.py --league cbb`, `engine/hoops.CBB`), so most of its model is the NBA's code on college's games, each
piece measured on five college seasons before it was turned on (docs/CBB_LAB.md). **It is on probation**, as every new
league starts: graded in public, nothing staked until the record clears the promotion bar (`engine/promotion`).

## 4.1 The map

`nba_build.py --league cbb` → `engine/nba/pipeline.project` with college's tuning (`hoops.CBB`) → `engine/likely`,
`engine/likelyboard`, `engine/gameparlays`, `engine/sgpx`, `engine/potd`; the game lines (every Division I game);
the tournament race (`engine/ncaarace`, `engine/cbbratings`); the scout. The checklist of every NBA tool and where
college stands is docs/CBB_PARITY.md.

What college inherited from the NBA and kept on its own measurement: the starting five's news, the first game back,
the recent-games weights 0.60/0.25/0.15, the shooting read and the rates read (each better in every judged college
season), and its own spread curve for seven stats (threes keep one CV, as in the NBA).

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Most Likely | 134 | 64.9% | 63.6% | +1.3 | +0.37u (2.7%) |
| Report picks | 148 | 63.5% | 60.3% | +3.2 | +0.87u (5.9%) |
| Pick of the Day | 7 | 42.9% | 53.3% | -10.5 | -1.19u (-17.0%) |
| Over/Under page | 1 | 100.0% | 55.4% | +44.6 | +0.08u |
| Game parlays, two legs | 61 | 41.0% (we said 35.6%) | graded at our take price | legs 64.8% vs said 59.7% | +13.28u (21.8%) |
| Game parlays, three legs | 28 | 21.4% (we said 21.7%) | graded at our take price | legs 64.3% vs said 59.9% | +5.76u (20.6%) |

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 99 | 57.4% | 63.6% | 2.6% |
| 0.60 to 0.75 | 35 | 62.6% | 68.6% | 3.1% |

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| reb | over | 55 | 59.3% | 61.8% | +2.5 | -8.4% | -4.6 |
| fg3m | under | 15 | 59.7% | 53.3% | -6.4 | -11.5% | -1.7 |
| fg3m | over | 6 | 58.5% | 66.7% | +8.2 | 3.9% | +0.2 |
| ast | over | 4 | 56.1% | 75.0% | +18.9 | 17.5% | +0.7 |
| ast | under | 20 | 58.8% | 75.0% | +16.2 | 19.8% | +4.0 |
| reb | under | 34 | 57.7% | 67.7% | +10.0 | 15.2% | +5.2 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 115 | 58.7% | 64.5% | 62.6% | -2.8% |
| within our chance | 19 | 59.0% | 58.1% | 79.0% | 36.2% |

**What it says.** The sample is a month (134 Most Likely picks); nothing below is settled. The model is
under-confident, as the NBA's is: every band hit 5 to 6 points over what we said, and the legs of the game parlays
hit 5 points over. The same split as every other league: the 86% of picks priced above our chance lose 2.8%, the
14% within it win. Rebound overs at heavy prices are the one loser of size.

## 4.3 Rule ablation

Done on five college seasons before anything was turned on (docs/CBB_LAB.md, "The minutes pieces" and "Measured, and
left off"): each kept piece makes minutes better every season and points never worse over every game. The ones that
failed (a role that jumped, the second game back, a regular's return) stay off. Nothing new to ablate until the box
holds this season's games; the NBA's weekly verdict switches the shared pieces for all three leagues.

## 4.4 Distribution shape

College's spread curve (variance = a × projection^c) beat one CV per stat in every judged season for seven markets
(Brier −0.24% to −1.44%); threes were worse in all four and keep their CV. At the top end the curve's 85% calls hit
82 to 83%. The margin's spread (`margin_sd`) is fitted from the box's own college games once 200 are stored.

## 4.5 Opportunity first

Minutes come first (the minutes pieces above); minutes RMSE 6.13 to 6.20 over five seasons. Usage and pace come in
through the shooting and rates reads.

## 4.6 The gap test

`homecheck.py gaptest` on college's book once it holds a few hundred graded picks; the public split above is its first
read.

## 4.7 The unmeasured markets

The rank fitter gates college's markets as it does the NBA's; until the box has fitted college's, the Most Likely tab
says nothing is measured yet. `homecheck.py ranks` reports them.

## 4.8 Systematic errors

Under-confidence: every band hit over what we said (+6.2 and +6.0 points). Too few picks to refit; the calibration
refit waits on the box's held-out games (the NBA's refit is fix #2 there).

## 4.9 Extras

Shown on college's own board: the starting fives (ESPN), injuries, the tournament race. Not measured here: the blowout
curves and the rest buckets (the box scores carry no lines; college rarely plays on consecutive days).

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Most Likely ranks picks within our chance first; picks priced above it drop a tier (shadow first) | the split every league shows | 115 above: −2.8%; 19 within: +36% (small) | low |
| 2 | Rebound overs: no heavy prices until the rebound rate's top end is measured on college | the −4.6u on 55 | hit 2.5 over what we said, still lost | low |
| 3 | The calibration refit, once 500 college picks are graded | the 6-point under-confidence | every band | medium |
| 4 | Probation ends when the promotion bar says so | none until then | `engine/promotion` | owner's call |
