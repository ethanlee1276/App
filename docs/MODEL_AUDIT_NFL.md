# Model audit: NFL (December 2026)

The audit's section 4 for the NFL (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/
record.json, 8 December, 17:36 UTC) and the code's at the commit that adds this file; what only the box can answer
is named with its `homecheck.py` command (the full scoreboard with WAP is `homecheck.py scoreboard`, docs/RUN_NEXT.md
00v). The break-even is the price's own, margin included.

## 4.1 The map

The pipeline: `nfl_build.py` → the projection (`engine/form.py` the recency-weighted form, `engine/matchup*`, the
defence and coverage reads, `engine/sources/nflverse*` and `nflpart` for participation, `engine/injuries*` for the
depth chart's cascade, `engine/tdscenarios` and the red-zone research for touchdowns) → `engine/likely`,
`engine/likelyboard` (Most Likely), `engine/betting` and `engine/rules` (Edge), `engine/gameparlays` and `engine/sgpx`,
`engine/potd`, `engine/simgame` (NFL Sim Games, version 32 on 8 December).

Ethan's NFL v2 set, rule by rule (docs/NFL_MODEL.md, `python3 mapcheck.py --summary`): **35 built, 8 partly built,
2 parked.** Partly: the sharp-book hierarchy (prop truth is the devigged multi-book consensus; per-book weighting
not), the movement engine, the 45/35/20 recency split (re-fitted off a walk-forward test, so the weights differ on
purpose), coordinator profiles and alignment-level matchups (the data exists in nflverse participation; the
tendency is measured, not yet priced), the injury ripple (two sources), fractional Kelly and the bankroll caps.
Parked: referee crews (measured against the close and refused, 17 October: docs/IDEAS.md "Referees") and live betting.

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Edge (staked) | 722 | 52.2% | 50.6% | +1.6 | +12.63u (2.8%) |
| Most Likely | 2655 | 62.4% | 64.9% | -2.5 | -19.33u (-4.2%) |
| Report picks | 256 | 61.7% | 63.6% | -1.9 | -0.90u (-3.5%) |
| Pick of the Day | 13 | 61.5% | 54.7% | +6.9 | +1.66u (12.8%) |
| Over/Under page | 10 | 60.0% | 56.0% | +4.0 | +0.04u (4.2%) |
| Long Shots: first and anytime touchdowns (added 9 December; the 8 December scorecard left the Long Shots out) | 147 | 15.6% (we said 17.2%) | 14.7% | +1.0 | +4.76u (32.4%) |
| Game parlays, two legs | 112 | 39.3% (we said 39.9%) | graded at our take price | legs 63.8% vs said 63.1% | +2.95u (2.6%) |
| Game parlays, three legs | 97 | 24.7% (we said 24.4%) | graded at our take price | legs 64.6% vs said 62.4% | +2.11u (2.2%) |

The parlays' units are graded at our own take price (fair plus 5%), not a book's quote; their hit rates are real and
sit on what we said (the three-leg tickets need their legs' correlation, which is not showing: 25% against 26% for
independent legs at 64%).

Most Likely's bands:

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 771 | 55.8% | 54.4% | -6.8% |
| 0.60 to 0.75 | 1858 | 65.4% | 65.7% | -2.8% |
| 0.75 to 1.00 | 25 | 76.6% | 76.0% | 4.5% |

Most Likely by market and side, the units lost first:

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| rush_yds | over | 295 | 65.1% | 63.4% | -1.7 | -7.9% | -23.2 |
| receptions | over | 381 | 65.6% | 63.0% | -2.6 | -5.8% | -21.9 |
| pass_att | over | 127 | 61.4% | 55.1% | -6.3 | -14.6% | -18.6 |
| pass_cmp | over | 140 | 61.8% | 60.0% | -1.8 | -9.4% | -13.2 |
| rec_yds | under | 55 | 54.4% | 43.6% | -10.8 | -20.6% | -11.3 |
| rec_yds | over | 477 | 65.8% | 66.2% | +0.4 | -2.2% | -10.5 |
| pass_td | over | 52 | 61.6% | 55.8% | -5.8 | -18.3% | -9.5 |
| rush_att | under | 64 | 55.6% | 50.0% | -5.6 | -12.7% | -8.1 |
| fg_made | over | 37 | 59.9% | 51.3% | -8.5 | -20.6% | -7.6 |
| rush_att | over | 67 | 57.0% | 50.7% | -6.2 | -10.2% | -6.8 |
| pass_yds | under | 20 | 55.1% | 45.0% | -10.1 | -26.2% | -5.2 |
| receptions | under | 99 | 59.0% | 59.6% | +0.6 | 0.7% | +0.7 |
| rush_rec_yds | over | 123 | 64.5% | 68.3% | +3.8 | -0.2% | -0.3 |
| pass_td | under | 81 | 61.1% | 63.0% | +1.9 | 4.5% | +3.7 |
| pass_yds | over | 186 | 65.2% | 71.5% | +6.3 | 6.1% | +11.3 |
| anytime_td | over | 65 | 60.3% | 78.5% | +18.1 | 19.5% | +12.7 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 2024 | 61.9% | 65.5% | 62.6% | -5.0% |
| within our chance | 631 | 65.3% | 63.3% | 62.0% | -1.9% |

| Side | W-L | Units | Avg CLV |
|---|---|---|---|
| over | 1376-777 | -14.2 | 8.30 |
| under | 282-220 | -5.1 | 0.38 |

**What it says.** Three of every four NFL Most Likely picks carry a price that needs more than our own stated
chance, and that three quarters loses 5.0%; the quarter priced within our chance loses 1.9%. The volume overs leak
(rushing yards, receptions, pass attempts and completions: −77u on 943 together), with the attempts and completions
overs hitting 2 to 6 points under what we said. The board is over-heavy (2,153 overs to 502 unders) and its overs'
closing-line value is large and positive (8.3) while they lose: the price moved our way and the result did not,
which says the volume itself was over-read, not the price. Anytime touchdowns hit 18 points over what we said
(65 picks; watched since #37, the calibration learner owns it); passing yards overs win.

## 4.3 Rule ablation

| Adjustment | Verdict | Evidence |
|---|---|---|
| Recency weights | keep, re-fitted | a walk-forward fit replaced the 45/35/20 split (docs/NFL_MODEL.md §5) |
| Pass rate over expected (game script) | shadow, pick layer off | measured on 16 games (#142); the pick layer waits on its paste (RUN_NEXT 00u) |
| Weather | keep | the wind and cold reads in the totals and passing props (wxfit) |
| Injury cascade (depth chart) | keep | two sources since 7 September |
| Coordinator tendencies | not priced | measured, not yet in a number |
| Referee crews | retire (measured and refused) | 7,340 games, 2015 to 2026: a referee's past against the closing total and spread, held out by season, correlation -0.02 and -0.01, worse than nothing in 8 to 10 of 11 seasons (docs/IDEAS.md, "Referees", 17 October); the close already has it, and nflverse names the referee only after the game. Not to be re-run. The game page shows the crew's flags as a watch, not a price |

The held-out board-with against board-without comparison for each needs the graded history on the box; the
scoreboard's per-market rows say which ones to ablate first (the volume overs).

## 4.4 Distribution shape

Yardage on a normal at the projection's width; receptions and attempts on counts; touchdowns as scorer chances
(`engine/tdscenarios`). **Checked 9 December (H3, `homecheck.py shapes`, engine/shapeheld), on nflverse's weekly stats 2016 to 2026, ten seasons each judged by the ones before it:** the board prices receptions, tackles plus assists and attempts on a normal (`statmath.prob_over_discrete` is a note on the same normal). Against a negative binomial of the same mean and spread at the three half-point lines around each player's projection: tackles plus assists better on the count in all ten seasons (every interval clear), receptions in all ten but clear in nine (2024 +3.0, -0.2 to +6.2), carries mixed, pass attempts and completions better on the normal. Fix #5 below.

## 4.5 Opportunity first

Built: snaps, routes and targets come from nflverse participation; carries and targets are projected as shares of
the team's plays. The game script's pull on volume is in the Sim Games (version 32: the clock, third down, the score);
on the props it is the PROE read, held in shadow (4.3).

## 4.6 The gap test

`homecheck.py gaptest` on the NFL's Most Likely history; the price split above is its first read: the rows the
check lets through below our chance lose 5%.

## 4.7 The unmeasured markets

The NFL's Most Likely is not on rankfit's list (its markets rank by the board's own tiers); `homecheck.py ranks`
covers the leagues that are. Open: add the NFL's yardage and volume markets to the ranking fit, so a market that
ranks badly (pass attempts) is told apart from one that ranks well (passing yards).

## 4.8 Systematic errors

Over-heavy, and the overs lose (−14.2u). The volume overs are the bias (4.2). Home/away, favourites, early/late
season, weather spots: the scoreboard's splits.

## 4.9 Extras

Usage conditional on game script: the Sim Games carry it; the props read it through PROE in shadow. Red-zone roles
and goal-line work: built (`tdscenarios`, the goal-line reads). QB changes: the board carries `qb_changes` and the
projection reads them. The depth chart's injury cascade: built.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Most Likely ranks picks within our chance first; picks priced above it drop a tier (shadow first) | about +3 points of ROI on the 76% of picks priced above our chance | 2,024 picks priced above our chance: −5.0%; 631 within: −1.9% | low: a ranking key and its shadow log |
| 2 | The volume overs (rushing yards, receptions, attempts, completions): shrink the volume projection toward the team's own play count, held out | the −77u on 943 | hit 2 to 6 points under what we said on attempts and completions; overs' CLV +8.3 while losing | medium: the volume step, on nflverse locally |
| 3 | Anytime touchdowns: the calibration learner's correction (said 60%, hit 78%) | more of the one market that wins | 65 picks, +19.5% | low; the learner owns it (#37) |
| 4 | Add the NFL to the ranking fit (4.7) | the pool's ranking told by market | none measured yet | medium |
| 5 | The Long Shots (first and anytime touchdowns) are up (+4.76u on 147, 15.6% landed against 17.2% said): nothing to fix; `homecheck.py longshots` (H19) reads them beside the other sports' | none | 147 settled | none |
| 6 | Tackles plus assists priced on the negative binomial (H3 held in all ten seasons); receptions beside it as description | a better-shaped chance at every half-point line, the market the board leans on most | ten seasons held out, +4.8 to +11.0 thousandths of log loss a line | low: the count is in engine/shapeheld; shadow first (S5), the calibration refit beside it, the owner's switch |
